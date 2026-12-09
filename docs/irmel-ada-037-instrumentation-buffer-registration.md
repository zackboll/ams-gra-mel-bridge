# IRMEL-ADA-037 — Instrumentation application Buffer registration

Use `AMS.MEL.IR.Buffer.Open` to allocate an independent `Host_Buffer`. Pass it
to `Channel.Register_Buffer` and `Channel.Unregister_Buffer` using the weak
view from `Instrumentation.As_Channel`. The public-only registration example in
`ada/tests/src/ams_mel_ir_registration_example.adb` registers before Enable,
disables, unregisters and closes the two owners independently. The existing C
entry points are `ams_mel_ir_channel_register_buffer` and
`ams_mel_ir_channel_unregister_buffer`. No typed Buffer API, C symbol, layout,
symbol version or SONAME changes.

## Admission and ownership

Only an Attached, disabled Instrumentation owner may register or unregister,
before the first Enable or after successful standalone Disable. The Buffer
must come from the exact native Session and can be registered to only one
concrete owner. Another weak View of that owner can unregister it; another
attachment with identical configuration cannot. No geometry, data layout or
metadata capability is required. This does not implement instrumentation-data
payload transfer, image acquisition, device-memory access or checkout release.

The shared Buffer state machine reserves the concrete association, its
persistent obligation and the exclusive operation flag before calling provider
code. The Buffer and lifecycle locks are released during the call. The original
provider `shared_ptr`, initialized context, fixed storage and limited public
owner are unchanged. The obligation retains the channel and Session/provider
graph independently of admitted request claims. The operation keeps its
temporary provider channel reference only while the reservation protects it;
that reference is dropped before publishing a state eligible for terminal Close.
Reconciliation retains a strong local family state until association reset and
mutex release. External wrapper-lifetime serialization remains required.

A local rejection neither enters the provider nor creates an obligation. Once
entered, any refusal or exception keeps the association even if no extra shared
owner is visible. C reports the actual numeric Return, including unknown values;
`UINT32_MAX` means no Return was obtained. Ada reports refusal as `Provider_Error`.
Explicit successful unregister on the original, eligible channel is required.

Successful unregister is logical, not evidence of callback quiescence. If the
provider still shares ownership, properties, bytes, flags, Buffer Close,
Instrumentation Close and re-enable stay blocked. A duplicate unregister is
refused. After the provider drops those references, the next ordinary Buffer
access or Close reconciles the obligation. It does not replay unregister,
poll, or call checkout release.

## Lifecycle and independent services

Known successful registrations do not block Enable. An active Buffer operation
or uncertain obligation blocks Enable; an active operation also blocks even a
normally no-op Disable. Standalone Disable leaves all associations intact. The
existing no-op and re-enable rules, sticky standalone Disable failure and
Close-only detach retry are unchanged. Failed Enable/Disable with an unresolved
obligation retains the graph; the bridge does not restore Attached, replay
Disable, or attempt speculative unregister. Finalization is non-raising and
does not discard unresolved ownership.

Typed Close refuses under the lifecycle mutex **before** publishing Closed,
stopping streams or handing off cleanup. The original typed owner and both
independent metadata queues (InstrumentationReport and ChannelCommsTestRep)
remain usable. No provider Disable/detach or request completion/cancellation
results from that refusal. InstrumentationLevelCmd, KeepAlive and CommsTest
still have separate futures and claims. Buffer transitions do not alter request
admission or either metadata registration or queue. Closing a metadata observer
does not release Buffer obligations.

After the last obligation resolves, terminal Close follows the existing
sequence: reject new admission, snapshot both streams under the lifecycle lock,
then stop both outside the lock and let any admitted scalar copies finish.
Only then does Close decide whether to clean up itself or defer to the last
claim. Accepted metadata drains, and the provider stays loaded through detach,
channel destruction and both bridge callback drains. The #036 guard preventing
receiver publication after reentrant terminal Close remains intact.

## Coverage and compatibility

The two Instrumentation-specific operations remain 2/2; inherited exposure
increases from 6/8 to 8/8, for **10/10**. The opaque InstrumentationChannel type
has no additional consumer data getters or fields and is now `safe_ada`.
Scheduling stays 19/19 and unique safe Ada operations stay 66. The two unique
Channel Buffer operations are still partial: Track and acquisition Image are
unsupported for application Buffer registration. Complete Instrumentation API
exposure does not mean every provider accepts every operation.

Python has an Instrumentation owner and common view but no public safe Buffer
registration API; its existing private ctypes declarations can call the common
ABI. Rust has safe common Buffer operations for its existing supported owners,
but no safe Instrumentation owner or constructor for its view. Raw Rust sys
can reach the same ABI. Neither language's API changes.

## Qualification scope

Fetched `origin/main` was `0722e3a06623188a61eeab16474508b6bdc80664` (tree
`c03921f3174e524e71ee9d7a0ede0bced283dc39`), the merge of #285. Standalone
Disable and both metadata receivers were present; neither Buffer operation was
implemented for Instrumentation. No overlapping open PR or remote feature
branch was found. The pinned upstream Channel, Buffer and InstrumentationChannel
headers and vendor bytes are unchanged. Qualification uses compiled mock
providers only; it is not real-provider, hardware or ThreadSanitizer evidence.
