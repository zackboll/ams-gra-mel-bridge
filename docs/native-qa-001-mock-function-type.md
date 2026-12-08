# NATIVE-QA-001 — Scheduling mock delivery function type

## Reproduction and diagnosis (before the correction)

Unchanged main: `5f224d1c932fd0ec67f335a79586cba238152a8d`, tree
`6c0412fdca7463748cdc6e9f6a5c17d54d5d1528`. REPO-QA-001 (#272, merge
`e13782c562051b8a3f2c32a6bb3cc1cf63cad398`) was merged and ancestral;
the repository final-newline gate passed. GitHub reported #269 already
merged (`1497d58bb36d152dc425437f9fde5c84dddd704b`); neither that PR nor its
branch was changed. No overlapping corrective branch or open PR was found.
Open #273 also edits the mock provider, but for standalone Disable, not
report delivery; #271 concerns documentation tooling.

CTest registration identified `ir_scheduling_track_delayed`,
`ir_scheduling_track_closure`, `ir_scheduling_track_observer-close` and
`ir_scheduling_track_resource` before filtering. On this main, all four
reported the same diagnostic and stack (sample from `delayed`; `<base>`
and `<build>` abbreviate the baseline worktree and build paths):

```text
<base>/native/tests/test_ir_scheduling_track.c:297:19: runtime error: call to function mock_scheduling_rep_deliver through pointer to incorrect function type 'int (*)(const struct mock_rep *, unsigned int)'
<base>/native/tests/mock_provider.cpp:6023: note: mock_scheduling_rep_deliver defined here
    #0 0x564bcd21646d in main <base>/native/tests/test_ir_scheduling_track.c:297:19
    #1 0x7f7b8c435ca7 in __libc_start_call_main csu/../sysdeps/nptl/libc_start_call_main.h:58:16
    #2 0x7f7b8c435d64 in __libc_start_main csu/../csu/libc-start.c:360:3
    #3 0x564bcd20e570 in _start (<build>/test_ir_scheduling_track+0xc570) (BuildId: 2ce89d1f2f397ac33c6d93fc102919178f75654d)

SUMMARY: UndefinedBehaviorSanitizer: undefined-behavior <base>/native/tests/test_ir_scheduling_track.c:297:19
```

CTest exited 8 (0/4); calling each executable scenario directly exited 1.
GDB stopped at `CHECK(deliver_rep(&independent, 0))`: `info symbol
deliver_rep` identified `mock_scheduling_rep_deliver` in `.text` of
`test-providers/libmock_ir_provider.so`. `ptype deliver_rep` reported
`int (*)(const mock_rep *, unsigned int)`; `ptype
mock_scheduling_rep_deliver` reported `int (const struct (anonymous
namespace)::MockRep *, unsigned int)`. The actual provider declared the
export with `extern "C"` and default visibility, taking `const MockRep *`
and `unsigned`, returning `int`.

The incompatible parameter is the pointer to the report: provider `MockRep`,
command-client `struct mock_rep`, and canonical `struct
ams_mel_ir_task_executing_rep_v1` are distinct types. Matching sizes and
offsets did not make their pointer parameters compatible. Track, Scan and
Stare each declared their own `mock_rep`; the dedicated compiled-C
TaskExecutingReport test already used the canonical record, so it also
failed against the provider's private C++ type. Pointee `const`, the `int`
return and `unsigned int` mode agree; there is no alternate calling
convention or linkage involved. The field types agree too, including the
canonical task and status aliases of `uint32_t`. `dlsym` cannot validate a
consumer's pointer type.

## Correction and consumer compatibility

During qualification, #273 merged (`b2096409b35eff2040efb37ef84ab5ee95373f76`,
tree `355886543211b828a6bde731e1c8d0ca3c9c4dcc`). It independently fixed the
provider half of this mismatch by making `MockRep` an alias of the canonical
record and mapping its fields to the original setters. The branch incorporated
that change with a normal Git merge (`4c61d2dc2a892ac78304b480c59806e40c3bf431`),
retaining main's provider implementation. The only provider change relative
to that base is including the shared test declaration. The final source diff
contains no production or language-binding changes.

| Location | Starting type | Corrected type |
| --- | --- | --- |
| C++ provider export | `extern "C" int(const MockRep *, unsigned)` (private C++ struct) | Same export, with `MockRep` an alias of `ams_mel_ir_task_executing_rep_v1` |
| C Track, Scan, Stare pointers | `int (*)(const struct mock_rep *, unsigned)` | `mock_scheduling_rep_deliver_fn *` |
| Dedicated C report pointer | `int (*)(const ams_mel_ir_task_executing_rep_v1 *, unsigned)` | `mock_scheduling_rep_deliver_fn *` (same canonical type) |

`native/tests/scheduling_rep_mock.h` declares the export with C linkage and
defines its function type exactly once: `int(const
ams_mel_ir_task_executing_rep_v1 *, unsigned)`. All four C consumers use that
type for the `dlsym` pointer. A divergent provider definition conflicts with
the header declaration; a caller passing a different struct fails at the
typed call. This enforces type compatibility, unlike the existing layout
assertions, which remain useful for the external representation. There is no
new exported symbol or extra record. The provider still delivers on the caller's
thread, handles null reports, overwrites the delivered provider payload, and
destroys it on callback return.

The command inputs and ten report field values are unchanged. In the delayed
branches, the tests still receive and close both independent metadata events,
check that a report leaves the request pending, close the parent owners, and
verify provider retention, observer closure where selected, and completion
after controlled release. No timing or callback assertions were changed.
The corrected sanitizer `delayed` run also reached GDB breakpoints at
`test_ir_scheduling_track.c:291`, `:292`, `:313` and `:333` (report delivery,
receive, provider unpin and request release), and exited normally. GDB
resolved the same mock DSO symbol and printed the caller's canonical
record pointer type.

The provider's direct wrapper `mock_scheduling_events_republish_rep` remains
`int(void)`; TaskEvents and ScanPerformance still resolve it separately, and
the #273 Disable lifecycle fixture also calls it. The Ada
`ams_mel_ir_scheduling_task_executing_tests.adb` consumer uses a C-convention
access-to-function with `access constant Raw_Task_Executing`, `Interfaces.C.unsigned`,
and `Interfaces.C.int`. Its C-convention record's ten fields and existing
representation check match the canonical record; no Ada source change is
needed. Rust's safe Scheduling tests use the facade and other test hooks;
neither Rust nor Python resolves this export directly.

## Reproducing qualification

Use an unchanged detached main worktree and a separate corrected worktree.
The build host was Linux x86-64; GCC/G++ 14.2.0, Clang/Clang++ and LLVM
symbolizer 19.1.7, CMake/CTest 3.31.6, Ninja 1.12.1, GNU ld/readelf 2.44,
GNU Make 4.4.1, Git 2.47.3, Python 3.13.5 for direct gates (CMake found
3.13.16), Cargo/Rust 1.98.1, Alire 2.1.1, GNAT 16.1.0, GPRbuild package
26.0.1 (version banner 26.0.0, 2026-04-15), and GNATformat 26.0.0.

For each sanitizer build the commands were equivalent to:

```sh
flags='-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan'
cmake -G Ninja -S "$source/native" -B "$build" -DAMS_MEL_BUILD_TESTS=ON \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  "-DCMAKE_C_FLAGS=$flags" "-DCMAKE_CXX_FLAGS=$flags"
cmake --build "$build" --parallel 5
ctest --test-dir "$build" --show-only=json-v1 > inventory.json
export LD_LIBRARY_PATH="$(clang -print-resource-dir)/lib/linux"
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
export ASAN_SYMBOLIZER_PATH=/usr/bin/llvm-symbolizer-19
four='^ir_scheduling_track_(delayed|closure|observer-close|resource)$'
ctest --test-dir "$build" -j4 -R "$four" --no-tests=error --output-on-failure
ctest --test-dir "$build" -j4 -R '^ir_scheduling_track_' --no-tests=error --output-on-failure
ctest --test-dir "$build" -j4 -R '^(ir_scheduling_|channel_disable)' --no-tests=error --output-on-failure
ctest --test-dir "$build" -j4 -R "$four" --repeat until-fail:100 --no-tests=error --output-on-failure
ctest --test-dir "$build" -j6 --no-tests=error --output-on-failure --output-junit full.xml
```

For diagnosis the unchanged executable was also run directly once with each
scenario argument. GDB used `break test_ir_scheduling_track.c:297`,
`run delayed`, `ptype deliver_rep`, `info symbol deliver_rep`,
`ptype mock_scheduling_rep_deliver`, and `info sharedlibrary libmock_ir_provider`.
GDB exited 0 after finding the expected symbol. The runtime environment follows
RUST-IR-026 with symbolized stack printing added. Leak detection is off, as in
that qualification: ownership-uncertain fixtures intentionally retain some
provider graphs. ASan address checks and all UBSan checks, including indirect
function types, are enabled and fatal. No suppressions were used.

The TrackTask inventory is 38 cases. Full names use prefix
`ir_scheduling_track_`, with these suffixes:

```text
success fail not-supported not-implemented unsupported invalid-state null malformed
invalid-future invalid-return exec-throw future-throw delayed reentry closure
observer-close concurrent-close failed post-allocation post-worker-launch detach-fail
pre-allocation pre-worker-launch pre-after-claim pre-detach pre-return-allocation
pre-return-worker-launch pre-return-after-claim pre-return-detach pre-comms-allocation
pre-comms-worker-launch pre-comms-after-claim pre-comms-detach return-invalid-future
comms-invalid-future layout resource conversion
```

The initial comparison used independent builds of starting main and the
pre-integration correction (`61f7cc70b38b6a77c5a30e72946b5168a52f358c`, tree
`1f21fb40b842cc9e0684155619887d01a4231fef`): unchanged main passed 1,005 of
1,043 cases (exit 8), with 32 failures at this hook (4 Track, 3 Scan, 3 Stare,
22 TaskExecutingReport). The corrected build passed 38/38 Track, 296/296
Scheduling, and 100/100 repeats of each of the four Track cases (all exit 0).
It passed 1,037 of 1,043 in the full run (exit 8), leaving six identical
baseline findings outside Scheduling. There were no skipped native cases or
corrected-only failures. Those runs do not substitute for the integrated-base
qualification below.

### Integrated-base results

Native, Rust and production comparisons used the compiled sources of
`4c61d2dc2a892ac78304b480c59806e40c3bf431` (tree
`619b9373c1d07721075ff4656968e85ec0c6ac12`); the subsequent qualification
record is Markdown only. The independently built final base was
`b2096409b35eff2040efb37ef84ab5ee95373f76`. CTest JSON inventories match by
name (1,064 registered cases). JUnit results were checked against the
inventories with no skipped or disabled tests; repetitions were counted from
the individual CTest result lines, not just the final four summaries.

| Sanitizer run | Passed / executed | Exit |
| --- | ---: | ---: |
| Integrated unchanged main, original four | 0 / 4 (same incorrect caller type) | 8 |
| Integrated unchanged main, full native | 1,048 / 1,064 | 8 |
| Corrected TrackTask | 38 / 38 | 0 |
| Corrected Scheduling and Disable | 371 / 371 | 0 |
| Corrected four, repeated 100 times each | 400 / 400 | 0 |
| Corrected full native | 1,058 / 1,064 | 8 |

The 371 cases comprise 297 `ir_scheduling_` cases and 74 `channel_disable`
cases. The Scheduling cases include Track (38), Stare (37), Scan (37),
TaskExecutingReport (32), Abort (20), Foundation (19 plus the shared layout
probe), ExecuteTaskAck (23), Prioritized (25), ScheduleCreated (14),
UpdateTrackList (16), TaskEvents (17), and ScanPerformance (18). The ten
failures fixed relative to incorporated main were 4 Track, 3 Scan and 3 Stare
indirect calls; all pointed to `mock_scheduling_rep_deliver`. The dedicated
C TaskExecutingReport failures were already resolved by #273. The broader
full run has no corrected-only failures:

- `rf-product-rx-large-registration-throw-active`,
  `rf-product-rx-large-mid-callback-close`,
  `rf-product-rx-extra-large-registration-throw-active`,
  `rf-product-rx-extra-large-mid-callback-close`, and
  `rf-product-rx-extra-large-pages`: ASan intercepts the deliberately faulting
  load from a guard page in the child of `require_inaccessible`
  (`native/tests/mock_rf_provider.cpp:430:28`). The parent expects the child
  status to be SIGSEGV, not the ASan exit, and aborts. Both builds have the
  same ASan SEGV site and CTest subprocess-aborted outcome.
- `ir_track_metadata_contract` (not Scheduling TrackTask): the malformed
  candidate fixture injects `4` for `HotRegionTypeEnum`; both builds report
  `runtime error: load of value 4, which is not a valid value for type
  'HotRegionTypeEnum'` at `native/vendor/ir-mel/include/irmel/library/irmel-types/HotRegion.h:47:17`.

These are separate baseline findings, not passes. Neither the affected tests
nor the sanitizer settings were changed to accommodate them.

### Compile-time negative controls

In disposable source copies only, replace the provider alias with a separate
complete struct with the same fields, or replace the command's canonical
argument with the original layout-equivalent `struct mock_rep`, while
keeping the shared header. Compile using the build include paths and
`-Wall -Wextra -Wpedantic -Werror -fsyntax-only` (`-std=c++20` for the provider,
`-std=c11` for the caller). Clang++ and G++ both exited 1 for conflicting
declarations of the exported hook; Clang and GCC both exited 1 for incompatible
pointer types at the call. The ordinary matrix below compiled the unmodified
corrected sources with those warning policies.

### Ordinary compiler matrix and Rust

For each compiler/configuration in its own build tree, commands were
`cmake -G Ninja -S "$source/native" -B "$build" -DAMS_MEL_BUILD_TESTS=ON`
with `-DCMAKE_C_COMPILER`, `-DCMAKE_CXX_COMPILER`, and `-DCMAKE_BUILD_TYPE`
set for the row, followed by `cmake --build "$build" --parallel 3` and
`ctest --test-dir "$build" -j4 -R '^(ir_scheduling_|channel_disable)' --no-tests=error --output-on-failure`.

| Compiler | Configuration | Passed / executed | Build / CTest exits |
| --- | --- | ---: | --- |
| GCC | Debug | 371 / 371 | 0 / 0 |
| GCC | Release | 371 / 371 | 0 / 0 |
| Clang | Debug | 371 / 371 | 0 / 0 |
| Clang | Release | 371 / 371 | 0 / 0 |

With `AMS_MEL_NATIVE_LIB_DIR` and `AMS_MEL_TEST_PROVIDER_DIR` pointing to
`lib` and `test-providers` in the completed GCC Debug build, respectively,
`cargo test --locked --manifest-path rust/Cargo.toml -p ams-mel --test ir_scheduling`
exited 0: 97 passed, no failures. The existing ignored `scenario_child`
test-harness entry is exercised by the subprocess scenarios and is not counted
as a separate pass. The same suite linked against the Clang sanitizer DSOs
also reported 97 passes (exit 0): build with `--no-run --message-format=json`
and the corresponding DSO paths, then run the reported test executable with
Clang's shared ASan runtime in `LD_PRELOAD`, the runtime and facade on
`LD_LIBRARY_PATH`, and the same sanitizer options. The Rust executable itself
was not sanitizer-instrumented. No provider DSO was rebuilt during a run
using that build tree.

### Production ABI and scope

Independently configure the incorporated-base and corrected production builds
with `cmake -G Ninja -S "$source/native" -B "$build" -DAMS_MEL_BUILD_TESTS=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++`
and `cmake --build "$build" --parallel 2`; both builds exited 0. From
`readelf --dyn-syms --wide "$build/lib/libams_mel_c.so.0"`, select defined
versioned entries and sort `name type binding visibility` under `LC_ALL=C`:

```sh
awk '$7 ~ /^[0-9]+$/ && $8 ~ /@/ {print $8,$4,$5,$6}' symbols.txt | LC_ALL=C sort
sed -n 's/^ *\(ams_mel_[a-z0-9_]*\);$/\1@@AMS_MEL_0.1/p' native/src/exports.map | LC_ALL=C sort
```

There were 362 versioned production exports in each build. Both matches to
the export map and the cross-build inventory diff exited 0. Inventory
SHA-256: `011d2010062cc81afb0eb9d5674be41793d7a29db53c0ad687bed35f426351e5`.
`cmp` on the production DSOs also exited 0 (SHA-256
`b2a0eb5827a8245458cb99d05d2ea23cf9f65a194bd6504ab47413682d087884`).
`git diff --exit-code origin/main HEAD -- native/src native/include native/vendor rust python ada`
exited 0: no production implementation, public binding, or vendored delta
attributable to this change. The mock export remains an unmangled
`FUNC GLOBAL DEFAULT` symbol in the test provider, not the production DSO.

### Repository gates and generated documentation

In addition to the focused runs, the integrated source passed `make test-native`
(1,064/1,064), `make test-ada` (including the Ada Scheduling TaskExecutingRep
contract), `make test-python` (955 tests and `compileall`), `make test-policy`,
and `make check-ir-api-coverage` (92 controls), all exit 0. The final-newline
gate (`python3 scripts/check_final_newlines.py`), source integrity gate
(`python3 scripts/check_doc_source_integrity.py`), and
`git diff --check origin/main HEAD` also exited 0. See the delivery PR for the
aggregate `make check` and Rust workspace results, exact delivered identities,
and hosted job outcomes. The compiled source was unchanged by this report.

Pinned API documentation generation and verification on the integrated code
commit passed (exit 0). The documentation-only tool environment used
GNATdoc 26.0.0 (20260415), the verified enhancer wheel 0.1.8, and Rustdoc
1.98.1. From the repository root, with the isolated `ALIRE_SETTINGS_DIR`,
`RUSTUP_TOOLCHAIN=1.98.1`, pinned `GNATDOC_PREFIX`, and `DOC_PYTHON` set:

```sh
alr -n -s "$ALIRE_SETTINGS_DIR" -C docs/toolchain exec -- \
  "$DOC_PYTHON" "$PWD/docs/tools/docs_ci.py" build \
  --directory "$fresh_output" --gnatdoc-prefix "$GNATDOC_PREFIX"
```

Rustdoc generated 1,792 HTML pages and Python generated 273. Ada source
coverage was 5,438/5,450 with 123 GNATdoc warnings, both informational under
the unchanged policy. The final PR records the delivered-head document seal
separately from that code-tree run. Local docs artifacts are not deployable.

Qualification is Linux x86-64 with the compiled mock, not a real MEL provider
or hardware. The leak-detection limitation and six unrelated native sanitizer
failures above remain. PR #269 was already merged when this task started, so
there is no open #269 to requalify under the proposed follow-on. No downstream
branch was modified.

## R1 — Hosted Python subprocess SIGSEGV investigation

NATIVE-QA-001-R1 investigated the hosted Python crash reported against PR #274
after the function-type correction above. Everything earlier in this document is
preserved unchanged; it records the original qualification.

### Original hosted failure

| Field | Value |
| --- | --- |
| Workflow run, attempt | Bootstrap CI [46345341618](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/46345341618), attempt 1, conclusion `failure` |
| Job | [`python` 141606211869](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/46345341618/job/141606211869), runner `GitHub Actions 1000034290` |
| Source | synthetic merge `26d50ee7961c48a1f2ee26080156bfaa57d510c8` = base `b2096409b35eff2040efb37ef84ab5ee95373f76` + HEAD `7bece100ccb41e570dbde860acf99fc98c7f071b` |
| Environment | `ubuntu-24.04` image 20261122.23.1, Ubuntu 24.04.5 LTS, GCC 13.3.0, `/usr/bin/python3.12` 3.12.3 |
| Native build | `make test-native`: test tree, `CMAKE_BUILD_TYPE=Debug`, `AMS_MEL_SANITIZED_BUILD_ENVIRONMENT=ON` (hardened; no ASan/UBSan) |
| Failure | `test_ir_track_system_response.LifetimeTests.test_isolated_lifetimes (case='post-send-worker-launch')`: `AssertionError: -11 != 0 :` with empty child stdout and stderr; 955 tests ran, `FAILED (failures=1)`; every other test passed |

The job log does not print the glibc version, and neither does the image
README. Ubuntu 24.04 ships only the glibc 2.39 series, so the hosted glibc is
inferred from the distribution, not measured on the runner.

The hosted log is the only diagnostic output. The child produced no output and no
core file was retained. The log is kept outside the repository with SHA-256
`62a5ee32b5f7b502aaec972932266f4a396e2794fd91f06278c2c2e0e45ca097`. A refetch
after the rerun returned the same digest.

### Subsequent hosted attempt

Attempt 1 ran against the current PR HEAD and merge candidate. Its `python` job
was rerun once without a source change. That produced attempt 2, job
[141615780660](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/46345341618/job/141615780660)
on runner `GitHub Actions 1000034347`, using the same merge `26d50ee` and
toolchain. It passed (`Ran 955 tests`, `OK`). No further blind retry was made.
That pass is recorded only as a non-recurrence. It is not evidence of a fix.

### Reproduction environment

The development host uses Debian 13, glibc 2.41, and Python 3.13.5. It never
reproduced the crash. Reproduction therefore used an `ubuntu:24.04` container
matching the hosted toolchain: glibc 2.39-0ubuntu8.12, Python 3.12.3, GCC 13.3.0,
CMake 3.28.3, and GDB 15.1. Independent extracted source trees were built with
the hosted `make test-native` configuration:

- baseline: unchanged main `b2096409`;
- candidate: PR #274 merge `26d50ee`;
- incorporated main: `06609423bc5c19d6e6683f818e6a17742e06092c`;
- R1 correction: incorporated main plus the R1 fixture change.

Each child ran in a fresh working directory with `ulimit -c unlimited`. Cores
were retained and examined with GDB and `libc6-dbg`.

### Root cause

**Classification: C, test-fixture defect, inherited from main. It is not
specific to PR #274 and is not a production lifetime defect.**

The `post-send-*` cases do the following:

1. Inject a post-send failure.
2. Close the Track channel and Session.
3. Release the compiled mock's pending-response barrier with `barrier.touch()`.
4. Return immediately.

`child()` then leaves `mock.patch.dict(os.environ, …)`. That restore runs
`os.environ.clear()` and `update()`, which call `unsetenv()` and `putenv()` on
every variable.

Concurrently, the mock's detached response producer wakes from the barrier and
runs `record("track_response_completed")`. That call reads
`getenv("AMS_MEL_TEST_TIMELINE")` and then `getenv("AMS_MEL_TEST_LIFETIME_LOG")`.
In glibc 2.39, `getenv()` is not safe against concurrent `setenv()` or
`unsetenv()`. The reader can dereference an `environ` entry that the main thread
is replacing.

Evidence:

- **Native cores:** all 51 cores from the first amplified campaign faulted in
  `__GI_getenv` (`getenv.c:31`) on the mock producer thread. The frames were
  `ams_mel_test_timeline::record` or `record`, then the
  `MockTrackChannel::send(SystemTrackDataResponse)` producer lambda
  (`mock_provider.cpp:5148` on the candidate and `:5147` on the baseline).
  - Faulting variable: `AMS_MEL_TEST_TIMELINE` in 47 cores and
    `AMS_MEL_TEST_LIFETIME_LOG` in 4.
  - Main thread in the clearest cores: inside `__add_to_environ`, `setenv`, or
    `free`, under `_PyEval_EvalFrameDefault`.
  - Other cores caught the main thread just after its environment write.
  - No facade worker, request, provider-unload, or static-destructor frame was on
    any faulting stack.
- **Mechanism:** a standalone C program with one thread calling `getenv()` and
  another doing unset-all/set-all crashed 5/5 under Ubuntu glibc 2.39. It
  completed 5/5 under Debian glibc 2.41. This explains why the development host
  never reproduced the crash.
- **Timing:** `strace` on the unamplified child showed that the producer's
  post-barrier `getenv()` and log append overlap the parent's environment
  restore. In several runs the producer saw `AMS_MEL_TEST_TIMELINE` already
  unset. The hazard window is real but very small, about 0.2 ms.
- **Production code:** no non-failpoint production `getenv()` exists in
  `native/src`. Facade workers never launch in these cases. Retention, admission
  accounting, and provider residency are unchanged. Each mechanism the task
  listed as a possible cause was checked against the cores:
  - submission failure handling, parent closure, asynchronous provider
    completion, static destruction, and DSO unloading do not appear;
  - mock barrier release is only the trigger;
  - Python finalization and process exit are reached only because the child
    returns without waiting.

The same unsynchronized shape exists in `test_ir_track_data_update.py`
`post-send-*`, merged after `b2096409` by PR #275. There the
`track_update_completed` producer races the same restore.

### Reproduction campaign

Every iteration is an isolated `python3 -W error … --child CASE` subprocess.
Counts are completed iterations. No campaign had timeouts or non-SIGSEGV
failures.

| Campaign | Source | Case | Runs | SIGSEGV |
| --- | --- | --- | ---: | ---: |
| Unamplified, 4 parallel | baseline `b2096409` | `post-send-worker-launch` | 1,000 | 0 |
| Unamplified, 4 parallel | baseline `b2096409` | `post-send-allocation` | 1,000 | 0 |
| Unamplified, 4 parallel | candidate `26d50ee` | `post-send-worker-launch` | 1,000 | 0 |
| Unamplified, 4 parallel | candidate `26d50ee` | `post-send-allocation` | 1,000 | 0 |
| 150 / 400 extra env vars, 8 parallel | candidate | `post-send-worker-launch` | 300 + 300 | 0 |
| 2,500 extra env vars, 16 parallel | baseline / candidate | `post-send-worker-launch` | 3,000 / 3,000 | 0 / 0 |
| Restore loop after barrier, 150 vars | baseline | `post-send-worker-launch` | 1,000 | **23** |
| Restore loop after barrier, 150 vars | candidate | `post-send-worker-launch` | 1,000 | **28** |
| Faithful widened restore | baseline | `post-send-worker-launch` | 60 | **2** |
| Faithful widened restore | incorporated main `06609423` | SystemTrackDataResponse `post-send-worker-launch` / `post-send-allocation` | 150 / 150 | **6 / 8** |
| Faithful widened restore | incorporated main | TrackDataUpdate `post-send-worker-launch` / `post-send-allocation` | 150 / 150 | **7 / 3** |
| Faithful widened restore | incorporated main | the other 10 SystemTrackDataResponse and 11 TrackDataUpdate isolated cases | 150 each | 0 |

The amplification drivers are diagnostic only. They leave repository sources
unchanged and live in the external evidence directory.

- **Restore loop:** repeats `os.environ` clear/update for 50 ms after the
  test's own `barrier.touch()`.
- **Faithful widened restore:** wraps the real
  `unittest.mock._patch_dict._unpatch_dict` and repeats the same restore for
  50 ms at the exact point where the test performs it. An unsynchronized
  producer is exposed, while a synchronized child is unaffected.

Only the four `post-send-*` cases crash. Every other isolated case already
waits for its released producer before the restore, through
`request.wait()`, `reclaimed()`, or the native completion boundary. Baseline and
candidate rates are statistically indistinguishable. The crash depends on
timing at process teardown, specifically the environment restore. It does not
depend on compiler configuration, and parallel load alone does not expose it.

### Correction

The R1 correction changes only test files. Production code, the compiled mock,
the native tests, and the function-type correction are unchanged:

- `python/tests/test_ir_track_system_response.py` adds
  `await_producer_event()`. This is a bounded 5 s poll of the existing mock
  lifetime log, using the same pattern as the existing
  `test_common_channel.wait_for_event`. After `barrier.touch()`, the
  `post-send-*` path waits for `track_response_completed`. It then asserts that
  the event was recorded exactly once, that the completion boundary still
  reports zero consumptions (`boundary()[0] == 0`: the completed future stays
  retained and is never consumed by a worker), and that no teardown event
  occurred. The existing early return and the "don't wait for a worker that
  never launched" contract are kept.
- `python/tests/test_ir_track_data_update.py` makes the identical change for
  `track_update_completed`.
- `assert_released_producers_quiesced()` runs inside both `child()` patch
  contexts, before the environment restore. For every barrier file that exists,
  the matching completion record must be present. A future case that releases a
  mock producer and returns without synchronizing fails deterministically with an
  assertion instead of an intermittent SIGSEGV.

The wait is an observation of an event, not a delay. It ends as soon as the
producer has finished both `getenv()` calls in `record()`. After that point the
producer only calls `promise.set_value()` and exits, and does not read the
environment again. The
test does not ignore signals, accept negative return codes, add retries, call
`os._exit` on success, change retention, or relax the Python gate.

### Regression evidence

- **Negative control:** with only the R1 wait removed and the quiescence guard
  kept, `post-send-worker-launch` failed **50/50** times with `AssertionError:
  'track_response_completed' not found … finish-response released before
  environment restore`. This proves deterministic detection.
- **Corrected, faithful widened restore:** 400 runs each of
  SystemTrackDataResponse `post-send-worker-launch` and `post-send-allocation`,
  and TrackDataUpdate `post-send-worker-launch` and `post-send-allocation`. All
  1,600 runs passed with 0 SIGSEGV. On unchanged incorporated main the same
  amplifier gave 24 SIGSEGV in 600 runs.
- **Corrected, unamplified:** 1,000 + 1,000 isolated `post-send-worker-launch`
  and `post-send-allocation` runs on the corrected tree, with 0 failures. The
  same counts on unchanged incorporated main also gave 0 failures.

The unamplified rows show only that the change does not break the ordinary
path. The demonstrated correction rests on the amplified rows and the cores.

### R1 limitations

The original hosted child left no core file. The attribution is therefore
supported by matching evidence rather than a hosted core: a child failure with
no output, a hosted toolchain whose glibc is affected, the only race found, and
51 matching native cores from the identical case and toolchain. The race was
reproduced only with timing amplification. Unamplified runs of unchanged sources
failed 0 times in 12,600, consistent with one hosted failure in a window of about
0.2 ms. Those 12,600 runs are the 4,000 baseline and candidate runs, the 6,600
environment-padded runs, and 2,000 runs of incorporated main.

The same `record()` and `getenv()` pattern appears throughout the mock. Other
suites, including the C2, Erase, and Calibration children that assign
`os.environ` directly and never restore it, were not shown to be affected and
were not changed. C and Ada tests that `setenv()` or `unsetenv()` while
producers run were not changed by R1.

The 50/50 negative-control result is empirical. It does not guarantee that every
future unsynchronized schedule fails the assertion: if the producer finishes
before the guard runs, that execution has no concurrent environment access left
to detect.

Two non-blocking review observations remain open as follow-ups. They were not
applied, because doing so would change the qualified tree:

- The inline comment "Completed future retained, never consumed" next to
  `boundary()[0] == 0` is imprecise. The log is written before
  `promise.set_value()`. The assertion shows only that no facade consumption
  occurred.
- On a failure path, the SystemTrackDataResponse child can still unwind its
  `patch.dict` while a released producer is running. The TrackDataUpdate child
  already reports and calls `os._exit(1)` without restoring the environment.
  Matching that diagnostic handling in the SystemTrackDataResponse child would
  improve robustness. Successful paths are synchronized.

### R1 qualification on current main

Main advanced twice during R1, through PR #271 (documentation tooling) and then
PR #276 (Scheduling communications metadata, which changed native, Ada, and the
shared mock). Merging PR #276 had no conflicts.

| Identity | Value |
| --- | --- |
| Base (main) | `2d144f02c4fed3ce0520aa92411fb07764b7952a` |
| Qualified tree | `cd06576e4c234c667856105cac5c088a6674d2e6` (local `88f383c`, remote PR head `1c363ed`, GitHub synthetic merge `fe8daa2`; all three share this tree) |
| Generator / toolchain | default Unix Makefiles; GCC 14.2.0, Clang 19.1.7, GNAT 16.1.0, GPRbuild 26.0.0, Python 3.13.5, Debian 13 |

Local gates on that tree:

- `make test-native` passed 1,093/1,093.
- `make test-python` passed 981 tests, including both `LifetimeTests`.
- `make test-ada` passed.
- `make test-rust` passed 789, with 16 existing tests ignored.
- `make test-policy` passed. It includes the intended injected CTest failures
  inside `test_real_ctest_failure_propagation`.
- `make check-ir-api-coverage` passed 92 tests.
- `make check` exited 0, including build-tree isolation and 1,093/1,093 native
  tests.
- The newline, source-integrity, and `git diff --check` checks passed.
- The pinned documentation build passed. It produced 1,792 Rustdoc and 282
  Python pages, Ada coverage of 5,438/5,450, and 123 informational GNATdoc
  warnings. Its manifest SHA-256 is
  `31cfac155263bc42d1b7188876b4182a5570bb693bda592c649ceb093e90c697`.

The Alire build and the Alire test run both exited 0, and
`make test-documentation-source` passed 11 tests. Those three ran on
`d3c415e`, whose Ada, native, Python, and documentation tooling are unchanged
by the merge except for PR #276's Ada and native changes. `make test-ada` and
`make check` above cover PR #276's Ada changes on the qualified tree.

Clang ASan/UBSan results, base `2d144f0` and candidate `88f383c` built
independently:

| Run | Unchanged main | Candidate |
| --- | --- | --- |
| Four original Track cases | 0/4 | 4/4 |
| Track | — | 38/38 |
| Scheduling and Disable | — | 371/371 |
| Repeats of the four original cases | — | 400/400 |
| Full suite | 1,077/1,093 | 1,087/1,093 |

The ten failures fixed by this PR are the Track, Scan, and Stare closure,
delayed, observer-close, and resource cases. The candidate's six remaining
failures are the same six baseline failures as before: five RF guard-page
signal checks and the IR Track metadata invalid-enum fixture. There are no
candidate-only failures. GCC and Clang, in both Debug and Release, passed
371/371 focused cases each. Independent production builds of base and candidate
are byte-identical (SHA-256
`793074a00c947528b27e7f9657bf743ddd9f24f08a8977517e2b76d8230750af`) with 362
matching versioned exports.

The following Python stability runs used the earlier R1 tree, `022b578`: main
`06609423` plus the R1 fixture. They predate PRs #271 and #276.

- **Sanitizer:** the ASan runtime was preloaded into the uninstrumented
  interpreter, with leak detection disabled. The focused TrackDataUpdate and
  SystemTrackDataResponse suites (48 tests) passed. Each of the four
  `post-send-*` children passed 100/100 with no ASan or UBSan report.
- **Repeated groups:** in the Ubuntu 24.04 container, the `LifetimeTests`
  groups passed 25/25 for each module on both the corrected tree and
  incorporated main.
- **Parallel load:** the same groups passed 48/48 on each tree, running eight
  concurrent groups for six rounds beside 16 CPU-bound processes.

Hosted results on the current head:

- [Bootstrap 47976869101](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/47976869101):
  all nine jobs succeeded. This includes
  [`python`](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/47976869101/job/147176285636),
  which ran 981 tests with both `LifetimeTests` passing, on runner
  `GitHub Actions 1000034563`, image `ubuntu-24.04` 20261129.29.1, checkout
  `fe8daa2`.
- [API Documentation 47976869156](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/47976869156):
  the build succeeded. Deploy and live verification were skipped, as designed
  for PRs.

These hosted passes are corroborating, not a proof of fix. Attempt 2 of the
original run also passed without any source change. The correction rests on
the reproduction and regression evidence above.
