with Ada.Command_Line;
with Ada.Environment_Variables;
with Ada.Exceptions;
with Ada.Strings.Fixed;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel.Metadata;
with AMS.MEL.IR.Image.Metadata;
with AMS.MEL.IR.LOS3D;
with AMS.MEL.IR.Stacked_Image;

procedure AMS_MEL_IR_LOS3D_Tests is
   package IR renames AMS.MEL.IR;
   package S renames IR.Stacked_Image;
   package L renames IR.LOS3D;
   package Ch renames IR.Channel;
   use type L.Message;
   use type L.Metadata_Counters;
   use type Ch.Command_ID;
   Path     : constant String := Ada.Command_Line.Argument (1);
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "los");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   procedure Check (OK : Boolean) is
   begin
      if not OK then
         raise Program_Error;
      end if;
   end Check;

   procedure Verify (Value : L.Message; Frame : L.Reference_Frame) is
   begin
      Check
        (Value
         = (-9_007_199_254_740_993,
            (1.0000000000000002, -2.5, 3.25, -4.75),
            (5.0, -6.0, 7.0, -8.0, 9.0, -10.0),
            Frame,
            (11.0, -12.0),
            (13.0, -14.0),
            (15.0, -16.0, 17.125)));
   end Verify;

   procedure Empty (R : L.Receiver; Expected : Ada.Exceptions.Exception_Id) is
      use type Ada.Exceptions.Exception_Id;
      Unexpected : L.Message;
      pragma Unreferenced (Unexpected);
   begin
      Unexpected := L.Receive (R, 1);
      raise Program_Error;
   exception
      when E : IR.Timeout_Error | IR.Stream_Stopped | AMS.MEL.Provider_Error =>
         Check (Ada.Exceptions.Exception_Identity (E) = Expected);
   end Empty;

   procedure Refuse (Stacked : Boolean; Mode, Reason : String) is
      Parent : AMS.MEL.Session :=
        AMS.MEL.Open (Path, (if Stacked then "stacked-los45-" else "los45-") & Mode);
      procedure Attempt is
      begin
         if Stacked then
            declare
               Owner : S.Stacked_Channel := S.Open (Parent, S.Create_Config (ID, ID, Location));
               R     : L.Receiver := L.Open (Owner);
            begin
               L.Close (R);
               S.Close (Owner);
            end;
         else
            declare
               Owner : IR.Image_Stream :=
                 IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
               R     : L.Receiver := L.Open (Owner);
            begin
               L.Close (R);
               IR.Close (Owner);
            end;
         end if;
         raise Program_Error;
      end Attempt;
   begin
      begin
         Attempt;
      exception
         when E : AMS.MEL.Provider_Error =>
            Check (Ada.Strings.Fixed.Index (Ada.Exceptions.Exception_Message (E), Reason) > 0);
      end;
      AMS.MEL.Close (Parent);
   end Refuse;

   procedure Both is
      Parent  : AMS.MEL.Session := AMS.MEL.Open (Path, "registration020-los45-buffer");
      Image   : IR.Image_Stream :=
        IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
      Stack   : S.Stacked_Channel := S.Open (Parent, S.Create_Config (ID, ID, Location));
      View    : Ch.View := S.As_Channel (Stack);
      Reports : Ch.Metadata.Comms_Metadata_Stream := Ch.Metadata.Open (View);
      Buffer  : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      A       : L.Receiver := L.Open (Image, 3);
      B       : L.Receiver := L.Open (Stack, 3);
      Saved   : L.Message;
   begin
      Check (L.Counters (A) = (6, 1, 2) and L.Counters (B) = (6, 1, 2));
      for Frame in L.Reference_Frame loop
         Verify (L.Receive (A), Frame);
      end loop;
      Empty (A, IR.Timeout_Error'Identity);
      L.Close (A);
      L.Close (A);
      Empty (A, AMS.MEL.Provider_Error'Identity);
      begin
         declare
            Again : L.Receiver := L.Open (Image);
         begin
            L.Close (Again);
            raise Program_Error;
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      IR.Close (Image);
      Ch.Register_Buffer (View, Buffer);
      begin
         S.Close (Stack);
         raise Program_Error;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      Check (Ch.Metadata.Receive (Reports).Command_ID = 16#ABCD_EF01#);
      Ch.Metadata.Close (Reports);
      Verify (L.Receive (B), L.Body_Frame);
      Verify (L.Receive (B), L.MFA);
      Verify (L.Receive (B), L.NED);
      for I in 1 .. 2 loop
         S.Enable (Stack);
         Ch.Disable (View);
         if I = 1 then
            Verify (L.Receive (B), L.MFA);
            Empty (B, IR.Timeout_Error'Identity);
         end if;
      end loop;
      Ch.Unregister_Buffer (View, Buffer);
      IR.Buffer.Close (Buffer);
      Ch.Close (View);
      S.Close (Stack);
      AMS.MEL.Close (Parent);
      Saved := L.Receive (B);
      Empty (B, IR.Stream_Stopped'Identity);
      L.Close (B);
      Verify (Saved, L.NED);
   end Both;

   procedure Acquisition is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "registration020-acquisition-pixel-cycles");
      Image  : IR.Image_Stream :=
        IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 1, 16, 2));
      View   : Ch.View := IR.Image.As_Channel (Image);
      Buffer : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      R      : constant L.Receiver := L.Open (Image, 3);
      Other  : IR.Image.Metadata.Candidate_Object_Stream :=
        IR.Image.Metadata.Open_Candidate_Objects (Image, 2);
   begin
      IR.Image.Metadata.Close (Other);
      Ch.Register_Buffer (View, Buffer);
      IR.Start (Image);
      declare
         Lease : IR.Image.Frame_Lease := IR.Image.Acquire_Frame (Image, 1000);
      begin
         begin
            IR.Stop (Image);
            raise Program_Error;
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
         Ch.Disable (View);
         Verify (L.Receive (R), L.Body_Frame);
         IR.Image.Close (Lease);
      end;
      declare
         Lease : IR.Image.Frame_Lease := IR.Image.Acquire_Frame (Image, 1000);
      begin
         IR.Image.Close (Lease);
      end;
      Ch.Unregister_Buffer (View, Buffer);
      IR.Buffer.Close (Buffer);
      Ch.Close (View);
      IR.Close (Image);
      AMS.MEL.Close (Parent);
      Verify (L.Receive (R), L.MFA);
      Verify (L.Receive (R), L.NED);
      Empty (R, IR.Stream_Stopped'Identity);
   end Acquisition;

   procedure Retry_Detach is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "los45-refusal");
      Second : AMS.MEL.Session := AMS.MEL.Open (Path, "stacked-los45-refusal");
      Image  : IR.Image_Stream :=
        IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
      Stack  : S.Stacked_Channel := S.Open (Second, S.Create_Config (ID, ID, Location));
      A      : L.Receiver := L.Open (Image);
      B      : L.Receiver := L.Open (Stack);
   begin
      AMS.MEL.Close (Parent);
      AMS.MEL.Close (Second);
      begin
         IR.Close (Image);
         raise Program_Error;
      exception
         when AMS.MEL.Provider_Error =>
            Check (IR.Is_Open (Image));
      end;
      begin
         S.Close (Stack);
         raise Program_Error;
      exception
         when AMS.MEL.Provider_Error =>
            Check (S.Is_Open (Stack));
      end;
      Verify (L.Receive (A), L.Body_Frame);
      Verify (L.Receive (B), L.Body_Frame);
      Empty (A, AMS.MEL.Provider_Error'Identity);
      Empty (B, AMS.MEL.Provider_Error'Identity);
      Check (not AMS.MEL.Shutdown (0));
      begin
         IR.Close (Image);
         raise Program_Error;
      exception
         when AMS.MEL.Provider_Error =>
            Check (not IR.Is_Open (Image));
      end;
      Check (not AMS.MEL.Shutdown (0));
      S.Close (Stack);
      Check (AMS.MEL.Shutdown (10000));
      Empty (A, AMS.MEL.Provider_Error'Identity);
      Empty (B, AMS.MEL.Provider_Error'Identity);
      L.Close (A);
      L.Close (B);
   end Retry_Detach;

   procedure Copy_Failure is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "registration020-los45-buffer");
      Image  : IR.Image_Stream :=
        IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
      Stack  : S.Stacked_Channel := S.Open (Parent, S.Create_Config (ID, ID, Location));
   begin
      Ada.Environment_Variables.Set ("AMS_MEL_TEST_LOS3D_COPY", "1");
      declare
         A : L.Receiver := L.Open (Image);
         B : L.Receiver := L.Open (Stack);
      begin
         Ada.Environment_Variables.Clear ("AMS_MEL_TEST_LOS3D_COPY");
         Empty (A, AMS.MEL.Provider_Error'Identity);
         Empty (B, AMS.MEL.Provider_Error'Identity);
         L.Close (A);
         L.Close (B);
      end;
      IR.Close (Image);
      S.Close (Stack);
      AMS.MEL.Close (Parent);
   end Copy_Failure;
begin
   for Stacked in Boolean loop
      Ada.Environment_Variables.Set ("AMS_MEL_TEST_LOS3D_ALLOCATION", "1");
      Refuse (Stacked, "rich", "preparation failed");
      Ada.Environment_Variables.Clear ("AMS_MEL_TEST_LOS3D_ALLOCATION");
      Refuse (Stacked, "absent", "not advertised");
      Refuse (Stacked, "unsupported", "Return=3");
      Refuse (Stacked, "fail", "Return=2");
      Refuse (Stacked, "unknown", "Return=77");
      Refuse (Stacked, "throw", "registration threw");
   end loop;
   Both;
   Acquisition;
   Copy_Failure;
   Retry_Detach;
   Check (AMS.MEL.Shutdown (10000));
end AMS_MEL_IR_LOS3D_Tests;
