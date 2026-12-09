# IRMEL-ADA-035 — Safe Ada Instrumentation standalone Disable

## Scope

PR #281 merged at `22161e28144e130d9ccf7fdc8e6b97e7446c86fb`.
Development started from fetched main `33d3a6ff0c75ed43517a3026c0c4e5507a245edc`
(tree `d400ca65af31348b7e84cea0248ffbb561c60955`), which also contains the Rust-only
Scheduling slice #282. The open-PR and remote-branch preflight found no overlapping
Instrumentation lifecycle work. The upstream pins and vendored bytes are unchanged.

```ada
declare
   View : AMS.MEL.IR.Channel.View := AMS.MEL.IR.Instrumentation.As_Channel (Channel);
begin
   AMS.MEL.IR.Instrumentation.Enable (Channel);
   AMS.MEL.IR.Channel.Disable (View);
   AMS.MEL.IR.Instrumentation.Enable (Channel);
end;
```

The existing weak view and `ams_mel_ir_channel_disable` dispatch through the
Instrumentation adapter and the existing `disable_attached` helper to the pinned
virtual `Channel::disable()`. No typed Disable, new declaration or export, request
engine or provider abstraction is added. Python exposes the same weak common view
but no safe Disable method; Rust has common Disable but no safe Instrumentation
owner. The existing private Python ctypes and raw Rust sys bindings can dispatch
the same native operation; the compiled C regression qualifies that shared path.
Track and acquisition Image still reject standalone Disable. Instrumentation's
inherited CommsTest metadata registration and both application Buffer transitions
remain unsupported.

## Lifecycle and failure

Attached Disable is a no-op (including after a successful Disable); duplicate Enable
while Enabled is also a no-op. An actual Enable attempt moves Attached → Enabling
and owes one cleanup Disable. Enabled → Disabling consumes that obligation even if
the provider refuses or throws. Only actual provider Success publishes Attached;
all other outcomes fail the lifecycle. Re-enable starts a new cycle. Both provider
calls run outside the family mutex with a retained channel and a counted Session
graph claim. Incompatible reentry rejects during transient states. Provider outcome
publication cannot undo terminal Close. Keep the existing external serialization
of a public wrapper against its own Close; distinct weak views can race typed Close.

An actual provider Return, including an unrecognized value, is preserved separately
from bridge status. `UINT32_MAX` is the no-Return sentinel (including no-op and
exception); a local no-op does not manufacture provider Success. Provider refusal
maps to Ada `Provider_Error`. A failed standalone attempt is sticky and never
replayed by Close. If detach succeeds, Close consumes the owner but still reports
the earlier failure. Close-only Disable retains its existing retry behavior after
failed detach; its earlier failure is now reported even when a retry later disables
and detaches successfully. This is an error-reporting correction, not a retry-policy
change. Failed detach retains the synchronous owner for explicit retry or permanently
retains the orphaned deferred graph. Metadata failure survives a successful retry.
Finalization remains non-raising and is not a substitute for explicit cleanup.

## Requests, metadata and teardown

The three genuine provider futures (InstrumentationLevelCmd, KeepAlive, CommsTest)
keep independent claims. Attached still admits both common sends, capabilities and
an eligible InstrumentationReport registration. Typed submission requires Enabled.
Standalone Disable neither cancels nor completes futures; closing a request observer
does not cancel it either. Completion and metadata use independent paths. The existing
report, explicit rejection, timeout and native/provider error outcomes are unchanged.

The callback still copies Command_ID and Size as unsigned 32-bit, Timestamp_NS as
signed 64-bit nanoseconds, and Normal/Debug Priority. Its one-shot registration,
FIFO, counters and independently returned reports survive successful Disable.
Mock Enable and Disable synchronously deliver distinct reports through the actual
provider callback; the registration is not repeated on re-enable.

Metadata counts observed bridge entries, including inactive entries. After any
pre-admission pause the callback checks Active again under the leaf lock and holds
that lock across the four scalar reads and queue publication. Close acquires the
same lock, so admitted copies finish and subsequent frames do not read provider
payloads. It does not wait for unadmitted frames before detach. Bridge callback
completion uses atomic wait/notification, not a condition-variable predicate
updated outside its mutex. Admission, bridge frame accounting and the enclosing
provider invocation frame are distinct. Standalone Disable promises no quiescence.

Close publishes Closed and snapshots metadata under the lifecycle lock; it
deactivates metadata and wakes receivers outside that lock before handing deferred
cleanup to the last counted claim. A final release during the handoff leaves cleanup
to Close. Queued copies drain before stopped/failed status. Session and provider code
stay retained through channel destruction and the remaining bridge callback drain.
The native handoff fixture pauses a callback before its payload read, completes the
last request while Close is paused, and retires the original payload at detach before
releasing the callback. Test-side provider controls retain a loader reference for each
invocation, releasing it before unload assertions.

## Coverage

Only `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::disable()`
changes classification (`partial → safe_ada`). Instrumentation-specific operations
stay **2/2**, inherited **4/8 → 5/8**, total **6/10 → 7/10**. Instrumentation remains
partial for the three unsupported inherited registrations/transitions. Unique
Channel Disable remains partial (Track still lacks standalone Disable), Scheduling
remains **19/19**, unique safe Ada operations remain **66**, and production exports
remain **362**. No duplicate unique-operation credit is added.

## Qualification boundary

The tests use compiled mock providers. They do not establish real-provider or hardware
behavior, callback quiescence on Disable, or success of a subsequent real Enable.
Provider C++ ABI compatibility remains necessary. No ThreadSanitizer claim is made.

## Local qualification record

Native qualification used `455a31e3c590c7f02ced0886fdb886ed85a43cee`, tree
`cbca4986552520698190efb2614b09d38cb4bd92`. The subsequent Ada-test correction
`c7bee8588df83f570a206b3331f23cc90a269f5b`, tree
`ea7c16847a7494069b29abaed02c6faa3f783236`, leaves all native, Python, Rust,
vendor, coverage and public Ada source bytes unchanged. Local logs are under
`/tmp/irmel035-logs`. The ordinary Make/Alire commands use serial qualification;
the compiler matrix, sanitizers, ABI comparison, Clippy and docs have isolated
outputs.

- `make format-ada`, `make check-ada-format` and `make check-ada-docs-changed`
  passed after the Ada fixture correction; four documented declarations checked,
  no annotation gaps. The public Ada smoke suite passed on `c7bee85` against
  the isolated Clang Debug test facade and mock, including the #281 complete
  Scheduling example and its negative companion. Those two executables also
  passed 30 times each against the production facade.
- The standalone `make test-ada` rerun and `make check` passed on `c7bee85`.
  The aggregate check included both build-isolation directions,
  **1,141/1,141** native tests (GCC Debug), Ada formatting, coverage, and the
  complete public Ada suite. `alr -n -C ada build` and
  `alr -n -C ada/tests run` both passed on the same compiled source.
- GCC 14.2 Release and Clang 19.1 Debug/Release: **1,141/1,141** per build.
  Each repeated 26 focused cases 25 times (1,950 total), including the pre-existing
  Instrumentation/Track held-callback cases. The final Clang Debug integration
  selection passed **588/588** (Scheduling/shared Disable, Buffer and Comms
  cases), with 1,300 more executions of 13 selected ownership and lifecycle
  cases. The ordinary `make test-native` initially passed **1,140/1,140**
  before the additional deferred sticky test; the native prerequisites of the
  Python and Rust Make targets both passed **1,141/1,141** on the final native bytes.
- Strict C11 and C++20 syntax checks (`-pedantic-errors -Wall -Wextra -Werror`)
  passed with GCC and Clang for the affected translation units and public C
  header. The C regressions use active checks under `NDEBUG`.
- Clang ASan/UBSan: **636/636** broad focused cases with leak detection off
  (includes intentional retention); **45/45** with leak detection on, excluding
  the intentional deferred detach retention cases; and **500/500** repeats
  with leak detection on. No sanitizer suppressions. The handoff test retires
  the original payload before releasing a pre-admission callback; successful
  detach and eventual unload are observed after the callback exits.
- `make test-python`: **1,002 passed**, plus `compileall`. `make test-rust`:
  **834 passed**, 16 ignored, zero failures. Rust formatting and workspace
  all-target Clippy with `-D warnings` passed against the unchanged Rust
  sources and independently built production facade.
- `make check-ir-api-coverage`: **94 controls passed**. Direct vendor integrity
  verified all 825 vendor files; `git diff --check` and final newline checks
  passed. The vendor tree remains `47a16b10c1382f84814d63549f1d082c852d1c79`.
- The test-disabled GCC Release baseline (`33d3a6f`) and feature production builds
  have identical dynamic symbol names/types/versions and version definitions:
  **362 → 362**, `AMS_MEL_0.1`, and identical SONAME `libams_mel_c.so.0`.
  Sorted `nm -D --defined-only` type/name inventory SHA-256 (including the version
  node) is `f0c2a5bb6b308eeeeab4ce4dd524a1eb95b617c0450e8eb86a2f078ac760955f`.
  The export map and public declarations did not change; C and Ada API edits
  are documentation comments only.
- `make docs` passed on `c7bee85` with GNATdoc 26.0.0 and the pinned enhancer
  0.1.8, building and verifying 3,176 manifest files in current-Git source
  mode. GNATdoc reported 5,438/5,450 documented elements and 123 advisory
  warnings across the project. The generated Channel and Instrumentation
  annotations describe re-enable and retained report consumption.

### Initial failures (not counted as passes)

- The first fixture runs misinterpreted the cumulative worker-owner destruction
  probe and omitted its already-destroyed, unadmitted inputs. The final checks
  use exact cumulative counts. The coverage checker rejected an internal
  adapter named as export evidence; the final inventory uses the existing public
  export, with native and Ada regression evidence for the new inherited edge.
- At `4133141` Clang rejected the new C source's missing final newline; an
  independent strict probe also omitted CMake's pinned Boost include path.
  The newline-only correction is `bd95639976e6a01feb55467e78d38b1e9551ec2f`,
  tree `de1baf26786f435c7c4d6648708d42083f17ca23`; strict reruns use CMake's
  actual include flags. The first sanitizer execution failed to load Clang's
  shared runtime; the passing reruns use its actual `lib/linux` directory.
- The first docs build rejected a locally installed wheel with the wrong origin
  metadata. Fresh output and the verified pinned release installation passed,
  without changing the provenance policy or checker.
- The first `make test-ada` on `455a31e` raised the expected `Provider_Error`
  before entering the inner block's handler. `c7bee85` moves the handler to an
  enclosing block, also covering the terminal metadata negative test. The
  public smoke rerun above passed without changing the production behavior.

## Disposition

**READY_FOR_INDEPENDENT_REVIEW**: all required local qualification passed. The
delivery commit adds this qualification record only. Hosted CI and independent
technical review remain separate gates. Auto-merge is disabled.
