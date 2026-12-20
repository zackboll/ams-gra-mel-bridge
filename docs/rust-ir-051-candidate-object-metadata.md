# RUST-IR-051 — Safe Rust CandidateObjectMessage metadata

## Pinned field audit

Base: `22126177e2bf171f08bd7838a99f3a94d87a618a`. The IR MEL pin is
`8d9224519f12b44e0b28815755c56a32a28d24a0`. The audit follows
`CandidateObjectMessage.h`, `CandidateObjectHeader.h`, `CandidateObject.h`,
`HotRegion.h`, `SensorInertialState.h`, `IR_Directional.h`, `Uncertainty.h`,
and `CommonIR_MEL.h` (RowCol). The directional storage base is in the Common
MEL pin `f6908437d8fd2f7fb69896f9eb9cfd272d10c439`. C exposes these fields via
the copies in `native/src/ir_track.cpp` and the existing event-view records
in `native/include/ams_mel/abi.h`. Rust sys has the matching `#[repr(C)]`
records. In the table, each v1 record name has C prefix `ams_mel_ir_` and
suffix `_v1`; its Rust sys counterpart uses `AmsMelIr…V1`.

| Upstream getter or member | Native v1 record and projection | Safe Rust value and semantics |
|---|---|---|
| Message `getHeader` | `candidate_object_message.header` plus sibling `hot_regions` span | `CandidateObjectHeader` with the vector in `header.hot_regions`, where the upstream getter lives |
| Message `getInertialState` | `candidate_object_message.inertial_state` | `SensorInertialState`, inline owned value |
| Message `getCandidateObjects` | `candidate_object_message.candidate_objects`, `size_t` count and event-owned pointer | `Vec<CandidateObject>`; exactly the ordered first `number_of_cos` entries of the fixed 900-slot array; keeps duplicates |
| Header `getNumberOfCOs`, `getStackFrameIndex` | `candidate_object_header.number_of_cos`, `stack_frame_index` | Both `u16`; count 0–900 for this message; zero-based stack frame index |
| Header `getCFAR`, `getValidityFlagBitField` | `candidate_object_header.cfar`, `validity_flag_bitfield` | `f32` average false alarms per pixel and `u16` opaque validity bits, respectively; neither CFAR nor index is suppressed |
| Header `getTOVutcNanoseconds` | `candidate_object_header.tov_utc_ns` | `i64` UTC-named nanosecond count; no more specific epoch supplied |
| Header `getHotRegions` / setters and `addHotRegion` | `candidate_object_message.hot_regions`, `size_t` count and event-owned pointer | Complete `Vec<HotRegion>` in original order, independent of candidate count. No upstream fixed maximum; native adapter rejects lengths above `INT32_MAX` |
| Hot region `getType` | `hot_region.type` (`kind` in sys), `u32` | `HotRegionType`: Invalid = code 0, Flare = 1, Solar = 2, Mask = 3. Invalid is a published value; unknown codes are errors |
| Hot region `getSize`, `getTop`, `getLeft`, `getRight`, `getBottom` | `hot_region.size`, `top`, `left`, `right`, `bottom` | Independent `u16` fields, pixel count and zero-based pixel positions; no geometry validation |
| Inertial `getSystemTime` | `sensor_inertial_state.system_time_ns` | `i64` ns, no inferred epoch |
| Inertial `getQ_xyzw`, `getQECEF_xyzw` | `sensor_inertial_state.q_xyzw`, `q_ecef_xyzw` | Two existing `Quaternion` values, sensor to local level (NED) and NED to ECEF, respectively; getters `getQuaternionX/Y/Z/W` map to `x/y/z/w` `f64` |
| Inertial `getSensorPosition`, `getSensorVelocity` | `sensor_inertial_state.sensor_position`, `sensor_velocity` | Two `Directional` values in ECEF: meters and meters/second, respectively |
| Inertial `getUncertainties` | `sensor_inertial_state.uncertainties` | `Uncertainty`: `getSensorUncertainties`, `getPlatformUncertainties` → `sensor_uncertainties`, `platform_uncertainties`, two separate opaque `u32` bitfields |
| Candidate `getSystemTime` | `candidate_object.system_time_ns` | Signed validity time in `i64` ns, no inferred epoch |
| Candidate `getDetectionCategory`, `getSensorIndex` | `candidate_object.detection_category`, `sensor_index` | Opaque waveband temporal-depth bits and sensor position index, both `u32` |
| Candidate `getSubpixel` | `candidate_object.subpixel` | Existing `RowCol`: `getRow/getCol` map to `row/column`, both `f64`; no inferred origin |
| Candidate `getIntensity`, `getSenRelUnit` | `candidate_object.intensity`, `sensor_relative_unit` | Merged `f64` intensity with unspecified units, and sensor-relative line-of-sight `Directional` without renormalization |
| Candidate `getSignalToInterferenceRatio`, `getSignalToNoiseRatio` | `candidate_object.signal_to_interference_ratio`, `signal_to_noise_ratio` | Separate `f64` values, no implied linear/dB scale |
| `IR_Directional` `getX/Y/Z` | `directional.x/y/z` | `Directional.x/y/z`, three independent `f64` components; units and frame are those of the containing field |

All corresponding setters, explicit constructors and aggregate setters
project to the same fields; this is not a mutable provider object. There
are no optional payload fields. Empty collections are values, not absence;
class and callback requirement annotations are not field optionality. The
ABI does not copy array slots after `numberOfCOs`; it defines only that prefix
as meaningful. It supplies no bit assignments, absent-value inference, or
extra clock, calibration or coordinate semantics. These are not reconstructed.

Ada's `Track.Metadata` private owning message and Python's frozen Track types
also copy both collections before releasing the event; their `HotRegion`
and inertial/candidate projections agree with the field widths and order
above (Python presents binary32 CFAR as a Python float). Ada and Python use
v3 for PreProc as well. v1 has only the discriminator, report and request;
v2 embeds v1 and adds candidate metadata; v3 embeds v2 and adds PreProc.
This Rust receiver uses v2: it reads the one v1 discriminator first and
never inspects unselected spans. `CandidateObjectPreProcMessage` still
returns `Unsupported`.

## Ownership and operation boundary

`TrackMetadataStream::receive` returns
`TrackMetadataEvent::CandidateObjectMessage(CandidateObjectMessage)` from
both `ams-mel-ir` and `ams-mel`. Rust validates the view, active tag, hot
region enum, candidate count/span agreement, native size bounds, and null
or misaligned non-empty spans before reading them. It relies on the native
facade for allocation provenance and initialized backing. The event guard
releases the event on both success and failure; fallible vector allocation
and conversion never return a partial snapshot. A conversion error consumes
the dequeued event, not a second event, and does not change native callback
counters. No application-level numeric validation, clamping, normalization,
or frame conversion occurs. Rust copies IEEE values without arithmetic;
the provider-to-ABI path does not promise NaN payload preservation.

The value remains usable after receiver, Track and Session closure and
shutdown. `TrackMetadataEvent` loses `Copy` because it now owns two vectors;
it remains `Clone`, `Debug`, `PartialEq`, `Send` and `Sync`, and stays
non-exhaustive. Report and request value types retain `Copy`; the old
candidate `UnsupportedTrackMetadataKind` label remains for source
compatibility but is no longer emitted. Existing FIFO admission, counters,
timeout/polling, stop/failure, Close and Drop are unchanged.

The message is `@RequiredIfBuiltInTracker`; its Track registration is
`@RequiredIfDetectCandidateObjects`, not optional. Native one-shot Open
registers report, candidate (only if advertised), request, and PreProc, in
that order. Advertised candidate refusal (`NotSupported` included) fails
Open. Request/PreProc `NotSupported` is tolerated and not observable per
kind. Later registration failure can prevent publication after an earlier
registration succeeded. The candidate operation therefore remains limited
to a partial shared-registration contract, not an independent subscription.
No other callback or outbound Track operation is promoted.

## Coverage and qualification boundary

The append-only record uses scoped native fixture, C declaration and Rust
evidence without editing any existing record. `HotRegionTypeEnum` is
implemented and tested, but the current Rust enum validator matches
variant names to full upstream enumerator tokens (including `HOTREGIONTYPE_`),
and its regression recognizer is tailored to inline enum fields and a
two-branch unknown-value fixture rather than an enum in a span element.
The enum stays unverified; its dependent `HotRegion`, header, and message
stay partial despite the runtime field coverage. A separate validator
follow-up should support checked prefix mappings and span-element regression
evidence. `Directional`, `Uncertainty`, `SensorInertialState`, and
`CandidateObject` have directly exercised, auditable projections. `RowCol`,
`Quaternion`, and the three enum/report decisions from #366 are unchanged.
The request and report registration decisions retain their partial status;
their append-only successors revalidate the newly used v2 ABI declaration
in those same paths. The request limitation now describes shared capacity
without implying that typed reports and candidates return kind-only events.

| Rust coverage | Base → task |
|---|---|
| IR representations, complete | 11/117 → 15/117 |
| IR representations, partial | 3 → 6 |
| IR operations, complete | 46/84 → 46/84 |
| IR operations, partial | 16 → 17 (candidate registration from raw binding only) |
| Track inherited | 8/8 → 8/8 |
| All representations, complete | 21/320 → 25/320 |

All denominators and the other language/domain counts are unchanged.

The public Rust tests use the existing compiled mock unchanged. They check
the complete rich value, four-kind FIFO, drop-incoming and counters,
advertised refusal, queue and owner teardown, and existing report, request,
communications metadata and Buffer behavior. Private Rust tests cover
independently empty/single/multiple collections, the 900-element bound,
floating-point bits and integer extrema, malformed spans/enums, unselected
spans, and release on success and failure. No real provider is qualified.

### Local qualification

| Check | Result |
|---|---|
| `cargo test --locked --offline -p ams-mel-ir --lib ir_track::metadata::tests` and `cargo test --locked --offline -p ams-mel --test ir_track track_metadata` | 7 private tests and 6 public test parents passed. |
| `ctest --no-tests=error -R '^ir_track_(metadata\|request_system_data)_contract$'` | 2/2 passed on GCC Debug and 2/2 on the Clang 19 ASan/UBSan build (`-fsanitize=address,undefined`, leak checks on, UBSan halt on error). |
| Rust ASan | Same focused Rust filters: 7 and 6 passed with `RUSTC_BOOTSTRAP=1`, `RUSTFLAGS=-Zsanitizer=address`, target `x86_64-unknown-linux-gnu`, and the GCC Debug test facade and mock. No suppressions; Rust std was not rebuilt. |
| Cargo formatting, all-target check, Clippy, Rustdoc | `cargo fmt --all -- --check`, workspace `cargo check` and `cargo clippy --all-targets -- -D warnings`, workspace Rustdoc `-D warnings`, and both safe crates' Rustdoc `-D warnings -D missing-docs` passed. The initial all-target check found one unused `mut`, removed before qualification. |
| `make test-rust`; `make test-python` | Both passed, including their 1,599-test native runs; Python ran 1,511 tests. The focused Rust runs above also qualify the final private fixture shape used in coverage evidence. |
| Production ABI | Independent refreshed-main and candidate builds: same 394 `AMS_MEL_0.1` exports, GNU version table and `libams_mel_c.so.0` SONAME. Export-list SHA-256: `b79a287ee6a960bdb816fea61e1c0bb2dd2091d18d318f8a2f5bf6b1ef59fa37`. `git diff` confirms the entire native tree (including the public ABI, mock and export map) and Rust sys are unchanged. The Debug ELFs differ as files; ABI identity is based on the versioned exports, SONAME and unchanged sources, not ELF byte equality. |

The historical RUST-IR-049/050 full Track matrix is not rerun or claimed as
fresh. Its native contract and synthetic fixture inputs are unchanged by this
task; current claims are supported by the focused runs above and the full
repository gates. The documentation manifest and hosted synthetic parent/tree
identities are recorded outside this source because they bind the committed
tree.
