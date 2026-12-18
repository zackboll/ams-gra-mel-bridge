# NATIVE-QA-004 — `ir_stream_contract` TSan handoff/close crash

## Outcome

- **Root cause: confirmed sanitizer-runtime limitation, not a MEL defect.**
  On glibc, C11 `thrd_create`/`thrd_join` call glibc's internal pthread entry
  points directly. TSan intercepts only the public pthread symbols, so a thread
  started with `thrd_create` never gets a TSan `ThreadState`. The thread's first
  instrumented function entry reads through a null state pointer: SEGV at
  `0x18` in `__tsan_func_entry`. Upstream:
  [llvm/llvm-project#199585](https://github.com/llvm/llvm-project/issues/199585).
  The fix, [#238768](https://github.com/llvm/llvm-project/pull/238768), merged
  on 2026-11-06 and is in no runtime available here.
- **Ruled out:** thread lifetime, invalid callback or function pointer, stack
  corruption, use-after-free and incorrect synchronization in the handoff/close
  code. The crash happens before the thread entry executes any MEL code. It
  reproduces with no MEL code and does not reproduce when the same unchanged
  test is started through intercepted pthreads.
- **Correction (test-only):** the two native tests that used C11 threads
  (`test_ir_stream.c`, `test_ir_image_metadata.c`) now start their threads with
  `native/tests/test_thread.h`. That header runs the same `int (*)(void *)`
  entry functions through public `pthread_create`/`pthread_join`. Every
  assertion, barrier, scenario, ordering, repetition and status expectation is
  unchanged. There are no production source, public header, export, ABI, Ada,
  Python or Rust changes. There are no suppressions, no instrumentation changes
  and no removed or weakened tests.
- **Regression control:** a new provider-free CTest,
  `native_tests_no_c11_threads`, fails if any native test source except the
  standalone probes includes `<threads.h>` or calls `thrd_create`,
  `thrd_join` or `thrd_detach`.
- **Scope of success: focused only.** The crash is gone on GCC and Clang. The
  **complete TSan matrix is still not qualified.** See
  [the backlog](#remaining-tsan-findings-corrective-backlog). That includes a
  second runtime limitation (`pthread_clockjoin_np`) that still makes
  `ir_stream_contract` exit 66 *after* its contract passes. **PR #333 is not
  unblocked by this PR on the complete-TSan-matrix gate.**

## NATIVE-QA-004-R1 — reconciliation with current main

R1 merged `9c007f2ecec89644cb01f6f0f08389f1bf98adad` into the original PR
HEAD `e90568392ae979a85541b753d1f6a849cae96d96`; Git reported no conflicts.
The two contract-test sources match this main byte-for-byte after substituting
only the C11 thread header, type, create/join calls and success constant. No
test assertion, scenario or ordering was changed. No production source, public
header, export map or language binding differs from the integrated main. The
CMake changes are under `AMS_MEL_BUILD_TESTS` only. `readelf --dyn-syms --wide`
and `readelf -d` on separate test-disabled GCC Debug builds confirmed the same
380 defined `ams_mel_*` symbols (type/binding/visibility/versioned name) and
SONAME `libams_mel_c.so.0`.

- `make check-mel-api-coverage`, `make generate-mel-api-coverage` and
  `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. All three
  scoped fingerprints still match: `test_ir_stream.c#file` succeeds
  `irmel-ada-048`; `test_ir_image_metadata.c#@context` and
  `#test_concurrent_open_one_shot` succeed `baseline`. The existing
  `native-qa-004` record is already the correct source-only revalidation; no
  predecessor, fingerprint, decision or baseline rewrite was warranted. The
  generated reports show zero declaration, denominator, exclusion,
  qualification or limitation changes and zero regressions.
- GCC 14.2 Debug/Release and Clang 19.1.7 Release, tests enabled: full
  `ctest --output-on-failure`, 1,396/1,396 each. The test-disabled GCC shutdown
  suites passed 21/21 each in Debug and Release. The guard rejected original
  C11 source, a bare `<threads.h>` include and a `thrd_detach` call; it accepted
  a look-alike identifier and the isolated reproduction directory.
- A temporary C11 ownership harness linked with GNU `--wrap` around `malloc`,
  `free`, `pthread_create` and `pthread_join`. It passed 20/20 each at `-O0`
  and `-O2 -DNDEBUG` for GCC and Clang, and under ASan+UBSan with leak
  detection on both. It checked invalid inputs, allocation failure, record
  disposal on create failure, a simulated join failure leaving the output and
  record untouched, successful retry and exactly-once free, `INT_MIN` and
  `INT_MAX` result propagation, and a successful join with null result output.
  Successful create hands off the start record; the entry borrows its caller
  argument, which must remain alive through join. The caller must join each
  successful creation once. Cancellation, detach and abnormal entry exit are
  not part of the helper's contract.

R1 repeated focused TSan with GCC `-O0`, Clang `-O1`,
`-g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=thread` and
`TSAN_OPTIONS=halt_on_error=1`. No suppressions or instrumentation changes:

| Test/process mode | GCC 14.2 | Clang 19.1.7 |
|---|---|---|
| Recompiled current-main C11 stream source, same instrumented libraries | SEGV `0x18` 20/20 | SEGV `0x18` 20/20 |
| Pthread image metadata | exit 0, 100/100 | exit 0, 100/100 |
| Pthread IR stream | SEGV 0/100; contract PASS 96/100; exit 66 in all 100 | SEGV 0/100; contract PASS 95/100; exit 66 in all 100 |
| Current-main stream source with diagnostic pthread `--wrap` shim only | SEGV 0/40; 39 leaks, 1 race | SEGV 0/40; 39 leaks, 1 race |

In the pthread stream runs, 97 GCC and 95 Clang processes reported a thread
leak. One of those GCC processes first failed the existing `release-throw`
Stop-status assertion. The other runs reported intermittent test-probe races
(3 GCC, 5 Clang): completion lifetime log (`completion_probe.hpp`, `fopen`)
and, once on GCC, the failed-buffer park failpoint (`strcmp`); the competing
stacks contain test environment setup. The shim control independently
reproduced race reports without the delivered helper. No claim is made here
about the root cause of the isolated Stop assertion failure. These results are
not counted as stream TSan passes and do not supersede F1–F8 below. The
standalone `run_probes.sh 100 gcc clang-19` reproduced the C11 SEGV and
`pthread_clockjoin_np` leak 100/100 per compiler/optimization, and the public
pthread/helper and ordinary/try-join controls passed 100/100 each.

The remaining sections record the original delivery, not fresh R1 counts.
The exact-HEAD PR review request records the final identity and remaining R1
gate results without making this document self-reference its Git hash.

## Identities and environment (original delivery)

- Starting main: `517eff08f93248728842c2b0f324245a3e0edcd8`, tree
  `00fd786363e68ee69baa0254807296c883d3c4a1` (merged PR #327).
- Before delivery, main advanced to `1d1a34d8815a4b21c59ce50851cc10ab8b49f385`
  (PR #334, PY-MEL-044: Python files plus its own coverage record only; no
  native or scoped-source overlap). The branch was rebased cleanly onto it.
  On the rebased tree, `make check-mel-api-coverage`, `make test-policy`,
  `MEL_BASE=origin/main make check-mel-api-coverage-delta` (0 regressions,
  denominator or qualification changes) and `make test-python` (native
  1,396/1,396, then **1,346** Python tests OK including #334) were rerun and
  passed. All other results below were measured on the pre-rebase candidate,
  whose native, test and documentation content is identical.
- Worktree `/home/zboll/git/ams-native-qa-004`, branch
  `fix/native-qa-004-tsan-handoff`. PR #333 was not used, changed or rebased.
- Debian 13.8 (trixie), Linux `6.12.121+deb13-amd64` x86-64, glibc
  `2.41-12+deb13u6`, CMake 3.31.6.
- GCC `14.2.0 (Debian 14.2.0-19)`, runtime `libtsan2 14.2.0-19`
  (`/usr/lib/x86_64-linux-gnu/libtsan.so.2.0.0`).
- Clang `19.1.7 (3+b1)`, runtime `libclang-rt-19-dev 1:19.1.7-3+b1`
  (`libclang_rt.tsan-x86_64.a`).
- Newer toolchain check: Clang `22.1.8 (1~deb13u5)` is the newest LLVM in
  trixie. Its packages were unpacked under `/tmp` only, not installed. GCC 15
  is not packaged for trixie.

## Reproduction on unmodified main

```sh
git worktree add -b fix/native-qa-004-tsan-handoff ../ams-native-qa-004 origin/main
for cc in clang-19 gcc; do
  t=build/qa004/$cc; opt=-O1; cxx=clang++-19; extra=-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++
  [ "$cc" = gcc ] && { opt=-O0; cxx=g++; extra=; }
  f="$opt -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=thread"
  CC=$cc CXX=$cxx cmake -S native -B "$t" -DAMS_MEL_BUILD_TESTS=ON \
    -DCMAKE_C_FLAGS="$f" -DCMAKE_CXX_FLAGS="$f" $extra
  cmake --build "$t" -j6 --target test_ir_stream
  TSAN_OPTIONS=halt_on_error=1 ctest --test-dir "$t" -R '^ir_stream_contract$' --output-on-failure
done
```

Both compilers fail immediately with:

```text
ThreadSanitizer:DEADLYSIGNAL
ERROR: ThreadSanitizer: SEGV on unknown address 0x000000000018 (... T<tid>)
The signal is caused by a READ memory access.
ThreadSanitizer: nested bug in the same thread, aborting.
```

`gdb -batch -ex 'set disable-randomization off' -ex run -ex 'bt 8' -ex 'x/6i $pc-12'
-ex 'info registers rdi rax' --args build/qa004/clang-19/test_ir_stream`:

```text
#0 __tsan_func_entry ()
#1 handoff_close_thread () at native/tests/test_ir_stream.c:2261
#2 start_thread (arg=<optimized out>) at ./nptl/pthread_create.c:445
#3 __GI___clone3 () at ../sysdeps/unix/sysv/linux/x86_64/clone3.S:78
   mov %fs:0x28(%rax),%rdi      ; per-thread TSan state
=> mov 0x18(%rdi),%rax          ; rdi = 0
```

`objdump -d --disassemble=thrd_create /lib/x86_64-linux-gnu/libc.so.6` shows a
direct `call 92930 <pthread_create@GLIBC_2.2.5>`, a libc-internal call that
the interposed `pthread_create` cannot see. `thrd_join` likewise calls
`pthread_join@@GLIBC_2.34` internally. Neither runtime defines or intercepts a
`thrd_*` symbol (`nm -D libtsan.so`, `nm libclang_rt.tsan-x86_64.a`).
`ir_image_metadata_contract` is the only other native test using
`thrd_create`. Under GCC TSan it fails identically at its thread entry
`metadata_open` (`test_ir_image_metadata.c:70`). The other 38 threaded native
tests already used pthreads.

## Minimal standalone reproduction

`native/tests/tsan-runtime/c11_thread_probe.c` has no MEL code. It creates and
joins one thread that performs a single store. Run it with
`native/tests/tsan-runtime/run_probes.sh 100 gcc clang-19`; results are
per configuration, 100 independent processes each:

| Compiler / opt | `c11` (thrd_*) | `posix` (pthread_*) | `helper` (test_thread.h) |
|---|---|---|---|
| GCC 14.2 `-O0` / `-O1` | **SEGV 0x18: 100/100** each | pass 100/100 | pass 100/100 |
| Clang 19.1.7 `-O0` / `-O1` | **SEGV 0x18: 100/100** each | pass 100/100 | pass 100/100 |
| Clang 22.1.8 `-O1` (unpacked) | **SEGV 0x18** | pass | pass |

The failure is deterministic, not intermittent, and it does not depend on MEL,
the provider or the handoff window.

**Cause isolation on the real test.** The unchanged `test_ir_stream` objects
were re-linked with a diagnostic-only `-Wl,--wrap=thrd_create,--wrap=thrd_join`
shim that used public pthreads. The whole contract printed
`PASS: C IR Mono8 stream receive/queue/lifetime contract` with no data-race or
use-after-free report. The only report was the exit-time thread leak described
under F1 below.

## Correction and why it preserves the contracts

`native/tests/test_thread.h` (test-only, C11 plus POSIX):

- `test_thread_create` heap-allocates `{entry, argument, result}` and passes it
  to `pthread_create` with a trampoline. The trampoline calls the unchanged
  `int (*)(void *)` entry and stores its result.
- `test_thread_join` calls `pthread_join`, copies the entry's `int` result and
  frees the record. Create and join must still be paired exactly once, as with
  C11.

The two test files were changed mechanically: `thrd_t` → `test_thread`,
`thrd_create(` → `test_thread_create(`, `thrd_join(` → `test_thread_join(` and
`thrd_success` → `TEST_THREAD_SUCCESS`, plus the include. That is 125 replaced
tokens on 75 lines in `test_ir_stream.c` and 4 lines in
`test_ir_image_metadata.c` (`git diff --numstat`: 75/75 and 4/4; no other
line differs). No synchronization primitive, barrier,
marker file, wait, timeout, order, assertion or scenario changed. Both targets
now link `Threads::Threads` explicitly. `pthread_create`/`pthread_join` provide
the same happens-before edges as `thrd_create`/`thrd_join`, so TSan sees
exactly the synchronization the test always relied on.

## Regression and mutation controls

| Control | Result |
|---|---|
| Original main `test_ir_stream.c` rebuilt in the TSan trees (mutation: C11 threads restored) | **SEGV 0x18 20/20** GCC, **20/20** Clang 19 |
| `native_tests_no_c11_threads` on candidate (178 sources scanned) | pass |
| Same guard with the original main `test_ir_stream.c` added to `native/tests` | **fails**, 117 violation lines named |
| Guard against `#include <threads.h>` alone / `thrd_detach (t)` | **fails** / **fails** |
| Guard against `test_thread_join_x` / `my_thrd_create(` (no false positive) | pass |
| Standalone probe `c11` vs `posix`/`helper` | see table above |

## Qualification ledger

All results are local measurements on the environment above. Nothing was
inferred from hosted CI.

### Focused TSan (the affected handoff/close scenario)

TSan trees used `-O1` Clang and `-O0` GCC, as in the original report (GCC
`-O1` stops on the pre-existing `-Werror=stringop-overread` in the vendored
`FrameHeader::setFlags` path, also on main). `build/qa004/focused.sh <tree>
<exe> 100 <dir>` runs 100 independent processes with
`TSAN_OPTIONS=halt_on_error=1`. `test_ir_stream` itself runs the
release/reuse handoff and concurrent-close scenarios 33 times per process.

| Executable | GCC 14.2 | Clang 19.1.7 |
|---|---|---|
| `test_ir_image_metadata` | **exit 0: 100/100** | **exit 0: 100/100** |
| `test_ir_stream`: SEGV | **0/100** | **0/100** |
| `test_ir_stream`: contract `PASS` line | **100/100** | **100/100** |
| `test_ir_stream`: process exit | **66 in 100/100: exit-time thread leak (F1)** | **66 in 100/100: same** |
| `test_ir_stream`: any race, use-after-free or other report | 0/100 | 0/100 |

**`ir_stream_contract` is therefore not TSan-clean.** The original crash is
resolved, but each process still ends with the F1 `ThreadSanitizer: thread
leak` report. That report is not suppressed and not counted as a pass.

### Ordinary native, ABI and sanitizer regressions

| Gate | Command (summary) | Result |
|---|---|---|
| GCC 14.2 Debug | `CC=gcc CXX=g++ cmake -S native -B <t> -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Debug`; `cmake --build <t>`; `ctest --test-dir <t> -j6 --output-on-failure` | **1,396/1,396** (main's 1,395 + the new guard) |
| GCC 14.2 Release | same, `Release` | **1,396/1,396** |
| Clang 19.1.7 Release | `CC=clang CXX=clang++`, `Release` | **1,396/1,396** |
| ASan focused | `-O1 -g -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=address`; `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 ctest --repeat until-fail:20 -R '^(ir_stream_contract\|ir_image_metadata_contract\|native_tests_no_c11_threads)$'` | **3/3 ×20** on GCC and on Clang |
| ASan+UBSan focused | same with `address,undefined`, `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`; Clang links with `-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++` | **3/3 ×20** on GCC and on Clang |
| ASan full, Clang | full `ctest -j8 --timeout 600` | **1,391/1,396**; the 5 failures are exactly the pre-existing RF ProductRx guard-page cases (F5) |
| ASan+UBSan full, Clang | same | **1,389/1,396**: the 5 F5 guard-page cases plus `ir_image_candidate_preproc-malformed` and `ir_track_metadata_contract` (vendored `HotRegion.h:47` invalid `HotRegionTypeEnum` value 4, already recorded by NATIVE-QA-002). Both also fail on unmodified main with the same flags. |
| Production shutdown | tests OFF, `-DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON -DAMS_MEL_SHUTDOWN_{IR,RF}_MOCK=<gcc-debug>/test-providers/libmock_{ir,rf}_provider.so`, Debug and Release | **21/21** each |
| ABI | tests OFF GCC Release; `readelf --dyn-syms --wide` defined `ams_mel_*` (type, binding, visibility, name), sorted; `readelf -d` SONAME; `git archive origin/main native` vs candidate | **380 → 380, identical**, SHA-256 `4d88c7a3da57df16e34b7723f7171432e5b7d1401bf2d4ca8699add866344b48`; SONAME `libams_mel_c.so.0` unchanged |

No public header, export map, production source, Ada, Python or Rust file
changed (`git diff --stat origin/main`).

### Repository and language gates (same candidate tree)

| Command | Result |
|---|---|
| `make check-mel-api-coverage` | pass |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | pass; regressions, denominator, exclusion, qualification and limitation changes all 0 |
| `make test-policy` | pass |
| `make test-native` | **1,396/1,396** |
| `make test-python` | **1,301** tests OK |
| `make test-rust` | **1,146 passed, 0 failed, 18 ignored** |
| `make test-ada` | pass (60 `PASS` lines) |
| `make check` | pass |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | pass; pass |

The first `make check-mel-api-coverage` attempt correctly failed. The changed
scoped units (`test_ir_stream.c#file`, `test_ir_image_metadata.c#@context`,
`#test_concurrent_open_one_shot`) required review. This is resolved only by
the explicit source-revalidation record
`docs/coverage/changes/native/ir/native-qa-004.json` (predecessors
`irmel-ada-048` and `baseline`; no status changes), not by `--freeze`.

## TSan runtime limitations — version matrix

| Limitation | GCC 14.2 libtsan2 | Clang 19.1.7 | Clang 22.1.8 | Upstream fix |
|---|---|---|---|---|
| C11 `thrd_create`/`thrd_join` not intercepted (SEGV 0x18) | affected | affected | affected | llvm#238768 (merged 2026-11-06); `mtx_*`/`cnd_*` follow-ups 2026-11-28 |
| `pthread_clockjoin_np` not intercepted (false thread leak) | affected | affected | affected | llvm#240051 (merged 2026-11-28) |

No toolchain available on this host or in Debian trixie fixes either
limitation. A runtime built from LLVM main after 2026-11-28 should fix both,
but that is **unverified here**. The probes are kept so the claim can be
checked when a qualifying runtime exists. **No toolchain change is proposed by
this PR.**

## Remaining TSan findings (corrective backlog)

Full GCC 14.2 `-O0` TSan matrix on unmodified main: **797/1,395 passed, 598
failed** (`TSAN_OPTIONS=halt_on_error=1 ctest -j8 --timeout 600`). Each failure was re-run singly and
classified by its first report (local `build/qa004/gcc-classified.txt`). The
Clang 19 full matrix does not build (F6). None of these is changed, suppressed
or waived here. Classifications are **preliminary** unless stated.

### F1 — `pthread_clockjoin_np` thread leak: 563 tests (runtime limitation, confirmed standalone)

- **Affected:** 562 tests whose first report is a `thread leak` created at
  `launch_completion` (`native/src/shutdown.cpp:132`), plus one created by
  `std::thread` in the mock (`test_ir_stream` `test_release_failure` →
  `MockImageChannel::enable`, `mock_provider.cpp:2942`). After the C11 fix,
  `ir_stream_contract` is in this class.
- **Evidence:** `native/tests/tsan-runtime/join_probe.c` (no MEL code). With
  100 processes per configuration on GCC 14.2 and Clang 19.1.7 at `-O0`/`-O1`,
  `pthread_join` and `pthread_tryjoin_np` give 100/100 clean exits, while a
  `pthread_clockjoin_np` that **returned 0** gives a thread leak in 100/100.
  Clang 22.1.8 behaves the same. Production `join_until` uses
  `pthread_clockjoin_np` (`shutdown.cpp:87`), as NATIVE-QA-003 already noted.
- **Not yet separated:** in a diagnostic re-link, `ams_mel_shutdown` returned 0
  for `test_c2_submission` (no leak afterwards). For `test_ir_stream` and
  `test_rf_va` it returned `AMS_MEL_TIMEOUT` ("provider loader references are
  still outstanding (possibly retained)") after `ams_mel_test_unload_quiescence`
  succeeded. Those tests deliberately retain provider graphs, so some
  completion workers there may never be joined at all. Determining, per test,
  whether a leak is purely F1 or a genuinely unjoined worker or `std::thread`
  requires the follow-up below.
- **Reproduce:** `native/tests/tsan-runtime/run_probes.sh 100 gcc clang-19`;
  `TSAN_OPTIONS=halt_on_error=1 ctest --test-dir <tsan tree> -R '^rf-va-request$' --output-on-failure`.
- **Follow-up:** qualify against a runtime with llvm#240051. Without one,
  evaluate (separately, as a production change) whether bounded shutdown can
  express its timed join through an intercepted primitive without weakening
  its bound. Also audit the one mock `std::thread` and the retained-graph
  tests.

### F2 — C2 metadata Close use-after-free: 19 tests (**production defect, highest priority**)

- **Affected:** `ir_c2_contract`, `channel_disable_c2_{once,cycles,fail,throw,
  refuse,reentry,concurrent,close,detach-fail,pending,enable-inflight,
  failed-detach}`, `c2_comms_registration_close{,-enabled,-refuse,-fail,-throw,
  -unknown-throw}`.
- **Evidence:** in `ams_mel_ir_c2_metadata_close` (`native/src/ir_c2.cpp:1793`),
  `std::lock_guard lock{owner->state->mutex}` is still in scope when
  `delete owner` runs. When the owner holds the last `shared_ptr` to
  `MetadataState`, the mutex is freed, and the guard's destructor then unlocks
  freed memory. TSan: `heap-use-after-free` in `pthread_mutex_unlock` ←
  `~lock_guard` ← `ams_mel_ir_c2_metadata_close`, with the free at
  `~ams_mel_ir_c2_metadata` ← the same call. This is single-threaded, so it is
  a genuine bug independent of TSan.
- **Reproduce:** `TSAN_OPTIONS=halt_on_error=1 ctest --test-dir <gcc tsan tree> -R '^channel_disable_c2_once$' --output-on-failure`.
- **Follow-up:** separate corrective PR (production change, out of scope here)
  with a C regression and an ASan control.

### F3 — Mock comms `bind` data race: 4 tests (test-mock defect, preliminary)

- **Affected:** `comms_metadata_{health,image,stacked,acquisition}_concurrent`.
- **Evidence:** concurrent `submit_comms_test` calls write the mock's
  `channel_` in `bind` (`native/tests/mock_provider.cpp:2233`) without
  synchronization.
- **Reproduce:** `ctest -R '^comms_metadata_image_concurrent$'` (TSan tree).

### F4 — Other data races: 4 tests (unclassified; 8 races total with F3)

- `rf-job-pointing`, `rf-job-tx-groups`, `comms_metadata_scheduling_scheduling-pending`:
  the first report's summary frame is TSan's `operator delete`
  (`tsan_new_delete.cpp:150`). The scheduling case includes a mock
  `MockC2Channel` destructor (`mock_provider.cpp:4150`) erasing a map that a
  completion worker reads. Interleaved F1 leak reports were also present.
- `image_checkout_wait-close`: `ams_mel_ir_image_checkout_close`
  (`ir_stream.cpp:2061`, `std::exchange` on the shared handle) races the test
  thread's read of the global `receiver` in `wait_receive`
  (`test_image_checkout.c:105`). Preliminary: test handle sharing, not yet
  production.

### F5 — RF ProductRx guard-page exceptions: 5 tests (known, pre-existing)

- `rf-product-rx-{large,extra-large}-registration-throw-active`,
  `rf-product-rx-{large,extra-large}-mid-callback-close`,
  `rf-product-rx-extra-large-pages`: the TSan runtime's SEGV handler catches the
  mock's deliberate inaccessible-page probe in `require_inaccessible`
  (`mock_rf_provider.cpp:430`). These are the same five guard-page cases already
  failing under ASan (NATIVE-QA-002 / NATIVE-QA-003).

### F6 — Clang TSan link failure (build)

`test_ir_buffer_allocation.cpp` defines sized `operator delete`/`delete[]`.
These duplicate the definitions in Clang's static `libclang_rt.tsan_cxx`,
which stops the full Clang TSan build. The GCC shared runtime links.

### F7 — GCC `-O1` `stringop-overread` (build)

GCC 14 at `-O1` with TSan stops on `-Werror=stringop-overread` in the existing
malformed-image-flag fixture (vendored `FrameHeader::setFlags`, reached from
`mock_provider.cpp`). The vendor source is not modified and the warning is not
suppressed; GCC TSan qualification here uses `-O0`.

### F8 — `rf-job-interval-event-controls` TSan out-of-memory: 1 test (unclassified)

Under GCC TSan this test exceeds its 30 s CTest timeout. It passes in
uninstrumented Debug and Release. Run singly with a 300 s bound
(`TSAN_OPTIONS=halt_on_error=1 timeout 300 ./test_rf_job_interval_event_controls`),
it produced no output for 153 s and then exited 66 with `ThreadSanitizer: out
of memory: failed to allocate 0x1a0000 bytes of InternalMmapVector (error code:
12)` followed by `CHECK failed: ... unable to mmap`. The host had 59 GiB free.
Preliminary: exhaustion of TSan's own address space or allocator rather than
physical memory. A test-induced unbounded growth is not excluded.

### Count reconciliation

563 (F1) + 19 (F2) + 4 (F3) + 4 (F4) + 5 (F5) + 1 (F8) + 2 (the two SEGVs
fixed here) = 598.

## Limitations

- Mock-provider, single-host evidence only. There is no real provider, Squall,
  hardware or hosted-CI claim.
- The complete TSan matrix is **not** qualified (F1–F7). The focused stream
  scenario still exits non-zero under TSan because of F1.
- The newer-runtime fix is documented upstream, not measured: no
  qualifying runtime was available.
- PR #333 was not updated. It may be rebased onto this change only after this
  PR merges, and its complete TSan gate remains blocked by F1–F7.
