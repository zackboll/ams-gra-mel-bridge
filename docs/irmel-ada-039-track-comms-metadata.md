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
