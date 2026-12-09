# RUST-IR-029 — Safe Rust Scheduling TaskExecutingRep metadata reception

Safe Rust exposes the `SchedulingChannel::registerMetadataCallback(TaskExecutingRep)`
overload through the [existing native ABI](irmel-ada-013-scheduling-task-executing.md).
This adds no native, `ams-mel-sys`, vendor, Ada, Python or ABI change. The
[authoritative Ada inventory](irmel-ada-coverage.json) and historical coverage
archive are unchanged. Scheduling-specific safe Rust coverage rises from
**6/11 to 7/11**. The four remaining metadata families are `SchedCreatedRep`,
`UpdateTrackListResponse`, `TaskEvents` and `ScanPerformanceReport`.

## Public API

`ams_mel_ir` and `ams_mel` expose the same concrete types:

```rust,ignore
impl SchedulingChannel {
    pub fn open_task_executing(&mut self, queue_capacity: usize)
        -> Result<TaskExecutingStream, TaskExecutingOpenError>;
}
impl TaskExecutingStream {
    pub fn is_open(&self) -> bool;
    pub fn receive(&mut self, timeout_ms: u32) -> Result<TaskExecutingRep, Error>;
    pub fn counters(&mut self) -> Result<TaskExecutingCounters, Error>;
    pub fn close(&mut self) -> Result<(), Error>;
}
impl TaskExecutingOpenError {
    pub fn error(&self) -> &Error;
    pub fn registration(&self) -> Option<CommandReturn>;
}
```

`TaskExecutingRep` and `TaskExecutingCounters` are `Clone + Copy + Debug + Eq`.
The stream is unique, neither `Clone`, `Copy`, `Send` nor `Sync`, and borrows
neither its channel nor the Session. `is_open()` describes local handle
ownership, not active delivery. A returned report has no references or
native storage and remains valid after every owner closes and the provider
DSO unloads. The report is not an FFI record.

### Field and enumeration fidelity

| Upstream getter | Rust field and type | Offset in the existing C record |
|---|---|---:|
| `getCommandID()` | `command_id: u32` | 0 |
| `getActivityId()` | `activity_id: u32` | 4 |
| `getReqId()` | `request_id: u32` | 8 |
| `getTask()` | `task: TaskKind` | 12 |
| `getEstimatedDuration()` | `estimated_duration_ns: i64` | 16 |
| `getTrackId()` | `track_id: i32` | 24 |
| `getPrevActivityId()` | `previous_activity_id: u32` | 28 |
| `getPrevReqId()` | `previous_request_id: u32` | 32 |
| `getPrevTask()` | `previous_task: TaskKind` | 36 |
| `getPrevTaskStatus()` | `previous_task_status: TaskCompletionStatus` | 40 |

The existing compiled C11/Rust ABI probe checks the raw record (48 bytes,
alignment 8), offsets, enum constants and six function signatures. Rust keeps
all 32 identifier bits, signed extrema, negative values and zeros. Current
and previous fields are independent. Duration is the exact signed nanosecond
count, not a time point. No normalization, unit conversion, epoch inference,
deduplication or identifier correlation occurs.

Both task fields reuse [the existing `TaskKind`](rust-ir-027-prioritized-track-list.md):
0 `NoTask`, 1 `AbortTask`, 2 `IrstCamCal`, 3 `CamCal`, 4 `IrstBoresight`,
5 `Idle`, 6 `IrstScan`, 7 `IrstPosition`, 8 `IrstStt`, 9 `IrstMtt`,
10 `IrstUpdate`, and 11–16 `Reserved1`–`Reserved6`. Reserved values are
preserved without operational meaning. `NumTaskTypes` (17) is not a task.

`TaskCompletionStatus` separately maps `NoTask = 0`, `Complete = 1`,
`Timeout = 2`, `Abort = 3`, and `Skipped = 4` to the native
`AMS_MEL_IR_TASK_COMP_STATUS_*` constants. It describes **only the previous
task**; Rust does not infer a status for the current task. An out-of-domain
value in any of the three enum fields rejects the whole report. Native code
counts such a callback as malformed. If an invalid discriminator nevertheless
reaches a successful native view, the checked Rust conversion returns
`ProtocolInconsistency` and the event guard releases it once.

## Registration, queues and teardown

- Explicit registration is available on Attached or Enabled owners, with no
  implicit Enable, command submission or registration of another family.
  Synchronous delivery is supported. Zero capacity is rejected locally;
  provider entry consumes the one shot even on refusal, an unknown Return or
  an exception. Closing the stream does not permit registration again.
- A locally closed Scheduling owner gives `ProviderFailed`; native
  ineligibility and repeat attempts give `InvalidArgument`. This distinction
  is also corrected in the ExecuteTaskAck method documentation only. Open
  errors retain the original `Error` and any recognized provider Return
  separately. An unchanged sentinel, unknown Return or exception does not
  invent a provider Return. Contradictory success yields `ProtocolInconsistency`.
- The [shared metadata helpers](rust-ir-028-scheduling-execute-task-ack.md#reusable-pattern-for-the-remaining-families)
  own the raw stream and event throughout Open, Receive, View, conversion and
  release. Unexpected owners get one best-effort cleanup without replacing
  the primary error. Ownership is cleared before release; stream and event
  Close cannot retry uncertain consumption. This does not change the typed
  Scheduling owner's retained-detach retry.
- Each family has a separate native bounded FIFO and independent registration,
  capacity and counters. DROP-INCOMING retains old entries and drops valid
  incoming reports when full. Null and invalid-enum reports count as malformed,
  even while full. An allocation failure rejects a whole report and later
  delivery can recover. `receive(0)` polls; timeout does not cancel anything.
- The three `u64` counters (`events_received`, `events_dropped_queue_full`,
  `malformed_or_unsupported`) are copied unchanged and never reset by reading.
  `events_received` counts callback invocations, not received Rust values.
  This includes late callbacks into stopped consumers. Counters remain readable
  after channel Close until stream Close.
- Stream Close only ends consumption for its own family. Upstream has no
  unregister, so late callbacks may occur but cannot enqueue. Scheduling
  Close stops both queues; each drains independently before reporting
  `StreamStopped`, or `ProviderFailed` after failed detach. Pending requests
  keep the native graph alive through retirement. Direct failed detach retains
  the typed owner for retry; failed deferred detach retains the graph and DSO.
  Native teardown retains the provider while draining in-flight callbacks.

Receiving a report neither completes, consumes nor cancels task, track-list
or inherited common requests. This holds even for matching identifiers. A
report describes what the provider reports as executing; it is not independent
proof of execution, completion, success or physical sensor behavior.

## Safe mock example

From the repository root after building the native test facade:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_task_executing
```

The example uses `sched-both-sync` and only public safe APIs. It polls four
reports, prints current and previous task information and counters, closes the
report stream, then receives an acknowledgement from the independent queue.
No command or real provider is involved.

## Verification scope

- Five family-specific private tests cover all fields; both enum domains;
  signed extrema; invalid current/previous/status values in isolation;
  receive/view failure and exactly-once event cleanup after successful view
  followed by conversion failure; contradictory or failing Open with an
  unexpected owner; exclusive Close/Drop after uncertain consumption. The
  larger generic hostile-output matrix is reused from RUST-IR-028 unchanged.
- Fifteen isolated compiled-mock scenarios cover Attached and Enabled
  registration, synchronous delivery, refusal and exceptions, independent
  one-shots in either order, FIFO/duplicates, malformed-while-full, saturation,
  allocation failure/recovery, stream-first and parent-first closure, late
  and in-flight callbacks, direct and deferred detach failures, request
  independence (including matching IDs), and provider retention/unload.
  Direct delivery uses the canonical `ams_mel_ir_task_executing_rep_v1` sys
  mirror and the NATIVE-QA-001 hook type. The mock's lifetime environment is
  established once per child before opening any owner and is never mutated
  while native producers can read it. In-flight and completion ordering use
  native barriers/notifications, not sleeps.
- Crate-boundary tests check both public paths, and four compile-fail doctests
  check forbidden stream traits. Native C11 tests also cover concurrency that
  one safe Rust consumer cannot express, including a blocked Receive and
  concurrent Close.

## Qualification baseline and ABI parity

Starting and incorporated `origin/main`: `5c50a95a5311216bbd76a3dcb04ab491fb8c6b52`
(tree `286c4808b53291c12100bd88900342580d65940b`). PR #287 was merged at that
commit; no open PR or feature branch overlapped. The qualified Rust source is
`4cd2573f34f23b3b20dd93460ff41e69e618dfb4` (tree
`a5670d03392b22b9d51ed90c5625275831c67f1e`). The preceding RUST-IR-028
qualification used the same native tree (`56036f51095c15e1f1688a4eb05d4f7258f8f88e`):
1,199 native cases and six unrelated full sanitizer findings.

Independent GCC 14.2 Release production builds of incorporated main and the
feature's native source (`AMS_MEL_BUILD_TESTS=OFF`) have **zero ABI delta**:
362 versioned exports (`AMS_MEL_0.1`), no test exports, and SONAME
`libams_mel_c.so.0`. Both complete DSOs are byte-identical
(`93b2d31b1c1d0bd5ce34f2ef16872781141903b3b8148c449904a49942ee1487`).

Main advanced through PR #288 to `479dd8bde83c875bd32f85d53060152b23a1f092`.
The Track Disable additions touch the shared mock file but only add Track
behavior and Track-specific scenario branches in detach; Scheduling fixture
paths, ownership, layouts and exports are unchanged. The feature was not
rebased or merged merely to absorb unrelated changes. A local synthetic merge
of the implementation with that main passed 326 native Scheduling and Track
Disable cases, 50 private Rust Scheduling tests, 164 compiled-mock Scheduling
tests, the raw ABI test, and 96 coverage controls. Hosted CI is tracked on the PR.

Results are mock-only on Linux x86_64 with GCC 14.2, Clang 19.1.7,
Rust 1.98.1, and Alire 2.1.1. Per-stage logs, source identities, ABI inventories
and runners are in `/home/zboll/git/ams-rust-ir-029-evidence/`.

| Focused gate | Actual result |
|---|---|
| GCC Debug CTest and existing C11/Rust ABI probe | 32/32 TaskExecutingRep, 23/23 ExecuteTaskAck, 297/297 Scheduling; `cargo test --locked -p ams-mel-sys --test scheduling_task_executing_abi` passed |
| GCC Release, Clang Debug and Clang Release | 32/32 TaskExecutingRep and 297/297 Scheduling CTest cases per tree; 50 private and 164 compiled-mock Scheduling Rust tests per profile; raw C11/Rust ABI test passed per tree |
| Deterministic repeats | 200/200 native lifetime runs (10 cases × 20); 375/375 compiled-mock runs (15 scenarios × 25) |
| `cargo test --locked --workspace` | 900 passed, including 80 doctests; 17 ignored, none failed |
| `cargo check --locked --workspace --all-targets`; `cargo clippy --locked --workspace --all-targets -- -D warnings`; `cargo fmt --all -- --check` | Passed |
| Standalone `cargo doc --locked --no-deps` with `-D warnings` | All five crates passed; also denied missing docs in the four safe crates |
| `make check` | Passed on rerun: build isolation, 1,199/1,199 native, Ada format/smoke/examples, newline and whitespace checks. The initial run reached the final-newline gate and found a missing newline in this report; no executable input changed for the rerun. |
| `make test-python`; `alr -n -C ada build`; `alr -n -C ada/tests run` | Passed: 1,199 native and 1,040 Python tests, Ada build and smoke tests |
| `make test-policy`; `make check-ir-api-coverage`; final newline, source integrity and `git diff --check` | Passed; 95 API coverage regression controls on the incorporated base and 96 on the local synthetic merge |
| Clang ASan/UBSan, fatal instrumentation | 32/32 TaskExecutingRep and 297/297 Scheduling cases passed |
| Rust ASan and mixed Rust with sanitized facade/mock | 50 private and 164 compiled-mock Scheduling tests passed in each campaign; no sanitizer reports |
| Pinned `make docs` (GNATdoc 26.0.0, enhancer 0.1.8) | Passed; all five new types and Open/stream operations verified on both public crate HTML paths. Existing informational GNATdoc and raw sys documentation diagnostics are not treated as new warnings. |

The public example also passed and printed four reports, one independent ACK
and four callback invocations with no drops or malformed payloads on each queue.

The full native ASan/UBSan run passed 1,193/1,199, **not** the full suite. The
same six unrelated baseline findings remain: `rf-product-rx-large-registration-throw-active`,
`rf-product-rx-large-mid-callback-close`, `rf-product-rx-extra-large-registration-throw-active`,
`rf-product-rx-extra-large-mid-callback-close`, `rf-product-rx-extra-large-pages`
and `ir_track_metadata_contract`. The first five are RF guard-page fixtures;
the last is the pinned `HotRegionTypeEnum` out-of-domain UBSan diagnostic.
None was suppressed or counted as a pass. Leak detection was disabled for
the intentionally retained ownership fixtures; no leak-freedom claim is made.
No real provider, hardware, Squall or other platform was qualified.
