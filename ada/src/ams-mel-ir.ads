with Interfaces;
private with Ada.Finalization;
private with Ada.Strings.Unbounded;
private with AMS.MEL_C_API;

package AMS.MEL.IR is
   --  IR foundation values and the legacy copied-frame image stream. This
   --  stream supports host-memory, single-band, eight-bit monochrome images;
   --  it performs no decoding, flipping, resampling or coordinate transforms.
   --  The richer image child package has separate full-header and frame-lease
   --  APIs; their capabilities must not be inferred for this legacy Frame.

   subtype Byte is Interfaces.Unsigned_8;
   --  Unsigned eight-bit octet used for UUID bytes and monochrome pixel storage.

   type UUID is array (Natural range 0 .. 15) of Byte;
   --  Exactly sixteen identifier bytes indexed zero through fifteen. These are
   --  binary identity bytes, not a UTF-8 label or a textual UUID encoding.

   type Pixel_Array is array (Natural range <>) of Byte;
   --  Unconstrained array of octets. Legacy received Frames own a one-based
   --  array of monochrome samples; borrowed views in child APIs have separate
   --  lifetime contracts and must not be treated as owned merely by this type.

   type UCI_ID is private;
   --  Ada-owned UUID and descriptive label. Predefined Ada equality compares
   --  both fields, including the label; matching UUID bytes alone need not make
   --  two Ada values equal. Pinned upstream equality also compares both fields.

   function Create_UCI_ID (Value : UUID; Descriptive_Label : String) return UCI_ID;
   --  Copy binary identity and descriptive text without parsing a textual UUID.
   --  @param Value All sixteen UUID bytes, preserved in array order.
   --  @param Descriptive_Label Human-readable UTF-8 bytes copied without
   --  transcoding; this constructor does not validate UTF-8.
   --  @return Ada-owned identifier independent of the supplied label storage.
   --  @exception Constraint_Error The label contains an embedded NUL.

   function UUID_Value (ID : UCI_ID) return UUID;
   --  Copy an identifier's binary UUID independently of its descriptive label.
   --  @param ID Ada-owned identifier.
   --  @return All sixteen UUID bytes in their original order.

   function Descriptive_Label (ID : UCI_ID) return String;
   --  Copy the identifier's human-readable descriptive label.
   --  @param ID Ada-owned identifier.
   --  @return Independent Ada String of label bytes without transcoding.

   type Component_Location is private;
   --  Host-system forward/right/down offsets in meters and an external key for
   --  the logical mounting location. No coordinate transformation is performed.

   function Create_Component_Location
     (Offset_X_M  : Long_Float;
      Offset_Y_M  : Long_Float;
      Offset_Z_M  : Long_Float;
      Key         : String;
      System_Name : String) return Component_Location;
   --  Copy component offsets and a logical mounting reference.
   --  @param Offset_X_M Forward offset from the host navigational center, meters.
   --  @param Offset_Y_M Rightward offset from the host navigational center, meters.
   --  @param Offset_Z_M Downward offset from the host navigational center, meters.
   --  @param Key Pylon, bay or other logical mounting-location identifier.
   --  @param System_Name External naming system for that key.
   --  @return Ada-owned location with copied text and unchanged offset scalars.
   --  @exception Constraint_Error Key or naming-system text contains embedded NUL.

   function Offset_X_M (Location : Component_Location) return Long_Float;
   --  Read the component's forward offset relative to the host navigational center.
   --  @param Location Component installation location.
   --  @return Stored forward displacement in meters, without conversion.

   function Offset_Y_M (Location : Component_Location) return Long_Float;
   --  Read the component's rightward offset relative to the host navigational center.
   --  @param Location Component installation location.
   --  @return Stored rightward displacement in meters, without conversion.

   function Offset_Z_M (Location : Component_Location) return Long_Float;
   --  Read the component's downward offset relative to the host navigational center.
   --  @param Location Component installation location.
   --  @return Stored downward displacement in meters, without conversion.

   function Key (Location : Component_Location) return String;
   --  Copy the logical mounting-location key, not the numeric offsets.
   --  @param Location Component installation location.
   --  @return Independent identifier text for the pylon, bay or logical location.

   function System_Name (Location : Component_Location) return String;
   --  Copy the naming system for the logical mounting-location key.
   --  @param Location Component installation location.
   --  @return Independent naming-system text, without resolving the key.

   type Image_Config is private;
   --  Ada-owned image-channel configuration copied into native storage on open.
   --  Buffer sizes/count and receive-queue capacity are bridge resource choices,
   --  not image transformations or promises of provider throughput.

   function Create_Image_Config
     (Channel_ID      : UCI_ID;
      Platform_ID     : UCI_ID;
      Sensor_Location : Component_Location;
      Buffer_Count    : Positive := 3;
      Buffer_Size     : Positive := 1_048_576;
      Queue_Capacity  : Positive := 4) return Image_Config;
   --  Assemble image configuration without loading or attaching a provider.
   --  Native capability, text and resource checks occur when the stream opens.
   --  @param Channel_ID Requested image-channel identity and descriptive label.
   --  @param Platform_ID Host platform identity and descriptive label.
   --  @param Sensor_Location Sensor mounting offsets and external location key.
   --  @param Buffer_Count Number of internal host buffers, excluding application buffers.
   --  @param Buffer_Size Internal capacity in bytes; minimum for each application buffer.
   --  @param Queue_Capacity Positive bound on queued frames awaiting consumption.
   --  @return Ada-owned configuration preserving all supplied values.

   type Image_Stream is limited private;
   --  Limited controlled owner shared by all image profiles. Default state
   --  is closed. Explicit Close reports errors; finalization provides non-raising
   --  cleanup fallback. Native ownership retains provider/session state as needed
   --  independently of the parent Ada Session object's lifetime.

   function Open_Image_Stream (Parent : Session; Config : Image_Config) return Image_Stream;
   --  Attach an image channel using the advertised Mono8 single-band capability.
   --  Opening does not start image reception; call Start explicitly.
   --  @param Parent Open IR Session; serialize this call against parent closure.
   --  @param Config Channel/platform/location and bounded host-storage settings.
   --  @return Limited owner of an attached, not yet started, image stream.
   --  @exception Provider_Error Parent is closed or native validation, capability
   --  selection, acquisition or attachment fails, including invalid UTF-8 text.

   function Is_Open (Object : Image_Stream) return Boolean;
   --  Inspect local stream-handle presence without calling the provider.
   --  @param Object Legacy image stream owner.
   --  @return True if a native handle is held, not a guarantee of enabled or
   --  healthy provider reception.

   type Image_Control_Config is private;
   --  Command/metadata attachment identity, with no image-storage settings.

   function Create_Image_Control_Config
     (Channel_ID : UCI_ID; Platform_ID : UCI_ID; Sensor_Location : Component_Location)
      return Image_Control_Config;
   --  Copy normal attachment metadata without inventing an acquisition layout.
   --  @param Channel_ID Requested Image channel identity and descriptive label.
   --  @param Platform_ID Host platform identity and descriptive label.
   --  @param Sensor_Location Sensor mounting offsets and external location key.
   --  @return Ada-owned attachment configuration without buffer or sample-layout settings.

   function Open_Image_Control
     (Parent : Session; Config : Image_Control_Config) return Image_Stream;
   --  Attach for Image commands, capabilities, common Channel operations and
   --  metadata, even when all advertised layout values are zero. Reuses the
   --  limited Image_Stream owner and its Stop/Close, pending-request and callback
   --  retention rules. Explicit Close is preferred to non-raising finalization.
   --  Start enables the channel only: no buffer factory, sample allocation or
   --  registration occurs. Enable is not evidence that acquisition has begun.
   --  Both Receive APIs (including frame leases) raise Provider_Error with a
   --  control-only diagnostic; no pixel view can be obtained from this owner.
   --  @param Parent Open IR Session; serialize this call against parent closure.
   --  @param Config Channel/platform/location values copied into the attachment.
   --  @return Limited owner of an attached Image channel; Start explicitly enables it.
   --  @exception Provider_Error Closed parent, invalid metadata or failed attach.

   procedure Start (Object : in out Image_Stream);
   --  Initialize/register internal buffers on the first Start and enable acquisition.
   --  Application registrations are reused; unresolved ownership blocks Start.
   --  After a successful standalone Channel.Disable, Start explicitly re-enables
   --  the same attachment with its existing buffers, listener and metadata callbacks.
   --  A failed Disable or terminal Stop cannot be restarted.
   --  For Open_Image_Control owners, only enable the channel (no acquisition).
   --  @param Object Open stream to start; serialize lifecycle operations on it.
   --  @exception Provider_Error Native registration, enable or state check fails.

   type Image_Type is (Staring, Scanning);
   --  Provider-reported acquisition kind, not a requested image transformation.
   --  @enum Staring Image acquired by a staring sensor.
   --  @enum Scanning Image acquired by a scanning sensor.

   type Image_Flip is (No_Flip, Vertical, Horizontal, Both);
   --  Reported image flip configuration; the bridge does not flip the pixels.
   --  @enum No_Flip No flip is indicated.
   --  @enum Vertical A vertical flip is indicated.
   --  @enum Horizontal A horizontal flip is indicated.
   --  @enum Both Both vertical and horizontal flips are indicated.
   type Frame (Pixel_Count : Natural) is record
      System_Time_NS      : Long_Long_Integer;
      Integration_Time_NS : Long_Long_Integer;
      Width               : Interfaces.Unsigned_32;
      Height              : Interfaces.Unsigned_32;
      Bits_Per_Pixel      : Interfaces.Unsigned_32;
      Number_Of_Bands     : Interfaces.Unsigned_32;
      Horizontal_FOV_Rad  : Long_Float;
      Vertical_FOV_Rad    : Long_Float;
      Frame_ID            : Interfaces.Unsigned_32;
      Subframe_ID         : Interfaces.Unsigned_32;
      Subframe_Total      : Interfaces.Unsigned_32;
      Kind                : Image_Type;
      Flip                : Image_Flip;
      Image_Flags         : Interfaces.Unsigned_32;
      Dither_Row          : Long_Float;
      Dither_Column       : Long_Float;
      Row_Offset          : Interfaces.Unsigned_32;
      Column_Offset       : Interfaces.Unsigned_32;
      Band_Index          : Byte;
      Pixels              : Pixel_Array (1 .. Pixel_Count);
   end record;
   --  Ada-owned legacy Mono8 frame and selected scalar header metadata. Pixels
   --  are copied into this value and survive stream/session closure. This record
   --  does not expose the full header's contributing sensor or navigation arrays.
   --  @field Pixel_Count Number of pixel octets owned by this frame; successful
   --  reception supplies width times height for single-band eight-bit data.
   --  @field System_Time_NS Provider image time in nanoseconds: integration
   --  start for staring images, first-line time for scanning/TDI images. No
   --  epoch conversion is performed by this wrapper.
   --  @field Integration_Time_NS Image integration duration in nanoseconds.
   --  @field Width Image width in pixels.
   --  @field Height Image height in pixels.
   --  @field Bits_Per_Pixel Eight for the supported legacy receive profile.
   --  @field Number_Of_Bands One for the supported legacy receive profile.
   --  @field Horizontal_FOV_Rad Horizontal field of view in radians.
   --  @field Vertical_FOV_Rad Vertical field of view in radians.
   --  @field Frame_ID Provider-assigned frame identifier.
   --  @field Subframe_ID Provider-assigned subframe identifier.
   --  @field Subframe_Total Total number of subframes in a frame, as reported.
   --  @field Kind Reported staring/scanning acquisition kind.
   --  @field Flip Reported flip configuration; pixels are not transformed.
   --  @field Image_Flags Bit set representing scan-first, scan-last,
   --  stare-snapshot and stare-rolling flags in native enum bit positions 0..3.
   --  @field Dither_Row Microscan row displacement: a positive value moves an
   --  object formerly at row Y to Y minus this displacement.
   --  @field Dither_Column Microscan column displacement: a positive value moves
   --  an object formerly at column X to X minus this displacement.
   --  @field Row_Offset Start-of-frame offset in rows in sensor coordinates.
   --  @field Column_Offset Start-of-frame offset in columns in sensor coordinates.
   --  @field Band_Index Provider band-map index identifying bands used for image.
   --  @field Pixels Owned one-based monochrome octets, with no decoding applied.

   Timeout_Error : exception;
   --  Receive found no queued frame within its wait interval; not cancellation.

   Stream_Stopped : exception;
   --  Receive found no queued frame and the native stream is stopped.

   function Receive (Object : Image_Stream; Timeout_Milliseconds : Natural := 0) return Frame;
   --  Receive a copied legacy frame using native size-discovery then copy calls.
   --  At most one task may call Receive on this stream at a time. Queued frames
   --  precede stopped/failure reporting. Serialize closure against this call.
   --  @param Object Open legacy image stream whose next frame is consumed.
   --  @param Timeout_Milliseconds Wait duration in milliseconds; zero polls
   --  without waiting. A timeout neither stops the stream nor cancels provider work.
   --  @return Ada-owned pixels and selected scalar metadata for the next frame.
   --  @exception Timeout_Error No frame becomes available within the wait.
   --  @exception Stream_Stopped No queued frame remains and the stream is stopped.
   --  @exception Provider_Error Closed/failed stream, size discovery failure or
   --  a frame outside this wrapper's Mono8 single-band metadata profile.

   type Counter is mod 2**64 with Size => 64;
   --  Unsigned 64-bit native stream diagnostic count.

   type Stream_Counters is record
      Frames_Received           : Counter;
      Frames_Dropped_Queue_Full : Counter;
      Malformed_Or_Unsupported  : Counter;
   end record;
   --  Snapshot of callback/rejection diagnostics, not successful Ada reads.
   --  @field Frames_Received Incoming image callbacks counted before validation,
   --  including malformed data and queue-full drops.
   --  @field Frames_Dropped_Queue_Full Valid incoming frames rejected because
   --  the bounded receive queue has no space.
   --  @field Malformed_Or_Unsupported Malformed/unsupported callbacks and native
   --  callback failures rejected by the bridge, not timeout polls.

   function Counters (Object : Image_Stream) return Stream_Counters;
   --  Copy current native stream counters without consuming a frame.
   --  @param Object Open legacy image stream.
   --  @return Independent diagnostic-count snapshot.
   --  @exception Provider_Error Native query fails, including a closed owner.

   procedure Stop (Object : in out Image_Stream);
   --  Stop acquisition terminally and arrange provider detach with native
   --  cleanup/lifetime rules. Use Channel.Disable through Image.As_Channel to
   --  pause acquisition and permit explicit Start instead.
   --  Unresolved application registrations block Stop without stopping delivery.
   --  Previously queued frames remain receivable before stopped reporting.
   --  This is not cancellation of every outstanding provider operation.
   --  @param Object Open stream to stop; serialize lifecycle operations.
   --  @exception Provider_Error Native disable or cleanup/state check fails.

   procedure Close (Object : in out Image_Stream);
   --  Release the public stream owner through native detach/cleanup. Unresolved
   --  application registrations block Close without consuming the owner or
   --  discarding frames. Repeated closure is harmless. Retained frames/requests or uncertain
   --  cleanup can retain the provider graph rather than unloading unsafe code.
   --  @param Object Stream to close; do not race closure with Receive or other
   --  operations on this Ada owner.
   --  @exception Provider_Error Native cleanup fails; explicit closure allows
   --  the caller to observe the failure instead of relying on finalization.

   --  Controlled owner of exactly one native weak common Channel view
   --  (ams_mel_ir_channel). Applications use it only through the subtype
   --  AMS.MEL.IR.Channel.View; its operations live in AMS.MEL.IR.Channel and
   --  the typed-family As_Channel conversions. It never owns the typed family
   --  state, Session, provider Channel, Control, or provider library.
   --  IRMEL-ADA-003 limited controlled owner of exactly one native CameraCommand
   --  request. Applications use it only through AMS.MEL.IR.Camera.Camera_Request;
   --  C2 and Image submissions fill it from their own private handles.
   type Camera_Request_Owner is tagged limited private;
   --  Limited controlled request owner; finalization is non-raising and does not
   --  cancel pending native work, which retains the provider graph independently.

   type Erase_Request_Owner is tagged limited private;
   --  Limited controlled observer used through AMS.MEL.IR.Erase.Erase_Request.
   --  Non-raising finalization never cancels pending native provider execution.

   --  IRMEL-ADA-004 limited controlled owner of exactly one native CameraProtectCmd
   --  request. Applications use it only through
   --  AMS.MEL.IR.Camera_Protection.Protection_Request; C2 submission fills it.
   type Camera_Protection_Request_Owner is tagged limited private;
   --  Limited controlled request owner; finalization is non-raising and does not
   --  cancel pending native work, which retains the provider graph independently.

   type Calibration_Configuration_Request_Owner is tagged limited private;
   --  Limited controlled implementation owner used through
   --  AMS.MEL.IR.Calibration_Configuration.Configuration_Request. Finalization is
   --  non-raising and never cancels native work or its retained provider graph.

   type Calibration_Status_Request_Owner is tagged limited private;
   --  Limited controlled implementation owner used through
   --  AMS.MEL.IR.Calibration_Status.Status_Request. Finalization is non-raising
   --  and never cancels native work or its retained provider graph.

   type LOS3D_Receiver is limited private;
   --  Shared limited polling owner for both typed LOS3D.Open overloads. Use
   --  LOS3D.Receive, Counters and Close; finalization never raises. The receiver
   --  owns its queue independently of the channel, Session and provider.

   type Channel_View is limited private;
   --  Limited controlled owner of a weak common-channel view, used through the
   --  channel child package's View subtype. It owns only the view handle and
   --  never retains the typed channel, Session, provider objects or library.
   --  Keeping a view does not keep the resource it references open. Typed-family
   --  conversions and common operations enforce that resource's lifetime/state.

   type Close_Disposition is
     (Owner_Absent, Owner_Rejected, Owner_Retained, Owner_Consumed, Owner_Unknown);
   --  Public owner disposition for this Stop or Close, independent of provider return.
   --  @enum Owner_Absent No public owner existed at entry.
   --  @enum Owner_Rejected Lifecycle guard refused the operation without changing admission.
   --  @enum Owner_Retained Admission ended, but the public owner remains for explicit Close.
   --    For Stop this includes successful detach; it is not a cleanup or retry indication.
   --  @enum Owner_Consumed The public handle was cleared, possibly before physical cleanup.
   --  @enum Owner_Unknown No observation is available to identify an owner disposition.

   type Detach_State is
     (Not_Attempted, Pending, In_Progress, Returned, Provider_Exception, Uncertain, Unavailable);
   --  Evidence of provider invocation for one observed cleanup attempt.
   --  @enum Not_Attempted No detach invocation for this snapshot.
   --  @enum Pending Deferred cleanup has not yet reached detachment.
   --  @enum In_Progress Cleanup has reached the provider call boundary but no result is visible.
   --  @enum Returned The provider returned an exact code, not necessarily success.
   --  @enum Provider_Exception The provider detach invocation threw without returning a code.
   --  @enum Uncertain No reliable provider detach result can be determined.
   --  @enum Unavailable The observation owner is empty or was closed.

   type Detach_Attempt is private;
   --  Owned observation, with no sentinel for an absent Return.

   function State (Attempt : Detach_Attempt) return Detach_State;
   --  Distinguish a returned value from a throw, pending, absence and uncertainty.
   --  @param Attempt Owned provider invocation observation.
   --  @return Observed state; only Returned has a provider Return.

   function Provider_Return (Attempt : Detach_Attempt) return Interfaces.Unsigned_32;
   --  Read the provider code, without interpreting undocumented values.
   --  @param Attempt Owned observation whose State must be Returned.
   --  @return Exact unsigned Return, including unrecognized values.
   --  @exception Constraint_Error No provider Return was obtained.

   type Detach_Cleanup is
     (Not_Observed,
      Cleanup_Pending,
      Cleanup_Succeeded,
      Cleanup_Failed,
      Cleanup_Retained,
      Cleanup_Uncertain);
   --  Aggregate channel cleanup, independent of detach Return and Session lifecycle.
   --  @enum Not_Observed No bearing on cleanup (e.g. already closed or rejected).
   --  @enum Cleanup_Pending The identified teardown has yet to finish.
   --  @enum Cleanup_Succeeded The bridge's channel cleanup completed without a reported failure.
   --  @enum Cleanup_Failed Cleanup completed with a failure (e.g. failed Disable after detach).
   --  @enum Cleanup_Retained The bridge kept resources because safe disposal was not established.
   --  @enum Cleanup_Uncertain The bridge cannot report a reliable terminal cleanup disposition.

   type Detach_Result is record
      Disposition    : Close_Disposition := Owner_Unknown;
      Attempt        : Detach_Attempt;
      Cleanup        : Detach_Cleanup := Not_Observed;
      Disable_Failed : Boolean := False;
   end record;
   --  Copyable snapshot, valid after channel, observation and Session Close.
   --  Return zero does not certify callback quiescence, provider destruction,
   --  library unloading, or Session shutdown.
   --  @field Disposition What happened to the public owner at Stop or Close.
   --  @field Attempt Evidence of detachment, separate from cleanup.
   --  @field Cleanup The channel cleanup status observed by the operation.
   --  @field Disable_Failed True if cleanup observed a failed Disable in this or a prior cycle.

   type Detach_Observation is limited private;
   --  Optional ticket for one deferred Stop or Close attempt. It owns result data
   --  only, not the channel or its provider. Finalization just discards the ticket.

   function Poll (Observation : Detach_Observation) return Detach_Result;
   --  Read without waiting for cleanup. Serialize access against observation Close.
   --  @param Observation Deferred ticket, or an empty owner.
   --  @return Current snapshot; an empty ticket reports Unavailable.
   --  @exception Provider_Error The bridge could not read the snapshot.

   function Wait
     (Observation : Detach_Observation; Timeout_MS : Interfaces.Unsigned_32) return Detach_Result;
   --  Wait for terminal cleanup, or return the latest snapshot when time expires.
   --  No cancellation or retry. Do not wait inside a call that itself defers cleanup.
   --  @param Observation Deferred ticket; serialize access against observation Close.
   --  @param Timeout_MS Maximum wait in milliseconds; zero polls.
   --  @return Current snapshot; Cleanup_Pending distinguishes timeout from completion.
   --  @exception Provider_Error The bridge could not read the snapshot.

   procedure Close (Observation : in out Detach_Observation);
   --  Discard the ticket without affecting cleanup. An empty owner is a no-op.
   --  @param Observation Ticket to discard; serialize against all access to it.

   procedure Stop_With_Result
     (Object      : in out Image_Stream;
      Result      : out Detach_Result;
      Observation : in out Detach_Observation);
   --  End Image acquisition without consuming the owner. Queued frames remain
   --  drainable and acquired leases stay valid. The result reports the detach
   --  that this Stop performs or defers; already terminal cleanup is not replayed.
   --  @param Object Stream to stop; serialize owner access as for Stop.
   --  @param Result Snapshot of detach and aggregate cleanup, with Disable failure
   --    separate. Owner_Retained refers to the public handle, even after successful
   --    detach. Unresolved Buffer registrations give Owner_Rejected, leaving
   --    admission and frames unchanged. An empty owner gives Owner_Absent.
   --  @param Observation Initially empty; receives a ticket if cleanup is pending.
   --    A Close that joins this attempt does not change this ticket's disposition.
   --    The ticket owns result data only; disposal never affects cleanup.
   --  @exception Provider_Error The bridge could not deliver a result.

   procedure Close_With_Result
     (Object      : in out Image_Stream;
      Result      : out Detach_Result;
      Observation : in out Detach_Observation);
   --  Close an ordinary Image owner using the existing cleanup path. A completed
   --  Stop is not replayed; a pending Stop cleanup can be observed through Close.
   --  Queued frames are discarded, but acquired leases remain valid. A detach
   --  Return does not report Buffer release or Session shutdown.
   --  @param Object Stream to close; serialize owner access as for Close.
   --  @param Result Snapshot of owner disposition, detach and cleanup. Unresolved
   --  Buffer registrations reject Close without discarding frames.
   --  @param Observation Initially empty; receives a ticket if Close consumes the
   --  stream with cleanup still pending.
   --  @exception Provider_Error The bridge could not deliver a result.

private
   type Detach_Attempt is record
      Kind : Detach_State := Unavailable;
      Code : Interfaces.Unsigned_32 := 0;
   end record;
   function To_Detach_Result (Raw : AMS.MEL_C_API.IR_Detach_Result_V1) return Detach_Result;
   type Detach_Observation_Owner is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Detach_Observation_Handle :=
        AMS.MEL_C_API.Null_Detach_Observation;
   end record;
   overriding
   procedure Finalize (Owner : in out Detach_Observation_Owner);
   --  Only the component needs finalization. A tagged observation would make
   --  Image Close_With_Result primitive for two different tagged types.
   type Detach_Observation is limited record
      Owner : Detach_Observation_Owner;
   end record;
   function Attach_Image
     (Parent    : Session;
      Config    : Image_Config;
      Agreement : access constant AMS.MEL_C_API.IR_Acquisition_V1) return Image_Stream;
   --  Marshal the shared stream configuration once for either acquisition ABI.
   --  @param Parent Open provider session.
   --  @param Config Stream identity and bounded storage sizes.
   --  @param Agreement Null for legacy Mono8, otherwise borrowed for this call.
   --  @return Attached stream retaining the selected profile.
   --  @exception Provider_Error Session closed or native Open failed.
   package US renames Ada.Strings.Unbounded;
   type UCI_ID is record
      Value : UUID;
      Label : US.Unbounded_String;
   end record;
   type Component_Location is record
      X, Y, Z      : Long_Float;
      Key_Value    : US.Unbounded_String;
      System_Value : US.Unbounded_String;
   end record;
   type Image_Config is record
      Channel  : UCI_ID;
      Platform : UCI_ID;
      Location : Component_Location;
      Buffers  : Positive;
      Size     : Positive;
      Queue    : Positive;
   end record;
   type Image_Control_Config is record
      Channel  : UCI_ID;
      Platform : UCI_ID;
      Location : Component_Location;
   end record;
   type Image_Stream is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Stream_Handle := AMS.MEL_C_API.Null_Stream;
   end record;
   overriding
   procedure Finalize (Object : in out Image_Stream);

   --  Visible only to descendants of AMS.MEL.IR (their private parts and
   --  bodies), which lets each typed family initialize the native view from
   --  its own private handle without any public raw-handle accessor.
   type Channel_View is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Channel_Handle := AMS.MEL_C_API.Null_Channel;
   end record;
   overriding
   procedure Finalize (Object : in out Channel_View);

   type Camera_Request_Owner is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Camera_Command_Request_Handle :=
        AMS.MEL_C_API.Null_Camera_Command_Request;
   end record;
   overriding
   procedure Finalize (Object : in out Camera_Request_Owner);

   type Erase_Request_Owner is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Erase_Request_Handle := AMS.MEL_C_API.Null_Erase_Request;
   end record;
   overriding
   procedure Finalize (Object : in out Erase_Request_Owner);
   type Camera_Protection_Request_Owner is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Camera_Protect_Request_Handle :=
        AMS.MEL_C_API.Null_Camera_Protect_Request;
   end record;
   overriding
   procedure Finalize (Object : in out Camera_Protection_Request_Owner);
   type Calibration_Configuration_Request_Owner is new Ada.Finalization.Limited_Controlled
   with record
      Handle : aliased AMS.MEL_C_API.Calibration_Configuration_Request_Handle :=
        AMS.MEL_C_API.Null_Calibration_Configuration_Request;
   end record;
   overriding
   procedure Finalize (Object : in out Calibration_Configuration_Request_Owner);
   type Calibration_Status_Request_Owner is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Calibration_Status_Request_Handle :=
        AMS.MEL_C_API.Null_Calibration_Status_Request;
   end record;
   overriding
   procedure Finalize (Object : in out Calibration_Status_Request_Owner);
   type LOS3D_Receiver is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.LOS3D_Handle := AMS.MEL_C_API.Null_LOS3D;
   end record;
   overriding
   procedure Finalize (Object : in out LOS3D_Receiver);
end AMS.MEL.IR;
