"""TrackDataUpdate: compiled mock, ctypes boundary, and isolated lifetimes."""

from contextlib import ExitStack, closing
import copy
import ctypes as c
from dataclasses import FrozenInstanceError, replace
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
from ams_mel import _native as n, _track_data_update as impl
from test_ir_erase_command import IntLike, IntSubclass, failure, mock_library, probe
from test_ir_health import provider
from test_ir_image_los_quaternion import diagnostic
from test_ir_track_foundation import DESTROY, config
import test_ir_track_system_response as response
from test_ir_track_metadata import REPORT, REQUEST, MIXED


SUBMIT = 'ams_mel_ir_track_submit_update'
WAIT = 'ams_mel_ir_track_update_request_wait'
CLOSE = 'ams_mel_ir_track_update_request_close'
SENT = 'track_data_update_sent'
LONG = 'x' * 510 + '€ Track update rejected µ'
COMMAND_ID = 0xF0E1D2C3
INVALID, INTERNAL = m.ErrorKind.INVALID_ARGUMENT, m.ErrorKind.INTERNAL_ERROR
PROTOCOL, UTF8 = m.ErrorKind.PROTOCOL_INCONSISTENCY, m.ErrorKind.INVALID_UTF8
FAILED, EXCEPTION = m.ErrorKind.PROVIDER_FAILED, m.ErrorKind.PROVIDER_EXCEPTION
REJECTED = n.AMS_MEL_COMMAND_REJECTED
IDENTITIES = ('capability_uuid', 'activity_uuid', 'entity_uuid')
VECTORS = ('track_position_ecef', 'track_velocity_ecef')
COVARIANCE = ('xx', 'xy', 'xz', 'x_vx', 'x_vy', 'x_vz', 'yy', 'yz', 'y_vx', 'y_vy', 'y_vz',
              'zz', 'z_vx', 'z_vy', 'z_vz', 'vx_vx', 'vx_vy', 'vx_vz', 'vy_vy', 'vy_vz', 'vz_vz')
DOUBLE_PATHS = (
    ('time_of_validity_seconds',), ('time_of_last_update_seconds',),
    *((name, axis) for name in VECTORS for axis in ('x', 'y', 'z')),
    *(('covariance', name) for name in COVARIANCE),
    ('maneuver_probability',), ('track_quality',),
)


def identity(seed, label):
    return m.UciId(bytes(seed + i * 3 for i in range(16)), label)


RICH = m.TrackDataUpdate(
    0xF1234567, identity(0x10, 'capability-α'), identity(0x40, 'activity-β'),
    0xE2345678, identity(0x70, 'entity-€'), m.TrackStatus.PREDICT, -12345.25, 1700000000.875,
    m.Directional(-1.25, 2.5, -3.75), m.Directional(4.125, -5.25, 6.5),
    m.TrackCovariance(1.01, 2.02, 3.03, 4.04, 5.05, 6.06, 7.07, 8.08, 9.09, 10.10, 11.11,
                      12.12, 13.13, 14.14, 15.15, 16.16, 17.17, 18.18, 19.19, 20.20, 21.21),
    0.625, 12.75,
)


def track_for(suffix='rich', *, enabled=True):
    return response.track_for('track-update-' + suffix, enabled=enabled)


def completed(state=m.C2CommandState.ACCEPTED, reason=m.C2CannotComply.NOT_SET,
              text='Track update accepted µ', command_id=COMMAND_ID):
    return m.TrackDataUpdateCompleted(m.C2CommandStatus(command_id, state, reason, text))


def log_events(directory):
    log = Path(directory) / 'lifetime.log'
    log.touch()
    return log, lambda: log.read_text().splitlines()


class CompiledMockTests(unittest.TestCase):
    def test_rich_dispatch_once_no_other_send_enable_query_or_registration(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            log, events = log_events(directory)
            stack.enter_context(mock.patch.dict(os.environ, {'AMS_MEL_TEST_LIFETIME_LOG': str(log)}))
            track = stack.enter_context(track_for())
            for name in (*response.WRONG_FAMILY, *response.c2.TRACK,
                         'ams_mel_ir_track_enable', 'ams_mel_ir_track_get_capabilities',
                         'ams_mel_ir_track_metadata_open'):
                spy = stack.enter_context(mock.patch.object(n, name, side_effect=AssertionError(name)))
                stack.callback(spy.assert_not_called)
            submit, wait, close = [stack.enter_context(mock.patch.object(n, name, wraps=getattr(n, name)))
                                   for name in (SUBMIT, WAIT, CLOSE)]
            with track.submit_track_data_update(RICH) as request:
                self.assertIs(type(request), m.TrackDataUpdateRequest)
                self.assertEqual(request.wait(5000), completed())
                self.assertEqual(request.wait(), completed())
                request.close()
            request.close()
            submit.assert_called_once()
            close.assert_called_once()
            self.assertEqual(wait.call_count, 2)
            self.assertEqual(events().count(SENT), 1)
            self.assertFalse(any(name.startswith('track_') and name.endswith('_registered')
                                 for name in events()))

    def test_attached_only_and_closed_refusal(self):
        with track_for(enabled=False) as track:
            with mock.patch.object(n, SUBMIT, wraps=getattr(n, SUBMIT)) as submit, \
                    mock.patch.object(n, 'ams_mel_ir_track_enable') as enable:
                failure(self, FAILED, lambda: track.submit_track_data_update(RICH),
                        n.AMS_MEL_PROVIDER_FAILED, 'Track channel is not enabled')
                submit.assert_called_once()
                enable.assert_not_called()
            track.close()
            with mock.patch.object(n, SUBMIT) as submit:
                failure(self, INVALID, lambda: track.submit_track_data_update(RICH))
                submit.assert_not_called()

    def test_rejected_command_status_is_completed(self):
        with track_for('status-rejected') as track, track.submit_track_data_update(RICH) as request:
            self.assertEqual(request.wait(5000), completed(
                m.C2CommandState.REJECTED, m.C2CannotComply.INVALID_INPUT_PARAMETER,
                'Track update parameters rejected µ'))

    def test_full_mel_rejection_rereads_cached_utf8_byte_count(self):
        byte_count = len(LONG.encode('utf-8')) + 1
        observed = []
        real_wait = getattr(n, WAIT)

        def record(*args):
            status = real_wait(*args)
            observed.append((args[1], args[-2], c.cast(args[-1], n.SizePointer).contents.value, status))
            return status

        with track_for('reject') as track, track.submit_track_data_update(RICH) as request:
            with mock.patch.object(n, WAIT, side_effect=record):
                result = request.wait(5000)
            self.assertEqual(request.wait(), result)
        self.assertEqual(observed, [(5000, 512, byte_count, REJECTED), (0, byte_count, byte_count, REJECTED)])
        self.assertEqual(result, m.TrackDataUpdateRejected(m.MelErrorCode.INVALID_PARAMETERS, LONG))
        self.assertEqual(pickle.loads(pickle.dumps(result)), result)
        with self.assertRaises(FrozenInstanceError):
            result.description = ''

    def test_provider_failures_and_exceptions_stay_structured(self):
        for suffix, kind, status, text in (
            ('null-status', FAILED, n.AMS_MEL_PROVIDER_FAILED, 'provider returned null successful CommandStatus'),
            *((suffix, FAILED, n.AMS_MEL_PROVIDER_FAILED, 'provider returned malformed Track CommandStatus')
              for suffix in ('bad-state', 'bad-reason', 'bad-description')),
            ('unknown-error', FAILED, n.AMS_MEL_PROVIDER_FAILED, 'provider returned unknown MEL error code'),
            ('future-throw', EXCEPTION, n.AMS_MEL_PROVIDER_EXCEPTION, 'mock Track update future exception'),
        ):
            with self.subTest(suffix=suffix), track_for(suffix) as track:
                with track.submit_track_data_update(RICH) as request:
                    for timeout in (5000, 0):
                        failure(self, kind, lambda: request.wait(timeout), status, text)
        with track_for('send-throw') as track, mock.patch.object(n, SUBMIT, wraps=getattr(n, SUBMIT)) as submit:
            failure(self, EXCEPTION, lambda: track.submit_track_data_update(RICH),
                    n.AMS_MEL_PROVIDER_EXCEPTION, 'mock Track update send exception')
            submit.assert_called_once()

    def test_unique_owner_immutable_values_and_executable_documentation(self):
        with self.assertRaises(TypeError):
            m.TrackDataUpdateRequest()
        with track_for() as track, track.submit_track_data_update(RICH) as request:
            for operation in (copy.copy, copy.deepcopy, pickle.dumps):
                with self.assertRaises(TypeError):
                    operation(request)
            result = request.wait(5000)
        for value, name in ((RICH, 'track_id'), (RICH.covariance, 'xz'), (result, 'status')):
            with self.assertRaises(FrozenInstanceError):
                setattr(value, name, None)
            self.assertEqual(pickle.loads(pickle.dumps(value)), value)
        document = Path(__file__).resolve().parents[2] / 'docs/py-mel-030-track-data-update.md'
        example = document.read_text().split('```python\n', 1)[1].split('```', 1)[0]
        with mock.patch.dict(os.environ, {'AMS_MEL_TEST_MOCK_PROVIDER': str(provider())}):
            exec(compile(example, str(document), 'exec'), {})


def read_field(record, path):
    for name in path:
        record = getattr(record, name)
    return record


def assert_record(test, raw, update):
    for name in ('platform_id', 'track_id', 'track_status'):
        test.assertEqual(getattr(raw, name), getattr(update, name), name)
    for name in IDENTITIES:
        actual, expected = getattr(raw, name), getattr(update, name)
        label = actual.descriptive_label
        encoded = expected.descriptive_label.encode('utf-8')
        test.assertEqual(bytes(actual.uuid), expected.uuid, name)
        test.assertEqual(label.size, len(encoded), name)
        test.assertEqual(c.string_at(label.data, label.size + 1), encoded + b'\0', name)
    for path in DOUBLE_PATHS:
        actual, expected = read_field(raw, path), read_field(update, path)
        if math.isnan(expected):
            test.assertTrue(math.isnan(actual), path)
        else:
            test.assertEqual(actual, expected, path)
            test.assertEqual(math.copysign(1.0, actual), math.copysign(1.0, expected), path)


class HostileInputTests(unittest.TestCase):
    def test_actual_submission_records_all_statuses_ids_and_ieee_slots(self):
        self.assertEqual(len(DOUBLE_PATHS), 31)
        self.assertEqual(list(m.TrackStatus.__members__), ['CREATE', 'UPDATE', 'PREDICT', 'DELETE'])
        self.assertEqual(list(map(int, m.TrackStatus)), [0, 1, 2, 3])
        base = replace(RICH, capability_uuid=identity(0x10, ''))
        variants = [RICH]
        variants.extend(replace(base, track_status=status, platform_id=platform, track_id=track)
                        for status in m.TrackStatus
                        for platform, track in ((0, 0xFFFFFFFF), (0xFFFFFFFF, 0)))
        for number in (-0.0, 0.0, math.ulp(0.0), -math.ulp(0.0), math.inf, -math.inf, math.nan):
            variants.append(replace(base, time_of_validity_seconds=number, time_of_last_update_seconds=number,
                                    track_position_ecef=m.Directional(number, number, number),
                                    track_velocity_ecef=m.Directional(number, number, number),
                                    covariance=m.TrackCovariance(*([number] * 21)),
                                    maneuver_probability=number, track_quality=number))
        real_submit = getattr(n, SUBMIT)
        with track_for('any') as track:
            for index, update in enumerate(variants):
                def capture(*args):
                    assert_record(self, c.cast(args[1], c.POINTER(n.IrTrackDataUpdateV1)).contents, update)
                    return real_submit(*args)

                with self.subTest(index=index), mock.patch.object(n, SUBMIT, side_effect=capture) as submit:
                    with track.submit_track_data_update(update) as request:
                        self.assertEqual(request.wait(5000), completed())
                    submit.assert_called_once()

    def test_invalid_inputs_rejected_at_construction_and_before_submit(self):
        forged = int.__new__(m.TrackStatus, 2)
        forged._value_ = 2
        forged._name_ = 'PREDICT'
        cases = [(name, bad) for name in ('platform_id', 'track_id')
                 for bad in (True, -1, 1 << 32, 0.0, IntSubclass(1), IntLike())]
        cases += [('track_status', bad) for bad in (0, 2, 4, True, m.C2CommandState.ACCEPTED, forged)]
        cases += [(name, None) for name in (*IDENTITIES, *VECTORS, 'covariance')]
        cases += [('time_of_validity_seconds', 10**400), ('track_quality', Decimal('1e10000')),
                  ('track_velocity_ecef', m.Directional(1.0, True, 3.0))]
        with track_for('any') as track, mock.patch.object(n, SUBMIT) as submit:
            for name, bad in cases:
                with self.subTest(name=name, bad_type=type(bad)):
                    failure(self, INVALID, lambda: replace(RICH, **{name: bad}))
                    value = replace(RICH)
                    object.__setattr__(value, name, bad)
                    failure(self, INVALID, lambda: track.submit_track_data_update(value))
            failure(self, INVALID, lambda: track.submit_track_data_update(object()))
            failure(self, INVALID, lambda: track.submit_track_data_update(object.__new__(m.TrackDataUpdate)))
            with self.assertRaises(TypeError):
                m.TrackDataUpdate()
            submit.assert_not_called()

    def test_nested_values_checked_including_primitive_subclass_bypass(self):
        class FakeBytes(bytes):
            def __len__(self):
                return 16

            def __bytes__(self):
                return bytes(16)

        class FakeText(str):
            def __contains__(self, item):
                return False

            def __str__(self):
                return 'forged'

            def encode(self, *args, **kwargs):
                return b'forged'

        def malformed(field, value):
            result = identity(1, 'label')
            object.__setattr__(result, field, value)
            return result

        bad = [malformed('uuid', v) for v in (b'', bytes(17), FakeBytes(b'short'), bytearray(16))]
        bad += [malformed('descriptive_label', v)
                for v in ('embedded\0nul', '\ud800', FakeText('\0'), FakeText('\ud800'), b'label')]
        bad.append(object.__new__(m.UciId))
        with track_for('any') as track, mock.patch.object(n, SUBMIT) as submit:
            for name in IDENTITIES:
                for index, malformed_id in enumerate(bad):
                    with self.subTest(name=name, index=index):
                        failure(self, INVALID, lambda: replace(RICH, **{name: malformed_id}))
                        update = replace(RICH)
                        object.__setattr__(update, name, malformed_id)
                        failure(self, INVALID, lambda: track.submit_track_data_update(update))
            value = replace(RICH)
            object.__delattr__(value.track_position_ecef, 'z')
            failure(self, INVALID, lambda: track.submit_track_data_update(value))
            object.__setattr__(value, 'track_position_ecef', RICH.track_position_ecef)
            object.__setattr__(value.covariance, 'vz_vz', 10**400)
            failure(self, INVALID, lambda: track.submit_track_data_update(value))
            failure(self, INVALID, lambda: replace(RICH.covariance, vz_vz=10**400))
            submit.assert_not_called()
        # Valid subclasses are canonicalized by content, not their override hooks.
        cap = m.UciId(FakeBytes(RICH.capability_uuid.uuid), FakeText('capability-α'))
        update = replace(RICH, capability_uuid=cap)
        self.assertEqual(update, RICH)
        self.assertIs(type(update.capability_uuid.uuid), bytes)
        self.assertIs(type(update.capability_uuid.descriptive_label), str)
        with track_for() as track, track.submit_track_data_update(update) as request:
            self.assertEqual(request.wait(5000), completed())

    def test_captured_record_survives_mutation_during_conversion_and_encoding(self):
        update = replace(RICH)

        class MutatingFloat(float):
            def __float__(self):
                object.__setattr__(update.capability_uuid, 'descriptive_label', 'unvalidated\0')
                object.__setattr__(update.track_position_ecef, 'x', 'unvalidated')
                object.__setattr__(update.covariance, 'xx', 'unvalidated')
                object.__setattr__(update, 'track_status', 99)
                return -12345.25

        object.__setattr__(update, 'time_of_validity_seconds', MutatingFloat(-12345.25))
        raw_type = n.IrTrackDataUpdateV1
        real_submit = getattr(n, SUBMIT)

        def allocate(**kwargs):
            object.__setattr__(update.activity_uuid, 'uuid', bytes(15))
            object.__setattr__(update.track_velocity_ecef, 'z', 999.0)
            object.__setattr__(update, 'time_of_last_update_seconds', 'unvalidated')
            return raw_type(**kwargs)

        def capture(*args):
            assert_record(self, c.cast(args[1], c.POINTER(raw_type)).contents, RICH)
            return real_submit(*args)

        with track_for() as track, mock.patch.object(n, 'IrTrackDataUpdateV1', side_effect=allocate), \
                mock.patch.object(n, SUBMIT, side_effect=capture) as submit:
            with track.submit_track_data_update(update) as request:
                self.assertEqual(request.wait(5000), completed())
            submit.assert_called_once()

    def test_parent_rechecked_after_numeric_conversion_and_preparation(self):
        for mode in ('conversion', 'diagnostic'):
            with self.subTest(mode=mode), track_for() as track, mock.patch.object(n, SUBMIT) as submit:
                class ClosingFloat(float):
                    def __float__(self):
                        track.close()
                        return 0.625

                update = replace(RICH)
                if mode == 'conversion':
                    object.__setattr__(update, 'maneuver_probability', ClosingFloat(0.625))
                    failure(self, INVALID, lambda: track.submit_track_data_update(update))
                else:
                    allocate = c.create_string_buffer

                    def close_during_preparation(*args):
                        if args == (4096,) and track.is_open:
                            with mock.patch.object(c, 'create_string_buffer', allocate):
                                track.close()
                        return allocate(*args)

                    with mock.patch.object(c, 'create_string_buffer', side_effect=close_during_preparation):
                        failure(self, INVALID, lambda: track.submit_track_data_update(update))
                self.assertFalse(track.is_open)
                submit.assert_not_called()

    def test_pre_submit_allocation_failure_and_missing_owner(self):
        with track_for() as track:
            for module, allocator in ((c, 'create_string_buffer'), (n, 'IrTrackDataUpdateV1'),
                                      (n, 'IrTrackUpdateRequestHandle')):
                with mock.patch.object(module, allocator, side_effect=MemoryError), mock.patch.object(n, SUBMIT) as submit:
                    failure(self, INTERNAL, lambda: track.submit_track_data_update(RICH))
                    submit.assert_not_called()

            def no_owner(*args):
                diagnostic(*args[-3:])
                return n.AMS_MEL_OK

            with mock.patch.object(n, SUBMIT, side_effect=no_owner) as submit, mock.patch.object(n, CLOSE) as close:
                failure(self, PROTOCOL, lambda: track.submit_track_data_update(RICH))
                submit.assert_called_once()
                close.assert_not_called()

    def test_unexpected_owner_released_once_without_masking_failure(self):
        backing = c.c_byte()

        def publish(*args):
            args[2].contents.value = c.addressof(backing)
            diagnostic(*args[-3:], b'failed submit')
            return n.AMS_MEL_PROVIDER_FAILED

        with track_for() as track, mock.patch.object(n, SUBMIT, side_effect=publish) as submit, \
                mock.patch.object(n, CLOSE, side_effect=KeyboardInterrupt) as close:
            failure(self, FAILED, lambda: track.submit_track_data_update(RICH),
                    n.AMS_MEL_PROVIDER_FAILED, 'failed submit')
            gc.collect()
            submit.assert_called_once()
            close.assert_called_once()


def wait_reply(args, *, status=n.AMS_MEL_OK, payload=b'\0', required=None,
               code=n.AMS_MEL_ERROR_NONE, state=2, reason=0, view=None):
    _, _, output, buffer, capacity, size = args
    result = c.cast(output, c.POINTER(n.IrTrackUpdateResultV1)).contents
    result.error_code = code
    result.status.command_id = 888
    result.status.state, result.status.reason_id = state, reason
    if view is not None:
        result.status.reason_description = view
    c.memmove(buffer, payload, min(len(payload), capacity))
    c.cast(size, n.SizePointer).contents.value = len(payload) if required is None else required
    return status


class HostileWaitTests(unittest.TestCase):
    def test_all_state_reason_alternatives_and_owned_text(self):
        text = 'α' * 900 + '€ µ'
        backing = c.create_string_buffer(text.encode('utf-8'))
        view = n.StringViewV1(c.cast(backing, n.CharPointer), c.sizeof(backing) - 1)
        self.assertEqual((len(m.C2CommandState), len(m.C2CannotComply)), (5, 47))
        cases = [(state, m.C2CannotComply.NOT_SET) for state in m.C2CommandState]
        cases.extend((m.C2CommandState.ACCEPTED, reason) for reason in m.C2CannotComply)
        with track_for() as track, track.submit_track_data_update(RICH) as request:
            for state, reason in cases:
                with mock.patch.object(n, WAIT, side_effect=lambda *args: wait_reply(args, state=state, reason=reason)):
                    self.assertEqual(request.wait(), completed(state, reason, '', 888))
            with mock.patch.object(n, WAIT, side_effect=lambda *args: wait_reply(args, view=view)):
                owned = request.wait()
        c.memset(backing, 0, c.sizeof(backing))
        self.assertEqual(owned, completed(text=text, command_id=888))

    def test_success_requires_empty_diagnostic_and_valid_status_metadata(self):
        embedded, invalid = c.create_string_buffer(b'a\0b'), c.create_string_buffer(b'\xff')
        cases = (
            (PROTOCOL, dict(state=5)), (PROTOCOL, dict(reason=47)),
            (PROTOCOL, dict(required=0)), (PROTOCOL, dict(required=sys.maxsize + 1)),
            (PROTOCOL, dict(required=1, payload=b'')), (PROTOCOL, dict(payload=b'x\0')),
            (PROTOCOL, dict(code=n.AMS_MEL_ERROR_INVALID_PARAMETERS)),
            (PROTOCOL, dict(view=n.StringViewV1(None, 1))),
            (PROTOCOL, dict(view=n.StringViewV1(c.cast(embedded, n.CharPointer), sys.maxsize + 1))),
            (PROTOCOL, dict(view=n.StringViewV1(c.cast(embedded, n.CharPointer), 3))),
            (UTF8, dict(view=n.StringViewV1(c.cast(invalid, n.CharPointer), 1))),
        )
        with track_for() as track, track.submit_track_data_update(RICH) as request:
            for kind, kwargs in cases:
                with self.subTest(kwargs=kwargs), mock.patch.object(n, WAIT, side_effect=lambda *a: wait_reply(a, **kwargs)):
                    failure(self, kind, request.wait)
                    self.assertTrue(request.is_open)

    def test_unknown_error_code_and_inactive_fields(self):
        payload = LONG.encode('utf-8') + b'\0'
        poison = n.StringViewV1(None, 99)  # Invalid metadata; not dereferenced.
        with track_for() as track, track.submit_track_data_update(RICH) as request:
            def reply(*args):
                return wait_reply(args, status=REJECTED, payload=payload, code=0xF1234567,
                                  state=99, reason=99, view=poison)

            with mock.patch.object(n, WAIT, side_effect=reply) as wait, \
                    mock.patch.object(impl, '_copy_command_status') as status:
                result = request.wait(71)
                self.assertEqual(int(result.code), 0xF1234567)
                self.assertEqual(result.code.name, 'UNKNOWN_0xF1234567')
                self.assertEqual(result.description, LONG)
                self.assertEqual([call.args[1] for call in wait.call_args_list], [71, 0])
                status.assert_not_called()

            def failed(*args):
                # No active fields, even if their values differ on reread.
                return wait_reply(args, status=n.AMS_MEL_PROVIDER_FAILED, payload=payload,
                                  code=args[1], state=99, reason=99, view=poison)

            with mock.patch.object(n, WAIT, side_effect=failed) as wait, \
                    mock.patch.object(impl, '_copy_command_status') as status:
                failure(self, FAILED, lambda: request.wait(71), n.AMS_MEL_PROVIDER_FAILED, LONG)
                self.assertEqual([call.args[1] for call in wait.call_args_list], [71, 0])
                status.assert_not_called()

    def test_malformed_diagnostics_and_cache_inconsistency(self):
        payload = LONG.encode('utf-8') + b'\0'
        first = dict(status=REJECTED, payload=payload, code=n.AMS_MEL_ERROR_INVALID_PARAMETERS)
        with track_for() as track, track.submit_track_data_update(RICH) as request:
            for kind, text in ((UTF8, b'\xff\0'), (PROTOCOL, b'x\0y\0'), (PROTOCOL, b'missing NUL')):
                with mock.patch.object(n, WAIT, side_effect=lambda *a: wait_reply(a, status=REJECTED, payload=text)):
                    failure(self, kind, request.wait)
            for changed in (dict(status=n.AMS_MEL_PROVIDER_FAILED), dict(required=len(payload) - 1), dict(code=99)):
                reads = iter((first, first | changed))
                with mock.patch.object(n, WAIT, side_effect=lambda *a: wait_reply(a, **next(reads))) as wait:
                    failure(self, PROTOCOL, lambda: request.wait(23))
                    self.assertEqual([call.args[1] for call in wait.call_args_list], [23, 0])

    def test_finite_timeout_never_rereads_or_resends(self):
        with track_for() as track, track.submit_track_data_update(RICH) as request:
            def timeout(*args):
                return wait_reply(args, status=n.AMS_MEL_TIMEOUT, required=900, state=99)

            with mock.patch.object(n, WAIT, side_effect=timeout) as wait, mock.patch.object(n, SUBMIT) as submit:
                for invalid in (True, -1, 1 << 32, IntSubclass(1), IntLike(), 2.0):
                    failure(self, INVALID, lambda: request.wait(invalid))
                wait.assert_not_called()
                for interval in (0, 1, 0xFFFFFFFF):
                    response.poll_pending(self, request, interval)
                self.assertEqual([call.args[1] for call in wait.call_args_list], [0, 1, 0xFFFFFFFF])
                submit.assert_not_called()
            self.assertEqual(request.wait(5000), completed())

    def test_result_allocation_failures_leave_native_cache_available(self):
        with track_for() as track, track.submit_track_data_update(RICH) as request:
            with mock.patch.object(impl, '_copy_command_status', side_effect=MemoryError):
                failure(self, INTERNAL, lambda: request.wait(5000))
            self.assertTrue(request.is_open)
            self.assertEqual(request.wait(5000), completed())
        with track_for('reject') as track, track.submit_track_data_update(RICH) as request:
            allocate = c.create_string_buffer

            def allocate_first_only(size):
                if size > 512:
                    raise MemoryError
                return allocate(size)

            with mock.patch.object(c, 'create_string_buffer', side_effect=allocate_first_only):
                failure(self, INTERNAL, lambda: request.wait(5000))
            self.assertEqual(request.wait(), m.TrackDataUpdateRejected(m.MelErrorCode.INVALID_PARAMETERS, LONG))


class HostileCloseTests(unittest.TestCase):
    def test_pre_invocation_close_preparation_failure_is_retryable(self):
        with track_for() as track, mock.patch.object(n, CLOSE, wraps=getattr(n, CLOSE)) as close:
            with track.submit_track_data_update(RICH) as request:
                with mock.patch.object(c, 'create_string_buffer', side_effect=MemoryError):
                    with self.assertRaises(MemoryError):
                        request.close()
                self.assertTrue(request.is_open)
                close.assert_not_called()
                request.close()
                request.close()
            self.assertFalse(request.is_open)
            close.assert_called_once()

    def test_uncertain_consumption_disarms_even_if_native_left_the_handle(self):
        backing = c.c_byte()
        for mode in ('unconsumed-success', 'retained-status', 'consumed-exception'):
            original = RuntimeError('Close interrupted after consumption')

            def reply(owner, buffer, capacity, required):
                self.assertEqual(owner.contents.value, c.addressof(backing))
                if mode == 'consumed-exception':
                    owner.contents.value = None
                    raise original
                if mode == 'retained-status':
                    diagnostic(buffer, capacity, required, b'Track detach failed; provider state retained')
                    return n.AMS_MEL_PROVIDER_FAILED
                diagnostic(buffer, capacity, required)
                return n.AMS_MEL_OK

            with self.subTest(mode=mode), mock.patch.object(n, CLOSE, side_effect=reply) as close:
                request = m.TrackDataUpdateRequest._from_owner(n.IrTrackUpdateRequestHandle(c.addressof(backing)))
                with self.assertRaises((m.MelError, RuntimeError)) as first:
                    request.close()
                self.assertFalse(request.is_open)
                for operation in (request.close, request.wait):
                    with self.assertRaises(type(first.exception)) as again:
                        operation()
                    self.assertIs(again.exception, first.exception)
                if mode == 'consumed-exception':
                    self.assertIs(first.exception, original)
                else:
                    self.assertIs(first.exception.kind, PROTOCOL if mode == 'unconsumed-success' else FAILED)
                request.__del__()
                close.assert_called_once()

    def test_context_precedence_and_nonraising_finalizer(self):
        backing = c.c_byte()
        for use_context in (False, True):
            with self.subTest(use_context=use_context), mock.patch.object(n, CLOSE, side_effect=KeyboardInterrupt) as close:
                request = m.TrackDataUpdateRequest._from_owner(n.IrTrackUpdateRequestHandle(c.addressof(backing)))
                if use_context:
                    primary = ValueError('body exception')
                    with self.assertRaises(ValueError) as error:
                        with request as owner:
                            self.assertIs(owner, request)
                            raise primary
                    self.assertIs(error.exception, primary)
                request.__del__()
                request.__del__()
                self.assertFalse(request.is_open)
                close.assert_called_once()


def assert_not_torn_down(test, events):
    test.assertTrue(set((*DESTROY, 'track_disabled')).isdisjoint(events()))
    with mock_library():
        pass  # RTLD_NOLOAD confirms the provider is still resident.


def assert_torn_down(test, events):
    test.assertEqual([name for name in events() if name in DESTROY], DESTROY)
    test.assertEqual(events().count('track_disabled'), 1)
    response.assert_unloaded(test)


def partially_reclaimed(test, completed_count, pending_count):
    consumed, _, created, _ = response.boundary(test, 1, completed_count)
    test.assertEqual(consumed, completed_count)
    owner = probe(n._LIBRARY, 'ams_mel_test_completion_owner', c.c_uint, c.c_uint64, c.POINTER(c.c_uint64))
    observed = c.c_uint64()
    target = created - pending_count
    test.assertGreaterEqual(target, completed_count)
    test.assertEqual(owner(5, target, c.byref(observed)), 1)
    test.assertEqual(observed.value, target)


def isolated_lifetime(test, case, events, barrier):
    scenario = {'deferred-detach': 'track-update-detach-fail',
                'retained-owner': 'track-detach-fail'}.get(case, 'track-update-pending')
    session = m.Session.open(provider(), scenario, '', max_async_requests=1)
    track = session.open_track_channel(config())
    track.enable()
    if case == 'retained-owner':
        failure(test, FAILED, track.close, n.AMS_MEL_PROVIDER_FAILED,
                'Track detach failed; provider state retained')
        test.assertFalse(track.is_open)
        test.assertTrue(track._owner.value)
        with mock.patch.object(n, SUBMIT) as submit:
            failure(test, INVALID, lambda: track.submit_track_data_update(RICH))
            submit.assert_not_called()
        track.close()
        session.close()
        response.assert_unloaded(test)
        return

    if case.startswith('post-send-'):
        mode = case.removeprefix('post-send-')
        text = ('facade allocation failed after provider send' if mode == 'allocation'
                else 'facade worker launch failed')
        with mock.patch.dict(os.environ, {'AMS_MEL_TEST_TRACK_UPDATE_POST_SEND_FAILURE': mode}):
            with mock.patch.object(n, CLOSE) as close:
                failure(test, INTERNAL, lambda: track.submit_track_data_update(RICH),
                        n.AMS_MEL_INTERNAL_ERROR, text)
                close.assert_not_called()  # No public request owner was published.
        response.exhausted(test, lambda: track.submit_track_data_update(RICH))
        response.track_requests(test, track, 1)
        track.close()
        session.close()
        test.assertEqual(response.boundary(test)[0], 0)
        test.assertEqual(events().count(SENT), 1)
        assert_not_torn_down(test, events)
        barrier.touch()
        # Only the mock producer runs after the release. It reads the environment.
        response.await_producer_event(test, events, 'track_update_completed')
        test.assertEqual(events().count('track_update_completed'), 1)
        test.assertEqual(response.boundary(test)[0], 0)  # Completed future retained, never consumed.
        assert_not_torn_down(test, events)
        return  # Permanent emergency graph; no worker exists to reclaim it.

    request = track.submit_track_data_update(RICH)
    response.track_requests(test, track, 1)
    response.poll_pending(test, request, 1)
    if case == 'request-first':
        request.close()
        response.exhausted(test, lambda: track.submit_track_data_update(RICH))
        response.track_requests(test, track, 1)
    if case == 'session-first':
        session.close()
        response.poll_pending(test, request)
        track.close()
    elif case == 'gc-parents':
        parents = weakref.ref(track), weakref.ref(session)
        del track, session
        gc.collect()
        test.assertTrue(all(parent() is None for parent in parents))
    else:
        track.close()
        session.close()
    assert_not_torn_down(test, events)

    response.boundary(test, 0)  # Hold after future.get(), before release of the Track claim.
    try:
        barrier.touch()
        test.assertEqual(response.boundary(test, 1, 1)[0], 1)
        assert_not_torn_down(test, events)
        if request.is_open:
            response.poll_pending(test, request)
    finally:
        response.boundary(test, 2)

    if case == 'deferred-detach':
        for timeout in (5000, 0):
            failure(test, FAILED, lambda: request.wait(timeout), n.AMS_MEL_PROVIDER_FAILED,
                    'deferred Track cleanup failed')
    elif request.is_open:
        test.assertEqual(request.wait(5000), completed())
    response.reclaimed(test, 1)
    test.assertEqual(events().count(SENT), 1)
    test.assertEqual(events().count('track_update_completed'), 1)
    if case == 'deferred-detach':
        test.assertEqual(events().count('channel_detach_failed'), 1)
        test.assertTrue(set(DESTROY).isdisjoint(events()))
        with mock_library():
            pass  # This permanent graph may already have disabled the channel.
    else:
        assert_torn_down(test, events)
        if request.is_open:
            test.assertEqual(request.wait(), completed())
    request.close()


def isolated_mixed(test, case, events, update_barrier, response_barrier):
    with m.Session.open(provider(), 'track-mixed-requests', '', max_async_requests=2) as session:
        with session.open_track_channel(config()) as track, track.channel_view() as view:
            track.enable()
            submit_update = lambda: track.submit_track_data_update(RICH)
            submit_response = lambda: track.submit_system_track_data_response(response.RICH)
            with submit_update() as update, submit_response() as reply, track.open_metadata() as stream:
                test.assertIs(type(update), m.TrackDataUpdateRequest)
                test.assertIs(type(reply), m.TrackSystemTrackDataRequest)
                response.poll_pending(test, update)
                response.poll_pending(test, reply)
                response.track_requests(test, track, 2)
                for submit in (submit_update, submit_response, view.send_keepalive):
                    response.exhausted(test, submit)
                test.assertEqual(stream.counters(), m.TrackMetadataCounters(2, 0, 0))
                test.assertEqual(stream.receive(), REQUEST)
                response.track_requests(test, track, 2)
                test.assertEqual(events().count(SENT), 1)
                test.assertEqual(events().count(response.SENT), 1)  # Inbound Request caused no send.
                if case == 'mixed-metadata-close':
                    test.assertEqual(stream.receive(), REPORT)
                    stream.close()
                    response.poll_pending(test, update)
                    response.poll_pending(test, reply)
                    response.track_requests(test, track, 2)

                orders = ((update, update_barrier, completed()), (reply, response_barrier, response.completed()))
                if case == 'mixed-response-first':
                    orders = orders[::-1]
                (first, release_first, expected_first), (second, release_second, expected_second) = orders
                track.close()
                session.close()
                assert_not_torn_down(test, events)
                # Only one provider promise is released. Verify worker reclamation
                # separately from observing its cached typed result.
                release_first.touch()
                test.assertEqual(first.wait(5000), expected_first)
                partially_reclaimed(test, 1, 1)
                response.poll_pending(test, second)
                assert_not_torn_down(test, events)
                if stream.is_open:
                    test.assertEqual(stream.receive(), REPORT)  # Neither Wait consumed the FIFO.
                    stream.close()
                response.poll_pending(test, second)
                release_second.touch()
                test.assertEqual(second.wait(5000), expected_second)
                response.reclaimed(test, 2)
                assert_torn_down(test, events)
                test.assertEqual(first.wait(), expected_first)
                test.assertEqual(second.wait(), expected_second)
    test.assertEqual(events().count(SENT), 1)
    test.assertEqual(events().count(response.SENT), 1)
    test.assertEqual(events().count('track_update_completed'), 1)
    test.assertEqual(events().count('track_response_completed'), 1)
    test.assertNotIn('keepalive_sent', events())


def isolated_common_admission(test, events):
    with m.Session.open(provider(), 'completion-scale', '', max_async_requests=3) as session:
        with session.open_track_channel(config()) as track, track.channel_view() as view:
            track.enable()
            submit_update = lambda: track.submit_track_data_update(RICH)
            submit_response = lambda: track.submit_system_track_data_response(response.RICH)
            with submit_update() as update, submit_response() as reply, closing(view.send_keepalive()) as common:
                for request in (update, reply, common):
                    response.poll_pending(test, request)
                response.track_requests(test, track, 3)
                for submit in (submit_update, submit_response, view.send_keepalive):
                    response.exhausted(test, submit)
                # A second Session has its own admission, despite sharing the DSO.
                with track_for() as other, other.submit_track_data_update(RICH) as separate:
                    test.assertEqual(separate.wait(5000), completed())
                    partially_reclaimed(test, 1, 2)
                    response.exhausted(test, submit_update)
                test.assertEqual(events().count('track_channel_destroyed'), 1)
                test.assertNotIn('library_unloaded', events())
                common.close()
                response.exhausted(test, submit_response)
                response.track_requests(test, track, 3)
                track.close()
                session.close()
                test.assertEqual(response.release(2), 1)  # Shared release gate 5, not an operation selector.
                test.assertEqual(update.wait(5000), completed())
                test.assertEqual(reply.wait(5000), response.completed())
                response.reclaimed(test, 3)
                test.assertEqual(events().count('track_channel_destroyed'), 1)
                test.assertNotIn('library_unloaded', events())
                test.assertEqual(response.release(family=1), 1)
                response.reclaimed(test, 1, family=1)
                response.assert_unloaded(test)
    test.assertEqual(events().count('track_channel_destroyed'), 2)
    test.assertEqual(events().count('library_unloaded'), 1)
    test.assertEqual(events().count(SENT), 2)
    test.assertEqual(events().count(response.SENT), 1)
    test.assertEqual(events().count('keepalive_sent'), 1)


def isolated_reentrant(test, events):
    with track_for('reentrant') as track, track.open_metadata() as stream:
        response.boundary(test, 0)
        try:
            with track.submit_track_data_update(RICH) as request:
                test.assertEqual(response.boundary(test, 1, 1)[0], 1)
                response.poll_pending(test, request)
                test.assertEqual(stream.receive(), REPORT)
                response.poll_pending(test, request)
                response.boundary(test, 2)
                test.assertEqual(request.wait(5000), completed())
        finally:
            response.boundary(test, 2)
        response.reclaimed(test, 1)
    names = (SENT, 'track_update_send_callback_entered', 'track_update_send_callback_returned')
    test.assertEqual([name for name in events() if name in names], list(names))
    assert_torn_down(test, events)


ISOLATED = ('request-first', 'track-first', 'session-first', 'gc-parents', 'retained-owner',
            'deferred-detach', 'post-send-allocation', 'post-send-worker-launch',
            'mixed-update-first', 'mixed-response-first', 'mixed-metadata-close', 'common-admission', 'reentrant')


class LifetimeTests(unittest.TestCase):
    def test_isolated_lifetimes(self):
        for case in ISOLATED:
            with self.subTest(case=case):
                result = subprocess.run([sys.executable, '-W', 'error', __file__, '--child', case],
                                        capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_four_family_metadata_fifo_is_unchanged(self):
        with response.track_for('track-preproc-mixed') as track, track.open_metadata(4) as stream:
            self.assertEqual(tuple(stream.receive() for _ in range(4)), MIXED)
            self.assertEqual(stream.counters(), m.TrackMetadataCounters(4, 0, 0))


def child(case):
    test = unittest.TestCase()
    with tempfile.TemporaryDirectory() as directory:
        log, events = log_events(directory)
        update, reply = (Path(directory) / name for name in ('finish-update', 'finish-response'))
        with mock.patch.dict(os.environ, {'AMS_MEL_TEST_LIFETIME_LOG': str(log),
                                          'AMS_MEL_TEST_TRACK_UPDATE_BARRIER': str(update),
                                          'AMS_MEL_TEST_TRACK_RESPONSE_BARRIER': str(reply)}):
            try:
                if case.startswith('mixed-'):
                    isolated_mixed(test, case, events, update, reply)
                elif case == 'common-admission':
                    isolated_common_admission(test, events)
                elif case == 'reentrant':
                    isolated_reentrant(test, events)
                else:
                    isolated_lifetime(test, case, events, update)
                response.assert_released_producers_quiesced(
                    test, events, ((update, 'track_update_completed'), (reply, 'track_response_completed')))
            except BaseException:
                # Preserve the assertion and log even if a producer is blocked.
                # On failure the isolated process can exit without promising cleanup.
                import traceback

                traceback.print_exc()
                print(events(), file=sys.stderr, flush=True)
                os._exit(1)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--child':
        child(sys.argv[2])
    else:
        unittest.main()
