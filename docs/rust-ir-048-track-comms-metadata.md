# RUST-IR-048 — Safe Rust Track inherited communications metadata

This qualifies the existing `ChannelView::open_comms_metadata` and
`CommsMetadataStream` for the **compiled Track mock only**. There is no new
typed Track receiver, safe Rust provider callback, public signature, C ABI,
Rust sys declaration or native behavior. This does not qualify real providers,
Squall, hardware, Track-specific metadata or commands, or ThreadSanitizer.

## Operation trace

1. Pinned IR MEL `8d9224519f12b44e0b28815755c56a32a28d24a0` (upstream tree
   `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) declares the inherited
   communications-test overload in [`Channel.h`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h).
   [`TrackChannel.h`](../native/vendor/ir-mel/include/irmel/library/track/TrackChannel.h)
   virtually inherits `Channel` and brings its overload into scope with
   `using Channel::registerMetadataCallback`. The report's only getters are
   the two `uint32_t` IDs in [`ChannelCommsTestRep.h`](../native/vendor/ir-mel/include/irmel/library/irmel-types/ChannelCommsTestRep.h).
2. [`TrackChannel::channel_view`](../rust/ams-mel-ir/src/ir_track.rs) uses
   `ams_mel_ir_channel_from_track`. [`common_from_track`](../native/src/ir_track.cpp)
   builds a weak adapter for the same attachment. The common claim checks
   Attached/Enabled and holds a temporary Track request/lifetime claim. The
   metadata reservation rechecks lifecycle and consumes the per-attachment
   one-shot under the Track mutex. The provider runs unlocked; publication
   then checks that Track did not close reentrantly.
3. The C11 [`abi.h`](../native/include/ams_mel/abi.h) declares
   `ams_mel_ir_channel_comms_metadata_{open,receive,get_counters,close}`.
   [`common_channel_requests.cpp`](../native/src/common_channel_requests.cpp)
   prepares the receiver, fixed capacity and erased callback before consuming
   the one-shot; it performs the one virtual registration. If registration
   fails, it deactivates state even if the provider kept the callback. The
   other three exports use the queue in [`channel_comms_metadata.cpp`](../native/src/channel_comms_metadata.cpp).
4. [`ams-mel-sys`](../rust/ams-mel-sys/src/lib.rs) already declares the four
   functions, opaque handle, report and counter records. The
   [safe wrapper](../rust/ams-mel-ir/src/ir_comms_metadata.rs) calls native Open
   once, checks status, known Success Return and a non-null owner separately,
   and copies output values. Its private unique owner disarms before Close;
   Drop is best effort and does not replay an uncertain release. No Rust
   callback, queue, worker or parent reference is installed. The public
   [`ams-mel` exports](../rust/ams-mel/src/lib.rs) are the same types.

## Registration and error fidelity

Registration is allowed while Attached or Enabled, including Attached after a
successful standalone Disable. It is unavailable during Enabling/Disabling,
after failure or terminal Close, and for an expired weak target. Distinct views
share one attempt; distinct attachments do not, even with the same config.
Public Session Close does not invalidate a valid child. Zero capacity and a
locally closed view fail in safe Rust. Queue preparation failure and native
admission refusal do not enter the provider; a later eligible attempt can
still use the slot if it has not already been consumed.

| Condition | Rust `ErrorKind` | Diagnostic | `registration()` |
| --- | --- | --- | --- |
| Success | — | — | Stream returned only with known Success |
| Closed view | `ProviderFailed` | `open_comms_metadata on a closed channel view` | `None` |
| Zero capacity | `InvalidArgument` | `Comms metadata capacity must be positive` | `None` |
| Capacity preparation (`usize::MAX`) | `InternalError` | `ChannelCommsTestRep metadata preparation failed` | `None` |
| Expired, transient, failed, closed, or already attempted native target | `ProviderFailed` | `common metadata registration unavailable, closed or already attempted` | `None` |
| Fail, including partial installation | `ProviderFailed` | `ChannelCommsTestRep registration refused` | `Some(Fail)` |
| NotSupported | `ProviderFailed` | `ChannelCommsTestRep registration NotSupported` | `Some(NotSupported)` |
| NotImplemented / BadPointer | `ProviderFailed` | `ChannelCommsTestRep registration refused` | `Some(NotImplemented)` / `Some(BadPointer)` |
| Unknown Return (mock value 77) | `ProviderFailed` | `ChannelCommsTestRep registration refused` | `None` |
| Exception after partial installation | `ProviderException` | `provider exception during ChannelCommsTestRep registration` | `None` |
| Provider succeeds but reentrant Track Close prevents publication | `ProviderFailed` | `channel closed during ChannelCommsTestRep registration` | `Some(Success)` |

Every dispatched outcome consumes the slot. The tests count exactly one
provider entry for each outcome, including the synchronous same-thread
reentry case (a duplicate via another view is refused before dispatch).
Partial Fail and partial exception both deliver synchronously before they
return, then invoke the retained callback with inaccessible report storage
at destruction. Reentrant terminal Close similarly stops admission before
the provider tries to deliver inaccessible storage. Those callbacks return
without reading the payload. There is no automatic registration retry.

## Reports, queue and lifecycle

`CommsTestReport` owns two independent `u32` values (`command_id`,
`request_id`), preserving zero, high bits, maximum values and duplicates. No
timestamp, channel ID, inference of correlation, or other field is added.
Owned values survive receiver, Track, Session and provider retirement. Both
capacity-one and capacity-four tests check FIFO and drop-incoming, including
ring wraparound and the survival of earlier entries. Callback count includes
full-queue, inactive and null invocations; null is malformed even when full.
A non-null active full-queue event is dropped without eviction. Unlike an
inactive callback, a full active callback may read the provider report before
counting the drop. Counter snapshots do not reset; the existing C saturation
test independently checks that all three counts saturate at `UINT64_MAX`.
Receive at zero polls; a positive timeout bounds the wait, not provider work.

Attached → Enabled → Attached (standalone Disable) → Enabled → terminal Close
does not re-register, change the one-shot or discard queued reports or
counters. Closing a view does not close the receiver. Closing the receiver
does not disable or detach Track, re-arm registration, cancel a request or
guarantee callback quiescence. Neither does standalone Disable guarantee
quiescence. Terminal Track Close stops admission before eligible physical
cleanup: callbacks may still be counted, but cannot enqueue. Queued copies
drain before `StreamStopped` (or `ProviderFailed` after failed cleanup). A
deferred detach can change the drained status from stopped to failed.

## Independence, ownership and shutdown

* KeepAlive and CommsTest are held independently at the existing mock promise
  gates. The report that shares the CommsTest command/request IDs can arrive
  while **both** requests still time out. Metadata Close also leaves both
  pending. Explicitly releasing KeepAlive leaves CommsTest pending and Track
  undetached. Repeated waits on both completed observers return cached results;
  no implicit request correlation, deduplication, join or cancellation occurs.
* The Track Buffer fixture publishes across Register/Unregister and lifecycle
  calls. The original Buffer storage stays guarded across Disable, refused
  Track Close and an injected failed Unregister. Explicit reconciliation via
  Unregister restores original byte/flag access and writes. Metadata does not
  change the Buffer obligation, descriptor or owner. RUST-IR-047's two
  classifications are unchanged.
* Synchronous detach failure retains the Track owner for explicit Close
  retry; the receiver's failure stays sticky even after the retry retires
  Track. Failed standalone Disable is sticky but is not replayed: successful
  detach consumes the Track owner even though Close reports the earlier
  Disable failure. Receiver-first, Track-first, and Session-first orders are
  exercised, along with closed and expired weak views.
* Deferred success consumes the public Track owner before physical detach.
  Deferred failure consumes it but retains the provider graph with no Track
  owner available for retry. The intentional-retention subprocess observes a
  cached cleanup error, no detach/destruction/unload, and an unsatisfied
  public shutdown fence even after releasing the test pin and closing the
  observers. It exits without DSO process finalizers and runs separately from
  leak-checked cases. Neither timeout nor a completed Wait or final-owner
  notification establishes physical provider retirement. Every retirement
  scenario calls public `shutdown` successfully and checks mock unload, per
  [NATIVE-QA-003](native-qa-003-production-shutdown-quiescence.md).

## Public example and coverage

Run the [unsafe-forbidden example](../rust/ams-mel-ir/examples/track_comms_metadata.rs)
from the repository root against the independently built test mock:

```sh
AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
  cargo +1.98.1 run --manifest-path rust/Cargo.toml --locked --offline \
    -p ams-mel-ir --example track_comms_metadata -- \
    "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The mock publishes synchronously on registration; the example prints the
owned report and counters after receiver, view, Track and Session Close and
successful public shutdown. A real provider need not deliver at registration.

The [task record](coverage/changes/rust/ir/rust-ir-048.json) promotes only
`TrackChannel|ir:operation:ams::iface::irmel::Channel::registerMetadataCallback(std::function<void(Channel&,const ChannelCommsTestRep*const)>)`
from `raw_binding_only / not_established` to `complete / mock_profile`.
Track inherited 7/8 → 8/8, Track total 7/14 → 8/14, Track-specific 0/6 unchanged;
Rust IR inherited 52/56 → 53/56. Its 71 Rust sys declaration roots cover 79
distinct declarations with transitive dependencies, following
[MEL-PARALLEL-001](mel-parallel-001-abi-declaration-evidence.md). No Rust sys
whole-file checkpoint, prior task record, migration, frozen input or generated
coverage report is changed.

## Qualification ledger

Base `a6c20358736242fad7d1093eff59a6682454ea05` (tree
`3997c097defdfbd886fb5698b0406a8021a4ec44`) includes #342 and #345. The initial
open PRs #341, #343 and #344 do not overlap this operation. Native tree
`12c2d8c060aa07e7ef0460945ab570475cb63a80`, vendored IR subtree
`45f8f54b5e68d9dc1cbfcdb5c619213b68b7962d`, and Rust sys tree
`d258312041df6ff52a289e2aeebaedd18b4c26dc` are unchanged. Logs and separate
build trees are under `/tmp/rust-ir-048-qualification`. GCC/G++ 14.2.0,
Clang/Clang++ 19.1.7, Rust/Cargo/Rustdoc 1.98.1, Linux x86-64.

| Campaign | Observed result |
| --- | --- |
| Fresh unchanged base, `make check-mel-api-coverage` and Rust Track / Instrumentation / common metadata integration tests | Passed; base Track 17 parents passed and one harness entry ignored. |
| GCC and Clang Debug/Release, CMake/Ninja with `AMS_MEL_BUILD_TESTS=ON`, `ctest -j 6 --no-tests=error --output-on-failure -R "$selector"` | 330/330 selected native tests in each; includes common metadata, Track, shared requests, Disable/Buffer, and unload. |
| Pinned `cargo test --locked --offline -p ams-mel --test ir_track --test ir_instrumentation --test ir_common_comms_metadata`, four compiler/build profiles | 23 Track, 61 Instrumentation and 18 common metadata parents passed per profile (one harness entry ignored in each binary). Seven private common metadata tests also passed per profile. |
| `ir_track` binary `comms_metadata:: --skip intentionally_retained_deferred_detach`, and `--exact comms_metadata::intentionally_retained_deferred_detach`, each with a watchdog | Six parents drive 23 isolated cases (22 retirement, one intentional retention). 25 repetitions per case in **each** of the four compiler/build profiles, native ASan/UBSan facade/mock, and Rust ASan: 3,450 isolated repetitions total, 150 of them intentionally retained. |
| Clang Debug native ASan/UBSan | Leak-checked campaign **failed**: 296/297. Exact baseline exception below. Separate retention/exit-order controls: 33/33 with leak checking off. |
| Rust tests with native ASan/UBSan facade/mock; Rust ASan with GCC Release facade/mock | 91 leak-checked and 11 distinct retained/exit-order parent regressions passed per sanitizer setup across Track, Instrumentation and common metadata, in addition to the focused repetitions. |
| Public Rust `common_channel`, `ir_buffer_exports` and `shutdown` regressions | 19/19 in each compiler/build and sanitizer profile. |
| Standalone example, separate `cargo build --release --locked --offline` and `ldd` per facade | 20/20 test + 20/20 production, using the same compiled GCC Release IR mock. |
| Production Release base and candidate, `ctest -R '^production_shutdown_' --no-tests=error --output-on-failure` | 22/22 each, with test facade off and separate IR/RF mock DSOs. |
| `cargo fmt --all -- --check`, `cargo check --locked --offline --workspace --all-targets`, `cargo clippy --locked --offline --workspace --all-targets -- -D warnings`, Rustdoc `-D warnings` workspace and `-D warnings -D missing-docs` for `ams-mel-ir`/`ams-mel` | Passed. |

Native selector:

```text
^(comms_metadata_|channel_disable_(track|instrumentation)_|ir_track_|common_(track_|instrumentation_|c2_|image_|acquisition_|held|expired)|public_channel_track_|channel_buffer_registration_track_|unload_quiescence_)
```

The Clang C/C++ sanitizer flags were
`-fsanitize=address,undefined -fno-omit-frame-pointer -shared-libasan`, with
the matching Clang runtime and `UBSAN_OPTIONS=halt_on_error=1`. On both
candidate and a freshly built unchanged base, `ir_track_metadata_contract`
failed (CTest exit 8): `HotRegion.h:47:17: runtime error: load of value 4,
which is not a valid value for type 'HotRegionTypeEnum'`. This is an exact
baseline reproduction, not a sanitizer pass. Rust ASan used
`RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address` and
`--target x86_64-unknown-linux-gnu`; it did not rebuild the standard library
or instrument GCC native objects. No sanitizer suppressions were used.

The first new Rust test execution expected `Some("")` for a diagnostic-free
native status; the API correctly returns `None`. That assertion was corrected
without changing implementation, and the failed run was retained in
`first-rust.log` before rerunning the complete campaign.

### Production isolation

Fresh GCC Release production base and candidate in separate build directories
are byte-identical by `cmp` (SHA-256
`0c3b252001ef2044ddfa08cb66ed88928f5d2cd6ec3391a9e45c65633c287433`).
`nm -D --defined-only --with-symbol-versions` and `readelf -dW`/`readelf -VW`
agree on **380** versioned `AMS_MEL_0.1` exports, version definitions and SONAME
`libams_mel_c.so.0`. Sorted dynamic type/name list SHA-256:
`22f2fe6da372caf691365186a78ff0d6d3df4f30b3f6e6b7383f174716e8578b`.
There are no Ada, Python, upstream input or hosted CI policy changes.

### Coverage artifacts

Two consecutive `make generate-mel-api-coverage` runs produced ten
byte-identical files. The sorted SHA-256 file manifest is
`80fc1ae974e041bcec9464231eb3468080939a3bd9166608d989e6eff8fea4b8`;
`ledger.json` is `0e29cc24c776f87c1dc44d5e909452240bc5319913d47c1327b589ebf853c424`.
`MEL_BASE=origin/main make check-mel-api-coverage-delta` found zero regressions,
denominator, exclusion or limitation changes, and zero unverified promotions.
The only qualification change is the one promoted Track declaration above.

The PR handoff records the delivered commit, exact integration tree and
documentation manifest identity. The documentation manifest includes its
source commit, so its hash cannot be embedded in that commit itself.
