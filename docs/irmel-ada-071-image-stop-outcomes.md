# IRMEL-ADA-071 — Typed Image Stop outcomes

`AMS.MEL.IR.Stop_With_Result` observes the existing ordinary Image Stop path
for control-only and supported acquisition streams. It returns a snapshot of
the current detach attempt and, only when cleanup is pending, a result-only
observation. Legacy Stop and both Close operations use the same Stop path.

## Contract

- `Owner_Retained` means the caller still owns the public stream and must close
  it explicitly; it does not imply failed detach or a retryable channel.
  `Owner_Rejected` means an unresolved application registration prevented Stop
  without changing admission or discarding frames. An empty owner gives
  `Owner_Absent`. Stop does not report `Owner_Consumed`.
- Exact unsigned 32-bit Returns, provider exceptions, no invocation, pending,
  in-progress and uncertain outcomes are distinct. An empty or disposed ticket
  reads as unavailable. Disable failure and aggregate cleanup are independent.
- Already queued frames remain drainable. Acquired frame leases retain the
  original Buffer and can defer cleanup, as can admitted requests. An opaque
  `Checkout_Lease` is acquired only with a live application Buffer registration.
  The existing registration and checkout guards forbid reconciling it while a
  lease is held, so that case rejects Stop instead of deferring. The checkout
  remains valid and new deliveries remain admissible after rejection. Neither
  the guard nor checkout ownership is changed to manufacture a deferred case.
- Both observations use the same physical-attempt snapshot. A Stop ticket
  always reports the Stop owner disposition; Close can consume the public
  handle while joining that attempt. Terminal Stop tickets stop receiving
  updates before a retry can begin. A later Stop or Close after terminal
  detach reports no new invocation, but may still report aggregate cleanup.
- Poll and bounded Wait do not cancel, expedite or retry. Disposing or
  finalizing a ticket only drops result data. Tickets can be read after Image
  and Session closure and successful runtime shutdown. Return zero is not a
  guarantee of callback quiescence, Buffer return or provider shutdown.

## Coverage and ABI scope

One C11 export, `ams_mel_ir_stream_stop_with_result_v1`, reuses the unchanged
five-`uint32_t` result and opaque observation. The baseline version map has
409 entries; the candidate adds one. Ada gains a public operation; Python and
Rust sys gain raw declarations only. No Scheduling subscription is added.

The only semantic coverage changes are the native and Ada detach limitations:
the exact Return can be captured at Stop rather than recovered retrospectively
through Close. `Control::detachChannel` remains partial: arbitrary or externally
acquired Control/channel pairing and unsupported attachment alternatives remain
out of scope. Ada remains 76/84 complete operations (90.48%), 114/117 complete
representations (97.44%), and 56/56 inherited exposures. No promotion, exclusion,
denominator, or qualification-class change is claimed.

## Regression and qualification

The process-isolated C11 tests cover immediate success, refusal, `UINT32_MAX`,
throw, Disable failure, repeated and legacy Stop, queued frame draining, frame
lease and request deferral, pending and active Close joins, observation disposal,
bounded waiting, explicit retry with a stable prior ticket, retained cleanup,
parent-first closure and post-shutdown reads. Dedicated checkout and Disable
reentry cases exercise the registration guard and existing transition handoff.
The [compiled Ada example](../ada/tests/src/ams_mel_ir_image_stop_example.adb)
uses only public packages; it is not a canonical documentation inventory input.

Intake main: `d77d396d0875b61066d1ae6a706c4d5d0dbfab64`, tree
`de863207b6af1cb0ecc79201028a3b1f0f65b106`. PR #411 is that merge; no
other PR was open at intake. Local logs are in `/tmp/irmel-ada-071-qa`.

PR #413 opened during development. It changes CI and the isolation runner,
not Image lifecycle, native ABI, mock provider, or coverage records.

| Check | Result |
| --- | --- |
| Release C11, focused CTest Image lifecycle, detach, release and checkout selection | 107/107 passed, including the 15 new process-isolated scenarios. |
| Clang 19 ASan+UBSan (`AMS_MEL_TEST_SANITIZER=address,undefined`, leak detection and halt-on-UB enabled) and TSan (`thread`) | 91/91 each in isolated Debug builds. The checkout allocator test was included in Release; its separate executable was not built for these focused sanitizer runs. No suppressions. |
| Test-disabled Release `ctest -R '^production_shutdown_'` | 25/25 passed with separate IR/RF mock DSOs. |
| GNAT 16.1 `gprbuild -p -j3 -P ada/tests/ams_mel_tests.gpr` and direct runtime | Smoke suite, existing detach example and new public Stop example passed. Both examples ran against the production facade. |
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed` | Passed; five affected public declarations, no annotation gaps. |
| `nm -D --defined-only`, `readelf -d`; Python `test_abi*.py`; Rust `cargo test --locked --offline -p ams-mel-sys --tests` and formatting | Exact-main comparison: 409 → 410 exports. Only `ams_mel_ir_stream_stop_with_result_v1@@AMS_MEL_0.1` added; SONAME still `libams_mel_c.so.0`. Python 101/101 and Rust sys 75/75; Rust format passed. |
| Mutation control | In a disposable native build, suppressing the reset of a completed Stop snapshot made `stop-result immediate` fail its Close `Not_Attempted` assertion (exit 1). The unmodified test passed. No mutation was committed. |
| Local qualification planner, consolidated entry point, strict validation, `MEL_BASE=origin/main make -j1 check-mel-api-coverage-delta` | Planner selected `full`. Strict and exact-delta validation are blocked by contradictory exact-main evidence for `python/tests/abi_probe_ir.c#main` between `irmel-ada-070` and `py-mel-054-imaging-enum-audit`. The same error was reproduced on an unmodified exact-main checkout. The task's 93 scoped hashes and predecessors, and both binding/dispatch decisions, were checked independently of the failed aggregate. This is not a passing integrated delta. |
| Policy controls | Shutdown qualification (8), documentation source integrity (18) and local planner (18) passed. Rust ABI policy: the export inventory assertion passed; two of 14 policy tests failed at the same coverage-lineage error on main and candidate. |
| Documentation | The repository's unmodified example fingerprint checker passed (`8c5ffa3f877bbea2e581508045a64fc75a7824ee70ad19b1d39d1ce9a475087b`). No canonical example changed. `docs_ci.py build --gnatdoc-prefix …/gnatdoc-26.0.0` with enhancer 0.1.8 reached the same coverage-lineage failure during source export; no publication pass or sealed manifest is claimed. |

First-attempt logs were retained. The Release campaign first caught missing
exact-case test-wrapper registration for intentional provider retention;
later fixture assertions corrected a checkout delivery count/identity and the
number of queued frames during Disable reentry. The first ASan+UBSan and TSan
runs caught the same checkout fixture assertion, not a sanitizer diagnostic.
The first Ada example compile needed direct visibility of `Detach_Attempt`
equality. The first direct smoke invocation built only selected mains, so an
isolated Scheduling executable was absent; the complete project build/run
passed. The first consolidated attempt caught this note's missing terminal
newline; the initial docs launcher named a missing enhancer interpreter.
No coverage or sanitizer validation was relaxed.

## R1 — Repaired-main integration and delivery

The coverage-lineage blocker above was resolved by [PR #415][pr415], merged as
`8727b8018376f1e4d1e096e18af39b2bc3f10a30` (refreshed `origin/main`, tree
`6f6c5d436b16c0fc7e12aa84cd8dc636a797910e`). It merged cleanly into the
reviewed [PR #414][pr414] HEAD `65ee7300cabb912e5df66ee25dd90b85b0598214` as
`120de72c05e30fbc79c06554cd226abac8121057`. No conflict resolutions or
additional baseline repair were needed. The source-only reconciliation and
historical replay logic are byte-identical to main, including the exact 29-ID
union for `python/tests/abi_probe_ir.c#main` and the exact 28-ID union for
`python/tests/test_abi_ir.py#AbiTests.test_ctypes_declarations_match_compiled_ir_header`.

The qualified integration tree was `3d22775c77380759e6ca0591f07a5c7fa0a299b0`,
also reproduced by `git merge-tree --write-tree origin/main HEAD` before this
note-only update. The delivered HEAD is the documentation commit containing
this section. Its exact SHA and the verified prospective GitHub merge tree
against the refreshed main are recorded in the [PR #414 description][pr414],
since embedding either identity in this note would change it. Main is an
ancestor of the delivered HEAD; its prospective merge tree equals its HEAD tree.

### Carried forward, not rerun

The reviewed runtime and test files, fixtures, build inputs, and runtime CI
definitions did not change. Git compares identical `native`, `ada`, `python`,
`rust`, and `integration` trees and identical `Makefile` and `scripts/test_ada.sh`
between the reviewed HEAD and the integration, and between intake and refreshed
main. The two Python probe/comparison units also retain their reviewed bytes.
The last pre-integration update to the Ada specification changed comments only.
The Release 107/107, ASan+UBSan 91/91, TSan 91/91, production shutdown 25/25,
Ada smoke and compiled public examples, Python ABI 101/101, Rust sys ABI 75/75,
and deliberate detach-attribution mutation result above therefore carry forward.

### Newly executed qualification

| Check | Result |
| --- | --- |
| `make check-mel-api-coverage-current` | Passed with strict current-tree evidence validation. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed with base and reference both `8727b8018376f1e4d1e096e18af39b2bc3f10a30`. The only semantic changes are the native and Ada `Control::detachChannel(std::shared_ptr<Channel>)` limitations: ordinary Image reports exact attempt outcomes at Stop or Close; Close can join a pending Stop but never replays a completed Stop Return. Both rows remain `partial` / `mock_profile`. No promotions, regressions, qualification changes, denominator changes, or exclusion changes. Ada IR stays at 76/84 operations, 114/117 representations, and 56/56 inherited exposures. |
| `PYTHONPATH=scripts python3 -W error -m unittest -v test_mel_reconciliation test_mel_rust_abi` | 25/25 passed in one focused policy run, including the reconciliation rejection controls and previously blocked Rust ABI policy checks. No full policy campaign was repeated. |
| `nm -D --defined-only`, `readelf -dW/-VW`, and `cc -std=c11 -pedantic-errors -Wall -Wextra -Werror` | Rechecked the retained test-disabled Release artifacts whose inputs are unchanged. The full defined dynamic symbol inventory adds only `ams_mel_ir_stream_stop_with_result_v1@@AMS_MEL_0.1` (409 → 410 facade exports); no existing exports or version definitions change and SONAME remains `libams_mel_c.so.0`. The old public C header is byte-identical apart from the additive declaration and its comment. The baseline and integrated C11 detach probes compile, verify existing signatures and the new one where applicable, and report identical size/alignment/offsets: `20 4 0 4 8 12 16`. |
| `docs/tools/docs_ci.py build` and `verify --manifest-sha` | Both passed on the qualified integration tree with pinned GNATdoc 26.0.0, enhancer 0.1.8, and Rustdoc 1.98.1. The local, non-deployable manifest covers 3,685 payload files; SHA-256 `cae3e19adcd6593e117bf843099ee6345a282c3b7eb9317290f351dcb7cc8065`. Independent verification regenerated native documentation from Git and verified the manifest and publication. Nine canonical examples retained their existing fingerprint. |
| `make check-ada-format check-ada-docs-changed`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`; `scripts/check_doc_source_integrity.py`; `scripts/check_final_newlines.py`; `git diff --check` | Passed. Five Ada declarations checked with no annotation gaps; source integrity checked 827 vendor files and eight workflows. |

R1 logs are in `/tmp/irmel-ada-071-r1-qa`. No unresolved local failures remain.
The documentation warning count (138) is informational. Hosted CI is responsible
for broader integrated regression checks. No real provider or hardware was tested;
the PR is pending independent manual technical re-review.

[pr414]: https://github.com/zackboll/ams-gra-mel-bridge/pull/414
[pr415]: https://github.com/zackboll/ams-gra-mel-bridge/pull/415
