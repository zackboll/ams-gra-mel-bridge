# RUST-IR-052 — Owned Rust Track PreProc metadata

Base: `81a066f3dbc12fc8461e3b5d428432318befc845` (merged #372), tree
`ff32404fec4ae10aa8e559c547172ad9089a4119`. This is inbound Track metadata only;
neither outbound Track operation nor the separate Image subscription changes.

## Pinned field audit

The IR MEL pin is `8d9224519f12b44e0b28815755c56a32a28d24a0`. Compared the
vendored `TrackChannel`, `CandidateObjectPreProcMessage`, `CandidateObjectPreProc`,
`CandidateObjectHeader`, `HotRegion`, `SensorInertialState`, `CommonIR_MEL`,
`IR_Directional` and `Uncertainty` declarations with the native `ir_track.cpp`
callback, snapshot and v3 view, the C records and existing `ams-mel-sys` v3
declarations, Ada `AMS.MEL.IR.Track.Metadata`, and Python `_track_types` /
`_track_convert`. The three message getters map to the owned header, message-level
inertial state and complete PreProc vector. Every published entry getter maps as follows:

| Pinned getter(s) | Safe Rust value and fidelity |
|---|---|
| `getSystemTime` | `system_time_ns`: signed 64-bit nanoseconds, no inferred epoch |
| `getDetectionCategory`, `getSensorIndex` | `detection_category`, `sensor_index`: independent `u32` bitfield and opaque sensor-position index |
| `getSubpixel` | `subpixel`: `RowCol` binary64 row and column; no origin inferred |
| `getIntensity`, `getSenRelUnit` | `intensity`, `sensor_relative_unit`: binary64 merged intensity and sensor-relative XYZ LOS; no unit inference or normalization |
| `getSignalToInterferenceRatio`, `getSignalToNoiseRatio` | `signal_to_interference_ratio`, `signal_to_noise_ratio`: independent binary64 reports |
| `getCandidateObjectWithBackground` | `candidate_object_with_background`: all nine signed `i16` samples in row/column order; ABI flattens the fixed 3×3 array without loss |
| `getClutter`, `getCandidateObjectQuality`, `getSirDelta` | `clutter`, `candidate_object_quality`, `sir_delta`: binary64; quality's documented 0–1 range is not enforced by the upstream setter, and reported out-of-range values are preserved |
| `getInertialState` | `inertial_state`: this entry's own complete navigation snapshot |
| `getEdge` | `edge`: Boolean, accepting exactly ABI bytes 0 and 1 |
| `getAzSigma`, `getElSigma`, `getBackgroundNormalizer` | `az_sigma`, `el_sigma`, `background_normalizer`: binary64 reports; units of sigma are not inferred and the noise statistic is not recalculated |

The shared header preserves `getNumberOfCOs`, `getStackFrameIndex`, `getCFAR`,
`getValidityFlagBitField`, `getTOVutcNanoseconds` and `getHotRegions`: exact
`u16` count/frame/bits, binary32 CFAR in FA/pixel, signed UTC-named nanoseconds,
and the complete ordered region vector. Hot regions preserve `getType`, `getSize`,
`getTop`, `getLeft`, `getRight`, `getBottom` (all geometry is reported `u16`);
the exact type alternatives are Invalid/Flare/Solar/Mask = 0/1/2/3. Invalid is
published, not a conversion error. Both message-level and per-entry inertial
states preserve `getSystemTime`, `getQ_xyzw`, `getQECEF_xyzw`,
`getSensorPosition`, `getSensorVelocity` and `getUncertainties`: signed
nanoseconds, sensor-to-NED and NED-to-ECEF XYZW quaternions, ECEF XYZ in meters
and meters/second, and separate opaque sensor/platform `u32` uncertainty bits.
The existing Rust header, hot-region, row/column, XYZ, quaternion, uncertainty
and inertial-state types match these contracts; the PreProc entry is a distinct
upstream type, not a `CandidateObject` with an optional extension.

No published PreProc field is absent from v3. Setter/copy semantics are captured
as owned reported values, not provider mutation or C++ objects. No relationship
between the header count, hot-region length and PreProc vector length is published.
The ordinary candidate's 900-slot prefix constraint does not apply to PreProc.
Native bounds both vectors by `INT32_MAX` and backing capacity, validates
hot-region kinds and copies before returning from the provider callback. V3
selects exactly one payload: old v1 tag/request/report via `base.base`, v2
candidate via `base`, and PreProc in v3. Both selected PreProc spans are borrowed
only until Event Close. Rust checks the active tag, bounds, nonempty pointer
shape/alignment and byte extent, then fallibly converts both vectors, preserving
order and duplicates. As with the existing safe facade, the ABI supplies actual
live initialized backing; pointer shape checks cannot establish provenance.
An owned result is returned only after native Event Close succeeds; errors drop
the guard and any partially built Rust storage. Release errors are not retried.

## Compatibility and registration

Both `ams_mel_ir` and `ams_mel` export `CandidateObjectPreProcMessage` and
`CandidateObjectPreProc`. `TrackMetadataEvent` stays non-exhaustive and
`Clone + Debug + PartialEq + Send + Sync`; the old `UnsupportedTrackMetadataKind`
labels and envelope variant remain source-compatible but typed receipt replaces
their production use. Request/report/candidate projections are unchanged. The
shared native one-shot subscription is unchanged: it is not selective, optional
`NotSupported` is not separately observable, a later registration failure can
prevent receiver publication, and all arrivals share bounded drop-incoming FIFO
capacity. Timeout is not cancellation. There is no new callback quiescence,
measurement interpretation, processing, calibration or real-provider claim.

## Coverage evidence

The append-only record adds the two new complete value audits and records the
PreProc registration as partial. Existing nested values receive no new credit.
RUST-IR-049/050/051 register and receive evidence is revalidated at v3. The
MEL-COVERAGE-004 HotRegionTypeEnum decision is re-attested unchanged so its new
ABI and exact v3 active projection are checked; the other three promotions stay
in place. The validator still checks the exact historical v2 projection on its
immutable source, and v3 controls exercise wrong prefix depth, wrong payload,
wrong ABI and missing v3 declaration evidence alongside the original controls.

| Validated coverage | Main → task |
|---|---|
| Rust IR representations, complete | 19/117 → 21/117 |
| Rust IR operations, complete | 46/84 → 46/84 |
| Rust IR operations, partial | 17 → 18 (PreProc registration, from raw binding only) |
| Rust IR Track inherited | 8/8 → 8/8 |
| Rust all-domain representations, complete | 29/320 → 31/320 |

All denominators and exclusions are unchanged. Other languages and domains do
not change. No frozen map, historical record or reconstruction exception changes.

## Qualification

- Focused baseline and candidate CMake builds and native contracts use the
  existing compiled synthetic provider. `ctest --test-dir native/build-tests
  --no-tests=error -R '^ir_track_(metadata|request_system_data)_contract$'`:
  2/2 passed. Production builds on both sides have identical versioned export
  lists (401 `AMS_MEL_0.1` exports), GNU version definitions, and
  `libams_mel_c.so.0` SONAME. Export-list SHA-256:
  `58970176825cf5be478a837a1e086776ffaa0e22275f1acfcffc1e58fe92815e`.
  The native tree (including mock and C tests) and Rust sys match the exact base.
- `cargo test --locked --offline -p ams-mel-ir --lib ir_track::metadata::tests`
  (9 passed) and `cargo test --locked --offline -p ams-mel --test ir_track track_metadata`
  (7 public test parents passed). The private controls cover independent empty,
  singleton and multi-element spans, duplicates, >900 entries, integer and
  float boundaries, nonselected spans, malformed pointers/counts/enum/Boolean,
  and exactly one event close on success and failure. The public tests cover
  all fields and nested state in the compiled mock, four-family FIFO, capacity
  and drop-incoming, registration refusal and late failure, poll/timeout and
  drain/stop/failure, post-shutdown ownership, and both safe export paths.
  An initial build failed with an incorrect `RowCol` field spelling (Cargo 101);
  the correction uses the existing `column` field.
- Native Clang 19 ASan/UBSan Debug with `-fsanitize=address,undefined`,
  `-fno-omit-frame-pointer`, `-shared-libasan`, leak checks and UBSan
  halt-on-error: the same two native contracts passed. The initial build
  without `-shared-libasan` failed to link the UBSan vptr runtime (exit 2).
- Rust ASan: 9 private and 7 public tests passed with `RUSTC_BOOTSTRAP=1`,
  `RUSTFLAGS=-Zsanitizer=address`, target `x86_64-unknown-linux-gnu`, leak checks,
  and an isolated copy of the GCC Debug test facade and mock. Rust std was not
  rebuilt. The initial ASan commands collided with the build-isolation tree
  reset and could not link `-lams_mel_c` (Cargo 101). No sanitizer runtime
  findings or suppressions in the corrected configurations.
- The first validator control run exposed four mutations targeting the new
  neighboring PreProc tests instead of the intended candidate tests (exit 1).
  The controls now anchor those mutations to the existing candidate test bodies;
  focused candidate and v3 mutation controls passed after the fix.
- `cargo fmt --all -- --check`, `cargo check --locked --offline --workspace
  --all-targets`, `cargo clippy --locked --offline --workspace --all-targets --
  -D warnings`, workspace Rustdoc with `-D warnings`, and both safe crates'
  Rustdoc with `-D warnings -D missing-docs`: passed.
- All ten coverage reports generated twice with byte-identical outputs.
  SHA-256 of the sorted per-file SHA-256 manifest:
  `dbe7eee1a21b797c1e2d3f87a845c0534d0507512571cb3b353075812b4115eb`.

The preceding full compiler/provider/sanitizer matrix is not repeated or
claimed fresh. Runtime behavior outside the Rust decoder is not changed;
the current Rust/v3 claims depend on the fresh checks, not historical v2 or
real-provider equivalence. Full execution logs and Git identities are kept
outside the source tree; the documentation manifest binds the committed tree.
