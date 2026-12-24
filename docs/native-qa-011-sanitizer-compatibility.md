# NATIVE-QA-011 — GCC/Clang native sanitizer build compatibility

This is mock-provider build-compatibility work, not complete sanitizer
qualification. The starting main was `e32babb55734d4fca027a39c6c4fe158159da596`
(tree `bd7de3d123a97dc6c7f13c76af32d2e6d5d36dae`), containing PR #391's
merge `f193ec5e55f09959f5a8f215b2edec4b05481e4a`. Open PR #388 did not touch
these files at initialization. No public interface or coverage decision changes.

## Reproduced build failures and changes

- **F6:** Debian Clang 19.1.7's static C++ TSan archive emits strong scalar
  and array `new` and sized and unsized `delete` definitions. All four
  allocation test executables define the same operators by design. Untouched
  main failed to link all four; this is not a compiler-generated duplicate.
  Only these four executables select Clang's shared TSan runtime with a build
  RUNPATH. All fixture, provider and facade object files remain instrumented.
  The fixture's allocator still calls intercepted `malloc`/`free`. Two
  assertions now explicitly require failure injection in cases that could
  otherwise pass with an inactive override (Buffer and session diagnostics).
- **F7:** GCC 14.2 reproduced the `-O1` TSan `-Werror=stringop-overread`
  in libstdc++ vector assignment, inlined through `FrameHeader::setFlags`.
  The Image mock now constructs the same one-element vector directly with
  its final flag. The first malformed frame still has exactly `{99}` and
  ordinary frames still have `StareSnapshot`. `ImageFlag` has a fixed
  `uint32_t` base; this is not the old invalid `HotRegionTypeEnum` fixture.
  The focused GCC build of the IR mock passes at the previously failing
  optimization. No vendor edit, diagnostic suppression or warning demotion.

## Reproduction

Run from a clean checkout with GCC, Clang with matching compiler-rt, GNU ld,
Ninja, Python, Bash and CMake. Use distinct build trees. On the qualification
host `setarch x86_64 -R` is available; the runner does not hide a layout or
runtime startup failure if that invocation cannot run.

```sh
root=/home/zboll/git/ams-native-qa-011
runner="$root/native/scripts/qualify-sanitizer-builds.sh"
out="$root/build/qa011/matrix"
bash -n "$runner"
nohup bash "$runner" "$out" e32babb55734d4fca027a39c6c4fe158159da596 \
  >"$root/build/qa011/matrix.log" 2>&1 </dev/null &
tail -F "$root/build/qa011/matrix.log"
```

The runner compares the complete executable and CTest registration inventories
with exact main, then records link commands, compiler flags, binary hashes,
JUnit results and raw logs. Sanitizer Debug is `-O0 -g1`; the additional TSan
lane uses `-O1 -g1`. Ordinary Debug and Release use the CMake defaults. ASan
uses `detect_leaks=1:halt_on_error=1`, including with UBSan combined; TSan
uses `halt_on_error=1`; UBSan uses `halt_on_error=1:print_stacktrace=1`.
Clang C mains still compile as C and use the C++ sanitizer driver at link
time because they load instrumented C++ providers and the facade.

## Remaining diagnostic boundaries

- **F1 remains partially corrected.** The pidfd path joins with
  `pthread_tryjoin_np`; the bounded, force-testable `pthread_clockjoin_np`
  path remains unchanged. The installed GCC and Clang 19 runtimes export
  `pthread_tryjoin_np` interceptors but no `pthread_clockjoin_np` interceptor.
- The historical exception-message signature concerns ordering through
  uninstrumented libstdc++ exception ownership operations (QA-009), not a
  proven defect in the diagnostic buffer. A different stack needs its own
  classification. No synchronization has been added to hide this one.
- Retained graphs and deliberate `_exit` children are distinct from
  successful-join accounting. Expected child statuses remain mandatory;
  a sanitizer's own exit code does not satisfy them.
- QA-006 replaced the out-of-domain, non-fixed `HotRegionTypeEnum` input
  with tests for the complete defined domain. This did not change vendored
  code or promise safe handling of arbitrary undefined provider values.
- **F-R1-2 remains unresolved.** No original stack or core exists, and a
  current passing GCC ASan run does not establish the cause or a fix.

QA-012 requires independent review and merge of this task, fresh exact-main
source and runtime identities, complete inventories against all required
lanes without suppressions or skipped tests, and explicit dispositions for
remaining diagnostics. This task does not authorize a shutdown redesign.
