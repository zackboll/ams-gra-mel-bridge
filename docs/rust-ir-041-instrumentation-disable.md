# RUST-IR-041 — Safe Rust Instrumentation standalone Disable

## Scope and operation trace

This qualifies the existing `ChannelView::disable(&mut self) -> Result<(),
ChannelOperationError>` on a weak view obtained from an `InstrumentationChannel`.
It adds no typed Disable, production implementation, C export, raw binding,
ownership change, or Ada classification change.

1. Pinned IR MEL `8d9224519f12b44e0b28815755c56a32a28d24a0` declares
   `virtual Return disable() = 0` in `irmel-types/Channel.h`.
   `instrumentation/InstrumentationChannel.h` virtually inherits `Channel`.
2. `InstrumentationChannel::channel_view` obtains the native weak wrapper via
   `ams_mel_ir_channel_from_instrumentation`. `ChannelView::disable` checks the
   Rust wrapper, then calls `ams_mel_ir_channel_disable` through the shared
   `channel_operation` conversion in `ir_buffer/channel_operations.rs`.
3. The common export in `common_channel_requests.cpp` initializes the output to
   `UINT32_MAX`, resolves the weak target and dispatches to the Instrumentation
   common-access adapter in `ir_instrumentation.cpp`.
4. The adapter calls `disable_attached` in `internal/channel_disable.hpp`. Under
   the lifecycle lock, it takes a claim and consumes the cycle's obligation.
   Outside the lock it invokes the provider's virtual `Channel::disable()`.
   It publishes the outcome without overwriting terminal Close and then
   releases the claim, allowing deferred cleanup if appropriate.

## Lifecycle, errors and terminal retry

`Attached → Enable → Enabled → standalone Disable → Attached` preserves the
same attachment. Disable while Attached and Enable while Enabled are no-ops.
A later cycle requires explicit Enable; each actual Enable attempt establishes
its own cleanup obligation. While Enabling or Disabling, incompatible operations
are refused. Weak views neither own the attachment nor pin the provider. Closing
one does not affect the typed owner, and closing the public Session does not
preclude lifecycle work through its live typed child.

`ChannelOperationError` preserves category/diagnostic, `native_status`, and
`provider_return` independently. `None` means no Return was published, not
Success. The `instr-disable035-` failure matrix is:

| Fixture suffix | Rust error category | Native status | Raw Return |
| --- | --- | --- | --- |
| `fail` | `ProviderFailed` | `Some(11)` | `Some(2)` (Fail) |
| `refuse` | `ProviderFailed` | `Some(11)` | `Some(3)` (NotSupported) |
| `not-implemented` | `ProviderFailed` | `Some(11)` | `Some(4)` (NotImplemented) |
| `bad-pointer` | `ProviderFailed` | `Some(11)` | `Some(1)` (BadPointer) |
| `unknown` | `ProviderFailed` | `Some(11)` | `Some(77)` |
| `throw-before`, `throw-after` | `ProviderException` | `Some(6)` | `None` |
| Failed, transient, or expired target | `ProviderFailed` | `Some(11)` | `None` |
| Locally closed view | `ProviderFailed` | `None` | `None` |

Provider refusal reports `Instrumentation disable or deferred cleanup failed`.
Provider exception reports `provider exception during Instrumentation disable`.
Failed, transient, and expired targets share the common diagnostic `channel is
expired, ineligible, or standalone Disable is unsupported`; tests distinguish
them by lifecycle and provider dispatch, not by inventing new error kinds. A
locally closed view reports `disable on a closed channel view`.

Failed standalone Disable is sticky: neither Disable nor Enable repeats provider
work; typed submission, new common requests and capabilities are refused. The
metadata observer and earlier admitted futures keep their independent semantics.
Close can detach and consume the owner while reporting `Instrumentation disable
failed`. The consumed owner is not retried by Rust Drop.

| Terminal cleanup scenario | First Close | Explicit retry |
| --- | --- | --- |
| Successful standalone Disable, failed detach | Retains owner; reports detach failure | Successful detach consumes owner, no new Disable |
| Failed standalone Disable, failed detach | Retains owner; reports detach failure | Successful detach consumes owner, reports original Disable failure; no new Disable |
| Disable inside Close, failed detach | Retains owner and can retain the cleanup obligation | May call cleanup Disable again; successful detach does not erase earlier cleanup failure |
| Deferred failed detach | Public owner consumed; worker reports cleanup failure and retains graph | No public retry owner; shutdown times out |
| Deferred sticky Disable failure, successful detach | Public owner consumed with sticky error | Worker reports cleanup failure; shutdown can still fence retirement |

Queued reports drain before the terminal status. A successful detach retry does
not reset an already-failed metadata observer. A separate Buffer interaction
regression verifies that Disable does not unprotect storage or let typed Close
consume an owner with an outstanding application registration. Explicit
unregister reconciles the original Buffer. This is not full Buffer qualification.

## Metadata, requests and callback handoff

The mock publishes lifecycle reports through the original registration, not from
Rust: Enable ID `0xe1234567`, Disable ID `0xe1234568`, opaque size `0x89abcdef`,
timestamp `-8765432109` ns, Debug priority. The two-slot FIFO keeps the first Enable
and Disable when re-enable drops the incoming report. Subsequent cycles reuse the
registration and cumulative counters; returned reports remain owned after
teardown. Registration for the first time after Disable is admitted while
Attached. A second registration is refused, and terminal Close allows queued
reports to drain before `StreamStopped` when cleanup succeeds.

The requests fixture admits three genuine independent futures. The matching
Disable report does not complete the typed future, and completing any future
does not synthesize metadata. While Attached, common sends are admitted but level
submission requires explicit Enable. Wait uses the cached result. Closing an
observer does not cancel its native claim, which can defer detach after public
Close. Mock releases and native final-owner probes are separate domains: this
fixture uses KeepAlive **1**, CommsTest **2**, and Instrumentation **4** in each.
After the first wave the exact probe totals are 1, 1 and 2; after the second wave
they are 3, 3 and 3. The extra typed input in the first wave and the two extra
common inputs in the second were refused before dispatch. Terminal Wait,
final-owner notification, loader-reference release and worker retirement are
different boundaries. The tests use the public NATIVE-QA-003 shutdown fence
after the final provider-backed operation, not a probe as proof of thread exit.

Same-thread reentry uses the existing mock hooks, loader pins and distinct weak
views/typed owner in thread-local state. Terminal Close during weak-view Disable
wins publication; the outer successful call cannot restore the consumed owner.
No Rust owner crosses threads. The safe pre-admission barrier test from
RUST-IR-040 also runs after standalone Disable with `instr-disable035-handoff`.
The existing compiled C cases cover concurrent lifecycle and the narrower
handoff races: Close stops admission; admitted scalar copying finishes under
the metadata lock; frames paused before admission do not read the retired
payload; the final claim cannot detach ahead of Close's handoff. The provider
channel is destroyed before remaining bridge callback drainage is fenced by the
Instrumentation teardown. Standalone Disable does **not** promise these
terminal quiescence properties.

## Runnable public example

From the repository root after `make test-native`:

```sh
AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
LD_LIBRARY_PATH="$PWD/native/build-tests/lib" \
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example instrumentation_disable -- \
  "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The example forbids unsafe code. It attaches once, registers reports, handles
two explicit Enable/Disable cycles, queries Attached capabilities, closes and
drains, checks retained values, and fences shutdown. The test suite runs the
same safe example in a fresh process, and the standalone binary was run with
both the test and production facades.

## Qualification and provenance

PR #314 merged at `2fc8d8db50d88f992d1a217e6e8ddfade66f711c`. The fetched
branch base includes #313 and #315: `97a608811a8b5f367196e785c92376de882e8a86`,
tree `b6390de1d2031d47a028dfc16634c375591efdb6`. The native subtree advanced
from `93b3fa387cb8e48a9efbcd4477a951d803f192a3` to
`0a232caf745ecd9c1036a4977034064de148c481`; the old hashes were verified for
comparison, but the old build set was not used for current-main qualification.
No overlapping open PR or implementation was found. The RUST-IR-041 patch does
not change the base native subtree or vendor subtree
`47a16b10c1382f84814d63549f1d082c852d1c79`.

| Native artifact | SHA-256 |
| --- | --- |
| GCC 14.2 Release test facade | `16242f0cdf7ae1197671c85c2600394c85e43fccaf53dc751fd2de0814f7f4f1` |
| GCC 14.2 Release production facade | `4ae204dda7eba1f12bad1d20c02027c239e9828d95e59e726e1fbe37772cede7` |
| GCC 14.2 Release IR mock | `0a70a855d54d546ddc409e1199e428d771a57f25b4d0349a1e3dd3379bd5fb37` |
| GCC 14.2 Release RF mock | `f2e31318721f80b1bb50eddbeae6bd3b9b3c4c93eccb37c313a8072eead1df43` |
| Clang 19.1.7 Debug ASan/UBSan test facade | `15cd0282c56255459348ffb7c5310b823dda800af626650e7473a773cd12ff79` |
| Clang 19.1.7 Debug ASan/UBSan IR mock | `faef2b58554af50ab6aa5b797d4c2e6961bd550d239b9758c0c9f9665a11c512` |

Production has **365** versioned `AMS_MEL_0.1` exports, no test hooks, and SONAME
`libams_mel_c.so.0`. The sorted export type/name inventory matches the current
map exactly (SHA-256 `3ff6a2a4abb1d0a4e9ed049d443ad7cf9faac06714ebf125d862e501e92ea6de`).
Compared with the 364-export RUST-IR-040 artifact, the sole addition is #315's
`ams_mel_ir_image_candidate_preproc_open`. There is no ABI delta from fetched
main to this feature.

The new public module has **10 groups / 20 isolated child scenarios**: cycles
and weak views, late registration, the seven provider failures, both reentries,
independent requests and deferred sticky cleanup, three explicit retry cases,
intentionally retained deferred detach, the callback barrier, the Buffer
obligation, and the public example. The existing 25-second watchdog kills and
reaps timed-out children; failed child logs and barrier paths are left intact.

| Local gate | Actual result |
| --- | --- |
| Release CTest `^channel_disable_instrumentation_` and related C ABI/common channel/Buffer/handoff/unload selection | Exit 0; 35 + 88 passed. |
| `cargo test -p ams-mel --test ir_instrumentation` and generic common/Buffer boundaries | Exit 0; 23 Instrumentation groups and 38 boundary tests passed. Subprocess entry points are ignored by the parent. |
| `cargo test --locked --workspace` | Exit 0; 1,104 passed, 18 ignored. |
| All-target Cargo check; all-target Clippy `-D warnings`; `cargo fmt --all -- --check`; `RUSTDOCFLAGS='-D warnings' cargo doc --workspace --no-deps` | Exit 0 each, Rust 1.98.1. |
| `cargo test -p ams-mel-ir --doc ir_instrumentation` | Exit 0; 12 compile-fail ownership controls. |
| Public `instrumentation_disable` example in Release | Exit 0 against both test and production DSOs; `ldd` recorded for each. |
| Clang ASan/UBSan (`halt_on_error=1`) | Exit 0; 33 native cases leak-enabled and 36 with leaks disabled; Rust integration against the instrumented facade/mock passed 19 clean and 4 separately run retained groups. |
| Rust ASan against GCC Release facade/mock | Exit 0; 19 clean public groups and 16 private controls leak-enabled; 4 retained groups separately leak-disabled. Standard library not rebuilt. |
| Bounded deterministic repetitions | Exit 0; 8 native cases × 20 and 9 Rust clean groups × 20. |
| Production shutdown `^production_shutdown_` | Exit 0; all 13 current cases, including the advanced Image Buffer case. |
| Full Python `python3 -W error -m unittest discover -s python/tests -v` and `compileall` | Exit 0; 1,225 tests. |
| `make check` | Exit 0; build-tree isolation, 1,350 native tests, Ada formatting and public smoke, text checks. |
| `make test-policy`; `make check-ir-api-coverage`; `make check-ada-docs-changed` | Exit 0 each; 100 coverage controls and no changed public Ada declarations. |
| Direct source integrity, final newlines and `git diff --check` | Exit 0; 825 pinned vendor files and eight workflow controls. |

Raw logs, compiler settings, dependency resolution, artifact hashes and exit
codes are in `/home/zboll/git/ams-rust-ir-041-qualification`. The initial
focused Cargo command selected a nonexistent `channel_buffer` target (exit 101);
the log is preserved and the successful run used `ir_buffer_exports`. The initial
direct final-newline check failed on this Markdown file; the corrected rerun passed.
Exact-HEAD documentation, hosted and integration evidence and independent
technical review are tracked on the PR.

## Remaining coverage and limits

| Coverage | Before | After |
| --- | ---: | ---: |
| Instrumentation-specific | 2/2 | 2/2 |
| Inherited Channel | 4/8 | 5/8 |
| Explicitly qualified consumer operations | 6/10 | **7/10** |

The remaining inherited operations are CommsTest metadata registration
(RUST-IR-042) and application Buffer register/unregister (RUST-IR-043). No Ada
coverage classifications change. Qualification is with compiled mocks on
x86-64 Linux; no claim is made about real providers, hardware, full sanitizers,
TSan, or callback quiescence on standalone Disable. Intentionally retained
graphs are not leak-free or successfully shut down.

## R1 — Native TrackDataUpdate asynchronous teardown qualification

### Original failure and unchanged-source comparison

[PR #317's hosted Clang Debug job](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49176054158/job/151277718707)
built synthetic merge `cd719bb725df181ab86364dd6e118aa600e23c1b` (base
`97a608811a8b5f367196e785c92376de882e8a86`, feature HEAD
`0d281a9c6f405c4d9281feb0491021e9a47f4b03`, tree
`72767eecbabc74c97810530eda7e968dd22d0843`). The initial run passed
1,350/1,350. The unchanged policy's `ctest --test-dir build/native --parallel 4
--repeat until-fail:50 --output-on-failure` returned 8; only
`ir_track_update_contract` failed, on stress repetition 20. At lines 618 and
779 the request-close case had already seen `track_update_completed` but did
not see `track_channel_destroyed` in its snapshot. The hosted log did not
capture the subsequent lifetime events or identify the exact stalled thread.
The original log is preserved locally (SHA-256
`90638ecaa8eb54fea35a56ab2ff8c04a4feca82ebd8e6babea5f027b66869d9c`).

Fresh main `d8878734286b45265e714c5b98f4399f3feb1256` (tree
`a014bb3ab0c6f2f9819c137c04c29a29c35d2e08`) and the failed HEAD have the
same native subtree, `0a232caf745ecd9c1036a4977034064de148c481`, including
CMake, facade, mock and test. The original Rust PR did not introduce the native
timing assumption. The main merge was conflict-free; it incorporates #316's
Python changes without changing them.

In fresh Clang 19.1.7 Debug builds, ordinary focused runs of the unchanged
test passed 10/10 on each tree (exit 0, `ctest --test-dir "$B" --parallel 4
--repeat until-fail:10 -R '^ir_track_update_contract$' --output-on-failure`). A
controlled GDB run of each unchanged binary then broke at the test's barrier
release (line 610), stopped the completion worker in `finish_request` (before
deferred cleanup), and ran only the test thread until its lifetime snapshot
(line 617). Both snapshots contained the completion marker and no destruction
marker. Re-enabling worker scheduling produced the same two assertion failures
as hosted (inferior exit 1 on both trees). Both final lifetime files recorded
Disable, detach, channel destruction, manager destruction and library unload
in order (identical file SHA-256
`d7e347204ddc03dc4287087942bf9e75bb661be24e3edc9d2a2d8165600ea41e`). The
controlled delay demonstrates the failure mechanism, not the hosted scheduler's
exact behavior.

GDB 16.3 command (run separately with `B` pointing to each unchanged build):

```sh
taskset -c 10-13 gdb -return-child-result -q -nx -batch \
  -ex 'set confirm off' -ex 'set pagination off' -ex 'set print thread-events off' \
  -ex 'break test_ir_track_update.c:610' -ex run -ex 'print barrier' \
  -ex 'break ir_track.cpp:955' -ex continue -ex 'info threads' \
  -ex 'set scheduler-locking on' -ex 'thread 1' \
  -ex 'break test_ir_track_update.c:617' -ex continue -ex 'print path' \
  -ex 'print log' -ex 'set scheduler-locking off' -ex continue \
  --args "$B/test_ir_track_update"
```

The test bug was a premature lifetime-log snapshot: the existing mock's
`track_update_completed` record precedes promise fulfillment, worker cleanup,
and even the producer join in the channel destructor. Nothing orders those
operations before the end of the test's 500 ms sleep. Delayed worker or
producer progress can expose the window; the 300 ms parent-first check had a
similar retirement assumption even after Wait returned a result. The two
controlled failures recover normal teardown without altering ownership. The
old request-close failure happened before its environment/file cleanup and the
fixtures use distinct `mkstemp` paths. No evidence establishes a production
ownership, detach, unload-order, or temporary-file interference defect.

### Correction and inventory

The pending-close cases still use the provider barrier and Wait(0) to establish
pending work. They verify dispatch and a live channel/manager/library after
public Close. After releasing the barrier (and re-reading and closing the cached
result in the parent-first case), they require `ams_mel_shutdown(10000U, …)` to
return `AMS_MEL_OK` before reading the final log. Both require completion →
Disable → detach → channel destruction → manager destruction → library unload.
The two other successful cases with lifetime-log fixtures also fence before
reading their final assertions or unsetting/removing fixture state. A failed
fence fails the test, preserves the fixture, and uses `_Exit` rather than
entering normal exit handlers with uncertain teardown. No changes to production
Wait, Close, cancellation, teardown, or shutdown were needed.

With the corrected Clang Debug binary stopped at the same `finish_request`
breakpoint, GDB showed the caller already waiting on the shutdown registry.
Holding for 600 ms and resuming passed (exit 0). A deliberately unreleased
worker instead produced `AMS_MEL_TIMEOUT`, exited 1 and left the lifetime log
in place: the test does not convert timeout into successful retirement.

Shutdown irreversibly closes admission for the loaded facade. Each extracted
scenario runs in a separate CTest process, with no post-admission fork. The
successful cases use the production fence's loader and real worker-join
guarantees from [NATIVE-QA-003](native-qa-003-production-shutdown-quiescence.md).
The three permanent-retention cases each use an isolated process. They check
that the existing NATIVE-QA-002 task observer has drained fixture writers
(not a pthread join), that shutdown still reports an outstanding loader
obligation via `AMS_MEL_TIMEOUT`, and that the ownership graph remains alive.
The mock returns an already-ready future for both post-dispatch failpoints,
which fire before a completion worker is launched. The deferred-detach case
still reads the cached failure, and its provider update producer logs before
fulfilling the future. None of the retained cases reports successful
retirement; each uses `_Exit` and is separate from leak-clean qualification.

| TrackDataUpdate registration | Original scenarios preserved |
| --- | --- |
| `ir_track_update_contract` (original no-argument entry) | 13: rich fidelity, invalid arguments, before Enable, CommandStatus rejection, ErrorOr rejection, all six terminal variants, throwing send, synchronous detach failure/retry |
| `ir_track_update_timeout-then-success` | Timeout leaves output untouched; success and cached result |
| `ir_track_update_synchronous-metadata` | Reentrant delivery, no spurious optional registration |
| `ir_track_update_parent-first-close` | Outstanding update survives parent-first Close; cached result and ordered teardown |
| `ir_track_update_request-close-is-not-cancel` | Outstanding update survives observer Close; ordered teardown |
| `ir_track_update_deferred-detach-failure` | Failed detach, cached error and permanent graph retention |
| `ir_track_update_post-send-allocation` | Post-send allocation failure and permanent graph retention |
| `ir_track_update_post-send-worker-launch` | Post-send launch failure and permanent graph retention |

`ctest --show-only=json-v1`: 1,350 → 1,357 tests, no names removed; the
original 20 scenario invocations match the corrected driver exactly. Each
TrackDataUpdate registration has a 30-second CTest watchdog. The existing
coverage inventory references the same C `main` and unchanged Ada entry points.

### Local qualification ledger

All native artifacts below were built afresh on x86-64 Debian (glibc 2.41,
CMake 3.31.6, Ninja, Clang 19.1.7 and GCC 14.2.0). Raw logs, build caches,
inventories, exit codes and SHA-256 manifest are in `/tmp/rust-ir-041-r1`.
`B` below denotes the applicable build directory in that evidence directory.
Builds used `CC=<clang|gcc> CXX=<clang++|g++> cmake -G Ninja -S native -B "$B"
-DCMAKE_BUILD_TYPE=<Debug|Release> -DAMS_MEL_BUILD_TESTS=ON` and
`cmake --build "$B" --parallel <jobs>` (12 for the full Clang Debug build,
10 with `--target test_ir_track_update` for the focused matrix, also building
`mock_rf_provider` for GCC Release). Baselines were exact detached checkouts,
using `--parallel 12 --target test_ir_track_update`.

Unless otherwise shown, focused CTest commands used `ctest --test-dir "$B"
--parallel 4 --output-on-failure`, with these additional selections:

| Command / selection | Result |
| --- | --- |
| Clang Debug `-R '^(ir_track\|ir_instrumentation\|channel_disable_(track\|instrumentation)\|common.*(track\|instrumentation)\|unload_quiescence)'` | 142/142, exit 0. |
| GCC Debug, GCC Release, Clang Release `-R '^ir_track_update_'` | 8/8 in each configuration, exit 0 each. |
| `taskset -c 0-3 ctest --test-dir "$B" --parallel 4 --repeat until-fail:200 -R '^ir_track_update_' --output-on-failure`, Clang Debug | Exit 0; 200 runs per entry, 1,600 passing invocations. Four `yes` CPU burners, one pinned to each of those CPUs, ran concurrently. |
| Clang Debug ASan/UBSan: `-R '^ir_track_update_' -E '(deferred-detach-failure\|post-send-)'`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1` | 5/5 leak-clean, exit 0. |
| Same sanitizer build, `-R '^ir_track_update_(deferred-detach-failure\|post-send-)'`, `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1` | 3/3 intentionally retained, exit 0; no leak claim. |
| Full Clang Debug CTest and `cmake --install "$B" --prefix /tmp/rust-ir-041-r1/clang-debug-install` | 1,357/1,357, exit 0; install exit 0. |
| `ctest --test-dir /tmp/rust-ir-041-r1/clang-debug --parallel 4 --repeat until-fail:50 --output-on-failure` | Exit 0; all 1,357 registrations passed 50 times each (67,850 passing invocations; 513.74 seconds). Stress log SHA-256 `b098f06712323a464b8680aefbf89ebcac2a6e57221d2e765f1e082ee1083d2f`. |
| Production `-R '^production_shutdown_'` | 13/13, exit 0, freshly built GCC Release with `AMS_MEL_BUILD_TESTS=OFF`, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, and `AMS_MEL_SHUTDOWN_IR_MOCK`/`AMS_MEL_SHUTDOWN_RF_MOCK` set to the separate GCC Release test providers. |
| `cargo test --locked --manifest-path rust/Cargo.toml -p ams-mel --test ir_instrumentation` | 23 passed, one ignored child entry, exit 0. |
| `cargo test --locked --manifest-path rust/Cargo.toml --workspace` | 1,104 passed, 18 ignored, exit 0. Both Cargo test runs used Rust 1.98.1 and the freshly built Clang Debug facade and mocks through `AMS_MEL_NATIVE_LIB_DIR` and `AMS_MEL_TEST_PROVIDER_DIR`. |
| `cargo build --locked --manifest-path rust/Cargo.toml -p ams-mel-ir --example instrumentation_disable`, then run that binary with the GCC Release IR mock | Exit 0 against both GCC Release test and production facades (`LD_LIBRARY_PATH` set per run, `ldd` recorded). |
| `make test-policy`; `make check-ir-api-coverage`; `make check-ada-docs-changed` | Exit 0 each: 340 policy and 100 API-audit controls; no changed public Ada declarations. |
| `make check` | Exit 0; separate build trees, 1,357 native tests, production shutdown regression, Ada format check and public smoke, newline and diff checks. |
| `python3 scripts/check_doc_source_integrity.py`; `python3 scripts/check_final_newlines.py`; `git diff --check origin/main`; `git diff --check --cached` | Exit 0 each; 825 pinned vendor files and eight workflow controls. |

Supplementary `python3 -W error -m unittest discover -s python/tests -v`
with `PYTHONPATH` set to the source package and the facade/mock environment
pointed at the Clang Debug tree ran 1,240 tests (exit 1): the existing
`StackedIsolatedTests.test_stacked_keepalive_throw` child reported SIGABRT.
Single focused controls passed on both trees (exit 0). Independent sampling
of that one test 24 times per tree (`xargs -P4`, fresh unittest process per
sample, no retries) then reproduced SIGABRT in 7/24 on unchanged main and
11/24 on R1 (each affected unittest invocation exited 1). This establishes a
pre-existing failure outside the Track correction, not a rate comparison or
a diagnosis of that abort. A supplemental GCC Debug attempt that overlapped a
`make check` relink had eight loader errors
(`file too short` / `invalid ELF header`) as well as the Stacked child abort;
that run is not valid suite qualification. `python3 -W error -m compileall -q
python/ams_mel` passed separately (exit 0). No Python or StackedImage sources
were changed by R1, and no full local Python pass is claimed here. The
applicable corrected hosted Python job is tracked separately.

Sanitizer builds used `-fsanitize=address,undefined -fno-omit-frame-pointer`
for `CMAKE_C_FLAGS` and `CMAKE_CXX_FLAGS`, `-fsanitize=address,undefined
-shared-libasan` for both linker flag sets, and additionally
`-Wl,-rpath,$(clang -print-resource-dir)/lib/linux` for executable linking.
The two initial configurations (exit 1 each) failed at linkage of the C test
against the instrumented C++ facade: first unresolved vptr UBSan symbols,
then an explicit compiler-runtime archive not on the linker's search path.
The shared-runtime configuration built and passed without source changes.

| Fresh artifact | SHA-256 |
| --- | --- |
| Unchanged failed HEAD, Clang Debug Track binary | `446f9f0f65c354855b1c0a679b5d35dc32546da852b51463a4d2fecfa0505b41` |
| Unchanged main, Clang Debug Track binary | `eed6111785106fa53ec7a0f90ac8264ed63b980bb88eed2ada9264008e1a97d0` |
| Corrected Clang Debug Track binary | `695723cd45b753282f332de3b3212f5bb600e34f71595107fe1b94250c8e3830` |
| Corrected Clang Debug test facade | `58c69fd4d11a09d7d11d23a31b87c6bddb4233d07c98ddba30b01b6e2c4f4ab4` |
| Corrected Clang Debug IR mock | `0bdb0b7ca10b7eb8a60efede4a777a0c01995a4c3d7ec7882999ae9c7f9753a9` |
| Corrected Clang ASan/UBSan Track binary | `e4ff2800fa1aad26865a9fac60027daca391d36020755934eb91686fdeec27a8` |
| GCC Release production shutdown binary | `77208c74735e9aaa4c32aee4eb7747f6a01be85cc066531b76b04130e18e0f7a` |

The `native-artifact-sha256` manifest covers the binaries, facades, mocks and
example used above (27 entries; SHA-256 of the manifest:
`2fdac37933b1663c444794629e7bb974a341199d1a47625104f5fde4bd2d7fde`).

The R1 native test build inputs are `native/CMakeLists.txt` blob
`5fd7b3b2be02b2f4418959077028573be754113c` and
`native/tests/test_ir_track_update.c` blob
`0ef32a1427f49a8dea1eb6377e48bc2df58c4233`, on the integrated tree
`b070ca45873457aed020576bb3763381b3db7ea0` before the corrective diff.

Fresh GCC Release production builds from main and R1 are byte-identical
(SHA-256 `4ae204dda7eba1f12bad1d20c02027c239e9828d95e59e726e1fbe37772cede7`).
`nm -D --defined-only` and the freshly fetched main export map reconcile
exactly: 365 versioned exports, sorted type/name SHA-256
`3ff6a2a4abb1d0a4e9ed049d443ad7cf9faac06714ebf125d862e501e92ea6de`.
`readelf -dW` and `readelf -VW` confirm SONAME `libams_mel_c.so.0`, the same
base and `AMS_MEL_0.1` definitions, no RPATH/RUNPATH, and no new exported
test hooks. The initial export-map extraction missed five differently indented
entries (comparison exit 1); the whitespace-independent extraction and full
ABI comparison passed (exit 0). No production source, upstream vendor,
workflow, Ada or Python coverage evidence changed relative to current main.
Rust sources are unchanged from the failed HEAD; safe Instrumentation remains
**7/10**. The historical independent review applies only to the old HEAD.

Qualification is local Linux/glibc with mock providers. The controlled debugger
delay and CPU contention are not measurements of the original runner, and the
logs do not diagnose its exact scheduling or I/O delay. Successful production
shutdown joins facade workers and releases facade loader references; it is not
a guarantee about independent provider threads or external DSO pins. There is no
new real-provider, hardware, TSan or cross-platform qualification. Hosted CI
and independent re-review of the corrected HEAD are separate PR gates.
