with Ada.Command_Line;
with AMS.MEL.IR.LOS3D;
with AMS.MEL.IR.Stacked_Image;

procedure AMS_MEL_IR_LOS3D_Example is
   package IR renames AMS.MEL.IR;
   package L renames IR.LOS3D;
   package S renames IR.Stacked_Image;
   use type L.Message;
   Parent   : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "registration020-los45-buffer");
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "example");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Image    : IR.Image_Stream :=
     IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
   Stack    : S.Stacked_Channel := S.Open (Parent, S.Create_Config (ID, ID, Location));
   First    : L.Receiver := L.Open (Image, 3);
   Second   : L.Receiver := L.Open (Stack, 3);
   Saved    : constant L.Message := L.Receive (First, 1000);
begin
   L.Close (First);
   IR.Close (Image);
   S.Close (Stack);
   AMS.MEL.Close (Parent);
   if not AMS.MEL.Shutdown (10000) or else L.Receive (Second) /= Saved then
      raise Program_Error;
   end if;
   L.Close (Second);
end AMS_MEL_IR_LOS3D_Example;
