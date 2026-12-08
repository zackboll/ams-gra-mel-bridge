# IRMEL-ADA-034 — Scheduling consumer completeness

## Consumer guide

1. [Open a Session](../ada/src/ams-mel.ads), then use
   [Discovery.Capabilities](../ada/src/ams-mel-ir-discovery.ads) before choosing
   a channel. Discovery is the only public Control capability query; it is
   used in addition to the Scheduling and common packages. Advertisement is
   not proof that attachment or any individual operation will succeed.
2. Use [Scheduling.Create_Config, Open, As_Channel and Capabilities](../ada/src/ams-mel-ir-scheduling.ads#L24).
   The typed owner starts Attached; the common view is weak. A schedule depth
   of zero is a valid provider value, not an absent capability. Allocate and
   initialize an independent [Host_Buffer](../ada/src/ams-mel-ir-buffer.ads#L45),
   and [register it](../ada/src/ams-mel-ir-channel.ads#L437) while Attached.
3. Opt in to each supported [Scheduling stream](../ada/src/ams-mel-ir-scheduling-metadata.ads#L45)
   and [common communications stream](../ada/src/ams-mel-ir-channel-metadata.ads#L17)
   separately. An actual provider attempt consumes that stream's one-shot even
   on refusal. Enable and submit [typed commands](../ada/src/ams-mel-ir-scheduling-commands.ads#L125)
   and [common requests](../ada/src/ams-mel-ir-channel.ads#L530). Keep request
   observers separate from metadata consumers. Timeout is not cancellation;
   a provider Return, a receipt and a callback acknowledgement have different
   meanings. None proves physical execution or acquisition.
4. Use [standalone Disable](../ada/src/ams-mel-ir-channel.ads#L463) to return to
   Attached. Queued events and callback registrations survive. Unregister each
   Buffer on the original channel and reconcile ownership before accessing its
   storage, re-enabling, or closing the typed owner (known registered Buffers
   can remain across Enable; unresolved ownership cannot). Terminal Close
   stops admission but permits queue drain. Release the Session, weak view and
   request/metadata observers separately; copied values remain valid.

The [complete runnable example](../ada/tests/src/ams_mel_ir_scheduling_complete_example.adb)
and [negative companion](../ada/tests/src/ams_mel_ir_scheduling_complete_negative.adb)
run under `make test-ada` and the smoke main used by `alr -n -C ada/tests run`.
To run either directly after the builds, from the checkout root:

```sh
LD_LIBRARY_PATH="$PWD/native/build/lib" \
  ada/tests/bin/ams_mel_ir_scheduling_complete_example \
  "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The argument is the compiled mock library, not a real-provider configuration.
The fixture values are inert. The tests invoke no private C handles, failpoints,
raw pointers or mock control functions.

## Traceability (19 consumer operations)

The IR pin is `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`; Common MEL is
`f6908437d8fd2f7fb69896f9eb9cfd272d10c439`, tree
`f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`. `S` and `C` below refer to the
byte-identical [SchedulingChannel.h](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h)
(blob `f11932ac09f2644aa47b00ed7623bb3b8ca9ddf2`) and
[Channel.h](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h)
(blob `621238ed2d3512ac92d13d0558587ef875f51414`).
Line links identify the exact declarations, including argument names and qualifiers.
`decl/body` refers to lines in `ada/src/ams-mel-ir-<unit>.ads/.adb`.
All ABI entries below have prefix `ams_mel_ir_` and are declared in
[abi.h](../native/include/ams_mel/abi.h). Each dispatch ends at the corresponding
virtual overload in [MockSchedulingChannel](../native/tests/mock_provider.cpp#L6383).
All rows have positive evidence in the complete Ada example. The additional
test names below identify native C cases, or groups of cases, through the named
CTest prefix. Construction, discovery and destruction are not part of the 19.

| Pinned declaration | Public Ada (decl/body) | C ABI entry → production dispatch | Supporting positive, negative and lifetime evidence |
|---|---|---|---|
| [S:106 `exec(AbortTask)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L106) | `Scheduling.Commands.Exec_Abort` 259/206 | `scheduling_exec_abort` → `ir_scheduling.cpp:415`, typed `exec` | `ir_scheduling_abort_*`: success, delayed, rejection, throw, pending Close; companion rejects before Enable and succeeds after re-enable. **R** |
| [S:122 `exec(IRSTStareTask)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L122) | `Scheduling.Commands.Exec_Stare` 219/156 | `scheduling_exec_stare` → `ir_scheduling.cpp:441`, typed `exec` | `ir_scheduling_stare_*`: success, exact conversion, failed admission, delayed/closure, invalid future and detach failure. **R** |
| [S:114 `exec(IRSTScanTask)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L114) | `Scheduling.Commands.Exec_Scan` 172/110 | `scheduling_exec_scan` → `ir_scheduling.cpp:467`, typed `exec` | `ir_scheduling_scan_*`: success, complete ScanParam, refused state, delayed/closure, invalid Return and detach failure. **R** |
| [S:130 `exec(IRSTTrackTask)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L130) | `Scheduling.Commands.Exec_Track` 125/49 | `scheduling_exec_track` → `ir_scheduling.cpp:493`, typed `exec` | `ir_scheduling_track_*`: success, all 255 stored entries, rejection, admission/resource, observer Close and delayed completion. **R** |
| [S:47 `send(PrioritizedTrackListCmd)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L47) | `Scheduling.Commands.Send_Prioritized_Tracks` 367/353 | `scheduling_send_prioritized_tracks` → `ir_scheduling.cpp:519`, typed `send` | `ir_scheduling_prioritized_*`: exact vector and independent count, receipt alternatives, MEL error, cached wait, update independence and Close. **R** |
| [S:63 `registerMetadataCallback(ExecuteTaskAck)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L63) | `Scheduling.Metadata.Open_Execute_Task_Ack` 45/48 | `scheduling_execute_task_ack_open` → `ir_scheduling_execute_task_ack.cpp:305`, exact overload | `ir_scheduling_execute_task_ack_*`: sync, malformed, refusal, in-flight; companion duplicate attempt; complete example capacity-one drop. **M** |
| [S:55 `registerMetadataCallback(TaskExecutingRep)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L55) | `Scheduling.Metadata.Open_Task_Executing` 199/198 | `scheduling_task_executing_open` → `ir_scheduling_task_executing.cpp:405`, exact overload | `ir_scheduling_task_executing_*`: ten-field sync, malformed, refusal, retained invocation and independent acknowledgement registration. **M** |
| [S:71 `registerMetadataCallback(SchedCreatedRep)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L71) | `Scheduling.Metadata.Open_Schedule_Created` 298/378 | `scheduling_schedule_created_open` → `ir_scheduling_schedule_created.cpp:249`, exact overload | `ir_scheduling_created_*`: nested fields, empty/large vector, malformed, admitted-copy drain and detach failure. **M** |
| [S:79 `registerMetadataCallback(UpdateTrackListResponse)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L79) | `Scheduling.Metadata.Open_Update_Track_List` 353/493 | `scheduling_update_track_list_open` → `ir_scheduling_update_track_list.cpp:231`, exact overload | `ir_scheduling_update_*`: complete receipt, malformed, copy drain, concurrent copy/observer Close and provider failure. **M** |
| [S:86 `registerMetadataCallback(TaskEvents)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L86) | `Scheduling.Metadata.Open_Task_Events` 434/617 | `scheduling_task_events_open` → `ir_scheduling_task_events.cpp:236`, exact overload | `ir_scheduling_events_*`: sync, enum and null controls, optional refusal, overlap and copy drain. **M** |
| [S:94 `registerMetadataCallback(ScanPerformanceReport)`](../native/vendor/ir-mel/include/irmel/library/scheduling/SchedulingChannel.h#L94) | `Scheduling.Metadata.Open_Scan_Performance` 479/741 | `scheduling_scan_performance_open` → `ir_scheduling_scan_performance.cpp:228`, exact overload | `ir_scheduling_performance_*`: both complete ScanParams, malformed members, copy drain; companion receives actual `Not_Supported` and continues. **M** |
| [C:56 `enable()`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L56) | `Scheduling.Enable` 56/87 | `scheduling_enable` → `ir_scheduling.cpp:819`, `channel->enable()` | `ir_scheduling_foundation_*`, `channel_disable_scheduling_*`: explicit/idempotent Enable, reentry, refusal and fail/Close precedence. **L** |
| [C:59 `disable()`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L59) | `Channel.Disable` 463/58 | `channel_disable` → `scheduling_access` → `channel_disable.hpp`, `channel->disable()` | `channel_disable_scheduling_*` and `ir_scheduling_performance_sched-disable031-metadata`: repeat/no extra dispatch, deferred Close, failed detach and all-stream continuity. **L** |
| [C:62 `getCapabilities() const`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L62) | `Scheduling.Capabilities` 66/100; `Channel.Capabilities` 651/338 | `scheduling_get_capabilities` / `channel_get_capabilities` → `scheduling_capability` (`ir_scheduling.cpp:316`) | `ir_scheduling_foundation_*`: copied depth zero/MAX, provider throw, closed view; example and companion retain snapshots. **L** |
| [C:35 `sendKeepAliveRep()`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L35) | `Channel.Send_Keep_Alive` 530/91 | `channel_send_keepalive` → common submit (`common_channel_requests.cpp:299`) | Foundation request/admission/throw cases; `scheduling_buffer_*` times out with all seven futures pending despite callback delivery. **R** |
| [C:40 `send(ChannelCommsTestReq)`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L40) | `Channel.Submit_Comms_Test` 590/209 | `channel_submit_comms_test` → common submit (`common_channel_requests.cpp:326`) | Foundation common request and cached waits; `comms_metadata_*` future-only and callback-only controls; `scheduling_buffer_*` held future. **R** |
| [C:50 `registerBuffer(shared_ptr<Buffer>)`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L50) | `Channel.Register_Buffer` 437/48 → `Buffer.Register_With_Channel` | `channel_register_buffer` → `scheduling_access` → `channel_buffer_registration.hpp` | `channel_buffer_registration_scheduling_*` and `scheduling_buffer_*`: exact Buffer, multiple, admission, protected access, provider refusal/reentry and Close guard. **B** |
| [C:53 `unregisterBuffer(shared_ptr<Buffer>)`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L53) | `Channel.Unregister_Buffer` 450/53 → `Buffer.Unregister_From_Channel` | `channel_unregister_buffer` → same adapter and exact provider `unregisterBuffer` | Same native groups: normal, wrong identity, failure/throw and retained owner reconciliation; companion verifies restored bytes. **B** |
| [C:68 `registerMetadataCallback(ChannelCommsTestRep)`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h#L68) | `Channel.Metadata.Open` 17/29 | `channel_comms_metadata_open` → temporary claim and `registerMetadataCallback` (`common_channel_requests.cpp:419`) | `comms_metadata_common-meta-scheduling-*`: separate one-shot, both IDs, callback-only/future-only, Disable, drain and deferred detach. **M** |

- **R — requests:** typed commands require Enabled; inherited requests also
  admit Attached. Enabled is admission, not provider support. Upstream
  `ErrorOr` rejection is distinct from a successful future containing a negative
  `Return` or a rejected `TrackListResponse` receipt. An observer owns no
  cancellation route; pending claims retain the Session/channel/provider graph.
- **M — metadata:** each stream has independent state and an opt-in attempt.
  `TaskEvents` and `ScanPerformanceReport` are optional; the other specific
  overloads carry `RequiredIfIRSTTrackTasking` or `RequiredIfTrack`. Even a
  required common overload can be refused by the provider. No upstream
  unregister exists. Streams own queue state, not the typed channel.
- **L — lifecycle/snapshot:** provider failures are observable; the weak view
  has no provider ownership. Capability values and nested collections are
  copies, not provider handles. Attached does not mean that metadata stopped.
- **B — Buffer:** an exact independently allocated, same-Session application
  Buffer; not an acquisition lease, generic device address, or image source.
  Provider refusal leaves uncertainty until explicit reconciliation. No new
  ownership or callback quiescence guarantee is inferred from logical success.

## Integrated observations

The isolated `registration020-scheduling-complete` mock scenario reuses the
qualified registration and payload builders. Synchronous provider lifecycle
callbacks carry four distinct sequence markers (Enable, Disable, re-enable,
Disable). All seven queues start empty; command/KeepAlive/CommsTest completion
leaves their counters unchanged. The first Disable leaves both markers in six
capacity-two FIFOs and drops only the incoming marker in the capacity-one Ack
FIFO. All seven deliver again after re-enable. After terminal Close all seven
drain their last report and then signal `Stream_Stopped`. The example checks
both ScanPerformance members and a nested activity whose reported scalar count
is independent of vector length. Slice tests cover the other fields and malformed
inputs; the lifecycle fixture does not replace those controls.

The [native all-seven Buffer test](../native/tests/test_ir_scheduling_scan_performance.c#L650)
holds all seven genuine provider futures. Callback delivery and refused Close
leave them pending; explicit provider release completes them. The slice tests
cover timeout, cached Wait, ErrorOr rejection, negative Return and typed receipts,
including retention with the observer abandoned. The inherited rejection
conversion is also checked on the shared common engine by `Test_Rejections`
and the C2 parity cases in `test_public_common_channel.c`. The new negative companion
uses only public Ada calls; optional ScanPerformance refusal is an actual
provider `NotSupported`, followed by TaskEvents registration and KeepAlive
success on the same owner. Existing absence, incompatible/null attach, sticky
Enable/Disable failure, Buffer refusal and unresolved detach controls are retained.

## Ownership and concurrency audit

- [SchedulingState and cleanup](../native/src/ir_scheduling.cpp#L127) own the
  typed and base channel references plus Session. The [weak facade](../native/src/common_channel_requests.cpp#L336)
  cannot hold that graph alive. Enable and [standalone Disable](../native/src/internal/channel_disable.hpp)
  reserve a transient lifecycle state and a counted claim before unlocked provider
  entry. An already Attached Disable is a no-op. Capability query serializes
  with cleanup via the family lock. Typed/public handle use still follows the
  documented external serialization rules; no concurrent use-after-Close of
  the same Ada wrapper is supported.
- [Request admission](../native/src/ir_scheduling.cpp#L350) and the common
  completion engine hold counted graph claims across provider dispatch and
  pending work, including launch/allocation failure retention. Common metadata
  registration also claims that lifecycle accounting across provider entry.
  The six typed registrations use a graph and channel reference across the
  unlocked registration call; they require serialization against same-owner
  Close. Do not extrapolate the common registration/Close protocol to a race
  on a typed registration call.
- [Buffer registration](../native/src/internal/channel_buffer_registration.hpp)
  reserves the persistent count and operation flag together with the Buffer's
  association before provider entry. It does not borrow request accounting.
  Reconciliation checks that provider shared ownership is relinquished before
  decrementing the obligation. [Typed Close](../native/src/ir_scheduling.cpp#L880)
  refuses these obligations before publishing any terminal state; it cannot
  accidentally stop active streams on that path.
- For an eligible Close, terminal publication prevents new admission. The six
  `scheduling_*_stopped` calls and common `deactivate()` happen outside the
  lifecycle lock and before the deferred cleanup flag is published. The last
  counted claim cannot run physical cleanup before that handoff. Created,
  Update, Events and Performance drain admitted payload copies before provider
  disable/detach; Ack and Executing keep their established post-channel-destruction
  bridge drains; Comms serializes admission/copy with its leaf state. Queued
  copies precede terminal status, including on failed detach. Neither those
  drains nor standalone Disable extend to the provider-owned invocation frame
  outside the bridge callback. Provider lifetime/code residency must cover it.
- Failed synchronous detach retains the typed owner for retry; a failed deferred
  detach retains the graph without a public owner. The Ada limited-controlled
  finalizers try non-raising cleanup; they cannot waive unresolved Buffer
  obligations, force a provider release, or replace explicit teardown.

## Inventory, ABI and remaining roadmap

The pinned audit and reviewed classification/implementation anchors did not
change. The inventory adds the integrated evidence to its qualifications,
not as new classified bindings. Scheduling commands 5/5, metadata 6/6,
inherited 8/8, total **19/19**; `SchedulingChannel` stays `safe_ada`. Unique
operations: **66 safe**, 11 partial, 7 missing, 64 provider-only (148 total).
The five globally partial inherited Channel declarations (Enable, Disable,
Buffer register/unregister and Comms metadata) stay partial. Enable has both
typed and acquisition-dependent paths, not universal acquisition parity.

- **Missing unique operations (7):** Health LFStatus; Image CandidateObjectMessage,
  CandidateObjectPreProcMessage and LOS3D callbacks; StackedImage LOS3D callback;
  StackedImageListener ordinary `onImage` override (upstream no-op) and
  `onImageStack`. Neither stack declaration is reclassified to shrink the audit.
- **Partial unique operations (11):** Buffer address/image-address/release;
  the five Channel declarations above; Control attach and detach; ImageListener
  `onImage`. This includes restricted image/host profiles, not missing
  Scheduling features.
- **Missing inherited exposures (8):** each of Instrumentation and Track lacks
  standalone Disable, both Buffer transitions and common CommsTest metadata.
- **Provider-only (64):** factory/registry/loader, interface negotiation,
  utility/security helpers and provider object destructors remain outside the
  consumer binding count. The inventory retains their exact declarations.
- **Representation limits:** Mono8 single-band acquisition, no stacked
  acquisition or universal Buffer device/address/release semantics, missing
  LF/LOS3D type closures, and pinned `TempPoint.tempError` with no published
  getter. Enum families do not imply implemented capabilities.

Next slice: Instrumentation standalone Disable with its own reentry, failure,
pending work and detach qualification. Continue the remaining inherited gaps
individually rather than granting family support by inference. Keep StackedImage
acquisition and the LOS3D closure separate from lifecycle adapters.

## Public documentation audit

The current IR Workflows page resolves all six Scheduling/common/Buffer package
links to the actual generated reference. The reference carries ownership,
admission, wait/return, and failure descriptions; some older declarations
document provider errors in prose rather than an `@exception` annotation.
GNATdoc also reports pre-existing summary warnings on tag-only declarations
(e.g. prioritized result accessors and activity collection accessors); their
parameter and result semantics remain in the spec. The qualification does not
infer undocumented guarantees from the renderer.
Source correspondence was checked against the generated schema-2 ledger:
the five typed submissions, all seven metadata registrations, common service
operations and Buffer access operations inspected have direct operation-body
links. `Scheduling.Capabilities` and `As_Channel` have the existing
unsupported/nonconformant profile omission; use the package body or the
linked common capability operation. `Create_Config` and the Stare/Scan/Track
`Wait` expression completions also have no direct body link by current policy.
These are known navigation limitations, not missing consumer operations.

## Qualification record

Baseline: merged #280 `e108396b95d3d8515618fd34087cb31632f47a70`, tree
`6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027`; it contains the final #280
feature tip and merged #274 `7a7520ea91c5917d6e32cd905950220ad70d1dbc`.
The canonical mock function declaration and corrected caller types plus the
Python synchronization regressions are unchanged from #274. The integrated
source is `a941bba1480169cb479c366b63b09449a9264729`, tree
`42e397c72bd0158f781dbd4af0d98271b256e201`.

While qualification ran, main merged Python Scheduling foundation #277:
`cd687db92544d654abab639b60caeb9519e20002`, tree
`fe5807c27b27def81c6c98fd83ea2c850539cd53`. The reconciled integration
source is `b60500508a9071c96f86b70c552b1404d24b9b9f`, tree
`5bd76dbe9902fe2747b927465e02b21aaf1544dc`. The only differences from the
initial integration source are Python plus its qualification report; native,
Ada and Rust qualification input bytes, build scripts, vendor, coverage and
authored portal inputs are identical. Python and the multi-language docs build
were rerun on the reconciled source. An isolated Python test-only correction
followed at `3c9c060527ddbaa342a927cc6c002bfab4f3b2c7`, tree
`85ff974564f17ff7a09c4416ff485096028268c0`. This changes no documentation
generation input, production code or compiled test input. The final record
is a Markdown-only addition to that tree.

Separate baseline/candidate test-disabled GCC Release builds gave identical
`readelf --dyn-syms --wide` defined `ams_mel_*` size/type/binding/visibility/name
and version inventories: **362** `AMS_MEL_0.1` exports; sorted inventory SHA-256
`300e2074dd02ff97a2681ecdbf1626bece012f5bcef9f536afa0af62bf2b9356`.
`readelf -d` reported `libams_mel_c.so.0` in both. No production C/C++ source,
public Ada declaration, vendor bytes, upstream pin, checker or existing negative
control changed. No documentation publication policy changed.

Independent inventory check: extract the pure virtual declarations directly
from both vendored headers, compare exact normalized signatures to the pinned
catalog, verify both Git blob and content SHA-256 identities, then match the
eight inherited coverage IDs and the eleven specific entries against the
reviewed classifications. The result matched **11 + 8**; the vendor subtree
is `47a16b10c1382f84814d63549f1d082c852d1c79` on both sources.

Qualification used separate detached worktrees for the ordinary Make, Alire,
documentation and baseline builds, plus separate test-disabled Release ABI and
Clang Debug sanitizer build directories. Tools included GCC 14.2.0, Clang
19.1.7, CMake 3.31.6, GNAT 16.1.0, GPRbuild crate 26.0.1, GNATformat 26.0.0,
Alire 2.1.1, Python 3.13.5 and Rust 1.98.1.

| Local check | Observed result |
|---|---|
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed` | Exit 0; no public specification edits. |
| `make check-ir-api-coverage` | Exit 0; 93 checker tests, including existing negative controls. |
| `make test-native` | 1,117/1,117. |
| `make test-ada` | Exit 0; both new processes also ran against the production facade. |
| `make check` | Exit 0; production/test build isolation, native and Ada suites, formatting, final newlines and whitespace checks. |
| `make test-python`; reconciled Python suite and `compileall` | 981/981 on the initial integration tree; 1,002/1,002 on the corrected reconciled tree, including the #274 Track synchronization regressions. |
| `make test-rust` | Exit 0; 790 passed, 16 ignored (not counted as passes), zero failures. The prerequisite native suite also passed. |
| `alr -n -C ada build`, `alr -n -C ada/tests run` | Both exit 0; the smoke main spawned and checked both new executables. |
| Direct example and companion, production facade plus compiled mock | Both passed; 30 executions each, 60/60. |
| Native Scheduling/shared regression selection | 564/564 on GCC; 600/600 executions of six selected ownership and lifecycle cases (`--repeat until-fail:100`). |
| Clang ASan/UBSan native, leak detection off for intentional retention cases | Baseline 487/487 Scheduling/Disable/Comms/Buffer-integration cases; candidate 564/564 including the broader shared Buffer matrix. |
| Clang ASan/UBSan native, leak detection on | Baseline 10/10 targeted Stare/Scan/Track cases including the original four Track indirect calls; candidate 35/35 targeted cases and 180/180 repeated ownership/lifecycle executions. |
| Direct public example and companion, ASan/UBSan native facade and provider, leak detection on | Both passed; 30 executions each, 60/60. Ada executables themselves were not sanitizer-instrumented. |
| `make docs`, pinned GNATdoc 26.0.0 and enhancer 0.1.8 | Current-Git build/verification passed on both trees; 3,148 manifest files after #277, source mode 2, non-deployable. GNATdoc: 5,438/5,450 documented elements and 123 advisory warnings across the project. |
| `make test-docs-ci` and six-package generated navigation audit | Both passed; existing negative checks unchanged, including portal destinations. |
| `make test-documentation-source` | 11/11 current-source controls with the pinned environment. |
| `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`; `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets -- -D warnings` | Both exit 0 against the hosted-compatible production configuration. |

Sanitizer flags for native C and C++ were
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan`
with `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. The Clang runtime was on
the library path and preloaded for the Ada executables. The broader selection
used `ctest --no-tests=error --output-on-failure -R
'^(ir_scheduling_|channel_disable|scheduling_buffer_|comms_metadata_|channel_buffer_registration)'`.
The leak-detecting native selection covered the affected compound request
lifecycle paths, Scheduling Buffer matrix except intentionally retained failed
Enable/Disable cases, all-stream Disable and shared communications regressions
except the intentional failed deferred detach path. No sanitizer suppressions
or compile-time exclusions were applied. No whole-suite leak or TSan claim.

Initial documentation attempts failed on a stale cached enhancer and reuse of
its partial output directory, respectively. The passing build used the official
pinned wheel and fresh output; neither failure is included in the pass counts.
An exploratory direct run of the old `test_scheduling_*links.py` fixtures
failed in setup on both baseline and candidate: they load the raw config
before `docs/gnatdoc-body-native.json` is generated. These are not the current
documentation gate. No passes are claimed for that invocation; the current
Git source build generates and independently verifies the body ledger.

### Separately committed calibration test correction

The first reconciled Python run was not a pass. It omitted the RF missing-symbol
provider fixture, and separately the calibration configuration
`finalize-observer` child exited with SIGSEGV. The missing fixture was built
without changing the suite. The SIGSEGV reproduced on unchanged merged main
(14/200) and the uncorrected integrated tree (9/200) with their respective GCC
Debug test facades and mock providers. Reproduce from each checkout after a
contract-test build (the failure was intermittent):

```sh
export PYTHONPATH="$PWD/python"
export AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
for run in $(seq 1 200); do
    python3 -W error python/tests/test_ir_calibration_configuration_command.py \
        --child finalize-observer
    printf '%s %s\n' "$run" "$?"
done
```

The test acquired its release function through `RTLD_NOLOAD`, closed that
reference, and later invoked the function after public parent closure. The
function wakes the last native workers and can outlive their DSO retention.
The corrective commit keeps an explicit loader reference for the invocation
only, following the existing CalibrationStatus test pattern. It drops the
reference before the original reclamation, exactly-once unload and ordering
assertions. No bridge code, request semantics or negative controls changed.
The corrected child passed 200/200 repetitions with the GCC test facade and
200/200 with the Clang ASan/UBSan native facade and mock (leak detection off
for that CPython campaign; the Scheduling leak campaigns are separate).
The complete corrected Python suite and byte-compilation passed. Neither the
initial missing-fixture attempt nor the uncorrected intermittent failures are
included in any pass count.

## Disposition

`READY_FOR_INDEPENDENT_REVIEW` after local qualification. No unresolved
blocking Scheduling lifecycle or ownership defect was found. The legacy
documentation fixture setup and existing navigation omissions above are
not production lifecycle defects. Hosted CI and independent review are
separate gates; local results do not imply a hosted pass.

**Complete safe Ada Scheduling consumer API exposure, qualified against the compiled mock provider.**

This does not establish real-provider interoperability, hardware acquisition,
physical task execution, universal support or ThreadSanitizer qualification.
