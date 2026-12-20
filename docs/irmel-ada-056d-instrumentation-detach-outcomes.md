# IRMEL-ADA-056D — Typed Instrumentation detach outcomes

`AMS.MEL.IR.Instrumentation.Close_With_Result` applies the shared
[detach contract](irmel-ada-056-detach-outcomes.md) to the same typed owner as
legacy `Close`. No Instrumentation-specific result, observer, or teardown
implementation is introduced. Scope is mock-provider qualification only.

## Pinned contract and lifecycle

IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) declares
`Control::detachChannel(std::shared_ptr<Channel>)` (`Control.h` blob
`3f0bb20294374e37d88ea636c089d92bfab1d7a8`). The original attached Channel is
passed to the original Control, including after parent-first Session Close.
`Return : uint32_t` (`CommonIR_MEL.h` blob
`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`) defines Success=0, BadPointer=1,
Fail=2, NotSupported=3, NotImplemented=4. All bits, including unknown values
and `UINT32_MAX`, are preserved; the names do not specify provider effects or
retry safety. Unlike Health, Instrumentation (`InstrumentationChannel.h` blob
`6662431fab66d516cffb78a8ae3fc28fdc0318f2`) has one family-specific future,
`send(InstrumentationLevelCmd) -> RequestFor<InstrumentationReport>`, as well
as an independent InstrumentationReport callback registration. The inherited
KeepAlive and CommsTest requests, the level command, and admitted lifecycle
calls share Instrumentation's existing request accounting. Callback delivery
does not finish any request.

Attached, Enabled and failed lifecycle states keep the legacy Close behavior.
Outstanding or in-flight application Buffer registration rejects Close before
closing admission or stopping either receiver. Instrumentation and common
CommsTest queues stop accepting new payloads and can drain queued values. Only
then does Close hand cleanup to the final admitted claim, if any. Cleanup still
disables an outstanding enable cycle, detaches, releases both provider channel
references, then drains admitted bridge callback work. If detach is refused or
throws, both receiver paths are failed and the provider graph is kept instead
of waiting for quiescence. The immediate owner can explicitly retry; a deferred
refusal or exception retains the orphan graph. A failed standalone Disable is
not repeated; an outstanding Close-only Disable obligation keeps its existing
retry behavior, and observed failure is sticky. Legacy Close and Ada's
non-raising finalizer continue to use the same lifecycle and diagnostics.

## Observations

The result separates owner disposition, attempt, aggregate cleanup, and
observed Disable failure. Already closed means no attempt; a Buffer guard means
rejected and no attempt. Immediate refusal or exception retains the owner.
Successful detach can consume it and still report failed cleanup if Disable
failed. Retrying never changes the earlier snapshot. A deferred ticket reports
`Pending`, `In_Progress` at provider entry, and exact `Returned` or
`Provider_Exception` before terminal cleanup. A bookkeeping failure can make
cleanup `Uncertain`; an empty or closed observer is `Unavailable`. A known
Return is not erased by later cleanup uncertainty.

Only deferral fills the initially empty observation. Its shared cell owns
values and synchronization, never provider, channel, Session, request, or
receiver resources. `Poll` and bounded `Wait` read that cell; timeout may
return a nonterminal snapshot. Neither reads, disposal, nor finalization
cancel or retry work. A provider reentry must not wait for its own return;
work that never finishes can leave an observer pending. Serialize owner use
as before, and serialize observer access against its Close/finalization.
Terminal data remains readable after provider teardown. Neither success nor
cleanup completion guarantees physical effects, provider unload, callback
quiescence, or Session shutdown.

## ABI and coverage

One additive export, `ams_mel_ir_instrumentation_close_with_result_v1` at
`AMS_MEL_0.1`, reuses the existing five-`uint32_t` result and opaque observation
handle. Ada imports it privately; Python ctypes and Rust sys add raw
declarations only. No change to the observation ABI or `libams_mel_c.so.0`
SONAME. The compiled Ada example uses only public operations, including
parent-first Close, refusal/retry, pending and terminal observations, and
non-cancelling observation finalization.

The [coverage record](coverage/changes/ada/ir/irmel-ada-056d.json) identifies
StackedImage, C2, Health and Instrumentation in the native and Ada
`Control::detachChannel` limitations. It stays partial. Scheduling, Track and
ordinary Image (control-only and existing acquisition profiles) still need
their own implementation and qualification. No historical record or frozen
inventory is edited.

## Qualification

Intake main was `111f16f83c82def1054195770ec60afc9e60950b`, including #360
(Health), #351 (NATIVE-QA-006) and #361 (Rust Track metadata). No PRs were open
at intake. Logs are kept outside the tree at `/tmp/irmel-ada-056d-qa/`.
At delivery preparation #362 (NATIVE-QA-007 shutdown thread accounting) and
#363 (Rust IRSTTrackReport metadata) were open. Both trial Git merges were
textually clean; neither is part of this qualification. #362 changes native
shutdown and the shared CMake file, so whichever change lands second must
reconcile the live evidence and requalify affected shutdown inputs.

The first focused Release run passed all 23 Instrumentation C11 cases and
the shared signature/layout test (24/24). Held futures and provider barriers
check phase boundaries, bounded waits, disposal, receiver coexistence, legacy
behavior, exact Return values and call counts; tests also read terminal values
after observed mock library unload.

The final focused selection adds `uncertain-early`: the same injected claim
bookkeeping failure is detected whether it occurs before Close or after the
deferred cell is handed off. The test checks an unchanged result snapshot and
zero detach, Disable and destruction calls on the retained graph. Clang 19
ASan and ASan+UBSan both passed 25/25 (24 Instrumentation cases and shared
layout), `ctest --repeat until-fail:3`, with leak checking enabled. The first
ASan and TSan builds failed before running tests because the new C source was
missing its final newline. The source and its checkpoint were corrected; the
first logs (`asan.log`, `tsan.log`) and completed runs (`asan-newline.log`,
`tsan-newline.log`) are preserved.

Focused TSan passed 20/25. `pending`, `discard`, `boundaries`,
`deferred-disable`, and `receivers` reported completion-worker thread leaks
from `pthread_create`; no data race was reported in the selection. On exact
unchanged main with the same Clang configuration, existing
`common_instrumentation_attached-keepalive` and
`channel_disable_instrumentation_requests` reproduced the thread-leak class;
`channel_disable_instrumentation_close-retry` passed. This is consistent with
the [NATIVE-QA-004 timed-join limitation](native-qa-004-tsan-c11-threads.md).
TSan qualification remains unresolved: there is no suppression, workaround,
or waiver.

The official `MEL_BASE=origin/main make check-mel-api-coverage-delta` reports
two limitation changes only (native and Ada detach), with no status,
qualification, denominator or exclusion changes. Proposed ledger SHA-256
`9ae4f2fd82985ea195997a282779a02978c4cff8ce6b01a2e1ecb260b6080525`.
Ada IR stays at 76/84 complete operations (7 partial, 1 missing), 114/117
complete representations and 56/56 complete inherited exposures. The latest
live `native/CMakeLists.txt#file` and `native/tests/mock_provider.cpp#file`
predecessor is `irmel-ada-056c`, not its predecessor `native-qa-006`; all 11
and 33 affected IDs respectively carry forward. Rust IR-049's evidence is
unchanged. Independent manual review is required.

### ABI, documentation and packaging qualification

- Production `nm -D --defined-only` and `readelf` on refreshed main and the
  candidate found 392 → 393 versioned exports. The only addition is
  `ams_mel_ir_instrumentation_close_with_result_v1@@AMS_MEL_0.1`; no removals,
  SONAME change, or version-definition change. The first comparison used
  different collations for `sort` and `comm`; rerunning both under `LC_ALL=C`
  passed. The strict C11 layout and signature probe checks the unchanged size and
  alignment (20/4) and offsets (0, 4, 8, 12, 16).
- `alr -n -C ada build` and `alr -n -C ada/tests run` both passed in a detached
  worktree. Neither the newline correction to the native C test nor this note
  changes the Alire smoke inputs.
- `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`,
  and `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` passed.
  GNATdoc annotations: one changed public declaration, zero gaps. The first
  foreground formatter wrapper exceeded the tool's 30-second command limit;
  the recorded background run completed normally.
- Pinned `docs_ci.py build` and `verify --manifest-sha` passed on immutable
  commit `99f91394ee6bb41d0ca03d55d7736bdc8135e370` (tree
  `f3c69662129a5f65753b0a34918ae3c09fa10483`, before the C test newline and
  qualification note). Manifest SHA-256
  `ad076bd60d94dddc6d616532ab7669108d582b36f93470ae38c51273f1b71e14` covers
  3,506 payload files; 5,794/5,806 documented elements and 127 informational
  GNATdoc warnings. This is a local artifact for that exact source identity,
  not a deployment artifact.

### Repository regression

- `make check` passed: native regression 1,567/1,567, including all new
  C11 cases; build-tree isolation and test-disabled shutdown 22/22; Ada
  smoke and compiled examples, including the production-linked detach
  example; Ada formatting and final-newline/whitespace checks. The suite's
  `test-native` and `test-ada` scripts ran as part of this gate, rather than
  repeating them separately.
- Release production shutdown (`AMS_MEL_BUILD_TESTS=OFF`,
  `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`) also passed 22/22 against isolated
  copies of the IR and RF mock DSOs.
- `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace`
  passed against isolated test-enabled artifacts: 1,189 passed, 19 ignored,
  zero failed. It checks the raw import inventory and detach layout without
  adding safe Rust operations.
- Python `-W error -m unittest discover -s python/tests -v` passed 1,502/1,502
  on the first run against isolated test-enabled artifacts, including the
  ctypes signature and layout test. `python3 -W error -m compileall -q
  python/ams_mel` passed.
- The first `make test-policy` began before the C test newline correction;
  several controls copied the old checkpoint and then saw the updated test
  source. The first log is retained. The rerun passed on the committed
  source/checkpoint pair, including `make check-mel-api-coverage` and its
  strict controls. No validator or control was changed to obtain the pass.
