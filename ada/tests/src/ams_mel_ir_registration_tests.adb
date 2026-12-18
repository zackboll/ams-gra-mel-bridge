with Ada.Text_IO;
with Interfaces;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.C2;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Health_Status;
with AMS.MEL.IR.Instrumentation;
with AMS.MEL.IR.Stacked_Image;
with AMS.MEL.IR.Scheduling;
with AMS.MEL.IR.Track;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Channel.Metadata;
with AMS.MEL.IR.C2.Metadata;

package body AMS_MEL_IR_Registration_Tests is
   package IR renames AMS.MEL.IR;
   package B renames IR.Buffer;
   package V renames IR.Channel;
   use type IR.Pixel_Array;
   use type Interfaces.Unsigned_32;
   use type B.Flag_Array;
   use type V.Comms_Test_Report;
   use type V.Channel_Type;
   use type IR.C2.Metadata.Metadata_Kind;
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "registration020");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");

   procedure Exercise (Provider_Path : String; Family : Positive; Refusal : Boolean) is
      Session         : AMS.MEL.Session :=
        AMS.MEL.Open
          (Provider_Path,
           (if Refusal then "registration020-register-retained" else "registration020-ada"));
      C2              : IR.C2.Control_Channel :=
        IR.C2.Open (Session, IR.C2.Create_Config (ID, ID, Location));
      Health          : IR.Health_Status.Health_Channel :=
        IR.Health_Status.Open (Session, IR.Health_Status.Create_Config (ID, ID, Location));
      Stacked         : IR.Stacked_Image.Stacked_Channel :=
        IR.Stacked_Image.Open (Session, IR.Stacked_Image.Create_Config (ID, ID, Location));
      Scheduling      : IR.Scheduling.Scheduling_Channel :=
        IR.Scheduling.Open (Session, IR.Scheduling.Create_Config (ID, ID, Location));
      Instrumentation : IR.Instrumentation.Instrumentation_Channel :=
        IR.Instrumentation.Open (Session, IR.Instrumentation.Create_Config (ID, ID, Location));
      Track           : IR.Track.Track_Channel :=
        IR.Track.Open (Session, IR.Track.Create_Config (ID, ID, Location));
      Image           : IR.Image_Stream :=
        IR.Open_Image_Control (Session, IR.Create_Image_Control_Config (ID, ID, Location));
      Other           : IR.C2.Control_Channel :=
        IR.C2.Open (Session, IR.C2.Create_Config (ID, ID, Location));
      Object          : B.Host_Buffer := B.Open (Session, 16, -20);
      Independent     : B.Host_Buffer := B.Open (Session, 16, 42);
      Pattern         : constant IR.Pixel_Array (3 .. 18) := [others => 16#A5#];

      function Open_View return V.View is
      begin
         case Family is
            when 1      =>
               return IR.C2.As_Channel (C2);

            when 2      =>
               return IR.Health_Status.As_Channel (Health);

            when 3      =>
               return IR.Stacked_Image.As_Channel (Stacked);

            when 5      =>
               return IR.Scheduling.As_Channel (Scheduling);

            when 6      =>
               return IR.Instrumentation.As_Channel (Instrumentation);

            when 7      =>
               return IR.Track.As_Channel (Track);

            when others =>
               return IR.Image.As_Channel (Image);
         end case;
      end Open_View;

      procedure Enable is
      begin
         case Family is
            when 1      =>
               IR.C2.Enable (C2);

            when 2      =>
               IR.Health_Status.Enable (Health);

            when 3      =>
               IR.Stacked_Image.Enable (Stacked);

            when 5      =>
               IR.Scheduling.Enable (Scheduling);

            when 6      =>
               IR.Instrumentation.Enable (Instrumentation);

            when 7      =>
               IR.Track.Enable (Track);

            when others =>
               IR.Start (Image);
         end case;
      end Enable;

      procedure Close_Typed is
      begin
         case Family is
            when 1      =>
               IR.C2.Close (C2);

            when 2      =>
               IR.Health_Status.Close (Health);

            when 3      =>
               IR.Stacked_Image.Close (Stacked);

            when 5      =>
               IR.Scheduling.Close (Scheduling);

            when 6      =>
               IR.Instrumentation.Close (Instrumentation);

            when 7      =>
               IR.Track.Close (Track);

            when others =>
               IR.Close (Image);
         end case;
      end Close_Typed;
   begin
      B.Write_Storage (Object, 0, Pattern);
      B.Set_Flags (Object, [B.Host]);
      if B.User_Context (Object) /= -20
        or B.User_Context (Independent) /= 42
        or B.Read_Storage (Independent, 0, 16) /= [1 .. 16 => 0]
      then
         raise Program_Error with "Buffer identity or context changed";
      end if;
      declare
         View   : V.View := Open_View;
         Second : V.View := Open_View;
         Wrong  : V.View := IR.C2.As_Channel (Other);
      begin
         if Refusal then
            begin
               V.Register_Buffer (View, Object);
               raise Program_Error with "provider refusal became success";
            exception
               when AMS.MEL.Provider_Error =>
                  null;
            end;
         else
            V.Register_Buffer (View, Object);
         end if;
         for Operation in 1 .. 7 loop
            begin
               case Operation is
                  when 1      =>
                     V.Register_Buffer (View, Object);

                  when 2      =>
                     V.Register_Buffer (Second, Object);

                  when 3      =>
                     V.Unregister_Buffer (Wrong, Object);

                  when 4      =>
                     B.Close (Object);

                  when 5      =>
                     Close_Typed;

                  when 6      =>
                     B.Write_Storage (Object, 0, Pattern);

                  when others =>
                     declare
                        Unexpected : constant B.Buffer_Addresses := B.Observe_Addresses (Object);
                     begin
                        raise Program_Error
                          with
                            "observation escaped registration: "
                            & Unexpected.Buffer_Start.Location'Image;
                     end;
               end case;
               raise Program_Error with "unsafe registration operation accepted";
            exception
               when AMS.MEL.Provider_Error =>
                  null;
            end;
         end loop;
         if not B.Is_Open (Object) then
            raise Program_Error with "rejected Close lost Buffer handle";
         end if;
         if Family = 5 and then not IR.Scheduling.Is_Open (Scheduling) then
            raise Program_Error with "rejected Close consumed Scheduling owner";
         end if;
         if Family = 6 and then not IR.Instrumentation.Is_Open (Instrumentation) then
            raise Program_Error with "rejected Close consumed Instrumentation owner";
         end if;
         if Family = 7 and then not IR.Track.Is_Open (Track) then
            raise Program_Error with "rejected Close consumed Track owner";
         end if;
         AMS.MEL.Close (Session);
         if not Refusal then
            for Cycle in 1 .. 3 loop
               Enable;
               begin
                  V.Unregister_Buffer (View, Object);
                  raise Program_Error with "enabled unregister accepted";
               exception
                  when AMS.MEL.Provider_Error =>
                     null;
               end;
               V.Disable (View);
            end loop;
         end if;
         V.Unregister_Buffer (Second, Object);
         if B.Read_Storage (Object, 0, 16) /= Pattern
           or else not B.Properties (Object).Buffer_Address_Matches
           or else B.Flags (Object) /= [B.Host]
         then
            raise Program_Error with "storage changed or moved";
         end if;
         B.Close (Object);
         B.Close (Independent);
         Close_Typed;
         V.Close (View);
         V.Close (Second);
         V.Close (Wrong);
      end;
      IR.C2.Close (Other);
      IR.C2.Close (C2);
      IR.Health_Status.Close (Health);
      IR.Stacked_Image.Close (Stacked);
      IR.Scheduling.Close (Scheduling);
      IR.Instrumentation.Close (Instrumentation);
      IR.Track.Close (Track);
      IR.Close (Image);
   end Exercise;

   type Reconciliation_Family is (Scheduling, Instrumentation, Track);

   procedure Reconciliation (Provider_Path : String; Family : Reconciliation_Family) is
      Session               : AMS.MEL.Session :=
        AMS.MEL.Open
          (Provider_Path,
           (case Family is
              when Scheduling      => "registration020-scheduling-ada-reconcile",
              when Instrumentation => "registration020-instrumentation-ada-reconcile",
              when Track           => "registration020-track-ada-reconcile"));
      Scheduling_Owner      : IR.Scheduling.Scheduling_Channel :=
        IR.Scheduling.Open (Session, IR.Scheduling.Create_Config (ID, ID, Location));
      Instrumentation_Owner : IR.Instrumentation.Instrumentation_Channel :=
        IR.Instrumentation.Open (Session, IR.Instrumentation.Create_Config (ID, ID, Location));
      Track_Owner           : IR.Track.Track_Channel :=
        IR.Track.Open (Session, IR.Track.Create_Config (ID, ID, Location));

      --  Return the weak view directly. A conditional-expression initializer
      --  lets GNAT finalize the temporary view and close its native handle.
      function Open_View return V.View is
      begin
         case Family is
            when Scheduling      =>
               return IR.Scheduling.As_Channel (Scheduling_Owner);

            when Instrumentation =>
               return IR.Instrumentation.As_Channel (Instrumentation_Owner);

            when Track           =>
               return IR.Track.As_Channel (Track_Owner);
         end case;
      end Open_View;

      View    : V.View := Open_View;
      Object  : B.Host_Buffer := B.Open (Session, 16, -20);
      Pattern : constant IR.Pixel_Array (1 .. 16) := [others => 16#A5#];

      procedure Enable is
      begin
         case Family is
            when Scheduling      =>
               IR.Scheduling.Enable (Scheduling_Owner);

            when Instrumentation =>
               IR.Instrumentation.Enable (Instrumentation_Owner);

            when Track           =>
               IR.Track.Enable (Track_Owner);
         end case;
      end Enable;

      procedure Close is
      begin
         case Family is
            when Scheduling      =>
               IR.Scheduling.Close (Scheduling_Owner);

            when Instrumentation =>
               IR.Instrumentation.Close (Instrumentation_Owner);

            when Track           =>
               IR.Track.Close (Track_Owner);
         end case;
      end Close;
   begin
      B.Write_Storage (Object, 0, Pattern);
      B.Set_Flags (Object, [B.Host]);
      V.Register_Buffer (View, Object);
      Enable;
      AMS.MEL.Close (Session);
      V.Disable (View);
      V.Unregister_Buffer (View, Object);
      for Operation in 1 .. 7 loop
         begin
            case Operation is
               when 1      =>
                  Close;

               when 2      =>
                  Enable;

               when 3      =>
                  B.Close (Object);

               when 4      =>
                  V.Unregister_Buffer (View, Object);

               when 5      =>
                  B.Write_Storage (Object, 0, Pattern);

               when 6      =>
                  B.Set_Flags (Object, [B.Host]);

               when others =>
                  if B.Properties (Object).Buffer_Address_Matches then
                     raise Program_Error with "properties escaped reconciliation";
                  end if;
            end case;
            raise Program_Error with "extra provider ownership was ignored";
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
      end loop;
      if (case Family is
            when Scheduling      => not IR.Scheduling.Is_Open (Scheduling_Owner),
            when Instrumentation => not IR.Instrumentation.Is_Open (Instrumentation_Owner),
            when Track           => not IR.Track.Is_Open (Track_Owner))
        or else not B.Is_Open (Object)
      then
         raise Program_Error with "reconciliation consumed a public owner";
      end if;
      --  This fixture releases its extra shared owner during capability query.
      --  The subsequent Buffer access reconciles without calling unregister again.
      declare
         Snapshot : constant V.Channel_Capability := V.Capabilities (View);
      begin
         if V.Task_Schedule_Depth (Snapshot) /= (if Family = Scheduling then 23 else 17)
           or else (Family = Track
                    and then (V.Channel_Type_Count (Snapshot) /= 1
                              or else V.Channel_Type_At (Snapshot, 1) /= V.IRST_Track))
         then
            raise Program_Error with "unexpected capability snapshot during reconciliation";
         end if;
      end;
      if B.User_Context (Object) /= -20
        or else B.Flags (Object) /= [B.Host]
        or else B.Read_Storage (Object, 0, 16) /= Pattern
      then
         raise Program_Error with "restored Buffer identity, flags or bytes changed";
      end if;
      Close;
      B.Close (Object);
      V.Close (View);
      IR.Scheduling.Close (Scheduling_Owner);
      IR.Instrumentation.Close (Instrumentation_Owner);
      IR.Track.Close (Track_Owner);
   end Reconciliation;

   procedure Reentrant_Metadata (Provider_Path : String) is
      Session : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, "registration020-ada");
      C2      : IR.C2.Control_Channel :=
        IR.C2.Open (Session, IR.C2.Create_Config (ID, ID, Location));
      Health  : IR.Health_Status.Health_Channel :=
        IR.Health_Status.Open (Session, IR.Health_Status.Create_Config (ID, ID, Location));
      CV      : V.View := IR.C2.As_Channel (C2);
      HV      : V.View := IR.Health_Status.As_Channel (Health);
      CM      : IR.C2.Metadata.Metadata_Stream := IR.C2.Metadata.Open (C2);
      HM      : V.Metadata.Comms_Metadata_Stream := V.Metadata.Open (HV);
      Object  : B.Host_Buffer := B.Open (Session, 16, -20);
   begin
      IR.C2.Metadata.Enable_Comms_Test_Events (CM);
      V.Register_Buffer (CV, Object);
      declare
         Event : constant IR.C2.Metadata.Metadata_Event := IR.C2.Metadata.Receive (CM);
      begin
         if IR.C2.Metadata.Kind (Event) /= IR.C2.Metadata.Channel_Comms_Test_Event
           or else IR.C2.Metadata.Comms_Test (Event) /= (20, 1)
           or else V.Metadata.Receive (HM) /= (20, 1)
         then
            raise Program_Error with "synchronous registration metadata reentry";
         end if;
      end;
      V.Unregister_Buffer (CV, Object);
      declare
         Event : constant IR.C2.Metadata.Metadata_Event := IR.C2.Metadata.Receive (CM);
      begin
         if IR.C2.Metadata.Comms_Test (Event) /= (20, 2) or else V.Metadata.Receive (HM) /= (20, 2)
         then
            raise Program_Error with "synchronous unregister metadata reentry";
         end if;
      end;
      B.Close (Object);
      V.Metadata.Close (HM);
      IR.C2.Metadata.Close (CM);
      V.Close (CV);
      V.Close (HV);
      IR.C2.Close (C2);
      IR.Health_Status.Close (Health);
      AMS.MEL.Close (Session);
   end Reentrant_Metadata;

   procedure Acquisition (Provider_Path : String) is
      package Image renames IR.Image;
      Parent : AMS.MEL.Session :=
        AMS.MEL.Open (Provider_Path, "registration020-acquisition-pixel-cycles");
      Stream : IR.Image_Stream :=
        IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 1, 16, 2));
      Weak   : constant V.View := Image.As_Channel (Stream);
      Object : B.Host_Buffer := B.Open (Parent, 16, -20);
      procedure Blocked is
      begin
         V.Unregister_Buffer (Weak, Object);
         raise Program_Error with "unsafe Image unregister";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end Blocked;
   begin
      V.Register_Buffer (Weak, Object);
      AMS.MEL.Close (Parent);
      for Cycle in 1 .. 2 loop
         IR.Start (Stream);
         Blocked;
         begin
            B.Add_Flag (Object, B.Host);
            raise Program_Error with "registered Image Buffer allowed flag mutation";
         exception
            when AMS.MEL.Provider_Error =>
               null;
         end;
         begin
            IR.Close (Stream);
            raise Program_Error with "Close accepted registered Buffer";
         exception
            when AMS.MEL.Provider_Error =>
               if not IR.Is_Open (Stream) then
                  raise Program_Error with "Close consumed Image";
               end if;
         end;
         V.Disable (Weak);
         Blocked;
         declare
            Lease    : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
            Internal : constant Image.Full_Frame := Image.Receive (Stream, 1_000);
            Bytes    : constant IR.Pixel_Array := Image.Copy_Pixels (Lease);
         begin
            Blocked;
            if Image.Frame_ID (Lease) /= Interfaces.Unsigned_32 (32 * Cycle + 1)
              or else Image.Frame_ID (Internal) /= Interfaces.Unsigned_32 (32 * Cycle)
            then
               raise Program_Error with "mixed Image pool delivery";
            end if;
            Image.Close (Lease);
            V.Unregister_Buffer (Weak, Object);
            if B.Read_Storage (Object, 4, 12) /= Bytes then
               raise Program_Error with "Image application storage changed";
            end if;
         end;
         Blocked;
         if Cycle = 1 then
            V.Register_Buffer (Weak, Object);
         end if;
      end loop;
      V.Register_Buffer (Weak, Object);
      IR.Start (Stream);
      V.Disable (Weak);
      declare
         Copied   : constant Image.Full_Frame := Image.Receive (Stream, 1_000);
         Internal : constant IR.Frame := IR.Receive (Stream, 1_000);
      begin
         V.Unregister_Buffer (Weak, Object);
         B.Write_Storage (Object, 4, [1 .. 12 => 0]);
         if Image.Frame_ID (Copied) /= 97
           or else Internal.Frame_ID /= 96
           or else Image.Pixels (Copied)
                   /= [97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108]
         then
            raise Program_Error with "copied application frame did not survive storage reuse";
         end if;
      end;
      B.Close (Object);
      IR.Close (Stream);
   end Acquisition;

   procedure Run (Provider_Path : String) is
   begin
      Acquisition (Provider_Path);
      for Family in 1 .. 7 loop
         Exercise (Provider_Path, Family, False);
         Exercise (Provider_Path, Family, True);
      end loop;
      Reentrant_Metadata (Provider_Path);
      for Family in Reconciliation_Family loop
         Reconciliation (Provider_Path, Family);
      end loop;
      --  Non-raising finalization must retain a graph with an active obligation.
      declare
         Session : constant AMS.MEL.Session :=
           AMS.MEL.Open (Provider_Path, "registration020-finalize");
         C2      : constant IR.C2.Control_Channel :=
           IR.C2.Open (Session, IR.C2.Create_Config (ID, ID, Location));
         Object  : B.Host_Buffer := B.Open (Session, 16, -20);
         View    : V.View := IR.C2.As_Channel (C2);
      begin
         V.Register_Buffer (View, Object);
         V.Close (View);
      end;
      declare
         Session : constant AMS.MEL.Session :=
           AMS.MEL.Open (Provider_Path, "registration020-finalize");
         Owner   : constant IR.Scheduling.Scheduling_Channel :=
           IR.Scheduling.Open (Session, IR.Scheduling.Create_Config (ID, ID, Location));
         Object  : B.Host_Buffer := B.Open (Session, 16, -20);
         View    : V.View := IR.Scheduling.As_Channel (Owner);
      begin
         V.Register_Buffer (View, Object);
         V.Close (View);
      end;
      declare
         Session : constant AMS.MEL.Session :=
           AMS.MEL.Open (Provider_Path, "registration020-finalize");
         Owner   : constant IR.Instrumentation.Instrumentation_Channel :=
           IR.Instrumentation.Open (Session, IR.Instrumentation.Create_Config (ID, ID, Location));
         Object  : B.Host_Buffer := B.Open (Session, 16, -20);
         View    : V.View := IR.Instrumentation.As_Channel (Owner);
      begin
         V.Register_Buffer (View, Object);
         V.Close (View);
      end;
      declare
         Session : constant AMS.MEL.Session :=
           AMS.MEL.Open (Provider_Path, "registration020-finalize");
         Owner   : constant IR.Track.Track_Channel :=
           IR.Track.Open (Session, IR.Track.Create_Config (ID, ID, Location));
         Object  : B.Host_Buffer := B.Open (Session, 16, -20);
         View    : V.View := IR.Track.As_Channel (Owner);
      begin
         V.Register_Buffer (View, Object);
         V.Close (View);
      end;
      Ada.Text_IO.Put_Line ("PASS: safe Ada application Buffer registration (seven families)");
   end Run;
end AMS_MEL_IR_Registration_Tests;
