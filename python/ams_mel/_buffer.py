"""Private implementation of the safe standalone IR host Buffer."""

from __future__ import annotations

from collections.abc import Iterable
import ctypes as _ctypes
from dataclasses import dataclass
from enum import IntEnum
import sys
from typing import Any

from . import _native
from ._errors import (
    ErrorKind,
    MelError,
    _DIAGNOSTIC_CAPACITY,
    _decode_complete_buffer,
    _kind_from_status,
)


_NO_PROVIDER_RETURN = 0xFFFFFFFF
_RETURN_SUCCESS = 0
_UINT64_MAX = (1 << 64) - 1
_INT64_MIN = -(1 << 63)
_INT64_MAX = (1 << 63) - 1
_SIZE_T_MAX = (1 << (_ctypes.sizeof(_ctypes.c_size_t) * 8)) - 1
# Largest allocation the native ABI accepts that Python can also index and
# return as one bytes object: uint64/INT64_MAX, size_t and Py_ssize_t.
_MAX_STORAGE = min(_INT64_MAX, _SIZE_T_MAX, sys.maxsize)
# A count whose uint32_t copy array cannot be indexed is not a real vector.
_MAX_FLAGS = sys.maxsize // _ctypes.sizeof(_ctypes.c_uint32)


class BufferFlag(IntEnum):
    """Published IR ``BufferFlag`` bookkeeping alternatives.

    GPU and RDMA describe provider bookkeeping only. They never change the
    bridge-owned host allocation into GPU- or RDMA-backed memory.
    """

    HOST = _native.AMS_MEL_IR_BUFFER_HOST
    GPU = _native.AMS_MEL_IR_BUFFER_GPU
    RDMA = _native.AMS_MEL_IR_BUFFER_RDMA


class BufferImageLocation(IntEnum):
    """Classification of the provider image start address; never an address.

    ``IN_STORAGE`` says only that the starting address lies inside the
    original allocation. It establishes no readable image extent, format,
    stride or layout.
    """

    NULL = _native.AMS_MEL_IR_BUFFER_IMAGE_NULL
    IN_STORAGE = _native.AMS_MEL_IR_BUFFER_IMAGE_IN_STORAGE
    OUTSIDE_STORAGE = _native.AMS_MEL_IR_BUFFER_IMAGE_OUTSIDE_STORAGE


def _check_int(value: object, name: str, low: int, high: int) -> None:
    # Exclude bool and int subclasses: their hooks could pass a check that
    # ctypes would not honour (it converts modulo the C width).
    if type(value) is not int:
        raise HostBufferError(ErrorKind.INVALID_ARGUMENT, f"{name} must be an exact int")
    if not low <= value <= high:
        raise HostBufferError(ErrorKind.INVALID_ARGUMENT, f"{name} is outside its supported range")


@dataclass(frozen=True)
class BufferInfo:
    """Independent snapshot of one standalone host Buffer.

    ``storage_size`` and ``initialized_context`` are the original allocation
    and initialization values. ``provider_size`` and ``provider_context`` are
    the provider's actual signed getter results, which may be negative or
    differ from the originals; they are never normalized or substituted.
    ``buffer_address_matches`` reports whether ``getBufferAddress`` equals
    the bridge-owned storage start. No raw address is ever exposed. Use the
    original ``storage_size``, never ``provider_size``, as the accessible length.
    """

    storage_size: int
    initialized_context: int
    provider_size: int
    provider_context: int
    buffer_address_matches: bool
    image_location: BufferImageLocation

    def __post_init__(self) -> None:
        _check_int(self.storage_size, "storage_size", 0, _UINT64_MAX)
        for name in ("initialized_context", "provider_size", "provider_context"):
            _check_int(getattr(self, name), name, _INT64_MIN, _INT64_MAX)
        if type(self.buffer_address_matches) is not bool:
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "buffer_address_matches must be bool")
        if not any(self.image_location is member for member in BufferImageLocation):
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "image_location must be BufferImageLocation")


class HostBufferError(MelError):
    """Failure of a standalone host Buffer operation, with independent evidence.

    ``native_status`` is the exact native status, or ``None`` for local
    validation, closed-owner and preparation failures. ``provider_return`` is
    the exact upstream ``Return`` (known or unknown) published by
    ``Buffer::init`` for :meth:`Session.open_host_buffer` or by the latest
    ``Buffer::getFlags`` for :meth:`HostBuffer.flags`; ``None`` means no Return
    was published. Void provider operations never receive an invented Return.
    A Success Return can accompany a native failure, for example an unknown
    provider flag. An oversized failure diagnostic is never replayed: its text
    is ``None`` and ``diagnostic_required`` (including the NUL) is preserved.
    """

    def __init__(
        self,
        kind: ErrorKind,
        diagnostic: str | None,
        diagnostic_required: int | None = None,
        native_status: int | None = None,
        provider_return: int | None = None,
    ) -> None:
        super().__init__(kind, diagnostic, diagnostic_required, native_status)
        self.provider_return = provider_return

    def __reduce__(self):
        return (type(self), (self.kind, self.diagnostic, self.diagnostic_required,
                             self.native_status, self.provider_return))


def _prepare(operation: str) -> tuple[Any, Any]:
    try:
        diagnostic = _ctypes.create_string_buffer(_DIAGNOSTIC_CAPACITY)
        _ctypes.memset(diagnostic, 0xFF, _DIAGNOSTIC_CAPACITY)
        return diagnostic, _ctypes.c_size_t()
    except MemoryError as error:
        raise HostBufferError(ErrorKind.RESOURCE_EXHAUSTED,
                              f"unable to prepare host Buffer {operation} storage") from error


def _returned(result: Any) -> int | None:
    value = int(result.value)
    return None if value == _NO_PROVIDER_RETURN else value


def _allocate(ctype: Any, count: int) -> Any:
    """Single point for temporary ctypes arrays; failure is resource exhaustion."""
    try:
        return (ctype * count)()
    except (MemoryError, OverflowError) as error:
        raise HostBufferError(ErrorKind.RESOURCE_EXHAUSTED, "unable to allocate host Buffer copy storage") from error


def _record(status: int, diagnostic: Any, required: Any, provider_return: int | None) -> str | None:
    """Validate one diagnostic record; returns its text (``None`` if oversized)."""
    size = int(required.value)
    message = None
    if size == 0:
        raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY, "native diagnostic requires invalid capacity 0",
                              size, status, provider_return)
    if size <= len(diagnostic):
        try:
            message = _decode_complete_buffer(diagnostic.raw[:size], "diagnostic")
        except MelError as error:
            raise HostBufferError(error.kind, error.diagnostic, size, status, provider_return) from error
    if status == _native.AMS_MEL_OK and size != 1:
        raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY,
                              message or "successful native call returned a diagnostic",
                              size, status, provider_return)
    return message


def _failure(status: int, message: str | None, required: Any, provider_return: int | None) -> HostBufferError:
    return HostBufferError(_kind_from_status(status), message or None, int(required.value), status, provider_return)


def _call(operation: str, dispatch: Any) -> None:
    """One native call without a provider Return; never replayed for diagnostics."""
    diagnostic, required = _prepare(operation)
    status = int(dispatch(diagnostic, len(diagnostic), _ctypes.byref(required)))
    message = _record(status, diagnostic, required, None)
    if status != _native.AMS_MEL_OK:
        raise _failure(status, message, required, None)


def _open_host_buffer(session: Any, size: int, context: int) -> HostBuffer:
    _check_int(size, "size", 1, _MAX_STORAGE)
    _check_int(context, "context", _INT64_MIN, _INT64_MAX)
    if not session.is_open:
        raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "Session is closed")
    try:
        owner = _native.IrBufferHandle()
        owner_pointer = _ctypes.pointer(owner)
        result = _ctypes.c_uint32(_NO_PROVIDER_RETURN)
        result_pointer = _ctypes.byref(result)
    except MemoryError as error:
        raise HostBufferError(ErrorKind.RESOURCE_EXHAUSTED, "unable to prepare host Buffer open storage") from error
    diagnostic, required = _prepare("open")
    required_pointer = _ctypes.byref(required)
    open_native = _native.ams_mel_ir_buffer_open
    # Preparation can run Python code; check the live Session at dispatch.
    if not session.is_open:
        raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "Session is closed")
    published = False
    try:
        status = int(open_native(session._owner, size, context, owner_pointer, result_pointer,
                                 diagnostic, len(diagnostic), required_pointer))
        provider_return = _returned(result)
        message = _record(status, diagnostic, required, provider_return)
        if status != _native.AMS_MEL_OK:
            raise _failure(status, message, required, provider_return)
        if not owner.value or provider_return != _RETURN_SUCCESS:
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY,
                                  "Buffer Open succeeded without an owner and a Success initialization Return",
                                  int(required.value), status, provider_return)
        buffer = HostBuffer._from_owner(owner, owner_pointer, size, context)
        published = True
        return buffer
    finally:
        if not published:
            # Exactly one best-effort cleanup of an unexpected owner. A failed
            # or raising Close leaves the native graph conservatively retained;
            # the original failure is preserved and no finalizer owns the slot.
            try:
                if owner.value:
                    _native.ams_mel_ir_buffer_close(owner_pointer, None, 0, None)
            except BaseException:
                pass


class HostBuffer:
    """Unique owner of one standalone, application-owned IR host Buffer.

    Created by :meth:`Session.open_host_buffer`. The native owner holds a
    fixed, initially zero-filled host allocation and retains the provider
    Buffer, Session, Control, API manager and provider library it needs, so
    it remains usable after the public :class:`Session` is closed or
    collected. It retains no reference to the Python Session. This is not a
    delivered image, channel registration, checkout or GPU/RDMA allocation,
    and ``Buffer::release`` is never called.

    Storage is accessed only through copying reads and writes bounded by the
    original allocation; no address, view or borrowed slice is exposed.
    Serialize every operation and :meth:`close` on one owner; the GIL is not
    a lifetime guarantee. Copying and pickling are rejected.
    """

    def __init__(self) -> None:
        raise TypeError("use Session.open_host_buffer")

    @classmethod
    def _from_owner(cls, owner: Any, owner_pointer: Any, size: int, context: int) -> HostBuffer:
        buffer = cls.__new__(cls)
        buffer._owner = owner
        buffer._owner_pointer = owner_pointer
        buffer._close_function = _native.ams_mel_ir_buffer_close
        buffer._storage_size = size
        buffer._context = context
        buffer._close_state = "live"
        return buffer

    def __copy__(self) -> HostBuffer:
        raise TypeError("HostBuffer is a unique native owner")

    def __deepcopy__(self, memo: object) -> HostBuffer:
        raise TypeError("HostBuffer is a unique native owner")

    def __reduce_ex__(self, protocol: int) -> Any:
        raise TypeError("HostBuffer has unique ownership and cannot be pickled")

    @property
    def is_open(self) -> bool:
        """Whether this object still owns its native Buffer; not provider health."""
        return getattr(self, "_close_state", None) == "live" and bool(self._owner.value)

    def _live(self) -> Any:
        if not self.is_open:
            detail = ("HostBuffer ownership is unresolved after Close"
                      if getattr(self, "_close_state", None) == "uncertain" else "HostBuffer is closed")
            raise HostBufferError(ErrorKind.PROVIDER_FAILED, detail)
        return self._owner

    def info(self) -> BufferInfo:
        """Return an independent :class:`BufferInfo` of original and provider values.

        Raises :class:`HostBufferError` for a closed owner, a native failure
        (``provider_return`` is always ``None``: the getters publish no Return)
        or an unknown Boolean/image-location value.
        """
        owner = self._live()
        raw = _native.IrBufferInfoV1()
        _call("info", lambda diagnostic, capacity, required: _native.ams_mel_ir_buffer_get_info(
            owner, _ctypes.byref(raw), diagnostic, capacity, required))
        matches = int(raw.buffer_address_matches)
        if matches not in (0, 1):
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY,
                                  f"native Buffer info has invalid address-match Boolean {matches}", 1, 0)
        try:
            location = BufferImageLocation(int(raw.image_location))
        except ValueError as error:
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY,
                                  "native Buffer info has an unknown image location", 1, 0) from error
        if int(raw.storage_size) != self._storage_size or int(raw.initialized_context) != self._context:
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY,
                                  "native Buffer info contradicts the original allocation", 1, 0)
        return BufferInfo(int(raw.storage_size), int(raw.initialized_context), int(raw.provider_size),
                          int(raw.provider_context), matches == 1, location)

    def _span(self, offset: object, count: object) -> None:
        # Checked against the immutable original capacity, never provider_size.
        _check_int(offset, "offset", 0, _UINT64_MAX)
        _check_int(count, "count", 0, _MAX_STORAGE)
        if offset > self._storage_size or count > self._storage_size - offset:
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "host Buffer span exceeds original storage")

    def read_storage(self, offset: int, count: int) -> bytes:
        """Copy ``count`` bytes starting at ``offset`` into a new immutable object.

        Every byte is preserved. An empty read at exactly the end of the
        allocation is valid. The complete span is validated before any
        allocation or native access, and no bytes are returned on failure.
        """
        owner = self._live()
        self._span(offset, count)
        output = _allocate(_ctypes.c_uint8, count) if count else None
        _call("read", lambda diagnostic, capacity, required: _native.ams_mel_ir_buffer_read_storage(
            owner, offset, output, count, diagnostic, capacity, required))
        try:
            return bytes(output) if count else b""
        except MemoryError as error:
            raise HostBufferError(ErrorKind.RESOURCE_EXHAUSTED, "unable to allocate host Buffer read result") from error

    def write_storage(self, offset: int, data: bytes | bytearray | memoryview) -> None:
        """Copy ``data`` into the fixed host allocation starting at ``offset``.

        Accepts exact ``bytes``, ``bytearray`` or a one-dimensional,
        C-contiguous ``memoryview`` of format ``'B'``. The input is captured as
        an immutable snapshot before validation and is not retained after the
        call. An empty write at exactly the end of the allocation is valid.
        """
        owner = self._live()
        payload = _capture(data)
        count = len(payload)
        self._span(offset, count)
        source = None
        if count:
            source = _allocate(_ctypes.c_uint8, count)
            _ctypes.memmove(source, payload, count)
        _call("write", lambda diagnostic, capacity, required: _native.ams_mel_ir_buffer_write_storage(
            owner, offset, source, count, diagnostic, capacity, required))

    def flags(self) -> tuple[BufferFlag, ...]:
        """Return the provider's current flags in order, with duplicates.

        Makes one count query and at most one bounded copy query. A shrinking
        list is accepted; a list that grows between the two queries fails
        without partial results or another retry. ``provider_return`` on
        :class:`HostBufferError` is the latest ``getFlags`` Return.
        """
        owner = self._live()
        # Unwritten outputs must not look like a valid empty list or Return.
        count, result = _ctypes.c_size_t(_SIZE_T_MAX), _ctypes.c_uint32(_NO_PROVIDER_RETURN)
        diagnostic, required = _prepare("flags")
        status = int(_native.ams_mel_ir_buffer_get_flags(
            owner, None, 0, _ctypes.byref(count), _ctypes.byref(result),
            diagnostic, len(diagnostic), _ctypes.byref(required)))
        provider_return = _returned(result)
        message = _record(status, diagnostic, required, provider_return)
        expected = int(count.value)
        if status not in (_native.AMS_MEL_OK, _native.AMS_MEL_BUFFER_TOO_SMALL):
            raise _failure(status, message, required, provider_return)
        if (provider_return != _RETURN_SUCCESS or (status == _native.AMS_MEL_OK) != (expected == 0)
                or expected > _MAX_FLAGS):
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY, "inconsistent Buffer flags count query",
                                  int(required.value), status, provider_return)
        if not expected:
            return ()
        try:
            values = _allocate(_ctypes.c_uint32, expected)
        except HostBufferError as error:
            raise HostBufferError(error.kind, error.diagnostic, int(required.value), status,
                                  provider_return) from error
        # Unwritten elements stay an unpublished alternative and are rejected.
        _ctypes.memset(values, 0xFF, _ctypes.sizeof(values))
        count, result = _ctypes.c_size_t(_SIZE_T_MAX), _ctypes.c_uint32(_NO_PROVIDER_RETURN)
        diagnostic, required = _prepare("flags")
        status = int(_native.ams_mel_ir_buffer_get_flags(
            owner, values, expected, _ctypes.byref(count), _ctypes.byref(result),
            diagnostic, len(diagnostic), _ctypes.byref(required)))
        provider_return = _returned(result)
        message = _record(status, diagnostic, required, provider_return)
        if status != _native.AMS_MEL_OK:
            raise _failure(status, message, required, provider_return)
        actual = int(count.value)
        if provider_return != _RETURN_SUCCESS or actual > expected:
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY, "invalid successful Buffer flags copy",
                                  1, status, provider_return)
        try:
            return tuple(BufferFlag(values[index]) for index in range(actual))
        except ValueError as error:
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY, "unknown or unwritten Buffer flag",
                                  1, status, provider_return) from error

    def set_flags(self, flags: Iterable[BufferFlag]) -> None:
        """Replace the ordered flag list; duplicates and an empty list are kept.

        Every element must be a :class:`BufferFlag`; the complete input is
        validated before the single native call. The provider setter is void,
        so no Return is reported.
        """
        owner = self._live()
        if isinstance(flags, (str, bytes, bytearray, memoryview)):
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "flags must be an iterable of BufferFlag")
        try:
            values = tuple(flags)
        except TypeError as error:
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "flags must be an iterable of BufferFlag") from error
        if not all(any(value is member for member in BufferFlag) for value in values):
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "every flag must be BufferFlag")
        raw = None
        if values:
            raw = _allocate(_ctypes.c_uint32, len(values))
            for index, value in enumerate(values):
                raw[index] = int(value)
        _call("set flags", lambda diagnostic, capacity, required: _native.ams_mel_ir_buffer_set_flags(
            owner, raw, len(values), diagnostic, capacity, required))

    def add_flag(self, flag: BufferFlag) -> None:
        """Append one flag, even if already present. No Return is reported."""
        owner = self._live()
        if not any(flag is member for member in BufferFlag):
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "flag must be BufferFlag")
        _call("add flag", lambda diagnostic, capacity, required: _native.ams_mel_ir_buffer_add_flag(
            owner, int(flag), diagnostic, capacity, required))

    def close(self) -> None:
        """Destroy the Buffer; idempotent, and retryable only after retention.

        Success consumes the owner. A failure that leaves the native owner in
        place, for example while another provider owner still shares the
        Buffer, keeps this object open for an explicit later retry and does
        not claim destruction. A consumed owner is never retried, even when
        its diagnostic is malformed. A contradictory result leaves ownership
        unresolved: no further native call is made and the graph is retained.
        """
        state = getattr(self, "_close_state", None)
        if state == "consumed" or state is None:
            return
        if state == "uncertain":
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY, "HostBuffer ownership unresolved after Close")
        original = self._owner.value
        diagnostic, required = _prepare("close")
        required_pointer = _ctypes.byref(required)
        close_native = self._close_function
        self._close_state = "uncertain"
        status = int(close_native(self._owner_pointer, diagnostic, len(diagnostic), required_pointer))
        current = self._owner.value
        if not current:
            self._close_state = "consumed"
        elif current == original and status != _native.AMS_MEL_OK:
            self._close_state = "live"
        message = _record(status, diagnostic, required, None)
        if status != _native.AMS_MEL_OK:
            raise _failure(status, message, required, None)
        if self._close_state != "consumed":
            raise HostBufferError(ErrorKind.PROTOCOL_INCONSISTENCY, "Buffer Close succeeded without consuming the owner",
                                  int(required.value), status)

    def __enter__(self) -> HostBuffer:
        """Return this open owner."""
        self._live()
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Close on exit without masking an exception raised by the with body."""
        if self.is_open:
            if exception_type is None:
                self.close()
            else:
                try:
                    self.close()
                except BaseException:
                    pass
        return False

    def __del__(self) -> None:
        # One bounded attempt; a failure retains the native graph conservatively.
        try:
            if self.is_open:
                self._close_state = "uncertain"
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass


def _capture(data: object) -> bytes:
    """Immutable snapshot of a documented byte-oriented input."""
    kind = type(data)
    if kind is bytes:
        return data
    if kind is bytearray:
        return bytes(data)
    if kind is memoryview:
        try:
            if data.format != "B" or data.ndim != 1 or not data.c_contiguous:
                raise HostBufferError(ErrorKind.INVALID_ARGUMENT,
                                      "memoryview must be one-dimensional, C-contiguous and of format 'B'")
            return data.tobytes()
        except ValueError as error:
            raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "memoryview has been released") from error
    raise HostBufferError(ErrorKind.INVALID_ARGUMENT, "data must be bytes, bytearray or memoryview")
