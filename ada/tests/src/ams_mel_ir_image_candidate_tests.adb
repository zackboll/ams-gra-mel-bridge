with Ada.Environment_Variables;
with Ada.Exceptions;
with Ada.Strings.Fixed;
with AMS.MEL.IR.Image.Metadata;
with AMS.MEL.IR.Track.Metadata;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS_MEL_IR_Track_Metadata_Tests;
with Interfaces;

package body AMS_MEL_IR_Image_Candidate_Tests is
   package IR renames AMS.MEL.IR;
   package M renames IR.Image.Metadata;
   package T renames IR.Track.Metadata;
   use type IR.Counter;
   use type Interfaces.Unsigned_32;
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "candidate");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Config   : constant IR.Image_Config := IR.Create_Image_Config (ID, ID, Location, 1, 16, 2);

   procedure Check (Condition : Boolean) is
   begin
      if not Condition then
         raise Program_Error with "Image CandidateObjectMessage contract";
      end if;
   end Check;

   procedure Refused (Image : IR.Image_Stream; Reason : String) is
   begin
      declare
         Extra : M.Candidate_Object_Stream := M.Open_Candidate_Objects (Image);
      begin
         M.Close (Extra);
         raise Program_Error with "unexpected registration";
      end;
   exception
      when Error : AMS.MEL.Provider_Error =>
         Check (Ada.Strings.Fixed.Index (Ada.Exceptions.Exception_Message (Error), Reason) > 0);
   end Refused;

   procedure Run (Provider_Path : String) is
      procedure Failure (Scenario, Reason : String) is
         Parent : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "candidate43-" & Scenario);
         Image  : IR.Image_Stream := IR.Open_Image_Stream (Parent, Config);
      begin
         Refused (Image, Reason);
         if Scenario /= "absent" then
            Refused (Image, "already attempted");
         end if;
         IR.Close (Image);
         AMS.MEL.Close (Parent);
      end Failure;
   begin
      Failure ("absent", "not advertised");
      Failure ("unsupported", "Return=3");
      Failure ("fail", "Return=2");
      Failure ("unknown", "Return=77");
      Failure ("throw", "threw");
      declare
         Parent : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "candidate43-control");
         Image  : IR.Image_Stream :=
           IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
         Base   : M.Metadata_Stream := M.Open (Image, 1);
         Queue  : M.Candidate_Object_Stream := M.Open_Candidate_Objects (Image);
         Value  : M.Candidate_Object_Message := M.Receive_Candidate_Objects (Queue);
      begin
         Refused (Image, "already attempted");
         begin
            Value := M.Receive_Candidate_Objects (Queue, 1);
            raise Program_Error;
         exception
            when IR.Timeout_Error =>
               null;
         end;
         M.Close (Queue);
         M.Close (Queue);
         Refused (Image, "already attempted");
         M.Close (Base);
         IR.Close (Image);
         AMS.MEL.Close (Parent);
         AMS_MEL_IR_Track_Metadata_Tests.Check_Rich_Candidate (Value, "control-only Image");
      end;
      declare
         Parent : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "candidate43-boundaries");
         Image  : IR.Image_Stream := IR.Open_Image_Stream (Parent, Config);
         Queue  : M.Candidate_Object_Stream := M.Open_Candidate_Objects (Image, 3);
         Counts : constant M.Metadata_Counters := M.Candidate_Object_Counters (Queue);
         Value  : M.Candidate_Object_Message;
      begin
         Check
           (Counts.Events_Received = 6
            and Counts.Events_Dropped_Queue_Full = 1
            and Counts.Malformed_Or_Unsupported = 2);
         IR.Stop (Image);
         IR.Close (Image);
         AMS.MEL.Close (Parent);
         Value := M.Receive_Candidate_Objects (Queue);
         AMS_MEL_IR_Track_Metadata_Tests.Check_Rich_Candidate (Value, "acquisition Image");
         Value := M.Receive_Candidate_Objects (Queue);
         Check (T.Candidate_Object_Count (Value) = 0 and T.Hot_Region_Count (Value) = 0);
         Value := M.Receive_Candidate_Objects (Queue);
         Check
           (T.Candidate_Object_Count (Value) = 900
            and then T.Candidate_Object_At (Value, 900).Sensor_Index = Interfaces.Unsigned_32'Last);
         begin
            Value := M.Receive_Candidate_Objects (Queue);
            raise Program_Error;
         exception
            when IR.Stream_Stopped =>
               null;
         end;
         M.Close (Queue);
      end;
      declare
         Parent : AMS.MEL.Session :=
           AMS.MEL.Open (Provider_Path, "registration020-acquisition-pixel-cycles");
         Image  : IR.Image_Stream := IR.Open_Image_Stream (Parent, Config);
         View   : IR.Channel.View := IR.Image.As_Channel (Image);
         Buffer : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
         Queue  : M.Candidate_Object_Stream := M.Open_Candidate_Objects (Image);
      begin
         IR.Channel.Register_Buffer (View, Buffer);
         for Cycle in 1 .. 2 loop
            IR.Start (Image);
            declare
               Lease : IR.Image.Frame_Lease := IR.Image.Acquire_Frame (Image, 1000);
               Frame : constant IR.Image.Full_Frame := IR.Image.Receive (Image, 1000);
            begin
               begin
                  IR.Close (Image);
                  raise Program_Error;
               exception
                  when AMS.MEL.Provider_Error =>
                     Check (IR.Is_Open (Image));
               end;
               IR.Channel.Disable (View);
               Check (IR.Image.Frame_ID (Frame) = Interfaces.Unsigned_32 (32 * Cycle));
               Check (M.Candidate_Object_Counters (Queue).Events_Received = IR.Counter (Cycle + 1));
               AMS_MEL_IR_Track_Metadata_Tests.Check_Rich_Candidate
                 (M.Receive_Candidate_Objects (Queue), "lease");
               IR.Image.Close (Lease);
            end;
         end loop;
         IR.Channel.Unregister_Buffer (View, Buffer);
         IR.Buffer.Close (Buffer);
         IR.Channel.Close (View);
         IR.Close (Image);
         AMS.MEL.Close (Parent);
         AMS_MEL_IR_Track_Metadata_Tests.Check_Rich_Candidate
           (M.Receive_Candidate_Objects (Queue), "restart");
         M.Close (Queue);
      end;
      Ada.Environment_Variables.Set ("AMS_MEL_TEST_CANDIDATE_ALLOCATION", "1");
      declare
         Parent : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "candidate43-control");
         Image  : IR.Image_Stream :=
           IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
         Queue  : M.Candidate_Object_Stream := M.Open_Candidate_Objects (Image);
      begin
         Ada.Environment_Variables.Clear ("AMS_MEL_TEST_CANDIDATE_ALLOCATION");
         begin
            Check (T.Candidate_Object_Count (M.Receive_Candidate_Objects (Queue)) = 3);
            raise Program_Error;
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
         M.Close (Queue);
         IR.Close (Image);
         AMS.MEL.Close (Parent);
      end;
   end Run;
end AMS_MEL_IR_Image_Candidate_Tests;
