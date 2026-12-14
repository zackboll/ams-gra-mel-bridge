# RUST-IR-042 — Safe Rust Instrumentation inherited ChannelCommsTestRep reception

This qualifies an existing operation against the compiled mock on x86-64
Linux/glibc. There is no production implementation, public Rust signature,
Rust sys, C ABI, Ada, Python, vendor, or hosted workflow change.

| Explicit safe Rust coverage | Before | Qualified |
| --- | ---: | ---: |
| Instrumentation-specific operations | 2/2 | 2/2 |
| Inherited Channel operations | 5/8 | 6/8 |
| Total Instrumentation operations | 7/10 | **8/10** |

The remaining operations are application Buffer registration and
unregistration. The Buffer coexistence check is not full qualification of
either operation. No real provider, hardware, Squall, non-LP64, or TSan claim
is made. The separately tracked Python StackedImage KeepAlive SIGABRT is not
fixed, suppressed, or reclassified.

## Traceability and contract

Pinned IR MEL `8d9224519f12b44e0b28815755c56a32a28d24a0` (upstream tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) declares the required
`Channel::registerMetadataCallback(std::function<void(Channel&, const
ChannelCommsTestRep* const)>)` in `irmel-types/Channel.h:64–68`.
`instrumentation/InstrumentationChannel.h` virtually inherits `Channel`.
`InstrumentationChannel::channel_view()` calls
`ams_mel_ir_channel_from_instrumentation`; the weak adapter in
`native/src/ir_instrumentation.cpp` takes a temporary family claim and records
registration on the typed attachment. `ChannelView::open_comms_metadata`
uses `ams_mel_ir_channel_comms_metadata_open` in
`native/src/common_channel_requests.cpp`. The provider is invoked unlocked;
the fixture can publish before registration returns. `receive`, `counters`
and `close` use the remaining `ams_mel_ir_channel_comms_metadata_*` symbols in
`native/src/channel_comms_metadata.cpp`. The safe types are the same through
`ams_mel_ir` and `ams_mel`; the example and integration tests compile via both.

```rust,ignore
let mut view = instrumentation.channel_view()?;
let mut stream = view.open_comms_metadata(16)?;
let report = stream.receive(1_000)?;
```

The API admits Attached and Enabled, including Attached after successful
standalone Disable. Local zero capacity, native preparation failure, a locally
closed view, and transient/failed/closed/expired targets do not enter the
provider. One actual registration attempt consumes the one-shot across all
views, including partial installation and exceptions. There is no
unregister/re-arm on observer Close. `CommsMetadataOpenError` separates the
diagnostic and `ErrorKind` from any recognized provider Return:

| Case | Error kind | Registration Return |
| --- | --- | --- |
| Provider refusal | `ProviderFailed` | `NotSupported` |
| Failure / partial installation | `ProviderFailed` | `Fail` |
| Provider unsupported operation/pointer | `ProviderFailed` | `NotImplemented` / `BadPointer` respectively |
| Unknown provider value (77) | `ProviderFailed` | `None` |
| Exception after partial installation | `ProviderException` | `None` |
| Zero / impossible capacity | `InvalidArgument` / `InternalError` | `None` |
| Closed, expired, transient, failed, or duplicate | `ProviderFailed` | `None` |

`getCommandID()` and `getRequestID()` map to `command_id` and `request_id`
in `ams_mel_ir_channel_comms_test_report_v1` (`uint32_t`) and owned
`CommsTestReport` (`u32`). Both fields preserve zero, high bits, maximum,
duplicates and FIFO order. There is no channel ID, timestamp, deduplication,
or request correlation. The bounded queue drops the incoming valid report;
a full queue still diagnoses null callbacks as malformed. Every non-null ID
pair is structurally valid. Counters are separate saturating `u64` values for
callback observations, drops, and malformed payloads; reads do not reset
them. Inactive callbacks can still increase the observed count and null
count, without enqueuing or reading an inactive non-null payload. A zero
timeout polls; a finite timeout bounds the wait and cancels nothing. Existing
native saturation/inaccessible-payload controls and private Rust full-width
copy/close controls are reused, not exposed through new hooks.

## Coexistence, teardown and ownership

- Each observer has its own registration, capacity, counters, and drop
  decisions. The tests fill only the one-slot common queue on Disable and
  then only the two-slot typed queue on re-enable. Both dismissal orders and
  weak-view Close are checked with live survivors and terminal draining.
- Every queued report comes from the compiled provider. Held KeepAlive,
  CommsTest, and level futures stay pending through provider publications,
  even with matching identifiers. Future release, cached Wait, and observer
  Close add no reports. The two-wave case checks two provider calls and two
  consumed result scopes per family, six controlled promise releases, and
  final-owner counts 2/2/3 (the third level input was locally rejected).
- Attached → Enabled → Disabled/Attached → Enabled → Close retains one
  attachment, two registrations, both queues and counters, and admitted
  requests through Disable. New level commands require explicit re-enable;
  common requests may be admitted while Attached. **Standalone Disable is
  not callback quiescence.**
- Terminal Close stops admission before provider cleanup; queued values drain
  before `StreamStopped` or `ProviderFailed`. A request without an observer
  still defers detach. Synchronous failed detach retains a typed retry owner;
  explicit retry may repeat a Close-only Disable but does not clear failed
  observers. Sticky standalone Disable failure is reported without another
  Disable, and can consume the owner on detach. Failed deferred detach leaves
  no retry owner and retains the graph. Expired weak views do not invoke the
  provider. Owned values survive physical provider teardown.
- The Buffer fixture publishes actual register/unregister notifications while
  storage protection, refusal of terminal Close with an outstanding
  registration, and explicit reconciliation remain intact.

Each irreversible shutdown scenario runs in a fresh process under the existing
25-second watchdog. There are no fixed sleeps used as retirement evidence and
no environment changes with active workers. Successful public shutdown is
required after owners and test loader pins are released, and before final
retirement checks and fixture cleanup. Wait completion, Request Close, and
final-owner notification do not establish worker exit or physical unload.
The intentional-retention child checks an unsatisfied shutdown fence and
exits without DSO exit handlers; its parent removes the fixture only after
reaping it. Timeout is not retirement. See
[NATIVE-QA-003](native-qa-003-production-shutdown-quiescence.md).

## Public example

After `make test-native`, from the repository root:

```sh
AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
LD_LIBRARY_PATH="$PWD/native/build-tests/lib" \
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example instrumentation_comms_metadata -- \
  "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The [example](../rust/ams-mel-ir/examples/instrumentation_comms_metadata.rs)
forbids unsafe code. It uses both observers and all three request families,
cycles Disable/re-enable, drains after terminal Close, and requires successful
shutdown. It is also run by the Rust integration suite. The standalone binary
was run with the same Release mock against both test and production facades.

## Source and artifact identity

- Fresh `origin/main`: `eade866aaf90fadd47d5c6ee6db118eda83b7fe8`, tree
  `a5b774e7eb45af0f92e846afdba14bac8c3265cc`. Includes [#302](https://github.com/zackboll/ams-gra-mel-bridge/pull/302),
  [#314](https://github.com/zackboll/ams-gra-mel-bridge/pull/314), and
  [#317](https://github.com/zackboll/ams-gra-mel-bridge/pull/317), including R1
  `5f2529bbaf1821eb86f722113a56f4280ebf75ec` (isolated TrackDataUpdate cases
  and public fence). Reference patterns also come from
  [RUST-IR-035](rust-ir-035-scheduling-comms-metadata.md),
  [RUST-IR-041](rust-ir-041-instrumentation-disable.md), and
  [IRMEL-ADA-036](irmel-ada-036-instrumentation-comms-metadata.md).
- Compiled Rust source: `9cf31fbd04a05c7a71488775e214496aad53c5ca`, tree
  `e340b6e0539a284b8eb380b189178238ec662bb5`. Native subtree
  `f30acb09fd4b306af09c98afa54eb3db093ef515`, vendor subtree
  `47a16b10c1382f84814d63549f1d082c852d1c79`, and vendored IR subtree
  `45f8f54b5e68d9dc1cbfcdb5c619213b68b7962d` match main.
- #319 has shared native/sys edits for LOS3D, not this patch. #320 proposes
  a Rust coverage inventory and lists this exact operation as unverified;
  that proposed inventory is not on this base and needs reconciliation if it
  lands. The current authoritative Ada inventory and its generated reports
  have no delta.

Fresh isolated CMake/Ninja builds used GCC 14.2.0 and Clang 19.1.7. No earlier
qualification binaries or mutable build directories were reused. The local
ledger at `/home/zboll/git/ams-rust-ir-042-qualification` contains traced
commands, exit files, compile command hashes, cache provenance, resolved
dependencies, and SHA-256 fingerprints. Key SHA-256 values:

| Artifact | SHA-256 |
| --- | --- |
| GCC Debug test facade | `b27fa4183dfb4d1a6767a6c784d93435b0597ae67c9aadea0e48c2a0c086b308` |
| GCC Debug IR mock | `5e81160eff4967ab97414e42a311d17084fce3c429636a180ad5361d15913ed4` |
| GCC Release test facade | `16242f0cdf7ae1197671c85c2600394c85e43fccaf53dc751fd2de0814f7f4f1` |
| GCC Release IR mock | `0a70a855d54d546ddc409e1199e428d771a57f25b4d0349a1e3dd3379bd5fb37` |
| Clang ASan/UBSan test facade | `fb6e98d82169204e7d9126795defcc7108fbe1b34843502389940730faf84575` |
| Clang ASan/UBSan IR mock | `18d76a8740563d70ec70249079e02b5e21b2fe497683aa3dfb32a4f450f85c1d` |
| GCC Release public example | `64f3d52d14e34ae28fd7adc14a5ddc4efdbfb6a4cbeebbb0a1decccab9992874` |
| GCC Release production (main and candidate) | `4ae204dda7eba1f12bad1d20c02027c239e9828d95e59e726e1fbe37772cede7` |

Production builds (`AMS_MEL_BUILD_TESTS=OFF`) compare byte-identical with
`cmp`. `nm -D --defined-only` yields **365** function exports with
`@@AMS_MEL_0.1`, matching `native/src/exports.map`. Sorted `nm` type and
versioned name inventory (including the version node) SHA-256:
`1493f3e769d047fb164802db76fd43d41d5aa62add7c6a88a01b7d2c660cd257`.
`readelf -dW` and `readelf -VW` agree on SONAME `libams_mel_c.so.0` and the
base and `AMS_MEL_0.1` definitions; no RPATH/RUNPATH or exported test hooks.

## Local qualification ledger

`B` denotes the applicable isolated build directory. Test builds configured
with `CC=<gcc|clang> CXX=<g++|clang++> cmake -G Ninja -S native -B "$B"
-DCMAKE_BUILD_TYPE=<Debug|Release> -DAMS_MEL_BUILD_TESTS=ON
-DCMAKE_EXPORT_COMPILE_COMMANDS=ON` and `cmake --build "$B" --parallel 4`
for `test_channel_comms_metadata`, `test_channel_disable_instrumentation`,
`test_ir_instrumentation`, `test_common_channel_instrumentation_track`, and
`mock_rf_provider`; GCC Debug built all targets with `--parallel 6`.
Production additionally used `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON` and
`AMS_MEL_SHUTDOWN_IR_MOCK`/`AMS_MEL_SHUTDOWN_RF_MOCK` pointing at the separate
GCC Release test providers. Cargo commands used `--locked --manifest-path
rust/Cargo.toml` and profile-specific `AMS_MEL_NATIVE_LIB_DIR`,
`AMS_MEL_TEST_PROVIDER_DIR` and `CARGO_TARGET_DIR`.

| Command / selection | Result |
| --- | --- |
| `ctest --test-dir "$B" --parallel 4 --no-tests=error --output-on-failure -R '^(comms_metadata_instrumentation_\|channel_disable_instrumentation_\|ir_instrumentation\|common_instrumentation_)'` | 82/82 each in GCC and Clang Debug/Release (including the 23 common communications registrations). |
| GCC Debug `ctest --test-dir "$B" --parallel 4 --output-on-failure` | 1,357/1,357, exit 0. |
| Same native selector, Clang ASan/UBSan with `-E '(retained\|deferred-detach\|post-send\|post_send)'` | 80/80 with `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` and `UBSAN_OPTIONS=halt_on_error=1`. The two excluded Instrumentation deferred-detach cases passed separately with `detect_leaks=0`, not as leak-clean runs. |
| `cargo test -p ams-mel --test ir_instrumentation comms_metadata::` | 9 groups / 21 subprocess scenarios on each of the four facades (GCC Debug via workspace). |
| Same Cargo selector with `-- --skip intentionally_retained_deferred_detach` | 8 groups each, leak-enabled with Clang ASan/UBSan facade and separately Rust ASan plus GCC Release facade. The retained group passed in separately selected, leak-disabled processes in each configuration. |
| `ctest --test-dir "$B" --parallel 4 --repeat until-fail:20 --no-tests=error --output-on-failure` on the five common reentry/async/concurrent/saturation/owner-first and four typed lifecycle handoff controls | 180 executions, Clang Debug. |
| Instrumentation test binary `comms_metadata:: --skip intentionally_retained_deferred_detach`, 20 runs | 160 group executions, GCC Release facade. Hosted `FULL_STRESS` and `until-fail:50` unchanged. |
| `cargo test --workspace`; `cargo test -p ams-mel-ir --lib ir_comms_metadata::tests` | 1,120 passed, 19 ignored in the workspace; seven common wrapper controls passed separately. |
| `cargo check --workspace --all-targets`; `cargo clippy --workspace --all-targets -- -D warnings`; `cargo fmt --all -- --check`; `RUSTDOCFLAGS='-D warnings' cargo doc --workspace --no-deps` | All exit 0, Rust 1.98.1. |
| `cargo build --release -p ams-mel-ir --example instrumentation_comms_metadata` and run the binary with each Release DSO selected via `LD_LIBRARY_PATH` | Exit 0 for both; actual paths verified by `ldd`. |
| Production `ctest --test-dir "$B" --parallel 4 -R '^production_shutdown_' --no-tests=error --output-on-failure` | 13/13, exit 0. |
| `PYTHONPATH="$PWD/python" python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel` (GCC Debug test DSO/mock via environment) | 1,258 tests, exit 0; compileall exit 0. |
| `make test-policy`; `make check-ir-api-coverage`; `make check-ada-docs-changed`; `python3 scripts/check_doc_source_integrity.py` | Exit 0 each; 342 policy tests, 100 coverage controls, no public Ada delta, 825 pinned vendor files and eight workflow controls. |
| `make test-docs-ci` | Exit 0. |

Clang sanitizer flags: `-fsanitize=address,undefined -fno-omit-frame-pointer`
for C/C++, `-fsanitize=address,undefined -shared-libasan` for linking; the C
test executables also receive an RPATH to `$(clang -print-resource-dir)/lib/linux`.
Rust using that native profile preloads the matching Clang ASan runtime only
in the Cargo test runner, not in Cargo/rustc. Rust ASan uses
`RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address` and
`--target x86_64-unknown-linux-gnu`; the standard library was not rebuilt.

Initial results are preserved, not counted as passes. The first focused Rust
run (8/9, exit 101) expected one Disable after a synchronous detach retry;
the existing Close-only path correctly invokes it twice in that fixture. The
first workspace run (exit 101) found the new child prefix also matched the
old `comms-*` child cases; the namespace now uses `comms-metadata-*`. The
first Clang-instrumented Rust invocations preloaded ASan into the host
compiler and stalled at `rustc -vV`; both were terminated (Cargo exit 101).
The corrected test-only runner completed without exemptions.

An unchanged-main Python run with the same GCC Debug artifacts also passed
1,258 tests. On unchanged main, 24 focused attempts of `python3 -W error -m
unittest discover -s python/tests -p test_ir_stacked_foundation.py -k
test_stacked_keepalive_throw -v`, in independent processes (`xargs -P4`, GCC
Release artifacts), passed four times and failed 20 times with the child
return code `-6` (SIGABRT). This confirms the separately tracked failure on
this base despite the passing full Python runs; it is not a rate comparison.

Exact delivered HEAD/tree, the pinned current-Git documentation result,
hosted CI and independent review are tracked separately on the PR.
