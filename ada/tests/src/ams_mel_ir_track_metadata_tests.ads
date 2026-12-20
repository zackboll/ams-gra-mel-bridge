with AMS.MEL.IR.Track.Metadata;

package AMS_MEL_IR_Track_Metadata_Tests is
   procedure Check_Rich_Candidate
     (Message : AMS.MEL.IR.Track.Metadata.Candidate_Object_Message; Context : String);
   procedure Check_Rich_PreProc
     (Message : AMS.MEL.IR.Track.Metadata.Candidate_Object_PreProc_Message; Context : String);
   procedure Check_Hot_Region_Domain
     (Message : AMS.MEL.IR.Track.Metadata.Candidate_Object_PreProc_Message; Context : String);
   procedure Run (Provider_Path : String);
end AMS_MEL_IR_Track_Metadata_Tests;
