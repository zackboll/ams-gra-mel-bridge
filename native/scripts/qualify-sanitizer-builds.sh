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
[[ -z $(git status --porcelain) ]]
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
    { printf 'Command:'; printf ' %q' "$@"; printf '\n'; "$@"; } >"$out/$label.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" >"$out/$label.status"
    printf '%s rc=%s\n' "$label" "$rc"
    return "$rc"
}

inventory() {
    local build=$1
    ctest --test-dir "$build" --show-only=json-v1 >"$build/ctest-inventory.json"
    ninja -C "$build" -t targets all | awk '/: (C|CXX)_EXECUTABLE_LINKER/ {sub(/:$/, "", $1); print $1}' | sort >"$build/executable-targets.txt"
    [[ -s $build/executable-targets.txt ]]
}

check_inventory() {
    local candidate=$1
    diff -u "$out/baseline/executable-targets.txt" "$candidate/executable-targets.txt" || return
    while IFS= read -r executable; do
        [[ -x $candidate/$executable ]] || { echo "Missing executable: $executable"; return 1; }
    done <"$candidate/executable-targets.txt"
    python3 - "$out/baseline/ctest-inventory.json" "$candidate/ctest-inventory.json" <<'PY'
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

summarize() {
    python3 - "$@" <<'PY'
import json
import re
import sys
import xml.etree.ElementTree as ET

inventory, selection, junit = sys.argv[1:]
registered = {test['name'] for test in json.load(open(inventory, encoding='utf-8'))['tests']}
selected = {name for name in registered if re.search(selection, name)}
cases = list(ET.parse(junit).iter('testcase'))
assert selected and selected == {case.get('name') for case in cases} and len(cases) == len(selected)
skipped = sum(case.find('skipped') is not None for case in cases)
passed = sum(case.get('status') == 'run' and case.find('failure') is None
             and case.find('skipped') is None for case in cases)
failed = sum(case.get('status') == 'fail' for case in cases)
not_run = skipped + passed + failed
diagnostics = ('AddressSanitizer', 'LeakSanitizer', 'ThreadSanitizer',
               'UndefinedBehaviorSanitizer', 'runtime error:')
unexpected = [case.get('name') for case in cases if case.get('status') == 'run'
              and case.find('failure') is None and case.find('skipped') is None
              and any(marker in case.findtext('system-out', '') for marker in diagnostics)]
print(f'registered={len(registered)} selected={len(selected)} executed={passed + failed} '
      f'passed={passed} failed={failed} skipped={skipped} '
      f'selected_not_run={len(selected) - not_run} unselected={len(registered - selected)}')
assert not unexpected, ('sanitizer diagnostic in passing test', unexpected)
assert skipped == 0 and not_run == len(selected), 'incomplete execution'
PY
}

tests() {
    local label=$1 regex=$2 status=0
    shift 2
    run "$lane-$label" "$@" ctest --test-dir "$build" --no-tests=error --output-on-failure \
        -j "$test_jobs" -R "$regex" --output-junit "$out/$lane-$label.xml" || status=$?
    run "$lane-$label-counts" summarize "$build/ctest-inventory.json" "$regex" "$out/$lane-$label.xml" || return
    return "$status"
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
                tests historical "^($tsan_focus)" "${launcher[@]}" || echo "$lane historical reports: review required"
            fi
        fi
    done
done
[[ $(git rev-parse HEAD) == "$head" && -z $(git status --porcelain) ]] || rc=1
exit "$rc"
