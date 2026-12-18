# RUST-IR-047 — Safe Rust Track Buffer registration and unregistration

This qualifies the existing safe `ChannelView::{register_buffer,
unregister_buffer}` for the compiled Track mock. No typed registration method,
native or mock change, ABI change, new Rust sys declaration, or change to
ownership implementation is needed. It is not a real-provider, Squall,
hardware, GPU/RDMA, frame acquisition, or ThreadSanitizer qualification.

## Operation trace

1. Pinned IR MEL `8d9224519f12b44e0b28815755c56a32a28d24a0` (upstream tree
   `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`) declares both operations in
   [`Channel.h`](../native/vendor/ir-mel/include/irmel/library/irmel-types/Channel.h).
   [`TrackChannel`](../native/vendor/ir-mel/include/irmel/library/track/TrackChannel.h)
   virtually inherits `Channel` and does not redeclare the operations. The
   upstream frame-data description does not make the Track adapter an Image
   acquisition receiver.
2. [`TrackChannel::channel_view`](../rust/ams-mel-ir/src/ir_track.rs) calls
   `ams_mel_ir_channel_from_track`. The common wrapper references the same
   attachment weakly. [`common_from_track`](../native/src/ir_track.cpp) resolves
   it for dispatch and selects exactly `Lifecycle::Attached`, the Track mutex,
   the original shared provider channel, and the attachment's own
   `application_buffers`; unlike acquisition Image, it has no pool, drain
   predicate, or range publication step.
3. [`buffer_registration`](../native/src/internal/channel_buffer_registration.hpp)
   validates Session and membership, reserves the operation under the Track
   and Buffer locks, and calls the virtual method unlocked with the original
   shared descriptor. It releases the temporary channel reference before
   clearing the in-flight reservation. The Track reconciler and
   [`ir_buffer.cpp`](../native/src/ir_buffer.cpp) guard property, byte, flag,
   and Close access; they never call upstream `Buffer::release`.
4. The C11 declarations in [`abi.h`](../native/include/ams_mel/abi.h) and
   versioned exports in [`common_channel_requests.cpp`](../native/src/common_channel_requests.cpp)
   use `ams_mel_ir_channel_register_buffer` and `ams_mel_ir_channel_unregister_buffer`.
   The dispatcher initializes the Return to `UINT32_MAX` before resolving the
   weak target. [`ams-mel-sys`](../rust/ams-mel-sys/src/lib.rs) already mirrors
   both functions, without exposing any C++ layout.
5. The [`ChannelView` methods](../rust/ams-mel-ir/src/ir_buffer/channel_operations.rs)
   borrow a live [`HostBuffer`](../rust/ams-mel-ir/src/ir_buffer.rs) and check
   the live view locally. They separate the C status, Return and diagnostic;
   successful Rust `()` requires native OK **and** a Success Return.
   [`ams-mel`](../rust/ams-mel/src/lib.rs) re-exports these same safe owner and
   error types from `ams-mel-ir`.

## Lifecycle, identity and ownership

Track opens Attached. Register and Unregister are allowed then and after
successful standalone Disable, never while Enabled, Enabling, Disabling,
Failed or Closed. A known successful registration permits explicit Enable;
Disable preserves it. Neither Buffer operation enables, disables, detaches,
acquires, checks out, or releases a Buffer. Public Session Close does not
invalidate valid outstanding child owners. Session identity is the native
Session graph, not its configuration values. Only a view of the original
attachment can unregister; another view of that attachment is equivalent,
but another Track or another family is not. A live weak view does not pin
Track or the provider.

If a dispatched Register or Unregister fails, retain both owners and retry
**Unregister**, explicitly, on the original Attached channel. This obligation
exists even if the provider kept no additional reference. There is no implicit
retry. A successful logical Unregister prevents another Unregister, but does
not prove physical release. If an extra reference remains, the obligation
still blocks Track Enable/Close and Buffer access/Close. After provider release,
the next eligible Buffer access or Buffer Close reconciles the association
without another provider Unregister. A blocked Close does not consume either
public owner. Failed Enable or sticky Disable can leave registration
irreconcilable; Drop only attempts ordinary Close. A native Buffer can then
retain storage, Track, Session and provider for process lifetime. No forced
release, callback quiescence, or recovery via a different attachment is implied.

KeepAlive and CommsTest admission is separate. They can be pending across
Buffer changes and continue to defer physical detach after reconciled Track
Close. Wait or closing an observer is not a join or cancellation. Existing
standalone Disable regressions exercise Close retry after synchronous detach
failure and the non-retryable late failure after a consumed deferred Close.
The new tests exercise successful deferred detach after reconciliation and
same-thread reservation/transient refusal with disjoint Rust owners. The mock
failure selectors for Track detach and Buffer registration are separate;
the existing detach-failure regressions are not claimed as a combined fault.

## Error matrix

For **both** operations, `B` below is the exact diagnostic
`Buffer registration unavailable or ownership unresolved`. Entry counts are
asserted independently of the status or Return. Success exposes `()` rather
than the raw status and Return.

| Condition | Rust kind | Native status | Provider Return | Diagnostic | Provider entries |
| --- | --- | --- | --- | --- | --- |
| Success | — | OK (0) | Success (0) | — | 1 |
| Fail (including fail without extra reference) | `ProviderFailed` | 11 | 2 | B | 1 |
| NotSupported | `ProviderFailed` | 11 | 3 | B | 1 |
| NotImplemented | `ProviderFailed` | 11 | 4 | B | 1 |
| BadPointer | `ProviderFailed` | 11 | 1 | B | 1 |
| Unknown | `ProviderFailed` | 11 | 77 | B | 1 |
| Provider exception | `ProviderException` | 6 | None | B | 1 |
| Wrong Session or attachment, lifecycle, duplicate/conflict, expired target | `ProviderFailed` | 11 | None | B | 0 |
| Closed Buffer | `ProviderFailed` | None | None | `host Buffer is closed` | 0 |
| Closed view | `ProviderFailed` | None | None | `register_buffer on a closed channel view` or `unregister_buffer on a closed channel view` | 0 |

Protected Buffer operations report `standalone Buffer operation refused`.
Track Close blocked by an outstanding obligation reports `Track Buffer
registrations outstanding`; blocked Enable reports `Track Buffer ownership
unresolved`. The safe tests verify the original bytes, Buffer properties,
and ordered flags after reconciliation, plus restored write and flag mutation.
The mock verifies the provider descriptor's original live object, backing
address, length 16 and signed context −20; its Buffer `release()` aborts if
called. Registration is not a DMA or hardware test.

## Coverage and public example

Only the two Rust inherited exposures `TrackChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
and `TrackChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`
advance from `raw_binding_only / not_established` to `complete / mock_profile`.
Track inherited is 5/8 → 7/8, Track total 5/14 → 7/14, Track-specific unchanged
at 0/6, and Rust IR inherited 50/56 → 52/56. No Track metadata, communications
callback or Track-specific call is promoted. The declaration-level sys
checkpoints follow MEL-PARALLEL-001; frozen inputs, both migrations, and prior
records are unchanged. Reports are generated, not committed.

The [standalone example](../rust/ams-mel-ir/examples/track_buffer_registration.rs)
forbids unsafe code. With a separately built mock, run from the repository root:

```sh
mock="$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
lib="$PWD/native/build-tests/lib"  # Or use "$PWD/native/build/lib" after make native.
AMS_MEL_NATIVE_LIB_DIR="$lib" LD_LIBRARY_PATH="$lib" \
  cargo run --locked --offline --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example track_buffer_registration -- "$mock"
```

The [Track test module](../rust/ams-mel/tests/ir_track/buffer_registration.rs)
uses six parent tests and 26 isolated scenarios (22 ordinary, 4 intentionally
retained). In the retained scenarios, either Enable failed or standalone
Disable failed with a registration, logical Unregister left a mock reference
never released, or the caller abandoned a failed Register still retained by
the mock. All four leave the registered Buffer storage and Track/Session/DSO
graph resident (the spare Buffer is destroyed). They assert shutdown Timeout,
no detach/unload, and exit the child without running DSO finalizers. They are
not leak-clean or successful retirement tests.

## Qualification ledger

Fetched base and PR #342 merge: `51e8755f77025d5df3a5e64789675ec39d24e7ae`,
tree `87d2e78aefeee32521302c0b90b8361d05568aae`. Native tree
`12c2d8c060aa07e7ef0460945ab570475cb63a80`, including vendor tree
`47a16b10c1382f84814d63549f1d082c852d1c79`. The final candidate, integration
commit and tree identities are recorded in the delivery PR; this committed
file cannot record the SHA of the commit containing itself. The initial
open PRs #341 and #343 had no overlapping Rust paths. The subsequently
opened #344 proposes separate StackedImage work and would change shared
native/Rust sys inputs if merged; it is not included in this base.

Local logs and manifests: `/tmp/rust-ir-047.xmQIuG`. Toolchains: GCC/G++
14.2.0, Clang/Clang++ 19.1.7 and Rust/Cargo/Rustdoc 1.98.1 on Linux x86-64.
Each native build used a separate `cmake -G Ninja -S native -B "$b"`
tree with `AMS_MEL_BUILD_TESTS=ON` and explicit compiler and build type.
The Rust tests selected that tree's facade and provider using
`AMS_MEL_NATIVE_LIB_DIR` and `AMS_MEL_TEST_PROVIDER_DIR` and an isolated
`CARGO_TARGET_DIR`. Release native profiles also used Cargo `--release`.

| Command or profile | Result |
| --- | --- |
| `ctest --test-dir "$b" -j8 -R "$selector" --no-tests=error --output-on-failure` | GCC Debug, GCC Release, Clang Debug and Clang Release: **137/137 each**. All selected Track, common Channel, Buffer and Track standalone Disable regressions ran. Exact selection: `native.names`. |
| `cargo test --manifest-path rust/Cargo.toml --locked --offline -p ams-mel --test ir_track --test common_channel --test ir_buffer_exports --test shutdown` | **36 passed, 1 ignored child entry** in each of the four profiles; 17 Track parents (six new). |
| `timeout 60 "$track_test_binary" buffer_registration::`, GCC Release | **25/25 rounds**, **150 parent invocations**, **650 isolated scenario executions**. The 100 intentionally retained child executions are not retirement tests. |
| Native ASan/UBSan, Clang Debug | **117/118** leak-checked; 19/19 intentional-retention or exit-order controls separately without leak checking (`native-retained.names`). The sole failure was `ir_track_metadata_contract`, not a Buffer case; see below. |
| Focused Rust against the native ASan/UBSan facade and mock | **22/22** leak-checked child scenarios (five parents); **4/4** intentionally retained children (one parent) with leak checking off, with the matching native runtime preloaded for the test executable. |
| Rust ASan, GCC Release facade/mock | **14 passed** with leak detection and one ignored harness entry; three intentionally retained parent tests passed separately without leak checking. Rust ASan instrumented the test and workspace Rust code, not the Rust standard library or GCC native libraries. |
| Standalone example compiled with `cargo build --release --offline --locked -p ams-mel-ir --example track_buffer_registration` | **20/20 test facade and 20/20 production facade**, with `ldd` confirming each facade and the same compiled GCC Release mock. Example calls the public shutdown fence. |
| Cargo formatting, `check --workspace --all-targets`, `clippy --workspace --all-targets -- -D warnings`, and `RUSTDOCFLAGS='-D warnings -D missing-docs' cargo doc --no-deps -p ams-mel-ir -p ams-mel` | Passed. All except formatter used `--locked --offline`. |
| `ctest --test-dir "$b" --no-tests=error -R '^production_shutdown_' --output-on-failure` | **22/22** on each fresh production Release build, with an independently built compiled mock. |

The native sanitizer flags were
`-fsanitize=address,undefined -fno-omit-frame-pointer -shared-libasan` for C
and C++, with the matching Clang runtime on `LD_LIBRARY_PATH` and
`UBSAN_OPTIONS=halt_on_error=1`. `ir_track_metadata_contract` loads enum value
4 outside `HotRegionTypeEnum` at pinned `HotRegion.h:47:17`. The same test,
freshly rebuilt from unchanged main in `baseline-san`, failed the same way
(CTest exit 8 on both trees). This is an unresolved baseline sanitizer failure
in a Track metadata regression. It was neither suppressed nor counted as a
sanitizer pass. Rust ASan used `RUSTC_BOOTSTRAP=1`,
`RUSTFLAGS=-Zsanitizer=address` and `--target x86_64-unknown-linux-gnu`. All
sanitizer runs kept their retained controls separate; no suppressions were used.

### Production isolation

Fresh GCC Release main and candidate builds used `AMS_MEL_BUILD_TESTS=OFF`
and `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, in separate build directories.
`cmp` found the shared libraries byte-identical; `nm -D --defined-only
--with-symbol-versions` and `readelf -dW`/`readelf -VW` agreed on the 380
versioned `AMS_MEL_0.1` exports, the version definitions and SONAME
`libams_mel_c.so.0`. Library SHA-256:
`0c3b252001ef2044ddfa08cb66ed88928f5d2cd6ec3391a9e45c65633c287433`.
Sorted dynamic type/name list SHA-256:
`22f2fe6da372caf691365186a78ff0d6d3df4f30b3f6e6b7383f174716e8578b`.
No task delta to native, C ABI, Rust sys, upstream, Ada, Python, or hosted CI
policy. The 75 sys root checkpoints cover 83 distinct declarations including
transitive dependencies; no Rust sys whole-file checkpoint was submitted.
