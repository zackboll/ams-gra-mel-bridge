"""Private implementation of the safe IR Scheduling channel."""

from __future__ import annotations

import ctypes as _ctypes
from typing import Any

from . import _native
from ._common import ChannelView, _open_channel_view
from ._errors import ErrorKind, MelError, _call_with_diagnostic, _local_error
from ._ffi import _channel_capabilities
from ._requests import ReturnRequest
from ._scheduling_execute_task_ack import ExecuteTaskAckStream, _open_execute_task_ack
from ._scheduling_prioritized import SchedulingPrioritizedTrackListCommand, _marshal_prioritized
from ._scheduling_scan import SchedulingScanTask, _marshal_scan_task
from ._scheduling_scan_performance import ScanPerformanceStream, _open_scan_performance
from ._scheduling_schedule_created import ScheduleCreatedStream, _open_schedule_created
from ._scheduling_stare import SchedulingStareTask, _marshal_stare_task
from ._scheduling_task_events import TaskEventsStream, _open_task_events
from ._scheduling_task_executing import TaskExecutingRepStream, _open_task_executing
from ._scheduling_task_info import SchedulingTaskInfo, _marshal_task_info
from ._scheduling_track import SchedulingTrackTask, _marshal_track_task
from ._scheduling_update_track_list import UpdateTrackListStream, _open_update_track_list
from ._track_list_request import TrackListRequest, _submit_track_list
from ._types import ChannelCapability


class SchedulingChannel:
    """Unique Attached/Enabled owner, independent of the public Session.

    Common views are weak. Serialize operations and Close on the same owner;
    the GIL does not provide that guarantee.
    """

    def __init__(self) -> None:
        raise TypeError("use Session.open_scheduling_channel")

    @classmethod
    def _prepare_open(cls) -> SchedulingChannel:
        result = cls.__new__(cls)
        result._close_state = "opening"
        result._owner = _native.IrSchedulingHandle()
        result._owner_pointer = _ctypes.pointer(result._owner)
        result._close_function = _native.ams_mel_ir_scheduling_close
        return result

    def _publish_open(self) -> None:
        if not self._owner.value:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Scheduling Open succeeded without returning an owner")
        self._close_state = "live"

    def _abandon_open(self) -> None:
        # Native owns rollback. Try cleanup only for an unexpected publication,
        # once, without masking the original error or arming the finalizer.
        self._close_state = "uncertain"
        try:
            if self._owner.value:
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass

    def __reduce_ex__(self, protocol: int) -> Any:
        raise TypeError("SchedulingChannel has unique ownership and cannot be copied or pickled")

    @property
    def is_open(self) -> bool:
        """Whether locally owned and open, not whether Enabled or operational."""
        return self._close_state == "live" and bool(self._owner.value)

    def _require_open(self) -> None:
        if not self.is_open:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "SchedulingChannel is logically closed")

    def enable(self) -> None:
        """Explicitly Enable; already Enabled is a no-op, and failure is terminal."""
        self._require_open()
        _call_with_diagnostic(
            lambda diagnostic, required: _native.ams_mel_ir_scheduling_enable(
                self._owner, diagnostic, len(diagnostic), _ctypes.byref(required)))

    def capabilities(self) -> ChannelCapability:
        """Copy complete Python-owned capabilities while Attached or Enabled."""
        self._require_open()
        return _channel_capabilities(self._owner, _native.ams_mel_ir_scheduling_get_capabilities)

    def channel_view(self) -> ChannelView:
        """Return a weak common view that retains neither this owner nor Session."""
        self._require_open()
        return _open_channel_view(_native.ams_mel_ir_channel_from_scheduling, self._owner)

    def exec_abort(self, info: SchedulingTaskInfo) -> ReturnRequest:
        """Submit the AbortTask overload once; native admission requires Enabled.

        The supplied action is not rewritten. Submission and completion are
        separate; submission failure does not prove the provider did no work.
        Waiting or closing the request does not cancel admitted work. No
        metadata is registered or consumed. Serialize with other operations
        on this channel, including close.
        """
        self._require_open()
        return self._submit_return(_marshal_task_info(info), "ams_mel_ir_scheduling_exec_abort", "AbortTask")

    def exec_stare(self, task: SchedulingStareTask) -> ReturnRequest:
        """Submit the StareTask overload once; native admission requires Enabled.

        The task is validated and copied for submission, not physical execution.
        Observe completion separately with the returned request. Timeout and
        observer closure do not cancel admitted work. No metadata is registered
        or consumed. Serialize with other operations on this owner and close.
        """
        self._require_open()
        return self._submit_return(_marshal_stare_task(task), "ams_mel_ir_scheduling_exec_stare", "StareTask")

    def exec_scan(self, task: SchedulingScanTask) -> ReturnRequest:
        """Submit the ScanTask overload once; native admission requires Enabled.

        The complete task is validated and copied for submission. Observe
        completion separately; timeout and observer closure do not cancel
        admitted work. No metadata is registered or consumed. Serialize with
        other operations on this owner, including close.
        """
        self._require_open()
        return self._submit_return(_marshal_scan_task(task), "ams_mel_ir_scheduling_exec_scan", "ScanTask")

    def exec_track(self, task: SchedulingTrackTask) -> ReturnRequest:
        """Submit the TrackTask overload once; native admission requires Enabled.

        Validates and copies all stored entries, not just the active ones.
        Observe completion separately; timeout and observer closure do not
        cancel admitted work. No metadata is registered or consumed. Serialize
        with other operations on this owner, including close.
        """
        self._require_open()
        return self._submit_return(_marshal_track_task(task), "ams_mel_ir_scheduling_exec_track", "TrackTask")

    def send_prioritized_tracks(self, command: SchedulingPrioritizedTrackListCommand) -> TrackListRequest:
        """Submit one owned PrioritizedTrackList command; native admission requires Enabled.

        Copies all ordered entries and the independently supplied count. The
        returned observer yields a typed receipt or a binary MEL rejection;
        it neither registers nor consumes UpdateTrackListResponse metadata.
        Timeout and observer closure do not cancel admitted work. Serialize
        with other operations on this owner, including close.
        """
        self._require_open()
        raw, storage = _marshal_prioritized(command)

        def submit(out, diagnostic, required):
            dispatch = _native.ams_mel_ir_scheduling_send_prioritized_tracks
            args = (_ctypes.byref(raw), out, diagnostic, len(diagnostic), _ctypes.byref(required))
            self._require_open()
            return dispatch(self._owner, *args)

        # Keep the ctypes array (if any) alive through the synchronous call.
        return _submit_track_list(submit)

    def _submit_return(self, raw: _native.IrTaskInfoV1 | _native.IrStareTaskV1 | _native.IrScanTaskV1
                       | _native.IrTrackTaskV1,
                       symbol: str, operation: str) -> ReturnRequest:
        request = ReturnRequest._from_owner(_native.IrReturnRequestHandle())

        def submit(diagnostic, required):
            dispatch = getattr(_native, symbol)
            args = (_ctypes.byref(raw), request._owner_pointer, diagnostic,
                    len(diagnostic), _ctypes.byref(required))
            self._require_open()
            return dispatch(self._owner, *args)

        try:
            _call_with_diagnostic(submit)
            if not request.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   f"{operation} submission succeeded without returning a request owner")
        except BaseException:
            # One best-effort attempt for an unexpected publication. Do not
            # let finalization retry if native close leaves ownership uncertain.
            request.__del__()
            request._owner.value = None
            raise
        return request

    def open_execute_task_ack(self, queue_capacity: int = 16) -> ExecuteTaskAckStream:
        """Explicitly register one-shot ExecuteTaskAck metadata reception.

        Permitted while Attached or Enabled; it never enables. Local validation
        and preparation failures leave the attempt available. Once native
        registration is invoked, refusal, exception or an unknown result
        consumes it. Failures raise :class:`ExecuteTaskAckOpenError`.
        Serialize registration against other operations on this owner.
        """
        return _open_execute_task_ack(self, queue_capacity)

    def open_task_executing(self, queue_capacity: int = 16) -> TaskExecutingRepStream:
        """Explicitly register one-shot TaskExecutingRep metadata reception.

        Permitted while Attached or Enabled; it never enables. The attempt is
        independent of ExecuteTaskAck; either may be opened first. Local
        validation and preparation failures leave the attempt available. Once
        native registration is invoked, refusal, exception or an unknown
        result consumes it. Failures raise :class:`TaskExecutingRepOpenError`.
        Serialize registration against other operations on this owner.
        """
        return _open_task_executing(self, queue_capacity)

    def open_schedule_created(self, queue_capacity: int = 16) -> ScheduleCreatedStream:
        """Explicitly register one-shot SchedCreatedRep metadata reception.

        Permitted while Attached or Enabled; it never enables. Capacity limits
        the number of queued reports, not their total activity-vector bytes.
        This registration is independent of all other families. Local validation
        and preparation failures leave the attempt available; native invocation
        consumes it. MEL failures raise :class:`ScheduleCreatedOpenError`.
        Serialize registration against other operations on this owner.
        """
        return _open_schedule_created(self, queue_capacity)

    def open_update_track_list(self, queue_capacity: int = 16) -> UpdateTrackListStream:
        """Explicitly register one-shot UpdateTrackListResponse metadata reception.

        Available while Attached or Enabled, without enabling or submitting a
        command. The positive capacity bounds the number of queued reports.
        Local validation and preparation failures leave this independent attempt
        available; native invocation consumes it. MEL failures raise
        :class:`UpdateTrackListOpenError`. Serialize registration against other
        operations on this owner.
        """
        return _open_update_track_list(self, queue_capacity)

    def open_task_events(self, queue_capacity: int = 16) -> TaskEventsStream:
        """Explicitly register one-shot, optional TaskEvents metadata reception.

        Available while Attached or Enabled, without enabling or submitting a
        command. The positive capacity bounds the number of queued reports.
        Local validation and preparation failures leave this independent attempt
        available; native invocation consumes it. MEL failures, including an
        optional-family refusal, raise :class:`TaskEventsOpenError`. Serialize
        registration against other operations on this owner.
        """
        return _open_task_events(self, queue_capacity)

    def open_scan_performance(self, queue_capacity: int = 16) -> ScanPerformanceStream:
        """Explicitly register one-shot, optional ScanPerformanceReport reception.

        Available while Attached or Enabled, without enabling or submitting a
        command. The positive capacity bounds the number of queued reports.
        Local validation and preparation failures leave this independent attempt
        available; native invocation consumes it. MEL failures raise
        :class:`ScanPerformanceOpenError`. Serialize registration against other
        operations on this owner.
        """
        return _open_scan_performance(self, queue_capacity)

    def close(self) -> None:
        """Close, or explicitly retry only a proven retained detach failure.

        Outstanding Buffer obligations refuse Close without closing the owner.
        A consumed owner stays closed even when Disable failed. Uncertain
        consumption bars retry. Preparation failures leave ownership unchanged.
        """
        if self._close_state == "uncertain":
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Scheduling ownership unresolved after Close")
        if self._close_state == "consumed":
            return
        was_live = self._close_state == "live"
        original = self._owner.value
        status = None

        def close_owner(diagnostic, required):
            nonlocal status
            pointer = self._owner_pointer
            close_function = self._close_function
            capacity = len(diagnostic)
            required_pointer = _ctypes.byref(required)
            self._close_state = "uncertain"
            status = close_function(pointer, diagnostic, capacity, required_pointer)
            return status

        try:
            _call_with_diagnostic(close_owner)
        except MelError as error:
            if (self._close_state == "uncertain"
                    and type(status) is int and status == _native.AMS_MEL_PROVIDER_FAILED
                    and error.native_status == status and error.kind is ErrorKind.PROVIDER_FAILED):
                if not self._owner.value and error.diagnostic == "Scheduling disable failed":
                    self._close_state = "consumed"
                elif (original and self._owner.value == original
                      and error.diagnostic == "Scheduling detach failed; provider state retained"):
                    self._close_state = "retry"
                elif (was_live and original and self._owner.value == original
                      and error.diagnostic == "Scheduling Close requires explicit Buffer unregister and reconciliation"):
                    self._close_state = "live"
            raise
        if self._owner.value:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               "Scheduling Close succeeded without consuming the owner")
        self._close_state = "consumed"

    def __enter__(self) -> SchedulingChannel:
        """Return the open owner without enabling it."""
        self._require_open()
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Close on exit without retrying retained cleanup or masking a body exception."""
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
        try:
            if self.is_open:
                self._close_state = "uncertain"
                self._close_function(self._owner_pointer, None, 0, None)
        except BaseException:
            pass
