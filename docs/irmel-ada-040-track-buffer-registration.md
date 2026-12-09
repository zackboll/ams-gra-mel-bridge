# IRMEL-ADA-040 — Safe Ada Track application Buffer registration

Use the existing `AMS.MEL.IR.Buffer` and `AMS.MEL.IR.Channel` APIs through
`Track.As_Channel`. The [compiled public Ada example](../ada/tests/src/ams_mel_ir_registration_example.adb)
writes a `Host_Buffer`, registers it, enables Track, verifies that the Buffer
and typed owner are still protected, closes the public Session first, then
disables, unregisters, verifies the original storage and closes both owners.
No separate Track Buffer API or production export is added. The C entry points
remain `ams_mel_ir_channel_register_buffer` and
`ams_mel_ir_channel_unregister_buffer`.

## Admission and ownership

- Both operations require an Attached, disabled Track owner, either before the
  first Enable or after successful standalone Disable. The original initialized
  provider Buffer, storage, context and flags are passed unchanged. Registration
  requires the exact native Session. Unregister requires the same concrete
  attachment: two weak views of one owner agree, but two attachments with
  identical configurations do not. Neither geometry nor a metadata capability
  is required.
- The shared Buffer helper reserves a persistent association and exclusive
  operation before provider entry, then unlocks both the Buffer and Track
  lifecycle mutexes. The registration count, uncertainty count and operation
  flag are Track-local and independent of request claims. The association
  retains Track and its Session/provider graph even after public Session Close.
- Local rejection does not call the provider or create an obligation. Any
  refusal or exception after provider entry retains the association, even if
  no extra shared owner is visible. C returns the actual numeric provider
  `Return`, including unknown values; `UINT32_MAX` means none was obtained.
  Ada reports refusal as `Provider_Error`. Explicit successful unregister on
  the original channel is required, not an inference from provider refusal.
- Successful unregister is a logical transition, not callback quiescence.
  Extra provider references block Buffer byte, flag and property access,
  Buffer Close, Track Close and re-enable. Duplicate unregister is refused.
  Once those references are gone, ordinary Buffer access or Close reconciles
  the association without replay, checkout release, polling or a worker.
  Providers must honor shared ownership; the bridge cannot account for use
  of unowned addresses outside that contract.

## Track lifecycle and independent services

Known registered Buffers permit Enable, unlike an active Buffer operation or
uncertain ownership. Standalone Disable preserves associations and does not
implicitly unregister; even a normally no-op Disable refuses during a Buffer
operation. Failed Enable or Disable does not restore Attached or attempt
speculative recovery. Unresolved obligations retain the graph, including on
non-raising finalization. Public wrapper lifetimes still require external
serialization; shared state handles incompatible synchronous reentry without
waiting for the provider.

Typed Close refuses under the lifecycle mutex **before** publishing Closed,
snapshotting or stopping either receiver, waiting for payload copies, or
handing off cleanup. It preserves the exact owner, both queues, all accepted
events and pending requests, and does not call provider Disable or detach.
The four-kind `Track.Metadata` FIFO still receives IRSTTrackReport,
CandidateObjectMessage, RequestSystemTrackData and CandidateObjectPreProcMessage.
`Channel.Metadata` independently receives ChannelCommsTestRep. TrackDataUpdate,
SystemTrackDataResponse, KeepAlive and CommsTest keep independent provider
futures. Buffer operations and metadata observer Close do not resolve any
future; observers do not release Buffer obligations. Conditional and optional
registration policy is unchanged.

Once the last obligation reconciles, Close follows the #039 order: publish
Closed, snapshot both receivers, stop Track admission, stop common admission,
wait for admitted variable-length Track reads, then take or hand off cleanup
responsibility. Physical Disable/detach follows outstanding claim completion
when applicable. Provider code remains loaded through channel destruction and
both callback drains. The shared helper drops its temporary provider channel
reference before making Close eligible. The Track reconciliation adapter keeps
its own strong state reference until association reset and lifecycle unlock.
The #039 reentrant common-receiver publication guard is unchanged.

## Coverage and compatibility

| Measure | Before | After |
| --- | ---: | ---: |
| Track-specific | 6/6 | 6/6 |
| Track inherited | 6/8 | 8/8 |
| Track consumer total | 12/14 | 14/14 |
| Buffer registration families | 6/7 | 7/7 |
| Communications metadata families | 7/7 | 7/7 |
| Instrumentation | 10/10 | 10/10 |
| Scheduling | 19/19 | 19/19 |
| Unique safe Ada operations | 67 | 67 |
| Production ABI exports | 362 | 362 |

The opaque TrackChannel has no additional consumer fields to represent and is
now `safe_ada`. Both unique Channel Buffer methods remain `partial`: acquisition
Image does not support these application Buffer transitions or standalone
Disable. Control-only Image is a separate eligible profile. No ABI declaration,
record layout, export version, SONAME, upstream pin or vendor byte changes.

Python can get a Track common view, and the existing private ctypes bindings
can call the common Buffer ABI. Safe Rust has common Buffer operations but no
safe Track owner/view constructor; raw Rust sys can reach the same ABI. Neither
language gains a new public safe API.

This is mock-only ownership and API qualification, not universal provider
support, operational tracking, hardware or ThreadSanitizer qualification. It
does not implement image acquisition, device memory, or Buffer checkout.

## Preflight

Fetched `origin/main` was `f35c584061b9f92ecb52bc6b3825f029d5666121`, tree
`6ee404285a7f5383b45041aa7cb221a17e4f0e76`. GitHub confirmed #291 merged at
`698b31ccc480f53826b9f554e823c891f3e7efb2`; its qualified Track implementation
remained present. No overlapping open PR or remote feature branch was found.
The pinned Channel, Buffer and TrackChannel declarations were inspected.
