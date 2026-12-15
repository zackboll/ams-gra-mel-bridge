with Ada.Command_Line;
with Interfaces;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;

procedure AMS_MEL_IR_Unpacked_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   use type IR.Pixel_Array;
   use type Image.Image_Representation;
   use type Image.Bit_Alignment;
   use type Image.Monochrome_Depth;
   ID     : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "example");
   Config : constant IR.Image_Config :=
     IR.Create_Image_Config
       (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""), 1, 16, 2);

   procedure Expect_Refusal (Agreement : Image.Acquisition_Agreement; Invalid : Boolean) is
      Parent : AMS.MEL.Session :=
        AMS.MEL.Open
          (Ada.Command_Line.Argument (1), "registration020-acquisition-u12-pixel-cycles");
   begin
      begin
         declare
            Stream : IR.Image_Stream := Image.Open (Parent, Config, Agreement);
         begin
            IR.Close (Stream);
            raise Program_Error with "incompatible agreement accepted";
         end;
      exception
         when Constraint_Error =>
            if not Invalid then
               raise;
            end if;
         when AMS.MEL.Provider_Error =>
            if Invalid then
               raise;
            end if;
      end;
      AMS.MEL.Close (Parent);
   end Expect_Refusal;

   procedure Check_Profile (Agreement : Image.Acquisition_Agreement; Subframe : Boolean := False) is
      Depth       : constant Positive := 10 + Image.Monochrome_Depth'Pos (Agreement.Depth) * 2;
      Digits_Text : constant String := Depth'Image;
      Parent      : AMS.MEL.Session :=
        AMS.MEL.Open
          (Ada.Command_Line.Argument (1),
           "registration020-acquisition-u"
           & Digits_Text (2 .. 3)
           & (if Subframe then "-pixel-subframe" else "-pixel-cycles"));
      Stream      : IR.Image_Stream := Image.Open (Parent, Config, Agreement);
      View        : IR.Channel.View := Image.As_Channel (Stream);
      Buffer      : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      Columns     : constant Positive := (if Subframe then 2 else 3);
      Count       : constant Positive := 4 * Columns;
      Expected    : constant Image.Image_Representation :=
        (Format             => IR.Channel.Mono,
         Reported_Bit_Depth => Interfaces.Unsigned_32 (Depth),
         Bits_Per_Pixel     => 16,
         Width              => Interfaces.Unsigned_32 (Columns),
         Height             => 2,
         Number_Of_Bands    => 1,
         Band_Index         => 3,
         Storage            => Image.Byte_Aligned,
         Sample             => Image.Unsigned_Integer,
         Order              => Agreement.Order,
         Storage_Bits       => 16,
         Row_Pitch_Bytes    => Columns * 2,
         Payload_Bytes      => Count);
      Owned       : Image.Full_Frame;
      Saved       : Image.Image_Representation;
      Called      : Boolean := False;
      function Pattern (First : Positive) return IR.Pixel_Array is
         Result : IR.Pixel_Array (1 .. Count);
      begin
         for I in Result'Range loop
            Result (I) := IR.Byte (First + I - 1);
         end loop;
         return Result;
      end Pattern;
      procedure Inspect (Pixels : IR.Pixel_Array) is
      begin
         if Pixels /= Pattern (32) then
            raise Program_Error with "wrong borrowed bytes";
         end if;
         Called := True;
      end Inspect;
   begin
      IR.Buffer.Set_Flags (Buffer, [IR.Buffer.Host]);
      IR.Channel.Register_Buffer (View, Buffer);
      IR.Start (Stream);
      begin
         declare
            Legacy : constant IR.Frame := IR.Receive (Stream);
         begin
            raise Program_Error with Legacy.Pixel_Count'Image;
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      Owned := Image.Receive (Stream, 1_000);
      declare
         Lease : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
      begin
         IR.Channel.Disable (View);
         begin
            IR.Close (Stream);
            raise Program_Error with "closed while registered";
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
         Saved := Image.Representation (Lease);
         Image.With_Pixels (Lease, Inspect'Access);
         if not Called
           or else Image.Payload_Byte_Count (Lease) /= Count
           or else Image.Pixel_Count (Lease) /= Count
           or else Image.Copy_Pixels (Lease) /= Pattern (32)
           or else Image.Alignment (Lease) /= Agreement.Alignment
         then
            raise Program_Error with "lease mismatch";
         end if;
         Image.Close (Lease);
      end;
      IR.Channel.Unregister_Buffer (View, Buffer);
      if IR.Buffer.Read_Storage (Buffer, 4, Count) /= Pattern (33) then
         raise Program_Error with "wrong application storage";
      end if;
      IR.Buffer.Close (Buffer);
      IR.Channel.Close (View);
      AMS.MEL.Close (Parent);
      IR.Start (Stream);
      declare
         Last : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
      begin
         IR.Close (Stream);
         if Image.Representation (Last) /= Expected or else Image.Copy_Pixels (Last) /= Pattern (64)
         then
            raise Program_Error with "lost lease on logical Close";
         end if;
         Image.Close (Last);
      end;
      if Saved /= Expected
        or else Image.Representation (Owned) /= Expected
        or else Image.Alignment (Owned) /= Agreement.Alignment
        or else Image.Pixel_Count (Owned) /= Count
        or else Image.Payload_Byte_Count (Owned) /= Count
        or else Image.Pixels (Owned) /= Pattern (33)
      then
         raise Program_Error with "owned frame mismatch";
      end if;
   end Check_Profile;
begin
   Expect_Refusal ((Image.Mono12, Image.Little_Endian, Image.Full_Width), Invalid => True);
   Expect_Refusal ((Image.Mono16, Image.Big_Endian, Image.Most_Significant), Invalid => True);
   Expect_Refusal ((Image.Mono16, Image.Big_Endian, Image.Full_Width), Invalid => False);
   Check_Profile ((Image.Mono12, Image.Little_Endian, Image.Least_Significant), Subframe => True);
   for Depth in Image.Monochrome_Depth loop
      for Order in Image.Explicit_Order loop
         for Position in Image.Bit_Alignment loop
            if (Depth = Image.Mono16) = (Position = Image.Full_Width) then
               Check_Profile ((Depth, Order, Position));
            end if;
         end loop;
      end loop;
   end loop;
end AMS_MEL_IR_Unpacked_Example;
