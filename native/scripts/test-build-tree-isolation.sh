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
    if [ -e "$1" ]; then
        sha256sum "$1" | cut -d' ' -f1
    else
        echo "MISSING:$1"
    fi
}

expect_same() {
    if [ "$2" = "$3" ]; then
        pass "$1 unchanged"
    else
        fail "$1 was rewritten ($2 -> $3)"
    fi
}

note '== A. Test tree first, then a production build =='
sh "$root/scripts/test.sh" >/dev/null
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
expected_total=$(ctest --test-dir "$tests" -N | sed -n 's/^Total Tests: //p')
test "$expected_total" -gt 0

sh "$root/scripts/build.sh" >/dev/null

expect_cache "$production" 'production tree' OFF
expect_cache "$tests" 'test tree after build.sh' ON
expect_same 'test facade' "$before_facade" "$(hash_of "$test_facade")"
expect_same 'test Navigation contract executable' "$before_navigation" \
    "$(hash_of "$navigation")"
expect_same 'test CMakeCache.txt' "$before_cache" "$(hash_of "$tests/CMakeCache.txt")"

note 'Running CTest from the test tree without rebuilding it'
if ctest --test-dir "$tests" --output-on-failure >"$tests/isolation-ctest.log" 2>&1; then
    total=$(sed -n 's/.*tests passed, .* out of \([0-9]*\)/\1/p' \
        "$tests/isolation-ctest.log" | tail -1)
    if [ "$total" = "$expected_total" ]; then
        pass "native suite $total/$expected_total"
    else
        fail "native suite reported $total tests (expected $expected_total)"
    fi
else
    fail "native suite failed after a production build; see $tests/isolation-ctest.log"
fi

note ''
note '== B. Production tree first, then a test build =='
sh "$root/scripts/build.sh" >/dev/null
expect_cache "$production" 'production tree' OFF
production_facade="$production/lib/libams_mel_c.so.0.1.0"
before_production_facade=$(hash_of "$production_facade")
before_production_cache=$(hash_of "$production/CMakeCache.txt")

sh "$root/scripts/test.sh" >/dev/null

expect_cache "$production" 'production tree after test.sh' OFF
expect_cache "$tests" 'test tree' ON
expect_same 'production facade' "$before_production_facade" \
    "$(hash_of "$production_facade")"
expect_same 'production CMakeCache.txt' "$before_production_cache" \
    "$(hash_of "$production/CMakeCache.txt")"

note ''
note '== C. Failpoint separation =='
# The completion probe is compiled only when failpoints are enabled. Inspect
# the actual facade instead of generator-specific flags.make metadata. A symbol
# read failure must not count as proof that production excludes the probe.
expect_failpoint() {
    if ! symbols=$(nm -D --defined-only --format=posix "$1"); then
        fail "cannot inspect dynamic symbols in $1"
        return
    fi
    if printf '%s\n' "$symbols" | grep -Eq '^ams_mel_test_completion_boundary(@[^ ]+)? '; then
        actual=present
    else
        actual=absent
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
if [ "$production" != "$tests" ]; then
    pass 'production and test trees are physically distinct'
else
    fail 'production and test trees resolve to the same directory'
fi

note ''
note ''
note '== E. Shutdown against a test-disabled facade =='
shutdown=$(mktemp -d)
trap 'rm -rf -- "$shutdown"' EXIT
if env -u LD_RUN_PATH cmake -S "$root" -B "$shutdown" \
        -DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON \
        -DAMS_MEL_SHUTDOWN_IR_MOCK="$tests/test-providers/libmock_ir_provider.so" \
        -DAMS_MEL_SHUTDOWN_RF_MOCK="$tests/test-providers/libmock_rf_provider.so" \
        -DCMAKE_BUILD_TYPE=Debug && \
   env -u LD_RUN_PATH cmake --build "$shutdown" --parallel 2 && \
   ctest --test-dir "$shutdown" --output-on-failure; then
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
