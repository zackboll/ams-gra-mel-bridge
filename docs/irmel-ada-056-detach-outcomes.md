# IRMEL-ADA-056 — Typed StackedImage detach outcomes

This is a StackedImage ownership slice, not new acquisition. It covers the
existing listener-free `Open` and header-only `Open_With_Listener`, with the
same admitted common work, registration guards, and teardown path as `Close`.
There is no arbitrary Control/channel pairing, no new listener or Buffer
delivery behavior, and no change to another channel family's lifecycle.

## Pinned contract

IR MEL [`8d9224519f12b44e0b28815755c56a32a28d24a0`](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/tree/8d9224519f12b44e0b28815755c56a32a28d24a0),
tree `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`, is the source of truth:
`irmel-types/Control.h` (`3f0bb20294374e37d88ea636c089d92bfab1d7a8`)
declares required `Return detachChannel(std::shared_ptr<Channel>)`;
`irmel-types/CommonIR_MEL.h` (`0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`)
defines `Return : uint32_t`: Success=0, BadPointer=1, Fail=2,
NotSupported=3, NotImplemented=4. These names are not a specification of
provider-side effects or retry safety. `irmel-types/Channel.h`
(`621238ed2d3512ac92d13d0558587ef875f51414`) defines separate Disable,
register, and unregister calls. See the [Control audit](irmel-ada-054-control-contract.md),
[completeness audit](irmel-ada-055-completeness-audit.md), and
[Buffer release outcome precedent](irmel-ada-053-buffer-release-outcomes.md).

## Owned values and the deferred ticket

`Stacked_Image.Close_With_Result` takes the original owner, an output
`IR.Detach_Result`, and an initially empty `IR.Detach_Observation`.
The result is a copyable snapshot with four independent fields:

| Field | Meaning |
| --- | --- |
| `Disposition` | `Owner_Absent` (already empty), `Owner_Rejected` (Close did not change admission), `Owner_Retained` (handle remains, admission closed), `Owner_Consumed` (handle cleared), or `Owner_Unknown` (no ticket available). |
| `Attempt` | `Not_Attempted`, `Pending` (admitted work or pre-detach cleanup outstanding), `In_Progress` (provider call boundary reached), `Returned`, `Provider_Exception` (call threw), `Uncertain` (cannot reliably determine result), or `Unavailable` (empty ticket). `Provider_Return` is valid only for `Returned` and otherwise raises `Constraint_Error`. Zero and `UINT32_MAX` are ordinary values, never absence sentinels. |
| `Cleanup` | `Not_Observed`, `Cleanup_Pending`, `Cleanup_Succeeded`, `Cleanup_Failed`, `Cleanup_Retained`, or `Cleanup_Uncertain`. A returned detach code can be visible while cleanup is still pending. |
| `Disable_Failed` | A Disable failure was observed by cleanup, possibly sticky from an earlier cycle. False is not a promise that Disable was attempted or succeeded. |

An immediate refusal or throw retains the same public owner for an explicit
Close retry; a retry never overwrites the earlier value. A successful detach
with a failed Disable consumes the owner and reports `Returned(0)` with
`Cleanup_Failed`. An already-closed owner does not replay a prior result.
A registration/checkout guard rejects Close without calling detach or changing
admission. Finalization and the legacy Close procedure use their pre-existing
behavior, including failure reporting and retention. There is no automatic
retry introduced by observation.

When Close defers, the existing last-claim path takes the single result cell
under the same Stacked state mutex that closes admission. The ticket owns
only this cell (values and synchronization); neither its presence nor disposal
owns a provider resource or changes cleanup. Reservation failure is detected
before admission changes. `Poll` never waits for provider work. `Wait` uses
a bounded millisecond timeout and returns the current snapshot, which may
still show `Cleanup_Pending`; it cannot cancel or retry. Do not wait from a
provider reentry that itself must return for cleanup to proceed. If admitted
work never completes, the ticket can remain pending indefinitely. Terminal
snapshots are stable and usable after the channel, Session, or provider is
gone. Use the existing externally serialized channel-owner contract and
serialize ticket access against ticket Close or finalization.

`Returned(0)` says what the provider call returned, not that callbacks are
quiescent, the provider was destroyed or unloaded, or Session shutdown
completed. `Cleanup_Succeeded` describes only this bridge teardown path.

## ABI and example

Three additive C11 exports at `AMS_MEL_0.1`: `ams_mel_ir_stacked_close_with_result_v1`,
`ams_mel_ir_detach_observation_read_v1`, and `ams_mel_ir_detach_observation_close_v1`.
The value layout is five `uint32_t` fields; the observation handle is opaque.
The status of a successful read or Close observation concerns delivery of the
record, not provider acceptance. No existing declaration or SONAME changes.
Python ctypes and Rust sys have raw mirrors only.

The [compiled public-only Ada example](../ada/tests/src/ams_mel_ir_detach_result_example.adb)
uses a separate mock DSO. It demonstrates immediate and deferred results,
parent-first Close, timeout, retry with legacy Close, ticket finalization,
listener guard rejection, and exact known and unknown Returns. Its deferred
fixture holds a KeepAlive until a second StackedImage owner is enabled, so
the example needs no sleep, private import, or native failpoint. Run it through
`make test-ada` (the example links to the production facade).

## Coverage and follow-up

Baseline `origin/main` incorporated PR #354 (`02254c608f188a4b721040e6b50eb53a52ba8de8`)
at `7fcc8e226df5a2bc36f1b2cc8df1349a2813f51d`. Only PR #351 was open
at intake; it also edits the mock provider, but its Track enum repair is
outside this contract. No historical audit or frozen mapping is rewritten.

`Control::detachChannel` remains partial. Native and Ada limitations now
identify typed StackedImage as the qualified per-attempt path; no promotion,
denominator, qualification-class, inherited exposure, or value change is
claimed. Ada IR remains **76/84 complete (90.48%), 7 partial, 1 missing; 56/56
inherited exposures and 114/117 complete representations**.

C2, Health, Instrumentation, Scheduling and Track can reuse the record and
ticket contract after each family's final-claim and sticky Disable/retention
paths are qualified. Ordinary Image (control-only and existing acquisition
profiles) needs separate treatment of Stop, frame/checkouts, registration, and
deferred cleanup attribution: a later Close must not present a previous Stop
result as a new provider call. Where the family cannot reliably attribute a
result, report uncertainty. No cross-family completion claim until the
remaining profiles are reviewed; only then could the count become 77/84.

## Qualification ledger

Logs are retained outside the tree at `/tmp/irmel-ada-056-qa/`. Qualification is
against synthetic providers only; it says nothing about a real provider,
hardware, or arbitrary off-contract callback delivery.

| Gate | Result |
| --- | --- |
| Focused C11 and Ada | Immediate codes 0–4 and `UINT32_MAX`, throw, absent owner, admission guard, failed Disable plus successful detach, explicit retry, and both Stacked profiles. The held-request test distinguishes pending, in-progress, and returned-before-cleanup, reads again after provider unload, and checks disposal separately. The public Ada example passed against the production facade. |
| `make check`; `make test-native`; `make test-ada` | Passed; 1,506/1,506 native tests, plus build-tree isolation, Ada formatting, Ada regression, the production-linked public example, and whitespace checks in `make check`. First full native run: 1,502/1,502 before all new cases were registered. |
| Clang 19 ASan and ASan+UBSan | 19 focused tests passed in each configuration, three runs per case, with leak detection on. The initial broader selection reported 160-byte direct leaks on the two intentionally retained listener return-failure fixtures. Both were reproduced on unmodified main with ASan; no suppressions or lifecycle changes were applied. |
| Focused Clang 19 TSan | All 14 non-deferred cases passed three runs each. The last 19-case selection passed 14/19: all five deferred cases reported completion-worker thread leaks. Earlier runs reported the same failure class, and unmodified main reproduces it on `pending-both`. Retained-provider cases do not permit successful runtime shutdown; non-retaining cases explicitly call shutdown. See [NATIVE-QA-004](native-qa-004-tsan-c11-threads.md) for the GNU timed-join interception limitation. No suppressions or clean deferred TSan claim. |
| Production shutdown | 22/22 in the test-disabled Release facade, with separate IR/RF mock DSOs. |
| Alire | `alr -n -C ada build` and `alr -n -C ada/tests run` both passed in an isolated worktree. The public example runs as part of `make test-ada`; the Alire test crate's default executable remains the smoke suite. |
| Rust, lockfile/offline workspace | 1,178 passed, 19 ignored; formatting and all-targets Clippy `-D warnings` passed. Initial invocations used the production library for linking test-only probes; after correcting `AMS_MEL_NATIVE_LIB_DIR`, the old 387-export assertion failed and was updated to 390. |
| ABI layout and Ada policy | Production `nm -D`/`readelf -d`: 387 → 390 exports, only the three additions, all `AMS_MEL_0.1`; SONAME stays `libams_mel_c.so.0`. Strict C11 `_Generic` checks all three signatures; C/ctypes/Rust agree on size/alignment `20/4` and offsets `0,4,8,12,16`. `make format-ada`, `make check-ada-format`, and `make check-ada-docs-changed` passed (12 changed declarations, zero gaps). |
| Coverage and policy | `make check-mel-api-coverage`, `make test-policy`, and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. Exactly two limitation changes (native and Ada detach); zero promotions, regressions, denominator, exclusion, or qualification-class changes. Ledger `04279cd2a26bb8f7179c73bf818fb2467a9f057d8b8cb86619fcfb0652facd45`. |
| Pinned documentation | `docs_ci.py build` and `verify --manifest-sha` passed on implementation commit `a671bb0e88d61cfa2b0398223573acd69914daf2` (before this ledger-only update). GNAT 16.1.0, GNATdoc 26.0.0, enhancer 0.1.8, Rustdoc 1.98.1. Manifest `30aafb41e487d0289138c7270930d318e25810863844aae5f0ddd710acb1a9cc` covers 3,483 files; 5,782/5,794 documented elements and 127 informational GNATdoc warnings. |
| Python | `python3 -W error -m unittest discover -s python/tests -v`: 1,481 passed on the isolated rerun; `compileall` and 47 focused ABI/partition checks passed. The first isolated run and main reproduction are recorded below. No public Python or safe Rust surface was added. |

First attempts are preserved. The original Ada variant aggregate did not
compile and the public variant shape was not supported by the annotation
checker. The replacement is a private value with checked accessors. An
initial layout probe also lacked a final newline (caught by Clang `-Werror`).
An early Python invocation incorrectly used the production facade for tests
requiring test-only symbols; the next ran against a test DSO that was rebuilt
in place, producing `file too short` subprocess failures. The stable Python
qualification uses an isolated copy of the facade and provider DSOs.
That first isolated full suite ran 1,481 tests with one failure: an unchanged
C2 CameraProtect `finalize-observer` subprocess exited with signal 11. Direct
subprocess repetitions reproduced it on main (2/50) and also reproduced an
existing `gc-parents` crash on main (1/50). The same focused candidate runs
were 0/50 failures each. This does not make the first full suite a pass.
The earlier `stacked-keepalive-throw` subprocess abort did not recur in the
first isolated suite, the 53-case baseline module, or 30 baseline repetitions.
There is no attribution claim for that one abort. First-attempt coverage
controls also saw a worktree/record mismatch while the source was being
edited. Initial documentation attempts detected a non-pinned enhancer and
then a changed task note during source-identity verification. The qualified
documentation rerun used a clean, detached code checkout with the pinned
enhancer. No gate exclusions were added to pass qualification.
