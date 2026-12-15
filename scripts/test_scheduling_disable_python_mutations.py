#!/usr/bin/env python3
"""Run isolated, assertion-specific standalone Disable mutation controls."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TEST = "test_ir_scheduling_disable.BoundaryTests."
MUTATIONS = (
    ("lose-raw-return", "else result.value", "else None",
     "test_exact_raw_return", "exact raw provider Return"),
    ("publish-absence-sentinel", "result.value == _NO_PROVIDER_RETURN", "result.value == 0",
     "test_absence_sentinel", "absence sentinel is not a provider Return"),
    ("bypass-final-view-validation", "        if not self.is_open:\n            raise ChannelOperationError",
     "        if False:\n            raise ChannelOperationError", "test_final_view_validation",
     "Expected 'ams_mel_ir_channel_disable' to not have been called"),
    ("accept-contradictory-success", " or provider_return not in (None, _native.AMS_MEL_IR_RETURN_SUCCESS)",
     "", "test_contradictory_success", "contradictory success must be rejected"),
    ("flatten-native-error-kind", "ChannelOperationError(_kind_from_status(status), message",
     "ChannelOperationError(ErrorKind.PROVIDER_FAILED, message", "test_status_category", "native status category"),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory(prefix="scheduling-disable-mutations-") as directory:
        package = Path(directory) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        env["PYTHONPATH"] = os.pathsep.join((directory, str(ROOT / "python/tests")))
        path = package / "_common.py"
        original = path.read_text(encoding="utf-8")

        def run(test):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", TEST + test],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=40)

        for name, old, new, test, marker in MUTATIONS:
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
            failures = [line for line in mutated.stderr.splitlines() if line.startswith("FAIL: ")]
            assertions = [line for line in mutated.stderr.splitlines() if line.startswith("AssertionError:")]
            if (mutated.returncode != 1 or not failures or not assertions
                    or any(not line.startswith(f"FAIL: {test} (") for line in failures)
                    or any(marker not in line for line in assertions) or "\nERROR:" in mutated.stderr):
                raise AssertionError(f"{name}: no intended assertion failure\n{mutated.stderr}")
            print(f"{name}: intact 0, mutated 1, restored 0 ({marker})")


if __name__ == "__main__":
    main()
