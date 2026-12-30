with Ada.Command_Line;
with Ada.Exceptions;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Health_Status;
with AMS.MEL.IR.Health_Status.Metadata;
with AMS.MEL.Status;
with Interfaces;

--  Run against the unmodified SDK-free GigE provider's synthetic instance.
--  This observes software status only. It does not execute BIT or start Image.

procedure AMS_MEL_IR_GigE_Health_Metadata_Example is
   package IR renames AMS.MEL.IR;
   package C renames IR.Channel;
   package H renames IR.Health_Status;
   package M renames H.Metadata;
   package S renames AMS.MEL.Status;
   use type IR.UCI_ID;
   use type C.Channel_Type;
   use type M.Metadata_Kind;
   use type M.Failure_Level;
   use type M.CSCI_Mode;
   use type M.Version;
   use type IR.Close_Disposition;
   use type IR.Detach_State;
   use type IR.Detach_Cleanup;
   use type S.MFA_State;
   use type S.State_Transition_Status;
   use type Interfaces.Unsigned_32;

   procedure Check (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Check;

   function Discover (Parent : AMS.MEL.Session) return H.Health_Config is
      ID : constant IR.UCI_ID := IR.Create_UCI_ID ([15 => 3, others => 0], "synthetic/health");
   begin
      for Capability of IR.Discovery.Capabilities (Parent) loop
         if C.Channel_ID (Capability) = ID then
            Check
              (C.Channel_Type_Count (Capability) = 1
               and then C.Channel_Type_At (Capability, 1) = C.Health_And_Status
               and then C.Metadata_Capability_Count (Capability) = 5
               and then C.Has_Metadata_Capability (Capability, C.Channel_Comms_Test_Rep)
               and then C.Has_Metadata_Capability (Capability, C.MFA_Status)
               and then C.Has_Metadata_Capability (Capability, C.MFA_Status_Detailed)
               and then C.Has_Metadata_Capability (Capability, C.BIT_Status)
               and then C.Has_Metadata_Capability (Capability, C.Subsystem_Status_Resp),
               "unexpected GigE Health capability");
            return H.Create_Config (ID, C.Platform_ID (Capability), C.Sensor_Location (Capability));
         end if;
      end loop;
      raise Program_Error with "GigE Health capability not discovered";
   end Discover;

   procedure Check_Value (Event : M.Metadata_Event) is
   begin
      case M.Kind (Event) is
         when M.MFA_Status_Event                               =>
            declare
               Value : constant S.MFA_Status := M.MFA_Status_Value (Event);
               About : constant S.About := S.About_Value (Value);
            begin
               Check
                 (S.State (Value) = S.Standby
                  and then S.Transition_Status (Value) = S.Not_Transitioning
                  and then S.Component_Count (Value) = 0
                  and then S.Model (About) = "ams-gra-gige-mel-provider (software provider)"
                  and then S.Software_Version (About) = "0.1.0"
                  and then S.Serial_Number (About) = ""
                  and then S.Hardware_Version (About) = ""
                  and then S.Bootloader_Software_Version (About) = "",
                  "unexpected GigE MFA software status");
            end;

         when M.MFA_Status_Detailed_Event                      =>
            declare
               Value : constant S.MFA_Status_Detailed := M.MFA_Status_Detailed_Value (Event);
               procedure Field (Index : Positive; Name, Expected : String) is
                  Pair : constant S.Name_Value_Pair := S.Pair_At (Value, Index);
               begin
                  Check
                    (S.Name (Pair) = "gige_mel." & Name and then S.Pair_Value (Pair) = Expected,
                     "unexpected GigE detailed status field: " & Name);
               end Field;
            begin
               Check (S.Pair_Count (Value) >= 12, "incomplete GigE detailed status schema");
               Field (1, "health_schema", "1");
               Field (2, "backend_id", "synthetic");
               Field (3, "device_id", "synthetic-0");
               Field (4, "configuration_valid", "true");
               Field (6, "acquisition_state", "idle");
               Field (7, "delivered_frames", "0");
               Field (8, "dropped_no_buffer", "0");
               Field (9, "rejected_frames", "0");
               Field (10, "callback_failures", "0");
               Field (11, "stream_failures", "0");
               Field (12, "last_error_history", "");
            end;

         when M.BIT_Status_Event                               =>
            declare
               Value : constant S.BIT_Status := M.BIT_Status_Value (Event);
            begin
               Check
                 (S.Active_BIT_Count (Value) = 0
                  and then S.Completed_BIT_Count (Value) = 0
                  and then S.Fault_Count (Value) = 0,
                  "unexpected GigE idle BIT status without any BIT execution");
            end;

         when M.Subsystem_Status_Event                         =>
            declare
               Value : constant M.Subsystem_Status := M.Subsystem_Status_Value (Event);
            begin
               Check
                 (M.Subsystem_ID (Value) = 1
                  and then M.Criticality (Value) = 0
                  and then M.Failure (Value) = M.Available
                  and then M.Subsystem_Count (Value) = 0
                  and then M.Reported_Subsystem_Count (Value) = 0
                  and then M.CSCI_Count (Value) = 1
                  and then M.Reported_CSCI_Count (Value) = 1,
                  "unexpected GigE provider-local subsystem inventory");
               declare
                  Software : constant M.Subsystem_CSCI := M.CSCI_At (Value, 1);
               begin
                  Check
                    (M.CSCI_Name (Software) = "ams-gra-gige-mel-provider"
                     and then M.Version_Value (Software) = (0, 0, 1, 0)
                     and then M.Criticality (Software) = 0
                     and then M.Mode (Software) = M.Idle
                     and then M.Failure (Software) = M.Available
                     and then M.Connection_Established (Software)
                     and then M.BIT_Report (Software) = 0,
                     "unexpected GigE software CSCI or initial BIT revision");
               end;
            end;

         when M.Discrete_Status_Event | M.Security_Audit_Event =>
            raise Program_Error with "unsupported GigE Health data was delivered";
      end case;
   end Check_Value;

   procedure Detach (Channel : in out H.Health_Channel) is
      Result      : IR.Detach_Result;
      Observation : IR.Detach_Observation;
   begin
      H.Close_With_Result (Channel, Result, Observation);
      Check
        (not H.Is_Open (Channel)
         and then Result.Disposition = IR.Owner_Consumed
         and then IR.State (Result.Attempt) = IR.Returned
         and then IR.Provider_Return (Result.Attempt) = 0
         and then Result.Cleanup = IR.Cleanup_Succeeded
         and then not Result.Disable_Failed,
         "GigE Health detach or cleanup failed");
      IR.Close (Observation);
   end Detach;

   procedure Receive_Selection (Selection : M.Metadata_Selection) is
      Parent       : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), "synthetic");
      Channel      : H.Health_Channel := H.Open (Parent, Discover (Parent));
      Channel_View : C.View := H.As_Channel (Channel);
      Stream       : M.Metadata_Stream := M.Open (Channel, Selection => Selection);
      Copies       : array (M.Metadata_Kind) of M.Metadata_Event;
      --  Provider publication order differs from bridge registration order.
      Order        : constant array (1 .. 4) of M.Metadata_Kind :=
        [M.MFA_Status_Event,
         M.MFA_Status_Detailed_Event,
         M.BIT_Status_Event,
         M.Subsystem_Status_Event];
   begin
      H.Enable (Channel);
      for Family of Order loop
         if Selection (Family) then
            Copies (Family) := M.Receive (Stream, 3_000);
            Check
              (M.Kind (Copies (Family)) = Family, "wrong GigE Health publication order or kind");
            Check_Value (Copies (Family));
         end if;
      end loop;
      C.Disable (Channel_View);
      C.Close (Channel_View);
      Detach (Channel);
      M.Close (Stream);
      AMS.MEL.Close (Parent);
      Check (not AMS.MEL.Is_Open (Parent), "GigE Session not closed");
      for Family of Order loop
         if Selection (Family) then
            Check_Value (Copies (Family));
         end if;
      end loop;
   end Receive_Selection;

   procedure Reject (Family : M.Metadata_Kind) is
      Parent    : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), "synthetic");
      Channel   : H.Health_Channel := H.Open (Parent, Discover (Parent));
      Selection : M.Metadata_Selection := [others => False];
   begin
      Selection (Family) := True;
      begin
         declare
            Unexpected : constant M.Metadata_Stream := M.Open (Channel, Selection => Selection);
         begin
            Check (not M.Is_Open (Unexpected), "unsupported GigE registration returned an owner");
            raise Program_Error with "unsupported GigE registration did not raise";
         end;
      exception
         when E : AMS.MEL.Provider_Error =>
            Check
              (Ada.Exceptions.Exception_Message (E)
               = "Health metadata callback registration failed",
               "GigE registration failed for an unrelated reason: "
               & Ada.Exceptions.Exception_Message (E));
      end;
      Detach (Channel);
      AMS.MEL.Close (Parent);
   end Reject;
begin
   Check (Ada.Command_Line.Argument_Count = 1, "expected path to SDK-free GigE provider library");
   Receive_Selection ([M.MFA_Status_Event => True, others => False]);
   Receive_Selection ([M.MFA_Status_Detailed_Event => True, others => False]);
   Receive_Selection ([M.BIT_Status_Event => True, others => False]);
   Receive_Selection ([M.Subsystem_Status_Event => True, others => False]);
   Receive_Selection ([M.Discrete_Status_Event | M.Security_Audit_Event => False, others => True]);
   Reject (M.Discrete_Status_Event);
   Reject (M.Security_Audit_Event);
   Ada.Text_IO.Put_Line ("PASS: SDK-free GigE selective Health metadata");
end AMS_MEL_IR_GigE_Health_Metadata_Example;
