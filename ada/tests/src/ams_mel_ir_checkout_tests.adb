with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Image.Checkouts;
with Interfaces;

package body AMS_MEL_IR_Checkout_Tests is
   package IR renames AMS.MEL.IR;
   package I renames IR.Image;
   package Q renames IR.Image.Checkouts;
   use type I.Release_Kind, I.Image_Cleanup_Kind, I.Release_Return_Code;
   use type Interfaces.Unsigned_64;
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "checkout");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");

   procedure Exercise (Provider_Path, Scenario : String; Structured : Boolean := False) is
      Parent   : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "checkout021-" & Scenario);
      Image    : IR.Image_Stream :=
        IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
      Receiver : Q.Checkout_Receiver := Q.Open (Image, 2, 3);
      Object   : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
      View     : IR.Channel.View := IR.Image.As_Channel (Image);
      Failed   : constant Boolean :=
        Scenario in "fail" | "throw" | "result-throw" | "result-unknown" | "result-refusal";
      Saved    : I.Release_Result;
      procedure Poll (Milliseconds : Natural) is
      begin
         declare
            Unexpected : Q.Checkout_Lease := Q.Receive (Receiver, Milliseconds);
         begin
            Q.Close (Unexpected);
            raise Program_Error with "Timeout expected";
         end;
      exception
         when IR.Timeout_Error =>
            null;
      end Poll;
   begin
      Poll (0);
      Poll (1);
      IR.Buffer.Write_Storage (Object, 0, [1 .. 16 => 16#A5#]);
      IR.Channel.Register_Buffer (View, Object);
      IR.Start (Image);
      declare
         Request : IR.Channel.Return_Request := IR.Channel.Send_Keep_Alive (View);
         Lease   : Q.Checkout_Lease := Q.Receive (Receiver, 1000);
      begin
         IR.Channel.Close (Request);
         if not Q.Is_Open (Lease) or else Q.Counters (Receiver).Checkouts_Accepted /= 1 then
            raise Program_Error with "Opaque checkout ownership/counter mismatch";
         end if;
         Poll (0);
         IR.Channel.Disable (View);
         begin
            IR.Channel.Unregister_Buffer (View, Object);
            raise Program_Error with "Held lease allowed unregister";
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
         AMS.MEL.Close (Parent);
         if Structured then
            Q.Close_With_Result (Lease, Saved);
            declare
               Again : I.Release_Result;
            begin
               Q.Close_With_Result (Lease, Again);
               if I.Outcome (Again) /= I.No_Operation or else I.Has_Provider_Return (Again) then
                  raise Program_Error with "Closed checkout must not have a provider result";
               end if;
            end;
         else
            begin
               Q.Close (Lease);
               if Failed then
                  raise Program_Error with "Release failure expected";
               end if;
            exception
               when AMS.MEL.Provider_Error =>
                  if not Failed then
                     raise;
                  end if;
            end;
         end if;
         if Q.Is_Open (Lease) then
            raise Program_Error with "Close must consume a failed lease";
         end if;
         Q.Close (Lease);
      end;
      if Structured then
         if I.Image_Cleanup (Saved) /= I.Not_Observed then
            raise Program_Error with "Checkout must not report Image cleanup";
         end if;
         if Scenario = "result-throw" then
            if I.Outcome (Saved) /= I.Provider_Exception or else I.Has_Provider_Return (Saved) then
               raise Program_Error with "Expected provider exception without Return";
            end if;
            declare
               Code : I.Release_Return_Code;
            begin
               Code := I.Provider_Return (Saved);
               raise Program_Error with "Unexpected Return " & Code'Image;
            exception
               when Constraint_Error =>
                  null;
            end;
         else
            if I.Outcome (Saved) /= (if Failed then I.Provider_Refused else I.Released)
              or else not I.Has_Provider_Return (Saved)
              or else I.Provider_Return (Saved)
                      /= (if Scenario = "result-unknown"
                          then I.Release_Return_Code'Last
                          elsif Scenario = "result-refusal"
                          then 3
                          else 0)
            then
               raise Program_Error with "Checkout Return was not preserved";
            end if;
         end if;
      end if;
      if Failed then
         if Q.Counters (Receiver).Releases_Uncertain /= 1 then
            raise Program_Error with "Uncertain counter expected";
         end if;
         begin
            IR.Channel.Unregister_Buffer (View, Object);
            raise Program_Error with "Uncertain release allowed unregister";
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
      else
         if Q.Counters (Receiver).Releases_Succeeded /= 1 then
            raise Program_Error with "Exactly one release expected";
         end if;
         Q.Close (Receiver);
         IR.Channel.Unregister_Buffer (View, Object);
         IR.Buffer.Close (Object);
         IR.Close (Image);
      end if;
      Q.Close (Receiver);
      IR.Channel.Close (View);
   end Exercise;

   procedure Frame_Outcome (Provider_Path, Scenario : String) is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "release053-frame-" & Scenario);
      Stream : IR.Image_Stream :=
        IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 2, 16, 2));
      Saved  : I.Release_Result;
      Again  : I.Release_Result;
   begin
      IR.Start (Stream);
      declare
         Lease : I.Frame_Lease := I.Acquire_Frame (Stream, 1_000);
      begin
         IR.Close (Stream);
         AMS.MEL.Close (Parent);
         I.Close_With_Result (Lease, Saved);
         if I.Is_Open (Lease) or else I.Payload_Byte_Count (Lease) /= 0 then
            raise Program_Error with "Structured close must invalidate frame bytes";
         end if;
         I.Close_With_Result (Lease, Again);
         if I.Outcome (Again) /= I.No_Operation or else I.Has_Provider_Return (Again) then
            raise Program_Error with "Closed frame unexpectedly reported a Return";
         end if;
      end;
      if Scenario = "detach" then
         if I.Outcome (Saved) /= I.Released
           or else not I.Has_Provider_Return (Saved)
           or else I.Provider_Return (Saved) /= 0
           or else I.Image_Cleanup (Saved) /= I.Failed
         then
            raise Program_Error with "Release success must survive later detach failure";
         end if;
      elsif Scenario = "unknown" then
         if I.Outcome (Saved) /= I.Provider_Refused
           or else not I.Has_Provider_Return (Saved)
           or else I.Provider_Return (Saved) /= I.Release_Return_Code'Last
           or else I.Image_Cleanup (Saved) /= I.Deferred
         then
            raise Program_Error with "Unknown frame Return must survive retention";
         end if;
      elsif I.Outcome (Saved) /= I.Provider_Exception
        or else I.Has_Provider_Return (Saved)
        or else I.Image_Cleanup (Saved) /= I.Deferred
      then
         raise Program_Error with "Frame exception must not invent a Return or cleanup";
      end if;
   end Frame_Outcome;

   procedure Run (Provider_Path : String) is
   begin
      Exercise (Provider_Path, "normal");
      Exercise (Provider_Path, "fail");
      Exercise (Provider_Path, "throw");
      Exercise (Provider_Path, "result-success", Structured => True);
      Exercise (Provider_Path, "result-refusal", Structured => True);
      Exercise (Provider_Path, "result-throw", Structured => True);
      Exercise (Provider_Path, "result-unknown", Structured => True);
      Frame_Outcome (Provider_Path, "detach");
      Frame_Outcome (Provider_Path, "unknown");
      Frame_Outcome (Provider_Path, "throw");
      Ada.Text_IO.Put_Line ("Ada opaque checkout/release tests passed");
   end Run;
end AMS_MEL_IR_Checkout_Tests;
