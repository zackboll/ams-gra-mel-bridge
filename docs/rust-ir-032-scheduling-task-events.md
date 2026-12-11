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

## Source identities and production ABI

- Starting and incorporated `origin/main`: PR #294 merge
  `fad2d84cd4e5856073a53ea431f94c00f2d44ae8` (tree
  `2ee8600534c8b520ffe730d23e8fe8ff4679340b`). It remained current through
  qualification. Open PRs #290 (Python) and #295 (Ada Image Disable) do not
  touch this feature's files.
- Qualified source: `9f1aa11ba59fb4c9be4a5e0e9415295eade58459` (tree
  `e2c7940a398809acf5cb16fc30e88b7f5f7eeac5`). Its native tree,
  `fdfa5863b1b50fad835646a84e04a3709b9ac181`, matches main.
- Native artifacts were **rebuilt, not reused**. Since RUST-IR-031, main has
  merged IRMEL-ADA-040 (#293, Track Buffer registration), which changed the
  native tree from `d30ef5e…` to `fdfa586…`. The prior GCC Release, Clang
  Debug/Release and Clang ASan/UBSan trees therefore no longer matched their
  source inputs. All four test trees and the production tree were rebuilt
  from this worktree with GCC 14.2.0 and Clang 19.1.7, using the same
  configuration and instrumentation flags as RUST-IR-030.
- Production DSO: SHA-256
  `19592e113c8cd02a612c403d35e2860597d9b0d5f3df8dbe658808c9486d3090`.
  It has 362 exports at `AMS_MEL_0.1` (including the six
  `ams_mel_ir_scheduling_task_events_*` functions), no test exports and
  SONAME `libams_mel_c.so.0`. A separate production build from a detached
  `origin/main` worktree is byte-identical, with identical export and SONAME
  inventories. `git diff origin/main` is empty for `native` and
  `rust/ams-mel-sys`. Production ABI delta: **zero**.

Local evidence (runners, identities, status files with exit codes, logs and
export inventories) is in `/home/zboll/git/ams-rust-ir-032-evidence/`.
Rust 1.98.1 was used.

## Local qualification

| Gate | Result |
| --- | --- |
| `cargo test --locked -p ams-mel-sys --test scheduling_task_events_abi` | Passed on all three native trees, with the matching `CC`. This includes the strict C11 layout probe (32 bytes, alignment 8, offsets 0/4/8/16/24) and all eight enum constants. |
| CTest inventory | The `^ir_scheduling_task_events_` regex matches **zero** tests. The 17 cases, including `ir_scheduling_events_layout`, are registered as `^ir_scheduling_events_`, which qualification uses. |
| GCC Release, Clang Debug, Clang Release | Per tree: 17/17 TaskEvents and 297/297 Scheduling CTest cases. Per profile: 65 private Scheduling Rust tests (6 new), 204 compiled-mock Scheduling tests (15 new) and 5 crate-boundary tests (1 new). One ignored subprocess entry point per suite. |
| Deterministic native lifetime repetitions | 180/180 on Clang Debug (9 cases × 20): sync, wake, unpin, close-copy, overlap, detach failure, commands, five-family coexistence and five-family drain. |
| Deterministic Rust repetitions | 375/375 against GCC Release (15 scenarios × 25). |
| Clang ASan/UBSan (fatal) | 17/17 TaskEvents and 297/297 Scheduling cases; 90/90 lifetime repetitions (9 × 10). |
| Rust ASan (`-Zsanitizer=address`) vs GCC Release | 65 private and 204 compiled-mock tests and the example passed. |
| Mixed: uninstrumented Rust vs sanitized facade/mock | 65 private and 204 compiled-mock tests passed. |
| `make check` | Exit 0: build-tree isolation, 1,284/1,284 native CTest, Ada format and the full Ada smoke suite (including the TaskEvents Ada tests), newline and whitespace checks. |
| `make test-policy`; `make check-ir-api-coverage`; source integrity; final newlines; `git diff --check` | Exit 0 each. |
| No shared-contract delta | `git diff --exit-code origin/main` passed for native, Ada, Python, `ams-mel-sys`, `docs/coverage.md`, the Ada coverage inventories and `docs/reference`. |
| `make test-python` | Exit 0; 1,041 tests. |
| `make test-rust` and `cargo test --locked --workspace` | 973 passed, including 95 doctests; 17 ignored; none failed. |
| `cargo check`/`clippy -D warnings` (all targets); `cargo fmt --check` | Passed. |
| `cargo doc --no-deps` | Passed with `-D warnings`; the four safe crates also deny `missing_docs`. |
| Pinned `make docs` (GNATdoc 26.0.0) | Exit 0 at the qualified source. `TaskEvents`, `TaskEventType`, `TaskEventsStream`, `TaskEventsCounters`, `TaskEventsOpenError` and `method.open_task_events` are all present under both `ams_mel_ir` and `ams_mel` in `.doc-tools/current/published/rust`. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Exit 0 each. |
| Example | 8 events retained after closure; counters 11 received, 0 dropped, 3 malformed. |

None of the documented intermittent qualification failures occurred in these
runs: the Python KeepAlive/CameraProtect lifetime failures and the Ada
`bad_function_call` failure. That does not show they are fixed. The full
native sanitizer suite was not rerun, because this task changes only a safe
Rust wrapper and native sources are identical to main. The six documented
baseline findings and the RF interval-event timeout recorded by
[RUST-IR-030](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings)
therefore remain open QA issues: unresolved, unsuppressed and not counted as
passes.
