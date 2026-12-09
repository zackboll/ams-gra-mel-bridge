with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.C2;
with AMS.MEL.IR.C2.Common;
with AMS.MEL.IR.C2.Metadata;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Channel.Metadata;
with AMS.MEL.IR.Health_Status;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Instrumentation;
with AMS.MEL.IR.Instrumentation.Metadata;
with AMS.MEL.IR.Scheduling;
with AMS.MEL.IR.Stacked_Image;
with AMS.MEL.IR.Track.Metadata;
with AMS.MEL.IR.Track.System_Data;
with AMS.MEL.IR.Track.Updates;
with Interfaces;

package body AMS_MEL_IR_Comms_Metadata_Tests is
   package IR renames AMS.MEL.IR;
   package V renames IR.Channel;
   package M renames V.Metadata;
   package CM renames IR.C2.Metadata;
   package CC renames IR.C2.Common;
   package Sch renames IR.Scheduling;
   package Inst renames IR.Instrumentation;
   package IM renames Inst.Metadata;
   package Trk renames IR.Track;
   package TM renames Trk.Metadata;
   package Upd renames Trk.Updates;
   package Sys renames Trk.System_Data;
   use type V.Comms_Test_Report;
   use type V.Outcome;
   use type V.Command_ID;
   use type V.Comms_Request_ID;
   use type CM.Metadata_Kind;
   use type IR.C2.Outcome;
   use type IR.Counter;
   use type Inst.Instrumentation_Outcome;
   use type Inst.Instrumentation_Report;
   use type V.Command_Return;
   use type Interfaces.Unsigned_32;

   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "comms");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");

   procedure Require (Condition : Boolean; Text : String) is
   begin
      if not Condition then
         raise Program_Error with "common metadata: " & Text;
      end if;
   end Require;

   --  Pure safe Ada parity: two actual callbacks per required destination,
   --  fourteen independent future results. No image frame or sensor telemetry.
   procedure Parity (Provider_Path : String) is
      Session         : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-parity");
      C2              : IR.C2.Control_Channel :=
        IR.C2.Open (Session, IR.C2.Create_Config (ID, ID, Location));
      Health          : IR.Health_Status.Health_Channel :=
        IR.Health_Status.Open (Session, IR.Health_Status.Create_Config (ID, ID, Location));
      Image           : IR.Image_Stream :=
        IR.Open_Image_Control (Session, IR.Create_Image_Control_Config (ID, ID, Location));
      Stacked         : IR.Stacked_Image.Stacked_Channel :=
        IR.Stacked_Image.Open (Session, IR.Stacked_Image.Create_Config (ID, ID, Location));
      Scheduling      : Sch.Scheduling_Channel :=
        Sch.Open (Session, Sch.Create_Config (ID, ID, Location));
      Instrumentation : Inst.Instrumentation_Channel :=
        Inst.Open (Session, Inst.Create_Config (ID, ID, Location));
      Track           : Trk.Track_Channel :=
        Trk.Open (Session, Trk.Create_Config (ID, ID, Location));
      CV              : V.View := IR.C2.As_Channel (C2);
      HV              : V.View := IR.Health_Status.As_Channel (Health);
      IV              : V.View := IR.Image.As_Channel (Image);
      SV              : V.View := IR.Stacked_Image.As_Channel (Stacked);
      TV              : V.View := Sch.As_Channel (Scheduling);
      NV              : V.View := Inst.As_Channel (Instrumentation);
      RV              : V.View := Trk.As_Channel (Track);
      C_Metadata      : CM.Metadata_Stream := CM.Open (C2);
      H_Metadata      : M.Comms_Metadata_Stream := M.Open (HV);
      I_Metadata      : M.Comms_Metadata_Stream := M.Open (IV);
      S_Metadata      : M.Comms_Metadata_Stream := M.Open (SV);
      T_Metadata      : M.Comms_Metadata_Stream := M.Open (TV);
      N_Metadata      : M.Comms_Metadata_Stream := M.Open (NV);
      R_Metadata      : M.Comms_Metadata_Stream := M.Open (RV);
      Total           : Natural := 0;

      procedure Check_Future (Request : V.Comms_Request; Expected : V.Comms_Test_Report) is
         Result : constant V.Comms_Result := V.Wait (Request, 1_000);
      begin
         Require (V.Status (Result) = V.Success, "future status");
         Require (V.Report (Result) = Expected, "future IDs independently checked");
      end Check_Future;

      procedure Destination
        (View : V.View; Selector : V.Comms_Channel_ID; Stream : M.Comms_Metadata_Stream) is
      begin
         for Routed in Boolean loop
            declare
               Command    : constant V.Command_ID := 16#8000_0000# + V.Command_ID (Total);
               Request_ID : constant V.Comms_Request_ID :=
                 16#F000_0000# + V.Comms_Request_ID (Total);
               Expected   : constant V.Comms_Test_Report := (Command, Request_ID);
            begin
               if Routed then
                  declare
                     Request : CC.Comms_Request :=
                       CC.Submit_Comms_Test (C2, Selector, Command, Request_ID);
                     Result  : constant CC.Comms_Result := CC.Wait (Request, 1_000);
                  begin
                     Require
                       (M.Receive (Stream, 1_000) = Expected,
                        "routed callback destination and IDs");
                     Require
                       (CC.Status (Result) = IR.C2.Success and then CC.Report (Result) = Expected,
                        "routed future independently checked");
                     CC.Close (Request);
                  end;
               else
                  declare
                     Request : V.Comms_Request :=
                       V.Submit_Comms_Test (View, Selector, Command, Request_ID);
                  begin
                     Require
                       (M.Receive (Stream, 1_000) = Expected,
                        "direct callback destination and IDs");
                     Check_Future (Request, Expected);
                     V.Close (Request);
                  end;
               end if;
               Total := Total + 1;
            end;
         end loop;
         Require (M.Counters (Stream).Events_Received = 2, "exactly two callbacks");
         begin
            declare
               Extra : constant V.Comms_Test_Report := M.Receive (Stream);
            begin
               raise Program_Error with "extra callback" & Extra.Command_ID'Image;
            end;
         exception
            when IR.Timeout_Error =>
               null;
         end;
      end Destination;
   begin
      CM.Enable_Comms_Test_Events (C_Metadata);
      --  Attached and Enabled registrations are covered separately below.
      IR.C2.Enable (C2);
      IR.Health_Status.Enable (Health);
      IR.Start (Image);
      IR.Stacked_Image.Enable (Stacked);
      Sch.Enable (Scheduling);
      Inst.Enable (Instrumentation);
      for Routed in Boolean loop
         declare
            Command    : constant V.Command_ID := 16#8000_0000# + V.Command_ID (Total);
            Request_ID : constant V.Comms_Request_ID := 16#F000_0000# + V.Comms_Request_ID (Total);
            Expected   : constant V.Comms_Test_Report := (Command, Request_ID);
         begin
            if Routed then
               declare
                  Request : CC.Comms_Request := CC.Submit_Comms_Test (C2, 2, Command, Request_ID);
                  Event   : constant CM.Metadata_Event := CM.Receive (C_Metadata, 1_000);
                  Result  : constant CC.Comms_Result := CC.Wait (Request, 1_000);
               begin
                  Require (CM.Kind (Event) = CM.Channel_Comms_Test_Event, "C2 routed event kind");
                  Require (CM.Comms_Test (Event) = Expected, "C2 routed callback IDs");
                  Require
                    (CC.Status (Result) = IR.C2.Success and then CC.Report (Result) = Expected,
                     "C2 routed future IDs");
                  CC.Close (Request);
               end;
            else
               declare
                  Request : V.Comms_Request := V.Submit_Comms_Test (CV, 2, Command, Request_ID);
                  Event   : constant CM.Metadata_Event := CM.Receive (C_Metadata, 1_000);
               begin
                  Require (CM.Kind (Event) = CM.Channel_Comms_Test_Event, "C2 direct event kind");
                  Require (CM.Comms_Test (Event) = Expected, "C2 direct callback IDs");
                  Check_Future (Request, Expected);
                  V.Close (Request);
               end;
            end if;
            Total := Total + 1;
         end;
      end loop;
      Destination (HV, 4, H_Metadata);
      Destination (IV, 1, I_Metadata);
      Destination (SV, 6, S_Metadata);
      Destination (TV, 3, T_Metadata);
      --  The mock routes by pinned ChannelType ordinals (Instrumentation = 5).
      Destination (NV, 5, N_Metadata);
      --  IRSTTrack is ordinal zero in the pinned enum and mock routing table.
      Destination (RV, 0, R_Metadata);
      Require (Total = 14, "exactly fourteen callbacks and fourteen independently checked futures");
      Require (CM.Counters (C_Metadata).Events_Received = 2, "exactly two C2 callbacks");
      --  Weak views close first; registrations remain attached to typed owners.
      V.Close (CV);
      V.Close (HV);
      V.Close (IV);
      V.Close (SV);
      V.Close (TV);
      V.Close (NV);
      V.Close (RV);
      CM.Close (C_Metadata);
      M.Close (H_Metadata);
      M.Close (I_Metadata);
      M.Close (S_Metadata);
      M.Close (T_Metadata);
      M.Close (N_Metadata);
      M.Close (R_Metadata);
      IR.C2.Close (C2);
      IR.Health_Status.Close (Health);
      IR.Close (Image);
      IR.Stacked_Image.Close (Stacked);
      Sch.Close (Scheduling);
      Inst.Close (Instrumentation);
      Trk.Close (Track);
      AMS.MEL.Close (Session);
   end Parity;

   procedure Expect_Refusal (View : V.View);

   procedure Track_Lifecycle (Provider_Path : String) is
      use type TM.Metadata_Kind;
      use type Upd.Update_Outcome;
      use type Sys.Response_Outcome;
      Session : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-track-ada");
      Channel : Trk.Track_Channel := Trk.Open (Session, Trk.Create_Config (ID, ID, Location));
      View    : constant V.View := Trk.As_Channel (Channel);
      Second  : constant V.View := Trk.As_Channel (Channel);
      Reports : TM.Metadata_Channel := TM.Open (Channel, 16);
      Comms   : constant M.Comms_Metadata_Stream := M.Open (View, 8);
      Update  : constant Upd.Track_Data_Update :=
        (0,
         ID,
         ID,
         0,
         ID,
         Upd.Predict,
         0.0,
         0.0,
         (others => 0.0),
         (others => 0.0),
         (others => 0.0),
         0.0,
         0.0);
      Reply   : constant Sys.System_Track_Data_Response :=
        (0, 1, 2, 3, 0.0, 0.0, 0.0, 0.0, False, (others => 0.0), (others => 0.0), False);
      Direct  : constant V.Comms_Test_Report := (16#FFFF_FFFF#, 16#8000_0000#);

      procedure Read_Batch (Phase : Interfaces.Unsigned_32) is
         Report  : constant TM.Metadata_Event := TM.Receive_Event (Reports);
         Objects : constant TM.Metadata_Event := TM.Receive_Event (Reports);
         Request : constant TM.Metadata_Event := TM.Receive_Event (Reports);
         PreProc : constant TM.Metadata_Event := TM.Receive_Event (Reports);
      begin
         Require
           (Report.Kind = TM.IRST_Track_Report_Event
            and then Report.Report.Activity_ID = Phase
            and then Objects.Kind = TM.Candidate_Object_Message_Event
            and then TM.Candidate_Object_Count (Objects.Candidates) = 3
            and then Request.Kind = TM.Request_System_Track_Data_Event
            and then PreProc.Kind = TM.Candidate_Object_PreProc_Message_Event
            and then TM.Candidate_Object_PreProc_Count (PreProc.Candidate_PreProcs) = 2,
            "four Track alternatives and owned collection lengths");
      end Read_Batch;

      procedure Check_Phase (Phase : Interfaces.Unsigned_32) is
      begin
         Require
           (M.Receive (Comms)
            = (V.Command_ID'Last - V.Command_ID (Phase),
               16#8000_0000# + V.Comms_Request_ID (Phase)),
            "Track lifecycle callback IDs");
      end Check_Phase;

      procedure Send_Both is
         U : constant Upd.Update_Request := Upd.Submit (Channel, Update);
         S : constant Sys.Response_Request := Sys.Submit (Channel, Reply);
      begin
         Require (Upd.Status (Upd.Wait (U, 1_000)) = Upd.Success, "independent update result");
         Require (Sys.Status (Sys.Wait (S, 1_000)) = Sys.Success, "independent response result");
      end Send_Both;
   begin
      Trk.Enable (Channel);
      Send_Both;
      declare
         Request : constant V.Comms_Request :=
           V.Submit_Comms_Test
             (View, V.Comms_Channel_ID'Last, Direct.Command_ID, Direct.Request_ID);
         Keep    : constant V.Return_Request := V.Send_Keep_Alive (View);
      begin
         V.Disable (View);
         Read_Batch (0);
         Read_Batch (1);
         Read_Batch (2);
         Check_Phase (1);
         Require (M.Receive (Comms) = Direct, "Track direct report survives Disable");
         Check_Phase (2);
         declare
            Result : constant V.Comms_Result := V.Wait (Request, 1_000);
         begin
            Require
              (V.Status (Result) = V.Success and then V.Report (Result) = Direct,
               "Track direct future survives Disable independently");
         end;
         Require (V.Status (V.Wait (Keep, 1_000)) = V.Success, "Track KeepAlive future");
      end;
      Expect_Refusal (Second);
      Trk.Enable (Channel);
      Send_Both;
      Read_Batch (1);
      TM.Close (Reports);
      declare
         Request : constant V.Comms_Request :=
           V.Submit_Comms_Test (Second, 0, Direct.Command_ID, Direct.Request_ID);
         Result  : constant V.Comms_Result := V.Wait (Request, 1_000);
         Saved   : constant V.Comms_Test_Report := M.Receive (Comms);
      begin
         Trk.Close (Channel);
         AMS.MEL.Close (Session);
         Require (Saved = (16#FFFF_FFFE#, 16#8000_0001#), "owned callback after provider closure");
         Require (M.Receive (Comms) = Direct, "Track typed closure drains common FIFO");
         Require
           (V.Status (Result) = V.Success and then V.Report (Result) = Direct,
            "owned future result after provider closure");
         Require
           (M.Counters (Comms).Events_Received = 6,
            "Track communications counters survive lifecycle");
         begin
            declare
               Extra : constant V.Comms_Test_Report := M.Receive (Comms);
            begin
               raise Program_Error
                 with "stopped Track returned another report" & Extra.Command_ID'Image;
            end;
         exception
            when IR.Stream_Stopped =>
               null;
         end;
      end;
   --  The stopped common receiver and weak views finalize without raising.
   end Track_Lifecycle;

   procedure Instrumentation_Lifecycle (Provider_Path : String) is
      Session         : AMS.MEL.Session :=
        AMS.MEL.Open (Provider_Path, "common-meta-instrumentation-ada");
      Channel         : Inst.Instrumentation_Channel :=
        Inst.Open (Session, Inst.Create_Config (ID, ID, Location));
      View            : V.View := Inst.As_Channel (Channel);
      Second          : constant V.View := Inst.As_Channel (Channel);
      Reports         : IM.Metadata_Channel := IM.Open (Channel, 2);
      Comms           : constant M.Comms_Metadata_Stream := M.Open (View, 4);
      Enabled_Report  : constant Inst.Instrumentation_Report :=
        (16#E123_4567#, 16#89AB_CDEF#, -8_765_432_109, Inst.Debug);
      Disabled_Report : constant Inst.Instrumentation_Report :=
        (16#E123_4568#, 16#89AB_CDEF#, -8_765_432_109, Inst.Debug);
      Enabled_Comms   : constant V.Comms_Test_Report := (16#FFFF_FFFF#, 16#8000_0000#);
      Disabled_Comms  : constant V.Comms_Test_Report := (0, 16#FFFF_FFFF#);
   begin
      Inst.Enable (Channel);
      declare
         Level         : constant Inst.Instrumentation_Request :=
           Inst.Submit (Channel, (Enabled_Report.Command_ID, Inst.Debug));
         Comms_Request : constant V.Comms_Request :=
           V.Submit_Comms_Test (View, 0, 16#FFFF_FFFF#, 16#8000_0000#);
         Keep          : constant V.Return_Request := V.Send_Keep_Alive (View);
      begin
         V.Disable (View);
         Require (IM.Receive (Reports) = Enabled_Report, "owned enable report after Disable");
         Require (IM.Receive (Reports) = Disabled_Report, "report callback during Disable");
         Require (M.Receive (Comms) = Enabled_Comms, "owned enable comms after Disable");
         Require (M.Receive (Comms) = Enabled_Comms, "matching independent comms callback");
         Require (M.Receive (Comms) = Disabled_Comms, "comms callback during Disable");
         declare
            Level_Result : constant Inst.Instrumentation_Result := Inst.Wait (Level, 1_000);
            Comms_Result : constant V.Comms_Result := V.Wait (Comms_Request, 1_000);
            Keep_Result  : constant V.Return_Result := V.Wait (Keep, 1_000);
         begin
            Require
              (Inst.Status (Level_Result) = Inst.Success
               and then Inst.Report (Level_Result)
                        = (16#F123_4567#,
                           Enabled_Report.Size,
                           Enabled_Report.Timestamp_NS,
                           Inst.Debug),
               "typed future independent of metadata");
            Require
              (V.Status (Comms_Result) = V.Success and then V.Report (Comms_Result) = Enabled_Comms,
               "comms future independent of metadata");
            Require
              (V.Status (Keep_Result) = V.Success and then V.Value (Keep_Result) = V.Return_Success,
               "keepalive future independent of metadata");
         end;
      end;
      Require
        (IM.Counters (Reports).Events_Received = 2,
         "future does not emit an instrumentation report");
      Require
        (M.Counters (Comms).Events_Received = 3, "future does not emit a communications report");
      Expect_Refusal (Second);
      IM.Close (Reports);
      Inst.Enable (Channel);
      declare
         Owned : constant V.Comms_Test_Report := M.Receive (Comms, 1_000);
      begin
         Require
           (Owned = Enabled_Comms, "comms still active after report receiver Close and re-enable");
         Inst.Close (Channel);
         V.Close (View);
         AMS.MEL.Close (Session);
         Require (Owned = Enabled_Comms, "owned report after provider closure");
      end;
      declare
         Unexpected : constant V.Comms_Test_Report := M.Receive (Comms);
      begin
         Require (Unexpected /= Enabled_Comms, "no admission after terminal Close");
         raise Program_Error with "expected stopped Instrumentation communications queue";
      end;
   exception
      when IR.Stream_Stopped =>
         Require (not Inst.Is_Open (Channel), "stopped only after typed Close");
   end Instrumentation_Lifecycle;

   procedure Cases (Provider_Path, Scenario : String) is
      Session : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-" & Scenario);
      Health  : IR.Health_Status.Health_Channel :=
        IR.Health_Status.Open (Session, IR.Health_Status.Create_Config (ID, ID, Location));
      View    : V.View := IR.Health_Status.As_Channel (Health);
      Second  : V.View := IR.Health_Status.As_Channel (Health);
      Failed  : constant Boolean :=
        Scenario = "refuse" or Scenario = "fail" or Scenario = "partial" or Scenario = "throw";
   begin
      IR.Health_Status.Enable (Health);
      begin
         declare
            Stream : M.Comms_Metadata_Stream := M.Open (View, 2);
         begin
            Require (not Failed and M.Is_Open (Stream), "registration outcome");
            if Scenario = "sync" then
               IR.Health_Status.Close (Health);
               Require (M.Receive (Stream) = (16#ABCD_EF01#, 16#FEDC_BA98#), "sync after close");
               begin
                  declare
                     Extra : constant V.Comms_Test_Report := M.Receive (Stream);
                  begin
                     raise Program_Error with Extra.Command_ID'Image;
                  end;
               exception
                  when IR.Stream_Stopped =>
                     null;
               end;
            elsif Scenario = "null" then
               Require (M.Counters (Stream).Malformed_Or_Unsupported = 1, "null report");
            elsif Scenario = "overflow" then
               Require (M.Counters (Stream).Events_Dropped_Queue_Full = 4, "drop incoming");
               Require (M.Receive (Stream) = (16#8000_0000#, 16#F000_0000#), "FIFO first");
               Require (M.Receive (Stream) = (16#8000_0001#, 16#F000_0001#), "FIFO second");
            else
               if Scenario = "future-only" then
                  declare
                     Request : V.Comms_Request :=
                       V.Submit_Comms_Test (View, 4, 16#8000_0001#, 16#FFFF_FFFF#);
                     Result  : constant V.Comms_Result := V.Wait (Request, 1_000);
                  begin
                     Require
                       (V.Status (Result) = V.Success
                        and then V.Report (Result) = (16#8000_0001#, 16#FFFF_FFFF#),
                        "future completed without a callback");
                     Require
                       (M.Counters (Stream).Events_Received = 0,
                        "successful future must not manufacture metadata");
                     V.Close (Request);
                  end;
               end if;
               for Timeout in 0 .. 1 loop
                  begin
                     declare
                        Extra : constant V.Comms_Test_Report := M.Receive (Stream, Timeout);
                     begin
                        raise Program_Error with Extra.Command_ID'Image;
                     end;
                  exception
                     when IR.Timeout_Error =>
                        null;
                  end;
               end loop;
            end if;
            M.Close (Stream);
            M.Close (Stream);
         end;
      exception
         when AMS.MEL.Provider_Error =>
            Require (Failed, "unexpected registration failure");
      end;
      begin
         declare
            Retry : M.Comms_Metadata_Stream := M.Open (Second);
         begin
            M.Close (Retry);
            raise Program_Error with "registration retried through second View";
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      V.Close (View);
      V.Close (Second);
      IR.Health_Status.Close (Health);
      AMS.MEL.Close (Session);
   end Cases;

   procedure Zero_Layout_Image (Provider_Path : String) is
      Session    : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-zero");
      Image      : IR.Image_Stream :=
        IR.Open_Image_Control (Session, IR.Create_Image_Control_Config (ID, ID, Location));
      View       : V.View := IR.Image.As_Channel (Image);
      Capability : constant V.Channel_Capability := V.Capabilities (View);
   begin
      Require
        (V.Width (Capability) = 0
         and then V.Height (Capability) = 0
         and then V.Bit_Depth (Capability) = 0,
         "control-only zero layout");
      IR.Start (Image);
      declare
         Stream  : M.Comms_Metadata_Stream := M.Open (View);
         Request : V.Comms_Request := V.Submit_Comms_Test (View, 1, 16#FFFF_FFFF#, 16#8000_0000#);
         Result  : constant V.Comms_Result := V.Wait (Request, 1_000);
      begin
         Require
           (M.Receive (Stream, 1_000) = (16#FFFF_FFFF#, 16#8000_0000#),
            "enabled zero-layout callback");
         Require
           (V.Status (Result) = V.Success
            and then V.Report (Result) = (16#FFFF_FFFF#, 16#8000_0000#),
            "zero-layout future");
         V.Close (Request);
         M.Close (Stream);
      end;
      V.Close (View);
      IR.Close (Image);
      AMS.MEL.Close (Session);
   end Zero_Layout_Image;

   procedure Expect_Refusal (View : V.View) is
   begin
      declare
         Unexpected : M.Comms_Metadata_Stream := M.Open (View);
      begin
         M.Close (Unexpected);
         raise Program_Error with "unexpected common metadata registration";
      end;
   exception
      when AMS.MEL.Provider_Error =>
         null;
   end Expect_Refusal;

   procedure Scheduling_Lifecycle (Provider_Path : String) is
      Session : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-scheduling-lifecycle");
      Channel : Sch.Scheduling_Channel := Sch.Open (Session, Sch.Create_Config (ID, ID, Location));
      View    : V.View := Sch.As_Channel (Channel);
      Second  : V.View := Sch.As_Channel (Channel);
      Stream  : M.Comms_Metadata_Stream := M.Open (View, 4);
      Saved   : V.Comms_Test_Report;
      Enabled : constant V.Comms_Test_Report := (16#FFFF_FFFF#, 16#8000_0000#);
      Direct  : constant V.Comms_Test_Report := (16#8000_0000#, 16#FFFF_FFFF#);
   begin
      Require (M.Is_Open (Stream), "Scheduling metadata owner");
      Expect_Refusal (Second);
      Sch.Enable (Channel);
      V.Disable (View);
      Require (M.Counters (Stream).Events_Received = 2, "Disable preserved counters");
      Require (M.Receive (Stream) = Enabled, "pre-Disable queued report");
      Require (M.Receive (Stream) = (0, 16#FFFF_FFFF#), "callback during Disable");
      declare
         Request : V.Comms_Request :=
           V.Submit_Comms_Test (View, 16#F000_0002#, Direct.Command_ID, Direct.Request_ID);
         Result  : constant V.Comms_Result := V.Wait (Request, 1_000);
      begin
         Require
           (V.Status (Result) = V.Success and then V.Report (Result) = Direct, "Attached future");
         Require (M.Receive (Stream) = Direct, "callback while Attached");
         V.Close (Request);
      end;
      Sch.Enable (Channel);
      Expect_Refusal (Second);
      Require
        (M.Counters (Stream).Events_Received = 4, "continued reception without re-registration");
      Sch.Close (Channel);
      V.Close (View);
      V.Close (Second);
      AMS.MEL.Close (Session);
      Saved := M.Receive (Stream);
      Require (Saved = Enabled, "owned re-enable report after typed and Session Close");
      begin
         declare
            Extra : constant V.Comms_Test_Report := M.Receive (Stream);
         begin
            raise Program_Error with Extra.Command_ID'Image;
         end;
      exception
         when IR.Stream_Stopped =>
            null;
      end;
      M.Close (Stream);
      Require
        (not M.Is_Open (Stream) and then Saved = Enabled, "owned report after receiver Close");
   end Scheduling_Lifecycle;

   procedure Scheduling_Refusal_And_Finalization (Provider_Path : String) is
   begin
      declare
         Session : constant AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-refuse");
         Channel : Sch.Scheduling_Channel :=
           Sch.Open (Session, Sch.Create_Config (ID, ID, Location));
         View    : constant V.View := Sch.As_Channel (Channel);
         Second  : constant V.View := Sch.As_Channel (Channel);
      begin
         Expect_Refusal (View);
         Expect_Refusal (Second);
         Sch.Enable (Channel);
      end;
      declare
         Session : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "common-meta-sync");
         Channel : Sch.Scheduling_Channel :=
           Sch.Open (Session, Sch.Create_Config (ID, ID, Location));
         View    : constant V.View := Sch.As_Channel (Channel);
         Stream  : constant M.Comms_Metadata_Stream := M.Open (View);
      begin
         Sch.Close (Channel);
         AMS.MEL.Close (Session);
         Require
           (M.Receive (Stream) = (16#ABCD_EF01#, 16#FEDC_BA98#),
            "synchronous report before finalization");
      end;
   end Scheduling_Refusal_And_Finalization;

   procedure Run (Provider_Path : String) is
   begin
      Parity (Provider_Path);
      Zero_Layout_Image (Provider_Path);
      Scheduling_Lifecycle (Provider_Path);
      Instrumentation_Lifecycle (Provider_Path);
      Track_Lifecycle (Provider_Path);
      Scheduling_Refusal_And_Finalization (Provider_Path);
      Cases (Provider_Path, "sync");
      Cases (Provider_Path, "refuse");
      Cases (Provider_Path, "fail");
      Cases (Provider_Path, "partial");
      Cases (Provider_Path, "throw");
      Cases (Provider_Path, "null");
      Cases (Provider_Path, "overflow");
      Cases (Provider_Path, "parity");
      Cases (Provider_Path, "future-only");
   end Run;
end AMS_MEL_IR_Comms_Metadata_Tests;
