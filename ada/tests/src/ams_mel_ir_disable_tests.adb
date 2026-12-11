with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.C2;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Health_Status;
with AMS.MEL.IR.Stacked_Image;
with AMS.MEL.IR.Image;
with Ada.Exceptions;
with Ada.Strings.Fixed;
with AMS.MEL.IR.Instrumentation;
with AMS.MEL.IR.Instrumentation.Metadata;
with AMS.MEL.IR.Track;
with AMS.MEL.IR.Track.Metadata;
with AMS.MEL.IR.Track.Updates;
with AMS.MEL.IR.Track.System_Data;
with AMS.MEL.IR.Scheduling;
with AMS.MEL.IR.Scheduling.Commands;
with AMS.MEL.IR.Scheduling.Metadata;
with Ada.Text_IO;
with Interfaces;

package body AMS_MEL_IR_Disable_Tests is
   package IR renames AMS.MEL.IR;
   package V renames IR.Channel;
   package Sch renames IR.Scheduling;
   package Cmd renames Sch.Commands;
   package Meta renames Sch.Metadata;
   package Ins renames IR.Instrumentation;
   package Reports renames Ins.Metadata;
   package Trk renames IR.Track;
   package TM renames Trk.Metadata;
   package Upd renames Trk.Updates;
   package Sys renames Trk.System_Data;
   use type V.Outcome;
   use type Ins.Instrumentation_Outcome;
   use type Ins.Instrumentation_Report;
   use type Interfaces.Unsigned_32;
   use type IR.Byte;
   use type V.Channel_Type;
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "disable");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");

   procedure Refused (View : V.View) is
   begin
      V.Disable (View);
      raise Program_Error with "ineligible Disable succeeded";
   exception
      when AMS.MEL.Provider_Error =>
         null;
   end Refused;

   procedure Exercise (Provider_Path : String; Family : Positive) is
      Session : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-disable019-ada");
      C2      : IR.C2.Control_Channel :=
        IR.C2.Open (Session, IR.C2.Create_Config (ID, ID, Location));
      Health  : IR.Health_Status.Health_Channel :=
        IR.Health_Status.Open (Session, IR.Health_Status.Create_Config (ID, ID, Location));
      Stacked : IR.Stacked_Image.Stacked_Channel :=
        IR.Stacked_Image.Open (Session, IR.Stacked_Image.Create_Config (ID, ID, Location));
      Image   : IR.Image_Stream :=
        IR.Open_Image_Control (Session, IR.Create_Image_Control_Config (ID, ID, Location));

      function Open_View return V.View is
      begin
         case Family is
            when 1      =>
               return IR.C2.As_Channel (C2);

            when 2      =>
               return IR.Health_Status.As_Channel (Health);

            when 3      =>
               return IR.Stacked_Image.As_Channel (Stacked);

            when others =>
               return IR.Image.As_Channel (Image);
         end case;
      end Open_View;
      procedure Enable is
      begin
         case Family is
            when 1      =>
               IR.C2.Enable (C2);

            when 2      =>
               IR.Health_Status.Enable (Health);

            when 3      =>
               IR.Stacked_Image.Enable (Stacked);

            when others =>
               IR.Start (Image);
         end case;
      end Enable;
   begin
      declare
         View   : V.View := Open_View;
         Second : V.View := Open_View;
      begin
         V.Disable (View);
         Enable;
         declare
            Pending : V.Return_Request := V.Send_Keep_Alive (View);
         begin
            begin
               declare
                  Unexpected : constant V.Return_Result := V.Wait (Pending, 0);
               begin
                  raise Program_Error
                    with "request was not pending: " & V.Status (Unexpected)'Image;
               end;
            exception
               when IR.Timeout_Error =>
                  null;
            end;
            V.Disable (Second);
            V.Disable (View);
            if V.Status (V.Wait (Pending, 1_000)) /= V.Success then
               raise Program_Error with "Disable affected independent request";
            end if;
            V.Close (Pending);
         end;
         declare
            Capability : constant V.Channel_Capability := V.Capabilities (View);
         begin
            if V.Channel_Type_Count (Capability) = 0 then
               raise Program_Error with "Disable detached owner";
            end if;
         end;
         Enable;
         V.Disable (View);
         IR.C2.Close (C2);
         IR.Health_Status.Close (Health);
         IR.Stacked_Image.Close (Stacked);
         IR.Close (Image);
         Refused (Second);
         AMS.MEL.Close (Session);
         Refused (View);
         V.Close (View);
         Refused (View);
         V.Close (Second);
      end;
   end Exercise;

   procedure Scheduling_Cycle (Provider_Path : String) is
      Session : constant AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "sched-disable031-ada");
      Channel : Sch.Scheduling_Channel := Sch.Open (Session, Sch.Create_Config (ID, ID, Location));
      View    : constant V.View := Sch.As_Channel (Channel);
      Ack     : constant Meta.Execute_Task_Ack_Stream := Meta.Open_Execute_Task_Ack (Channel, 8);
      Info    : constant Cmd.Task_Info := (0, 21, Cmd.Normal, 0, 0);
      IDs     : constant array (Positive range <>) of Interfaces.Unsigned_32 :=
        [0, 16#FFFF_FFFF#, 16#8000_0000#, 7, 71, 72, 71];
   begin
      V.Disable (View);
      Sch.Enable (Channel);
      V.Disable (View);
      if V.Channel_Type_At (V.Capabilities (View), 1) /= V.Scheduling then
         raise Program_Error with "Scheduling capability unavailable after Disable";
      end if;
      Sch.Enable (Channel);
      declare
         Request : constant Cmd.Abort_Request := Cmd.Exec_Abort (Channel, Info);
      begin
         if Cmd.Status (Cmd.Wait (Request, 1_000)) /= V.Success then
            raise Program_Error with "Scheduling command did not complete after re-enable";
         end if;
      end;
      for Expected of IDs loop
         if Meta.Receive_Execute_Task_Ack (Ack, 0).Command_ID /= Expected then
            raise Program_Error with "Scheduling metadata lost across Disable/Enable";
         end if;
      end loop;
      Sch.Close (Channel);
      Refused (View);
   end Scheduling_Cycle;

   procedure Scheduling_Failed_Finalization (Provider_Path : String) is
      Session : constant AMS.MEL.Session :=
        AMS.MEL.Open (Provider_Path, "sched-disable031-ada-fail");
      Channel : Sch.Scheduling_Channel := Sch.Open (Session, Sch.Create_Config (ID, ID, Location));
      View    : constant V.View := Sch.As_Channel (Channel);
   begin
      Sch.Enable (Channel);
      Refused (View);
      if not Sch.Is_Open (Channel) then
         raise Program_Error with "failed Disable consumed Scheduling owner";
      end if;
   --  Scope exit must not raise despite sticky cleanup failure.
   end Scheduling_Failed_Finalization;

   procedure Instrumentation_Cycle (Provider_Path : String) is
      Session : constant AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "instr-disable035-ada");
      Channel : Ins.Instrumentation_Channel :=
        Ins.Open (Session, Ins.Create_Config (ID, ID, Location));
      View    : V.View := Ins.As_Channel (Channel);
      Stream  : constant Reports.Metadata_Channel := Reports.Open (Channel, 4);
      Command : constant Ins.Instrumentation_Level_Command := (16#E123_4567#, Ins.Debug);

      procedure Check_Request is
         Request : constant Ins.Instrumentation_Request := Ins.Submit (Channel, Command);
         Result  : constant Ins.Instrumentation_Result := Ins.Wait (Request, 1_000);
      begin
         if Ins.Status (Result) /= Ins.Success
           or else Ins.Report (Result) /= (16#F123_4567#, 16#89AB_CDEF#, -8_765_432_109, Ins.Debug)
         then
            raise Program_Error with "Instrumentation request did not return its full report";
         end if;
      end Check_Request;

      procedure Check_Report (Expected : Interfaces.Unsigned_32) is
      begin
         if Reports.Receive (Stream) /= (Expected, 16#89AB_CDEF#, -8_765_432_109, Ins.Debug) then
            raise Program_Error with "Instrumentation metadata lost across Disable/Enable";
         end if;
      end Check_Report;
   begin
      V.Disable (View);
      Ins.Enable (Channel);
      Check_Request;
      V.Disable (View);
      begin
         declare
            Request : constant Ins.Instrumentation_Request := Ins.Submit (Channel, Command);
            pragma Unreferenced (Request);
         begin
            raise Program_Error with "Disabled Instrumentation accepted a typed submission";
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      if V.Channel_Type_At (V.Capabilities (View), 1) /= V.Instrumentation then
         raise Program_Error with "Instrumentation capability unavailable after Disable";
      end if;
      Check_Report (16#E123_4567#);
      Check_Report (16#E123_4568#);
      Ins.Enable (Channel);
      Check_Request;
      Ins.Close (Channel);
      Check_Report (16#E123_4567#);
      begin
         declare
            Unexpected : constant Ins.Instrumentation_Report := Reports.Receive (Stream);
            pragma Unreferenced (Unexpected);
         begin
            raise Program_Error with "Metadata did not stop after Close";
         end;
      exception
         when IR.Stream_Stopped =>
            null;
      end;
      Refused (View);
      V.Close (View);
      Refused (View);
   end Instrumentation_Cycle;

   procedure Instrumentation_Failed_Finalization (Provider_Path : String) is
      Session : constant AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "instr-disable035-refuse");
      Channel : Ins.Instrumentation_Channel :=
        Ins.Open (Session, Ins.Create_Config (ID, ID, Location));
      View    : constant V.View := Ins.As_Channel (Channel);
   begin
      Ins.Enable (Channel);
      Refused (View);
      if not Ins.Is_Open (Channel) then
         raise Program_Error with "failed Disable consumed Instrumentation owner";
      end if;
   --  Scope exit must not raise despite sticky cleanup failure.
   end Instrumentation_Failed_Finalization;

   procedure Track_Cycle (Provider_Path : String) is
      use type TM.Metadata_Kind;
      use type Upd.Update_Outcome;
      use type Sys.Response_Outcome;
      Session  : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "track-disable038-ada");
      Channel  : Trk.Track_Channel := Trk.Open (Session, Trk.Create_Config (ID, ID, Location));
      View     : constant V.View := Trk.As_Channel (Channel);
      Stream   : TM.Metadata_Channel := TM.Open (Channel, 16);
      Update   : constant Upd.Track_Data_Update :=
        (Platform_ID                 => 0,
         Capability_UUID             => ID,
         Activity_UUID               => ID,
         Track_ID                    => 0,
         Entity_UUID                 => ID,
         Status                      => Upd.Predict,
         Time_Of_Validity_Seconds    => 0.0,
         Time_Of_Last_Update_Seconds => 0.0,
         Position_ECEF               => (others => 0.0),
         Velocity_ECEF               => (others => 0.0),
         Covariance                  => (others => 0.0),
         Maneuver_Probability        => 0.0,
         Track_Quality               => 0.0);
      Response : constant Sys.System_Track_Data_Response :=
        (System_Time_NS       => 0,
         Command_ID           => 1,
         Request_ID           => 2,
         Track_ID             => 3,
         Range_M              => 0.0,
         Range_Rate_MPS       => 0.0,
         Range_Error_M        => 0.0,
         Range_Rate_Error_MPS => 0.0,
         Az_El_Valid          => False,
         Inertial_Az_El       => (others => 0.0),
         Az_El_Error          => (others => 0.0),
         Range_Valid          => False);

      procedure Send_Both is
         U : Upd.Update_Request := Upd.Submit (Channel, Update);
         S : Sys.Response_Request := Sys.Submit (Channel, Response);
      begin
         if Upd.Status (Upd.Wait (U, 1_000)) /= Upd.Success
           or else Sys.Status (Sys.Wait (S, 1_000)) /= Sys.Success
         then
            raise Program_Error with "Track request did not produce CommandStatus";
         end if;
         Upd.Close (U);
         Sys.Close (S);
      end Send_Both;

      procedure Read_Batch (Phase : Interfaces.Unsigned_32) is
         Report  : constant TM.Metadata_Event := TM.Receive_Event (Stream);
         Objects : constant TM.Metadata_Event := TM.Receive_Event (Stream);
         Request : constant TM.Metadata_Event := TM.Receive_Event (Stream);
         PreProc : constant TM.Metadata_Event := TM.Receive_Event (Stream);
      begin
         if Report.Kind /= TM.IRST_Track_Report_Event
           or else Report.Report.Activity_ID /= Phase
           or else Objects.Kind /= TM.Candidate_Object_Message_Event
           or else TM.Candidate_Object_Count (Objects.Candidates) /= 3
           or else Request.Kind /= TM.Request_System_Track_Data_Event
           or else PreProc.Kind /= TM.Candidate_Object_PreProc_Message_Event
           or else TM.Candidate_Object_PreProc_Count (PreProc.Candidate_PreProcs) /= 2
         then
            raise Program_Error with "Track metadata FIFO or owned payload changed";
         end if;
      end Read_Batch;
   begin
      V.Disable (View);
      Trk.Enable (Channel);
      Send_Both;
      V.Disable (View);
      V.Disable (View);
      Read_Batch (0);
      Read_Batch (1);
      Read_Batch (2);
      begin
         declare
            U : constant Upd.Update_Request := Upd.Submit (Channel, Update);
         begin
            raise Program_Error with "disabled update admitted: " & Upd.Is_Open (U)'Image;
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      begin
         declare
            S : constant Sys.Response_Request := Sys.Submit (Channel, Response);
         begin
            raise Program_Error with "disabled response admitted: " & Sys.Is_Open (S)'Image;
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      Trk.Enable (Channel);
      Send_Both;
      Trk.Close (Channel);
      Refused (View);
      declare
         Saved   : constant TM.Metadata_Event := TM.Receive_Event (Stream);
         Objects : constant TM.Metadata_Event := TM.Receive_Event (Stream);
         Request : constant TM.Metadata_Event := TM.Receive_Event (Stream);
         PreProc : constant TM.Metadata_Event := TM.Receive_Event (Stream);
      begin
         TM.Close (Stream);
         AMS.MEL.Close (Session);
         if Saved.Report.Activity_ID /= 1
           or else TM.Hot_Region_Count (Objects.Candidates) /= 3
           or else Request.Request.Request_ID = 0
           or else TM.Candidate_Object_PreProc_Count (PreProc.Candidate_PreProcs) /= 2
         then
            raise Program_Error with "owned Track metadata lost after closure";
         end if;
      end;
   end Track_Cycle;

   procedure Track_Failed_Finalization (Provider_Path : String) is
      Session : constant AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "track-disable038-refuse");
      Channel : Trk.Track_Channel := Trk.Open (Session, Trk.Create_Config (ID, ID, Location));
      View    : constant V.View := Trk.As_Channel (Channel);
   begin
      Trk.Enable (Channel);
      Refused (View);
      if not Trk.Is_Open (Channel) then
         raise Program_Error with "failed Disable consumed Track owner";
      end if;
   end Track_Failed_Finalization;

   procedure Acquisition_Cycle (Provider_Path : String) is
      package Image renames IR.Image;
      Config    : constant IR.Image_Config := IR.Create_Image_Config (ID, ID, Location, 3, 64, 4);
      Parent    : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "image-disable041-cycles");
      Stream    : IR.Image_Stream := IR.Open_Image_Stream (Parent, Config);
      Weak      : constant V.View := Image.As_Channel (Stream);
      Invalid   : V.View;
      Frame_IDs : constant array (Positive range <>) of Interfaces.Unsigned_32 := [3, 5, 7];

      procedure Refuse_Start (Object : in out IR.Image_Stream) is
      begin
         IR.Start (Object);
         raise Program_Error with "ineligible acquisition Start succeeded";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end Refuse_Start;

      procedure Failure (Scenario, Expected : String) is
         Session : constant AMS.MEL.Session := AMS.MEL.Open (Provider_Path, Scenario);
         Owner   : IR.Image_Stream := IR.Open_Image_Stream (Session, Config);
         Channel : constant V.View := Image.As_Channel (Owner);
      begin
         IR.Start (Owner);
         begin
            V.Disable (Channel);
            raise Program_Error with "failed provider Disable succeeded";
         exception
            when E : AMS.MEL.Provider_Error =>
               if Ada.Strings.Fixed.Index (Ada.Exceptions.Exception_Message (E), Expected) = 0 then
                  raise;
               end if;
         end;
         Refused (Channel);
         Refuse_Start (Owner);
         begin
            IR.Close (Owner);
            raise Program_Error with "Close lost sticky Disable failure";
         exception
            when AMS.MEL.Provider_Error =>
               if IR.Is_Open (Owner) then
                  raise Program_Error with "safe cleanup did not consume failed owner";
               end if;
         end;
      end Failure;
   begin
      Refused (Invalid);
      Refused (Weak);
      IR.Start (Stream);
      declare
         Lease : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
      begin
         V.Disable (Weak);
         Refused (Weak);
         if not IR.Is_Open (Stream)
           or else Image.Frame_ID (Lease) /= 1
           or else Image.Copy_Pixels (Lease) (1) /= 16
         then
            raise Program_Error with "Disable lost the stream or its leased pixels";
         end if;
         Image.Close (Lease);
      end;
      for Expected of Frame_IDs loop
         IR.Start (Stream);
         V.Disable (Weak);
         declare
            Frame : constant Image.Full_Frame := Image.Receive (Stream, 1_000);
         begin
            if Image.Frame_ID (Frame) /= Expected then
               raise Program_Error with "wrong frame after explicit re-enable";
            end if;
         end;
      end loop;
      IR.Stop (Stream);
      Refuse_Start (Stream);
      IR.Close (Stream);
      Refused (Weak);
      AMS.MEL.Close (Parent);
      Failure ("image-disable041-unknown", "provider Return: 77");
      Failure ("image-disable041-throw", "Image Disable");
      Ada.Text_IO.Put_Line ("PASS: public Ada Image standalone Disable and re-enable");
   end Acquisition_Cycle;

   procedure Run (Provider_Path : String) is
   begin
      for Family in 1 .. 4 loop
         Exercise (Provider_Path, Family);
      end loop;
      Scheduling_Cycle (Provider_Path);
      Scheduling_Failed_Finalization (Provider_Path);
      Instrumentation_Cycle (Provider_Path);
      Instrumentation_Failed_Finalization (Provider_Path);
      Track_Cycle (Provider_Path);
      Track_Failed_Finalization (Provider_Path);
      Acquisition_Cycle (Provider_Path);
      Ada.Text_IO.Put_Line ("PASS: safe Ada standalone common Disable");
   end Run;
end AMS_MEL_IR_Disable_Tests;
