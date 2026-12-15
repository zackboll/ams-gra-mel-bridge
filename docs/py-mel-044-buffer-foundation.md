# PY-MEL-044 — Safe Python IR host Buffer foundation

`Session.open_host_buffer(size, context=0)` returns a unique `HostBuffer`
owning one standalone, application-owned IR Buffer. The existing native
bridge allocates fixed, zero-filled host storage, calls the provider
`getBuffer` factory and `Buffer::init` exactly once, and retains the provider
Buffer, Session, Control, API manager and provider library. Python allocates
no long-lived storage and never passes a Python address to the provider.
The eight existing `ams_mel_ir_buffer_*` exports are reused; there is no
native, export-map, header or vendor change.

This is **standalone host storage only**. It is not an acquired image, frame,
channel registration, checkout lease, image layout, GPU allocation or RDMA
transfer, and `Buffer::release` is never called.

## Public API

`ams_mel` and `ams_mel.ir` export the same canonical objects (module
`ams_mel`): `HostBuffer`, `BufferInfo`, `BufferFlag`, `BufferImageLocation`
and `HostBufferError`. The implementation is private (`ams_mel._buffer`).

- `HostBuffer.info() -> BufferInfo`, `flags() -> tuple[BufferFlag, ...]`,
  `set_flags(flags)`, `add_flag(flag)`, `read_storage(offset, count) -> bytes`,
  `write_storage(offset, data)`, `close()`, `is_open`, and context-manager use.
- `BufferInfo` is a frozen, picklable value: `storage_size`,
  `initialized_context` (the original values), `provider_size`,
  `provider_context` (the actual signed provider getters, never normalized
  or substituted, possibly negative or different), `buffer_address_matches`
  (exact Boolean) and `image_location`.
- `BufferFlag` preserves `HOST`, `GPU` and `RDMA` (0, 1, 2).
  `BufferImageLocation` preserves `NULL`, `IN_STORAGE` and `OUTSIDE_STORAGE`.
  `IN_STORAGE` establishes no readable image extent, format or stride.
- No handle, ctypes structure, address, view or borrowed native slice is
  public. `HostBuffer()` raises `TypeError`; `copy`, `deepcopy` and pickling
  of an owner are rejected.

## Validation, storage and flags

`size` must be an exact `int` in `1..min(INT64_MAX, SIZE_MAX, sys.maxsize)`;
`context` an exact `int` in the complete signed 64-bit range. `bool`, int
subclasses, floats and out-of-range values fail locally before dispatch.
Native allocation limits and failures remain authoritative. Only a live
Session may create a Buffer; the Session is rechecked after preparation.

Open initializes the output to NULL and the Return to `UINT32_MAX` and calls
native once. A Buffer is published only for `AMS_MEL_OK`, a non-null owner,
Return `0` (Success) and an empty well-formed diagnostic. Any other outcome
that published an owner receives exactly one best-effort Close; its failure
cannot replace the original error and leaves the native graph retained.

Reads return an independent `bytes` object. Writes accept exact `bytes`,
`bytearray` or a one-dimensional C-contiguous `memoryview` of format `'B'`;
other formats, strided or multidimensional views, released views and other
types are rejected. The input is snapshotted before validation and copied
into a temporary ctypes array for the synchronous call; nothing is retained.
Bounds are checked against the immutable original capacity, never
`provider_size`, as `offset <= size` and `count <= size - offset`, before
allocation or native access. An empty span at exactly the end is valid; one
past the end is not. A failed read returns no bytes.

Flags are bookkeeping only: GPU/RDMA never change the host allocation.
`set_flags` accepts any iterable of `BufferFlag` members (not `str`, bytes,
ints, Booleans or other enumerations), validates all elements first and
dispatches once. `flags()` performs a zero-capacity count query, validates
status/count/diagnostic/Return, allocates once and performs at most one copy.
A shrinking vector is accepted. Growth returns `BUFFER_TOO_SMALL` without
retry. Contradictory status/count relationships, missing or non-Success
Returns, impossible counts, counts beyond capacity and unknown or unwritten
elements are protocol inconsistencies. Order, duplicates and emptiness are
preserved in an immutable tuple.

## Ownership and Close

A successful `HostBuffer` keeps no reference to the Python `Session` and
remains usable after the Session is closed or collected. Operations and Close
on one owner require external serialization; the GIL is not a lifetime
guarantee. The native bridge serializes operations on a live handle.

- Successful Close consumes the handle; repeated Close is a no-op and later
  operations fail locally (`PROVIDER_FAILED`, no native status).
- A failed Close that leaves the **same** handle (for example
  `foundation-retained`, where the provider holds another shared owner)
  keeps `is_open` true for an explicit retry; nothing is claimed destroyed.
- A Close that consumed the handle is never retried, even with a malformed
  diagnostic. A contradictory result (success with the handle left, or a
  different handle) makes ownership unresolved: no further native call is
  made, the owner is reported closed and the graph is conservatively retained.
- The finalizer makes one silent Close attempt with null diagnostics, never
  loops, never raises and never calls `shutdown`.
- Context exit closes; an exception from the body is never masked.

Native destruction is the existing order: provider Buffer while host storage
is valid, host storage, then Control, API manager and finally the provider
library. `ams_mel_shutdown` is unchanged and times out while a Buffer owner
is outstanding.

## Errors

`HostBufferError(MelError)` carries `kind`, `native_status`, `diagnostic`,
`diagnostic_required` and `provider_return` independently and pickles
canonically. `provider_return` is the exact `Buffer::init` Return for Open or
the latest `Buffer::getFlags` Return for `flags()`, including unknown values,
and `None` for `UINT32_MAX` or for operations without an upstream Return
(getters, void setters, storage copies and Close). A Success Return with a
native failure stays distinct, for example `foundation-unknown-flag` is
`PROVIDER_FAILED` (11) with Return `0`. Local, closed-owner and preparation
errors have no native status. Malformed or oversized diagnostics retain the
native status, required size and Return; no operation is replayed.

## Compiled-mock example

Use the repository's compiled IR mock in `AMS_MEL_TEST_PROVIDER_DIR`, an
already built facade in `AMS_MEL_NATIVE_LIB` and the package on `PYTHONPATH`.

```python
import os
from pathlib import Path

from ams_mel import BufferFlag, BufferImageLocation, Session

mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
with Session.open(mock, "foundation-normal", "") as session:
    buffer = session.open_host_buffer(4096, context=-20)

# The Session wrapper is closed; the Buffer retains its own native graph.
with buffer:
    info = buffer.info()
    assert (info.storage_size, info.initialized_context) == (4096, -20)
    assert (info.provider_size, info.provider_context) == (4096, -20)
    assert info.buffer_address_matches
    assert info.image_location is BufferImageLocation.IN_STORAGE
    assert buffer.read_storage(0, 4) == bytes(4)  # zero-filled host storage

    buffer.write_storage(0, b"\x00\x01\xfe\xff")
    assert buffer.read_storage(0, 4) == b"\x00\x01\xfe\xff"

    buffer.set_flags((BufferFlag.HOST, BufferFlag.GPU))
    buffer.add_flag(BufferFlag.HOST)  # bookkeeping only; still host memory
    assert buffer.flags() == (BufferFlag.HOST, BufferFlag.GPU, BufferFlag.HOST)
    print(info)
    print(buffer.flags())
assert not buffer.is_open
```

## Scope and coverage

Python IR operations (`ir/operation`) advance by nine: seven complete
(`getBuffer`, `init`, `getSize`, `getContext`, `getFlags`, `setFlags`,
`addFlag`) and two partial (`getBufferAddress` as an equality, and
`getImageAddress` as a three-way classification, because no raw address is
exposed). `BufferFlag` becomes a complete Python representation with a
direct audit of all three published alternatives. `Buffer::release`,
`Channel::registerBuffer`/`unregisterBuffer`, Scheduling Buffer registration,
image checkout, FrameLease, zero-copy and GPU/RDMA allocation are outside this
task. Scheduling campaign coverage remains **17/19**. Ada classifications,
frozen mappings and earlier task records are unchanged.

Evidence is Linux LP64 and compiled-mock only; no real provider, hardware,
32-bit platform or callback quiescence is established.
