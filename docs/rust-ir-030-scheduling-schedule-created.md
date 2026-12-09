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
