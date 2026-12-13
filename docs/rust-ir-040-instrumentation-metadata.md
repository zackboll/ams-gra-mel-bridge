# RUST-IR-040 — Safe Rust InstrumentationReport metadata reception

## Coverage and traceability

`InstrumentationChannel::open_metadata` exposes the `@RequiredIfInstrumentation`
`InstrumentationChannel::registerMetadataCallback` overload taking
`std::function<void(Channel&, const InstrumentationReport *const)>`. The reference
headers are `InstrumentationChannel.h` and `InstrumentationReport.h` under
`native/vendor/ir-mel/include/irmel/library/instrumentation`, pinned to IR MEL
`8d9224519f12b44e0b28815755c56a32a28d24a0`.

| Interface | Explicitly qualified | Not qualified in this work |
| --- | --- | --- |
| InstrumentationChannel | `send(InstrumentationLevelCmd)`, `registerMetadataCallback(InstrumentationReport)` | None |
| Inherited Channel | `enable`, `getCapabilities`, `sendKeepAliveRep`, `send(ChannelCommsTestReq)` | Standalone `disable`, `registerMetadataCallback(ChannelCommsTestRep)`, `registerBuffer`, `unregisterBuffer` |

**2/2 Instrumentation-specific, 4/8 inherited, 6/10 total** (previously 1/2,
4/8, 5/10). Attach, Close, Receive, counters, Wait, and shutdown support these
operations rather than counting as upstream virtual operations. No Ada coverage
classification changes. The two new types are identical re-exports from
`ams_mel_ir` and `ams_mel`.

The implementation uses only `ams_mel_ir_instrumentation_metadata_{open,receive,
get_counters,close,event_view,event_close}` (one shared prefix; six exports).
It reuses the opaque `AmsMelIrInstrumentationMetadata` and
`AmsMelIrInstrumentationMetadataEvent`, plus the C-layout
`AmsMelIrInstrumentationMetadataEventV1`, `AmsMelIrInstrumentationReportV1`,
and `AmsMelIrC2MetadataCountersV1` (C `ams_mel_ir_metadata_counters_v1`).
The existing C11/Rust ABI probes check the six function signatures, fixed
layouts and discriminator `AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT = 1`.
No changes to the native facade, raw bindings, vendor files or SONAME.

## Registration, reception and counters

Registration is explicit on an Attached or Enabled owner. A closed typed owner
or zero capacity fails locally, without dispatch. The live call starts with a
null output slot and calls native Open once. Native admission is authoritative:
the one-shot is reserved before all allocation and before provider dispatch, so
even an allocation failure can consume the attempt without entering the provider.
Synchronous delivery from inside registration is supported. Open does not
Enable, submit a command, or register other metadata families. The ABI has no
separate provider Return output; refusal is `ProviderFailed` and exceptions are
`ProviderException` with the native diagnostic contract. Rust neither infers a
Return nor retries. On an error, a contradictory published owner gets one
best-effort release without replacing the error; successful status without an
owner is a protocol inconsistency.

Receive guards the event output, checks the diagnostic and owner publication,
and gets the borrowed fixed view. It rejects null, misaligned and
nonrepresentable extents before dereferencing. These structural checks cannot
establish arbitrary memory provenance: the native event owner supplies the live,
immutable initialized record. Every kind other than `1` is rejected before
report conversion. The existing `InstrumentationReport::from_native` copies
`getCommandID()` and `getSize()` (`u32`), `getTimestamp()` (`i64`, nanoseconds),
and the exact `Normal` or `Debug` priority; unknown priorities fail closed.
`size` is opaque with unspecified units, not a byte count or allocation input.
Neither timestamps nor IDs imply epoch, monotonicity, uniqueness or correlation.
Only a complete report with successful native event release is returned. Failed
view/conversion preserves the primary error and still attempts release once.

The native FIFO owns all callbacks and copies; there is no Rust queue, worker,
executor or callback. Capacity is bounded and DROP-INCOMING: the new valid
report is dropped when full, with no eviction. Ordering follows successful
enqueue, not timestamps or concurrent callback entry. `events_received`,
`events_dropped_queue_full`, and `malformed_or_unsupported` preserve native
saturating `u64` counts without resetting or consuming anything. Null payloads
and unknown priorities count as malformed and are not queued; inactive arrivals
can still count as received. Received is not a Rust delivery count. Native
callback allocation/copy can fail before the full-queue drop check and fails the
stream, not an ordinary drop or malformed increment. Earlier entries drain
before `ProviderFailed`. An empty active queue returns `Timeout` (zero polls).

## Ownership, teardown and shutdown

The metadata stream is unique and neither `Copy`, `Clone`, `Send`, nor `Sync`.
The native owner holds queue state and a weak channel reference, not the provider
graph. Close deactivates public consumption and releases the observer, without
unregistering, cancelling requests, closing the channel or other families, or
promising callback quiescence or immediate FIFO destruction. Both release guards
disarm before native entry and never replay a failed or contradictory release;
Drop makes one best-effort attempt without raising an error.

Terminal typed Close stops metadata admission and leaves queued reports
drainable. An empty stopped queue returns `StreamStopped`; failed teardown
leaves it failed after draining. Logical stop serializes against admitted scalar
copying under the metadata lock, not frames paused before admission. Physical
cleanup releases the provider channel and drains remaining bridge callbacks;
the provider is responsible for its invocation frames. Instrumentation does not
inherit Scheduling's callback-drain ordering. An intentionally retained detach
failure is not successful teardown or leak-free shutdown.

`instr-rich` emits synchronous reports at registration and during typed send.
The request completes via a distinct future; cached Wait does not synthesize
callbacks and closing the request does not close metadata. The held fixture
proves that polling reports and closing the observer do not complete or cancel
a pending request. It requires explicit file-gate release, not a mock promise
family number. The retained detach fixture uses mock promise family **3** and
native Instrumentation completion probe family **4**. The pre-admission barrier
case uses a held KeepAlive (mock and native probe family **1**) only to defer
physical teardown. All control calls return before releasing the test-only
loader pin. Children have bounded watchdogs. An additional rich case keeps the
observer and an unread report alive through unload and process-wide shutdown.
Cached Wait, final-owner notification, loader release and actual worker
retirement are separate; the last is fenced by `shutdown`, not inferred from
an earlier notification. Retained graphs are tested separately.

## Runnable mock-only example

From the repository root after `make test-native`:

```sh
AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
LD_LIBRARY_PATH="$PWD/native/build-tests/lib" \
cargo run --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example instrumentation_metadata -- \
  "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The example forbids unsafe code. It registers while Attached, enables explicitly,
and checks both callback and request paths, all four report fields, and counters.
It verifies the stopped queue after parent Close, closes the observer, accesses
both owned values and fences process-wide shutdown. It also runs in the public
Instrumentation subprocess suite.

## Qualification and limits

Base: PR #312 merge `0914d063440e20cbd0c3e92eecf216344d9bf1a1`, tree
`18d624e51e767b81c93d196d63183b54fc1ea929`, native tree
`93b3fa387cb8e48a9efbcd4477a951d803f192a3`. The base includes PR #311's
Image Candidate changes; artifacts from RUST-IR-039 were not reused. Independent
GCC 14.2 Release test and production builds used this native tree. Production
has 364 `AMS_MEL_0.1` exports matching the map, no test exports, and SONAME
`libams_mel_c.so.0`. Sorted versioned export inventory SHA-256:
`7bc59ed8ebc89caa130353bc05fd00499ebea1fb80fcfedf7b9c95e0e405e4af`.

| Release artifact | SHA-256 |
| --- | --- |
| Production facade | `baf1314af4e7009589622c3d2255acca7bbd8dac6be70a131f8ea22bedd2eaea` |
| Test facade | `fc2ba558e9111dab10b4fac5a8f6bedd34695e09f3ec5c6bf3d23dbe6cefcc17` |
| IR mock | `c8369219bbcbc250184808cc3ab6a9bb910505234b6956bc225f92a3a6be2527` |
| RF mock | `f2e31318721f80b1bb50eddbeae6bd3b9b3c4c93eccb37c313a8072eead1df43` |

| Local gate | Observed result |
| --- | --- |
| `cargo test -p ams-mel-ir --lib ir_instrumentation` | Exit 0; 16 private tests, 7 new. |
| `cargo test -p ams-mel --test ir_instrumentation` | Exit 0; 13 groups passed, one subprocess entry ignored by the parent. |
| `cargo test --workspace` | Exit 0; 1,094 passed, 18 ignored, with both mocks and both missing-symbol DSOs. |
| `cargo check --workspace --all-targets`; `cargo clippy --workspace --all-targets -- -D warnings`; `cargo fmt --all -- --check`; `RUSTDOCFLAGS='-D warnings' cargo doc --workspace --no-deps` | Exit 0 each, Rust 1.98.1. |
| `cargo test -p ams-mel-ir --doc ir_instrumentation` | Exit 0; all 12 ownership controls. |
| `ctest -R '(^c_abi$\|instrumentation\|^ir_image_candidate_)'`; `cargo test -p ams-mel-sys --test abi` | Exit 0; 120 native cases and the Rust ABI suite. |
| NATIVE-QA-003 production shutdown CTest | Exit 0; 13 cases. |
| `cargo run --release -p ams-mel-ir --example instrumentation_metadata` | Exit 0 with the test and production facades; resolved dependencies recorded. |
| Focused Clang 19.1.7 ASan/UBSan | Exit 0: 57 native cases with leak detection off (selection includes retention); public groups split into 10 leak-enabled clean and 3 leak-disabled retained groups. The original C link exited 1 on missing UBSan C++ handlers; the retry linked the shared ASan runtime and retained vptr checks. |
| Focused Rust ASan against the GCC Release test facade | Exit 0: 16 private tests, 10 leak-enabled public groups and 3 separately invoked leak-disabled retained groups. Rust standard library was not rebuilt. |
| Deterministic repetitions | Exit 0: 20 public lifetime group executions and 20 repetitions each of three native callback handoff/held cases. The initial wrapper returned 127 after the tests because it tried to wait on a non-child; both logs were retained. |
| `python3 -W error -m unittest discover -s python/tests -v` | Exit 0; 1,209 tests, including the allocation-failure-after-enqueue drain case. |
| `make test-policy`; `make check-ir-api-coverage`; `make check-ada-docs-changed` | Exit 0 each. |

Persistent local binaries, build configurations, logs, manifest hashes and actual
exit codes are in `/home/zboll/git/ams-rust-ir-040-qualification`. No real-provider,
hardware, full sanitizer or TSan qualification. The exact-HEAD delivery ledger
and hosted/independent review disposition are tracked on the PR.
