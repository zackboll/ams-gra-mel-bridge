# IRMEL-ADA-033 — Scheduling application Buffer registration

## API and scope

Allocate an independent `AMS.MEL.IR.Buffer.Host_Buffer` with `Buffer.Open`, then
use `Channel.Register_Buffer` and `Channel.Unregister_Buffer` through
`Scheduling.As_Channel`. The public-only qualification example is
`ada/tests/src/ams_mel_ir_registration_example.adb`. The native entry points are
the existing `ams_mel_ir_channel_register_buffer` and
`ams_mel_ir_channel_unregister_buffer`. There are no new declarations, handles,
layouts or production exports. This qualifies host Buffer bookkeeping, not
image geometry, image acquisition, checkout, release, image callbacks or sensor
processing. No metadata capability is required for Buffer registration.

## Admission and ownership

Only an Attached, disabled Scheduling owner can register or unregister: either
before its first Enable or after a successful standalone Disable. Admission
requires the exact native Session state and concrete channel association; two
Sessions opened with identical configuration are not interchangeable. A second
weak view of the same owner works, but a different attachment cannot take over
the same Buffer. The limited public Buffer owner is not consumed on refusal.

The adapter uses the shared `BufferRegistrations` and Buffer state machine.
The persistent count, uncertainty count and exclusive operation flag are
protected by the Scheduling lifecycle mutex and distinct from request claims.
Admission reserves them with the Buffer mutex before provider entry. Both
mutexes are released for the provider call. The original provider
`std::shared_ptr<Buffer>` is forwarded; its initialized context, fixed backing
storage and identity are preserved. The association roots the concrete
Scheduling and Session/DSO graph even when the public Session closes first.
Explicit Close and non-raising finalization do not drop unresolved resources.

Local rejection does not invoke the provider or establish an obligation. After
provider entry, any refusal or exception conservatively preserves the
association, even if no extra shared owner is visible. The C result preserves
the actual provider `Return` (including unknown numeric values); `UINT32_MAX`
means no Return was obtained. Ada reports negative paths as `Provider_Error`.
An explicit successful unregister on the original channel is required to
resolve uncertainty from a refused call.

Successful unregister is a **logical transition**, not proof of callback
quiescence. If an extra provider shared owner remains, Buffer property, flag
and byte access, Buffer Close, Scheduling Close and re-enable are blocked.
Another unregister also refuses: the logical unregister already succeeded.
After the extra ownership is released, the existing Buffer access/Close path
reconciles the obligation. It does not call unregister again, poll, or invoke
checkout release. Providers must honor shared ownership; the bridge cannot
prove safety for unowned addresses used outside that contract.

## Scheduling lifecycle and independent work

Known registered Buffers do not block Enable. Uncertain obligations and active
registration operations do. Standalone Disable preserves the association and
storage; it never implicitly unregisters. Incompatible synchronous provider
reentry rejects without waiting. A failed Enable/Disable does not make the
owner Attached again. If a registration cannot then be reconciled, the graph
remains retained rather than attempting speculative unregister, detach or retry.
The existing external serialization requirements for public wrapper lifetimes
still apply.

Close checks for obligations **before** terminal publication, stream stop,
or cleanup handoff. On refusal, the typed owner, queued metadata and admitted
requests remain usable; no new disable or detach is attempted. Once cleanup is
eligible, the existing Close sequence stops admission, publishes the seven
stream stops, then hands off physical cleanup to the existing lifecycle and
request machinery. No new cleanup engine is involved.

ExecuteTaskAck, TaskExecutingRep, SchedCreatedRep, UpdateTrackListResponse,
TaskEvents, ScanPerformanceReport and ChannelCommsTestRep keep independent
registrations, queues and counters. Provider callbacks during register or
unregister are admitted normally. Neither Buffer ownership transitions nor
refused Close cancel, complete or fabricate KeepAlive, CommsTest or any of the
five Scheduling-specific futures.

## Coverage and binding compatibility

The two inherited entries move `missing` → `safe_ada`: Scheduling-specific
11/11 stays 11/11; inherited 6/8 → 8/8; total 17/19 → 19/19. The opaque
SchedulingChannel type is fully represented for its applicable consumer
operations. It has no additional data getters requiring representation; its C++
layout, provider construction and destructor are not public. Unique `safe_ada`
operations remain 66. The two unique Channel Buffer methods remain partial:
Instrumentation and Track still reject them, as does acquisition Image for
application Buffers. Existing C2, HealthStatus, StackedImage and control-only
Image behavior is preserved. Production ABI remains 362 `AMS_MEL_0.1` exports,
SONAME `libams_mel_c.so.0`.

Existing Rust common views reach the adapter without new Rust APIs; the
Scheduling integration test exercises registration, refused owner Close, and
explicit cleanup through that view. Existing Python ctypes declarations and
native weak views use the same eligibility if supplied a Scheduling view;
there is no new safe Python API in this change. Open PR #277 adds Python
Scheduling separately and does not implement the native registration adapter.

Qualification uses the compiled mock only. API completeness is not universal
provider support, hardware tasking or acquisition qualification, a callback
quiescence guarantee, or ThreadSanitizer qualification.

## Preflight and qualification

The freshly fetched `origin/main` was `2d144f02c4fed3ce0520aa92411fb07764b7952a`
(tree `67bddc748a6023a046c03e2acbf7c180259255fa`, merge of #276). Standalone
Disable and all seven metadata families were present; no Scheduling Buffer
adapter was present. The upstream pins, catalog, vendor bytes and production
export map are unchanged. The #271 documentation changes were reviewed: the
PR Documentation workflow tests the current Git source and does not deploy;
the separate body qualification and scheduled live qualification are not
substitutes for the PR checks. This change does not modify workflows or
documentation publication policy.

The native matrix, sanitizer and ABI runs tested the source bytes committed in
`5f831f314223807bee0d8c207d16c7f372936a54` (tree
`1aa2ba5c1307e00416cd5f8f4257c6f980948b4d`). The Ada, Python and Rust runs
tested `e017184226feff20afa8caf8f5bfa630c5b839c6` (tree
`b3efc1b2cf3e545cea8e2c41a0c8727821d79e91`), whose only source change is an
explicit weak-view Close in the Ada reconciliation test. That change corrects
an initial GNAT warning-as-error that the view was not modified. The focused
GNAT 16.1 compile, formatter and changed-annotation checks passed afterward.

- GCC 14.2 and Clang 19.1 Debug/Release CMake trees: **1,117/1,117 each**,
  including **77** shared registration-matrix cases and the two all-stream
  rejected-Close regressions. Strict C11/C++20 warning-as-error checks passed
  for the public C header and changed native translation units. The initial
  globally forced strict build failed in `test_rf_job_tx_events.c` (the
  included product-stream test's `setenv`/`unsetenv` declarations); the
  identical failure was reproduced on detached main. The full Release rerun
  used the repository's per-target settings without changing that test.
- Clang `-fsanitize=address,undefined -shared-libasan -fno-sanitize-recover=all
  -fno-omit-frame-pointer` with leak detection enabled: **79/79** selected
  CTest cases, covering the shared registration matrix, both new all-stream
  cases, the unsupported control and the prior seven-family cases. Three
  intentionally permanently retained cases (Image callback-fail and the
  two Scheduling failed Enable/Disable cases) ran in all four normal builds
  and were not selected for the leak-free campaign. No sanitizer checks were
  suppressed. PR #274 was open; `ir_scheduling_track_delayed` separately
  reproduced its indirect function-type diagnostic on main and the feature.
  A separate **104/104** Scheduling lifecycle and metadata selection passed
  with the same sanitizer and leak settings. This is not a full-suite
  sanitizer claim.
- Seven selected concurrent, reentrant, retained, multiple-Buffer and
  metadata/request cases passed **700/700** executions on GCC Release
  (`ctest --repeat until-fail:100`) and **210/210** under Clang ASan/UBSan
  with leak detection (`--repeat until-fail:30`).
- Exact production ABI comparison used separate Release baseline/feature
  builds with tests off. Sorted `nm -D --defined-only` `ams_mel_*` type/name
  inventories matched (SHA-256
  `1c0f7678af5420fb53272f21bc77167c6d51117bf3a9fd3ca72bc02f1ae11b8c`);
  `readelf` confirmed identical names, types, bindings, visibility and
  versions, including `AMS_MEL_0.1` and SONAME `libams_mel_c.so.0` in both.
- A Python `-W error` ctypes probe against the Clang Release test facade
  passed: register, enable, preserved typed owner on refused Close,
  enabled-only refusal of unregister, parent-first Session Close, then
  Disable, unregister and independent cleanup. No Python API was added.
- `make test-native`, `make test-ada` (including the public example and
  five-family Buffer qualification), `make test-python` (**981** tests),
  `make test-rust` (including the existing common-view integration), and
  `make check-ir-api-coverage` and `make check` passed. So did
  `alr -n -C ada build`, `alr -n -C ada/tests run`, `make format-ada`,
  `make check-ada-format`, `make check-ada-docs-changed`,
  `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`, and
  `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets -- -D warnings`.
  The repository's final-newline, vendor integrity and Git whitespace checks
  passed. Native and language build trees were isolated or used serially.
- Early test iterations failed in the new all-stream fixture (malformed
  ScheduleCreated fixture, then counting destructor callbacks as live
  reports) and in two old coverage assertions still expecting `partial`.
  Both fixture issues were corrected, and the full native matrix and
  coverage rerun (**93** tests) passed. The unrelated strict-mode and
  sanitizer baseline failures above remain separate from those reruns.

## Review gates

Local disposition: **READY_FOR_INDEPENDENT_REVIEW**. On the tested source
commit `e017184226feff20afa8caf8f5bfa630c5b839c6`, all ten applicable hosted
checks passed: policy, the four native matrix jobs, build-tree isolation,
Ada, Rust, Python and the documentation build. Deploy and live verification
were skipped as expected for a PR. This qualification record is a
documentation-only follow-up; check results apply to their exact GitHub head.
Independent technical review is requested in PR #280 and remains a separate
gate. Auto-merge is disabled.
