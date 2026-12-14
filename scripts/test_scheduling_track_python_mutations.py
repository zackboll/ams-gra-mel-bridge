#!/usr/bin/env python3
"""Require each isolated TrackTask mutation to fail at its intended assertion."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TRACK = "_scheduling_track.py"
SUITE = "test_ir_scheduling_track."
BOUNDARY = SUITE + "BoundaryTests."
EXACT = BOUNDARY + "test_exact_ctypes_and_mock_fields"
CLEANUP = BOUNDARY + "test_unexpected_owner_cleanup_preserves_primary_error"

MUTATIONS = (
    ("lose-immutable-storage", TRACK,
     'tuple(SchedulingTrackTarget(*target) for target in snapshots)',
     '[SchedulingTrackTarget(*target) for target in snapshots]',
     SUITE + "ValueTests.test_fixed_storage_and_independent_count", ("<class 'list'> is not <class 'tuple'>",)),
    ("truncate-stored-targets", TRACK, "enumerate(snapshots):", "enumerate(snapshots[:count]):",
     EXACT, ("Lists differ", "TrackTask ctypes fields")),
    ("skip-inactive-validation", TRACK, "enumerate(snapshots):", "enumerate(snapshots[:count]):",
     BOUNDARY + "test_rejects_invalid_inactive_entries", ("invalid inactive entry reached native dispatch",)),
    ("swap-nested-rates", TRACK,
     "        targets[index] = _native.IrTrackTaskDataV1(*_target_values(snapshot))",
     "        target_id, az, el, az_rate, el_rate = _target_values(snapshot)\n"
     "        targets[index] = _native.IrTrackTaskDataV1(target_id, az, el, el_rate, az_rate)",
     EXACT, ("Lists differ", "TrackTask ctypes fields")),
    ("lose-negative-zero", TRACK,
     "        targets[index] = _native.IrTrackTaskDataV1(*_target_values(snapshot))",
     "        target_id, az, el, az_rate, el_rate = _target_values(snapshot)\n"
     "        targets[index] = _native.IrTrackTaskDataV1(target_id, az + 0.0, el, az_rate, el_rate)",
     EXACT, ("Lists differ", "9223372036854775808", "TrackTask ctypes fields")),
    ("reread-source-count", TRACK, "    return raw\n",
     "    raw.track_parameters.count = parameters.count\n    return raw\n",
     BOUNDARY + "test_numeric_conversion_uses_one_validated_snapshot",
     ("Lists differ", "TrackTask reentry snapshot")),
    ("skip-task-info-validation", TRACK, "return command, parameters, _validated_fields(info)",
     "return command, parameters, (0, 0, 0, 0, 0)",
     BOUNDARY + "test_revalidates_nested_task_info", ("invalid TaskInfo reached native dispatch",)),
    ("skip-publication-cleanup", "_scheduling.py", "            request.__del__()", "            pass",
     CLEANUP, ("Called 0 times",)),
    ("skip-cleanup-disarm", "_scheduling.py", "            request._owner.value = None", "            pass",
     CLEANUP, ("Called 2 times",)),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="scheduling-track-mutations-") as directory:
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
                raise AssertionError(f"{name}: intact control failed\n{before.stderr}")
            try:
                path.write_text(original.replace(old, new), encoding="utf-8")
                mutated = run(test)
            finally:
                path.write_text(original, encoding="utf-8")
            restored = run(test)
            if restored.returncode:
                raise AssertionError(f"{name}: restored control failed\n{restored.stderr}")
            if (mutated.returncode != 1 or f"FAIL: {test.rsplit('.', 1)[1]} (" not in mutated.stderr
                    or not all(marker in mutated.stderr for marker in markers) or "\nERROR:" in mutated.stderr):
                raise AssertionError(f"{name}: no intended assertion failure\n{mutated.stderr}")
            print(f"{name}: intact {before.returncode}, mutated {mutated.returncode}, restored {restored.returncode}")


if __name__ == "__main__":
    main()
