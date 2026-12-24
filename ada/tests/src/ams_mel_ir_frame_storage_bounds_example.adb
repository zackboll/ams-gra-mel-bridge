with Ada.Command_Line;
with Interfaces;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;

procedure AMS_MEL_IR_Frame_Storage_Bounds_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   use type Interfaces.Unsigned_32;
   use type Interfaces.Unsigned_64;
   use type IR.Pixel_Array;
   use type Image.Frame_Storage_Bounds;
   use type Image.Release_Kind;

   ID      : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "example");
   Config  : constant IR.Image_Config :=
     IR.Create_Image_Config
       (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""), 1, 32, 2);
   Parent  : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "registration020-acquisition-pixel-bounds-valid");
   Stream  : IR.Image_Stream := IR.Open_Image_Stream (Parent, Config);
   Channel : IR.Channel.View := Image.As_Channel (Stream);
   Buffer  : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 32, -20);
   Saved   : Image.Frame_Storage_Bounds;
   Result  : Image.Release_Result;

   procedure Check_Application_Bounds (Bounds : Image.Frame_Storage_Bounds) is
   begin
      if Bounds.Allocation_Bytes /= 32 then
         raise Program_Error with "registered allocation";
      elsif Bounds.Buffer_Capacity_Bytes /= 17 then
         raise Program_Error with "reported capacity";
      elsif Bounds.Buffer_Offset_Bytes /= 0 then
         raise Program_Error with "Buffer start";
      elsif Bounds.Image_Offset_Bytes /= 5 then
         raise Program_Error with "image start";
      elsif Bounds.Image_Bytes /= 12 then
         raise Program_Error with "validated image extent";
      end if;
   end Check_Application_Bounds;

   procedure Check_Closed (Lease : Image.Frame_Lease) is
   begin
      Check_Application_Bounds (Image.Storage_Bounds (Lease));
      raise Program_Error with "closed lease accepted";
   exception
      when AMS.MEL.Provider_Error =>
         null;
   end Check_Closed;
begin
   IR.Buffer.Set_Flags (Buffer, [IR.Buffer.Host]);
   IR.Channel.Register_Buffer (Channel, Buffer);
   IR.Start (Stream);
   declare
      Lease  : Image.Frame_Lease := Image.Acquire_Frame (Stream);
      Layout : constant Image.Image_Representation := Image.Representation (Lease);
   begin
      Saved := Image.Storage_Bounds (Lease);
      Check_Application_Bounds (Saved);
      if Saved /= Image.Storage_Bounds (Lease)
        or else Layout.Width /= 4
        or else Layout.Height /= 3
        or else Layout.Row_Pitch_Bytes /= 4
        or else Layout.Payload_Bytes /= 12
        or else Image.Row_Offset (Lease) /= 7
        or else Image.Column_Offset (Lease) /= 9
        or else Image.Copy_Pixels (Lease) /= [33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44]
      then
         raise Program_Error with "invalid representation, sensor offsets, or payload";
      end if;
      Image.Close_With_Result (Lease, Result);
      if Image.Outcome (Result) /= Image.Released then
         raise Program_Error with "application Buffer hand-back failed";
      end if;
      Check_Closed (Lease);
   end;
   declare
      Lease : Image.Frame_Lease := Image.Acquire_Frame (Stream);
   begin
      Image.Close (Lease);
   end;
   IR.Channel.Disable (Channel);
   IR.Channel.Unregister_Buffer (Channel, Buffer);
   IR.Buffer.Close (Buffer);
   IR.Channel.Close (Channel);
   IR.Start (Stream);
   declare
      Lease    : Image.Frame_Lease := Image.Acquire_Frame (Stream);
      Expected : constant Image.Frame_Storage_Bounds := (32, 32, 0, 0, 12);
   begin
      AMS.MEL.Close (Parent);
      IR.Close (Stream);
      if Image.Storage_Bounds (Lease) /= Expected
        or else Image.Copy_Pixels (Lease) /= [64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75]
      then
         raise Program_Error with "internal lease lost storage after parent closure";
      end if;
      Image.Close (Lease);
      Check_Closed (Lease);
   end;
   if not AMS.MEL.Shutdown (10_000) then
      raise Program_Error with "copied description prevented shutdown";
   end if;
   Check_Application_Bounds (Saved);
end AMS_MEL_IR_Frame_Storage_Bounds_Example;
