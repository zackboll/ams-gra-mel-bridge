#!/usr/bin/env python3
"""Mutation controls using throwaway Python packages and the compiled IR mock."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TEST = "test_ir_scheduling_buffer_registration."
COMMON = ("_common.py", "    def _change_buffer_registration(")
MUTATIONS = (
    ("lose-raw-return", COMMON, "else raw_return", "else None",
     "BoundaryTests.test_status_and_exact_return", "exact native error fields"),
    ("lose-absence-sentinel", COMMON, "raw_return == _NO_PROVIDER_RETURN", "raw_return == 0",
     "BoundaryTests.test_status_and_exact_return", "exact native error fields"),
    ("allow-missing-success", COMMON, "provider_return != _native.AMS_MEL_IR_RETURN_SUCCESS",
     "provider_return not in (None, _native.AMS_MEL_IR_RETURN_SUCCESS)",
     "BoundaryTests.test_success_requires_explicit_success", "ChannelOperationError not raised"),
    ("skip-final-view-check", COMMON, "self._require_open()", "pass",
     "BoundaryTests.test_final_validation_of_both_owners", "to not have been called"),
    ("skip-final-buffer-check", COMMON, "buffer_owner = buffer._live()", "buffer_owner = buffer._owner",
     "BoundaryTests.test_final_validation_of_both_owners", "to not have been called"),
    ("disarm-refused-scheduling-close", ("_scheduling.py", "    def close("),
     'and error.diagnostic == "Scheduling Close requires explicit Buffer unregister and reconciliation"',
     "and False", "CompiledMockTests.test_admission", "False is not true"),
    ("disarm-refused-track-close", ("_track.py", "    def close("),
     'elif was_live and error.diagnostic == "Track Buffer registrations outstanding":',
     "elif False:", "CompiledMockTests.test_track", "False is not true"),
    ("disarm-refused-stacked-close", ("_stacked.py", "    def close("),
     "elif was_live and error.diagnostic_required == 1 and error.diagnostic is None:",
     "elif False:", "CompiledMockTests.test_stacked", "StackedChannel is logically closed"),
    ("allow-changed-close-pointer", ("_stacked.py", "    def close("),
     "self._owner.value == original", "self._owner.value",
     "CloseBoundaryTests.test_only_exact_preterminal_contract_preserves_live_admission", "exact Close contract"),
    ("allow-unvalidated-empty-close-diagnostic", ("_stacked.py", "    def close("),
     "was_live and error.diagnostic_required == 1 and error.diagnostic is None",
     "was_live and error.diagnostic is None",
     "CloseBoundaryTests.test_only_exact_preterminal_contract_preserves_live_admission", "exact Close contract"),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory(prefix="py-registration-mutations-") as directory:
        package = Path(directory) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        env["PYTHONPATH"] = os.pathsep.join((directory, str(ROOT / "python/tests")))

        def run(test):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", TEST + test],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)

        for name, (filename, marker), old, new, test, expected in MUTATIONS:
            path = package / filename
            original = path.read_text(encoding="utf-8")
            before, separator, rest = original.partition(marker)
            body, end, after = rest.partition("\n    def ")
            if not separator or body.count(old) != 1:
                raise AssertionError(f"{name}: expected one mutation point")
            intact = run(test)
            if intact.returncode:
                raise AssertionError(f"{name}: intact control failed\n{intact.stderr}")
            try:
                path.write_text(before + separator + body.replace(old, new) + end + after, encoding="utf-8")
                mutant = run(test)
            finally:
                path.write_text(original, encoding="utf-8")
            restored = run(test)
            if restored.returncode:
                raise AssertionError(f"{name}: restored control failed\n{restored.stderr}")
            target = test.split(".")[-1]
            if (mutant.returncode != 1 or f"\nFAIL: {target} (" not in mutant.stderr
                    or expected not in mutant.stderr or f"\nERROR: {target} (" in mutant.stderr):
                raise AssertionError(f"{name}: no intended assertion failure\n{mutant.stderr}")
            print(f"{name}: intact 0, mutant 1, restored 0")


if __name__ == "__main__":
    main()
