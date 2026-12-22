# IRMEL-ADA-057B — Automatic StackedImage Buffer release observations

## Contract

`AMS.MEL.IR.Stacked_Image.Observe_Automatic_Releases` subscribes to a live
`Open_With_Listener` owner, with no provider call. A listener-free owner is
rejected with `Stacked release observation requires a stack listener`. One
observer may be active per listener. Its positive capacity is independent of
the header queue and the pre-existing 64-slot return reserve. The ring is
allocated at subscription and stores copied values only. `Poll` does not wait
for a release. It returns the oldest published observation, or empty, and a
cumulative count of incoming observations dropped on full or reader contention
(saturating at `Unsigned_64'Last`). Empty is not a quiescence assertion.

The observer has no reference to a channel, Session, Buffer, or provider DSO.
The callback holds only a weak queue reference. Results can be drained after
closing the channel and Session and after successful provider shutdown. Close
and non-raising finalization discard that observer's records, not provider
work. Serialize operations on each observer and subscription against channel
operations. A replacement starts empty; outcomes go to the subscriber at
publication. There is no replay, per-Buffer identity, timestamp or payload.

## Release-path audit

| Delivery path | Attribution and definitive result |
| --- | --- |
| Header accepted | `Header_Accepted`; the exact Buffer was released successfully before the header became visible. |
| Header copy rejected | `Header_Copy_Rejected` (including invalid copied text or copy failure); existing return still executed if safe. |
| Saturated header queue | `Header_Queue_Full`; release still executed. Observer saturation is independent and cannot change acceptance. |
| Inactive or mismatched source | `Inactive_Or_Mismatched`; release still executed if safe. Admission is rechecked after draining, as before. |
| Null delivery | `Null_Buffer`, `No_Operation`, no attempt; no checkout existed. |
| Reentrant or concurrent handoff | `Deferred_Return` travels with the exact reserved slot until its release call or definitive retention. Callback `Fail` is not a release outcome. |
| No safe release admission | `Unsafe_Admission`, `Uncertain`, no attempt. After executor failure, pending slots and later deliveries into the poisoned reserve report definitive no-attempt with their deferred attribution. |
| Copied header not published after release failure | `Header_Not_Published`. The first Buffer's result can still be `Released` if a different deferred Buffer caused the failure. |

The result reuses the Image release outcome and unsigned Return types and the
existing ABI result record, with explicit absence and a distinct provider
exception. The ABI cleanup field is always `Not_Observed` and has no Stacked
Ada accessor. Neither provider
refusal nor exception establishes hand-back. The first obligation's copied
result is published only when its header disposition is known; completed
deferred returns may therefore be published before that first result. Pending
work is never reported as an outcome. Reserve exhaustion still fails stop;
without live listener state there is no attributable observation.

There is still one existing release executor, one attempt per admitted slot,
no retry and no additional Buffer ownership. The provider call and successful
wrapper destruction still run unlocked. Publication uses the existing producer
lock and try-acquires only the observation queue lock; it never waits for a
consumer. Release still precedes accepted header publication. There are no
stack pixel reads or changes to registration, Disable, typed detach or graph
retention. Ordinary `StackedImageListener::onImage` is still the upstream no-op.

## ABI and completeness assessment

Compared to refreshed `main` at `81a066f3dbc12fc8461e3b5d428432318befc845`,
the production ELF inventory is **401 → 404** (`nm -D --defined-only`), with
no removals and unchanged SONAME `libams_mel_c.so.0` (`readelf -d`).
The only new entry points under `AMS_MEL_0.1` are
`ams_mel_ir_stacked_release_observer_open_v1`,
`ams_mel_ir_stacked_release_observer_poll_v1` and
`ams_mel_ir_stacked_release_observer_close_v1`. The v1 event nests the
unchanged release-result record (24 bytes, alignment 4, offsets 0/4/8 on the
qualified host). Python ctypes and Rust sys mirror only the raw ABI; no safe
observer API is added in either language.

The pinned `Buffer.h` requires the Buffer supplied by an image callback to be
returned for reuse. This is a checkout obligation, not a general operation on
a standalone `Host_Buffer`. The explicit Frame_Lease and Checkout_Lease paths
are qualified by 053; 057A covers automatic ordinary Image copies, rejected and
drained deliveries, snapshot cleanup and finalization; this task closes the
Stacked header attribution gap. Bounded observation is not a receipt for every
checkout, and keeping it disabled does not remove a release obligation.

The supported-profile contract is exercised for validated ordinary host frames,
opaque control-only Image checkout and registered Stacked headers. Keep native
and Ada **partial** for the pinned declaration: there is no established safe
callback checkout/reuse contract for the remaining acquisition profiles
(for example packed or multiband frames and provider GPU/RDMA storage), nor a
guarantee of safe admission of a genuine checkout across unproven registration
or teardown transitions. A refusal/exception is not permission to retry, and
the permanent retention branch is not a successful hand-back. The missing
contract is safe acquisition and hand-back of those actual provider callback
handles, not arbitrary release of host allocations or adding a lossless log.
No other classifications, denominators or exclusions change.
The Ada IR operation total stays **76/84 (90.48%)**.

## Qualification

Qualification uses deterministic mock providers, not Squall or hardware.

| Command or profile | Result |
| --- | --- |
| Focused C11 `ctest` for Stacked listener and observer, Image observer and explicit releases, and typed detach | First pass 68/73; four retained-provider cases needed their exact exit-time expectations, and the unsafe-registration case initially expected the wrong unregister status. All five passed on targeted rerun. |
| Clang 19 ASan, ASan+UBSan, TSan (`ctest --repeat until-fail:3`) | 36/36 in each corrected profile (Stacked, ordinary Image/checkout, shutdown wrapper). The nine ordinary Image/checkout cases were rerun against the final queue refactoring in each profile. |
| Tests-disabled `ctest -R '^production_shutdown_'` | 25/25; the first configure omitted the paths to separately built IR/RF mock DSOs. |
| `CTEST_PARALLEL_LEVEL=8 make check` (one invocation) | Build-tree isolation, production shutdown 25/25 and native suite 1,665/1,665 passed. The aggregate stopped at the format check while the last Ada correction was unformatted; no duplicate aggregate run. |
| `make test-ada` and direct completion of its script | The first run passed the smoke and prior examples, but the new example caught the listener-free exception in the same block as the declaration raising it. After moving the handler to the enclosing block, the compiled example and all remaining script commands passed. `make format-ada`, `make check-ada-format` and `make check-ada-docs-changed` passed (13 declarations inspected). |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Build and smoke tests exercised in a separate Alire worktree. The first test invocation rejected an environment override; the rerun used the project-defined fixture directory. |
| `python3 -W error -m unittest test_abi_ir -v` | 45/45. |
| `cargo test --locked --offline -p ams-mel-sys --test abi --test checkout_abi --test stacked_abi --test stacked_release_abi` | 57/57 after updating the first run's stale 401-export assertion. `cargo fmt --all --check` and sys all-targets Clippy with `-D warnings` passed. |
| `docs_ci.py build` with the pinned tools | Generated documentation for `6c12673f` (identical public declarations), 5,872/5,890 documented elements, 138 informational warnings. Initial attempts found unqualified compiler/build tools before the pinned GNAT and GPRbuild were placed on PATH. |
| `python3 scripts/check_mel_api_coverage.py`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | The strict data validator and the local synthetic merge against `81a066f3` reported only the two `Buffer::release` limitation changes. The task uses declaration-scoped Python/Rust mirrors and composable CMake, mock, C header and private Ada checkpoints. |

First attempts and reruns are kept separately in `/tmp/irmel-ada-057b-qa`.
The first Ada build encountered a missing native library directory, followed
by fixture exception naming and private child visibility errors during
development. The initial sanitizer harness missed the shutdown wrapper target;
ASan also exposed unreachable test handles on intentionally retained paths,
and ASan+UBSan needed the shared Clang runtime for C-linked drivers. The
corrected sanitizer runs did not disable leak detection or add race suppressions.

Independent manual review should check slot attribution across the release
executor, and verify no new observer dependency in the teardown predicates.
