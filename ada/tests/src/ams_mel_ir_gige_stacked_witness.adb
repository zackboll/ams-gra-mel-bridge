with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Stacked_Image;
with Interfaces.C;

procedure AMS_MEL_IR_GigE_Stacked_Witness is
   package IR renames AMS.MEL.IR;
   package B renames IR.Buffer;
   package C renames IR.Channel;
   package I renames IR.Image;
   package S renames IR.Stacked_Image;
   use type C.Channel_Type;
   use type I.Release_Kind;
   use type I.Release_Return_Code;
   use type Interfaces.C.int;
   use type Interfaces.Unsigned_32;
   use type Interfaces.Unsigned_64;
   use type S.Automatic_Release_Reason;
   use type S.Stack_Header;

   --  Only the test recording controls use C imports; the bridge path below
   --  uses public Ada packages for discovery, attachment, delivery and cleanup.
   function Deliver (ID : Interfaces.C.unsigned) return Interfaces.C.int
   with Import, Convention => C, External_Name => "ams_mel_gige_witness_deliver";
   function Stopped return Interfaces.C.int
   with Import, Convention => C, External_Name => "ams_mel_gige_witness_stopped";

   Parent : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), "synthetic");
   Found  : Boolean := False;
   Saved  : S.Stack_Header;

   function Expected (ID : Interfaces.Unsigned_32) return S.Stack_Header
   is (Capability_ID      => IR.Create_UCI_ID ([15 => 41, others => 0], "test-volume"),
       Activity_ID        => IR.Create_UCI_ID ([15 => 42, others => 0], "test-recording"),
       Stack_ID           => ID,
       Packed_Pixels_Size => 24,
       Width              => 4,
       Height             => 3,
       Dead_Pixel_Mask    => 0,
       Platform_ID        => 1_234,
       Stack_Depth        => 2,
       TXA_FOM            => 3,
       Bit_Depth          => 8,
       Pixel_Depth        => 8);

   procedure Require (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Require;

   procedure Exercise (Cap : C.Channel_Capability) is
      Config   : constant S.Stacked_Config :=
        S.Create_Config (C.Channel_ID (Cap), C.Platform_ID (Cap), C.Sensor_Location (Cap));
      Stack    : S.Stacked_Channel := S.Open_With_Listener (Parent, Config, 2);
      View     : C.View := S.As_Channel (Stack);
      Host     : B.Host_Buffer := B.Open (Parent, 24, 1);
      Observer : S.Release_Observer := S.Observe_Automatic_Releases (Stack, 8);
      Event    : S.Automatic_Release_Event;
      Present  : Boolean;
      Lost     : Interfaces.Unsigned_64;
   begin
      C.Register_Buffer (View, Host);
      S.Enable (Stack);
      --  A single registered Buffer must be reusable even across queue drops.
      --  Each injection waits for the worker to reenter receive or stop.
      for ID in Interfaces.C.unsigned range 701 .. 703 loop
         Require (Deliver (ID) = 1, "GigE stopped or lost a delivery at stack" & ID'Image);
      end loop;
      Saved := S.Receive_Header (Stack);
      Require (Saved = Expected (701), "all twelve fields of the first stack header");
      Require (S.Receive_Header (Stack) = Expected (702), "FIFO second header");
      begin
         declare
            Unexpected : constant S.Stack_Header := S.Receive_Header (Stack);
         begin
            raise Program_Error with "overflow header entered FIFO:" & Unexpected.Stack_ID'Image;
         end;
      exception
         when IR.Timeout_Error =>
            null;
      end;
      Require (Deliver (704) = 1, "GigE did not continue after queue drain");
      Require (S.Receive_Header (Stack) = Expected (704), "recovered header");
      C.Disable (View);
      Require (Stopped = 1, "Disable did not retire the only recording stream");
      C.Unregister_Buffer (View, Host);
      B.Close (Host);
      C.Close (View);
      S.Close (Stack);
      for Delivery in 1 .. 4 loop
         S.Poll (Observer, Event, Present, Lost);
         Require
           (Present
            and then Lost = 0
            and then S.Reason (Event)
                     = (if Delivery = 3 then S.Header_Queue_Full else S.Header_Accepted)
            and then S.Release_Attempted (Event)
            and then S.Outcome (S.Result (Event)) = I.Released
            and then S.Has_Provider_Return (S.Result (Event))
            and then S.Provider_Return (S.Result (Event)) = 0,
            "GigE automatic release attribution or outcome");
      end loop;
      S.Poll (Observer, Event, Present, Lost);
      Require (not Present and then Lost = 0, "exactly four release results");
      S.Close (Observer);
   end Exercise;
begin
   for Cap of IR.Discovery.Capabilities (Parent) loop
      for Index in 1 .. C.Channel_Type_Count (Cap) loop
         if C.Channel_Type_At (Cap, Index) = C.Stacked_Image then
            Require
              (not Found and then C.Buffer_Size (Cap) = 24, "unexpected recording capability");
            Found := True;
            Exercise (Cap);
         end if;
      end loop;
   end loop;
   AMS.MEL.Close (Parent);
   Require
     (Found and then AMS.MEL.Shutdown (10_000), "missing stack source or incomplete shutdown");
   Require (Saved = Expected (701), "owned header after Session shutdown");
   Ada.Text_IO.Put_Line ("PASS: GigE SDK-free stack headers, saturation, recovery and shutdown");
end AMS_MEL_IR_GigE_Stacked_Witness;
