with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Channel.Metadata;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Scheduling;
with AMS.MEL.IR.Scheduling.Commands;
with AMS.MEL.IR.Scheduling.Metadata;

procedure AMS_MEL_IR_Scheduling_Complete_Example is
   package IR renames AMS.MEL.IR;
   package Channel renames IR.Channel;
   package Comms renames Channel.Metadata;
   package Sch renames IR.Scheduling;
   package Cmd renames Sch.Commands;
   package Meta renames Sch.Metadata;

   use type Channel.Channel_Type;
   use type Channel.Command_Return;
   use type Channel.Comms_Test_Report;
   use type Channel.Outcome;
   use type Cmd.Track_List_Response;
   use type IR.Buffer.Flag_Array;
   use type IR.Counter;
   use type IR.Pixel_Array;
   use type Meta.Track_List_Receipt;

   procedure Check (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Check;

   generic
      type Stream_Type is limited private;
      type Report_Type is private;
      with
        function Receive (Stream : Stream_Type; Timeout_Milliseconds : Natural) return Report_Type;
   procedure Check_Stopped (Stream : Stream_Type);

   procedure Check_Stopped (Stream : Stream_Type) is
   begin
      declare
         Unexpected : constant Report_Type := Receive (Stream, 0);
         pragma Unreferenced (Unexpected);
      begin
         raise Program_Error with "report received after terminal drain";
      end;
   exception
      when IR.Stream_Stopped =>
         null;
   end Check_Stopped;

   procedure Ack_Stopped is new
     Check_Stopped
       (Meta.Execute_Task_Ack_Stream,
        Meta.Execute_Task_Ack,
        Meta.Receive_Execute_Task_Ack);
   procedure Executing_Stopped is new
     Check_Stopped
       (Meta.Task_Executing_Stream,
        Meta.Task_Executing_Report,
        Meta.Receive_Task_Executing);
   procedure Created_Stopped is new
     Check_Stopped
       (Meta.Schedule_Created_Stream,
        Meta.Schedule_Created_Report,
        Meta.Receive_Schedule_Created);
   procedure Update_Stopped is new
     Check_Stopped
       (Meta.Update_Track_List_Stream,
        Meta.Update_Track_List_Response,
        Meta.Receive_Update_Track_List);
   procedure Events_Stopped is new
     Check_Stopped (Meta.Task_Events_Stream, Meta.Task_Event, Meta.Receive_Task_Events);
   procedure Performance_Stopped is new
     Check_Stopped
       (Meta.Scan_Performance_Stream,
        Meta.Scan_Performance_Report,
        Meta.Receive_Scan_Performance);
   procedure Comms_Stopped is new
     Check_Stopped (Comms.Comms_Metadata_Stream, Channel.Comms_Test_Report, Comms.Receive);

   Parent  : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "registration020-scheduling-complete");
   Bytes   : constant IR.Pixel_Array := [1 .. 16 => 16#A5#];
   Wait_MS : constant := 5_000;
begin
   --  Discovery is the public Control-level query, not a Channel capability query.
   declare
      Advertised : constant IR.Discovery.Capability_Vectors.Vector :=
        IR.Discovery.Capabilities (Parent);
      Found      : Boolean := False;
   begin
      for Capability of Advertised loop
         for Index in 1 .. Channel.Channel_Type_Count (Capability) loop
            Found := Found or else Channel.Channel_Type_At (Capability, Index) = Channel.Scheduling;
         end loop;
      end loop;
      Check (Found, "Scheduling not advertised by the mock");
   end;

   declare
      Config      : constant Sch.Scheduling_Config :=
        Sch.Create_Config
          (IR.Create_UCI_ID ([others => 0], "fixture-channel"),
           IR.Create_UCI_ID ([others => 1], "fixture-platform"),
           IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));
      Owner       : Sch.Scheduling_Channel := Sch.Open (Parent, Config);
      View        : Channel.View := Sch.As_Channel (Owner);
      Caps        : constant Channel.Channel_Capability := Sch.Capabilities (Owner);
      Common_Caps : constant Channel.Channel_Capability := Channel.Capabilities (View);
      Buffer      : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, Bytes'Length, -20);
   begin
      Check
        (Channel.Channel_Type_Count (Caps) = 2
         and then Channel.Channel_Type_At (Caps, 1) = Channel.Scheduling
         and then Natural (Channel.Task_Schedule_Depth (Caps)) = 23
         and then Natural (Channel.Task_Schedule_Depth (Common_Caps)) = 23,
         "unexpected owned Scheduling capability");
      IR.Buffer.Write_Storage (Buffer, 0, Bytes);
      IR.Buffer.Set_Flags (Buffer, [IR.Buffer.Host]);
      Channel.Register_Buffer (View, Buffer);

      declare
         Ack            : Meta.Execute_Task_Ack_Stream := Meta.Open_Execute_Task_Ack (Owner, 1);
         Executing      : Meta.Task_Executing_Stream := Meta.Open_Task_Executing (Owner, 2);
         Created        : Meta.Schedule_Created_Stream := Meta.Open_Schedule_Created (Owner, 2);
         Update         : Meta.Update_Track_List_Stream := Meta.Open_Update_Track_List (Owner, 2);
         Events         : Meta.Task_Events_Stream := Meta.Open_Task_Events (Owner, 2);
         Performance    : Meta.Scan_Performance_Stream := Meta.Open_Scan_Performance (Owner, 2);
         Communications : Comms.Comms_Metadata_Stream := Comms.Open (View, 2);
         Commanded_ID   : constant array (Positive range 1 .. 4) of Long_Long_Integer :=
           [17, 16#8000_0027#, 103, 16#f000_0003#];
         Achieved_ID    : constant array (Positive range 1 .. 4) of Long_Long_Integer :=
           [16#f000_0003#, 16#7fff_ffff#, 8001, 123456789];
         Saved          : Meta.Schedule_Created_Report;

         procedure Check_Counts (Received, Ack_Drops : IR.Counter) is
            Expected : constant Meta.Metadata_Counters := (Received, 0, 0);
            use type Meta.Metadata_Counters;
            use type Comms.Metadata_Counters;
         begin
            Check
              (Meta.Execute_Task_Ack_Counters (Ack) = (Received, Ack_Drops, 0)
               and then Meta.Task_Executing_Counters (Executing) = Expected
               and then Meta.Schedule_Created_Counters (Created) = Expected
               and then Meta.Update_Track_List_Counters (Update) = Expected
               and then Meta.Task_Events_Counters (Events) = Expected
               and then Meta.Scan_Performance_Counters (Performance) = Expected
               and then Comms.Counters (Communications) = (Received, 0, 0),
               "independent callback counters changed unexpectedly");
         end Check_Counts;

         procedure Read_Reports (Step : Positive; Read_Ack : Boolean := True) is
            Execution     : constant Meta.Task_Executing_Report :=
              Meta.Receive_Task_Executing (Executing);
            Schedule      : constant Meta.Schedule_Created_Report :=
              Meta.Receive_Schedule_Created (Created);
            Activity      : constant Meta.Activity_Record := Meta.Element (Schedule.Activities, 1);
            Receipt       : constant Meta.Update_Track_List_Response :=
              Meta.Receive_Update_Track_List (Update);
            Event         : constant Meta.Task_Event := Meta.Receive_Task_Events (Events);
            Scan          : constant Meta.Scan_Performance_Report :=
              Meta.Receive_Scan_Performance (Performance);
            Communication : constant Channel.Comms_Test_Report := Comms.Receive (Communications);
         begin
            if Read_Ack then
               declare
                  Acknowledgement : constant Meta.Execute_Task_Ack :=
                    Meta.Receive_Execute_Task_Ack (Ack);
               begin
                  Check
                    (Natural (Acknowledgement.Command_ID) = Step
                     and then Natural (Acknowledgement.Request_ID) = 100 + Step,
                     "acknowledgement order or payload");
               end;
            end if;
            Check
              (Natural (Execution.Command_ID) = Step
               and then Long_Long_Integer (Execution.Activity_ID) = 16#8000_0000#,
               "task executing order or payload");
            Check
              (Natural (Schedule.Command_ID) = Step
               and then Natural (Schedule.Activity_Count) = 7
               and then Meta.Length (Schedule.Activities) = 1
               and then Long_Long_Integer (Activity.Activity_ID) = 16#ffff_ffff#
               and then Long_Long_Integer (Activity.Track_ID) = -2**31,
               "created schedule order or nested activity payload");
            Check
              (Natural (Receipt.Command_ID) = Step
               and then Receipt.Response = Meta.Rejected_Expired,
               "track list metadata order or receipt");
            Check
              (Natural (Event.Scan_Bar) = Step
               and then Natural (Event.Stop_Number) = 200 + Step
               and then Long_Long_Integer (Event.System_Time_NS) = -17,
               "task event order or payload");
            Check
              (Long_Long_Integer (Scan.Commanded.Scan_ID) = Commanded_ID (Step)
               and then Long_Long_Integer (Scan.Achieved.Scan_ID) = Achieved_ID (Step),
               "performance order or commanded/achieved parameters");
            Check
              (Communication = (Channel.Command_ID (Step), Channel.Comms_Request_ID (300 + Step)),
               "communications metadata order or payload");
            Saved := Schedule;
         end Read_Reports;
      begin
         Check_Counts (0, 0);
         Sch.Enable (Owner);
         Check_Counts (1, 0);
         declare
            Keep_Alive          : Channel.Return_Request := Channel.Send_Keep_Alive (View);
            Communications_Test : Channel.Comms_Request :=
              Channel.Submit_Comms_Test (View, 16#f000_0002#, 16#8000_0001#, 16#e000_0003#);
            Abort_Task          : Cmd.Abort_Request :=
              Cmd.Exec_Abort (Owner, (Request_ID => 11, others => <>));
            Stare               : Cmd.Stare_Request :=
              Cmd.Exec_Stare (Owner, (Command_ID => 12, others => <>));
            Scan                : Cmd.Scan_Request :=
              Cmd.Exec_Scan (Owner, (Command_ID => 13, others => <>));
            Track               : Cmd.Track_Request :=
              Cmd.Exec_Track (Owner, (Command_ID => 14, others => <>));
            Prioritized         : Cmd.Track_List_Request :=
              Cmd.Send_Prioritized_Tracks (Owner, (Length => 0, Command_ID => 15, others => <>));
            Pulse               : constant Channel.Return_Result :=
              Channel.Wait (Keep_Alive, Wait_MS);
            Echo                : constant Channel.Comms_Result :=
              Channel.Wait (Communications_Test, Wait_MS);
            Aborted             : constant Cmd.Abort_Result := Cmd.Wait (Abort_Task, Wait_MS);
            Stared              : constant Cmd.Stare_Result := Cmd.Wait (Stare, Wait_MS);
            Scanned             : constant Cmd.Scan_Result := Cmd.Wait (Scan, Wait_MS);
            Tracked             : constant Cmd.Track_Result := Cmd.Wait (Track, Wait_MS);
            Prioritized_Result  : constant Cmd.Track_List_Result := Cmd.Wait (Prioritized, Wait_MS);
         begin
            Check
              (Channel.Status (Pulse) = Channel.Success
               and then Channel.Value (Pulse) = Channel.Return_Success,
               "KeepAlive future");
            Check
              (Channel.Status (Echo) = Channel.Success
               and then Channel.Report (Echo) = (16#8000_0001#, 16#e000_0003#),
               "CommsTest future");
            Check
              (Cmd.Status (Aborted) = Channel.Success
               and then Cmd.Value (Aborted) = Channel.Return_Success,
               "Abort future");
            Check
              (Cmd.Status (Stared) = Channel.Success
               and then Cmd.Value (Stared) = Channel.Return_Success,
               "Stare future");
            Check
              (Cmd.Status (Scanned) = Channel.Success
               and then Cmd.Value (Scanned) = Channel.Return_Success,
               "Scan future");
            Check
              (Cmd.Status (Tracked) = Channel.Success
               and then Cmd.Value (Tracked) = Channel.Return_Success,
               "Track future");
            Check
              (Cmd.Status (Prioritized_Result) = Channel.Success
               and then Cmd.Value (Prioritized_Result) = Cmd.Accepted,
               "track list future");
            Check
              (Cmd.Value (Cmd.Wait (Prioritized, 0)) = Cmd.Accepted, "cached track list future");
            Cmd.Close (Prioritized);
            Cmd.Close (Track);
            Cmd.Close (Scan);
            Cmd.Close (Stare);
            Cmd.Close (Abort_Task);
            Channel.Close (Communications_Test);
            Channel.Close (Keep_Alive);
         end;
         Check_Counts (1, 0); --  Request completion did not add a callback to any stream.
         Channel.Disable (View);
         Check_Counts (2, 1); --  Only the capacity-one Ack queue dropped the incoming report.
         Read_Reports (1);
         Read_Reports (2, Read_Ack => False);
         Channel.Unregister_Buffer (View, Buffer);
         Check
           (IR.Buffer.Read_Storage (Buffer, 0, Bytes'Length) = Bytes
            and then IR.Buffer.Flags (Buffer) = [IR.Buffer.Host],
            "Buffer access not restored");
         IR.Buffer.Close (Buffer);

         Sch.Enable (Owner);
         Check_Counts (3, 1);
         Read_Reports (3);
         Channel.Disable (View);
         Check_Counts (4, 1);
         Sch.Close (Owner);
         AMS.MEL.Close (Parent);
         Read_Reports (4); --  Drain copied events after terminal closure.
         Ack_Stopped (Ack);
         Executing_Stopped (Executing);
         Created_Stopped (Created);
         Update_Stopped (Update);
         Events_Stopped (Events);
         Performance_Stopped (Performance);
         Comms_Stopped (Communications);

         Comms.Close (Communications);
         Meta.Close (Performance);
         Meta.Close (Events);
         Meta.Close (Update);
         Meta.Close (Created);
         Meta.Close (Executing);
         Meta.Close (Ack);
         Channel.Close (View);
         Check
           (Meta.Length (Saved.Activities) = 1
            and then Natural (Saved.Command_ID) = 4
            and then Natural (Channel.Task_Schedule_Depth (Caps)) = 23,
            "owned snapshots did not survive closure");
      end;
   end;
   Ada.Text_IO.Put_Line ("All nineteen Scheduling consumer paths exercised against the mock.");
end AMS_MEL_IR_Scheduling_Complete_Example;
