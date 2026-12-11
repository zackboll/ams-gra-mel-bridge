# RUST-IR-032 — Safe Rust Scheduling TaskEvents metadata reception

`SchedulingChannel::open_task_events(queue_capacity)` explicitly registers the
optional upstream `TaskEvents` callback through the
[existing native ABI](irmel-ada-029-task-events-metadata.md). It returns a
`TaskEventsStream` with `is_open`, `receive(timeout_ms)`, `counters` and
`close`. Both `ams_mel_ir` and `ams_mel` export the same concrete
`TaskEvents`, `TaskEventType`, `TaskEventsStream`, `TaskEventsCounters` and
`TaskEventsOpenError` types.

Scheduling-specific safe Rust coverage is **9/11 → 10/11**.
`ScanPerformanceReport` is now the only missing Scheduling-specific metadata
operation. No native source, raw sys binding, vendor, Ada, Python,
historical coverage prose or authoritative Ada classification changes.
Production ABI delta: **zero**.

## Fields

| Upstream getter | Native field | Rust field |
| --- | --- | --- |
| `getEventType()` → `const EventType&` | `uint32_t event_type` | `event_type: TaskEventType` |
| `getScanBar()` → `std::uint32_t` | `uint32_t scan_bar` | `scan_bar: u32` |
| `getStopNumber()` → `std::uint32_t` | `uint32_t stop_number` | `stop_number: u32` |
| `getSystemTime()` → `std::chrono::nanoseconds` | `int64_t system_time_ns` | `system_time_ns: i64` |
| `getTrackId()` → `std::uint32_t` | `uint32_t track_id` | `track_id: u32` |

All numeric fields are copied verbatim. Zero, `u32::MAX`, high-bit values,
`i64::MIN`, `i64::MAX` and other negative times are preserved, as are
duplicate and non-monotonic values. The track ID is **unsigned**, unlike the
signed track IDs in `SchedCreatedRep` and `TaskExecutingRep`. System time is
a signed nanosecond count. No epoch, clock, time-synchronization accuracy,
identifier relationship or event ordering is inferred.

The native view is 32 bytes, alignment 8, with offsets 0, 4, 8, 16 and 24.
The existing raw test checks this against a strict C11 probe. The public
`TaskEvents` is an owned `Copy` value, not an FFI record, and contains no
pointer or borrow.

## Enumeration

| Native value | Upstream `EventType` | Rust `TaskEventType` |
| ---: | --- | --- |
| 0 | `enumNotSet` | `NotSet` |
| 1 | `SLEW_START` | `SlewStart` |
| 2 | `SCAN_START` | `ScanStart` |
| 3 | `BREAK_SCAN` | `BreakScan` |
| 4 | `Reserved11` | `Reserved11` |
| 5 | `Reserved12` | `Reserved12` |
| 6 | `ACCEL_START` | `AccelStart` |
| 7 | `ACCEL_COMPLETE` | `AccelComplete` |

`TaskEventType` is `#[repr(u32)]` with these discriminants. Conversion is a
checked `match` over the eight `AMS_MEL_IR_TASK_EVENT_*` sys constants, with no
transmutation. `NotSet` is a valid delivered event, not a missing value.
`Reserved11` and `Reserved12` are valid but carry no meaning; their values are
4 and 5, not 11 and 12. Any other value (8, 11, 12, `0x8000_0000`,
`u32::MAX`, ...) gives `ProtocolInconsistency` for the whole report, after the
event is released once. Native code already counts those as malformed before
queueing, so this check is defense in depth. `TaskEventType` is a separate
type from `TaskKind` and `TaskCompletionStatus`, and has no conversions to
either.

## Ownership reuse

`task_events.rs` passes the six existing raw operations and a five-field copy
to the shared private helpers in `metadata.rs`: `Owned`, `EventOps`,
`open_owned`, `receive_owned`, `counters_with` and `OpenFailure`. It
duplicates no unsafe ownership logic. As a result:

- Open calls native code once. It publishes the stream only when the status,
  provider Return and owner agree, and an unexpected owner gets one cleanup.
- `TaskEventsOpenError` keeps the native/safe `Error` and the actual
  recognized provider `CommandReturn` separate. Because this callback is
  optional, a provider `NotSupported` stays distinct from `Fail`,
  `NotImplemented`, `BadPointer`, an unknown Return (`None`), an exception
  (`None`) and local failures (`None`). It does not depend on diagnostic text.
- Receive guards the event immediately, validates and copies the view, then
  releases the event exactly once. This includes conversion failures.
- Stream and event handles are cleared before release, so Close and Drop
  never retry an uncertain release.

The stream is not `Send`, `Sync`, `Clone` or `Copy`. It borrows neither
`SchedulingChannel` nor `Session`.

## Registration, queue and lifetime

These remain native behavior and are unchanged:

- Registration is explicit and one-shot while Attached or Enabled, with no
  implicit Enable. Zero capacity fails locally without consuming the attempt.
  Any provider attempt consumes it, including refusal, an unknown Return or
  an exception. A refused owner stays usable. Synchronous delivery during
  registration is supported, including reentry into Scheduling capabilities.
- The FIFO is independent and bounded. When full, it drops valid incoming
  events and never evicts queued ones. Null payloads and unknown EventType
  values count as malformed even when the queue is full. A native snapshot
  allocation failure rejects that one event. The three `u64` counters
  saturate, and reading them does not reset them.
- Scheduling Close stops admission. Queued events drain before
  `StreamStopped`, or before `ProviderFailed` after failed cleanup. Physical
  cleanup waits for admitted payload copies before provider disable or
  detach. Stream Close discards unread events and stops consumption without
  unregistering. Native provider retention is unchanged.
- Returned events stay valid after every native owner and the provider DSO
  have been released.

No Rust callback, worker, queue or executor was added.

## Independence

All five implemented Scheduling metadata families have independent
registration attempts, queues, capacities, counters and closure:
ExecuteTaskAck, TaskExecutingRep, SchedCreatedRep, UpdateTrackListResponse
and TaskEvents. Registering TaskEvents attempts no other family and does not
enable the channel. It also submits, completes, correlates and cancels no
Scheduling request. A TaskEvents track ID that matches a command or request
ID completes nothing, and completing a request enqueues no TaskEvents.
Closing the TaskEvents stream cancels nothing.

This task only adds passive data reception. It adds no scheduling algorithm,
event-driven control, request correlation or physical sensor behavior. A
TaskEvents value does not prove task success, physical motion or pointing,
time-synchronization accuracy, or correlation with a local command.

## Example

From the repository root after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_task_events
```

The example uses only public APIs and the `sched-events-sync` fixture. It
registers while Attached, with no Enable or request. It receives the eight
synchronously delivered events, one per EventType, and prints the counters:
11 received, 0 dropped and 3 malformed (two unknown EventType values and one
null payload). It then closes the stream, channel and session in that order
and prints the retained events.

## Verification scope

Six private tests run the conversion through `receive_owned` with a scripted
live event and assert exactly one release per conversion. They cover:

- every published value and its discriminant;
- all five fields over full-width unsigned patterns and signed extrema;
- duplicate and non-monotonic sequences;
- rejection of 8, 11, 12, `0x8000_0000` and `u32::MAX`, followed by recovery;
- type distinctness from `TaskKind` and `TaskCompletionStatus`;
- owned values that outlive the released event.

Shared-helper hostile-output tests from RUST-IR-028 are reused, not duplicated.

Fifteen compiled-mock subprocess scenarios cover:

- Attached registration with capability reentry and synchronous delivery of
  all eight types, with malformed input counted while the queue is full.
- Zero capacity and repeated attempts.
- Allocation failure and recovery, saturation without eviction, and Enabled
  registration.
- Refusal by `Fail` (after a refused synchronous delivery), `NotSupported`,
  `NotImplemented` and `BadPointer`; an unknown Return; an exception; and a
  provider that does not offer the callback.
- `sched-both-all-events` five-family coexistence. TaskEvents closes first,
  and fresh deliveries still reach the other four families.
- `sched-both-events-drain` parent-first Close. The SchedCreatedRep and
  TaskEvents payload copies are parked in provider threads, and cleanup waits
  for each before detach.
- Owned events after provider unload, direct failed detach and retry, and
  deferred cleanup behind a CommsTest request, including failed detach.
- `sched-events-commands`: AbortTask and prioritized track-list requests stay
  independent of the stream, and a pending request keeps the provider loaded
  after stream and channel Close.

Deterministic native probes and completion-owner barriers order every
concurrent step. No delays are used. In the drain scenario, an observer
thread only waits on native barriers and reads the log. It touches no Rust
owner, and environment variables are unchanged while mock threads run.

Native counter saturation, blocked Receive wakeup, overlapping callbacks and
close-during-copy remain covered by the existing CTest cases. Four
compile-fail ownership doctests, two value doctests and a concrete
crate-boundary identity test cover the public API.

Two deliberate source mutations confirmed that these tests detect faults. The
first swapped `scan_bar` and `stop_number`; the second removed the two
reserved mappings. Each failed both the private and compiled-mock suites, and
the source was restored byte for byte.

Qualification uses the compiled mock on Linux x86-64 only. No real provider,
Squall, hardware, ThreadSanitizer, general callback quiescence or non-LP64
target is qualified.
