with Ada.Command_Line;
with Ada.Exceptions;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Image;
with AMS.MEL.IR.Image.Metadata;
with Interfaces;
with Interfaces.C;

procedure AMS_MEL_IR_GigE_Image_Defects_Example is
   package IR renames AMS.MEL.IR;
   package Channel renames IR.Channel;
   package Image renames IR.Image;
   package Metadata renames Image.Metadata;
   use type IR.Byte, IR.UCI_ID, IR.Counter;
   use type Interfaces.Unsigned_32, Interfaces.C.int;
   use type Metadata.Bad_Pixel, Metadata.Metadata_Kind;

   function Deliver (Frame : Interfaces.C.unsigned) return Interfaces.C.int
   with Import, Convention => C, External_Name => "ams_mel_image_defects_deliver";

   Bad_Pixels  : constant Metadata.Metadata_Selection :=
     [Metadata.Bad_Pixel_List_Event => True, others => False];
   Mode        : constant String := Ada.Command_Line.Argument (2);
   Known_Empty : constant Boolean := Mode = "defects-empty";

   procedure Check (Condition : Boolean; Message : String) is
   begin
      if not Condition then
         raise Program_Error with Message;
      end if;
   end Check;

   function Configure
     (Parent : AMS.MEL.Session; Product : Positive; Advertised : Boolean) return IR.Image_Config
   is
      Number : constant String := Product'Image;
      ID     : constant IR.UCI_ID :=
        IR.Create_UCI_ID
          ([0      => 16#49#,
            14     => IR.Byte (Product / 256),
            15     => IR.Byte (Product mod 256),
            others => 0],
           Mode & "/image/" & Number (2 .. Number'Last));
   begin
      for Cap of IR.Discovery.Capabilities (Parent) loop
         if Channel.Channel_ID (Cap) = ID then
            Check
              (Channel.Has_Metadata_Capability (Cap, Channel.Bad_Pixel_List) = Advertised,
               "unexpected BadPixelList capability for product" & Number);
            return
              IR.Create_Image_Config
                (ID, Channel.Platform_ID (Cap), Channel.Sensor_Location (Cap), 2, 128, 2);
         end if;
      end loop;
      raise Program_Error with "missing Image product" & Number;
   end Configure;

   procedure Check_Frame (Stream : IR.Image_Stream; Sequence : Positive) is
   begin
      Check (Deliver (Interfaces.C.unsigned (Sequence)) = 1, "recording delivery failed");
      declare
         Frame : constant IR.Frame := IR.Receive (Stream, 3000);
      begin
         Check (Frame.Pixel_Count = 40, "wrong Mono8 frame size");
         for Y in 0 .. 4 loop
            for X in 0 .. 7 loop
               Check
                 (Frame.Pixels (Frame.Pixels'First + 8 * Y + X)
                  = IR.Byte ((100 * 13 + Sequence * 3 + X * 17 + Y * 31) mod 256),
                  "ordinary Image sample was changed");
            end loop;
         end loop;
      end;
   end Check_Frame;

   procedure Expect_Refusal
     (Stream : IR.Image_Stream; Selection : Metadata.Metadata_Selection; Expected : String) is
   begin
      declare
         Unexpected : Metadata.Metadata_Stream := Metadata.Open (Stream, 1, Selection);
         pragma Unreferenced (Unexpected);
      begin
         raise Program_Error with "unsupported callback registration succeeded: " & Expected;
      end;
   exception
      when Error : AMS.MEL.Provider_Error =>
         Check (Ada.Exceptions.Exception_Message (Error) = Expected, "wrong provider rejection");
   end Expect_Refusal;

   procedure Check_Count (Value : Metadata.Bad_Pixel_List; Expected : Natural) is
   begin
      Check
        (Metadata.Reported_Size (Value) = Interfaces.Unsigned_32 (12 * Expected)
         and then Metadata.Reported_Count (Value) = Interfaces.Unsigned_32 (Expected)
         and then Metadata.Pixel_Count (Value) = Expected,
         "copied defect counts or native byte size differ");
   end Check_Count;

   procedure Read_Populated
     (Parent : AMS.MEL.Session; First_List, Second_List : out Metadata.Bad_Pixel_List)
   is
      First_Config  : constant IR.Image_Config := Configure (Parent, 100, True);
      Second_Config : constant IR.Image_Config := Configure (Parent, 300, True);
      First         : IR.Image_Stream := IR.Open_Image_Stream (Parent, First_Config);
      Second        : IR.Image_Stream :=
        Image.Open (Parent, Second_Config, (Image.Mono16, Image.Little_Endian, Image.Full_Width));
      First_Queue   : Metadata.Metadata_Stream := Metadata.Open (First, 1, Bad_Pixels);
      Second_Queue  : Metadata.Metadata_Stream := Metadata.Open (Second, 1, Bad_Pixels);
   begin
      Check (Metadata.Counters (First_Queue).Events_Received = 1, "wrong first callback count");
      First_List := Metadata.Bad_Pixel_List_Value (Metadata.Receive (First_Queue));
      IR.Start (First);
      Check_Frame (First, 1);
      Metadata.Close (First_Queue);
      Check_Frame (First, 2);
      IR.Close (First);
      IR.Close (Second);
      --  Queued metadata from the sibling can still drain after Image Close.
      Second_List := Metadata.Bad_Pixel_List_Value (Metadata.Receive (Second_Queue));
      Metadata.Close (Second_Queue);
   end Read_Populated;

   Parent                  : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), Mode);
   First_List, Second_List : Metadata.Bad_Pixel_List;
begin
   Check (Known_Empty or else Mode = "defects-absent", "expected defects-empty or defects-absent");
   Read_Populated (Parent, First_List, Second_List);
   declare
      Config : constant IR.Image_Config := Configure (Parent, 200, Known_Empty);
      Stream : IR.Image_Stream :=
        Image.Open (Parent, Config, (Image.Mono12, Image.Little_Endian, Image.Least_Significant));
   begin
      if Known_Empty then
         declare
            Queue : Metadata.Metadata_Stream := Metadata.Open (Stream, 1, Bad_Pixels);
            Event : constant Metadata.Metadata_Event := Metadata.Receive (Queue);
         begin
            Metadata.Close (Queue);
            IR.Close (Stream);
            AMS.MEL.Close (Parent);
            Check (Metadata.Kind (Event) = Metadata.Bad_Pixel_List_Event, "no known-empty event");
            Check_Count (Metadata.Bad_Pixel_List_Value (Event), 0);
         end;
      else
         Expect_Refusal (Stream, Bad_Pixels, "BadPixelList callback registration failed");
         IR.Close (Stream);
         for Family in Metadata.Line_Of_Sight_Report_Event .. Metadata.Navigation_Response_Event
         loop
            declare
               Selection : Metadata.Metadata_Selection := [others => False];
               Control   : IR.Image_Stream :=
                 IR.Open_Image_Stream (Parent, Configure (Parent, 100, True));
            begin
               Selection (Family) := True;
               Expect_Refusal
                 (Control,
                  Selection,
                  (case Family is
                     when Metadata.Line_Of_Sight_Report_Event =>
                       "LineOfSightReport callback registration failed",
                     when Metadata.Line_Of_Sight_Euler_Event  =>
                       "LineOfSightEuler callback registration failed",
                     when Metadata.Navigation_Response_Event  =>
                       "NavigationReportResp callback registration failed"));
               IR.Close (Control);
            end;
         end loop;
         AMS.MEL.Close (Parent);
      end if;
   end;
   Check_Count (First_List, 2);
   Check_Count (Second_List, 1);
   Check
     (Metadata.Pixel_At (First_List, 1) = (4, 7, Metadata.Unknown)
      and then Metadata.Pixel_At (First_List, 2) = (0, 1, Metadata.Unknown)
      and then Metadata.Pixel_At (Second_List, 1) = (2, 0, Metadata.Unknown),
      "raster coordinates, reason, order or product identity changed");
   Ada.Text_IO.Put_Line ("PASS: pinned SDK-free selective Image metadata " & Mode);
end AMS_MEL_IR_GigE_Image_Defects_Example;
