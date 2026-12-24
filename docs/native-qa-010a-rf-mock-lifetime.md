# NATIVE-QA-010A — RF mock lifetime and LeakSanitizer

## Intake and preserved evidence

QA-010 HEAD at intake was `968495d335316ff296abe6a322b3762f61c0db05`
(tree `b41c0c2e561d354c3e0ddb212deb2ddec36ff196`), incorporating main
`6fdef202c39ebed61608a028f534b47a709be59c`. Main at QA-010A intake was
`5d91e64290b97a6c06c79ecf151017b0099e169a` (tree
`987c8e8682bdbeb314b8962dca0611f86306f360`); its only delta was the Ada IR
NUC audit documentation and record. Open #388 touches coverage validator
inputs; #390 also touches the native CMake file (IR registrations only) and
#389 changes Rust IR. None touched RF mock ownership, the ProductRx C test,
or either QA-010 task record at intake.

The 375 original files in `/home/zboll/git/ams-native-qa-010/build/qa010/log`
were verified against `final-review/original-logs.sha256` in the sibling
directory. `final-review/disposition.md` remains unchanged (SHA-256
`4b0272158513315061436d57cce0bde302aeb8a88a69cee663c7ec41ce8b56dc`).
The original RF ASan lanes each failed
30/178 with LSan (CTest exit 8): 29 also failed on frozen main with identical
per-test totals; interval-status was not selected in the baseline ASan lane.

## Ownership and synchronization requirements (pre-change analysis)

The GCC and Clang JUnit records have two distinguishable allocation patterns:

| Reports | Missing ownership boundary |
| --- | --- |
| Seven tests with only the 424-byte/six-allocation pattern, once or repeated | Four RF Job tests (265, 30, 39 and 55 copies respectively for request, v2, pointing and TX groups), interval-status, long-diagnostic, and no-callback-unload. Two 48-byte map roots, two 24-byte pending-vector roots, and the 24-byte buffer vector plus 256-byte backing allocation were allocated at DSO initialization, even when no RF DataMEL or endpoint used them. No owner released them at ordinary unload. The interval-status stack names all five sites; what remains mapped for a later callback does not excuse earlier unloads. |
| Twenty-three tests with additional live-index allocations | Twenty unclaimed/parent-first/format-mismatch tests each add a 56-byte map node and a 144-byte endpoint `make_shared` allocation to the 424-byte pattern (624 bytes/eight allocations). The map root is reclassified as indirect. Symbolized creation stacks show `_Rb_tree_node<...weak_ptr<MockProductRxEndpoint>>` and `_Sp_counted_ptr_inplace<MockProductRxEndpoint>`; the allocation does not prove the endpoint itself is still alive. The three aggregate creation tests show two, three and seven such entries respectively (create-failures, I8, Direct). Use the observed stack/types, not the absolute sizes, as the ownership evidence. |

The map's weak pointer never owned the actual endpoint, but it can hold the
combined `make_shared` allocation after the destructor. A live index is only
a lookup aid; remove its registration at endpoint destruction, under the
same mutex as publication and lookup. An emitter upgrades to a temporary
strong owner under that mutex, then calls outside the index lock. The mock
index may not retain a provider or a bridge graph. Avoid exit-time reclaim of
still-live fixture objects. There is no evidence that the production bridge
misplaces the child claim: it releases its future under that claim, destroys
abandoned/rejected endpoint owners, and keeps a genuine loader obligation
until deferred work is done.

Finite delayed promises belong to the creating mock DataMEL. The bridge
keeps that graph and DSO alive through its child claim even after public
parent/request Close. The test release helper is called under an existing
loader pin; once a promise publishes its value, drop the producer and its
queue node while pinned. The worker retains its side of the future. Queue
selection, publication and retirement must serialize with graph destruction.
`rx:never` must remain distinct: its producer is held by the deliberately
retained DataMEL and must not be released, broken, or collected by a finite
release sweep. No cleanup may treat Close, timeout, or an outstanding-loader
diagnostic as quiescence.

Ordinary registration storage belongs to the endpoint, or to a synchronous
emitter or detached producer that already copied its shared holder under
the endpoint lock. The exception fixtures explicitly arm a late callback
*after* endpoint and DataMEL destruction; only those scenarios require a
handoff slot outside the endpoint, keyed by endpoint ID, retired after a
successful handoff. The producer already keeps a shared holder through
invocation; for reference mode the bridge must still retain the exact lvalue
and code. Keep the original no-pin and no-lvalue negative controls. Do not
use registry cleanup to manufacture provider quiescence. The reuse buffer
needs only fixed storage for its existing serialized synchronous emissions
and overwrite; the guarded endpoint-owned mappings and protection probes
are separate and retain their original deterministic stale-read behavior.

The old production-shutdown fixture's mock hook runs after its fence, under
its existing test pin. It must verify ownership retired there, not globally
delete objects needed by another graph. No public ABI, production ownership,
retention predicate, or shutdown code needs to change for these reports.

## Implementation and initial regression

- The unloadable DSO has no heap-allocated singleton container wrappers. The
  weak index erases individual entries at endpoint destruction; the reuse
  buffer is fixed storage. Only the two registration-throw modes retain a
  one-shot post-destruction handoff. Ordinary emitters use the endpoint; the
  already-armed late worker owns its shared holder and auxiliary mapping
  through callback return, then releases both before reporting completion.
- The fixture release gate owns finite producer nodes until publication,
  after which it removes each node. The existing bridge child claim owns
  the creating DataMEL until the worker settles; never-ready promises are
  members of that intentionally retained DataMEL, not of the release gate.
  The production-shutdown fixture hook now asserts retirement rather than
  deleting shared roots. No extra loader references are introduced.
- The new C11 `rf-product-rx-mock-lifetime` test uses two independently
  closable DataMEL graphs in each of 20 cycles. It observes pending nodes,
  endpoint index retirement before unload, and actual unload after the last
  graph and observation pin are gone. Late-callback cases retain the original
  unpinned invocation and additionally check release of the mock holder;
  never-ready cases verify finite release does not settle their promise.
- `cmake --build build/qa010a/smoke -j6 --target test_rf_product_rx` and the
  focused Debug CTest (new lifetime case, never-ready, normal late/throw
  cases, original negative controls and no-callback-unload) passed 11/11.
  The full qualification and missing-index-cleanup mutation are separate
  gates; no sanitizer or delivery result is inferred from this smoke test.

## Completed qualification

The unattended runner recorded `NATIVE-QA-010A-QUALIFICATION-COMPLETE rc=0`.
The tested source was `3e49175a7c12d1866fab7e588c40c6549260bb5a` (tree
`b7db304ac7286b27a5edfacc6d73599c86907e4c`, native subtree
`5175b88f4685e216c4a347bcfda8d0e645941bc0`). The tested main was
`5d91e64290b97a6c06c79ecf151017b0099e169a`; the run's local prospective merge
commit was `bc72030ec4ea82f1e4eff433fc2781b3187d83f0`, with the same tree as
tested source. The `03a64abaa3819714fc60bdb433bde82945e1ee6e` checksum
correction and this ledger update change only the two task Markdown files.
The current main at delivery intake is unchanged. No source checkpoint
needed reconciliation. Reuse the runtime, language, policy and coverage
decisions for the identical inputs; replay the PR-shaped coverage delta and
bind fresh pinned documentation evidence to the actual delivery HEAD/tree.
No completed campaign was restarted.

Run evidence is under
`/home/zboll/git/ams-native-qa-010/build/qa010a/log/run-01`. The logs record
exact commands, return statuses, compiler configuration and build digests;
CTest JUnit files record the complete selected names and outputs.

| Gate | Result | Evidence prefix |
| --- | --- | --- |
| RF GCC 14.2.0 ASan + LeakSanitizer | 179/179, 0 failed, 0 skipped or not run, no ASan/LSan report; CTest 0 | `gcc-asan` |
| RF Clang 19.1.7 ASan + LeakSanitizer | 179/179, 0 failed, 0 skipped or not run, no ASan/LSan report; CTest 0 | `clang-asan` |
| Focused GCC and Clang RF UBSan | 179/179 per compiler; CTest 0 | `gcc-ubsan`, `clang-ubsan` |
| Full GCC and Clang Debug and Release native | 1,669/1,669 in each of four lanes; CTest 0 | `gcc-debug`, `gcc-release`, `clang-debug`, `clang-release` |
| Cleanup mutation | Only `live_endpoints.erase(id)` removed in a detached copy; focused CTest exit 8 at `p.live_index_size() == 1U && p.endpoints_destroyed() == 1U`. The negative-control driver exited 0 because it observed precisely that failure. | `mutation.patch`, `gcc-mutation-test` |
| Tests-disabled production shutdown | 25/25 normally and 25/25 with the established `nopidfd 22` fallback launcher; CTest 0 | `shutdown-pidfd`, `shutdown-fallback` |
| Tests-disabled production ABI | `cmp` against the frozen main artifact exited 0; SHA-256 `cd2ea358ecae7eabe9bb3a656fe483d3148f49cdb81c3a71cad3f845cfdd8601`. No change to public headers or symbols, SONAME `libams_mel_c.so.0`, or maximum required `GLIBC_2.34`. | `abi`, `production-inputs` |
| Repository and bindings | `make -j6 check` (including Ada), `make -o test-native test-python` (1,519 tests), `make -o test-native test-rust` (1,214 passed, 20 ignored), `alr -n -C ada build`, and `alr -n -C ada/tests run` all exited 0. | `make-check`, `test-python`, `test-rust`, `alire-build`, `alire-tests` |
| Policy and coverage | `make test-policy`, `make generate-mel-api-coverage`, and the exact-main history-aware PR-shaped delta exited 0. Zero decision, qualification, limitation, denominator, exclusion, or regression changes. | `test-policy`, `coverage-reports`, `coverage-delta`, `mel-delta` |
| Pinned documentation | `make test-documentation-source`, build and identity verification exited 0 under the pinned toolchain. Tested-source non-deployable manifest SHA-256 `fb84ca15263fd7ee877c0e5ee865698da047c7b3d194c36c08844bbef13487ee`. | `doc-source`, `docs-build`, `docs-identity`, `docs-summary` |

The passing ASan commands ran CTest under `setarch x86_64 -R env
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`. The JUnit name sets match all
178 QA-010 selections plus `rf-product-rx-mock-lifetime`, including all 30
tests that previously produced LSan reports. There are no suppressions,
skips, or disabled leak checks. This is focused qualification, not full
repository ASan/UBSan qualification.

The earlier candidate still recorded 148/178 in each ASan lane (30 LSan
failures, CTest 8); those outcomes and the frozen-main guard and leak failures
remain intact. The original 375-file manifest
`build/qa010/final-review/original-logs.sha256` (SHA-256
`adddaed9d6fe59d40b08e5e8cbd7a8a1126e248d38522c8883ae8671356e5ddc`)
verifies, as does the disposition digest above. The follow-up evidence is
separate, including the JUnit acceptance and allocation control logs.

## Remaining TSan diagnostics — not passes

| Lane | Frozen main | QA-010 | QA-010A |
| --- | --- | --- | --- |
| GCC full | 1,656/1,668 | 1,653/1,668 | 1,655/1,669; 14 failed, CTest 8 |
| GCC focused RF | 166/176 | 169/178 | 175/179; 4 failed, CTest 8 |
| Clang focused RF | 157/176 (8 not run) | 173/178 | 170/179; 9 failed, CTest 8 |

All three lanes ran the new ownership regression successfully. The
`*-reconciliation.tsv` files match named outcomes to both prior inventories,
including pass-to-fail changes. A case's signature matching earlier reports
does not prove its execution was race-free or waive its failure. The raw
JUnit stacks show the remaining thread reports pointing to finished bridge
completion workers created by `launch_completion`, not to the new mock
index or the late-callback producer. The negative controls still require the
original child exit statuses; TSan's output does not override those checks.

- **GCC full:** Nine declared-retention cases reported finished workers:
  `c2_finish_exception_1`, `c2_finish_exception_2`,
  `ir_camera_protect_finish_failure`, `ir_erase_finish_failure`,
  `rf-job-modulations`, and `rf-product-rx-` cases `direct8-sync-callback`,
  `i8-receive-close`, `large-registration-throw-before`, `mid-callback-close`.
  Four child-status cases reported finished workers: `ir_image_control_contract`
  and the three ProductRx negative controls `negative-no-exact-lvalue`,
  `negative-no-library-pin`, `negative-old-close-order`. The single race
  report, `completion_cross_family_exception`, has the historical libstdc++
  `std::__exception_ptr::exception_ptr::_M_release`/`operator delete`
  signature and remains unresolved; frozen main happened to pass this case
  in this comparison.
- **GCC focused:** The same three ProductRx negative controls and the
  declared-retention `rf-product-rx-vita-receive-close` failed with finished
  worker reports.
- **Clang focused:** The same three ProductRx negative controls plus six
  declared-retention cases reported finished workers: `rf-job-request`
  (retained Job child fails its exit-status assertion) and `rf-product-rx-`
  cases `i8-creation`, `late-move`, `medium-receive-close`,
  `medium-sync-callback`, and `vita-receive-close`.

No full Clang TSan run or new historical campaign is implied. The combined
delivery is limited to mock-provider evidence and does not resolve the
existing TSan accounting, child-exit or exception diagnostics.
