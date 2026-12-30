#!/usr/bin/env bash
# NATIVE-QA-011 build compatibility and focused runtime checks, not QA-012.
set -euo pipefail
trap 'exit 143' TERM
trap 'exit 130' INT
trap 'printf "NATIVE-QA-011-QUALIFICATION-COMPLETE rc=%s\n" "$?"' EXIT
root=$(cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$root"
base=$(git rev-parse "${2:?usage: bash qualify-sanitizer-builds.sh NEW_OUTPUT_DIR BASELINE_COMMIT}^{commit}")
out=$(realpath -m -- "${1:?new output directory required}")
mkdir -- "$out"
head=$(git rev-parse HEAD)
working_tree=$(git status --porcelain)
[[ -z $working_tree ]]
git merge-base --is-ancestor "$base" "$head"
export LC_ALL=C
unset LD_RUN_PATH LD_LIBRARY_PATH CFLAGS CXXFLAGS LDFLAGS ASAN_OPTIONS LSAN_OPTIONS UBSAN_OPTIONS TSAN_OPTIONS
jobs=${QA_BUILD_JOBS:-4}
test_jobs=${QA_TEST_JOBS:-4}
gcc=${QA_GCC:-gcc}
gxx=${QA_GXX:-g++}
clang=${QA_CLANG:-clang-19}
clangxx=${QA_CLANGXX:-clang++-19}
rf_focus='rf-(job-(request|request-v2|pointing|tx-groups|interval-event-controls|interval-status|event-extension)$|product-rx($|-))'
allocation='(ir_buffer|image_checkout|diagnostic|test_ir_discovery)_allocation$'
ordinary_focus='ir_stream_contract$|ir_track_metadata_contract$|ir_image_candidate_(contract|preproc-hot-region-domain)$|c2_metadata_lifetime_concurrent-graphs$'
tsan_focus='completion_(cross_family_exception|retained_exception)$|ir_image_control_contract$|rf-product-rx-(negative-no-library-pin|negative-no-exact-lvalue|negative-old-close-order|mock-lifetime)$|rf-job-interval-event-controls$|rf-job-request$'

run() {
    local label=$1 rc=0
    shift
    { printf 'Command:' && printf ' %q' "$@" && printf '\n' && "$@"; } >"$out/$label.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" >"$out/$label.status" || return 1
    printf '%s rc=%s\n' "$label" "$rc"
    return "$rc"
}

inventory() {
    local build=$1
    ctest --test-dir "$build" --show-only=json-v1 >"$build/ctest-inventory.json" || return
    ninja -C "$build" -t targets all | awk '/: (C|CXX)_EXECUTABLE_LINKER/ {sub(/:$/, "", $1); print $1}' | sort >"$build/executable-targets.txt" || return
    [[ -s $build/executable-targets.txt ]]
}

check_inventory() {
    local candidate=$1
    diff -u "$out/baseline/executable-targets.txt" "$candidate/executable-targets.txt" || return
    while IFS= read -r executable; do
        [[ -x $candidate/$executable ]] || { echo "Missing executable: $executable"; return 1; }
    done <"$candidate/executable-targets.txt"
    python3 -I - "$out/baseline/ctest-inventory.json" "$candidate/ctest-inventory.json" <<'PY'
import json
import sys

def names(path):
    tests = [test['name'] for test in json.load(open(path, encoding='utf-8'))['tests']]
    assert len(set(tests)) == len(tests), path
    return set(tests)

base, candidate = map(names, sys.argv[1:])
assert base and base == candidate, (sorted(base - candidate), sorted(candidate - base))
print(f'{len(candidate)} identical registered test names')
PY
}

tests() {
    local label=$1 regex=$2 status=0 mode=required
    shift 2
    if [[ $label == historical ]]; then mode=historical; fi
    run "$lane-$label" "$@" ctest --test-dir "$build" --no-tests=error --output-on-failure \
        -j "$test_jobs" -R "$regex" --output-junit "$out/$lane-$label.xml" || status=$?
    # The raw CTest result is retained above. The validator is the only place
    # that can classify CTest 8 as a diagnostic rather than a gate failure.
    run "$lane-$label-counts" python3 -I "$root/native/scripts/validate-sanitizer-results.py" \
        "$build/ctest-inventory.json" "$regex" "$out/$lane-$label.xml" "$status" "$mode" || return
    if [[ $mode == historical && $status == 8 ]]; then
        printf '%s historical TSan failures (CTest 8, evidence validated): review required\n' "$lane"
    fi
}

{
    printf 'base=%s\nhead=%s\ntree=%s\nnative=%s\n' "$base" "$head" \
        "$(git rev-parse HEAD^{tree})" "$(git rev-parse HEAD:native)"
    uname -a
    for tool in "$gcc" "$gxx" "$clang" "$clangxx" ld ldd cmake ctest ninja; do "$tool" --version; done
    for lib in libstdc++.so libasan.so liblsan.so libubsan.so libtsan.so; do
        runtime=$($gxx -print-file-name="$lib")
        readlink -f "$runtime"
        readelf -n "$runtime" | grep 'Build ID'
    done
    rt=$($clangxx -print-resource-dir)
    find "$rt" -type f \( -name 'libclang_rt.*asan*x86_64*' -o -name 'libclang_rt.*tsan*x86_64*' \
        -o -name 'libclang_rt.*ubsan*x86_64*' \) -exec sha256sum {} +
} >"$out/identity.log" 2>&1

run baseline-source git worktree add --detach "$out/base-source" "$base"
run baseline-config cmake -S "$out/base-source/native" -B "$out/baseline" -G Ninja \
    -DCMAKE_C_COMPILER="$gcc" -DCMAKE_CXX_COMPILER="$gxx" -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Debug
run baseline-inventory inventory "$out/baseline"

rc=0
for family in gcc clang; do
    if [[ $family == gcc ]]; then cc=$gcc; cxx=$gxx; else cc=$clang; cxx=$clangxx; fi
    for variant in debug release asan ubsan asan-ubsan tsan tsan-o1; do
        lane=$family-$variant
        build=$out/$lane
        kind=Debug san= flags=
        launcher=()
        case $variant in
            debug) ;;
            release) kind=Release ;;
            asan|ubsan|asan-ubsan|tsan|tsan-o1)
                flags='-O0 -g1'
                case $variant in
                    asan) san=address ;;
                    ubsan) san=undefined ;;
                    asan-ubsan) san=address,undefined ;;
                    tsan) san=thread ;;
                    tsan-o1) san=thread; flags='-O1 -g1' ;;
                esac
                if [[ $san == *address* || $san == thread ]]; then launcher=(setarch "$(uname -m)" -R); fi
                launcher+=(env ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 TSAN_OPTIONS=halt_on_error=1) ;;
        esac
        if ! run "$lane-config" cmake -S native -B "$build" -G Ninja \
                -DCMAKE_C_COMPILER="$cc" -DCMAKE_CXX_COMPILER="$cxx" -DCMAKE_BUILD_TYPE="$kind" \
                -DAMS_MEL_BUILD_TESTS=ON "-DAMS_MEL_TEST_SANITIZER=$san" \
                "-DCMAKE_C_FLAGS_DEBUG=${flags:--g}" "-DCMAKE_CXX_FLAGS_DEBUG=${flags:--g}" \
                -DCMAKE_EXPORT_COMPILE_COMMANDS=ON ||
           ! run "$lane-build" cmake --build "$build" -j "$jobs" ||
           ! run "$lane-inventory" inventory "$build" ||
           ! run "$lane-check-inventory" check_inventory "$build"; then
            rc=1
            continue
        fi
        run "$lane-link-commands" ninja -C "$build" -t commands || rc=1
        run "$lane-artifacts" bash -ec 'cd "$1"; sha256sum lib/libams_mel_c.so.0 test-providers/*.so; xargs -d "\n" sha256sum <executable-targets.txt' _ "$build" || rc=1
        if [[ -z $san ]]; then
            tests full '.*' || rc=1
        else
            tests compatibility "^($allocation|$ordinary_focus)" "${launcher[@]}" || rc=1
            if [[ $variant == asan ]]; then
                tests rf-qa010a "^($rf_focus)" "${launcher[@]}" || rc=1
            elif [[ $variant == tsan ]]; then
                # Keep historical reports visible and separate from the
                # mandatory compatibility selection. Never rerun away failures.
                tests historical "^($tsan_focus)" "${launcher[@]}" || rc=1
            fi
        fi
    done
done
final_head=$(git rev-parse HEAD) || rc=1
working_tree=$(git status --porcelain) || rc=1
[[ $final_head == "$head" && -z $working_tree ]] || rc=1
exit "$rc"
