# RUST-IR-050 — Safe Rust IRSTTrackReport metadata

## Representation audit

Baseline: `111f16f83c82def1054195770ec60afc9e60950b` (merged PR #361).
The pinned IR MEL (`8d9224519f12b44e0b28815755c56a32a28d24a0`)
`track/IRSTTrackReport.h` and `CommonIR_MEL.h`, and Common MEL
(`f6908437d8fd2f7fb69896f9eb9cfd272d10c439`) `Directional.h`, agree with
the native report copy, `ams_mel_ir_track_report_v1`,
Rust sys `AmsMelIrTrackReportV1`, Ada `Copy_Event` and Python `_report`:

| Upstream getters | Native and safe Rust fields | Representation |
|---|---|---|
| `getSystemTime`, `getAge` | `system_time_ns`, `age_ns` | Independent signed `i64` nanosecond counts; no epoch inference |
| `getActivityId` | `activity_id` | `u32` |
| `getMeasuredNed`, `getFilteredNed` | `measured_ned`, `filtered_ned` | Independent inline `NorthEastDown` triples, `north/east/down` each `f64` (`getNorth/East/Down`, stored as base `x/y/z`) |
| `getMeasuredIntensity`, `getMeasuredSnr` | `measured_intensity`, `measured_snr` | Independent `f64` |
| `getFilteredIntensity`, `getFilteredSnr` | `filtered_intensity`, `filtered_snr` | Independent `f64` |
| `getRange`, `getRangeError` | `range_m`, `range_error_m` | `f64`, meters |
| `getSpatialExtent` | `spatial_extent_rad` | `f64`, radians |
| `getTrackQuality`, `getClutter` | `track_quality`, `clutter` | `f64`; no clamping |
| `getState` | `state` | `IrstTrackState`: Idle, Detected, Coast, Dropped (0–3) |
| `getMode` | `mode` | `IrstTrackMode`: Idle, Scan, Stare (0–2) |

All 16 members and their corresponding setters project to these owned fields;
the setter APIs and C++ layout are not exposed. There are no optional fields,
strings, spans or variable-length data. The `NorthEastDown` Rust value is
already public and carries no unit or frame-conversion policy. Neither the
pinned report nor the ABI establishes further units for those components or
for the intensity/SNR/clutter values. No information is missing from the ABI
for the pinned report. Unknown enum values (neither enum has a sentinel) are
rejected, not mapped to Idle. The Rust copy performs no floating-point
arithmetic, narrowing, normalization or domain checks; it does not promise
preservation of NaN payloads through the upstream provider and C++ adapter.

## Operation and coverage boundary

The existing v1 `ams_mel_ir_track_metadata_event_view` is sufficient: it
contains the complete report, the complete request and all four tags. Ada and
Python use v3 because they also read the candidate payloads; Rust does not
read those payloads. The existing native `_metadata_open`, `_metadata_receive`,
`_metadata_event_view`, `_metadata_event_close`, `_metadata_get_counters` and
`_metadata_close` remain the only metadata operations used here.

Report registration is required for Track providers. Native Open calls it
first, then candidate objects if advertised, requests, and PreProc. Success
implies report registration succeeded; report refusal is fatal. However, a
later failure or exception still prevents Open from publishing a receiver for
an already registered report. Native admission is one-shot, and Rust cannot
register reports independently or retrieve queued reports after failed Open.
This is a restriction relative to the pinned per-type callback operation, not
the optional `NotSupported` limitation of requests. The report operation is
therefore partial; representation coverage is audited separately. No other
operation or candidate payload is promoted.

The [task ledger](coverage/changes/rust/ir/rust-ir-050.json) records the
directly exercised `NorthEastDown` value as `complete` under `mock_profile`.
`BaseDirectional` remains provider-only. The ledger audits every report field
but records the report as `partial`: the two enums are implemented and tested
but stay `unverified` in the inventory. The Common/IR Rust facet validator
requires a public struct/getter projection and cannot validate enum alternatives;
a complete parent audit requires complete nested audits. This task does not
change the validator or disguise the enums as structs to qualify coverage.
Track stays at **8/8 inherited, 0/6 Track-specific complete (two partial),
8/14 complete overall**. CandidateObjectMessage, CandidateObjectPreProcMessage
and both outbound Track operations remain deferred.

## Safe Rust API and lifetime

`ams-mel-ir` and `ams-mel` export `IrstTrackReport`, `IrstTrackState` and
`IrstTrackMode`. `TrackMetadataStream::receive` yields
`TrackMetadataEvent::IrstTrackReport(report)` where it previously yielded
`Unsupported(IrstTrackReport)`. The old kind marker remains source-compatible
for code that names it, but the receiver no longer emits it. Existing matches
on the non-exhaustive event still compile with a fallback arm, but a caller
that handled only the old marker must now handle the typed variant. The enum
keeps `Clone`, `Copy`, `Debug` and `PartialEq`, and loses `Eq`: preserving
ordinary IEEE equality means a report containing NaN need not compare equal
to itself. Bounds that require `Eq` must migrate. There is no guaranteed Rust
memory layout or enum size; the inline report makes the event larger.

Receive checks the native view pointer and tag, then validates the active
report's enum discriminants before returning a typed value. Rust releases the
native event before returning; the existing guard also releases a partial
output or an event whose view or conversion fails. A Rust conversion error is
`ProtocolInconsistency`, not a native malformed-callback counter increment;
it does not retry the dequeued event. Native validation still rejects malformed
provider reports at enqueue time. No new queue, filter or registration is
introduced. Known candidate tags still return `Unsupported` at their original
FIFO positions and count toward native queue capacity.

Zero milliseconds polls; timeout neither stops nor cancels anything. Queued
events drain before the native stopped or failed status. Receiver Close/Drop
does not unregister, promise callback quiescence, or close Track, Session,
Buffer, inherited communications metadata or outstanding requests. Public
Session Close alone does not stop an open Track. Closing Track stops callback
admission; the observer can drain after provider retirement. The copied
values remain usable after event release, all parents close and `shutdown`
succeeds. The [unsafe-forbidden example](../rust/ams-mel-ir/examples/track_metadata.rs)
drains synthetic request/report/request events and prints the owned values
after shutdown. This is metadata transport only, not application processing.

## Qualification

All runtime evidence uses compiled mocks and synthetic values. No real
provider, Squall deployment, hardware or operational use was qualified.

| Check | Result |
|---|---|
| `cargo test --locked --offline -p ams-mel-ir --lib ir_track::metadata` | 5 passed: RUST-IR-049 ownership and request regressions, report integer and IEEE boundaries, zero values, all 12 state/mode combinations and release on failed conversion. |
| `cargo test --locked --offline -p ams-mel --test ir_track track_metadata` | 5 parents passed, driving 19 watchdog-bounded child scenarios. Reused the compiled mock for exact rich fields, mixed FIFO, drop-incoming at capacities 1 and 2, malformed reports, mandatory and later registration failures, teardown order, communications, Buffer, requests and failed detach. |
| Clang 19 native ASan/UBSan | `ctest --no-tests=error -R '^ir_track_(metadata\|request_system_data\|foundation\|update)_contract$' --repeat until-fail:10`: 4/4 passed, ten runs each. Runtime startup verified first; `-fsanitize=address,undefined -fno-omit-frame-pointer -shared-libasan`, leak checking and `UBSAN_OPTIONS=halt_on_error=1`. |
| Focused Rust sanitizer profiles | Both focused suites passed against the Clang-instrumented native facade and mock, with ASan preloaded only into the test executables. Both also passed with Rust ASan (`RUSTC_BOOTSTRAP=1`, `RUSTFLAGS=-Zsanitizer=address`, `x86_64-unknown-linux-gnu`) and the GCC Debug facade and mock; the Rust standard library was not rebuilt. No suppressions. |
| Optimized Rust receiver suite | All five public parents passed with Cargo `--release` against the Clang ASan/UBSan facade and mock. The first launch used the wrong manifest directory and did not execute tests. |
| Cargo formatting, checks, Clippy, Rustdoc | `cargo fmt --all -- --check`, locked offline workspace `cargo check` and `cargo clippy` with `--all-targets` (`-D warnings` for Clippy), workspace Rustdoc `-D warnings`, and strict Rustdoc `-D warnings -D missing-docs` for both safe crates passed. |
| Production Release | Independent main/candidate builds, `cmp` identical; `readelf -dW/-VW` and `nm -D --defined-only --with-symbol-versions` matched. `production_shutdown_` passed 22/22 in each build; the Release `track_metadata` example printed request, typed report (Coast/Stare), request. |
| `make generate-mel-api-coverage`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed with only task-owned changes. Common representation complete count 5/66 → 6/66; IR operation and representation complete counts unchanged. The initial ledger drafts failed nested-evidence and Rust enum projection validation; the final ledger excludes provider-only storage from nested audits and does not claim unsupported enum qualification. |

The production ELF SHA-256 is
`9da1e355c9342d9adf6bd492205febd0b27423e6fae25c7c0db2357d9674ffdc`.
SONAME is `libams_mel_c.so.0`. There are **392** `AMS_MEL_0.1` exports,
including all eight existing Track metadata exports; the sorted versioned
export inventory has SHA-256
`8a567f7be1664a3241b581f885247a80e248822d91d186905401114fb9a88af7`.
The generated coverage ledger SHA-256 is
`83074f97d3caea7e7cbb431eed5be1de095bd2270106f563da5ec5fe62a00974`.
The public ABI, Rust sys, native production behavior, Ada/Python production,
upstream inputs, historical coverage and hosted workflow policy are unchanged.
The PR handoff records full repository gate results and the separate pinned
documentation build/verification identity and manifest; the manifest binds
the exact committed source and cannot be embedded in that same commit.
