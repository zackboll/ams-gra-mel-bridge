"""Isolated PY-MEL-037 negative controls against the compiled fixture."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TESTS = "test_ir_scheduling_scan_performance.ViewTests."
BITS = TESTS + "test_every_bit_position_through_ctypes"
TAGS = TESTS + "test_independent_malformed_discriminators_reject_whole_report"
RELEASE = ('            _call_with_diagnostic(close_event)\n'
           '            if event.value:\n'
           '                raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n'
           '                                   "ScanPerformanceReport event close did not consume its owner")\n')
MUTATIONS = (
    ("swap-commanded-achieved", "commanded=_scan_from_raw(raw.commanded), achieved=_scan_from_raw(raw.achieved)",
     "commanded=_scan_from_raw(raw.achieved), achieved=_scan_from_raw(raw.commanded)", BITS,
     "AssertionError: True is not False : commanded.elevation_defined_with_range_and_altitude"),
    ("swap-scalar-fields", "max_range_of_interest_m=raw.max_range_of_interest_m,\n"
     "        min_range_of_interest_m=raw.min_range_of_interest_m,",
     "max_range_of_interest_m=raw.min_range_of_interest_m,\n"
     "        min_range_of_interest_m=raw.max_range_of_interest_m,", BITS,
     "AssertionError: 103 != 2147483687 : commanded.max_range_of_interest_m"),
    ("lose-high-bits", "scan_id=raw.scan_id,", "scan_id=raw.scan_id & 0x7FFFFFFF,", BITS,
     "AssertionError: 1879048195 != 4026531843 : achieved.scan_id"),
    ("coerce-invalid-boolean", '    if elevation not in (0, 1):\n'
     '        raise _local_error(ErrorKind.PROTOCOL_INCONSISTENCY,\n'
     '                           f"ScanPerformanceReport view has invalid elevation-definition Boolean {elevation}")\n',
     "    elevation = int(bool(elevation))\n", TAGS, "AssertionError: MelError not raised"),
    ("incorrect-frame-map", "frame_el = CoordinateFrameReference(raw.center_frame_ref_el)",
     "frame_el = CoordinateFrameReference(raw.center_frame_ref_az)", BITS,
     " : commanded.center_frame_ref_el"),
    ("incorrect-degradation-map", "degradation = DegradationMethod(raw.degradation_method)",
     "degradation = DegradationMethod((raw.degradation_method + 1) % 4)", BITS,
     "AssertionError: <DegradationMethod.VOLUME: 1> is not <DegradationMethod.CAPACITY: 0> : commanded.degradation_method"),
    ("lose-floating-representation", "center_az_rad=raw.center_az_rad,",
     "center_az_rad=raw.center_az_rad + 0.0,", BITS,
     "AssertionError: 0 != 9223372036854775808 : commanded.center_az_rad"),
    ("accept-malformed-achieved", "achieved=_scan_from_raw(raw.achieved)",
     "achieved=_scan_from_raw(raw.commanded)", TAGS,
     "AssertionError: MelError not raised"),
    ("skip-event-cleanup", RELEASE, "", TESTS + "test_success_releases_event_before_returning",
     "Expected 'ams_mel_ir_scheduling_scan_performance_event_close' to have been called once. Called 0 times"),
    ("publish-before-release", RELEASE, "            return result\n" + RELEASE,
     TESTS + "test_failed_event_release_prevents_publication_and_is_not_retried", "AssertionError: MelError not raised"),
)


def main():
    env = os.environ.copy()
    build = ROOT / "native/build-tests"
    env.setdefault("AMS_MEL_NATIVE_LIB", str(build / "lib/libams_mel_c.so.0"))
    env.setdefault("AMS_MEL_TEST_PROVIDER_DIR", str(build / "test-providers"))
    with tempfile.TemporaryDirectory(prefix="scan-performance-mutations-") as temporary:
        package = Path(temporary) / "ams_mel"
        shutil.copytree(ROOT / "python/ams_mel", package, ignore=shutil.ignore_patterns("__pycache__"))
        target = package / "_scheduling_scan_performance.py"
        original = target.read_text(encoding="utf-8")
        env["PYTHONPATH"] = os.pathsep.join((temporary, str(ROOT / "python/tests")))
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def run(*tests):
            return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", "-v", *tests],
                                  env=env, cwd=temporary, text=True, capture_output=True, timeout=90)

        controls = sorted({test for _, _, _, test, _ in MUTATIONS})

        def control(label):
            result = run(*controls)
            if result.returncode or not result.stderr.endswith("\nOK\n"):
                raise SystemExit(f"{label} controls failed:\n{result.stdout}{result.stderr}")
            print(f"{label} controls: {len(controls)} passed")

        control("Original")
        for name, before, after, test, assertion in MUTATIONS:
            if original.count(before) != 1:
                raise SystemExit(f"{name}: expected exactly one source location for replacement")
            mutant = original.replace(before, after, 1)
            if mutant == original:
                raise SystemExit(f"{name}: source was not mutated")
            target.write_text(mutant, encoding="utf-8")
            result = run(test)
            method = test.rsplit(".", 1)[1]
            if (result.returncode != 1 or f"\nFAIL: {method} ({test})" not in result.stderr
                    or assertion not in result.stderr or "\nERROR:" in result.stderr):
                raise SystemExit(f"{name}: expected assertion did not fail:\n{result.stdout}{result.stderr}")
            if name == "accept-malformed-achieved" and "(side='achieved'," not in result.stderr:
                raise SystemExit(f"{name}: no achieved-scan subtest failed:\n{result.stdout}{result.stderr}")
            print(f"{name}: rejected ({assertion})")
        target.write_text(original, encoding="utf-8")
        control("Restored")
        print(f"{len(MUTATIONS)} mutations rejected")


if __name__ == "__main__":
    main()
