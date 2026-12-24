with Ada.Command_Line;
with Ada.Exceptions;
with Ada.Text_IO;
with Interfaces;
with Interfaces.C;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Image;

procedure AMS_MEL_IR_GigE_Image_Profiles_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   package Channel renames IR.Channel;
   subtype Word is Interfaces.Unsigned_32;
   use type Word, Interfaces.Unsigned_64, Interfaces.IEEE_Float_32, Interfaces.C.int, IR.Byte;
   use type IR.UCI_ID, Channel.Channel_Type, Channel.Pixel_Format;
   use type Image.Frame_Storage_Bounds, Image.Image_Representation, Image.Bit_Alignment;
   use type Image.Automatic_Release_Reason, Image.Release_Kind, Image.Release_Return_Code;

   --  Only the recording controls use C imports. All acquisition, discovery,
   --  byte access, observation and owner operations use public Ada packages.
   function Deliver (Product, Frame : Interfaces.C.unsigned) return Interfaces.C.int
   with Import, Convention => C, External_Name => "ams_mel_image_profiles_deliver";
   procedure Bounds_Probe (Entering : Interfaces.C.int)
   with Import, Convention => C, External_Name => "ams_mel_image_profiles_bounds_probe";

   type Profile is (Mono12, Mono16, Float_A, Float_B);
   type Fixture is record
      Product, Width, Height, Depth, Bits, Pitch, Extent, Allocation, Row, Column : Positive;
      Alignment                                                                   :
        Image.Bit_Alignment;
      Sample                                                                      :
        Image.Sample_Interpretation;
   end record;
   Spec    : constant array (Profile) of Fixture :=
     [Mono12  =>
        (200, 10, 3, 12, 16, 20, 60, 79, 9, 8, Image.Least_Significant, Image.Unsigned_Integer),
      Mono16  => (300, 9, 4, 16, 16, 18, 72, 93, 6, 5, Image.Full_Width, Image.Unsigned_Integer),
      Float_A => (100, 13, 3, 32, 32, 52, 156, 181, 3, 2, Image.Full_Width, Image.IEEE_Float),
      Float_B => (200, 13, 3, 32, 32, 52, 156, 197, 3, 2, Image.Full_Width, Image.IEEE_Float)];
   type Words is array (Natural range <>) of Word;
   Zero12  : constant Words :=
     [16#0000#,
      16#0011#,
      16#0022#,
      16#0033#,
      16#0044#,
      16#0055#,
      16#0066#,
      16#0077#,
      16#0088#,
      16#0099#,
      16#001F#,
      16#0030#,
      16#0041#,
      16#0052#,
      16#0063#,
      16#0074#,
      16#0085#,
      16#0096#,
      16#00A7#,
      16#00B8#,
      16#003E#,
      16#004F#,
      16#0060#,
      16#0071#,
      16#0082#,
      16#0093#,
      16#00A4#,
      16#00B5#,
      16#00C6#,
      16#00D7#];
   Max12   : constant Words :=
     [16#0FFF#,
      16#0010#,
      16#0021#,
      16#0032#,
      16#0043#,
      16#0054#,
      16#0065#,
      16#0076#,
      16#0087#,
      16#0098#,
      16#001E#,
      16#002F#,
      16#0040#,
      16#0051#,
      16#0062#,
      16#0073#,
      16#0084#,
      16#0095#,
      16#00A6#,
      16#00B7#,
      16#003D#,
      16#004E#,
      16#005F#,
      16#0070#,
      16#0081#,
      16#0092#,
      16#00A3#,
      16#00B4#,
      16#00C5#,
      16#00D6#];
   Cycle16 : constant Words (0 .. 9) :=
     [0, 1, 16#00FF#, 16#0100#, 16#0FFF#, 16#1000#, 16#7FFF#, 16#8000#, 16#FFFE#, 16#FFFF#];
   Cycle32 : constant Words (0 .. 12) :=
     [0,
      16#8000_0000#,
      16#3F80_0000#,
      16#BF80_0000#,
      16#3FC0_0000#,
      16#C020_0000#,
      1,
      16#0080_0000#,
      16#7F7F_FFFF#,
      16#7F80_0000#,
      16#FF80_0000#,
      16#7FC0_0001#,
      16#7FC1_2345#];

   Mode     : constant String := Ada.Command_Line.Argument (2);
   Instance : constant String :=
     (if Mode = "integers"
      then "image-profiles"
      elsif Mode = "concurrent"
      then "float-profiles"
      else Mode);

   procedure Check (Condition : Boolean; Why : String) is
   begin
      if not Condition then
         raise Program_Error with Why;
      end if;
   end Check;

   function Identity (P : Profile) return IR.UCI_ID is
      ID          : constant Positive := Spec (P).Product;
      Digits_Text : constant String := ID'Image;
   begin
      return
        IR.Create_UCI_ID
          ([0 => 16#49#, 14 => IR.Byte (ID / 256), 15 => IR.Byte (ID mod 256), others => 0],
           Instance & "/image/" & Digits_Text (2 .. Digits_Text'Last));
   end Identity;

   procedure Check_Cap (Cap : Channel.Channel_Capability; P : Profile) is
      S : Fixture renames Spec (P);
   begin
      Check
        (Channel.Channel_ID (Cap) = Identity (P)
         and then Channel.Channel_Type_Count (Cap) = 1
         and then Channel.Channel_Type_At (Cap, 1) = Channel.IRST_Image
         and then Channel.Format (Cap) = Channel.Mono
         and then Channel.Number_Of_Bands (Cap) = 1
         and then Channel.Bit_Depth (Cap) = Word (S.Depth)
         and then Channel.Width (Cap) = Word (S.Width)
         and then Channel.Height (Cap) = Word (S.Height)
         and then Channel.Row_Pitch (Cap) = Word (S.Pitch)
         and then Channel.Image_Size (Cap) = Word (S.Extent)
         and then Channel.Buffer_Size (Cap) = Word (S.Extent),
         P'Image & " capabilities");
   end Check_Cap;

   function Configure (Parent : AMS.MEL.Session; P : Profile) return IR.Image_Config is
      Caps  : constant IR.Discovery.Capability_Vectors.Vector := IR.Discovery.Capabilities (Parent);
      Found : Boolean := False;
      Cap   : Channel.Channel_Capability;
   begin
      for Entry_Cap of Caps loop
         if Channel.Channel_ID (Entry_Cap) = Identity (P) then
            Check (not Found, P'Image & " duplicate discovery identity");
            Cap := Entry_Cap;
            Found := True;
         end if;
      end loop;
      Check (Found, P'Image & " missing discovery identity");
      Check_Cap (Cap, P);
      return
        IR.Create_Image_Config
          (Identity (P),
           Channel.Platform_ID (Cap),
           Channel.Sensor_Location (Cap),
           Buffer_Count   => 1,
           Buffer_Size    => Spec (P).Allocation,
           Queue_Capacity => 1);
   end Configure;

   function Open_Profile (Parent : AMS.MEL.Session; P : Profile) return IR.Image_Stream is
      Config : constant IR.Image_Config := Configure (Parent, P);
   begin
      case P is
         when Mono12            =>
            return
              Image.Open
                (Parent, Config, (Image.Mono12, Image.Little_Endian, Image.Least_Significant));

         when Mono16            =>
            return
              Image.Open (Parent, Config, (Image.Mono16, Image.Little_Endian, Image.Full_Width));

         when Float_A | Float_B =>
            return
              Image.Open (Parent, Config, (Identity (P), Image.Little_Endian), Image.Little_Endian);
      end case;
   end Open_Profile;

   function Layout (P : Profile) return Image.Image_Representation is
      S : Fixture renames Spec (P);
   begin
      return
        (Channel.Mono,
         Word (S.Depth),
         Word (S.Bits),
         Word (S.Width),
         Word (S.Height),
         1,
         0,
         Image.Byte_Aligned,
         S.Sample,
         Image.Little_Endian,
         Word (S.Bits),
         S.Pitch,
         S.Extent);
   end Layout;

   function Expected_Bounds (P : Profile) return Image.Frame_Storage_Bounds is
      use Interfaces;
   begin
      return
        (Unsigned_64 (Spec (P).Allocation),
         Unsigned_64 (Spec (P).Allocation),
         0,
         0,
         Unsigned_64 (Spec (P).Extent));
   end Expected_Bounds;

   function Expected_Word (P : Profile; Phase, R, C : Natural) return Word is
   begin
      case P is
         when Mono12            =>
            return (if Phase = 0 then Zero12 (R * 10 + C) else Max12 (R * 10 + C));

         when Mono16            =>
            return Cycle16 ((C + 3 * R + Phase) mod 10);

         when Float_A | Float_B =>
            return Cycle32 ((C + 3 * R + Phase) mod 13);
      end case;
   end Expected_Word;

   procedure Check_Pixels (P : Profile; Phase : Natural; Actual : IR.Pixel_Array) is
      S     : Fixture renames Spec (P);
      Bytes : constant Positive := S.Bits / 8;
   begin
      Check (Actual'Length = S.Extent, P'Image & " wrong copied extent");
      for R in 0 .. S.Height - 1 loop
         for C in 0 .. S.Width - 1 loop
            declare
               Value : Word := Expected_Word (P, Phase, R, C);
            begin
               --  Serialize literal reference words, never decode the actual bytes.
               for B in 0 .. Bytes - 1 loop
                  Check
                    (Actual (Actual'First + R * S.Pitch + C * Bytes + B) = IR.Byte (Value mod 256),
                     P'Image
                     & " payload at row"
                     & R'Image
                     & " column"
                     & C'Image
                     & " byte"
                     & B'Image);
                  Value := Value / 256;
               end loop;
            end;
         end loop;
      end loop;
   end Check_Pixels;

   procedure Check_Bits
     (P : Profile; Phase : Natural; Read : not null access function (R, C : Positive) return Word)
   is
   begin
      for R in 1 .. Spec (P).Height loop
         for C in 1 .. Spec (P).Width loop
            Check
              (Read (R, C) = Expected_Word (P, Phase, R - 1, C - 1), P'Image & " binary32 bits");
         end loop;
      end loop;
   end Check_Bits;

   procedure Check_Header
     (P             : Profile;
      ID, Actual_ID : Word;
      Time          : Long_Long_Integer;
      Row, Column   : Word;
      Repr          : Image.Image_Representation;
      Alignment     : Image.Bit_Alignment) is
   begin
      Check
        (Actual_ID = ID
         and then Time = Long_Long_Integer (Spec (P).Product) * 1_000 + Long_Long_Integer (ID),
         P'Image & " frame attribution");
      Check
        (Row = Word (Spec (P).Row)
         and then Column = Word (Spec (P).Column)
         and then Repr = Layout (P)
         and then Alignment = Spec (P).Alignment,
         P'Image & " layout, alignment or sensor offsets");
   end Check_Header;

   procedure Check_Lease
     (P     : Profile;
      ID    : Word;
      Phase : Natural;
      Lease : Image.Frame_Lease;
      Saved : out Image.Frame_Storage_Bounds)
   is
      function Bits (R, C : Positive) return Word
      is (Image.Float32_Bits (Lease, R, C));
   begin
      Bounds_Probe (1);
      Saved := Image.Storage_Bounds (Lease);
      Check
        (Saved = Expected_Bounds (P) and then Image.Storage_Bounds (Lease) = Saved,
         P'Image & " lease storage bounds");
      Bounds_Probe (0);
      Check_Header
        (P,
         ID,
         Image.Frame_ID (Lease),
         Image.System_Time_NS (Lease),
         Image.Row_Offset (Lease),
         Image.Column_Offset (Lease),
         Image.Representation (Lease),
         Image.Alignment (Lease));
      Check_Pixels (P, Phase, Image.Copy_Pixels (Lease));
      if P in Float_A | Float_B then
         Check_Bits (P, Phase, Bits'Access);
         Check
           (Image.Float32_Value (Lease, 1, 1 + (4 + 13 - Phase) mod 13) = 1.5,
            P'Image & " lease finite sample");
      end if;
   end Check_Lease;

   procedure Check_Owned (P : Profile; ID : Word; Phase : Natural; Frame : Image.Full_Frame) is
      function Bits (R, C : Positive) return Word
      is (Image.Float32_Bits (Frame, R, C));
   begin
      Check_Header
        (P,
         ID,
         Image.Frame_ID (Frame),
         Image.System_Time_NS (Frame),
         Image.Row_Offset (Frame),
         Image.Column_Offset (Frame),
         Image.Representation (Frame),
         Image.Alignment (Frame));
      Check_Pixels (P, Phase, Image.Pixels (Frame));
      if P in Float_A | Float_B then
         Check_Bits (P, Phase, Bits'Access);
         Check
           (Image.Float32_Value (Frame, 1, 1 + (5 + 13 - Phase) mod 13) = -2.5,
            P'Image & " owned finite sample");
      end if;
   end Check_Owned;

   procedure Inject (P : Profile; ID : Word) is
   begin
      Check
        (Deliver (Interfaces.C.unsigned (Spec (P).Product), Interfaces.C.unsigned (ID)) = 1,
         P'Image & " recording did not deliver frame" & ID'Image);
   end Inject;

   procedure Check_Return (Result : Image.Release_Result) is
   begin
      Check
        (Image.Outcome (Result) = Image.Released
         and then Image.Has_Provider_Return (Result)
         and then Image.Provider_Return (Result) = 0,
         "provider did not return Success");
   end Check_Return;

   procedure Expect (Observer : Image.Release_Observer; Reason : Image.Automatic_Release_Reason) is
      Event : Image.Automatic_Release_Event;
      Found : Boolean;
      Lost  : Interfaces.Unsigned_64;
   begin
      Image.Poll (Observer, Event, Found, Lost);
      Check
        (Found
         and then Lost = 0
         and then Image.Reason (Event) = Reason
         and then Image.Release_Attempted (Event),
         "wrong automatic release event: " & Reason'Image);
      Check_Return (Image.Result (Event));
   end Expect;

   procedure Empty (Observer : Image.Release_Observer) is
      Event : Image.Automatic_Release_Event;
      Found : Boolean;
      Lost  : Interfaces.Unsigned_64;
   begin
      Image.Poll (Observer, Event, Found, Lost);
      Check (not Found and then Lost = 0, "unexpected, lost or misattributed automatic release");
   end Empty;

   procedure Release_Once (Lease : in out Image.Frame_Lease) is
      Result : Image.Release_Result;
   begin
      Image.Close_With_Result (Lease, Result);
      Check_Return (Result);
      Check (not Image.Is_Open (Lease), "explicit return did not consume the lease");
      Image.Close_With_Result (Lease, Result);
      Check
        (Image.Outcome (Result) = Image.No_Operation
         and then not Image.Has_Provider_Return (Result),
         "lease return repeated");
   end Release_Once;

   procedure Stop (Stream : in out IR.Image_Stream) is
      View : constant Channel.View := Image.As_Channel (Stream);
   begin
      Channel.Disable (View);
      IR.Close (Stream);
      Check (not IR.Is_Open (Stream), "Image did not close");
   end Stop;

   procedure Run_Integer
     (Parent : AMS.MEL.Session; P : Profile; First, Second, Third, Fourth : Word)
   is
      Stream       : IR.Image_Stream := Open_Profile (Parent, P);
      Observer     : Image.Release_Observer := Image.Observe_Automatic_Releases (Stream, 4);
      Saved, Later : Image.Frame_Storage_Bounds;
      Owned        : Image.Full_Frame;
   begin
      Check_Cap (Image.Capabilities (Stream), P);
      IR.Start (Stream);
      Inject (P, First);
      declare
         Lease : Image.Frame_Lease := Image.Acquire_Frame (Stream, 2_000);
      begin
         Check_Lease (P, First, 0, Lease, Saved);
         Release_Once (Lease);
      end;
      Empty (Observer);
      Inject (P, Second);
      Owned := Image.Receive (Stream, 2_000);
      Check_Owned (P, Second, 1, Owned);
      Expect (Observer, Image.Owned_Copy);
      Inject (P, Third);
      declare
         Lease : constant Image.Frame_Lease := Image.Acquire_Frame (Stream, 2_000);
      begin
         Check_Lease (P, Third, 0, Lease, Later);
      end;
      Expect (Observer, Image.Lease_Finalized);
      Inject (P, Fourth);
      declare
         Lease : Image.Frame_Lease := Image.Acquire_Frame (Stream, 2_000);
      begin
         Check_Lease (P, Fourth, 1, Lease, Later);
         Release_Once (Lease);
      end;
      Stop (Stream);
      Empty (Observer);
      Image.Close (Observer);
      Check (Saved = Expected_Bounds (P) and then Later = Saved, P'Image & " saved bounds changed");
      Check_Owned (P, Second, 1, Owned);
      Ada.Text_IO.Put_Line (P'Image & " passed");
   end Run_Integer;

   procedure Reject_Client_Agreement
     (Parent : AMS.MEL.Session; ID : IR.UCI_ID; Order : Image.Explicit_Order)
   is
      Config : constant IR.Image_Config := Configure (Parent, Float_A);
   begin
      declare
         Stream : IR.Image_Stream := Image.Open (Parent, Config, (ID, Image.Little_Endian), Order);
      begin
         IR.Close (Stream);
         raise Program_Error with "contradictory client agreement accepted";
      end;
   exception
      when Constraint_Error =>
         null;
   end Reject_Client_Agreement;

   procedure Run_Concurrent (Parent : AMS.MEL.Session) is
      A                       : IR.Image_Stream := Open_Profile (Parent, Float_A);
      B                       : IR.Image_Stream := Open_Profile (Parent, Float_B);
      Obs_A                   : Image.Release_Observer := Image.Observe_Automatic_Releases (A, 4);
      Obs_B                   : Image.Release_Observer := Image.Observe_Automatic_Releases (B, 4);
      Saved_A, Saved_B, Later : Image.Frame_Storage_Bounds;
      Owned_A, Owned_B        : Image.Full_Frame;
   begin
      Check_Cap (Image.Capabilities (A), Float_A);
      Check_Cap (Image.Capabilities (B), Float_B);
      IR.Start (A);
      IR.Start (B);
      Inject (Float_A, 26);
      declare
         Held_A : Image.Frame_Lease := Image.Acquire_Frame (A, 2_000);
      begin
         Check_Lease (Float_A, 26, 0, Held_A, Saved_A);
         --  Same frame ID and geometry, different timestamps, bits and allocation sizes.
         Inject (Float_B, 26);
         Owned_B := Image.Receive (B, 2_000);
         Check_Owned (Float_B, 26, 5, Owned_B);
         Expect (Obs_B, Image.Owned_Copy);
         Empty (Obs_A);
         Inject (Float_B, 27);
         declare
            Lease_B : constant Image.Frame_Lease := Image.Acquire_Frame (B, 2_000);
         begin
            Check_Lease (Float_B, 27, 6, Lease_B, Saved_B);
         end;
         Expect (Obs_B, Image.Lease_Finalized);
         Empty (Obs_A);
         Check_Lease (Float_A, 26, 0, Held_A, Later);
         Check (Later = Saved_A, "peer delivery changed held A");
         Release_Once (Held_A);
      end;
      Empty (Obs_A);
      Inject (Float_A, 27);
      Owned_A := Image.Receive (A, 2_000);
      Check_Owned (Float_A, 27, 1, Owned_A);
      Expect (Obs_A, Image.Owned_Copy);
      Empty (Obs_B);
      Inject (Float_A, 39);
      declare
         Lease_A : constant Image.Frame_Lease := Image.Acquire_Frame (A, 2_000);
      begin
         Check_Lease (Float_A, 39, 0, Lease_A, Later);
      end;
      Expect (Obs_A, Image.Lease_Finalized);
      Inject (Float_A, 40);
      declare
         Lease_A : Image.Frame_Lease := Image.Acquire_Frame (A, 2_000);
      begin
         Check_Lease (Float_A, 40, 1, Lease_A, Later);
         Release_Once (Lease_A);
      end;
      Stop (A);
      Inject (Float_B, 28);
      declare
         Lease_B : Image.Frame_Lease := Image.Acquire_Frame (B, 2_000);
      begin
         Check_Lease (Float_B, 28, 7, Lease_B, Later);
         Release_Once (Lease_B);
      end;
      --  B also reuses its sole Buffer after an explicit close.
      Inject (Float_B, 40);
      declare
         Lease_B : Image.Frame_Lease := Image.Acquire_Frame (B, 2_000);
      begin
         Check_Lease (Float_B, 40, 6, Lease_B, Later);
         Release_Once (Lease_B);
      end;
      Stop (B);
      Empty (Obs_A);
      Empty (Obs_B);
      Image.Close (Obs_A);
      Image.Close (Obs_B);
      Check
        (Saved_A = Expected_Bounds (Float_A)
         and then Saved_B = Expected_Bounds (Float_B)
         and then Later = Saved_B
         and then Saved_A /= Saved_B,
         "saved per-product bounds changed");
      Check_Owned (Float_A, 27, 1, Owned_A);
      Check_Owned (Float_B, 26, 5, Owned_B);
      Ada.Text_IO.Put_Line ("FLOAT_A, FLOAT_B and concurrent products passed");
   end Run_Concurrent;
begin
   Check
     (Mode in "integers" | "concurrent" | "missing-agreement" | "wrong-agreement", "unknown mode");
   if Mode in "missing-agreement" | "wrong-agreement" then
      begin
         declare
            Parent : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), Instance);
         begin
            AMS.MEL.Close (Parent);
            raise Program_Error with "provider admitted a missing or contradictory agreement";
         end;
      exception
         when E : AMS.MEL.Provider_Error =>
            Check
              (Ada.Exceptions.Exception_Message (E) = "Control::init failed",
               "negative control did not reach provider init: "
               & Ada.Exceptions.Exception_Message (E));
            Ada.Text_IO.Put_Line (Mode & " rejected by provider init");
      end;
   else
      declare
         Parent : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), Instance);
      begin
         if Mode = "integers" then
            --  The fixture derives timestamps from the frame IDs. Keep each
            --  product monotonic even when revisiting the same reference cycle.
            Run_Integer (Parent, Mono12, 1_864, 3_229, 5_960, 7_325);
            Run_Integer (Parent, Mono16, 20, 21, 30, 31);
         else
            Reject_Client_Agreement (Parent, Identity (Float_B), Image.Little_Endian);
            Reject_Client_Agreement
              (Parent,
               IR.Create_UCI_ID (IR.UUID_Value (Identity (Float_A)), "wrong-label"),
               Image.Little_Endian);
            Reject_Client_Agreement (Parent, Identity (Float_A), Image.Big_Endian);
            Run_Concurrent (Parent);
         end if;
         AMS.MEL.Close (Parent);
      end;
   end if;
   Check (AMS.MEL.Shutdown (10_000), "Session shutdown timed out");
end AMS_MEL_IR_GigE_Image_Profiles_Example;
