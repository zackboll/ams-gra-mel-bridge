"""Isolated StareTask and shared AbortTask publication mutation controls."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
STARE = "test_ir_scheduling_stare.BoundaryTests."
ABORT = "test_ir_scheduling_abort.BoundaryTests."
STARE_VALUE = "_scheduling_stare.py"
INFO = "_scheduling_task_info.py"
PUBLICATION = "_scheduling.py"
INVALID = "is not <ErrorKind.INVALID_ARGUMENT:"
CTYPES = "test_exact_ctypes_fields"
STARE_VALIDATION = "test_revalidates_mutated_and_incomplete_values"
ABORT_VALIDATION = "test_rejects_mutated_integer_that_ctypes_would_truncate"
STARE_CLEANUP = "test_unexpected_owner_cleanup_preserves_primary_error"
ABORT_CLEANUP = "test_unexpected_publication_gets_one_cleanup_and_preserves_original_error"

MUTATIONS = (
    ("stare-swap-frames", STARE_VALUE, "duration, int(el_frame), int(az_frame)",
     "duration, int(az_frame), int(el_frame)", STARE + CTYPES, "Lists differ"),
    ("stare-lose-binary64-sign", STARE_VALUE, '_validate_double(azimuth, "center_azimuth_rad")',
     '_validate_double(azimuth, "center_azimuth_rad") + 0.0', STARE + CTYPES, "Lists differ"),
    ("stare-accept-raw-frame", STARE_VALUE, "if not any(frame is member for member in CoordinateFrameReference):",
     "if not any(frame == member for member in CoordinateFrameReference):", STARE + STARE_VALIDATION, INVALID),
    ("stare-omit-task-info-validation", STARE_VALUE, "command_id, _marshal_task_info(info))",
     "command_id, _native.IrTaskInfoV1())", STARE + STARE_VALIDATION, INVALID),
    ("stare-omit-publication-cleanup", PUBLICATION, "            request.__del__()", "            pass",
     STARE + STARE_CLEANUP, "to have been called once. Called 0 times"),
    ("abort-swap-fields", INFO, "int(action), precedence, priority", "int(action), priority, precedence",
     ABORT + CTYPES, "Lists differ"),
    ("abort-skip-revalidation", INFO, "*_validated_fields(info)",
     "info.system_time_ns, info.request_id, int(info.action), info.precedence_within_priority, info.priority",
     ABORT + ABORT_VALIDATION, INVALID),
    ("abort-omit-publication-cleanup", PUBLICATION, "            request.__del__()", "            pass",
     ABORT + ABORT_CLEANUP, "to have been called once. Called 0 times"),
    ("abort-omit-cleanup-disarm", PUBLICATION, "            request._owner.value = None", "            pass",
     ABORT + ABORT_CLEANUP, "Calls:"),
    ("abort-omit-final-parent-validation", PUBLICATION,
     "            args = (_ctypes.byref(raw), request._owner_pointer, diagnostic,\n"
     "                    len(diagnostic), _ctypes.byref(required))\n"
     "            self._require_open()\n            return dispatch",
     "            args = (_ctypes.byref(raw), request._owner_pointer, diagnostic,\n"
     "                    len(diagnostic), _ctypes.byref(required))\n"
     "            return dispatch",
     ABORT + "test_parent_checked_after_final_argument_preparation", INVALID),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="scheduling-stare-mutations-") as directory:
        package = Path(directory) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        env["PYTHONPATH"] = os.pathsep.join((directory, str(ROOT / "python/tests")))
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def run(test):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", test],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=40)

        for name, filename, old, new, test, marker in MUTATIONS:
            path = package / filename
            original = path.read_text(encoding="utf-8")
            if original.count(old) != 1:
                raise AssertionError(f"{name}: expected exactly one mutation point")
            before = run(test)
            if before.returncode:
                raise AssertionError(f"{name}: original failed\n{before.stderr}")
            try:
                path.write_text(original.replace(old, new), encoding="utf-8")
                mutated = run(test)
            finally:
                path.write_text(original, encoding="utf-8")
            restored = run(test)
            if restored.returncode:
                raise AssertionError(f"{name}: restored failed\n{restored.stderr}")
            if (mutated.returncode != 1 or f"FAIL: {test.rsplit('.', 1)[1]} (" not in mutated.stderr
                    or marker not in mutated.stderr or "\nERROR:" in mutated.stderr):
                raise AssertionError(f"{name}: no intended assertion failure\n{mutated.stderr}")
            print(f"{name}: original {before.returncode}, mutated {mutated.returncode}, restored {restored.returncode}")


if __name__ == "__main__":
    main()
