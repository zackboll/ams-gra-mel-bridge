# PY-MEL-043 — Safe Python Scheduling standalone Disable

`ChannelView.disable()` calls the existing `ams_mel_ir_channel_disable` once.
There is no typed `SchedulingChannel.disable()` or Python lifecycle state
machine. A view retains neither the typed Python owner nor the Session,
provider channel or provider library. Closing one view releases only that
wrapper. Even after the target expires, another view remains locally open
until closed; its operations then fail natively. Serialize operations and
Close on the same wrapper; this is not a GIL guarantee.

For Scheduling, a never-enabled or already-disabled attachment succeeds as a
no-op. Successful Disable leaves the channel attached. Re-enable explicitly
using the typed owner. Each Enable attempt owes at most one Disable; a failed
Disable consumes that attempt and leaves a sticky failure. Terminal Close
wins over in-flight Disable; it stops admission and permits queued metadata
to drain. A retained synchronous detach failure permits explicit Close retry,
not another Disable. Deferred teardown can report failure through a request
observer and retain the graph without publishing a retry owner. Disable
does not release Buffer obligations, cancel or complete admitted work, stop
streams, clear queues, reset counters or repeat registration.

`ChannelOperationError` is the same `MelError` subclass in `ams_mel`,
`ams_mel.common` and `ams_mel.ir`. It carries `kind`, `native_status`,
`diagnostic`, `diagnostic_required`, and `provider_return` independently.
The last field is the exact integer (known or unknown), or `None` for no
published Return (`UINT32_MAX` on the wire). For example, refusal with raw
Return 3 and unknown Return 77 both map to `PROVIDER_FAILED` (11) but remain
distinct. A provider exception maps to `PROVIDER_EXCEPTION` (6) with no Return.
Local closed-view and preparation errors have no native status, diagnostic
size or Return. A malformed record reports protocol inconsistency or invalid
UTF-8 with the original native status, required size and Return. If a failure
diagnostic does not fit, the text is `None`, the required size includes the
terminator, and the operation is never replayed.

## Compiled-mock example

Use the repository's compiled IR mock in `AMS_MEL_TEST_PROVIDER_DIR`, with an
already built facade in `AMS_MEL_NATIVE_LIB` and the package on `PYTHONPATH`.
This example makes no requests and runs only the synthetic mock lifecycle.

```python
import os
from pathlib import Path

from ams_mel import ComponentLocation, SchedulingConfig, Session, UciId

mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock Scheduling"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock station", "mock system"),
)
with Session.open(mock, "sched-disable031-cycles", "") as session:
    with session.open_scheduling_channel(config) as channel:
        with channel.channel_view() as view:
            view.disable()  # Attached: no provider Disable call.
            channel.enable()
            view.disable()  # Nonterminal: the attachment stays live.
            channel.enable()
            print("Mock Scheduling attachment re-enabled explicitly")
```

## Scope and coverage

Scheduling-specific operations remain **11/11** (five request operations and
**6/6** metadata receivers). Inherited communications reception is unchanged.
Under the campaign convention, explicitly qualified inherited operations
advance **5/8 → 6/8**, and combined Scheduling coverage **16/19 → 17/19**.
Existing exposure is not the same as formal campaign qualification. Existing
Buffer obligations are regression-tested; Python Buffer registration is not
added. The authoritative Ada coverage classifications are unchanged.

The shared method delegates all eligibility to native. Representative mock
checks cover C2, Health, Instrumentation, Track, Stacked and control-only Image
alongside acquisition Image, which refuses Disable before Start and after a
successful Disable and can explicitly Start again on the same attachment.
This does not qualify the full lifecycle of those other families.

Evidence is Linux LP64 and compiled-mock only. Provider-generated reports in
the mock are not evidence of callback quiescence, scheduling policy, physical
sensor behavior or real-provider compatibility.
