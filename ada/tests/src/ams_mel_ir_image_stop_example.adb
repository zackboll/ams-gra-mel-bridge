with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Image;
with Interfaces;

procedure AMS_MEL_IR_Image_Stop_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   use type IR.Close_Disposition,
            IR.Detach_State,
            IR.Detach_Cleanup,
            IR.Detach_Result,
            IR.Detach_Attempt;
   use type Interfaces.Unsigned_32;

   Provider : constant String := Ada.Command_Line.Argument (1);
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "typed stop");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");

   procedure Require (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Require;

   procedure Immediate (Scenario : String; Kind : IR.Detach_State; Code : Interfaces.Unsigned_32) is
      Parent                    : AMS.MEL.Session := AMS.MEL.Open (Provider, Scenario);
      Stream                    : IR.Image_Stream :=
        IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
      Ticket                    : IR.Detach_Observation;
      Stop_Result, Close_Result : IR.Detach_Result;
      Successful                : constant Boolean := Kind = IR.Returned and Code = 0;
   begin
      AMS.MEL.Close (Parent);
      IR.Stop_With_Result (Stream, Stop_Result, Ticket);
      Require
        (IR.Is_Open (Stream)
         and Stop_Result.Disposition = IR.Owner_Retained
         and IR.State (Stop_Result.Attempt) = Kind
         and not Stop_Result.Disable_Failed
         and Stop_Result.Cleanup
             = (if Successful then IR.Cleanup_Succeeded else IR.Cleanup_Retained)
         and IR.State (IR.Poll (Ticket).Attempt) = IR.Unavailable,
         "unexpected immediate Image Stop outcome");
      if Kind = IR.Returned then
         Require (IR.Provider_Return (Stop_Result.Attempt) = Code, "provider Return was changed");
      else
         begin
            declare
               Unexpected : constant Interfaces.Unsigned_32 :=
                 IR.Provider_Return (Stop_Result.Attempt);
            begin
               raise Program_Error with "exception had a Return:" & Unexpected'Image;
            end;
         exception
            when Constraint_Error =>
               null;
         end;
      end if;
      IR.Close_With_Result (Stream, Close_Result, Ticket);
      Require
        (not IR.Is_Open (Stream)
         and Close_Result.Disposition = IR.Owner_Consumed
         and IR.State (Close_Result.Attempt)
             = (if Successful then IR.Not_Attempted else IR.Returned),
         "Image Close replayed a completed Stop or did not report the existing retry");
      if not Successful then
         Require (IR.Provider_Return (Close_Result.Attempt) = 0, "explicit retry did not succeed");
      end if;
   end Immediate;

   procedure Deferred (Stop_Ticket, Close_Ticket : in out IR.Detach_Observation) is
      Parent          : AMS.MEL.Session := AMS.MEL.Open (Provider, "release053-frame-single");
      Stream          : IR.Image_Stream :=
        IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 2, 64, 2));
      Stopped, Closed : IR.Detach_Result;
   begin
      IR.Start (Stream);
      declare
         Frame : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
         Bytes : constant Natural := Image.Payload_Byte_Count (Frame);
      begin
         IR.Stop_With_Result (Stream, Stopped, Stop_Ticket);
         Require
           (IR.Is_Open (Stream)
            and Stopped.Disposition = IR.Owner_Retained
            and IR.State (Stopped.Attempt) = IR.Pending
            and IR.Wait (Stop_Ticket, 2) = Stopped,
            "Stop did not defer behind the acquired Frame_Lease");
         AMS.MEL.Close (Parent);
         IR.Close_With_Result (Stream, Closed, Close_Ticket);
         Require
           (not IR.Is_Open (Stream)
            and Closed.Disposition = IR.Owner_Consumed
            and IR.State (Closed.Attempt) = IR.Pending
            and IR.Poll (Close_Ticket) = Closed
            and Bytes > 0
            and Image.Payload_Byte_Count (Frame) = Bytes,
            "Close did not join the outstanding Stop or altered the live lease");
         Image.Close (Frame);
      end;
   end Deferred;

   Stop_Ticket, Close_Ticket : IR.Detach_Observation;
begin
   Immediate ("image-control-zero", IR.Returned, 0);
   Immediate ("image-detach056g-return-not-supported", IR.Returned, 3);
   Immediate ("image-detach056g-return-max", IR.Returned, Interfaces.Unsigned_32'Last);
   Immediate ("image-detach056g-return-throw", IR.Provider_Exception, 0);
   Deferred (Stop_Ticket, Close_Ticket);
   Require (AMS.MEL.Shutdown (10_000), "observation prevented provider shutdown");
   declare
      Stopped : constant IR.Detach_Result := IR.Poll (Stop_Ticket);
      Closed  : constant IR.Detach_Result := IR.Poll (Close_Ticket);
   begin
      Require
        (Stopped.Disposition = IR.Owner_Retained
         and Closed.Disposition = IR.Owner_Consumed
         and Stopped.Cleanup = IR.Cleanup_Succeeded
         and Closed.Cleanup = Stopped.Cleanup
         and IR.Provider_Return (Stopped.Attempt) = 0
         and Closed.Attempt = Stopped.Attempt,
         "Stop and Close did not describe the same deferred detach after shutdown");
   end;
   IR.Close (Stop_Ticket);
   IR.Close (Close_Ticket);
   Ada.Text_IO.Put_Line ("Observed typed Image Stop outcomes without consuming the stream.");
end AMS_MEL_IR_Image_Stop_Example;
