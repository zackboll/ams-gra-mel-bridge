"""Private opaque control-only Image checkout; import public names from ams_mel.

Queueing, admission, lifetime pins and release reconciliation belong entirely to
the native bridge. This module validates each native output before adopting it
and reconciles handle ownership after each Close before interpreting anything
else. It adds no Python queue, callback, worker or lock.
"""

from __future__ import annotations

import ctypes as _ctypes
from dataclasses import dataclass, fields
from typing import Any

from . import _native
from ._errors import (
    ErrorKind,
    MelError,
    _DIAGNOSTIC_CAPACITY,
    _decode_complete_buffer,
    _kind_from_status,
    _local_error,
)


_NO_PROVIDER_RETURN = 0xFFFFFFFF
_UINT32_MAX = (1 << 32) - 1
_UINT64_MAX = (1 << 64) - 1
_SIZE_T_MAX = (1 << (_ctypes.sizeof(_ctypes.c_size_t) * 8)) - 1
# The native bridge reserves max_checkouts + 2 release slots.
_MAX_CHECKOUTS = _SIZE_T_MAX - 2


def _check_int(value: object, name: str, low: int, high: int) -> None:
    # Exact int only: bool and int subclasses could pass a hooked comparison
    # that ctypes would not honour (it converts modulo the C width).
    if type(value) is not int:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be an exact int")
    if not low <= value <= high:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} is outside its supported range")


@dataclass(frozen=True)
class ImageCheckoutCounters:
    """One cumulative, saturating snapshot of the six native checkout counters.

    Every field is the exact native ``uint64_t``; nothing is reset, inferred or
    consumed by reading. ``queue_overflow`` counts rejections at FIFO or
    outstanding-checkout capacity. ``callbacks_rejected`` counts every callback
    not accepted as a checkout, including overflow and null deliveries.
    ``releases_succeeded`` and ``releases_uncertain`` include releases of
    independently held leases and of queued checkouts drained by Close.
    """

    callbacks_received: int
    checkouts_accepted: int
    queue_overflow: int
    callbacks_rejected: int
    releases_succeeded: int
    releases_uncertain: int

    def __post_init__(self) -> None:
        for field in fields(self):
            _check_int(getattr(self, field.name), field.name, 0, _UINT64_MAX)


class CheckoutReleaseError(MelError):
    """Failure to release an opaque checkout, with independent evidence.

    ``kind``, ``diagnostic`` and ``diagnostic_required`` describe the failure,
    including binding protocol failures such as a malformed diagnostic; an
    oversized diagnostic is never replayed (text ``None``, size preserved).
    ``native_status`` is the exact bridge status of the release call, or
    ``None`` for a local preparation failure. ``provider_return`` is the exact
    numeric ``Buffer::release`` Return (known or unknown), or ``None`` when the
    ABI sentinel ``UINT32_MAX`` reports that none was obtained, including on a
    provider exception. Ownership is reported separately: check
    :attr:`ImageCheckoutLease.is_open` after the failure.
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


def _prepare_diagnostic(operation: str) -> tuple[Any, Any, Any]:
    try:
        diagnostic = _ctypes.create_string_buffer(_DIAGNOSTIC_CAPACITY)
        _ctypes.memset(diagnostic, 0xFF, _DIAGNOSTIC_CAPACITY)
        required = _ctypes.c_size_t()
        return diagnostic, required, _ctypes.byref(required)
    except MemoryError as error:
        raise _local_error(ErrorKind.RESOURCE_EXHAUSTED,
                           f"unable to prepare checkout {operation} storage") from error


def _diagnostic(status: int, diagnostic: Any, required: Any) -> MelError | None:
    """Validate one diagnostic record; returns the failure instead of raising it."""
    size = int(required.value)
    if size == 0:
        return MelError(ErrorKind.PROTOCOL_INCONSISTENCY, "native diagnostic requires invalid capacity 0",
                        size, status)
    message = None
    if size <= len(diagnostic):
        try:
            message = _decode_complete_buffer(diagnostic.raw[:size], "diagnostic")
        except MelError as error:
            return MelError(error.kind, error.diagnostic, size, status)
    if status == _native.AMS_MEL_OK:
        if size != 1:
            return MelError(ErrorKind.PROTOCOL_INCONSISTENCY,
                            message or "successful native call returned a diagnostic", size, status)
        return None
    # An oversized failure diagnostic is never replayed: no text, exact size.
    return MelError(_kind_from_status(status), message or None, size, status)


def _publish(owner: Any, status: int, diagnostic: Any, required: Any) -> None:
    """Arm a fully prepared owner only after its native output is validated.

    The owner was allocated completely before the native call, so no Python
    construction can fail after a transfer. Contradictory, malformed or
    unvalidated results (including an interrupted validation) are disowned
    and never closed or retried, which conservatively retains their native
    graph rather than issuing an ownership call on an untrusted handle.
    """
    handle = owner._owner.value
    armed = False
    try:
        error = _diagnostic(status, diagnostic, required)
        if status != _native.AMS_MEL_OK and handle:
            error = MelError(ErrorKind.PROTOCOL_INCONSISTENCY, "failed checkout operation wrote a non-null handle",
                             int(required.value), status)
        elif error is None and not handle:
            error = MelError(ErrorKind.PROTOCOL_INCONSISTENCY, "successful checkout operation returned no handle",
                             int(required.value), status)
        if error is None:
            owner._state = "live"
            armed = True
    finally:
        if not armed:
            owner._owner.value = None
    if error is not None:
        raise error


def _reconcile(owner: Any, original: int, status: int, no_provider_return: bool,
               diagnostic: Any, required: Any) -> MelError | None:
    """Settle handle ownership first, then report status and diagnostic."""
    current = owner._owner.value
    if not current:
        # Native consumed the handle, irrespective of status or diagnostic.
        return _diagnostic(status, diagnostic, required)
    if current == original and status == _native.AMS_MEL_INVALID_ARGUMENT and no_provider_return:
        # In this ABI InvalidArgument can only refuse before the ownership
        # exchange; a malformed diagnostic does not change that outcome.
        owner._state = "live"
        return _diagnostic(status, diagnostic, required)
    # Replacement, success without consumption or any other contradiction
    # leaves no safe handle to call again, including from finalization.
    owner._owner.value = None
    return MelError(ErrorKind.PROTOCOL_INCONSISTENCY, "checkout Close returned an inconsistent handle",
                    int(required.value), status)


def _open_checkout_receiver(image: Any, queue_capacity: int, max_checkouts: int) -> ImageCheckoutReceiver:
    image._require_open()
    _check_int(queue_capacity, "queue_capacity", 1, _SIZE_T_MAX)
    _check_int(max_checkouts, "max_checkouts", 1, _MAX_CHECKOUTS)
    if queue_capacity > max_checkouts:
        raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must not exceed max_checkouts")
    receiver = ImageCheckoutReceiver._prepare()
    diagnostic, required, required_pointer = _prepare_diagnostic("open")
    open_native = _native.ams_mel_ir_image_checkout_open
    # Preparation can run Python code; check the live Image at dispatch.
    image._require_open()
    status = int(open_native(image._owner, queue_capacity, max_checkouts, receiver._owner_pointer,
                             diagnostic, len(diagnostic), required_pointer))
    _publish(receiver, status, diagnostic, required)
    return receiver


class ImageCheckoutReceiver:
    """Unique owner of one native, bounded, one-shot FIFO of opaque Image callbacks.

    Created by :meth:`ImageStream.open_checkout_receiver`. The native receiver
    retains the Image and Session graph it needs; this object references no
    Python ImageStream, Session or ChannelView. A successful
    :meth:`ImageStream.close` does not close the receiver, but ends reception
    after the FIFO drains, as does Image Stop. With a registered application
    Buffer, Image Close is refused and the Image stays open; an outstanding
    checkout can prevent unregistering that Buffer. There is no Python queue,
    callback, worker or lock.

    Serialize :meth:`receive`, :meth:`counters` and :meth:`close` on this
    owner, with at most one Receive at a time; the GIL is not a lifetime or
    thread-safety guarantee. Copying and pickling are rejected.
    """

    def __init__(self) -> None:
        raise TypeError("use ImageStream.open_checkout_receiver")

    @classmethod
    def _prepare(cls) -> ImageCheckoutReceiver:
        """Allocate the complete, unarmed owner before any native transfer."""
        try:
            receiver = cls.__new__(cls)
            receiver._state = "pending"
            receiver._owner = _native.IrImageCheckoutHandle()
            receiver._owner_pointer = _ctypes.pointer(receiver._owner)
            receiver._close_function = _native.ams_mel_ir_image_checkout_close
        except MemoryError as error:
            raise _local_error(ErrorKind.RESOURCE_EXHAUSTED,
                               "unable to prepare checkout receiver storage") from error
        return receiver

    def __copy__(self) -> ImageCheckoutReceiver:
        raise TypeError("ImageCheckoutReceiver is a unique native owner")

    def __deepcopy__(self, memo: object) -> ImageCheckoutReceiver:
        raise TypeError("ImageCheckoutReceiver is a unique native owner")

    def __reduce_ex__(self, protocol: int) -> Any:
        raise TypeError("ImageCheckoutReceiver has unique ownership and cannot be pickled")

    @property
    def is_open(self) -> bool:
        """Whether this object still owns a usable receiver, not whether Image is running."""
        return getattr(self, "_state", None) == "live" and bool(self._owner.value)

    def _live(self) -> Any:
        if not self.is_open:
            raise _local_error(ErrorKind.STREAM_STOPPED, "checkout receiver is closed")
        return self._owner

    def receive(self, timeout_ms: int = 0) -> ImageCheckoutLease:
        """Receive the oldest accepted checkout as a new, independent :class:`ImageCheckoutLease`.

        Zero polls without blocking; ``timeout_ms`` is an exact int in the full
        ``uint32_t`` range. Raises :class:`MelError` with the exact native
        status: ``TIMEOUT`` when nothing arrives (no checkout is consumed and
        registration and Image are unchanged), ``STREAM_STOPPED`` once Image is
        stopped and the FIFO is drained or after this receiver is closed, and
        ``PROVIDER_FAILED`` after a failed lifecycle. Receive has no provider
        Return.
        """
        self._live()
        _check_int(timeout_ms, "timeout_ms", 0, _UINT32_MAX)
        lease = ImageCheckoutLease._prepare()
        diagnostic, required, required_pointer = _prepare_diagnostic("receive")
        receive_native = _native.ams_mel_ir_image_checkout_receive
        # Preparation can run Python code; check this owner at dispatch.
        receiver = self._live()
        status = int(receive_native(receiver, timeout_ms, lease._owner_pointer,
                                    diagnostic, len(diagnostic), required_pointer))
        _publish(lease, status, diagnostic, required)
        return lease

    def counters(self) -> ImageCheckoutCounters:
        """Copy one native :class:`ImageCheckoutCounters` snapshot.

        Includes work for independently held leases. Reading neither resets a
        counter nor consumes a checkout. Take the snapshot before closing this
        receiver; a closed receiver raises ``STREAM_STOPPED``.
        """
        self._live()
        try:
            raw = _native.IrImageCheckoutCountersV1()
            raw_pointer = _ctypes.byref(raw)
        except MemoryError as error:
            raise _local_error(ErrorKind.RESOURCE_EXHAUSTED,
                               "unable to prepare checkout counters storage") from error
        diagnostic, required, required_pointer = _prepare_diagnostic("counters")
        counters_native = _native.ams_mel_ir_image_checkout_get_counters
        receiver = self._live()
        status = int(counters_native(receiver, raw_pointer, diagnostic, len(diagnostic), required_pointer))
        error = _diagnostic(status, diagnostic, required)
        if error is not None:
            raise error
        return ImageCheckoutCounters(
            int(raw.callbacks_received),
            int(raw.checkouts_accepted),
            int(raw.queue_overflow),
            int(raw.callbacks_rejected),
            int(raw.releases_succeeded),
            int(raw.releases_uncertain),
        )

    def close(self) -> None:
        """Stop admission and release queued checkouts through the native engine.

        Acquired leases survive. This does not disable, unregister or detach,
        and never permits another installation. A closed receiver returns
        without a native call. A drain failure raises :class:`MelError` after
        the receiver was consumed; check :attr:`is_open` to distinguish it from
        a pre-admission refusal, which keeps the exact handle for a later Close.
        """
        if not self.is_open:
            return
        diagnostic, required, required_pointer = _prepare_diagnostic("close")
        # Preparation can reenter Close and consume or disarm this owner.
        if not self.is_open:
            return
        original = self._owner.value
        # Disarm before entry: only a proven refusal restores the owner.
        self._state = "consumed"
        status = int(self._close_function(self._owner_pointer, diagnostic, len(diagnostic), required_pointer))
        error = _reconcile(self, original, status, True, diagnostic, required)
        if error is not None:
            raise error

    def __enter__(self) -> ImageCheckoutReceiver:
        """Return this open receiver."""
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
        # One bounded attempt without diagnostics; never revisits the handle.
        try:
            if self.is_open:
                self._state = "consumed"
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass


class ImageCheckoutLease:
    """Unique release obligation for the exact Buffer delivered by one Image callback.

    Returned by :meth:`ImageCheckoutReceiver.receive`. This is not the
    application's registered :class:`HostBuffer` and never registers,
    unregisters or closes it. It exposes no address, bytes, view, dimensions,
    header or layout: the opaque checkout contract establishes none of them.

    The lease has no Python parent references. Its native retention lets it
    survive receiver or Session Close. This does not bypass Image Close
    admission: an outstanding checkout can prevent unregistering its
    application Buffer. While that Buffer is registered,
    :meth:`ImageStream.close` is refused and the Image stays open. Release
    the lease and resolve the registration before closing the Image.
    Serialize :meth:`close` on this owner. Copying and pickling are rejected.

    Prefer an explicit :meth:`close` to observe the release result.
    Finalization is only one best-effort release attempt that cannot report a
    failure; an uncertain release permanently retains the native graph.
    """

    def __init__(self) -> None:
        raise TypeError("use ImageCheckoutReceiver.receive")

    @classmethod
    def _prepare(cls) -> ImageCheckoutLease:
        """Allocate the complete, unarmed owner, including its Return slot."""
        try:
            lease = cls.__new__(cls)
            lease._state = "pending"
            lease._owner = _native.IrImageCheckoutLeaseHandle()
            lease._owner_pointer = _ctypes.pointer(lease._owner)
            lease._result = _ctypes.c_uint32(_NO_PROVIDER_RETURN)
            lease._result_pointer = _ctypes.pointer(lease._result)
            lease._close_function = _native.ams_mel_ir_image_checkout_lease_close
        except MemoryError as error:
            raise _local_error(ErrorKind.RESOURCE_EXHAUSTED,
                               "unable to prepare checkout lease storage") from error
        return lease

    def __copy__(self) -> ImageCheckoutLease:
        raise TypeError("ImageCheckoutLease is a unique release obligation")

    def __deepcopy__(self, memo: object) -> ImageCheckoutLease:
        raise TypeError("ImageCheckoutLease is a unique release obligation")

    def __reduce_ex__(self, protocol: int) -> Any:
        raise TypeError("ImageCheckoutLease has unique ownership and cannot be pickled")

    @property
    def is_open(self) -> bool:
        """Whether this object still holds a usable lease; not provider health."""
        return getattr(self, "_state", None) == "live" and bool(self._owner.value)

    def close(self) -> None:
        """Release the exact callback Buffer at most once.

        A closed lease returns without a native call. Success requires native
        success and an explicit provider ``Success`` Return; otherwise raises
        :class:`CheckoutReleaseError`. A provider refusal, provider exception
        or contradictory result consumes this lease: the uncertain native
        ownership is retained and never retried. Only a native pre-admission
        refusal that returns the exact original handle without a Return keeps
        the lease open.
        """
        if not self.is_open:
            return
        try:
            diagnostic, required, required_pointer = _prepare_diagnostic("release")
        except MelError as error:
            raise CheckoutReleaseError(error.kind, error.diagnostic) from error
        # Preparation can reenter Close and consume or disarm this owner.
        if not self.is_open:
            return
        original = self._owner.value
        self._result.value = _NO_PROVIDER_RETURN
        # Disarm before entry: only a proven refusal restores the owner.
        self._state = "consumed"
        status = int(self._close_function(self._owner_pointer, self._result_pointer,
                                          diagnostic, len(diagnostic), required_pointer))
        raw_return = int(self._result.value)
        provider_return = None if raw_return == _NO_PROVIDER_RETURN else raw_return
        error = _reconcile(self, original, status, provider_return is None, diagnostic, required)
        if error is None and raw_return != _native.AMS_MEL_IR_RETURN_SUCCESS:
            error = MelError(ErrorKind.PROTOCOL_INCONSISTENCY,
                             "successful checkout release did not report provider Success",
                             int(required.value), status)
        if error is not None:
            raise CheckoutReleaseError(error.kind, error.diagnostic, error.diagnostic_required,
                                       status, provider_return)

    def __enter__(self) -> ImageCheckoutLease:
        """Return this open lease."""
        if not self.is_open:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ImageCheckoutLease is closed")
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Release on exit without masking an exception raised by the with body."""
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
        # One bounded attempt with the preallocated Return slot (native refuses
        # a null slot) and no diagnostics; never a second release.
        try:
            if self.is_open:
                self._state = "consumed"
                self._result.value = _NO_PROVIDER_RETURN
                self._close_function(self._owner_pointer, self._result_pointer, None, 0, None)
        except BaseException:
            pass
