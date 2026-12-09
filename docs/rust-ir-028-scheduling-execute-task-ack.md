# RUST-IR-028 — Safe Rust Scheduling ExecuteTaskAck metadata reception

Safe Rust now receives the upstream
`SchedulingChannel::registerMetadataCallback(ExecuteTaskAck)` callback through
the [existing native ABI](irmel-ada-012-scheduling-execute-task-ack.md). It
reuses that task's six exports, compiled mock provider, bounded FIFO, callback
lifecycle and provider-retention contracts. It follows the ownership and
registration-error conventions of
[common communications metadata](rust-ir-017-common-comms-metadata.md) and the
event-owning pattern of the Image LineOfSightQuaternion stream. There is no
native, raw `ams-mel-sys`, vendor, Ada, Python or authoritative coverage
inventory change, and no task execution, correlation or provider-specific code.

This is the first of six Scheduling-specific metadata interfaces. The private
module `rust/ams-mel-ir/src/ir_scheduling/metadata.rs` holds the reusable
pattern (see [Reusable pattern](#reusable-pattern-for-the-remaining-families)).

## Coverage delta

| Upstream element | Before | After (safe Rust) |
| --- | --- | --- |
| `SchedulingChannel::registerMetadataCallback(ExecuteTaskAck)` | raw sys only | `SchedulingChannel::open_execute_task_ack` → `ExecuteTaskAckStream` |
| `ExecuteTaskAck` (`getCommandID`, `getReqId`) | raw sys only | `ExecuteTaskAck { command_id, request_id }` |

Scheduling-specific operations in safe Rust: **5/11 → 6/11**. Before this task
they were `exec(AbortTask)`, `exec(IRSTStareTask)`, `exec(IRSTScanTask)`,
`exec(IRSTTrackTask)` and `send(PrioritizedTrackListCmd)`.

The five remaining Scheduling-specific metadata families stay unsupported in
safe Rust: TaskExecutingRep, SchedCreatedRep, UpdateTrackListResponse,
TaskEvents and ScanPerformanceReport. This task adds no Disable or Buffer
operation to `SchedulingChannel`. Those inherited operations remain available
only through the existing common `ChannelView`, unchanged.
`docs/irmel-ada-coverage.json` classifies safe Ada coverage only. This
Rust-only change does not alter it, its generated report or
`docs/coverage.md`.

## Public API

`ams_mel_ir` and `ams_mel` export the same concrete types. Type identity is
checked at compile time in `rust/ams-mel/tests/ir_crate_boundary.rs`.

```rust,ignore
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ExecuteTaskAck { pub command_id: u32, pub request_id: u32 }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ExecuteTaskAckCounters {
    pub events_received: u64,
    pub events_dropped_queue_full: u64,
    pub malformed_or_unsupported: u64,
}

impl SchedulingChannel {
    pub fn open_execute_task_ack(&mut self, queue_capacity: usize)
        -> Result<ExecuteTaskAckStream, ExecuteTaskAckOpenError>;
}

impl ExecuteTaskAckStream {
    pub fn is_open(&self) -> bool;
    pub fn receive(&mut self, timeout_ms: u32) -> Result<ExecuteTaskAck, Error>;
    pub fn counters(&mut self) -> Result<ExecuteTaskAckCounters, Error>;
    pub fn close(&mut self) -> Result<(), Error>;
}

impl ExecuteTaskAckOpenError {
    pub fn error(&self) -> &Error;
    pub fn registration(&self) -> Option<CommandReturn>;
}
```

New types follow the existing naming conventions: `CommsMetadataCounters`,
`CommsMetadataOpenError` and `LineOfSightQuaternionOpenError`. The counters
type is family-specific, as with `ImageMetadataCounters` and
`HealthMetadataCounters`. The existing `CommsTestReport` has the same two
fields, but it is a different upstream type (`ChannelCommsTestRep`). It is not
reused, so the two payloads cannot be confused. `Error`, `ErrorKind` and
`CommandReturn` are reused.

The stream uniquely owns its native handle. It holds no Rust reference to the
`SchedulingChannel` or `Session`. It is neither `Clone`, `Send` nor `Sync`:
three `compile_fail,E0277` doctests check this. Its `Debug` output reports only
local open state. No native handle, address or FFI record is public.

## Field mapping and fidelity

| Upstream getter | Pinned type | C field (`ams_mel_ir_execute_task_ack_v1`) | Rust field |
| --- | --- | --- | --- |
| `getCommandID()` | `std::uint32_t` | `command_id`, offset 0 | `command_id: u32` |
| `getReqId()` | `std::uint32_t` | `request_id`, offset 4 | `request_id: u32` |

The record is 8 bytes with alignment 4. The raw ABI test checks this against a
compiled C11 probe, and a private Rust test asserts it again. Both identifiers
are copied as full-width values. Zero, `u32::MAX`, high-bit, unequal and
duplicate values are valid and preserved. Rust neither validates, masks nor
reorders them, and does not infer a relationship between them or with any
submitted command or request. The native counters are three `u64` values and
are copied without narrowing.

## Registration contract

`open_execute_task_ack` calls the existing seven-argument native Open exactly
once and never retries. Eligibility and one-shot accounting are native:

- Attached and Enabled owners are eligible. Rust does not Enable the channel,
  submit a command or register another metadata family.
- A zero capacity fails locally (`InvalidArgument`, no Return) before native
  entry. A locally closed `SchedulingChannel` fails with `ProviderFailed`.
  Neither consumes the one-shot. Native pre-registration allocation failure
  also does not consume it.
- Failed and Closed owners, and any second attempt, are refused natively
  (`InvalidArgument`, no Return) without reaching the provider.
- Every attempt that reaches the provider consumes the one-shot. This
  includes a refusal, an unknown Return and an exception. Closing the stream
  does not restore eligibility. Neither does a native standalone Disable,
  which returns the owner to Attached.
- A provider can deliver synchronously during registration. Those payloads
  are queued and received in order.

The registration output starts at an out-of-domain sentinel (`u32::MAX`).
`ExecuteTaskAckOpenError::registration()` is `Some` only when native code
published a recognized `ams_mel_ir_return_t` value. An unchanged or unknown
slot is `None`, and diagnostic text is never parsed. The native error and
diagnostic are kept separately in `error()`:

| Provider outcome (compiled mock) | `error().kind()` | `registration()` |
| --- | --- | --- |
| Provider without the conditional callback (`sched-basic`) | `ProviderFailed` | `Some(NotSupported)` |
| Explicit `NotSupported` | `ProviderFailed` | `Some(NotSupported)` |
| `Fail` (after a refused synchronous delivery) | `ProviderFailed` | `Some(Fail)` |
| `NotImplemented` | `ProviderFailed` | `Some(NotImplemented)` |
| Unknown Return (77) | `ProviderFailed` | `None` |
| Provider exception | `ProviderException` | `None` |

No mock fixture returns `BadPointer` for this callback, so that Return is
covered only by the private output matrix. A stream is published only for
native `AMS_MEL_OK` with a well-formed empty diagnostic, a published `Success`
and a non-null owner. Any other combination is an error, with
`ProtocolInconsistency` for contradictory successful outputs. An owner
published alongside a failure is guarded from the first instruction. It gets
exactly one best-effort native release, and the primary error is kept even if
that release fails.

## Reception and event ownership

Each `receive` performs these steps:

1. Initialize the event slot to null inside a unique guard.
2. Call the native Receive once.
3. Reject a successful status without an event.
4. Obtain the event view and reject a null or misaligned view.
5. Copy both identifiers into an owned `ExecuteTaskAck`.
6. Release the native event exactly once.
7. Return the value.

An event published alongside a failed or contradictory Receive, a malformed
diagnostic, a failed view or a panicking conversion is released once by the
guard, and the primary error is kept. No Rust callback, worker, secondary queue
or executor exists. `&mut self` serializes Receive, counters and Close.

Every release (event, stream and unexpected owner) moves the handle out of the
Rust guard *before* entering native code. After an error, an uncleared output
slot or a malformed diagnostic, the handle is never offered again by Close or
Drop. Uncertain native retention is preferred over a double release. Drop makes
at most one allocation-free, non-panicking attempt. This differs from, and does
not change, the typed Scheduling owner's retained-detach retry rule.

## Queue and counters

The native FIFO holds `queue_capacity` payloads and uses DROP-INCOMING: a valid
payload arriving while the queue is full is dropped and counted, and queued
entries are never evicted. A null payload is counted as malformed, even while
full. A full queue allocates no snapshot. A snapshot allocation failure rejects
that whole event (counted as malformed), and the next delivery recovers.
Counters saturate natively, are copied unchanged, are never reset by reading,
and remain readable after the Scheduling channel and Session close.
`events_received` counts provider callback invocations. This includes null
payloads, queue-full drops and deliveries after consumption stopped. It is
**not** the number of successful Rust `receive` calls.

`receive(0)` polls. A positive timeout bounds only that wait and reports
`Timeout`. It does not unregister the callback, cancel work or close the
stream.


## Parent and stream lifecycle

These are verified native behaviors, now also exercised through safe Rust:

- Stream Close ends public consumption only. Upstream has no unregister
  operation. The provider keeps the callback, later deliveries are counted
  but never queued, and the Scheduling owner is not disabled or detached and
  stays usable.
- Session Close alone does not invalidate a live Scheduling owner; reception
  continues through the retained provider graph.
- Scheduling Close stops admission at once, even while an admitted request
  defers physical teardown. Queued payloads drain first. After that, Receive
  reports `StreamStopped`, or `ProviderFailed` after failed native cleanup.
- Physical teardown destroys the provider channel while the graph is retained.
  It then waits for ExecuteTaskAck callbacks already inside the bridge before
  releasing the provider library. A late callback during destruction is
  memory-safe and returns before unload.
- A failed direct detach keeps the Scheduling owner for retry. The stream
  drains its queue and then reports `ProviderFailed`. A failed deferred
  detach retains the whole graph and DSO permanently.
- Returned `ExecuteTaskAck` values are plain owned data. They stay valid after
  every native owner is released and the provider is unloaded.

Native changes since IRMEL-ADA-012 were reviewed and are preserved:

- Standalone Disable (IRMEL-ADA-031) returns an Enabled owner to Attached. It
  neither stops nor closes the stream, and lifecycle deliveries continue to
  queue.
- Scheduling Buffer registration (IRMEL-ADA-033): Close is refused while an
  application Buffer is registered. That refusal does not stop consumption.
  After an explicit unregister, Close stops it normally.

Safe Rust gains no Disable or Buffer operation on `SchedulingChannel`. The
tests use only the existing common `ChannelView` operations.

## Command and metadata independence

Opening the stream submits no command and registers no other family. The mock
counters for the other five registrations and all five task operations stay
at zero. Receiving or dropping an acknowledgement does not complete, cancel,
consume or modify a pending `ReturnRequest`, `CommsRequest` or
`TrackListRequest`, including one whose command ID matches. Request
completion queues no acknowledgement. Rust implements no identifier
correlation, automatic acknowledgement handling or task execution logic.

**An ExecuteTaskAck establishes only that the provider delivered an
ExecuteTaskAck payload. It does not establish successful task completion or
any physical sensor behavior.**

## Reusable pattern for the remaining families

`ir_scheduling/metadata.rs` is private and generic over the raw owner, event
and view types:

- `open_owned` handles the local capacity check, a single native Open with a
  null slot and the `u32::MAX` sentinel, Return recognition, consistent-success
  publication and guarded cleanup.
- `receive_owned` implements the guarded Receive → view → copy → single-release
  sequence.
- `Owned<T>` provides clear-before-release, Close and Drop.
- `counters_with` copies a counter snapshot.

Each remaining family adds a public payload, counters, an Open error, a stream
type and a `copy` function, as `execute_task_ack.rs` does. That copy must
validate its own variant or enum fields.

## Synthetic mock example

From the repository root, after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_execute_task_ack
```

The [example](../rust/ams-mel-ir/examples/scheduling_execute_task_ack.rs) uses
only public safe Rust (`#![forbid(unsafe_code)]`) with the existing
`sched-ack-sync` fixture. That fixture delivers four acknowledgements during
registration, so no command is submitted. The example registers explicitly on
the Attached channel, then receives with a bounded 100 ms wait until timeout.
It then inspects the counters and closes the stream, channel and Session in
that order. Output:

```text
ExecuteTaskAck command_id=0x00000000 request_id=0x00000000
ExecuteTaskAck command_id=0xffffffff request_id=0xffffffff
ExecuteTaskAck command_id=0x80000000 request_id=0x80000001
ExecuteTaskAck command_id=0x00000007 request_id=0xfffffff0
callbacks=4 dropped=0 malformed=0
An acknowledgement does not establish task completion or physical behavior.
```


## Tests

### Private tests

Eleven seam tests and one isolated native control live in
`rust/ams-mel-ir/src/ir_scheduling/tests/execute_task_ack.rs` and
`execute_task_ack_native.rs`. Hostile owners and events are live boxed tokens.
Their fake release frees the token on every path, so a retried release would
be a detectable double free. Tokens never reach native code.

- Raw record layout (8 / 4 / 0 / 4) and full-width conversion of twelve
  identifier pairs: zero, extrema, high bits, unequal, swapped and duplicate.
- Owned copies are returned only after their event is released, preserving
  order.
- Malformed view (null, misaligned, failed, invalid-UTF-8 diagnostic) and
  failed or uncleared event release: an error and exactly one release.
- Receive failure (Timeout, StreamStopped, ProviderFailed, InternalError,
  unknown status) with an unexpected event, including when that event's own
  release fails: the primary error is kept and the event is released once.
  Four malformed diagnostic shapes, and success without an event.
- A conversion panic still releases the event once.
- Zero capacity and a locally closed channel never enter native code.
- Open output matrix: 6 statuses × 9 registration values (every Return,
  5, 77, `u32::MAX - 1` and the sentinel) × owner published or not ×
  well-formed or malformed diagnostic (216 combinations). Each case checks one
  native call, the `None`/`Some` Return mapping, the error kind, `source()`,
  and exactly one cleanup of an unexpected owner. That cleanup deliberately
  fails, and the published stream's own failing Close is not retried by Drop.
- Registration is never inferred from the "does not support" diagnostic text.
- Close, repeated Close and Drop for clean, uncleared, failed,
  failed-and-uncleared and malformed-diagnostic releases: exactly one release.
- Full-width counters (`u64::MAX`, `1 << 63`) and rejection of failed or
  malformed snapshots.
- `Debug` shows no address.
- `isolated_native_controls` runs two child processes on `sched-ack-sync`
  using real facade handles:
  - `unexpected-owner`: a live native owner is injected into six failed or
    contradictory Opens. Each gets one counted real native Close, and there is
    no replay. The mock registration count equals the real Opens only.
  - `unexpected-event`: real events are published with three contradictory
    failure statuses. Each gets one counted real native event Close, and FIFO
    order is intact afterwards.


### Compiled-mock scenarios

`rust/ams-mel/tests/ir_scheduling/execute_task_ack.rs` contains 25 isolated
child processes. They use public safe Rust only, except for the existing
mock hooks and the test-facade probe.

| Scenario | Covers |
| --- | --- |
| `ack-fidelity` | 10 value classes; provider payload overwritten and destroyed after the callback; values compared after provider unload |
| `ack-attached-sync` | Attached registration without Enable; 4 synchronous deliveries in order; duplicate refused before and after Enable; counters not reset |
| `ack-enabled` | Enabled registration |
| `ack-eligibility` | zero capacity, Failed owner, closed owner |
| `ack-one-shot` | zero capacity consumes nothing; Close/repeated Close/use after Close; registration refused after stream Close; channel not disabled |
| `ack-capacity-one` | DROP-INCOMING; null while full and empty; no full-queue snapshot; allocation failure and recovery; finite timeout |
| `ack-fifo` | capacity three, five deliveries, two dropped |
| `ack-drain-after-close` | drain after Scheduling and Session Close; StreamStopped; counters after parent closure |
| `ack-stream-first` | stream Close first; callback still registered but not queued; owner usable (capabilities, KeepAlive); late callback before destruction and unload |
| `ack-session-first` | Session Close first; reception continues; Drop after parent closure |
| `ack-late` | late callback with the stream open: counted, never queued |
| `ack-detach-fail` | failed detach: drain, `ProviderFailed`, retry, then unload |
| `ack-pending`, `ack-pending-detach-fail` | deferred teardown; logical stop; held-callback deliveries counted; retained graph and DSO |
| `ack-independent-requests` | matching KeepAlive/CommsTest identifiers neither complete nor are produced by acknowledgements |
| `ack-independent-track-list` | a `TrackListRequest` result is unchanged by acknowledgements carrying its command ID |
| `ack-standalone-disable` | native standalone Disable keeps the stream; one-shot stays consumed |
| `ack-buffer-refusal` | Buffer-obligation Close refusal leaves the stream active |
| `ack-in-flight` | callback parked in the bridge; teardown waits in the native drain; Control released afterwards; callback returns before unload |
| `ack-register-*` (6) | the six provider outcomes in the registration table |

Every scenario checks the exact registration-attempt count. It also checks
that no other Scheduling registration or task operation was reached, and the
expected unload or retention. Ordering uses existing mock hooks, the native
probe (park, drain-wait, allocation failure) and completion probes, not
sleeps. Only the lifetime log variable is set, once per child and before any
native thread starts, and it is never restored (NATIVE-QA-001-R1).
`ack-in-flight` starts one helper thread. It touches only the native probe and
the log file, and no Rust owner crosses threads. Concurrency that safe Rust
prohibits (Receive blocked while another thread closes) stays covered by the
native C11 cases `close-wakes`, `capacity-one` and `in-flight`.

The crate-boundary test checks identity of all four types across `ams_mel_ir`
and `ams_mel`. Four new doctests cover the payload example and the
`compile_fail` checks for `Send`, `Sync` and `Clone` (E0277), and the
`open_execute_task_ack` example is compiled (`no_run`). A separate downstream
crate confirmed that each compile failure is the intended E0277.

### Mutation evidence

Twelve runs in disposable copies (`/tmp/rust-ir-028-evidence/mutations.sh`)
were never committed: one unmutated control and eleven deliberate mutations.
Exit 101 means the tests detected the mutation.

| Mutation | Private | Compiled mock |
| --- | --- | --- |
| unmutated control | pass | pass |
| swap the identifiers | 101 | 101 |
| truncate `request_id` to 16 bits | 101 | 101 |
| publish any registration Return | 101 | pass |
| publish a null owner | 101 | pass |
| remove the zero-capacity check | 101 | pass |
| release without clearing first | 101 | 101 |
| leak the received event | 101 | pass |
| accept success without an event | 101 | pass |
| swap two counters | 101 | 101 |
| Drop without release | 101 | pass |
| infer `NotSupported` from an unchanged slot | 101 | pass |

Each mutation is detected by at least one suite. The mock fixture cannot
produce contradictory outputs, so those mutations are detected only by the
private seams. No mutant failed to compile.

## Qualification

All results are local, on Linux x86_64 (LP64), GCC and Clang 19, Rust stable
1.98.1, against the compiled synthetic mock only. Evidence logs, status files
and the scripts that produced them are retained outside the repository in
`/home/zboll/git/ams-rust-ir-028-evidence/` (`qual/`, `qual3/`, `qual4/`,
`matrix/`, `docs-*/` and the mutation logs).

### Source identities

| Role | Commit |
| --- | --- |
| Start base | `33d3a6ff` (PR #282) |
| Implementation | `0ca377ef`, `eb2da82a` |
| First integrated base | `5600e18c` (PR #284, Instrumentation Disable) |
| Second integrated base | `4db4c3c9` (PRs #283, #285, #286) |
| Qualified feature merge | `8317e0a5` (tree `c3be927f`) |

The first merge brought no Rust change. The second added Python ExecuteTaskAck
(#283) and Ada/native Instrumentation communications metadata and Buffer
registration (#285, #286). It touched native sources, native tests, the API
coverage checker, Ada and Python. Neither merge touched any file this task
changes, and `git diff a08270b 8317e0a -- rust/` is empty. All gates that
depend on native code, the coverage checker, Ada or Python were rerun on
`8317e0a5`.

### Native test inventory

The CTest inventory of the `make test-native` tree was 1,117 at the start
base, 1,141 after merging `5600e18c` and 1,199 after merging
`4db4c3c9`. Configure-only inventories at `33d3a6ff`, `5600e18c` and `a08270ba`
(fresh trees, same flags) gave 1,117, 1,141 and 1,141. The 24 additions are
exactly the `channel_disable_instrumentation_*` cases from PR #284. The 58
added by `4db4c3c9` are the Instrumentation comms-metadata (24), Buffer
registration (23) and Disable (11) cases from PRs #285 and #286; none were
removed. The
ordinary, isolated-matrix and sanitizer trees register the same inventory for
the same source, so registration is not configuration-dependent. The 1,117
figure came from qualifying the pre-merge HEAD, not from a stale tree. This task
adds no native test. The 23 `ir_scheduling_execute_task_ack_*` cases are the
existing IRMEL-ADA-012 inventory.

### Gates on the qualified merge `8317e0a5`

| Gate | Result |
| --- | --- |
| `make check` | exit 0; native 1,199/1,199, Ada tests and examples |
| `make test-rust` / workspace after Alire | exit 0 / 0; 876/0/17 and 876/0/17 (passed/failed/ignored) |
| `make test-python` | exit 0; 1,040 tests |
| `make test-policy` | exit 0 |
| `make check-ir-api-coverage` | exit 0 |
| `alr -C ada build`, `alr -C ada/tests run` | exit 0 / 0; then `make test-native` exit 0 |
| CTest ExecuteTaskAck / focused Scheduling, Disable, comms and Buffer | exit 0 / 0; 23/23 and 644/644 |
| CTest ExecuteTaskAck repeated 10× | exit 0; 230 runs |
| Focused Rust `ack_*` and private `execute_task_ack`, 10 repeats | exit 0; 10/10 passes |
| `ams-mel-sys` raw ABI probe, crate boundary | exit 0 / 0; 1/0/0 and 2/0/0 |
| Clippy `-D warnings`, rustfmt, rustdoc `-D warnings` | exit 0 / 0 / 0 |
| Example on `sched-ack-sync` | exit 0; 4 acknowledgements, output as above |
| Clang ASan+UBSan CTest ExecuteTaskAck / focused / full | exit 0 / 0 / 8; 23/23, 644/644 and 1,193/1,199 (only the six failures listed under Limitations) |
| Mixed ASan: Rust tests on the sanitized facade and mock | exit 0; private 45/0/1 and compiled mock 149/0/1; no sanitizer report |
| Pinned documentation build (`make docs`) | exit 0 at `8317e0a5` (GNATdoc 26.0.0, enhancer 0.1.8); the four types and `open_execute_task_ack` appear in both crates |
| `git diff --check`, final newlines, source integrity | pass on the commit that adds this section |

### Matrix on the first integrated merge (`5948a0c`, `a08270b`)

These gates ran before the second merge. That merge changed no Rust source and
no ExecuteTaskAck native path. The affected native, Ada, Python, coverage,
ASan, documentation and ABI gates were repeated above.

| Gate | Result |
| --- | --- |
| `make check`, `test-native`, `test-ada`, `test-python`, `test-policy`, `check-ir-api-coverage` | exit 0; native 1,141/1,141, Python 1,002 |
| Rust workspace | 876 passed, 0 failed, 17 ignored (61 suites, 67 `ams_mel_ir` doctests); baseline at `33d3a6ff`: 834 / 0 / 16 |
| CTest ExecuteTaskAck 23/23, repeated 25× (575 runs) | pass |
| CTest focused Scheduling/Disable/comms 509/509 | pass |
| Rust focused, 20 repeats | pass |
| GCC Release, Clang Release, GCC Debug and Clang Debug isolated Ninja trees | each 23/23 and 509/509; Rust private 45/0/1, compiled mock 149/0/1 and raw ABI 1/0/0 in debug and release profiles |
| Clang ASan+UBSan (`-fno-sanitize-recover=all`) | ExecuteTaskAck 23/23, repeated 10× (230 runs); focused 509/509 |
| Clang ASan+UBSan full suite | 1,135/1,141; the six failures are listed under Limitations |
| Rust built with `-Zsanitizer=address` against the facade | private 45/0/1, compiled mock 149/0/1, example output as above; no sanitizer report |
| Mixed: uninstrumented Rust tests, preloaded ASan runtime, ASan+UBSan facade and mock (25 instrumentation symbols) | private 45/0/1, compiled mock 149/0/1; no sanitizer report |
| Production ABI, base `5600e18c` vs feature `a08270b` | 362 exports, all `AMS_MEL_0.1`, 0 test symbols, SONAME `libams_mel_c.so.0`; `EXPORTS_IDENTICAL`, byte-identical |
| rustdoc for all five crates; pinned `make docs` (GNATdoc 26.0.0, enhancer 0.1.8) at `a08270b` | exit 0; the four types and `open_execute_task_ack` appear in both `ams_mel_ir` and `ams_mel` |

### Production ABI parity

Production trees (`AMS_MEL_BUILD_TESTS=OFF`, GCC Release, Ninja) were built from
the integrated base `4db4c3c9` and the feature merge `8317e0a5`.

| Item | Base | Feature |
| --- | --- | --- |
| SONAME | `libams_mel_c.so.0` | `libams_mel_c.so.0` |
| Symbol versions | AMS_MEL_0.1 | AMS_MEL_0.1 |
| Exports / `AMS_MEL_0.1` / test symbols | 362 / 362 / 0 | 362 / 362 / 0 |
| Sorted export inventory SHA-256 | `2d81e0690d1d8d30…` | `2d81e0690d1d8d30…` |
| DSO SHA-256 | `93b2d31b1c1d0bd5…` | `93b2d31b1c1d0bd5…` |
| Result | `EXPORTS_IDENTICAL` | byte-identical |

The Rust change adds no native export.

### Problems found during qualification

- `ack-independent-track-list` aborted once in about 230 runs: the channel
  closed before the mock's completion worker retired. The scenario now waits
  for the existing completion probe before Close (`eb2da82a`). 40 targeted
  reruns and every later repeat passed.
- In the first full run, focused CTest and one Rust workspace test
  (`rf_admin` missing provider) failed because the Alire stages reconfigured
  `native/build-tests` while those stages read it. These were not product
  failures. Alire stages now run last, followed by `make test-native` and a
  workspace rerun.
- The first isolated matrix exhausted the shared `/tmp` filesystem, so the
  Clang Debug and ASan builds were redone.
- Preloading the ASan runtime into the whole Cargo invocation hangs `rustc`.
  The mixed run therefore builds the Rust tests without the preload and runs
  only the test binaries with it.

## Limitations

- Qualified only against the synthetic compiled mock on Linux LP64. No real
  provider, Squall, hardware or other platform was exercised.
- No mock fixture returns `BadPointer` for this callback; that Return is
  covered only by the private output matrix.
- Contradictory provider outputs cannot be produced by the mock, so those
  paths are covered only by private seams and the isolated real-handle
  controls.
- Concurrency that safe Rust forbids (Receive blocked while another thread
  closes the stream) is covered only by native C11 cases.
- Upstream has no unregister operation. Closing the stream ends consumption
  only, and the one-shot registration is never restored.
- The full ASan+UBSan suite reports six failures that are unrelated to this
  task and present before it: `rf-product-rx-large-registration-throw-active`,
  `rf-product-rx-large-mid-callback-close`,
  `rf-product-rx-extra-large-registration-throw-active`,
  `rf-product-rx-extra-large-mid-callback-close`,
  `rf-product-rx-extra-large-pages` and `ir_track_metadata_contract`. They are
  reported, not suppressed.
- Five Scheduling metadata families remain unsupported in safe Rust, and the
  inherited Disable and Buffer operations are not added to
  `SchedulingChannel`.
- No identifier correlation exists. An ExecuteTaskAck does not establish task
  completion or physical sensor behavior.
- Hosted CI results are recorded on the pull request, not here.
