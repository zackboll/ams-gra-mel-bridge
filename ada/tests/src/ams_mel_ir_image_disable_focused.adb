with Ada.Command_Line;
with AMS_MEL_IR_Disable_Tests;

procedure AMS_MEL_IR_Image_Disable_Focused is
begin
   AMS_MEL_IR_Disable_Tests.Acquisition_Cycle (Ada.Command_Line.Argument (1));
end AMS_MEL_IR_Image_Disable_Focused;
