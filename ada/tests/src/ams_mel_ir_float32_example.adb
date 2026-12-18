with Ada.Command_Line;
with Interfaces;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;

procedure AMS_MEL_IR_Float32_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   use type Interfaces.Unsigned_32;
   use type Interfaces.IEEE_Float_32;
   use type Image.Image_Representation;
   use type IR.Pixel_Array;
   subtype Word is Interfaces.Unsigned_32;
   subtype Scalar is Interfaces.IEEE_Float_32;
   --  Literal oracle in row-major order. No exceptional value is evaluated.
   Expected : constant array (1 .. 3, 1 .. 4) of Word :=
     [[16#3FC0_0000#, 16#C010_0000#, 0, 16#8000_0000#],
      [1, 16#807F_FFFF#, 16#7F7F_FFFF#, 16#FF7F_FFFF#],
      [16#7F80_0000#, 16#FF80_0000#, 16#7FC1_2345#, 16#FFC5_4321#]];
   Finite   : constant array (1 .. 2, 1 .. 4) of Scalar :=
     [[1.5, -2.25, 0.0, -0.0],
      [2.0**(-149), -(2.0**(-126) - 2.0**(-149)), Scalar'Last, Scalar'First]];
   function ID (Key : IR.Byte) return IR.UCI_ID
   is (IR.Create_UCI_ID ([0 => Key, others => 0], "example"));
   function Config (Key : IR.Byte) return IR.Image_Config
   is (IR.Create_Image_Config
         (ID (Key), ID (0), IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""), 1, 49, 2));
   --  Supplied independently of the reported Mono depth by the deployment.
   Little   : constant Image.Float32_Agreement := (ID (1), Image.Little_Endian);
   Big      : constant Image.Float32_Agreement := (ID (2), Image.Big_Endian);
   Parent   : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), "mixed-float32");

   procedure Check (Condition : Boolean; Reason : String) is
   begin
      if not Condition then
         raise Program_Error with Reason;
      end if;
   end Check;

   procedure Reject (Key : IR.Byte; Order : Image.Explicit_Order) is
   begin
      declare
         Stream : IR.Image_Stream := Image.Open (Parent, Config (Key), Little, Order);
      begin
         IR.Close (Stream);
         raise Program_Error with "agreement mismatch accepted";
      end;
   exception
      when Constraint_Error =>
         null;
   end Reject;

   procedure Inspect
     (Stream : in out IR.Image_Stream; Order : Image.Explicit_Order; Owned : out Image.Full_Frame)
   is
      Layout : constant Image.Image_Representation :=
        (IR.Channel.Mono,
         32,
         32,
         4,
         3,
         1,
         3,
         Image.Byte_Aligned,
         Image.IEEE_Float,
         Order,
         32,
         16,
         48);
      View   : IR.Channel.View := Image.As_Channel (Stream);
   begin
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
         Check (Image.Frame_ID (Owned) = 33 and Image.Frame_ID (Lease) = 32, "FIFO");
         Check
           (Image.Representation (Owned) = Layout and Image.Representation (Lease) = Layout,
            "Float32 representation");
         Check (Image.Pixels (Owned) = Image.Copy_Pixels (Lease), "stored bytes");
         IR.Channel.Disable (View);
         for R in 1 .. 3 loop
            for C in 1 .. 4 loop
               Check
                 (Image.Float32_Bits (Owned, R, C) = Expected (R, C)
                  and Image.Float32_Bits (Lease, R, C) = Expected (R, C),
                  "word" & R'Image & C'Image);
               if R < 3 then
                  Check
                    (Image.Float32_Value (Owned, R, C) = Finite (R, C)
                     and Image.Float32_Value (Lease, R, C) = Finite (R, C),
                     "finite value");
               else
                  begin
                     raise Program_Error with Image.Float32_Value (Lease, R, C)'Image;
                  exception
                     when Constraint_Error =>
                        null;
                  end;
               end if;
            end loop;
         end loop;
         begin
            raise Program_Error with Image.Float32_Bits (Lease, 1, 5)'Image;
         exception
            when Constraint_Error =>
               null;
         end;
         begin
            raise Program_Error with Image.Float32_Bits (Owned, 4, 1)'Image;
         exception
            when Constraint_Error =>
               null;
         end;
         Image.Close (Lease);
         Check (not Image.Is_Open (Lease) and Image.Pixel_Count (Lease) = 0, "lease not released");
         begin
            raise Program_Error with Image.Float32_Bits (Lease, 1, 1)'Image;
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
      end;
      IR.Channel.Close (View);
   end Inspect;
begin
   Reject (1, Image.Big_Endian);
   Reject (2, Image.Little_Endian);
   begin
      declare
         Wrong : IR.Image_Stream :=
           Image.Open (Parent, Config (3), (ID (3), Image.Little_Endian), Image.Little_Endian);
      begin
         IR.Close (Wrong);
         raise Program_Error with "Mono16 capability accepted";
      end;
   exception
      when AMS.MEL.Provider_Error =>
         null;
   end;
   declare
      A             : IR.Image_Stream :=
        Image.Open (Parent, Config (1), Little, Image.Little_Endian);
      B             : IR.Image_Stream := Image.Open (Parent, Config (2), Big, Image.Big_Endian);
      U             : IR.Image_Stream :=
        Image.Open (Parent, Config (3), (Image.Mono16, Image.Little_Endian, Image.Full_Width));
      VA            : IR.Channel.View := Image.As_Channel (A);
      VB            : IR.Channel.View := Image.As_Channel (B);
      BA            : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 49, -20);
      BB            : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 49, -20);
      First, Second : Image.Full_Frame;
   begin
      IR.Buffer.Set_Flags (BA, [IR.Buffer.Host]);
      IR.Buffer.Set_Flags (BB, [IR.Buffer.Host]);
      IR.Channel.Register_Buffer (VA, BA);
      IR.Channel.Register_Buffer (VB, BB);
      IR.Start (A);
      IR.Start (B);
      IR.Start (U);
      Inspect (A, Little.Order, First);
      declare
         Integer_Frame : constant Image.Full_Frame := Image.Receive (U, 1_000);
      begin
         Check (Image.Bits_Per_Pixel (Integer_Frame) = 16, "independent integer channel");
         begin
            raise Program_Error with Image.Float32_Bits (Integer_Frame, 1, 1)'Image;
         exception
            when Constraint_Error =>
               null;
         end;
      end;
      IR.Close (U);
      Inspect (B, Big.Order, Second);
      IR.Channel.Unregister_Buffer (VA, BA);
      IR.Channel.Unregister_Buffer (VB, BB);
      Check
        (IR.Buffer.Read_Storage (BA, 1, 48) = Image.Pixels (First)
         and IR.Buffer.Read_Storage (BB, 1, 48) = Image.Pixels (Second),
         "registered offset");
      IR.Buffer.Close (BA);
      IR.Buffer.Close (BB);
      IR.Channel.Close (VA);
      IR.Channel.Close (VB);
      IR.Close (B);
      IR.Start (A);
      declare
         Last : Image.Frame_Lease := Image.Acquire_Frame (A, 1_000);
      begin
         IR.Close (A);
         AMS.MEL.Close (Parent);
         Check
           (Image.Frame_ID (Last) = 64 and Image.Float32_Bits (Last, 3, 4) = 16#FFC5_4321#,
            "lease lost on logical Close");
         Image.Close (Last);
      end;
      Check
        (Image.Float32_Value (First, 1, 2) = -2.25
         and Image.Float32_Bits (Second, 3, 3) = 16#7FC1_2345#,
         "owned copy lost");
   end;
end AMS_MEL_IR_Float32_Example;
