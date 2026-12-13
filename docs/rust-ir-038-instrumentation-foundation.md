# RUST-IR-038 — Safe Rust Instrumentation foundation

## Operation inventory

The pinned IR MEL revision is `8d9224519f12b44e0b28815755c56a32a28d24a0`.
`InstrumentationChannel` virtually inherits `Channel`. Its two declared
consumer operations and all eight inherited operations are listed below.
Construction, discovery, attachment, view creation, Wait and Close are
supporting lifecycle operations, not additional upstream virtual operations.

| Interface | Pinned consumer operation | Safe Rust qualification |
| --- | --- | --- |
| InstrumentationChannel | `send(InstrumentationLevelCmd)` | RUST-IR-039; not exposed |
| InstrumentationChannel | `registerMetadataCallback(InstrumentationReport)` | RUST-IR-040; not exposed |
| Channel | `enable()` | RUST-IR-038, `InstrumentationChannel::enable` |
| Channel | `getCapabilities()` | RUST-IR-038, typed and common-view snapshots |
| Channel | `sendKeepAliveRep()` | RUST-IR-038, `ChannelView::send_keepalive` |
| Channel | `send(ChannelCommsTestReq)` | RUST-IR-038, `ChannelView::submit_comms_test` |
| Channel | `disable()` | RUST-IR-041; existing `ChannelView::disable` is reachable |
| Channel | `registerMetadataCallback(ChannelCommsTestRep)` | RUST-IR-042; existing `ChannelView::open_comms_metadata` is reachable |
| Channel | `registerBuffer` | RUST-IR-043; existing `ChannelView::register_buffer` is reachable |
| Channel | `unregisterBuffer` | RUST-IR-043; existing `ChannelView::unregister_buffer` is reachable |

Explicitly qualified: **0/2 Instrumentation-specific, 4/8 inherited, 4/10
total**. The Close/Buffer obligation regression is not a full Buffer lifecycle
qualification. No generic method is duplicated or gated by a Rust-only family
policy. Track still has no safe Rust typed owner. Ada's coverage inventory is
unchanged.

## API and lifecycle

`InstrumentationConfig::new(UciId, UciId, ComponentLocation)` stores complete
owned values, including both UUIDs and labels, all offsets, and both foreign-key
strings. It is provider-free and reusable. `Session::open_instrumentation_channel`
borrows the configuration and sets the Instrumentation discriminator only for the
native call. `ams_mel_ir` and `ams_mel` expose the same types. No raw handles escape.

Open publishes only an Attached owner. It does not enable the channel, submit a
request, register a callback or register a Buffer. Discovery is useful for
selection but not required: native attach checks the concrete C++ type and the
attached channel's advertised capability, not Control's advertisement. Null
attachment is `FactoryFailed`; an incompatible attachment successfully rolled
back is `InitializationFailed`; unsuccessful rollback is `ProviderFailed` with
the native retained-graph diagnostic. A provider exception is `ProviderException`.
The output starts null; success without a handle is a protocol error. A failed or
malformed call publishing an owner gets one best-effort cleanup without replacing
the primary error.

Enable is explicit and idempotent within an enabled cycle. Failure is sticky;
repeated Enable does not retry the provider. Capabilities are available in
Attached and Enabled without changing the lifecycle. The shared snapshot helper
copies the entire capability, including UUID labels, strings, numeric fields and
nested collections. Snapshots outlive the typed owner, views, Session and provider.

The typed owner is unique and neither `Clone`, `Copy`, `Send` nor `Sync`.
`channel_view()` creates a weak wrapper around the original attachment; it does
not attach again, retain the provider or need to be closed before the typed owner.
An expired open view reports a native error; an explicitly closed view rejects
operations locally. A typed child can outlive public Session Close.

Close reports consumption independently from its error status. A documented
`ProviderFailed` response with a well-formed diagnostic and the same handle can
retain the owner for retry: outstanding Buffers leave it usable; synchronous
failed detach leaves it Close-only. A consumed error (e.g. Disable failure with
successful detach) or any uncertain/contradictory output disarms the owner.
Drop makes one best-effort non-panicking call for a remaining owner and does not
force reclamation. Native code owns Disable, detach and all deferred obligations.

The two common requests use separate observers and cached results. Zero-timeout
Wait polls; observer Close and parent Close never cancel. Native requests can
hold the channel, Session and provider after every public strong owner has
closed. The tests explicitly separate future results, final-owner notifications,
loader release and actual worker retirement, using the process-wide shutdown
fence after all strong owners close. Separate deferred-detach and failed
attachment-rollback subprocesses check that shutdown cannot succeed when the
native graph is intentionally retained.

## Runnable mock-only example

From the repository root, after `make test-native`:

```sh
AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
  cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example instrumentation_foundation -- \
  "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The safe example uses the existing `instr-ada-common` fixture, which advertises
Instrumentation and validates all three outbound IDs. It discovers, attaches,
gets typed and weak capabilities, enables, checks independent KeepAlive and
CommsTest completions, closes all owners, uses the saved values and fences
shutdown. The integration suite runs the example's workflow in a fresh process;
the standalone binary is also checked against both facades. No call submits an
Instrumentation level command or registers Instrumentation metadata.

## Provenance and qualification

PR #307's merge `b89a351580652527d7c41cec28ee4a9a44f9ded6` (tree
`e5d9f3ac57fd7e7d7af1c2fb574fce6898b80343`) is an ancestor of the isolated
branch base `406f7db7c85e7b25cf27b66242199346c355c3cd` (tree
`a6bff7fad6e3ce1b2705887363c23eef9205d30a`). The intervening Python and Image
Buffer merges had no safe Rust Instrumentation implementation. Base
[Bootstrap](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49139851625)
and [API Documentation](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49139851652)
passed. Exact delivery HEAD, integration and independent review status are
recorded on the PR, not as a self-referential digest in this file.

Base native tree `dc8da9458781ee4b77216a23523033af13c4b857`; candidate native tree
`d575a373a13e6751fd8ef20d1e6cc11a60398de6`; IR vendor subtree (unchanged)
`45f8f54b5e68d9dc1cbfcdb5c619213b68b7962d`. Native source changed since #307, so
artifacts were built from the new base. This task changes only the test mock on
the native side: extend the existing rejection gate to select KeepAlive and
CommsTest (legacy Mode behavior unchanged), and combine existing wrong-type and
detach-failure controls for Open rollback. Facade source, vendor, C ABI and raw
Rust bindings are unchanged. The existing C11/Rust layout
probe and the declarations in `abi.h` and `ams-mel-sys` cover the record and
handle signatures. Production has **363** `AMS_MEL_0.1` versioned exports,
including `ams_mel_shutdown`, no test exports and SONAME `libams_mel_c.so.0`.
The sorted versioned export list (`nm -D --defined-only`, `@@AMS_MEL_0.1`
suffix retained) is byte-identical to the NATIVE-QA-003 baseline and hashes to
`a16c8e9546895651fc06d9238a2b7be7ad07204991b27a509bc0340220170280`.

| Native build (CMake/Ninja) | Facade SHA-256 | IR mock SHA-256 |
| --- | --- | --- |
| GCC 14.2 Release, tests on | `c65c63947556b4a7b74050c04857b3dbadc02d8c687b0d90c718c9cafeeec086` | `711c699376dde18b8e61af5b5d5cdc20beb5a0510ef1fad811b5d673c9bff428` |
| GCC 14.2 Release, tests off | `0d186dd848591ea663114ed796884a61f7e4ae0e637d8d86d8d2373da429e370` | Uses the separate Release IR mock |
| Clang 19.1.7 Debug, ASan/UBSan, tests on | `96228c40f794de13b4283ec68ff4e1168abf65649fb77ccfcdbaf425b448ae3e` | `a13702b7dbf203a467c7dd33363fc89ad9459594650fd32ee7e4f7a4d475035f` |

Artifact configurations, all provider hashes, `ldd` output and raw logs/exit
files were captured under `/tmp/rust-ir-038`. Cargo used Rust `1.98.1`,
`--manifest-path rust/Cargo.toml`, and `--locked` where supported. Workspace and
Python tests selected the complete Release provider directory (IR/RF mock and
both missing-symbol fixtures) with command-scoped overrides.

| Gate | Result |
| --- | --- |
| Release `ctest -R 'instrumentation\|common_channel\|unload_quiescence'` | 124/124 passed; `admission_provider_rejection` also passed separately. |
| `cargo test --workspace` | 1,064 passed, 18 ignored (including subprocess entry points); includes common request and ownership regressions. |
| `cargo check --workspace --all-targets`; `cargo clippy --workspace --all-targets -- -D warnings`; `cargo fmt --all -- --check`; `RUSTDOCFLAGS='-D warnings' cargo doc --workspace --no-deps` | Passed. |
| `cargo test -p ams-mel-ir --doc ir_instrumentation` | Four ownership compile-fail tests passed. |
| `cargo run -p ams-mel-ir --example instrumentation_foundation` | Passed with both test and production facades; `ldd` confirmed the distinct linked libraries. |
| Focused Clang ASan/UBSan native | Same 124 cases passed with leak detection off (retention controls included); 8 public Instrumentation cases and the standalone Rust example against the instrumented facade/mock passed with leak detection on. |
| Focused Rust ASan with the Release facade | All four non-retention integration groups with leak detection on; two intentional retention subprocesses separately with leak detection off. |
| Bounded deterministic repetitions | 20 executions of the focused Rust integration binary. Held work uses promise release gates, not elapsed time. |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel` | 1,195 tests passed; compileall passed. |
| `env -u AMS_MEL_TEST_PROVIDER_DIR -u AMS_MEL_NATIVE_LIB -u AMS_MEL_NATIVE_LIB_DIR -u PYTHONPATH make check` | Passed: build-tree isolation, 1,342 native cases, Ada check/contracts and final newlines. |
| `make test-policy`; `make check-ir-api-coverage`; `make check-ada-docs-changed` | Passed; no Ada declaration or evidence changes. |

Preliminary Rust runs exposed test compilation issues and incorrect expected
diagnostic, metadata order and notification-probe conventions; the passing
runs use the existing contracts. The first Clang attempt had an unresolved
C executable UBSan C++ runtime link, and the first test run after relinking had
the wrong runtime search directory. Both original logs are preserved; passing
tests used `-shared-libsan` and the installed Clang `lib/linux` runtime path.

## Limits and roadmap

This is mock-only qualification, not real provider, Squall or hardware
evidence. The existing Instrumentation capability fixture does not set every
scalar to an extreme; the full fixture payload, its 32-bit layout sizes and
nested values are compared. The unchanged shared converter tests additionally
cover a `u32::MAX` dimension and a high-bit band index. These focused sanitizer
selections are not full sanitizer
qualification. Previously documented Python KeepAlive/CameraProtect lifetime,
Ada `bad_function_call`/calibration admission and C2 completion/retirement
findings remain open (see [RUST-IR-036](rust-ir-036-scheduling-buffer-registration.md#initial-qualification-results)).
The planned next slices are level command, Instrumentation report metadata,
standalone Disable, inherited communications metadata, then Buffer lifecycle.
