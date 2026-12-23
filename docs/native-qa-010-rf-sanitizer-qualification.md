# NATIVE-QA-010 — RF sanitizer qualification

The frozen starting main is `6fdef202c39ebed61608a028f534b47a709be59c`
(tree `26a8e5f5b5770b2a8ce59e092abb1db3019b2d12`, native subtree
`36ca5df588d0941f729ca3cf236a8c682c259a13`). The only open PR at intake
was #382, an Ada IR audit with no overlapping files. QA-004 and QA-007
through QA-009 are historical evidence, not the current baseline. No IR,
production or public interface source is changed by QA-010.

## Fixture changes

- **RF job observations:** use the same mutex to destroy the vector storage
  as to update or observe the per-owner counters. The mock keeps its existing
  IDs, counters and notifications; there is no new reference to the provider.
  The C11 `rf-job-request-v2` abandonment case releases the observer pin,
  waits on the existing bounded quiescence probe, checks `RTLD_NOLOAD`, and
  requires exactly one C2 destruction and unload, in order after shutdown.
  The probe is not a join or a replacement for the QA-007 shutdown fence.
- **ProductRx guard pages:** the fixture now tests one byte via a self
  `process_vm_readv` and requires `-1/EFAULT`. Success or any other error
  fails. The five historical fault probes used an intentional volatile read
  in a child and required the kernel `SIGSEGV` wait status; sanitizer signal
  handling returned a different status. No page extent, protection,
  production callback read, release ordering, or regular/negative control
  assertion changes. Linux self-process memory read support is required for
  this mock test; a policy denial is not accepted as an inaccessible page.
- **Interval-event controls:** samples of the frozen GCC TSan process found
  work in the sanitizer's loader interceptors in the per-byte observer loop.
  The test now resolves the same accessor once per span and still compares
  every byte. The reference is scoped to a synchronous check, not kept
  through provider teardown. The repeat count and CTest timeout are unchanged.

The production QA-007 acceptance predicates, retention manifest, negative
control status checks and prior IR corrections are unchanged. This is
mock-provider qualification, not real-provider or hardware qualification.

Raw qualification evidence is retained under
`/home/zboll/git/ams-native-qa-010/build/qa010/log`.

## Frozen inputs and inventory

The runtime/evidence candidate was commit
`761b683780ff3a96ba61f934f2425f681da26487`, tree
`4fdfa306ff464d082877c1c7f70222dc5a700f07`, native subtree
`dd934aa875679b1456bca5da0f713658e900e914`. Subsequent qualification-ledger
edits do not change these runtime inputs. All campaigns used the local Linux
6.12.122 x86-64 host (glibc 2.41), GCC 14.2, Clang 19.1.7 and CMake 3.31.6.
`base-gcc-tsan-inventory.log` and `gcc-tsan-inventory.log` contain the full
CTest manifests. Both have 1,668 names and 238 `rf-` cases, including 171
ProductRx cases; 164 RF cases have a nonempty CTest retention declaration.
The declarations in exec children are additional and are set by their bodies.
The manifests differ only in their build-directory paths. The extracted RF
manifest `base-rf-inventory.json` has SHA-256
`6f5fedbafa078397fa18fb6f3a723e86534ab31a508c0545f0b7f3dea10cb899`.

## Findings and evidence

| Finding | Disposition |
| --- | --- |
| F4 RF static observation storage | **Mock synchronization corrected.** Exact-main focused TSan reproduced the final vector deallocation versus the worker's mutex-protected `MockC2MEL` write: GCC in `rf-job-tx-groups`; Clang in `rf-job-request-v2` and `rf-job-pointing`. There was no vector-race report in either candidate TSan focus, the full candidate inventory, or the two five-run controls. This does not qualify arbitrary DSO unloading or assert that the three tests always exit cleanly. The bounded C11 check verifies real unload with no observer pin; interval-status retains its existing per-owner counter assertions. |
| F5 five ProductRx guard-page cases | **Test expectation mismatch under sanitizer signal handling, corrected in the mock.** The exact-main GCC and Clang ASan and TSan stacks identify the deliberate read in `require_inaccessible`. The original CTest failures are retained. All five pass under candidate ASan (leak detection enabled), UBSan and TSan on both compilers. Five independent runs per compiler in ASan and TSan also passed all five. A standalone adjacent-page control returned `1` and byte `127` for the readable page, and `-1/EFAULT` for `PROT_NONE`, under each of GCC and Clang ASan, UBSan and TSan. It exercises the permission oracle, not the ProductRx callback. |
| F8 interval-event timeout | **Test infrastructure overhead under TSan, corrected.** Exact main timed out at its unchanged 90 s CTest limit on both runtimes. Three GDB samples of a separate exact-main GCC run show byte indices 720 → 1,728 → 7,972 during the first 8,192-byte span, in TSan's loader/module enumeration paths. RSS grew from about 0.8 to 2.6 GiB in about 15 s. That diagnostic was terminated intentionally (`wait` was issued from the wrong shell; exit status unavailable). The baseline CTest run did not itself report OOM. The historical `InternalMmapVector` error is consistent with the sampled runtime work, not evidence of physical-memory exhaustion or of a production deadlock. The candidate passed both focused TSan lanes (GCC 19.1 s, Clang 11.3 s), the full GCC lane (28.4 s), and all ten additional TSan starts (12.5–17.8 s). No retry, timeout or assertion change was needed. |
| Declared RF graphs and completed workers | **Not retired by the fence in these runs.** QA-007 accepted only `AMS_MEL_TIMEOUT` with the exact outstanding-loader message for a declared case; that is not a successful fence. In the full GCC TSan baseline, `rf-product-rx-worker-shutdown-throw` and `rf-product-rx-vita-receive-close` failed this way at process exit. The candidate reported it for `rf-product-rx-direct`, `rf-product-rx-i8`, `rf-product-rx-receive-close`, `rf-product-rx-direct16-sync-callback` and `rf-product-rx-i8-receive-close`. These are failures even when the test body passes. They do not establish that every outstanding reference was permanent or that a previously successful join was missed. |
| RF Job exec children | **Deliberate post-send/shutdown retention plus real unjoined-worker reports.** The child returns through the wrapper with its own exact retention declaration; the parent still requires exit 0. `rf-job-tx-groups` in the full candidate run, and `rf-job-request`, `rf-job-request-v2`, `rf-job-pointing` and/or `rf-job-tx-groups` across focused runs, showed intermittent child-exit failures instead. A parent may also report a worker after its status assertion fails. These are not a recurrence of the vector race. No retention declaration, child status, or fence predicate changed. |
| ProductRx destructive negative controls | **Deliberate child behavior; TSan failure retained.** The three `negative-no-library-pin`, `negative-no-exact-lvalue`, `negative-old-close-order` cases passed ordinarily and under both focused UBSan builds. Under TSan the `_exit` child may report a finished, unjoined worker and exit 66; the full candidate no-pin child instead produced an unknown-module SEGV translated to status 66. The parent rejects 66 in both cases. Neither counts as a pass, and the no-pin child does not establish a fault in the enabled pin path. |
| LeakSanitizer | **Separate mock lifetime backlog.** The 29 non-guard baseline RF ASan failures and 30 candidate failures are LSan reports. The newly selected interval-status case was not in the initial baseline focus. Representative stacks allocate during DSO initialization, then lose the module mapping on unload. The RF mock has five existing heap roots for pending futures, endpoint/callback maps and its reuse buffer; only the production shutdown fixture explicitly empties and deletes them. These observations are not evidence of a new production leak, and the full per-allocation attribution and safe reclamation for general fixtures remain out of scope. Leak detection was not suppressed. |

The full candidate GCC TSan run also reported the unchanged IR Image Control
child-exit case, the previously classified cross-family exception signature,
and four declared IR retention failures (`common_track_detach`,
`ir_erase_finish_failure`, `channel_disable_instrumentation_deferred-detach`,
`ir_scheduling_scan_detach-fail`). The baseline showed the Image Control
failure. No previous IR correction or qualification is replaced. All of
these cases remain failures in their observed run.

## Native matrix and ABI

Each lane used a separate Ninja build tree. Sanitizer Debug builds used
`-O0 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all` plus the indicated
sanitizer. TSan used `setarch x86_64 -R` and `TSAN_OPTIONS=halt_on_error=1`;
ASan used the same launcher with `detect_leaks=1:halt_on_error=1`;
UBSan used `halt_on_error=1:print_stacktrace=1`. No suppressions. The
initial baseline focused selection had 176 cases; it included eight layout
or header executables not built in the partial baseline ASan / Clang TSan
trees. Those are **not run**, not sanitizer failures or passes. The fixed
candidate selection builds those targets and adds the interval-status and
event-extension regressions. Raw JUnit XML, CTest output and status files
are kept per lane. The baseline GCC TSan driver was inadvertently edited
while it was open and exited 2 *after* writing the independently completed
full CTest XML and status 8. Subsequent drivers use frozen copies.

| Lane | Exact-main baseline | Runtime candidate |
| --- | --- | --- |
| Full GCC TSan | **1,656/1,668**, RF **227/238**, exit 8 | **1,653/1,668**, RF **229/238**, exit 8 |
| Focused GCC TSan | 166/176, exit 8 | 169/178, exit 8 |
| Focused Clang TSan | 157/176, 8 not run, exit 8 | 173/178, exit 8 |
| Focused GCC and Clang ASan (each) | 134/176, 8 not run, exit 8 | 148/178, exit 8 (LSan) |
| Focused GCC and Clang UBSan (each) | Not run | 178/178, exit 0 |
| GCC and Clang Debug and Release (each) | Not run | 178/178 focused and 1,668/1,668 full, exit 0 |
| Bounded TSan controls (9 × 5 per compiler) | Not run | GCC 42/45, Clang 41/45, exit 8 (retention child status); all guard, interval and sampled unload synchronization checks that ran had no vector race |
| Bounded ASan guard controls (5 × 5 per compiler) | Not run | 25/25 per compiler, exit 0 |

Tests-disabled GCC Release ran `production_shutdown_*` **25/25** each,
both normally and using the existing QA-007 `nopidfd 22` launcher. Separate
GDB witnesses in `retirement` show `ams_mel_shutdown` → `ppoll` and
`ams_mel_shutdown` → `join_until` → `pthread_clockjoin_np`, respectively;
both inferiors exited normally. That is a forced fallback on this kernel,
not a test on an older kernel. Separate main and candidate production
libraries are byte-identical (SHA-256
`cd2ea358ecae7eabe9bb3a656fe483d3148f49cdb81c3a71cad3f845cfdd8601`), with
404 `AMS_MEL_0.1` exports, SONAME `libams_mel_c.so.0`, maximum `GLIBC_2.34`,
no test exports and no RPATH/RUNPATH. Public headers, export map, production
sources and binding sources are identical to exact main.

The pinned documentation build and internal artifact verifier passed on the
runtime/evidence candidate. GNAT 16.1.0, GNATdoc 26.0.0 and GPRbuild 26.0.1
produced a non-deployable artifact: 3,610 files, 5,872 of 5,890 documented
entities, and 138 informational warnings. Manifest SHA-256:
`b17b9b5e7ef3a8b4e204b7749c4813e57bb275d8b0a5167c00d729e5b7354582`.
See `runtime-docs-build.log` and `runtime-docs-summary.json` for its exact
identity. This is not a hosted documentation or browser run.

## Coverage and evidence reuse

The task-owned record `docs/coverage/changes/native/rf/native-qa-010.json`
is source-only, with no status credit. The mock file checkpoint follows
`rfmel-ada-001-provider-version` and preserves both version identities. The
two C test checkpoints have predecessor `baseline`. The local PR-shaped
replay on synthetic commit `e7f1f92590d855b7c0d90288e8e722b5fdc81998` against
the frozen first parent exited 0: no regressions, declaration, denominator,
exclusion, promotion, qualification or limitation changes.
Proposed ledger SHA-256:
`bccea76136465f89c5c47f302ffc7c3e02ea1dfbaf14d36f6d4a7123d1215b96`.

Native and language execution depends on the three changed RF test sources,
the rest of the native tree and the respective language sources/build inputs.
Production ABI checks use the tests-off source/header/link inputs; shutdown
also uses the mock DSOs. Coverage uses the three checkpoints, live history
and validator inputs; publication binds exact Git identity. A change only to
this qualification note requires a freshly bound delivery artifact and tree
verification, not repetition of the native matrix. If main moves, compare
these inputs before carrying results forward. Do not replace historical logs.

Full Clang TSan was not executed (the historical F6 sized-delete link
collision is unchanged; focused targets link). GCC TSan at `-O1` was not
executed (historical F7 vendored warning); full ASan/UBSan and sanitizer
qualification of fallback retirement were not attempted. QA-007's fallback
interceptor backlog remains; this task measured successful functional
retirement on both paths, not TSan accounting on every runtime. No complete
sanitizer, real-provider, RF hardware, or other-platform qualification is
claimed.

## QA-010A follow-up

The historical results above are unchanged. See
[NATIVE-QA-010A](native-qa-010a-rf-mock-lifetime.md) for the separate ownership
analysis, corrections, regression evidence, and qualification on the combined
branch. The original failing gates are not reclassified as passes.

The follow-up passed both mandatory RF ASan/LeakSanitizer lanes: **179/179
per compiler**, no skips or sanitizer diagnostics, both CTest exits 0. This
clears the historical LSAN blocker on the combined branch; the nonzero TSan
lanes remain failures. No full TSan, real-provider, or hardware qualification
is claimed. The exact delivery identity and independent review request are
recorded separately on the combined PR.
