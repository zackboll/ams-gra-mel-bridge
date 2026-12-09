# IRMEL-ADA-039 — Safe Ada Track inherited ChannelCommsTestRep reception

## Using the existing receiver

```ada
declare
   View : AMS.MEL.IR.Channel.View := AMS.MEL.IR.Track.As_Channel (Channel);
   Stream : AMS.MEL.IR.Channel.Metadata.Comms_Metadata_Stream :=
     AMS.MEL.IR.Channel.Metadata.Open (View);
begin
   AMS.MEL.IR.Track.Enable (Channel);
   declare
      Report : constant AMS.MEL.IR.Channel.Comms_Test_Report :=
        AMS.MEL.IR.Channel.Metadata.Receive (Stream, Timeout_Milliseconds => 1_000);
   begin
      null; -- Consume Report independently of any request future.
   end;
end;
```

The existing C operations are `ams_mel_ir_channel_comms_metadata_open`,
`ams_mel_ir_channel_comms_metadata_receive`,
`ams_mel_ir_channel_comms_metadata_get_counters` and
`ams_mel_ir_channel_comms_metadata_close`. They retain the original
`ams_mel_ir_channel_comms_test_report_v1` representation:

| Pinned upstream getter | C field (`uint32_t`) | Ada `Comms_Test_Report` field |
| --- | --- | --- |
| `getCommandID()` | `command_id` | `Command_ID` |
| `getRequestID()` | `request_id` | `Request_ID` |

Both scalars retain all bits, including zero and maximum; the FIFO preserves
duplicates and descending identifiers. There is no channel-ID field: the
receiver identifies the associated channel. The bridge does not route or
correlate reports. The mock's direct Track send invokes the installed Track
callback. A C2 send can route to Track through the mock table using selector 0,
derived from the pinned `ChannelType::IRSTTrack` ordinal. This is a fixture
selector, not a universal channel identity.

## Two independent Track receivers and four requests

`Track.Metadata` still queues IRSTTrackReport, advertised CandidateObjectMessage,
optional RequestSystemTrackData and optional CandidateObjectPreProcMessage, in
successful enqueue order. Its registration policies, versioned views and
variable-length owned payloads are unchanged. `Channel.Metadata` uses the shared
`CommsMetadataState` scalar FIFO, with a separate one-shot, capacity, counters,
payload gate, failure state and public owner. Neither becomes invalid when the
other is closed or fails to register.

Common registration is explicit, without a capability gate, and can start only
while Attached or Enabled. Invalid arguments and preparation failures do not
consume it. Actual provider entry consumes the one-shot, including a refusal,
unknown Return or exception. This applies through every weak view of the owner.
The shared ABI writes known Returns exactly and leaves the caller's sentinel
unchanged when no known Return is available. A partially installed callback
retains safe inactive queue state; failure publishes no receiver. A temporary
Track claim covers unlocked registration and synchronous callbacks. Publication
linearizes against terminal Close, even if reentry closes the Track owner and
the provider subsequently returns Success. No unregister is invented.

The communications FIFO drops incoming reports on overflow, diagnoses null
reports and saturates its counters. Zero timeout polls; finite waits do not
cancel anything. TrackDataUpdate, SystemTrackDataResponse, KeepAlive and CommsTest
retain independent provider futures and one shared Track claim count. Neither
observer completes or cancels a request, matching IDs do not correlate, and
future completion does not enqueue. The typed sends require Enabled; common
sends admit Attached and Enabled. Successful standalone Disable preserves both
registrations, queues, counters and admitted requests. Callbacks can still
arrive during Disable and while Attached, and explicit re-enable restores the
typed sends without registering again. Disable does not imply quiescence.

## Terminal handoff and provider lifetime

Close publishes Closed and snapshots both receivers under the lifecycle mutex.
Outside it, Close stops/wakes the Track queue and deactivates the common queue.
Track retains #038's `payload_copies` accounting: admitted variable-length reads
finish outside the leaf mutex, and Close waits for them after stopping common
admission. The common leaf mutex covers both scalar getters and its stop boundary.
Neither stop waits for a callback paused before payload admission. Only after
both stops and admitted reads does Close publish deferred cleanup or take it
synchronously. A final claim completing between the stops leaves teardown to
Close. The Session retains provider code through detach, channel destruction and
both bridge drains. Provider invocation frames outside the bridge remain the
provider's responsibility; test-side invocations pin provider code until return.

Accepted events drain before stopped or failed status. Both receivers observe
shared cleanup failure. Sticky standalone Disable is not replayed; the legacy
Close-only Disable obligation can retry after failed detach. Synchronous failed
detach retains the owner for retry and failed deferred detach retains the graph.

## Compatibility and coverage

C2 still uses its dedicated queue. Ordinary and control-only Image, HealthStatus,
Scheduling, Instrumentation and StackedImage retain the shared receiver. The
existing Python `TrackChannel.channel_view().open_comms_metadata()` can now
register; its `open_metadata()` remains independent. There is no new Python or
Rust API, and safe Rust Track ownership remains out of scope. Both Track
application Buffer operations and acquisition Image standalone Disable remain
unsupported.

| Measure | Before | After |
| --- | ---: | ---: |
| Track-specific | 6/6 | 6/6 |
| Track inherited | 5/8 | 6/8 |
| Track consumer total | 11/14 | 12/14 |
| Communications metadata families | 6/7 | 7/7 |
| Instrumentation consumer total | 10/10 | 10/10 |
| Scheduling consumer total | 19/19 | 19/19 |
| Unique safe Ada operations | 66 | 67 |
| Production ABI exports | 362 | 362 |

Track's inherited exposure moves from `missing` to `safe_ada`. All seven
exposures and both Image profiles are represented, so the existing unique
registration declaration moves from `partial` to `safe_ada`; no additional
upstream declaration is counted. Track remains `partial` because both Buffer
operations are missing. No public declaration, record layout, symbol version,
SONAME, upstream pin or vendor byte changes.

## Qualification scope

Fetched main is the reconciled #288 merge
`479dd8bde83c875bd32f85d53060152b23a1f092`, tree
`5725b36e9aa24322fa668a8ffdf4d0a08a5dadcc`. Its qualified Track changes are
present and the hosted native, Ada, Python, Rust and docs checks passed. No
overlapping #039 branch or PR was found. This qualification uses deterministic
mock providers only, not real providers, hardware or ThreadSanitizer.

## Local qualification

The qualified source candidate is `7bb7bf8b2eb17432d9c5846c2a859a53385485b5`,
tree `aec873f9da3613272fe2989d9c4091191662684a`. The delivery record changes
only this document. Logs are in `build/irmel039/logs`. Shared Make and Alire
trees were used serially; native compiler, sanitizer, ABI, Clippy and current-Git
documentation qualification used isolated output trees.

- `make test-native` and the GCC 14.2 / Clang 19.1 Debug and Release matrix
  passed **1,259/1,259** per build. This includes the **162** communications
  metadata cases, **36** Track Disable/terminal cases, Track requests and
  metadata, and #036 two-stream and #037 Buffer ownership controls. Strict
  `-pedantic-errors -Wall -Wextra -Werror` C11/C++20 checks passed under both
  compiler families for the affected translation units and the public header.
  GCC Release and both Clang modes repeated 26 lifecycle and callback cases
  25 times each (**1,950** additional executions).
- `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`
  (zero annotation gaps), and `make test-ada` passed. Public Ada verified
  **14 actual callbacks and 14 independent futures** across seven destinations.
  The #281 complete Scheduling example and negative companion also passed
  25 runs each against the isolated production facade and Release mock.
  `make test-python` passed **1,041** tests and `compileall`; `make test-rust`
  passed **876**, with 17 ignored. Both passed their native prerequisite.
  Workspace Cargo formatting and all-target Clippy (`-D warnings`) passed.
- `make check` passed both build-isolation directions, the complete native
  and Ada suites, formatting, coverage and whitespace checks.
  `alr -n -C ada build` and `alr -n -C ada/tests run` both passed.
- `make check-ir-api-coverage` passed **96** controls. Vendor integrity verified
  **825** files, and eight workflows passed source integrity. The immutable
  catalog, upstream pins, export map and vendor tree
  `47a16b10c1382f84814d63549f1d082c852d1c79` are unchanged. Git whitespace and
  first-party final-newline checks passed.
- Isolated test-disabled GCC Release builds compared against the actual #288
  merge and matched all **362** symbol names, types, bindings, visibility and
  versions. Both version definitions and SONAME `libams_mel_c.so.0` match;
  neither has RPATH/RUNPATH. The sorted `nm -D --defined-only` type/name
  inventory SHA-256 is
  `37ccd7283581fdfd78c88dbb6b3bdfddcfe8fd669f7120b14a69306946604fdc`.
- GNATdoc 26.0.0, GNAT 16.1.0 and the hash-verified enhancer 0.1.8 passed
  current-Git build and navigation verification on the named candidate:
  **3,198** manifest files, **5,438/5,450** documented elements, **123**
  informational warnings. All **134** `make test-docs-ci` controls and all **11**
  `make test-documentation-source` controls passed.

### Sanitizers and baseline limitations

- Clang ASan/UBSan passed **771/771** scoped cases with leak detection off,
  including failed-detach retention. With leak detection on, scoped ASan
  passed **767/767** and ASan/UBSan passed **766/766**. Those runs exclude the
  intentionally retained deferred-detach cases; the combined run also excludes
  the Track metadata contract executable. Each sanitizer configuration passed
  **420** additional leak-enabled deterministic race executions.
- The Track metadata contract's malformed `HotRegionTypeEnum` case emits the
  same UBSan diagnostic at pinned `HotRegion.h:47` on the actual merged #288
  baseline and the candidate. The fixture is unchanged and was exercised
  successfully with ASan and leak detection. There is no UBSan suppression.
- A full ASan attempt with leak detection on did not pass; it includes legacy
  RF and explicit retention cases outside the focused leak gate. Eight legacy
  Track/Instrumentation cases leaked the test-only admission token on merged
  main. The test now releases it on all normal paths; the cases pass in the
  focused leak gates. No assertion was removed and no production code was
  changed for the token leak.
- With leaks off and default ASan signal handling, **1,254/1,259** passed.
  The same five RF ProductRx tests fail on merged main because their mock
  intentionally faults a child and checks for raw `SIGSEGV`. A separate
  **full 1,259/1,259 ASan** run passed with `detect_leaks=0:handle_segv=0`;
  the five controls also passed separately on both trees in that mode.
  This runtime setting is not used for the scoped leak-enabled campaigns.

The initial focused run caught a dropped legacy Track Disable refusal branch;
it was restored and the **61/61** focused rerun passed. An initial Ada compile
caught mixing distinct public identifier types in the new test; the qualified
candidate uses explicit conversions. Two current-Git documentation attempts
were rejected for a source edit during verification. The exact-candidate rerun
above used a clean tree. These initial attempts are not counted as passes.

## Disposition

**READY_FOR_INDEPENDENT_REVIEW** for the mock-qualified scope above. Hosted
checks on the delivery head and independent technical review are separate
gates. Auto-merge is disabled.
