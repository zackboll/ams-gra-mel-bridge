# RUST-IR-026 — Safe Rust Scheduling TrackTask execution

Safe Rust exposes the published `SchedulingChannel::exec(IRSTTrackTask)` through
the [existing native TrackTask ABI](irmel-ada-025-scheduling-track-task.md). This
extends the Scheduling foundation, AbortTask, StareTask, and ScanTask support.
It does not change the native ABI, raw Rust declarations, Ada or Python APIs,
or authoritative Ada coverage. Safe Rust Scheduling still lacks
`PrioritizedTrackListCmd` and Scheduling metadata reception. This change adds
no tracking algorithms, scheduling policy, provider-specific code, or hardware
integration.

## Public API and ABI

`ams_mel_ir` and `ams_mel` export the same owned types and constant:

- `SchedulingTrackTarget` (`TrackTaskData`): signed `i32` target ID and four
  independent `f64` components, location azimuth/elevation in radians and
  azimuth/elevation rate in radians per second.
- `SchedulingTrackParameters` (`TrackTaskParam`): signed `i64` duration in
  nanoseconds, independent `u32` active `count`, and
  `[SchedulingTrackTarget; SCHEDULING_TRACK_TARGET_CAPACITY]`, where the capacity
  is 255. The inline array is owned and always fully initialized. Count zero
  means no active entries, not zero stored entries.
- `SchedulingTrackTask` (`IRSTTrackTask`): `u32` command ID, the complete
  parameters, and existing `SchedulingTaskInfo`. Command and request IDs are
  independent, and all task actions, priorities, precedence and signed times
  use the existing TaskInfo conversion.

```rust
// On SchedulingChannel:
// pub fn exec_track(&mut self, task: &SchedulingTrackTask) -> Result<ReturnRequest, Error>
```

Conversion initializes every native field with safe Rust code, using the array
capacity rather than `count` to control indexing. It has bounded stack use and
does not heap-allocate target storage. C ABI padding is not part of the input
contract. Native validation rejects counts above 255 with `InvalidArgument`
before admission; Rust does not clamp or reinterpret them. Every stored entry
is passed in order, including entries outside the active count. Signed values,
duplicate IDs and binary64 bits are preserved without arithmetic, unit or epoch
conversion, sorting, or deduplication.

The native call `ams_mel_ir_scheduling_exec_track` copies the borrowed input
synchronously. The public Rust values are not themselves FFI records. The
existing Rust sys test compares the function signature and C11 probe output for
all three existing TrackTask layouts (LP64):

| Native Rust record | Size / alignment | Offsets in ABI declaration order |
| --- | --- | --- |
| `AmsMelIrTrackTaskDataV1` | 40 / 8 | 0, 8, 16, 24, 32 |
| `AmsMelIrTrackTaskParamV1` | 10216 / 8 | 0, 8, 16 |
| `AmsMelIrTrackTaskV1` | 10248 / 8 | 0, 10216, 10240 |

## Submission, ownership and completion

Opening attaches without enabling. Call `enable` explicitly. An Attached,
Failed or Closed channel cannot dispatch. A call on a live handle attempts
native submission once, with a null-initialized request slot; native may reject
the input or admission before dispatch. Rust does not implicitly enable,
retry, replay, register metadata, or consume it. A matching acknowledgement
cannot complete the request.

The shared submission guard publishes a `ReturnRequest` only for well-formed
success with a non-null owner. Unexpected owners on failure or malformed
success get one best-effort cleanup through the shared path. A submission
error, including failure to publish the request, does not prove that no
provider work was dispatched.

The independent `ReturnRequest` survives channel and Session closure.
`wait(0)` polls; timeout and request Close or Drop do not cancel work. Terminal
results are cached. `ReturnResult::Completed` preserves `Success`, `BadPointer`,
`Fail`, `NotSupported`, and `NotImplemented`; `ReturnResult::Rejected` carries
the explicit MEL error code and description. Native validation and admission
errors, provider exceptions, invalid futures, malformed results or diagnostics,
and deferred cleanup errors are not completed Return values. No new completion
engine or public observer type is introduced.

The admitted completion graph retains its Session permit and provider code
until it can retire. Channel Close stops admission and may defer disable and
detach. Once retirement resolves native ownership, the provider can unload;
if detach leaves ownership uncertain, native code reports the failure and
conservatively retains the graph.

## Synthetic mock example

From the repository root, after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir --example scheduling_track
```

The [example](../rust/ams-mel-ir/examples/scheduling_track.rs) uses only public
safe Rust APIs and the compiled `sched-track-success` mock. It submits once,
closes both parents, and waits on the independent observer.

**Successful provider completion does not establish physical tracking, sensor
performance, or image acquisition.** Qualification is synthetic and Linux LP64
only; it does not exercise a real provider or hardware. The TrackTask mock
emits four completed Return alternatives and long ASCII rejections; existing
private shared Return tests cover `BadPointer` and long multibyte rejection
descriptions. Private injection covers contradictory ownership and malformed
diagnostics that the compiled TrackTask scenarios do not emit.

## Qualification evidence

Starting main: `af80237c9e6fa5eeca40687e8c579de89dbb9c4b`, tree
`1cff5fe30fc11772a5db4d0ddb48709924dde0a4`. PR #265 was confirmed merged and
ancestral. The open ScanPerformanceReport PR #268 did not overlap the safe
Rust files. The independently built production baseline had 356 versioned
exports, matching `native/src/exports.map`. The sorted versioned-name list had
SHA-256 `153e87083d51d3ce0d304d2627c4c757f3338360c797efc9d626e12d208b97ed`.
The baseline locked Scheduling run passed 16 private tests, 75 compiled-mock
scenarios and six C11/Rust ABI tests. C2 ModeCommand passed seven private and
nine compiled-mock tests, and the native Scheduling command/foundation filter
passed 151 tests.

Focused private tests exercise conversion for every active count, including
invalid counts, and the compiled mock compares all fields with zero, partial,
and full active counts. Lifetime scenarios use promise release and final-owner
notifications rather than sleeps. The delivery PR records exact Git identities,
actual commands and exit statuses, ABI comparison, local matrix and repetition
results, and the separate hosted workflow outcomes.
