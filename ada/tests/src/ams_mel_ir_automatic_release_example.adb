with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Image.Checkouts;
with Interfaces;

procedure AMS_MEL_IR_Automatic_Release_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   package Checkouts renames Image.Checkouts;
   use type Image.Automatic_Release_Reason, Image.Release_Kind, Image.Image_Cleanup_Kind;
   use type Image.Release_Return_Code, Interfaces.Unsigned_64;

   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "automatic-release");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Path     : constant String := Ada.Command_Line.Argument (1);

   procedure Require (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Require;

   procedure Expect
     (Observer : Image.Release_Observer;
      Reason   : Image.Automatic_Release_Reason;
      Kind     : Image.Release_Kind := Image.Released;
      Code     : Image.Release_Return_Code := 0;
      Loss     : Interfaces.Unsigned_64 := 0;
      Attempt  : Boolean := True)
   is
      Event  : Image.Automatic_Release_Event;
      Found  : Boolean;
      Lost   : Interfaces.Unsigned_64;
      Result : Image.Release_Result;
   begin
      Image.Poll (Observer, Event, Found, Lost);
      Require (Found and Lost = Loss, "Missing release or incorrect loss count");
      Result := Image.Result (Event);
      Require (Image.Reason (Event) = Reason, "Wrong automatic release reason");
      Require (Image.Outcome (Result) = Kind, "Wrong automatic release outcome");
      Require (Image.Release_Attempted (Event) = Attempt, "Incorrect provider attempt flag");
      Require (Image.Image_Cleanup (Result) = Image.Not_Observed, "Unexpected cleanup result");
      Require
        (Image.Has_Provider_Return (Result) = (Kind in Image.Released | Image.Provider_Refused),
         "Wrong Return presence");
      if Image.Has_Provider_Return (Result) then
         Require (Image.Provider_Return (Result) = Code, "Provider Return was not preserved");
      end if;
   end Expect;

   procedure Empty (Observer : Image.Release_Observer; Loss : Interfaces.Unsigned_64 := 0) is
      Event : Image.Automatic_Release_Event;
      Found : Boolean;
      Lost  : Interfaces.Unsigned_64;
   begin
      Image.Poll (Observer, Event, Found, Lost);
      Require (not Found and Lost = Loss, "Unexpected automatic observation or loss count");
   end Empty;

   procedure Run_Acquisition (Mode : String) is
      Retained : constant Boolean := Mode in "unknown" | "throw" | "unattempted";
      Parent   : AMS.MEL.Session :=
        AMS.MEL.Open
          (Path,
           (if Mode in "unknown" | "throw"
            then "release053-frame-" & Mode
            elsif Mode in "unattempted" | "snapshot-cleanup"
            then "release053-frame-single"
            else "release053-frame-deferred"));
      Stream   : IR.Image_Stream :=
        IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 2, 16, 2));
      Observer : constant Image.Release_Observer :=
        Image.Observe_Automatic_Releases (Stream, (if Mode = "saturated" then 1 else 4));
   begin
      IR.Start (Stream);
      begin
         declare
            Frame : constant Image.Full_Frame := Image.Receive (Stream, 1_000);
         begin
            Require (Mode /= "snapshot-cleanup", "Invalid snapshot was accepted");
            Require (Image.Pixel_Count (Frame) = 12, "Owned image copy changed");
         end;
      exception
         when AMS.MEL.Provider_Error =>
            if Mode /= "snapshot-cleanup" then
               raise;
            end if;
      end;
      if Mode = "finalize" then
         declare
            Frame : constant Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
         begin
            Require (Image.Is_Open (Frame), "Frame lease was not acquired");
            IR.Close (Stream);
            AMS.MEL.Close (Parent);
            Expect (Observer, Image.Owned_Copy);
            Empty (Observer);
         end;
         Expect (Observer, Image.Lease_Finalized);
      else
         begin
            IR.Close (Stream);
            Require (not Retained, "Legacy Image Close should report uncertain ownership");
         exception
            when AMS.MEL.Provider_Error =>
               if not Retained then
                  raise;
               end if;
         end;
         AMS.MEL.Close (Parent);
         if Mode = "unknown" then
            Expect
              (Observer, Image.Owned_Copy, Image.Provider_Refused, Image.Release_Return_Code'Last);
         elsif Mode = "throw" then
            Expect (Observer, Image.Owned_Copy, Image.Provider_Exception);
         elsif Mode = "unattempted" then
            Expect (Observer, Image.Owned_Copy, Image.Uncertain, Attempt => False);
         elsif Mode = "snapshot-cleanup" then
            Expect (Observer, Image.Snapshot_Cleanup);
         elsif Mode = "saturated" then
            Expect (Observer, Image.Owned_Copy, Loss => 1);
         else
            Expect (Observer, Image.Owned_Copy);
            Expect (Observer, Image.Queue_Drain);
         end if;
      end if;
      Empty (Observer, (if Mode = "saturated" then 1 else 0));
      Require
        (AMS.MEL.Shutdown (if Retained then 0 else 2_000) /= Retained,
         "Unexpected shutdown with live data observer");
   end Run_Acquisition;

   procedure Run_Checkout is
      Parent   : AMS.MEL.Session := AMS.MEL.Open (Path, "checkout021-automatic-ada");
      Stream   : IR.Image_Stream :=
        IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
      Receiver : Checkouts.Checkout_Receiver := Checkouts.Open (Stream, 2, 3);
      Observer : Image.Release_Observer := Image.Observe_Automatic_Releases (Stream, 4);
      Storage  : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      View     : constant IR.Channel.View := Image.As_Channel (Stream);
   begin
      IR.Buffer.Write_Storage (Storage, 0, [1 .. 16 => 16#A5#]);
      IR.Channel.Register_Buffer (View, Storage);
      IR.Start (Stream);
      for Implicit in reverse Boolean loop
         declare
            Request : IR.Channel.Return_Request := IR.Channel.Send_Keep_Alive (View);
            Lease   : Checkouts.Checkout_Lease := Checkouts.Receive (Receiver, 1_000);
            Result  : Image.Release_Result;
         begin
            IR.Channel.Close (Request);
            if not Implicit then
               Checkouts.Close_With_Result (Lease, Result);
               Require
                 (Image.Outcome (Result) = Image.Released
                  and then Image.Provider_Return (Result) = 0,
                  "Explicit result changed");
            end if;
            Empty (Observer);
         end;
         if Implicit then
            Expect (Observer, Image.Lease_Finalized);
         end if;
      end loop;
      Require
        (Checkouts.Counters (Receiver).Releases_Succeeded = 2, "Expected exactly two returns");
      Image.Close (Observer);
      IR.Channel.Disable (View);
      Checkouts.Close (Receiver);
      IR.Channel.Unregister_Buffer (View, Storage);
      IR.Buffer.Close (Storage);
      IR.Close (Stream);
      AMS.MEL.Close (Parent);
      Require (AMS.MEL.Shutdown (2_000), "Host buffer cleanup must not add a checkout");
   end Run_Checkout;

   Mode : constant String :=
     (if Ada.Command_Line.Argument_Count > 1 then Ada.Command_Line.Argument (2) else "copy");
begin
   if Mode = "checkout" then
      Run_Checkout;
   else
      Run_Acquisition (Mode);
   end if;
   Ada.Text_IO.Put_Line ("Automatic Image release observations: " & Mode);
end AMS_MEL_IR_Automatic_Release_Example;
