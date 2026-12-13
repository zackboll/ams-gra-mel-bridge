with Interfaces.C;

package body AMS.MEL.IR.LOS3D is
   package C renames AMS.MEL_C_API;
   use type Interfaces.Integer_32;
   use type Interfaces.C.char;
   use type C.Size_T;
   type Diagnostic is array (C.Size_T range 0 .. 511) of aliased Interfaces.C.char
   with Convention => C;

   function Diagnostic_Text (D : Diagnostic) return String is
      Length : Natural := 0;
   begin
      while Length < D'Length and then D (C.Size_T (Length)) /= Interfaces.C.nul loop
         Length := Length + 1;
      end loop;
      declare
         Text : String (1 .. Length);
      begin
         for I in Text'Range loop
            Text (I) := Character'Val (Interfaces.C.char'Pos (D (C.Size_T (I - 1))));
         end loop;
         return (if Length = 0 then "native LOS3D operation failed" else Text);
      end;
   end Diagnostic_Text;

   function Open (Source : Image_Stream; Queue_Capacity : Positive := 16) return Receiver is
      D : aliased Diagnostic := [others => Interfaces.C.nul];
      R : aliased C.Size_T := 0;
   begin
      return Result : Receiver do
         if C.IR_Image_LOS3D_Open
              (Source.Handle,
               C.Size_T (Queue_Capacity),
               Result.Handle'Access,
               null,
               D'Address,
               D'Length,
               R'Access)
           /= C.Success
         then
            raise Provider_Error with Diagnostic_Text (D);
         end if;
      end return;
   end Open;

   function Open
     (Source : Stacked_Image.Stacked_Channel; Queue_Capacity : Positive := 16) return Receiver
   is (Stacked_Image.Open_LOS3D (Source, Queue_Capacity));

   pragma Compile_Time_Error (Long_Float'Machine_Mantissa /= 53, "LOS3D requires binary64");

   function Receive (Stream : Receiver; Timeout_Milliseconds : Natural := 0) return Message is
      --  Preserve IEEE nonfinite components, as for quaternion metadata.
      pragma Validity_Checks ("F");
      Raw  : aliased C.IR_LOS3D_V1;
      D    : aliased Diagnostic := [others => Interfaces.C.nul];
      R    : aliased C.Size_T := 0;
      Code : constant Interfaces.Integer_32 :=
        C.IR_LOS3D_Receive
          (Stream.Handle,
           Interfaces.Unsigned_32 (Timeout_Milliseconds),
           Raw'Access,
           D'Address,
           D'Length,
           R'Access);
   begin
      if Code = C.Timeout then
         raise Timeout_Error with "LOS3D receive timed out";
      elsif Code = C.Stream_Stopped then
         raise Stream_Stopped with "LOS3D stream stopped";
      elsif Code /= C.Success then
         raise Provider_Error with Diagnostic_Text (D);
      end if;
      return
        (Timestamp_NS => Long_Long_Integer (Raw.Timestamp_NS),
         Slant        =>
           (Long_Float (Raw.Slant_Range),
            Long_Float (Raw.Slant_Range_Error),
            Long_Float (Raw.Slant_Range_Rate),
            Long_Float (Raw.Slant_Range_Rate_Error)),
         Covariance   =>
           (Long_Float (Raw.Rv_Rv),
            Long_Float (Raw.Rv_Rh),
            Long_Float (Raw.Rh_Rh),
            Long_Float (Raw.Ps_Rv),
            Long_Float (Raw.Ps_Rh),
            Long_Float (Raw.Ps_Ps)),
         Frame        =>
           (case Raw.Reference_Frame is
              when 0      => Body_Frame,
              when 1      => MFA,
              when 2      => NED,
              when others => raise Provider_Error with "unknown LOS3D frame"),
         Angles       => (Long_Float (Raw.Azimuth), Long_Float (Raw.Elevation)),
         Uncertainty  =>
           (Long_Float (Raw.Azimuth_Uncertainty), Long_Float (Raw.Elevation_Uncertainty)),
         Point        =>
           (Long_Float (Raw.Latitude), Long_Float (Raw.Longitude), Long_Float (Raw.Altitude)));
   end Receive;

   function Counters (Stream : Receiver) return Metadata_Counters is
      Raw : aliased C.Metadata_Counters_V1;
      D   : aliased Diagnostic := [others => Interfaces.C.nul];
      R   : aliased C.Size_T := 0;
   begin
      if C.IR_LOS3D_Get_Counters (Stream.Handle, Raw'Access, D'Address, D'Length, R'Access)
        /= C.Success
      then
         raise Provider_Error with Diagnostic_Text (D);
      end if;
      return
        (Counter (Raw.Events_Received),
         Counter (Raw.Events_Dropped_Queue_Full),
         Counter (Raw.Malformed_Or_Unsupported));
   end Counters;

   procedure Close (Stream : in out Receiver) is
      D : aliased Diagnostic := [others => Interfaces.C.nul];
      R : aliased C.Size_T := 0;
   begin
      if C.IR_LOS3D_Close (Stream.Handle'Access, D'Address, D'Length, R'Access) /= C.Success then
         raise Provider_Error with Diagnostic_Text (D);
      end if;
   end Close;

end AMS.MEL.IR.LOS3D;
