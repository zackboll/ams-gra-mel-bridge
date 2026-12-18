#!/usr/bin/env python3
"""PY-MEL-046 mutation controls using throwaway Python packages and the compiled IR mock.

Each control edits exactly one point of a private copy of ``ams_mel``. The
intact copy must pass, the mutant must fail with its intended assertion (not
an error), and the restored copy must pass again.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TEST = "test_ir_image_checkout."
CHECKOUT = "_image_checkout.py"
LEASE_CLOSE = (CHECKOUT, '    def close(self) -> None:\n        """Release the exact')
RECEIVER_CLOSE = (CHECKOUT, '    def close(self) -> None:\n        """Stop admission')
RECONCILE = (CHECKOUT, "def _reconcile(")
PUBLISH = (CHECKOUT, "def _publish(")
COUNTERS = (CHECKOUT, "    def counters(")
RECEIVE = (CHECKOUT, "    def receive(")
LEASE_DEL = (CHECKOUT, "    def __del__(self) -> None:\n        # One bounded attempt with the preallocated")
RECEIVER_EXIT = (CHECKOUT, '        """Close on exit without masking')
SWAPPED = ("int(raw.queue_overflow),\n            int(raw.callbacks_rejected),",
           "int(raw.callbacks_rejected),\n            int(raw.queue_overflow),")
# (name, (file, marker), old, new, test, expected failure text)
_POST_PREPARATION_GUARD = (
    "        # Preparation can reenter Close and consume or disarm this owner.\n"
    "        if not self.is_open:\n"
    "            return\n"
    "        original = self._owner.value"
)
_REENTRANT_CLOSE_TEST = "ReleaseBoundaryTests.test_reentrant_close_preparation_rechecks_both_owners"
MUTATIONS = (
    # An inner Close already consumed or disarmed the outer Close's owner.
    ("omit-receiver-close-recheck", RECEIVER_CLOSE, _POST_PREPARATION_GUARD,
     "        original = self._owner.value", _REENTRANT_CLOSE_TEST,
     "native Close dispatched after reentrant Close"),
    ("omit-lease-close-recheck", LEASE_CLOSE, _POST_PREPARATION_GUARD,
     "        original = self._owner.value", _REENTRANT_CLOSE_TEST,
     "native Close dispatched after reentrant Close"),
    # Accidental duplicate release.
    ("retry-interrupted-release", LEASE_CLOSE, 'self._state = "consumed"\n', 'self._state = "live"\n',
     "ReleaseBoundaryTests.test_interrupted_close_is_uncertain_and_never_retried", "interrupted release retried"),
    ("finalizer-ignores-consumption", LEASE_DEL, "if self.is_open:", "if self._owner is not None:",
     "ReleaseBoundaryTests.test_finalizer_cannot_release_after_a_consuming_failure",
     "finalization performed a second release"),
    # Adoption of contradictory output handles.
    ("adopt-failed-output", PUBLISH, "if status != _native.AMS_MEL_OK and handle:", "if False:",
     "AcquisitionBoundaryTests.test_open_outputs", "adopted contradictory output"),
    ("adopt-malformed-output", PUBLISH, "        if error is None:\n", "        if handle:\n",
     "AcquisitionBoundaryTests.test_receive_outputs", "adopted an untrusted handle"),
    # Unsafe restoration of an owner after terminal failure.
    ("restore-after-provider-failure", RECONCILE, "status == _native.AMS_MEL_INVALID_ARGUMENT and ", "",
     "ReleaseBoundaryTests.test_reconciliation_matrix", "exact ownership outcome"),
    ("restore-replacement-handle", RECONCILE, "if current == original and ", "if ",
     "ReceiverCloseBoundaryTests.test_reconciliation_matrix", "exact ownership outcome"),
    ("restore-despite-provider-return", RECONCILE, " and no_provider_return:", ":",
     "ReleaseBoundaryTests.test_reconciliation_matrix", "exact ownership outcome"),
    # Lost exact provider Return.
    ("lose-provider-return", LEASE_CLOSE, "status, provider_return)", "status, None)",
     "ReleaseBoundaryTests.test_reconciliation_matrix", "exact provider Return"),
    ("lose-return-sentinel", LEASE_CLOSE, "None if raw_return == _NO_PROVIDER_RETURN else raw_return",
     "raw_return", "ReleaseBoundaryTests.test_reconciliation_matrix", "exact provider Return"),
    ("compiled-lose-return", LEASE_CLOSE, "status, provider_return)", "status, None)",
     "CompiledMockTests.test_not_supported", "exact provider Return"),
    ("accept-missing-success", LEASE_CLOSE,
     "if error is None and raw_return != _native.AMS_MEL_IR_RETURN_SUCCESS:", "if False:",
     "ReleaseBoundaryTests.test_reconciliation_matrix", "CheckoutReleaseError not raised"),
    # Incorrect timeout handling.
    ("narrow-timeout", RECEIVE, "receive_native(receiver, timeout_ms,",
     "receive_native(receiver, timeout_ms & 0xFFFF,",
     "AcquisitionBoundaryTests.test_timeout_validation_and_full_uint32_range", "exact timeout reached native"),
    ("ignore-timeout", RECEIVE, "receive_native(receiver, timeout_ms,", "receive_native(receiver, 0,",
     "AcquisitionBoundaryTests.test_timeout_validation_and_full_uint32_range", "exact timeout reached native"),
    # Incorrect counter conversion.
    ("swap-counters", COUNTERS, *SWAPPED,
     "ReceiverCloseBoundaryTests.test_counters_preserve_uint64_and_do_not_invent_values",
     "exact counter conversion"),
    ("compiled-swap-counters", COUNTERS, *SWAPPED, "CompiledMockTests.test_fifo", "native counter snapshot"),
    # Lost parent-independent lease lifetime.
    ("lease-dies-with-parent", RECEIVE,
     "        _publish(lease, status, diagnostic, required)\n        return lease",
     "        _publish(lease, status, diagnostic, required)\n"
     "        __import__('weakref').finalize(self, lease.__del__)\n        return lease",
     "CompiledMockTests.test_parent_gc", "lease released with its Python parent"),
    # Incorrect unregister or drain behavior.
    ("context-exit-skips-drain", RECEIVER_EXIT, "                    self.close()", "                    pass",
     "CompiledMockTests.test_context_exit", "exit did not drain"),
    ("hide-drain-failure", RECEIVER_CLOSE, "        if error is not None:\n            raise error",
     "        if error is not None and error.kind is not ErrorKind.PROVIDER_FAILED:\n            raise error",
     "CompiledMockTests.test_drain_provider_fail", "MelError not raised"),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory(prefix="py-checkout-mutations-") as directory:
        package = Path(directory) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        env["PYTHONPATH"] = os.pathsep.join((directory, str(ROOT / "python/tests")))

        def run(test):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", TEST + test],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)

        for name, (filename, marker), old, new, test, expected in MUTATIONS:
            path = package / filename
            original = path.read_text(encoding="utf-8")
            before, separator, rest = original.partition(marker)
            body, end, after = rest.partition("\n    def ")
            if original.count(marker) != 1 or body.count(old) != 1:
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
                raise AssertionError(f"{name}: no intended assertion failure\n{mutant.stderr[-4000:]}")
            print(f"{name}: intact 0, mutant 1, restored 0", flush=True)
    print(f"{len(MUTATIONS)}/{len(MUTATIONS)} mutation controls detected")


if __name__ == "__main__":
    main()
