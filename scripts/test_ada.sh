#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
python3 "$root/scripts/check_ir_api_coverage.py"
python3 -m unittest discover -s "$root/scripts" -p 'test_ir_api_coverage.py' -v
command -v gprbuild >/dev/null 2>&1 || {
    echo "GNAT/GPRbuild is required on PATH. Alternatively use: alr -C ada/tests run" >&2
    exit 1
}
# The Ada binding links the production facade (native/build/lib, which
# ams_mel_c.gpr names), while the mock providers come from the separate
# contract-test tree.  Build both; neither configure step touches the other.
sh "$root/native/scripts/build.sh"
sh "$root/native/scripts/build-test-providers.sh"
GPR_PROJECT_PATH="$root/native:$root/ada${GPR_PROJECT_PATH:+:$GPR_PROJECT_PATH}"
export GPR_PROJECT_PATH
gprbuild -p -P "$root/ada/tests/ams_mel_tests.gpr"
gprbuild -p -P "$root/ada/tests/ams_mel_tests.gpr" ams_mel_ir_detach_result_example.adb
gprbuild -p -P "$root/ada/tests/ams_mel_tests.gpr" ams_mel_ir_image_stop_example.adb
gprbuild -p -P "$root/ada/tests/ams_mel_tests.gpr" ams_mel_ir_automatic_release_example.adb
gprbuild -p -P "$root/ada/tests/ams_mel_tests.gpr" ams_mel_ir_stacked_release_example.adb
gprbuild -p -P "$root/ada/tests/ams_mel_tests.gpr" ams_mel_ir_frame_storage_bounds_example.adb
# The executable links the production facade but exercises test-only
# failpoints, so resolve the contract-test facade at run time.  The test project
# emits DT_RUNPATH, which LD_LIBRARY_PATH overrides.
LD_LIBRARY_PATH="$root/native/build-tests/lib:$root/native/build/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export LD_LIBRARY_PATH
AMS_MEL_TEST_PROVIDER_DIR="${AMS_MEL_TEST_PROVIDER_DIR:-$root/native/build-tests/test-providers}"
export AMS_MEL_TEST_PROVIDER_DIR
"$root/ada/tests/bin/ams_mel_smoke"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_frame_storage_bounds_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_channel_lifecycle_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_buffer_address_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_release_result_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
for mode in copy finalize saturated checkout unknown throw; do
    LD_LIBRARY_PATH="$root/native/build/lib" \
        "$root/ada/tests/bin/ams_mel_ir_automatic_release_example" \
        "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so" "$mode"
done
AMS_MEL_TEST_SNAPSHOT_PIXEL_SPAN=null-nonzero \
    "$root/ada/tests/bin/ams_mel_ir_automatic_release_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so" snapshot-cleanup
AMS_MEL_TEST_RELEASE_SLOTS=exhaust \
    "$root/ada/tests/bin/ams_mel_ir_automatic_release_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so" unattempted
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_detach_result_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_image_stop_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_minimal_negative"
"$root/ada/tests/bin/ams_mel_ir_registration_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_lf_status_example" "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_lf_status_tests" "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_los3d_example" "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_los3d_tests" "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_stack_listener_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_stacked_release_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_image_candidate_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_image_candidate_preproc_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_float32_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_unpacked_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_image_buffer_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_scheduling_stare_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_scheduling_track_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_prioritized_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_scheduling_scan_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_scheduling_created_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_scheduling_update_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
"$root/ada/tests/bin/ams_mel_ir_scheduling_performance_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
# The complete example and its companion require no failpoints. Also verify
# that they run with the production facade resolved at runtime.
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_scheduling_complete_example" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_scheduling_complete_negative" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
LD_LIBRARY_PATH="$root/native/build/lib" \
    "$root/ada/tests/bin/ams_mel_ir_image_disable_focused" \
    "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"
