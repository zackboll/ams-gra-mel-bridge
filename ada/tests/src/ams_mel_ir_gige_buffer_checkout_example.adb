with Ada.Command_Line;
with Ada.Exceptions;
with Ada.Text_IO;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Image.Checkouts;
with Interfaces.C;

procedure AMS_MEL_IR_GigE_Buffer_Checkout_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   package Checkout renames Image.Checkouts;
   package Channel renames IR.Channel;
   package Buffer renames IR.Buffer;
   package Exceptions renames Ada.Exceptions;
   use type Exceptions.Exception_Id;
   use type Interfaces.C.int, Interfaces.Unsigned_32, IR.UCI_ID;
   use type Channel.Pixel_Format, Channel.Channel_Type, Checkout.Diagnostic_Counters;
   use type Image.Release_Kind, Image.Release_Return_Code, Image.Image_Cleanup_Kind;
   use type IR.Close_Disposition, IR.Detach_Cleanup, IR.Detach_State;

   --  These are recording-driver observations only, not bridge or provider APIs.
   function Deliver
     (Product, Frame : Interfaces.C.unsigned; Drop : Interfaces.C.int) return Interfaces.C.int
   with Import, Convention => C, External_Name => "ams_mel_buffer_checkout_deliver";
   function Retired (Cycles : Interfaces.C.unsigned) return Interfaces.C.int
   with Import, Convention => C, External_Name => "ams_mel_buffer_checkout_retired";
   function Agreement_Refusal return Interfaces.C.int
   with Import, Convention => C, External_Name => "ams_mel_buffer_checkout_agreement_refusal";

   --  The public Ada checkout and Buffer paths expose a status and the untouched
   --  Return sentinel for a bridge-local rejection, not the native diagnostic.
   No_Provider_Return     : constant String := "; provider Return 4294967295";
   Invalid_Receiver       : constant String := "Checkout bridge status 1" & No_Provider_Return;
   Incompatible_Receiver  : constant String := "Checkout bridge status 11" & No_Provider_Return;
   Registration_Refused   : constant String :=
     "Buffer registration bridge status 11" & No_Provider_Return;
   Invalid_Buffer         : constant String :=
     "Buffer registration bridge status 1" & No_Provider_Return;
   Unregistration_Refused : constant String :=
     "Buffer unregistration bridge status 11" & No_Provider_Return;
   Buffer_Close_Refused   : constant String := "Buffer bridge status 11" & No_Provider_Return;
   No_Acquisition         : constant String :=
     "image receive unavailable on control-only attachment";
   Closed_Image           : constant String := "native full IR frame operation failed";

   type Profile is (Mono8, Mono16, Float32);
   type Fixture is record
      Product, Width, Height, Depth, Pitch, Capacity : Positive;
   end record;
   Spec : constant array (Profile) of Fixture :=
     [Mono8   => (100, 8, 5, 8, 8, 53),
      Mono16  => (300, 9, 4, 16, 18, 93),
      Float32 => (200, 13, 3, 32, 52, 197)];

   procedure Check (Condition : Boolean; What : String) is
   begin
      if not Condition then
         raise Program_Error with What;
      end if;
   end Check;

   procedure Unexpected_Acceptance (What : String; Cleanup : access procedure := null)
   with No_Return;

   procedure Unexpected_Acceptance (What : String; Cleanup : access procedure := null) is
   begin
      raise Program_Error with "unexpected acceptance: " & What;
   exception
      when Original : Program_Error =>
         begin
            if Cleanup /= null then
               Cleanup.all;
            end if;
         exception
            when Fault : others =>
               raise Program_Error
                 with
                   Exceptions.Exception_Message (Original)
                   & "; cleanup failed: "
                   & Exceptions.Exception_Name (Fault)
                   & ": "
                   & Exceptions.Exception_Message (Fault);
         end;
         raise;
   end Unexpected_Acceptance;

   procedure Check_Rejection
     (Actual             : Exceptions.Exception_Occurrence;
      What, Expected     : String;
      Opened             : Boolean := False;
      Expected_Exception : Exceptions.Exception_Id := AMS.MEL.Provider_Error'Identity) is
   begin
      if Opened or else Exceptions.Exception_Identity (Actual) /= Expected_Exception then
         Exceptions.Reraise_Occurrence (Actual);
      end if;
      Check
        (Exceptions.Exception_Message (Actual) = Expected,
         What
         & ": expected '"
         & Expected
         & "', got '"
         & Exceptions.Exception_Message (Actual)
         & "'");
   end Check_Rejection;

   procedure Reject
     (Action         : not null access procedure;
      What, Expected : String;
      Cleanup        : access procedure := null) is
   begin
      begin
         Action.all;
      exception
         when Error : AMS.MEL.Provider_Error =>
            Check_Rejection (Error, What, Expected);
            return;
      end;
      Unexpected_Acceptance (What, Cleanup);
   end Reject;

   function Identity (Instance : String; P : Profile) return IR.UCI_ID is
      Product : constant Positive := Spec (P).Product;
      Label   : constant String := Product'Image;
   begin
      return
        IR.Create_UCI_ID
          ([0      => 16#49#,
            14     => IR.Byte (Product / 256),
            15     => IR.Byte (Product mod 256),
            others => 0],
           Instance & "/image/" & Label (2 .. Label'Last));
   end Identity;

   procedure Check_Capability (Cap : Channel.Channel_Capability; ID : IR.UCI_ID; P : Profile) is
      S : Fixture renames Spec (P);
   begin
      Check
        (Channel.Channel_ID (Cap) = ID
         and then Channel.Channel_Type_Count (Cap) = 1
         and then Channel.Channel_Type_At (Cap, 1) = Channel.IRST_Image
         and then Channel.Format (Cap) = Channel.Mono
         and then Channel.Number_Of_Bands (Cap) = 1
         and then Channel.Width (Cap) = Interfaces.Unsigned_32 (S.Width)
         and then Channel.Height (Cap) = Interfaces.Unsigned_32 (S.Height)
         and then Channel.Bit_Depth (Cap) = Interfaces.Unsigned_32 (S.Depth)
         and then Channel.Row_Pitch (Cap) = Interfaces.Unsigned_32 (S.Pitch)
         and then Channel.Image_Size (Cap) = Interfaces.Unsigned_32 (S.Height * S.Pitch)
         and then Channel.Buffer_Size (Cap) = Channel.Image_Size (Cap),
         P'Image & " Image capability mismatch");
   end Check_Capability;

   function Discover
     (Parent : AMS.MEL.Session; ID : IR.UCI_ID; P : Profile) return Channel.Channel_Capability is
   begin
      for Cap of IR.Discovery.Capabilities (Parent) loop
         if Channel.Channel_ID (Cap) = ID then
            Check_Capability (Cap, ID, P);
            return Cap;
         end if;
      end loop;
      raise Program_Error with P'Image & " Image not discovered";
   end Discover;

   function Attach (Parent : AMS.MEL.Session; Instance : String; P : Profile) return IR.Image_Stream
   is
      ID  : constant IR.UCI_ID := Identity (Instance, P);
      Cap : constant Channel.Channel_Capability := Discover (Parent, ID, P);
   begin
      --  The Float32 consumer half is this fixed product/order agreement;
      --  the factory independently supplies the same provider setting. This
      --  is not negotiated by MEL or inferred from the advertised bit depth.
      --  Do NOT pass it to the full-acquisition overload: checkout is opaque.
      if P = Float32 then
         declare
            Agreement : constant Image.Float32_Agreement :=
              (Channel_ID => Identity (Instance, Float32), Order => Image.Little_Endian);
         begin
            return
              IR.Open_Image_Control
                (Parent,
                 IR.Create_Image_Control_Config
                   (Agreement.Channel_ID,
                    Channel.Platform_ID (Cap),
                    Channel.Sensor_Location (Cap)));
         end;
      end if;
      return
        IR.Open_Image_Control
          (Parent,
           IR.Create_Image_Control_Config
             (ID, Channel.Platform_ID (Cap), Channel.Sensor_Location (Cap)));
   end Attach;

   procedure Inject (P : Profile; Frame : Positive; Drop : Boolean := False) is
   begin
      Check
        (Deliver
           (Interfaces.C.unsigned (Spec (P).Product),
            Interfaces.C.unsigned (Frame),
            Boolean'Pos (Drop))
         = 1,
         P'Image & " unexpected delivery result for frame" & Frame'Image);
   end Inject;

   --  Limited owners are built in place. Only the call in the initialization
   --  can satisfy the oracle. The flag is set before closing a returned owner.
   procedure Reject_Receive (Receiver : Checkout.Checkout_Receiver; Empty : Boolean := False) is
      What   : constant String :=
        (if Empty
         then "receive from an empty checkout queue"
         else "checkout from an unopened or closed receiver");
      Opened : Boolean := False;
   begin
      declare
         Lease : Checkout.Checkout_Lease := Checkout.Receive (Receiver, 0);
         procedure Cleanup is
         begin
            Checkout.Close (Lease);
         end Cleanup;
      begin
         Opened := True;
         Unexpected_Acceptance (What, Cleanup'Access);
      end;
   exception
      when Error : others =>
         Check_Rejection
           (Error,
            What,
            (if Empty then "No opaque checkout available" else Invalid_Receiver),
            Opened,
            (if Empty then IR.Timeout_Error'Identity else AMS.MEL.Provider_Error'Identity));
   end Reject_Receive;

   procedure Expect_Empty (Receiver : Checkout.Checkout_Receiver) is
   begin
      Reject_Receive (Receiver, Empty => True);
   end Expect_Empty;

   procedure Check_Counts (Receiver : Checkout.Checkout_Receiver; Accepted, Released : Natural) is
   begin
      Check
        (Checkout.Counters (Receiver)
         = (Interfaces.Unsigned_64 (Accepted),
            Interfaces.Unsigned_64 (Accepted),
            0,
            0,
            Interfaces.Unsigned_64 (Released),
            0),
         "checkout counts changed on the wrong channel or lifecycle step");
   end Check_Counts;

   procedure Explicit_Return (Lease : in out Checkout.Checkout_Lease) is
      Result : Image.Release_Result;
   begin
      Check (Checkout.Is_Open (Lease), "no live lease to return");
      Checkout.Close_With_Result (Lease, Result);
      Check
        (not Checkout.Is_Open (Lease)
         and then Image.Outcome (Result) = Image.Released
         and then Image.Has_Provider_Return (Result)
         and then Image.Provider_Return (Result) = 0
         and then Image.Image_Cleanup (Result) = Image.Not_Observed,
         "expected provider Success independent of Image cleanup");
      Checkout.Close_With_Result (Lease, Result);
      Check
        (Image.Outcome (Result) = Image.No_Operation
         and then not Image.Has_Provider_Return (Result)
         and then Image.Image_Cleanup (Result) = Image.Not_Observed,
         "repeated Close reported a release or cleanup");
   end Explicit_Return;

   procedure Finalized_Return (Receiver : Checkout.Checkout_Receiver; P : Profile; Frame : Positive)
   is
   begin
      Inject (P, Frame);
      declare
         Lease : constant Checkout.Checkout_Lease := Checkout.Receive (Receiver, 2_000);
      begin
         Check (Checkout.Is_Open (Lease), "expected checkout before finalization");
      end;
   end Finalized_Return;

   procedure Detach (Stream : in out IR.Image_Stream; View : in out Channel.View) is
      Result : IR.Detach_Result;
      Ticket : IR.Detach_Observation;
   begin
      IR.Close_With_Result (Stream, Result, Ticket);
      Check
        (not IR.Is_Open (Stream)
         and then Result.Disposition = IR.Owner_Consumed
         and then IR.State (Result.Attempt) = IR.Returned
         and then IR.Provider_Return (Result.Attempt) = 0
         and then Result.Cleanup = IR.Cleanup_Succeeded
         and then not Result.Disable_Failed,
         "Image detach/cleanup did not succeed independently");
      Channel.Close (View);
      Check (not Channel.Is_Open (View), "channel view did not close");
   end Detach;

   procedure Finish
     (View     : Channel.View;
      Receiver : in out Checkout.Checkout_Receiver;
      Object   : in out Buffer.Host_Buffer;
      P        : Profile;
      Context  : Long_Long_Integer) is
   begin
      Checkout.Close (Receiver);
      Channel.Unregister_Buffer (View, Object);
      Check
        (Buffer.Is_Open (Object)
         and then Buffer.Size_Bytes (Object) = Spec (P).Capacity
         and then Buffer.User_Context (Object) = Context,
         "unregister did not return independent ownership of the application Buffer");
      Buffer.Close (Object);
      Check (not Buffer.Is_Open (Object), "application Buffer did not close");
   end Finish;

   procedure Run
     (Parent : AMS.MEL.Session; Instance : String; First, Peer : Profile; Pair : Boolean)
   is
      A  : IR.Image_Stream := Attach (Parent, Instance, First);
      AV : Channel.View := Image.As_Channel (A);
      AB : Buffer.Host_Buffer := Buffer.Open (Parent, Spec (First).Capacity, -31);

      procedure Register_A is
      begin
         Channel.Register_Buffer (AV, AB);
      end Register_A;

      procedure Reject_Frame (What, Expected : String) is
         Opened : Boolean := False;
      begin
         declare
            Frame : Image.Frame_Lease := Image.Acquire_Frame (A, 0);
            procedure Cleanup is
            begin
               Image.Close (Frame);
            end Cleanup;
         begin
            Opened := True;
            Unexpected_Acceptance (What, Cleanup'Access);
         end;
      exception
         when Error : AMS.MEL.Provider_Error =>
            Check_Rejection (Error, What, Expected, Opened);
      end Reject_Frame;

      procedure Close_A_Buffer is
      begin
         Buffer.Close (AB);
      end Close_A_Buffer;

      procedure Unregister_A is
      begin
         Channel.Unregister_Buffer (AV, AB);
      end Unregister_A;

      procedure Complete_A (Receiver : in out Checkout.Checkout_Receiver) is
      begin
         Finalized_Return (Receiver, First, 3);
         Check_Counts (Receiver, 2, 2);
         Inject (First, 4);
         declare
            Held : Checkout.Checkout_Lease := Checkout.Receive (Receiver, 2_000);
            procedure Cleanup_Held is
            begin
               --  The lease is still ours even if the preceding ownership
               --  check unexpectedly succeeds. The bridge consumes it once.
               Checkout.Close (Held);
            end Cleanup_Held;
         begin
            Check_Counts (Receiver, 3, 2);
            Checkout.Close (Receiver);
            Reject_Receive (Receiver);
            Check (Checkout.Is_Open (Held), "receiver Close consumed an independent lease");
            Inject (First, 5, Drop => True);
            Channel.Disable (AV);
            Reject
              (Unregister_A'Access,
               "unregister while disabled with a held checkout",
               Unregistration_Refused,
               Cleanup => Cleanup_Held'Access);
            Reject
              (Close_A_Buffer'Access,
               "close registered Buffer with held checkout",
               Buffer_Close_Refused,
               Cleanup => Cleanup_Held'Access);
            Check (Buffer.Is_Open (AB), "refused close consumed the Buffer");
            Explicit_Return (Held);
         end;
         Finish (AV, Receiver, AB, First, -31);
         Reject (Register_A'Access, "register a closed Buffer", Invalid_Buffer);
         Detach (A, AV);
         Reject_Frame ("acquire on a closed Image owner", Closed_Image);
      end Complete_A;
   begin
      Check_Capability (Channel.Capabilities (AV), Identity (Instance, First), First);
      declare
         Unopened : Checkout.Checkout_Receiver;
      begin
         Reject_Receive (Unopened);
      end;
      Buffer.Set_Flags (AB, [Buffer.Host]);
      Register_A;
      Reject
        (Register_A'Access,
         "duplicate registration",
         Registration_Refused,
         Cleanup => Unregister_A'Access);
      declare
         AR : Checkout.Checkout_Receiver := Checkout.Open (A, 1, 1);
      begin
         if Pair then
            declare
               B  : IR.Image_Stream := Attach (Parent, Instance, Peer);
               BV : Channel.View := Image.As_Channel (B);
               BB : Buffer.Host_Buffer := Buffer.Open (Parent, Spec (Peer).Capacity, -47);
               procedure Cross_Unregister is
               begin
                  Channel.Unregister_Buffer (BV, AB);
               end Cross_Unregister;
            begin
               Check_Capability (Channel.Capabilities (BV), Identity (Instance, Peer), Peer);
               Reject
                 (Cross_Unregister'Access,
                  "unregister the first Buffer using its peer channel",
                  Unregistration_Refused);
               Buffer.Set_Flags (BB, [Buffer.Host]);
               Channel.Register_Buffer (BV, BB);
               declare
                  BR : Checkout.Checkout_Receiver := Checkout.Open (B, 1, 1);
               begin
                  IR.Start (A);
                  IR.Start (B);
                  Reject_Frame ("pixel acquisition on a control-only owner", No_Acquisition);
                  Inject (First, 1);
                  declare
                     AL : Checkout.Checkout_Lease := Checkout.Receive (AR, 2_000);
                  begin
                     Expect_Empty (BR);
                     Check_Counts (BR, 0, 0);
                     Inject (Peer, 1);
                     declare
                        BL : Checkout.Checkout_Lease := Checkout.Receive (BR, 2_000);
                     begin
                        Explicit_Return (BL);
                     end;
                     Finalized_Return (BR, Peer, 2);
                     Check_Counts (BR, 2, 2);
                     Inject (First, 2, Drop => True);
                     Expect_Empty (AR);
                     Check_Counts (AR, 1, 0);
                     Explicit_Return (AL);
                  end;
                  Complete_A (AR);
                  Check_Counts (BR, 2, 2);
                  Finalized_Return (BR, Peer, 3);
                  Check_Counts (BR, 3, 3);
                  Channel.Disable (BV);
                  Finish (BV, BR, BB, Peer, -47);
                  Detach (B, BV);
               end;
            end;
         else
            IR.Start (A);
            Reject_Frame ("pixel acquisition on a control-only owner", No_Acquisition);
            Inject (First, 1);
            declare
               Lease : Checkout.Checkout_Lease := Checkout.Receive (AR, 2_000);
            begin
               Inject (First, 2, Drop => True);
               Expect_Empty (AR);
               Check_Counts (AR, 1, 0);
               Explicit_Return (Lease);
            end;
            Complete_A (AR);
         end if;
      end;
   end Run;

   procedure Reject_Incompatible_Acquisition (Parent : AMS.MEL.Session; Instance : String) is
      ID     : constant IR.UCI_ID := Identity (Instance, Mono8);
      Cap    : constant Channel.Channel_Capability := Discover (Parent, ID, Mono8);
      Extent : constant Positive := Spec (Mono8).Width * Spec (Mono8).Height;
      Stream : IR.Image_Stream :=
        IR.Open_Image_Stream
          (Parent,
           IR.Create_Image_Config
             (ID, Channel.Platform_ID (Cap), Channel.Sensor_Location (Cap), 1, Extent, 1));
      View   : Channel.View := Image.As_Channel (Stream);
      Short  : Buffer.Host_Buffer := Buffer.Open (Parent, Extent - 1, -53);
      procedure Register_Short is
      begin
         Channel.Register_Buffer (View, Short);
      end Register_Short;
      procedure Unregister_Short is
      begin
         Channel.Unregister_Buffer (View, Short);
      end Unregister_Short;
      procedure Reject_Install is
         What   : constant String := "opaque receiver on a full-acquisition owner";
         Opened : Boolean := False;
      begin
         declare
            Receiver : Checkout.Checkout_Receiver := Checkout.Open (Stream, 1, 1);
            procedure Cleanup is
            begin
               Checkout.Close (Receiver);
            end Cleanup;
         begin
            Opened := True;
            Unexpected_Acceptance (What, Cleanup'Access);
         end;
      exception
         when Error : AMS.MEL.Provider_Error =>
            Check_Rejection (Error, What, Incompatible_Receiver, Opened);
      end Reject_Install;
   begin
      Buffer.Set_Flags (Short, [Buffer.Host]);
      Reject
        (Register_Short'Access,
         "undersized application Buffer for full acquisition",
         Registration_Refused,
         Cleanup => Unregister_Short'Access);
      Reject_Install;
      Buffer.Close (Short); -- Rejected locally; there is no uncertain registration to retry.
      Detach (Stream, View);
   end Reject_Incompatible_Acquisition;
begin
   Check (Ada.Command_Line.Argument_Count = 2, "usage: example PROVIDER FIXTURE_MODE");
   declare
      Path : constant String := Ada.Command_Line.Argument (1);
      Mode : constant String := Ada.Command_Line.Argument (2);
      procedure Reject_Session is
         What   : constant String := Mode & " Float32 Session open";
         Opened : Boolean := False;
      begin
         declare
            Session : AMS.MEL.Session := AMS.MEL.Open (Path, Mode);
            procedure Cleanup is
            begin
               AMS.MEL.Close (Session);
            end Cleanup;
         begin
            Opened := True;
            Unexpected_Acceptance (What, Cleanup'Access);
         end;
      exception
         when Error : AMS.MEL.Provider_Error =>
            Check_Rejection (Error, What, "Control::init failed", Opened);
      end Reject_Session;
   begin
      if Mode in "missing-agreement" | "wrong-agreement" then
         Reject_Session;
         Check
           (Agreement_Refusal = (if Mode = "missing-agreement" then 1 else 2),
            Mode & ": did not observe the expected provider Float32 diagnostic");
      else
         declare
            Session : AMS.MEL.Session := AMS.MEL.Open (Path, Mode);
            First   : constant Profile :=
              (if Mode = "mono8"
               then Mono8
               elsif Mode in "float32" | "mixed-reversed"
               then Float32
               else Mono16);
            Peer    : constant Profile := (if First = Float32 then Mono16 else Float32);
         begin
            if Mode = "incompatible-acquisition" then
               Reject_Incompatible_Acquisition (Session, Mode);
            else
               Check
                 (Mode in "mono8" | "mono16" | "float32" | "mixed" | "mixed-reversed",
                  "unknown mode");
               Run (Session, Mode, First, Peer, Mode in "mixed" | "mixed-reversed");
            end if;
            AMS.MEL.Close (Session);
            Check (not AMS.MEL.Is_Open (Session), "Session did not close");
         end;
      end if;
      Check (AMS.MEL.Shutdown (10_000), "provider shutdown did not complete");
      Check
        (Retired
           (if Mode in "incompatible-acquisition" | "missing-agreement" | "wrong-agreement"
            then 0
            else 1)
         = 1,
         "provider manager, device, source receiver or lease was not retired");
      Ada.Text_IO.Put_Line (Mode & " opaque checkout witness passed");
   end;
end AMS_MEL_IR_GigE_Buffer_Checkout_Example;
