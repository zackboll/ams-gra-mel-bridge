# RUST-IR-055 — Safe Rust Instrumentation and Scheduling detach outcomes

`InstrumentationChannel::close_with_result(&mut self)` and
`SchedulingChannel::close_with_result(&mut self)` deliver the existing
`Result<(DetachResult, DetachObservation), Error>` through `ams-mel-ir` and
`ams-mel`. They use the existing `_close_with_result_v1` C exports. Both close
through the original Control and attachment, even after parent-first Session
Close. There is no native, ABI, sys declaration, payload or command change.
Legacy `close()` and best-effort `Drop` retain their original paths.

## Initial result and owner slot

These rows describe both families' typed entry points. A delivered snapshot is
`Ok` even when the provider refuses, throws, or teardown is uncertain. `b`
means either valid Disable flag; false does not prove Disable ran or succeeded.

| Native path | Disposition | Attempt | Cleanup | Disable failed | Observation | Rust owner |
| --- | --- | --- | --- | --- | --- | --- |
| No owner at entry | Absent | NotAttempted | NotObserved | false | empty | absent |
| Buffer obligation or operation | Rejected | NotAttempted | NotObserved | false | empty | original, admission unchanged |
| Immediate detach refusal | Retained | Returned(nonzero `u32`) | Retained | b | empty | original, Close-only |
| Immediate detach throws | Retained | ProviderException | Retained | b | empty | original, Close-only |
| Immediate detach succeeds | Consumed | Returned(0) | Succeeded | false | empty | disarmed |
| Immediate detach succeeds after Disable failure | Consumed | Returned(0) | Failed | true | empty | disarmed |
| Synchronous teardown cannot be established | Retained | Uncertain, or known Return/exception | Uncertain | b | empty | disarmed despite unchanged slot |
| Admitted work still owns claims | Consumed | Pending | Pending | b | live | disarmed |
| Claim bookkeeping already lost before handoff | Consumed | Uncertain | Uncertain | b | live, already terminal | disarmed |

The native pre-admission `INTERNAL_ERROR` path (such as observation reservation
failure) returns an error and leaves all outputs untouched, so Rust can keep
the original owner. Invalid ABI arguments are not produced by the wrapper.
The shared helper rejects inconsistent status, result or slots and disarms the
owner. It never adopts an unexpected pointer. Native initializes these records
to zero and translates exceptions after admission into a snapshot, not a
retryable delivery error. Each well-formed retry records a new attempt; it does
not mutate an earlier result. `Returned(u32)` keeps all 32 bits, including
`0x80000051` and `u32::MAX`. A nonzero code has no general implication about
provider effects or whether a retry would be safe on an arbitrary attachment.

## Deferred observation states

A live observation reports `Consumed` throughout. The worker can publish
more than one state between reads; calls may miss intermediate states.

| Native phase | Attempt | Cleanup | Disable failed |
| --- | --- | --- | --- |
| Admitted work outstanding or pre-detach teardown | Pending | Pending | b |
| Provider detach boundary | InProgress | Pending | b |
| Return or exception recorded, teardown still running | Returned(any `u32`) or ProviderException | Pending | b |
| Successful detach and complete cleanup | Returned(0) | Succeeded | false |
| Successful detach but Disable failed | Returned(0) | Failed | true |
| Refusal or exception; native orphan graph retained | Returned(nonzero `u32`) or ProviderException | Retained | b |
| Claim bookkeeping loss, before or after handoff; or unexpected failure before an outcome is known | Uncertain | Uncertain | b |
| Later teardown fails after a known detach outcome | Returned(any `u32`) or ProviderException | Uncertain | b |

An empty or disposed observation reads `Unknown / Unavailable / NotObserved`
with a clear flag. The two native families convert no-attempt, pending or
in-progress markers to `Uncertain` when marking teardown uncertain. The
distinct `Consumed / NotAttempted / Uncertain` observation remains valid for
C2 under [RUST-IR-054-R1](rust-ir-054-c2-health-detach-outcomes.md); it is not
an initial Close result for these families. Rust does not widen the common
decoder. A deferred failure never returns a public owner, even when the
original graph is deliberately retained. Failure to publish through native
synchronization is not a guarantee of receiving any terminal snapshot.

The ticket owns only values and synchronization. `poll()` reads immediately
without waiting on provider work. `wait(timeout_ms)` waits up to the native
bound for terminal cleanup; expiry returns the latest snapshot, not a timeout
error. Do not wait from provider reentry that needs to return for progress.
Work may remain pending indefinitely. Observation Close and Drop neither
cancel nor retry work. Terminal reads work after successful runtime shutdown.
Neither a provider Return nor aggregate cleanup proves provider destruction,
callback quiescence, unload or physical effects. The
[public-only example](../rust/ams-mel-ir/examples/instrumentation_scheduling_detach.rs)
uses the two existing synthetic profiles and forbids unsafe code. Pass the mock
DSO path and either `instrumentation` or `scheduling`; run each profile in a
separate process because successful runtime shutdown closes admission permanently.

## Lifecycle differences

- **Instrumentation** stops InstrumentationReport and common CommsTest
  reception before handing cleanup to the last admitted claim. Its inherited
  requests, level command and admitted lifecycle calls keep existing accounting;
  callback delivery does not finish a request. Successful detach releases the
  provider channel references before draining remaining admitted callback work.
  Refusal or exception fails both receiver paths. A failed standalone Disable
  consumes its obligation, but a still-owed Close-only Disable is repeated on
  explicit retry. Failure from the first Close stays sticky across that retry.
- **Scheduling** stops six Scheduling receivers and common CommsTest before
  handoff. Inherited requests, the five Scheduling command paths and admitted
  lifecycle calls still use its existing request count. Cleanup drains admitted
  ScheduleCreated, UpdateTrackList, TaskEvents and ScanPerformance payload reads
  before Disable and detach, then releases provider channel references and
  drains remaining ExecuteTaskAck, TaskExecuting and common CommsTest work.
  Refusal or exception fails the receivers without proving quiescence. Close
  consumes its own Disable obligation before provider entry. An explicit retry
  neither repeats nor replays that Close-only Disable failure; an earlier
  standalone Disable failure remains sticky. Successful detach on the failed
  Disable attempt itself still consumes the owner and preserves `Returned(0)`.

Both families reject Close before changing admission or stopping receivers
if Buffer registrations or Buffer operations are outstanding. Native tests
exercise the in-operation guard and detailed receiver ordering; the Rust tests
exercise registered Buffers and public admission, without adding a reentry API.

## Coverage boundary

The [append-only record](coverage/changes/rust/ir/rust-ir-055.json) updates only
the Rust `Control::detachChannel` limitation. It remains `partial /
mock_profile`: Track, C2, Health, Instrumentation and Scheduling typed detach
are qualified for their original attachments in synthetic mock profiles.
Ordinary Image and StackedImage typed detach, arbitrary Control/channel pairs,
typed open rollback and automatic Buffer-return observers are outstanding.
There is no real-provider, hardware or production deployment qualification.

## Local qualification

The isolated worktree started at refreshed main
`6fdef202c39ebed61608a028f534b47a709be59c` (tree
`26a8e5f5b5770b2a8ce59e092abb1db3019b2d12`). Main plus #387 contains the
requested #383 baseline `dfcadf8301dd256d588414930c829c5fb399122f`; the only
intervening native change was an unrelated Image Checkout C test. Logs and
completion markers are in `/tmp/rust-ir-055-qualification`. Cargo commands
below use `--locked --offline --manifest-path rust/Cargo.toml` where applicable.

| Fresh check | Result |
| --- | --- |
| `cargo test -p ams-mel --test ir_instrumentation_scheduling_detach --test ir_c2_health_detach --test ir_track --test ir_health` | 52 parents passed, four ignored subprocess entry points. The new suite exercised 40 isolated scenarios. |
| `cargo test -p ams-mel-ir --lib ir_detach::tests`; same with `--lib typed_close` | 6 and 5 private controls passed (overlapping filters). |
| `ctest --output-on-failure -R '^ir_(instrumentation_detach_result_\|scheduling_detach_result_\|detach_result_layout$)'`; same with `^comms_metadata_common-meta-scheduling-seven-detach-result$` | 49/49 and 1/1 passed using the compiled C11 tests, including both receiver paths and the shared layout. |
| Focused Rust ASan: both private filters and the new, C2/Health and Track typed-detach suites | Passed with `RUSTC_BOOTSTRAP=1`, `RUSTFLAGS=-Zsanitizer=address`, `--target x86_64-unknown-linux-gnu`, and `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`. Native code and Rust std were not instrumented. Intentional-retention children check provider residency and shutdown timeout, then exit in isolation; they are not leak-clean cases. |
| `cargo test --workspace --no-fail-fast` | 1,219 passed, 21 ignored, zero failed; see first-run finding below. |
| `cargo fmt --all -- --check`; `cargo check --workspace --all-targets`; `cargo clippy --workspace --all-targets -- -D warnings` | Passed. |
| `cargo doc --workspace --no-deps`; `cargo doc -p ams-mel -p ams-mel-ir --no-deps` | Passed with workspace `-D warnings` and safe-crate `-D warnings -D missing-docs`. |

The first workspace command stopped at the unchanged
`multiple_image_views_are_independent_and_weak` test. It assumes that its
lifetime log ends with provider unload; the failing log had a subsequent
`completion_owner_destroyed_2` trace. Ten bounded executions of the exact-main
`common_channel` binary against the same DSO did not reproduce the failure.
The one `--no-fail-fast` execution completed the rest of the workspace and did
not reproduce it either. The failure is preserved in `rust.log`, not waived or
attributed conclusively to baseline. Earlier focused development runs exposed
a mutable-borrow compile error, an incorrect test case selector, and a
Scheduling failpoint configured before Enable retired its claim. The corrected
cases use the same existing mock behavior and preserve their first-run logs.
The first standalone example invocation caught its invalid attempt to reopen
after shutdown; the CLI now selects one profile per process.

The GCC Debug test artifacts are from clean NATIVE-QA-009 source
`f59f30f10c890f162c5d4f12c459852c616028d3`. Its complete `native` tree
`36ca5df588d0941f729ca3cf236a8c682c259a13` matches refreshed main and this
task. The Rust gates used private DSO copies; CTest used the existing compiled
build with binary hashes recorded in `native.sha256`. The facade SHA-256 is
`acdcb057717655b60ae05c6f52b1d83e6de3793eb862dc46cbf510640f1bf1a2` and the IR
mock SHA-256 is
`575c8232085d8500c187e96df55366d46c3626017a4cd5a835bf90df77e91a04`.
The full native compiler/sanitizer matrices, Ada and Python runtime suites
were not repeated locally. Independent technical review is required.

Runtime-test logs are separate from release evidence: the exact comparison
base, delivered trees, report hashes and documentation manifest are recorded
in the pull request so that the documentation build can remain commit-bound.
