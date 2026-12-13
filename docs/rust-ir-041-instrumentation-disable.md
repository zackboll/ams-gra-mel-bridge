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
