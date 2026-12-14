# RUST-IR-043 — Safe Rust Instrumentation Buffer registration and unregistration

| Explicitly qualified safe Rust operations | Before | After |
| --- | ---: | ---: |
| Instrumentation-specific | 2/2 | 2/2 |
| Inherited Channel | 6/8 | 8/8 |
| Instrumentation total | 8/10 | 10/10 |

This adds qualification, not an API. There is no task delta to native or mock
source, the C ABI, Rust sys or safe ownership implementation, public signatures,
Ada/Python coverage, vendor sources, or hosted stress policy. RUST-IR-044 owns
formal whole-channel sign-off. Results cover the compiled mock on x86-64
Linux/glibc, not a real provider, hardware, device memory, checkout, Squall,
other platforms, or unrestricted concurrent use of public Rust owners.

## Start and inventory reconciliation

Fetched `origin/main` at `dae32c3c2c606d127b092c41a8605d037915d080`, tree
`6f93c942a510b524612f963f59ed14dcccf6949d`, native tree
`c92d7e3d9f960b2aed3a59aa51f573c8a7bdad48`, vendor tree
`47a16b10c1382f84814d63549f1d082c852d1c79`. PR #321 (RUST-IR-042) and
`5f2529b` (RUST-IR-041-R1, PR #317) are ancestors. Development and the main
control used separate worktrees. Open PR #322 changes Python Scheduling, not
the Rust Instrumentation tests or example. MEL-COVERAGE-001 (#320) was still
unmerged; the current reviewed IR binding inventory is Ada-only. Do not import
the unmerged inventory or change Ada classifications. When reconciling #320,
attach the evidence in this document to exactly these two Rust Instrumentation
inherited rows in `docs/coverage/rust/ir.json` and regenerate its reports:

- `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

PR #320 head `02e4107f` has both rows `unverified` / `not_established`;
after integration use its Scheduling row shape with `complete` /
`mock_profile`, the Instrumentation owner and the test/example below. Its
separate communications row also needs the already-merged RUST-IR-042
evidence; this task does not reclassify that operation.

Pinned upstream and selected vendored inputs:

| Component | Upstream commit (see [provenance](upstream-provenance.md)) | Vendored subtree |
| --- | --- | --- |
| IR MEL | `8d9224519f12b44e0b28815755c56a32a28d24a0` (upstream tree `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) | `45f8f54b5e68d9dc1cbfcdb5c619213b68b7962d` |
| Common MEL | `f6908437d8fd2f7fb69896f9eb9cfd272d10c439` | `fe825231beda39fbc6e0cf410b657278968171c1` |
| AMS Math | `00be45190f0e47d268cece8b8c2f8fb58b5418d2` | `4eeefc471466c18dea68718e492335ffaa5d528a` |
| RF MEL | `762ce84c5555dd0f3ea66f36b321fecf8839b89f` | `b21e0092b57745a87b8a0ed03c1103910957e52e` |
| AMS VITA | `8e12a4cd7ac8ea8776d40b9d0b22fc4a22adaad8` | `9d0ecd310dcb28814368a406087d733e0ddbe5dd` |
| Boost 1.83.0 | `564e2ac16907019696cdaba8a93e3588ec596062` | `9ad34c8747cc54e5dd38a34c3e245b6a0ab0a57d` |

## Source trace and existing contract

1. Pinned [`Channel.h`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L47-L54)
   declares `Return registerBuffer(std::shared_ptr<Buffer>)` and
   `Return unregisterBuffer(std::shared_ptr<Buffer>)`.
   [`InstrumentationChannel`](../native/vendor/ir-mel/include/irmel/library/instrumentation/InstrumentationChannel.h#L17-L23)
   virtually inherits `Channel`; it does not redeclare either operation.
2. [`InstrumentationChannel::channel_view`](../rust/ams-mel-ir/src/ir_instrumentation.rs#L143-L150)
   uses `ams_mel_ir_channel_from_instrumentation`. The weak common-channel
   adapter in [`ir_instrumentation.cpp`](../native/src/ir_instrumentation.cpp)
   locks the original family state only for the call. Its Buffer adapter
   selects `Lifecycle::Attached` and the attachment's `application_buffers`.
3. [`buffer_registration`](../native/src/internal/channel_buffer_registration.hpp)
   checks exact native Session and attachment identity, marks the operation
   and ownership obligation under the lifecycle and Buffer locks, and calls
   the provider unlocked with the original shared descriptor. It drops its
   temporary channel reference before making terminal Close eligible again.
   [`ir_buffer.cpp`](../native/src/ir_buffer.cpp) controls access/Close and the
   Instrumentation adapter reconciles after logical removal and actual release.
4. The C11 declarations in [`abi.h`](../native/include/ams_mel/abi.h#L2600-L2617)
   and exports in [`common_channel_requests.cpp`](../native/src/common_channel_requests.cpp#L340-L375)
   are `ams_mel_ir_channel_register_buffer` and
   `ams_mel_ir_channel_unregister_buffer`. They start the Return slot at
   `UINT32_MAX` (no Return obtained). The test does not infer dispatch from a
   diagnostic or error status; it counts mock entries separately.
5. [`ams-mel-sys`](../rust/ams-mel-sys/src/lib.rs#L4916-L4931) already declares
   both functions. [`ChannelView`](../rust/ams-mel-ir/src/ir_buffer/channel_operations.rs)
   maps the native status, diagnostic and numeric Return independently.
   [`Session::open_host_buffer`, `HostBuffer`, `BufferInfo`, `BufferFlag`](../rust/ams-mel-ir/src/ir_buffer.rs)
   supply the application-owned allocation and copy access. The
   [`ams_mel` re-exports](../rust/ams-mel/src/lib.rs) are the same `ams_mel_ir`
   types; the integration test and the standalone example exercise both paths.

Register and Unregister require Attached (before Enable or after a successful
standalone Disable). Distinct Sessions with identical configuration are not
the same Session. A peer weak view of the original attachment can remove an
association; another attachment on the same Session cannot. Explicit Close
refusal neither consumes the owner nor stops queue admission. A known
successful registration permits Enable; standalone Disable preserves it.

| Failure class (both operations) | Rust kind | Native status | Raw provider Return |
| --- | --- | --- | --- |
| Closed Rust Buffer or view | `ProviderFailed` | `None` | `None` |
| Native pre-dispatch refusal | `ProviderFailed` | `PROVIDER_FAILED` | `None` |
| Fail / NotSupported / NotImplemented / BadPointer | `ProviderFailed` | `PROVIDER_FAILED` | exact named constant |
| Unknown fixture value | `ProviderFailed` | `PROVIDER_FAILED` | `Some(77)` |
| Provider exception | `ProviderException` | `PROVIDER_EXCEPTION` | `None` |

The native diagnostic is `Buffer registration unavailable or ownership unresolved`
for both local native refusal and provider failure, including an exception; it
does not expose provider exception text. Checked Rust-local diagnostics identify
the closed wrapper. No unpublished Return is reported as Success or synthesized.

A provider-entered Register can leave an obligation even on failure with no
additional provider reference. Neither duplicate Register nor another attachment
can clear it. A failed Unregister preserves the obligation. Only explicit
Unregister on the original eligible attachment can progress it; there is no
automatic retry. Logical success is not necessarily physical release. In the
retaining fixture, repeat Unregister is refused without dispatch; bytes, flags,
properties, Buffer Close, channel Enable and Close stay protected. Provider
release alone does not reconcile the channel's obligation; the next eligible
Buffer access or Buffer Close does. Neither operation forces provider release.
With failed Enable or Disable and an outstanding registration, no speculative
cleanup, retry, takeover or silently consumed terminal Close is permitted.

## Qualification design

The [27 isolated Rust scenarios](../rust/ams-mel/tests/ir_instrumentation/buffer_registration.rs)
reuse [Scheduling RUST-IR-036](rust-ir-036-scheduling-buffer-registration.md)
and [RUST-IR-037](rust-ir-037-scheduling-completeness.md), the native C11
[`test_channel_buffer_registration`](../native/tests/test_channel_buffer_registration.c),
[IRMEL-ADA-037](irmel-ada-037-instrumentation-buffer-registration.md), and the
[Disable](rust-ir-041-instrumentation-disable.md) and
[comms metadata](rust-ir-042-instrumentation-comms-metadata.md) fixtures.

- The mock checks provider size 16, signed context −20, the object reached
  through its original weak Buffer reference, and the original storage address.
  The safe tests preserve full `BufferInfo`, ordered `Host, Rdma, Host` and independent
  byte patterns for two simultaneous associations. They assert storage and
  property refusal, non-consuming Close for both owner types, and exact dispatch
  counts during local refusal, failure, re-enable and explicit recovery.
- Synchronous Register/Unregister reentry uses a separate view and separate
  Buffers on the submitting thread (one registered, one unregistered), as well
  as the typed owner not borrowed by either outer Buffer operation. For
  transient Enable/Disable, the hook uses only independent view/Buffer owners.
  No non-`Send` owner moves to another thread. Existing C11 tests cover actual
  concurrency through different wrappers, including registration versus
  lifecycle and metadata handoff.
- With typed capacity 1 and communications capacity 2, real Buffer-operation
  fixture callbacks produce typed IDs 21 and 22 and communications pairs
  `(20,1)` and `(20,2)`. The first failed Unregister drops only the new typed
  report; after typed Receive, successful Unregister drops only the incoming
  communications report. Standalone Disable leaves counts and registrations
  intact in that fixture. Refused Close does not halt admission; terminal Close
  drains each FIFO. Saved report copies survive shutdown. Separate cases close
  either observer while failed Unregister still protects storage, with the
  other observer continuing to receive. The retained-reference release cases
  exercise delayed reconciliation separately from the publishing fixture.
- KeepAlive is pending before Register, and CommsTest and level requests are
  admitted before Disable and both Unregister attempts. The tests check zero
  manufactured releases/results, then exactly three mock releases and one
  final-owner notification per family. The last live request prevents detach
  even after Buffer reconciliation and public Session/channel Close.

Retirement follows [NATIVE-QA-003](native-qa-003-production-shutdown-quiescence.md)
and RUST-IR-041-R1. Polls prove pending results only; Wait does not prove worker
retirement and request Close is not cancellation. Test-only pins are released
before the successful public fence. Final owner and unload evidence is asserted
after successful `shutdown(5_000)`, not after a fixed sleep or log notification.
The parent watchdog reaps each fresh executable child before removing its
fixture files. Each permanently retained case instead checks `shutdown(0)` for
`Timeout` and exits that child without DSO exit handlers. Those cases are not
successful retirement or leak-clean results.

## Public example

Build the mock via `make test-native` in the checkout, then run either variant
from the repository root. These commands use the same example source, the same
mock DSO, and no test hooks:

```sh
repo=$PWD
mock=$repo/native/build-tests/test-providers/libmock_ir_provider.so
lib=$repo/native/build-tests/lib  # test facade
# For the production facade, run make native and set lib=$repo/native/build/lib.
AMS_MEL_NATIVE_LIB_DIR="$lib" LD_LIBRARY_PATH="$lib" \
  cargo run --locked --offline --manifest-path rust/Cargo.toml \
  -p ams-mel-ir --example instrumentation_buffer_registration -- "$mock"
```

The [example](../rust/ams-mel-ir/examples/instrumentation_buffer_registration.rs)
forbids unsafe code. It is also run by the isolated Instrumentation suite.

## Local qualification ledger

Fresh, isolated native build directories used GCC/G++ 14.2.0 and Clang/Clang++
19.1.7, CMake 3.31.6, glibc 2.41 and Rust/Cargo 1.98.1. `D` below was
`/tmp/rust-instrumentation-buffer.lNNv5v`. The native inputs were identical to
the recorded main subtree, including mock, headers, symbol map and build
scripts. All native libraries used by the campaign were built locally before
running consumers; none came from another development worktree's mutable
build directory. Separate CMake cache configurations, `ldd` resolutions,
runtime dependency digests and native artifact SHA-256s are recorded in
`$D/artifact-*.txt`, `$D/runtime-dependencies.sha256` and
`$D/native-evidence.sha256` (manifest SHA-256
`85345e85256e15ed78973589dadd673d473844ec928152a5ecdff6c3fee44567`).

Native matrix build: `cmake -S native -B "$B" -DCMAKE_BUILD_TYPE=<Debug|Release>`
with explicit `-DCMAKE_C_COMPILER` and `-DCMAKE_CXX_COMPILER` and
`-DAMS_MEL_BUILD_TESTS=ON`, then `cmake --build "$B" --parallel 4`. Main and
candidate production builds use `Release`, GCC, `AMS_MEL_BUILD_TESTS=OFF` and
`AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`; `AMS_MEL_SHUTDOWN_IR_MOCK` and
`AMS_MEL_SHUTDOWN_RF_MOCK` point to the completed GCC Release test build.

| Command or selector | Actual result |
| --- | --- |
| `ctest --test-dir "$B" --parallel 4 --output-on-failure -R '(^channel_buffer_registration\|^ir_buffer\|instrumentation\|^completion_concurrent_admission)'` | 254/254 on each of GCC Debug, GCC Release, Clang Debug and Clang Release. Includes the Instrumentation native Buffer matrix, lifecycle, request/ownership and metadata controls. |
| `ctest --test-dir "$D/gcc-release" --parallel 4 --output-on-failure --repeat until-fail:20 -R '^(channel_buffer_registration_(instrumentation\|scheduling)_(concurrent\|reentry\|transient)\|channel_disable_instrumentation_.*(close\|concurrent\|handoff)\|comms_metadata_instrumentation_(concurrent\|reentry)\|completion_concurrent_admission)$'` | 12/12 selected tests, 240 successful invocations. |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml -p ams-mel --test ir_instrumentation` | 59 passed, 1 ignored child entry point; all 27 new cases passed. |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace` | Passed; 1,141 passing tests/doctests, 18 ignored, including generic Buffer and registration regressions. |
| Build Instrumentation test with `cargo test --locked --offline --manifest-path rust/Cargo.toml -p ams-mel --test ir_instrumentation --no-run`, then 20 invocations of `timeout 60 "$bin" buffer_registration:: --test-threads=8` | 540/540 new isolated cases, including intentional retention; no retries. |
| `cargo check` and `cargo clippy` with `--locked --offline --manifest-path rust/Cargo.toml --workspace --all-targets`, Clippy with `-- -D warnings`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`; `RUSTDOCFLAGS='-D warnings' cargo doc --locked --offline --no-deps --manifest-path rust/Cargo.toml --workspace` | All exit 0. |
| Clang ASan/UBSan Debug, same expanded native selector minus `(enable-failed\|disable-failed\|deferred-detach\|post-send\|_retained\|^ir_buffer_foundation$)` | 243/243 with leak detection on. Separate leak-disabled selection: 5/5 (both failed Instrumentation lifecycle cases, both Instrumentation deferred-detach cases and mixed `ir_buffer_foundation`). |
| Rust Instrumentation `buffer_registration:: -- --skip intentionally_retained` against Clang ASan/UBSan facade/mock; separately, Rust ASan against GCC Release facade/mock | 25/25 leak-enabled in each profile; 2/2 selected by `buffer_registration::intentionally_retained` separately in each profile with leak detection off. Rust ASan did not rebuild the standard library. |
| `ctest --test-dir "$B" -R '^production_shutdown_' --output-on-failure` | 17/17 on fresh main and candidate production facades. Candidate also 17/17 at 20 repetitions (340 invocations). |
| `cargo run --locked --offline --manifest-path rust/Cargo.toml -p ams-mel-ir --example instrumentation_buffer_registration -- "$mock"` | Exit 0 with test and production facades, same unchanged mock. |
| `python3 -W error -m unittest discover -s python/tests -v` with `PYTHONPATH=python`, `AMS_MEL_NATIVE_LIB` and `AMS_MEL_TEST_PROVIDER_DIR` from the GCC Release test build; `python3 -W error -m compileall -q python/ams_mel` | 1,259/1,259 in both candidate and unchanged-main worktrees; compileall passed. One run per checkout is not a fix or reclassification of the separately tracked intermittent StackedImage KeepAlive SIGABRT. |
| `make check-ir-api-coverage test-policy test-docs-ci`; `python3 scripts/check_final_newlines.py`; `git diff --check`; `sha256sum --check --strict <(grep -E '^[a-f0-9]{64}  ' docs/upstream-files.sha256.md)` | Exit 0; 825 vendor digests. |

Rust used `AMS_MEL_NATIVE_LIB_DIR`, `LD_LIBRARY_PATH` and
`AMS_MEL_TEST_PROVIDER_DIR` from the selected native build, with separate
`CARGO_TARGET_DIR` values. Clang sanitizer compilation used
`-fsanitize=address,undefined -fno-omit-frame-pointer` for C and C++ and
`-fsanitize=address,undefined -shared-libasan` for shared/executable links,
with executable RPATH `$(clang -print-resource-dir)/lib/linux`. The native
sanitizer Rust invocation preloaded the matching Clang ASan runtime via the
Cargo target runner only. Rust ASan used `RUSTC_BOOTSTRAP=1`,
`RUSTFLAGS=-Zsanitizer=address` and `--target x86_64-unknown-linux-gnu`.
Sanitizer executions used `halt_on_error=1`; only the distinct retained
selections used `detect_leaks=0`.

Preserved nonpassing attempts: the first production configure ran before the
required mock DSOs existed (exit 1, no tests). The initial Clang sanitizer
link without the shared sanitizer runtime failed for C tests importing the
instrumented C++ facade (exit 2, unresolved vptr UBSan symbols). An initial
broad native leak-enabled run selected `ir_buffer_foundation` (CTEST exit 8):
the unchanged test explicitly leaves a retained owner in its last case.
A fresh unchanged-main sanitizer control reproduced the same 2,108 bytes in
28 allocations (exit 8). No test or contract was weakened to obtain a pass.

## Production ABI comparison

`nm -D --defined-only --with-symbol-versions`, `readelf -dW` and `readelf -VW`
on both independent production builds report 370 versioned `AMS_MEL_0.1`
exports, including both Buffer operations, unchanged version definitions,
SONAME `libams_mel_c.so.0`, no exported test hooks, and no RPATH/RUNPATH. The
fresh baseline includes the five LOS3D exports merged in #319; the previous
365-export comparison is not used. `cmp` found the facades byte-identical.

| Artifact | SHA-256 |
| --- | --- |
| Main and candidate GCC Release production facade | `87e7a35cc4856883f969a4245a3e2fbedc242a1b7049b186e9a418006a63976f` |
| GCC Release test facade | `bd360663e2e331a266a34bbc5b77d12b5715f8a8c79e2940d1db3281ddedb568` |
| GCC Release IR mock | `fcb83a5f8fad1d2b77063c405ce4ef5b333f03c1c4e4638e19d87db9c920083a` |
| Clang ASan/UBSan facade | `a7df70b2c38717415b22774e5ac903ca2f584c25b9076d7f81a66094429c2af7` |
| Clang ASan/UBSan IR mock | `36a273aa015e2515853d5a6a09c78bf0c2c4847a7c7821636a9c56aa055df830` |

The PR delivery ledger records exact candidate and integration identities,
current-Git documentation qualification, and hosted/review disposition.
