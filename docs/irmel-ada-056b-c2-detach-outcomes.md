# IRMEL-ADA-056B — Typed C2 detach outcomes

This is a C2 ownership slice, not new command delivery. It applies the
[IRMEL-ADA-056 contract](irmel-ada-056-detach-outcomes.md) to the existing
typed `AMS.MEL.IR.C2.Control_Channel` owner. It reuses the shared
`Detach_Result`, `Detach_Attempt`, `Detach_Observation`, `Poll` and `Wait`;
there is no C2 result type, no second observation interface, and no change to
any other channel family's lifecycle.

## Supported C2 lifecycle profiles

The single C2 owner, in every state its legacy `Close` already handles:

- Attached (never enabled) and Enabled.
- Admitted inherited common requests (KeepAlive, CommsTest, Disable, capability
  and Buffer registration claims) and C2-specific asynchronous requests (Mode,
  BIT, ConfigSet, CameraCommand, CameraProtect, Erase, Calibration, System
  track response). All share the one C2 request count.
- Existing base metadata, CommsTest, CameraProtect and calibration receivers.
- A registered application Buffer, which rejects Close as before.

## Pinned contract

Unchanged from IRMEL-ADA-056: IR MEL
[`8d9224519f12b44e0b28815755c56a32a28d24a0`](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/tree/8d9224519f12b44e0b28815755c56a32a28d24a0),
`irmel-types/Control.h` (`3f0bb20294374e37d88ea636c089d92bfab1d7a8`) declares
required `Return detachChannel(std::shared_ptr<Channel>)`, and
`irmel-types/CommonIR_MEL.h` (`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`)
defines `Return : uint32_t` (Success=0, BadPointer=1, Fail=2, NotSupported=3,
NotImplemented=4). The C2 owner reaches `Control::detachChannel` with the same
`Channel` it attached. The names do not specify provider side effects or
retry safety.

## Observation semantics

`C2.Close_With_Result (Channel, Result, Observation)` follows `C2.Close`
exactly, but reports instead of raising for provider refusal, provider throw,
Disable failure or a registered-Buffer rejection:

| Case | `Disposition` | `Attempt` | `Cleanup` |
| --- | --- | --- | --- |
| Already closed owner | `Owner_Absent` | `Not_Attempted` | `Not_Observed` |
| Registered application Buffer | `Owner_Rejected`; admission unchanged | `Not_Attempted` | `Not_Observed` |
| Detach returned Success | `Owner_Consumed` | `Returned(0)` | `Cleanup_Succeeded`, or `Cleanup_Failed` with `Disable_Failed` |
| Detach returned any other `uint32_t` | `Owner_Retained` for explicit retry | `Returned(code)`, including `UINT32_MAX` | `Cleanup_Retained` |
| Detach threw | `Owner_Retained` | `Provider_Exception`, no Return | `Cleanup_Retained` |
| Admitted work pending | `Owner_Consumed` | `Pending`, `In_Progress`, then `Returned` or `Provider_Exception` | `Cleanup_Pending`, then terminal |
| Bridge internal failure around cleanup | unchanged | `Uncertain` | `Cleanup_Uncertain` |

Only deferral populates the initially empty observation. Close reserves it
before closing admission and hands the cell to the existing final claim under
the same C2 state mutex, so the last request cannot race the handoff. The
final claim (`finish_channel`, then `cleanup`) publishes `In_Progress` right
before `Control::detachChannel`, `Returned` or `Provider_Exception` with
`Cleanup_Pending` after it returns, and the terminal value only after the
receiver drains complete. If claim bookkeeping itself throws, the existing
emergency retention runs and the cell reports `Uncertain`, not pending.

The observation describes the identified Close attempt, never a historical
result. An explicit retry is a new attempt with a new value; the earlier
snapshot is a copy and does not change. `Poll` never waits. `Wait` blocks at
most the given milliseconds and returns the latest snapshot, which may still
be `Cleanup_Pending`. Neither they nor observation `Close` or finalization
cancel, retry, run provider code or affect cleanup. Do not wait from a
provider reentry that must return for cleanup to proceed. If admitted work
never completes, the observation can remain pending indefinitely.

## Ownership limitations

The observation owns only result values and their synchronization. It refers
to no C2 channel, channel state, Session, Control, provider library, metadata
receiver or request, so it never extends provider-resource lifetime. Terminal
snapshots stay readable after the channel, Session and provider library are
gone; the C11 regressions read them after the mock DSO unload is observed.
Keep the existing externally serialized owner contract and serialize
observation access against observation `Close`.

`Returned(0)` reports what the provider call returned. It does not establish
callback quiescence, provider destruction or unload, or Session shutdown.
`Cleanup_Succeeded` describes only this bridge teardown path.

## Existing behavior preserved

The C2 teardown order is unchanged; the result is a passive recorder threaded
through it. Legacy `ams_mel_ir_c2_close` and Ada `C2.Close` call the same
`close_c2` without a recorder and keep their diagnostics, status codes and
retention. Finalization still calls the legacy export and never raises.
C2 Disable attempts are unchanged: cleanup still disables an outstanding
enable cycle on each attempt that reaches it, as before, and failure stays
sticky. Pending Mode, Return and Comms completions still report "deferred C2
cleanup failed" when the final claim cannot detach. Metadata receivers still
become Inactive and then Stopped or Failed as before. No locks, ownership
policy, attachment flags, Buffer semantics or provider interfaces changed.

The shared observation is still defined in `ir_stacked.cpp`. The private
header `native/src/internal/ir_detach_observation.hpp` exposes three helpers
that reserve, discard and publish the same cell for other families. The
StackedImage path is behaviorally untouched and its regressions are unchanged.

## ABI

One additive C11 export at `AMS_MEL_0.1`: `ams_mel_ir_c2_close_with_result_v1`.
It uses the existing `ams_mel_ir_detach_result_v1` (five `uint32_t`; size and
alignment `20/4`) and opaque `ams_mel_ir_detach_observation`; observation Read
and Close reuse the IRMEL-ADA-056 exports. The Ada private import is
`IR_C2_Close_With_Result`. Python ctypes and Rust sys have raw mirrors only;
there is no new public safe Python or Rust surface. Production `nm -D` on
refreshed main and the candidate: 391 → 392 defined dynamic symbols; the only
difference is `ams_mel_ir_c2_close_with_result_v1@@AMS_MEL_0.1`. SONAME stays
`libams_mel_c.so.0`. The strict C11 `_Generic` probe checks the new signature,
and the C, ctypes and Rust raw inventory counts move from 390 to 391 functions.

## Coverage

Refreshed `origin/main` is `4dc0e5ba7b38e0f10fe705d2c61c3bf657310666`. It
incorporates PR #356 (`a671bb0e`, `015c655c`) and did not move during the task.
The record is [`irmel-ada-056b.json`](coverage/changes/ada/ir/irmel-ada-056b.json).
It supersedes the IRMEL-ADA-056 native and Ada `Control::detachChannel`
decisions with the same status, qualification and primary path. It changes
only the limitation text and adds the C2 native additional ABI path with
dispatch chain `close_c2` → `cleanup` → `cleanup_unrecorded` →
`detachChannel`. Unchanged StackedImage sources are re-attested because the
superseding native decision still names that path. Every changed shared unit
(`ir_stacked.cpp` helpers and context, the header, exports, CMake, mock
provider and inventories) is checkpointed against its live predecessor.

Against `origin/main` (proposed ledger
`e6d38a0f865aa09533849e87da9202d05ede56d6534053d19a105096046ee20c`):
exactly two limitation changes (native and Ada detach), and zero regressions,
promotions, denominator, exclusion or qualification-class changes. Ada and
native IR remain **76/84 complete (90.48%), 7 partial, 1 missing; 114/117
complete representations; 56/56 inherited exposures**.

## Remaining channel-family work

Health, Instrumentation, Scheduling and Track can reuse the private helper
after each family's final-claim, sticky Disable and retention paths are
qualified. Ordinary Image (control-only and acquisition) needs separate
attribution of Stop, frame checkouts and registration so that a later Close
never presents an earlier Stop result as a new provider call.
`Control::detachChannel` remains partial until every profile is reviewed;
only then could Ada IR operations become 77/84.

## Qualification ledger

Logs are kept outside the tree under `/tmp/irmel-ada-056b-qa/`. Qualification
uses synthetic mock providers only; it makes no claim about a real provider,
hardware or arbitrary off-contract callback delivery. Toolchain: GCC 14.2.0,
Clang 19.1.7, GNAT 14.2.0 for ordinary builds and GNAT 16.1.0 with GPRbuild
26.0.0 for the pinned documentation build, Python 3.13.5, Rust 1.98.1.

| Gate | Result |
| --- | --- |
| Focused C11 (`test_ir_c2_detach_result`, 16 process-isolated cases) | Passed on first run: Returns 0–4 and `UINT32_MAX`, throw, absent owner, invalid and occupied slots, registered-Buffer guard (admission unchanged, a later KeepAlive is accepted), Disable failure with successful detach, explicit retry with an unchanged first snapshot, deferral by inherited KeepAlive and by C2 Mode, failed deferred detach, deferred Disable failure, metadata coexistence, discard before completion, and `In_Progress`/`Returned`-before-cleanup boundaries with expiring bounded waits. Provider call counts (detach, refused detach, Disable, channel destruction) are checked before and after Poll, Wait, discard and slot reuse. Terminal reads repeat after observed provider DSO unload. |
| Test strength | Two source mutations, each reverted afterwards: removing the deferred-cell handoff failed 6/16 (pending tickets time out); dropping the recorded Return failed 6/16 (every non-zero Return case). |
| `make test-native` | 1,522/1,522 passed on first run, including the 16 new cases and all existing C2, StackedImage, detach-layout and lifecycle tests. |
| `make test-ada` | Passed on first run, including the production-linked public example, which printed `Observed immediate and deferred StackedImage and C2 detach outcomes.` |
| `make check` | Passed, including build-tree isolation, 22/22 production shutdown regressions in the test-disabled facade, Ada formatting, Ada regression, public examples and newline checks. |
| Alire | `alr -n -C ada build` and `alr -n -C ada/tests run` passed in an isolated detached worktree of `028907f9`. |
| Ada formatting and docs | `make format-ada`, `make check-ada-format` and `make check-ada-docs-changed` passed (one changed public declaration, zero gaps). |
| Python | `python3 -W error -m unittest discover -s python/tests -v`: 1,481 passed on the first run against an isolated copy of the test facade and providers; `compileall` passed. |
| Rust | First invocation set only `AMS_MEL_NATIVE_LIB_DIR`; the existing `shutdown` integration test panicked with "mock provider directory" because `AMS_MEL_TEST_PROVIDER_DIR` was unset (an invocation error, not a test result). The CI-equivalent rerun with both variables: 1,178 passed, 0 failed, 19 ignored. |
| ABI | See [ABI](#abi). |
| Coverage and policy | `python3 scripts/check_mel_api_coverage.py` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. The first `make check-mel-api-coverage` on the uncommitted tree failed one control, `test_safe_claim_in_production_validator`, which copies only Git-tracked files and so did not see the then-untracked record. After staging, the control passed alone; `make test-policy` (which runs the full coverage check) passed on the committed tree. |
| Pinned documentation | `docs_ci.py build` and `verify --manifest-sha` passed in a clean detached checkout of implementation commit `028907f9c48667eca373f86b9aca128c2355e8d9`, with a freshly installed pinned enhancer 0.1.8 and GNATdoc 26.0.0. Manifest `c08e4be659500e35c5b5dc4145093763282e9a1abcd9afd6d521ac661cafce49` covers 3,484 payload files; 5,786/5,798 documented elements (was 5,782/5,794) and 127 informational GNATdoc warnings (unchanged). The first two attempts stopped at the toolchain gate because GNAT 14.2.0 and then GPRbuild 22 came first on `PATH`; nothing was generated. |
| Clang 19 ASan and ASan+UBSan | 31 focused cases (16 C2, 13 StackedImage, layout and listener detach), three runs each, `detect_leaks=1:halt_on_error=1`: 31/31 ×3 in each configuration. The first attempt failed every case before `main` because the `-shared-libasan` runtime was not on the loader path; this was an environment error, fixed by adding the LLVM runtime directory to `LD_LIBRARY_PATH`. |
| Focused Clang 19 TSan | First run of the same 31 cases, three runs each with `halt_on_error=1`: 23/31 passed all runs. Eight reported only `thread leak` of a finished completion worker, never a data race: C2 `guard`, `ticket-fail` and `ticket-boundaries`, and StackedImage `ticket-success`, `-fail`, `-discard`, `-boundaries` and `-listener`. A follow-up ten-run repetition of the three C2 cases gave `guard` 10/10 and `ticket-boundaries` 10/10. `ticket-fail` failed on its first run; its refused deferred detach deliberately retains the provider graph, so the runtime cannot be shut down. The same TSan configuration on unmodified main reproduces the class: StackedImage `ticket-*` 0/5, and the untouched `ir_c2_contract` and `c2_finish_exception_1/2` 0/3, all with thread leaks. Main `ir_c2_contract` also reported one data race on the test-only probe log in `completion_probe.hpp`, which this change does not touch. This is the NATIVE-QA-004 completion-worker and timed-join interception limitation. No suppressions; no clean deferred TSan claim. |

No test was weakened, no sanitizer suppression or gate exclusion was added,
and production shutdown was not changed. Concurrent PRs at delivery: #351
(Track enum validation) and #357 (Python StackedImage headers). Both edit
`native/tests/mock_provider.cpp` in disjoint regions; trial `git merge-tree`
merges of this commit with each PR head were clean.
