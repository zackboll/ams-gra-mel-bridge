# IRMEL-ADA-046 — HealthStatus LFStatus metadata

## Baseline and scope

Feature worktree from `origin/main` `dae32c3c2c606d127b092c41a8605d037915d080`,
tree `6f93c942a510b524612f963f59ed14dcccf6949d`. This contains #319 merge
`eaed8168faf7d1e5980961991b76dc9ff8918ffb`, including R1's type-link audit fix
and evidence through `4bc087f6fb8ead76b82e9efc3d6fd11a27bb0631`.
The existing IR inventory remains authoritative. #320 was open at inspection;
its cross-language reports must consume the reviewed IR classifications,
not independently award this operation to Rust or Python.

The IR pin `8d9224519f12b44e0b28815755c56a32a28d24a0` marks the by-value
`HealthStatusChannel::registerMetadataCallback` LFStatus overload
`@RequiredIfLFSupport`. The existing attachment query caches membership of
`ChannelMetadataCapabilityType::LFStatus` in `getChannelMetadataCapabilities()`.
No inference from other capabilities, extra query, implicit callback, local
function execution, or fault management. Neither the six-kind Health Open nor
NUC nor inherited communications registration uses this slot.

## Public Ada

[Compiled example](../ada/tests/src/ams_mel_ir_lf_status_example.adb) and
[public tests](../ada/tests/src/ams_mel_ir_lf_status_tests.adb). For a live
`Health_Channel` named `Channel`:

```ada
declare
   package M renames AMS.MEL.IR.Health_Status.Metadata;
   R : M.LF_Status_Stream := M.Open_LF_Status (Channel, 16);
   V : constant M.LF_Status := M.Receive_LF_Status (R, 1000);
   Counts : constant M.Metadata_Counters := M.LF_Status_Counters (R);
begin
   M.Close (R);
   -- V and Counts remain owned values.
end;
```

`Aperture_Config_ID` owns every byte from `getApertureConfigID` in an
`Unbounded_String`, including an empty ID or embedded NUL. This is a counted
identifier, not a C string or an inferred label. `LF_ID` preserves the full
uint32 `getLFID`. `State` maps `getLFStatus` to Initializing/Normal/Degraded
(0/1/2); `Fault` maps `getFault` to None/Caution/Warning/Failed (0/1/2/3).
No cross-field consistency rule. Unknown discriminants, null input or a byte
count beyond INT32_MAX (Ada string index limit here) reject the whole message
as malformed, even at capacity. The queue bounds event count, not total bytes.

`Open_LF_Status` accepts attached or enabled channels. Absent capability gives
`INITIALIZATION_FAILED` without provider entry. Preparation failure does not
consume the attempt. An ineligible or duplicate attempt gives `INVALID_ARGUMENT`.
Only a provider return writes the optional numeric registration output. Every
non-success including NotSupported or an unknown code gives `PROVIDER_FAILED`
with `Return=<number>`; throw gives `PROVIDER_EXCEPTION`. Ada reports open
failures via `Provider_Error`. No receiver is published until registration and
claim release succeed. A failed attempt retains inactive callback state.

`Receive_LF_Status` polls at zero; `Timeout_Error` never cancels. Producers
serialize admission and publish complete copies FIFO. A full queue drops the
incoming valid message without allocating it. Saturating counters distinguish
entries (including late callbacks), full drops and malformed payloads. Copy
failure is sticky and publishes no partial event. Accepted data drains before
`Stream_Stopped` or, on failure, `Provider_Error`. Serialize public operations
on the same owner. Receiver Close is idempotent and finalization non-raising;
there is no upstream unregister or second registration after Close.

## Lifetime

Registration reserves the queue and increments Health's request count under
the lifecycle mutex. Provider entry is unlocked and may synchronously deliver
or reenter Close. Only the captured graph is used afterward, not the consumed
wrapper. The temporary channel reference is dropped before finishing the claim.
Pending inherited requests can defer physical cleanup. Disable/Enable preserve
registration and queued values. Application Buffer obligations reject terminal
Close before lifecycle publication, deactivation, Disable or detach.

Terminal Close stops admission under the Health lock. Physical cleanup waits
outside that lock for an admitted copy **before** Disable or detach. Successful
detach and channel destruction precede callback-entry drain, with the Session
still held. This does not promise provider-wide quiescence. On detach refusal
there is no entry drain: publish sticky failure before releasing cleanup
ownership. Retained provider ownership blocks shutdown. Explicit Close may
retry detach, but cannot revive the receiver. Orphaned deferred failure follows
existing Health graph retention. No new worker, provider loader or shutdown
mechanism. Other Health receiver lifecycles are not redesigned.

## ABI and coverage

Six additive `AMS_MEL_0.1` exports: `ams_mel_ir_health_lf_status_open`,
`ams_mel_ir_lf_status_receive`, `ams_mel_ir_lf_status_get_counters`,
`ams_mel_ir_lf_status_close`, `ams_mel_ir_lf_status_event_view`,
`ams_mel_ir_lf_status_event_close`. Receive transfers one event owner. Its
immutable `ams_mel_ir_lf_status_v1` view borrows the event's string (NULL/0
when empty) until event Close. Neither event nor polling owner pins the
provider. Ada copies before releasing the event, including cleanup on exceptions.
LP64 size 32, alignment 8, offsets 0/16/20/24. Private Ada imports, Rust sys
and private ctypes only; no safe Rust or Python feature API.

GCC Release production `nm -D --defined-only`, `readelf -d -V` and `comm -3`
on C-locale sorted `readelf --dyn-syms --wide` defined `ams_mel_*`
type/binding/visibility/name rows: 370 → 376, only those additions. Unchanged
SONAME `libams_mel_c.so.0`, no RPATH/RUNPATH. Row SHA-256
`96d2a72a4c25c18f2d100eb69973ae3609de48bef54be666fd59ceb459986adb` →
`b24d2fe566cc45f967cdd64fdeda9ff9c1ad251457c18d5d1ce29207764e8ae2`.

Only LFStatus registration and LFStatus, LFStatusEnum and FaultEnum promoted.
Safe Ada operations 74 → 75, missing 3 → 2, partial 7, native-only 0,
consumer 84, provider-only 64. **38/38 metadata registrations** (was 37);
safe data declarations 179 → 182, missing 7 → 4. No inherited exposure,
StackedImage acquisition or additional pixel-format credit. IR inventory SHA-256
`c5a88ed87d5c389d625bc22f348da757106d891c6767a0b96c5ee1726ccff9c9` →
`40690bf5ca3f209511298ee9f6981426babd452fe87dcda4ab0134fa5acd8814`.
