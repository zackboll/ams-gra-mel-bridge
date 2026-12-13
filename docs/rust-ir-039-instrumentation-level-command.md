# RUST-IR-039 — Safe Rust Instrumentation level command

## Operation coverage

`InstrumentationChannel::submit_level` exposes the pinned IR MEL
`InstrumentationChannel::send(InstrumentationLevelCmd)` overload returning
`RequestFor<InstrumentationReport>`. The safe API types are identical re-exports
through `ams_mel_ir` and `ams_mel`.

| Interface | Explicitly qualified | Not qualified here |
| --- | --- | --- |
| InstrumentationChannel | `send(InstrumentationLevelCmd)` | `registerMetadataCallback(InstrumentationReport)` (not exposed in safe Rust) |
| Channel (inherited) | `enable`, `getCapabilities`, `sendKeepAliveRep`, `send(ChannelCommsTestReq)` (RUST-IR-038) | `disable`, `registerMetadataCallback(ChannelCommsTestRep)`, `registerBuffer`, `unregisterBuffer` (generic `ChannelView` APIs are already reachable) |

**1/2 Instrumentation-specific, 4/8 inherited, 5/10 total.** Attach, Wait,
Close and shutdown are supporting lifecycle operations, not extra upstream
virtual operations. Native, vendor, sys ABI and Ada coverage are unchanged.

## Owned values and terminal outcome

| Value | Upstream getter | Rust field | Representation |
| --- | --- | --- | --- |
| `InstrumentationLevelCommand` | `getCommandID()` | `command_id` | `u32`, all bits |
| | `getInstrumentationPriority()` | `priority` | `InstrumentationPriority` |
| `InstrumentationReport` | `getCommandID()` | `command_id` | `u32`, independent of the submitted ID |
| | `getSize()` | `size` | `u32`, opaque, unspecified units |
| | `getTimestamp()` | `timestamp_ns` | `i64` nanoseconds, no epoch inferred |
| | `getInstrumentationPriority()` | `priority` | `InstrumentationPriority` |

`InstrumentationPriority` has exactly `Normal = 0` and `Debug = 1`, using
the existing native constants. There is no sentinel. The single checked report
conversion rejects unknown priorities and can also serve the future metadata
receiver. No identification, ordering or uniqueness constraint is inferred.
`size` is not a byte count and no payload is allocated from it. The timestamp
is not converted to `SystemTime`.

An OK result requires an empty terminated diagnostic, no MEL error code, and
a complete valid report. An explicit MEL `ErrorOr` rejection is
`Ok(InstrumentationResult::Rejected { code, description })`, not a bridge
exception. All known Common MEL codes use the existing `MelErrorCode`;
an unknown code at the Rust boundary fails closed. An unknown upstream code,
null upstream report or unsupported upstream priority classified by the adapter
as `ProviderFailed` remains `ProviderFailed`. Provider exceptions, timeouts,
internal errors, and deferred cleanup failures also retain their native category.

Wait uses the native cache. The entire finite `u32` millisecond domain is
supported; zero polls and does not cancel. An oversized terminal diagnostic
gets one fallible exact-size allocation and one zero-timeout cached re-read.
The status, required capacity, all four logical report fields, and error code
must agree across reads. Padding is not compared. An oversized success
diagnostic is invalid and is not retried. The existing adapter supplies UTF-8
without embedded NUL and substitutes a native diagnostic for invalid upstream
rejection text. Rust preserves the complete valid description, not the bytes
of an invalid upstream string. The compiled rejection fixture crosses the
512-byte boundary in the euro sign and returns all 613 bytes (614 with NUL).

## ABI, admission and ownership

The wrapper calls `ams_mel_ir_instrumentation_submit_level`,
`ams_mel_ir_instrumentation_request_wait` and
`ams_mel_ir_instrumentation_request_close`. It uses the existing command,
report and result v1 C layouts and opaque Instrumentation request owner, mirrored
by `AmsMelIrInstrumentationLevelCommandV1`, `AmsMelIrInstrumentationReportV1`,
`AmsMelIrInstrumentationResultV1` and `AmsMelIrInstrumentationRequest`. The
existing C11 and Rust ABI probes check the records, handle and signatures.

Submit requires a live unique channel and native Enabled state. It does not
enable or retry. The whole command is laid out before the call; a guarded null
slot publishes only a valid success with a nonnull owner. Unexpected publication
on failure gets one best-effort release without replacing the primary error.
Native admission is shared per Session, including KeepAlive and CommsTest.
Refused work does not enter the provider. Permits recover at the native
final-owner boundary, not necessarily at cached Wait or observer Close. An
error after provider entry does not establish that work was not dispatched.
Native post-send allocation and worker-launch tests cover retained graphs.

`InstrumentationRequest` is neither `Send`, `Sync`, `Clone` nor `Copy` and
borrows no parent, command or provider report. Consuming Close disarms before
its one release attempt. A failed release or a contradictory success is not
retried from Drop. Drop of a live observer does one non-panicking best-effort
release. Neither action, timeout, nor public parent Close cancels the work.
The native claim can defer physical detach; a retained failure graph stays
protected. There is no Rust completion worker, callback registration or
synthetic callback delivery. Existing native and Ada tests cover independent
Instrumentation future and metadata mechanisms.

Provider future completion, a cached result, final-owner notification,
release of the provider loader reference, and actual completion-worker
retirement are separate boundaries. The subprocess tests independently gate
provider futures and observe final-owner notification. They use the public
shutdown fence only after the final provider-backed operation and after
releasing all applicable owners and test pins. The production NATIVE-QA-003
probe holds actual worker retirement independently. Explicitly retained graphs
must not be reported as successfully shut down.

## Runnable mock-only example

From the repository root after `make test-native`:

```sh
AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
LD_LIBRARY_PATH="$PWD/native/build-tests/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
  cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example instrumentation_level -- "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The example uses only safe APIs. The `instr-rich` fixture checks Debug and ID
`0xe1234567`. The owned result, readable after all owners close, is ID
`0xf1234567`, opaque size `0x89abcdef`, timestamp `-8765432109` ns and Debug.
The example verifies cached Wait and completes shutdown. It is also run in an
isolated Rust integration subprocess. No instrumentation data is acquired.

## Qualification and provenance

Base: `dbff5ce21027fc71b6469e4da5be7cb173064a9f`, tree
`a1dd0c9271a9154c46438a30712cd0a59f8e92cd`, native subtree
`d575a373a13e6751fd8ef20d1e6cc11a60398de6`. PR #310 merged at
`5c52eb30784c40b0c67b37bf162241b4106a5ecc`; the intervening PR #309 changed
only Python/documentation. The pinned IR MEL revision is
`8d9224519f12b44e0b28815755c56a32a28d24a0`.

Reused RUST-IR-038 native builds with identical native inputs and verified
hashes. The complete Release provider set includes both mocks and both
missing-symbol fixtures. The local manifest with hashes of all tested
facades/providers and the individual logs/exit files are in `/tmp/rust-ir-039`.

| Artifact | SHA-256 |
| --- | --- |
| GCC 14.2 Release test facade | `c65c63947556b4a7b74050c04857b3dbadc02d8c687b0d90c718c9cafeeec086` |
| GCC 14.2 Release production facade | `0d186dd848591ea663114ed796884a61f7e4ae0e637d8d86d8d2373da429e370` |
| GCC 14.2 Release IR mock | `711c699376dde18b8e61af5b5d5cdc20beb5a0510ef1fad811b5d673c9bff428` |
| Clang 19.1.7 ASan/UBSan facade | `96228c40f794de13b4283ec68ff4e1168abf65649fb77ccfcdbaf425b448ae3e` |
| Clang 19.1.7 ASan/UBSan IR mock | `a13702b7dbf203a467c7dd33363fc89ad9459594650fd32ee7e4f7a4d475035f` |

Production has the same 363 `AMS_MEL_0.1` symbols, no test exports, and SONAME
`libams_mel_c.so.0`. The sorted versioned export inventory hashes to
`a16c8e9546895651fc06d9238a2b7be7ad07204991b27a509bc0340220170280`.

| Local gate | Observed result |
| --- | --- |
| `cargo test -p ams-mel-ir --lib ir_instrumentation` | Exit 0: 9 tests, including all report/diagnostic and owner controls. Preliminary exit 101 had two incorrect expected protocol diagnostic strings; logs preserved. |
| `cargo test -p ams-mel --test ir_instrumentation` | Exit 0: 9 public groups passed; 1 subprocess entry ignored by the parent. |
| `cargo test --workspace` | Exit 0: 1,079 passed, 18 ignored, including the Rust ABI probe. |
| `cargo check --workspace --all-targets`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo fmt --all -- --check`, `RUSTDOCFLAGS='-D warnings' cargo doc --workspace --no-deps` | Exit 0 each. Cargo used the workspace manifest and Rust 1.98.1. |
| `cargo test -p ams-mel-ir --doc ir_instrumentation` | Exit 0: 8 ownership compile-fail tests including 4 for the new request. |
| Release CTest selection `instrumentation\|common_channel\|unload_quiescence\|admission_provider_rejection`, and separate `c_abi` | Exit 0: 125 + 1 cases. |
| NATIVE-QA-003 production shutdown probe | Exit 0: all 13 named cases with the verified production facade and Release mocks. |
| `cargo run -p ams-mel-ir --example instrumentation_level` | Exit 0 with test and production facades; `ldd` confirmed the identities. |
| Focused Clang ASan/UBSan | Exit 0: 125 native cases with leak checking off (includes retention); seven public groups leak-enabled and two retention groups leak-disabled against Clang-instrumented native code. |
| Focused Rust ASan against the Release ABI | Exit 0: seven public groups leak-enabled; two retention groups separately leak-disabled. |
| Bounded deterministic lifetime/admission repetitions | Exit 0: 20 executions of the gated parent-first, observer-first and admission group. |
| `python3 -W error -m unittest discover -s python/tests -v` | Exit 0: 1,209 tests. |
| `make check` | Exit 0 with Python/provider overrides unset: build-tree isolation, 1,342 native tests, Ada checks and contracts. |
| `make test-policy`; `make check-ir-api-coverage`; `make check-ada-docs-changed` | Exit 0 each; Ada declarations and authoritative evidence unchanged. |

The PR qualification ledger records exact delivery HEAD/tree, aggregate and
pinned documentation results, hosted checks and independent review status.
Qualification covers the compiled mock on Linux only. It is not full sanitizer,
Squall, hardware, or real-provider evidence. The report does not establish
physical collection, epoch, size units or payload availability. Safe
InstrumentationReport metadata reception is deferred to RUST-IR-040.
