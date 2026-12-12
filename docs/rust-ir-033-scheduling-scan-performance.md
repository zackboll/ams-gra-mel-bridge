# RUST-IR-033 — Safe Rust Scheduling ScanPerformanceReport metadata reception

`SchedulingChannel::open_scan_performance(queue_capacity)` explicitly registers
the optional `ScanPerformanceReport` callback through the
[existing native ABI](irmel-ada-030-scan-performance-metadata.md). `ams_mel_ir`
and `ams_mel` expose the same concrete `ScanPerformanceReport`,
`ScanPerformanceStream`, `ScanPerformanceCounters` and `ScanPerformanceOpenError`.
Scheduling-specific safe Rust coverage increases **10/11 → 11/11**: all six
specific metadata families and all five specific command operations. This is
not an assertion of whole-channel completeness. Current main already has
generic `ChannelView` methods for standalone Disable, inherited
ChannelCommsTestRep and Buffer registration/unregistration. This task adds no
new Rust interface for them and assigns no new coverage credit to them. Native
lifecycle regressions still exercise their interactions with the six families.
No change to native source, Rust sys declarations, vendor, Ada, Python,
historical coverage prose or authoritative Ada classifications.

## Mapping and validation

`getCommanded()` and `getAchieved()` each return a `ScanParam` by value. They
become independent `commanded` and `achieved` fields of type `ScanParameters`
in an owned `Copy` Rust value, not an FFI record. The raw C11/Rust view is
224 bytes, alignment 8 on the tested LP64 target, with nested scans at 0 and 112.
The following names match the native fields and the existing Rust representation:

| Published getter | Field in each scan | Rust type and unit |
| --- | --- | --- |
| `getIsDefinedWithRangeAndAltitude()` | `elevation_defined_with_range_and_altitude` | `bool` |
| `getCenter().az` | `center_az_rad` | `f64`, rad |
| `getCenter().el` | `center_el_rad` | `f64`, rad |
| `getCentFrameRefEl()` | `center_frame_ref_el` | `CoordinateFrameReference` |
| `getCentFrameRefAz()` | `center_frame_ref_az` | `CoordinateFrameReference` |
| `getScanWidth()` | `scan_width_rad` | `f64`, rad |
| `getScanHeight()` | `scan_height_rad` | `f64`, rad |
| `getScanType().getContinuousScan()` | `scan_type.continuous_scan` | `u32` |
| `getScanType().getReturning()` | `scan_type.returning` | `u32` |
| `getScanType().getAgileScan()` | `scan_type.agile_scan` | `u32` |
| `getScanId()` | `scan_id` | `u32` |
| `getScanRate()` | `scan_rate_rad_per_second` | `f64`, rad/s |
| `getPreferredRevisitInterval()` | `preferred_revisit_interval_seconds` | `f64`, s |
| `getRequiredRevisitInterval()` | `required_revisit_interval_seconds` | `f64`, s |
| `getMaxRangeOfInterest()` | `max_range_of_interest_m` | `u32`, m |
| `getMinRangeOfInterest()` | `min_range_of_interest_m` | `u32`, m |
| `getElevationScanCenterAltitude()` | `elevation_scan_center_altitude_m` | `u32`, m |
| `getElevationScanCenterRange()` | `elevation_scan_center_range_m` | `u32`, m |
| `getDegredationType()` | `degradation_method` | `DegradationMethod` |

The shared private inbound conversion admits only Boolean 0/1, frame
Inertial/Aircraft (0/1) and degradation Capacity/Volume/Range/Revisit (0–3),
using the sys constants for the enums. Invalid input in either scan rejects
the whole report with `ProtocolInconsistency` and releases the event once.
The outbound conversion used by C2 ModeCmd and Scheduling ScanTask is unchanged.
The three `ScanType` controls are not Booleans. All eight unsigned data scalars
keep their full `u32` domain. Inactive fields and zero/unset representations
are not rewritten. All fourteen binary64 positions are copied without
arithmetic, preserving both signed zeros, subnormals, finite values, both
infinities and quiet/signaling NaN payloads. Tests compare representations with
`to_bits()`, not ordinary `PartialEq`. No comparison of the scans, normalization,
request correlation, performance calculation, control or physical sensor
behavior is provided. A report is not evidence of physical scanning or accuracy.

## Ownership and native lifecycle

- Explicit one-shot registration while Attached or Enabled, including
  synchronous callbacks, with no implicit Enable. Zero capacity fails locally
  without consuming the attempt. Any provider attempt consumes it, including
  refusals and exceptions. `ScanPerformanceOpenError::registration()` is the
  actual recognized provider Return where published, independently of
  `error()`. `NotSupported` is distinct from `Fail`, `NotImplemented`,
  `BadPointer`, unknown Returns, exceptions and local errors.
- Independent bounded native FIFO with DROP-INCOMING. Both scans are
  checked even when full; allocation failure rejects one entire event.
  The three native `u64` counters saturate and reads do not reset them.
- Parent Close stops admission and queued reports drain before
  `StreamStopped` (or `ProviderFailed` after failed cleanup). Stream Close
  discards its own unread reports without unregistering. Native admitted-copy
  drainage and provider retention are unchanged. No new Rust callback, worker
  or queue is introduced, and Close does not promise callback quiescence.
- The wrapper uses exactly the six existing
  `ams_mel_ir_scheduling_scan_performance_{open,receive,get_counters,close,event_view,event_close}`
  operations via `Owned`, `EventOps`, `open_owned`, `receive_owned`,
  `counters_with` and `OpenFailure`. Guarded event/stream release covers
  unexpected owners and conversion errors; Close and Drop do not release the
  same handle twice. The stream is not `Send`, `Sync`, `Clone` or `Copy`.
  Reports contain no native owners or borrows and survive provider unload.

## Example

From the repository root after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_scan_performance
```

The public-only example uses `sched-performance-sync`, explicitly registers
while Attached, inspects the counters, then prints the two owned scan IDs after
closing the stream, Scheduling owner and Session.

## Preflight

Starting and incorporated main: `de1cc45f21b0decc280101eb8fec02f8dc56c8b3`
(tree `53fd21e07f527c4f677411bbc39f1d388fc18f9c`). The prerequisite PR #296
merge `9f248ddb823dd3dab381b9351f7c47053ba72b5a` is ancestral. The only open
PR at preflight (#295, Image standalone Disable) did not overlap any changed
file. Changes from #296 to the fetched base are Python-only implementation
changes and documentation. Native tree
`fdfa5863b1b50fad835646a84e04a3709b9ac181` matches RUST-IR-032.

## Qualification

The qualified implementation/test source is
`0759413ace3b49dd292d21d5dbbe3da0aeb56e19` (tree
`d46e62117e4fb93dcc243a6abb5479965ee771bf`). Local evidence (runner scripts,
source and artifact identities, logs, and exit statuses) is in
`/home/zboll/git/ams-rust-ir-033-evidence/`. The PR records delivered HEAD,
its tree and the synthetic merge identity. Qualification is on x86-64 Linux,
GCC 14.2.0, Clang 19.1.7 and Rust 1.98.1; Rust 1.100.1 also passed formatting
and Clippy. No real provider, Squall, hardware, ThreadSanitizer or non-LP64
target was qualified.

The RUST-IR-032 GCC Release, Clang Debug/Release, Clang ASan/UBSan and
production artifacts were reused after checking the native Git tree, compiler
and configuration settings, linked dependencies and instrumentation. GCC
Debug was built for this matrix; the repository gates used separate build
trees. The existing production baseline and feature DSOs are byte-identical
(SHA-256 `19592e113c8cd02a612c403d35e2860597d9b0d5f3df8dbe658808c9486d3090`).
They both have 362 versioned exports at `AMS_MEL_0.1`, including the six
ScanPerformanceReport exports, no test hooks and SONAME `libams_mel_c.so.0`.
`git diff` has no native or sys delta. **Production ABI delta: zero.**

| Local command or configuration | Actual result |
| --- | --- |
| `cargo test --locked -p ams-mel-sys --test scheduling_scan_performance_abi` | Passed with matching GCC/Clang C11 probes across all four Debug/Release configurations. |
| `ctest --test-dir <test-build> -R '^ir_scheduling_performance_' --no-tests=error --output-on-failure` | Inventory rechecked: 18 cases, including layout. All 18 passed on GCC/Clang Debug and Release. |
| Focused native Scheduling, communications metadata and Buffer lifecycle tests | 350 passed per configuration, including `ir_scheduling_scan_conversion` (both directions), standalone Disable metadata coexistence, and outstanding Buffer Close obligations. |
| Focused Rust Scheduling, C2 ModeCmd and crate identity | Per configuration: 67 private Scheduling tests (2 new), 219 compiled-mock Scheduling scenarios (15 new), 7 private and 9 compiled-mock ModeCmd tests, and 6 crate identity tests. Scheduling ScanTask and existing metadata regressions are included. |
| Deterministic repetitions | 160 native Clang Debug (8 cases × 20) and 375 Rust against GCC Release (15 × 25); all passed. |
| Focused Clang ASan/UBSan | 18/18 performance, 350/350 related native cases, and 80/80 lifecycle repetitions. UBSan fatal; leak detection off for intentional failed-detach retention. |
| Rust ASan against GCC Release, then ordinary Rust against instrumented Clang facade/mock | Both passed 67 private and 219 compiled-mock Scheduling tests; the Rust ASan example also passed. |
| `cargo test --locked --workspace`; `make test-rust` | Both passed: 995 Rust tests including 99 doctests (four new compile-fail ownership tests); 17 ignored. The Make target also passed all 1,284 native tests. |
| Cargo check, Clippy `-D warnings` (all targets), formatting and Rustdoc | Passed. Safe-crate Rustdoc also denies missing documentation. |
| `make check` | Exit 0: native build-tree isolation, 1,284/1,284 native CTest, Ada formatting and the full Ada smoke suite and examples. |
| `make test-policy`; `make check-ir-api-coverage` | Both exit 0. The audit checked 127 headers and 148 operations; all 96 coverage regression tests passed. |
| `make test-python` | Exit 0: 1,087 Python tests, compileall and the native prerequisite passed. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Both exit 0 (Alire 2.1.1); the latter ran the Ada smoke suite. |
| Source integrity, final-newline, whitespace and no-shared-delta checks | Passed; 825 vendored files unchanged and no native, sys, Ada, Python or historical coverage change. |
| Pinned mixed-language `make docs` with GNATdoc 26.0.0 | Exit 0 on `3f47f3380a28f5266cf0bb11fa631aeec7729c05` (tree `cb4b31656728d5d08cf4438ab759d485b2109535`); subsequent source changes were test-only. All four type pages and `method.open_scan_performance` verified in both public crates. |
| Public example | Passed with test and production facades and the mock provider. 21 callbacks, 0 dropped, 7 malformed; retained scan IDs 17 and 4026531843 printed after closure. |

Private tests rotate distinct bit patterns through all fourteen float
positions, including positive/negative signaling NaNs, exercise every
discriminator and check whole-report rejection on either side. The compiled
mock independently checks every field of both scans after unload; an existing
native view failpoint corrupts each discriminator in turn and proves one
event close per error, with recovery. The mock also covers registration
refusals, queue overflow, malformed input while full, allocation failure,
fresh delivery to all other five families after this stream closes, admitted
copy drainage, direct detach failure/retry, and deferred cleanup with and
without failed detach. Native barriers, stable environment variables and
isolated child processes are used, not sleeps. Shared-helper hostile-output
and native concurrency matrices remain in their existing suites.

Initial Clippy rejected two parity expressions in the private test fixture;
the expressions were corrected without changing the fixture values. An
existing TaskEvents optional-registration subprocess intermittently exited
with SIGABRT after printing its completion marker in the Clang Debug and
mixed runs. The same failure reproduced on the pre-feature RUST-IR-032
branch twice in 16 full Scheduling runs. The regression test now waits for
the existing final-owner notification after closing its KeepAlive observer;
all four profiles and both sanitizer variants passed the affected test after
that change, and 16 further full Clang Debug Scheduling runs passed. No
production teardown behavior changed.

The full native sanitizer suite was not rerun. The six prior sanitizer
diagnostics and the separate RF interval-event timeout in
[RUST-IR-030](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings)
remain open. The previously documented intermittent Python KeepAlive and
CameraProtect lifetime failures and Ada `bad_function_call` remain open
independently of these results; they did not reproduce in these local gates.
