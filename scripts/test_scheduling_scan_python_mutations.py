"""Isolated assertion-specific mutation controls for the ScanTask binding."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SCAN = "_scheduling_scan.py"
BOUNDARY = "test_ir_scheduling_scan.BoundaryTests."
EXACT = BOUNDARY + "test_exact_ctypes_and_mock_fields"
INVALID = BOUNDARY + "test_revalidates_mutated_and_incomplete_values"
CLEANUP = BOUNDARY + "test_unexpected_owner_cleanup_preserves_primary_error"

MUTATIONS = (
    ("swap-scan-frames", SCAN, "    raw_scan = _native.IrScanParamV1",
     '    parameters["center_frame_ref_el"], parameters["center_frame_ref_az"] = (\n'
     '        parameters["center_frame_ref_az"], parameters["center_frame_ref_el"])\n'
     '    raw_scan = _native.IrScanParamV1', EXACT, ("Lists differ",)),
    ("lose-binary64-sign", SCAN, "    raw_scan = _native.IrScanParamV1",
     '    parameters["center_az_rad"] += 0.0\n    raw_scan = _native.IrScanParamV1',
     EXACT, ("Lists differ", "9223372036854775808")),
    ("accept-raw-discriminators", SCAN, "any(value is member for member in kind)",
     "any(value == member for member in kind)", INVALID,
     ("(field='center_frame_ref_el')", "is not <ErrorKind.INVALID_ARGUMENT:")),
    ("skip-task-info-validation", SCAN, "raw_info = _marshal_task_info(info)",
     "raw_info = _native.IrTaskInfoV1()", INVALID,
     ("(info='system_time_ns')", "is not <ErrorKind.INVALID_ARGUMENT:")),
    ("reread-validated-field", SCAN, "    raw_scan = _native.IrScanParamV1",
     '    parameters["scan_id"] = scan.scan_id\n    raw_scan = _native.IrScanParamV1',
     BOUNDARY + "test_numeric_conversion_uses_one_validated_snapshot", ("Tuples differ", "4294967295")),
    ("skip-publication-cleanup", "_scheduling.py", "            request.__del__()", "            pass",
     CLEANUP, ("to have been called once. Called 0 times",)),
    ("skip-cleanup-disarm", "_scheduling.py", "            request._owner.value = None", "            pass",
     CLEANUP, ("to have been called once. Called 2 times",)),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="scheduling-scan-mutations-") as directory:
        package = Path(directory) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        env["PYTHONPATH"] = os.pathsep.join((directory, str(ROOT / "python/tests")))
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def run(test):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", test],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=40)

        for name, filename, old, new, test, markers in MUTATIONS:
            path = package / filename
            original = path.read_text(encoding="utf-8")
            if original.count(old) != 1:
                raise AssertionError(f"{name}: expected one mutation point")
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
                    or not all(marker in mutated.stderr for marker in markers) or "\nERROR:" in mutated.stderr):
                raise AssertionError(f"{name}: no intended assertion failure\n{mutated.stderr}")
            print(f"{name}: original {before.returncode}, mutated {mutated.returncode}, restored {restored.returncode}")


if __name__ == "__main__":
    main()
