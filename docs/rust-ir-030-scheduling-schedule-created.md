# RUST-IR-030 — Safe Rust Scheduling SchedCreatedRep metadata reception

`SchedulingChannel::open_schedule_created(queue_capacity)` explicitly registers
the upstream `SchedCreatedRep` callback through the [existing native ABI](irmel-ada-027-sched-created-metadata.md).
It returns a `ScheduleCreatedStream` with `is_open`, `receive(timeout_ms)`,
`counters` and `close`. Both `ams_mel_ir` and `ams_mel` export the same concrete
`ActivityRecord`, `SchedCreatedRep`, `ScheduleCreatedStream`,
`ScheduleCreatedCounters` and `ScheduleCreatedOpenError` types.

Scheduling-specific safe Rust coverage is **7/11 → 8/11**. The three remaining
metadata families are `UpdateTrackListResponse`, `TaskEvents` and
`ScanPerformanceReport`. No native source, raw sys binding, vendor, Ada, Python,
historical coverage prose or authoritative Ada classification changes.

## Fields and owned conversion

| Upstream getter | Rust field |
| --- | --- |
| `SchedCreatedRep::getCommandID()` | `command_id: u32` |
| `getScanId()` | `scan_id: u32` |
| `getEstDuration().count()` | `estimated_duration_ns: i64` |
| `getActivityCount()` | `activity_count: u32` |
| `getActivity()` | `activities: Vec<ActivityRecord>` |
| `ActivityRecord::getActivityId()` | `activity_id: u32` |
| `getTaskId()` | `task_id: TaskKind` |
| `getTrackId()` | `track_id: i32` |
| `getPosition()` | `position: RangeAzimuthElevation` |
| `getDuration().count()` | `duration_ns: i64` |

`activity_count` and `activities.len()` are independent. Neither determines the
other, and there is no 255-entry limit. Order, duplicates, full-width IDs and
signed extrema are preserved. The existing `RangeAzimuthElevation` carries
range, azimuth, elevation and range rate without arithmetic, so signed zeros,
subnormals, infinities and NaN payloads retain their binary64 bits. The existing
`TaskKind` recognizes all 17 published alternatives, including the reserved
ones; `NumTaskTypes` (17) and unknown discriminators are not tasks.

The shared Scheduling event guard owns the native event throughout conversion.
`checked_span` rejects a null or misaligned nonempty span or an unrepresentable
byte extent before forming a slice. Backing storage and provenance for a
structurally valid span are the native facade's contract. `copy_mapped` uses a
fallible reservation and checked per-element conversion. A bad view gives
`ProtocolInconsistency`; Rust vector allocation failure gives `InternalError`.
Both reject the complete report, release the event once and leave native
callback counters unchanged. Successful reports contain no native pointers or
borrows and are usable after the event, stream, parents and provider DSO are gone.

## Registration, queue and teardown

- Registration is opt-in on Attached or Enabled channels and supports
  synchronous delivery. Zero capacity fails locally; a provider attempt
  consumes the one shot, including refusal or exception. The open error
  exposes the native/safe `Error` and the actual recognized provider Return
  separately. Unpublished or unknown Returns are `None`. No retry or inferred
  Return is used. Failed Open with an unexpected owner gets one cleanup attempt.
- Capacity limits **the number of reports, not total activity-vector bytes**.
  The native FIFO drops valid incoming reports when full, never evicts older
  entries, and still classifies invalid nested tasks as malformed. A failed
  native snapshot rejects one complete report. The three `u64` counters
  saturate natively and readings do not reset them. `events_received` counts
  callback invocations, not successful receives.
- The stream is unique, neither `Send`, `Sync`, `Clone` nor `Copy`; it borrows
  neither Scheduling nor Session. `is_open` is local handle ownership, not
  delivery status. `receive(0)` polls. Stream Close discards unread reports
  without unregistering or promising callback quiescence. Ownership is cleared
  before release; Close and Drop never retry an uncertain stream/event release.
- Scheduling Close stops admission; queued reports drain before `StreamStopped`
  or `ProviderFailed` after failed cleanup. Stream counters remain readable.
  Native provider retention and drainage of admitted provider payload reads
  are unchanged. A direct failed detach retains the typed channel for retry;
  a failed deferred detach conservatively retains the native graph and DSO.
- ExecuteTaskAck, TaskExecutingRep and SchedCreatedRep have separate one-shots,
  queues, counters and consumer closure. Receiving a report does not correlate
  identifiers with requests or complete or cancel work. This adds no scheduling
  logic and is not evidence of successful scheduling or execution.

## Example

From the repository root after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_schedule_created
```

The public-only example uses `sched-created-sync`, with no Enable or request.
It prints the native counters and prints scalar count `0` and copied vector
length `300` from the retained report after every native owner closes.

## Verification scope

Four private tests cover full conversion, invalid tasks at first, middle and
last positions, null/misaligned/oversized spans and actual fallible allocation
failure. Each goes through `receive_owned` with a live scripted event and
asserts exactly one release. Shared hostile-output tests from RUST-IR-028 remain
unchanged. Twelve compiled-mock subprocess scenarios cover all fields and
all seventeen task alternatives, 0/1/300 entries, IEEE bit patterns, FIFO and
malformed-while-full accounting, native allocation recovery, registration
outcomes and one-shots, three-family coexistence, parent-first closure and
provider unload, direct detach retry and deferred completion with a matching-ID
CommsTest request. Deterministic fixture hooks and completion notifications
order teardown; no concurrent environment changes are used. Existing CTest
cases cover native counter saturation, blocked Receive, and concurrent payload
copy/teardown, which this suite does not duplicate. Four compile-fail ownership
doctests and a concrete crate-boundary identity test cover the public API.

Qualification uses the compiled mock on Linux x86-64 only. No real provider,
Squall, hardware, general callback quiescence, or non-LP64 target is qualified.

## Source identities and production ABI

- Starting `origin/main` and prerequisite PR #289 merge:
  `f35c584061b9f92ecb52bc6b3825f029d5666121` (tree
  `6ee404285a7f5383b45041aa7cb221a17e4f0e76`). The only open PR found at
  kickoff, #290, touched Python and its own documentation/test tooling, not
  this feature's files.
- Qualified Rust tree: `92481a2f11c4adea8cadb515035215c02e31ec13` at
  `175405f986a93a9afe5e1741d9a1a58dd8d38dfa`. Native tree (unchanged):
  `d30ef5e91984f74f04cd079425712f3f635df0ac`.
- Independent GCC 14.2 Release runs with `AMS_MEL_BUILD_TESTS=OFF` gave
  byte-identical production DSOs (SHA-256
  `841ad070d5cbfcfe1939face11c0323045f615d5f91ca1023f624562397157b3`).
  `readelf --dyn-syms --wide` confirmed 362 exports at `AMS_MEL_0.1`, no
  test exports, and no symbol inventory delta. Both SONAMEs are
  `libams_mel_c.so.0`. Production ABI delta: **zero**.

The local evidence directory is `/home/zboll/git/ams-rust-ir-030-evidence/`.
It contains build identities, stage exit codes, logs, runners and ABI inventories.
GCC 14.2, Clang 19.1.7 and Rust 1.98.1 were used. The prior task's native
artifacts had a different source tree; new builds were reused across the tests
that shared their toolchain and instrumentation. Alire stages with native build
actions are serialized after test users of the same tree.

## Local qualification

| Gate | Result |
| --- | --- |
| GCC Release, Clang Debug and Clang Release | Per configuration: 14/14 SchedCreatedRep CTest cases, 297/297 Scheduling CTest cases, 54 private and 176 compiled-mock Scheduling Rust tests, and the raw `scheduling_schedule_created_abi` test passed. Each focused Rust suite has one ignored subprocess entry point. |
| CTest inventory | The requested `^ir_scheduling_schedule_created_` regex matches zero existing test names. The 14 cases, including the strict C11 layout probe, are registered as `^ir_scheduling_created_`; qualification uses that actual prefix. |
| Deterministic native lifetime repetitions | 120/120 on Clang Debug (6 cases × 20); sync delivery, wake on stop, admitted copy drainage, teardown without a provider pin, coexistence and failed detach. |
| Deterministic Rust repetitions | 300/300 against GCC Release (12 compiled-mock subprocess scenarios × 25). |
| `cargo test --locked --workspace` | 921 passed, including 84 doctests; 17 ignored, none failed. Cargo Debug against the GCC Release facade. |
| `cargo check --locked --workspace --all-targets`; `cargo clippy --locked --workspace --all-targets -- -D warnings`; `cargo fmt --all -- --check` | Passed. |
| `cargo doc --locked --no-deps` | All five crates passed with `-D warnings`; the four safe crates also denied `missing_docs`. |
| Pinned `make docs` via `alr -C docs/toolchain exec` | Passed at `8a5f13567282162030a497fd7fc4f31a40a2097b` (before the crate-level callback-count wording correction), with GNATdoc 26.0.0 and enhancer 0.1.8. All five types and method anchors were verified under both public crates in `.doc-tools/current/published/rust`. The standalone Rustdoc gate used the corrected tree. |
| `cargo run --locked -p ams-mel-ir --example scheduling_schedule_created` | Passed: 3 callbacks, no drops or malformed reports; retained command `4294967295`, count `0`, vector length `300`. |

## Sanitizer findings

Focused Clang ASan/UBSan passed 14/14 SchedCreatedRep and 297/297 Scheduling
cases with fatal diagnostics. Rust ASan (`RUSTC_BOOTSTRAP=1`,
`RUSTFLAGS=-Zsanitizer=address`, explicit `x86_64-unknown-linux-gnu` target)
against GCC Release passed 54 private and 176 compiled-mock Scheduling tests
and the example. A separate mixed run of the uninstrumented Rust test binaries
against the instrumented Clang facade and mock passed the same 54/176 tests.
Leak detection was off for deliberately retained graphs, as in RUST-IR-029;
no leak-freedom claim is made.

The full Clang sanitizer suite is **not** a pass. Six baseline findings remain
separate from this work and were not suppressed:

| Case | Finding |
| --- | --- |
| `rf-product-rx-large-registration-throw-active` | ASan intercepts the guard-page fault |
| `rf-product-rx-large-mid-callback-close` | ASan intercepts the guard-page fault |
| `rf-product-rx-extra-large-registration-throw-active` | ASan intercepts the guard-page fault |
| `rf-product-rx-extra-large-mid-callback-close` | ASan intercepts the guard-page fault |
| `rf-product-rx-extra-large-pages` | ASan intercepts the guard-page fault |
| `ir_track_metadata_contract` | UBSan: out-of-domain pinned `HotRegionTypeEnum` |

The first full run (`ctest -j6`) was 1,252/1,259 (exit 8): those six plus a
30-second timeout in the unrelated `rf-job-interval-event-controls` case.
That case passed three isolated repetitions on the same binary (20.47–23.89
seconds) but timed out again in the `-j3` full rerun (1,252/1,259, exit 8).
This is separate from the six sanitizer diagnostics and was not counted as a
pass in either full run.
