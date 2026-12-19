"""Private session implementation; import public names from ams_mel."""

from __future__ import annotations

import ctypes as _ctypes
import os

from . import _native
from ._buffer import HostBuffer, _open_host_buffer
from ._discovery import _capabilities
from ._errors import (
    ErrorKind,
    MelError,
    _call_with_diagnostic,
    _decode_complete_buffer,
    _error_from_status,
    _local_error,
)
from ._validation import (
    _utf8_input,
    _validate_timeout,
    _validate_uint32,
)
from ._types import (
    AbiVersion,
    ChannelCapability,
    ControlConfig,
    HealthConfig,
    ImageConfig,
    ImageControlConfig,
    InstrumentationConfig,
    ProviderVersion,
    SchedulingConfig,
    StackedConfig,
    TrackConfig,
)
from ._ffi import (
    _RawControlConfig,
    _RawHealthConfig,
    _RawImageConfig,
    _RawImageControlConfig,
    _RawInstrumentationConfig,
    _RawSchedulingConfig,
    _RawStackedConfig,
    _RawTrackConfig,
)
from ._image import (
    ImageStream,
)
from ._image_snapshot import ImageAcquisitionAgreement, PixelStorageProfile, _SnapshotDiagnostic
from ._c2 import (
    ControlChannel,
)
from ._instrumentation import (
    InstrumentationChannel,
)
from ._health import (
    HealthStatusChannel,
)
from ._scheduling import SchedulingChannel
from ._stacked import StackedChannel
from ._track import TrackChannel


def shutdown(timeout_ms: int) -> None:
    """Establish the final IR and RF shutdown fence for this native facade.

    Stop submissions, close provider-backed owners and release leases before
    normal process exit. No new provider opens are allowed after even a
    zero-time poll. Raises ``MelError`` (``TIMEOUT``) if loader references or
    workers remain, including permanent retention. Retry is allowed. This does
    not cancel work, force unload, or replace explicit close. Call outside
    provider callbacks; never install this as an implicit finalizer.
    """
    _validate_timeout(timeout_ms)
    native_shutdown = _native.ams_mel_shutdown
    if native_shutdown is None:
        raise _local_error(ErrorKind.SYMBOL_NOT_FOUND, "native facade has no shutdown fence")
    _call_with_diagnostic(
        lambda buffer, required: native_shutdown(timeout_ms, buffer, len(buffer), required)
    )


def abi_version() -> AbiVersion:
    """Return the version of the C façade without loading a provider."""

    raw = _native.AbiVersionV1()
    status = int(_native.ams_mel_get_abi_version(_ctypes.byref(raw)))
    if status != _native.AMS_MEL_OK:
        raise _error_from_status(status, None, None)
    return AbiVersion(int(raw.major), int(raw.minor))


class Session:
    """Unique owner of one native provider session."""

    def __init__(self) -> None:
        raise TypeError("Session objects must be created with Session.open")

    @classmethod
    def _from_owner(cls, owner: _native.SessionHandle) -> Session:
        session = cls.__new__(cls)
        session._owner = owner
        session._owner_pointer = _ctypes.pointer(owner)
        session._close_function = _native.ams_mel_session_close
        return session

    @classmethod
    def open(
        cls,
        provider_library: str | os.PathLike[str],
        instance: str,
        aperture: str,
        *,
        max_async_requests: int = 0,
    ) -> Session:
        """Open a session; zero admission limit is unlimited, with no queue/retry."""

        _validate_uint32(max_async_requests, "max_async_requests")
        options = _native.SessionOptionsV1(max_async_requests)

        try:
            path = os.fspath(provider_library)
        except TypeError as error:
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT,
                "provider_library must be str or return str from os.fspath",
            ) from error
        if not isinstance(path, str):
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT,
                "provider_library must be str; bytes paths are not accepted",
            )
        library_bytes = _utf8_input(path, "provider_library")
        instance_bytes = _utf8_input(instance, "instance")
        aperture_bytes = _utf8_input(aperture, "aperture")
        owner = _native.SessionHandle()

        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_session_open_with_options(
                    library_bytes,
                    instance_bytes,
                    aperture_bytes,
                    _ctypes.byref(options),
                    _ctypes.byref(owner),
                    diagnostic,
                    len(diagnostic),
                    _ctypes.byref(required),
                )
            )
        except BaseException:
            if owner.value:
                _native.ams_mel_session_close(
                    _ctypes.byref(owner), None, 0, None
                )
            raise
        if not owner.value:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "session open succeeded without returning an owner",
            )
        return cls._from_owner(owner)

    def open_host_buffer(self, size: int, context: int = 0) -> HostBuffer:
        """Create one standalone, application-owned :class:`HostBuffer`.

        Calls the provider ``getBuffer`` factory and ``Buffer::init`` exactly
        once over a new, fixed, zero-filled native host allocation of ``size``
        bytes (positive, at most ``INT64_MAX``) with the full signed 64-bit
        ``context``. The Buffer is not registered with any channel and does not
        retain this Python Session. Raises :class:`HostBufferError`, whose
        ``provider_return`` is the exact ``init`` Return or ``None``.
        """
        return _open_host_buffer(self, size, context)

    @property
    def is_open(self) -> bool:
        """Whether this object still owns a native session."""

        return bool(self._owner.value)

    def _require_open(self) -> None:
        if not self.is_open:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "Session is closed")

    def capabilities(self) -> tuple[ChannelCapability, ...]:
        """Copy the complete advertised Control list in provider order.

        Empty and unconfigured advertisements are valid; discovery attaches
        nothing and does not establish hardware readiness. Results are immutable
        Python-owned values and survive provider unload. Externally serialize
        this call against Session closure and conflicting provider operations;
        the GIL is not sufficient synchronization.
        """

        self._require_open()
        return _capabilities(self._owner)

    def provider_version(self) -> ProviderVersion:
        """Return the provider's complete version information."""

        self._require_open()
        raw = _native.ProviderVersionV1()
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: (
                    _native.ams_mel_session_get_provider_version(
                        self._owner,
                        _ctypes.byref(raw),
                        diagnostic,
                        len(diagnostic),
                        _ctypes.byref(required),
                    )
                )
            )
        except MelError as error:
            if error.kind is not ErrorKind.BUFFER_TOO_SMALL:
                raise
        else:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "provider version size query unexpectedly succeeded",
            )

        vendor_required = int(raw.vendor_required)
        description_required = int(raw.description_required)
        if vendor_required == 0 or description_required == 0:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "native provider returned a zero version string size",
            )
        vendor = _ctypes.create_string_buffer(vendor_required)
        description = _ctypes.create_string_buffer(description_required)
        _ctypes.memset(vendor, 0xFF, vendor_required)
        _ctypes.memset(description, 0xFF, description_required)
        raw.vendor = _ctypes.cast(vendor, _native.CharPointer)
        raw.vendor_capacity = vendor_required
        raw.description = _ctypes.cast(description, _native.CharPointer)
        raw.description_capacity = description_required

        _call_with_diagnostic(
            lambda diagnostic, required: (
                _native.ams_mel_session_get_provider_version(
                    self._owner,
                    _ctypes.byref(raw),
                    diagnostic,
                    len(diagnostic),
                    _ctypes.byref(required),
                )
            )
        )
        if (
            int(raw.vendor_required) != vendor_required
            or int(raw.description_required) != description_required
        ):
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "provider version sizes changed between query and copy",
            )
        return ProviderVersion(
            int(raw.api_version),
            int(raw.library_version),
            _decode_complete_buffer(bytes(vendor.raw), "vendor"),
            _decode_complete_buffer(bytes(description.raw), "description"),
        )

    def open_image_stream(self, config: ImageConfig) -> ImageStream:
        """Open a host-memory IRSTImage Mono8 stream without retaining this object."""

        self._require_open()
        if not isinstance(config, ImageConfig):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "config must be ImageConfig")
        bundle = _RawImageConfig(config)
        owner = _native.IrStreamHandle()
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_stream_open(
                    self._owner,
                    _ctypes.byref(bundle.raw),
                    _ctypes.byref(owner),
                    diagnostic,
                    len(diagnostic),
                    _ctypes.byref(required),
                )
            )
        except BaseException:
            if owner.value:
                _native.ams_mel_ir_stream_close(
                    _ctypes.byref(owner), None, 0, None
                )
            raise
        if not owner.value:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "stream open succeeded without returning an owner",
            )
        return ImageStream._from_owner(owner)

    def open_image_stream_with_agreement(
        self, config: ImageConfig, agreement: ImageAcquisitionAgreement,
    ) -> ImageStream:
        """Attach a host-memory Mono10/12/14/16 or Float32 stream without starting it.

        An explicit :class:`ImageAcquisitionAgreement` is required. The
        native bridge checks capabilities and buffer capacity against the
        agreement, but neither the bridge nor Python verifies provider encoding.
        For Float32, explicitly select TIGHT_F32, depth 32, FULL alignment and
        the provider's agreed LITTLE or BIG byte order. MONO and 32 bits per
        pixel alone do not establish IEEE 754 binary32 encoding.
        Use :meth:`ImageStream.receive_representation_snapshot` to copy the
        bytes. For ordinary Mono8, use :meth:`open_image_stream` instead.

        The stream uses the same identities, capacities and lifecycle as
        :meth:`open_image_stream` and does not retain this Python Session.
        Serialize this call against Session closure.
        """

        self._require_open()
        if not isinstance(config, ImageConfig):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "config must be ImageConfig")
        if type(agreement) is not ImageAcquisitionAgreement:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "agreement must be ImageAcquisitionAgreement")
        ImageAcquisitionAgreement.__post_init__(agreement)
        if agreement.profile not in (PixelStorageProfile.TIGHT_U16, PixelStorageProfile.TIGHT_F32):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "explicit Image acquisition requires TIGHT_U16 or TIGHT_F32")
        bundle = _RawImageConfig(config)
        raw = _native.IrAcquisitionV1(agreement.profile, agreement.bit_depth, agreement.byte_order, agreement.alignment)
        # Keep the public owner empty until status and diagnostics confirm
        # transfer. Preparation/construction failure cannot strand an owner.
        stream = ImageStream._from_owner(_native.IrStreamHandle(), agreement)
        owner = _native.IrStreamHandle()
        owner_pointer = _ctypes.byref(owner)
        open_diagnostic, close_diagnostic = _SnapshotDiagnostic(), _SnapshotDiagnostic()
        open_native = _native.ams_mel_ir_stream_open_v2
        args = (_ctypes.byref(bundle.raw), _ctypes.byref(raw), owner_pointer, *open_diagnostic.args)
        self._require_open()
        status = open_native(self._owner, *args)
        if (status == _native.AMS_MEL_OK) != bool(owner):
            raise open_diagnostic.ownership_error(status, "stream open status and handle disagree")
        try:
            open_diagnostic.check(status)
            stream._owner.value = owner.value
        except BaseException as primary:
            if status == _native.AMS_MEL_OK:
                try:
                    close_status = stream._close_function(owner_pointer, *close_diagnostic.args)
                    close_diagnostic.check(close_status)
                    if owner:
                        raise close_diagnostic.ownership_error(close_status, "stream Close did not consume its handle")
                except BaseException as cleanup:
                    raise primary from cleanup
            raise
        return stream

    def open_instrumentation_channel(
        self, config: InstrumentationConfig,
    ) -> InstrumentationChannel:
        """Attach without enabling; the child does not retain this Python Session."""

        self._require_open()
        if not isinstance(config, InstrumentationConfig):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "config must be InstrumentationConfig")
        InstrumentationConfig.__post_init__(config)
        bundle = _RawInstrumentationConfig(config)
        channel = InstrumentationChannel._from_owner(_native.IrInstrumentationHandle())
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_instrumentation_open(
                    self._owner, _ctypes.byref(bundle.raw), channel._owner_pointer,
                    diagnostic, len(diagnostic), _ctypes.byref(required),
                )
            )
            if not channel.is_open:
                raise _local_error(
                    ErrorKind.PROTOCOL_INCONSISTENCY,
                    "Instrumentation open succeeded without returning an owner",
                )
        except BaseException:
            channel.__del__()
            raise
        return channel

    def open_health_channel(self, config: HealthConfig) -> HealthStatusChannel:
        """Attach without enabling; native state, not a Python parent, owns lifetime."""

        self._require_open()
        if not isinstance(config, HealthConfig):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "config must be HealthConfig")
        HealthConfig.__post_init__(config)
        bundle = _RawHealthConfig(config)
        channel = HealthStatusChannel._from_owner(_native.IrHealthHandle())
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_health_open(
                    self._owner, _ctypes.byref(bundle.raw), channel._owner_pointer,
                    diagnostic, len(diagnostic), _ctypes.byref(required),
                )
            )
            if not channel.is_open:
                raise _local_error(
                    ErrorKind.PROTOCOL_INCONSISTENCY,
                    "Health open succeeded without returning an owner",
                )
        except BaseException:
            channel.__del__()
            raise
        return channel

    def open_image_control(self, config: ImageControlConfig) -> ImageStream:
        """Attach Image commands/metadata without buffers; Start remains explicit.

        The existing native Image owner retains the provider graph independently
        of this Python Session. This mode does not support pixel reception.
        """
        self._require_open()
        if not isinstance(config, ImageControlConfig):
            raise _local_error(
                ErrorKind.INVALID_ARGUMENT, "config must be ImageControlConfig"
            )
        ImageControlConfig.__post_init__(config)
        bundle = _RawImageControlConfig(config)
        owner = _native.IrStreamHandle()
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_image_control_open(
                    self._owner, _ctypes.byref(bundle.raw), _ctypes.byref(owner),
                    diagnostic, len(diagnostic), _ctypes.byref(required),
                )
            )
            if not owner.value:
                raise _local_error(
                    ErrorKind.PROTOCOL_INCONSISTENCY,
                    "Image control open succeeded without returning an owner",
                )
            return ImageStream._from_owner(owner)
        except BaseException:
            if owner.value:
                # One best-effort attempt only: a failed/throwing close may have
                # consumed ownership. No Python owner/finalizer retries it.
                try:
                    _native.ams_mel_ir_stream_close(_ctypes.byref(owner), None, 0, None)
                except BaseException:
                    pass
            raise

    def open_stacked_channel(self, config: StackedConfig) -> StackedChannel:
        """Attach advertised StackedImage once, without a listener or implicit Enable."""
        self._require_open()
        if type(config) is not StackedConfig:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "config must be StackedConfig")
        bundle = _RawStackedConfig(config)
        owner = _native.IrStackedHandle()
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_stacked_open(
                    self._owner, _ctypes.byref(bundle.raw), _ctypes.byref(owner),
                    diagnostic, len(diagnostic), _ctypes.byref(required),
                )
            )
            if not owner.value:
                raise _local_error(
                    ErrorKind.PROTOCOL_INCONSISTENCY,
                    "Stacked open succeeded without returning an owner",
                )
            return StackedChannel._from_owner(owner)
        except BaseException:
            # No wrapper owns this slot until construction succeeds. A single
            # cleanup attempt must not mask the primary error or be retried.
            try:
                if owner.value:
                    _native.ams_mel_ir_stacked_close(_ctypes.byref(owner), None, 0, None)
            except BaseException:
                pass
            raise

    def open_stacked_channel_with_listener(
        self, config: StackedConfig, queue_capacity: int,
    ) -> StackedChannel:
        """Attach once with a header listener and a FIFO capacity of 1–64.

        The listener is installed during attachment. No application Buffers
        are created or registered, and Enable is not implicit. Register 1–64
        HostBuffers from this Session through a weak ChannelView before Enable.
        Disable, drain queued headers, and unregister before closing the owners.
        The common communications metadata receiver remains independent. There
        is no stacked pixel access. Serialize this call against Session closure.
        """
        self._require_open()
        if type(config) is not StackedConfig:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "config must be StackedConfig")
        if type(queue_capacity) is not int or not 1 <= queue_capacity <= 64:
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "queue_capacity must be an int in 1..64")
        bundle = _RawStackedConfig(config)
        stacked = StackedChannel._from_owner(_native.IrStackedHandle())
        owner = _native.IrStackedHandle()
        owner_pointer = _ctypes.byref(owner)
        diagnostic, close_diagnostic = _SnapshotDiagnostic(), _SnapshotDiagnostic()
        open_native = _native.ams_mel_ir_stacked_open_listener
        close_native = stacked._close_function
        args = (_ctypes.byref(bundle.raw), queue_capacity, owner_pointer, *diagnostic.args)
        self._require_open()
        status = open_native(self._owner, *args)
        if (status == _native.AMS_MEL_OK) != bool(owner):
            raise diagnostic.ownership_error(status, "Stacked listener open status and handle disagree")
        try:
            diagnostic.check(status)
            stacked._owner.value = owner.value
        except BaseException as primary:
            if status == _native.AMS_MEL_OK:
                try:
                    close_status = close_native(owner_pointer, *close_diagnostic.args)
                    if owner:
                        raise close_diagnostic.ownership_error(
                            close_status, "Stacked listener rollback Close did not consume its handle",
                        )
                    close_diagnostic.check(close_status)
                except BaseException as cleanup:
                    raise primary from cleanup
            raise
        return stacked

    def open_scheduling_channel(self, config: SchedulingConfig) -> SchedulingChannel:
        """Attach an advertised Scheduling channel without enabling it or registering callbacks."""
        self._require_open()
        bundle = _RawSchedulingConfig(config)
        scheduling = SchedulingChannel._prepare_open()

        def open_channel(diagnostic, required):
            open_function = _native.ams_mel_ir_scheduling_open
            raw_pointer = _ctypes.byref(bundle.raw)
            owner_pointer = scheduling._owner_pointer
            capacity = len(diagnostic)
            required_pointer = _ctypes.byref(required)
            # Conversion and argument preparation may have run Python code.
            self._require_open()
            return open_function(self._owner, raw_pointer, owner_pointer,
                                 diagnostic, capacity, required_pointer)

        try:
            _call_with_diagnostic(open_channel)
            scheduling._publish_open()
            return scheduling
        except BaseException:
            scheduling._abandon_open()
            raise

    def open_track_channel(self, config: TrackConfig) -> TrackChannel:
        """Attach an IRST Track channel without enabling it or registering callbacks."""
        self._require_open()
        bundle = _RawTrackConfig(config)
        track = TrackChannel._prepare_open(_native.IrTrackHandle())
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_track_open(
                    self._owner, _ctypes.byref(bundle.raw), track._owner_pointer,
                    diagnostic, len(diagnostic), _ctypes.byref(required),
                )
            )
            track._publish_open()
            return track
        except BaseException:
            track._abandon_open()
            raise

    def open_control_channel(self, config: ControlConfig) -> ControlChannel:
        """Open an IR CommandAndControl channel without retaining this object."""

        self._require_open()
        if not isinstance(config, ControlConfig):
            raise _local_error(ErrorKind.INVALID_ARGUMENT, "config must be ControlConfig")
        bundle = _RawControlConfig(config)
        owner = _native.IrC2Handle()
        try:
            _call_with_diagnostic(
                lambda diagnostic, required: _native.ams_mel_ir_c2_open(
                    self._owner,
                    _ctypes.byref(bundle.raw),
                    _ctypes.byref(owner),
                    diagnostic,
                    len(diagnostic),
                    _ctypes.byref(required),
                )
            )
        except BaseException:
            if owner.value:
                _native.ams_mel_ir_c2_close(
                    _ctypes.byref(owner), None, 0, None
                )
            raise
        if not owner.value:
            raise _local_error(
                ErrorKind.PROTOCOL_INCONSISTENCY,
                "control channel open succeeded without returning an owner",
            )
        return ControlChannel._from_owner(owner)

    def close(self) -> None:
        """Release this owner. Repeated successful close is harmless."""

        if not self.is_open:
            return
        _call_with_diagnostic(
            lambda diagnostic, required: self._close_function(
                self._owner_pointer,
                diagnostic,
                len(diagnostic),
                _ctypes.byref(required),
            )
        )

    def __enter__(self) -> Session:
        """Return this existing open owner without starting or enabling provider work."""

        self._require_open()
        return self

    def __exit__(self, exception_type: object, exception: object, traceback: object) -> bool:
        """Close on context exit, preserving an exception raised by the with body."""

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
            owner = getattr(self, "_owner", None)
            close_function = getattr(self, "_close_function", None)
            owner_pointer = getattr(self, "_owner_pointer", None)
            if owner is not None and owner.value and close_function is not None:
                close_function(owner_pointer, None, 0, None)
        except BaseException:
            pass
