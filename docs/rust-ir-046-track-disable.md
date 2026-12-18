# RUST-IR-046 — Safe Rust Track standalone Disable

## Scope and operation trace

This qualifies the existing `ChannelView::disable()` and
`ChannelOperationError` on the weak view of a `TrackChannel`. There is no
typed Disable, native behavior or ABI change, new sys declaration, Track
command or metadata API, or change to public ownership or thread safety.

1. At pinned IR MEL revision `8d9224519f12b44e0b28815755c56a32a28d24a0`,
   `Channel` declares virtual `Return disable()`, inherited by `TrackChannel`.
2. `Session::open_track_channel` attaches; `TrackChannel::channel_view` wraps
   `ams_mel_ir_channel_from_track`. The Rust view checks for local closure;
   `channel_operation` calls `ams_mel_ir_channel_disable`, preserving its
   status, raw Return (unless the ABI publishes the `UINT32_MAX` sentinel),
   and diagnostic separately.
3. The common export resolves the weak native target and dispatches through
   `common_from_track` to `disable_attached`. Attached is a successful no-op.
   Enabled takes a claim and consumes this cycle's Disable attempt under the
   lifecycle lock. The provider call runs outside that lock. Success returns
   to Attached; refusal or exception leaves a sticky failure. Terminal Close
   wins lifecycle publication. The claim is released before returning.

Duplicate Enable or Disable does no provider work. Explicit re-enable starts
a new cycle without reattachment. Typed and weak-view capability snapshots
remain available while Attached and Enabled. Closing a weak view does not
close Track. Public Session Close does not invalidate a live Track owner;
weak views do not keep that owner or its provider alive. Existing native
same-thread hooks exercise refusal through a second weak view during Enabling
and Disabling, without aliasing the in-flight Rust borrow.

## Errors and cleanup

| Condition | Rust kind | Native status | Provider Return | Diagnostic |
| --- | --- | --- | --- | --- |
| Provider Fail, NotSupported, NotImplemented, BadPointer, unknown | `ProviderFailed` | `11` | `2`, `3`, `4`, `1`, `77`, respectively | `Track disable failed or channel is ineligible` |
| Provider throws before or after its effect | `ProviderException` | `6` | None | `provider exception during Track disable` |
| Failed, transient, or logically closed with native state still alive | `ProviderFailed` | `11` | None | `Track disable failed or channel is ineligible` |
| Expired weak target | `ProviderFailed` | `11` | None | `channel is expired, ineligible, or standalone Disable is unsupported` |
| Locally closed view | `ProviderFailed` | None | None | `disable on a closed channel view` |

A failed standalone attempt is not retried by Enable, Disable, Close or Drop.
Close reports `Track disable failed` while consuming the owner if it can
detach. A synchronous detach failure instead reports `Track detach failed;
provider state retained` with the original owner still open for an explicit
Close retry. The retry detaches without replaying standalone Disable; any
prior Disable failure remains sticky. The separate `close-retry` control
exercises an obligation from a failed Disable **inside** the first Close
followed by failed detach. Only that existing path retries the provider
Disable on the next Close. Failed Enable still owes a terminal Disable.

Pending requests can defer physical cleanup after Close consumes the public
owner. A late detach failure is not retryable via a consumed owner. The held
request reports and caches `deferred Track cleanup failed`; retained provider
references prevent the shutdown fence from succeeding. A separate sticky
case detaches successfully when its last request retires but still reports
the sticky failure to the request observer. These outcomes do not establish
callback quiescence.

The held KeepAlive and CommsTest futures stay pending after Disable, are
released individually via the existing mock gates, and retain separate cached
results across view and owner Close. Disable does not unregister an application
Buffer or restore access to its storage. Explicit reconciliation, including
the existing failed-unregister retry, must complete before the outstanding
registration stops blocking Track Close. The mock checks Buffer identity and
the test checks unchanged bytes after reconciliation.

## Coverage and boundaries

Only `TrackChannel|ir:operation:ams::iface::irmel::Channel::disable()` moves
from Rust `raw_binding_only` to `complete` / `mock_profile`. Track-specific
operations stay 0/6; inherited Track goes 4/8 → 5/8 and combined Track goes
4/14 → 5/14. Rust IR inherited coverage goes 49/56 → 50/56. The task record
uses declaration-level Rust sys evidence with the transitive declaration
fingerprints required by MEL-PARALLEL-001. The pinned Rust and Python
migration artifacts and earlier records are unchanged. Reports are generated,
not committed. Native metadata cases remain regression coverage only, not
safe Rust Track metadata qualification. No real provider, Squall, hardware,
or ThreadSanitizer qualification is claimed.

## Qualification

Reference base: PR #332 merge `2fc3ac69f689487bdc2f69b3ae1bd24bf33d768a`,
tree `26532b7979b7076a40d39187d7d2ee0d90c4800f`. Fresh output and logs:
`/tmp/rust-ir-046.pz7dpJ`. GCC/G++ 14.2.0, Clang/Clang++ 19.1.7,
and Rust/Cargo/Rustdoc 1.98.1 on Linux x86-64.

### Focused results

| Profile / command | Result |
| --- | --- |
| `cmake -G Ninja -S native -B "$b" -DCMAKE_BUILD_TYPE=<Debug or Release> -DAMS_MEL_BUILD_TESTS=ON`; `ctest --test-dir "$b" -j8 -R "$selector" --no-tests=error --output-on-failure` | GCC Debug/Release and Clang Debug/Release: **124/124 each**. Includes all Track standalone Disable cases, including the compiled Track metadata regressions. |
| Same selection, Clang Debug with `-fsanitize=address,undefined -fno-omit-frame-pointer -shared-libasan` in both C and C++ flags, runtime directory from `clang-19 -print-file-name=libclang_rt.asan-x86_64.so`, `UBSAN_OPTIONS=halt_on_error=1` | **112/112** with `ASAN_OPTIONS=detect_leaks=1`; the remaining **12/12** retention and process-exit controls ran separately with `detect_leaks=0` (exact subset in `retained.names`). No sanitizer suppression or omitted case. |
| `cargo +1.98.1 test --offline --locked -p ams-mel --test ir_track` and `-p ams-mel-ir --lib ir_track` | **11 passed**, one ignored harness entry, and **2 private tests passed**. The six new parent tests drive 23 subprocess scenarios. The public suite also passed against GCC Release and Clang Debug/Release. |
| `cargo +1.98.1 test --offline --locked -p ams-mel --test ir_track standalone_disable` repeated 25 times | **150 parent tests passed**, 575 isolated scenario executions. |
| Rust ASan: same Track Cargo tests with `RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address --target x86_64-unknown-linux-gnu`, isolated Cargo target and GCC Release test facade/mock | With `detect_leaks=1`: **2 private**, **9 public passed**, one ignored harness entry. Two intentionally retained parents passed separately with `detect_leaks=0`. The Rust standard library and GCC native binaries were not rebuilt with Rust ASan. |
| `cargo +1.98.1 build --offline --locked -p ams-mel-ir --example track_disable`; `LD_LIBRARY_PATH="$lib" timeout 25 "$example" "$mock"` | **20/20** against each of the test and production facades, with `ldd` confirming selection. The example forbids unsafe code and uses the public shutdown fence. |
| `ctest --test-dir "$production" --no-tests=error --output-on-failure -R '^production_shutdown_'` | **21/21**; GCC Release, tests off, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, with independently built test mock DSOs. |
| Fresh GCC Release production ELF comparison against base | Same 380 exports plus version node, same version definitions and `libams_mel_c.so.0` SONAME. Sorted `nm -D --defined-only` type/name SHA-256 `22f2fe6da372caf691365186a78ff0d6d3df4f30b3f6e6b7383f174716e8578b`. |
| Cargo workspace `fmt --all -- --check`, `check --workspace --all-targets`, `clippy --workspace --all-targets -- -D warnings`, and `RUSTDOCFLAGS='-D warnings -D missing-docs' cargo doc --no-deps -p ams-mel-ir -p ams-mel` | All passed with pinned Rust; the latter three use `--locked --offline`. |

Focused CTest selector:

```text
^(channel_disable_track_|ir_track_foundation|common_(track_|c2_|image_|acquisition_|held|expired)|public_channel_track_|comms_metadata_track_|channel_buffer_registration_track_|unload_quiescence_)
```

The initial Rust compile caught a consumed Session inside the loop; the
test now takes it once. The first execution reused the foundation's exact
capability fixture (which lacks the cycles fixture's additional metadata
capability); the lifecycle test now compares both views against the owned
cycles snapshot and checks the Track family explicitly. The first Clippy
run flagged a needless borrow, since removed. The first evidence check
rejected the parent-only regression path; the final record points to the
module with the actual Disable and view-creation calls. No existing
assertions or gates were changed.
