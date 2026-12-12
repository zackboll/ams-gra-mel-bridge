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
PR at preflight (#295, Ada Image Disable) was unrelated. Changes from #296 to
the fetched base are Python-only implementation changes and documentation.
Native tree `fdfa5863b1b50fad835646a84e04a3709b9ac181` matches RUST-IR-032.