# NATIVE-QA-012A — Admission observation token cleanup

This follow-up corrects three successful return paths in C fixtures. It does
not change production admission, ownership, shutdown, ABI, callbacks, retention
declarations, fixtures' provider graphs, or sanitizer settings. See the
[QA-012 dashboard](native-qa-012-final-sanitizer-qualification.md) for the
unchanged full-matrix results and combined disposition.

## Ownership reconciliation

Operation 0 allocates the 16-byte observer at `native/src/provider.cpp:39`.
It owns one `shared_ptr<CompletionAdmission>`, not a permit, Session, request,
provider or DSO. Operation 2 deletes that observer and nulls the caller's
pointer (`provider.cpp:42`). The extra 24-byte allocation reported in weak
and close-first cases is the `make_shared<CompletionAdmission>` allocation
from Session creation (`provider.cpp:311`); the orphaned observer was its
last owner. The retained cases have independent owners of the admission state.

| Original fixture site (frozen main) | Affected branch | Final ownership observation and release |
| --- | --- | --- |
| `test_common_channel_view.c:148`, `main` | Four `weak` / `close-first` cases; these branches bind but do not snapshot | Release on the shared successful return, after the existing parent and DSO closure and weak-view rejection/unload checks. |
| `test_completion_cross_family.c:1016`, `run_failure` | Ten permanent post-send failures (types 1, 3, 4, 5, 6) | Release after checking that the second send was refused and that the first still owns one active permit and one channel request. No future rescue or graph cleanup. |
| `test_ir_calibration_status.c:608`, `isolated_post_send` | Both post-send failpoints | Release after the active permit, request accounting, public Close and zero destruction/unload assertions. The retained future is never consumed. |

The audit scanned every call to `ams_mel_test_admission` in the tracked tree
and followed successful returns after operation 0. The other `common_channel_view`
return paths (reverse cross-family, recoverable failure, close race and normal
tail) already released. In `completion_cross_family`, the admission helper
routines release through their cleanup paths; the recoverable types 0/2 and
non-permanent paths already released. CalibrationStatus `lifecycle` releases
its original token and each loop rebind. The other callers already pair release
with their successful exits: Common Health, Common Instrumentation/Track, C2
SystemTrackDataResponse, CalibrationConfiguration, CameraCommand,
CameraProtect, Erase, Scheduling foundation/scan/stare/track, Stacked
foundation and Public Common. The Python Scheduling test context manager
releases in its `finally` block. Failure-abort behavior is unchanged.

## Leak-enabled replay: all 17 original failures

The following measurements are identical in GCC ASan, GCC ASan+UBSan, Clang
ASan and Clang ASan+UBSan (LSan enabled in all four). Figures are reported
bytes/allocations. Each original row failed with CTest 8; `pass` below means
the individual replay case passed, not that the lane exited 0.

| CTest case | Original | QA-012A | Disposition |
| --- | ---: | ---: | --- |
| `common_c2-weak` | 40/2 | pass | Observer and last admission reference gone |
| `common_image-weak` | 40/2 | pass | Observer and last admission reference gone |
| `common_c2-close-first` | 40/2 | pass | Observer and last admission reference gone |
| `common_image-close-first` | 40/2 | pass | Observer and last admission reference gone |
| `ir_calibration_status_post_send_allocation` | 16/1 | pass | Observer gone; retention still asserted |
| `ir_calibration_status_post_send_worker-launch` | 16/1 | pass | Observer gone; retention still asserted |
| `admission_retention_1_allocation` | 6,130/28 | 6,114/27 | Observer gone; retained Mode graph and fixture owners |
| `admission_retention_1_worker-launch` | 6,130/28 | 6,114/27 | Same |
| `admission_retention_3_allocation` | 2,251/15 | 2,235/14 | Observer gone; retained Navigation graph and fixture owners |
| `admission_retention_3_worker-launch` | 2,251/15 | 2,235/14 | Same |
| `admission_retention_4_allocation` | 6,362/28 | 6,346/27 | Observer gone; retained Instrumentation graph and fixture owners |
| `admission_retention_4_worker-launch` | 6,362/28 | 6,346/27 | Same |
| `admission_retention_5_allocation` | 6,314/28 | 6,298/27 | Observer gone; retained Track update graph and fixture owners |
| `admission_retention_5_worker-launch` | 6,314/28 | 6,298/27 | Same |
| `admission_retention_6_allocation` | 6,314/28 | 6,298/27 | Observer gone; retained Track response graph and fixture owners |
| `admission_retention_6_worker-launch` | 6,314/28 | 6,298/27 | Same |
| `ir_buffer_foundation` | 2,396/30 | 2,396/30 | Independent Buffer retention; no observer stack |

The unchanged Buffer executable was run directly by its original CTest
registration in all four lanes. Its two direct allocation roots are
`ams_mel_ir_buffer_open` called by `refusal("foundation-init-throw", ...)`
(`test_ir_buffer.c:390`, through line 147) and by `foundation-retained`
(`test_ir_buffer.c:395`). Throwing `init` may have kept the storage address;
the implementation intentionally abandons the owner on the exception
(`ir_buffer.cpp:87–90`). In the second path the mock keeps a second provider
Buffer reference; `Close` refuses at `ir_buffer.cpp:245` without consuming the
handle, and the fixture intentionally leaves it live at process exit. The
ordinary teardown/unload checks precede those two scenarios. This is a
retained-test-scenario finding, not a token defect, a proof of provider-side
quiescence, or a sanitizer pass.

## Targeted run and limits of evidence reuse

The local replay root is `/home/zboll/git/ams-native-qa-012/build/qa012a`.
`python3 -B -W error /home/zboll/git/ams-native-qa-012/build/qa012a/run-targeted.py`
invoked the original CMake-emitted C compile and link commands for the three
changed executable targets per profile. Only the input C files, object/output
locations and absolute spelling of reused link dependencies changed. The
original admission/view test headers, generated unload-wrapper archive,
test-facade DSO and provider DSOs were reused; the Buffer executable was not
rebuilt. The replay checked every original lane manifest and artifact hash,
the GCC/Clang tool and runtime hashes, and all 1,683 CTest commands and
properties per lane with only the three rebuilt executable paths remapped.
The original tasks' working directories, failpoint environment, timeouts,
sanitizer launcher and options were preserved. The independent evidence
roots contain the raw XML/logs, commands, source and binary hashes, and
validator statuses; the original result files were not overwritten.

| Profiles | Per-profile selection | CTest exits |
| --- | --- | --- |
| GCC and Clang Debug, Release, UBSan-only | All 59 registrations of the three rebuilt fixtures: 59 passed per profile | All 0 |
| GCC and Clang ASan, ASan+UBSan | Same 59 plus Buffer foundation: 49 passed, 11 failed per profile | All 8 |
| GCC TSan `-O0` / `-O1` | 57/59 and 56/59 passed | Both 8 |
| Clang TSan `-O0` / `-O1` | 55/59 and 56/59 passed | Both 8 |

All 830 selected executions ran (774 passed, 56 failed, zero skips or
omissions). The evidence validator passed all selections; automated replay
status was 8, not a qualification pass. The 16 token-affected cases passed
in all four TSan replays. No other 012 matrix registration was restarted.

TSan failures in the replay were:

| Case | GCC `-O0` | GCC `-O1` | Clang `-O0` | Clang `-O1` | Diagnostic |
| --- | --- | --- | --- | --- | --- |
| `completion_cross_family_exception` | fail | fail | fail | pass | Exception-message free vs. copy |
| `completion_retained_exception` | pass | fail | fail | fail | Same exception-message diagnostic |
| `admission_exception_0` | pass | pass | fail | pass | Same signature on KeepAlive's exception path |
| `admission_exception_3` | pass | pass | pass | fail | Same signature on Navigation's exception path |
| `ir_calibration_status_finish_failure` | fail | fail | fail | fail | Finished worker still joinable after the declared retained provider prevents the shutdown fence |

The exception attributions are for the observed access pair only: libstdc++
exception last release versus a live owning handler copying the message.
The standalone exception controls in the original gates reproduce the
concurrent signature on both compilers and pass when ordered. Neither
`admission_exception` variant reaches the edited permanent-failure branch.
CalibrationStatus `finish_failure` does not acquire a token or enter the
edited post-send branch. Its raw logs include the declared loader-reference
timeout and the finished worker; it is not the production fallback accounting
case. A previously passing registration that reproduced a known signature
is recorded as a failure, and a clean repeat does not erase an earlier failure.

Only the three fixture translation units changed within native build inputs.
This permits reuse of unchanged registrations and ordinary tests-disabled
shutdown, ABI and standalone controls; it does not substitute for the rerun
of any registration of the changed executables or for fresh tree-bound
documentation/merge attestation. The MEL review record revalidates the
changed `isolated_post_send` scope from `baseline`, with no decision delta;
the frozen inventories, Ada binding evidence and production C ABI are not
rewritten.

The case reconciliation checked all 238 original lane evidence hashes and
the replay's exact case names, leak totals and diagnostic signatures. From
the QA-012A evidence root, `sha256sum -c targeted-evidence.sha256` verified
all 395 indexed files. These are local evidence, not a hosted attestation.

| QA-012A evidence file | SHA-256 |
| --- | --- |
| `targeted-evidence.sha256` | `86e13daec9bd719ec57c36abc62c08161f06009184c7b95826e3ba6c4246e724` |
| `case-reconciliation.json` | `ef8554871b4907dd91e2b639b143babda76e376a15d1a4a3f61e6f68617878d7` |
| `targeted-results.json` | `5b6ffa73f55d529d7b5989db05c8dca9d5ffbfb3f11b9c587d13d9cafadfd79f` |
