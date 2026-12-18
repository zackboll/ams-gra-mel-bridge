#!/bin/sh
# NATIVE-QA-004: classify the installed ThreadSanitizer runtime(s).
# Usage: native/tests/tsan-runtime/run_probes.sh [repetitions] [compiler ...]
# Defaults: 100 repetitions, compilers "gcc clang-19". Output directory is
# $AMS_MEL_TSAN_PROBE_DIR (default: a fresh mktemp directory). Not part of
# ordinary builds: it requires the TSan runtimes and makes no provider calls.
# The script reports observations; it never suppresses or tolerates a report.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
reps=${1:-100}
[ "$#" -gt 0 ] && shift
compilers=${*:-gcc clang-19}
out=${AMS_MEL_TSAN_PROBE_DIR:-$(mktemp -d)}
mkdir -p "$out"
echo "probe directory: $out"
uname -srm
ldd --version 2>&1 | head -n 1
for cc in $compilers; do
    "$cc" --version | head -n 1
    for probe in c11_thread_probe join_probe; do
        for opt in -O0 -O1; do
            exe="$out/$probe-$cc$opt"
            "$cc" -std=c11 $opt -g -fno-omit-frame-pointer -fsanitize=thread \
                -Wall -Wextra -Werror -pthread "$here/$probe.c" -o "$exe"
            case $probe in
                c11_thread_probe) modes="c11 posix helper" ;;
                *) modes="join tryjoin clockjoin" ;;
            esac
            for mode in $modes; do
                pass=0; segv=0; leak=0; other=0; i=0
                while [ "$i" -lt "$reps" ]; do
                    i=$((i + 1))
                    if TSAN_OPTIONS=halt_on_error=1 "$exe" "$mode" >"$out/last.log" 2>&1; then
                        pass=$((pass + 1))
                    elif grep -q 'SEGV on unknown address 0x000000000018' "$out/last.log"; then
                        segv=$((segv + 1))
                    elif grep -q 'ThreadSanitizer: thread leak' "$out/last.log"; then
                        leak=$((leak + 1))
                    else
                        other=$((other + 1)); cp "$out/last.log" "$out/other-$cc$opt-$mode-$i.log"
                    fi
                done
                echo "$cc $opt $probe $mode: pass=$pass segv0x18=$segv thread-leak=$leak other=$other /$reps"
            done
        done
    done
done
