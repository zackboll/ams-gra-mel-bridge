# RUST-IR-035 — Safe Rust Scheduling inherited ChannelCommsTestRep reception

This qualifies an **existing** safe Rust API. Scheduling-specific coverage
stays **11/11**. Using the [19-operation consumer audit](irmel-ada-034-scheduling-completeness.md#traceability-19-consumer-operations),
explicit safe Rust qualification moves from **16/19 to 17/19** (inherited
**5/8 to 6/8**). This does not qualify the remaining Buffer registration and
unregistration operations or claim whole-channel completeness. The native and
Ada inventories, Rust declarations and implementation, and mock are unchanged.

## Existing API and lifecycle

```rust,ignore
let mut view = scheduling.channel_view()?;
let mut stream = view.open_comms_metadata(16)?;
let report = stream.receive(1_000)?;
```

The weak `ChannelView` accepts registration while Scheduling is Attached or
Enabled. The existing `CommsMetadataStream` supports `is_open`, `receive`,
`counters` and `close`; it uses `CommsMetadataOpenError` to report an `Error`
separately from the recognized provider `CommandReturn`, if published. A real
provider attempt consumes the one-shot on the typed owner, including refusal,
partial installation and exceptions. Local argument rejection and native
preparation failure do not consume it. A second weak view does not get a
second attempt. C2 still uses its dedicated receiver and registration path.

| Pinned getter | Native and Rust field | Representation |
| --- | --- | --- |
| `getCommandID()` | `command_id` | `uint32_t` / `u32` |
| `getRequestID()` | `request_id` | `uint32_t` / `u32` |

The four existing `ams_mel_ir_channel_comms_metadata_{open,receive,get_counters,close}`
operations are unchanged. Receive copies an owned `CommsTestReport` directly;
there is no event owner or view. The two IDs retain all bits and are neither
sorted nor deduplicated. The receiving stream identifies the channel; the
report does not carry a channel ID or timestamp. The native bounded FIFO
drops the incoming valid report when full and independently counts callback
observations, queue-full drops, and malformed/null payloads. Counters are
saturating `u64`; zero timeout polls and finite timeout only bounds the wait.

No Rust callback or routing is involved. Direct and C2-routed reports in the
tests come from the mock provider, not from completing or observing a future.
Closing either observer does not cancel an admitted request. Closing a weak
view does not affect its receivers; closing a receiver neither unregisters
the provider callback nor disables or detaches the channel. Standalone Disable
and explicit re-enable preserve the seven registrations and their independent
queues and counters; Disable is **not** callback quiescence. Terminal typed
Close stops admission, preserves queued reports for drain, and allows
`StreamStopped` or the published cleanup failure after drain. Pending native
claims can defer detach; a failed deferred detach retains the graph rather
than unloading code still potentially in use.

The [public-only example](../rust/ams-mel-ir/examples/scheduling_comms_metadata.rs)
uses the existing `common-meta-sync` fixture. After `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_comms_metadata
```

## Evidence and scope

The completed read-only preflight used `b35670987045cbb95c66083474835dbfce0e2b4e`.
After #299 merged, the isolated branch started at fetched `origin/main`
`969b124ae6531b30b5b05cd4974fb7df720519dd` (tree
`79320333c3da889c9a1516fa4f27793d0eac6626`). Open #295, #300 and #301
did not change this task's files. The qualified Rust source commit is
`cec79e9e805a842758fc14b9f8c80b096980bdab` (tree
`bd88b2c3483ba3c8c18bd551b58778e652d706dd`); the PR identifies its delivered HEAD.

The preflight counted, but did not run, the following **29** CTest cases.
The inventory was verified again on each reused build before execution:

- `comms_metadata_scheduling_`: `parity`, `sync`, `refuse`, `fail`,
  `partial`, `throw`, `null`, `overflow`, `future-only`, `held`, `async`,
  `async-typed`, `reentry`, `saturation`, `register-reentry`, `disable-fail`,
  `detach-fail`, `enabled`, `expired`, `concurrent`, `owner-first`,
  `not-implemented`, `bad-pointer`, `unknown`, `scheduling-pending`,
  `scheduling-deferred-detach`, `scheduling-sticky-disable`.
- `comms_metadata_common-meta-scheduling-seven` and
  `comms_metadata_common-meta-scheduling-seven-close-common`.

The 17 new subprocess scenarios use safe channel, stream and request APIs.
Only test controls use the established loader/reentry and completion hooks;
no Rust owner crosses a thread boundary, no environment is mutated while
workers run, and final-owner notifications rather than Wait alone establish
retirement. The existing C guarded-payload cases cover in-flight callback
admission; the existing private Rust ownership and full-width/saturation
counter tests are reused, not duplicated. The two coexistence cases use
capacities 1, 2 and 3, close either the common stream or ScanPerformance, and
drain each surviving stream after terminal Close and provider unload.

### Provenance and ABI

For each reused build, the clean native source tree matched current main and
the feature (`fdfa5863b1b50fad835646a84e04a3709b9ac181`). The checks compared
facade/mock SHA-256 values to the RUST-IR-034 record, checked the CMake build
type/test option, compiler IDs and versions, effective Ninja commands and
resolved dependencies, and verified ASan/UBSan instrumentation only on the
sanitizer profile. The two C test executables resolved their corresponding
facade; their hashes and inventories were logged. No previous build was
reconfigured or rebuilt by the focused campaigns.

**Production ABI delta: zero.** The tests-off Release DSOs from RUST-IR-032,
also verified in RUST-IR-034, are byte-identical; both have **362** versioned
`AMS_MEL_0.1` exports, no test hooks, and SONAME `libams_mel_c.so.0`. DSO
SHA-256: `19592e113c8cd02a612c403d35e2860597d9b0d5f3df8dbe658808c9486d3090`.
Sorted export type/name/version SHA-256:
`994bfe62df711d0baee8e80345774a21900f39e916eee9516c55f7500ab46b9c`.
There is no native/header/sys diff and no separate Release rebuild for ABI
comparison. The repository isolation gate uses its own Debug trees.

### Local qualification

Runner commands, exit records, inventories and artifact fingerprints are in
`/home/zboll/git/ams-rust-ir-035-evidence/`.

| Command or selection | Result |
| --- | --- |
| `ctest --test-dir <build> -R '^comms_metadata_scheduling_\|^comms_metadata_common-meta-scheduling-seven' --no-tests=error --output-on-failure` | **29/29** each on GCC 14.2 and Clang 19.1, Debug and Release. |
| Same CTest selector, Clang ASan/UBSan (`halt_on_error=1`) | **29/29**; **28/28** separately with leak checking enabled, excluding the intentional deferred-detach retention case. |
| GCC Debug related Scheduling Disable, metadata coexistence and Buffer-obligation selectors | **45/45**. |
| Clang Debug `ctest --repeat until-fail:10`, seven lifecycle/callback cases | **70/70** executions. |
| `cargo test --locked -p ams-mel --test ir_scheduling comms_metadata::`, GCC/Clang Debug and Release | **17/17** new cases per profile; **170/170** repeated executions on GCC Release. |
| Same Rust selection with the instrumented Clang native facade/mock, and separately with Rust ASan and the GCC Release facade/mock | **17/17** each. With Rust ASan leak checking on, **16/16** non-retaining cases and the public example passed. |
| `cargo test --locked --workspace`, GCC Debug | **1,027 passed, 17 ignored** on recheck, including **251** Scheduling integration tests, **18** common communications integration tests and **8** private common metadata tests. Initial separate C2 failure below. |
| `cargo check --locked --workspace --all-targets`, all-target Clippy with `-D warnings`, `cargo fmt --all -- --check`, `cargo doc --locked --no-deps` | Passed. Rustdoc denied warnings, including missing docs for the safe crates. |
| `cargo run --locked -p ams-mel-ir --example scheduling_comms_metadata` | Passed with both test and production facades, using the same mock. |
| `make test-policy check-ir-api-coverage` | Passed, including **96/96** coverage controls. |
| Source integrity, final newlines and `git diff --check` | Passed; integrity checked 825 vendor files and eight workflows. |

Qualification uses the x86-64 Linux mock only. No real-provider, Squall,
hardware, TSan or non-LP64 claim is made. No full native sanitizer rerun was
needed. The six existing native sanitizer findings and RF timeout,
intermittent Python KeepAlive/CameraProtect and Ada `bad_function_call`, and
the Ada calibration admission failure remain tracked separately in
[RUST-IR-033](rust-ir-033-scheduling-scan-performance.md) and
[RUST-IR-034](rust-ir-034-scheduling-disable.md). No suppression, fixture change
or production workaround was introduced.

The first workspace run failed the existing `common_channel` test
`multiple_c2_views_are_independent_and_weak`: prior request retirement appended
test-only lines after the unload snapshot, violating its assertion that expired
view operations append exactly two lines. This does not establish a provider
call from an expired view. On unchanged `969b124` with the same GCC Debug
facade and mock, the same test failed an adjacent teardown log-suffix assertion
**3/64** times in the common-channel suite and **1/48** times in isolation. A
CPU-affinity run hit the subsequent View Close log assertion **1/96** times,
again because retirement appended lines. The exact original assertion was not
reproduced on baseline. The workspace recheck passed; the first run is not
counted as a pass and no C2 test or implementation changed.

An initial pinned `make docs` run reached site generation but rejected the
untracked task report at its clean-source verification step. That run is not
counted as a pass. Final `make check` and pinned publication results tied to the
delivery source are recorded in the PR.
