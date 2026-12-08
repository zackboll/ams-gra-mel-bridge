# PY-MEL-031 — Safe Python IR Scheduling channel foundation

## Scope and attachment

The pinned IR MEL `SchedulingChannel` virtually inherits `Channel` and is
conditionally required (`@RequiredIfIRSTTrackTasking`). This change adds
Python lifecycle and inherited common-channel services only. Both `ams_mel`
and `ams_mel.ir` export the same `SchedulingConfig` and `SchedulingChannel`.

`SchedulingConfig(channel_id, platform_id, sensor_location)` and
`SchedulingConfig.new(...)` create frozen, pickleable values without contacting
a provider. Both canonical `UciId` values require exactly 16 UUID bytes and
complete labels. Both labels and the canonical `ComponentLocation` key and system
name must be strict UTF-8 without embedded NUL. Each of the three metre offsets
must be representable under the existing C double conversion policy. Signed
zero, infinities and NaN are passed through; there is no clamping, rescaling or
normalization. Open validates again and encodes private copies, not fields that
caller code can change during numeric conversion. Byte and string subclasses
cannot override the checks or encoding. The configuration has no task or image
parameters, and its native channel type is always Scheduling (3).

`Session.open_scheduling_channel(config)` uses the existing
`ams_mel_ir_scheduling_open` operation. Native requires a Scheduling
advertisement from Control before attempting attachment. An absent advertisement
returns `INITIALIZATION_FAILED` without attachment or loss of the Session.
Native attaches once and checks both the concrete interface and the attached
channel's capabilities before publishing the owner. Native alone performs
rollback; when detach is uncertain it may retain the provider graph. Python
does not retry attachment or native rollback.

Open returns **Attached**, not Enabled. `scheduling.enable()` is explicit,
and enabling an already Enabled channel is a native no-op. Provider refusal
and provider exception remain distinct errors. Failed Enable does not recover
through a second Enable, but Close remains available. `is_open` describes local
ownership, not successful Enable, provider support or operational readiness.

## Capabilities, views and requests

`scheduling.capabilities()` returns the existing immutable `ChannelCapability`
while Attached or Enabled. All 19 fields, including ordered categories,
metadata, nested bands and navigation frames, are copied before native snapshot
release. Values remain valid after typed or Session Close and provider unload.
`task_schedule_depth` preserves the full uint32 range: zero denotes
application-managed task priority, not an unsupported channel. Depth and
advertised metadata do not establish that a task is available or register a
callback.

`scheduling.channel_view()` allocates a weak `ChannelView` without invoking
provider methods. It does not keep the Python Scheduling owner, Session, native
family or provider code alive. View Close does not close the typed owner; typed
Close need not wait for a weak view. A view can still report `is_open` after
family teardown, but operations needing the family will fail. In contrast, the
typed native owner retains the Session/provider graph independently of the
public Session and stays usable after that Session closes or is collected.

Use `view.capabilities()`, `view.send_keepalive()` and
`view.submit_comms_test(request)` while Attached or Enabled. These use the
canonical `ReturnRequest` and `CommsRequest` observers and the same admission
limit as other families on the Session. Native accounting and deferred Close
are family-specific: for example, a Track request does not defer otherwise
eligible Scheduling detach. Admitted requests outlive the public owners. Wait
timeout and observer Close never cancel provider work. Worker claims keep the
provider graph available through completion and reclamation; a terminal Wait
alone is not a reclamation barrier.

`view.open_comms_metadata(queue_capacity)` uses the existing common
`ams_mel_ir_channel_comms_metadata_open` operation, which IRMEL-ADA-032 (#276)
made reachable for Scheduling. Python adds no Scheduling-specific API or
eligibility check. Registration is legal while Attached or Enabled and is
independent of capability advertisement. The single attempt belongs to the
typed Scheduling owner, not the view: any provider call consumes it, including
a refusal. A refusal raises `PROVIDER_FAILED` with the native diagnostic (for
example `ChannelCommsTestRep registration NotSupported`) and returns no
stream. A later attempt is refused by native without another provider call,
while the Scheduling owner, its capabilities and its common requests remain
usable. Successful reception follows the common stream contract in
[PY-MEL-015](py-mel-015-channel-comms-metadata.md); report delivery never
completes a request and a request never enqueues a report.

## Close and retained detach

The Scheduling owner is unique, obtained from the Session factory. It cannot
be copied or pickled. Serialize operations, including Close, on the same
owner. Use explicit `close()` or a `with` block.

| Native Close result | Python behavior |
| --- | --- |
| Success, owner consumed | Logically closed; repeated Close is a no-op. |
| `PROVIDER_FAILED`: `Scheduling disable failed`, owner consumed | Preserves the error; repeated Close is a no-op. |
| `PROVIDER_FAILED`: `Scheduling detach failed; provider state retained`, complete diagnostic and unchanged non-null owner | Logically closed; only explicit Close may retry detach. Enable, capabilities and view creation are refused. |
| Ambiguous or unexpected outcome after invocation | Ordinary operations and further cleanup are disarmed. |

When Enable was never attempted, Close has no provider Disable obligation.
When Enable was attempted, native consumes the outstanding obligation at most
once, including on failure. Retrying a retained detach does not repeat Disable.
A preparation failure before calling native leaves the owner retryable. Context
exit preserves a body exception; finalization is non-raising. Neither implicitly
retries retained cleanup. Explicit Close is needed to observe a detach failure
and retain the option to retry it.

If Disable during Close and detach both fail, the native diagnostic reports
the retained detach. A later successful detach retry does not establish that
the original Disable succeeded. Python preserves only the status and diagnostic
that native returned for each call.

Standalone Disable via the existing native common Channel API is a separate
Python parity gap. No `SchedulingChannel.disable()` or `ChannelView.disable()`
is added. Scheduling-specific task execution, prioritized-track-list
submission, task management and all six Scheduling metadata registrations
remain outside this Python foundation. The native ABI and other language
bindings are unchanged.

## Compiled-mock example

Build the test facade and mock with `make test-native`. Run from the checkout
root with `PYTHONPATH=python` and
`AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"`.

```python
from pathlib import Path

from ams_mel import ComponentLocation, UciId
from ams_mel.ir import SchedulingConfig, Session

mock_provider = Path("native/build-tests/test-providers/libmock_ir_provider.so").resolve()
config = SchedulingConfig.new(
    UciId(bytes(range(0xA0, 0xB0)), "IR scheduling μ channel"),
    UciId(bytes(range(0xF0, 0x100)), "test platform"),
    ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
)

with Session.open(mock_provider, "sched-config", "") as session:
    with session.open_scheduling_channel(config) as scheduling:
        before = scheduling.capabilities()
        scheduling.enable()
        after = scheduling.capabilities()

        with scheduling.channel_view() as view:
            snapshot = view.capabilities()

# All three capability snapshots remain owned Python values.
assert before == after == snapshot
assert snapshot.task_schedule_depth == 23
```

## Qualification boundary

The starting worktree is based on freshly fetched `origin/main`
`06609423bc5c19d6e6683f818e6a17742e06092c`, tree
`6bdb15d6b6ef63995f59bbf34dbdd7e8e1b2ebeb`. Preflight found no overlapping
Python Scheduling branch, worktree or open PR. PR #274's native mock
function-type correction is separate.

Qualification uses only the compiled mock, not Squall, a real provider or
hardware. The `sched-config` mock checks complete attachment configuration.
Subprocesses isolate provider unload and permanent retention and use native
lifetime, admission, completion and reclamation probes. Tests exercise
zero/max depth, failure diagnostics and rollback, weak and strong ownership,
KeepAlive and CommsTest, both Scheduling/Track completion orders, and negative
controls for all out-of-scope calls. Hostile FFI tests additionally exercise
failure before and after invocation, malformed snapshots and uncertain Close.

### Local qualification ledger

The separate production builds of the feature and incorporated main had
identical sorted dynamic symbol names, versions and types (`nm -D
--defined-only --format=posix`): 362 `ams_mel_*` exports plus one version
marker. The normalized SHA-256 was
`329485d7f1fb3738efe108e3f224e700d7e7bade97e8aa09050d18ae25a78cbb`
on both sides; `readelf -d` confirmed the same `libams_mel_c.so.0` SONAME.
The runtime Python surface comparison found only the two Scheduling types
and the Session factory added. The generated Python API reference and its
native-backed runtime check passed, including `SchedulingConfig`,
`SchedulingChannel`, `Session.open_scheduling_channel` and the owner's
`is_open`, `enable`, `capabilities`, `channel_view` and `close` entries.

`make native`, `make test-native` (1,064 tests), `make test-rust` (789 passed,
16 ignored), `make test-policy` (334 executions including docs CI),
`make test-docs-ci` (129 tests), and `make check-ir-api-coverage` (92 tests)
passed. The focused Scheduling, Track foundation, TrackDataUpdate, Track
SystemTrackDataResponse, common view, StackedImage, Health, Instrumentation,
ABI and public-export suite passed 335 tests, including 20 Scheduling tests.
Five additional repetitions of the high-risk rollback, retained/finalized
ownership, pending request and mixed-family accounting group passed (85
isolated scenario executions). The mock example also passed.

The separately built Clang ASan/UBSan baseline (native source byte-identical
to the starting main) passed all 19 native Scheduling foundation tests.
`ir_scheduling_track_delayed` independently reproduced the existing incorrect
`mock_scheduling_rep_deliver` function type under UBSan. The failure is outside
this foundation, remains a merge hold pending #274 and requalification, and
was not suppressed. The PR ledger records the exact final commit/tree,
full local results, hosted checks and review disposition.
