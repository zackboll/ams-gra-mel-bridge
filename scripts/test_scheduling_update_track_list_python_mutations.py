#!/usr/bin/env python3
"""Detect concrete PY-MEL-035 defects without modifying the checkout."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MODULE = "test_ir_scheduling_update_track_list."
VALUES = MODULE + "ValueAndViewTests."
COPY = VALUES + "test_all_receipts_and_full_width_ids_require_event_release"
ONE_SHOT = ('            if getattr(parent, "_update_track_list_attempted", False):\n'
            '                raise _local_error(ErrorKind.INVALID_ARGUMENT, '
            '"UpdateTrackListResponse registration is one-shot")\n')
MUTATIONS = (
    ("truncate-command-id", "UpdateTrackListResponse(raw.command_id, response)",
     "UpdateTrackListResponse(raw.command_id & 0xFFFF, response)", COPY, "full-width command identifier", 1),
    ("swap-known-receipt", "response = TrackListResponse(receipt)",
     "response = TrackListResponse(3 if receipt == 1 else receipt)", COPY, "exact receipt mapping", 1),
    ("raise-on-rejection", "    return UpdateTrackListResponse(raw.command_id, response)",
     "    if response in (TrackListResponse.REJECTED, TrackListResponse.REJECTED_EXPIRED):\n"
     "        raise _local_error(ErrorKind.PROVIDER_FAILED, 'mutant: receipt treated as failure')\n"
     "    return UpdateTrackListResponse(raw.command_id, response)",
     VALUES + "test_rejections_are_reports_not_errors", "REJECTED must be ordinary metadata, not PROVIDER_FAILED", 1),
    ("replace-unknown-with-none", "    except ValueError as error:\n"
     "        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n"
     '                           f"UpdateTrackListResponse view has unknown receipt {receipt}") from error',
     "    except ValueError:\n        response = TrackListResponse.NONE",
     VALUES + "test_unknown_receipt_rejects_report_and_releases_once", "MelError not raised", 1),
    ("skip-fixed-view-validation", "            _checked_span_address(view, 1, _native.IrUpdateTrackListResponseV1,\n"
     '                                  "UpdateTrackListResponse event view")\n', "",
     VALUES + "test_fixed_view_checked_before_read", "MelError not raised", 1),
    ("omit-event-release", "            _call_with_diagnostic(close_event)\n            if event.value:\n"
     "                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n"
     '                                   "UpdateTrackListResponse event close did not consume its owner")\n', "",
     COPY, "event must be released before publication", 1),
    ("retry-uncertain-event-release", "if event.value and not close_attempted:", "if event.value:",
     VALUES + "test_uncertain_event_release_is_not_retried", "Called 2 times", 1),
    ("skip-dispatch-time-one-shot-check", ONE_SHOT, "",
     MODULE + "RegistrationAndCloseTests.test_dispatch_time_one_shot_rechecked",
     "Expected 'ams_mel_ir_scheduling_update_track_list_open' to have been called once. Called 2 times", 1),
    ("share-ack-registration-state", "_update_track_list_attempted", "_execute_task_ack_attempted",
     MODULE + "CompiledMockTests.test_four_family_registration_and_independent_parent_drain",
     "UpdateTrackListOpenError: invalid_argument: UpdateTrackListResponse registration is one-shot", 3),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="update-track-list-mutations-") as tmp:
        package = Path(tmp) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        target = package / "_scheduling_update_track_list.py"
        original = target.read_text(encoding="utf-8")
        env["PYTHONPATH"] = os.pathsep.join((tmp, str(ROOT / "python/tests")))
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def run(*tests):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", *tests],
                                  env=env, cwd=tmp, text=True, capture_output=True, timeout=90)

        control = run(*sorted({test for _, _, _, test, _, _ in MUTATIONS}))
        if control.returncode or not control.stderr.endswith("\nOK\n"):
            raise SystemExit("Unmodified control failed:\n" + control.stdout + control.stderr)
        print(next(line for line in control.stderr.splitlines() if line.startswith("Ran ")) + " (control, exit 0)")
        for name, before, after, test, expected, occurrences in MUTATIONS:
            if original.count(before) != occurrences:
                raise SystemExit(f"{name}: expected exactly {occurrences} mutation sites")
            target.write_text(original.replace(before, after), encoding="utf-8")
            result = run(test)
            if (result.returncode != 1 or f"FAIL: {test.rsplit('.', 1)[-1]} " not in result.stderr
                    or expected not in result.stderr or "ImportError" in result.stderr):
                raise SystemExit(f"{name}: unexpected outcome ({result.returncode}):\n{result.stdout}{result.stderr}")
            print(f"{name}: exit 1 at {test.rsplit('.', 1)[-1]} ({expected})")
    print(f"{len(MUTATIONS)} mutations rejected")


if __name__ == "__main__":
    main()
