with Ada.Command_Line;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Track;

procedure AMS_MEL_IR_Registration_Example is
   package IR renames AMS.MEL.IR;
   Parent   : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "registration020-normal");
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "example");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Owner    : IR.Track.Track_Channel :=
     IR.Track.Open (Parent, IR.Track.Create_Config (ID, ID, Location));
   Object   : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
   View     : IR.Channel.View := IR.Track.As_Channel (Owner);
   Pattern  : constant IR.Pixel_Array := [1 .. 16 => 16#A5#];
   use type IR.Pixel_Array;
   use type IR.Buffer.Flag_Array;
begin
   IR.Buffer.Write_Storage (Object, 0, Pattern);
   IR.Buffer.Set_Flags (Object, [IR.Buffer.Host]);
   IR.Channel.Register_Buffer (View, Object);
   IR.Track.Enable (Owner);
   begin
      IR.Buffer.Write_Storage (Object, 0, Pattern);
      raise Program_Error with "registered Buffer must block storage access";
   exception
      when AMS.MEL.Provider_Error =>
         null;
   end;
   begin
      IR.Track.Close (Owner);
      raise Program_Error with "registered Buffer must block Track Close";
   exception
      when AMS.MEL.Provider_Error =>
         if not IR.Track.Is_Open (Owner) then
            raise Program_Error with "refused Close consumed the owner";
         end if;
   end;
   AMS.MEL.Close (Parent);
   IR.Channel.Disable (View);
   IR.Channel.Unregister_Buffer (View, Object);
   if IR.Buffer.Read_Storage (Object, 0, 16) /= Pattern
     or else IR.Buffer.Flags (Object) /= [IR.Buffer.Host]
     or else not IR.Buffer.Properties (Object).Buffer_Address_Matches
   then
      raise Program_Error with "Buffer storage, flags or identity changed";
   end if;
   IR.Buffer.Close (Object);
   IR.Track.Close (Owner);
   IR.Channel.Close (View);
end AMS_MEL_IR_Registration_Example;
