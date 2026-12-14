with Ada.Command_Line;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;

procedure AMS_MEL_IR_Image_Buffer_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   use type IR.Pixel_Array;
   use type Image.Image_Representation;
   Parent      : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "registration020-acquisition-pixel-cycles");
   ID          : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "example");
   Location    : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Stream      : IR.Image_Stream :=
     IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 1, 16, 2));
   View        : IR.Channel.View := Image.As_Channel (Stream);
   Object      : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
   Saved       : IR.Pixel_Array (1 .. 12);
   Description : Image.Image_Representation;
begin
   IR.Buffer.Set_Flags (Object, [IR.Buffer.Host]);
   IR.Channel.Register_Buffer (View, Object);
   AMS.MEL.Close (Parent);
   for Cycle in 1 .. 2 loop
      IR.Start (Stream);
      declare
         Lease    : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
         Internal : constant Image.Full_Frame := Image.Receive (Stream, 1_000);
      begin
         IR.Channel.Disable (View);
         Description := Image.Representation (Lease);
         if Description /= Image.Representation (Internal)
           or else Image.Payload_Byte_Count (Lease) /= Image.Pixel_Count (Lease)
           or else Image.Payload_Byte_Count (Internal) /= Image.Pixels (Internal)'Length
           or else Description.Payload_Bytes /= Saved'Length
         then
            raise Program_Error with "inconsistent owned and borrowed image layouts";
         end if;
         Saved := Image.Copy_Pixels (Lease);
         if Saved = Image.Pixels (Internal) then
            raise Program_Error with "expected distinct mock pool frames";
         end if;
         Image.Close (Lease);
         if Image.Payload_Byte_Count (Lease) /= 0 then
            raise Program_Error with "closed lease still exposes bytes";
         end if;
         begin
            Description := Image.Representation (Lease);
            raise Program_Error with "closed lease still exposes a layout";
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
      end;
   end loop;
   IR.Channel.Unregister_Buffer (View, Object);
   --  This mock writes the Mono8 image at offset four, not at the buffer base.
   if IR.Buffer.Read_Storage (Object, 4, 12) /= Saved then
      raise Program_Error with "acquired pixels did not come from application storage";
   end if;
   IR.Buffer.Close (Object);
   IR.Stop (Stream);
   IR.Close (Stream);
   IR.Channel.Close (View);
   --  The description owns no bytes and needs no live provider.
   if Description
     /= (Format             => IR.Channel.Mono,
         Reported_Bit_Depth => 8,
         Bits_Per_Pixel     => 8,
         Width              => 4,
         Height             => 3,
         Number_Of_Bands    => 1,
         Band_Index         => 3,
         Storage            => Image.Byte_Aligned,
         Sample             => Image.Unsigned_Integer,
         Order              => Image.Unspecified_Order,
         Storage_Bits       => 8,
         Row_Pitch_Bytes    => 4,
         Payload_Bytes      => 12)
   then
      raise Program_Error with "unexpected Mono8 representation";
   end if;
end AMS_MEL_IR_Image_Buffer_Example;
