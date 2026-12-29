with Ada.Containers.Vectors;
private with Ada.Finalization;
with Interfaces;
with AMS.MEL.Status;
with AMS.MEL.IR.NUC;
with AMS.MEL.IR.Camera;
with AMS.MEL.IR.Optical_Distortion_Map;
with AMS.MEL.IR.Line_Of_Sight_Quaternion;
with AMS.MEL.IR.Track.Metadata;
private with AMS.MEL_C_API;

package AMS.MEL.IR.Image.Metadata is
   --  Owned polling of four image metadata callback families: bad pixels, line-of-sight report,
   --  line-of-sight Euler and navigation response. Other upstream callbacks are not bound by
   --  Open. Payloads are copied at the native callback boundary and again into safe Ada values;
   --  no provider pointer is exposed. Optional NUC_TempData has a separate opt-in owner,
   --  NUC_Stream, so Open is unaffected by providers without NUC support. CameraCommandResp
   --  (@RequiredIfCameraCtrl) likewise has its own opt-in owner, Camera_Response_Stream,
   --  optional OpticalDistortionMap has its own opt-in owner, Optical_Distortion_Map_Stream, and
   --  LineOfSightQuaternion (@RequiredIfLOSQuaternion) has its own opt-in owner,
   --  Line_Of_Sight_Quaternion_Stream; Open never registers any of them.

   type Metadata_Kind is
     (Bad_Pixel_List_Event,
      Line_Of_Sight_Report_Event,
      Line_Of_Sight_Euler_Event,
      Navigation_Response_Event);
   --  The four callback alternatives in Metadata_Stream. NUC, camera response, optical distortion
   --  map and quaternion line-of-sight metadata use separate opt-in owners in this package.
   --  @enum Bad_Pixel_List_Event Owned bad-pixel defect list.
   --  @enum Line_Of_Sight_Report_Event Owned sensor-relative pointing report.
   --  @enum Line_Of_Sight_Euler_Event Owned aperture line-of-sight Euler data.
   --  @enum Navigation_Response_Event Owned navigation acknowledgement; distinct from
   --  request-handle completion.
   type Metadata_Selection is array (Metadata_Kind) of Boolean;
   --  True requests registration of the corresponding callback family;
   --  False omits it. Select at least one family when calling Open.
   type Bad_Pixel_Reason is (Unknown);
   --  Supported defect reason subset; the pinned enum currently defines only Unknown.
   --  @enum Unknown Provider does not identify a specific reason for this bad pixel.
   type Bad_Pixel is record
      Row    : Interfaces.Unsigned_32;
      Column : Interfaces.Unsigned_32;
      Reason : Bad_Pixel_Reason;
   end record;
   --  One copied provider-reported bad pixel; coordinates are retained without renumbering or
   --  defect correction.
   --  @field Row Reported pixel row coordinate; the pinned header does not establish a
   --  coordinate-origin convention.
   --  @field Column Reported pixel column coordinate, without bridge renumbering.
   --  @field Reason Reported supported defect reason; unknown enum values cause event rejection.
   type Bad_Pixel_List is private;
   --  Owned bad-pixel collection with separate source-reported size/count. Actual copied vector
   --  length is authoritative for indexed access; reported counts are not used to truncate the
   --  vector.
   type Azimuth_Elevation is record
      Azimuth_Rad, Elevation_Rad : Long_Float;
   end record;
   --  Azimuth/elevation representation based on pinned AMS Math AzEl. Angle components are
   --  radians; the containing rate field must be distinguished from angles.
   --  @field Azimuth_Rad Azimuth component; radians for an angle. The pointing-rate field has no
   --  explicitly documented time denominator upstream.
   --  @field Elevation_Rad Elevation component; radians for an angle. The pointing-rate field has
   --  no explicitly documented time denominator upstream.
   type Line_Of_Sight_Report is record
      System_Time_NS         : Long_Long_Integer;
      Pointing_Angle         : Azimuth_Elevation;
      Pointing_Angle_Rates   : Azimuth_Elevation;
      At_Speed               : Boolean;
      In_Tolerance           : Boolean;
      Platform_Attitude      : AMS.MEL.Status.Euler;
      Validity_Flag_Bitfield : Interfaces.Unsigned_32;
      Image_Rotation_Rad     : Long_Float;
   end record;
   --  Owned sensor pointing report copied without transformations. Validity bits are preserved but
   --  their positions are not defined by the pinned header.
   --  @field System_Time_NS Provider system time in nanoseconds; clock and epoch are unspecified.
   --  @field Pointing_Angle Azimuth/elevation angles relative to the sensor, in radians.
   --  @field Pointing_Angle_Rates Provider pointing-rate components represented by AzEl; the
   --  pinned report does not explicitly establish rate units.
   --  @field At_Speed Provider indication that the MFA is at scan speed, subject to the validity
   --  field.
   --  @field In_Tolerance Provider indication that the MFA is within desired-position tolerance,
   --  subject to the validity field.
   --  @field Platform_Attitude Platform Euler attitude; consult the canonical Status Euler
   --  description and the validity field.
   --  @field Validity_Flag_Bitfield Raw validity value for at-speed, in-tolerance and
   --  platform-attitude fields; no bit positions are invented.
   --  @field Image_Rotation_Rad Provider image rotation in radians; no rotation is applied by the
   --  bridge.
   type Line_Of_Sight_Euler is record
      System_Time_NS : Long_Long_Integer;
      Attitude       : AMS.MEL.Status.Euler;
      Attitude_Rates : AMS.MEL.Status.Euler;
   end record;
   --  Owned aperture line-of-sight Euler angles and rates at their time of validity.
   --  @field System_Time_NS Line-of-sight time of validity in nanoseconds; no clock or epoch is
   --  specified.
   --  @field Attitude Euler angles describing aperture line of sight, in radians.
   --  @field Attitude_Rates Euler angle rates describing aperture line-of-sight rate, in radians
   --  per second.
   subtype Navigation_Response is AMS.MEL.IR.Image.Navigation_Response;
   --  Source-compatible subtype of the canonical Image Navigation Response, preserving response
   --  timestamp and both identifiers; see that type for units and identity semantics.
   function Reported_Size (Value : Bad_Pixel_List) return Interfaces.Unsigned_32;
   --  Provider-reported bad-pixel list size in bytes; not recomputed from copied entries.
   --  @param Value Owned bad-pixel list to inspect.
   --  @return Provider-reported bad-pixel list size in bytes; not recomputed from copied entries.
   function Reported_Count (Value : Bad_Pixel_List) return Interfaces.Unsigned_32;
   --  Provider-reported bad-pixel count; may differ from the copied collection length.
   --  @param Value Owned bad-pixel list to inspect.
   --  @return Provider-reported bad-pixel count; may differ from the copied collection length.
   function Pixel_Count (Value : Bad_Pixel_List) return Natural;
   --  Actual length of the copied bad-pixel collection, used for indexing.
   --  @param Value Owned bad-pixel list to inspect.
   --  @return Actual length of the copied bad-pixel collection, used for indexing.
   function Pixel_At (Value : Bad_Pixel_List; Index : Positive) return Bad_Pixel;
   --  Copied bad-pixel entry at the one-based sequence index.
   --  @param Value Owned bad-pixel list to inspect.
   --  @param Index One-based position; raises Constraint Error beyond the actual copied length.
   --  @return Copied bad-pixel entry at the one-based sequence index.
   type Metadata_Counters is record
      Events_Received           : AMS.MEL.IR.Counter;
      Events_Dropped_Queue_Full : AMS.MEL.IR.Counter;
      Malformed_Or_Unsupported  : AMS.MEL.IR.Counter;
   end record;
   --  Saturating unsigned callback counters shared across the four kinds; these count callback
   --  activity, not successful Ada Receive calls.
   --  @field Events_Received Callback entries observed, incremented even when consumption has
   --  become inactive.
   --  @field Events_Dropped_Queue_Full Valid copied incoming events discarded because the bounded
   --  queue is full; existing events are retained.
   --  @field Malformed_Or_Unsupported Null, unsupported or malformed events and copying/allocation
   --  failures rejected at the callback boundary.
   type Metadata_Stream is limited private;
   --  Limited owner of public metadata consumption. Callback state belongs to the image stream and
   --  can outlive this public owner. Close deactivates consumption, not provider callback
   --  unregistration; finalization attempts non-raising cleanup. Serialize operations on the same
   --  Ada owner.
   type Metadata_Event is private;
   --  Ada-owned tagged snapshot of one metadata event. Native temporary storage is closed before
   --  Receive returns; the value survives metadata stream, image stream and Session closure. No
   --  borrowed provider pointer escapes.
   function Open
     (Stream : AMS.MEL.IR.Image_Stream; Queue_Capacity : Positive) return Metadata_Stream;
   --  Registers all four supported callbacks on an attached or running image stream, once per
   --  image stream, including after registration failure. Prefer registration before Start to
   --  avoid missing early events. A failed or unsupported registration raises Provider Error and
   --  publishes no metadata owner; already registered callbacks retain inactive state until
   --  provider-channel destruction because upstream supplies no unregister operation. All kinds
   --  share one bounded drop-incoming queue, ordered by successful enqueue under its mutex, not by
   --  timestamps or concurrent callback entry order. Closing metadata does not close the image
   --  stream.
   --  @param Stream Owning image stream, not stopping, stopped or failed.
   --  @param Queue_Capacity Maximum number of queued events across all four kinds.
   --  @return Limited metadata-consumption owner.
   --  @exception Provider_Error Closed/ineligible stream, repeated registration attempt,
   --  registration rejection/exception or native failure.
   function Open
     (Stream : AMS.MEL.IR.Image_Stream; Queue_Capacity : Positive; Selection : Metadata_Selection)
      return Metadata_Stream;
   --  Registers only the selected families, with the same bounded queue and lifetime as the
   --  all-family Open. Both overloads share a single registration attempt per eligible Image
   --  stream, including after a selected provider refusal or exception. An empty selection is
   --  rejected before registration and does not consume that attempt. If a registration fails,
   --  no owner is published and later families are not registered.
   --  @param Stream Owning attached or running Image stream; serialize with its lifecycle calls.
   --  @param Queue_Capacity Maximum number of queued events across the selected families.
   --  @param Selection Nonempty set of requested callback families, indexed by event kind.
   --  @return Limited metadata-consumption owner.
   --  @exception Provider_Error Empty selection, closed/ineligible stream, repeated attempt,
   --  registration refusal/exception or native failure.
   function Receive
     (Stream : Metadata_Stream; Timeout_Milliseconds : Natural := 0) return Metadata_Event;
   --  Dequeues one event and copies all active payload into Ada ownership before releasing its
   --  native temporary. Already queued events can drain after logical image Stop/Close; once
   --  empty, stopped consumption raises Stream Stopped. Provider callbacks never invoke Ada code.
   --  No automatic registration or optional callback binding is performed.
   --  @param Stream Open metadata-consumption owner; externally serialize access and Close.
   --  @param Timeout_Milliseconds Maximum queue wait in milliseconds; zero polls.
   --  @return Independent owned event of one of the four supported kinds.
   --  @exception Timeout_Error Active queue remained empty until the wait expired.
   --  @exception Stream_Stopped Inactive or stopped queue is empty.
   --  @exception Provider_Error Closed metadata owner, invalid converted event, or native
   --  operation failure.
   function Counters (Stream : Metadata_Stream) return Metadata_Counters;
   --  Copies the current native counters without consuming queued events. Values saturate at the
   --  maximum counter value.
   --  @param Stream Open public metadata owner.
   --  @return Owned snapshot of callback counters.
   --  @exception Provider_Error Closed owner or native query failure.
   procedure Close (Stream : in out Metadata_Stream);
   --  Idempotently closes public metadata consumption and wakes native waiters. Does not
   --  unregister provider callbacks, close the image stream, or guarantee immediate callback
   --  quiescence. Channel-owned callback state survives for safe later provider calls until
   --  channel destruction. Automatic finalization attempts cleanup without raising.
   --  @param Stream Metadata owner to close; serialize against Receive and other uses.
   --  @exception Provider_Error Native close failed.
   function Kind (Event : Metadata_Event) return Metadata_Kind;
   --  Returns the kind of this owned event.
   --  @param Event Event snapshot to inspect.
   --  @return Discriminator selecting the applicable payload accessor.
   function Bad_Pixel_List_Value (Event : Metadata_Event) return Bad_Pixel_List;
   --  Copies the bad-pixel list payload from an event of the corresponding kind. The body
   --  explicitly raises Provider Error for an incorrect kind; these accessors do not rely on
   --  declared preconditions.
   --  @param Event Owned event with the corresponding kind.
   --  @return Independent owned bad-pixel list value.
   --  @exception Provider_Error Event kind does not match this accessor.
   function Line_Of_Sight_Report_Value (Event : Metadata_Event) return Line_Of_Sight_Report;
   --  Copies the line-of-sight report payload from an event of the corresponding kind. The body
   --  explicitly raises Provider Error for an incorrect kind; these accessors do not rely on
   --  declared preconditions.
   --  @param Event Owned event with the corresponding kind.
   --  @return Independent owned line-of-sight report value.
   --  @exception Provider_Error Event kind does not match this accessor.
   function Line_Of_Sight_Euler_Value (Event : Metadata_Event) return Line_Of_Sight_Euler;
   --  Copies the line-of-sight Euler payload from an event of the corresponding kind. The body
   --  explicitly raises Provider Error for an incorrect kind; these accessors do not rely on
   --  declared preconditions.
   --  @param Event Owned event with the corresponding kind.
   --  @return Independent owned line-of-sight Euler value.
   --  @exception Provider_Error Event kind does not match this accessor.
   function Navigation_Response_Value (Event : Metadata_Event) return Navigation_Response;
   --  Copies the navigation response payload from an event of the corresponding kind. The body
   --  explicitly raises Provider Error for an incorrect kind; these accessors do not rely on
   --  declared preconditions.
   --  @param Event Owned event with the corresponding kind.
   --  @return Independent owned navigation response value.
   --  @exception Provider_Error Event kind does not match this accessor.

   type NUC_Stream is limited private;
   --  Limited opt-in owner of ImageChannel @Optional NUC_TempData reception, independent of
   --  Metadata_Stream. Close deactivates consumption, not provider callback registration;
   --  finalization attempts non-raising cleanup. Serialize operations on the same owner.
   function Open_NUC
     (Stream : AMS.MEL.IR.Image_Stream; Queue_Capacity : Positive) return NUC_Stream;
   --  Registers the upstream ImageChannel NUC_TempData callback once per image stream, including
   --  after failure. Registration may deliver synchronously. Failure publishes no owner; the
   --  retained callback stays inactive because upstream has no unregister. Events share one
   --  bounded drop-incoming queue in successful-enqueue order; the owner stops with the stream.
   --  @param Stream Attached or running image stream.
   --  @param Queue_Capacity Maximum number of queued NUC_TempData messages.
   --  @return Limited NUC consumption owner.
   --  @exception AMS.MEL.IR.NUC.Not_Supported Provider answered NotSupported.
   --  @exception Provider_Error Closed/ineligible stream, repeated attempt, other registration
   --  failure or exception, or native failure.
   function Receive_NUC
     (Stream : NUC_Stream; Timeout_Milliseconds : Natural := 0) return AMS.MEL.IR.NUC.NUC_Temp_Data;
   --  Dequeues one message and copies its complete ordered points into Ada ownership before
   --  releasing the native event. Queued messages drain after the image stream stops.
   --  @param Stream Open NUC owner.
   --  @param Timeout_Milliseconds Maximum queue wait in milliseconds; zero polls.
   --  @return Owned NUC_TempData independent of all native owners.
   --  @exception Timeout_Error Active queue remained empty until the wait expired.
   --  @exception Stream_Stopped Inactive or stopped queue is empty.
   --  @exception Provider_Error Closed owner, invalid native data or native failure.
   function NUC_Counters (Stream : NUC_Stream) return Metadata_Counters;
   --  Copies saturating NUC callback counters without consuming messages.
   --  @param Stream Open NUC owner.
   --  @return Received, queue-full dropped and malformed/unsupported counts.
   --  @exception Provider_Error Closed owner or native query failure.
   procedure Close (Stream : in out NUC_Stream);
   --  Idempotently deactivates NUC consumption; does not unregister the provider callback or
   --  close the image stream.
   --  @param Stream NUC owner to close.
   --  @exception Provider_Error Native close failed.
   type Camera_Response_Stream is limited private;
   --  Limited opt-in owner of ImageChannel CameraCommandResp reception, independent of Open, the
   --  NUC owner and every CameraCommand request. Explicit Close is preferred; finalization
   --  attempts non-raising cleanup. Serialize operations on the same owner.
   function Open_Camera_Response
     (Stream : AMS.MEL.IR.Image_Stream; Queue_Capacity : Positive) return Camera_Response_Stream;
   --  Registers the upstream ImageChannel CameraCommandResp callback once per image stream,
   --  including after failure. Registration may deliver synchronously. Failure publishes no
   --  owner; the retained callback stays inactive because upstream has no unregister. Responses
   --  are copied before the callback returns into one bounded drop-incoming queue; the owner
   --  stops with the stream. Delivery never proves a CameraCommand request completed.
   --  @param Stream Attached or running image stream.
   --  @param Queue_Capacity Maximum number of queued responses.
   --  @return Limited CameraCommandResp consumption owner.
   --  @exception AMS.MEL.IR.Camera.Not_Supported Provider answered NotSupported.
   --  @exception Provider_Error Closed/ineligible stream, repeated attempt, other registration
   --  failure or exception, or native failure.
   function Receive_Camera_Response
     (Stream : Camera_Response_Stream; Timeout_Milliseconds : Natural := 0)
      return AMS.MEL.IR.Camera.Camera_Command_Response;
   --  Dequeues one complete response in successful-enqueue order. Queued responses drain after
   --  the image stream stops.
   --  @param Stream Open owner.
   --  @param Timeout_Milliseconds Maximum queue wait in milliseconds; zero polls.
   --  @return Owned response independent of all native owners.
   --  @exception Timeout_Error Active queue remained empty until the wait expired.
   --  @exception Stream_Stopped Inactive or stopped queue is empty.
   --  @exception Provider_Error Closed owner, invalid native data or native failure.
   function Camera_Response_Counters (Stream : Camera_Response_Stream) return Metadata_Counters;
   --  Copies saturating callback counters without consuming responses.
   --  @param Stream Open owner.
   --  @return Received, queue-full dropped and malformed counts.
   --  @exception Provider_Error Closed owner or native query failure.
   procedure Close (Stream : in out Camera_Response_Stream);
   --  Idempotently deactivates consumption; does not unregister the provider callback or close
   --  the image stream.
   --  @param Stream Owner to close.
   --  @exception Provider_Error Native close failed.
   type Optical_Distortion_Map_Stream is limited private;
   --  Limited opt-in owner of ImageChannel @Optional OpticalDistortionMap reception, independent
   --  of Metadata_Stream, NUC_Stream and Camera_Response_Stream. Explicit Close is preferred;
   --  finalization attempts non-raising cleanup. Serialize operations on the same owner.
   function Open_Optical_Distortion_Map
     (Stream : AMS.MEL.IR.Image_Stream; Queue_Capacity : Positive)
      return Optical_Distortion_Map_Stream;
   --  Registers the upstream ImageChannel OpticalDistortionMap callback once per image stream,
   --  including after failure. Registration may deliver synchronously. Failure publishes no
   --  owner; the retained callback stays inactive because upstream has no unregister. Each map
   --  is deep-copied before the callback returns into one bounded drop-incoming queue; a full
   --  queue drops valid maps without copying them. The owner stops with the stream.
   --  @param Stream Attached or running image stream.
   --  @param Queue_Capacity Maximum number of queued maps.
   --  @return Limited OpticalDistortionMap consumption owner.
   --  @exception AMS.MEL.IR.Optical_Distortion_Map.Not_Supported Provider answered NotSupported.
   --  @exception Provider_Error Closed/ineligible stream, repeated attempt, other registration
   --  failure or exception, or native failure.
   function Receive_Optical_Distortion_Map
     (Stream : Optical_Distortion_Map_Stream; Timeout_Milliseconds : Natural := 0)
      return AMS.MEL.IR.Optical_Distortion_Map.Map_Value;
   --  Dequeues one map in successful-enqueue order and copies every scalar and both complete
   --  collections into Ada ownership before releasing the native event. Queued maps drain after
   --  the image stream stops.
   --  @param Stream Open owner.
   --  @param Timeout_Milliseconds Maximum queue wait in milliseconds; zero polls.
   --  @return Owned map independent of the native event, stream, Session and provider library.
   --  @exception Timeout_Error Active queue remained empty until the wait expired.
   --  @exception Stream_Stopped Inactive or stopped queue is empty.
   --  @exception Provider_Error Closed owner, failed provider cleanup, invalid native data or
   --  native failure.
   function Optical_Distortion_Map_Counters
     (Stream : Optical_Distortion_Map_Stream) return Metadata_Counters;
   --  Copies saturating callback counters without consuming maps.
   --  @param Stream Open owner.
   --  @return Received, queue-full dropped and malformed counts.
   --  @exception Provider_Error Closed owner or native query failure.
   procedure Close (Stream : in out Optical_Distortion_Map_Stream);
   --  Idempotently deactivates consumption; does not unregister the provider callback, wait for
   --  callback quiescence or close the image stream. Maps already received stay owned.
   --  @param Stream Owner to close.
   --  @exception Provider_Error Native close failed.
   type Line_Of_Sight_Quaternion_Stream is limited private;
   --  Limited opt-in owner of ImageChannel @RequiredIfLOSQuaternion LineOfSightQuaternion
   --  reception, independent of Metadata_Stream, NUC_Stream, Camera_Response_Stream and
   --  Optical_Distortion_Map_Stream. Explicit Close is preferred; finalization attempts
   --  non-raising cleanup. Serialize operations on the same owner.
   function Open_Line_Of_Sight_Quaternion
     (Stream : AMS.MEL.IR.Image_Stream; Queue_Capacity : Positive)
      return Line_Of_Sight_Quaternion_Stream;
   --  Registers the upstream ImageChannel LineOfSightQuaternion callback once per image stream,
   --  including after failure. Registration may deliver synchronously. Failure publishes no
   --  owner; the retained callback stays inactive because upstream has no unregister. Each value
   --  is copied before the callback returns into one bounded drop-incoming queue; a full queue
   --  drops values without copying them, and a null payload is counted malformed. No
   --  normalization or other validity rule is applied. The owner stops with the stream.
   --  @param Stream Attached or running image stream.
   --  @param Queue_Capacity Maximum number of queued values.
   --  @return Limited LineOfSightQuaternion consumption owner.
   --  @exception AMS.MEL.IR.Line_Of_Sight_Quaternion.Not_Supported Provider answered
   --  NotSupported.
   --  @exception Provider_Error Closed/ineligible stream, repeated attempt, other registration
   --  failure or exception, or native failure.
   function Receive_Line_Of_Sight_Quaternion
     (Stream : Line_Of_Sight_Quaternion_Stream; Timeout_Milliseconds : Natural := 0)
      return AMS.MEL.IR.Line_Of_Sight_Quaternion.Line_Of_Sight_Value;
   --  Dequeues one value in successful-enqueue order and copies the time, quaternion and rates
   --  into Ada ownership before releasing the native event. Queued values drain after the image
   --  stream stops. A received value is provider data, not proof of a normalized, accurate or
   --  independently usable attitude.
   --  @param Stream Open owner.
   --  @param Timeout_Milliseconds Maximum queue wait in milliseconds; zero polls.
   --  @return Owned value independent of the native event, stream, Session and provider library.
   --  @exception Timeout_Error Active queue remained empty until the wait expired.
   --  @exception Stream_Stopped Inactive or stopped queue is empty.
   --  @exception Provider_Error Closed owner, failed provider cleanup or native failure.
   function Line_Of_Sight_Quaternion_Counters
     (Stream : Line_Of_Sight_Quaternion_Stream) return Metadata_Counters;
   --  Copies saturating callback counters without consuming values.
   --  @param Stream Open owner.
   --  @return Received, queue-full dropped and malformed counts.
   --  @exception Provider_Error Closed owner or native query failure.
   procedure Close (Stream : in out Line_Of_Sight_Quaternion_Stream);
   --  Idempotently deactivates consumption; does not unregister the provider callback, wait for
   --  callback quiescence or close the image stream. Values already received stay owned.
   --  @param Stream Owner to close.
   --  @exception Provider_Error Native close failed.
   subtype Candidate_Object_Message is Track.Metadata.Candidate_Object_Message;
   --  Owned value shared with Track.Metadata. Use its Header, Inertial_State,
   --  Hot_Region_Count/At and Candidate_Object_Count/At accessors (one-based).
   type Candidate_Object_Stream is limited private;
   --  Independent Image CandidateObjectMessage receiver. Serialize operations
   --  on one owner. Explicit Close is preferred; finalization is non-raising.
   function Open_Candidate_Objects
     (Stream : Image_Stream; Queue_Capacity : Positive := 16) return Candidate_Object_Stream;
   --  Register only the advertised inbound callback, once per attachment even
   --  after refusal. No Start, frame acquisition or Buffer registration needed.
   --  @param Stream Attached or running acquisition or control-only Image.
   --  @param Queue_Capacity Maximum queued messages; drop incoming when full.
   --  @return Limited consumption owner, independent of all other metadata.
   --  @exception Provider_Error Not advertised, ineligible, duplicate, refusal or native failure.
   function Receive_Candidate_Objects
     (Stream : Candidate_Object_Stream; Timeout_Milliseconds : Natural := 0)
      return Candidate_Object_Message;
   --  Copy one complete message. Both collections retain order and duplicates;
   --  only the declared prefix of the 900 candidate slots is meaningful.
   --  @param Stream Open candidate receiver, preserved across Disable and restart.
   --  @param Timeout_Milliseconds Maximum wait in milliseconds; zero polls.
   --  @return Ada-owned snapshot independent of receiver, Image, Session and provider.
   --  @exception Timeout_Error Empty active queue at expiry.
   --  @exception Stream_Stopped Terminal Image Stop or Close and queue drained.
   --  @exception Provider_Error Closed receiver, failed queue or native failure.
   function Candidate_Object_Counters (Stream : Candidate_Object_Stream) return Metadata_Counters;
   --  Read counters without consuming messages. Callback copy exceptions fail
   --  this queue rather than publishing an incomplete message.
   --  @param Stream Open candidate receiver.
   --  @return Saturating callback, drop and malformed counts.
   --  @exception Provider_Error Closed receiver or native failure.
   procedure Close (Stream : in out Candidate_Object_Stream);
   --  Idempotently deactivate consumption; no provider unregister or Image close.
   --  @param Stream Candidate owner to close.
   --  @exception Provider_Error Native close failed.
   subtype Candidate_Object_PreProc_Message is Track.Metadata.Candidate_Object_PreProc_Message;
   --  Owned Track.Metadata value. Use Header, Inertial_State, Hot_Region_Count/At
   --  and Candidate_Object_PreProc_Count/At in that package (one-based indices).
   type Candidate_Object_PreProc_Stream is limited private;
   --  Independent optional Image PreProc receiver. Serialize operations on this
   --  owner. Prefer explicit Close; finalization is non-raising.
   function Open_Candidate_Object_PreProcs
     (Stream : Image_Stream; Queue_Capacity : Positive := 16)
      return Candidate_Object_PreProc_Stream;
   --  Register only the advertised PreProc callback, once even after refusal.
   --  No Start, frame acquisition or application Buffer is required.
   --  @param Stream Attached or running acquisition or control-only Image.
   --  @param Queue_Capacity Maximum queued messages; drop incoming when full.
   --  @return Independent receiver preserved across Disable and restart.
   --  @exception Provider_Error Absent capability, duplicate, ineligible, refusal or native failure.
   function Receive_Candidate_Object_PreProcs
     (Stream : Candidate_Object_PreProc_Stream; Timeout_Milliseconds : Natural := 0)
      return Candidate_Object_PreProc_Message;
   --  Copy both ordered collections. The actual PreProc length is independent
   --  of the reported header count and is not limited to 900 entries.
   --  @param Stream Open PreProc receiver.
   --  @param Timeout_Milliseconds Maximum wait in milliseconds; zero polls.
   --  @return Complete Ada snapshot independent of the receiver and provider.
   --  @exception Timeout_Error Empty active queue at expiry.
   --  @exception Stream_Stopped Terminal Image Stop or Close and queue drained.
   --  @exception Provider_Error Closed receiver, failed queue or native failure.
   function Candidate_Object_PreProc_Counters
     (Stream : Candidate_Object_PreProc_Stream) return Metadata_Counters;
   --  Inspect arrivals without consuming messages.
   --  @param Stream Open PreProc receiver.
   --  @return Saturating counters for this receiver alone.
   --  @exception Provider_Error Closed receiver or native failure.
   procedure Close (Stream : in out Candidate_Object_PreProc_Stream);
   --  Release consumption without unregistering or closing other receivers.
   --  @param Stream PreProc owner; repeated Close is harmless.
   --  @exception Provider_Error Native close failed.
private
   type Candidate_Object_PreProc_Stream is limited record
      Queue : Track.Metadata.Metadata_Channel;
   end record;
   type Candidate_Object_Stream is limited record
      Queue : Track.Metadata.Metadata_Channel;
   end record;
   type Line_Of_Sight_Quaternion_Stream is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Image_LOS_Quaternion_Metadata_Handle :=
        AMS.MEL_C_API.Null_Image_LOS_Quaternion_Metadata;
   end record;
   overriding
   procedure Finalize (Stream : in out Line_Of_Sight_Quaternion_Stream);
   --  Non-raising fallback that attempts to close the LineOfSightQuaternion owner.
   --  @param Stream LineOfSightQuaternion owner being finalized.
   type Optical_Distortion_Map_Stream is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Image_ODM_Metadata_Handle :=
        AMS.MEL_C_API.Null_Image_ODM_Metadata;
   end record;
   overriding
   procedure Finalize (Stream : in out Optical_Distortion_Map_Stream);
   --  Non-raising fallback that attempts to close the OpticalDistortionMap owner.
   --  @param Stream OpticalDistortionMap owner being finalized.
   type Camera_Response_Stream is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Camera_Response_Metadata_Handle :=
        AMS.MEL_C_API.Null_Camera_Response_Metadata;
   end record;
   overriding
   procedure Finalize (Stream : in out Camera_Response_Stream);
   type NUC_Stream is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.NUC_Metadata_Handle := AMS.MEL_C_API.Null_NUC_Metadata;
   end record;
   overriding
   procedure Finalize (Stream : in out NUC_Stream);
   --  Non-raising fallback that attempts to close the NUC metadata owner.
   --  @param Stream NUC owner being finalized.
   package Pixel_Vectors is new Ada.Containers.Vectors (Positive, Bad_Pixel);
   type Bad_Pixel_List is record
      Size, Count : Interfaces.Unsigned_32;
      Pixels      : Pixel_Vectors.Vector;
   end record;
   type Metadata_Stream is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Image_Metadata_Handle := AMS.MEL_C_API.Null_Image_Metadata;
   end record;
   overriding
   procedure Finalize (Stream : in out Metadata_Stream);
   type Metadata_Event (Kind_Value : Metadata_Kind := Bad_Pixel_List_Event) is record
      case Kind_Value is
         when Bad_Pixel_List_Event =>
            Bad_Pixel_Value : Bad_Pixel_List;

         when Line_Of_Sight_Report_Event =>
            Report_Value : Line_Of_Sight_Report;

         when Line_Of_Sight_Euler_Event =>
            Euler_Value : Line_Of_Sight_Euler;

         when Navigation_Response_Event =>
            Navigation_Response_Value : Navigation_Response;
      end case;
   end record;
end AMS.MEL.IR.Image.Metadata;
