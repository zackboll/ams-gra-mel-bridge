# IRMEL-ADA-070 — Selective Track metadata

`AMS.MEL.IR.Track.Metadata.Open` accepts a `Metadata_Selection`, an array of
Boolean indexed by the existing `Metadata_Kind`. Both overloads default to 16
events. The public example in `docs/examples/src/track_metadata.adb` uses the
selective overload:

```ada
Consumer : Metadata.Metadata_Channel :=
  Metadata.Open
    (Channel,
     Queue_Capacity => 3,
     Selection =>
       [Metadata.IRST_Track_Report_Event | Metadata.Request_System_Track_Data_Event => True,
        others => False]);
```

## Registration contract

| Family (registration order) | Mask bit | Legacy `Open` | Selective `Open` |
| --- | ---: | --- | --- |
| `IRSTTrackReport` | 1 | Required; any refusal fails | Register only when selected |
| `CandidateObjectMessage` | 2 | Register only when advertised; any refusal fails | Reject selection before registration if unadvertised |
| `RequestSystemTrackData` | 4 | Attempt; tolerate only `NotSupported` | Attempt only when selected; `NotSupported` fails |
| `CandidateObjectPreProcMessage` | 8 | Attempt; tolerate only `NotSupported` | Attempt only when selected; `NotSupported` fails |

The pinned `TrackChannel.h` requires providers that support tracking to
implement the report registration (`@RequiredIfTrack`), requires candidate
registration when the detection condition applies
(`@RequiredIfDetectCandidateObjects`), and marks request and PreProc
registration `@Optional`. Those are provider obligations, not instructions to
consumers to subscribe. There is no cross-registration prerequisite in the
pin. All 15 nonempty subsets work when the selected callbacks are available;
a successful subset subscription does not validate any unselected callback.
Track attach and its capability checks are unchanged. PreProc availability
is determined by its registration result, not inferred from a capability enum.
The audited IR MEL revision is `8d9224519f12b44e0b28815755c56a32a28d24a0`;
the vendored TrackChannel header matches pinned blob
`d7cbb9bf704dcbc2436f0f51cf490b1ad9ec0ae0`.

Empty selections, unknown C mask bits and an explicitly selected unadvertised
candidate do not consume the single attempt shared by both overloads. Once
admitted, Open stops on the first fatal refusal, exception or allocation
failure. It publishes no owner and stops retained callbacks from copying or
enqueueing new payloads. The provider has no unregister operation. Legacy
family-specific refusal messages and status mapping remain unchanged;
selective optional `NotSupported` reports the affected family and refusal in
the diagnostic (`AMS_MEL_PROVIDER_FAILED`; Ada `Provider_Error`).

## Ownership and reentry

One counted Track claim spans registration, with the queue active before the
first provider call and no lifecycle lock held across provider code. A
provider-reentrant Close consumes the Track handle but cannot detach or release
the provider during registration. Open uses local state, skips subsequent
registrations if closed, discards the temporary provider reference before
finishing the claim and does not publish an owner. The existing detach
observation reports whether deferred cleanup succeeded or retained the graph
after refusal. A registration error takes precedence over cleanup failure.
The claim also outlives provider-defined exception destruction; a regression
verifies the exception destructor runs before detach and provider unload.
Public callers still serialize Track owner operations except for competing
metadata opens with separate output storage in C.

The same bounded FIFO, drop-incoming policy, counters, deep copies and draining
rules apply. A standalone Disable followed by Enable preserves the registration
and queue. Image candidate and PreProc owners, inherited ChannelCommsTestRep,
and outbound TrackDataUpdate and SystemTrackDataResponse remain independent.

## ABI and provider boundary

Compared with exact main `3112ba704a4cc6e77c2be2fe1d8de6a4269ce487`, tree
`96b047face6e51bb2779d105064eea8ccf778e25`, the tests-disabled native build has
408 → 409 versioned functions. The only addition is
`ams_mel_ir_track_metadata_open_v2@@AMS_MEL_0.1`; none were removed. No
existing record, signature or SONAME (`libams_mel_c.so.0`) changed. Python
ctypes and Rust sys mirror the ABI; Python and safe Rust APIs are unchanged.
The scoped comparison preserved all 1,471 existing C declaration/context
units, 1,393 Rust sys declarations and 1,388 Python ctypes declarations.
Main already contains IRMEL-ADA-069 (#409), NATIVE-QA-013 (#410), and the
Rust Track metadata foundation, report, candidate and PreProc slices. There
was no open concurrent Track PR at the starting-point check.

The pinned Squall `b1015728f904c799fa0c07489fce48e78f67845f` attach switch
supports Image, C2 and HealthStatus, not Track. The SDK-free GigE pin used
by IRMEL-ADA-069, `452075e33399ff80089dcd83515b2d09d35363a9`, also rejects
Track before attachment. Qualification uses the repository mock provider.
No positive real-provider or hardware Track qualification is claimed; vendor
pins, upstream interfaces and companion providers were not changed.

The four upstream registrations already have bindings. This is scoped source
revalidation only: no semantic coverage or qualification-tier change. Ada IR
remains 76/84 complete operations (7 partial, 1 missing), 114/117 complete
representations and 56/56 complete inherited exposures.

## Qualification

Durable logs, JUnit files and exit markers are under
`/home/zboll/git/ams-irmel-ada-070-qa`. Release and sanitizer builds used
separate trees and bounded parallelism. The Release inventory exercised
all 15 masks on an advertised profile and all seven candidate-free masks
on an unadvertised profile. The C11 tests compare provider registration order
and exact identities, use pthread condition-variable barriers for competing
Open, and exercise synchronous callback delivery and reentrant Close
including deferred refusal. The retained-graph scenario is explicitly named
in the existing shutdown wrapper registry; no exit-fence policy changed.

| Command or campaign | Result |
| --- | --- |
| `ctest --test-dir <release> -j2 --output-on-failure` (GCC 14.2, Release) | 1,702/1,702 passed, no skips. Includes Track lifecycle/metadata, Image candidate and shared owner contracts. |
| Focused Clang 19.1.7 Debug TSan (`AMS_MEL_TEST_SANITIZER=thread`, `TSAN_OPTIONS=halt_on_error=1`) | 226/226 passed, no skips; normal pidfd path. |
| Same focused selection, Clang 19.1.7 Debug ASan/UBSan (`AMS_MEL_TEST_SANITIZER=address,undefined`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`, `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`) | 223/226 passed, no skips; exit 8 from three baseline leaks. |
| `production_shutdown_(retirement\|retained-detach)` in a tests-disabled Release build, normal and forced fallback (`nopidfd 22`) | 2/2 passed each time; retained-detach recorded exactly one `pidfd/tryjoin` or `clockjoin`, respectively. |
| NATIVE-QA-013 original C2 and Scheduling cases under TSan, `--repeat until-fail:20` | Both passed all 20 iterations. |
| `python3 -B -m unittest discover -s python/tests -p 'test_abi*.py' -v` against the production facade | 101/101 passed. |
| `cargo test --manifest-path rust/Cargo.toml -p ams-mel-sys` against the production facade | 75/75 passed, including the compiled C11 ABI probe; workspace format check passed. |
| Tests-disabled `nm -D --defined-only` and `readelf -d`, exact main and feature | Only the one new versioned function; SONAME unchanged. |
| `make test-ada`; `gprbuild -p -P docs/examples/ams_mel_doc_examples.gpr track_metadata.adb` and `python3 -B docs/tools/run_examples.py track-metadata --no-build` | Passed. The Track runtime suite passed all four kinds and all 15 masks. Ada smoke and the compiled public example also passed after the final native reentry correction. |
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`; GNATdoc 26.0.0 public HTML generation | Passed; existing unrelated GNATdoc warnings remain, none on the new selection or overload. |
| `MEL_BASE=origin/main MEL_POLICY_WORKERS=2 make plan-local-qualification`; `python3 -B scripts/check_mel_api_coverage.py`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | The planner selected `full`. Current-tree evidence and the exact-main history-aware delta passed; all semantic and qualification delta counters are zero. |
| `MEL_POLICY_WORKERS=2 make check-mel-api-coverage`; `make test-docs-ci`; focused shutdown qualification and Rust ABI policy unittests | Passed before the final reentry correction; strict current-tree evidence was rechecked with the final source checkpoints. |

The ASan/UBSan failures were `admission_retention_1_allocation` and
`admission_retention_1_worker-launch` (6,114 bytes in 27 allocations each),
and `ir_buffer_foundation` (1,201 bytes in 15 allocations). All three
reproduced with identical totals on the untouched exact-main checkout
(`main-asan-r1.log`, exit 8). No new selection case failed and no suppressions
or unrelated fixes were used. These findings are **not a clean sanitizer
result**. The two exception-state race cases noted by NATIVE-QA-013 passed in
this focused run and once on exact main; this does not establish that the
previously intermittent reports are fixed. Forced-fallback TSan is not
claimed; NATIVE-QA-013 records Clang 19's timed-join interception limitation.

## R1 — Canonical documentation example reconciliation

Independent manual review found a P1 on `4a65f78137d236fccbcb1cd88d806da83ef8755a`.
[Documentation run 52694213768](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52694213768)
failed in “Generate once from Git and verify source-derived publication”. The
same `docs_ci.py build` entry point on a clean checkout of that commit exited 1
locally with the full exception:

```text
validate_docs.SiteError: independent API catalog: canonical example/support/manifest identity changed
```

The manifest still owned the same sources, but the Track example had switched to
the selective overload without refreshing `EXAMPLES_SHA256`. Reconstructing the
14-entry map (all manifest-owned mains and support sources plus the raw
`manifest.json` digest) and hashing the sorted, compact JSON verified that only
`src/track_metadata.adb` changed. The old map from exact main matched the old
pin. The corrected pin is:

| Inventory | SHA-256 |
| --- | --- |
| Previously approved | `a2b9bac08b9ffc508fde4d9040f54d5b963a89bb9d98b4c8e19c50e7aea08af2` |
| Selective Track example | `8c5ffa3f877bbea2e581508045a64fc75a7824ee70ad19b1d39d1ce9a475087b` |

The validator and historical fixtures are unchanged. `make test-docs-ci`
passed 154 tests, including a new positive inventory check and a negative
control that adds a comment to a disposable Track example and checks for the
exact fingerprint rejection. The manifest, example and mock configuration
were not edited in R1. Recompiling `track_metadata.adb` with `gprbuild` and
running `docs/tools/run_examples.py track-metadata --no-build` passed the
manifest-owned case (request, report, request) with the production facade.

On clean commit `7829b668e4cf55a892b29304f6b32e226f4940ff`, source integrity,
the documentation controls and the hosted build entry point all passed with
Alire 2.1.1, GNAT 16.1.0, GPRbuild crate 26.0.1, GNATdoc 26.0.0,
enhancer 0.1.8 and Rust 1.98.1. The build verified the enhanced Ada publication,
source listings, independent API catalog, native declaration identities,
portal links and fragments, combined Ada/Rust/Python assembly and the sealed
3,684-file manifest. The reproduced failure was the only defect in that
publication pipeline. A targeted audit of the generated site found two distinct,
documented `Metadata.Open` anchors and the documented `Metadata_Selection`
type. The Track listing shows the selective invocation but leaves
`Metadata.Open` unlinked and out of the example-usage catalog; `Track.Open`,
`Metadata_Channel`, `Receive_Event` and `Close` retain their verified destinations.

The official planner still selects `full` for the PR against `3112ba70`,
classifying the catalog pin and its tests as shared validation. Strict
source-evidence validation and the official exact-main coverage delta were
rerun; the delta has no semantic, denominator, promotion or qualification
changes. The sole production ABI addition, layouts, signatures and SONAME
remain as recorded above. The R1 tree differs from the reviewed tree only in
the catalog pin, documentation tests and this ledger. Native, Ada, Python,
Rust, build, runtime-test, example and coverage evidence inputs are unchanged.

Release native (1,702/1,702), focused TSan (226/226), focused ASan/UBSan
(223/226; three exact-main leaks, **not clean**), Ada runtime and public API,
Python/Rust ABI and production worker-retirement evidence carry forward, as
do all 16 successful Bootstrap jobs from
[run 52694213932](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/52694213932)
on the reviewed HEAD. The earlier consolidated local campaign terminated with
exit 2 at an Ada diagnostic assertion on `7dcd6331`; `9e037349` corrected the
test expectation before the reviewed revision. That campaign is not a pass,
and was not restarted. No native or sanitizer campaign was repeated for R1.

The hosted failure log, full local traceback, before/after inventory maps,
corrective publication and manifest, Track audit and qualification logs are
retained under `/home/zboll/git/ams-irmel-ada-070-qa/r1`.
