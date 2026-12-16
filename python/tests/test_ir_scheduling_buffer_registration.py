import ctypes as c
import gc
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import weakref

import ams_mel as m
from ams_mel import _native as n
import test_ir_scheduling_foundation as foundation
from test_common_channel import HIGH, HIGH_REPORT, KEEPALIVE_SUCCESS
from test_ir_image_control import config as image_config


ABSENT = 0xFFFFFFFF
FAILED = m.ErrorKind.PROVIDER_FAILED
PROTOCOL = m.ErrorKind.PROTOCOL_INCONSISTENCY
REGISTER = "ams_mel_ir_channel_register_buffer"
UNREGISTER = "ams_mel_ir_channel_unregister_buffer"
CLOSE_DIAGNOSTICS = {
    "scheduling": "Scheduling Close requires explicit Buffer unregister and reconciliation",
    "track": "Track Buffer registrations outstanding",
    "stacked": None,
}
FLAGS = (m.BufferFlag.RDMA, m.BufferFlag.HOST, m.BufferFlag.RDMA)
OUTCOMES = {"fail": 2, "fail-no-retain": 2, "unsupported": 3, "unimplemented": 4,
            "bad-pointer": 1, "unknown": 77, "throw": None}


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.view = m.ChannelView._from_owner(n.IrChannelHandle(1))
        owner = n.IrBufferHandle(2)
        self.buffer = m.HostBuffer._from_owner(owner, c.pointer(owner), 16, -20)
        # Synthetic handles must never reach a real native function or finalizer.
        self.view._close_function = self.buffer._close_function = mock.Mock()
        self.addCleanup(setattr, self.view._owner, "value", None)
        self.addCleanup(setattr, self.buffer._owner, "value", None)

    def result(self, symbol, status, raw, data, size=None, *, error=True):
        def reply(view, buffer, result, diagnostic, capacity, required):
            self.assertIs(view, self.view._owner)
            self.assertIs(buffer, self.buffer._owner)
            self.assertEqual(result._obj.value, ABSENT)
            self.assertEqual(capacity, len(diagnostic))
            if raw is not None:
                result._obj.value = raw
            diagnostic[:len(data)] = data
            required._obj.value = len(data) if size is None else size
            return status

        operation = getattr(self.view, symbol.removeprefix("ams_mel_ir_channel_"))
        with mock.patch.object(n, symbol, side_effect=reply) as call:
            if error:
                with self.assertRaises(m.ChannelOperationError) as caught:
                    operation(self.buffer)
            else:
                self.assertIsNone(operation(self.buffer))
            call.assert_called_once()
        return caught.exception if error else None

    def test_status_and_exact_return(self):
        for symbol in (REGISTER, UNREGISTER):
            for status, raw, kind in ((11, 77, FAILED), (11, 0, FAILED),
                                      (6, None, m.ErrorKind.PROVIDER_EXCEPTION),
                                      (-37, 0xF1234567, m.ErrorKind.UNKNOWN)):
                with self.subTest(symbol=symbol, status=status, raw=raw):
                    error = self.result(symbol, status, raw, "refused μ\0".encode())
                    self.assertEqual((error.kind, error.native_status, error.provider_return,
                                      error.diagnostic, error.diagnostic_required),
                                     (kind, status, raw, "refused μ", 11), "exact native error fields")

    def test_success_requires_explicit_success(self):
        for symbol in (REGISTER, UNREGISTER):
            self.result(symbol, 0, 0, b"\0", error=False)
            for raw, payload in ((None, b"\0"), (77, b"\0"), (0, b"unexpected\0")):
                with self.subTest(symbol=symbol, raw=raw, payload=payload):
                    error = self.result(symbol, 0, raw, payload)
                    self.assertEqual((error.kind, error.native_status, error.provider_return,
                                      error.diagnostic_required), (PROTOCOL, 0, raw, len(payload)))

    def test_malformed_and_oversized_diagnostics(self):
        for symbol in (REGISTER, UNREGISTER):
            for status in (0, 11):
                for data, size, kind in ((b"", 0, PROTOCOL), (b"no terminator", 14, PROTOCOL),
                                         (b"a\0b\0", 4, PROTOCOL),
                                         (b"\xff\0", 2, m.ErrorKind.INVALID_UTF8),
                                         (b"prefix", 8192, FAILED if status else PROTOCOL)):
                    with self.subTest(symbol=symbol, status=status, size=size, data=data):
                        error = self.result(symbol, status, 77, data, size)
                        self.assertEqual((error.kind, error.native_status, error.provider_return,
                                          error.diagnostic_required), (kind, status, 77, size))
                        if size == 8192 and status:
                            self.assertIsNone(error.diagnostic)

    def test_final_validation_of_both_owners(self):
        real_byref = c.byref
        for owner in (self.view._owner, self.buffer._owner):
            def invalidate_last_argument(value):
                if isinstance(value, c.c_size_t):
                    owner.value = None
                return real_byref(value)

            for symbol in (REGISTER, UNREGISTER):
                original = owner.value
                with self.subTest(owner=owner, symbol=symbol), \
                        mock.patch.object(c, "byref", side_effect=invalidate_last_argument), \
                        mock.patch.object(n, symbol, side_effect=m.ChannelOperationError(FAILED, None)) as dispatch:
                    try:
                        method = getattr(self.view, symbol.removeprefix("ams_mel_ir_channel_"))
                        with self.assertRaises(m.ChannelOperationError) as caught:
                            method(self.buffer)
                        error = caught.exception
                        self.assertEqual((error.kind, error.native_status, error.provider_return,
                                          error.diagnostic_required), (FAILED, None, None, None))
                        dispatch.assert_not_called()
                    finally:
                        owner.value = original

    def test_bad_argument_and_preparation_failure_stay_local(self):
        with mock.patch.object(n, REGISTER) as dispatch:
            for value, kind in ((None, m.ErrorKind.INVALID_ARGUMENT), (self.buffer, m.ErrorKind.INTERNAL_ERROR)):
                with mock.patch.object(c, "create_string_buffer", side_effect=MemoryError), \
                        self.assertRaises(m.ChannelOperationError) as caught:
                    self.view.register_buffer(value)
                error = caught.exception
                self.assertEqual((error.kind, error.native_status, error.provider_return,
                                  error.diagnostic_required), (kind, None, None, None))
            dispatch.assert_not_called()


class CloseBoundaryTests(unittest.TestCase):
    def test_only_exact_preterminal_contract_preserves_live_admission(self):
        for family, expected in CLOSE_DIAGNOSTICS.items():
            cls = getattr(m, family.capitalize() + "Channel")
            handle = getattr(n, "Ir" + family.capitalize() + "Handle")
            exact = (expected or "").encode() + b"\0"
            detach = f"{family.capitalize()} detach failed; provider state retained".encode() + b"\0"
            for start, status, output, data, size, state in (
                ("live", 11, 1, exact, len(exact), "live"),
                ("retry", 11, 1, exact, len(exact), "uncertain"),
                ("live", 11, 1, detach, len(detach), "retry"),
                ("live", 6, 1, exact, len(exact), "uncertain"),
                ("live", 11, 2, exact, len(exact), "uncertain"),
                ("live", 11, 1, exact, 8192, "uncertain"),
                ("live", 11, 1, exact, len(exact) + 1, "uncertain"),
                ("live", 11, 1, b"\0", 0, "uncertain"),
                ("live", 11, 1, b"", 1, "uncertain"),
                ("live", 11, 1, b"\xff\0", 2, "uncertain"),
                ("live", 0, 1, b"\0", 1, "uncertain"),
                ("live", 11, None, exact, len(exact),
                 "uncertain" if family == "scheduling" else "consumed"),
                ("live", 11, None, f"{family.capitalize()} disable failed\0".encode(),
                 len(family) + len(" disable failed") + 1, "consumed"),
            ):
                def close(pointer, diagnostic, capacity, required):
                    pointer.contents.value = output
                    diagnostic[:len(data)] = data
                    required._obj.value = size
                    return status

                with self.subTest(family=family, start=start, status=status, output=output, data=data, size=size):
                    owner = cls.__new__(cls)
                    owner._owner = handle(1)
                    owner._owner_pointer = c.pointer(owner._owner)
                    owner._close_state = start
                    owner._close_function = mock.Mock(side_effect=close)
                    try:
                        with self.assertRaises(m.MelError):
                            owner.close()
                        owner._close_function.assert_called_once()
                        self.assertEqual(owner._close_state, state, "exact Close contract")
                        if state == "live":
                            owner._require_open()
                        else:
                            with self.assertRaises(m.MelError):
                                owner._require_open()
                    finally:
                        owner._owner.value = None


class RegistrationScenario(foundation.MockScenario):
    def setUp(self):
        # The parent supplies a fresh log for this process. Do not mutate the
        # provider's environment while native worker threads may be running.
        self.log = Path(os.environ["AMS_MEL_TEST_LIFETIME_LOG"])

    def scheduling(self, profile):
        session = self.open("registration020-" + profile)
        owner = session.open_scheduling_channel(foundation.config())
        return session, owner, owner.channel_view()

    def operation_error(self, operation, status=11, raw=None):
        with self.assertRaises(m.ChannelOperationError) as caught:
            operation()
        error = caught.exception
        self.assertIs(error.kind, m.ErrorKind.PROVIDER_EXCEPTION if status == 6 else FAILED)
        self.assertEqual((error.native_status, error.provider_return), (status, raw))
        if status is None:
            self.assertIsNone(error.diagnostic_required)
        elif error.diagnostic is not None:
            self.assertEqual(error.diagnostic_required, len(error.diagnostic.encode()) + 1)
        else:
            self.assertEqual(error.diagnostic_required, 1)
        return error

    def buffer(self, session, byte):
        buffer = session.open_host_buffer(16, context=-20)
        buffer.write_storage(0, bytes([byte]) * 16)
        buffer.set_flags(FLAGS)
        info = buffer.info()
        self.assertEqual((info.storage_size, info.initialized_context, info.provider_size,
                          info.provider_context, info.buffer_address_matches), (16, -20, 16, -20, True))
        return buffer, info

    def restored(self, buffer, info, byte):
        self.assertEqual(buffer.info(), info)
        self.assertEqual(buffer.flags(), FLAGS)
        self.assertEqual(buffer.read_storage(0, 16), bytes([byte]) * 16)

    def blocked(self, buffer):
        for operation in (buffer.info, buffer.flags, lambda: buffer.read_storage(0, 16),
                          lambda: buffer.write_storage(0, b"x"), lambda: buffer.set_flags(()),
                          lambda: buffer.add_flag(m.BufferFlag.GPU), buffer.close):
            with self.assertRaises(m.HostBufferError) as caught:
                operation()
            self.assertEqual((caught.exception.kind, caught.exception.native_status,
                              caught.exception.provider_return), (FAILED, 11, None))
            self.assertTrue(buffer.is_open)

    def close_blocked(self, owner, family="scheduling"):
        with self.assertRaises(m.MelError) as caught:
            owner.close()
        error = caught.exception
        diagnostic = CLOSE_DIAGNOSTICS[family]
        self.assertEqual((error.kind, error.native_status, error.diagnostic, error.diagnostic_required),
                         (FAILED, 11, diagnostic, len((diagnostic or "").encode()) + 1))
        self.assertTrue(owner.is_open)

    def calls(self, register, unregister):
        self.assertEqual(self.count("application_register_entered"), register)
        self.assertEqual(self.count("application_unregister_entered"), unregister)
        self.assertEqual(self.count("application_identity_verified"), unregister)

    def wait_for_retirement(self, operation):
        wait = foundation.bind(n._LIBRARY, "ams_mel_test_unload_quiescence",
                               c.c_uint, c.c_uint, c.POINTER(c.c_uint64))
        counters = (c.c_uint64 * 5)()
        self.assertEqual(wait(operation, 5000, counters), 1, list(counters))
        self.assertEqual((counters[0], counters[2], counters[4]), (counters[1], 0, 0))

    def retired(self):
        self.wait_for_retirement(10)
        self.check_unloaded()

    def admission(self):
        session, owner, original = self.scheduling("normal")
        other = session.open_scheduling_channel(foundation.config())
        wrong = other.channel_view()
        foreign = self.open("registration020-normal")
        alien, alien_info = self.buffer(foreign, 0x42)
        buffer, info = self.buffer(session, 0xA5)
        self.operation_error(lambda: original.register_buffer(alien))
        self.operation_error(lambda: original.unregister_buffer(alien))
        self.operation_error(lambda: original.unregister_buffer(buffer))
        self.restored(alien, alien_info, 0x42)
        self.restored(buffer, info, 0xA5)
        self.calls(0, 0)
        alien.close()
        foreign.close()
        original.register_buffer(buffer)
        with owner.channel_view() as independent:
            self.operation_error(lambda: independent.register_buffer(buffer))
        self.operation_error(lambda: wrong.register_buffer(buffer))
        self.operation_error(lambda: wrong.unregister_buffer(buffer))
        other.close()
        self.blocked(buffer)
        original.close()
        for operation in (original.register_buffer, original.unregister_buffer):
            self.operation_error(lambda: operation(buffer), status=None)
        self.close_blocked(owner)
        self.assertEqual(owner.capabilities().task_schedule_depth, 23)
        view = owner.channel_view()  # No pre-existing cleanup view of this attachment.
        view.unregister_buffer(buffer)
        self.restored(buffer, info, 0xA5)
        owner.enable()
        self.operation_error(lambda: view.register_buffer(buffer))
        self.operation_error(lambda: view.unregister_buffer(buffer))
        view.disable()
        view.register_buffer(buffer)
        owner.enable()
        self.close_blocked(owner)
        self.operation_error(lambda: view.unregister_buffer(buffer))
        session.close()
        self.assertEqual(self.count("library_unloaded"), 0)
        view.disable()
        self.calls(2, 1)
        self.blocked(buffer)
        view.unregister_buffer(buffer)
        self.restored(buffer, info, 0xA5)
        self.assertTrue(wrong.is_open)
        self.operation_error(lambda: wrong.register_buffer(buffer))
        self.operation_error(lambda: wrong.unregister_buffer(buffer))
        buffer.close()
        self.operation_error(lambda: view.register_buffer(buffer), status=None)
        self.operation_error(lambda: view.unregister_buffer(buffer), status=None)
        owner.close()
        owner_ref = weakref.ref(owner)
        del owner
        self.assertIsNone(owner_ref())  # Live views do not retain the typed wrapper.
        view.close()
        wrong.close()
        self.calls(2, 2)
        self.assertEqual(self.count("scheduling_enabled"), 2)
        self.assertEqual(self.count("scheduling_disabled"), 2)
        self.assertEqual(self.count("channel_detached"), 2)
        self.retired()

    def multiple(self):
        session, owner, view = self.scheduling("normal")
        first, first_info = self.buffer(session, 0x15)
        second, second_info = self.buffer(session, 0xE7)
        view.register_buffer(first)
        view.register_buffer(second)
        self.blocked(first)
        self.blocked(second)
        view.unregister_buffer(second)
        self.restored(second, second_info, 0xE7)
        second.close()
        self.blocked(first)
        self.close_blocked(owner)
        view.unregister_buffer(first)
        self.restored(first, first_info, 0x15)
        first.close()
        owner.close()
        session.close()
        view.close()
        self.calls(2, 2)
        self.retired()

    def provider_failure(self, operation, outcome):
        session, owner, original = self.scheduling(f"{operation}-{outcome}")
        other = session.open_scheduling_channel(foundation.config())
        wrong = other.channel_view()
        buffer, info = self.buffer(session, 0xCC)
        spare, spare_info = self.buffer(session, 0x22)
        removing = operation == "unregister"
        if removing:
            original.register_buffer(buffer)
        self.operation_error(lambda: getattr(original, f"{operation}_buffer")(buffer),
                             6 if outcome == "throw" else 11, OUTCOMES[outcome])
        self.blocked(buffer)
        original.close()
        self.close_blocked(owner)
        self.error(FAILED, owner.enable, 11)
        view = owner.channel_view()
        self.operation_error(lambda: view.register_buffer(buffer))
        self.operation_error(lambda: view.register_buffer(spare))
        self.operation_error(lambda: wrong.register_buffer(buffer))
        self.operation_error(lambda: wrong.unregister_buffer(buffer))
        self.restored(spare, spare_info, 0x22)
        self.calls(1, int(removing))
        view.unregister_buffer(buffer)
        self.restored(buffer, info, 0xCC)
        owner.enable()
        view.disable()
        buffer.close()
        spare.close()
        wrong.close()
        other.close()
        view.close()
        owner.close()
        session.close()
        self.calls(1, 1 + removing)
        self.assertEqual(self.count("channel_detached"), 2)
        self.retired()

    def retained(self, close_reconciles):
        session, owner, view = self.scheduling("retain-unregistered")
        buffer, info = self.buffer(session, 0x7C)
        view.register_buffer(buffer)
        view.unregister_buffer(buffer)
        self.blocked(buffer)
        self.close_blocked(owner)
        self.error(FAILED, owner.enable, 11)
        self.operation_error(lambda: view.unregister_buffer(buffer))
        self.operation_error(lambda: view.register_buffer(buffer))
        session.close()
        with self.pin() as library:
            foundation.bind(library, "mock_registration_drop_retained", result=None)()
        self.close_blocked(owner)
        self.error(FAILED, owner.enable, 11)
        self.operation_error(lambda: view.unregister_buffer(buffer))
        if close_reconciles:
            buffer.close()  # No preceding access to reconcile.
        else:
            self.restored(buffer, info, 0x7C)
        owner.enable()
        view.disable()
        if not close_reconciles:
            self.assertTrue(buffer.is_open)
            buffer.close()
        view.close()
        owner.close()
        self.calls(1, 1)
        self.retired()

    def lifecycle_failure(self, disable):
        session, owner, view = self.scheduling("disable-failed" if disable else "enable-failed")
        buffer, _ = self.buffer(session, 0xAC)
        view.register_buffer(buffer)
        if disable:
            owner.enable()
            self.operation_error(view.disable, raw=2)
        else:
            self.error(FAILED, owner.enable, 11)
        self.error(FAILED, owner.enable, 11)
        self.operation_error(view.disable)
        self.operation_error(lambda: view.unregister_buffer(buffer))
        self.blocked(buffer)
        self.close_blocked(owner)
        session.close()
        view.close()
        del buffer, owner
        gc.collect()
        self.calls(1, 0)
        self.assertEqual(self.count("scheduling_enabled"), 1)
        self.assertEqual(self.count("scheduling_disabled"), int(disable))
        for event in ("channel_detached", "scheduling_channel_destroyed",
                      "foundation_buffer_destroyed_with_storage", "library_unloaded"):
            self.assertEqual(self.count(event), 0)

    def reentry(self):
        session, owner, view = self.scheduling("reentry")
        independent = owner.channel_view()
        buffer, info = self.buffer(session, 0xA5)
        spare, spare_info = self.buffer(session, 0x32)
        registered, registered_info = self.buffer(session, 0x73)
        view.register_buffer(registered)
        observations = []

        @c.CFUNCTYPE(None)
        def reenter():
            try:
                self.operation_error(lambda: independent.register_buffer(spare))
                self.operation_error(lambda: independent.unregister_buffer(registered))
                self.operation_error(independent.disable)
                self.error(FAILED, owner.enable, 11)
                self.close_blocked(owner)
            except BaseException as error:
                observations.append(error)  # Do not let ctypes swallow callback failures.
            else:
                observations.append(threading.get_ident())

        with self.pin() as library:
            install = foundation.bind(library, "mock_registration_reentry", type(reenter), result=None)
            for index, operation in enumerate((view.register_buffer, view.unregister_buffer)):
                install(reenter)
                try:
                    operation(buffer)
                finally:
                    install(type(reenter)())
                self.assertEqual(observations, [threading.get_ident()] * (index + 1))
                self.restored(spare, spare_info, 0x32)
                self.blocked(registered)
                self.calls(2, index)
        view.unregister_buffer(registered)
        self.restored(registered, registered_info, 0x73)
        self.restored(buffer, info, 0xA5)
        for item in (registered, spare, buffer, view, independent, owner, session):
            item.close()
        self.calls(2, 2)
        self.assertEqual(self.count("scheduling_enabled"), 0)
        self.retired()

    def concurrent(self, removing):
        session, owner, view = self.scheduling("normal")
        independent = owner.channel_view()
        buffer, info = self.buffer(session, 0xA5)
        spare, _ = self.buffer(session, 0x32)
        if removing:
            view.register_buffer(buffer)
        entered, release = threading.Event(), threading.Event()
        errors = []

        @c.CFUNCTYPE(None)
        def hold():
            entered.set()
            if not release.wait(10):
                errors.append(TimeoutError("registration barrier was not released"))

        def submit():
            try:
                (view.unregister_buffer if removing else view.register_buffer)(buffer)
            except BaseException as error:
                errors.append(error)

        with self.pin() as library:
            install = foundation.bind(library, "mock_registration_reentry", type(hold), result=None)
            install(hold)
            thread = threading.Thread(target=submit)
            thread.start()
            try:
                self.assertTrue(entered.wait(10), "provider did not enter registration")
                # Distinct wrappers. The in-flight call borrows only view and buffer.
                self.close_blocked(owner)
                self.error(FAILED, owner.enable, 11)
                self.operation_error(independent.disable)
                self.operation_error(lambda: independent.register_buffer(spare))
                self.assertEqual(self.count("channel_detached"), 0)
            finally:
                release.set()
                thread.join(10)
                self.assertFalse(thread.is_alive())
                install(type(hold)())
        self.assertEqual(errors, [])
        if not removing:
            independent.unregister_buffer(buffer)
        self.restored(buffer, info, 0xA5)
        for item in (spare, buffer, independent, view, owner, session):
            item.close()
        self.calls(1, 1)
        self.retired()

    def compatibility(self, family):
        session = self.open("registration020-normal")
        config = vars(foundation.config())
        owners = {
            "c2": lambda: session.open_control_channel(m.ControlConfig(**config)),
            "health": lambda: session.open_health_channel(m.HealthConfig(**config)),
            "instrumentation": lambda: session.open_instrumentation_channel(m.InstrumentationConfig(**config)),
            "track": lambda: session.open_track_channel(m.TrackConfig(**config)),
            "stacked": lambda: session.open_stacked_channel(m.StackedConfig(**config)),
            "image": lambda: session.open_image_control(image_config()),
        }
        owner = owners[family]()
        view = owner.channel_view()
        capability = view.capabilities()
        buffer, info = self.buffer(session, 0x25)
        self.operation_error(lambda: view.unregister_buffer(buffer))
        view.register_buffer(buffer)
        self.blocked(buffer)
        view.close()
        if family in CLOSE_DIAGNOSTICS:
            self.close_blocked(owner, family)
        view = owner.channel_view()
        self.assertEqual(view.capabilities(), capability)
        view.unregister_buffer(buffer)
        self.restored(buffer, info, 0x25)
        for item in (buffer, view, owner, session):
            item.close()
        self.calls(1, 1)
        self.retired()

    def metadata(self, fail_unregister):
        session, owner, view = self.scheduling("unregister-fail-metadata" if fail_unregister
                                               else "scheduling-metadata")
        first, first_info = self.buffer(session, 0x11)
        second, second_info = self.buffer(session, 0x22)
        view.register_buffer(first)
        opens = [getattr(owner, "open_" + name) for name in (
            "execute_task_ack", "task_executing", "schedule_created", "update_track_list",
            "task_events", "scan_performance")]
        streams = [open_stream(2) for open_stream in opens]
        ack, executing, created, update, events, performance = streams
        comms = view.open_comms_metadata(1)

        def counters(extra, comms_dropped):
            for stream, initial, drops in zip(streams + [comms], (4, 4, 3, 4, 8, 2, 0),
                                               (2, 2, 1, 2, 6, 0, comms_dropped), strict=True):
                value = stream.counters()
                self.assertEqual((value.events_received, value.events_dropped_queue_full,
                                  value.malformed_or_unsupported), (initial + extra, drops, 0), type(stream))

        def empty(kind=m.ErrorKind.TIMEOUT, status=n.AMS_MEL_TIMEOUT):
            for stream in streams + [comms]:
                self.error(kind, lambda: stream.receive(0), status)

        def report(id_, fixture):
            self.assertEqual(ack.receive(0), m.ExecuteTaskAck(id_, id_ + 1))
            self.assertEqual(executing.receive(0).command_id, ABSENT)
            self.assertEqual(update.receive(0).command_id, id_)
            self.assertEqual(events.receive(0).scan_bar, id_)
            scan_id, performance_ids = ((0, (0x80000027, 0x7FFFFFFF)) if fixture == 1
                                        else (0x80000002, (103, 8001)))
            self.assertEqual(created.receive(0).scan_id, scan_id)
            scan = performance.receive(0)
            self.assertEqual((scan.commanded.scan_id, scan.achieved.scan_id), performance_ids)

        counters(0, 0)
        for stream in streams:
            stream.receive(0)
            stream.receive(0)
        empty()
        view.register_buffer(second)
        counters(1, 0)
        report(81, 2)
        self.assertEqual(comms.receive(0), m.CommsTestReport(81, 82))
        empty()

        owner.enable()
        pending = {}
        retired = set()
        self.addCleanup(self.wait_for_retirement, 1)

        def finish(family, expected):
            request = pending[family]
            self.release(family)
            try:
                actual = request.wait(5000)
            finally:
                request.close()
                self.reclaimed(family, 1)
                del pending[family]
            retired.add(family)
            self.assertEqual(actual, expected)

        def requests_pending():
            for request in pending.values():
                self.error(m.ErrorKind.TIMEOUT, lambda: request.wait(0), n.AMS_MEL_TIMEOUT)

        try:
            pending[1] = view.send_keepalive()
            pending[2] = view.submit_comms_test(HIGH)
            requests_pending()
            for open_stream in opens + [view.open_comms_metadata]:
                with self.assertRaises(m.MelError):
                    open_stream(2)
            counters(2, 0)
            report(71, 1)
            self.assertEqual(comms.receive(0), m.CommsTestReport(71, 72))
            empty()
            view.disable()
            if fail_unregister:
                self.operation_error(lambda: view.unregister_buffer(first), raw=2)
                self.blocked(first)
                self.close_blocked(owner)
                requests_pending()
                self.calls(2, 1)
                counters(4, 1)
            else:
                self.calls(2, 0)
                counters(3, 0)
            self.assertEqual(self.count("channel_detached"), 0)
            self.assertEqual(self.count("scheduling_disabled"), 1)
            report(72, 2)
            self.assertEqual(comms.receive(0), m.CommsTestReport(72, 73))
            if fail_unregister:
                report(82, 2)  # The capacity-two queues kept the incoming report.
            empty()
            view.unregister_buffer(first)
            self.restored(first, first_info, 0x11)
            first.close()
            report(82, 2)
            self.assertEqual(comms.receive(0), m.CommsTestReport(82, 83))
            self.close_blocked(owner)
            self.blocked(second)
            view.unregister_buffer(second)
            self.restored(second, second_info, 0x22)
            second.close()
            requests_pending()
            self.calls(2, 2 + fail_unregister)
            counters(5 + fail_unregister, fail_unregister)
            owner.close()
            view.close()
            session.close()
            self.assertEqual(self.count("channel_detached"), 0)
            self.assertEqual(self.count("library_unloaded"), 0)
            report(82, 2)
            self.assertEqual(comms.receive(0), m.CommsTestReport(82, 83))
            empty(m.ErrorKind.STREAM_STOPPED, n.AMS_MEL_STREAM_STOPPED)
            for stream in streams + [comms]:
                stream.close()
            finish(2, HIGH_REPORT)
            requests_pending()
            self.assertEqual(self.count("channel_detached"), 0)
            finish(1, KEEPALIVE_SUCCESS)
        finally:
            for family, request in pending.items():
                self.release(family)
                try:
                    request.wait(5000)
                finally:
                    request.close()
                    self.reclaimed(family, 1)
        self.assertEqual(retired, {1, 2})
        self.retired()
        self.order("channel_detached", "scheduling_channel_destroyed", "control_destroyed", "library_unloaded")
        for event in ("scheduling_execute_task_ack_registration_attempted",
                      "scheduling_task_executing_registration_attempted", "scheduling_sched_created_registered",
                      "scheduling_update_track_list_registered", "scheduling_task_events_registered",
                      "scheduling_scan_performance_registered", "common_comms_registration", "keepalive_sent",
                      "comms_sent", "scheduling_enabled"):
            self.assertEqual(self.count(event), 1, event)


CASES = {f"{op}-{outcome}": ("provider_failure", op, outcome)
         for op in ("register", "unregister") for outcome in OUTCOMES} | {
    "admission": ("admission",), "multiple": ("multiple",), "retained-access": ("retained", False),
    "retained-close": ("retained", True), "enable-failed": ("lifecycle_failure", False),
    "disable-failed": ("lifecycle_failure", True), "reentry": ("reentry",),
    "metadata": ("metadata", False), "metadata-unregister-fail": ("metadata", True),
    "concurrent-register": ("concurrent", False), "concurrent-unregister": ("concurrent", True),
} | {family: ("compatibility", family) for family in ("c2", "health", "instrumentation", "track", "stacked", "image")}


class CompiledMockTests(unittest.TestCase):
    def isolated(self, case):
        with tempfile.TemporaryDirectory(prefix="py-registration-") as directory:
            env = dict(os.environ, AMS_MEL_TEST_LIFETIME_LOG=str(Path(directory) / "events"))
            result = subprocess.run([sys.executable, "-W", "error", __file__, case],
                                    env=env, capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_example(self):
        example = Path(__file__).resolve().parents[1] / "examples" / "scheduling_buffer_registration.py"
        result = subprocess.run([sys.executable, "-W", "error", str(example)],
                                capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Scheduling Buffer unregistered", result.stdout)


def _add_scenario(case):
    def test(self):
        self.isolated(case)
    setattr(CompiledMockTests, "test_" + case.replace("-", "_"), test)


for _case in CASES:
    _add_scenario(_case)


def _run_scenario(case):
    method, *args = CASES[case]

    class SelectedScenario(RegistrationScenario):
        def runTest(self):
            getattr(self, method)(*args)

    suite = unittest.TestSuite([SelectedScenario()])
    return not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(_run_scenario(sys.argv[1]))
