private with Ada.Finalization;
private with AMS.MEL_C_API;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;

--  StackedImage channel ownership and common communications, including
--  sensors with no stack acquisition capability. Open installs no listeners or
--  metadata callbacks. Use Channel for standalone Disable and application Buffers,
--  Channel.Metadata for communications, and LOS3D for optional owned metadata.
--  Open_With_Listener opts into bounded stack-header delivery only.
--  Missing discovery is an expected Provider_Error and does not poison Session.

package AMS.MEL.IR.Stacked_Image is
   --  Safe Stacked attachment and lifecycle only. Serialize public
   --  operations and Close on a shared typed owner externally.

   type Stacked_Config is private;
   --  Owned channel/platform UCI identities and sensor component location for a
   --  Stacked attachment; creating a value performs no provider operation.
   function Create_Config
     (Channel_ID : UCI_ID; Platform_ID : UCI_ID; Sensor_Location : Component_Location)
      return Stacked_Config;
   --  Copy identities and sensor location without attaching or enabling.
   --  @param Channel_ID Requested Stacked channel UCI identity and descriptive label.
   --  @param Platform_ID Platform UCI identity and descriptive label.
   --  @param Sensor_Location Sensor component offsets and location identity.
   --  @return Independent owned configuration for Stacked Open.

   type Stacked_Channel is limited private;
   --  Limited controlled owner of an attached provider Stacked channel. It
   --  retains the native Session graph and provider library independently of
   --  the parent Ada Session. Admitted common requests keep their own native
   --  lifetime and can defer physical teardown after public closure.
   --  Finalization is non-raising.
   function Open (Parent : Session; Config : Stacked_Config) return Stacked_Channel;
   --  Require an open Session that publishes the Stacked category, attach
   --  once with ChannelType StackedImage (value 6), and verify the concrete
   --  StackedImageChannel interface and its advertised category. Configuration
   --  text is validated natively. Failure raises a provider error and no owner
   --  escapes; an ownership-uncertain incompatible attachment stays retained.
   --  @param Parent Open Session whose native graph is retained by the child.
   --  @param Config Owned attachment values copied before provider use.
   --  @return Attached, not Enabled, Stacked owner.

   subtype Listener_Capacity is Positive range 1 .. 64;
   --  Maximum number of copied stack headers waiting to be received.

   type Stack_Header is record
      Capability_ID, Activity_ID                                   : UCI_ID;
      Stack_ID, Packed_Pixels_Size, Width, Height, Dead_Pixel_Mask : Interfaces.Unsigned_32;
      Platform_ID, Stack_Depth                                     : Interfaces.Unsigned_16;
      TXA_FOM, Bit_Depth, Pixel_Depth                              : Byte;
   end record;
   --  Owned snapshot of all twelve pinned StackFrameHeader getters. The IDs
   --  include UUIDs and labels. Packed_Pixels_Size is the unmodified upstream
   --  value, not a verified payload length in bytes.
   --  @field Capability_ID Capability identity of the stack.
   --  @field Activity_ID Activity identity of the stack.
   --  @field Stack_ID Stack identifier within the capability/activity context.
   --  @field Packed_Pixels_Size Provider-reported packed pixels size.
   --  @field Width Frame width in pixels, in the getter's unsigned 32-bit type.
   --  @field Height Frame height in pixels, in the getter's unsigned 32-bit type.
   --  @field Dead_Pixel_Mask Raw mask, without decoding or application.
   --  @field Platform_ID Numeric platform ID, distinct from the UCI IDs.
   --  @field Stack_Depth Provider-reported count of frames in the stack.
   --  @field TXA_FOM Raw TXA figure of merit, including an upstream default of zero.
   --  @field Bit_Depth Bits in a stored pixel field, not a negotiated format.
   --  @field Pixel_Depth Logical bits of camera data in a pixel field.

   function Open_With_Listener
     (Parent : Session; Config : Stacked_Config; Queue_Capacity : Listener_Capacity := 16)
      return Stacked_Channel;
   --  Attach with a stack listener. Register 1 to 64 application Buffers on
   --  the common view before Enable. Ordinary Image callbacks are not delivered here.
   --  After Disable, unregister Buffers before Close. A failed Buffer return
   --  retains the checkout and its provider graph and prevents normal cleanup.
   --  @param Parent Open Session whose provider graph is retained by the owner.
   --  @param Config Owned attachment identities and location.
   --  @param Queue_Capacity Bounded drop-incoming queue depth.
   --  @return Attached Stacked channel, not yet enabled.
   --  @exception Provider_Error Attachment failed or StackedImage was not advertised.

   function Receive_Header
     (Channel : Stacked_Channel; Timeout_MS : Interfaces.Unsigned_32 := 0) return Stack_Header;
   --  Receive the next copied header after its Buffer has been returned to the
   --  provider. The result does not borrow storage and exposes no stack pixels.
   --  @param Channel Listener-enabled owner, externally serialized with all owner operations.
   --  @param Timeout_MS Maximum wait in milliseconds; zero polls.
   --  @return Independent owned header, valid after Disable and Close.
   --  @exception Timeout_Error The enabled channel delivered no queued header in time.
   --  @exception Stream_Stopped The channel is not enabled and its queue is empty.
   --  @exception Provider_Error No listener is installed, or a native operation failed.

   type Automatic_Release_Reason is
     (Header_Accepted,
      Header_Copy_Rejected,
      Header_Queue_Full,
      Inactive_Or_Mismatched,
      Null_Buffer,
      Deferred_Return,
      Unsafe_Admission,
      Header_Not_Published);
   --  Attribution for a StackedImage header delivery, not the listener's Return.
   --  @enum Header_Accepted The copied header was accepted after returning its Buffer.
   --  @enum Header_Copy_Rejected The header could not be copied and was rejected.
   --  @enum Header_Queue_Full The header was rejected because its queue was full.
   --  @enum Inactive_Or_Mismatched The delivery was outside current channel admission.
   --  @enum Null_Buffer No checkout accompanied this rejected delivery.
   --  @enum Deferred_Return Another delivery owned the executor; the header was rejected.
   --  @enum Unsafe_Admission The checkout was retained without a safe release attempt.
   --  @enum Header_Not_Published A copied header was rejected after a release failure.

   type Automatic_Release_Event is private;
   --  Copyable value with no references to header, Buffer, provider or Session storage.

   function Reason (Event : Automatic_Release_Event) return Automatic_Release_Reason;
   --  @param Event Copied observation to inspect.
   --  @return Attribution for this delivery.

   function Release_Attempted (Event : Automatic_Release_Event) return Boolean;
   --  @param Event Copied observation to inspect.
   --  @return True only if the existing executor called Buffer release.

   type Release_Result is private;
   --  Independently copied Buffer result, without an Image cleanup or detach result.

   function Outcome (Result : Release_Result) return Image.Release_Kind;
   --  @param Result Copied release result to inspect.
   --  @return The individual outcome, using the same domain as ordinary Image release.

   function Has_Provider_Return (Result : Release_Result) return Boolean;
   --  @param Result Copied release result to inspect.
   --  @return True if a numeric provider Return is present.

   function Provider_Return (Result : Release_Result) return Image.Release_Return_Code;
   --  @param Result Copied release result to inspect.
   --  @return Exact unsigned provider Return, including unknown values.
   --  @exception Constraint_Error No provider Return is present.

   function Result (Event : Automatic_Release_Event) return Release_Result;
   --  @param Event Copied observation to inspect.
   --  @return Independent release result, never the header delivery Return.

   type Release_Observer is limited private;
   --  Independent data-only queue; finalization discards unread records without
   --  affecting callbacks. The observer remains readable after Channel and Session Close.

   function Observe_Automatic_Releases
     (Channel : Stacked_Channel; Queue_Capacity : Positive) return Release_Observer;
   --  Subscribe without provider calls or replay. At most one live observer per
   --  listener. Opening after disposal starts a new, empty queue.
   --  @param Channel Live listener-enabled owner; serialize against other owner operations.
   --  @param Queue_Capacity Maximum number of copied results waiting to be polled.
   --  @return Independent observer which does not prolong provider lifetimes.
   --  @exception Provider_Error Closed owner, missing stack listener, duplicate subscription or allocation failure.

   procedure Poll
     (Observer : Release_Observer;
      Event    : out Automatic_Release_Event;
      Found    : out Boolean;
      Lost     : out Interfaces.Unsigned_64);
   --  Remove the oldest published result without waiting for a callback. Empty
   --  does not mean quiescent, and a pending release does not produce a result.
   --  @param Observer Open observer; serialize operations on this observer.
   --  @param Event Copied observation; inspect only when Found is True.
   --  @param Found True if a result was dequeued.
   --  @param Lost Cumulative dropped records (full or reader contention), saturating at Unsigned_64'Last.
   --  @exception Provider_Error The observer is closed or polling failed.

   procedure Close (Observer : in out Release_Observer);
   --  Discard queued observations without stopping callbacks or releases. Idempotent.
   --  @param Observer Data-only observer to dispose; serialize against polling.

   function Is_Open (Channel : Stacked_Channel) return Boolean;
   --  Test local handle presence, not lifecycle eligibility or provider support.
   --  @param Channel Stacked owner to inspect without provider access.
   --  @return True for a present native handle, even if lifecycle has failed.
   procedure Enable (Channel : in out Stacked_Channel);
   --  Explicitly call the inherited Channel enable on an Attached owner; an
   --  already Enabled owner is idempotent. Provider refusal or exception raises
   --  a provider error and marks failure; retrying Enable does not recover it.
   --  Enabling allocates no buffers and installs no listeners.
   --  @param Channel Open Attached or already Enabled owner; serialize owner operations.
   function Capabilities (Channel : Stacked_Channel) return AMS.MEL.IR.Channel.Channel_Capability;
   --  Copy the complete provider snapshot while Attached or Enabled, preserving
   --  zero layout fields and empty nested collections. No acquisition format is
   --  inferred. Closed/failed lifecycle or conversion errors raise Provider_Error.
   --  @param Channel Eligible Stacked owner, externally serialized against Close.
   --  @return Owned snapshot valid after channel, Session and provider closure.
   function As_Channel (Channel : Stacked_Channel) return AMS.MEL.IR.Channel.View;
   --  Allocate a weak common view (KeepAlive, CommsTest, Capabilities, Disable) without
   --  changing lifecycle. Closing the view leaves this owner intact; closing
   --  this owner makes later view operations fail. Admitted common requests
   --  retain their own lifetime and use Stacked-only request accounting.
   --  @param Channel Open Stacked owner to reference weakly.
   --  @return Weak common view; its handle presence does not prove target existence.
   function Open_LOS3D
     (Channel : Stacked_Channel; Queue_Capacity : Positive := 16) return LOS3D_Receiver;
   --  Typed implementation of LOS3D.Open. Does not start stack acquisition.
   --  @param Channel Attached or enabled StackedImage owner.
   --  @param Queue_Capacity Maximum queued snapshots, dropping incoming on full.
   --  @return Independently owned polling receiver after one successful registration.
   --  @exception Provider_Error Missing advertisement, duplicate, refusal or native failure.
   procedure Close (Channel : in out Stacked_Channel);
   --  Stop public admission and close the owner without cancelling futures.
   --  Use Channel.Disable for non-terminal disable. Close calls provider disable
   --  only for an outstanding enable cycle, then detaches. Physical teardown waits for
   --  admitted common requests. A detach failure retains the graph and handle
   --  for retry; a disable failure after a successful detach still raises.
   --  @param Channel Stacked owner to close; serialize against its public operations.

   procedure Close_With_Result
     (Channel     : in out Stacked_Channel;
      Result      : out Detach_Result;
      Observation : in out Detach_Observation);
   --  Use the same lifecycle rules as Close. Return the exact detach outcome
   --  and independent cleanup status instead of raising for provider refusal,
   --  provider throw, or a lifecycle rejection. A retained handle permits the
   --  same explicit Close as before; it does not reopen admission.
   --  @param Channel Typed owner; serialize against its public operations.
   --  @param Result Owned snapshot of this Close, not updated later.
   --  @param Observation Initially empty. Populated only for deferred cleanup.
   --  @exception Provider_Error The observation slot is occupied or the bridge cannot reserve it.

private
   type Release_Result is record
      Kind    : Image.Release_Kind := Image.No_Operation;
      Present : Boolean := False;
      Code    : Image.Release_Return_Code := 0;
   end record;

   type Automatic_Release_Event is record
      Origin  : Automatic_Release_Reason := Null_Buffer;
      Tried   : Boolean := False;
      Release : Release_Result;
   end record;

   type Release_Observer_Owner is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Stacked_Release_Observer_Handle :=
        AMS.MEL_C_API.Null_Stacked_Release_Observer;
   end record;
   overriding
   procedure Finalize (Observer : in out Release_Observer_Owner);
   type Release_Observer is limited record
      Owner : Release_Observer_Owner;
   end record;

   type Stacked_Config is record
      Channel, Platform : UCI_ID;
      Location          : Component_Location;
   end record;
   type Stacked_Channel is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Stacked_Handle := AMS.MEL_C_API.Null_Stacked;
   end record;
   overriding
   procedure Finalize (Channel : in out Stacked_Channel);
end AMS.MEL.IR.Stacked_Image;
