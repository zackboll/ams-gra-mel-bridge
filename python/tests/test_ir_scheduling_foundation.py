"""PY-MEL-031: typed ownership, native lifetimes, and hostile FFI results."""

from contextlib import ExitStack, closing, contextmanager
import copy
import ctypes as c
import _ctypes
from dataclasses import FrozenInstanceError, fields, replace
from decimal import Decimal
import gc
import math
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import weakref

import ams_mel as m
from ams_mel import _ffi, _native as n, _scheduling, _session
from test_common_channel import HIGH, HIGH_REPORT, KEEPALIVE_SUCCESS, assert_owned_graph, mock_uuid
from test_ir_health import provider
from test_ir_navigation import diagnostic


OPEN = "ams_mel_ir_scheduling_open"
CLOSE = "ams_mel_ir_scheduling_close"
ENABLE = "ams_mel_ir_scheduling_enable"
QUERY = "ams_mel_ir_scheduling_get_capabilities"
CAP_VIEW = "ams_mel_ir_channel_capability_view"
CAP_CLOSE = "ams_mel_ir_channel_capability_close"
RETAINED = "Scheduling detach failed; provider state retained"
FAILED = m.ErrorKind.PROVIDER_FAILED
INVALID = m.ErrorKind.INVALID_ARGUMENT
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
DESTROY = ("channel_detached", "scheduling_channel_destroyed", "control_destroyed",
           "manager_destroyed", "library_unloaded")
FORBIDDEN_FFI = tuple("ams_mel_ir_scheduling_" + suffix for suffix in (
    "exec_abort", "exec_stare", "exec_scan", "exec_track", "send_prioritized_tracks",
    "execute_task_ack_open", "task_executing_open", "schedule_created_open",
    "update_track_list_open", "task_events_open", "scan_performance_open",
)) + ("ams_mel_ir_channel_disable",)
FORBIDDEN_EVENTS = {"scheduling_" + suffix for suffix in (
    "abort_task_exec", "stare_task_exec", "scan_task_exec", "track_task_exec",
    "prioritized_track_list_sent", "execute_task_ack_registration_attempted",
    "task_executing_registration_attempted", "sched_created_registered",
    "update_track_list_registered", "task_events_registered", "scan_performance_registered",
)}


def config():
    return m.SchedulingConfig.new(
        m.UciId(bytes(range(0xA0, 0xB0)), "IR scheduling μ channel"),
        m.UciId(bytes(range(0xF0, 0x100)), "test platform"),
        m.ComponentLocation(1.25, -2.5, 3.75, "station-1", "mock-aircraft"),
    )


def expected_capability(depth=23):
    metadata = m.MetadataCapability
    return m.ChannelCapability(
        channel_id=m.UciId(mock_uuid(0x11), "channel-α"),
        height=1080, width=1920, bit_depth=12, row_pitch=4096, buffer_size=8388608,
        image_size=4147200, number_of_bands=3, pixel_format=m.PixelFormat.RGB,
        sensor_types=(m.SensorType.GIMBAL_HORIZONTAL, m.SensorType.STEP_STARE),
        platform_id=m.UciId(mock_uuid(0x31), "platform-€"),
        sensor_location=m.ComponentLocation(1.25, -2.5, 3.75, "sensor-key", "system-β"),
        channel_types=(m.ChannelType.SCHEDULING, m.ChannelType.RESERVED_1),
        task_schedule_depth=depth, odc_available=True, nuc_available=True,
        metadata_capabilities=(metadata.TASK_EXECUTING_REP, metadata.EXECUTE_TASK_ACK,
                               metadata.SCHED_CREATED_REP, metadata.CHANNEL_COMMS_TEST_REP,
                               metadata.UPDATE_TRACK_LIST_RESPONSE, metadata.TASK_EVENTS,
                               metadata.SCAN_PERFORMANCE_REPORT),
        image_bands=(m.ImageBand(2, (m.BandInfo(m.BandType.IR_LONGWAVE, 8e-6, 12e-6),
                                     m.BandInfo(m.BandType.IR_MIDWAVE, 3e-6, 5e-6))),
                     m.ImageBand(9, (m.BandInfo(m.BandType.VISIBLE_RED, 620e-9, 750e-9),))),
        nav_frames=(m.CoordinateSystem.NED_SENSOR, m.CoordinateSystem.ECEF),
    )


class SchedulingCase(unittest.TestCase):
    def error(self, kind, call, status=None, message=None):
        with self.assertRaises(m.MelError) as raised:
            call()
        error = raised.exception
        self.assertIs(error.kind, kind)
        self.assertEqual(error.native_status, status)
        if message is not None:
            self.assertEqual(error.diagnostic, message)

    def refused(self, channel):
        self.assertFalse(channel.is_open)
        for operation in (channel.enable, channel.capabilities, channel.channel_view):
            self.error(INVALID, operation)


class ConfigTests(SchedulingCase):
    def test_frozen_provider_free_value_and_unique_owner_surface(self):
        with mock.patch.object(n, OPEN) as opened, mock.patch.object(n, ENABLE) as enabled:
            value = config()
        opened.assert_not_called()
        enabled.assert_not_called()
        self.assertEqual([f.name for f in fields(value)], ["channel_id", "platform_id", "sensor_location"])
        with self.assertRaises(FrozenInstanceError):
            value.channel_id = None
        with self.assertRaises(TypeError):
            m.SchedulingChannel()
        self.assertEqual({name for name in dir(m.SchedulingChannel) if not name.startswith("_")},
                         {"is_open", "enable", "capabilities", "channel_view", "close",
                          "open_execute_task_ack",  # PY-MEL-032: explicit opt-in only.
                          "open_task_executing", "open_schedule_created", "open_update_track_list",
                          "open_task_events", "open_scan_performance", "exec_abort", "exec_stare", "exec_scan",
                          "exec_track", "send_prioritized_tracks"})
        self.assertTrue(callable(m.ChannelView.disable))
        with m.Session.open(provider(), "sched-config", "") as session:
            with session.open_scheduling_channel(value) as scheduling:
                for operation in (copy.copy, copy.deepcopy, pickle.dumps):
                    with self.assertRaises(TypeError):
                        operation(scheduling)

    def test_invalid_construction_and_forced_mutation(self):
        cases = [(None, name, object()) for name in ("channel_id", "platform_id", "sensor_location")]
        for name in ("channel_id", "platform_id"):
            cases.extend((name, "uuid", bad) for bad in (bytes(15), bytes(17), bytearray(16)))
            cases.extend((name, "descriptive_label", bad) for bad in (None, "a\0b", "\ud800"))
        for name in ("key", "system_name"):
            cases.extend(("sensor_location", name, bad) for bad in (None, "a\0b", "\udfff"))
        for name in ("offset_x_m", "offset_y_m", "offset_z_m"):
            cases.extend(("sensor_location", name, bad) for bad in (
                True, "1.0", None, complex(1, 2), 10**400, Decimal("1e9999")))
        with m.Session.open(provider(), "sched-config", "") as session, mock.patch.object(n, OPEN) as opened:
            for other in (None, {}, m.TrackConfig(**vars(config())), m.StackedConfig(**vars(config())),
                          m.ControlConfig.new(**vars(config()))):
                self.error(INVALID, lambda: session.open_scheduling_channel(other))
            for target, name, bad in cases:
                with self.subTest(target=target, name=name, bad=bad):
                    value = config()
                    object.__setattr__(getattr(value, target) if target else value, name, bad)
                    self.error(INVALID, lambda: replace(value))
                    self.error(INVALID, lambda: session.open_scheduling_channel(value))
            for target, name in ((None, "platform_id"), ("channel_id", "uuid"),
                                 ("platform_id", "descriptive_label"), ("sensor_location", "offset_z_m")):
                value = config()
                object.__delattr__(getattr(value, target) if target else value, name)
                self.error(INVALID, lambda: session.open_scheduling_channel(value))
            opened.assert_not_called()

    def test_primitive_subclass_hooks_cannot_forge_inputs(self):
        class ForgedBytes(bytes):
            def __len__(self):
                return 16

            def __bytes__(self):
                return bytes(16)

        class ForgedText(str):
            def __contains__(self, item):
                return False

            def __str__(self):
                return "forged"

            def encode(self, *args, **kwargs):
                return b"forged"

        with m.Session.open(provider(), "sched-config", "") as session:
            original = config()
            value = replace(original, channel_id=m.UciId(ForgedBytes(original.channel_id.uuid),
                                                          ForgedText(original.channel_id.descriptive_label)))
            self.assertIs(type(value.channel_id.uuid), bytes)
            self.assertIs(type(value.channel_id.descriptive_label), str)
            session.open_scheduling_channel(value).close()
            with mock.patch.object(n, OPEN) as opened:
                for field, bad in (("uuid", ForgedBytes(b"short")),
                                   ("descriptive_label", ForgedText("a\0b")),
                                   ("descriptive_label", ForgedText("\ud800"))):
                    value = config()
                    object.__setattr__(value.channel_id, field, bad)
                    self.error(INVALID, lambda: replace(value))
                    self.error(INVALID, lambda: session.open_scheduling_channel(value))
                opened.assert_not_called()

    def test_ieee_double_policy(self):
        location = replace(config().sensor_location, offset_x_m=-0.0,
                           offset_y_m=math.inf, offset_z_m=math.nan)
        raw = _ffi._RawSchedulingConfig(replace(config(), sensor_location=location)).raw.sensor_location
        self.assertEqual(math.copysign(1, raw.offset_x_m), -1)
        self.assertEqual(raw.offset_y_m, math.inf)
        self.assertTrue(math.isnan(raw.offset_z_m))

    def test_numeric_conversion_and_encoding_only_use_captured_values(self):
        value = config()
        encode = _ffi._RawSchedulingConfig._id

        class MutatingNumber(float):
            def __float__(self):
                object.__setattr__(value.channel_id, "uuid", b"short")
                object.__setattr__(value.sensor_location, "offset_y_m", object())
                object.__setattr__(value.sensor_location, "key", "a\0b")
                return 1.25

        def mutate_then_encode(bundle, identity):
            object.__setattr__(value.platform_id, "descriptive_label", "\ud800")
            object.__setattr__(value.sensor_location, "system_name", "a\0b")
            return encode(bundle, identity)

        object.__setattr__(value.sensor_location, "offset_x_m", MutatingNumber(1.25))
        with m.Session.open(provider(), "sched-config", "") as session:
            with mock.patch.object(_ffi._RawSchedulingConfig, "_id", mutate_then_encode):
                session.open_scheduling_channel(value).close()  # Mock checks every original field.
            self.error(INVALID, lambda: session.open_scheduling_channel(value))


class HostileFFITests(SchedulingCase):
    def test_closed_session_rechecked_after_final_argument_preparation(self):
        byref = c.byref
        with m.Session.open(provider(), "sched-basic", "") as session:
            def close_parent(arg):
                if type(arg) is n.IrSchedulingConfigV1:
                    session.close()
                return byref(arg)

            with mock.patch.object(_session._ctypes, "byref", side_effect=close_parent), \
                    mock.patch.object(n, OPEN) as opened, mock.patch.object(n, CLOSE) as closed:
                self.error(INVALID, lambda: session.open_scheduling_channel(config()))
                opened.assert_not_called()
                closed.assert_not_called()

    def test_open_preparation_failure_and_success_without_owner(self):
        with m.Session.open(provider(), "sched-basic", "") as session, \
                mock.patch.object(n, OPEN) as opened, mock.patch.object(n, CLOSE) as closed:
            for module, name in ((n, "IrSchedulingHandle"), (c, "pointer"), (c, "create_string_buffer")):
                with self.subTest(allocation=name), mock.patch.object(module, name, side_effect=MemoryError):
                    with self.assertRaises(MemoryError):
                        session.open_scheduling_channel(config())
            opened.assert_not_called()
            opened.side_effect = lambda *args: diagnostic(args)
            self.error(PROTOCOL, lambda: session.open_scheduling_channel(config()))
            closed.assert_not_called()

    def test_unexpected_open_publication_has_one_nonmasking_cleanup(self):
        backing = c.c_byte()
        address = c.addressof(backing)

        for result in ("native failure", "exception after publication", "publication interrupted"):
            def publish(parent, raw, out, *args):
                self.assertIsNone(out.contents.value)
                out.contents.value = address
                if result == "exception after publication":
                    raise KeyboardInterrupt(result)
                if result == "native failure":
                    return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"unexpected owner")
                return diagnostic(args)

            with self.subTest(result=result), ExitStack() as stack:
                session = stack.enter_context(m.Session.open(provider(), "sched-basic", ""))
                stack.enter_context(mock.patch.object(n, OPEN, side_effect=publish))
                closed = stack.enter_context(mock.patch.object(n, CLOSE, side_effect=MemoryError))
                if result == "publication interrupted":
                    stack.enter_context(mock.patch.object(m.SchedulingChannel, "_publish_open",
                                                          side_effect=KeyboardInterrupt(result)))
                if result == "native failure":
                    self.error(FAILED, lambda: session.open_scheduling_channel(config()),
                               n.AMS_MEL_PROVIDER_FAILED, "unexpected owner")
                else:
                    with self.assertRaisesRegex(KeyboardInterrupt, result):
                        session.open_scheduling_channel(config())
                gc.collect()
                closed.assert_called_once()
                slot, *args = closed.call_args.args
                self.assertEqual(slot.contents.value, address)
                self.assertEqual(args, [None, 0, None])

    def test_capability_snapshot_faults_release_exactly_once_when_consumed(self):
        # Use an actual allocated native snapshot even when View or diagnostics misbehave.
        query, close = getattr(n, QUERY), getattr(n, CAP_CLOSE)
        with m.Session.open(provider(), "sched-basic", "") as session, \
                session.open_scheduling_channel(config()) as scheduling:
            for fault in ("query failure", "missing record", "malformed record", "consumed close failure"):
                def query_snapshot(*args):
                    self.assertEqual(query(*args), n.AMS_MEL_OK)
                    if fault == "query failure":
                        return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"published before failure")
                    return n.AMS_MEL_OK

                def close_snapshot(*args):
                    self.assertEqual(close(*args), n.AMS_MEL_OK)
                    if fault == "consumed close failure":
                        return diagnostic(args, n.AMS_MEL_PROVIDER_FAILED, b"consumed snapshot")
                    return n.AMS_MEL_OK

                malformed = n.IrChannelCapabilityV1()
                malformed.odc_available = 2

                def view_snapshot(owner, out, *args):
                    if fault == "malformed record":
                        c.cast(out, c.POINTER(c.POINTER(n.IrChannelCapabilityV1)))[0] = c.pointer(malformed)
                    return diagnostic(args)

                with self.subTest(fault=fault), ExitStack() as stack:
                    stack.enter_context(mock.patch.object(n, QUERY, side_effect=query_snapshot))
                    closed = stack.enter_context(mock.patch.object(n, CAP_CLOSE, side_effect=close_snapshot))
                    if fault in ("missing record", "malformed record"):
                        stack.enter_context(mock.patch.object(n, CAP_VIEW, side_effect=view_snapshot))
                        self.error(PROTOCOL, scheduling.capabilities)
                    else:
                        self.error(FAILED, scheduling.capabilities, n.AMS_MEL_PROVIDER_FAILED)
                    gc.collect()
                    closed.assert_called_once()
                self.assertEqual(scheduling.capabilities(), expected_capability())

    def test_close_preparation_failure_leaves_live_owner_retryable(self):
        with m.Session.open(provider(), "sched-basic", "") as session, \
                mock.patch.object(n, CLOSE, wraps=getattr(n, CLOSE)) as closed:
            scheduling = session.open_scheduling_channel(config())
            with mock.patch.object(_scheduling._ctypes, "byref", side_effect=MemoryError):
                with self.assertRaises(MemoryError):
                    scheduling.close()
            closed.assert_not_called()
            self.assertTrue(scheduling.is_open)
            scheduling.close()
            scheduling.close()
            closed.assert_called_once()

    def test_uncertain_close_disarms_retry_operations_and_finalizer(self):
        # Synthetic slots, backed by live allocations; no real owner is leaked by these faults.
        original, replacement = c.c_byte(), c.c_byte()
        for fault in ("changed pointer", "malformed diagnostic", "truncated diagnostic", "unexpected status",
                      "forged exception", "exception after consumption", "success without consumption"):
            def close_owner(slot, out, capacity, required):
                if fault == "changed pointer":
                    slot.contents.value = c.addressof(replacement)
                if fault == "forged exception":
                    raise m.MelError(FAILED, RETAINED, len(RETAINED) + 1, n.AMS_MEL_PROVIDER_FAILED)
                if fault == "exception after consumption":
                    slot.contents.value = None
                    raise RuntimeError(fault)
                if fault == "success without consumption":
                    return diagnostic((out, capacity, required))
                if fault == "malformed diagnostic":
                    # Advertise the exact expected length, but do not terminate the string.
                    c.memmove(out, RETAINED.encode(), len(RETAINED))
                    required._obj.value = len(RETAINED) + 1
                    return n.AMS_MEL_PROVIDER_FAILED
                if fault == "truncated diagnostic":
                    diagnostic((out, capacity, required), n.AMS_MEL_PROVIDER_FAILED, RETAINED.encode())
                    required._obj.value = capacity + 1
                    return n.AMS_MEL_PROVIDER_FAILED
                return diagnostic((out, capacity, required),
                                  0x7FFF if fault == "unexpected status" else n.AMS_MEL_PROVIDER_FAILED,
                                  RETAINED.encode())

            with self.subTest(fault=fault), mock.patch.object(n, CLOSE, side_effect=close_owner) as close:
                scheduling = _scheduling.SchedulingChannel._prepare_open()
                scheduling._owner.value = c.addressof(original)
                scheduling._publish_open()
                expected = {
                    "changed pointer": (FAILED, n.AMS_MEL_PROVIDER_FAILED),
                    "truncated diagnostic": (FAILED, n.AMS_MEL_PROVIDER_FAILED),
                    "forged exception": (FAILED, n.AMS_MEL_PROVIDER_FAILED),
                    "unexpected status": (m.ErrorKind.UNKNOWN, 0x7FFF),
                }
                if fault == "exception after consumption":
                    with self.assertRaisesRegex(RuntimeError, fault):
                        scheduling.close()
                else:
                    kind, status = expected.get(fault, (PROTOCOL, None))
                    self.error(kind, scheduling.close, status)
                self.refused(scheduling)
                self.error(PROTOCOL, scheduling.close)
                scheduling.__exit__(None, None, None)
                del scheduling
                gc.collect()
                close.assert_called_once()

    def test_context_preserves_body_exception_and_finalization_is_nonraising(self):
        backing = c.c_byte()
        with mock.patch.object(n, CLOSE, side_effect=KeyboardInterrupt) as close, \
                mock.patch.object(sys, "unraisablehook") as unraisable:
            def owner():
                channel = _scheduling.SchedulingChannel._prepare_open()
                channel._owner.value = c.addressof(backing)
                channel._publish_open()
                return channel

            with self.assertRaisesRegex(ValueError, "body"):
                with owner():
                    raise ValueError("body")
            close.assert_called_once()
            channel = owner()
            ref = weakref.ref(channel)
            del channel
            gc.collect()
            self.assertIsNone(ref())
            self.assertEqual(close.call_count, 2)
            unraisable.assert_not_called()


OPEN_FAILURES = {
    "sched-not-advertised": (m.ErrorKind.INITIALIZATION_FAILED, n.AMS_MEL_INITIALIZATION_FAILED,
                             "provider does not advertise Scheduling", 0, 0, False),
    "sched-attach-null": (m.ErrorKind.FACTORY_FAILED, n.AMS_MEL_FACTORY_FAILED,
                          "attachChannel returned null", 1, 0, False),
    "sched-attach-throw": (m.ErrorKind.PROVIDER_EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION,
                           "provider exception during Scheduling open", 1, 0, False),
    "sched-wrong-concrete": (m.ErrorKind.INITIALIZATION_FAILED, n.AMS_MEL_INITIALIZATION_FAILED,
                             "attached channel is not a SchedulingChannel", 1, 0, False),
    "sched-capability-wrong": (m.ErrorKind.INITIALIZATION_FAILED, n.AMS_MEL_INITIALIZATION_FAILED,
                               "Scheduling channel capability omits Scheduling", 1, 1, False),
    "sched-capability-throw": (m.ErrorKind.INITIALIZATION_FAILED, n.AMS_MEL_INITIALIZATION_FAILED,
                               "provider exception during Scheduling open", 1, 1, False),
    "sched-open-detach-fail": (FAILED, n.AMS_MEL_PROVIDER_FAILED,
                               "incompatible Scheduling channel and detach failed", 1, 0, True),
    "sched-capability-throw-detach-fail": (FAILED, n.AMS_MEL_PROVIDER_FAILED,
                                          "provider exception during Scheduling open and detach failed",
                                          1, 0, True),
}


def bind(library, name, *args, result=c.c_int):
    function = getattr(library, name)
    function.argtypes = list(args)
    function.restype = result
    return function


class MockScenario(SchedulingCase):
    """Only executed in fresh subprocesses: probe totals and DSO residency are process-local."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix="py-scheduling-"))
        self.log = Path(directory) / "events"
        self.enterContext(mock.patch.dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(self.log)))
        self.spies = [self.enterContext(mock.patch.object(n, name, side_effect=AssertionError(name)))
                      for name in FORBIDDEN_FFI]
        self.addCleanup(self.check_scope)

    def events(self):
        if not self.log.exists():
            return []
        return [line for line in self.log.read_text(encoding="utf-8").splitlines()
                if not line.startswith(("completion_", "probe_"))]

    def count(self, event):
        return self.events().count(event)

    def order(self, *expected):
        self.assertEqual([event for event in self.events() if event in expected], list(expected))

    def check_scope(self):
        self.assertTrue(FORBIDDEN_EVENTS.isdisjoint(self.events()), self.events())
        for spy in self.spies:
            spy.assert_not_called()

    def open(self, scenario="sched-basic", limit=4):
        return m.Session.open(provider(), scenario, "", max_async_requests=limit)

    @contextmanager
    def pin(self):
        """Temporary observation pin only; never load an already-unloaded provider."""
        library = c.CDLL(str(provider()), mode=os.RTLD_NOW | os.RTLD_NOLOAD)
        try:
            yield library
        finally:
            _ctypes.dlclose(library._handle)

    def release(self, family):
        with self.pin() as library:
            release = bind(library, "mock_completion_release_family", c.c_uint, c.c_uint)
            self.assertEqual(release(family, 1), 1)

    def check_unloaded(self):
        self.assertEqual(self.count("library_unloaded"), 1)
        with self.assertRaises(OSError):
            with self.pin():
                self.fail("provider still resident")

    def wait_probe(self, family, field, target):
        wait = bind(n._LIBRARY, "ams_mel_test_completion_wait", c.c_uint, c.c_uint, c.c_uint64)
        self.assertEqual(wait(family, field, target), 1)

    def reclaimed(self, family, target):
        wait = bind(n._LIBRARY, "ams_mel_test_completion_owner", c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
        count = c.c_uint64()
        self.assertEqual(wait(family, target, c.byref(count)), 1)
        self.assertEqual(count.value, target)

    def requests(self, channel, family="scheduling"):
        observe = bind(n._LIBRARY, "ams_mel_test_" + family + "_requests", c.c_void_p, c.POINTER(c.c_size_t))
        count = c.c_size_t()
        self.assertEqual(observe(channel._owner, c.byref(count)), 1)
        return count.value

    def expired(self, view):
        self.assertTrue(view.is_open)
        for operation in (view.capabilities, view.send_keepalive, lambda: view.submit_comms_test(HIGH)):
            self.error(FAILED, operation, n.AMS_MEL_PROVIDER_FAILED)

    def snapshots(self, scenario, depth):
        with self.open(scenario) as session:
            with session.open_scheduling_channel(config()) as scheduling:
                self.assertEqual(self.count("scheduling_attach_requested"), 1)
                self.assertEqual(self.count("scheduling_config_verified"), int(scenario == "sched-config"))
                with self.pin() as library:
                    with mock.patch.object(n, CAP_CLOSE, wraps=getattr(n, CAP_CLOSE)) as released:
                        before = scheduling.capabilities()
                        self.assertEqual(self.count("scheduling_enabled"), 0)
                        events = self.events()
                        with scheduling.channel_view() as view:
                            self.assertIs(type(view), m.ChannelView)
                            self.assertEqual(self.events(), events)
                            common = view.capabilities()
                        self.assertTrue(scheduling.is_open)
                        scheduling.enable()
                        scheduling.enable()
                        after = scheduling.capabilities()
                        self.assertEqual(released.call_count, 3)
                    for name in ("specific_calls", "ack_registrations", "rep_registrations",
                                 "stare_calls", "scan_calls", "track_calls"):
                        self.assertEqual(bind(library, "mock_scheduling_" + name, result=c.c_uint)(), 0)
                self.assertEqual(self.count("scheduling_enabled"), 1)
            self.assertEqual(self.count("scheduling_channel_destroyed"), 1)
            self.assertEqual(self.count("control_destroyed"), 0)
        self.order("scheduling_enabled", "scheduling_disabled", *DESTROY)
        self.check_unloaded()
        for snapshot in (before, common, after):
            assert_owned_graph(self, snapshot)
            self.assertEqual(snapshot, expected_capability(depth))
        self.assertIsNot(before, after)

    def open_failure(self, scenario):
        kind, status, message, attaches, destroyed, retained = OPEN_FAILURES[scenario]
        with self.open(scenario) as session, mock.patch.object(n, CLOSE) as cleanup:
            self.error(kind, lambda: session.open_scheduling_channel(config()), status, message)
            cleanup.assert_not_called()
            self.assertEqual(self.count("scheduling_attach_requested"), attaches)
            self.assertEqual(self.count("scheduling_channel_destroyed"), destroyed)
            self.assertEqual(self.count("channel_detach_failed"), int(retained))
            rolled_back = scenario in ("sched-wrong-concrete", "sched-capability-wrong", "sched-capability-throw")
            self.assertEqual(self.count("channel_detached"), int(rolled_back))
            if scenario == "sched-wrong-concrete":
                self.assertEqual(self.count("health_channel_destroyed"), 1)
            value = config()
            with session.open_control_channel(m.ControlConfig.new(**vars(value))) as control:
                self.assertTrue(control.is_open)
        if retained:
            self.assertTrue(set(DESTROY[1:]).isdisjoint(self.events()))
            with self.pin():
                pass
        else:
            self.check_unloaded()

    def enable_failure(self, scenario):
        with self.open(scenario) as session, session.open_scheduling_channel(config()) as scheduling:
            if scenario == "sched-enable-fail":
                self.error(FAILED, scheduling.enable, n.AMS_MEL_PROVIDER_FAILED,
                           "Scheduling enable failed; provider Return: 2")
            else:
                self.error(m.ErrorKind.PROVIDER_EXCEPTION, scheduling.enable, n.AMS_MEL_PROVIDER_EXCEPTION,
                           "provider exception during Scheduling enable")
            self.assertTrue(scheduling.is_open)
            for operation in (scheduling.enable, scheduling.capabilities):
                self.error(FAILED, operation, n.AMS_MEL_PROVIDER_FAILED, "Scheduling channel is not attached")
        self.order("scheduling_enabled", "scheduling_disabled", *DESTROY)
        self.check_unloaded()

    def disable_failure(self, scenario):
        with self.open(scenario) as session, mock.patch.object(n, CLOSE, wraps=getattr(n, CLOSE)) as closed:
            with session.open_scheduling_channel(config()) as scheduling:
                scheduling.enable()
                self.error(FAILED, scheduling.close, n.AMS_MEL_PROVIDER_FAILED, "Scheduling disable failed")
                self.refused(scheduling)
                scheduling.close()
            del scheduling
            gc.collect()
            closed.assert_called_once()
        self.order("scheduling_enabled", "scheduling_disabled", *DESTROY)
        self.check_unloaded()

    def detach_retry(self, enabled):
        scenario = "sched-enabled-detach-fail" if enabled else "sched-detach-fail"
        session = self.open(scenario)
        with session, mock.patch.object(n, CLOSE, wraps=getattr(n, CLOSE)) as closed:
            with session.open_scheduling_channel(config()) as scheduling, scheduling.channel_view() as view:
                if enabled:
                    scheduling.enable()
                original = scheduling._owner.value
                self.error(FAILED, scheduling.close, n.AMS_MEL_PROVIDER_FAILED, RETAINED)
                self.assertEqual(scheduling._owner.value, original)
                self.refused(scheduling)
                self.error(FAILED, view.capabilities, n.AMS_MEL_PROVIDER_FAILED)
                self.assertEqual(self.count("channel_detach_failed"), 1)
                self.assertTrue(set(DESTROY).isdisjoint(self.events()))
            closed.assert_called_once()  # Context exit did not retry.
            session.close()
            self.assertTrue(set(DESTROY).isdisjoint(self.events()))
            with mock.patch.object(_scheduling._ctypes, "byref", side_effect=MemoryError):
                with self.assertRaises(MemoryError):
                    scheduling.close()
            closed.assert_called_once()  # Preparation leaves even retained retry permission unchanged.
            scheduling.close()
            scheduling.close()
            self.assertEqual(closed.call_count, 2)
        prefix = ("scheduling_enabled", "scheduling_disabled") if enabled else ()
        self.order(*prefix, "channel_detach_failed", *DESTROY)
        self.assertEqual(self.count("scheduling_disabled"), int(enabled))
        self.check_unloaded()

    def finalize(self, mode):
        session = self.open("sched-basic" if mode == "live" else "sched-enabled-detach-fail")
        scheduling = session.open_scheduling_channel(config())
        with scheduling.channel_view() as view:
            scheduling.enable()
            if mode == "retained":
                with self.assertRaisesRegex(ValueError, "body"):
                    with scheduling:
                        raise ValueError("body")  # Actual retained Close error doesn't mask the body.
            session.close()
            self.assertEqual(self.count("control_destroyed"), 0)
            ref = weakref.ref(scheduling)
            del scheduling
            gc.collect()
            self.assertIsNone(ref())
            if mode == "live":
                self.expired(view)
                self.order("scheduling_enabled", "scheduling_disabled", *DESTROY)
                self.check_unloaded()
            else:
                self.order("scheduling_enabled", "scheduling_disabled", "channel_detach_failed")
                self.assertTrue(set(DESTROY).isdisjoint(self.events()))

    def session_first(self, collect):
        session = self.open()
        ref = weakref.ref(session)
        with session.open_scheduling_channel(config()) as scheduling, scheduling.channel_view() as view:
            if not collect:
                session.close()
            del session
            gc.collect()
            self.assertIsNone(ref())
            self.assertEqual(self.count("control_destroyed"), 0)
            self.assertEqual(scheduling.capabilities(), expected_capability())
            self.assertEqual(view.capabilities(), expected_capability())
            scheduling.close()  # Close before Enable with a lingering view.
            self.expired(view)
            self.check_unloaded()
        self.order(*DESTROY)
        self.assertEqual(self.count("scheduling_enabled"), 0)
        self.assertEqual(self.count("scheduling_disabled"), 0)

    def common_requests(self):
        with self.open() as session, session.open_scheduling_channel(config()) as scheduling:
            with scheduling.channel_view() as view:
                # IRMEL-ADA-032: the inherited ChannelCommsTestRep registration
                # reaches this provider, which refuses it. The one-shot attempt
                # is consumed: a retry is refused without another provider call.
                self.assertEqual(self.count("common_comms_registration"), 0)
                self.error(FAILED, view.open_comms_metadata, n.AMS_MEL_PROVIDER_FAILED,
                           "ChannelCommsTestRep registration NotSupported")
                self.assertEqual(self.count("common_comms_registration"), 1)
                self.error(FAILED, view.open_comms_metadata, n.AMS_MEL_PROVIDER_FAILED,
                           "common metadata registration unavailable, closed or already attempted")
                self.assertEqual(self.count("common_comms_registration"), 1)
                self.assertTrue(scheduling.is_open)
                self.assertEqual(scheduling.capabilities(), expected_capability())
                for target in (1, 2):
                    if target == 2:
                        scheduling.enable()
                    with closing(view.send_keepalive()) as request:
                        self.assertIs(type(request), m.ReturnRequest)
                        self.assertEqual(self.requests(scheduling), 1)
                        self.wait_probe(1, 4, target)  # Worker entered future.get.
                        self.error(m.ErrorKind.TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                        self.release(1)
                        self.assertEqual(request.wait(15000), KEEPALIVE_SUCCESS)
                        self.assertEqual(request.wait(0), KEEPALIVE_SUCCESS)
                        self.wait_probe(1, 3, target)
                        self.reclaimed(1, target)
                    with closing(view.submit_comms_test(HIGH)) as request:
                        self.assertIs(type(request), m.CommsRequest)
                        self.assertEqual(self.requests(scheduling), 1)
                        self.wait_probe(2, 4, target)
                        self.release(2)
                        self.assertEqual(request.wait(15000), HIGH_REPORT)
                        self.assertEqual(request.wait(0), HIGH_REPORT)
                        self.wait_probe(2, 3, target)
                        self.reclaimed(2, target)
                    self.assertEqual(self.requests(scheduling), 0)
        self.assertEqual(self.count("keepalive_sent"), 2)
        self.assertEqual(self.count("comms_sent"), 2)
        self.check_unloaded()

    @contextmanager
    def admission(self, session):
        observe = bind(n._LIBRARY, "ams_mel_test_admission", n.SessionHandle, c.c_uint,
                       c.POINTER(c.c_void_p), c.POINTER(c.c_uint32), c.POINTER(c.c_uint32))
        token = c.c_void_p()
        self.assertEqual(observe(session._owner, 0, c.byref(token), None, None), 1)

        def snapshot():
            active, maximum = c.c_uint32(), c.c_uint32()
            self.assertEqual(observe(None, 1, c.byref(token), c.byref(active), c.byref(maximum)), 1)
            return active.value, maximum.value

        try:
            yield snapshot
        finally:
            self.assertEqual(observe(None, 2, c.byref(token), None, None), 1)

    def exhausted(self, operation):
        self.error(m.ErrorKind.RESOURCE_EXHAUSTED, operation, n.AMS_MEL_RESOURCE_EXHAUSTED)

    def pending_request(self, observer_closed):
        with self.open(limit=1) as session, self.admission(session) as admission, \
                session.open_scheduling_channel(config()) as scheduling, scheduling.channel_view() as view:
            scheduling.enable()
            # KeepAlive qualifies the live observer; CommsTest qualifies observer Close.
            family = 2 if observer_closed else 1
            with closing(view.submit_comms_test(HIGH) if observer_closed else view.send_keepalive()) as request:
                self.wait_probe(family, 4, 1)
                self.assertEqual(self.requests(scheduling), 1)
                self.exhausted(view.send_keepalive)
                self.exhausted(lambda: view.submit_comms_test(HIGH))
                self.assertEqual(self.count("keepalive_sent"), int(family == 1))
                self.assertEqual(self.count("comms_sent"), int(family == 2))
                view.close()
                scheduling.close()
                session.close()
                self.assertEqual(admission(), (1, 1))
                self.assertFalse(scheduling.is_open)
                if observer_closed:
                    request.close()
                    self.assertFalse(request.is_open)
                else:
                    self.error(m.ErrorKind.TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)
                self.assertTrue(set(("scheduling_disabled", *DESTROY)).isdisjoint(self.events()))

                self.release(family)
                if not observer_closed:
                    self.assertEqual(request.wait(15000), KEEPALIVE_SUCCESS)
                self.wait_probe(family, 3, 1)
                # Both refused submissions allocate completion owners before native admission.
                for engine in (1, 2):
                    self.reclaimed(engine, 1 + int(engine == family))
                self.assertEqual(admission(), (0, 1))
                self.check_unloaded()
                if not observer_closed:
                    self.assertEqual(request.wait(0), KEEPALIVE_SUCCESS)
        self.order("scheduling_enabled", "scheduling_disabled", *DESTROY)

    def accounting(self, track_first):
        with self.open(limit=2) as session, self.admission(session) as admission, ExitStack() as stack:
            scheduling = stack.enter_context(session.open_scheduling_channel(config()))
            track = stack.enter_context(session.open_track_channel(m.TrackConfig(**vars(config()))))
            sched_view = stack.enter_context(scheduling.channel_view())
            track_view = stack.enter_context(track.channel_view())
            if track_first:
                first, second = track_view, sched_view
                counts = (0, 1)
            else:
                first, second = sched_view, track_view
                counts = (1, 0)
            r1 = stack.enter_context(closing(first.send_keepalive()))
            self.assertEqual((self.requests(scheduling), self.requests(track, "track")), counts)
            r2 = stack.enter_context(closing(second.send_keepalive()))
            self.assertEqual((self.requests(scheduling), self.requests(track, "track")), (1, 1))
            self.assertEqual(admission(), (2, 2))
            self.exhausted(first.send_keepalive)
            self.exhausted(second.send_keepalive)
            self.assertEqual(self.count("keepalive_sent"), 2)
            self.wait_probe(1, 4, 2)
            # The mock releases the oldest family-1 future, not a channel family.
            self.release(1)
            self.assertEqual(r1.wait(15000), KEEPALIVE_SUCCESS)
            self.reclaimed(1, 3)  # Two pre-admission refusals and the first completed request.
            self.error(m.ErrorKind.TIMEOUT, lambda: r2.wait(0), n.AMS_MEL_TIMEOUT)
            self.assertEqual((self.requests(scheduling), self.requests(track, "track")), counts[::-1])
            self.assertEqual(admission(), (1, 2))

            if track_first:
                first_owner, second_owner = track, scheduling
                first_destroyed, second_destroyed = "track_channel_destroyed", "scheduling_channel_destroyed"
            else:
                first_owner, second_owner = scheduling, track
                first_destroyed, second_destroyed = "scheduling_channel_destroyed", "track_channel_destroyed"
            first_owner.close()
            self.assertEqual(self.count(first_destroyed), 1)
            second_owner.close()
            session.close()
            self.assertEqual(self.count(second_destroyed), 0)
            self.assertEqual(self.count("control_destroyed"), 0)
            self.assertEqual(self.count("library_unloaded"), 0)

            self.release(1)
            self.assertEqual(r2.wait(15000), KEEPALIVE_SUCCESS)
            self.wait_probe(1, 3, 2)
            self.reclaimed(1, 4)
            self.assertEqual(admission(), (0, 2))
            self.check_unloaded()
            self.order(first_destroyed, second_destroyed, "control_destroyed", "manager_destroyed", "library_unloaded")
            self.expired(sched_view)

    def keepalive_exception(self):
        with self.open("sched-keepalive-throw") as session, \
                session.open_scheduling_channel(config()) as scheduling, scheduling.channel_view() as view:
            self.error(m.ErrorKind.PROVIDER_EXCEPTION, view.send_keepalive, n.AMS_MEL_PROVIDER_EXCEPTION)
            self.reclaimed(1, 1)
            self.assertEqual(self.requests(scheduling), 0)
            scheduling.close()
            self.assertEqual(self.count("scheduling_channel_destroyed"), 1)
        self.check_unloaded()


CASES = {
    **{name: ("open_failure", name) for name in OPEN_FAILURES},
    "sched-config": ("snapshots", "sched-config", 23),
    "sched-depth-zero": ("snapshots", "sched-depth-zero", 0),
    "sched-depth-max": ("snapshots", "sched-depth-max", (1 << 32) - 1),
    "sched-enable-fail": ("enable_failure", "sched-enable-fail"),
    "sched-enable-throw": ("enable_failure", "sched-enable-throw"),
    "sched-disable-fail": ("disable_failure", "sched-disable-fail"),
    "sched-disable-throw": ("disable_failure", "sched-disable-throw"),
    "sched-detach-fail": ("detach_retry", False),
    "sched-enabled-detach-fail": ("detach_retry", True),
    "finalize-live": ("finalize", "live"),
    "finalize-retained": ("finalize", "retained"),
    "finalize-detach-failure": ("finalize", "detach failure"),
    "session-close-first": ("session_first", False),
    "session-gc-first": ("session_first", True),
    "common-requests": ("common_requests",),
    "pending-request": ("pending_request", False),
    "pending-observer-close": ("pending_request", True),
    "accounting-scheduling-first": ("accounting", False),
    "accounting-track-first": ("accounting", True),
    "sched-keepalive-throw": ("keepalive_exception",),
}


class CompiledMockTests(unittest.TestCase):
    def isolated(self, *cases):
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_configuration_capabilities_and_depth(self):
        self.isolated("sched-config", "sched-depth-zero", "sched-depth-max")

    def test_advertisement_attachment_and_rollback(self):
        self.isolated(*OPEN_FAILURES)

    def test_enable_and_consumed_disable_failures(self):
        self.isolated("sched-enable-fail", "sched-enable-throw", "sched-disable-fail", "sched-disable-throw")

    def test_retained_detach_and_finalization(self):
        self.isolated("sched-detach-fail", "sched-enabled-detach-fail", "finalize-live",
                      "finalize-retained", "finalize-detach-failure")

    def test_session_independence_and_weak_view(self):
        self.isolated("session-close-first", "session-gc-first")

    def test_common_requests_and_exception(self):
        self.isolated("common-requests", "sched-keepalive-throw")

    def test_pending_teardown_and_observer_close(self):
        self.isolated("pending-request", "pending-observer-close")

    def test_shared_admission_with_independent_family_accounting(self):
        self.isolated("accounting-scheduling-first", "accounting-track-first")


if __name__ == "__main__":
    method, *args = CASES[sys.argv[1]]
    scenario = MockScenario(method)
    # Keep unittest's teardown/cleanup and exception reporting for the child.
    operation = getattr(scenario, method)
    setattr(scenario, method, lambda: operation(*args))
    result = unittest.TextTestRunner().run(scenario)
    sys.exit(0 if result.wasSuccessful() else 1)
