"""Private observer mechanics for the two CommandStatus-returning Track sends."""

from __future__ import annotations

import ctypes
import sys

from . import _native
from ._common import _NativeOwner
from ._errors import (
    ErrorKind, _call_with_diagnostic, _decode_complete_buffer, _error_from_status, _local_error,
)
from ._types import MelErrorCode


class _TrackCommandRequest(_NativeOwner):
    @classmethod
    def _prepare_owner(cls, owner, close_native, label):
        request = super()._from_owner(owner)
        request._close_function = close_native
        request._label = label
        request._close_attempted = False
        request._close_error = None
        return request

    def __reduce_ex__(self, protocol):
        raise TypeError(f"{type(self).__name__} has unique ownership and cannot be copied or pickled")

    def _require_open(self) -> None:
        if self._close_error is not None:
            raise self._close_error
        super()._require_open()

    def close(self) -> None:
        """Release only the observer, not pending provider work.

        A failure before invocation leaves Close retryable. A failure after
        invocation disarms the owner; subsequent Close cannot release it again.
        """
        if self._close_error is not None:
            raise self._close_error
        if not self.is_open:
            return
        close_native, output = self._close_function, self._owner_pointer

        def close_owner(diagnostic, required):
            capacity, required_pointer = len(diagnostic), ctypes.byref(required)
            self._close_attempted = True
            return close_native(output, diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(close_owner)
            if self.is_open:
                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                                   f"{self._label} Close did not consume its owner")
        except BaseException as error:
            if self._close_attempted:
                self._close_error = error
            raise
        finally:
            if self._close_attempted:
                self._owner.value = None

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Close without masking an exception from the context body."""
        if exception_type is None:
            self.close()
        else:
            try:
                self.close()
            except BaseException:
                pass
        return False

    def _abandon(self) -> None:
        """At most one best-effort release, even on an interrupted submission."""
        try:
            if not self._close_attempted and self.is_open:
                self._close_attempted = True
                try:
                    self._close_function(self._owner_pointer, None, 0, None)
                finally:
                    self._owner.value = None
        except BaseException:
            pass

    def __del__(self) -> None:
        self._abandon()


_WAIT_DIAGNOSTIC_CAPACITY = 512
_CACHED_ERROR_STATUSES = (
    _native.AMS_MEL_COMMAND_REJECTED, _native.AMS_MEL_PROVIDER_FAILED,
    _native.AMS_MEL_PROVIDER_EXCEPTION, _native.AMS_MEL_INTERNAL_ERROR,
)


def _wait_track_command(owner, timeout_ms, wait_native, result_type, completed, rejected,
                        copy_status, label):
    """Read the selected Track result record, without assuming ABI layout parity."""

    def read(timeout, capacity):
        result = result_type()
        diagnostic = ctypes.create_string_buffer(capacity)
        ctypes.memset(diagnostic, 0xFF, capacity)
        required = ctypes.c_size_t()
        status = int(wait_native(owner, timeout, ctypes.byref(result), diagnostic,
                                 capacity, ctypes.byref(required)))
        return status, required.value, diagnostic, result

    status, length, diagnostic, result = read(timeout_ms, _WAIT_DIAGNOSTIC_CAPACITY)
    if not 0 < length <= sys.maxsize:
        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                           f"native {label} Wait returned an invalid diagnostic size")
    if status == _native.AMS_MEL_OK:
        if length != 1 or diagnostic[0] != b"\0" or result.error_code != _native.AMS_MEL_ERROR_NONE:
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               f"successful {label} Wait returned an error or diagnostic")
        return completed(copy_status(result.status, "Track CommandStatus reason description"))

    # Only error_code is active on rejection; nothing is active on failure or timeout.
    is_rejected = status == _native.AMS_MEL_COMMAND_REJECTED
    code = result.error_code if is_rejected else None
    if length > len(diagnostic):
        if status not in _CACHED_ERROR_STATUSES:
            raise _error_from_status(status, None, length)  # Never reread a nonterminal poll.
        retry_status, retry_length, diagnostic, retry_result = read(0, length)
        if (retry_status != status or retry_length != length
                or (is_rejected and retry_result.error_code != code)):
            raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,
                               f"native {label} outcome changed during diagnostic reread")
    message = _decode_complete_buffer(diagnostic.raw[:length], "diagnostic")
    if is_rejected:
        return rejected(MelErrorCode(code), message)
    raise _error_from_status(status, message or None, length)
