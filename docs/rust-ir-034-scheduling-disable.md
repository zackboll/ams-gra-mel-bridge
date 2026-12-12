# RUST-IR-034 — Safe Rust Scheduling standalone Disable

Scheduling-specific safe Rust coverage stays **11/11** (five commands, six
metadata registrations). This slice adds explicit Scheduling qualification of
inherited standalone Disable, not whole-channel completeness. It changes no
signature, native lifecycle, ownership contract, ABI, raw binding, provider
fixture, historical coverage prose or authoritative Ada classification.

## Public usage and contract

Use the existing weak view; it does not own the typed Scheduling channel:

```rust,ignore
let mut view = scheduling.channel_view()?;
view.disable()?;
scheduling.enable()?;
```

An attached, never-enabled or already-disabled owner returns success without a
provider call. Successful standalone Disable leaves the same owner attached;
capabilities remain available and the next Enable is explicit. Closing one
weak view releases only that view. Compare typed `close()`: terminal Close
stops admission, stops stream consumption after queued reports drain, and
detaches when native claims allow it. An **Enable attempt owes one Disable per
cycle**, not one per attachment. Standalone Disable consumes that attempt even
on failure. Neither a subsequent Disable nor Close replays it.
If terminal Close intervenes during provider Disable, the terminal state wins;
a successful outer Disable cannot reopen a closed owner.

`ChannelView::disable(&mut self) -> Result<(), ChannelOperationError>` keeps
the error category and diagnostic independently of the exact native status and
raw provider `Return`. The mock exercises these outcomes:

| Outcome | `error.kind()` | `native_status` | `provider_return` |
| --- | --- | --- | --- |
| Fail | `ProviderFailed` | `Some(11)` | `Some(2)` |
| NotSupported | `ProviderFailed` | `Some(11)` | `Some(3)` |
| NotImplemented | `ProviderFailed` | `Some(11)` | `Some(4)` |
| BadPointer | `ProviderFailed` | `Some(11)` | `Some(1)` |
| Unknown Return | `ProviderFailed` | `Some(11)` | `Some(77)` |
| Provider exception | `ProviderException` | `Some(6)` | `None` |
| Failed or transient Scheduling lifecycle | `ProviderFailed` | `Some(11)` | `None` |
| Expired weak target | `ProviderFailed` | `Some(11)` | `None` |
| Locally closed weak view | `ProviderFailed` | `None` | `None` |

The native `UINT32_MAX` sentinel means no Return was published. Scheduling's
Disable diagnostic is `Scheduling Disable failed or unavailable` for both
provider and lifecycle failures. The expired view instead reports `channel is
expired, ineligible, or standalone Disable is unsupported`; the locally closed
view reports `disable on a closed channel view` without entering native code.
After a failed Disable, Enable cannot start another cycle. Close can consume
the owner while reporting `Scheduling disable failed`; if synchronous detach
fails first, Close reports `Scheduling detach failed; provider state retained`.
Retrying that Close only retries detach and still reports any sticky Disable
failure. If an admitted request finishes deferred cleanup and detach fails,
there is no public retry owner; the graph stays retained.

Standalone Disable does not close, clear, reset or re-register any metadata
stream; it does not cancel or complete admitted requests or release application
Buffers. **The mock provider** calls the registered callbacks during its own
Enable and Disable. Rust does not synthesize those events or promise callback
quiescence. Terminal Close can refuse an outstanding Buffer obligation
without consuming the owner or stopping its streams. Reconcile with the
existing `ChannelView::unregister_buffer`; broader Buffer qualification remains
RUST-IR-036.

## Regression evidence

- Before this slice, `ack_survives_standalone_disable` covered Ack lifecycle
  callbacks, cycling and one-shot registration. `registration_through_existing_common_view`
  covered application Buffer registration, Disable and unregister, and
  `ack_buffer_close_refusal_keeps_stream` covered a non-consuming Close
  refusal. Both Buffer regressions now check the obligation after Disable.
  The generic Rust Buffer matrix covers Disable on other families, and
  private shared-helper tests already cover malformed diagnostics, independent
  status/Return fields and accepting no-Return success only for Disable.
  The older `disable_failure_consumes_owner` tests Disable **inside Close**,
  not a failed standalone call.
- The new Scheduling subprocess module checks no-ops, exact call counts,
  repeated cycles on one attachment, weak-view closure and expiration, all
  provider outcomes and sticky failure, retained-detach retry, and same-thread
  provider reentry through independent safe Rust owners/views. Existing C tests
  cover concurrent Enable, Disable and Close; no Rust owner is sent across
  threads.
- `sched-disable031-metadata` checks all six registration attempts, ordered
  delivery to independent capacity-two queues, counters and DROP-INCOMING,
  continued delivery on re-enable without re-registration, and independent
  closure of Ack while the other five streams keep receiving. A separate test
  holds existing KeepAlive and AbortTask futures through Disable, and abandons
  the KeepAlive observer while its claim still defers detach. Another covers
  sticky Disable failure plus deferred failed detach. Release is controlled by
  the mock; both tests wait on native final-owner notifications before process
  exit. No test adds a command submission API.

## Example

From the repository root after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_disable
```

The example uses the existing `sched-disable031-success` synthetic fixture:
attach, Enable, standalone Disable, re-enable, close the view, then close the
typed owner and Session. It submits no requests.

## Preflight

Starting and incorporated `origin/main`: `b8b7c8aea80f167261086a6c51535657d8bdfd80`
(PR #298's merge, tree `15baa60720180f357646068870b8e5567b853e3d`). Native tree:
`fdfa5863b1b50fad835646a84e04a3709b9ac181`. At preflight, #295 (Ada Image
standalone Disable) touched the shared native helper and generic Rust source,
but neither is edited here; #297 touched Python Scheduling only. Neither
edited the files in this slice.

## Qualification

The implementation and tests were qualified at
`c18539a625aa51b3cbb4df0cec458e94bfb8fef9`, tree
`e5cc5ae6b0acb442ff6805a6fd505c4774ecb8e4`. The PR records the delivered HEAD
and synthetic merge identity. Runner scripts, artifact fingerprints, command
logs, and completion/exit records are in `/home/zboll/git/ams-rust-ir-034-evidence/`.

The test and production artifacts from RUST-IR-033 (including its retained
RUST-IR-032 profiles) were reused after checking the native tree, effective
compiler/settings, linked dependencies, sanitizer instrumentation and artifact
hashes. The two existing production Release DSOs are byte-identical (SHA-256
`19592e113c8cd02a612c403d35e2860597d9b0d5f3df8dbe658808c9486d3090`),
with **362** versioned `AMS_MEL_0.1` exports, no test hooks, and SONAME
`libams_mel_c.so.0`. The sorted export type/name/version inventory SHA-256 is
`994bfe62df711d0baee8e80345774a21900f39e916eee9516c55f7500ab46b9c`.
There is **zero production ABI delta**; no new Release DSO was built for the
comparison. The repository build-isolation gate uses its own test and
production Debug trees.

The exact selector `ctest --test-dir <test-build> -R
'^channel_disable_scheduling_' --no-tests=error --output-on-failure` enumerated
**20** tests on this base (13 shared cases plus 7 Scheduling-only cases in
`native/CMakeLists.txt`), not the 21 anticipated by the task. The distinct
`ir_scheduling_performance_sched-disable031-metadata` case is present and
passed in the related selection as the additional Scheduling Disable scenario.

| Local qualification | Actual result |
| --- | --- |
| GCC 14.2.0 and Clang 19.1.7, Debug and Release | **20/20** focused CTest cases and **404/404** related cases per profile. The related selection covers Scheduling slices, public common Channels, Scheduling Comms metadata, and Scheduling Buffer obligations. |
| `cargo test --locked -p ams-mel --test ir_scheduling --test common_channel`, same four native profiles and matching Rust Debug/Release | **234** Scheduling cases (15 new, 1 ignored subprocess entry) and **16** common-channel cases passed per profile. |
| Bounded deterministic repeats | **160** native executions (8 cases × 20, Clang Debug) and **375** Rust executions (15 new cases × 25, GCC Release), all passed. |
| Clang native ASan/UBSan | **20/20** focused and **404/404** related; **80** repeated native executions. UBSan fatal. These runs disable leak checking for intentional retained graphs; a leak-detecting pass covered 19 focused cases plus the six-family metadata case, **20/20**. No sanitizer suppressions. |
| Rust Scheduling with the instrumented native facade/mock; Rust ASan with the GCC Release test facade/mock | **234 passed, 1 ignored** in each run. These are separate instrumentation runs. Leak checking off for intentional retained graphs; with leak checking on, the public example and **14/14** new tests without intentional failed-detach retention passed under Rust ASan. |
| `cargo test --locked --workspace`; Cargo check, all-target Clippy `-D warnings`, format and Rustdoc | **1,010 passed** (including 99 doctests), 17 ignored. Checks passed on Rust 1.98.1; safe-crate Rustdoc also denies missing docs. Rust 1.100.1 passed formatting and all-target Clippy against the production facade. |
| Public example | Passed against the test and Release production facades with the synthetic mock. |
| `make check` | Exit 0: native build-tree isolation, **1,284/1,284** native CTest, Ada formatting and smoke suite. Run started at the base; no native, Ada or gate input changed. |
| `make test-rust test-python` | Exit 0; shared native prerequisite **1,284/1,284**, Rust **1,010 passed, 17 ignored**, Python **1,087 passed** and `compileall`. |
| `make test-policy check-ir-api-coverage` | Exit 0; policy and documentation controls plus **96/96** coverage regressions. |
| Pinned current-Git `make docs` | Exit 0 on the qualified source above: GNATdoc 26.0.0, enhancer 0.1.8, and verified Ada/Rust/Python publication. GNATdoc reported 123 informational warnings. The generated Scheduling pages in both `ams_mel_ir` and `ams_mel` link to the weak-view Disable and show the per-cycle obligation. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Build passed. Initial smoke run failed in Ada CalibrationConfiguration; one rerun passed. The initial failure is not counted as a pass. See below. |

The supplementary `make test-documentation-source` regeneration/mutation
suite exceeded the initial 240-second runner budget. That run is not a pass;
the extended-budget rerun is tracked separately from the successful pinned
current-Git publication check.

The related CTest selector was:

```text
^(ir_scheduling_|public_channel_|comms_metadata_.*scheduling|scheduling_buffer_|channel_buffer_registration_scheduling_)
```

Qualification is for x86-64 Linux and a compiled mock, not real providers,
Squall, hardware, non-LP64 targets, or TSan. The entire native sanitizer suite
was not repeated. The six previously reported sanitizer findings and separate
RF interval-event timeout in
[RUST-IR-030](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings),
and the intermittent Python KeepAlive/CameraProtect and Ada `bad_function_call`
findings noted in [RUST-IR-033](rust-ir-033-scheduling-scan-performance.md),
remain separate QA issues. No production defect was found by the Scheduling
Disable tests.

### Separate QA: intermittent Ada calibration admission

The first Alire smoke run stopped after the CameraProtect milestone, before
CalibrationConfiguration's pass marker, with
`AMS.MEL.RESOURCE_EXHAUSTED : async request limit reached`. On detached,
unchanged `b8b7c8a`, a probe main that calls the unchanged
`AMS_MEL_IR_Calibration_Configuration_Tests.Run` with the same compiled mock
and facade reproduced the exact exception **5/50** times. The full smoke
binary built from that base also reported the same exception after the
Configuration marker (during the next CalibrationStatus suite), in 2 of 28
whole-smoke runs. The two held request tests immediately resubmit with a
one-request Session limit after
terminal Wait/observer Close; at least the Configuration worker retains its
admission permit until retirement, which can lag result publication. This is
consistent with the observed exception; no calibration test or production
behavior was changed in this task. Logs: `gates-alr-tests.log`,
`alr-recheck.log`, `baseline-ada-run-3.log` and `calibration-repro.status` in
the evidence directory.
