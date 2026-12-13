with AMS_MEL_IR_Scheduling_Scan_Tests;
with AMS_MEL_IR_Scheduling_Track_Tests;
with AMS_MEL_IR_Prioritized_Tests;
with Ada.Text_IO;
with AMS_MEL_IR_Scheduling_Abort_Tests;
with AMS_MEL_IR_Scheduling_Stare_Tests;
with Ada.Command_Line;
with Ada.Directories;
with Ada.Environment_Variables;
with AMS.MEL;
with AMS_MEL_IR_Tests;
with AMS_MEL_IR_Image_Tests;
with AMS_MEL_IR_Image_Lease_Tests;
with AMS_MEL_IR_Image_Metadata_Tests;
with AMS_MEL_IR_Image_ODM_Tests;
with AMS_MEL_IR_Image_Candidate_Tests;
with AMS_MEL_IR_Image_LOS_Quaternion_Tests;
with AMS_MEL_IR_Image_Navigation_Tests;
with AMS_MEL_IR_Image_Control_Tests;
with AMS_MEL_IR_C2_Tests;
with AMS_MEL_IR_Camera_Command_Tests;
with AMS_MEL_IR_Erase_Tests;
with AMS_MEL_IR_C2_System_Data_Tests;
with AMS_MEL_IR_Camera_Protection_Tests;
with AMS_MEL_IR_Calibration_Configuration_Tests;
with AMS_MEL_IR_Calibration_Status_Tests;
with AMS_MEL_IR_C2_Metadata_Tests;
with AMS_MEL_IR_C2_Common_Tests;
with AMS_MEL_IR_Channel_Tests;
with AMS_MEL_IR_Discovery_Tests;
with AMS_MEL_IR_Health_Status_Tests;
with AMS_MEL_IR_Instrumentation_Tests;
with AMS_MEL_IR_Track_Tests;
with AMS_MEL_IR_Track_Metadata_Tests;
with AMS_MEL_IR_Track_Update_Tests;
with AMS_MEL_IR_Track_System_Data_Tests;
with AMS_MEL_IR_Scheduling_Tests;
with AMS_MEL_IR_Stacked_Tests;
with AMS_MEL_IR_Buffer_Tests;
with AMS_MEL_IR_Comms_Metadata_Tests;
with AMS_MEL_IR_Disable_Tests;
with AMS_MEL_IR_Registration_Tests;
with AMS_MEL_IR_Checkout_Tests;
with AMS_MEL_IR_Scheduling_Ack_Tests;
with AMS_MEL_IR_Scheduling_Task_Executing_Tests;
with AMS_MEL_IR_Scheduling_Created_Tests;
with AMS_MEL_IR_Scheduling_Update_Tests;
with AMS_MEL_IR_Scheduling_Events_Tests;
with AMS_MEL_RF_Tests;
with AMS_MEL_RF_C2_Tests;
with AMS_MEL_RF_Job_Tests;
with AMS_MEL_RF_Job_V2;
with AMS_MEL_RF_Job_Pointing;
with AMS_MEL_RF_Job_TX_Groups;
with AMS_MEL_RF_Admin_Tests;
with AMS_MEL_RF_Product_Rx_Tests;
with GNAT.OS_Lib;

procedure AMS_MEL_Smoke is
   use type AMS.MEL.Version;
   use type AMS.MEL.Provider_Version_Number;
   use type GNAT.OS_Lib.File_Descriptor;
   use type GNAT.OS_Lib.String_Access;

   Workspace_Root : constant String :=
     Ada.Directories.Full_Name
       (Ada.Directories.Containing_Directory
          (Ada.Directories.Containing_Directory
             (Ada.Directories.Containing_Directory
                (Ada.Directories.Containing_Directory (Ada.Command_Line.Command_Name)))));
   --  Mock providers come from the contract-test CMake tree.  The Ada binding
   --  itself still links the production facade in native/build/lib.
   function Test_Provider_Directory return String
   is (if Ada.Environment_Variables.Exists ("AMS_MEL_TEST_PROVIDER_DIR")
       then Ada.Environment_Variables.Value ("AMS_MEL_TEST_PROVIDER_DIR")
       else Workspace_Root & "/native/build-tests/test-providers");

   Provider_Path      : constant String := Test_Provider_Directory & "/libmock_ir_provider.so";
   Lifetime_Directory : GNAT.OS_Lib.String_Access;
   Lifetime_Log       : GNAT.OS_Lib.String_Access;

   procedure Setup_Lifetime_Log is
      Descriptor : GNAT.OS_Lib.File_Descriptor;
      Closed     : Boolean;
      Deleted    : Boolean;
   begin
      GNAT.OS_Lib.Create_Temp_File (Descriptor, Lifetime_Directory);
      if Descriptor = GNAT.OS_Lib.Invalid_FD or else Lifetime_Directory = null then
         raise Program_Error with "could not reserve a unique log directory";
      end if;
      GNAT.OS_Lib.Close (Descriptor, Closed);
      GNAT.OS_Lib.Delete_File (Lifetime_Directory.all, Deleted);
      if not Closed or else not Deleted then
         raise Program_Error with "could not prepare the unique log directory";
      end if;
      Ada.Directories.Create_Directory (Lifetime_Directory.all);
      Lifetime_Log := new String'(Lifetime_Directory.all & "/lifetime.log");
      Ada.Environment_Variables.Set ("AMS_MEL_TEST_LIFETIME_LOG", Lifetime_Log.all);
   end Setup_Lifetime_Log;

   procedure Remove_Lifetime_Log is
   begin
      if Lifetime_Log /= null and then Ada.Directories.Exists (Lifetime_Log.all) then
         Ada.Directories.Delete_File (Lifetime_Log.all);
      end if;
   end Remove_Lifetime_Log;

   procedure Cleanup_Lifetime_Log is
   begin
      Remove_Lifetime_Log;
      if Lifetime_Directory /= null and then Ada.Directories.Exists (Lifetime_Directory.all) then
         Ada.Directories.Delete_Directory (Lifetime_Directory.all);
      end if;
      Ada.Environment_Variables.Clear ("AMS_MEL_TEST_LIFETIME_LOG");
      GNAT.OS_Lib.Free (Lifetime_Log);
      GNAT.OS_Lib.Free (Lifetime_Directory);
   end Cleanup_Lifetime_Log;

   function Lifetime_Events return String is
      Stream : Ada.Text_IO.File_Type;
      Result : String (1 .. 1_024);
      Last   : Natural := 0;
   begin
      Ada.Text_IO.Open (Stream, Ada.Text_IO.In_File, Lifetime_Log.all);
      while not Ada.Text_IO.End_Of_File (Stream) loop
         declare
            Line : constant String := Ada.Text_IO.Get_Line (Stream);
         begin
            Result (Last + 1 .. Last + Line'Length) := Line;
            Last := Last + Line'Length;
            Result (Last + 1) := Character'Val (10);
            Last := Last + 1;
         end;
      end loop;
      Ada.Text_IO.Close (Stream);
      return Result (1 .. Last);
   exception
      when others =>
         if Ada.Text_IO.Is_Open (Stream) then
            Ada.Text_IO.Close (Stream);
         end if;
         raise;
   end Lifetime_Events;

   Expected_Lifetime : constant String :=
     "manager_factory_called"
     & Character'Val (10)
     & "control_factory_called"
     & Character'Val (10)
     & "init_called"
     & Character'Val (10)
     & "control_destroyed"
     & Character'Val (10)
     & "manager_destroyed"
     & Character'Val (10)
     & "library_unloaded"
     & Character'Val (10);

   procedure Test_Explicit_Close is
      Object : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "ada-explicit", "aperture-A");
      Value  : constant AMS.MEL.Provider_Version := AMS.MEL.Query_Provider_Version (Object);
   begin
      if not AMS.MEL.Is_Open (Object)
        or else AMS.MEL.API_Version (Value) /= 16#1234_5678#
        or else AMS.MEL.Library_Version (Value) /= 16#90AB_CDEF#
        or else AMS.MEL.Vendor (Value) /= "Mock IR Provider µ"
        or else AMS.MEL.Description (Value) /= "Deterministic task 001 provider"
      then
         raise Program_Error with "provider version conversion failed";
      end if;
      AMS.MEL.Close (Object);
      if AMS.MEL.Is_Open (Object) then
         raise Program_Error with "explicit close did not clear owner";
      end if;
      AMS.MEL.Close (Object);
   --  Finalization of this explicitly closed object must remain harmless.
   end Test_Explicit_Close;

   procedure Test_Finalization_Only is
   begin
      Remove_Lifetime_Log;
      declare
         Object : constant AMS.MEL.Session :=
           AMS.MEL.Open (Provider_Path, "ada-finalize", "aperture-B");
      begin
         if not AMS.MEL.Is_Open (Object) then
            raise Program_Error with "provider session did not open";
         end if;
      end;
      if Lifetime_Events /= Expected_Lifetime then
         raise Program_Error with "finalization did not destroy provider resources in order";
      end if;
   end Test_Finalization_Only;

   procedure Test_Embedded_NUL is
      NUL : constant Character := Character'Val (0);
   begin
      Remove_Lifetime_Log;
      begin
         declare
            Object : AMS.MEL.Session :=
              AMS.MEL.Open (Provider_Path & NUL & "ignored", "nul-library");
         begin
            AMS.MEL.Close (Object);
            raise Program_Error with "Library_Path NUL was accepted";
         end;
      exception
         when Constraint_Error =>
            null;
      end;
      begin
         declare
            Object : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "nul" & NUL & "instance");
         begin
            AMS.MEL.Close (Object);
            raise Program_Error with "Instance NUL was accepted";
         end;
      exception
         when Constraint_Error =>
            null;
      end;
      begin
         declare
            Object : AMS.MEL.Session :=
              AMS.MEL.Open (Provider_Path, "nul-aperture", "aperture" & NUL & "ignored");
         begin
            AMS.MEL.Close (Object);
            raise Program_Error with "Aperture_Config_ID NUL was accepted";
         end;
      exception
         when Constraint_Error =>
            null;
      end;
      if Ada.Directories.Exists (Lifetime_Log.all) then
         raise Program_Error with "rejected NUL input invoked the provider";
      end if;
   end Test_Embedded_NUL;

   procedure Test_Open_Failure is
      Object : constant AMS.MEL.Session :=
        AMS.MEL.Open ("/definitely/missing/libirmel.so", "missing");
   begin
      if AMS.MEL.Is_Open (Object) then
         raise Program_Error with "missing provider unexpectedly opened";
      end if;
   end Test_Open_Failure;

   Value : constant AMS.MEL.Version := AMS.MEL.ABI_Version;
begin
   if Ada.Command_Line.Argument_Count = 1 and then Ada.Command_Line.Argument (1) = "shutdown-fence"
   then
      declare
         Session : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "instance");
      begin
         if AMS.MEL.Shutdown (0) then
            raise Program_Error with "shutdown succeeded with a live Session";
         end if;
         AMS.MEL.Close (Session);
      end;
      if not AMS.MEL.Shutdown (10_000) or else not AMS.MEL.Shutdown (0) then
         raise Program_Error with "native shutdown fence did not complete";
      end if;
      return;
   end if;
   Setup_Lifetime_Log;
   if Value /= (Major => 0, Minor => 1) or else AMS.MEL.ABI_Version /= Value then
      raise Program_Error with "unexpected AMS MEL C ABI version";
   end if;
   Test_Explicit_Close;
   Test_Finalization_Only;
   Test_Embedded_NUL;
   begin
      Test_Open_Failure;
      raise Program_Error with "missing-library exception was not raised";
   exception
      when AMS.MEL.Provider_Error =>
         null;
   end;
   --  Verify actual unload before failure suites deliberately retain provider
   --  graphs whose callback/detach safety cannot be established.
   AMS_MEL_IR_Discovery_Tests.Run (Provider_Path);
   AMS_MEL_IR_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_Lease_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_Metadata_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_ODM_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_Candidate_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_LOS_Quaternion_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_Navigation_Tests.Run (Provider_Path);
   AMS_MEL_IR_Image_Control_Tests.Run (Provider_Path);
   AMS_MEL_IR_C2_Tests.Run (Provider_Path);
   AMS_MEL_IR_Camera_Command_Tests.Run (Provider_Path);
   AMS_MEL_IR_Erase_Tests.Run (Provider_Path);
   AMS_MEL_IR_C2_System_Data_Tests.Run (Provider_Path);
   AMS_MEL_IR_Camera_Protection_Tests.Run (Provider_Path);
   AMS_MEL_IR_Calibration_Configuration_Tests.Run (Provider_Path);
   AMS_MEL_IR_Calibration_Status_Tests.Run (Provider_Path);
   AMS_MEL_IR_C2_Metadata_Tests.Run (Provider_Path);
   AMS_MEL_IR_C2_Common_Tests.Run (Provider_Path);
   AMS_MEL_IR_Health_Status_Tests.Run (Provider_Path);
   AMS_MEL_IR_Instrumentation_Tests.Run (Provider_Path);
   AMS_MEL_IR_Track_Tests.Run (Provider_Path);
   AMS_MEL_IR_Track_Metadata_Tests.Run (Provider_Path);
   AMS_MEL_IR_Track_Update_Tests.Run (Provider_Path);
   AMS_MEL_IR_Track_System_Data_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Abort_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Stare_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Scan_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Track_Tests.Run (Provider_Path);
   AMS_MEL_IR_Prioritized_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Tests.Run (Provider_Path);
   AMS_MEL_IR_Stacked_Tests.Run (Provider_Path);
   AMS_MEL_IR_Buffer_Tests.Run (Provider_Path);
   AMS_MEL_IR_Comms_Metadata_Tests.Run (Provider_Path);
   AMS_MEL_IR_Disable_Tests.Run (Provider_Path);
   AMS_MEL_IR_Registration_Tests.Run (Provider_Path);
   AMS_MEL_IR_Checkout_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Ack_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Task_Executing_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Created_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Update_Tests.Run (Provider_Path);
   AMS_MEL_IR_Scheduling_Events_Tests.Run (Provider_Path);
   --  Use fresh processes: earlier tests deliberately retain provider graphs.
   declare
      Arguments : GNAT.OS_Lib.Argument_List := [new String'(Provider_Path)];
      procedure Run_Scheduling (Name : String) is
      begin
         if GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/" & Name, Arguments) /= 0 then
            raise Program_Error with "isolated Scheduling test failed: " & Name;
         end if;
      end Run_Scheduling;
   begin
      Run_Scheduling ("ams_mel_ir_scheduling_performance_focused");
      Run_Scheduling ("ams_mel_ir_scheduling_complete_example");
      Run_Scheduling ("ams_mel_ir_scheduling_complete_negative");
      GNAT.OS_Lib.Free (Arguments (1));
   end;
   AMS_MEL_IR_Channel_Tests.Run (Provider_Path);
   AMS_MEL_RF_Tests.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   AMS_MEL_RF_C2_Tests.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   AMS_MEL_RF_Job_Tests.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   AMS_MEL_RF_Job_V2.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   AMS_MEL_RF_Job_Pointing.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   AMS_MEL_RF_Job_TX_Groups.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   AMS_MEL_RF_Admin_Tests.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   AMS_MEL_RF_Product_Rx_Tests.Run (Test_Provider_Directory & "/libmock_rf_provider.so");
   --  Separate process: permanent status registrations must not pin the mock
   --  DSO in this legacy process, whose tests verify repeated unload.
   declare
      Arguments : GNAT.OS_Lib.Argument_List (1 .. 0);
      Code      : Integer;
   begin
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_product_stream_focused", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF product stream suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_tx_events_focused", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF TX event suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_endpoint_map_focused", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF endpoint map suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_lf_commands_focused", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF LF commands suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_pulse_detection_focused", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF pulse settings suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_event_controls_focused", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF event controls suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_interval_spatial_focused", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF interval spatial suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/ams_mel_rf_interval_status", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF interval status suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/ams_mel_rf_job_extension", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF event extension suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/ams_mel_rf_va_queries", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF VA query suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn
          (Workspace_Root & "/ada/tests/bin/ams_mel_rf_va_notifications", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF VA notification suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/ams_mel_rf_element_groups", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF element-group suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/ams_mel_rf_local_functions", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF Local Function suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/ams_mel_rf_data_pipes", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF DataPipe suite failed";
      end if;
      Code :=
        GNAT.OS_Lib.Spawn (Workspace_Root & "/ada/tests/bin/ams_mel_rf_transmit_power", Arguments);
      if Code /= 0 then
         raise Program_Error with "isolated RF transmit-power suite failed";
      end if;
   end;
   Cleanup_Lifetime_Log;
   declare
      Args : GNAT.OS_Lib.Argument_List := [1 => new String'("shutdown-fence")];
      Code : constant Integer := GNAT.OS_Lib.Spawn (Ada.Command_Line.Command_Name, Args);
   begin
      GNAT.OS_Lib.Free (Args (1));
      if Code /= 0 then
         raise Program_Error with "isolated shutdown fence test failed";
      end if;
   end;
   Ada.Text_IO.Put_Line ("PASS: Ada provider load/init/version/close/finalization contract");
exception
   when others =>
      Cleanup_Lifetime_Log;
      raise;
end AMS_MEL_Smoke;
