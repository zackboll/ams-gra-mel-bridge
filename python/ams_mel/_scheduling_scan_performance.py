"""Opt-in Scheduling ScanPerformanceReport reception over the native FIFO."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

from . import _native
from ._common import _NativeOwner
from ._errors import ErrorKind, MelError, _call_with_diagnostic, _local_error
from ._ffi import _checked_span_address
from ._scheduling_execute_task_ack import _exact_int, _exact_timeout
from ._types import CommandReturn, CoordinateFrameReference, DegradationMethod, ScanParameters, ScanType
from ._validation import _validate_size_t


@dataclass(frozen=True, slots=True)
class ScanPerformanceReport:
    """Owned, independent commanded and achieved scans, including inactive fields.

    No performance calculation, normalization or request correlation is inferred.
    """

    commanded: ScanParameters
    achieved: ScanParameters


@dataclass(frozen=True)
class ScanPerformanceCounters:
    """Snapshot of all three saturating uint64 callback counters."""

    events_received: int
    events_dropped_queue_full: int
    malformed_or_unsupported: int

    def __post_init__(self) -> None:
        for name in ("events_received", "events_dropped_queue_full", "malformed_or_unsupported"):
            value = getattr(self, name)
            _exact_int(value, name)
            if not 0 <= value <= (1 << 64) - 1:
                raise _local_error(ErrorKind.INVALID_ARGUMENT, f"{name} must be representable in uint64_t")


class ScanPerformanceOpenError(MelError):
    """Registration failure with the exact published provider Return, or None."""

    def __init__(self, kind: ErrorKind, diagnostic: str | None,
                 diagnostic_required: int | None = None, native_status: int | None = None,
                 registration: CommandReturn | None = None) -> None:
        super().__init__(kind, diagnostic, diagnostic_required, native_status)
        self.registration = registration

    def __reduce__(self):
        return (type(self), (self.kind, self.diagnostic, self.diagnostic_required,
                             self.native_status, self.registration))


def _scan_from_raw(raw: _native.IrScanParamV1) -> ScanParameters:
    elevation = raw.elevation_defined_with_range_and_altitude
    if elevation not in (0, 1):
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           f"ScanPerformanceReport view has invalid elevation-definition Boolean {elevation}")
    try:
        # The canonical enums are defined using the native ABI constants.
        frame_el = CoordinateFrameReference(raw.center_frame_ref_el)
        frame_az = CoordinateFrameReference(raw.center_frame_ref_az)
        degradation = DegradationMethod(raw.degradation_method)
    except ValueError as error:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           "ScanPerformanceReport view has an unknown frame or degradation method") from error

    # Scalar ctypes access on the qualified CPython target preserves all
    # binary64 bits. Do not perform arithmetic or canonicalize inactive fields.
    scan_type = raw.scan_type
    return ScanParameters(
        elevation_defined_with_range_and_altitude=elevation == 1,
        center_az_rad=raw.center_az_rad,
        center_el_rad=raw.center_el_rad,
        center_frame_ref_el=frame_el,
        center_frame_ref_az=frame_az,
        scan_width_rad=raw.scan_width_rad,
        scan_height_rad=raw.scan_height_rad,
        scan_type=ScanType(scan_type.continuous_scan, scan_type.returning, scan_type.agile_scan),
        scan_id=raw.scan_id,
        scan_rate_rad_per_second=raw.scan_rate_rad_per_second,
        preferred_revisit_interval_seconds=raw.preferred_revisit_interval_seconds,
        required_revisit_interval_seconds=raw.required_revisit_interval_seconds,
        max_range_of_interest_m=raw.max_range_of_interest_m,
        min_range_of_interest_m=raw.min_range_of_interest_m,
        elevation_scan_center_altitude_m=raw.elevation_scan_center_altitude_m,
        elevation_scan_center_range_m=raw.elevation_scan_center_range_m,
        degradation_method=degradation,
    )


def _report_from_raw(raw: _native.IrScanPerformanceReportV1) -> ScanPerformanceReport:
    return ScanPerformanceReport(commanded=_scan_from_raw(raw.commanded), achieved=_scan_from_raw(raw.achieved))


def _open_scan_performance(parent, queue_capacity: int) -> ScanPerformanceStream:
    registration = ctypes.c_uint32(0xFFFFFFFF)  # Not a published MEL Return.
    stream = None
    try:
        parent._require_open()
        _exact_int(queue_capacity, "queue_capacity")
        _validate_size_t(queue_capacity, "queue_capacity")
        if queue_capacity == 0:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must be positive")
        if getattr(parent, "_scan_performance_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ScanPerformanceReport registration is one-shot")
        # Own the output slot before registration can synchronously deliver.
        stream = ScanPerformanceStream._from_owner(_native.IrSchedulingScanPerformanceMetadataHandle())
        owner, output = parent._owner, stream._owner_pointer
        registration_pointer = ctypes.byref(registration)
        open_native = _native.ams_mel_ir_scheduling_scan_performance_open

        def register(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            # Argument preparation may reenter Python. Claim only at dispatch.
            parent._require_open()
            if getattr(parent, "_scan_performance_attempted", False):
                raise _local_error(ErrorKind.INVALID_ARGUMENT, "ScanPerformanceReport registration is one-shot")
            parent._scan_performance_attempted = True
            return open_native(owner, queue_capacity, output, registration_pointer,
                               diagnostic, capacity, required_pointer)

        _call_with_diagnostic(register)
        if not stream.is_open or registration.value != int(CommandReturn.SUCCESS):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "ScanPerformanceReport open needs an owner and SUCCESS registration")
    except BaseException as error:
        if stream is not None:
            stream.__del__()  # One attempt even for unexpected failed-call output.
        if isinstance(error, MelError):
            try:
                result = CommandReturn(registration.value)
            except ValueError:
                result = None
            raise ScanPerformanceOpenError(error.kind, error.diagnostic, error.diagnostic_required,
                                           error.native_status, result) from error
        raise
    return stream


class ScanPerformanceStream(_NativeOwner):
    """Unique consumer of the bounded native ScanPerformanceReport FIFO.

    The queue drops incoming reports when full. Closing this stream discards
    unread reports but neither unregisters the callback nor affects other
    families or requests. The stream retains neither Scheduling nor Session.
    Scheduling Close stops admission, wakes receivers and leaves queued
    reports drainable. ``is_open`` indicates local ownership, not usability.

    Externally serialize receive, counters and close on this stream, and
    registration versus operations on the parent Scheduling owner. The GIL is
    not a serialization guarantee.
    """

    _close_function = staticmethod(_native.ams_mel_ir_scheduling_scan_performance_close)

    def __init__(self) -> None:
        raise TypeError("use SchedulingChannel.open_scan_performance")

    def __copy__(self):
        raise TypeError("ScanPerformanceStream is a unique native owner")

    def __deepcopy__(self, memo):
        raise TypeError("ScanPerformanceStream is a unique native owner")

    def __reduce_ex__(self, protocol):
        raise TypeError("ScanPerformanceStream has unique ownership and cannot be pickled")

    def _require_open(self) -> None:
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        super()._require_open()
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ScanPerformanceReport owner has uncertain closure")

    def receive(self, timeout_ms: int = 0) -> ScanPerformanceReport:
        """Copy both scans from the oldest report and release its event before returning.

        Zero polls; positive timeouts are uint32 milliseconds and never cancel
        provider work. After Scheduling Close, queued reports drain before
        STREAM_STOPPED or PROVIDER_FAILED. Malformed views fail atomically.
        """
        self._require_open()
        _exact_timeout(timeout_ms)
        event = _native.IrSchedulingScanPerformanceEventHandle()
        output = ctypes.byref(event)
        close_native = _native.ams_mel_ir_scheduling_scan_performance_event_close
        close_attempted = False

        def close_event(diagnostic, required):
            nonlocal close_attempted
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_scan_performance_receive(
                    self._owner, timeout_ms, output, diagnostic, len(diagnostic), ctypes.byref(required)))
            if not event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "ScanPerformanceReport receive succeeded without an event")
            view = ctypes.POINTER(_native.IrScanPerformanceReportV1)()
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_scheduling_scan_performance_event_view(
                    event, ctypes.byref(view), diagnostic, len(diagnostic), ctypes.byref(required)))
            # The ABI, not this structural check, guarantees live backing storage.
            _checked_span_address(view, 1, _native.IrScanPerformanceReportV1, "ScanPerformanceReport event view")
            try:
                result = _report_from_raw(view.contents)
            except MemoryError:
                raise _local_error(ErrorKind.INTERNAL_ERROR,
                                   "unable to allocate owned storage for ScanPerformanceReport") from None
            _call_with_diagnostic(close_event)
            if event.value:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "ScanPerformanceReport event close did not consume its owner")
        except BaseException:
            # Preserve the primary exception; an invoked release is never retried.
            if event.value and not close_attempted:
                try:
                    close_native(output, None, 0, None)
                except BaseException:
                    pass
            raise
        return result

    def counters(self) -> ScanPerformanceCounters:
        """Snapshot all three native callback counters without resetting them."""
        self._require_open()
        raw = _native.IrC2MetadataCountersV1()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_scheduling_scan_performance_get_counters(
                self._owner, ctypes.byref(raw), diagnostic, len(diagnostic), ctypes.byref(required)))
        return ScanPerformanceCounters(raw.events_received, raw.events_dropped_queue_full,
                                       raw.malformed_or_unsupported)

    def close(self) -> None:
        """Close only this consumer; idempotent after release, never retried when uncertain."""
        error = getattr(self, "_close_error", None)
        if error is not None:
            raise error
        if not self.is_open:
            return
        if getattr(self, "_close_attempted", False):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "ScanPerformanceReport owner has uncertain closure")
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   "ScanPerformanceReport close did not consume its owner")
        except BaseException as error:
            if getattr(self, "_close_attempted", False):
                self._close_error = error
            raise

    def __del__(self) -> None:
        try:
            if getattr(self, "_close_attempted", False):
                return
            self._close_attempted = True
            super().__del__()
        except BaseException:
            pass
