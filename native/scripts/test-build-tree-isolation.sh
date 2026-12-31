#!/bin/sh
# Regression guard for native production/contract-test build-tree isolation.
#
# Production (native/build, AMS_MEL_BUILD_TESTS=OFF) and contract-test
# (native/build-tests, AMS_MEL_BUILD_TESTS=ON) builds must never share a mutable
# CMake build directory.  Before the split, native/scripts/build.sh silently
# reconfigured the same tree used by CTest, compiling the deterministic
# AMS_MEL_ENABLE_TEST_FAILPOINTS barriers out from under an in-flight test run.
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
# Derive both directories from the shared selector rather than repeating the
# paths here, so this regression always exercises the directories the
# production and test scripts actually use.
. "$root/scripts/build-tree.sh"
ams_mel_select_tree production
production="$ams_mel_build_dir"
ams_mel_select_tree tests
tests="$ams_mel_build_dir"
failures=0

note() { printf '%s\n' "$*"; }
pass() { printf 'ok   %s\n' "$*"; }
fail() { printf 'FAIL %s\n' "$*" >&2; failures=$((failures + 1)); }

same_tree() {
    [ "$production" = "$tests" ] || [ "$production" -ef "$tests" ]
}

# Reject aliases before a wrapper can reset the other tree's cache.
if same_tree; then
    fail 'production and test trees resolve to the same directory'
    exit 1
fi

scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

cache_value() {
    sed -n "s/^$2:BOOL=//p" "$1/CMakeCache.txt"
}

expect_cache() {
    actual=$(cache_value "$1" AMS_MEL_BUILD_TESTS)
    if [ "$actual" = "$3" ]; then
        pass "$2 AMS_MEL_BUILD_TESTS=$3"
    else
        fail "$2 AMS_MEL_BUILD_TESTS=$actual (expected $3)"
    fi
}

hash_of() {
    digest=$(sha256sum "$1") || return 1
    printf '%s\n' "${digest%% *}"
}

expect_same() {
    if ! current=$(hash_of "$3"); then
        fail "cannot fingerprint $1 after the opposite build"
    elif [ "$2" = "$current" ]; then
        pass "$1 unchanged"
    else
        fail "$1 was rewritten ($2 -> $current)"
    fi
}

# CTest may return success for skipped or disabled tests. Compare the exact
# pre-build inventory with the IDs that actually report Passed. Use CTest's
# text reports so this works with the project's minimum CMake (3.20).
record_inventory() {
    LC_ALL=C ctest --test-dir "$1" -N >"$scratch/list" || return 1
    sed -nE 's/^[[:space:]]*Test +#([0-9]+): (.*)$/\1 \2/p' \
        "$scratch/list" >"$scratch/expected" || return 1
    listed=$(sed -n 's/^Total Tests: //p' "$scratch/list") || return 1
    [ "$listed" -eq "$(wc -l <"$scratch/expected")" ] || return 1
    [ -s "$scratch/expected" ] && LC_ALL=C sort -o "$scratch/expected" "$scratch/expected"
}

run_inventory() {
    if ! LC_ALL=C ctest --test-dir "$1" --parallel 1 --no-tests=error \
            --output-on-failure >"$2" 2>&1; then
        cat "$2"
        return 1
    fi
    sed -nE 's/^[[:space:]]*[0-9]+\/[0-9]+ Test +#([0-9]+): (.*[^[:space:]]) +\.+ +Passed +[0-9.]+ sec$/\1 \2/p' \
        "$2" >"$scratch/passed" || return 1
    LC_ALL=C sort -o "$scratch/passed" "$scratch/passed" || return 1
    if ! diff -u "$scratch/expected" "$scratch/passed"; then
        cat "$2"
        return 1
    fi
    cat "$2"
}

note '== A. Test tree first, then a production build =='
sh "$root/scripts/test.sh" --build-only
expect_cache "$tests" 'test tree' ON

test_facade="$tests/lib/libams_mel_c.so.0.1.0"
navigation="$tests/test_ir_navigation"
for artifact in "$test_facade" "$navigation"; do
    if [ -f "$artifact" ]; then
        pass "test artifact present: ${artifact#$root/}"
    else
        fail "missing test artifact: ${artifact#$root/}"
    fi
done

before_facade=$(hash_of "$test_facade")
before_navigation=$(hash_of "$navigation")
before_cache=$(hash_of "$tests/CMakeCache.txt")
if ! record_inventory "$tests"; then
    fail 'cannot discover a nonempty native test inventory'
    exit 1
fi

note 'Building production after the test-tree build'
sh "$root/scripts/build.sh"

expect_cache "$production" 'production tree' OFF
expect_cache "$tests" 'test tree after build.sh' ON
expect_same 'test facade' "$before_facade" "$test_facade"
expect_same 'test Navigation contract executable' "$before_navigation" \
    "$navigation"
expect_same 'test CMakeCache.txt' "$before_cache" "$tests/CMakeCache.txt"

note 'Running CTest from the test tree without rebuilding it'
if run_inventory "$tests" "$tests/isolation-ctest.log"; then
    total=$(wc -l <"$scratch/expected")
    pass "native suite $total/$total"
else
    fail "native suite failed or did not pass the complete inventory after a production build; see $tests/isolation-ctest.log"
fi

note ''
note '== B. Production tree first, then a test build =='
sh "$root/scripts/build.sh"
expect_cache "$production" 'production tree' OFF
production_facade="$production/lib/libams_mel_c.so.0.1.0"
before_production_facade=$(hash_of "$production_facade")
before_production_cache=$(hash_of "$production/CMakeCache.txt")

note 'Building the test tree after the production build'
sh "$root/scripts/test.sh" --build-only

expect_cache "$production" 'production tree after test.sh' OFF
expect_cache "$tests" 'test tree' ON
expect_same 'production facade' "$before_production_facade" \
    "$production_facade"
expect_same 'production CMakeCache.txt' "$before_production_cache" \
    "$production/CMakeCache.txt"

note ''
note '== C. Failpoint separation =='
# The completion probe is compiled only when failpoints are enabled. Inspect
# the actual facade instead of generator-specific flags.make metadata. A symbol
# read failure must not count as proof that production excludes the probe.
expect_failpoint() {
    if ! symbols=$(nm -D --defined-only --format=posix "$1") || [ -z "$symbols" ]; then
        fail "cannot inspect dynamic symbols in $1"
        return
    fi
    if printf '%s\n' "$symbols" | grep -Eq '^ams_mel_test_completion_boundary(@[^ ]+)? '; then
        actual=present
    elif [ "$?" -eq 1 ]; then
        actual=absent
    else
        fail "cannot match completion failpoint in $1"
        return
    fi
    if [ "$actual" = "$2" ]; then
        pass "completion failpoint is $actual in ${1#$root/}"
    else
        fail "completion failpoint is $actual in ${1#$root/} (expected $2)"
    fi
}

expect_failpoint "$test_facade" present
expect_failpoint "$production_facade" absent

note ''
note '== D. Cross-tree acceptance =='
# Both caches must be readable simultaneously in their opposite modes, and
# neither script may delete the other tree.
if [ -f "$production/CMakeCache.txt" ] && [ -f "$tests/CMakeCache.txt" ]; then
    pass 'both build trees coexist'
else
    fail 'a build script removed the other build tree'
fi
if same_tree; then
    fail 'production and test trees resolve to the same directory'
else
    pass 'production and test trees are physically distinct'
fi

note ''
note '== E. Shutdown against a test-disabled facade =='
shutdown="$scratch/shutdown"
if env -u LD_RUN_PATH cmake -S "$root" -B "$shutdown" \
        -DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON \
        -DAMS_MEL_SHUTDOWN_IR_MOCK="$tests/test-providers/libmock_ir_provider.so" \
        -DAMS_MEL_SHUTDOWN_RF_MOCK="$tests/test-providers/libmock_rf_provider.so" \
        -DCMAKE_BUILD_TYPE=Debug && \
   env -u LD_RUN_PATH cmake --build "$shutdown" --parallel 2 && \
   record_inventory "$shutdown" && \
   run_inventory "$shutdown" "$scratch/shutdown-ctest.log"; then
    pass 'production shutdown regression'
else
    fail 'production shutdown regression'
fi

if [ "$failures" -eq 0 ]; then
    note 'PASS: native production and contract-test build trees are isolated'
    exit 0
fi
note "FAIL: $failures build-tree isolation check(s) failed"
exit 1
