with Ada.Command_Line;
with Ada.Text_IO;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Image;

procedure AMS_MEL_IR_Release_Result_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   use type Image.Release_Kind, Image.Image_Cleanup_Kind, Image.Release_Return_Code;

   Parent   : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "release053-frame-deferred");
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "release-example");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Stream   : IR.Image_Stream :=
     IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 2, 16, 2));
   Saved    : Image.Release_Result;
   Last     : Image.Release_Result;
begin
   IR.Start (Stream);
   declare
      First   : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
      Sibling : Image.Frame_Lease := Image.Acquire_Frame (Stream, 1_000);
   begin
      IR.Close (Stream);
      AMS.MEL.Close (Parent);
      Image.Close_With_Result (First, Saved);
      Image.Close_With_Result (Sibling, Last);
   end;

   --  Saved is a value, not a notification that changes when another owner closes.
   if Image.Outcome (Saved) /= Image.Released
     or else not Image.Has_Provider_Return (Saved)
     or else Image.Provider_Return (Saved) /= 0
     or else Image.Image_Cleanup (Saved) /= Image.Deferred
     or else Image.Outcome (Last) /= Image.Released
     or else Image.Image_Cleanup (Last) /= Image.Succeeded
   then
      raise Program_Error with "Unexpected release or Image cleanup observation";
   end if;
   Ada.Text_IO.Put_Line ("First release succeeded; Image cleanup completed on the last lease.");
end AMS_MEL_IR_Release_Result_Example;
