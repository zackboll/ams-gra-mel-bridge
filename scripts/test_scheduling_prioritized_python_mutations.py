#!/usr/bin/env python3
"""Require isolated prioritized-list mutations to fail at their intended assertions."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
COMMAND = "_scheduling_prioritized.py"
REQUEST = "_track_list_request.py"
BOUNDARY = "test_ir_scheduling_prioritized.Boundary."
RESULTS = "test_ir_scheduling_prioritized.Results."
EXACT = BOUNDARY + "test_exact_ctypes_and_provider_getters"
CLEANUP = BOUNDARY + "test_publication_errors_and_at_most_once_cleanup"

MUTATIONS = (
    ("lose-nested-component", COMMAND, "_native.IrRangeAzElV1(*row[10])",
     "_native.IrRangeAzElV1(*row[10][:3], 0.0)", EXACT, ("prioritized ctypes fields",)),
    ("collapse-count-to-length", COMMAND, "V1(schedule, ttl, command_id, count, span)",
     "V1(schedule, ttl, command_id, len(tracks), span)", EXACT, ("prioritized ctypes fields",)),
    ("drop-last-entry", COMMAND, "        tasks = tuple(_validate_track(row) for row in tracks)",
     "        tracks = tracks[:-1]\n        tasks = tuple(_validate_track(row) for row in tracks)",
     EXACT, ("prioritized ctypes fields",)),
    ("accept-invalid-flag", COMMAND, "    if type(row[6]) is not bool or type(row[7]) is not bool:",
     "    if False:", BOUNDARY + "test_rejects_invalid_discriminators", ("invalid discriminator was accepted",)),
    ("reread-command-after-validation", COMMAND, "V1(schedule, ttl, command_id, count, span)",
     "V1(schedule, ttl, command_id, command.track_count, span)",
     BOUNDARY + "test_snapshot_is_not_reread_during_allocation", ("prioritized reentry snapshot",)),
    ("interpret-rejected-receipt-as-mel-error", REQUEST,
     "            return TrackListCompleted(TrackListResponse(receipt))",
     "            if receipt == TrackListResponse.REJECTED:\n"
     "                return TrackListRejected(MelErrorCode.NONE, b'')\n"
     "            return TrackListCompleted(TrackListResponse(receipt))",
     RESULTS + "test_all_receipts_are_completed", ("typed receipt kind",)),
    ("truncate-binary-at-nul", REQUEST, "return TrackListRejected(error_code, payload[:-1])",
     "return TrackListRejected(error_code, payload.split(b'\\0', 1)[0])",
     RESULTS + "test_binary_is_never_decoded_or_split_at_nul", ("exact binary bytes",)),
    ("ignore-cached-error-code", REQUEST,
     "        if (cached_status, cached_receipt, cached_code, cached_size) != (status, receipt, code, size):",
     "        if (cached_status, cached_receipt, cached_size) != (status, receipt, size):",
     RESULTS + "test_cached_reread_must_agree", ("inconsistent cached reread: code",)),
    ("ignore-cached-prefix", REQUEST, "        if rejected and complete[:len(diagnostic) - 1] != diagnostic[:-1]:",
     "        if False:", RESULTS + "test_cached_reread_must_agree", ("inconsistent cached reread: prefix",)),
    ("omit-unexpected-owner-cleanup", REQUEST, "        request._abandon()\n        raise",
     "        raise", CLEANUP, ("0 != 1 : publication cleanup count",)),
    ("repeat-uncertain-cleanup", REQUEST, "        request._abandon()\n        raise",
     "        request._abandon()\n        request._abandon()\n        raise",
     CLEANUP, ("2 != 1 : publication cleanup count",)),
    ("invalidate-owner-before-close-preparation", REQUEST,
     "            required_pointer = ctypes.byref(required)\n"
     "            # Local preparation has succeeded. From the call onward, the\n"
     "            # native observer may have been consumed even if Close fails.\n"
     "            self._live = False",
     "            self._live = False\n            required_pointer = ctypes.byref(required)",
     BOUNDARY + "test_close_preparation_failure_keeps_owner_for_explicit_close",
     ("False is not true : close preparation must preserve live ownership",)),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="scheduling-prioritized-mutations-") as directory:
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
