with Ada.Unchecked_Conversion;
with AMS.MEL.IR.Camera_Conversion;
with AMS.MEL.IR.Capability_Conversion;
with Interfaces.C;
with System.Storage_Elements;

package body AMS.MEL.IR.Image is
   package C renames AMS.MEL_C_API;
   use type Interfaces.Integer_32;
   use type Interfaces.Unsigned_32;
   use type Interfaces.C.size_t;
   use type Interfaces.C.char;
   use type C.Navigation_Request_Handle;
   use type C.Frame_Snapshot_Handle;
   use type System.Address;
   use System.Storage_Elements;
   type View_Access is access all C.IR_Frame_Snapshot_V1;
   type Capability_Access is access all C.IR_Channel_Capability_V1;
   type U32_Access is access all Interfaces.Unsigned_32;
   type Inertial_Access is access all C.IR_Sensor_Inertial_State_V1;
   type Nav_Access is access all C.IR_Sensor_Nav_State_V1;
   function To_View is new Ada.Unchecked_Conversion (System.Address, View_Access);
   function To_Capability is new Ada.Unchecked_Conversion (System.Address, Capability_Access);
   function To_U32 is new Ada.Unchecked_Conversion (System.Address, U32_Access);
   function To_Inertial is new Ada.Unchecked_Conversion (System.Address, Inertial_Access);
   function To_Nav is new Ada.Unchecked_Conversion (System.Address, Nav_Access);
   function Address_At (Base : System.Address; Index, Bytes : Natural) return System.Address
   is (Base + Storage_Offset (Index * Bytes));
   type Diagnostic is array (C.Size_T range 0 .. 511) of aliased Interfaces.C.char
   with Convention => C;
   function Message (Value : Diagnostic) return String is
      Last : Natural := 0;
   begin
      while Last < Value'Length and then Value (C.Size_T (Last)) /= Interfaces.C.nul loop
         Last := Last + 1;
      end loop;
      declare
         Result : String (1 .. Last);
      begin
         for I in Result'Range loop
            Result (I) := Character'Val (Interfaces.C.char'Pos (Value (C.Size_T (I - 1))));
         end loop;
         return (if Result'Length = 0 then "native full IR frame operation failed" else Result);
      end;
   end Message;
   procedure Check (Code : Interfaces.Integer_32; Buffer : Diagnostic) is
   begin
      if Code = C.Timeout then
         raise Timeout_Error;
      elsif Code = C.Stream_Stopped then
         raise Stream_Stopped;
      elsif Code /= C.Success then
         Check_Submission (Code, Message (Buffer));
      end if;
   end Check;
   function Capabilities
     (Object : AMS.MEL.IR.Image_Stream) return AMS.MEL.IR.Channel.Channel_Capability
   is
      Owner   : aliased C.Capability_Handle := C.Null_Capability;
      Address : aliased System.Address := System.Null_Address;
      D       : aliased Diagnostic := [others => Interfaces.C.nul];
      R       : aliased C.Size_T := 0;
      procedure Release is
         Ignored : Interfaces.Integer_32;
      begin
         Ignored := C.IR_Capability_Close (Owner'Access, System.Null_Address, 0, null);
      end Release;
   begin
      Check
        (C.IR_Stream_Get_Capabilities (Object.Handle, Owner'Access, D'Address, D'Length, R'Access),
         D);
      begin
         Check (C.IR_Capability_View (Owner, Address'Access, D'Address, D'Length, R'Access), D);
         declare
            Result : constant AMS.MEL.IR.Channel.Channel_Capability :=
              Capability_Conversion.To_Channel_Capability (To_Capability (Address).all);
         begin
            Release;
            return Result;
         end;
      exception
         when others =>
            Release;
            raise;
      end;
   end Capabilities;
   function As_Channel (Object : AMS.MEL.IR.Image_Stream) return AMS.MEL.IR.Channel.View is
      use type C.Stream_Handle;
      D : aliased Diagnostic := [others => Interfaces.C.nul];
      R : aliased C.Size_T := 0;
   begin
      if Object.Handle = C.Null_Stream then
         raise Provider_Error with "IR Image stream is closed";
      end if;
      return Result : AMS.MEL.IR.Channel.View do
         if C.IR_Channel_From_Stream
              (Object.Handle, Result.Handle'Access, D'Address, D'Length, R'Access)
           /= C.Success
         then
            raise Provider_Error with Message (D);
         end if;
      end return;
   end As_Channel;
   function Direction (Value : C.IR_Directional_V1) return Directional
   is ((Long_Float (Value.X), Long_Float (Value.Y), Long_Float (Value.Z)));
   function Quaternion_Value (Value : C.IR_Quaternion_V1) return Quaternion
   is ((Long_Float (Value.X), Long_Float (Value.Y), Long_Float (Value.Z), Long_Float (Value.W)));
   function Error_Value (Value : C.IR_Nav_Error_V1) return Nav_Error
   is ((Long_Float (Value.X), Long_Float (Value.Y), Long_Float (Value.Z), Long_Float (Value.W)));
   function Orientation_Value (Value : C.IR_Orientation_V1) return Orientation is
   begin
      if Value.Kind = 0 then
         return
           (Euler_Orientation,
            (Long_Float (Value.Euler.Roll),
             Long_Float (Value.Euler.Pitch),
             Long_Float (Value.Euler.Yaw)));
      elsif Value.Kind = 1 then
         return (Quaternion_Orientation, Quaternion_Value (Value.Quaternion));
      else
         raise Provider_Error with "invalid native orientation kind";
      end if;
   end Orientation_Value;
   function Copy_String (Value : C.String_View_V1) return String is
      type Char_Access is access all Interfaces.C.char;
      function To_Char is new Ada.Unchecked_Conversion (System.Address, Char_Access);
   begin
      if Value.Size = 0 then
         return "";
      end if;
      declare
         Result : String (1 .. Natural (Value.Size));
      begin
         for I in Result'Range loop
            Result (I) :=
              Character'Val
                (Interfaces.C.char'Pos (To_Char (Address_At (Value.Data, I - 1, 1)).all));
         end loop;
         return Result;
      end;
   end Copy_String;
   procedure Return_Snapshot
     (Handle : aliased in out C.Frame_Snapshot_Handle; Origin : Interfaces.Unsigned_32)
   is
      Ignored : Interfaces.Integer_32;
   begin
      Ignored := C.IR_Frame_Snapshot_Return_V1 (Handle'Access, Origin);
   end Return_Snapshot;
   function Open
     (Parent : Session; Config : Image_Config; Agreement : Acquisition_Agreement)
      return Image_Stream
   is
      Raw : aliased constant C.IR_Acquisition_V1 :=
        (Profile    => C.IR_Tight_U16,
         Bit_Depth  =>
           (case Agreement.Depth is
              when Mono10 => 10,
              when Mono12 => 12,
              when Mono14 => 14,
              when Mono16 => 16),
         Byte_Order => Byte_Order'Pos (Agreement.Order),
         Alignment  => Bit_Alignment'Pos (Agreement.Alignment));
   begin
      if (Agreement.Depth = Mono16) /= (Agreement.Alignment = Full_Width) then
         raise Constraint_Error with "invalid significant-bit alignment";
      end if;
      return Attach_Image (Parent, Config, Raw'Access);
   end Open;

   function Open
     (Parent         : Session;
      Config         : Image_Config;
      Agreement      : Float32_Agreement;
      Expected_Order : Explicit_Order) return Image_Stream
   is
      Raw : aliased constant C.IR_Acquisition_V1 :=
        (Profile    => C.IR_Tight_F32,
         Bit_Depth  => 32,
         Byte_Order => Byte_Order'Pos (Agreement.Order),
         Alignment  => 0);
   begin
      if Config.Channel /= Agreement.Channel_ID or else Expected_Order /= Agreement.Order then
         raise Constraint_Error with "channel or order differs from Float32 agreement";
      end if;
      return Attach_Image (Parent, Config, Raw'Access);
   end Open;

   function Mono8_Representation
     (Format           : Channel.Pixel_Format;
      BPP, W, H, Bands : Interfaces.Unsigned_32;
      Band             : Byte;
      Bytes            : Natural) return Image_Representation
   is
      use type Channel.Pixel_Format;
      use type Interfaces.Unsigned_64;
   begin
      if Bytes = 0
        or else Format /= Channel.Mono
        or else BPP /= 8
        or else Bands /= 1
        or else Interfaces.Unsigned_64 (W) * Interfaces.Unsigned_64 (H)
                /= Interfaces.Unsigned_64 (Bytes)
      then
         raise Provider_Error with "invalid Mono8 payload representation";
      end if;
      return
        (Format             => Format,
         Reported_Bit_Depth => 8,
         Bits_Per_Pixel     => BPP,
         Width              => W,
         Height             => H,
         Number_Of_Bands    => Bands,
         Band_Index         => Band,
         Storage            => Byte_Aligned,
         Sample             => Unsigned_Integer,
         Order              => Unspecified_Order,
         Storage_Bits       => 8,
         Row_Pitch_Bytes    => Natural (W),
         Payload_Bytes      => Bytes);
   end Mono8_Representation;

   --  Converts every small metadata field of a native frame snapshot view
   --  into Ada-owned storage and records the bulk pixel payload as a borrowed
   --  address/length pair. The payload itself is deliberately NOT copied here:
   --  this one conversion serves both the owned-copy Receive path, which adds
   --  its own explicit copy afterwards, and the borrowed Acquire_Frame path,
   --  which never copies the payload at all.
   function To_Lease_Metadata
     (Raw : C.IR_Frame_Snapshot_V1; Description : C.IR_Representation_V1) return Lease_Metadata
   is
      A      : C.IR_Acquisition_V1 renames Description.Admitted;
      Pitch  : constant C.Size_T := Description.Row_Pitch_Bytes;
      Result : Lease_Metadata;
   begin
      if Raw.Pixel_Format > 2 or else Raw.Image_Type > 2 or else Raw.Image_Flip > 3 then
         raise Provider_Error with "invalid native full frame enum";
      end if;
      Result.Time := Long_Long_Integer (Raw.System_Time_NS);
      Result.Integration := Long_Long_Integer (Raw.Integration_Time_NS);
      Result.W := Raw.Width;
      Result.H := Raw.Height;
      Result.BPP := Raw.Bits_Per_Pixel;
      Result.Bands := Raw.Number_Of_Bands;
      Result.HFOV := Long_Float (Raw.Horizontal_FOV_Rad);
      Result.VFOV := Long_Float (Raw.Vertical_FOV_Rad);
      Result.Sensor :=
        (AMS.MEL.IR.Create_Component_Location
           (Long_Float (Raw.Contributing_Sensor.Location.Offset_X_M),
            Long_Float (Raw.Contributing_Sensor.Location.Offset_Y_M),
            Long_Float (Raw.Contributing_Sensor.Location.Offset_Z_M),
            Copy_String (Raw.Contributing_Sensor.Location.Key),
            Copy_String (Raw.Contributing_Sensor.Location.System_Name)),
         Raw.Contributing_Sensor.Sensor_ID);
      Result.Format := AMS.MEL.IR.Channel.Pixel_Format'Val (Raw.Pixel_Format);
      Result.ID := Raw.Frame_ID;
      Result.Sub_ID := Raw.Subframe_ID;
      Result.Sub_Total := Raw.Subframe_Total;
      Result.Kind := Full_Image_Type'Val (Raw.Image_Type);
      Result.Flip := AMS.MEL.IR.Image_Flip'Val (Raw.Image_Flip);
      if Raw.Image_Flags.Size > 0 then
         for I in 0 .. Natural (Raw.Image_Flags.Size) - 1 loop
            declare
               V : constant Interfaces.Unsigned_32 :=
                 To_U32 (Address_At (Raw.Image_Flags.Data, I, 4)).all;
            begin
               if V > 3 then
                  raise Provider_Error with "invalid native image flag";
               end if;
               Result.Flags.Append (Image_Flag'Val (V));
            end;
         end loop;
      end if;
      Result.D_Row := Long_Float (Raw.Dither_Row);
      Result.D_Column := Long_Float (Raw.Dither_Column);
      Result.Row := Raw.Row_Offset;
      Result.Column := Raw.Column_Offset;
      if Raw.Sensor_Inertial_States.Size > 0 then
         for I in 0 .. Natural (Raw.Sensor_Inertial_States.Size) - 1 loop
            declare
               V : constant C.IR_Sensor_Inertial_State_V1 :=
                 To_Inertial
                   (Address_At
                      (Raw.Sensor_Inertial_States.Data,
                       I,
                       C.IR_Sensor_Inertial_State_V1'Object_Size / System.Storage_Unit)).all;
            begin
               Result.Inertial.Append
                 (Sensor_Inertial_State'
                    (Long_Long_Integer (V.System_Time_NS),
                     Quaternion_Value (V.Q_XYZW),
                     Quaternion_Value (V.Q_ECEF_XYZW),
                     Direction (V.Sensor_Position),
                     Direction (V.Sensor_Velocity),
                     (V.Uncertainties.Sensor_Uncertainties,
                      V.Uncertainties.Platform_Uncertainties)));
            end;
         end loop;
      end if;
      if Raw.Sensor_Nav_States.Size > 0 then
         for I in 0 .. Natural (Raw.Sensor_Nav_States.Size) - 1 loop
            declare
               V : constant C.IR_Sensor_Nav_State_V1 :=
                 To_Nav
                   (Address_At
                      (Raw.Sensor_Nav_States.Data,
                       I,
                       C.IR_Sensor_Nav_State_V1'Object_Size / System.Storage_Unit)).all;
            begin
               if V.Coordinate_System > 3 then
                  raise Provider_Error with "invalid native coordinate system";
               end if;
               Result.Nav.Append
                 (Sensor_Nav_State'
                    (Direction (V.Position),
                     Direction (V.Velocity),
                     Direction (V.Acceleration),
                     Error_Value (V.Position_Error),
                     Error_Value (V.Velocity_Error),
                     Error_Value (V.Acceleration_Error),
                     Orientation_Value (V.Orientation),
                     Error_Value (V.Orientation_Error),
                     Orientation_Value (V.Orientation_Velocity),
                     Error_Value (V.Orientation_Velocity_Error),
                     Orientation_Value (V.Orientation_Acceleration),
                     Error_Value (V.Orientation_Acceleration_Error),
                     Coordinate_System'Val (V.Coordinate_System)));
            end;
         end loop;
      end if;
      Result.Band := Raw.Band_Index;
      --  Bulk payload: pointer and length only. Fail closed on a span that
      --  cannot be represented as a safe Ada array, or on a null pointer with
      --  a nonzero size, instead of performing unchecked memory access.
      if Raw.Pixels.Size > C.Size_T (Natural'Last) then
         raise Provider_Error with "native pixel span exceeds Ada index range";
      end if;
      Result.Payload_Size := Natural (Raw.Pixels.Size);
      Result.Payload := Raw.Pixels.Data;
      if Result.Payload_Size > 0 and then Result.Payload = System.Null_Address then
         raise Provider_Error with "native pixel span has a null pointer with a nonzero size";
      end if;
      --  Check the returned contract and byte bounds before creating an Ada view.
      --  Division avoids forming width * height * sample bytes in a narrower type.
      if Raw.Pixel_Format /= 0
        or else Raw.Number_Of_Bands /= 1
        or else Raw.Width = 0
        or else Raw.Height = 0
        or else Pitch = 0
        or else Pitch > C.Size_T (Natural'Last)
        or else (if A.Profile = C.IR_Tight_U8
                 then
                   A.Bit_Depth /= 8
                   or else Raw.Bits_Per_Pixel /= 8
                   or else A.Byte_Order /= 0
                   or else A.Alignment /= 0
                   or else Pitch /= C.Size_T (Raw.Width)
                 elsif A.Profile = C.IR_Tight_F32
                 then
                   A.Bit_Depth /= 32
                   or else Raw.Bits_Per_Pixel /= 32
                   or else A.Byte_Order not in 1 .. 2
                   or else A.Alignment /= 0
                   or else Pitch mod 4 /= 0
                   or else Pitch / 4 /= C.Size_T (Raw.Width)
                 else
                   A.Profile /= C.IR_Tight_U16
                   or else A.Bit_Depth not in 10 | 12 | 14 | 16
                   or else Raw.Bits_Per_Pixel /= 16
                   or else A.Byte_Order not in 1 .. 2
                   or else (if A.Bit_Depth = 16
                            then A.Alignment /= 0
                            else A.Alignment not in 1 .. 2)
                   or else Pitch mod 2 /= 0
                   or else Pitch / 2 /= C.Size_T (Raw.Width))
        or else ((Raw.Pixels.Size /= 0 or else A.Profile /= C.IR_Tight_U8)
                 and then (Raw.Pixels.Size mod Pitch /= 0
                           or else Raw.Pixels.Size / Pitch /= C.Size_T (Raw.Height)))
      then
         raise Provider_Error with "invalid native image representation";
      end if;
      if A.Profile = C.IR_Tight_U8 and then Result.Payload_Size /= 0 then
         Result.Layout :=
           Mono8_Representation
             (Result.Format,
              Result.BPP,
              Result.W,
              Result.H,
              Result.Bands,
              Result.Band,
              Result.Payload_Size);
      else
         Result.Layout :=
           (Format             => Result.Format,
            Reported_Bit_Depth => A.Bit_Depth,
            Bits_Per_Pixel     => Result.BPP,
            Width              => Result.W,
            Height             => Result.H,
            Number_Of_Bands    => Result.Bands,
            Band_Index         => Result.Band,
            Storage            => Byte_Aligned,
            Sample             =>
              (if A.Profile = C.IR_Tight_F32 then IEEE_Float else Unsigned_Integer),
            Order              => Byte_Order'Val (A.Byte_Order),
            Storage_Bits       => Result.BPP,
            Row_Pitch_Bytes    => Natural (Pitch),
            Payload_Bytes      => Result.Payload_Size);
      end if;
      Result.Placement := Bit_Alignment'Val (A.Alignment);
      return Result;
   end To_Lease_Metadata;

   --  Reads the snapshot view and converts the metadata. Never closes the
   --  snapshot; the caller owns that decision.
   function View_Metadata
     (Handle : C.Frame_Snapshot_Handle; Description : C.IR_Representation_V1) return Lease_Metadata
   is
      Address : aliased System.Address := System.Null_Address;
      D       : aliased Diagnostic := [others => Interfaces.C.nul];
      R       : aliased C.Size_T := 0;
   begin
      Check (C.IR_Frame_Snapshot_View (Handle, Address'Access, D'Address, D'Length, R'Access), D);
      if Address = System.Null_Address then
         raise Provider_Error with "native frame snapshot returned a null view";
      end if;
      return To_Lease_Metadata (To_View (Address).all, Description);
   end View_Metadata;

   --  Dequeues one native snapshot. On any failure the output handle stays
   --  null, so no snapshot is leaked.
   procedure Acquire_Snapshot
     (Object               : AMS.MEL.IR.Image_Stream;
      Timeout_Milliseconds : Natural;
      Handle               : aliased in out C.Frame_Snapshot_Handle;
      Description          : aliased out C.IR_Representation_V1)
   is
      D : aliased Diagnostic := [others => Interfaces.C.nul];
      R : aliased C.Size_T := 0;
   begin
      Check
        (C.IR_Stream_Receive_Snapshot_V2
           (Object.Handle,
            Interfaces.Unsigned_32 (Timeout_Milliseconds),
            Handle'Access,
            Description'Access,
            D'Address,
            D'Length,
            R'Access),
         D);
   end Acquire_Snapshot;

   --  A constrained borrowed view over native pixel storage. Only the address
   --  is bound; no element is read or written to build it, so construction is
   --  O(1) in the pixel count.
   procedure Borrow_Pixels
     (Payload : System.Address;
      Size    : Natural;
      Process : not null access procedure (Pixels : AMS.MEL.IR.Pixel_Array))
   is
      Empty : constant AMS.MEL.IR.Pixel_Array (1 .. 0) := [others => 0];
   begin
      if Size = 0 then
         Process (Empty);
         return;
      end if;
      declare
         View : constant AMS.MEL.IR.Pixel_Array (1 .. Size)
         with Import, Convention => C, Address => Payload;
      begin
         Process (View);
      end;
   end Borrow_Pixels;

   function Receive
     (Object : AMS.MEL.IR.Image_Stream; Timeout_Milliseconds : Natural := 0) return Full_Frame
   is
      Description : aliased C.IR_Representation_V1;
      Handle      : aliased C.Frame_Snapshot_Handle := C.Null_Frame_Snapshot;
   begin
      Acquire_Snapshot (Object, Timeout_Milliseconds, Handle, Description);
      begin
         declare
            Meta   : constant Lease_Metadata := View_Metadata (Handle, Description);
            Result : Full_Frame;
            --  Compatibility path: this API is documented as owned/copying, so
            --  the payload is explicitly copied into Ada storage here and the
            --  native snapshot is released before returning.
            procedure Copy_Into (Pixels : AMS.MEL.IR.Pixel_Array) is
            begin
               Result.Data.Reserve_Capacity (Ada.Containers.Count_Type (Pixels'Length));
               for Value of Pixels loop
                  Result.Data.Append (Value);
               end loop;
            end Copy_Into;
         begin
            Result.Layout := Meta.Layout;
            Result.Placement := Meta.Placement;
            Result.Time := Meta.Time;
            Result.Integration := Meta.Integration;
            Result.W := Meta.W;
            Result.H := Meta.H;
            Result.BPP := Meta.BPP;
            Result.Bands := Meta.Bands;
            Result.HFOV := Meta.HFOV;
            Result.VFOV := Meta.VFOV;
            Result.Sensor := Meta.Sensor;
            Result.Format := Meta.Format;
            Result.ID := Meta.ID;
            Result.Sub_ID := Meta.Sub_ID;
            Result.Sub_Total := Meta.Sub_Total;
            Result.Kind := Meta.Kind;
            Result.Flip := Meta.Flip;
            Result.Flags := Meta.Flags;
            Result.D_Row := Meta.D_Row;
            Result.D_Column := Meta.D_Column;
            Result.Row := Meta.Row;
            Result.Column := Meta.Column;
            Result.Inertial := Meta.Inertial;
            Result.Nav := Meta.Nav;
            Result.Band := Meta.Band;
            Borrow_Pixels (Meta.Payload, Meta.Payload_Size, Copy_Into'Access);
            Return_Snapshot (Handle, C.IR_Image_Release_Owned_Copy);
            return Result;
         end;
      exception
         when others =>
            Return_Snapshot (Handle, C.IR_Image_Release_Snapshot_Cleanup);
            raise;
      end;
   end Receive;
   function System_Time_NS (Value : Full_Frame) return Long_Long_Integer
   is (Value.Time);
   function Integration_Time_NS (Value : Full_Frame) return Long_Long_Integer
   is (Value.Integration);
   function Width (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.W);
   function Height (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.H);
   function Bits_Per_Pixel (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.BPP);
   function Number_Of_Bands (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.Bands);
   function Horizontal_FOV_Rad (Value : Full_Frame) return Long_Float
   is (Value.HFOV);
   function Vertical_FOV_Rad (Value : Full_Frame) return Long_Float
   is (Value.VFOV);
   function Contributing_Sensor_Value (Value : Full_Frame) return Contributing_Sensor
   is (Value.Sensor);
   function Pixel_Format (Value : Full_Frame) return AMS.MEL.IR.Channel.Pixel_Format
   is (Value.Format);
   function Frame_ID (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.ID);
   function Subframe_ID (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.Sub_ID);
   function Subframe_Total (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.Sub_Total);
   function Image_Type (Value : Full_Frame) return Full_Image_Type
   is (Value.Kind);
   function Image_Flip (Value : Full_Frame) return AMS.MEL.IR.Image_Flip
   is (Value.Flip);
   function Image_Flag_Count (Value : Full_Frame) return Natural
   is (Natural (Value.Flags.Length));
   function Image_Flag_At (Value : Full_Frame; Index : Positive) return Image_Flag
   is (Value.Flags.Element (Index));
   function Dither_Row (Value : Full_Frame) return Long_Float
   is (Value.D_Row);
   function Dither_Column (Value : Full_Frame) return Long_Float
   is (Value.D_Column);
   function Row_Offset (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.Row);
   function Column_Offset (Value : Full_Frame) return Interfaces.Unsigned_32
   is (Value.Column);
   function Sensor_Inertial_State_Count (Value : Full_Frame) return Natural
   is (Natural (Value.Inertial.Length));
   function Sensor_Inertial_State_At
     (Value : Full_Frame; Index : Positive) return Sensor_Inertial_State
   is (Value.Inertial.Element (Index));
   function Sensor_Nav_State_Count (Value : Full_Frame) return Natural
   is (Natural (Value.Nav.Length));
   function Sensor_Nav_State_At (Value : Full_Frame; Index : Positive) return Sensor_Nav_State
   is (Value.Nav.Element (Index));
   function Band_Index (Value : Full_Frame) return AMS.MEL.IR.Byte
   is (Value.Band);
   function Pixel_Count (Value : Full_Frame) return Natural
   is (Natural (Value.Data.Length));
   function Payload_Byte_Count (Value : Full_Frame) return Natural
   is (Pixel_Count (Value));

   --  All acquisition contracts fix capability depth at Open. Do not
   --  infer it from frame bpp or query a possibly closed or changed channel.
   function Representation (Value : Full_Frame) return Image_Representation is
   begin
      if Payload_Byte_Count (Value) = 0 then
         raise Provider_Error with "empty or closed image frame";
      end if;
      return Value.Layout;
   end Representation;

   function Alignment (Value : Full_Frame) return Bit_Alignment is
   begin
      if Payload_Byte_Count (Value) = 0 then
         raise Provider_Error with "empty or closed image frame";
      end if;
      return Value.Placement;
   end Alignment;

   function Pixels (Value : Full_Frame) return AMS.MEL.IR.Pixel_Array is
      Result : AMS.MEL.IR.Pixel_Array (1 .. Natural (Value.Data.Length));
   begin
      for I in Result'Range loop
         Result (I) := Value.Data.Element (I);
      end loop;
      return Result;
   end Pixels;

   type Diagnostic_Array is array (C.Size_T range <>) of aliased Interfaces.C.char
   with Convention => C;
   function Message (Value : Diagnostic_Array) return String is
      Last : Natural := 0;
   begin
      while Last < Value'Length and then Value (C.Size_T (Last)) /= Interfaces.C.nul loop
         Last := Last + 1;
      end loop;
      declare
         Result : String (1 .. Last);
      begin
         for I in Result'Range loop
            Result (I) := Character'Val (Interfaces.C.char'Pos (Value (C.Size_T (I - 1))));
         end loop;
         return
           (if Result'Length = 0 then "native IR Image navigation operation failed" else Result);
      end;
   end Message;

   function Raw_Euler (Value : AMS.MEL.Status.Euler) return C.Euler_V1
   is ((Roll  => Interfaces.C.double (Value.Roll),
        Pitch => Interfaces.C.double (Value.Pitch),
        Yaw   => Interfaces.C.double (Value.Yaw)));
   function Raw_NED (Value : North_East_Down) return C.North_East_Down_V1
   is ((North => Interfaces.C.double (Value.North),
        East  => Interfaces.C.double (Value.East),
        Down  => Interfaces.C.double (Value.Down)));
   function Raw_Attitude_Rate (Value : Attitude_Rate) return C.Attitude_Rate_V1
   is ((Attitude_Rate         => Raw_Euler (Value.Value),
        Attitude_Rate_Time_NS => Interfaces.Integer_64 (Value.System_Time_NS)));
   function Raw_Covariance
     (Value : Position_Velocity_Covariance) return C.Position_Velocity_Covariance_V1
   is ((Position_Position_Pn_Pn => Interfaces.C.double (Value.Position_Position_Pn_Pn),
        Position_Position_Pn_Pe => Interfaces.C.double (Value.Position_Position_Pn_Pe),
        Position_Position_Pn_Pd => Interfaces.C.double (Value.Position_Position_Pn_Pd),
        Position_Position_Pe_Pe => Interfaces.C.double (Value.Position_Position_Pe_Pe),
        Position_Position_Pe_Pd => Interfaces.C.double (Value.Position_Position_Pe_Pd),
        Position_Position_Pd_Pd => Interfaces.C.double (Value.Position_Position_Pd_Pd),
        Position_Velocity_Pn_Vn => Interfaces.C.double (Value.Position_Velocity_Pn_Vn),
        Position_Velocity_Pn_Ve => Interfaces.C.double (Value.Position_Velocity_Pn_Ve),
        Position_Velocity_Pn_Vd => Interfaces.C.double (Value.Position_Velocity_Pn_Vd),
        Position_Velocity_Pe_Ve => Interfaces.C.double (Value.Position_Velocity_Pe_Ve),
        Position_Velocity_Pe_Vd => Interfaces.C.double (Value.Position_Velocity_Pe_Vd),
        Position_Velocity_Pd_Vd => Interfaces.C.double (Value.Position_Velocity_Pd_Vd),
        Velocity_Velocity_Vn_Vn => Interfaces.C.double (Value.Velocity_Velocity_Vn_Vn),
        Velocity_Velocity_Vn_Ve => Interfaces.C.double (Value.Velocity_Velocity_Vn_Ve),
        Velocity_Velocity_Vn_Vd => Interfaces.C.double (Value.Velocity_Velocity_Vn_Vd),
        Velocity_Velocity_Ve_Ve => Interfaces.C.double (Value.Velocity_Velocity_Ve_Ve),
        Velocity_Velocity_Ve_Vd => Interfaces.C.double (Value.Velocity_Velocity_Ve_Vd),
        Velocity_Velocity_Vd_Vd => Interfaces.C.double (Value.Velocity_Velocity_Vd_Vd)));
   function Raw_Report (Value : Navigation_Report) return C.Navigation_Report_V1
   is ((System_Time_NS                           => Interfaces.Integer_64 (Value.System_Time_NS),
        State                                    => Position_Solution_State'Enum_Rep (Value.State),
        Latitude_Rad                             => Interfaces.C.double (Value.Latitude_Rad),
        Longitude_Rad                            => Interfaces.C.double (Value.Longitude_Rad),
        Altitude_M                               => Interfaces.C.double (Value.Altitude_M),
        Attitude                                 => Raw_Euler (Value.Attitude),
        Attitude_Rate                            => Raw_Attitude_Rate (Value.Attitude_Rate),
        Speed                                    => Raw_NED (Value.Speed),
        Acceleration                             => Raw_NED (Value.Acceleration),
        Wander_Angle_Rad                         => Interfaces.C.double (Value.Wander_Angle_Rad),
        Magnetic_Heading                         => Interfaces.C.double (Value.Magnetic_Heading),
        Altitude_MSL                             => Interfaces.C.double (Value.Altitude_MSL),
        Position_Velocity_Covariance_Uncertainty =>
          Raw_Covariance (Value.Position_Velocity_Covariance)));

   function Submit_Navigation_Report
     (Object : AMS.MEL.IR.Image_Stream; Report : Navigation_Report) return Navigation_Request
   is
      Raw : aliased C.Navigation_Report_V1 := Raw_Report (Report);
      D   : aliased Diagnostic := [others => Interfaces.C.nul];
      R   : aliased C.Size_T := 0;
   begin
      return Result : Navigation_Request do
         declare
            Code : constant Interfaces.Integer_32 :=
              C.IR_Stream_Submit_Navigation_Report
                (Object.Handle,
                 Raw'Access,
                 Result.Owner.Handle'Access,
                 D'Address,
                 D'Length,
                 R'Access);
         begin
            Check (Code, D);
         end;
      end return;
   end Submit_Navigation_Report;

   function Is_Open (Request : Navigation_Request) return Boolean
   is (Request.Owner.Handle /= C.Null_Navigation_Request);

   function Status (Result : Navigation_Result) return Navigation_Outcome
   is (Result.Result_Status);
   function Response (Result : Navigation_Result) return Navigation_Response
   is (Result.Result_Response);
   function Rejection_Code (Result : Navigation_Result) return Navigation_Error_Code
   is (Result.Result_Code);
   function Description (Result : Navigation_Result) return String
   is (US.To_String (Result.Result_Text));

   function Wait
     (Request : Navigation_Request; Timeout_Milliseconds : Natural) return Navigation_Result
   is
      Raw  : aliased C.Navigation_Result_V1 := ((0, 0, 0), 0);
      D    : aliased Diagnostic_Array (0 .. 511) := [others => Interfaces.C.nul];
      R    : aliased C.Size_T := 0;
      Code : constant Interfaces.Integer_32 :=
        C.IR_Navigation_Request_Wait
          (Request.Owner.Handle,
           Interfaces.Unsigned_32 (Timeout_Milliseconds),
           Raw'Access,
           D'Address,
           D'Length,
           R'Access);
   begin
      if Code = C.Timeout then
         raise Timeout_Error with "IR Image navigation request timed out";
      elsif Code = C.Success then
         return
           (Result_Status   => Success,
            Result_Response =>
              (System_Time_NS => Long_Long_Integer (Raw.Response.System_Time_NS),
               Command_ID     => Raw.Response.Command_ID,
               Request_ID     => Raw.Response.Request_ID),
            Result_Code     => None,
            Result_Text     => US.Null_Unbounded_String);
      elsif Code = C.Command_Rejected then
         if Raw.Error_Code > 8 then
            raise Provider_Error with "native IR Image returned unknown MEL error code";
         end if;
         declare
            Text : US.Unbounded_String := US.To_Unbounded_String (Message (D));
         begin
            if R > D'Length then
               declare
                  Complete       : aliased Diagnostic_Array (0 .. R - 1) :=
                    [others => Interfaces.C.nul];
                  Retry_Raw      : aliased C.Navigation_Result_V1 := ((0, 0, 0), 0);
                  Retry_Required : aliased C.Size_T := 0;
                  Retry_Code     : constant Interfaces.Integer_32 :=
                    C.IR_Navigation_Request_Wait
                      (Request.Owner.Handle,
                       0,
                       Retry_Raw'Access,
                       Complete'Address,
                       Complete'Length,
                       Retry_Required'Access);
               begin
                  if Retry_Code /= C.Command_Rejected
                    or else Retry_Raw.Error_Code /= Raw.Error_Code
                    or else Retry_Required /= R
                  then
                     raise Provider_Error
                       with "native IR Image rejection changed during diagnostic retry";
                  end if;
                  Text := US.To_Unbounded_String (Message (Complete));
               end;
            end if;
            return
              (Result_Status   => Rejected,
               Result_Response => (0, 0, 0),
               Result_Code     => Navigation_Error_Code'Val (Raw.Error_Code),
               Result_Text     => Text);
         end;
      else
         raise Provider_Error with Message (D);
      end if;
   end Wait;

   function Submit_Camera_Command
     (Object : AMS.MEL.IR.Image_Stream; Command : AMS.MEL.IR.Camera.Camera_Command)
      return AMS.MEL.IR.Camera.Camera_Request
   is
      Raw : aliased C.IR_Camera_Command_V1 := Camera_Conversion.To_Raw (Command);
      D   : aliased Diagnostic := [others => Interfaces.C.nul];
      R   : aliased C.Size_T := 0;
   begin
      return Result : AMS.MEL.IR.Camera.Camera_Request do
         declare
            Code : constant Interfaces.Integer_32 :=
              C.IR_Stream_Submit_Camera_Command
                (Object.Handle,
                 Raw'Access,
                 Camera_Request_Owner (Result).Handle'Access,
                 D'Address,
                 D'Length,
                 R'Access);
         begin
            Check (Code, D);
         end;
      end return;
   end Submit_Camera_Command;

   procedure Close (Request : in out Navigation_Request) is
      Ignored : Interfaces.Integer_32;
   begin
      Ignored :=
        C.IR_Navigation_Request_Close (Request.Owner.Handle'Access, System.Null_Address, 0, null);
   end Close;

   overriding
   procedure Finalize (Request : in out Navigation_Request_Owner) is
      Ignored : Interfaces.Integer_32;
   begin
      Ignored :=
        C.IR_Navigation_Request_Close (Request.Handle'Access, System.Null_Address, 0, null);
   exception
      when others =>
         Request.Handle := C.Null_Navigation_Request;
   end Finalize;

   ---------------------------------------------------------------------------
   --  High-rate borrowed data plane (Tasks 030A and 030B)
   --
   --  Ownership chain:
   --
   --      irmel::Buffer checked out of the provider pool            (provider)
   --          -> ams_mel_ir_frame_snapshot retains Buffer + graph   (native)
   --              -> ams_mel_ir_frame_snapshot *                    (opaque C)
   --                  -> Frame_Lease_Owner.Handle                   (limited Ada)
   --                      -> Pixel_Array bound to the provider image (borrowed)
   --
   --  Task 030B replaced the copied snapshot payload with the retained
   --  provider buffer itself, so the Ada view aliases
   --  Buffer.getImageAddress directly and the bridge copies no bulk payload.
   --
   --  Because the payload is provider memory, a live lease can no longer be
   --  independent of the provider graph. Instead the native snapshot retains
   --  the graph and defers physical provider teardown: a lease stays valid
   --  through Stop, Close and Session close, and the provider channel and
   --  library are unloaded only after the last lease releases its buffer.

   function Acquire_Frame
     (Object : AMS.MEL.IR.Image_Stream; Timeout_Milliseconds : Natural := 0) return Frame_Lease
   is
      Description : aliased C.IR_Representation_V1;
   begin
      return Result : Frame_Lease do
         Acquire_Snapshot (Object, Timeout_Milliseconds, Result.Owner.Handle, Description);
         begin
            --  Only small metadata is converted here. The payload is retained
            --  as the snapshot's own address and length; nothing payload-sized
            --  is allocated or copied.
            Result.Owner.Data := View_Metadata (Result.Owner.Handle, Description);
         exception
            when others =>
               --  A metadata conversion failure must not leak the snapshot.
               Return_Snapshot (Result.Owner.Handle, C.IR_Image_Release_Snapshot_Cleanup);
               raise;
         end;
      end return;
   end Acquire_Frame;

   function Is_Open (Frame : Frame_Lease) return Boolean
   is (Frame.Owner.Handle /= C.Null_Frame_Snapshot);

   procedure Close (Frame : in out Frame_Lease) is
      D    : aliased Diagnostic := [others => Interfaces.C.nul];
      R    : aliased C.Size_T := 0;
      Code : Interfaces.Integer_32;
   begin
      --  Idempotent: the native close clears the handle, and a null handle is
      --  simply closed again with no effect.
      --
      --  Task 030B: this native close calls the provider's Buffer.release,
      --  so unlike Task 030A it is not effectively infallible. The borrowed
      --  view is invalidated either way, because the payload must not be read
      --  after the buffer has been handed back or after its ownership became
      --  uncertain.
      Code := C.IR_Frame_Snapshot_Close (Frame.Owner.Handle'Access, D'Address, D'Length, R'Access);
      Frame.Owner.Data.Payload := System.Null_Address;
      Frame.Owner.Data.Payload_Size := 0;
      if Code /= C.Success then
         --  Do not claim the provider buffer was safely returned. The native
         --  side has already retained the provider graph, the Buffer object,
         --  and its host storage, so this is a truthful report, not a leak of
         --  safety.
         raise Provider_Error with Message (D);
      end if;
   end Close;

   function Outcome (Result : Release_Result) return Release_Kind
   is (Result.Kind);

   function Reason (Event : Automatic_Release_Event) return Automatic_Release_Reason
   is (Event.Origin);

   function Release_Attempted (Event : Automatic_Release_Event) return Boolean
   is (Event.Tried);

   function Result (Event : Automatic_Release_Event) return Release_Result
   is (Event.Release);

   function Observe_Automatic_Releases
     (Object : Image_Stream; Queue_Capacity : Positive) return Release_Observer is
   begin
      return Observer : Release_Observer do
         if C.IR_Image_Release_Observer_Open_V1
              (Object.Handle, C.Size_T (Queue_Capacity), Observer.Owner.Handle'Access)
           /= C.Success
         then
            raise Provider_Error with "Cannot open Image release observer";
         end if;
      end return;
   end Observe_Automatic_Releases;

   procedure Poll
     (Observer : Release_Observer;
      Event    : out Automatic_Release_Event;
      Found    : out Boolean;
      Lost     : out Interfaces.Unsigned_64)
   is
      Raw    : aliased C.IR_Image_Release_Event_V1;
      Count  : aliased Interfaces.Unsigned_64;
      Status : constant Interfaces.Integer_32 :=
        C.IR_Image_Release_Observer_Poll_V1 (Observer.Owner.Handle, Raw'Access, Count'Access);
   begin
      Found := Status = C.Success;
      case Status is
         when C.Success =>
            Event :=
              (Origin  =>
                 (case Raw.Reason is
                    when C.IR_Image_Release_Owned_Copy        => Owned_Copy,
                    when C.IR_Image_Release_Snapshot_Cleanup  => Snapshot_Cleanup,
                    when C.IR_Image_Release_Callback_Rejected => Callback_Rejected,
                    when C.IR_Image_Release_Malformed         => Malformed_Frame,
                    when C.IR_Image_Release_Queue_Overflow    => Queue_Overflow,
                    when C.IR_Image_Release_Admission_Stopped => Admission_Stopped,
                    when C.IR_Image_Release_Queue_Drain       => Queue_Drain,
                    when C.IR_Image_Release_Lease_Finalized   => Lease_Finalized,
                    when others                               =>
                      raise Provider_Error with "Unknown Image release reason"),
               Tried   => Raw.Attempted = 1,
               Release => Decode_Release (Status, Raw.Result));

         when C.Timeout =>
            Event := (others => <>);

         when others    =>
            raise Provider_Error with "Cannot poll Image release observer";
      end case;
      Lost := Count;
   end Poll;

   procedure Close (Observer : in out Release_Observer) is
      Ignored : constant Interfaces.Integer_32 :=
        C.IR_Image_Release_Observer_Close_V1 (Observer.Owner.Handle'Access);
   begin
      null;
   end Close;

   overriding
   procedure Finalize (Observer : in out Release_Observer_Owner) is
      Ignored : constant Interfaces.Integer_32 :=
        C.IR_Image_Release_Observer_Close_V1 (Observer.Handle'Access);
   begin
      null;
   exception
      when others =>
         null;
   end Finalize;

   function Has_Provider_Return (Result : Release_Result) return Boolean
   is (Result.Present);

   function Provider_Return (Result : Release_Result) return Release_Return_Code is
   begin
      if not Result.Present then
         raise Constraint_Error with "No provider Return for this release";
      end if;
      return Result.Code;
   end Provider_Return;

   function Image_Cleanup (Result : Release_Result) return Image_Cleanup_Kind
   is (Result.Cleanup);

   function Decode_Release
     (Status : Interfaces.Integer_32; Raw : C.IR_Release_Result_V1) return Release_Result is
   begin
      if Status /= C.Success then
         return (Kind => Local_Rejection, others => <>);
      end if;
      return
        (Kind    =>
           (case Raw.Release_Kind is
              when C.IR_Release_No_Operation => No_Operation,
              when C.IR_Release_Succeeded    => Released,
              when C.IR_Release_Refused      => Provider_Refused,
              when C.IR_Release_Exception    => Provider_Exception,
              when others                    => Uncertain),
         Present => Raw.Has_Provider_Return = 1,
         Code    => Release_Return_Code (Raw.Provider_Return),
         Cleanup =>
           (case Raw.Image_Cleanup is
              when C.IR_Release_Cleanup_Not_Observed => Not_Observed,
              when C.IR_Release_Cleanup_Deferred     => Deferred,
              when C.IR_Release_Cleanup_Succeeded    => Succeeded,
              when others                            => Failed));
   end Decode_Release;

   procedure Close_With_Result (Frame : in out Frame_Lease; Result : out Release_Result) is
      Raw  : aliased C.IR_Release_Result_V1 := (others => 0);
      Code : Interfaces.Integer_32;
   begin
      Code :=
        C.IR_Frame_Snapshot_Close_V1
          (Frame.Owner.Handle'Access, Raw'Access, System.Null_Address, 0, null);
      if Code = C.Success then
         Frame.Owner.Data.Payload := System.Null_Address;
         Frame.Owner.Data.Payload_Size := 0;
      end if;
      Result := Decode_Release (Code, Raw);
   end Close_With_Result;

   overriding
   procedure Finalize (Frame : in out Frame_Lease_Owner) is
   begin
      --  Finalization must not propagate an exception, so a provider release
      --  failure is deliberately not reported here. Memory safety is still
      --  preserved: on failure the native side retains the provider graph,
      --  the Buffer object and its host storage rather than freeing storage
      --  whose ownership is uncertain. Use the explicit Close when the
      --  release outcome matters.
      Return_Snapshot (Frame.Handle, C.IR_Image_Release_Lease_Finalized);
      Frame.Data.Payload := System.Null_Address;
      Frame.Data.Payload_Size := 0;
   exception
      when others =>
         Frame.Handle := C.Null_Frame_Snapshot;
   end Finalize;

   function Pixel_Count (Frame : Frame_Lease) return Natural
   is (Frame.Owner.Data.Payload_Size);

   function Payload_Byte_Count (Frame : Frame_Lease) return Natural
   is (Pixel_Count (Frame));

   function Representation (Frame : Frame_Lease) return Image_Representation is
   begin
      if Payload_Byte_Count (Frame) = 0 then
         raise Provider_Error with "empty or closed image frame";
      end if;
      return Frame.Owner.Data.Layout;
   end Representation;

   function Storage_Bounds (Lease : Frame_Lease) return Frame_Storage_Bounds is
      Bounds : aliased C.IR_Frame_Storage_Bounds_V1;
   begin
      if Payload_Byte_Count (Lease) = 0 then
         raise Provider_Error with "empty or closed image frame";
      end if;
      if C.IR_Frame_Snapshot_Storage_Bounds_V1 (Lease.Owner.Handle, Bounds'Access) /= C.Success then
         raise Provider_Error with "could not query image frame storage bounds";
      end if;
      return
        (Bounds.Allocation_Bytes,
         Bounds.Buffer_Capacity_Bytes,
         Bounds.Buffer_Offset_Bytes,
         Bounds.Image_Offset_Bytes,
         Bounds.Image_Bytes);
   end Storage_Bounds;

   function Alignment (Frame : Frame_Lease) return Bit_Alignment is
   begin
      if Payload_Byte_Count (Frame) = 0 then
         raise Provider_Error with "empty or closed image frame";
      end if;
      return Frame.Owner.Data.Placement;
   end Alignment;

   procedure With_Pixels
     (Frame : Frame_Lease; Process : not null access procedure (Pixels : AMS.MEL.IR.Pixel_Array)) is
   begin
      if Frame.Owner.Handle = C.Null_Frame_Snapshot then
         raise Provider_Error with "IR frame lease is closed";
      end if;
      if Frame.Owner.Data.Payload_Size > 0 and then Frame.Owner.Data.Payload = System.Null_Address
      then
         raise Provider_Error with "IR frame lease has an invalid native pixel view";
      end if;
      Borrow_Pixels (Frame.Owner.Data.Payload, Frame.Owner.Data.Payload_Size, Process);
   end With_Pixels;

   function First_Byte (Layout : Image_Representation; Row, Column : Positive) return Positive is
   begin
      if Layout.Sample /= IEEE_Float
        or else Layout.Storage_Bits /= 32
        or else Row > Natural (Layout.Height)
        or else Column > Natural (Layout.Width)
      then
         raise Constraint_Error with "not a Float32 pixel";
      end if;
      --  The complete span already fits Natural; both indices are in that span.
      return (Row - 1) * Layout.Row_Pitch_Bytes + (Column - 1) * 4 + 1;
   end First_Byte;

   function Assemble (Bytes : Pixel_Array; Order : Explicit_Order) return Interfaces.Unsigned_32 is
      Word : Interfaces.Unsigned_32 := 0;
   begin
      for I in 0 .. 3 loop
         Word :=
           Interfaces.Shift_Left (Word, 8)
           or Interfaces.Unsigned_32
                (Bytes (if Order = Big_Endian then Bytes'First + I else Bytes'Last - I));
      end loop;
      return Word;
   end Assemble;

   function Float32_Bits (Frame : Full_Frame; Row, Column : Positive) return Interfaces.Unsigned_32
   is
      Layout : constant Image_Representation := Representation (Frame);
      First  : constant Positive := First_Byte (Layout, Row, Column);
      Bytes  : Pixel_Array (0 .. 3);
   begin
      for I in Bytes'Range loop
         Bytes (I) := Frame.Data.Element (First + I);
      end loop;
      return Assemble (Bytes, Layout.Order);
   end Float32_Bits;

   function Float32_Bits (Frame : Frame_Lease; Row, Column : Positive) return Interfaces.Unsigned_32
   is
      Layout : constant Image_Representation := Representation (Frame);
      First  : constant Positive := First_Byte (Layout, Row, Column);
      Result : Interfaces.Unsigned_32;
      procedure Read (Pixels : Pixel_Array) is
      begin
         Result := Assemble (Pixels (First .. First + 3), Layout.Order);
      end Read;
   begin
      With_Pixels (Frame, Read'Access);
      return Result;
   end Float32_Bits;

   function Finite_Value (Bits : Interfaces.Unsigned_32) return Interfaces.IEEE_Float_32 is
      function To_Float is new
        Ada.Unchecked_Conversion (Interfaces.Unsigned_32, Interfaces.IEEE_Float_32);
   begin
      if (Bits and 16#7F80_0000#) = 16#7F80_0000# then
         raise Constraint_Error with "nonfinite Float32 sample; use Float32_Bits";
      end if;
      return To_Float (Bits);
   end Finite_Value;

   function Float32_Value
     (Frame : Full_Frame; Row, Column : Positive) return Interfaces.IEEE_Float_32 is
   begin
      return Finite_Value (Float32_Bits (Frame, Row, Column));
   end Float32_Value;

   function Float32_Value
     (Frame : Frame_Lease; Row, Column : Positive) return Interfaces.IEEE_Float_32 is
   begin
      return Finite_Value (Float32_Bits (Frame, Row, Column));
   end Float32_Value;

   function Copy_Pixels (Frame : Frame_Lease) return AMS.MEL.IR.Pixel_Array is
      Result : AMS.MEL.IR.Pixel_Array (1 .. Pixel_Count (Frame)) := [others => 0];
      procedure Copy_Into (Pixels : AMS.MEL.IR.Pixel_Array) is
      begin
         Result := Pixels;
      end Copy_Into;
   begin
      With_Pixels (Frame, Copy_Into'Access);
      return Result;
   end Copy_Pixels;

   function System_Time_NS (Frame : Frame_Lease) return Long_Long_Integer
   is (Frame.Owner.Data.Time);
   function Integration_Time_NS (Frame : Frame_Lease) return Long_Long_Integer
   is (Frame.Owner.Data.Integration);
   function Width (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.W);
   function Height (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.H);
   function Bits_Per_Pixel (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.BPP);
   function Number_Of_Bands (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.Bands);
   function Horizontal_FOV_Rad (Frame : Frame_Lease) return Long_Float
   is (Frame.Owner.Data.HFOV);
   function Vertical_FOV_Rad (Frame : Frame_Lease) return Long_Float
   is (Frame.Owner.Data.VFOV);
   function Contributing_Sensor_Value (Frame : Frame_Lease) return Contributing_Sensor
   is (Frame.Owner.Data.Sensor);
   function Pixel_Format (Frame : Frame_Lease) return AMS.MEL.IR.Channel.Pixel_Format
   is (Frame.Owner.Data.Format);
   function Frame_ID (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.ID);
   function Subframe_ID (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.Sub_ID);
   function Subframe_Total (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.Sub_Total);
   function Image_Type (Frame : Frame_Lease) return Full_Image_Type
   is (Frame.Owner.Data.Kind);
   function Image_Flip (Frame : Frame_Lease) return AMS.MEL.IR.Image_Flip
   is (Frame.Owner.Data.Flip);
   function Image_Flag_Count (Frame : Frame_Lease) return Natural
   is (Natural (Frame.Owner.Data.Flags.Length));
   function Image_Flag_At (Frame : Frame_Lease; Index : Positive) return Image_Flag
   is (Frame.Owner.Data.Flags.Element (Index));
   function Dither_Row (Frame : Frame_Lease) return Long_Float
   is (Frame.Owner.Data.D_Row);
   function Dither_Column (Frame : Frame_Lease) return Long_Float
   is (Frame.Owner.Data.D_Column);
   function Row_Offset (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.Row);
   function Column_Offset (Frame : Frame_Lease) return Interfaces.Unsigned_32
   is (Frame.Owner.Data.Column);
   function Sensor_Inertial_State_Count (Frame : Frame_Lease) return Natural
   is (Natural (Frame.Owner.Data.Inertial.Length));
   function Sensor_Inertial_State_At
     (Frame : Frame_Lease; Index : Positive) return Sensor_Inertial_State
   is (Frame.Owner.Data.Inertial.Element (Index));
   function Sensor_Nav_State_Count (Frame : Frame_Lease) return Natural
   is (Natural (Frame.Owner.Data.Nav.Length));
   function Sensor_Nav_State_At (Frame : Frame_Lease; Index : Positive) return Sensor_Nav_State
   is (Frame.Owner.Data.Nav.Element (Index));
   function Band_Index (Frame : Frame_Lease) return AMS.MEL.IR.Byte
   is (Frame.Owner.Data.Band);
end AMS.MEL.IR.Image;
