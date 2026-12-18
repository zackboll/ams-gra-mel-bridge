with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.LOS3D;
with AMS.MEL.IR.Stacked_Image;
with Interfaces;

procedure AMS_MEL_IR_Stack_Listener_Example is
   package IR renames AMS.MEL.IR;
   package S renames IR.Stacked_Image;
   package C renames IR.Channel;
   package B renames IR.Buffer;
   package L renames IR.LOS3D;
   use type S.Stack_Header;
   use type IR.Byte;
   use type Interfaces.Unsigned_32;

   ID           : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "stack example");
   Config       : constant S.Stacked_Config :=
     S.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));
   Parent       : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "stack-listener-los45-sync");
   First        : S.Stacked_Channel := S.Open_With_Listener (Parent, Config, 2);
   Other        : S.Stacked_Channel := S.Open_With_Listener (Parent, Config, 1);
   First_View   : C.View := S.As_Channel (First);
   Other_View   : C.View := S.As_Channel (Other);
   First_Buffer : B.Host_Buffer := B.Open (Parent, 32, 16#FFFF_FFFF#);
   Next_Buffer  : B.Host_Buffer := B.Open (Parent, 32, 7);
   Other_Buffer : B.Host_Buffer := B.Open (Parent, 32, 11);
   Metadata     : L.Receiver := L.Open (First, 3);

   Expected : constant S.Stack_Header :=
     (Capability_ID      =>
        IR.Create_UCI_ID
          ([0 => 16#80#, 1 => 16#7F#, others => 0],
           "cap-" & Character'Val (16#CE#) & Character'Val (16#BC#)),
      Activity_ID        => IR.Create_UCI_ID ([1 => 16#FF#, others => 0], ""),
      Stack_ID           => 16#FFFF_FFFF#,
      Packed_Pixels_Size => 16#FEDC_BA98#,
      Width              => 65_535,
      Height             => 32_768,
      Dead_Pixel_Mask    => 16#8000_0001#,
      Platform_ID        => 65_244,
      Stack_Depth        => 43_981,
      TXA_FOM            => 9,
      Bit_Depth          => 24,
      Pixel_Depth        => 17);

   procedure Require (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Require;
begin
   C.Register_Buffer (First_View, First_Buffer);
   C.Register_Buffer (First_View, Next_Buffer);
   C.Register_Buffer (Other_View, Other_Buffer);
   S.Enable (First);
   S.Enable (Other);
   declare
      Saved       : constant S.Stack_Header := S.Receive_Header (First, 1_000);
      Independent : constant S.Stack_Header := S.Receive_Header (Other, 1_000);
      Next        : constant S.Stack_Header := S.Receive_Header (First, 1_000);
      LOS         : constant L.Message := L.Receive (Metadata, 1_000);
   begin
      Require (Independent.Stack_ID = 11, "listener queues must be independent");
      Require (LOS.Timestamp_NS = -9_007_199_254_740_993, "independent LOS3D metadata");
      begin
         declare
            Unexpected : constant S.Stack_Header := S.Receive_Header (First);
         begin
            raise Program_Error with "unexpected extra header" & Unexpected.Stack_ID'Image;
         end;
      exception
         when IR.Timeout_Error =>
            null;
      end;
      C.Disable (First_View);
      C.Disable (Other_View);
      C.Unregister_Buffer (First_View, First_Buffer);
      C.Unregister_Buffer (First_View, Next_Buffer);
      C.Unregister_Buffer (Other_View, Other_Buffer);
      Require (B.Read_Storage (First_Buffer, 0, 1) (1) = 16#A5#, "synthetic Buffer returned");
      Require (B.Read_Storage (Next_Buffer, 0, 1) (1) = 16#A6#, "second Buffer returned");
      B.Close (First_Buffer);
      B.Close (Next_Buffer);
      B.Close (Other_Buffer);
      L.Close (Metadata);
      C.Close (First_View);
      C.Close (Other_View);
      S.Close (First);
      S.Close (Other);
      AMS.MEL.Close (Parent);
      Require (AMS.MEL.Shutdown (10_000), "provider must drain after normal cleanup");
      Require (Saved = Expected, "owned stack header changed or lost data");
      Require (Next = (Expected with delta Stack_ID => 7), "second owned FIFO header");
      Ada.Text_IO.Put_Line ("PASS: synthetic StackedImage listener, independent queues and LOS3D");
   end;
end AMS_MEL_IR_Stack_Listener_Example;
