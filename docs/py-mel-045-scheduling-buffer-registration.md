# PY-MEL-045 — Safe Python IR Buffer registration on Scheduling

Use `ChannelView.register_buffer(buffer)` and `ChannelView.unregister_buffer(buffer)`
with an existing `HostBuffer` from `Session.open_host_buffer`. Both calls are
synchronous and use the existing C ABI and private ctypes declarations. The
view is weak and the Buffer has one Python owner. The native bridge checks exact
Session and attachment identity (matching configuration is not sufficient) and
family-specific lifecycle eligibility. Serialize operations and Close on each
wrapper; the GIL is not a lifetime guarantee.

Scheduling permits registration before Enable or after successful Disable.
Known registrations permit Enable and survive Disable. Neither operation closes
the Buffer or transfers ownership. Even a provider refusal or exception that
retains no extra reference can leave an obligation: explicitly unregister on a
live view of the same attachment. Successful logical unregister can leave extra
provider ownership. Buffer access, Buffer Close and Scheduling Enable/Close can
remain blocked until the provider releases the reference and Buffer access or
Close reconciles it. Repeating unregister in that state will not reconcile it.
If the lifecycle has failed and no legal reconciliation is possible, the native
graph is conservatively retained. No automatic unregister, retry, forced release
or callback-quiescence claim is made.

Both methods raise `ChannelOperationError`. Native status, `ErrorKind`, diagnostic
text, diagnostic capacity (including NUL) and exact provider Return are separate.
Return starts at `UINT32_MAX` and maps to `None` if not published. An explicit
provider Success and valid empty diagnostic are required for success. A missing
or unknown Return is not silently converted to Success. An oversized failure
diagnostic retains its size but not partial text; the call is never replayed.

## Typed Close recovery

The baseline disarmed ordinary operations on Scheduling, Track and Stacked even
when native refused to close a still-live owner. A baseline probe registered the
16-byte, context −20 Buffer through the existing private mirror, closed the
original weak view and called typed Close. In all three cases the native handle
was unchanged and Python set the owner to `uncertain`; a fresh view was refused.
The probe used a separately prepared cleanup view to release each baseline graph.

The correction recognizes only native `PROVIDER_FAILED` on the same non-null
original handle with the validated family diagnostic and a previously live owner:

| Owner | Diagnostic (required bytes, including NUL) |
| --- | --- |
| Scheduling | `Scheduling Close requires explicit Buffer unregister and reconciliation` (72) |
| Track | `Track Buffer registrations outstanding` (39) |
| Stacked | Empty diagnostic (1) |

The refusal still raises; a new weak view can then explicitly unregister on the
original attachment. The fix does not resurrect an owner in detach retry state,
reinterpret failed Disable, or grant admission on a changed or merely non-null
pointer. Native lifecycle admission still applies (including after failed
Enable/Disable). Malformed and oversized diagnostics do not prove live ownership.

## Example

Run the executable [Scheduling Buffer example](../python/examples/scheduling_buffer_registration.py)
with the repository `python` directory on `PYTHONPATH`, the compiled facade in
`AMS_MEL_NATIVE_LIB`, and the compiled mock directory in `AMS_MEL_TEST_PROVIDER_DIR`.
It uses only public Python API, the `registration020-normal` fixture, explicit
Enable/Disable and unregister, and verifies that the original bytes round-trip.

## Coverage delta and revalidation

| Python IR metric | Incorporated main | PY-MEL-045 |
| --- | ---: | ---: |
| Scheduling-specific | 11/11 | 11/11 |
| Scheduling inherited | 6/8 | 8/8 |
| Scheduling combined | 17/19 | 19/19 |
| IR complete operations | 64/84 | 64/84 |
| IR mock-qualified operations | 72/84 | 74/84 |

The task-owned record proposes 16 transitions: the two declaring Channel
operations become partial/mock-qualified, their two Scheduling exposures become
complete/mock-qualified, and 12 remaining family exposures become partial without
qualification credit. C2, Health, Instrumentation, Track, Stacked and control-only
Image round trips are compatibility checks, not whole-family qualification.
`BufferFlag` remains unverified in the inventory. Frozen maps, historical task
records, layer locks, exclusions and denominators are untouched.

The changed `_common.py` and `_errors.py` contexts supersede PY-MEL-043
checkpoints and revalidate its 40 existing identities (Disable, common
capabilities, KeepAlive, CommsTest and inherited Comms metadata where applicable,
plus the Scheduling Enable path). The typed Close scopes revalidate previously
credited Scheduling, Track and Stacked operations against their baseline
predecessors. The HostBuffer `_live`, ownership and storage paths are reused with
their PY-MEL-044 checkpoints, not replaced for new functionality. Validation
does not infer new coverage merely because a hash changed.

## Scope and limits

No Image checkout, FrameLease, Buffer release, new acquisition functionality,
GPU/RDMA allocation, native/ABI/raw binding changes, enum coverage changes,
or Ada/Rust changes. Qualification is against the Linux LP64 compiled mock only;
no claim is made about real-provider support, hardware, callbacks outside shared
ownership, 32-bit platforms, or concurrent Close of the same Python wrapper.
