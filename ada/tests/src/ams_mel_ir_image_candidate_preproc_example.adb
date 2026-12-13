with Ada.Command_Line;
with AMS.MEL.IR.Image.Metadata;
with AMS.MEL.IR.Track.Metadata;

procedure AMS_MEL_IR_Image_Candidate_PreProc_Example is
   package IR renames AMS.MEL.IR;
   package M renames IR.Image.Metadata;
   Parent   : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "candidate43-control");
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "example");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Image    : IR.Image_Stream :=
     IR.Open_Image_Control (Parent, IR.Create_Image_Control_Config (ID, ID, Location));
   Receiver : M.Candidate_Object_PreProc_Stream := M.Open_Candidate_Object_PreProcs (Image, 4);
   Snapshot : constant M.Candidate_Object_PreProc_Message :=
     M.Receive_Candidate_Object_PreProcs (Receiver, 1000);
begin
   M.Close (Receiver);
   IR.Close (Image);
   AMS.MEL.Close (Parent);
   if IR.Track.Metadata.Candidate_Object_PreProc_Count (Snapshot) /= 2
     or else not AMS.MEL.Shutdown (10000)
   then
      raise Program_Error;
   end if;
end AMS_MEL_IR_Image_Candidate_PreProc_Example;
