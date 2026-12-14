with Ada.Command_Line;
with Ada.Environment_Variables;
with Ada.Exceptions;
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel.Metadata;
with AMS.MEL.IR.Health_Status.Metadata;
with Interfaces;

procedure AMS_MEL_IR_LF_Status_Tests is
   package IR renames AMS.MEL.IR;
   package H renames IR.Health_Status;
   package M renames H.Metadata;
   package Ch renames IR.Channel;
   use type M.LF_Status;
   use type M.Metadata_Counters;
   use type Ch.Command_ID;
   Path   : constant String := Ada.Command_Line.Argument (1);
   ID     : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "health");
   Config : constant H.Health_Config :=
     H.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));
   procedure Check (OK : Boolean) is
   begin
      if not OK then
         raise Program_Error;
      end if;
   end Check;
   procedure Verify (Value : M.LF_Status; I : Natural) is
      Name : constant String :=
        (case I is
           when 0      => "A" & ASCII.NUL & "B",
           when 1      => "",
           when 2      => [1 .. 8192 => 'z'],
           when others => "scope");
   begin
      Check
        (Value
         = (Ada.Strings.Unbounded.To_Unbounded_String (Name),
            (if I = 1 then Interfaces.Unsigned_32'Last else Interfaces.Unsigned_32 (I)),
            M.LF_Status_Kind'Val (I mod 3),
            M.LF_Fault_Kind'Val ((I + 2) mod 4)));
   end Verify;
   procedure Empty (R : M.LF_Status_Stream; Expected : Ada.Exceptions.Exception_Id) is
      use type Ada.Exceptions.Exception_Id;
   begin
      Verify (M.Receive_LF_Status (R), 0);
      raise Program_Error;
   exception
      when E : IR.Timeout_Error | IR.Stream_Stopped | AMS.MEL.Provider_Error =>
         Check (Ada.Exceptions.Exception_Identity (E) = Expected);
   end Empty;
   procedure Reject (Owner : H.Health_Channel; Reason : String) is
   begin
      declare
         R : M.LF_Status_Stream := M.Open_LF_Status (Owner);
      begin
         M.Close (R);
         raise Program_Error;
      end;
   exception
      when E : AMS.MEL.Provider_Error =>
         Check (Ada.Strings.Fixed.Index (Ada.Exceptions.Exception_Message (E), Reason) > 0);
   end Reject;
   procedure Refuse (Mode, Reason : String) is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "lf46-" & Mode);
      Owner  : H.Health_Channel := H.Open (Parent, Config);
   begin
      Reject (Owner, Reason);
      if Mode /= "absent" then
         Reject (Owner, "already attempted");
      end if;
      H.Close (Owner);
      AMS.MEL.Close (Parent);
   end Refuse;
   procedure Both is
      Parent   : AMS.MEL.Session := AMS.MEL.Open (Path, "registration020-lf46-buffer");
      First    : H.Health_Channel := H.Open (Parent, Config);
      Second   : H.Health_Channel := H.Open (Parent, Config);
      View     : Ch.View := H.As_Channel (Second);
      Buffer   : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      Reports  : Ch.Metadata.Comms_Metadata_Stream := Ch.Metadata.Open (View);
      Existing : M.Metadata_Stream := M.Open (Second);
      NUC      : M.NUC_Stream := M.Open_NUC (Second);
      A        : M.LF_Status_Stream := M.Open_LF_Status (First, 3);
      B        : M.LF_Status_Stream := M.Open_LF_Status (Second, 4);
      Saved    : M.LF_Status;
   begin
      Check (M.LF_Status_Counters (A) = (7, 1, 3));
      for I in 0 .. 2 loop
         Verify (M.Receive_LF_Status (A), I);
      end loop;
      Empty (A, IR.Timeout_Error'Identity);
      M.Close (A);
      M.Close (A);
      Empty (A, AMS.MEL.Provider_Error'Identity);
      Reject (First, "already attempted");
      H.Close (First);
      Ch.Register_Buffer (View, Buffer);
      begin
         H.Close (Second);
         raise Program_Error;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      Check (H.Is_Open (Second));
      Check (Ch.Metadata.Receive (Reports).Command_ID = 16#ABCD_EF01#);
      Check (M.Counters (Existing) /= (0, 0, 0) and M.NUC_Counters (NUC) /= (0, 0, 0));
      for I in 0 .. 3 loop
         Verify (M.Receive_LF_Status (B), I);
      end loop;
      for I in 1 .. 2 loop
         H.Enable (Second);
         Ch.Disable (View);
      end loop;
      Ch.Unregister_Buffer (View, Buffer);
      IR.Buffer.Close (Buffer);
      Ch.Metadata.Close (Reports);
      M.Close (Existing);
      M.Close (NUC);
      Ch.Close (View);
      H.Close (Second);
      AMS.MEL.Close (Parent);
      Verify (M.Receive_LF_Status (B), 1);
      Saved := M.Receive_LF_Status (B);
      Empty (B, IR.Stream_Stopped'Identity);
      M.Close (B);
      Verify (Saved, 2);
   end Both;
   procedure Retry is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "lf46-refusal");
      Owner  : H.Health_Channel := H.Open (Parent, Config);
      R      : constant M.LF_Status_Stream := M.Open_LF_Status (Owner);
   begin
      begin
         H.Close (Owner);
         raise Program_Error;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      Verify (M.Receive_LF_Status (R), 0);
      Empty (R, AMS.MEL.Provider_Error'Identity);
      H.Close (Owner);
      AMS.MEL.Close (Parent);
      Empty (R, AMS.MEL.Provider_Error'Identity);
   end Retry;
   procedure Allocation is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "lf46-rich");
      Owner  : H.Health_Channel := H.Open (Parent, Config);
   begin
      Ada.Environment_Variables.Set ("AMS_MEL_TEST_LF_ALLOCATION", "1");
      Reject (Owner, "preparation failed");
      Ada.Environment_Variables.Clear ("AMS_MEL_TEST_LF_ALLOCATION");
      Ada.Environment_Variables.Set ("AMS_MEL_TEST_LF_COPY", "1");
      declare
         R : constant M.LF_Status_Stream := M.Open_LF_Status (Owner);
      begin
         Ada.Environment_Variables.Clear ("AMS_MEL_TEST_LF_COPY");
         Empty (R, AMS.MEL.Provider_Error'Identity);
      end;
      H.Close (Owner);
      AMS.MEL.Close (Parent);
   end Allocation;
begin
   Refuse ("absent", "not advertised");
   Refuse ("fail", "Return=2");
   Refuse ("unsupported", "Return=3");
   Refuse ("unknown", "Return=77");
   Refuse ("throw", "threw");
   Allocation;
   Both;
   Retry;
end AMS_MEL_IR_LF_Status_Tests;
