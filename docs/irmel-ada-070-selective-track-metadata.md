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
