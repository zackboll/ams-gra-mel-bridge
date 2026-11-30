"""Track SystemTrackDataResponse: compiled mock, hostile ABI, and ownership."""

from contextlib import ExitStack, closing, contextmanager
import copy
import ctypes as c
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal
import gc
from itertools import product
import math
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import weakref

import ams_mel as m
from ams_mel import _native as n, _track_system_response as impl
import test_control_channel as control_tests
import test_ir_c2_system_track_response as c2
from test_ir_erase_command import IntLike, IntSubclass, failure, mock_library, probe
from test_ir_health import provider
from test_ir_image_los_quaternion import diagnostic
from test_ir_track_foundation import DESTROY, config


SUBMIT, WAIT, CLOSE = c2.TRACK
WRONG_FAMILY = (c2.SUBMIT, c2.WAIT, c2.CLOSE)
SEND_FAMILY, PROBE_FAMILY = 5, 5
RICH = c2.VALUE  # Both native fixture contracts expect the same twelve fields.
COMMAND_ID = 0xA1B2C3D4
LONG = 'x' * 510 + '€ Track system response rejected µ'
INVALID, INTERNAL = m.ErrorKind.INVALID_ARGUMENT, m.ErrorKind.INTERNAL_ERROR
PROTOCOL, UTF8 = m.ErrorKind.PROTOCOL_INCONSISTENCY, m.ErrorKind.INVALID_UTF8
FAILED, EXCEPTION = m.ErrorKind.PROVIDER_FAILED, m.ErrorKind.PROVIDER_EXCEPTION
REJECTED = n.AMS_MEL_COMMAND_REJECTED
RAW = n.IrTrackSystemResponseResultV1
SENT = 'track_system_track_data_response_sent'


def completed(state=m.C2CommandState.ACCEPTED, reason=m.C2CannotComply.NOT_SET,
              text='Track system response accepted µ', command_id=COMMAND_ID):
    return m.TrackSystemTrackDataCompleted(m.C2CommandStatus(command_id, state, reason, text))


@contextmanager
def track_for(scenario='track-response-rich', *, enabled=True):
    with m.Session.open(provider(), scenario, '') as session:
        with session.open_track_channel(config()) as track:
            if enabled:
                track.enable()
            yield track


class CompiledMockTests(unittest.TestCase):
    def test_rich_and_false_flags_dispatch_only_track(self):
        for scenario, response in (
            ('track-response-rich', RICH),
            ('track-response-flags-false', replace(RICH, az_el_valid=False, range_valid=False)),
        ):
            with self.subTest(scenario=scenario), track_for(scenario) as track, ExitStack() as stack:
                forbidden = (*WRONG_FAMILY, 'ams_mel_ir_track_enable',
                             'ams_mel_ir_track_get_capabilities', 'ams_mel_ir_track_metadata_open',
                             'ams_mel_ir_track_submit_update')
                spies = [stack.enter_context(mock.patch.object(n, name, side_effect=AssertionError(name)))
                         for name in forbidden]
                calls = [stack.enter_context(mock.patch.object(n, name, wraps=getattr(n, name)))
                         for name in (SUBMIT, WAIT, CLOSE)]
                with track.submit_system_track_data_response(response) as request:
                    self.assertIs(type(request), m.TrackSystemTrackDataRequest)
                    value = request.wait(5000)
                    self.assertEqual(request.wait(), value)
                request.close()
                self.assertFalse(request.is_open)
                self.assertEqual([spy.call_count for spy in calls], [1, 2, 1])
                for spy in spies:
                    spy.assert_not_called()
            self.assertEqual(value, completed())
            self.assertNotEqual(value.status.command_id, response.command_id)

    def test_attached_only_admission_and_closed_refusal(self):
        with track_for(enabled=False) as track:
            with mock.patch.object(n, SUBMIT, wraps=getattr(n, SUBMIT)) as submit:
                failure(self, FAILED, lambda: track.submit_system_track_data_response(RICH),
                        n.AMS_MEL_PROVIDER_FAILED, 'Track channel is not enabled')
                submit.assert_called_once()
                track.enable()
                with track.submit_system_track_data_response(RICH) as request:
                    self.assertEqual(request.wait(5000), completed())
                self.assertEqual(submit.call_count, 2)
            track.close()
            with mock.patch.object(n, SUBMIT) as submit:
                failure(self, INVALID, lambda: track.submit_system_track_data_response(RICH))
                submit.assert_not_called()

    def test_rejected_command_status_is_completed(self):
        with track_for('track-response-status-rejected') as track:
            with track.submit_system_track_data_response(RICH) as request:
                self.assertEqual(request.wait(5000), completed(
                    m.C2CommandState.REJECTED, m.C2CannotComply.INVALID_INPUT_PARAMETER,
                    'Track system response rejected µ'))

    def test_compiled_mel_rejection_exact_utf8_and_cached_size(self):
        native = getattr(n, WAIT)
        reads = []

        def record(*args):
            _, timeout, _, buffer, capacity, required = args
            status = native(*args)
            reads.append((timeout, capacity, c.cast(required, n.SizePointer).contents.value,
                          buffer.value, status))
            return status

        with track_for('track-response-reject') as track:
            with track.submit_system_track_data_response(RICH) as request:
                with mock.patch.object(n, WAIT, side_effect=record):
                    rejected = request.wait(5000)
                    self.assertEqual(request.wait(), rejected)
        expected = LONG.encode('utf-8')
        required = len(expected) + 1  # Includes the native terminating NUL.
        self.assertEqual(reads, [
            (5000, 512, required, b'x' * 510, REJECTED),
            (0, required, required, expected, REJECTED),
            (0, 512, required, b'x' * 510, REJECTED),
            (0, required, required, expected, REJECTED),
        ])
        self.assertEqual(rejected, m.TrackSystemTrackDataRejected(m.MelErrorCode.INVALID_PARAMETERS, LONG))
        self.assertEqual(rejected.description.encode('utf-8'), expected)

    def test_provider_failures_remain_structured_and_cached(self):
        for suffix in ('null-status', 'bad-state', 'bad-reason', 'bad-description', 'unknown-error', 'future-throw'):
            status = n.AMS_MEL_PROVIDER_EXCEPTION if suffix == 'future-throw' else n.AMS_MEL_PROVIDER_FAILED
            kind = EXCEPTION if suffix == 'future-throw' else FAILED
            with self.subTest(suffix=suffix), track_for('track-response-' + suffix) as track:
                with track.submit_system_track_data_response(RICH) as request:
                    errors = []
                    for timeout in (5000, 0):
                        with self.assertRaises(m.MelError) as caught:
                            request.wait(timeout)
                        err = caught.exception
                        self.assertIs(err.kind, kind)
                        self.assertEqual(err.native_status, status)
                        self.assertTrue(err.diagnostic)
                        self.assertEqual(err.diagnostic_required, len(err.diagnostic.encode('utf-8')) + 1)
                        errors.append(err.diagnostic)
                    self.assertEqual(*errors)
        with track_for('track-response-send-throw') as track:
            with mock.patch.object(n, SUBMIT, wraps=getattr(n, SUBMIT)) as submit:
                failure(self, EXCEPTION, lambda: track.submit_system_track_data_response(RICH),
                        n.AMS_MEL_PROVIDER_EXCEPTION, 'mock Track response send exception')
                submit.assert_called_once()

    def test_unique_owner_and_immutable_result(self):
        with self.assertRaises(TypeError):
            m.TrackSystemTrackDataRequest()
        with track_for() as track, track.submit_system_track_data_response(RICH) as request:
            for operation in (copy.copy, copy.deepcopy, pickle.dumps):
                with self.assertRaises(TypeError):
                    operation(request)
            result = request.wait(5000)
        with self.assertRaises(FrozenInstanceError):
            result.status = None
        self.assertEqual(pickle.loads(pickle.dumps(result)), completed())

    def test_documented_mock_example(self):
        document = Path(__file__).resolve().parents[2] / 'docs/py-mel-029-track-system-response.md'
        example = document.read_text().split('```python\n', 1)[1].split('```', 1)[0]
        with mock.patch.dict(os.environ, {'AMS_MEL_TEST_MOCK_PROVIDER': str(provider())}):
            exec(compile(example, str(document), 'exec'), {})


def read_record(raw):
    doubles = (raw.range_m, raw.range_rate_mps, raw.range_error_m, raw.range_rate_error_mps,
               raw.inertial_az_el.azimuth_rad, raw.inertial_az_el.elevation_rad,
               raw.az_el_error.azimuth_rad, raw.az_el_error.elevation_rad)
    return ((raw.system_time_ns, raw.command_id, raw.request_id, raw.track_id, raw.az_el_valid, raw.range_valid),
            doubles)


def wait_reply(args, *, status=n.AMS_MEL_OK, payload=b'\0', required=None,
               code=n.AMS_MEL_ERROR_NONE, state=2, reason=0, view=None):
    _, _, output, buffer, capacity, size = args
    raw = c.cast(output, c.POINTER(RAW)).contents
    raw.error_code = code
    raw.status.command_id = 888  # Independent of the response's ID.
    raw.status.state, raw.status.reason_id = state, reason
    if view is not None:
        raw.status.reason_description = view
    c.memmove(buffer, payload, min(len(payload), capacity))
    c.cast(size, n.SizePointer).contents.value = len(payload) if required is None else required
    return status


class HostileInputTests(unittest.TestCase):
    def test_raw_integer_boundaries_all_flags_and_ieee_in_every_slot(self):
        real_submit = getattr(n, SUBMIT)
        observed = []

        def capture(owner, record, *args):
            observed.append(read_record(c.cast(record, c.POINTER(n.IrSystemTrackDataResponseV1)).contents))
            return real_submit(owner, record, *args)

        values = (0.0, -0.0, c2.unbits(1), c2.unbits(0x8000000000000001),
                  math.inf, -math.inf, math.nan, 7.125)
        with track_for('track-response-any') as track, mock.patch.object(n, SUBMIT, side_effect=capture):
            for timestamp, flags, shift in product((c2.MIN_I64, c2.MAX_I64),
                                                   product((False, True), repeat=2), range(len(values))):
                az_valid, range_valid = flags
                slots = values[shift:] + values[:shift]
                ids = (0, c2.MAX_U32, 0) if timestamp < 0 else (c2.MAX_U32, 0, c2.MAX_U32)
                response = m.SystemTrackDataResponse(timestamp, *ids, *slots[:4], *flags,
                                                     m.AzimuthElevation(*slots[4:6]), m.AzimuthElevation(*slots[6:]))
                with track.submit_system_track_data_response(response) as request:
                    self.assertEqual(request.wait(5000), completed())
                integers, doubles = observed[-1]
                self.assertEqual(integers, (timestamp, *ids, int(az_valid), int(range_valid)))
                for actual, expected in zip(doubles, slots):
                    if math.isnan(expected):
                        self.assertTrue(math.isnan(actual))
                    else:
                        self.assertEqual(c2.bits(actual), c2.bits(expected))
        self.assertEqual(len(observed), 64)

    def test_invalid_forced_mutations_never_dispatch(self):
        cases = {'system_time_ns': (None, True, 1.0, IntSubclass(1), IntLike(), c2.MIN_I64 - 1, c2.MAX_I64 + 1)}
        for name in ('command_id', 'request_id', 'track_id'):
            cases[name] = (-1, c2.MAX_U32 + 1, True, 2.0, IntLike(), IntSubclass(3))
        for name in ('az_el_valid', 'range_valid'):
            cases[name] = (0, 1, 2, None, 'yes')
        numeric = (True, '0.5', 1j, 10**400, Decimal('1e900'))
        for name in ('range_m', 'range_rate_mps', 'range_error_m', 'range_rate_error_mps'):
            cases[name] = numeric
        for name in ('inertial_az_el', 'az_el_error'):
            cases[name] = (None, (-1.25, 0.625))
        with track_for() as track, mock.patch.object(n, SUBMIT) as submit:
            failure(self, INVALID, lambda: track.submit_system_track_data_response(object()))
            for field, values in cases.items():
                for invalid in values:
                    with self.subTest(field=field, invalid=invalid):
                        value = replace(RICH)
                        object.__setattr__(value, field, invalid)
                        failure(self, INVALID, lambda: track.submit_system_track_data_response(value))
            for pair_name, field, invalid in product(('inertial_az_el', 'az_el_error'),
                                                      ('azimuth_rad', 'elevation_rad'), numeric):
                value = replace(RICH, **{pair_name: replace(getattr(RICH, pair_name))})
                object.__setattr__(getattr(value, pair_name), field, invalid)
                failure(self, INVALID, lambda: track.submit_system_track_data_response(value))
            submit.assert_not_called()

    def test_encoding_uses_validated_snapshot(self):
        value = replace(RICH, az_el_error=replace(RICH.az_el_error))
        real_record = n.IrSystemTrackDataResponseV1

        def allocate(*args):
            object.__setattr__(value, 'command_id', -1)
            object.__setattr__(value, 'az_el_valid', 2)
            object.__setattr__(value.az_el_error, 'elevation_rad', None)
            return real_record(*args)

        with track_for() as track, mock.patch.object(n, 'IrSystemTrackDataResponseV1', side_effect=allocate):
            # The rich compiled provider verifies all original fields.
            with track.submit_system_track_data_response(value) as request:
                self.assertEqual(request.wait(5000), completed())

    def test_recheck_after_numeric_conversion_closes_parent(self):
        with track_for() as track, mock.patch.object(n, SUBMIT) as submit:
            class ClosesTrack(float):
                def __float__(self):
                    track.close()
                    return 1.0

            value = replace(RICH)
            object.__setattr__(value, 'range_m', ClosesTrack(1))
            failure(self, INVALID, lambda: track.submit_system_track_data_response(value))
            self.assertFalse(track.is_open)
            submit.assert_not_called()

    def test_missing_owner_and_pre_send_allocation_failure(self):
        with track_for() as track:
            def missing_owner(*args):
                diagnostic(*args[-3:])
                return n.AMS_MEL_OK

            with mock.patch.object(n, SUBMIT, side_effect=missing_owner) as submit:
                failure(self, PROTOCOL, lambda: track.submit_system_track_data_response(RICH))
                submit.assert_called_once()
            for allocator in ('IrSystemTrackDataResponseV1', 'IrTrackSystemResponseRequestHandle'):
                with mock.patch.object(n, allocator, side_effect=MemoryError), mock.patch.object(n, SUBMIT) as submit:
                    failure(self, INTERNAL, lambda: track.submit_system_track_data_response(RICH))
                    submit.assert_not_called()
            with mock.patch.object(c, 'create_string_buffer', side_effect=MemoryError), mock.patch.object(n, SUBMIT) as submit:
                failure(self, INTERNAL, lambda: track.submit_system_track_data_response(RICH))
                submit.assert_not_called()

    def test_unexpected_owner_closed_once_preserving_original_failure(self):
        backing = c.c_byte()
        address = c.addressof(backing)

        def publish(*args):
            args[2].contents.value = address
            diagnostic(*args[-3:], b'failed submit')
            return n.AMS_MEL_PROVIDER_FAILED

        with track_for() as track, mock.patch.object(n, SUBMIT, side_effect=publish) as submit:
            with mock.patch.object(n, CLOSE, side_effect=RuntimeError('cleanup failed')) as close:
                failure(self, FAILED, lambda: track.submit_system_track_data_response(RICH),
                        n.AMS_MEL_PROVIDER_FAILED, 'failed submit')
                gc.collect()
                close.assert_called_once()
            submit.assert_called_once()


class HostileWaitTests(unittest.TestCase):
    def test_all_status_and_reason_values_and_owned_text(self):
        text = 'λ' * 900 + '€ µ'
        backing = c.create_string_buffer(text.encode('utf-8'))
        view = n.StringViewV1(c.cast(backing, n.CharPointer), c.sizeof(backing) - 1)
        with track_for() as track, track.submit_system_track_data_response(RICH) as request:
            with mock.patch.object(n, WAIT, side_effect=lambda *args: wait_reply(args, view=view)):
                long_result = request.wait()
            cases = [(state, m.C2CannotComply.NOT_SET) for state in m.C2CommandState]
            cases += [(m.C2CommandState.ACCEPTED, reason) for reason in m.C2CannotComply]
            self.assertEqual((len(m.C2CommandState), len(m.C2CannotComply)), (5, 47))
            for state, reason in cases:
                with mock.patch.object(n, WAIT, side_effect=lambda *args: wait_reply(args, state=state, reason=reason)):
                    self.assertEqual(request.wait(), completed(state, reason, '', 888))
        c.memset(backing, 0, c.sizeof(backing))
        self.assertEqual(long_result, completed(text=text, command_id=888))

    def test_invalid_success_and_malformed_status(self):
        embedded = c.create_string_buffer(b'a\0b')
        bad_utf8 = c.create_string_buffer(b'\xff')
        cases = (
            (PROTOCOL, dict(state=5)), (PROTOCOL, dict(reason=47)),
            (PROTOCOL, dict(required=0)), (PROTOCOL, dict(required=sys.maxsize + 1)),
            (PROTOCOL, dict(required=1, payload=b'')), (PROTOCOL, dict(payload=b'x\0')),
            (PROTOCOL, dict(code=n.AMS_MEL_ERROR_INVALID_PARAMETERS)),
            (PROTOCOL, dict(view=n.StringViewV1(None, 1))),
            (PROTOCOL, dict(view=n.StringViewV1(c.cast(embedded, n.CharPointer), sys.maxsize + 1))),
            (PROTOCOL, dict(view=n.StringViewV1(c.cast(embedded, n.CharPointer), 3))),
            (UTF8, dict(view=n.StringViewV1(c.cast(bad_utf8, n.CharPointer), 1))),
        )
        with track_for() as track, track.submit_system_track_data_response(RICH) as request:
            for kind, data in cases:
                with self.subTest(data=data), mock.patch.object(n, WAIT, side_effect=lambda *args: wait_reply(args, **data)):
                    failure(self, kind, request.wait)

    def test_only_active_fields_are_read(self):
        poison = n.StringViewV1(None, 99)  # Never dereferenced, even if the wrapper regresses.
        payload = LONG.encode('utf-8') + b'\0'
        with track_for() as track, track.submit_system_track_data_response(RICH) as request:
            def reply(*args):
                return wait_reply(args, status=REJECTED, payload=payload, code=0xF1234567,
                                  state=c2.MAX_U32, reason=c2.MAX_U32, view=poison)

            with mock.patch.object(n, WAIT, side_effect=reply) as wait, mock.patch.object(impl, '_copy_command_status') as status:
                value = request.wait(1)
                self.assertEqual(value.description, LONG)
                self.assertEqual(value.code.name, 'UNKNOWN_0xF1234567')
                self.assertEqual(int(value.code), 0xF1234567)
                self.assertEqual([call.args[1] for call in wait.call_args_list], [1, 0])
                status.assert_not_called()

            def failed(*args):
                # A failure has no active result fields; error_code may differ across reads.
                return wait_reply(args, status=n.AMS_MEL_PROVIDER_FAILED, payload=payload,
                                  code=args[1], state=c2.MAX_U32, reason=c2.MAX_U32, view=poison)

            with mock.patch.object(n, WAIT, side_effect=failed) as wait, mock.patch.object(impl, '_copy_command_status') as status:
                failure(self, FAILED, lambda: request.wait(1), n.AMS_MEL_PROVIDER_FAILED, LONG)
                self.assertEqual([call.args[1] for call in wait.call_args_list], [1, 0])
                status.assert_not_called()

    def test_malformed_rejection_diagnostic_and_inconsistent_cache(self):
        payload = LONG.encode('utf-8') + b'\0'
        first = dict(status=REJECTED, payload=payload, code=1)
        with track_for() as track, track.submit_system_track_data_response(RICH) as request:
            for text, kind in ((b'a\0b\0', PROTOCOL), (b'a', PROTOCOL), (b'\xff\0', UTF8)):
                with mock.patch.object(n, WAIT, side_effect=lambda *args: wait_reply(args, status=REJECTED, payload=text)):
                    failure(self, kind, request.wait)
            for changed in (dict(status=n.AMS_MEL_TIMEOUT), dict(required=len(payload) + 1), dict(code=2)):
                reads = iter((first, first | changed))
                with mock.patch.object(n, WAIT, side_effect=lambda *args: wait_reply(args, **next(reads))) as wait:
                    error = failure(self, PROTOCOL, lambda: request.wait(300))
                    self.assertEqual(error.diagnostic,
                                     'native Track system response outcome changed during diagnostic reread')
                    self.assertEqual([call.args[1] for call in wait.call_args_list], [300, 0])

    def test_timeout_arguments_and_nonterminal_diagnostic_never_reread(self):
        with track_for() as track, track.submit_system_track_data_response(RICH) as request:
            def timeout(*args):
                return wait_reply(args, status=n.AMS_MEL_TIMEOUT, required=900)

            with mock.patch.object(n, SUBMIT) as submit, mock.patch.object(n, WAIT, side_effect=timeout) as wait:
                for bad in (True, -1, 1.5, '1', IntLike(), IntSubclass(1), c2.MAX_U32 + 1):
                    failure(self, INVALID, lambda: request.wait(bad))
                wait.assert_not_called()
                for ms in (0, 1, c2.MAX_U32):
                    err = failure(self, m.ErrorKind.TIMEOUT, lambda: request.wait(ms), n.AMS_MEL_TIMEOUT)
                    self.assertEqual(err.diagnostic_required, 900)
                    self.assertIsNone(err.diagnostic)
                    self.assertTrue(request.is_open)
                self.assertEqual([call.args[1] for call in wait.call_args_list], [0, 1, c2.MAX_U32])
                submit.assert_not_called()

    def test_result_allocation_failures_leave_native_cache_available(self):
        with track_for() as track, track.submit_system_track_data_response(RICH) as request:
            with mock.patch.object(impl, '_copy_command_status', side_effect=MemoryError):
                failure(self, INTERNAL, lambda: request.wait(5000))
            self.assertEqual(request.wait(), completed())
        with track_for('track-response-reject') as track, track.submit_system_track_data_response(RICH) as request:
            allocate = c.create_string_buffer

            def allocate_first_only(size):
                if size > 512:
                    raise MemoryError
                return allocate(size)

            with mock.patch.object(c, 'create_string_buffer', side_effect=allocate_first_only):
                failure(self, INTERNAL, lambda: request.wait(5000))
            self.assertEqual(request.wait(), m.TrackSystemTrackDataRejected(m.MelErrorCode.INVALID_PARAMETERS, LONG))


class HostileCloseTests(unittest.TestCase):
    def test_allocation_before_close_invocation_is_retryable(self):
        with track_for() as track:
            with mock.patch.object(n, CLOSE, wraps=getattr(n, CLOSE)) as close:
                request = track.submit_system_track_data_response(RICH)
                self.assertEqual(request.wait(5000), completed())
                with mock.patch.object(c, 'create_string_buffer', side_effect=MemoryError):
                    with self.assertRaises(MemoryError):
                        request.close()
                self.assertTrue(request.is_open)
                close.assert_not_called()
                request.close()
                request.close()
                self.assertFalse(request.is_open)
                close.assert_called_once()

    def test_uncertain_consumption_disarms_without_double_release(self):
        backing = c.c_byte()
        for mode in ('unconsumed-success', 'retained-status', 'exception'):
            with self.subTest(mode=mode):
                original = RuntimeError('native Close raised')

                def reply(owner, buffer, capacity, required):
                    self.assertEqual(owner.contents.value, c.addressof(backing))
                    if mode == 'exception':
                        raise original
                    if mode == 'retained-status':
                        diagnostic(buffer, capacity, required, b'Track detach failed; provider state retained')
                        return n.AMS_MEL_PROVIDER_FAILED
                    diagnostic(buffer, capacity, required)
                    return n.AMS_MEL_OK

                with mock.patch.object(n, CLOSE, side_effect=reply) as native:
                    request = m.TrackSystemTrackDataRequest._from_owner(n.IrTrackSystemResponseRequestHandle(c.addressof(backing)))
                    with self.assertRaises((m.MelError, RuntimeError)) as first:
                        request.close()
                    self.assertFalse(request.is_open)
                    for operation in (request.close, request.wait):
                        with self.assertRaises(type(first.exception)) as again:
                            operation()
                        self.assertIs(again.exception, first.exception)
                    request.__del__()
                    native.assert_called_once()
                    if mode == 'exception':
                        self.assertIs(first.exception, original)
                    else:
                        self.assertIs(first.exception.kind, PROTOCOL if mode == 'unconsumed-success' else FAILED)

    def test_application_exception_precedes_context_close_error(self):
        backing = c.c_byte()
        failure_in_body = ValueError('application exception')
        with mock.patch.object(n, CLOSE, side_effect=KeyboardInterrupt) as close:
            request = m.TrackSystemTrackDataRequest._from_owner(n.IrTrackSystemResponseRequestHandle(c.addressof(backing)))
            with self.assertRaises(ValueError) as caught:
                with request as owner:
                    self.assertIs(owner, request)
                    raise failure_in_body
            self.assertIs(caught.exception, failure_in_body)
            self.assertFalse(request.is_open)
            request.__del__()
            close.assert_called_once()

    def test_finalizer_suppresses_native_exception_without_repeating_close(self):
        backing = c.c_byte()
        with mock.patch.object(n, CLOSE, side_effect=KeyboardInterrupt) as close:
            request = m.TrackSystemTrackDataRequest._from_owner(n.IrTrackSystemResponseRequestHandle(c.addressof(backing)))
            request.__del__()
            request.__del__()
            self.assertFalse(request.is_open)
            close.assert_called_once()


def release(count=1, family=SEND_FAMILY):
    return c2.release(count, family=family)


def boundary(test, op=3, target=0, *, family=PROBE_FAMILY):
    fn = probe(n._LIBRARY, 'ams_mel_test_completion_boundary',
               c.c_uint, c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
    counts = (c.c_uint64 * 4)()
    test.assertEqual(fn(family, op, target, counts), 1)
    return tuple(counts)


def reclaimed(test, count, *, family=PROBE_FAMILY):
    consumed, _, created, _ = boundary(test, 1, count, family=family)
    # Admission refusal can create and destroy preparatory owners without
    # dispatching a future. Wait for all created owners, not just the sends.
    test.assertEqual(consumed, count)
    fn = probe(n._LIBRARY, 'ams_mel_test_completion_owner', c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
    observed = c.c_uint64()
    test.assertEqual(fn(family, created, c.byref(observed)), 1)
    test.assertEqual(observed.value, created)


def poll_pending(test, request, timeout=0):
    failure(test, m.ErrorKind.TIMEOUT, lambda: request.wait(timeout), n.AMS_MEL_TIMEOUT)
    test.assertTrue(request.is_open)


def exhausted(test, submit):
    failure(test, m.ErrorKind.RESOURCE_EXHAUSTED, submit, n.AMS_MEL_RESOURCE_EXHAUSTED,
            'async request limit reached')


def track_requests(test, track, count):
    fn = probe(n._LIBRARY, 'ams_mel_test_track_requests', n.IrTrackHandle, n.SizePointer)
    pending = c.c_size_t()
    test.assertEqual(fn(track._owner, c.byref(pending)), 1)
    test.assertEqual(pending.value, count)


def assert_unloaded(test):
    with test.assertRaises(OSError), mock_library():
        test.fail('mock still loaded after native graph reclamation')


def await_producer_event(test, events, event):
    """Wait for a released mock producer's final environment-reading record.

    A released pending-response producer calls getenv() while recording its
    completion. glibc does not make getenv() safe against a concurrent
    setenv()/unsetenv(), which is what restoring os.environ performs, so a child
    must observe this record before restoring the environment or exiting
    (NATIVE-QA-001-R1). This bounded observation is not an ownership proof.
    """
    for _ in range(5000):
        if event in events():
            return
        time.sleep(0.001)
    test.fail(f'timed out waiting for {event}: {events()}')


def assert_released_producers_quiesced(test, events, barriers):
    """No released mock producer may still read the environment at restore."""
    for barrier, event in barriers:
        if barrier.exists():
            test.assertIn(event, events(), f'{barrier.name} released before environment restore')


def isolated_lifetime(test, case, events, barrier):
    scenarios = {'deferred-detach': 'track-response-detach-fail',
                 'retained-owner': 'track-detach-fail'}
    scenario = scenarios.get(case, 'track-response-pending')
    session = m.Session.open(provider(), scenario, '', max_async_requests=1)
    track = session.open_track_channel(config())
    track.enable()
    if case == 'retained-owner':
        failure(test, FAILED, track.close, n.AMS_MEL_PROVIDER_FAILED,
                'Track detach failed; provider state retained')
        test.assertFalse(track.is_open)
        test.assertTrue(track._owner.value)  # The native owner still exists.
        with mock.patch.object(n, SUBMIT) as submit:
            failure(test, INVALID, lambda: track.submit_system_track_data_response(RICH))
            submit.assert_not_called()
        track.close()  # Explicit channel-only retry; never an observer rule.
        session.close()
        assert_unloaded(test)
        return

    if case.startswith('post-send-'):
        mode = case.removeprefix('post-send-')
        text = ('facade allocation failed after provider send' if mode == 'allocation'
                else 'facade worker launch failed')
        with mock.patch.dict(os.environ, {'AMS_MEL_TEST_TRACK_RESPONSE_POST_SEND_FAILURE': mode}):
            with mock.patch.object(n, CLOSE) as close:
                failure(test, INTERNAL, lambda: track.submit_system_track_data_response(RICH),
                        n.AMS_MEL_INTERNAL_ERROR, text)
                close.assert_not_called()
        exhausted(test, lambda: track.submit_system_track_data_response(RICH))
        track_requests(test, track, 1)
        track.close()
        session.close()
        test.assertEqual(boundary(test)[0], 0)
        test.assertEqual(events().count(SENT), 1)
        test.assertTrue(set(DESTROY).isdisjoint(events()))
        with mock_library():
            pass  # RTLD_NOLOAD confirms retention, not recovery.
        barrier.touch()
        # Only the mock producer runs after the release. No facade worker exists.
        await_producer_event(test, events, 'track_response_completed')
        test.assertEqual(events().count('track_response_completed'), 1)
        test.assertEqual(boundary(test)[0], 0)  # Completed future retained, never consumed.
        test.assertTrue(set(DESTROY).isdisjoint(events()))
        return  # Permanent emergency graph; don't wait for a worker that never launched.

    request = track.submit_system_track_data_response(RICH)
    track_requests(test, track, 1)
    poll_pending(test, request, 1)
    if case == 'request-first':
        request.close()
        exhausted(test, lambda: track.submit_system_track_data_response(RICH))
        track_requests(test, track, 1)
    if case == 'session-first':
        session.close()
        poll_pending(test, request)
        track.close()
    elif case == 'gc-parents':
        refs = weakref.ref(track), weakref.ref(session)
        del track, session
        gc.collect()
        test.assertTrue(all(ref() is None for ref in refs))
    else:
        track.close()
        if request.is_open:
            poll_pending(test, request)
        session.close()
    test.assertTrue(set(DESTROY).isdisjoint(events()))
    with mock_library():
        pass
    boundary(test, 0)
    try:
        barrier.touch()
        test.assertEqual(boundary(test, 1, 1)[0], 1)
        test.assertTrue(set(DESTROY).isdisjoint(events()))
        if request.is_open:
            poll_pending(test, request)
    finally:
        boundary(test, 2)

    if case == 'deferred-detach':
        for timeout in (5000, 0):
            failure(test, FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED,
                    'deferred Track cleanup failed')
    elif request.is_open:
        value = request.wait(5000)
        test.assertEqual(value, completed())
    reclaimed(test, 1)
    test.assertEqual(events().count(SENT), 1)
    test.assertEqual(events().count('track_response_completed'), 1)
    if case == 'deferred-detach':
        test.assertEqual(events().count('channel_detach_failed'), 1)
        test.assertTrue(set(DESTROY).isdisjoint(events()))
        with mock_library():
            pass
    else:
        test.assertEqual([event for event in events() if event in DESTROY], DESTROY)
        assert_unloaded(test)
        if request.is_open:
            test.assertEqual(request.wait(), value)
    request.close()


def isolated_admission(test, events):
    with m.Session.open(provider(), 'completion-scale', '', max_async_requests=3) as session:
        with session.open_track_channel(config()) as track, track.channel_view() as view:
            track.enable()
            with ExitStack() as stack:
                submit_track = lambda: track.submit_system_track_data_response(RICH)
                first, second = (stack.enter_context(submit_track()) for _ in range(2))
                common = stack.enter_context(closing(view.send_keepalive()))
                track_requests(test, track, 3)
                for request in (first, second, common):
                    poll_pending(test, request)
                exhausted(test, submit_track)
                exhausted(test, view.send_keepalive)
                first.close()
                exhausted(test, submit_track)
                common.close()
                exhausted(test, view.send_keepalive)
                track_requests(test, track, 3)
                # Another Session sharing the same compiled library has its own permits.
                with track_for() as other, other.submit_system_track_data_response(RICH) as separate:
                    test.assertEqual(separate.wait(5000), completed())
                    exhausted(test, submit_track)
                test.assertEqual(release(2), 1)
                test.assertEqual(second.wait(5000), completed())
                reclaimed(test, 3)  # Includes the independent Session's Track completion.
                track_requests(test, track, 1)
                with submit_track() as third, submit_track() as fourth:
                    poll_pending(test, third)
                    poll_pending(test, fourth)
                    exhausted(test, submit_track)  # The closed common observer still uses a permit.
                    test.assertEqual(release(family=1), 1)
                    reclaimed(test, 1, family=1)
                    track_requests(test, track, 2)
                    with closing(view.send_keepalive()) as again:
                        poll_pending(test, again)
                        test.assertEqual(release(family=1), 1)
                        test.assertEqual(again.wait(5000), m.ReturnCompleted(m.CommandReturn.SUCCESS))
                    test.assertEqual(release(2), 1)
                    test.assertEqual(third.wait(5000), completed())
                    test.assertEqual(fourth.wait(5000), completed())
                reclaimed(test, 5)
                reclaimed(test, 2, family=1)
                track_requests(test, track, 0)
    test.assertEqual(events().count(SENT), 5)
    test.assertEqual(events().count('keepalive_sent'), 2)
    assert_unloaded(test)


def isolated_mixed(test, case, events):
    track_first = case == 'mixed-track-first'
    with ExitStack() as stack:
        session = stack.enter_context(m.Session.open(provider(), 'c2-sys-mixed', '', max_async_requests=2))
        track = stack.enter_context(session.open_track_channel(config()))
        control = stack.enter_context(session.open_control_channel(control_tests.ControlChannelTests.config()))
        track.enable()
        control.enable()
        submit_track = lambda: track.submit_system_track_data_response(RICH)
        submit_c2 = lambda: control.submit_system_track_data_response(RICH)
        track_request = stack.enter_context(submit_track())
        c2_request = stack.enter_context(submit_c2())
        track_requests(test, track, 1)
        domains = [(track, track_request, SEND_FAMILY, PROBE_FAMILY, completed(), 'track_channel_destroyed'),
                   (control, c2_request, c2.SEND_FAMILY, c2.RECLAMATION_FAMILY, c2.expected(), 'c2_channel_destroyed')]
        poll_pending(test, track_request)
        poll_pending(test, c2_request)
        exhausted(test, submit_track)
        exhausted(test, submit_c2)
        first, second = domains if track_first else domains[::-1]
        channel, request, gate, family, expected, destroyed = first
        test.assertEqual(release(family=gate), 1)
        test.assertEqual(request.wait(5000), expected)
        reclaimed(test, 1, family=family)
        channel.close()
        test.assertEqual(events().count(destroyed), 1)

        channel, request, gate, family, expected, destroyed = second
        poll_pending(test, request)
        test.assertTrue(channel.is_open)
        test.assertNotIn(destroyed, events())
        test.assertNotIn('library_unloaded', events())
        channel.close()
        session.close()
        test.assertNotIn(destroyed, events())
        with mock_library():
            pass
        test.assertEqual(release(family=gate), 1)
        test.assertEqual(request.wait(5000), expected)
        reclaimed(test, 1, family=family)
        test.assertEqual(events().count(destroyed), 1)
        assert_unloaded(test)
        test.assertEqual(track_request.wait(), completed())
        test.assertEqual(c2_request.wait(), c2.expected())
    test.assertEqual(events().count(SENT), 1)
    test.assertEqual(events().count('c2_system_track_data_response_sent'), 1)
    teardown = [event for event in events() if event in ('track_channel_destroyed', 'c2_channel_destroyed',
                                                          'library_unloaded')]
    test.assertEqual(teardown, [first[-1], second[-1], 'library_unloaded'])


def isolated_reentrant(test, events):
    with track_for('track-response-reentrant') as track, track.open_metadata(queue_capacity=4) as stream:
        with track.submit_system_track_data_response(RICH) as request:
            test.assertEqual(request.wait(5000), completed())
            event = stream.receive()
            test.assertIs(event.kind, m.TrackMetadataKind.IRST_TRACK_REPORT)
            test.assertEqual(event.payload.activity_id, 0xF1234567)
            test.assertEqual(event.payload.range_m, 123456.75)
            reclaimed(test, 1)
    names = (SENT, 'track_response_send_callback_entered', 'track_response_send_callback_returned')
    test.assertEqual([event for event in events() if event in names], list(names))
    assert_unloaded(test)


ISOLATED = ('admission', 'request-first', 'track-first', 'session-first', 'gc-parents',
            'retained-owner', 'deferred-detach', 'post-send-allocation', 'post-send-worker-launch',
            'mixed-track-first', 'mixed-c2-first', 'reentrant')


class LifetimeTests(unittest.TestCase):
    def test_isolated_lifetimes(self):
        for case in ISOLATED:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, '-W', 'error', __file__, '--child', case],
                                        capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def child(case):
    test = unittest.TestCase()
    with tempfile.TemporaryDirectory() as directory:
        log, barrier = (Path(directory) / name for name in ('lifetime.log', 'finish-response'))
        log.touch()

        def events():
            return log.read_text().splitlines()

        with mock.patch.dict(os.environ, {'AMS_MEL_TEST_LIFETIME_LOG': str(log),
                                          'AMS_MEL_TEST_TRACK_RESPONSE_BARRIER': str(barrier)}):
            if case == 'admission':
                isolated_admission(test, events)
            elif case.startswith('mixed-'):
                isolated_mixed(test, case, events)
            elif case == 'reentrant':
                isolated_reentrant(test, events)
            else:
                isolated_lifetime(test, case, events, barrier)
            assert_released_producers_quiesced(test, events, ((barrier, 'track_response_completed'),))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--child':
        child(sys.argv[2])
    else:
        unittest.main()
