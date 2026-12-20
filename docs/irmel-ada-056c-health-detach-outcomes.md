# IRMEL-ADA-056C — Typed Health detach outcomes

`AMS.MEL.IR.Health_Status.Close_With_Result` extends the existing Health
owner. It uses the [shared StackedImage contract](irmel-ada-056-detach-outcomes.md)
and the [C2 extension](irmel-ada-056b-c2-detach-outcomes.md), with no new
result type, observer interface, synchronization implementation, attachment
profile, or Health report semantics.

## Pinned contract and lifecycle

The IR MEL pin is `8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`). `Control.h` (blob
`3f0bb20294374e37d88ea636c089d92bfab1d7a8`) declares required
`Return detachChannel(std::shared_ptr<Channel>)`. Health uses the original
base shared owner and Control from attachment. `CommonIR_MEL.h` (blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`) defines `Return : uint32_t`:
Success=0, BadPointer=1, Fail=2, NotSupported=3, NotImplemented=4. These values
do not define physical side effects or retry safety. See the
[Control audit](irmel-ada-054-control-contract.md) and the
[completeness audit](irmel-ada-055-completeness-audit.md).

The single typed Health profile covers Attached and Enabled owners, failed
lifecycle transitions, parent-first Session closure, inherited common requests,
and Health report receivers. The pinned `HealthStatusChannel` adds report
registrations, not future-returning requests: inherited KeepAlive and CommsTest
use the common future engine. In particular LFStatus registration holds a
Health claim across the unlocked provider call and can defer cleanup during
provider reentry. Report delivery is not a request completion.

Health Close stops LFStatus and CommsTest receive admission under its state
lock, then deactivates base and NUC receivers. Cleanup waits for an admitted
LFStatus copy before provider Disable and detach. On success it releases the
typed and base provider channel references, then drains Health's base, LFStatus,
NUC and CommsTest bridge receiver state. Refusal or throw marks the receivers
failed without waiting for a callback that may still depend on the live channel.
The immediate owner can explicitly retry; deferred refusal/throw retains the
orphan graph. The existing Disable obligation and recorded failure are separate
from detach. The registration guard, legacy Close diagnostics/statuses and
non-raising finalization are preserved.

## Snapshots and observation ownership

| Situation | Owner disposition | Detach attempt | Aggregate cleanup |
| --- | --- | --- | --- |
| Empty owner | `Owner_Absent` | `Not_Attempted` | `Not_Observed` |
| Registered Buffer | `Owner_Rejected` | `Not_Attempted` | `Not_Observed` |
| Immediate success | `Owner_Consumed` | `Returned(0)` | `Cleanup_Succeeded`, or `Cleanup_Failed` with failed Disable |
| Immediate refusal or throw | `Owner_Retained` | Exact `Returned(code)` or `Provider_Exception` without a Return | `Cleanup_Retained` |
| Admitted work still holds a claim | `Owner_Consumed` | `Pending`, then `In_Progress` on provider entry | `Cleanup_Pending` |
| Deferred provider returns/throws | `Owner_Consumed` | Exact `Returned(code)` or `Provider_Exception` | May still be `Cleanup_Pending`; terminal success, failure or retention follows |
| Bridge cannot reliably attribute cleanup | Independent of attempt | `Uncertain` when no reliable attempt outcome exists | `Cleanup_Uncertain` |
| Empty/closed observation | `Owner_Unknown` | `Unavailable` | `Not_Observed` |

Unknown codes, including `UINT32_MAX`, are not absence sentinels. A retry
creates a new snapshot and cannot overwrite a previous attempt. The observation
slot must be empty, and the bridge reserves a deferred ticket before closing
admission. The final claim obtains the cell under the Health mutex. The cell
owns only values and synchronization; it contains no pointer back to the
provider graph. `Poll`, bounded `Wait`, observer Close and finalization do not
run, cancel or retry provider work. An expired wait returns the latest snapshot;
if admitted work never finishes, the observation may remain pending. Do not
wait from provider reentry that must itself return for cleanup to proceed.
If result publication itself is unavailable, the cell can retain its last
snapshot; publication does not interrupt teardown. Continue to externally
serialize owner use and serialize observation access against observer closure.

`Returned(0)` reports the provider's answer, not callback quiescence, shutdown,
library unload, or hardware state. This task qualifies only synthetic mocks.

## ABI and coverage boundaries

The only new production export is `ams_mel_ir_health_close_with_result_v1`
at `AMS_MEL_0.1`, using the existing five-`uint32_t` record and observation
handle. SONAME remains `libams_mel_c.so.0`. Python ctypes and Rust sys mirror
the signature; there are no new Python or safe Rust operations.

The [task record](coverage/changes/ada/ir/irmel-ada-056c.json) keeps native
and Ada `Control::detachChannel` partial and identifies the StackedImage,
C2 and Health typed paths. Its mock-provider checkpoint advances the
[reconciled main checkpoint](mel-coverage-mock-provider-lineage.md)
without modifying earlier records. Instrumentation,
Scheduling, Track and ordinary Image (including control-only and acquisition
profiles) remain to be implemented and independently qualified. No operation,
representation, exposure, denominator, exclusion or qualification promotion
is claimed.

## Qualification

The frozen implementation is `7ae314f5d742ad8caf6e486ab1ebc016f882d159`
(tree `0ff72b618a7ce34604b28cc39dc011ad42444799`), based on refreshed main
`63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80` (tree
`7af0f6b8317ee481348256798f097b17527d1ff4`), which incorporates #356 and #358.
At intake, #351 shared the mock and CMake test registration files but was
not merged. NATIVE-QA-002 through NATIVE-QA-005 infrastructure present on
main was used without changing shutdown or sanitizer policy. Logs, including
first attempts, are under `/tmp/irmel-ada-056c-qa`.

| Gate | Measured result |
| --- | --- |
| `make test-native` | 1,543/1,543, including 21 new process-isolated C11 cases. The draft full run was 1,541/1,542: the mock boundary was inadvertently armed to throw. A focused draft rerun then exposed an omitted `Cleanup_Pending` in the first snapshot. Both issues were corrected before the freeze. |
| `make test-ada` | Passed, including the production-linked public detach example (Health immediate refusal and explicit retry, pending/terminal deferred results, and observation/Health-owner finalization). |
| `alr -n -C ada build` and `alr -n -C ada/tests run` | Passed in a detached worktree of the frozen implementation. |
| Python `-W error -m unittest discover -s python/tests -v` and `compileall` | 1,501 passed on the first full run against immutable copies of the test facade and mock DSOs. The focused IR ABI module passed 43/43. |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace` | 1,178 passed, 19 ignored, zero failed. `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` passed. |
| Release production shutdown (`AMS_MEL_BUILD_TESTS=OFF`, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`) | 22/22 after using immutable mock paths. First configure omitted the required DSO paths; the first runnable attempt failed at provider load because a concurrent Ada build reset the mutable test tree. Neither failure is counted as a pass. |
| ABI and layout | Main/candidate production `nm -D` and `readelf`: 391 → 392 versioned symbols; only `ams_mel_ir_health_close_with_result_v1@@AMS_MEL_0.1`. No removals or SONAME/version changes. Strict C11 signature/layout probe and ctypes and Rust sys assertions agree on 20 bytes, alignment 4 and offsets 0/4/8/12/16. |
| Ada formatting and annotation checks | `make format-ada`, `make check-ada-format`, and `make check-ada-docs-changed` passed; one changed public declaration, zero annotation gaps. |
| Policy and integrated coverage | First `make test-policy` reached the global Rust import identity assertion, which still expected 391 imports. The expectation was updated to exactly 392, retaining the full symbol identity check. This is a test-only change after the implementation freeze. |
| Pinned `docs_ci.py build` and `verify --manifest-sha` | Passed on the frozen implementation: manifest `c9c56659863641abe6098387f0e11c7117b605a34ffe7ced9f1889c0369e866a`, 3,486 payload files, 5,790/5,802 documented elements and 127 informational GNATdoc warnings. |
| Clang 19 ASan and ASan+UBSan | 22/22 in each configuration, three runs per case, leak detection enabled, with only the Health detach cases and shared layout probe selected. |
| Clang 19 TSan | 18/22 passed all three repetitions. `pending`, `discard`, `boundaries`, and `deferred-disable` reported completed worker thread leaks from `launch_completion`, not data races. The same configuration on unchanged main reproduced the thread-leak class in four existing Health completion cases (`parent-attached`, `parent-enabled`, `finish-exception`, `deferred-detach-fail`); the LFStatus reentry control passed. See [NATIVE-QA-004](native-qa-004-tsan-c11-threads.md). No suppression, workaround, or qualification waiver. |

The uncertainty case uses the existing Health finish failpoint: the common
request reports failed cleanup; the observer reaches `Uncertain` rather than
remaining pending or manufacturing a Return. It verifies zero detach and
Disable calls and the existing retained graph. Separate deterministic cases
hold detach and the Health destructor to verify `In_Progress` and an exact
Return before terminal cleanup. The receiver case keeps base, LFStatus, NUC,
and common CommsTest queues alongside a held future. LFStatus registration
reentry independently defers Close without an inherited future. Terminal
observations are read again after successful mock DSO unload; Poll, Wait and
observer disposal are checked against provider call counts.

The exact-base coverage gate (`MEL_BASE=origin/main make
check-mel-api-coverage-delta`) failed before comparison on the two contradictory
`native/tests/mock_provider.cpp` checkpoints already on main. PR #359 is a
separate, source-only reconciliation and was open at qualification. As a
diagnostic, generating the integrated ledger on #359 head
`b1f8b6411fe7260957cf571a3aac8927a74e8ead` and comparing it with the candidate
using `mel_delta.delta` yields exactly two limitation changes (native and Ada
detach), no promotions, regressions, denominator, exclusion, or qualification
changes. The candidate ledger SHA-256 is
`5b7e249c0a68a52576544a2356c82aaaf0167ec36c74a8c5890dcddc1821f897`.
Ada IR remains 76/84 complete operations (7 partial, 1 missing), 114/117
complete representations and 56/56 complete inherited exposures. The official
gate was blocked at that time; see the R1 result below. The diagnostic is
not a replacement for the official gate.

## R1 — integration and qualification after #359

PR #360's reviewed HEAD was `eaf340b0b570a4422838d135ce063b979cbc35bb`
(tree `05235f581c3d73491c88c0fb2a72976cb33e572f`). Its normal merge of
refreshed main is `8535b2e54c91f0a9f6e0592918b593772706f632`. Refreshed
main was exactly PR #359's merge `2e7090dfba095cdcc6eaaf1abb243a08fd875404`
(tree `4618c26bec1c2b531e46888d5ad974c5df856f3b`); there were no other
baseline changes. The strict integrated validator passed on refreshed
main. Its exact delta against the preceding main `63ea7b2c` confirmed
that #359 changed no coverage decisions or tallies.

For `native/tests/mock_provider.cpp#file`, the sole live main predecessor
is `mel-coverage-mock-provider-lineage` with SHA-256
`978851474652bf87561e42332c4fab294bd4d778c33cc99061408c44471703f1`.
The Health checkpoint now names that predecessor alone and retains its
verified SHA-256
`f3f9fb11762538194d0e58adf20826c7fec2f1053dd86d560dc538779550f040`
and all 25 affected IDs. No other source scope, decision, fingerprint or
predecessor changed in the Health record. The #357, #358 and #359 records
match main verbatim; R1 adds no validator changes, CI changes or exception.

| R1 integration gate | Result |
| --- | --- |
| `python3 scripts/check_mel_api_coverage.py --write` | Passed on refreshed main and on the integrated feature. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed against `2e7090df`. Exactly two limitation changes (native and Ada `Control::detachChannel`), both still `partial` / `mock_profile`. Zero promotions, regressions, denominator, exclusion or qualification changes. |
| `make test-policy` | Passed, including `make check-mel-api-coverage`, #359's strict reconciliation regression tests and `make test-docs-ci`. |
| `make check-ada-format`, `make check-ada-docs-changed`, `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` | Passed. One changed Ada declaration relative to main, with zero annotation gaps. |
| `python3 scripts/check_doc_source_integrity.py`, `python3 scripts/check_final_newlines.py`, `git diff --check` | Passed. Integrity checked 827 vendored files and eight workflows. |
| Documentation source export (`source_epoch.export_publication`) | Passed on immutable reviewed and R1 merge commits; generated API maps were byte-identical. |

The validated ledger SHA-256 remains
`5b7e249c0a68a52576544a2356c82aaaf0167ec36c74a8c5890dcddc1821f897`.
Ada IR remains 76/84 complete operations (7 partial, 1 missing), 114/117
complete representations and 56/56 complete inherited exposures.

The `native`, `ada`, `python` and `rust` trees, including build inputs and
tests, are byte-identical to the reviewed HEAD. The mock is also identical
to the implementation freeze. The Makefile, aggregate check scripts and
CI definitions are unchanged. The original `make check` finished with
exit 0 (`check.log`); its runtime results and the completed standalone
campaigns above carry forward without rerunning unchanged inputs. The
recorded ABI delta still applies: the production inputs on both sides of
the comparison are unchanged. The prior pinned documentation manifest
qualifies the frozen implementation, not a newly generated R1 artifact.

Original logs (including unsuccessful first attempts) remain intact in
`/tmp/irmel-ada-056c-qa` and were checked against a pre-integration digest
inventory. R1 logs are in `/tmp/irmel-ada-056c-r1-qa.Z5GyMw`. Focused
TSan remains **18/22**, with the same completion-worker leak class
reproduced in four existing Health cases on unchanged main. No TSan
suppression, waiver or full sanitizer qualification is claimed. Independent
manual re-review is required.

## R2 — integration and requalification after NATIVE-QA-006

The reviewed R1 HEAD was `a3a2cc5a13cb012b61361208154756aa1c7055e8`
(tree `a6f6dd6d0a98247bb7d00b80588c23d5c434dc42`). The normal integration
merge is `b76ae71c57e2513d58f537f8e1aa8dcc5e941e09`. Refreshed main was
exactly PR #351's merge `add665b5e85594e5be14a67f195f0eafcb7935a7`
(tree `e6635346da8a9041d5f43704cecea13fab245273`), with no other changes
since R1's base. The strict validator passed on refreshed main, and its
official delta against `2e7090df` showed no coverage changes.

The [NATIVE-QA-006 correction](native-qa-006-track-enum-validation.md)
replaces out-of-domain mock `HotRegionTypeEnum` inputs with all four
published values and exact geometry assertions in the native, Ada and
Python tests. It changes neither the production converters nor the Health
detach implementation. The merged mock retains both sets of scenarios,
and CMake retains the Health cases and the corrected Image test registration.
The other NATIVE-QA-006 inputs match refreshed main byte for byte. The
Health C tests, C layout probe and public Ada detach example match the
reviewed R1 sources. Production source, ABI, vendor inputs, build scripts,
validators and workflows are unchanged by R2.

Both whole-file scopes below now name `native-qa-006`, their sole live
predecessor on main. Each retains the union of its R1 and NATIVE-QA-006
affected IDs. No other Health checkpoint or coverage decision was changed,
and all historical evidence matches main.

| Scope | Main SHA-256 | Integrated SHA-256 | Affected IDs |
| --- | --- | --- | ---: |
| `native/CMakeLists.txt#file` | `ceaf3541a285d641d1f10eb214d15a44876a4ddb3de3b537bbdc95027e8f4229` | `8ac2ff15db4e9bf84c2080ef962fb1fca285676d7fdfcef2659f17a0ac313a0d` | 11 |
| `native/tests/mock_provider.cpp#file` | `6b7dd5f3c214022e4cfc537ac1c8e50750a074c4d27d9d620a9230587d9b48fa` | `b9d16a62ed3f92a2a4f1f9f3984d99a208ea18aaff59323707e4fd918062db68` | 33 |

`python3 scripts/check_mel_api_coverage.py --write` and
`MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. The delta
contains exactly two limitation-description changes for native and Ada
`Control::detachChannel`, both still `partial` / `mock_profile`. There
are zero promotions, regressions, denominator changes, exclusions or
qualification-class changes. Ada IR remains 76/84 complete operations
(7 partial, 1 missing), 114/117 complete representations and 56/56 complete
inherited exposures. The ledger SHA-256 is unchanged from R1.

| R2 qualification gate | Result |
| --- | --- |
| `make test-policy` | Passed, including `make check-mel-api-coverage` and `make test-docs-ci`. |
| `make check` | Passed: build-tree isolation, native 1,543/1,543, Ada regression (including all four Track HotRegion values) and the production-linked Health detach example. |
| `alr -n -C ada/tests test` | Passed in a detached R2 worktree using the rebuilt mock. The standalone production-only Alire result carries forward. |
| Python `-W error -m unittest discover -s python/tests -v` and `compileall` | 1,502/1,502 against the immutable rebuilt facade and mock DSOs, including the four-value Track regression. |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace` | 1,178 passed, 19 ignored, zero failed, against immutable copies of the rebuilt facade and mock DSOs. |
| Release production shutdown (`AMS_MEL_BUILD_TESTS=OFF`, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`) | 22/22 against the immutable rebuilt mock DSOs. |
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`, Rust formatting, documentation-source integrity, immutable documentation export, final-newline and whitespace checks | Passed. Formatting changed no tracked files. The exported API map is byte-identical to R1. |
| Production ABI (`nm -D`, `readelf`) | Export set matches R1: 392 versioned exports; the only addition over main is `ams_mel_ir_health_close_with_result_v1@@AMS_MEL_0.1`. SONAME and version nodes are unchanged. |
| Clang 19 ASan and ASan+UBSan, Health cases and shared layout probe (`ctest --repeat until-fail:3`) | 22/22 in each profile, three repetitions, leak checking enabled. |
| Clang 19 ASan+UBSan, `ir_track_metadata_contract` and `ir_image_candidate_*` (`ctest --repeat until-fail:3`) | 9/9, three repetitions, including the four-value HotRegion checks. |
| Clang 19 TSan, Health cases and shared layout probe (`ctest --repeat until-fail:3`) | **18/22**. The same four cases as before reported completion-worker thread leaks; no data race was reported in the selection. |
| Matching focused TSan comparison on unchanged refreshed main | **1/5**. All four existing Health completion cases reproduced that leak class; the LFStatus reentry control passed. |

The TSan finding is unresolved. No suppression or waiver was introduced.
The earlier ABI and pinned GNATdoc results remain evidence for unchanged
production inputs; the original documentation manifest is not an R2
artifact. Original and R1 logs, including failures, were left intact and
checked against a pre-integration digest inventory. R2 logs are in
`/tmp/irmel-ada-056c-r2-qa.7LVB1J`. Qualification remains mock-provider
only. Independent manual re-review is required.
