with Ada.Command_Line;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Buffer;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Scheduling;

procedure AMS_MEL_IR_Registration_Example is
   package IR renames AMS.MEL.IR;
   Parent   : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "registration020-normal");
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "example");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Owner    : IR.Scheduling.Scheduling_Channel :=
     IR.Scheduling.Open (Parent, IR.Scheduling.Create_Config (ID, ID, Location));
   Object   : IR.Buffer.Host_Buffer := IR.Buffer.Open (Parent, 16, -20);
   View     : IR.Channel.View := IR.Scheduling.As_Channel (Owner);
begin
   IR.Buffer.Write_Storage (Object, 0, [1 .. 16 => 16#A5#]);
   IR.Buffer.Set_Flags (Object, [IR.Buffer.Host]);
   IR.Channel.Register_Buffer (View, Object);
   IR.Scheduling.Enable (Owner);
   begin
      IR.Scheduling.Close (Owner);
      raise Program_Error with "registered Buffer must block Scheduling Close";
   exception
      when AMS.MEL.Provider_Error =>
         if not IR.Scheduling.Is_Open (Owner) then
            raise Program_Error with "refused Close consumed the owner";
         end if;
   end;
   AMS.MEL.Close (Parent);
   IR.Channel.Disable (View);
   IR.Channel.Unregister_Buffer (View, Object);
   if IR.Buffer.Read_Storage (Object, 0, 16)'Length /= 16 then
      raise Program_Error;
   end if;
   IR.Buffer.Close (Object);
   IR.Scheduling.Close (Owner);
   IR.Channel.Close (View);
end AMS_MEL_IR_Registration_Example;
