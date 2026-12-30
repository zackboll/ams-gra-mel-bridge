with Ada.Command_Line;
with Ada.Exceptions;
with Ada.Text_IO;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Stacked_Image;
with Interfaces;

procedure AMS_MEL_IR_Stacked_Release_Example is
   package IR renames AMS.MEL.IR;
   package S renames IR.Stacked_Image;
   package B renames IR.Buffer;
   package C renames IR.Channel;
   package I renames IR.Image;
   use type Interfaces.Unsigned_32;
   use type Interfaces.Unsigned_64;
   use type I.Release_Kind;
   use type I.Release_Return_Code;
   use type S.Automatic_Release_Reason;
   use type C.Command_Return;
   use type C.Outcome;

   ID     : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "stack release example");
   Config : constant S.Stacked_Config :=
     S.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", ""));
   Parent : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "stack-listener:observe-overflow");

   procedure Require (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Require;

   procedure Check_Saturation_Recovery is
      Session  : AMS.MEL.Session :=
        AMS.MEL.Open (Ada.Command_Line.Argument (1), "stack-listener:interop");
      Stack    : S.Stacked_Channel := S.Open_With_Listener (Session, Config, 2);
      View     : C.View := S.As_Channel (Stack);
      First    : B.Host_Buffer := B.Open (Session, 32, 40);
      Second   : B.Host_Buffer := B.Open (Session, 32, 7);
      Third    : B.Host_Buffer := B.Open (Session, 32, 90);
      Observer : S.Release_Observer := S.Observe_Automatic_Releases (Stack, 8);
      Saved    : S.Stack_Header;
      Event    : S.Automatic_Release_Event;
      Found    : Boolean;
      Lost     : Interfaces.Unsigned_64;

      procedure Check_Release (Reason : S.Automatic_Release_Reason) is
      begin
         S.Poll (Observer, Event, Found, Lost);
         Require
           (Found
            and then Lost = 0
            and then S.Reason (Event) = Reason
            and then S.Release_Attempted (Event)
            and then S.Outcome (S.Result (Event)) = I.Released
            and then S.Has_Provider_Return (S.Result (Event))
            and then S.Provider_Return (S.Result (Event)) = 0,
            "saturated stack release observation");
      end Check_Release;
   begin
      C.Register_Buffer (View, First);
      C.Register_Buffer (View, Second);
      C.Register_Buffer (View, Third);
      --  This fixture delivers three stacks from Enable; only two fit.
      S.Enable (Stack);
      Saved := S.Receive_Header (Stack);
      Require
        (Saved.Stack_ID = 1 and then S.Receive_Header (Stack).Stack_ID = 2, "first FIFO batch");
      --  The mock's keep-alive drives another batch without Disable or Enable.
      declare
         Request : C.Return_Request := C.Send_Keep_Alive (View);
         Result  : constant C.Return_Result := C.Wait (Request, 1_000);
      begin
         Require
           (C.Status (Result) = C.Success and then C.Value (Result) = C.Return_Success,
            "continued delivery");
         C.Close (Request);
      end;
      Require
        (S.Receive_Header (Stack).Stack_ID = 4 and then S.Receive_Header (Stack).Stack_ID = 5,
         "recovered FIFO batch");
      C.Disable (View);
      C.Unregister_Buffer (View, First);
      C.Unregister_Buffer (View, Second);
      C.Unregister_Buffer (View, Third);
      B.Close (First);
      B.Close (Second);
      B.Close (Third);
      C.Close (View);
      S.Close (Stack);
      AMS.MEL.Close (Session);
      for Batch in 1 .. 2 loop
         Check_Release (S.Header_Accepted);
         Check_Release (S.Header_Accepted);
         Check_Release (S.Header_Queue_Full);
      end loop;
      Check_Release (S.Inactive_Or_Mismatched);
      S.Poll (Observer, Event, Found, Lost);
      Require
        (not Found and then Lost = 0 and then Saved.Stack_ID = 1, "copied results after close");
      S.Close (Observer);
   end Check_Saturation_Recovery;
begin
   Check_Saturation_Recovery;
   declare
      Control : S.Stacked_Channel := S.Open (Parent, Config);
   begin
      begin
         declare
            Unexpected : S.Release_Observer := S.Observe_Automatic_Releases (Control, 3);
         begin
            S.Close (Unexpected);
            raise Program_Error with "observer opened on listener-free channel";
         end;
      exception
         when E : AMS.MEL.Provider_Error =>
            Require
              (Ada.Exceptions.Exception_Message (E)
               = "Stacked release observation requires a stack listener",
               "listener-free diagnostic");
      end;
      S.Close (Control);
   end;

   declare
      Stack : S.Stacked_Channel := S.Open_With_Listener (Parent, Config, 1);
      View  : C.View := S.As_Channel (Stack);
      Host  : B.Host_Buffer := B.Open (Parent, 32, 57);
   begin
      --  Finalization frees a subscription without closing the stack listener.
      declare
         Temporary : constant S.Release_Observer := S.Observe_Automatic_Releases (Stack, 1);
         Event     : S.Automatic_Release_Event;
         Found     : Boolean;
         Lost      : Interfaces.Unsigned_64;
      begin
         S.Poll (Temporary, Event, Found, Lost);
         Require (not Found and then Lost = 0, "new observer starts empty");
      end;
      declare
         Observer : S.Release_Observer := S.Observe_Automatic_Releases (Stack, 3);
         Event    : S.Automatic_Release_Event;
         Found    : Boolean;
         Lost     : Interfaces.Unsigned_64;

         procedure Check_Release (Reason : S.Automatic_Release_Reason) is
         begin
            S.Poll (Observer, Event, Found, Lost);
            Require
              (Found
               and then Lost = 0
               and then S.Reason (Event) = Reason
               and then S.Release_Attempted (Event)
               and then S.Outcome (S.Result (Event)) = I.Released
               and then S.Has_Provider_Return (S.Result (Event))
               and then S.Provider_Return (S.Result (Event)) = 0,
               "header delivery and release have separate outcomes");
         end Check_Release;
      begin
         C.Register_Buffer (View, Host);
         S.Enable (Stack);
         declare
            Header : constant S.Stack_Header := S.Receive_Header (Stack);
         begin
            Require (Header.Stack_ID = 57, "copied header");
         end;
         C.Disable (View);
         C.Unregister_Buffer (View, Host);
         B.Close (Host);
         C.Close (View);
         S.Close (Stack);
         AMS.MEL.Close (Parent);
         Require (AMS.MEL.Shutdown (10_000), "observer must not retain the provider");

         S.Poll (Observer, Event, Found, Lost);
         Require
           (Found
            and then S.Reason (Event) = S.Null_Buffer
            and then not S.Release_Attempted (Event)
            and then S.Outcome (S.Result (Event)) = I.No_Operation
            and then not S.Has_Provider_Return (S.Result (Event)),
            "null is a no-attempt result");
         Check_Release (S.Header_Accepted);
         Check_Release (S.Header_Queue_Full);
         S.Poll (Observer, Event, Found, Lost);
         Require (not Found and then Lost = 0, "all copied records drained");
         S.Close (Observer);
         S.Close (Observer);
      end;
   end;
   Ada.Text_IO.Put_Line ("PASS: StackedImage release observations outlive provider shutdown");
end AMS_MEL_IR_Stacked_Release_Example;
