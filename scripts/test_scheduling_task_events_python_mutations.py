"""Isolated PY-MEL-036 negative controls against the compiled fixture."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TESTS = "test_ir_scheduling_task_events."
FIDELITY = TESTS + "CompiledMockTests.test_fidelity_after_provider_unload"
METADATA = TESTS + "ViewTests."
DISPATCH_CHECK = ('            if getattr(parent, "_task_events_attempted", False):\n'
                  '                raise _local_error(ErrorKind.INVALID_ARGUMENT, "TaskEvents registration is one-shot")\n')
EVENT_RELEASE = ('            _call_with_diagnostic(close_event)\n'
                 '            if event.value:\n'
                 '                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n'
                 '                                   "TaskEvents event close did not consume its owner")\n')
MUTATIONS = (
    ("swap-scan-bar-and-stop-number", "raw.scan_bar, raw.stop_number", "raw.stop_number, raw.scan_bar", 1,
     FIDELITY, "AssertionError: 7 != 4294967295 : scan_bar"),
    ("narrow-unsigned-track-id", "raw.system_time_ns, raw.track_id)", "raw.system_time_ns, raw.track_id & 0xFFFF)", 1,
     FIDELITY, "AssertionError: 65535 != 4294967295 : track_id"),
    ("rescale-signed-nanoseconds", "raw.system_time_ns, raw.track_id)", "raw.system_time_ns // 1000, raw.track_id)", 1,
     FIDELITY, "AssertionError: -9223372036854776 != -9223372036854775808 : system_time_ns"),
    ("reserved-11-and-12", "RESERVED_11 = _native.AMS_MEL_IR_TASK_EVENT_RESERVED_11\n"
     "    RESERVED_12 = _native.AMS_MEL_IR_TASK_EVENT_RESERVED_12", "RESERVED_11 = 11\n    RESERVED_12 = 12", 1,
     TESTS + "ValueTests.test_public_enum_and_signatures", "('RESERVED_11', 11)"),
    ("unknown-remapped-to-not-set", '    except ValueError as error:\n'
     '        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n'
     '                           f"TaskEvents view has unknown event type {discriminator}") from error',
     '    except ValueError:\n        event_type = TaskEventType.NOT_SET', 1,
     METADATA + "test_unknown_native_event_type_rejects_whole_report", "AssertionError: MelError not raised"),
    ("omit-fixed-view-validation", '            _checked_span_address(view, 1, _native.IrTaskEventsV1, "TaskEvents event view")\n',
     "", 1, METADATA + "test_fixed_view_checked_before_read", "AssertionError: MelError not raised"),
    ("omit-event-release", EVENT_RELEASE, "", 1, METADATA + "test_success_releases_event_before_returning_report",
     "Expected 'ams_mel_ir_scheduling_task_events_event_close' to have been called once. Called 0 times"),
    ("retry-uncertain-release", "if event.value and not close_attempted:", "if event.value:", 1,
     METADATA + "test_uncertain_event_release_is_not_retried", "Called 2 times"),
    ("omit-dispatch-time-one-shot", DISPATCH_CHECK, "", 1,
     TESTS + "OwnerTests.test_one_shot_rechecked_after_final_argument_preparation", "AssertionError: 1 != None"),
    ("share-ack-registration-state", "_task_events_attempted", "_execute_task_ack_attempted", 3,
     TESTS + "CompiledMockTests.test_five_families_can_close_task_events_or_ack_independently",
     "family open_task_events rejected its first independent open: invalid_argument: TaskEvents registration is one-shot"),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="task-events-mutations-") as temporary:
        package = Path(temporary) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        target = package / "_scheduling_task_events.py"
        original = target.read_text(encoding="utf-8")
        env["PYTHONPATH"] = os.pathsep.join((temporary, str(ROOT / "python/tests")))
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def run(*tests):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", *tests],
                                  env=env, cwd=temporary, text=True, capture_output=True, timeout=90)

        controls = sorted({test for _, _, _, _, test, _ in MUTATIONS})
        control = run(*controls)
        if control.returncode != 0 or not control.stderr.endswith("\nOK\n"):
            raise SystemExit(f"Unmodified controls failed:\n{control.stdout}{control.stderr}")
        print(f"Unmodified controls: {len(controls)} passed")
        for name, before, after, count, test, diagnostic in MUTATIONS:
            if original.count(before) != count:
                raise SystemExit(f"{name}: the intended source text changed")
            target.write_text(original.replace(before, after), encoding="utf-8")
            result = run(test)
            if (result.returncode != 1 or "\nFAIL:" not in result.stderr or diagnostic not in result.stderr
                    or "\nERROR:" in result.stderr or "Failed to import test module" in result.stderr):
                raise SystemExit(f"{name}: no intended assertion failure:\n{result.stdout}{result.stderr}")
            print(f"{name}: rejected ({diagnostic})")
        target.write_text(original, encoding="utf-8")
        restored = run(*controls)
        if restored.returncode != 0 or not restored.stderr.endswith("\nOK\n"):
            raise SystemExit(f"Restored controls failed:\n{restored.stdout}{restored.stderr}")
        print(f"Restored controls: {len(controls)} passed; {len(MUTATIONS)} mutations rejected")


if __name__ == "__main__":
    main()
