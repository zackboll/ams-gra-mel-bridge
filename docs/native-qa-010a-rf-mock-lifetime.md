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
`4b0272158513315061436d57cce0bde302aeb8a89a69cee663c7ec41ce8b56dc`).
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
