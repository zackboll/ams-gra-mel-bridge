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
