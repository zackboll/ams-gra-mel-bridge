with AMS.MEL.IR.Stacked_Image;
with AMS.MEL.IR.Channel.Metadata;

package AMS.MEL.IR.LOS3D is
   --  Optional LOS3D metadata, independent of frame delivery. No coordinate
   --  conversions or numerical validation. Check nonfinite components with
   --  'Valid before checked scalar use. Serialize operations on each owner.

   type Reference_Frame is (Body_Frame, MFA, NED);
   --  Exact upstream frame alternatives; Body is a reserved Ada word.
   --  @enum Body_Frame Upstream Body.
   --  @enum MFA Upstream MFA.
   --  @enum NED Upstream NED.

   type Relative_Slant_Range is record
      Slant_Range, Slant_Range_Error, Slant_Range_Rate, Slant_Range_Rate_Error : Long_Float;
   end record;
   --  Four independent upstream values, without inferred units.
   --  @field Slant_Range Reported slant range.
   --  @field Slant_Range_Error Reported slant range error.
   --  @field Slant_Range_Rate Reported rate.
   --  @field Slant_Range_Rate_Error Reported rate error.

   type Orientation_Covariance is record
      Rv_Rv, Rv_Rh, Rh_Rh, Ps_Rv, Ps_Rh, Ps_Ps : Long_Float;
   end record;
   --  Six named upstream entries, not a reconstructed matrix.
   --  @field Rv_Rv Value from getRvRv.
   --  @field Rv_Rh Value from getRvRh.
   --  @field Rh_Rh Value from getRhRh.
   --  @field Ps_Rv Value from getPsRv.
   --  @field Ps_Rh Value from getPsRh.
   --  @field Ps_Ps Value from getPsPs.

   type Az_El_Angle_Pair is record
      Azimuth, Elevation : Long_Float;
   end record;
   --  Ordered upstream angle pair.
   --  @field Azimuth First element.
   --  @field Elevation Second element.

   type Az_El_Uncertainty is record
      Azimuth, Elevation : Long_Float;
   end record;
   --  Ordered upstream uncertainty pair.
   --  @field Azimuth First element.
   --  @field Elevation Second element.

   type Absolute_Reference_Point is record
      Latitude, Longitude, Altitude : Long_Float;
   end record;
   --  Reported reference point, copied without conversion.
   --  @field Latitude Provider latitude in radians.
   --  @field Longitude Provider longitude in radians.
   --  @field Altitude Pin says radians; ambiguous, not interpreted as metres.

   type Message is record
      Timestamp_NS : Long_Long_Integer;
      Slant        : Relative_Slant_Range;
      Covariance   : Orientation_Covariance;
      Frame        : Reference_Frame;
      Angles       : Az_El_Angle_Pair;
      Uncertainty  : Az_El_Uncertainty;
      Point        : Absolute_Reference_Point;
   end record;
   --  Complete owned snapshot, valid after all owners close.
   --  @field Timestamp_NS Signed nanosecond count without an inferred epoch.
   --  @field Slant Relative slant range and rate with their errors.
   --  @field Covariance Orientation covariance entries.
   --  @field Frame Known upstream reference frame.
   --  @field Angles Ordered azimuth and elevation.
   --  @field Uncertainty Independent uncertainty pair.
   --  @field Point Absolute reference point.

   subtype Receiver is LOS3D_Receiver;
   --  Limited queue owner. Closing it does not reset the registration attempt.
   subtype Metadata_Counters is Channel.Metadata.Metadata_Counters;
   --  Saturating entry, overflow and malformed counts. Unknown frames and null
   --  payloads are malformed, including while the active queue is full.

   function Open (Source : Image_Stream; Queue_Capacity : Positive := 16) return Receiver;
   --  Register once on an advertised Image attachment; no Start required.
   --  @param Source Acquisition or control-only Image, attached or running.
   --  @param Queue_Capacity Maximum queued messages; drop incoming when full.
   --  @return Independent receiver, preserved over standalone Disable.
   --  @exception Provider_Error Absent capability, duplicate, refusal or native failure.
   function Open
     (Source : Stacked_Image.Stacked_Channel; Queue_Capacity : Positive := 16) return Receiver;
   --  Register once on an advertised StackedImage attachment without stack delivery.
   --  @param Source Attached or enabled StackedImage owner.
   --  @param Queue_Capacity Maximum queued messages; drop incoming when full.
   --  @return Independent receiver, preserved over standalone Disable.
   --  @exception Provider_Error Absent capability, duplicate, refusal or native failure.
   function Receive (Stream : Receiver; Timeout_Milliseconds : Natural := 0) return Message;
   --  Drain accepted copies before reporting terminal status.
   --  @param Stream Open receiver to poll.
   --  @param Timeout_Milliseconds Maximum wait; zero polls without cancellation.
   --  @return Oldest complete snapshot.
   --  @exception Timeout_Error Active queue empty at deadline.
   --  @exception Stream_Stopped Drained after terminal stop.
   --  @exception Provider_Error Closed receiver, copy failure or failed cleanup.
   function Counters (Stream : Receiver) return Metadata_Counters;
   --  Read callback diagnostics without consuming messages.
   --  @param Stream Open receiver, including after channel closure.
   --  @return Saturating counts including late entries.
   --  @exception Provider_Error Closed receiver or native failure.
   procedure Close (Stream : in out Receiver);
   --  Idempotently release the queue consumer without unregistering upstream.
   --  @param Stream Receiver to close; finalization provides non-raising cleanup.
   --  @exception Provider_Error Native close failure.
end AMS.MEL.IR.LOS3D;
