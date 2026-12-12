#!/usr/bin/env python3
"""Require targeted PY-MEL-034 regressions to fail without mutating the checkout.

Run after make test-native. Uses the built facade and mock provider, but each
Python mutant runs from an isolated package copy in a separate process.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
UNIT = "test_ir_scheduling_schedule_created.PublicAndViewTests."
MOCK = "test_ir_scheduling_schedule_created.CompiledMockTests."
BITS = UNIT + "test_actual_ctypes_binary64_bits_and_owned_storage"
MUTATIONS = (
    ("scalar-count-as-vector-length", "span.data, span.size,", "span.data, raw.activity_count,", BITS,
     "(123, 456, -321, 0, 0) != (123, 456, -321, 0, 8)"),
    ("truncate-vector-at-255", "raw.activity_count, activities)", "raw.activity_count, activities[:255])",
     MOCK + "test_fidelity_after_native_release_and_provider_unload", ", 0, 255) !="),
    ("swap-command-and-scan-id", "SchedCreatedRep(raw.command_id, raw.scan_id,",
     "SchedCreatedRep(raw.scan_id, raw.command_id,", BITS, "(456, 123, -321, 0, 8) !="),
    ("lose-track-signedness", "task_id, raw.track_id,", "task_id, abs(raw.track_id),", BITS,
     "123, -9) !="),
    ("convert-nanoseconds-to-microseconds", "raw.duration_ns)\n", "raw.duration_ns // 1000)\n", BITS,
     "-123, -1) !="),
    ("normalize-binary64-zero", "RangeAzimuthElevation(position.range_m,", "RangeAzimuthElevation(position.range_m + 0.0,",
     BITS, "First differing element 0:"),
    ("accept-unknown-task", "except ValueError as error:\n        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n"
     '                           f"SchedCreatedRep view has unknown activity task_id {raw.task_id}") from error',
     "except ValueError:\n        task_id = TaskKind.NO_TASK", UNIT + "test_unknown_nested_task_rejects_whole_report",
     "MelError not raised"),
    ("remove-activity-span-validation", '    activities = _checked_span(span.data, span.size, _native.IrActivityRecordV1,\n'
     '                               _activity_from_raw, "SchedCreatedRep activities")',
     "    activities = tuple(_activity_from_raw(span.data[i]) for i in range(span.size))",
     UNIT + "test_misaligned_span_rejected_before_conversion", "MelError not raised"),
    ("borrow-activity-storage", "    return SchedCreatedRep(raw.command_id, raw.scan_id, raw.estimated_duration_ns,\n"
     "                           raw.activity_count, activities)",
     "    result = SchedCreatedRep(raw.command_id, raw.scan_id, raw.estimated_duration_ns, raw.activity_count, ())\n"
     '    object.__setattr__(result, "activities", tuple(span.data[i] for i in range(span.size)))\n'
     "    return result", BITS, "IrActivityRecordV1'> is not"),
    ("omit-event-release", "            _call_with_diagnostic(close_event)\n            if event.value:\n"
     '                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n'
     '                                   "SchedCreatedRep event close did not consume its owner")',
     "            pass  # Return without releasing the event.", BITS, "Called 0 times"),
    ("retry-uncertain-event-release", "if event.value and not close_attempted:", "if event.value:",
     UNIT + "test_event_release_required_and_not_retried", "Called 2 times"),
    ("share-metadata-registration-state", "_schedule_created_attempted", "_execute_task_ack_attempted",
     MOCK + "test_three_independent_registration_states_and_drain", "SchedCreatedRep registration is one-shot"),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="schedule-created-mutations-") as tmp:
        package = Path(tmp) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        target = package / "_scheduling_schedule_created.py"
        original = target.read_text(encoding="utf-8")
        env["PYTHONPATH"] = os.pathsep.join((tmp, str(ROOT / "python/tests")))
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def run(*tests):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", *tests],
                                  env=env, cwd=tmp, text=True, capture_output=True, timeout=90)

        control = run(*sorted({test for _, _, _, test, _ in MUTATIONS}))
        if control.returncode:
            raise SystemExit("Unmodified control failed:\n" + control.stdout + control.stderr)
        for name, before, after, test, message in MUTATIONS:
            if before not in original:
                raise SystemExit(f"{name}: mutation site not found")
            target.write_text(original.replace(before, after), encoding="utf-8")
            result = run(test)
            if result.returncode != 1 or message not in result.stderr:
                raise SystemExit(f"{name}: unexpected outcome ({result.returncode}):\n{result.stdout}{result.stderr}")
            print(f"{name}: detected by {test.rsplit('.', 1)[-1]} ({message})")
    print(f"{len(MUTATIONS)} mutations rejected")


if __name__ == "__main__":
    main()
