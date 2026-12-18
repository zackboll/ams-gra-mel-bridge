# MEL-COVERAGE-002 — Reconciliation audit

## Baselines and failure

The reported [main policy failure](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49192119436/job/151329537235) and [#326 policy failure](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49194148095/job/151336027510) were real. The broken main was `a9e598afd08686561dad5c5af3fc7a2451998432`, tree `77c31ecdfc05a6f729cd0eca28f5e3967961cf7f`. #320's second parent and last reviewed input was `008d4df337ecf137f2ca3c4f4ecba044f4800765`, tree `df92361c82bd203a77fa5e193112b43dd7a9219d`. The earlier adoption reference in `mel_delta.py` is `02e4107fba0fd8c401c13865c2b2612c432aac86`, not the final #320 inventory. The pre-adoption fork was `dae32c3c2c606d127b092c41a8605d037915d080`.

| PR | Feature source HEAD | Integration commit |
|---|---|---|
| #322 | `21dd80e85ca1f53ad7d20d0e0ee2e9e66eb77aac` | `c7d11202f36712b6ad61b371084386d331424bd2` |
| #323 | `2cf4b00a273ffbeea24f215ecac273eec2811e1b` | `e1cc72751f5349efcae1dfbf1fac3a0e50a30ee7` |
| #324 | `07647e4386e3fd0011133060935c4b4a4a2a6959` | `bc295f9d67b05c87b7375c09bafc76639ccac6f6` |
| #320 | `008d4df337ecf137f2ca3c4f4ecba044f4800765` | `a9e598afd08686561dad5c5af3fc7a2451998432` |
| #325 | `cd295ef5b70356ef85644421f11a8873ed166d85` | `0583557467a1afd7211df0199f0edc3169d8133a` |
| #326 | `6dcb4d2e24262a7b863abe03c9aea2d7e55f85b1` | Unmerged; not imported |

The first three feature merges preceded adoption of #320's inventory. Its reviewed reports and mapping hashes agreed with one another, not with the integrated implementation. An isolated checkout of the broken main returned 2 from both `make test-mel-api-coverage` and `make check-mel-api-coverage`: one source-scope test failure and three errors, including `source requires review: native/include/ams_mel/abi.h`. The legacy IR check already knew about LFStatus; refreshing hashes alone could not make a comprehensive native `missing` row support its safe Ada row.

At preflight, current main was **already green** at #325, `0583557467a1afd7211df0199f0edc3169d8133a`, tree `e68c8a9b6d67d8294497d22aa5c2a9199fa836d6` ([passing hosted policy](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49195785668/job/151341284205)). Both unchanged-main coverage commands returned 0; all four generated candidate locks matched the committed locks byte for byte. #325's immutable [transition record](coverage/transitions/irmel-ada-047.json) owns the 23 reconciliation entries and two independent image limitation changes. #327 and #328 were open at preflight and are not evidence. This PR completes the remaining evidence audit without duplicating #325's transitions.

### Source-to-inventory discrepancy

| Source change | Broken checkout | What #325 already reconciled | What this PR changes |
|---|---|---|---|
| #322 Python Scheduling | Stale package/export/owner/test hashes; `SchedulingChannel::send(PrioritizedTrackListCmd)` raw only despite safe dispatch | `complete / mock_profile` operation; marshal and request helper locks; type rows still unverified | Independent four-type facet audit; seal private ABI and test paths, explicitly retain shared validation helpers |
| #323 Rust Instrumentation | Stale integration harness; two unverified Buffer exposures | Two inherited `complete / mock_profile` rows and complete interface rollup, without unique operation gain | None to mappings or qualification |
| #324 LFStatus | Stale ABI header, export map, native Health and Ada metadata/import hashes; unsealed C/Ada regressions; missing native classifications versus current safe-Ada legacy evidence | Native/Ada registration and three value rows, native Health rollup, raw-only Rust/Python; native conversion helper and mock checkpoint | Seal Ada public example and Rust/Python raw ABI declarations and ABI tests; no safe-language promotion |
| #325 Image pixel layout | Not present at broken commit | New native helper and layout test, changed native/Ada Image source checkpoints; `onImage` still partial, now with a more precise Mono8 limitation | None |

The prior ledger, summary, parity, backlog, pooled counts and API Map were projections of the stale premises. #325 regenerated the reports from reconciled inputs. No old transition, declaration, exclusion, revision pin, or legacy binding file is changed here.

## Python evidence: outbound values versus request and metadata

[PY-MEL-042 and R1](py-mel-042-prioritized-track-list.md) implemented just the Enabled-only prioritized send. `_scheduling.py` marshals once and retains the contiguous array through the synchronous call of `ams_mel_ir_scheduling_send_prioritized_tracks`. The C++ converter reads the vector length independently from the declared count. `test_exact_ctypes_and_provider_getters` checks both sides of the boundary for empty, duplicate, reordered and 272-element inputs, including declared counts of zero, seven and `UINT32_MAX`. It compares bit patterns at the mock's pinned getters, not only Python fields.

| Stable representation suffix (`ir:type:ams::iface::irmel::…`) | Independent evidence |
|---|---|
| `PrioritizedTrackListCmd` | `SchedulingPrioritizedTrackListCommand`: every getter and corresponding outgoing value input; signed i64 ns, independent command ID and u32 count; owned ordered tuple (construction also accepts a list), including repeats. No mutable C++ object promised. |
| `TrackData` | `SchedulingTrackData`: all 13 fields. Signed i64 ns and i32 IDs; u32 priorities, precedences and command ID; exact flags and `TaskKind`. Independent position and velocity use all four AMS Math `RangeAzEl` doubles (m, rad, rad, m/s). `RangeAzEl` is external to the MEL denominator. The boundary case checks signed zero, subnormals, non-finite values and both positions through the pinned getter path. |
| `Task` | Exact `TaskKind` enum; the compiled mock vector exercises each published code 0–16. `NumTaskTypes` is the exclusive bound, independently rejected, not a value. |
| `TrackListResponse` | Exact `TrackListResponse` enum; each alternative is a `TrackListCompleted`, including `NONE`, `REJECTED` and `REJECTED_EXPIRED`. Exact-path regression `test_all_receipts_are_completed`; compiled result scenarios exercise the request adapter. |

`TrackListRequest` is a unique observer, not a general `RequestFor<T>` implementation. A MEL ErrorOr rejection is `TrackListRejected(code, description)`, where the owned bytes retain embedded NUL and invalid UTF-8 and exclude only the terminal ABI NUL; ordinary provider receipts are never substituted for it. Oversized diagnostics use one zero-timeout read of the same cache; contradictory rereads fail and there is no resubmission. R1's Close preparation failure leaves the owner available for both explicit Close and finalization; once native consumption is attempted, uncertainty is sticky. The compiled independence scenario shows metadata cannot complete or alter the request. The operation, metadata registration, generic Common `ErrorOr`/`RequestFor`, and Scheduling rollup are unchanged.

## LFStatus evidence and ABI

The pinned `HealthStatusChannel::registerMetadataCallback(std::function<void(Channel&,const LFStatus*const)>)` consumes the `LFStatus.h` declaration, not the NUC overload. `ir_health.cpp` gates one-shot registration on the capability, retains the graph across unlocked provider entry and defers teardown for admitted work. `ir_lf_status.cpp` and `internal/ir_lf_status.hpp` validate the byte span and published codes, copy all four values, and drain or drop whole events. C event view borrows from a C-owned event; event Close releases that event. Ada `Health_Status.Metadata` copies before releasing it (including failure paths), retains no event pointer and returns an owned value. The C, Ada and public-example regressions exercise the bounded queue, malformed input and closure; no upstream unregister or provider-wide callback-quiescence claim follows.

The six #324 exports are `ams_mel_ir_health_lf_status_open`, `ams_mel_ir_lf_status_receive`, `ams_mel_ir_lf_status_get_counters`, `ams_mel_ir_lf_status_close`, `ams_mel_ir_lf_status_event_view` and `ams_mel_ir_lf_status_event_close`. Native/Ada cover the aperture identifier bytes, u32 local-function ID, three LF states and four fault codes, inbound only. This includes embedded NUL as data, rejects unknown codes and oversize spans and does not infer physical state from a receipt. The representation and nested-enum facets and native Health rollup are already on main. Rust sys and private Python ctypes mirror the six signatures and LP64 layout; both languages remain `raw_binding_only / not_established` for the LFStatus callback and the three value rows. See [IRMEL-ADA-046](irmel-ada-046-health-lf-status-metadata.md) for lifecycle caveats.

## Review and history controls

`mel_review.py` was run for native, Ada, Rust and Python on the broken tree, unchanged main, and the candidate. A lock proves which bytes were reviewed; it does not prove behavior. The native candidate equals the #325 lock. Ada adds the public example; Rust and Python add the raw mirrors and ABI tests. Python additionally references the existing shared `_requests.py` and `_scheduling_execute_task_ack.py` dependencies (already sealed). The lock appendix records the exact digests and the implementation responsible for each change.

`mel_delta.py` reads the complete previous ledger from an immutable Git object, then fully validates the *candidate*, before matching exact transitions and preserving prior transition files. It does not try to rerun the historical source review against the broken parent. This was verified with `MEL_BASE=a9e598afd08686561dad5c5af3fc7a2451998432 MEL_BUILD=0583557467a1afd7211df0199f0edc3169d8133a GITHUB_EVENT_NAME=push make check-mel-api-coverage-delta` (0). Trying to certify the old adoption using the actual pre-adoption integration parent `bc295f9d…` correctly fails `not the initial adoption baseline`; this PR neither changes the adoption pins nor retroactively blesses #320's old merge. No repair exception or `mel_delta.py` change is needed.

For independently verified traces, the facet checker now checks exact Python `IntEnum` alternatives and a reachable named Python outbound capture (operation dispatch → marshal → local capture → typed argument), as well as the established field/test checks. This is structural corroboration, not data-flow proof. Added controls cover source mutation without relock, missing native LFStatus and borrowed safe-wrapper evidence, missing Python send test despite relock, missing representation facets, duplicate enum targets, unreachable capture, incorrect previous/proposed snapshots, and missing and replayed transition evidence. Existing controls still reject deleted declarations, denominator manipulation, unrelated transitions, stale reports, stale or invalid parents, and a Git build with correct parents but the wrong tree.

## Counts (complete / applicable)

Each cell is broken #320 → current #325 → this PR; a single value means unchanged throughout. Before counts are historical ledger counts, **not** a passing validation of the broken source. The [four exact transitions](coverage/transitions/mel-coverage-002.json) are all Python IR representations (`unverified / not_established` → `complete / mock_profile`). No operation, exclusion, profile, or interface denominator changes.

| Domain / metric | Native | Ada | Rust | Python |
|---|---:|---:|---:|---:|
| Common operations | 0/0 | 0/0 | 0/0 | 0/0 |
| Common representations | 65/66 | 65/66 | 5/66 | 5/66 |
| IR operations | 74/84 → 75/84 → 75/84 | 74/84 → 75/84 → 75/84 | 46/84 | 56/84 → 57/84 → 57/84 |
| IR representations | 110/117 → 113/117 → 113/117 | 110/117 → 113/117 → 113/117 | 7/117 | 9/117 → 9/117 → 13/117 |
| IR inherited | 56/56 | 56/56 | 43/56 → 45/56 → 45/56 | 35/56 |
| IR interfaces | 6/12 → 7/12 → 7/12 | 3/12 | 1/12 → 2/12 → 2/12 | 0/12 |
| IR acquisition | 2/10 | 2/10 | 2/10 | 2/10 |
| RF operations | 65/227 | 65/227 | 24/227 | 2/227 |
| RF representations | 14/137 | 14/137 | 4/137 | 0/137 |
| RF inherited | 12/84 | 12/84 | 3/84 | 1/84 |
| RF interfaces | 2/42 | 2/42 | 0/42 | 0/42 |

LFStatus accounts for the earlier Native/Ada operation and three value gains and the native Health rollup. Prioritized send accounts for the earlier Python operation gain. The Rust difference is exclusively #323's two inherited Buffer rows and their rollup. The only new numerator here is the four audited Python values. Regeneration covers the ledger, summary, parity, backlog, pooled aggregates and embedded API Map; two runs produced identical diffs. The independent totals tests recount filtered stable IDs including per-interface and pooled aggregates; IR-only legacy totals are a separate metric.

## Qualification and downstream handoff

The live evidence directory is `/tmp/mel-coverage-002.T1g5vz`. It retains baseline failures, output, exit codes and artifact hashes. Exact final candidate, synthetic trees, local gate outcomes and publication manifest are recorded on the PR (to avoid a self-referential commit). Linux x86-64 mock evidence only; no hardware, real provider, platform, compliance, or callback-quiescence claims. Hosted FULL_STRESS policy is unchanged.

Local focused runs on #325 input-identical artifacts: CTest `-R '^ir_lf_status_'` 6/6, Ada public example and LFStatus suite passed, Python `test_ir_scheduling_prioritized test_ir_scheduling_foundation test_public_modules test_abi` 142/142, full Python 1,283/1,283 and full Rust workspace 1,142 passed (18 ignored). `check_doc_source_integrity.py` verified 825 vendor files. A concurrent initial `make test-rust test-python` and `make check` collided during CMake configuration; language suites were rerun directly against the source-identical test facade and mock. No production paths were edited. `readelf` inventories for current-main and local Debug builds agree on all 376 versioned `AMS_MEL_0.1` exports (normalized rows SHA-256 `b24d2fe566cc45f967cdd64fdeda9ff9c1ad251457c18d5d1ce29207764e8ae2`), SONAME `libams_mel_c.so.0`, version definitions, and absence of RPATH/RUNPATH or test hooks. Debug artifacts built in separate worktrees embed different paths and are not byte-identical; their production source trees are identical.

#326's exact old HEAD cannot be merged as-is. A raw merge reports conflicts in the Rust mapping and seal and in summary text. Its three old transition entries are now historical #325 decisions, so keeping them as events would be a replay. The downstream owner should integrate corrected main, preserve #325's non-Instrumentation rows (particularly raw LFStatus), apply only #326's Instrumentation evidence references and fixture changes, and remove the now-redundant, **unmerged** `rust-ir-044.json` transition after review. Regenerate the Rust lock and all derived reports. All ten operations should remain `complete / mock_profile`, the interface rollup remains complete, and the two Buffer rows remain attributable to #323 with #326 supplying additional qualification. Re-run exact proposal/tree verification and request review of the new HEAD before merge; do not edit any historical merged transition.

## Review digest appendix

SHA-256 values from the exact lock or candidate; `—` means the dependency was not sealed. A digest in the broken candidate column is diagnostic only. The paths and stable-ID groups below supplement the exact historical and corrective transition files. Shared-file changes leave other classifications intact: #324 was additive and opt-in; #322 added a separate overload and observer; #323 added family-specific tests; #325 did not change Image admission beyond the stated layout/limit. The existing regressions and independent recount still pass for the unchanged rows.

### Sources

| Layer and path | #320 reviewed | Broken candidate | #325 reviewed | This PR | Evidence / affected IDs |
|---|---|---|---|---|---|
| native: `native/include/ams_mel/abi.h` | `ceb0823ae9b35a7fdb35ce8f20c71b3a087d0e3dceeb528eddb4816e63550fe8` | `8612b1d769917e237efbfa23c7039b5db73323ea00b7b9e73018734ca927a47e` | `8612b1d769917e237efbfa23c7039b5db73323ea00b7b9e73018734ca927a47e` | `8612b1d769917e237efbfa23c7039b5db73323ea00b7b9e73018734ca927a47e` | #324 — LFStatus registration and three values |
| native: `native/src/exports.map` | `a1735a30fa97cf9803c3ba3a5eec8c186e357cf8822d0a0d17ef14545b12df6a` | `2a8fb17356c77d6ef8817c0f84999aef2ebd2a00ee9219a626f599acb26f54b4` | `2a8fb17356c77d6ef8817c0f84999aef2ebd2a00ee9219a626f599acb26f54b4` | `2a8fb17356c77d6ef8817c0f84999aef2ebd2a00ee9219a626f599acb26f54b4` | #324 — LFStatus registration and three values |
| native: `native/src/internal/ir_image_layout.hpp` | — | — | `1afed0e1177e8b39e1754bccbd3a05f23785d1467cc593ae27ffe4bdc8a5777c` | `1afed0e1177e8b39e1754bccbd3a05f23785d1467cc593ae27ffe4bdc8a5777c` | #325 — ImageListener onImage limitation; Mono8 layout, no operation gain |
| native: `native/src/internal/ir_lf_status.hpp` | — | — | `9b2248d46af0f88830b7075dac49f2e3ad1f2d08ba78d17535451b04be95c0e2` | `9b2248d46af0f88830b7075dac49f2e3ad1f2d08ba78d17535451b04be95c0e2` | #324 — LFStatus registration and three values |
| native: `native/src/ir_health.cpp` | `9aea4529e648647b525443b12fd3f77c15dae2dfb3f6c4a9c31822d0bc47d3b8` | `45787ce2bc7f89a26c214b4b041a1f7dd80908f57f346b43a09575bf945c03c1` | `45787ce2bc7f89a26c214b4b041a1f7dd80908f57f346b43a09575bf945c03c1` | `45787ce2bc7f89a26c214b4b041a1f7dd80908f57f346b43a09575bf945c03c1` | #324 — LFStatus registration and three values |
| native: `native/src/ir_lf_status.cpp` | — | `bf8153ac3a9ccba46c27605c4b3940aaac1056e831c67b1388dd7dac54694128` | `bf8153ac3a9ccba46c27605c4b3940aaac1056e831c67b1388dd7dac54694128` | `bf8153ac3a9ccba46c27605c4b3940aaac1056e831c67b1388dd7dac54694128` | #324 — LFStatus registration and three values |
| native: `native/src/ir_stream.cpp` | `01331b3c1bd9b75b9c8ad365f57ccd570d9b83c0adf8e3c02b0a89afda6363a7` | `01331b3c1bd9b75b9c8ad365f57ccd570d9b83c0adf8e3c02b0a89afda6363a7` | `b56e462f2e624fe1a32412b609e2d6a476eccd9964ebc41e862795f593e1bd7f` | `b56e462f2e624fe1a32412b609e2d6a476eccd9964ebc41e862795f593e1bd7f` | #325 — ImageListener onImage limitation; Mono8 layout, no operation gain |
| native: `native/tests/mock_provider.cpp` | — | — | `fa0d0008ec8427cc94494662296c01c7f343091eee5bba8d6abf685cfdd6fb46` | `fa0d0008ec8427cc94494662296c01c7f343091eee5bba8d6abf685cfdd6fb46` | #324/#325 — LFStatus and Mono8 mock fixtures; sealed in #325 |
| native: `native/tests/test_ir_image_layout.cpp` | — | — | `f08779a857623f6ac8ebf8f3426401bc87fa14f407ece5a0f2881dd843cf18b3` | `f08779a857623f6ac8ebf8f3426401bc87fa14f407ece5a0f2881dd843cf18b3` | #325 — ImageListener onImage limitation; Mono8 layout, no operation gain |
| native: `native/tests/test_ir_lf_status.c` | — | `735748db1d560e241e7b327b5c2fb96ed7fffc28bc429e5fb32786117c911e34` | `735748db1d560e241e7b327b5c2fb96ed7fffc28bc429e5fb32786117c911e34` | `735748db1d560e241e7b327b5c2fb96ed7fffc28bc429e5fb32786117c911e34` | #324 — LFStatus registration and three values |
| native: `native/tests/test_ir_stream.c` | `bad90aacb6e19ea19f965c56e07d7856ae1a04696e1a900c90cf91641ba71e32` | `bad90aacb6e19ea19f965c56e07d7856ae1a04696e1a900c90cf91641ba71e32` | `36cd56842b59d690f16c93eff9b6261fd6c6058a21c48bfa75496e3611a0751b` | `36cd56842b59d690f16c93eff9b6261fd6c6058a21c48bfa75496e3611a0751b` | #325 — ImageListener onImage limitation; Mono8 layout, no operation gain |
| ada: `ada/src/ams-mel-ir-health_status-metadata.adb` | `dfbc5defd764489d92e5cb999f1a676100ed961233a87d7950086964a5a8f996` | `824d2218e7fad12871e0ef745e9c9980f9bfdaf2c456d6cafda77acd7f939e8f` | `824d2218e7fad12871e0ef745e9c9980f9bfdaf2c456d6cafda77acd7f939e8f` | `824d2218e7fad12871e0ef745e9c9980f9bfdaf2c456d6cafda77acd7f939e8f` | #324 — LFStatus registration and three values |
| ada: `ada/src/ams-mel-ir-health_status-metadata.ads` | `a629089e24b6350b9763cbacd6cf851e9e87b76d118fe774b8b6ee65614c913d` | `cef9f977c06cab7de1b4d08b9cbcd1e1e4a9efe1f59419512cb27038e3340e2c` | `cef9f977c06cab7de1b4d08b9cbcd1e1e4a9efe1f59419512cb27038e3340e2c` | `cef9f977c06cab7de1b4d08b9cbcd1e1e4a9efe1f59419512cb27038e3340e2c` | #324 — LFStatus registration and three values |
| ada: `ada/src/ams-mel-ir-image.adb` | `de01a0f297803d9269bcc338bb568244dba952dc9c86a31dc0715535506ce784` | `de01a0f297803d9269bcc338bb568244dba952dc9c86a31dc0715535506ce784` | `89e9783797b5f9e833c2bed500d4b2220beb95bf295af748fd4a3fc792cb2cb8` | `89e9783797b5f9e833c2bed500d4b2220beb95bf295af748fd4a3fc792cb2cb8` | #325 — ImageListener onImage limitation; Mono8 layout, no operation gain |
| ada: `ada/src/ams-mel-ir-image.ads` | `f0dcfba95139c82c36ab423eecfaedbb8e3a57f2eeb100f6ee55337f49e9188f` | `f0dcfba95139c82c36ab423eecfaedbb8e3a57f2eeb100f6ee55337f49e9188f` | `631467452173d5afac04163035f0a9d605335d6df560b6d54b42ee4c085fab7e` | `631467452173d5afac04163035f0a9d605335d6df560b6d54b42ee4c085fab7e` | #325 — ImageListener onImage limitation; Mono8 layout, no operation gain |
| ada: `ada/src/ams-mel_c_api.ads` | `f6576f8a36002a760532e48d727d4f954439cb6dedaaaa37b4a943085f2a4b13` | `31c1558a950e7ace84f8e07d84d5538cd6fc9892dedc5280058f7ec080aaea77` | `31c1558a950e7ace84f8e07d84d5538cd6fc9892dedc5280058f7ec080aaea77` | `31c1558a950e7ace84f8e07d84d5538cd6fc9892dedc5280058f7ec080aaea77` | #324 — LFStatus registration and three values |
| ada: `ada/tests/src/ams_mel_ir_image_buffer_example.adb` | `76f6422c4f62de5de58561e6693f69e039791864d6bdf9facce5cd94987e5df1` | `76f6422c4f62de5de58561e6693f69e039791864d6bdf9facce5cd94987e5df1` | `d175f6f97f9f761efe015613182a1973a90d586dbc9b6f7037a5e0e9622f1878` | `d175f6f97f9f761efe015613182a1973a90d586dbc9b6f7037a5e0e9622f1878` | #325 — ImageListener onImage limitation; Mono8 layout, no operation gain |
| ada: `ada/tests/src/ams_mel_ir_lf_status_example.adb` | — | — | — | `f249d950b3a1b44252ec28e9e5109cf4228239f6b6c7dae430bdd688614e37af` | #324 — LFStatus registration and three values |
| ada: `ada/tests/src/ams_mel_ir_lf_status_tests.adb` | — | `961ea9d685564f2702c5feb7cbfbf3641cf707fcb794b4d778050cfe0b4bada4` | `961ea9d685564f2702c5feb7cbfbf3641cf707fcb794b4d778050cfe0b4bada4` | `961ea9d685564f2702c5feb7cbfbf3641cf707fcb794b4d778050cfe0b4bada4` | #324 — LFStatus registration and three values |
| rust: `rust/ams-mel-sys/src/lib.rs` | — | — | — | `6c197b42bcc91def662a1c574ff0514091cdffe8d0ef493e46817e9f406a62f3` | #324 — six private LFStatus ABI mirrors and signature/layout controls |
| rust: `rust/ams-mel-sys/tests/abi.rs` | — | — | — | `f7f2a6f328004653a51d658dcfde1e596bfe393c862c9264e688ef0dffe12971` | #324 — six private LFStatus ABI mirrors and signature/layout controls |
| rust: `rust/ams-mel/tests/ir_instrumentation.rs` | `4841bdf9d0d72ad9397a7de66e6c7010466be1411d41c8be8695b7b9121f4c86` | `5e47b0e5ee1d3f5f14790ffdacd7e6a153a72454f28d445e5d18462ccef5d6d4` | `5e47b0e5ee1d3f5f14790ffdacd7e6a153a72454f28d445e5d18462ccef5d6d4` | `5e47b0e5ee1d3f5f14790ffdacd7e6a153a72454f28d445e5d18462ccef5d6d4` | #323 — Instrumentation inherited Buffer registration/unregistration and rollup |
| rust: `rust/ams-mel/tests/ir_instrumentation/buffer_registration.rs` | — | — | `6eaf3eb5c40d56a41e3a1a225dbc9dc80b14a02a5c864a0e477fa3347ea6c6d9` | `6eaf3eb5c40d56a41e3a1a225dbc9dc80b14a02a5c864a0e477fa3347ea6c6d9` | #323 — Instrumentation inherited Buffer registration/unregistration and rollup |
| python: `python/ams_mel/__init__.py` | `2118e94003f508b19fc365f2d566a1d271213c24d4c1a0d41311b4e714093141` | `ff18d5e6ce464ad118b54313db0b3bfedf70b113bee1c1f21f9ca0566011a66b` | `ff18d5e6ce464ad118b54313db0b3bfedf70b113bee1c1f21f9ca0566011a66b` | `ff18d5e6ce464ad118b54313db0b3bfedf70b113bee1c1f21f9ca0566011a66b` | #322 — prioritized send, four value facets, typed wait/close tests and re-exports |
| python: `python/ams_mel/_native.py` | — | — | — | `610766d8540bc7df409a85cb0788af589250c7d7152543f38770c56ddce5bb8e` | #324 — six private LFStatus ABI mirrors and signature/layout controls |
| python: `python/ams_mel/_scheduling.py` | `edd72ec2c5c3215f3222a30d9a94ad75023323394adc72a05f629134cd6de9f4` | `ec2eb2eb067db419c76832c055d99b105b0c24a59fb5538fdc7717f0dce79681` | `ec2eb2eb067db419c76832c055d99b105b0c24a59fb5538fdc7717f0dce79681` | `ec2eb2eb067db419c76832c055d99b105b0c24a59fb5538fdc7717f0dce79681` | #322 — prioritized send, four value facets, typed wait/close tests and re-exports |
| python: `python/ams_mel/_scheduling_prioritized.py` | — | — | `c2f52127976e8ee79009fd95879b3009c9159b945ad9f0e17f3b61890bdf1f21` | `c2f52127976e8ee79009fd95879b3009c9159b945ad9f0e17f3b61890bdf1f21` | #322 — prioritized send, four value facets, typed wait/close tests and re-exports |
| python: `python/ams_mel/_track_list_request.py` | — | — | `edb9cb54813cd3f611bd2080ed6c56e43890e497878d1a24444dd31a8d9fe6f8` | `edb9cb54813cd3f611bd2080ed6c56e43890e497878d1a24444dd31a8d9fe6f8` | #322 — prioritized send, four value facets, typed wait/close tests and re-exports |
| python: `python/ams_mel/ir.py` | `69ce1311485a38b6ae34f448a30e505aebdffa7b2723368666f5d73a9647f071` | `d4d699258d0db0c9b8b618ba9b4a2d9e05b779dee143b2f999d84d76da8cf2c0` | `d4d699258d0db0c9b8b618ba9b4a2d9e05b779dee143b2f999d84d76da8cf2c0` | `d4d699258d0db0c9b8b618ba9b4a2d9e05b779dee143b2f999d84d76da8cf2c0` | #322 — prioritized send, four value facets, typed wait/close tests and re-exports |
| python: `python/tests/test_abi.py` | — | — | — | `572f45ace36c2fc0bef20d85804c7d9055fbec24631800fd6765c69e00bc4724` | #324 — six private LFStatus ABI mirrors and signature/layout controls |
| python: `python/tests/test_ir_scheduling_foundation.py` | `04a23675112d9fa7d7a97ddbcedc20c32c95d0df746732fa5739bb9448d3bc9b` | `dbba7ed38eb8c119532c2c204caa4249b8aa952ca80f8a4d0760f334a63a6a17` | `dbba7ed38eb8c119532c2c204caa4249b8aa952ca80f8a4d0760f334a63a6a17` | `dbba7ed38eb8c119532c2c204caa4249b8aa952ca80f8a4d0760f334a63a6a17` | #322 — prioritized send, four value facets, typed wait/close tests and re-exports |
| python: `python/tests/test_ir_scheduling_prioritized.py` | — | — | `435f574f00d9319e133ca46a6484942b6919c8656b5d92093e8b53126f235b58` | `435f574f00d9319e133ca46a6484942b6919c8656b5d92093e8b53126f235b58` | #322 — prioritized send, four value facets, typed wait/close tests and re-exports |

### Mappings

| Layer and path | #320 reviewed | Broken candidate | #325 reviewed | This PR | Evidence / affected IDs |
|---|---|---|---|---|---|
| native: `facets.json` | `5521b486fd71c8922cc5abfde2d89b1dab988594a3921185d225a1b7835960d3` | `5521b486fd71c8922cc5abfde2d89b1dab988594a3921185d225a1b7835960d3` | `c633cdfbb2f25b1623cbc3dc758cd66ffdbf807a71f69e21bb99f0889b8dc2b5` | `c633cdfbb2f25b1623cbc3dc758cd66ffdbf807a71f69e21bb99f0889b8dc2b5` | Layer decisions, facets or helper inclusion as described above |
| native: `helpers.json` | `2fd0b59a149831fbd6588d3f41a429ef411f4d4257c47bb34baa8bab4ada4ad4` | `2fd0b59a149831fbd6588d3f41a429ef411f4d4257c47bb34baa8bab4ada4ad4` | `10298965759c2f2b39a0a2cc0e5865d76c076721a2915af7a40c7c8164edae61` | `10298965759c2f2b39a0a2cc0e5865d76c076721a2915af7a40c7c8164edae61` | Layer decisions, facets or helper inclusion as described above |
| native: `ir.json` | `c0b5b89cf85751a9a9e94495aceba288b165d7fbee272c4455c2505aa2ca7484` | `c0b5b89cf85751a9a9e94495aceba288b165d7fbee272c4455c2505aa2ca7484` | `5ab4a6335f2a34f93f72ac9195627fae92a9d1f46e211b325fb9e709a058d4d0` | `5ab4a6335f2a34f93f72ac9195627fae92a9d1f46e211b325fb9e709a058d4d0` | Layer decisions, facets or helper inclusion as described above |
| ada: `facets.json` | `8a841d5d51c4680897682efe0e580e62b9b12c29bdc8ad34d06946ca65e16373` | `8a841d5d51c4680897682efe0e580e62b9b12c29bdc8ad34d06946ca65e16373` | `ee7a4f60f563542ca8a7f3e177af3374caec4b6d306b91dbd107f4637c28b362` | `ee7a4f60f563542ca8a7f3e177af3374caec4b6d306b91dbd107f4637c28b362` | Layer decisions, facets or helper inclusion as described above |
| ada: `helpers.json` | `b2c4e93134d286f74e154b80076f5322fde97bc8686c8f91e1f42fe40a25963e` | `b2c4e93134d286f74e154b80076f5322fde97bc8686c8f91e1f42fe40a25963e` | `b2c4e93134d286f74e154b80076f5322fde97bc8686c8f91e1f42fe40a25963e` | `d8c56303eda1e20f298eb82990d1349ed85276ecd52973352b1a91baeeed2b10` | Layer decisions, facets or helper inclusion as described above |
| rust: `helpers.json` | `c7df56b1fd0196502f05715a8afddc8e861d84d13937d5de7630b39f037381d9` | `c7df56b1fd0196502f05715a8afddc8e861d84d13937d5de7630b39f037381d9` | `c7df56b1fd0196502f05715a8afddc8e861d84d13937d5de7630b39f037381d9` | `176fada57811d7665d7519600c24d9b53d2ed815816815f14d61577cd4e6d285` | Layer decisions, facets or helper inclusion as described above |
| rust: `ir.json` | `fd3d522c934518cfb0e2fed1ff053135b77eb637a6f954702b4cc846e387e077` | `fd3d522c934518cfb0e2fed1ff053135b77eb637a6f954702b4cc846e387e077` | `cecf87d78d7cab1ea720203d72924f79c77446127585e462a493be58066dc31b` | `cecf87d78d7cab1ea720203d72924f79c77446127585e462a493be58066dc31b` | Layer decisions, facets or helper inclusion as described above |
| python: `facets.json` | `f57c1eb44abf284a75c6967c02aeacee9d280c39e9fd54000cc56bf591c33eb4` | `f57c1eb44abf284a75c6967c02aeacee9d280c39e9fd54000cc56bf591c33eb4` | `f57c1eb44abf284a75c6967c02aeacee9d280c39e9fd54000cc56bf591c33eb4` | `af47ec584fc52bfb764f7d05c76973faaf6140999f1cd8b7546531a5af03208d` | Layer decisions, facets or helper inclusion as described above |
| python: `helpers.json` | `bdb5f34a392f70112d7e20ca5a77e580534ab81e6892050098b16edf0c4f9cb3` | `bdb5f34a392f70112d7e20ca5a77e580534ab81e6892050098b16edf0c4f9cb3` | `27ef7078aaf68806d0e092c39c2a1dea29e37b3798f66cb96a0bd133358adc0b` | `6612cc33c9e6a55152c0f56cc589c5282b01b80152b934d5b56cc0e977066c5f` | Layer decisions, facets or helper inclusion as described above |
| python: `ir.json` | `a381992566bc162b5932a90d068cc1259cb2feca9293056b325a82670dd9aa3e` | `a381992566bc162b5932a90d068cc1259cb2feca9293056b325a82670dd9aa3e` | `bff6dec82116e4df5038da03735a8398642f81a4201eea66ca4041eac17461c0` | `81c500870ee3de619fb80933c6b1cabed881567cf4acee6ee69e4267184f62e2` | Layer decisions, facets or helper inclusion as described above |

## Migration to task-owned coverage (after #331)

Reconciled previous #329 head `d41cd5a17bd49eb877c4ea03f611b9e3c0b9510d` with current merged main `ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7` (#328). Historical baseline, prior locks, count tables and qualification above are preserved for provenance, not new qualification. The old shared inventory edits, generated reports and transition file are superseded by #325 and the merged #331 architecture; no old decisions are replayed. The current source-of-truth is [the task-owned record](coverage/changes/python/ir/mel-coverage-002-python-prioritized-audit.json).

The task retains exactly the four previously reviewed Python representation decisions (PrioritizedTrackListCmd, TrackData, Task and TrackListResponse) and their full facet audits. All four carrier implementations are unchanged since #325. Current shared package export context and raw ABI mirror checkpoints reference the merged PY-MEL-043 and IRMEL-ADA-048 predecessors. The record also includes the LFStatus example and raw ABI test scopes, with no new safe LFStatus credit. The existing frozen maps and generated-report architecture are untouched. The original outbound capture/IntEnum validator extension is adapted to the current validator, preserving direct Common/IR Ada/C audits; negative controls exercise task-owned facets and the unrelated LFStatus path.

Expected exact integration delta: four Python IR representation promotions (9/117 to 13/117), pooled safe representations 222/960 to 226/960 assuming no intervening representation promotions; operations, inherited exposures, acquisition profiles, exclusions and denominators unchanged by this PR. No production source, ABI, or workflow changes. All 83 source attestations refer to existing merged sources. This connector-based migration did not execute a fresh local build or the current Python checker; exact new-head Bootstrap and documentation qualification are mandatory. Historical CI success is not current-head qualification.

## Reconciliation after RFMEL-ADA-001 (#327)

The previous migrated HEAD `cba5c60f0910b8a1ae3afbe8b3565853dd716920` passed all nine Bootstrap jobs and the documentation build ([Bootstrap](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49434734462), [Documentation](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49434734475)). Main subsequently advanced to `517eff08f93248728842c2b0f324245a3e0edcd8` with the RF version-query integration. Those prior runs qualify the previous integration, not this candidate.

The four Python representation decisions and their full facet audits, the outbound/enum validator extension, and its regression controls are unchanged. The three overlapping task-owned source attestations (Python raw module context, Rust sys declarations and Rust ABI test file) now explicitly follow the merged `rfmel-ada-001-provider-version` checkpoints, using their current digests and retaining the union of affected identities. The Python LFStatus layout regression body in `python/tests/test_abi.py` is unchanged despite other additions to that file; its scoped fingerprint is retained. No other audited source path changed. The merged RF evidence and frozen baseline are untouched. No production, ABI, workflow, operation, inherited exposure or denominator change is introduced by this PR.

Expected delta remains four Python representation promotions: 9/117 to 13/117 IR representations and 222/960 to 226/960 pooled language representations. This connector-based integration checked the merged evidence records, changed-path inventory and LFStatus test body; it did not execute a fresh local coverage checker or build. Exact reconciled-HEAD hosted qualification is mandatory.

## PR #329 reconciliation after MEL-PARALLEL-001 and MEL-PARALLEL-002

[PR #329](https://github.com/zackboll/ams-gra-mel-bridge/pull/329) was open,
not draft, and `DIRTY`/`CONFLICTING`. The branch and pull-request head ref
agreed. The fetched main was 46 commits ahead and the proposal had three
unique commits. This delivery uses an ordinary merge on the existing
`fix/mel-coverage-002-baseline-reconciliation` branch in a dedicated worktree.

| Identity | Commit | Tree |
|---|---|---|
| Starting PR branch and PR head ref | `6077ab1b62d57d46f273225c56cf78073b8a551a` | `9217eab114ca29d69e4dd0f886df0db144c56e43` |
| Original fork / previously incorporated main | `517eff08f93248728842c2b0f324245a3e0edcd8` | `00fd786363e68ee69baa0254807296c883d3c4a1` |
| #335 (merged ancestor) | `ce4631d76dc3644e6407526274e7fb5cf0669a33` | `449d768c50360571f5fe267f891e3b0bfda3466c` |
| #340 / incorporated `origin/main` | `e7d3760b0c4e3912eb4d1a96fc9a2885fe8649ef` | `84b92d0fa1ffcfb8d2b930691882ff876812a8f5` |
| Local merge (before final control correction and ledger) | `32b6fe3aac39f51124b8f33edad1e607c64ea95c` | `9571f4c2cce8cba36a5b2ff8a437e4f5eacbd775` |
| Corrected regression test commit (before ledger) | `d9363c62721138d14c05b71c724c607f1c4ddc7b` | `002a66dd7af196d7eb9b40284981cb0b16163ce4` |

`git merge --no-ff --no-commit origin/main` exited 1 with content conflicts
only in `scripts/mel_facets.py` and `scripts/test_mel_changes.py`. The facet
resolution kept #329's outbound marshaller/capture traversal and `IntEnum`
validation, replacing the old `__init__.py` string test with main's
`Sources.python_exports()` lookup. The test conflict was only adjacent
imports: retained `mel_facets`, `mel_python_abi` and `mel_python_exports`,
plus all test methods from both parents. No declaration or dependency
validator was relaxed.

With those conflicts resolved but the original proposal record intact,
`python3 scripts/check_mel_api_coverage.py` exited 1 and
`MEL_BASE=origin/main make check-mel-api-coverage-delta` exited 2, both with
`unreviewed Rust ABI whole-file checkpoint: mel-coverage-002-python-prioritized-audit`.
Using `replay_mel_parallel_002.reproduce_original` in a disposable worktree
also reproduced the original #334 collision at `1d1a34d8815a4b21c59ce50851cc10ab8b49f385`:
tree `cebf85323febfc169cc8e95110b404b43bb985c5`, contradictory
`python/ams_mel/__init__.py#@context` evidence between this task and
`py-mel-044-buffer-foundation`, rejected by both checkers.

### Live checkpoint migration

The production task name, all four proposed decisions and full facet audits
are unchanged. The [task record](coverage/changes/python/ir/mel-coverage-002-python-prioritized-audit.json)
contains 192 checkpoints: 67 Python `decl:`, 23 Rust `abi:`, nine Python
`export:` and 93 other source scopes. Declaration digests and entire
dependency maps were calculated from the actual merged declarations. The
affected identity set is unchanged (11 IDs). The 78 unaffected original
source checkpoints retain their exact digest and affected IDs.

| Original checkpoint | Current evidence and predecessor handling |
|---|---|
| `python/ams_mel/__init__.py#@context` | Canonical `ir.py#export:` for the four audited types, `TrackListRequest`, `TrackListCompleted`, `TrackListRejected`, `SchedulingChannel` and `RangeAzimuthElevation`. The seven #340 replay exports are all retained. Each exported unit follows the merged `py-mel-044-buffer-foundation` tip, already descended from `py-mel-043-scheduling-disable` on those units. |
| `python/ams_mel/_native.py#@context` | The 44 #340 replay declaration names are resolved against current IR/Common partitions and paired with the relevant consumer scopes. The other 23 units retain LFStatus's raw layout, handles, metadata tag and six functions; the two RF queries; and the higher-bit-depth acquisition tags, layout and entry points. The two RF and eleven acquisition units follow `rfmel-ada-001-provider-version` (which follows `irmel-ada-048` on the acquisition units). |
| `rust/ams-mel-sys/src/lib.rs#file` | Rust `abi:` roots and full closures for the raw LFStatus records, handles, metadata tag and functions, both RF queries and the acquisition profile tags, records and functions. The shared RF and acquisition declaration tips follow `rfmel-ada-001-provider-version` wherever applicable. |
| `python/tests/test_abi.py#AbiTests.test_lf_status_layout` | Same scope and digest on its domain owner `test_abi_ir.py`. No LFStatus safe credit. |
| `rust/ams-mel-sys/tests/abi.rs#file` | The current extractor still gives `file` for the macro-bearing Rust ABI regression. Retain the `rfmel-ada-001-provider-version` predecessor and its RF identities alongside LFStatus. Also retain the Rust C probe and the prior Common/RF ABI inventory and exact-signature checks on their currently resolved units. |
| Regression/probe companions | Attest the existing IR prioritized layout test and compiled C11 prioritized layout probe, plus the relocated Python domain probe scopes for RF versions and IR acquisition. Keep existing public, dispatch, conversion, helpers, LFStatus Ada example and compiled-mock regression bodies. |

The pinned crosswalks are read to resolve history, not extended to exempt this
proposal. No merged task record, inventory hash, exclusion, provider behavior,
production ABI, language binding source or workflow changes relative to main.

### Exact coverage comparison

The comprehensive checker generated ledgers on fetched main, original
`6077ab1` under its old policy, the qualified #340 disposable replay
`4a0f9c747d22a34bd4c041f17dec0a71577db252` (tree
`31fd7b1fb2b858ebde7af5b3258fc169f50290ad`) and the reconciled candidate.
The four proposal rows and decision/audit objects match the original and the
replay exactly. Comparing all 1,013 rows against fetched main, the other
1,009 are identical, including all merged Buffer decisions, the RF version
decisions, LFStatus and the acquisition profile. In the four changed rows,
only Python status, mock qualification and the corresponding audit limitation
change. All four (`PrioritizedTrackListCmd`, `TrackData`, `Task`,
`TrackListResponse`) move from `unverified` / `not_established` to `complete` /
`mock_profile`. No qualification is withdrawn.

| Metric | Current main | Reconciled #329 |
|---|---:|---:|
| Python IR complete representations | 9/117 | 13/117 |
| Python IR mock-qualified representations (complete or partial) | 13 | 17 |
| Python IR complete operations | 64/84 | 64/84 |
| Pooled language complete representations | 222/960 | 226/960 |
| Pooled language complete operations | 276/933 | 276/933 |
| Operations complete in all three languages | 47/311 | 47/311 |

History-aware delta reports four promotions, four qualification improvements,
four limitation changes and zero regressions, denominator or exclusion changes.
This is mock-provider evidence only, not a real-provider or hardware claim.

### Negative controls and local qualification

In addition to the unported rejection above, the new task regression controls
remove the prioritized Python declaration or canonical export, and omit a
transitive Python or Rust dependency while recomputing the aggregate digest.
Current validators reject the missing task evidence and both incomplete
closures. Removing the merged RF version decision's own Rust checkpoint
also fails (`missing raw declaration scope`), even when the proposal separately
attests the same declaration. Existing outbound/enum, LFStatus, Rust linkage
and Python dispatch/dependency controls are retained. The initial new Rust
omission test incorrectly assumed the RF declaration was not already in the
pinned Rust inventory; the gate correctly accepted loss of that redundant
attestation. The corrected test removes decision-owned evidence instead.
The full policy pass also exposed an older RF fixture sharing `AMS_MEL_OK`
with the migrated task: the stale fixture failed at the contradictory-tip
check, before reaching validation against source. The fixture now uses an
independently scoped Common status constant and still requires the original
source-staleness diagnostic, including its whole-file and indirect-use controls.

| Gate | Local result |
|---|---|
| Comprehensive coverage / generated reports | `python3 scripts/check_mel_api_coverage.py --write`: exit 0; exact ledger comparison above. No reports committed. |
| History-aware coverage delta | `MEL_BASE=origin/main make check-mel-api-coverage-delta`: exit 0. Also passed in a clean local synthetic merge with `GITHUB_EVENT_NAME=pull_request` and the ordered base/head parents supplied via `MEL_BASE`, `MEL_HEAD`, `MEL_BUILD` and `MEL_PR=329`. |
| Legacy IR coverage | The policy and Ada targets both run the legacy checker and its 103 regressions; pass. Legacy report: 127 headers, 148 operations, 75 safe Ada. |
| Native | `make test-native`: 1,395/1,395 pass (GCC Debug, provider-free build / compiled mock providers). |
| Ada | `make test-ada`: exit 0 with GNAT 16.1.0 and GPRbuild package 26.0.1; compiled mocks, examples and focused repeats pass. `make check-ada-format`: exit 0 with GNATformat 26.0.0; source-less imported C project warnings only. No Ada source changed relative to main. |
| Python and Rust | First combined `make test-python test-rust` exited 2 during Python (221 failures, 293 errors) because concurrent Ada qualification selected a different compiler path and reset the shared test tree. Rust was not reached. Serialized after Ada: native prerequisite 1,395/1,395, Python (including the domain ABI probes) 1,354/1,354 and `compileall` pass; Rust workspace 1,146 tests pass. `cargo check`, `cargo clippy --all-targets -- -D warnings`, `cargo fmt --all -- --check` pass using the workspace manifest. |
| Pinned documentation, first attempt | `docs/tools/docs_ci.py build` in the mutable branch checkout reached the internal exact-source check, then rejected the concurrently edited `scripts/test_mel_changes.py`. It did not qualify the candidate. The final documentation run uses a clean detached checkout of the delivered commit. |
| Whitespace and newlines | `git diff --check origin/main HEAD`, staged and unstaged whitespace checks, and `python3 scripts/check_final_newlines.py` pass. |

The immutable delivery commit and GitHub's generated synthetic merge identity
are recorded in the exact-HEAD PR review request. A tracked file cannot
contain the hash of its own final commit or tree without changing that hash.
