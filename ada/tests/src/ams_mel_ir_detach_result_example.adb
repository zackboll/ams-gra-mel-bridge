with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.C2;
with AMS.MEL.IR.C2.Common;
with AMS.MEL.IR.C2.Metadata;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Health_Status;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Instrumentation;
with AMS.MEL.IR.Scheduling;
with AMS.MEL.IR.Stacked_Image;
with AMS.MEL.IR.Track;
with Interfaces;

procedure AMS_MEL_IR_Detach_Result_Example is
   package IR renames AMS.MEL.IR;
   package S renames IR.Stacked_Image;
   package C renames IR.Channel;
   package B renames IR.Buffer;
   package K renames IR.C2;
   package H renames IR.Health_Status;
   package I renames IR.Instrumentation;
   package Q renames IR.Scheduling;
   package T renames IR.Track;
   use type IR.Close_Disposition, IR.Detach_State, IR.Detach_Cleanup, IR.Detach_Result;
   use type C.Outcome;
   use type Interfaces.Unsigned_32;

   Provider : constant String := Ada.Command_Line.Argument (1);
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "detach example");
   Config   : constant S.Stacked_Config :=
     S.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));

   procedure Require (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Require;

   procedure Check_Immediate
     (Scenario       : String;
      Code           : Interfaces.Unsigned_32 := 0;
      Threw          : Boolean := False;
      Disable_Failed : Boolean := False)
   is
      use type IR.Detach_Attempt;
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider, Scenario);
      Owner  : S.Stacked_Channel := S.Open (Parent, Config);
      Ticket : IR.Detach_Observation;
      Result : IR.Detach_Result;
      Saved  : IR.Detach_Attempt;
   begin
      if Disable_Failed then
         S.Enable (Owner);
      end if;
      AMS.MEL.Close (Parent);
      S.Close_With_Result (Owner, Result, Ticket);
      Require
        (IR.State (Result.Attempt) = (if Threw then IR.Provider_Exception else IR.Returned)
         and Result.Disable_Failed = Disable_Failed,
         "wrong immediate detach outcome: " & Scenario);
      Require (IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable, "unexpected ticket");
      if not Threw then
         Require (IR.Provider_Return (Result.Attempt) = Code, "detach code changed");
      else
         begin
            raise Program_Error
              with "throw unexpectedly returned" & IR.Provider_Return (Result.Attempt)'Image;
         exception
            when Constraint_Error =>
               null;
         end;
      end if;
      if not Threw and Code = 0 then
         Require
           (not S.Is_Open (Owner)
            and Result.Disposition = IR.Owner_Consumed
            and Result.Cleanup
                = (if Disable_Failed then IR.Cleanup_Failed else IR.Cleanup_Succeeded),
            "successful detach must consume the owner independently of Disable");
      else
         Require
           (S.Is_Open (Owner)
            and Result.Disposition = IR.Owner_Retained
            and Result.Cleanup = IR.Cleanup_Retained,
            "failed detach must retain the owner");
         Saved := Result.Attempt;
         S.Close (Owner); -- The original Close can still explicitly retry the detach.
         Require (Result.Attempt = Saved, "retry changed a previously returned value");
      end if;
      S.Close_With_Result (Owner, Result, Ticket);
      Require
        (Result.Disposition = IR.Owner_Absent
         and IR.State (Result.Attempt) = IR.Not_Attempted
         and Result.Cleanup = IR.Not_Observed,
         "closed owner replayed a detach result");
   end Check_Immediate;

   procedure Check_Deferred (Discard : Boolean) is
      Parent  : AMS.MEL.Session := AMS.MEL.Open (Provider, "stacked-detach056-example");
      Owner   : S.Stacked_Channel := S.Open (Parent, Config);
      Trigger : S.Stacked_Channel := S.Open (Parent, Config);
      View    : C.View := S.As_Channel (Owner);
      Request : C.Return_Request := C.Send_Keep_Alive (View);
      Result  : IR.Detach_Result;
      Saved   : IR.Detach_Result;
   begin
      C.Close (View);
      declare
         Ticket : IR.Detach_Observation;
      begin
         S.Close_With_Result (Owner, Result, Ticket);
         Require
           (not S.Is_Open (Owner)
            and Result.Disposition = IR.Owner_Consumed
            and IR.State (Result.Attempt) = IR.Pending,
            "expected a deferred Close");
         Require
           (IR.Poll (Ticket) = Result and IR.Wait (Ticket, 2) = Result,
            "poll or timeout changed a still-pending attempt");
         AMS.MEL.Close (Parent);
         if not Discard then
            S.Enable (Trigger); -- Synthetic fixture releases the held KeepAlive here.
            Saved := IR.Wait (Ticket, 10_000);
            Require
              (IR.State (Saved.Attempt) = IR.Returned
               and then IR.Provider_Return (Saved.Attempt) = 0,
               "deferred provider detach did not return zero");
            Require
              (Saved.Cleanup = IR.Cleanup_Succeeded and IR.Poll (Ticket) = Saved,
               "terminal observation not stable");
            IR.Close (Ticket);
            Require
              (IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable, "closed ticket not empty");
         end if;
      end; -- Finalization of a pending ticket must not affect cleanup.
      if Discard then
         S.Enable (Trigger);
      end if;
      declare
         Completion : constant C.Return_Result := C.Wait (Request, 10_000);
      begin
         Require (C.Status (Completion) = C.Success, "deferred cleanup failed");
      end;
      C.Close (Request);
      S.Close (Trigger);
      if not Discard then
         Require
           (Saved.Cleanup = IR.Cleanup_Succeeded and IR.State (Result.Attempt) = IR.Pending,
            "owned snapshots lost their original values");
      end if;
   end Check_Deferred;

   procedure Check_Listener_Guard is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider, "stack-listener");
      Owner  : S.Stacked_Channel := S.Open_With_Listener (Parent, Config);
      View   : C.View := S.As_Channel (Owner);
      Buffer : B.Host_Buffer := B.Open (Parent, 32, 1);
      Ticket : IR.Detach_Observation;
      Result : IR.Detach_Result;
   begin
      C.Register_Buffer (View, Buffer);
      S.Close_With_Result (Owner, Result, Ticket);
      Require
        (S.Is_Open (Owner)
         and Result.Disposition = IR.Owner_Rejected
         and IR.State (Result.Attempt) = IR.Not_Attempted
         and Result.Cleanup = IR.Not_Observed,
         "Close must not detach with a registered Buffer");
      C.Unregister_Buffer (View, Buffer);
      B.Close (Buffer);
      C.Close (View);
      S.Close_With_Result (Owner, Result, Ticket);
      Require
        (not S.Is_Open (Owner)
         and then IR.State (Result.Attempt) = IR.Returned
         and then IR.Provider_Return (Result.Attempt) = 0,
         "listener detach did not succeed");
      AMS.MEL.Close (Parent);
   end Check_Listener_Guard;

   --  IRMEL-ADA-056B: the same record and observation for the typed C2 owner.
   C2_Config : constant K.Control_Config :=
     K.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));

   procedure Check_C2_Immediate
     (Scenario       : String;
      Code           : Interfaces.Unsigned_32 := 0;
      Threw          : Boolean := False;
      Disable_Failed : Boolean := False)
   is
      use type IR.Detach_Attempt;
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider, Scenario);
      Owner  : K.Control_Channel := K.Open (Parent, C2_Config);
      Ticket : IR.Detach_Observation;
      Result : IR.Detach_Result;
      Saved  : IR.Detach_Attempt;
   begin
      if Disable_Failed then
         K.Enable (Owner);
      end if;
      AMS.MEL.Close (Parent); -- Parent-first closure.
      K.Close_With_Result (Owner, Result, Ticket);
      Require
        (IR.State (Result.Attempt) = (if Threw then IR.Provider_Exception else IR.Returned)
         and Result.Disable_Failed = Disable_Failed,
         "wrong immediate C2 detach outcome: " & Scenario);
      Require (IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable, "unexpected C2 ticket");
      if not Threw then
         Require (IR.Provider_Return (Result.Attempt) = Code, "C2 detach code changed");
      end if;
      if not Threw and Code = 0 then
         Require
           (not K.Is_Open (Owner)
            and Result.Disposition = IR.Owner_Consumed
            and Result.Cleanup
                = (if Disable_Failed then IR.Cleanup_Failed else IR.Cleanup_Succeeded),
            "successful C2 detach must consume the owner independently of Disable");
      else
         Require
           (K.Is_Open (Owner)
            and Result.Disposition = IR.Owner_Retained
            and Result.Cleanup = IR.Cleanup_Retained,
            "failed C2 detach must retain the owner");
         Saved := Result.Attempt;
         K.Close (Owner); -- The legacy Close can still explicitly retry the detach.
         Require (Result.Attempt = Saved, "C2 retry changed a previously returned value");
      end if;
      K.Close_With_Result (Owner, Result, Ticket);
      Require
        (Result.Disposition = IR.Owner_Absent
         and IR.State (Result.Attempt) = IR.Not_Attempted
         and Result.Cleanup = IR.Not_Observed,
         "closed C2 owner replayed a detach result");
   end Check_C2_Immediate;

   procedure Check_C2_Deferred (Discard : Boolean) is
      use type K.Outcome;
      Parent   : AMS.MEL.Session := AMS.MEL.Open (Provider, "c2-detach056b-example");
      Owner    : K.Control_Channel := K.Open (Parent, C2_Config);
      Trigger  : K.Control_Channel := K.Open (Parent, C2_Config);
      Metadata : K.Metadata.Metadata_Stream := K.Metadata.Open (Owner);
      Request  : K.Return_Request := K.Common.Send_Keep_Alive (Owner);
      Result   : IR.Detach_Result;
      Saved    : IR.Detach_Result;
   begin
      declare
         Ticket : IR.Detach_Observation;
      begin
         K.Close_With_Result (Owner, Result, Ticket);
         Require
           (not K.Is_Open (Owner)
            and Result.Disposition = IR.Owner_Consumed
            and IR.State (Result.Attempt) = IR.Pending,
            "expected a deferred C2 Close");
         Require
           (IR.Poll (Ticket) = Result and IR.Wait (Ticket, 2) = Result,
            "poll or timeout changed a still-pending C2 attempt");
         AMS.MEL.Close (Parent);
         if not Discard then
            K.Enable (Trigger); -- Synthetic fixture releases the held KeepAlive here.
            Saved := IR.Wait (Ticket, 10_000);
            Require
              (IR.State (Saved.Attempt) = IR.Returned
               and then IR.Provider_Return (Saved.Attempt) = 0,
               "deferred C2 provider detach did not return zero");
            Require
              (Saved.Cleanup = IR.Cleanup_Succeeded and IR.Poll (Ticket) = Saved,
               "terminal C2 observation not stable");
            IR.Close (Ticket);
            Require
              (IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable, "closed C2 ticket not empty");
         end if;
      end; -- Finalization of a pending ticket must not affect cleanup.
      if Discard then
         K.Enable (Trigger);
      end if;
      Require (K.Status (K.Wait (Request, 10_000)) = K.Success, "deferred C2 cleanup failed");
      K.Close (Request);
      begin
         declare
            Ignored : constant K.Metadata.Metadata_Event := K.Metadata.Receive (Metadata, 10_000);
         begin
            raise Program_Error with "metadata survived C2 teardown";
         end;
      exception
         when IR.Stream_Stopped =>
            null; -- The existing receiver stops with the channel, as before.
      end;
      K.Metadata.Close (Metadata);
      K.Close (Trigger);
      if not Discard then
         Require
           (Saved.Cleanup = IR.Cleanup_Succeeded and IR.State (Result.Attempt) = IR.Pending,
            "owned C2 snapshots lost their original values");
      end if;
   end Check_C2_Deferred;

   Health_Config : constant H.Health_Config :=
     H.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));

   procedure Check_Health_Immediate is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider, "health-detach056c-return-max");
      Owner  : H.Health_Channel := H.Open (Parent, Health_Config);
      Ticket : IR.Detach_Observation;
      First  : IR.Detach_Result;
      Retry  : IR.Detach_Result;
   begin
      AMS.MEL.Close (Parent);
      H.Close_With_Result (Owner, First, Ticket);
      Require
        (H.Is_Open (Owner)
         and First.Disposition = IR.Owner_Retained
         and First.Cleanup = IR.Cleanup_Retained
         and IR.State (First.Attempt) = IR.Returned
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last,
         "Health lost the refused detach result");
      H.Close_With_Result (Owner, Retry, Ticket);
      Require
        (not H.Is_Open (Owner)
         and Retry.Disposition = IR.Owner_Consumed
         and Retry.Cleanup = IR.Cleanup_Succeeded
         and IR.Provider_Return (Retry.Attempt) = 0
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last
         and IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable,
         "Health retry did not report an independent result");
   end Check_Health_Immediate;

   procedure Check_Health_Deferred (Discard : Boolean) is
      Parent  : AMS.MEL.Session := AMS.MEL.Open (Provider, "health-detach056c-example");
      Owner   : H.Health_Channel := H.Open (Parent, Health_Config);
      Trigger : H.Health_Channel := H.Open (Parent, Health_Config);
      View    : C.View := H.As_Channel (Owner);
      Request : C.Return_Request := C.Send_Keep_Alive (View);
      First   : IR.Detach_Result;
   begin
      C.Close (View);
      declare
         Ticket : IR.Detach_Observation;
      begin
         H.Close_With_Result (Owner, First, Ticket);
         Require
           (not H.Is_Open (Owner)
            and First.Disposition = IR.Owner_Consumed
            and IR.State (First.Attempt) = IR.Pending
            and IR.Wait (Ticket, 1) = First,
            "Health did not defer behind its admitted KeepAlive");
         if not Discard then
            H.Enable (Trigger); -- Releases the held request in the mock provider.
            declare
               Last : constant IR.Detach_Result := IR.Wait (Ticket, 10_000);
            begin
               Require
                 (Last.Cleanup = IR.Cleanup_Succeeded
                  and IR.State (Last.Attempt) = IR.Returned
                  and IR.Provider_Return (Last.Attempt) = 0
                  and IR.State (First.Attempt) = IR.Pending,
                  "Health deferred result did not become terminal");
            end;
         end if;
      end; -- Finalizing the ticket does not cancel the held request.
      if Discard then
         H.Enable (Trigger);
      end if;
      Require (C.Status (C.Wait (Request, 10_000)) = C.Success, "Health request was not completed");
      C.Close (Request);
      AMS.MEL.Close (Parent);
   -- Trigger is still enabled; scope exit exercises Health's legacy finalizer.
   end Check_Health_Deferred;

   Instrumentation_Config : constant I.Instrumentation_Config :=
     I.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));

   procedure Check_Instrumentation_Immediate is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider, "instr-detach056d-return-max");
      Owner  : I.Instrumentation_Channel := I.Open (Parent, Instrumentation_Config);
      Ticket : IR.Detach_Observation;
      First  : IR.Detach_Result;
      Last   : IR.Detach_Result;
   begin
      AMS.MEL.Close (Parent);
      I.Close_With_Result (Owner, First, Ticket);
      Require
        (I.Is_Open (Owner)
         and First.Disposition = IR.Owner_Retained
         and First.Cleanup = IR.Cleanup_Retained
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last,
         "Instrumentation lost the refused detach result");
      I.Close_With_Result (Owner, Last, Ticket);
      Require
        (not I.Is_Open (Owner)
         and Last.Disposition = IR.Owner_Consumed
         and Last.Cleanup = IR.Cleanup_Succeeded
         and IR.Provider_Return (Last.Attempt) = 0
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last
         and IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable,
         "Instrumentation retry did not report an independent result");
   end Check_Instrumentation_Immediate;

   procedure Check_Instrumentation_Deferred (Discard : Boolean) is
      Parent  : AMS.MEL.Session := AMS.MEL.Open (Provider, "instr-detach056d-example");
      Owner   : I.Instrumentation_Channel := I.Open (Parent, Instrumentation_Config);
      Trigger : I.Instrumentation_Channel := I.Open (Parent, Instrumentation_Config);
      View    : C.View := I.As_Channel (Owner);
      Request : C.Return_Request := C.Send_Keep_Alive (View);
      First   : IR.Detach_Result;
   begin
      C.Close (View);
      declare
         Ticket : IR.Detach_Observation;
      begin
         I.Close_With_Result (Owner, First, Ticket);
         Require
           (not I.Is_Open (Owner)
            and First.Disposition = IR.Owner_Consumed
            and IR.State (First.Attempt) = IR.Pending
            and IR.Wait (Ticket, 1) = First,
            "Instrumentation did not defer behind its admitted KeepAlive");
         if not Discard then
            I.Enable (Trigger);
            declare
               Last : constant IR.Detach_Result := IR.Wait (Ticket, 10_000);
            begin
               Require
                 (Last.Cleanup = IR.Cleanup_Succeeded
                  and IR.State (Last.Attempt) = IR.Returned
                  and IR.Provider_Return (Last.Attempt) = 0
                  and IR.State (First.Attempt) = IR.Pending,
                  "Instrumentation deferred detach did not become terminal");
            end;
         end if;
      end; -- Observation finalization does not cancel the held work.
      if Discard then
         I.Enable (Trigger);
      end if;
      Require
        (C.Status (C.Wait (Request, 10_000)) = C.Success,
         "Instrumentation KeepAlive did not complete");
      C.Close (Request);
      AMS.MEL.Close (Parent);
   --  Trigger exercises the unchanged legacy finalizer after parent-first Close.
   end Check_Instrumentation_Deferred;

   Scheduling_Config : constant Q.Scheduling_Config :=
     Q.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));

   procedure Check_Scheduling_Immediate is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider, "sched-detach056e-return-max");
      Owner  : Q.Scheduling_Channel := Q.Open (Parent, Scheduling_Config);
      Ticket : IR.Detach_Observation;
      First  : IR.Detach_Result;
      Retry  : IR.Detach_Result;
   begin
      AMS.MEL.Close (Parent);
      Q.Close_With_Result (Owner, First, Ticket);
      Require
        (Q.Is_Open (Owner)
         and First.Disposition = IR.Owner_Retained
         and First.Cleanup = IR.Cleanup_Retained
         and IR.State (First.Attempt) = IR.Returned
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last
         and IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable,
         "Scheduling detach refusal did not preserve the exact Return and owner");
      Q.Close_With_Result (Owner, Retry, Ticket);
      Require
        (not Q.Is_Open (Owner)
         and Retry.Disposition = IR.Owner_Consumed
         and Retry.Cleanup = IR.Cleanup_Succeeded
         and IR.Provider_Return (Retry.Attempt) = 0
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last,
         "Scheduling retry did not report an independent result");
   end Check_Scheduling_Immediate;

   procedure Check_Scheduling_Deferred (Discard : Boolean) is
      Parent  : AMS.MEL.Session := AMS.MEL.Open (Provider, "sched-detach056e-example");
      Owner   : Q.Scheduling_Channel := Q.Open (Parent, Scheduling_Config);
      Trigger : Q.Scheduling_Channel := Q.Open (Parent, Scheduling_Config);
      View    : C.View := Q.As_Channel (Owner);
      Request : C.Return_Request := C.Send_Keep_Alive (View);
      First   : IR.Detach_Result;
   begin
      C.Close (View);
      declare
         Ticket : IR.Detach_Observation;
      begin
         Q.Close_With_Result (Owner, First, Ticket);
         Require
           (not Q.Is_Open (Owner)
            and First.Disposition = IR.Owner_Consumed
            and IR.State (First.Attempt) = IR.Pending
            and IR.Wait (Ticket, 1) = First,
            "Scheduling did not defer behind its admitted KeepAlive");
         if not Discard then
            Q.Enable (Trigger);
            declare
               Last : constant IR.Detach_Result := IR.Wait (Ticket, 10_000);
            begin
               Require
                 (Last.Cleanup = IR.Cleanup_Succeeded
                  and IR.State (Last.Attempt) = IR.Returned
                  and IR.Provider_Return (Last.Attempt) = 0
                  and IR.State (First.Attempt) = IR.Pending,
                  "Scheduling deferred detach did not become terminal");
            end;
         end if;
      end; -- Finalizing a pending observation must not cancel the held KeepAlive.
      if Discard then
         Q.Enable (Trigger);
      end if;
      Require
        (C.Status (C.Wait (Request, 10_000)) = C.Success, "Scheduling KeepAlive did not complete");
      C.Close (Request);
      AMS.MEL.Close (Parent);
   --  Trigger exercises the unchanged legacy finalizer after parent-first Close.
   end Check_Scheduling_Deferred;

   Track_Config : constant T.Track_Config :=
     T.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));

   procedure Check_Track_Immediate is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider, "track-detach056f-return-max");
      Owner  : T.Track_Channel := T.Open (Parent, Track_Config);
      Ticket : IR.Detach_Observation;
      First  : IR.Detach_Result;
      Retry  : IR.Detach_Result;
   begin
      T.Enable (Owner);
      AMS.MEL.Close (Parent);
      T.Close_With_Result (Owner, First, Ticket);
      Require
        (T.Is_Open (Owner)
         and First.Disposition = IR.Owner_Retained
         and First.Cleanup = IR.Cleanup_Retained
         and IR.State (First.Attempt) = IR.Returned
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last
         and IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable,
         "Track detach refusal did not preserve the exact Return and owner");
      T.Close_With_Result (Owner, Retry, Ticket);
      Require
        (not T.Is_Open (Owner)
         and Retry.Disposition = IR.Owner_Consumed
         and Retry.Cleanup = IR.Cleanup_Succeeded
         and IR.Provider_Return (Retry.Attempt) = 0
         and IR.Provider_Return (First.Attempt) = Interfaces.Unsigned_32'Last,
         "Track retry did not leave the original result readable");
   end Check_Track_Immediate;

   procedure Check_Track_Deferred is
      Parent  : AMS.MEL.Session := AMS.MEL.Open (Provider, "track-detach056f-example");
      Trigger : T.Track_Channel := T.Open (Parent, Track_Config);
      Owner   : T.Track_Channel := T.Open (Parent, Track_Config);
      View    : C.View := T.As_Channel (Owner);
      Request : C.Return_Request := C.Send_Keep_Alive (View);
      Ticket  : IR.Detach_Observation;
      First   : IR.Detach_Result;
   begin
      C.Close (View);
      T.Close_With_Result (Owner, First, Ticket);
      Require
        (not T.Is_Open (Owner)
         and First.Disposition = IR.Owner_Consumed
         and IR.State (First.Attempt) = IR.Pending
         and IR.Poll (Ticket) = First,
         "Track did not defer behind its admitted KeepAlive");
      --  The example mock releases the held KeepAlive when Trigger is enabled.
      T.Enable (Trigger);
      declare
         Last : constant IR.Detach_Result := IR.Wait (Ticket, 10_000);
      begin
         Require
           (Last.Disposition = IR.Owner_Consumed
            and Last.Cleanup = IR.Cleanup_Succeeded
            and IR.Provider_Return (Last.Attempt) = 0
            and IR.State (First.Attempt) = IR.Pending,
            "Track observation did not outlive the consumed owner");
      end;
      Require (C.Status (C.Wait (Request, 10_000)) = C.Success, "Track KeepAlive did not complete");
      C.Close (Request);
      AMS.MEL.Close (Parent);
   end Check_Track_Deferred;

   procedure Check_Image is
      package Image renames IR.Image;
      use type Image.Release_Kind;
      Location : constant IR.Component_Location :=
        IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
      Parent   : AMS.MEL.Session := AMS.MEL.Open (Provider, "release053-frame-deferred");
      Control  : IR.Image_Stream :=
        IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
      Stream   : IR.Image_Stream :=
        IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 2, 64, 2));
      Ticket   : IR.Detach_Observation;
      Result   : IR.Detach_Result;
   begin
      IR.Close_With_Result (Control, Result, Ticket);
      Require
        (Result.Disposition = IR.Owner_Consumed
         and Result.Cleanup = IR.Cleanup_Succeeded
         and IR.Provider_Return (Result.Attempt) = 0
         and IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable,
         "Image control-only detach was not immediate");
      IR.Start (Stream);
      declare
         Frame   : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
         Release : Image.Release_Result;
      begin
         IR.Stop (Stream);
         IR.Close_With_Result (Stream, Result, Ticket);
         Require
           (Result.Disposition = IR.Owner_Consumed
            and IR.State (Result.Attempt) = IR.Pending
            and IR.Wait (Ticket, 1) = Result
            and Image.Payload_Byte_Count (Frame) > 0,
            "Image Close did not inherit Stop's cleanup behind the lease");
         Image.Close_With_Result (Frame, Release);
         Require (Image.Outcome (Release) = Image.Released, "Image lease Buffer release failed");
         declare
            Last : constant IR.Detach_Result := IR.Wait (Ticket, 10_000);
         begin
            Require
              (Last.Disposition = IR.Owner_Consumed
               and Last.Cleanup = IR.Cleanup_Succeeded
               and IR.Provider_Return (Last.Attempt) = 0,
               "Image lease completion did not publish detach independently");
         end;
      end;
      IR.Close (Ticket);
      AMS.MEL.Close (Parent);
   end Check_Image;
begin
   Check_Immediate ("stacked-basic");
   Check_Immediate ("stacked-disable-fail", Disable_Failed => True);
   Check_Immediate ("stacked-detach056-return-bad-pointer", 1);
   Check_Immediate ("stacked-detach-fail", 2);
   Check_Immediate ("stacked-detach056-return-not-supported", 3);
   Check_Immediate ("stacked-detach056-return-not-implemented", 4);
   Check_Immediate ("stacked-detach056-return-unknown", Interfaces.Unsigned_32'Last);
   Check_Immediate ("stacked-detach-throw", Threw => True);
   Check_Listener_Guard;
   Check_Deferred (Discard => False);
   Check_Deferred (Discard => True);
   Check_C2_Immediate ("c2-detach056b-basic");
   Check_C2_Immediate ("c2-disable-fail", Disable_Failed => True);
   Check_C2_Immediate ("c2-detach056b-return-bad-pointer", 1);
   Check_C2_Immediate ("c2-detach-fail", 2);
   Check_C2_Immediate ("c2-detach056b-return-not-supported", 3);
   Check_C2_Immediate ("c2-detach056b-return-not-implemented", 4);
   Check_C2_Immediate ("c2-detach056b-return-unknown", Interfaces.Unsigned_32'Last);
   Check_C2_Immediate ("c2-detach056b-throw", Threw => True);
   Check_C2_Deferred (Discard => False);
   Check_C2_Deferred (Discard => True);
   Check_Health_Immediate;
   Check_Health_Deferred (Discard => False);
   Check_Health_Deferred (Discard => True);
   Check_Instrumentation_Immediate;
   Check_Instrumentation_Deferred (Discard => False);
   Check_Instrumentation_Deferred (Discard => True);
   Check_Scheduling_Immediate;
   Check_Scheduling_Deferred (Discard => False);
   Check_Scheduling_Deferred (Discard => True);
   Check_Track_Immediate;
   Check_Track_Deferred;
   Check_Image;
   Require (AMS.MEL.Shutdown (10_000), "fixture did not shut down");
   Ada.Text_IO.Put_Line
     ("Observed immediate and deferred detach outcomes for all seven IR channel families.");
end AMS_MEL_IR_Detach_Result_Example;
