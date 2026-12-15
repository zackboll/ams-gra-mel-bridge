#!/usr/bin/env python3
"""Run isolated, assertion-specific PY-MEL-044 host Buffer mutation controls."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = (
    ("lose-init-return", "return None if value == _NO_PROVIDER_RETURN else value", "return None",
     "OpenBoundaryTests.test_open_failure_preserves_return", "exact init Return"),
    ("accept-contradictory-open", "if not owner.value or provider_return != _RETURN_SUCCESS:",
     "if not owner.value:", "OpenBoundaryTests.test_contradictory_success_is_rejected_and_cleaned",
     "contradictory open success"),
    ("unbounded-span", "count > self._storage_size - offset", "count > self._storage_size",
     "OperationBoundaryTests.test_span_bounds", "out-of-bounds span"),
    ("discard-retained-close", "        elif current == original and status != _native.AMS_MEL_OK:\n"
     "            self._close_state = \"live\"\n", "", "CloseBoundaryTests.test_retained_close_retry",
     "retained owner stays open"),
    ("accept-unknown-flag", "tuple(BufferFlag(values[index]) for index in range(actual))",
     "tuple(values[index] for index in range(actual))", "OperationBoundaryTests.test_flags_reject_bad_copies",
     "invalid flags must fail"),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory(prefix="host-buffer-mutations-") as directory:
        package = Path(directory) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        env["PYTHONPATH"] = os.pathsep.join((directory, str(ROOT / "python/tests")))
        path = package / "_buffer.py"
        original = path.read_text(encoding="utf-8")

        def run(test):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", "test_ir_buffer." + test],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)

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
            method = test.rsplit(".", 1)[1]
            failures = [line for line in mutated.stderr.splitlines() if line.startswith("FAIL: ")]
            assertions = [line for line in mutated.stderr.splitlines() if line.startswith("AssertionError:")]
            if (mutated.returncode != 1 or not failures or not assertions
                    or any(not line.startswith(f"FAIL: {method} (") for line in failures)
                    or mutated.stderr.count(marker) < len(failures) or "\nERROR:" in mutated.stderr):
                raise AssertionError(f"{name}: no intended assertion failure\n{mutated.stderr}")
            print(f"{name}: intact 0, mutated 1, restored 0 ({marker})")


if __name__ == "__main__":
    main()
