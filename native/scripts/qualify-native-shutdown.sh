#!/usr/bin/env bash
# QA-012 tests-disabled shutdown and ABI checks; uses matrix mock DSOs.
set -euo pipefail
src=${1:?frozen main worktree required}
candidate=${2:?candidate worktree required}
matrix=${3:?matrix output directory required}
out=${4:?new shutdown output directory required}
launcher=${5:?path to the established nopidfd launcher required}
pidfd_source=${6:?path to the standalone pidfd probe source required}
validator=$(dirname -- "$(realpath -- "$0")")/validate-sanitizer-results.py
mkdir -p -- "$out"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
unset LD_LIBRARY_PATH LD_RUN_PATH LD_PRELOAD CC CXX CFLAGS CXXFLAGS LDFLAGS ASAN_OPTIONS LSAN_OPTIONS UBSAN_OPTIONS TSAN_OPTIONS
trap 'exit 143' TERM

run() {
    local name=$1 rc=0
    shift
    if [[ -f $out/$name.status ]]; then
        read -r rc <"$out/$name.status"
        printf '%s retained rc=%s\n' "$name" "$rc"
        return "$rc"
    fi
    if [[ -e $out/$name.log ]]; then
        mv -- "$out/$name.log" "$(mktemp "$out/$name.interrupted.XXXXXX.log")"
        if [[ -f $out/$name.xml ]]; then
            mv -- "$out/$name.xml" "$(mktemp "$out/$name.interrupted.XXXXXX.xml")"
        fi
    fi
    { printf 'Command:'; printf ' %q' "$@"; printf '\n'; "$@"; } >"$out/$name.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" >"$out/$name.status.tmp"
    mv -- "$out/$name.status.tmp" "$out/$name.status"
    printf '%s rc=%s\n' "$name" "$rc"
    return "$rc"
}

source_identity() {
    local dir
    for dir in "$src" "$candidate"; do
        [[ -z $(git -C "$dir" status --porcelain) ]] || return 1
        git -C "$dir" rev-parse HEAD HEAD^{tree} HEAD:native/src HEAD:native/include HEAD:native/tests HEAD:native/vendor || return
    done
    sha256sum "$launcher" "$pidfd_source" "$validator"
}

production_inputs() {
    # Qualification scripts and authored records are not production inputs.
    git -C "$src" diff --exit-code HEAD "$(git -C "$candidate" rev-parse HEAD)" -- \
        native/CMakeLists.txt native/cmake native/include native/src native/vendor
}

build_production() {
    local label=$1 tree=$2 cc=$3 cxx=$4 kind=$5 san=$6 flags=$7 provider=$8
    local build=$out/$label
    local xml_inventory=$out/$label.inventory.json
    run "$label-config" cmake -S "$tree/native" -B "$build" -G Ninja \
        "-DCMAKE_C_COMPILER=$cc" "-DCMAKE_CXX_COMPILER=$cxx" "-DCMAKE_BUILD_TYPE=$kind" \
        -DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON \
        "-DAMS_MEL_TEST_SANITIZER=$san" "-DCMAKE_C_FLAGS_DEBUG=$flags" "-DCMAKE_CXX_FLAGS_DEBUG=$flags" \
        -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
        "-DAMS_MEL_SHUTDOWN_IR_MOCK=$provider/libmock_ir_provider.so" \
        "-DAMS_MEL_SHUTDOWN_RF_MOCK=$provider/libmock_rf_provider.so" || return
    run "$label-build" cmake --build "$build" -j 3 || return
    run "$label-commands" ninja -C "$build" -t commands || return
    run "$label-inventory" bash -ec 'ctest --test-dir "$1" --show-only=json-v1 >"$2"' _ "$build" "$xml_inventory" || return
    run "$label-artifacts" sha256sum "$build/lib/libams_mel_c.so.0" "$build/test_production_shutdown" \
        "$provider/libmock_ir_provider.so" "$provider/libmock_rf_provider.so"
}

test_production() {
    local label=$1 path=$2 san=$3 status=0 mode=required
    local build=$out/$label trial=$label-$path
    local -a command=()
    if [[ $path == fallback ]]; then command+=("$launcher" 22); fi
    if [[ -n $san ]]; then mode=full-evidence; fi
    if [[ $san == thread || $san == *address* ]]; then command+=(setarch "$(uname -m)" -R); fi
    if [[ -n $san ]]; then
        command+=(env ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 TSAN_OPTIONS=halt_on_error=1)
    fi
    run "$trial" "${command[@]}" ctest --test-dir "$build" --no-tests=error --output-on-failure \
        --output-junit "$out/$trial.xml" -j 3 || status=$?
    if [[ ! -f $out/$trial.LastTest.log ]]; then
        cp -- "$build/Testing/Temporary/LastTest.log" "$out/$trial.LastTest.log" || return
    fi
    run "$trial-validation" python3 -I "$validator" "$out/$label.inventory.json" '.*' "$out/$trial.xml" "$status" "$mode" || return
    return "$status"
}

join_witnesses() {
    local family=$1 cc=$2 opt mode label status expected
    for opt in 0 1; do
        label=$family-join-o$opt
        run "$label-build" "$cc" -std=c11 "-O$opt" -g1 -fno-omit-frame-pointer -fsanitize=thread \
            -Wall -Wextra -Werror -pthread "$src/native/tests/tsan-runtime/join_probe.c" -o "$out/$label" || return
        for mode in join tryjoin clockjoin; do
            status=0 expected=0
            [[ $mode != clockjoin ]] || expected=66
            # A pseudo-terminal preserves the join status before the TSan exit.
            run "$label-$mode" env LC_ALL=C TSAN_OPTIONS=halt_on_error=1 script -qec \
                "$(printf '%q ' setarch "$(uname -m)" -R "$out/$label" "$mode")" /dev/null || status=$?
            [[ $status == "$expected" ]] || return 1
            grep -F "$mode status=0" "$out/$label-$mode.log" || return
            if [[ $mode == clockjoin ]]; then
                grep -F 'ThreadSanitizer: thread leak' "$out/$label-$mode.log" || return
            fi
        done
    done
}

finish() {
    local status=$?
    if [[ $status == 0 ]]; then status=$rc; fi
    printf '%s\n' "$status" >"$out/automated.status"
    printf 'NATIVE-QA-012-SHUTDOWN-COMPLETE rc=%s\n' "$status"
    exit "$status"
}

rc=0
trap finish EXIT
exec 9>"$out/.lock"
flock -n 9
identity=$(source_identity)
if [[ -f $out/identity.txt ]]; then [[ $(cat "$out/identity.txt") == "$identity" ]]; fi
printf '%s\n' "$identity" >"$out/identity.txt"
run production-inputs production_inputs
run pidfd-probe-build /usr/bin/gcc-14 -std=c11 -O2 -Wall -Wextra -Werror "$pidfd_source" -o "$out/pidfd-probe"
run pidfd-witness "$out/pidfd-probe"
run fallback-witness "$launcher" 22 "$out/pidfd-probe" fallback

provider=$matrix/gcc-debug/build/test-providers
for target in main candidate; do
    tree=$src
    [[ $target != candidate ]] || tree=$candidate
    build_production ordinary-$target "$tree" /usr/bin/gcc-14 /usr/bin/g++-14 Release '' -g "$provider"
    run "ordinary-$target-abi" readelf -W --dyn-syms -d -V "$out/ordinary-$target/lib/libams_mel_c.so.0"
done
run production-abi cmp "$out/ordinary-main/lib/libams_mel_c.so.0" "$out/ordinary-candidate/lib/libams_mel_c.so.0"
run retirement-pidfd gdb -nx -batch -return-child-result -ex 'set debuginfod enabled off' -ex 'set breakpoint pending on' \
    -ex 'break ppoll' -ex run -ex 'bt 4' -ex 'disable 1' -ex continue --args \
    "$out/ordinary-candidate/test_production_shutdown" "$provider/libmock_ir_provider.so" "$provider/libmock_rf_provider.so" retirement
run retirement-fallback gdb -nx -batch -return-child-result -ex 'set debuginfod enabled off' -ex 'set breakpoint pending on' \
    -ex 'break pthread_clockjoin_np' -ex run -ex 'bt 4' -ex 'disable 1' -ex continue --args \
    "$launcher" 22 "$out/ordinary-candidate/test_production_shutdown" "$provider/libmock_ir_provider.so" "$provider/libmock_rf_provider.so" retirement
for path in pidfd fallback; do
    grep -E '^#[0-9]+ .* in ams_mel_shutdown ' "$out/retirement-$path.log"
done
for path in pidfd fallback; do
    test_production ordinary-candidate "$path" '' || rc=1
done
for family in gcc clang; do
    cc=/usr/bin/gcc-14 cxx=/usr/bin/g++-14
    if [[ $family == clang ]]; then cc=/usr/bin/clang-19 cxx=/usr/bin/clang++-19; fi
    join_witnesses "$family" "$cc" || rc=1
    for variant in asan ubsan asan-ubsan tsan tsan-o1; do
        flags='-O0 -g1'
        case $variant in
            asan) san=address ;;
            ubsan) san=undefined ;;
            asan-ubsan) san=address,undefined ;;
            tsan) san=thread ;;
            tsan-o1) san=thread; flags='-O1 -g1' ;;
        esac
        label=$family-$variant
        build_production "$label" "$candidate" "$cc" "$cxx" Debug "$san" "$flags" \
            "$matrix/$label/build/test-providers" || { rc=1; continue; }
        for path in pidfd fallback; do
            status=0
            test_production "$label" "$path" "$san" || status=$?
            if [[ $status == 8 && $rc == 0 ]]; then rc=8; fi
            if [[ $status != 0 && $status != 8 ]]; then rc=1; fi
        done
    done
done
[[ $(source_identity) == "$identity" ]] || rc=1
exit "$rc"
