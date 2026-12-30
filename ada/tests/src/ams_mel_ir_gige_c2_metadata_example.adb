with Ada.Command_Line;
with Ada.Exceptions;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.C2;
with AMS.MEL.IR.C2.Metadata;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Calibration_Configuration;
with AMS.MEL.IR.Calibration_Status;
with AMS.MEL.IR.Camera_Protection;
with Interfaces;

--  Public-only observation of the pinned SDK-free GigE synthetic instance.
--  Registration does not execute BIT or submit any operational command.

procedure AMS_MEL_IR_GigE_C2_Metadata_Example is
   package IR renames AMS.MEL.IR;
   package C2 renames IR.C2;
   package C renames IR.Channel;
   package M renames C2.Metadata;
   use type IR.UCI_ID;
   use type IR.Close_Disposition;
   use type IR.Detach_State;
   use type IR.Detach_Cleanup;
   use type IR.Counter;
   use type C.Channel_Type;
   use type M.Metadata_Kind;
   use type M.Metadata_Counters;
   use type M.BIT_Control_Interface;
   use type Interfaces.Unsigned_32;

   procedure Check (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Check;

   function Discover (Parent : AMS.MEL.Session) return C2.Control_Config is
      ID : constant IR.UCI_ID := IR.Create_UCI_ID ([15 => 2, others => 0], "synthetic/c2");
   begin
      for Capability of IR.Discovery.Capabilities (Parent) loop
         if C.Channel_ID (Capability) = ID then
            Check
              (C.Channel_Type_Count (Capability) = 1
               and then C.Channel_Type_At (Capability, 1) = C.Command_And_Control
               and then C.Metadata_Capability_Count (Capability) = 4
               and then C.Has_Metadata_Capability (Capability, C.Channel_Comms_Test_Rep)
               and then C.Has_Metadata_Capability (Capability, C.BIT_Configuration)
               and then C.Has_Metadata_Capability (Capability, C.Command_Status)
               and then C.Has_Metadata_Capability (Capability, C.BIT_Status),
               "unexpected GigE C2 metadata capabilities");
            return
              C2.Create_Config (ID, C.Platform_ID (Capability), C.Sensor_Location (Capability));
         end if;
      end loop;
      raise Program_Error with "GigE C2 capability not discovered";
   end Discover;

   procedure Detach (Channel : in out C2.Control_Channel) is
      Result      : IR.Detach_Result;
      Observation : IR.Detach_Observation;
   begin
      C2.Close_With_Result (Channel, Result, Observation);
      Check
        (not C2.Is_Open (Channel)
         and then Result.Disposition = IR.Owner_Consumed
         and then IR.State (Result.Attempt) = IR.Returned
         and then IR.Provider_Return (Result.Attempt) = 0
         and then Result.Cleanup = IR.Cleanup_Succeeded
         and then not Result.Disable_Failed,
         "GigE C2 detach or cleanup failed");
      IR.Close (Observation);
   end Detach;

   procedure Check_Value (Event : M.Metadata_Event; Family : M.Base_Metadata_Kind) is
   begin
      Check (M.Kind (Event) = Family, "unexpected GigE C2 event kind or order");
      case Family is
         when M.BIT_Configuration_Event =>
            Check (M.BIT_Type_Count (Event) = 1, "unexpected GigE BIT catalogue size");
            declare
               Value : constant M.BIT_Type := M.BIT_Type_At (Event, 1);
               ID    : constant IR.UCI_ID :=
                 IR.Create_UCI_ID
                   ([16#9C#,
                     16#85#,
                     16#C2#,
                     16#63#,
                     16#54#,
                     16#6E#,
                     16#4E#,
                     16#11#,
                     16#9B#,
                     16#71#,
                     16#D2#,
                     16#40#,
                     16#5A#,
                     16#13#,
                     16#80#,
                     16#01#],
                    "gige_mel.provider_state.v1");
            begin
               Check
                 (M.BIT_ID (Value) = ID
                  and then M.Accepted_Interface (Value) = M.Subsystem_BIT_Command
                  and then M.Expected_Duration_NS (Value) = 0
                  and then M.Subsystem_Component_Count (Value) = 0
                  and then M.BIT_Item_Name_Count (Value) = 2
                  and then M.BIT_Item_Name_At (Value, 1) = "gige_mel.configuration_known_valid"
                  and then M.BIT_Item_Name_At (Value, 2)
                           = "gige_mel.owned_acquisition_without_terminal_failure",
                  "unexpected GigE software BIT definition");
            end;

         when M.BIT_Status_Event        =>
            Check
              (M.Active_BIT_Count (Event) = 0
               and then M.Completed_BIT_Count (Event) = 0
               and then M.Fault_Count (Event) = 0,
               "unexpected initial GigE software BIT state");

         when M.Command_Status_Event    =>
            raise Program_Error with "GigE installed Command Status without an initial publication";
      end case;
   end Check_Value;

   procedure Check_Unsupported (Channel : C2.Control_Channel) is
   begin
      begin
         declare
            Unexpected : M.Camera_Protection_Stream := M.Open_Camera_Protection (Channel);
         begin
            M.Close (Unexpected);
            raise Program_Error with "GigE unexpectedly accepted Camera Protection";
         end;
      exception
         when E : IR.Camera_Protection.Not_Supported =>
            Check
              (Ada.Exceptions.Exception_Message (E)
               = "provider does not support camera self-protection CameraProtectCmdResp",
               "unrelated Camera Protection failure");
      end;
      begin
         declare
            Unexpected : M.Calibration_Configuration_Stream :=
              M.Open_Calibration_Configuration (Channel);
         begin
            M.Close (Unexpected);
            raise Program_Error with "GigE unexpectedly accepted Calibration Configuration";
         end;
      exception
         when E : IR.Calibration_Configuration.Not_Supported =>
            Check
              (Ada.Exceptions.Exception_Message (E)
               = "provider does not support CalibrationConfiguration",
               "unrelated Calibration Configuration failure");
      end;
      begin
         declare
            Unexpected : M.Calibration_Status_Stream := M.Open_Calibration_Status (Channel);
         begin
            M.Close (Unexpected);
            raise Program_Error with "GigE unexpectedly accepted Calibration Status";
         end;
      exception
         when E : IR.Calibration_Status.Not_Supported =>
            Check
              (Ada.Exceptions.Exception_Message (E) = "provider does not support CalibrationStatus",
               "unrelated Calibration Status failure");
      end;
   end Check_Unsupported;

   procedure Receive_Selection
     (Selection : M.Metadata_Selection; Verify_Unsupported : Boolean := False)
   is
      Parent  : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), "synthetic");
      Channel : C2.Control_Channel := C2.Open (Parent, Discover (Parent));
      Stream  : M.Metadata_Stream := M.Open (Channel, Selection => Selection);
      Order   : constant array (Positive range <>) of M.Base_Metadata_Kind :=
        [M.BIT_Configuration_Event, M.BIT_Status_Event];
      Copies  : array (M.Base_Metadata_Kind) of M.Metadata_Event;
      Count   : IR.Counter := 0;
   begin
      for Family of Order loop
         if Selection (Family) then
            Copies (Family) := M.Receive (Stream);
            Check_Value (Copies (Family), Family);
            Count := Count + 1;
         end if;
      end loop;
      Check (M.Counters (Stream) = (Count, 0, 0), "unexpected GigE C2 counters");
      begin
         declare
            Unexpected : constant M.Metadata_Event := M.Receive (Stream);
         begin
            raise Program_Error with "unexpected GigE C2 publication: " & M.Kind (Unexpected)'Image;
         end;
      exception
         when IR.Timeout_Error =>
            null; -- CommandStatus registration installs a slot, not an initial snapshot.
      end;
      if Verify_Unsupported then
         Check_Unsupported (Channel);
      end if;
      Detach (Channel);
      M.Close (Stream);
      AMS.MEL.Close (Parent);
      Check
        (not M.Is_Open (Stream) and then not AMS.MEL.Is_Open (Parent), "GigE owners not closed");
      for Family of Order loop
         if Selection (Family) then
            Check_Value (Copies (Family), Family);
         end if;
      end loop;
   end Receive_Selection;
begin
   Check (Ada.Command_Line.Argument_Count = 1, "expected path to SDK-free GigE provider library");
   for Family in M.Base_Metadata_Kind loop
      declare
         Selection : M.Metadata_Selection := [others => False];
      begin
         Selection (Family) := True;
         Receive_Selection (Selection);
      end;
   end loop;
   Receive_Selection ([others => True], Verify_Unsupported => True);
   Ada.Text_IO.Put_Line ("PASS: SDK-free GigE selective C2 metadata");
end AMS_MEL_IR_GigE_C2_Metadata_Example;
