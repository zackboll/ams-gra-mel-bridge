private with Ada.Finalization;
private with AMS.MEL_C_API;

package AMS.MEL.IR.Buffer is
   --  Standalone provider Buffer with stable, zero-initialized bridge-owned
   --  host bytes. Channel.Register_Buffer retains its native graph without
   --  transferring ownership. For Image acquisition use Image.Receive or
   --  Image.Acquire_Frame, not direct storage access or checkout release here.
   --  While registration is active or uncertain, property/byte/flag operations
   --  and Close raise Provider_Error. Successful unregister must also reconcile
   --  remaining provider ownership before these operations become available.
   --  Serialize operations and closure on each owner. GPU/RDMA flags are only
   --  provider bookkeeping, never physical GPU/RDMA allocation promises.

   type Buffer_Flag is (Host, GPU, RDMA);
   --  Exact published alternatives in provider order.
   --  @enum Host Host bookkeeping value, representation zero.
   --  @enum GPU GPU bookkeeping value, representation one.
   --  @enum RDMA RDMA bookkeeping value, representation two.

   type Flag_Array is array (Positive range <>) of Buffer_Flag;
   --  Ordered copied flags, including duplicates; a null array is valid.

   type Image_Address_Kind is (Null_Image, Inside_Storage, Outside_Storage);
   --  Classification of the starting address only, not a validated image span.
   --  @enum Null_Image Provider returned a null image address.
   --  @enum Inside_Storage Starting address is within owned host bytes.
   --  @enum Outside_Storage Non-null starting address is outside host bytes.

   type Buffer_Properties is record
      Capacity_Bytes         : Natural;
      Initialized_Context    : Long_Long_Integer;
      Provider_Size          : Long_Long_Integer;
      Provider_Context       : Long_Long_Integer;
      Buffer_Address_Matches : Boolean;
      Image_Address          : Image_Address_Kind;
   end record;
   --  Independent snapshot; no native address can be dereferenced through it.
   --  @field Capacity_Bytes Original allocation size in bytes.
   --  @field Initialized_Context Exact signed context passed to init.
   --  @field Provider_Size Actual signed getSize result, without substitution.
   --  @field Provider_Context Actual signed getContext result.
   --  @field Buffer_Address_Matches Whether getBufferAddress equals owned storage.
   --  @field Image_Address Classification of getImageAddress, without layout inference.

   type Address_Location is (Null_Address, In_Owned_Storage, Outside_Owned_Storage);
   --  Classification relative to the original bridge-owned host allocation.
   --  @enum Null_Address The provider returned null.
   --  @enum In_Owned_Storage The start lies within the original allocation.
   --  @enum Outside_Owned_Storage A non-null start outside it, including one-past.

   type Address_Observation (Location : Address_Location := Null_Address) is private;
   --  A pointer-free starting-address observation.
   --  @field Location Classification of the start; defaults to Null_Address.

   function Byte_Offset (Observation : Address_Observation) return Natural;
   --  Observe location only; this does not provide an extent or storage access.
   --  @param Observation Starting address classified as In_Owned_Storage.
   --  @return Exact zero-based byte offset from the original allocation's start.
   --  @exception Constraint_Error Location is not In_Owned_Storage.

   type Buffer_Addresses is record
      Buffer_Start : Address_Observation;
      Image_Start  : Address_Observation;
   end record;
   --  An independent value that remains valid after ordinary Buffer closure.
   --  @field Buffer_Start Observation of the actual getBufferAddress result.
   --  @field Image_Start Observation of the actual getImageAddress result.

   type Host_Buffer is limited private;
   --  Limited owner retaining the provider and Session graph independently of
   --  the public Session. Prefer explicit Close; finalization never raises.

   function Open
     (Parent : Session; Size_Bytes : Positive; User_Context : Long_Long_Integer) return Host_Buffer;
   --  Allocate stable host bytes and initialize one provider Buffer exactly once.
   --  @param Parent Live provider Session supplying its instance and API manager.
   --  @param Size_Bytes Positive allocation capacity in bytes.
   --  @param User_Context Complete signed 64-bit initialization context.
   --  @return Independently owned, unregistered Buffer with zeroed storage.
   --  @exception Provider_Error Closed parent, allocation, factory or init failure;
   --  actual init Return is included in the error when available.

   function Is_Open (Object : Host_Buffer) return Boolean;
   --  Inspect local handle presence, not proof of provider cleanup or health.
   --  @param Object Owner to inspect.
   --  @return True while a native owner is retained.

   function Properties (Object : Host_Buffer) return Buffer_Properties;
   --  Query all four actual provider getters without dereferencing their pointers.
   --  @param Object Open owner.
   --  @return Independent property snapshot, including signed provider values.
   --  @exception Provider_Error Closed owner or provider exception.

   function Observe_Addresses (Object : Host_Buffer) return Buffer_Addresses;
   --  Observe both actual provider starts without reading memory through them.
   --  Offsets use the original allocation, never the reported provider size.
   --  An offset describes location only, not extent, stride, format, alignment
   --  or permission to access storage. Serialize with other uses and closure.
   --  @param Object Open owner with no active or unresolved registration or extra provider owner.
   --  @return Two independent, pointer-free start observations, published together on success.
   --  @exception Provider_Error Closed owner, unresolved ownership or provider exception.

   function Size_Bytes (Object : Host_Buffer) return Natural;
   --  Read original allocation capacity, not a potentially different provider size.
   --  @param Object Open owner.
   --  @return Original host allocation size in bytes.
   --  @exception Provider_Error Closed owner or provider exception.

   function User_Context (Object : Host_Buffer) return Long_Long_Integer;
   --  Read the actual provider context, including negative values.
   --  @param Object Open owner.
   --  @return Exact signed getContext result.
   --  @exception Provider_Error Closed owner or provider exception.

   function Flags (Object : Host_Buffer) return Flag_Array;
   --  Copy a fresh ordered provider vector, preserving empty lists and duplicates.
   --  @param Object Open owner; serialize provider-side flag mutation during this call.
   --  @return Independent one-based flag snapshot, possibly empty.
   --  @exception Provider_Error Closed owner, getFlags refusal/exception, unknown
   --  provider flag, allocation failure or vector growth between count and copy.

   procedure Set_Flags (Object : in out Host_Buffer; Values : Flag_Array);
   --  Replace the complete vector; void upstream method has no invented Return.
   --  @param Object Open owner to modify.
   --  @param Values Ordered replacement, including duplicates or an empty vector.
   --  @exception Provider_Error Closed owner, allocation or provider exception.

   procedure Add_Flag (Object : in out Host_Buffer; Flag : Buffer_Flag);
   --  Append one bookkeeping value without changing storage or acquisition.
   --  @param Object Open owner to modify.
   --  @param Flag Exact published flag to append, even if already present.
   --  @exception Provider_Error Closed owner or provider exception.

   function Read_Storage
     (Object : Host_Buffer; Offset : Natural; Count : Natural) return Pixel_Array;
   --  Copy owned host bytes; neither provider pointers nor image layout are used.
   --  @param Object Open owner to read.
   --  @param Offset Zero-based byte offset, at most capacity for an empty read.
   --  @param Count Byte count that must fit the remaining capacity.
   --  @return Independent one-based byte array, possibly empty.
   --  @exception Constraint_Error Span exceeds the original allocation bounds.
   --  @exception Provider_Error Owner is closed or native operation fails.

   procedure Write_Storage (Object : in out Host_Buffer; Offset : Natural; Bytes : Pixel_Array);
   --  Copy bytes into the fixed allocation without resizing or retaining Ada memory.
   --  @param Object Open owner to modify.
   --  @param Offset Zero-based byte offset, at most capacity for an empty write.
   --  @param Bytes Source bytes in array order, with arbitrary array lower bound.
   --  @exception Constraint_Error Span exceeds the original allocation bounds.
   --  @exception Provider_Error Owner is closed or native operation fails.

   procedure Close (Object : in out Host_Buffer);
   --  Idempotent explicit cleanup; never invokes upstream checkout release.
   --  Provider destruction precedes storage and Session graph teardown. If an
   --  extra provider shared owner exists, retain the graph instead of freeing it.
   --  @param Object Owner cleared only after proven ordinary cleanup.
   --  @exception Provider_Error Cleanup is uncertain; native graph stays retained.

   procedure Register_With_Channel (Channel : Channel_View; Object : in out Host_Buffer);
   --  Implementation entry shared with Channel.Register_Buffer; retains native
   --  resources without transferring this limited owner's public ownership.
   --  @param Channel Weak view of an attached, disabled C2, Health, Instrumentation,
   --  Track, Scheduling, Stacked or Image channel from the same native Session.
   --  @param Object Initialized unregistered Buffer; bytes and flags are blocked
   --  after entry until successful unregister and safe ownership reconciliation.
   --  @exception Provider_Error Invalid association/lifecycle, duplicate,
   --  provider refusal or exception; actual Return is reported when available.
   --  Refusal after entry conservatively retains the graph for explicit cleanup.

   procedure Unregister_From_Channel (Channel : Channel_View; Object : in out Host_Buffer);
   --  Implementation entry shared with Channel.Unregister_Buffer. Successful
   --  logical unregister does not prove callback quiescence; retained provider
   --  ownership or unresolved Image checkouts continue to block access/Close.
   --  @param Channel Same concrete disabled channel used for registration.
   --  @param Object Original limited owner, preserved unchanged on failure.
   --  @exception Provider_Error Wrong association/lifecycle, duplicate unregister,
   --  refusal or exception; actual Return is reported when available. Unresolved
   --  ownership may retain the native graph until process exit; no release call.

private
   type Address_Observation (Location : Address_Location := Null_Address) is record
      case Location is
         when In_Owned_Storage =>
            Offset : Natural := 0;

         when others =>
            null;
      end case;
   end record;

   type Host_Buffer is new Ada.Finalization.Limited_Controlled with record
      Handle : aliased AMS.MEL_C_API.Buffer_Handle := AMS.MEL_C_API.Null_Buffer;
   end record;
   overriding
   procedure Finalize (Object : in out Host_Buffer);
   --  Non-raising cleanup fallback; uncertain native graphs remain allocated.
   --  @param Object Owner whose ordinary cleanup is attempted without release.
end AMS.MEL.IR.Buffer;
