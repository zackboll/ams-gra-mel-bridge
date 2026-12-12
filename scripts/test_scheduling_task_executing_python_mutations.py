#!/usr/bin/env python3
"""PY-MEL-033: Python TaskExecutingRep mutants must each fail a named test.

Each mutant is applied to an isolated temporary copy of ``python/``; the
checkout is never modified. Requires the test facade built by
``make test-native`` (AMS_MEL_NATIVE_LIB / AMS_MEL_TEST_PROVIDER_DIR default to
``native/build-tests``). An unmutated baseline must pass first, and each
mutant must import cleanly and then fail the named test (an import failure
never counts as detection). Checkout source digests are verified afterwards.
"""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODULE = "ams_mel/_scheduling_task_executing.py"
TEST = "test_ir_scheduling_task_executing"

# (name, relative file, original text, mutated text, detecting tests)
MUTATIONS = [
    ("swap activity and previous activity", MODULE,
     "int(raw.command_id), int(raw.activity_id), int(raw.request_id),",
     "int(raw.command_id), int(raw.previous_activity_id), int(raw.request_id),",
     ["ReceptionTests.test_every_field_and_enum_copied_without_borrowed_storage"]),
    ("swap request and previous request", MODULE,
     "int(raw.previous_activity_id), int(raw.previous_request_id),",
     "int(raw.previous_activity_id), int(raw.request_id),",
     ["ReceptionTests.test_sync_registration_values_fifo_and_release_before_publication"]),
    ("swap current and previous task", MODULE,
     '_enum_from_raw(TaskKind, int(raw.task), "task"),',
     '_enum_from_raw(TaskKind, int(raw.previous_task), "task"),',
     ["ReceptionTests.test_every_field_and_enum_copied_without_borrowed_storage"]),
    ("duration truncated to 32 bits", MODULE,
     "int(raw.estimated_duration_ns), int(raw.track_id),",
     "ctypes.c_int32(raw.estimated_duration_ns).value, int(raw.track_id),",
     ["ReceptionTests.test_sync_registration_values_fifo_and_release_before_publication"]),
    ("duration converted to microseconds", MODULE,
     "int(raw.estimated_duration_ns), int(raw.track_id),",
     "int(raw.estimated_duration_ns) // 1000, int(raw.track_id),",
     ["ReceptionTests.test_sync_registration_values_fifo_and_release_before_publication"]),
    ("track id sign lost", MODULE,
     "int(raw.estimated_duration_ns), int(raw.track_id),",
     "int(raw.estimated_duration_ns), int(raw.track_id) & 0xFFFFFFFF,",
     ["ReceptionTests.test_sync_registration_values_fifo_and_release_before_publication",
      "ReceptionTests.test_every_field_and_enum_copied_without_borrowed_storage"]),
    ("unknown enum remapped instead of rejected", MODULE,
     "        return enum(value)\n    except ValueError as error:",
     "        return enum(value)\n    except ValueError as error:\n        return enum(0)",
     ["ReceptionTests.test_unknown_enum_values_are_protocol_errors_released_once_with_nothing_published"]),
    ("previous status mapped through TaskKind", MODULE,
     '_enum_from_raw(TaskCompletionStatus, int(raw.previous_task_status), "previous_task_status"))',
     '_enum_from_raw(TaskKind, int(raw.previous_task_status), "previous_task_status"))',
     ["ReceptionTests.test_sync_registration_values_fifo_and_release_before_publication"]),
    ("enum field accepts plain int", MODULE,
     "    if type(value) is not enum:",
     "    if not isinstance(value, int):",
     ["ValueValidationTests.test_enum_fields_require_the_canonical_enumeration_type"]),
    ("int subclass capacity accepted", MODULE,
     '        _exact_int(queue_capacity, "queue_capacity")\n',
     "",
     ["HostileIntegerTests.test_integer_subclass_capacity_refused_without_native_call_or_one_shot"]),
    ("int subclass report field accepted", MODULE,
     "def _exact_signed(value: object, name: str, low: int, high: int, width: str) -> None:\n    _exact_int(value, name)",
     "def _exact_signed(value: object, name: str, low: int, high: int, width: str) -> None:\n    pass",
     ["ValueValidationTests.test_integer_fields_reject_out_of_range_bool_and_non_int"]),
    ("int32 track range unchecked", MODULE,
     '_exact_signed(self.track_id, "track_id", _INT32_MIN, _INT32_MAX, "int32_t")',
     '_exact_signed(self.track_id, "track_id", _INT64_MIN, _INT64_MAX, "int32_t")',
     ["ValueValidationTests.test_integer_fields_reject_out_of_range_bool_and_non_int"]),
    ("one-shot not checked before dispatch", MODULE,
     '            if getattr(parent, "_task_executing_attempted", False):\n                raise',
     '            if False:\n                raise',
     ["HostileIntegerTests.test_one_shot_and_parent_rechecked_after_final_preparation"]),
    ("parent not rechecked before dispatch", MODULE,
     "            parent._require_open()\n            if getattr",
     "            if getattr",
     ["HostileIntegerTests.test_one_shot_and_parent_rechecked_after_final_preparation"]),
    ("one-shot consumed before validation", MODULE,
     "        parent._require_open()\n        _exact_int(queue_capacity",
     "        parent._require_open()\n        parent._task_executing_attempted = True\n        _exact_int(queue_capacity",
     ["ReceptionTests.test_invalid_capacity_does_not_consume_one_shot_or_call_native"]),
    ("one-shot shared with ExecuteTaskAck", MODULE,
     '            parent._task_executing_attempted = True\n',
     '            parent._task_executing_attempted = True\n            parent._execute_task_ack_attempted = True\n',
     ["HostileIntegerTests.test_execute_task_ack_attempt_never_consumes_this_one_shot",
      "IndependenceTests.test_both_families_in_either_order_have_separate_queues_and_closure"]),
    ("invented registration Return", MODULE,
     "            except ValueError:\n                result = None",
     "            except ValueError:\n                result = CommandReturn.FAIL",
     ["OpenFaultTests.test_open_success_requires_owner_and_success_registration"]),
    ("registration Return ignored", MODULE,
     "        if not stream.is_open or registration.value != int(CommandReturn.SUCCESS):",
     "        if not stream.is_open:",
     ["OpenFaultTests.test_open_success_requires_owner_and_success_registration"]),
    ("event view not validated", MODULE,
     '            _checked_span_address(view, 1, _native.IrTaskExecutingRepV1, "TaskExecutingRep event view")\n',
     '            if not view:\n                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY, "null")\n',
     ["HostileFFITests.test_null_misaligned_and_overflowing_event_views_release_once"]),
    ("event close retried", MODULE,
     "            if event.value and not close_attempted:",
     "            if event.value:",
     ["HostileFFITests.test_event_close_never_retried_on_uncertain_consumption"]),
    ("event leaked on conversion failure", MODULE,
     "            if event.value and not close_attempted:",
     "            if False:",
     ["ReceptionTests.test_unknown_enum_values_are_protocol_errors_released_once_with_nothing_published"]),
    ("stream close error forgotten", MODULE,
     "                self._close_error = error\n",
     "                pass\n",
     ["StreamCloseTests.test_close_failure_remembered_and_never_retried"]),
    ("stream close closes Scheduling", MODULE,
     "            _call_with_diagnostic(close_owner)\n",
     "            _call_with_diagnostic(close_owner)\n            raise _local_error(ErrorKind.INVALID_ARGUMENT, 'x')\n",
     ["StreamCloseTests.test_automatic_gc_one_attempt_and_successful_close_idempotent"]),
    ("registers ExecuteTaskAck instead", "ams_mel/_scheduling.py",
     "        return _open_task_executing(self, queue_capacity)",
     "        return _open_execute_task_ack(self, queue_capacity)",
     ["ReceptionTests.test_sync_registration_values_fifo_and_release_before_publication",
      "IndependenceTests.test_both_families_in_either_order_have_separate_queues_and_closure"]),
]


def main():
    env = dict(os.environ)
    tests = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(tests / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(tests / "test-providers"))
    sources = sorted({m[1] for m in MUTATIONS})
    digests = {name: hashlib.sha256((ROOT / "python" / name).read_bytes()).hexdigest() for name in sources}
    with tempfile.TemporaryDirectory(prefix="ams-mel-py-task-executing-mutations-") as temporary:
        python = Path(temporary) / "python"
        shutil.copytree(ROOT / "python", python, ignore=shutil.ignore_patterns("__pycache__"))
        # The documented-example test reads the task document relative to itself.
        (Path(temporary) / "docs").mkdir()
        shutil.copy2(ROOT / "docs/py-mel-033-scheduling-task-executing.md", Path(temporary) / "docs")
        env["PYTHONPATH"] = str(python)

        def run(names):
            return subprocess.run(
                [sys.executable, "-W", "error", "-m", "unittest", *(f"{TEST}.{name}" for name in names)],
                cwd=python / "tests", env=env, text=True, timeout=600,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

        every = sorted({name for mutation in MUTATIONS for name in mutation[4]})
        baseline = run(every)
        assert baseline.returncode == 0, baseline.stdout
        print(f"PASS: unmutated baseline ({len(every)} named tests)", flush=True)
        for name, relative, before, after, detecting in MUTATIONS:
            target = python / relative
            pristine = target.read_text()
            assert pristine.count(before) == 1, (name, before)
            try:
                target.write_text(pristine.replace(before, after, 1))
                compiled = subprocess.run([sys.executable, "-c", "import ams_mel"], env=env,
                                          capture_output=True, text=True)
                assert compiled.returncode == 0, (name, "mutant does not import", compiled.stderr)
                for test in detecting:
                    result = run([test])
                    assert result.returncode != 0 and ("FAIL:" in result.stdout or "ERROR:" in result.stdout), \
                        (name, test, result.stdout[-2000:])
                print(f"PASS: mutation detected: {name}: {', '.join(detecting)}", flush=True)
            finally:
                target.write_text(pristine)
        restored = run(every)
        assert restored.returncode == 0, restored.stdout
        print("PASS: restored baseline", flush=True)
    for name, digest in digests.items():
        assert hashlib.sha256((ROOT / "python" / name).read_bytes()).hexdigest() == digest, name
    print("PASS: checkout source unchanged; isolated tree removed", flush=True)


if __name__ == "__main__":
    main()
