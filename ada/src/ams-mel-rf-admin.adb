with Interfaces;
with Interfaces.C;
with Interfaces.C.Strings;
with System;

package body AMS.MEL.RF.Admin is
   package C renames AMS.MEL_C_API;
   package CS renames Interfaces.C.Strings;
   use type Interfaces.Integer_32;
   use type Interfaces.Unsigned_32;
   use type C.RF_Admin_Handle;
   use type Interfaces.C.char;

   type Diagnostic is array (C.Size_T range <>) of aliased Interfaces.C.char with Convention => C;
   subtype Fixed_Diagnostic is Diagnostic (0 .. 511);
   type String_Owner is new Ada.Finalization.Limited_Controlled with record
      Value : CS.chars_ptr := CS.Null_Ptr;
   end record;
   overriding
   procedure Finalize (Value : in out String_Owner) is
   begin
      CS.Free (Value.Value);
   end Finalize;

   function Message (Buffer : Diagnostic) return String is
      Last : Natural := 0;
   begin
      while Last < Buffer'Length and then Buffer (C.Size_T (Last)) /= Interfaces.C.nul loop
         Last := Last + 1;
      end loop;
      declare
         Text : String (1 .. Last);
      begin
         for I in Text'Range loop
            Text (I) := Character'Val (Interfaces.C.char'Pos (Buffer (C.Size_T (I - 1))));
         end loop;
         return (if Last = 0 then "native RF Admin operation failed" else Text);
      end;
   end Message;

   procedure Check (Code : Interfaces.Integer_32; Buffer : Diagnostic) is
   begin
      if Code /= C.Success then
         raise Provider_Error with Message (Buffer);
      end if;
   end Check;

   function Open (Library_Path : String; Configuration : String) return Admin_MEL is
      Library_C, Configuration_C : String_Owner;
      D                          : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      R                          : aliased C.Size_T := 0;
   begin
      for Item of Library_Path loop
         if Item = Character'Val (0) then
            raise Constraint_Error with "Library_Path contains an embedded NUL";
         end if;
      end loop;
      for Item of Configuration loop
         if Item = Character'Val (0) then
            raise Constraint_Error with "Configuration contains an embedded NUL";
         end if;
      end loop;
      Library_C.Value := CS.New_String (Library_Path);
      Configuration_C.Value := CS.New_String (Configuration);
      return Result : Admin_MEL do
         Check
           (C.RF_Admin_Open
              (Library_C.Value,
               Configuration_C.Value,
               Result.Handle'Access,
               D'Address,
               D'Length,
               R'Access),
            D);
      end return;
   end Open;

   function Query_Provider_Version (Object : Admin_MEL) return AMS.MEL.Provider_Version is
      function Read_Version
        (Output              : access C.Provider_Version_V1;
         Diagnostic          : System.Address;
         Diagnostic_Capacity : C.Size_T;
         Diagnostic_Required : access C.Size_T) return Interfaces.Integer_32
      is (C.RF_Admin_Get_Provider_Version
            (Object.Handle, Output, Diagnostic, Diagnostic_Capacity, Diagnostic_Required));
   begin
      if not Is_Open (Object) then
         raise Provider_Error with "RF AdminMEL is closed";
      end if;
      return Copy_Provider_Version (Read_Version'Access);
   end Query_Provider_Version;

   function Is_Open (Object : Admin_MEL) return Boolean
   is (Object.Handle /= C.Null_RF_Admin);

   function Command_State (Object : Admin_MEL; State : AMS.MEL.Status.MFA_State) return Boolean is
      D        : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      R        : aliased C.Size_T := 0;
      Accepted : aliased Interfaces.Unsigned_32 := 0;
   begin
      Check
        (C.RF_Admin_Command_State
           (Object.Handle,
            Interfaces.Unsigned_32 (AMS.MEL.Status.MFA_State'Enum_Rep (State)),
            Accepted'Access,
            D'Address,
            D'Length,
            R'Access),
         D);
      if Accepted > 1 then
         raise Provider_Error with "invalid native RF Admin boolean";
      end if;
      return Accepted = 1;
   end Command_State;

   procedure Close (Object : in out Admin_MEL) is
      D : aliased Fixed_Diagnostic := [others => Interfaces.C.nul];
      R : aliased C.Size_T := 0;
   begin
      Check (C.RF_Admin_Close (Object.Handle'Access, D'Address, D'Length, R'Access), D);
   end Close;

   overriding
   procedure Finalize (Object : in out Admin_MEL) is
      Ignored : Interfaces.Integer_32;
   begin
      Ignored := C.RF_Admin_Close (Object.Handle'Access, System.Null_Address, 0, null);
   exception
      when others =>
         Object.Handle := C.Null_RF_Admin;
   end Finalize;
end AMS.MEL.RF.Admin;
