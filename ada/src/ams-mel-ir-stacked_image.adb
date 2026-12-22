with Ada.Strings.Unbounded;
with Ada.Unchecked_Conversion;
with AMS.MEL.IR.Capability_Conversion;
with Interfaces.C;
with Interfaces.C.Strings;
with System;

package body AMS.MEL.IR.Stacked_Image is
   package C renames AMS.MEL_C_API;
   package V renames IR.Channel;
   package US renames Ada.Strings.Unbounded;
   use type Interfaces.Integer_32;
   use type Interfaces.Unsigned_32;
   use type Interfaces.C.char;
   use type C.Session_Handle;
   use type C.Stacked_Handle;

   --  Upstream ChannelType::Stacked.
   Stacked_Channel_Type : constant Interfaces.Unsigned_32 := 6;

   type Diagnostic is array (C.Size_T range <>) of aliased Interfaces.C.char with Convention => C;
   subtype Fixed_Diagnostic is Diagnostic (0 .. 511);
   type Cap_Access is access all C.IR_Channel_Capability_V1;
   function To_Cap is new Ada.Unchecked_Conversion (System.Address, Cap_Access);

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
         return (if Result'Length = 0 then "native IR Stacked operation failed" else Result);
      end;
   end Message;

   function String_View (Value : String) return C.String_View_V1
   is (Data => (if Value'Length = 0 then System.Null_Address else Value'Address),
       Size => C.Size_T (Value'Length));

   function Reason (Event : Automatic_Release_Event) return Automatic_Release_Reason
   is (Event.Origin);

   function Release_Attempted (Event : Automatic_Release_Event) return Boolean
   is (Event.Tried);

   function Outcome (Result : Release_Result) return Image.Release_Kind
   is (Result.Kind);

   function Has_Provider_Return (Result : Release_Result) return Boolean
   is (Result.Present);

   function Provider_Return (Result : Release_Result) return Image.Release_Return_Code
   is (if Result.Present
       then Result.Code
       else raise Constraint_Error with "No provider Return for this release");

   function Result (Event : Automatic_Release_Event) return Release_Result
   is (Event.Release);

   function Observe_Automatic_Releases
     (Channel : Stacked_Channel; Queue_Capacity : Positive) return Release_Observer
   is
      D : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
   begin
      return Observer : Release_Observer do
         if C.IR_Stacked_Release_Observer_Open_V1
              (Channel.Handle,
               C.Size_T (Queue_Capacity),
               Observer.Owner.Handle'Access,
               D'Address,
               D'Length,
               null)
           /= C.Success
         then
            raise Provider_Error with Message (D);
         end if;
      end return;
   end Observe_Automatic_Releases;

   procedure Poll
     (Observer : Release_Observer;
      Event    : out Automatic_Release_Event;
      Found    : out Boolean;
      Lost     : out Interfaces.Unsigned_64)
   is
      Raw    : aliased C.IR_Stacked_Release_Event_V1;
      Count  : aliased Interfaces.Unsigned_64;
      Status : constant Interfaces.Integer_32 :=
        C.IR_Stacked_Release_Observer_Poll_V1 (Observer.Owner.Handle, Raw'Access, Count'Access);
   begin
      if Status /= C.Success and then Status /= C.Timeout then
         raise Provider_Error with "Cannot poll Stacked release observer";
      end if;
      Lost := Count;
      Found := Status = C.Success;
      Event := (others => <>);
      if Found then
         Event :=
           (Origin  =>
              (case Raw.Reason is
                 when 1      => Header_Accepted,
                 when 2      => Header_Copy_Rejected,
                 when 3      => Header_Queue_Full,
                 when 4      => Inactive_Or_Mismatched,
                 when 5      => Null_Buffer,
                 when 6      => Deferred_Return,
                 when 7      => Unsafe_Admission,
                 when 8      => Header_Not_Published,
                 when others => raise Provider_Error with "Unknown Stacked release reason"),
            Tried   => Raw.Attempted = 1,
            Release =>
              (Kind    =>
                 (case Raw.Result.Release_Kind is
                    when C.IR_Release_No_Operation => Image.No_Operation,
                    when C.IR_Release_Succeeded    => Image.Released,
                    when C.IR_Release_Refused      => Image.Provider_Refused,
                    when C.IR_Release_Exception    => Image.Provider_Exception,
                    when C.IR_Release_Uncertain    => Image.Uncertain,
                    when others                    =>
                      raise Provider_Error with "Unknown Stacked release result"),
               Present => Raw.Result.Has_Provider_Return = 1,
               Code    => Image.Release_Return_Code (Raw.Result.Provider_Return)));
      end if;
   end Poll;

   procedure Close (Observer : in out Release_Observer) is
      Ignored : constant Interfaces.Integer_32 :=
        C.IR_Stacked_Release_Observer_Close_V1 (Observer.Owner.Handle'Access);
   begin
      null;
   end Close;

   overriding
   procedure Finalize (Observer : in out Release_Observer_Owner) is
      Ignored : constant Interfaces.Integer_32 :=
        C.IR_Stacked_Release_Observer_Close_V1 (Observer.Handle'Access);
   begin
      null;
   exception
      when others =>
         null;
   end Finalize;

   function Create_Config
     (Channel_ID : UCI_ID; Platform_ID : UCI_ID; Sensor_Location : Component_Location)
      return Stacked_Config
   is ((Channel_ID, Platform_ID, Sensor_Location));

   function Attach
     (Parent : Session; Config : Stacked_Config; Depth : Natural) return Stacked_Channel
   is
      Channel_Label  : aliased constant String := US.To_String (Config.Channel.Label);
      Platform_Label : aliased constant String := US.To_String (Config.Platform.Label);
      Key            : aliased constant String := US.To_String (Config.Location.Key_Value);
      System_Name    : aliased constant String := US.To_String (Config.Location.System_Value);
      Raw            : aliased C.IR_Stacked_Config_V1 :=
        ((C.Byte_Array_16 (Config.Channel.Value), String_View (Channel_Label)),
         Stacked_Channel_Type,
         (C.Byte_Array_16 (Config.Platform.Value), String_View (Platform_Label)),
         (Interfaces.C.double (Config.Location.X),
          Interfaces.C.double (Config.Location.Y),
          Interfaces.C.double (Config.Location.Z),
          String_View (Key),
          String_View (System_Name)));
      D              : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      Required       : aliased C.Size_T := 0;
      Status         : Interfaces.Integer_32;
   begin
      if Parent.Handle = C.Null_Session then
         raise Provider_Error with "provider session is closed";
      end if;
      return Result : Stacked_Channel do
         if Depth = 0 then
            Status :=
              C.IR_Stacked_Open
                (Parent.Handle,
                 Raw'Access,
                 Result.Handle'Access,
                 D'Address,
                 D'Length,
                 Required'Access);
         else
            Status :=
              C.IR_Stacked_Open_Listener
                (Parent.Handle,
                 Raw'Access,
                 C.Size_T (Depth),
                 Result.Handle'Access,
                 D'Address,
                 D'Length,
                 Required'Access);
         end if;
         if Status /= C.Success then
            raise Provider_Error with Message (D);
         end if;
      end return;
   end Attach;

   function Open (Parent : Session; Config : Stacked_Config) return Stacked_Channel is
   begin
      return Attach (Parent, Config, 0);
   end Open;

   function Open_With_Listener
     (Parent : Session; Config : Stacked_Config; Queue_Capacity : Listener_Capacity := 16)
      return Stacked_Channel is
   begin
      return Attach (Parent, Config, Queue_Capacity);
   end Open_With_Listener;

   function Receive_Header
     (Channel : Stacked_Channel; Timeout_MS : Interfaces.Unsigned_32 := 0) return Stack_Header
   is
      Native : aliased C.Stack_Header_Handle := C.Null_Stack_Header;
      Raw    : aliased C.IR_Stack_Header_V1;
      D      : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      Status : Interfaces.Integer_32;

      function Copy_ID (Value : C.UCI_ID_V1) return UCI_ID is
         function To_Chars is new
           Ada.Unchecked_Conversion (System.Address, Interfaces.C.Strings.chars_ptr);
         use type C.Size_T;
         Label : constant C.String_View_V1 := Value.Descriptive_Label;
      begin
         return
           Create_UCI_ID
             (UUID (Value.UUID),
              (if Label.Size = 0
               then ""
               else Interfaces.C.Strings.Value (To_Chars (Label.Data), Label.Size)));
      end Copy_ID;

      procedure Release is
         Ignored : constant Interfaces.Integer_32 := C.IR_Stack_Header_Close (Native'Access);
      begin
         null;
      end Release;
   begin
      Status :=
        C.IR_Stacked_Receive_Header
          (Channel.Handle, Timeout_MS, Native'Access, D'Address, D'Length, null);
      case Status is
         when C.Success        =>
            null;

         when C.Timeout        =>
            raise Timeout_Error;

         when C.Stream_Stopped =>
            raise Stream_Stopped;

         when others           =>
            raise Provider_Error with Message (D);
      end case;
      if C.IR_Stack_Header_View (Native, Raw'Access) /= C.Success then
         raise Provider_Error with "invalid native stack header";
      end if;
      return
         Result : constant Stack_Header :=
           (Copy_ID (Raw.Capability_ID),
            Copy_ID (Raw.Activity_ID),
            Raw.Stack_ID,
            Raw.Packed_Pixels_Size,
            Raw.Width,
            Raw.Height,
            Raw.Dead_Pixel_Mask,
            Raw.Platform_ID,
            Raw.Stack_Depth,
            Raw.TXA_FOM,
            Raw.Bit_Depth,
            Raw.Pixel_Depth)
      do
         Release;
      end return;
   exception
      when others =>
         Release;
         raise;
   end Receive_Header;

   function Is_Open (Channel : Stacked_Channel) return Boolean
   is (Channel.Handle /= C.Null_Stacked);

   procedure Enable (Channel : in out Stacked_Channel) is
      D        : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      Required : aliased C.Size_T := 0;
   begin
      if Channel.Handle = C.Null_Stacked then
         raise Provider_Error with "IR Stacked channel is closed";
      end if;
      if C.IR_Stacked_Enable (Channel.Handle, D'Address, D'Length, Required'Access) /= C.Success
      then
         raise Provider_Error with Message (D);
      end if;
   end Enable;

   function Capabilities (Channel : Stacked_Channel) return V.Channel_Capability is
      Owner    : aliased C.Capability_Handle := C.Null_Capability;
      Address  : aliased System.Address := System.Null_Address;
      D        : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      Required : aliased C.Size_T := 0;
      procedure Release is
         Ignored : Interfaces.Integer_32;
      begin
         Ignored := C.IR_Capability_Close (Owner'Access, System.Null_Address, 0, null);
      end Release;
   begin
      if Channel.Handle = C.Null_Stacked then
         raise Provider_Error with "IR Stacked channel is closed";
      end if;
      if C.IR_Stacked_Get_Capabilities
           (Channel.Handle, Owner'Access, D'Address, D'Length, Required'Access)
        /= C.Success
      then
         raise Provider_Error with Message (D);
      end if;
      if C.IR_Capability_View (Owner, Address'Access, D'Address, D'Length, Required'Access)
        /= C.Success
      then
         Release;
         raise Provider_Error with Message (D);
      end if;
      begin
         declare
            --  Reuses the one shared Ada ChannelCapability converter; the
            --  result owns every string and collection.
            Result : constant V.Channel_Capability :=
              Capability_Conversion.To_Channel_Capability (To_Cap (Address).all);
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

   function As_Channel (Channel : Stacked_Channel) return V.View is
      D        : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      Required : aliased C.Size_T := 0;
   begin
      if Channel.Handle = C.Null_Stacked then
         raise Provider_Error with "IR Stacked channel is closed";
      end if;
      return Result : V.View do
         if C.IR_Channel_From_Stacked
              (Channel.Handle, Result.Handle'Access, D'Address, D'Length, Required'Access)
           /= C.Success
         then
            raise Provider_Error with Message (D);
         end if;
      end return;
   end As_Channel;

   function Open_LOS3D
     (Channel : Stacked_Channel; Queue_Capacity : Positive := 16) return LOS3D_Receiver
   is
      D : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      R : aliased C.Size_T := 0;
   begin
      return Result : LOS3D_Receiver do
         if C.IR_Stacked_LOS3D_Open
              (Channel.Handle,
               C.Size_T (Queue_Capacity),
               Result.Handle'Access,
               null,
               D'Address,
               D'Length,
               R'Access)
           /= C.Success
         then
            raise Provider_Error with Message (D);
         end if;
      end return;
   end Open_LOS3D;

   procedure Close (Channel : in out Stacked_Channel) is
      D        : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      Required : aliased C.Size_T := 0;
   begin
      if C.IR_Stacked_Close (Channel.Handle'Access, D'Address, D'Length, Required'Access)
        /= C.Success
      then
         raise Provider_Error with Message (D);
      end if;
   end Close;

   procedure Close_With_Result
     (Channel     : in out Stacked_Channel;
      Result      : out Detach_Result;
      Observation : in out Detach_Observation)
   is
      Raw : aliased C.IR_Detach_Result_V1;
   begin
      if C.IR_Stacked_Close_With_Result
           (Channel.Handle'Access, Raw'Access, Observation.Owner.Handle'Access)
        /= C.Success
      then
         raise Provider_Error with "could not reserve Stacked detach observation";
      end if;
      Result := To_Detach_Result (Raw);
   end Close_With_Result;

   overriding
   procedure Finalize (Channel : in out Stacked_Channel) is
      Ignored : Interfaces.Integer_32;
   begin
      --  Non-raising cleanup fallback. A detach failure deliberately leaves
      --  the native owner non-null so the retained graph is never destroyed.
      Ignored := C.IR_Stacked_Close (Channel.Handle'Access, System.Null_Address, 0, null);
   exception
      when others =>
         Channel.Handle := C.Null_Stacked;
   end Finalize;
end AMS.MEL.IR.Stacked_Image;
