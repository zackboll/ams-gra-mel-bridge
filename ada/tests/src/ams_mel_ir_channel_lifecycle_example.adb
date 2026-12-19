with Ada.Command_Line;
with Ada.Exceptions;
with Ada.Strings.Fixed;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.C2;
with AMS.MEL.IR.C2.Common;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Health_Status;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Instrumentation;
with AMS.MEL.IR.Scheduling;
with AMS.MEL.IR.Stacked_Image;
with AMS.MEL.IR.Track;

--  Public API only. Run with the separately built mock IR provider path.

procedure AMS_MEL_IR_Channel_Lifecycle_Example is
   package IR renames AMS.MEL.IR;
   package Common renames IR.Channel;
   use type IR.UUID;
   use type IR.Byte;
   use type Common.Channel_Type;

   function Make_ID (Base : IR.Byte; Label : String) return IR.UCI_ID is
      Bytes : IR.UUID;
   begin
      for I in Bytes'Range loop
         Bytes (I) := Base + IR.Byte (I - Bytes'First);
      end loop;
      return IR.Create_UCI_ID (Bytes, Label);
   end Make_ID;

   Channel_ID : constant IR.UCI_ID := Make_ID (16#A0#, "consumer channel");
   Platform   : constant IR.UCI_ID := Make_ID (16#F0#, "consumer platform");
   Location   : constant IR.Component_Location :=
     IR.Create_Component_Location (1.25, -2.5, 3.75, "station", "platform");

   procedure Require (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Require;

   generic
      type Owner is limited private;
      with procedure Enable (Object : in out Owner);
      with procedure Close (Object : in out Owner);
      with function Is_Open (Object : Owner) return Boolean;
      with function As_Channel (Object : Owner) return Common.View;
      with function Capabilities (Object : Owner) return Common.Channel_Capability;
   procedure Exercise
     (Parent         : in out AMS.MEL.Session;
      Object         : in out Owner;
      Kind           : Common.Channel_Type;
      Refusal        : String;
      Acquisition    : Boolean := False;
      Sticky_Failure : Boolean := False;
      Buffer         : access IR.Buffer.Host_Buffer := null);

   procedure Exercise
     (Parent         : in out AMS.MEL.Session;
      Object         : in out Owner;
      Kind           : Common.Channel_Type;
      Refusal        : String;
      Acquisition    : Boolean := False;
      Sticky_Failure : Boolean := False;
      Buffer         : access IR.Buffer.Host_Buffer := null)
   is
      View      : Common.View := As_Channel (Object);
      Discarded : Common.View := As_Channel (Object);
      Attached  : constant Common.Channel_Capability := Capabilities (Object);

      procedure Check_Identity is
         Observed : constant Common.Channel_Capability := Common.Capabilities (View);
         ID       : constant IR.UCI_ID := Common.Channel_ID (Observed);
         Expected : constant IR.UCI_ID := Common.Channel_ID (Attached);
         Found    : Boolean := False;
      begin
         for I in 1 .. Common.Channel_Type_Count (Observed) loop
            Found := Found or else Common.Channel_Type_At (Observed, I) = Kind;
         end loop;
         Require (Found, "incorrect typed channel category");
         Require
           (IR.UUID_Value (ID) = IR.UUID_Value (Expected)
            and then IR.Descriptive_Label (ID) = IR.Descriptive_Label (Expected),
            "typed owner and common view have different identities");
      end Check_Identity;
   begin
      AMS.MEL.Close (Parent);
      Common.Close (Discarded);
      Require (Is_Open (Object) and then Common.Is_Open (View), "child must survive parent Close");
      Check_Identity;

      if Refusal = "" then
         begin
            Common.Disable (View);
            Require (not Acquisition, "acquisition Disable before Start must fail");
         exception
            when AMS.MEL.Provider_Error =>
               Require (Acquisition, "unexpected rejection before Enable");
         end;
         Enable (Object);
         Enable (Object);
         Common.Disable (View);
         Check_Identity;
         Enable (Object);
         if Buffer /= null then
            begin
               Close (Object);
               raise Program_Error with "Close consumed a channel with a registered Buffer";
            exception
               when AMS.MEL.Provider_Error =>
                  null;
            end;
            Common.Disable (View);
            Common.Unregister_Buffer (View, Buffer.all);
            IR.Buffer.Close (Buffer.all);
         end if;
      else
         begin
            Enable (Object);
            raise Program_Error with "provider refusal was accepted";
         exception
            when E : AMS.MEL.Provider_Error =>
               Require
                 (Ada.Strings.Fixed.Index
                    (Ada.Exceptions.Exception_Message (E), "; provider Return: " & Refusal)
                  /= 0,
                  "provider Return was lost");
         end;
         begin
            Enable (Object);
            raise Program_Error with "failed owner was re-enabled";
         exception
            when E : AMS.MEL.Provider_Error =>
               Require
                 (Ada.Strings.Fixed.Index (Ada.Exceptions.Exception_Message (E), "provider Return:")
                  = 0,
                  "local rejection reported an invented provider Return");
         end;
      end if;

      begin
         Close (Object);
         Require (not Sticky_Failure, "Image Close must report the prior failed Start");
      exception
         when AMS.MEL.Provider_Error =>
            Require (Sticky_Failure, "unexpected Close failure");
      end;
      Close (Object);
      Require (not Is_Open (Object), "typed Close must consume the owner");
      Require (Common.Is_Open (View), "weak view retains its own handle, not the typed owner");
      begin
         Check_Identity;
         raise Program_Error with "weak target survived typed Close";
      exception
         when AMS.MEL.Provider_Error =>
            null;
      end;
      Common.Close (View);
   end Exercise;

   procedure Cycle_C2 is new
     Exercise
       (IR.C2.Control_Channel,
        IR.C2.Enable,
        IR.C2.Close,
        IR.C2.Is_Open,
        IR.C2.As_Channel,
        IR.C2.Common.Capabilities);
   procedure Cycle_Health is new
     Exercise
       (IR.Health_Status.Health_Channel,
        IR.Health_Status.Enable,
        IR.Health_Status.Close,
        IR.Health_Status.Is_Open,
        IR.Health_Status.As_Channel,
        IR.Health_Status.Capabilities);
   procedure Cycle_Instrumentation is new
     Exercise
       (IR.Instrumentation.Instrumentation_Channel,
        IR.Instrumentation.Enable,
        IR.Instrumentation.Close,
        IR.Instrumentation.Is_Open,
        IR.Instrumentation.As_Channel,
        IR.Instrumentation.Capabilities);
   procedure Cycle_Scheduling is new
     Exercise
       (IR.Scheduling.Scheduling_Channel,
        IR.Scheduling.Enable,
        IR.Scheduling.Close,
        IR.Scheduling.Is_Open,
        IR.Scheduling.As_Channel,
        IR.Scheduling.Capabilities);
   procedure Cycle_Track is new
     Exercise
       (IR.Track.Track_Channel,
        IR.Track.Enable,
        IR.Track.Close,
        IR.Track.Is_Open,
        IR.Track.As_Channel,
        IR.Track.Capabilities);
   procedure Cycle_Image is new
     Exercise
       (IR.Image_Stream,
        IR.Start,
        IR.Close,
        IR.Is_Open,
        IR.Image.As_Channel,
        IR.Image.Capabilities);
   procedure Cycle_Stacked is new
     Exercise
       (IR.Stacked_Image.Stacked_Channel,
        IR.Stacked_Image.Enable,
        IR.Stacked_Image.Close,
        IR.Stacked_Image.Is_Open,
        IR.Stacked_Image.As_Channel,
        IR.Stacked_Image.Capabilities);

   procedure Run (Path, Profile, Mode, Refusal : String) is
      Parent : AMS.MEL.Session := AMS.MEL.Open (Path, "lifecycle051:" & Profile & ":" & Mode);
   begin
      if Profile = "c2" then
         declare
            Owner : IR.C2.Control_Channel :=
              IR.C2.Open (Parent, IR.C2.Create_Config (Channel_ID, Platform, Location));
         begin
            Cycle_C2 (Parent, Owner, Common.Command_And_Control, Refusal);
         end;
      elsif Profile = "health" then
         declare
            Owner : IR.Health_Status.Health_Channel :=
              IR.Health_Status.Open
                (Parent, IR.Health_Status.Create_Config (Channel_ID, Platform, Location));
         begin
            Cycle_Health (Parent, Owner, Common.Health_And_Status, Refusal);
         end;
      elsif Profile = "instrumentation" then
         declare
            Owner : IR.Instrumentation.Instrumentation_Channel :=
              IR.Instrumentation.Open
                (Parent, IR.Instrumentation.Create_Config (Channel_ID, Platform, Location));
         begin
            Cycle_Instrumentation (Parent, Owner, Common.Instrumentation, Refusal);
         end;
      elsif Profile = "scheduling" then
         declare
            Owner : IR.Scheduling.Scheduling_Channel :=
              IR.Scheduling.Open
                (Parent, IR.Scheduling.Create_Config (Channel_ID, Platform, Location));
         begin
            Cycle_Scheduling (Parent, Owner, Common.Scheduling, Refusal);
         end;
      elsif Profile = "track" then
         declare
            Owner : IR.Track.Track_Channel :=
              IR.Track.Open (Parent, IR.Track.Create_Config (Channel_ID, Platform, Location));
         begin
            Cycle_Track (Parent, Owner, Common.IRST_Track, Refusal);
         end;
      elsif Profile = "image" then
         declare
            Owner : IR.Image_Stream :=
              IR.Open_Image_Stream
                (Parent, IR.Create_Image_Config (Channel_ID, Platform, Location, 1, 64, 2));
         begin
            Cycle_Image
              (Parent,
               Owner,
               Common.IRST_Image,
               Refusal,
               Acquisition    => True,
               Sticky_Failure => Refusal /= "");
         end;
      elsif Profile = "image-control" then
         declare
            Owner : IR.Image_Stream :=
              IR.Open_Image_Control
                (Parent, IR.Create_Image_Control_Config (Channel_ID, Platform, Location));
         begin
            Cycle_Image
              (Parent, Owner, Common.IRST_Image, Refusal, Sticky_Failure => Refusal /= "");
         end;
      elsif Profile = "stacked" then
         declare
            Owner : IR.Stacked_Image.Stacked_Channel :=
              IR.Stacked_Image.Open
                (Parent, IR.Stacked_Image.Create_Config (Channel_ID, Platform, Location));
         begin
            Cycle_Stacked (Parent, Owner, Common.Stacked_Image, Refusal);
         end;
      else
         Require (Profile = "stacked-listener", "unknown lifecycle profile");
         declare
            Owner  : IR.Stacked_Image.Stacked_Channel :=
              IR.Stacked_Image.Open_With_Listener
                (Parent, IR.Stacked_Image.Create_Config (Channel_ID, Platform, Location), 2);
            View   : Common.View := IR.Stacked_Image.As_Channel (Owner);
            Buffer : aliased IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 32, 7);
         begin
            Common.Register_Buffer (View, Buffer);
            Common.Close (View);
            Cycle_Stacked (Parent, Owner, Common.Stacked_Image, Refusal, Buffer => Buffer'Access);
         end;
      end if;
   end Run;

   --  The paired native Stacked foundation cases check what actually ran at
   --  the provider. Here, deliberately observe only what an Ada caller sees.
   procedure Check_Close_Observation (Provider_Path : String) is
      package Stack renames IR.Stacked_Image;
      Config : constant Stack.Stacked_Config :=
        Stack.Create_Config (Channel_ID, Platform, Location);

      procedure Check_Failed_Close (Scenario, Expected : String; Retained : Boolean) is
         Parent : AMS.MEL.Session := AMS.MEL.Open (Provider_Path, Scenario);
         Owner  : Stack.Stacked_Channel := Stack.Open (Parent, Config);
      begin
         Stack.Enable (Owner);
         AMS.MEL.Close (Parent);
         begin
            Stack.Close (Owner);
            raise Program_Error with "Close did not report the mock cleanup failure";
         exception
            when E : AMS.MEL.Provider_Error =>
               Require
                 (Ada.Exceptions.Exception_Message (E) = Expected, "unexpected Close diagnostic");
         end;
         Require
           (Stack.Is_Open (Owner) = Retained, "unexpected owner disposition after failed Close");
         --  Explicit retry on a retained owner, no-op on a consumed owner.
         Stack.Close (Owner);
         Require (not Stack.Is_Open (Owner), "owner still present after retry or no-op");
      end Check_Failed_Close;

      Detach_Diagnostic : constant String := "Stacked detach failed; provider state retained";
   begin
      Check_Failed_Close ("stacked-enabled-detach-fail", Detach_Diagnostic, Retained => True);
      Check_Failed_Close ("stacked-detach-throw", Detach_Diagnostic, Retained => True);
      Check_Failed_Close ("stacked-disable-fail", "Stacked disable failed", Retained => False);
   end Check_Close_Observation;

   Path : constant String := Ada.Command_Line.Argument (1);
   type Profile_Kind is
     (C2, Health, Instrumentation, Scheduling, Track, Image, Image_Control, Stacked);
   function Name (Profile : Profile_Kind) return String
   is (case Profile is
         when C2              => "c2",
         when Health          => "health",
         when Instrumentation => "instrumentation",
         when Scheduling      => "scheduling",
         when Track           => "track",
         when Image           => "image",
         when Image_Control   => "image-control",
         when Stacked         => "stacked");
begin
   for Profile in Profile_Kind loop
      Run (Path, Name (Profile), "cycle", "");
      Run (Path, Name (Profile), "bad-pointer", "1");
      Run (Path, Name (Profile), "fail", "2");
      Run (Path, Name (Profile), "unsupported", "3");
      Run (Path, Name (Profile), "unimplemented", "4");
      Run (Path, Name (Profile), "unknown", "4294967295");
   end loop;
   Run (Path, "stacked-listener", "cycle", "");
   Check_Close_Observation (Path);
   Require (AMS.MEL.Shutdown (10_000), "ordinary lifecycle cleanup did not drain");
   Ada.Text_IO.Put_Line ("PASS: nine typed IR channel lifecycle profiles");
   Ada.Text_IO.Put_Line ("PASS: Stacked Close reports cleanup, not an individual detach Return");
end AMS_MEL_IR_Channel_Lifecycle_Example;
