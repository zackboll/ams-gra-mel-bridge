# NATIVE-QA-003 — Production shutdown and deferred-teardown quiescence

## Why a separate operation

[NATIVE-QA-002](native-qa-002-track-teardown.md) observed 337 crashes in 1,500
production-facade runs of the documented zero-timeout request poll. Terminal
publication lets the caller return from `main` while a detached worker is still
dropping its channel and Session references. The worker's `dlclose()` runs
`__cxa_finalize` concurrently with glibc's process-exit handlers. Provider
ownership up to unload was correct; there was no application-visible edge
*after* unload. The QA-002 wrapped test `main` is neither a production fix nor
proof of thread retirement. No exit handler is added here.

### Design and C ABI review

| Alternative | Decision |
| --- | --- |
| Strengthen Wait/Close or add an `atexit` handler without changing the ABI | Rejected. Wait(0) must not wait for unload, request abandonment cannot cancel a future, and Channel/Session Close may be deferred. Awaiting an unbounded future in Close or at exit can deadlock, including on callback reentry. A provider destructor may itself need consumer cooperation. |
| Session-associated completion owner or quiescent Session Close | Rejected as the final fence. Requests can outlive both public owners; Image leases and Buffers can outlive views and streams. RF Data, C2 and Admin don't share an IR Session. A separate token per Session would still require an aggregate fence and could miss provider registrations or unloads already in progress. |
| Coordinate `dlclose` on a separate thread, defer it to shutdown, or pin DSOs | Rejected. Moving the race to an unloader thread still needs a bounded exit fence; a blocked destructor could also delay unrelated providers. Deferring all releases changes unload timing, and pinning solely to avoid this race breaks ordinary unloading. |
| Explicit bounded facade shutdown plus shared joinable worker retirement | Selected. Counts actual loader obligations independently of workers and waits for real pthread joins without changing request results, provider dispatch, or deferred cleanup. No new thread or mandatory wait on the ordinary Close/Wait paths. |

Add one C11 symbol, `ams_mel_shutdown(uint32_t timeout_ms, char *diagnostic,
size_t diagnostic_capacity, size_t *diagnostic_required)`, returning the existing
`ams_mel_status_t`. No records, enums, existing symbols, SONAME or symbol
version definitions change. `ams_mel_get_abi_version` still reports 0.1; new
callers need a facade that exports the new symbol. Python can still import
against an older facade; only calling `shutdown` then raises `SYMBOL_NOT_FOUND`.
Existing binaries continue to load but do **not** gain a shutdown guarantee
without invoking the new fence. The ABI review here is the proposed contract;
independent review is requested on the PR, not inferred from this document.

## Contract and ordering

1. Stop submitting work and coordinate application threads, close all
   provider-backed owners, and return held frame/checkout and Buffer
   obligations. Provider-independent snapshots do not by themselves pin the
   library. Closing a request is legal without waiting and does not cancel it.
2. Call shutdown from outside all provider callbacks and completion threads.
   It is **irreversible** and scoped to one loaded facade instance, across IR
   and RF. The first valid call closes top-level `SharedLibrary` admission even
   with timeout 0, and even if the call times out. A load already admitted may
   finish. Existing owners remain usable and closable during the drain. The
   operation does not change how existing handles admit their own work. No
   further provider operation can become admissible after successful shutdown:
   there are no provider-backed graphs left and admission stays closed.
3. `AMS_MEL_OK` requires zero admitted loader obligations, successful return
   from every corresponding `dlclose`, and all facade completion workers
   joined. `dlclose` releases our reference, not another component's loader
   references, GNU NODELETE/TLS pins, or a provider's independent resources.
   Success does not independently certify a provider's own thread/callback
   semantics. A result returned by request Wait only makes the cached result
   available, not this ordering guarantee.
4. `AMS_MEL_TIMEOUT` means the fence was not established. Zero polls; all
   other calls have one monotonic waiting budget across resource and worker
   retirement, not one timeout per worker. Scheduling and time to take the
   short registry lock are not real-time guarantees. Repeated calls retry the
   same drain; concurrent callers have independent deadlines. After success,
   all subsequent valid calls succeed. `AMS_MEL_INTERNAL_ERROR` reports
   failure to establish unload/retirement (including a loader or join error).
5. Live owners, never-ready futures, failed deferred detach, uncertain Buffer
   release, post-dispatch failure retention and RF callback registrations which
   require permanent DSO residency can cause timeout indefinitely. There is no
   force-unload, cancellation or timeout-to-success conversion. A consumer
   that cannot achieve the fence must not treat timeout as permission to run
   normal exit handlers; the application must decide its failure policy. For
   example, an isolated worker process can report failure to its supervisor
   and use `_Exit` instead of running normal shutdown handlers. There is no
   automatic process termination or implicit language finalizer behavior.
6. Synchronous ABI reentry during provider calls, loader initialization or
   destruction, and reentry on a completion thread, including from its TLS
   teardown, returns `AMS_MEL_INVALID_ARGUMENT` without sealing admission.
   Independently initiated provider thread callbacks are not a supported place
   to invoke shutdown. The public facade does not accept consumer callbacks.
   The gate is not a mechanism for unloading the facade itself while another
   thread is using it, and does not support a post-fork child of a live facade.

### Invariants and audit

- The single `SharedLibrary` wrapper starts counting before `dlopen` and ends
  after the destructor's `dlclose` returns; failed loads unwind, and a retained
  reference keeps the original obligation. Its four constructors are reached
  from IR Session (both Open variants), RF DataMEL, RF C2MEL and RF AdminMEL.
  IR children, standalone Buffers, frame leases and claim/deleter paths retain
  the Session. RF child claims and deferred shutdown hold their corresponding
  parent; ProductRx, VA status and Job interval status registration shells can
  also hold a permanent shared DSO reference. Failed-detach and uncertain
  ownership graphs are not reclassified as quiescent. No provider method or
  provider destruction is performed with the registry mutex held.
- All 16 launch sites create a registry entry before pthread creation (including
  the unscheduled window) and remove it on failure or successful join. They
  are C2 mode, Navigation, Instrumentation level, Track update and system
  response, CameraCommand, CameraProtect, CalibrationConfiguration,
  CalibrationStatus, Erase, C2 system response, the common request template
  (including Scheduling typed and StackedImage/IR inherited operations), RF
  ProductRx create, RF VA create, RF Job create and RF Job finalize. The
  test-only RF never-ready worker still bypasses only the QA-002 observer,
  not the production registry. Launch failures keep the established
  pre-dispatch refusal / post-dispatch retention policies.
- The task owns its captures until after its callable returns. The registry
  can reap completed pthreads during submission without blocking; during
  shutdown one caller reserves a particular join and releases the registry
  lock before waiting. A successful join includes pthread TLS/key destructors.
  No join waits on the calling worker, and no worker waits for the fence. The
  structural shutdown predicate is evaluated under the admission/registry
  lock. Registry storage has process lifetime but does not pin any provider.
- The implementation targets the currently qualified Linux/glibc platform;
  bounded retirement uses GNU `pthread_tryjoin_np` and `pthread_clockjoin_np`
  (glibc 2.31 API). It does not add a glibc version newer than that already
  needed by the compared builds. Non-glibc platforms are not qualified.
- Acquisition Image standalone Disable, restart on the same attachment, and
  frame/checkout ownership are unchanged. Shutdown does not attempt to disable
  or restart a channel. An outstanding frame can block the fence even after
  Close; returning the frame can allow deferred cleanup to finish.

## Usage

After stopping producer threads and closing owners in the application:

```c
const ams_mel_status_t status = ams_mel_shutdown(10000U, NULL, 0, NULL);
/* Continue normal termination only if status == AMS_MEL_OK.
 * Otherwise remediate/retry, or choose an application-specific failure path. */
```

```ada
--  Outside the scope of provider-backed owners, or after explicit Close:
if AMS.MEL.Shutdown (10_000) then
   --  The native fence is established.
   null;
else
   --  Drain remaining obligations or take the application's failure path.
   null;
end if;
```

`ams_mel::shutdown(10_000)` in Rust (also exposed by `ams_mel_ir` and
`ams_mel_rf`) returns `Result<(), Error>`; match `ErrorKind::Timeout` without
treating it as success. In Python, call `ams_mel.shutdown(10_000)` after leaving
the owners' `with` blocks; it returns `None` on success and raises `MelError`
with `ErrorKind.TIMEOUT` on timeout. Callers should make this an explicit
application-level step, not a `Drop`, `Finalize`, `__del__` or `atexit` action.

## Source and regression evidence

- Baseline `d2261daed6d8266626802016531a38b646a63269`, tree
  `375eb05818b59257d6010467260eae8e421aec72`. GitHub confirms #301 and #295
  merged; both are ancestors. No vendor delta (825 files; subtree
  `47a16b10c1382f84814d63549f1d082c852d1c79`). No change to the pinned IR API
  catalog or coverage evidence: 127 headers, 148 operations, safe Ada 68,
  partial 9, missing 7, provider-only 64, native-only 0. Shutdown is a facade
  service, not an upstream MEL operation. Both coverage audits ran 96 controls.
- Test-disabled GCC Release ABI: 362 → 363 exports, only
  `ams_mel_shutdown@@AMS_MEL_0.1` added. Normalized symbol digests
  `f329ba069da68c0c11333de263c9f52bd6943b6dca69ea30154c62bf09ee4ee0` and
  `4c1c79b1a646921499d6cbe87ff3d2ddf265b6f16f32cb7a26bece63675c73a9`;
  `libams_mel_c.so.0`, version definitions and lack of RPATH/RUNPATH preserved.
  The compared x86-64 candidate also records the GNU dynamic loader as a
  dependency (TLS access); the maximum GLIBC version requirement is 2.34 in
  both builds.
- Build the compiled-C regression with `AMS_MEL_BUILD_TESTS=OFF` and
  `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, passing the separate mock DSOs as
  `AMS_MEL_SHUTDOWN_IR_MOCK` and `AMS_MEL_SHUTDOWN_RF_MOCK`. This is also run
  by `make test-build-isolation` in a third, disposable build tree. No QA-002
  test export or main wrapper is available in the regression. Barriers hold
  worker entry, future release, destructor progress and actual pthread exit.
  Cases cover IR and RF pending work, multi-Session and concurrent fences,
  zero polls, timeout/retry, no new IR or RF admission, repeated provider
  unload, retained RF and failed IR detach, acquisition Disable/restart with
  a held frame, and provider/worker reentry. A test-owned RF pin allows the
  mock's own heap fixtures to be cleaned separately *after* the facade fence;
  the independent IR unload case observes a real, unpinned facade `dlclose`.
- A direct link of the new regression against baseline Release fails on the
  missing symbol. Adding a disposable trivial-success shim to the baseline
  fails the unscheduled-worker timeout assertion. Reusing the QA-002
  instrumented production facade and amplified mock under Clang 19 ASan and
  glibc 2.41: a 24-way negative control reproduced `__cxa_finalize` in 116 of
  150 runs; the other 34 were sanitizer failures without that symbol, not
  successes. The candidate's otherwise equivalent zero-timeout polling
  consumer, with explicit shutdown, passed 1,500/1,500 with the same mock and
  another 1,500/1,500 with the current mock, both at 24-way parallelism and
  with ASan leak detection off. No production sleep, sanitizer suppression
  or provider pin was introduced.

## Local qualification

Native source qualified in `67e176c6dbd66602a4ad9ece9b36c10268bef05f`, tree
`e32f4ab8d4756c671ecba1a4405c2d2344f219a4`. The follow-up updates Python
test-only inventories and this report; PR #305 records the final head and
hosted integration identity.

| Gate | Result |
| --- | --- |
| CMake `-DAMS_MEL_BUILD_TESTS=ON`, build and `ctest --output-on-failure` | GCC 14.2 and Clang 19.1.7, Debug and Release: 1,306/1,306 each |
| Test-disabled `ctest --repeat until-fail:30` | GCC Debug/Release: all 11 production cases |
| Test-disabled Clang ASan and ASan/UBSan, Debug | `ctest --repeat until-fail:30`: all 11 cases in each build; same with `detect_leaks=1 -E retained`: nine non-retaining scenarios in each. The two retention cases deliberately cannot report successful normal exit. |
| Existing lifecycle tests, Clang ASan and ASan/UBSan | `ctest -R '^(channel_disable_(track\|acquisition)_\|unload_quiescence_\|rf-data)'`: 79/79 in each build |
| `make test-policy`; `make check-ir-api-coverage` | 339 policy tests and 96 coverage checks, respectively |
| `make format-ada`; `make check-ada-format`; `make check-ada-docs-changed` | Passed; one new public declaration, zero annotation gaps |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Both passed; the Ada shutdown-only subprocess also passed linked to the production facade |
| `cargo check`, `cargo fmt --all -- --check`, `cargo clippy --workspace --all-targets -- -D warnings` | Passed; workspace test invocation against separate test facade: 1,028 passed, 17 intentionally ignored |
| `python3 -W error -m unittest discover -s python/tests -v` and `compileall` | 1,144 tests passed against a separately configured test tree; production shutdown subprocess and pre-shutdown facade import compatibility checked separately |
| Strict C11/C++20 with GCC and Clang (`-pedantic-errors -Werror`); vendor and text checks | Passed for shutdown regression and implementation; vendor integrity verified 825 files |
| Current-source docs with pinned enhancer 0.1.8, GNATdoc 26 and GNAT 16 | Passed: Rustdoc and Python references generated, 3,300 manifest files, GNATdoc 5,441/5,453 documented, 123 informational warnings |

Sanitizer builds use `-fsanitize=address[,undefined] -shared-libasan
-fno-sanitize-recover=all -fno-omit-frame-pointer -g` with the matching Clang
runtime on `LD_LIBRARY_PATH`. The leak-enabled mixed test explicitly clears
the RF mock's pre-existing test heap roots after facade quiescence. It does not
hide allocations from the sanitizer or clear any production retention.

## Qualification limits

Qualification is with compiled mocks, not a real provider or hardware. No
claim is made about the five existing RF guard-page sanitizer failures or the
Track metadata invalid-enum UBSan failure documented in NATIVE-QA-002. Focused
sanitizer results and exact candidate/integration identities are recorded on
the delivery PR. ThreadSanitizer's installed runtime does not intercept GNU
`pthread_tryjoin_np` or `pthread_clockjoin_np`; its full run also conflicts with
pthread interposer. A standalone TSan control reports a thread leak for a
successfully joined `pthread_clockjoin_np` worker, but not for the same
worker joined via `pthread_join`. With the pthread interposer removed, the
production poll still reports this join diagnostic. This is not a clean race
qualification; no instrumentation or suppression changes were made to the
production facade to obtain a pass.
