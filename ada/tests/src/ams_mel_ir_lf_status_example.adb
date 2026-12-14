with Ada.Command_Line;
with Ada.Strings.Unbounded;
with Ada.Text_IO;
with AMS.MEL.IR.Health_Status.Metadata;

procedure AMS_MEL_IR_LF_Status_Example is
   package IR renames AMS.MEL.IR;
   package H renames IR.Health_Status;
   package M renames H.Metadata;
   Parent   : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), "lf46-rich");
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "health");
   Channel  : H.Health_Channel :=
     H.Open
       (Parent, H.Create_Config (ID, ID, IR.Create_Component_Location (0.0, 0.0, 0.0, "", "")));
   Receiver : M.LF_Status_Stream := M.Open_LF_Status (Channel);
   Saved    : constant M.LF_Status := M.Receive_LF_Status (Receiver, 1000);
begin
   M.Close (Receiver);
   H.Close (Channel);
   AMS.MEL.Close (Parent);
   Ada.Text_IO.Put_Line
     ("Aperture bytes:"
      & Ada.Strings.Unbounded.Length (Saved.Aperture_Config_ID)'Image
      & " LF:"
      & Saved.LF_ID'Image
      & " "
      & Saved.State'Image
      & " "
      & Saved.Fault'Image);
end AMS_MEL_IR_LF_Status_Example;
