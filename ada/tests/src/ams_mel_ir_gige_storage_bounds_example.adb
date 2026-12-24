with Ada.Command_Line;
with Interfaces;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Discovery;
with AMS.MEL.IR.Image;

procedure AMS_MEL_IR_GigE_Storage_Bounds_Example is
   package IR renames AMS.MEL.IR;
   package Image renames IR.Image;
   package Channel renames IR.Channel;
   use type Interfaces.Unsigned_32;
   use type Image.Frame_Storage_Bounds;
   use type Channel.Channel_Type;
   use type Channel.Pixel_Format;

   Parent     : AMS.MEL.Session := AMS.MEL.Open (Ada.Command_Line.Argument (1), "camera-test-a");
   Discovered : constant IR.Discovery.Capability_Vectors.Vector :=
     IR.Discovery.Capabilities (Parent);
   Expected   : constant Image.Frame_Storage_Bounds := (3_072, 3_072, 0, 0, 3_072);
   Saved      : Image.Frame_Storage_Bounds;
   Found      : Boolean := False;
begin
   for Cap of Discovered loop
      for I in 1 .. Channel.Channel_Type_Count (Cap) loop
         if Channel.Channel_Type_At (Cap, I) = Channel.IRST_Image then
            if Found
              or else Channel.Format (Cap) /= Channel.Mono
              or else Channel.Bit_Depth (Cap) /= 8
              or else Channel.Number_Of_Bands (Cap) /= 1
              or else Channel.Width (Cap) /= 64
              or else Channel.Height (Cap) /= 48
              or else Channel.Row_Pitch (Cap) /= 64
              or else Channel.Buffer_Size (Cap) /= 3_072
            then
               raise Program_Error with "not the SDK-free 64x48 Mono8 profile";
            end if;
            Found := True;
            declare
               Config : constant IR.Image_Config :=
                 IR.Create_Image_Config
                   (Channel.Channel_ID (Cap),
                    Channel.Platform_ID (Cap),
                    Channel.Sensor_Location (Cap),
                    2,
                    3_072,
                    1);
               Stream : IR.Image_Stream := IR.Open_Image_Stream (Parent, Config);
            begin
               IR.Start (Stream);
               declare
                  Lease  : Image.Frame_Lease := Image.Acquire_Frame (Stream, 2_000);
                  Layout : constant Image.Image_Representation := Image.Representation (Lease);
               begin
                  Saved := Image.Storage_Bounds (Lease);
                  if Saved /= Expected
                    or else Image.Storage_Bounds (Lease) /= Saved
                    or else Layout.Width /= 64
                    or else Layout.Height /= 48
                    or else Layout.Row_Pitch_Bytes /= 64
                    or else Layout.Payload_Bytes /= 3_072
                  then
                     raise Program_Error with "SDK-free GigE image storage mismatch";
                  end if;
                  Image.Close (Lease);
               end;
               IR.Close (Stream);
            end;
         end if;
      end loop;
   end loop;
   AMS.MEL.Close (Parent);
   if not Found or else not AMS.MEL.Shutdown (10_000) or else Saved /= Expected then
      raise Program_Error with "GigE profile absent or cleanup failed";
   end if;
end AMS_MEL_IR_GigE_Storage_Bounds_Example;
