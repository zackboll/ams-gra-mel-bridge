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
  The complete GCC TSan build passes at the previously failing `-O1`; a
  separate GCC RelWithDebInfo TSan build of `mock_ir_provider` also passes
  at `-O2 -g -DNDEBUG`. No vendor edit, diagnostic suppression or warning
  demotion.

## Reproduction

Run from a clean checkout with GCC, Clang with matching compiler-rt, GNU ld,
Ninja, Python, Bash and CMake. Use distinct build trees. On the qualification
host `setarch x86_64 -R` is available; the runner does not hide a layout or
runtime startup failure if that invocation cannot run.

```sh
root=/home/zboll/git/ams-native-qa-011
runner="$root/native/scripts/qualify-sanitizer-builds.sh"
bash -n "$runner" && mkdir -p "$root/build/qa011"
run=$(mktemp -d "$root/build/qa011/repro.XXXXXXXX")
out="$run/matrix"
systemd-run --user --unit="native-qa-011-${run##*/}" --property=Type=exec \
  --setenv="PATH=$PATH" \
  --property="StandardOutput=append:$run/matrix.log" \
  --property="StandardError=append:$run/matrix.log" \
  /bin/bash "$runner" "$out" e32babb55734d4fca027a39c6c4fe158159da596
tail -F "$run/matrix.log"
```

The runner compares the complete executable and CTest registration inventories
with exact main, then records link commands, compiler flags, binary hashes,
JUnit results and raw logs. Sanitizer Debug is `-O0 -g1`; the additional TSan
lane uses `-O1 -g1`. Ordinary Debug and Release use the CMake defaults. ASan
uses `detect_leaks=1:halt_on_error=1`, including with UBSan combined; TSan
uses `halt_on_error=1`; UBSan uses `halt_on_error=1:print_stacktrace=1`.
Clang C mains still compile as C and use the C++ sanitizer driver at link
time because they load instrumented C++ providers and the facade.
For manual configuration use `-DAMS_MEL_TEST_SANITIZER=address`, `undefined`,
`address,undefined`, or `thread` with `-DAMS_MEL_BUILD_TESTS=ON`. Use this
option rather than adding a raw `-fsanitize=thread` to a Clang build: the
option selects shared compiler-rt for the four allocation executables.
Do not put a sanitizer tree in either of the repository's default native
build directories. No sanitizer settings are installed or propagated to
downstream consumers of the ordinary library. Configure controls confirmed
that ordinary tests-disabled production cannot enable this option, and that
`leak` alone is rejected (the required ASan lane runs with LSan enabled).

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

### QA-012 entry criteria

1. QA-011 is independently reviewed and merged. Recheck exact main and
   use fresh, disjoint build trees with recorded compiler/runtime identities.
2. Build every ordinary and sanitizer lane and reconcile the full target and
   CTest inventories before running. Keep ASan and LSan enabled together and
   preserve first-run logs, including failures and not-run cases.
3. Run the entire sanitizer suite without exclusions or suppressions.
   Separately exercise both shutdown paths. Confirm any upgraded TSan
   runtime's `pthread_clockjoin_np` accounting with the standalone probe;
   a matching known signature on the old runtime is not a waived failure.
4. Reconcile remaining diagnostics and unexplained results before claiming
   complete qualification. This task does not authorize a shutdown redesign.

### Repository gate commands

The shutdown and ABI commands used separate tests-disabled Release builds
of exact main and candidate, with `-DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`
and the exact `AMS_MEL_SHUTDOWN_IR_MOCK` and `AMS_MEL_SHUTDOWN_RF_MOCK`
paths from the GCC Debug test tree. `cmp` compared the two real shared
libraries; `readelf -W --dyn-syms -d -V` recorded exports, SONAME and version
requirements. `ctest -R '^production_shutdown_' --no-tests=error` ran both
normally and through the QA-009 seccomp launcher (`nopidfd 22`). For the
instrumented comparison the same shutdown regression was configured with
`-DAMS_MEL_TEST_SANITIZER=thread` and the corresponding instrumented mock
DSOs, with the runtime options above.

`make test-policy` and `env GITHUB_EVENT_NAME=pull_request MEL_BASE=<main>
MEL_HEAD=<candidate> MEL_BUILD=<local-two-parent-merge> MEL_PR=local make
check-mel-api-coverage-delta` ran on the clean prospective merge. Python and
Rust used `make -o test-native test-python` / `test-rust` with `TEST_TREE`
pointing to the exact built GCC Debug artifacts; `make check` independently
checked the default native build, build-tree isolation, Ada and source
format. The documentation build invokes `docs/tools/docs_ci.py build`
through `alr -n -s <pinned-settings> -C docs/toolchain exec` with the pinned
enhancer interpreter and GNATdoc prefix.

## Qualification record

- Native matrix build source `fb429733109b89efab1b14bfbf0a83343b511af1`
  (tree `570a9010460b5c4e4c9bc954c584c3cc301ac21a`, native tree
  `b112554c25be6cf9997c0ac4deaeaee2a7c29582`). The follow-up changes only
  evidence metadata, this document, and runner termination handling;
  build inputs are unchanged. Production, policy and language gates used
  `4061418db3718d151a352d446c70e6f8f146f13b` or its exact two-parent
  prospective merge. Final docs and history-aware delta use the delivery tree.
- Debian GCC/G++ `14.2.0-19`, with `libasan.so.8.0.0`, `liblsan.so.0.0.0`,
  `libubsan.so.1.0.0`, `libtsan.so.2.0.0`, and libstdc++ `6.0.33` (Build ID
  `133b71e0013695cc7832680a74edb51008c4fc4c`). Debian Clang `19.1.7` and
  compiler-rt `1:19.1.7-3+b1`; GNU ld `2.44`; glibc `2.41-12+deb13u6`;
  CMake `3.31.6`; Ninja `1.12.1`; Linux `6.12.122+deb13-amd64`, x86-64.
  GCC uses shared sanitizer runtimes; Clang puts compiler-rt in the
  executable except for the four shared-runtime TSan targets. Compiler,
  runtime and artifact hashes, `CMakeCache.txt`, `compile_commands.json`,
  `executable-targets.txt`, `ctest-inventory.json`, and expanded Ninja
  commands are retained in or alongside each lane under `build/qa011/matrix`.
- The initial runner was interrupted in the first GCC TSan build. Its
  incomplete output and five complete GCC lanes were preserved. The
  systemd user service resumed the incomplete Ninja build and ran the
  outstanding lanes without rerunning completed tests. All failure logs
  remain under `/home/zboll/git/ams-native-qa-011/build/qa011`.

### Native builds and tests

Ordinary Release used `-O3 -DNDEBUG`; Debug used `-g`. Sanitized
lanes used `-fno-omit-frame-pointer -fno-sanitize-recover=all` and
the matching `-fsanitize=` at compile and link. The four ordinary runs
select the entire registered suite. `compatibility` selects the four
allocation tests, Stream, Image candidate contract and Hot Region domain,
Track metadata, and C2 `concurrent-graphs`. `rf-qa010a` is the original
179-case RF selection; `historical` is the nine-case TSan diagnostic
selection. None is a substitute for QA-012’s full sanitizer test runs.

| Lane | Build rc | Executables / registered tests | Selection | Executed / failed / skipped / selected not run | Unselected |
| --- | ---: | ---: | --- | ---: | ---: |
| gcc-debug | 0 | 145 / 1,679 | full (CTest 0) | 1679 / 0 / 0 / 0 | 0 |
| gcc-release | 0 | 145 / 1,679 | full (CTest 0) | 1679 / 0 / 0 / 0 | 0 |
| gcc-asan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| gcc-asan | 0 | 145 / 1,679 | rf-qa010a (CTest 0) | 179 / 0 / 0 / 0 | 1500 |
| gcc-ubsan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| gcc-asan-ubsan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| gcc-tsan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| gcc-tsan | 0 | 145 / 1,679 | historical (CTest 8) | 9 / 4 / 0 / 0 | 1670 |
| gcc-tsan-o1 | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| clang-debug | 0 | 145 / 1,679 | full (CTest 0) | 1679 / 0 / 0 / 0 | 0 |
| clang-release | 0 | 145 / 1,679 | full (CTest 0) | 1679 / 0 / 0 / 0 | 0 |
| clang-asan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| clang-asan | 0 | 145 / 1,679 | rf-qa010a (CTest 0) | 179 / 0 / 0 / 0 | 1500 |
| clang-ubsan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| clang-asan-ubsan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| clang-tsan | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |
| clang-tsan | 0 | 145 / 1,679 | historical (CTest 8) | 9 / 4 / 0 / 0 | 1670 |
| clang-tsan-o1 | 0 | 145 / 1,679 | compatibility (CTest 0) | 9 / 0 / 0 / 0 | 1670 |

### Native runtime failures (not waived)

| Lane / selection | Case | Observed diagnostic |
| --- | --- | --- |
| gcc-tsan-historical | `rf-product-rx-negative-no-library-pin` | finished unjoined worker at child exit; parent rejects status |
| gcc-tsan-historical | `rf-product-rx-negative-no-exact-lvalue` | finished unjoined worker at child exit; parent rejects status |
| gcc-tsan-historical | `rf-product-rx-negative-old-close-order` | finished unjoined worker at child exit; parent rejects status |
| gcc-tsan-historical | `ir_image_control_contract` | finished unjoined worker at child exit; parent rejects status |
| clang-tsan-historical | `rf-product-rx-negative-no-library-pin` | finished unjoined worker at child exit; parent rejects status |
| clang-tsan-historical | `rf-product-rx-negative-no-exact-lvalue` | finished unjoined worker at child exit; parent rejects status |
| clang-tsan-historical | `rf-product-rx-negative-old-close-order` | finished unjoined worker at child exit; parent rejects status |
| clang-tsan-historical | `ir_image_control_contract` | finished unjoined worker at child exit; parent rejects status |

The separate five-case declared-retention selection ran once per TSan
compiler (CTest `-R '^(c2_finish_exception_[12]|ir_camera_protect_finish_failure|rf-job-modulations|rf-product-rx-direct8-sync-callback)$'`).
Counts are executed / failed / skipped / selected not run; 1,674 were unselected.

| Compiler | TSan declared-retention run |
| --- | --- |
| gcc | 5 / 0 / 0 / 0; CTest 0 |
| clang | 5 / 0 / 0 / 0; CTest 0 |

### Shutdown, ABI, and repository gates

| Gate | Result |
| --- | --- |
| `policy` | rc 0 |
| `coverage-delta` | rc 0 |
| `production-inputs` | rc 0 |
| `production-abi` | rc 0 |
| `shutdown-pidfd` | rc 0; 25 / 0 / 0 / 0 executed / failed / skipped / not run |
| `shutdown-fallback` | rc 0; 25 / 0 / 0 / 0 executed / failed / skipped / not run |
| `newlines` | rc 0 |
| Python (`make -o test-native test-python`) | rc 0; 1,520 tests passed against the GCC Debug artifacts. |
| `make -o test-native test-rust` | rc 0 |
| `make check` | rc 0 |
| `alr -n -C ada build` | rc 0 |
| `alr -n -C ada/tests run` | rc 0 |

Standalone controls (success `0`; TSan diagnostic exit `66`):

| Compiler | Join / tryjoin / clockjoin | Child joined / unjoined | Exception concurrent / ordered / drop before copy |
| --- | --- | --- | --- |
| gcc | 0 / 0 / 66 | 0 / 66 | 66 / 0 / 0 |
| clang | 0 / 0 / 66 | 0 / 66 | 0 / 0 / 0 |

Only `pthread_clockjoin_np` lacks an interceptor among these three join
calls. The raw join control records the pthread return before process
exit. The production tests use the same unmodified retirement code;
the QA-009 `nopidfd 22` launcher forces `EINVAL` without modifying it.
The same-host standalone pidfd control observed a valid thread
pidfd ordinarily and `EINVAL` under the launcher.

| Production TSan (`AMS_MEL_BUILD_TESTS=OFF`) | Pidfd | Forced fallback |
| --- | --- | --- |
| gcc | 3 / 0 / 0 / 0; CTest 0 | 3 / 2 / 0 / 0; CTest 8 |
| clang | 3 / 0 / 0 / 0; CTest 0 | 3 / 2 / 0 / 0; CTest 8 |

| Production diagnostic | Case | Observation |
| --- | --- | --- |
| GCC and Clang forced fallback | `production_shutdown_retirement` | Finished joinable worker reported by TSan on the clock-join path |
| GCC and Clang forced fallback | `production_shutdown_workers-concurrent` | Same clock-join accounting signature; not a clean run |

Both deliberately disabled-injection controls failed as intended (exit 1)
against the same GCC Debug facade. The unmodified fixtures retained
all original status, recovery, and ownership assertions.

Raw per-command results are in `matrix`, `gates-resume`,
`languages-resume`, and `shutdown-tsan-resume`. Both the ordinary and
instrumented production CTests use separately built mock DSOs. The
instrumented production selection is `retirement`, `workers-concurrent`,
and `repeated`, not all 25 ordinary shutdown cases. Pinned documentation
manifest and final exact-tree history-aware delta are recorded with the
delivery identities rather than used to certify a self-changing document.

## Integration against refreshed main

- Qualified base: `e32babb55734d4fca027a39c6c4fe158159da596`.
- Refreshed base: `5494c97ecc29b7009ed072ef86dc34aa9b5e287e`, tree
  `773ba4bcba740f22ada67f20052f4e192a2872be`, containing PRs #392 and #393.
- Integrated runtime candidate: `adbe04fc31c045959975d09b50bf7d6f58fa43cf`,
  tree `6b0881c80fa4ad31011b509120c7c30f342d6e41`, native subtree
  `43fc729a9af70236206f5032476061f45b21a044`. See the delivery refresh below
  for the final base and identity records.

The merge preserved both independent edits in `native/CMakeLists.txt` and
`native/tests/mock_provider.cpp`. Main changed `ir_stacked.cpp`'s handling
of header-queue saturation, added StackedImage mock behavior and four CTest
cases, changed the Stacked listener test and retention manifest, and added
the manual GigE test factory/witness. It also changed Ada StackedImage tests
and Rust Image/StackedImage detach code, examples and tests, with their two
source-only coverage records and feature notes. It did not change public
C headers, vendor inputs, RF code, shutdown implementation, standalone
probes, toolchain pins, or the Image mock unit touched by QA-011. Strict
coverage accepts the unchanged QA-011 checkpoints; the Stacked mock unit
and added CTest registrations are owned by IRMEL-ADA-063.

The original matrix, RF ASan/LSan results, allocation negative controls,
and standalone diagnostic probes remain evidence for their recorded inputs.
The RF selection and assertions are unchanged, but the linked facade changed
at the Stacked slice, so the original leak-enabled RF results are not labeled
as runs of the new binary. The integration run rebuilds the affected native
slice, including representative instrumented builds on both toolchains,
and reruns production parity, ordinary shutdown and language gates. It
does not repeat the full sanitizer matrix or claim a fresh full sanitizer
campaign. Original logs and JUnit files remain untouched; 395 original
evidence files are indexed in `integration/qualified-evidence.sha256`.

The preserved fallback CTest results are **8** for both compilers: two of
three failed (`retirement`, `workers-concurrent`), and `repeated` passed.
Both ordinary pidfd and forced-fallback shutdown passed on the qualified
tree, and the GDB witness observed a real pidfd and forced `-EINVAL`.
The integration witness ran the same standalone probe under a pseudo-terminal
so the `clockjoin status=0` line was flushed before TSan exit. Both runtimes
then diagnosed a thread leak and exited **66**. The symbol inspection and
the successful `join`/`tryjoin` controls distinguish missing timed-join
accounting from a failed join. The production fallback runs remain failures,
not waived tests or evidence that the fallback is sanitizer-clean. F1 is
partially corrected. No shutdown code or interception policy changed.

### Integration-sensitive gates

| Gate | Result on the integrated runtime candidate |
| --- | --- |
| GCC Release full native (`ctest --test-dir build/qa011/integration/gcc-release -j6 --output-on-failure`) | 1,683/1,683 passed; all 145 executable targets; four registrations added, none removed. |
| GCC TSan `-O1 -g1`, Clang TSan `-O0 -g1`, Clang ASan+UBSan `-O0 -g1` with LSan | Each rebuilt the facade, IR mock and affected C/C++ fixtures and passed 22/22; 1,661 unselected per profile. Covered all four new Stacked tests, existing Stacked automatic release, Image candidate/Hot Region, and the four allocation fixtures. |
| Tests-disabled GCC Release ABI (`readelf -W --dyn-syms -d -V`, `cmp`) | Refreshed main and candidate DSOs byte-identical; SHA-256 `8c655d1747a96ca7e32c7431be8151dc1e69f807cf84d54905aa628fd808b7d0`. |
| Tests-disabled ordinary shutdown, with renewed mock DSOs | Pidfd 25/25; forced `EINVAL` fallback 25/25. |
| Rust workspace (`make -o test-native test-rust`) | 1,226 passed, 22 ignored by the existing Rust suite. |
| Python (`make -o test-native test-python`) | 1,520 passed against the integrated facade and mocks. |
| Ada and isolation | `make check-ada-format`, `make test-build-isolation`, `make test-ada`, `alr -n -C ada build`, and `alr -n -C ada/tests run` passed. |
| Coverage and merge | Strict MEL/IR source validation and exact-main coverage delta passed on the prospective integration tree. No semantic delta; no denominator, exclusion, limitation, qualification or decision changes. The existing QA-011 source-only checkpoint needed no rewrite. |

All commands and JUnit records are under `build/qa011/integration`. The
initial focused combined-sanitizer build used a comma in its build directory
name, which GNU ld parsed as a separator in the version-script option. Its
failure log is retained. The new, hyphenated build path fixed the local
invocation without changing compiler flags, code, or tests.

### Delivery refresh after PR #395

Final base `02c16dac43bfe7ab6425630279bd5d2a41513f06` (tree
`1c14c7b2b46c57eeef86cb03c651ec2c017fc2fb`) adds a manual GigE Image
factory and GDB script, a manually selected Ada witness, and that feature's
coverage record and documentation. The clean merge is
`4e2ac692705710e69a5e44718bc92ccb8566ecbc` (tree
`8515f660e77dfe0076f0417051624ccd35d4846c`). No CMake or GPR entry point,
ordinary test input, production source, toolchain pin, or QA-011 checkpoint
changed. The new manual witness was not executed as part of QA-011. The
integration runtime, ABI, and language results above are reused for the
unchanged build inputs. Ada formatting and source policy are rechecked;
strict coverage, the exact-main delta and pinned docs are verified on the
final tree. The delivered HEAD, prospective merge tree and documentation
manifest are recorded in the PR and `build/qa011/integration/final-395`.

### R1 — Fail-closed qualification reporting

R1 addresses the independent review of PR #396. The runner records the raw
CTest/launcher status and validates JUnit separately. Only exit `8` with a
complete, consistent result and a TSan report for each normally failed case
can remain diagnostic, and only for the `historical` selection. The runner
retains the nonzero raw status, JUnit and logs and prints `review required`.
It does not treat a failed mandatory selection as diagnostic.

The validator checks the exact selected test names, rejects duplicates,
compares suite totals to testcase results, and cross-checks those results
against the raw exit status. Missing or malformed evidence, incomplete or
skipped tests, timeouts, abnormal termination, non-TSan failures, TSan
startup failures, launcher errors, and sanitizer output in passing cases
fail qualification. The validation itself cannot be disabled by Python's
optimization environment.

- Focused runner controls: `python3 -W error -m unittest discover -s
  native/scripts -p test_qualify_sanitizer_builds.py -v`. These run the shell
  supervisor against isolated tool fixtures and check both process status
  and the final marker without invoking a native campaign.
- Read-only replay: the R1 validator accepted all 18 archived matrix JUnit
  files with their original selection and exit status. Both historical TSan
  reports still show 9 executed, 5 passed, 4 failed, no skips, and raw CTest
  `8`. The 395-file original evidence checksum index still matches. The
  separate forced-fallback TSan failures, partial F1 correction and
  unresolved F-R1-2 are unchanged.
- R1 changes only qualification reporting, its controls and this ledger.
  CMake, compiled sources, native test assertions, production ABI and
  language inputs are unchanged from `f0d258d8`; those results are reused.
  The 14-lane matrix was not restarted. Policy, exact-main coverage and
  pinned documentation artifacts for R1 are recorded in `build/qa011/r1`.
