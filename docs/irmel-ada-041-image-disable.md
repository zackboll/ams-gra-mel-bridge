# IRMEL-ADA-041 — Acquisition Image standalone Disable

## Pinned contract

The IR MEL pin is `8d9224519f12b44e0b28815755c56a32a28d24a0`
(tree `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`). `ImageChannel.h`
virtually inherits `Channel`; it has no separate lifecycle overloads.
`Channel.h` makes `enable()` and `disable()` required virtual operations
for frame delivery. Its buffer-registration window explicitly includes
the period after Disable. `Control.h` supplies separate attach and detach
operations. The pinned interface supports a new Enable attempt on the
same attachment: it does not make Disable terminal, promise a successful
next Enable, or define a callback or buffer-reclamation fence at return.

`ImageListener.h` locates the image callback in the listener supplied in
`Config` at attach, not in Enable. Image metadata registrations are separate,
per-channel registrations; they are not reinstalled or stopped by standalone
Disable. `Buffer.h` requires the consumer to call `Buffer::release()` when
finished with a supplied checkout, before the MEL may reuse its storage.
This also applies to a checkout delivered while Disable is running or to one
already held at its return. There is no implicit release or registered-memory
transfer. Providers must keep honoring that ownership after Disable; otherwise
their behavior is not compatible with the acquisition lease contract.

A successful provider Return represents disabled delivery, not cancellation of
requests, completion of an in-flight callback, or destruction. The headers do
not specify rollback, retry, or quiescence when Disable refuses or throws. The
bridge therefore consumes the attempt, leaves acquisition failed, preserves an
actual Return exactly in the C result, and requires terminal cleanup. A provider
exception has no Return. Successful detach and the existing destruction/drain
path, not a successful Disable, allow disposal of the provider graph. Failed
detach or uncertain buffer release retains what is still needed for safety.

## Design and lifecycle

`Image.As_Channel` makes the existing weak common view.
`AMS.MEL.IR.Channel.Disable` calls `ams_mel_ir_channel_disable`, which locks
the weak state and uses `disable_attached` to dispatch the concrete virtual.
There is no new public operation, C export, or alternate acquisition owner.
`AMS.MEL.IR.Start` is the explicit Enable operation on the existing stream.
It allocates and registers the internal pool only on first acquisition Start.
Re-enable does not reset counters, slots, ranges, queued frames, or metadata.

| Acquisition state | Start | Standalone Disable | Terminal Stop / Close |
| --- | --- | --- | --- |
| Attached, before first Start | Prepare pool once; attempt Enable | Reject locally | Terminal; no Disable owed |
| Running | Existing successful no-op | Stop admitting frames; call provider once | Terminal; one cleanup Disable owed |
| Disable succeeded | Attempt Enable with the same pool | Reject locally | Terminal; detach without another Disable |
| Start or Disable in progress | Reject conflicting call | Reject conflicting call | Publish terminal intent; defer physical work while counted |
| Standalone Disable failed | Reject locally | Reject locally; no implicit retry | Report failure; try safe detach without retrying Disable |
| Stopping / stopped / closed | Cannot restart | Reject | Existing deferred cleanup or idempotent completion |

The existing Image mutex covers admission and publication, never provider
Enable/Disable. Admission reserves a counted claim before entering provider
code. Terminal intent wins publication on reentry. A Close on the provider
stack can transfer queue discard and cleanup to the counted operation instead
of joining provider work or releasing buffers on that stack. The temporary
provider reference is dropped before retiring the claim. Pending requests,
checks on callback/release obligations and application-held frames, the callback
drain after destruction, and provider retention still govern physical teardown.
View closure itself is not stream closure; serialize access to the same public
wrapper as before.

Admission stops before the native Disable call. Already queued frames may
still be received and a held frame remains usable and owes exactly one
release. A listener callback overlapping Disable can finish after it; a frame
not yet queued when local admission closes cannot enqueue on its behalf. A
cycle identifier prevents an already-entered callback crossing a full Disable
and Start from enqueuing into the new cycle. Rejected checkouts go through the
existing release/retention machinery. No application-owned pixels are copied,
invalidated, or recycled by Disable. If an empty stream is paused, ordinary
receive times out rather than reporting terminal Stop. A failed stream can
drain frames already queued before reporting failure. Stop is terminal but
keeps queued frames receivable; Close additionally discards unclaimed frames
and can defer detach until a held lease is released.

## Minimal safe Ada example

Run the example with the compiled mock provider as its only argument.
`image-disable041-cycles` deliberately delivers one image synchronously on
each Enable and another inside each Disable. The latter image is returned to
the provider, not queued for the application.

```ada
with Ada.Command_Line;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;

procedure Pause_Image is
   package IR renames AMS.MEL.IR;
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "image");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Parent   : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "image-disable041-cycles");
   Stream   : IR.Image_Stream :=
     IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 3, 64, 4));
   View     : constant IR.Channel.View := IR.Image.As_Channel (Stream);
begin
   IR.Start (Stream);
   declare
      Frame : IR.Image.Frame_Lease := IR.Image.Acquire_Frame (Stream, 1_000);
   begin
      IR.Channel.Disable (View);  -- not Stop; the lease is still valid
      IR.Image.Close (Frame);     -- hand the buffer back independently
   end;
   IR.Start (Stream);             -- same attachment, listener and pool
   IR.Channel.Disable (View);
   IR.Close (Stream);            -- terminal; discard the unclaimed second frame
   AMS.MEL.Close (Parent);
end Pause_Image;
```

## Scope and source baseline

Fetched `origin/main`: `cd5acdc0bbcd21735f874b3f52c6cd4eaa9fdc05`,
tree `09efc8eed53c0bc3642abd85a99c9739aaaccd3a`, GitHub PR #293's merge
commit. No competing IRMEL-ADA-041 branch or PR was found in the fetched
refs and hosted search. This is compiled mock-provider qualification, not
real-provider, hardware, or ThreadSanitizer qualification.

Acquisition still uses the existing bounded Mono8 single-band profile.
Application Buffer registration/unregistration on acquisition Image is still
unsupported; this task adds no opaque-buffer, pixel, geometry, metadata, or
processing capability. Existing optional Image operations remain limited as
recorded in the structured inventory.
