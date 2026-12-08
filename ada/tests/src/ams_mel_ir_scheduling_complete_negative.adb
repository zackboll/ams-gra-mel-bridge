with Ada.Command_Line;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Scheduling;
with AMS.MEL.IR.Scheduling.Commands;
with AMS.MEL.IR.Scheduling.Metadata;

procedure AMS_MEL_IR_Scheduling_Complete_Negative is
   package IR renames AMS.MEL.IR;
   package Channel renames IR.Channel;
   package Sch renames IR.Scheduling;
   package Cmd renames Sch.Commands;
   package Meta renames Sch.Metadata;
   use type Channel.Outcome;
   use type Channel.Command_Return;
   use type IR.Counter;
   use type IR.Pixel_Array;

   Path   : constant String := Ada.Command_Line.Argument (1);
   ID     : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "negative-fixture");
   Config : constant Sch.Scheduling_Config :=
     Sch.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));

   procedure Lifecycle is
      Parent     : AMS.MEL.Session := AMS.MEL.Open (Path, "registration020-scheduling-complete");
      Owner      : Sch.Scheduling_Channel := Sch.Open (Parent, Config);
      View       : Channel.View := Sch.As_Channel (Owner);
      Registered : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      Spare      : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      Ack        : Meta.Execute_Task_Ack_Stream := Meta.Open_Execute_Task_Ack (Owner, 4);
      Caps       : constant Channel.Channel_Capability := Channel.Capabilities (View);
      Bytes      : constant IR.Pixel_Array := [1 .. 16 => 16#5A#];
      Saved      : Meta.Execute_Task_Ack;

      procedure Reject_Abort is
      begin
         declare
            Unexpected : Cmd.Abort_Request := Cmd.Exec_Abort (Owner, (others => <>));
         begin
            Cmd.Close (Unexpected);
         end;
         raise Program_Error with "typed command admitted while Attached";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end Reject_Abort;

      procedure Reject_Capabilities is
      begin
         declare
            Unexpected : constant Channel.Channel_Capability := Channel.Capabilities (View);
            pragma Unreferenced (Unexpected);
         begin
            raise Program_Error with "closed or expired view admitted a capability query";
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end Reject_Capabilities;
   begin
      Reject_Abort;
      begin
         declare
            Duplicate : Meta.Execute_Task_Ack_Stream := Meta.Open_Execute_Task_Ack (Owner, 4);
         begin
            Meta.Close (Duplicate);
            raise Program_Error with "duplicate metadata registration admitted";
         end;
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      IR.Buffer.Write_Storage (Registered, 0, Bytes);
      Channel.Register_Buffer (View, Registered);
      begin
         IR.Buffer.Write_Storage (Registered, 0, [1 => 0]);
         raise Program_Error with "registered Buffer writable";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;

      Sch.Enable (Owner);
      begin
         Channel.Register_Buffer (View, Spare);
         raise Program_Error with "Buffer registration admitted while Enabled";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      begin
         Channel.Unregister_Buffer (View, Registered);
         raise Program_Error with "Buffer unregister admitted while Enabled";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      begin
         Sch.Close (Owner);
         raise Program_Error with "Close bypassed the Buffer obligation";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      if not Sch.Is_Open (Owner) then
         raise Program_Error with "refused Close consumed the typed owner";
      end if;

      Channel.Disable (View);
      Channel.Disable (View);
      if Meta.Execute_Task_Ack_Counters (Ack).Events_Received /= 2 then
         raise Program_Error with "Disable stopped callbacks or repeated provider dispatch";
      end if;
      for Step in 1 .. 2 loop
         Saved := Meta.Receive_Execute_Task_Ack (Ack);
         if Natural (Saved.Command_ID) /= Step then
            raise Program_Error with "refused Close or Disable lost queued metadata";
         end if;
      end loop;
      Reject_Abort;
      Channel.Unregister_Buffer (View, Registered);
      if IR.Buffer.Read_Storage (Registered, 0, 16) /= Bytes then
         raise Program_Error with "unregister did not restore the original bytes";
      end if;
      IR.Buffer.Close (Registered);
      IR.Buffer.Close (Spare);

      Sch.Enable (Owner);
      declare
         Request : Cmd.Abort_Request := Cmd.Exec_Abort (Owner, (others => <>));
         Result  : constant Cmd.Abort_Result := Cmd.Wait (Request, 5_000);
      begin
         if Cmd.Status (Result) /= Channel.Success
           or else Cmd.Value (Result) /= Channel.Return_Success
         then
            raise Program_Error with "typed command not usable after re-enable";
         end if;
         Cmd.Close (Request);
      end;
      Channel.Disable (View);
      Sch.Close (Owner);
      AMS.MEL.Close (Parent);
      Reject_Capabilities;
      Channel.Close (View);
      Reject_Capabilities;
      Meta.Close (Ack);
      if Natural (Saved.Request_ID) /= 102
        or else Natural (Channel.Task_Schedule_Depth (Caps)) /= 23
      then
         raise Program_Error with "retained owned snapshots changed after provider closure";
      end if;
   end Lifecycle;

   procedure Optional_Refusal is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "sched-performance-not-supported");
      Owner  : Sch.Scheduling_Channel := Sch.Open (Parent, Config);
      View   : Channel.View := Sch.As_Channel (Owner);
   begin
      begin
         declare
            Unexpected : Meta.Scan_Performance_Stream := Meta.Open_Scan_Performance (Owner, 2);
         begin
            Meta.Close (Unexpected);
            raise Program_Error with "optional provider refusal not surfaced";
         end;
      exception
         when Meta.Not_Supported =>
            null;
      end;
      --  This provider supports TaskEvents and the common KeepAlive request.
      declare
         Events : Meta.Task_Events_Stream := Meta.Open_Task_Events (Owner, 2);
      begin
         Sch.Enable (Owner);
         declare
            Request : Channel.Return_Request := Channel.Send_Keep_Alive (View);
            Result  : constant Channel.Return_Result := Channel.Wait (Request, 5_000);
         begin
            if Channel.Status (Result) /= Channel.Success
              or else Channel.Value (Result) /= Channel.Return_Success
            then
               raise Program_Error with "optional registration refusal affected KeepAlive";
            end if;
            Channel.Close (Request);
         end;
         Channel.Disable (View);
         Sch.Close (Owner);
         Meta.Close (Events);
      end;
      Channel.Close (View);
      AMS.MEL.Close (Parent);
   end Optional_Refusal;
begin
   Lifecycle;
   Optional_Refusal;
end AMS_MEL_IR_Scheduling_Complete_Negative;
