with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR.Buffer;

procedure AMS_MEL_IR_Buffer_Address_Example is
   package Buffer renames AMS.MEL.IR.Buffer;
   use type Buffer.Address_Location;

   Parent : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "foundation-address052-interior", "");
   Object : Buffer.Host_Buffer := Buffer.Open (Parent, Size_Bytes => 32, User_Context => 91);
   Starts : constant Buffer.Buffer_Addresses := Buffer.Observe_Addresses (Object);
begin
   Buffer.Close (Object);
   AMS.MEL.Close (Parent);

   if Starts.Buffer_Start.Location /= Buffer.In_Owned_Storage
     or else Buffer.Byte_Offset (Starts.Buffer_Start) /= 2
     or else Starts.Image_Start.Location /= Buffer.In_Owned_Storage
     or else Buffer.Byte_Offset (Starts.Image_Start) /= 7
   then
      raise Program_Error with "unexpected mock Buffer address observations";
   end if;
   --  The saved image offset is a location, not an image length or a pointer.
   Ada.Text_IO.Put_Line
     ("Image start byte offset:" & Buffer.Byte_Offset (Starts.Image_Start)'Image);
end AMS_MEL_IR_Buffer_Address_Example;
