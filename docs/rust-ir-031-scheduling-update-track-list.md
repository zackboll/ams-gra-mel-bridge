# RUST-IR-031 — Safe Rust Scheduling UpdateTrackListResponse metadata reception

`SchedulingChannel::open_update_track_list(queue_capacity)` explicitly
registers the upstream `UpdateTrackListResponse` callback through the
[existing native ABI](irmel-ada-028-update-track-list-response.md). It returns
an `UpdateTrackListStream` with `is_open`, `receive(timeout_ms)`, `counters`
and `close`. Both `ams_mel_ir` and `ams_mel` export the same concrete
`UpdateTrackListResponse`, `UpdateTrackListStream`, `UpdateTrackListCounters`
and `UpdateTrackListOpenError` types.

Scheduling-specific safe Rust coverage is **8/11 → 9/11**. The two remaining
metadata families are `TaskEvents` and `ScanPerformanceReport`. No native
source, raw sys binding, vendor, Ada, Python, historical coverage prose or
authoritative Ada classification changes. Production ABI delta: **zero**.

## Fields and receipt semantics

| Upstream getter | Native field | Rust field |
| --- | --- | --- |
| `UpdateTrackListResponse::getCommandID()` → `std::uint32_t` | `uint32_t command_id` | `command_id: u32` |
| `getTrackListResponse()` → `const TrackListResponse&` | `ams_mel_ir_track_list_response_t response` | `response: TrackListResponse` |

| Native value | Upstream | Rust `TrackListResponse` |
| ---: | --- | --- |
| 0 | `None` | `None` |
| 1 | `Rejected` | `Rejected` |
| 2 | `RejectedExpired` | `RejectedExpired` |
| 3 | `Accepted` | `Accepted` |

The report reuses the existing `TrackListResponse` enumeration from
[RUST-IR-027](rust-ir-027-prioritized-track-list.md). No equivalent enum is
added. The checked conversion in `prioritized.rs` now takes the name of its
native source, so diagnostics identify either `native wait` (typed Wait text
unchanged) or `Scheduling UpdateTrackListResponse view`. `Rejected` and
`RejectedExpired` are valid metadata values, not MEL errors or malformed input.
Any other discriminator gives `ProtocolInconsistency` for the whole report.
Command IDs are copied verbatim: zero, `u32::MAX`, high-bit, duplicate and
numerically out-of-order IDs are preserved and never correlated.

The native view is eight bytes, alignment four, offsets 0 and 4. That layout
is checked by the existing raw test. The public Rust report is an owned
`Copy` value, not an FFI record, and contains no pointer or borrow.

## Ownership reuse

`update_track_list.rs` supplies only the six existing raw operations and a
two-field copy to the shared private helpers in `metadata.rs`: `Owned`,
`EventOps`, `open_owned`, `receive_owned`, `counters_with` and `OpenFailure`.
No unsafe ownership logic is duplicated. Consequently:

- Open calls native once, publishes the stream only when status, provider
  Return and owner agree, and gives one cleanup to an unexpected owner. The
  open error exposes the native/safe `Error` and the actual recognized
  provider `CommandReturn` independently; unpublished or unknown Returns are
  `None`.
- Receive guards the event immediately, validates and copies the view, then
  releases the event exactly once, including after a conversion failure.
- Stream and event handles are cleared before release, so Close and Drop
  never retry an uncertain release.

The stream is neither `Send`, `Sync`, `Clone` nor `Copy`, and borrows neither
Scheduling nor Session.

## Registration, queue and lifetime

These remain native behavior and are unchanged:

- Explicit one-shot registration while Attached or Enabled; zero capacity
  fails locally without consuming it. Any provider attempt consumes it,
  including refusal, unknown Return and exception. Synchronous delivery during
  registration, including Scheduling capability reentry, is supported.
- An independent bounded FIFO drops valid incoming reports when full and never
  evicts. Malformed input (null payload or unknown receipt) is counted
  independently of saturation. A native snapshot allocation failure rejects
  one report. The three `u64` counters saturate and are not reset by reads.
- Scheduling Close stops admission. Queued reports drain before
  `StreamStopped`, or `ProviderFailed` after failed cleanup. Stream Close
  discards unread reports and deactivates consumption without unregistering.
  Native provider retention and drainage of admitted payload reads are
  unchanged. Returned reports remain valid after every native owner and the
  provider DSO are released.

## Independence

ExecuteTaskAck, TaskExecutingRep, SchedCreatedRep and UpdateTrackListResponse
have separate registration attempts, queues, counters and stream closure.

The UpdateTrackListResponse callback and the `TrackListRequest` future are
separate upstream mechanisms. Registration submits nothing and submission
registers nothing. Matching command IDs neither complete nor change a pending
request, request completion enqueues no metadata, metadata cannot change a
cached receipt, and stream Close does not cancel a pending request. No
correlation, scheduling algorithm, automatic response or provider behavior is
added. A provider receipt — metadata or future — is not independent proof of
task execution, schedule feasibility or physical sensor behavior.

## Example

From the repository root after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_update_track_list
```

The public-only example uses `sched-update-sync` while Attached, with no Enable
or request. It receives the four synchronously delivered reports, prints the
counters, then closes the stream, channel and session in order. Finally, it
prints the retained receipts `None`, `Rejected`, `RejectedExpired` and `Accepted`.
