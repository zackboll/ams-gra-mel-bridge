# RUST-IR-027 — Safe Rust Scheduling prioritized track-list submission

Safe Rust now exposes the upstream `SchedulingChannel::send(PrioritizedTrackListCmd)`
through the [existing native ABI](irmel-ada-026-prioritized-track-list.md). It
extends the Scheduling foundation and the AbortTask, StareTask, ScanTask and
[TrackTask](rust-ir-026-scheduling-track.md) bindings. There is no native,
raw `ams-mel-sys`, vendor, Ada, Python or authoritative Ada coverage change,
and no tracking algorithm, scheduling policy, provider-specific code or
hardware integration.

## Coverage delta

| Upstream element | Before | After (safe Rust) |
| --- | --- | --- |
| `SchedulingChannel::send(PrioritizedTrackListCmd)` | raw sys only | `SchedulingChannel::send_prioritized_tracks` |
| `PrioritizedTrackListCmd` | raw sys only | `SchedulingPrioritizedTrackListCommand` |
| `TrackData` | raw sys only | `SchedulingTrackData` |
| `RangeAzEl` | raw sys only | `RangeAzimuthElevation` |
| `Task` (as a `TrackData` field) | raw sys only | `TaskKind` |
| `RequestFor<TrackListResponse>` | raw sys only | `TrackListRequest`, `TrackListResult` |
| `TrackListResponse` | raw sys only | `TrackListResponse` |

Safe Rust Scheduling remains partial. Still absent: all six Scheduling
metadata callbacks (TaskExecutingRep, ExecuteTaskAck, SchedCreatedRep,
UpdateTrackListResponse, TaskEvents, ScanPerformanceReport) and inherited
Buffer registration. The structured inventory `docs/irmel-ada-coverage.json`
tracks safe Ada coverage only. This Rust-only change does not alter its scope,
so it and its generated report are unchanged.

## Public API

`ams_mel_ir` and `ams_mel` export the same concrete types, as checked at compile
time in `rust/ams-mel/tests/ir_crate_boundary.rs`:

```rust
// On SchedulingChannel (Enabled only):
pub fn send_prioritized_tracks(
    &mut self,
    command: &SchedulingPrioritizedTrackListCommand,
) -> Result<TrackListRequest, Error>
```

- `SchedulingPrioritizedTrackListCommand`: `schedule_time_ns: i64`,
  `time_to_live_ns: i64`, `command_id: u32`, `track_count: u32`, and an owned
  `tracks: Vec<SchedulingTrackData>`.
- `SchedulingTrackData`: all thirteen upstream `TrackData` fields (below). It
  is not `SchedulingTrackTarget` (`TrackTaskData`), which has one ID and two
  azimuth/elevation pairs inside the fixed 255-entry TrackTask array.
- `RangeAzimuthElevation`: four independent binary64 components. The existing
  two-component `AzimuthElevation` is not equivalent and is not reused.
- `TaskKind`: all seventeen published `Task` values, `NoTask` (0) through
  `Reserved6` (16). Neither the `NumTaskTypes` count sentinel (17) nor unknown
  values can be constructed. Safe Rust had no existing `Task` type.
- `TrackListResponse`: `None`, `Rejected`, `RejectedExpired`, `Accepted`.
- `TrackListResult`: `Completed { response }` or
  `Rejected { code, description: Vec<u8> }`, with `description_bytes()` and a
  non-lossy `description_utf8()` view that reports invalid UTF-8.
- `TrackListRequest`: unique observer with `wait(timeout_ms)`, consuming
  `close()` and best-effort Drop. It is neither `Send`, `Sync` nor `Clone`.
  A `compile_fail` doctest shows that it cannot be used as a `ReturnRequest`.

`Default` values equal the upstream defaults (zeros, `false`, `NoTask`).

## Field mapping

| Upstream getter | Rust field | Native `ams_mel_ir_track_data_v1` |
| --- | --- | --- |
| `getTimestamp()` (`nanoseconds`) | `timestamp_ns: i64` | `timestamp_ns` |
| `getTrackId()` | `track_id: i32` | `track_id` |
| `getIrstPriority()` | `irst_priority: u32` | `irst_priority` |
| `getReservedPriority()` | `reserved_priority: u32` | `reserved_priority` |
| `getIrstPrecedence()` | `irst_precedence: u32` | `irst_precedence` |
| `getReservedPrecedence()` | `reserved_precedence: u32` | `reserved_precedence` |
| `getIsSkippable()` | `is_skippable: bool` | `is_skippable` (0 or 1) |
| `getMaintainOutsideFOS()` | `maintain_outside_fos: bool` | `maintain_outside_fos` (0 or 1) |
| `getIrstTrackId()` | `irst_track_id: i32` | `irst_track_id` |
| `getPosition()` (`RangeAzEl`) | `position` | `position` |
| `getVelocity()` (`RangeAzEl`) | `velocity` | `velocity` |
| `getTask()` | `task: TaskKind` | `task` (0 through 16) |
| `getCommandID()` | `command_id: u32` | `command_id` |

`RangeAzEl::{range, az, el, rangerate}` map to `range_m`, `azimuth_rad`,
`elevation_rad` and `range_rate_mps`. The command's `getScheduleTime()`,
`getTimeToLive()`, `getCommandID()`, `getTrackCount()` and `getTrackData()`
map to its five Rust fields; the native span carries the vector.

`track_count` and `tracks.len()` are independent: neither constrains the
other, an empty vector is valid, and there is no 255-entry limit. Entries keep
their order, duplicate IDs, signed extrema, full-width unsigned values and
binary64 bit patterns, including signed zero, infinities and NaN payloads.
Rust does not sort, deduplicate, clamp, normalize, or infer epochs or units.

## Marshalling and submission

`send_prioritized_tracks` fallibly reserves exactly one `AmsMelIrTrackDataV1`
per entry with `try_reserve_exact`. It initializes every field in safe code
before any native call. Allocation failure is `ErrorKind::InternalError`, with
no dispatch. The span points to that storage, or is `NULL` with size zero for
an empty vector, as the ABI requires. The storage lives on the submitting
frame until the synchronous call returns. Native code validates and copies
the complete command before provider entry. The returned request borrows
neither the command, its vector, the channel nor the Session. Native code
rejects values that safe callers cannot construct (task 17 or above, Boolean
values above 1) before dispatch; tests inject them through raw records.

Submission follows the existing Scheduling request convention through a typed
guard. The output slot starts null and native submission runs exactly once.
A request is published only for well-formed `AMS_MEL_OK` with a non-null
owner. An unexpected owner on failure or malformed success gets exactly one
best-effort cleanup. Rust never replays submission to get a larger
diagnostic. Opening attaches without enabling; Attached, Failed and Closed
channels refuse. Rust does not implicitly enable, retry, register metadata or
replay. A submission error can occur after dispatch, for example when request
publication fails.

## Typed completion and binary rejection descriptions

All four `TrackListResponse` values are successful completed provider
payloads (`TrackListResult::Completed`). They are distinct from:

- `TrackListResult::Rejected`: a MEL `ErrorOr` error with its exact
  `MelErrorCode` and exact description bytes.
- Native validation and admission errors returned by submission.
- `ErrorKind::Timeout`, after which the request remains usable.
- Provider exceptions, invalid futures, null or unowned results, unknown
  receipt values, deferred cleanup failures and other malformed output.

For `AMS_MEL_COMMAND_REJECTED`, this request's ABI defines
`diagnostic_required` as the description length plus one final terminator.
Rust validates only that final terminator, preserving earlier NUL bytes and
invalid UTF-8, and accepting empty and long descriptions. A description larger than the
512-byte initial buffer is fallibly allocated and retrieved once with
`wait(0)` from the cached terminal result. The status, both result fields and
the required length must stay unchanged; otherwise Wait fails with
`ProtocolInconsistency`. Zero or oversized lengths, a missing terminator,
unknown receipt or MEL error values, a successful result carrying a
diagnostic or error code, and contradictory re-reads are all errors. Other
statuses keep the ordinary UTF-8 contract, which rejects embedded NUL and
invalid UTF-8. Other request families' diagnostic semantics are unchanged.

## Ownership and provider retention

`wait(0)` polls. Timeout, request Close and Drop never cancel provider work.
Close consumes the observer and attempts native Close exactly once. Drop makes
one diagnostic-free attempt for a remaining observer. `&mut self` serializes
Wait against Close. An admitted request survives channel and Session closure.
Its completion graph holds the Session admission permit and provider code
until native retirement; only then can the provider unload. When deferred
detach fails, native code reports the failure and conservatively retains the
graph, so the mock is never unloaded.

`TrackListResponse` is this future's receipt. `UpdateTrackListResponse` is
separate callback metadata; this task does not register, synthesize or
correlate it. A private test opens the metadata stream through the raw ABI.
A matching `Accepted` callback neither completes nor changes the cached
`Rejected` receipt, and completion queues no metadata.


## Synthetic mock example

From the repository root, after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_prioritized_track_list
```

The [example](../rust/ams-mel-ir/examples/scheduling_prioritized_track_list.rs)
uses only public safe Rust (`#![forbid(unsafe_code)]`) with the compiled
`sched-prioritized-accepted` mock. It explicitly enables the channel and
builds two complete entries with `track_count = 3`. It submits once, drops the
command, and closes the channel and Session before waiting on the independent
request. Output:

```text
Submitting track_count=3 with 2 stored entries
Mock provider receipt: Accepted
A receipt does not establish physical tracking or schedule execution.
```

**A receipt, including `Accepted`, does not establish physical tracking or
schedule execution.** Qualification is synthetic and Linux LP64 only. It
exercises no real provider or hardware.

## Tests

Private tests (`rust/ams-mel-ir/src/ir_scheduling/tests/prioritized.rs`, 12):

- All 17 `TaskKind` values equal the published constants 0 through 16; the
  defaults match upstream.
- Each scalar and all eight `RangeAzEl` components, compared by bit pattern,
  for vectors of length 0, 1, 3, 255, 256 and 4,097 whose `track_count`
  differs (0, 999, `u32::MAX`, 1, 2). Every
  case also checks the exact-size reservation and empty-span `NULL`.
  Reverse order and duplicate IDs are preserved.
- Injected track-storage allocation failure: `InternalError`, no dispatch,
  input unchanged.
- One submission with a null-initialized slot and stable storage (300 entries).
  Null success is a protocol error.
- Unexpected owners from eight malformed or failing submissions are real,
  admitted handles. Each gets exactly one cleanup through a thread-local
  counter, with no replay.
- Native validation of task 17, `u32::MAX` and Boolean values 2 and
  `u32::MAX`, via raw records, before dispatch. Admission is not consumed.
- Independence from `UpdateTrackListResponse` metadata (described above).
- Scripted Wait: the four receipts. MEL codes 0–8 with empty, NUL-only,
  embedded-NUL plus 0xff (the native fixture), invalid UTF-8, multibyte,
  exact-fit (511-byte), one-over (512-byte) and 1,536-byte binary
  descriptions; the larger ones are re-read with `wait(0)`.
  Ordinary UTF-8 statuses, including a long one. Timeout without re-read.
  Seventeen malformed or contradictory outputs, including all four
  re-read disagreements. Description allocation failure.

Compiled-mock scenarios (`rust/ams-mel/tests/ir_scheduling/prioritized.rs`,
26 isolated subprocesses on existing `sched-prioritized-*` fixtures):
Attached/Failed/Closed refusal. Provider-recorded fidelity of all 5 + 19 × n
getter words for lengths 0, 1, 3, 256 and 4,097 with mismatched counts and
swapped time extrema, including command mutation and drop after submission.
The four receipts. The exact 1,029-byte binary MEL error. Null, unowned and
unknown receipts. Send and future exceptions, and an invalid future.
Same-channel reentry. Native preparation, pre-send allocation, after-claim,
worker-launch and worker-detach failures. Survival of channel-first and
Session-first closure. Observer Close and Drop without cancellation.
Admission exhaustion and release. Publication failure without retry.
Deferred detach failure retaining the graph and DSO. Provider unload is checked
after retirement. Ordering uses mock release (family 19) and TrackList
final-owner notifications (probe family 12), not sleeps. Failpoint variables
are set once before any native thread starts and never restored while a mock
thread can read them, preserving the NATIVE-QA-001-R1 correction.

The compile-time crate-boundary test checks type identity for all seven new
types. Six new doctests cover the command, the result, and `compile_fail`
checks for `Send`, `Sync`, `Clone` and `ReturnRequest` substitution. Existing
fixtures were sufficient, so no native test support was added.

Eleven deliberate source mutations each failed the focused tests in a
disposable copy and were never committed. They were: position/velocity swap,
dropped range rate, count derived from length, Boolean swap, reversed order,
missing terminator check, missing re-read length check, missing null-owner
check, accepted unknown MEL code, lossy UTF-8 descriptions and Drop without
cleanup. The unmutated copy passed.


## Qualification evidence

Starting `origin/main`: `7a7520ea91c5917d6e32cd905950220ad70d1dbc` (tree
`ae830b0b963763c308d27ebd54282ac607dcb9a8`). It contains PR #269 (merge
`1497d58bb36d152dc425437f9fde5c84dddd704b`) and PR #274 (the base itself).
Open PRs #277 (Python) and #279 (documentation CI) touch no Rust or native
files. PR #280 (Ada Buffer registration) edits a different doc comment in
`ir_scheduling.rs` and appends a scenario to `tests/ir_scheduling.rs`, with
no semantic overlap. No other RUST-IR-027 or prioritized-list Rust branch
existed.

Before publication, `origin/main` had advanced to
`cd687db92544d654abab639b60caeb9519e20002` (tree
`fe5807c27b27def81c6c98fd83ea2c850539cd53`) through #280 and #277 (Python).
Merging it was conflict-free. #280 changes native Scheduling Close and
Enable around Buffer registration, but not the prioritized-list ABI, request
or exports. Its Rust edits compose with this task as described. Because the
native sources changed, the integrated commit was qualified again; see
[integrated delivery](#integrated-delivery-qualification). Inspected blobs
match IRMEL-ADA-026: `SchedulingChannel.h` `f11932ac`,
`PrioritizedTrackListCmd.h` `d8ff82d6`, `TrackData.h` `d019a525`,
`TrackListResponse.h` `39172d49`, `CommonIR_MEL.h` `0fc9bd51`,
`RangeAzEl.h` `3869b8bc`. Also inspected were `abi.h` `e34e41e5` and
`ir_prioritized_track_list.hpp` `34ce5d9b`.

Host: Linux 6.12 x86_64 LP64 with GCC/G++ 14.2.0, Clang 19.1.7, CMake 3.31.6,
Ninja 1.12.1, Cargo/rustc/rustdoc 1.98.1, Clippy 0.1.98, rustfmt 1.9.0, GNU
ld 2.44, Python 3.13.5, Git 2.47.3, Alire 2.1.1, and Alire's GNAT 16.1.0 and
GPRbuild 26.0.1. Every native configuration used its own build directory.
Each Cargo run used its own `CARGO_TARGET_DIR`, with
`AMS_MEL_NATIVE_LIB_DIR`/`AMS_MEL_TEST_PROVIDER_DIR` pointing to that tree's
`lib` and `test-providers`.

### Baseline (unchanged base, `make test-native` GCC Debug tree)

| Command | Result |
| --- | --- |
| `make test-native` | exit 0; 1,093/1,093 |
| `cargo test --locked -p ams-mel-ir --lib ir_scheduling` | exit 0; 21 passed |
| `cargo test --locked -p ams-mel --test ir_scheduling` | exit 0; 97 passed, 1 ignored (`scenario_child` entry) |
| `cargo test --locked -p ams-mel-sys --test scheduling_abi` | exit 0; 6 passed, including `scheduling_prioritized_track_list_abi` |
| `cargo test --locked --workspace` | exit 0; 789 passed, 16 ignored, 0 failed (65 doctests) |

### Feature on the starting base

This section covers the implementation commit
`c98f4d35ddaaf6339d1545a341ef5df6d8debe20` (tree
`1fe819a5557cdf46e2eb1034e246b2aca7cb7625`), on the starting base. Later
commits add only this document and the merge of `main`.

| Command | Result |
| --- | --- |
| `cargo test --locked -p ams-mel-ir --lib ir_scheduling` | exit 0; 33 passed (21 + 12) |
| `cargo test --locked -p ams-mel --test ir_scheduling` | exit 0; 123 passed (97 + 26), 1 ignored entry |
| `cargo test --locked -p ams-mel-sys --test scheduling_abi` | exit 0; 6 passed against the compiled C11 probe |
| `cargo test --locked -p ams-mel --test ir_crate_boundary` | exit 0; 2 passed |
| 20 repeats of `cargo test -p ams-mel --test ir_scheduling prioritized::` | 20/20, 26 passed each |
| `cargo run --locked -p ams-mel-ir --example scheduling_prioritized_track_list` | exit 0; output above |
| `cargo test --locked --workspace` and `make test-rust` | exit 0 each; 833 passed, 16 ignored, 0 failed (71 doctests) |
| `cargo check --locked --workspace --all-targets` | exit 0 |
| `cargo clippy --locked --workspace --all-targets -- -D warnings` | exit 0 |
| `cargo fmt --all -- --check` | exit 0 |

The 16 ignored tests are the existing subprocess entry points and opt-in
reference-provider checks, and are not counted as passes.

Rust documentation: `cargo doc --locked --no-deps -p <crate>` with
`RUSTDOCFLAGS='-D warnings --deny rustdoc::broken_intra_doc_links --deny missing_docs'`
exited 0 for `ams-mel-common`, `ams-mel-ir`, `ams-mel-rf` and `ams-mel`.
`ams-mel-sys` exited 0 with `-D warnings --deny rustdoc::broken_intra_doc_links`.
Its pre-existing raw declarations (2,550 items, none from this task) lack field
docs, so `missing_docs` was not denied there, as in the pinned
publication's `--warn missing_docs`. All seven types and
`SchedulingChannel::send_prioritized_tracks` appear on the generated pages for
both `ams_mel_ir` and `ams_mel`.

### Release, Debug and native matrix

`cmake -G Ninja -S native -B <tree> -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release`
with GCC or Clang, then `cmake --build`, exited 0 for both compilers. In each
tree, `ctest -R '^(ir_scheduling_|channel_disable)'` passed 371/371 (exit 0),
including all 25 `ir_scheduling_prioritized_*` cases. Against each Release
tree, Cargo `--release` and Debug profiles passed 33 private, 123
compiled-mock and 6 raw ABI tests (12 runs, all exit 0). Results from the GCC
Debug `make test-native` tree are above.



### Clang ASan/UBSan

```sh
flags='-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan'
cmake -G Ninja -S native -B "$asan" -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  "-DCMAKE_C_FLAGS=$flags" "-DCMAKE_CXX_FLAGS=$flags"
export LD_LIBRARY_PATH="$(clang -print-resource-dir)/lib/linux"
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
```

Address and undefined-behavior findings were fatal, with no suppressions.
Leak detection was off because ownership-uncertain fixtures intentionally
retain provider graphs, as in RUST-IR-026 and NATIVE-QA-001. No leak-freedom
claim is made.

| Run | Result |
| --- | --- |
| `ctest -R '^ir_scheduling_prioritized'` | exit 0; 25/25 |
| `ctest -R '^(ir_scheduling_\|channel_disable)'` | exit 0; 371/371 |
| Full `ctest` (1,093 registered; JUnit: none skipped or disabled) | exit 8; 1,087/1,093 |
| Mixed: uninstrumented Rust tests, preloaded Clang ASan runtime, ASan+UBSan facade/mock | exit 0; 33 private, 123 compiled-mock |
| Rust-instrumented (`RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address`, `--target x86_64-unknown-linux-gnu`) on the GCC Debug tree | exit 0; 33 private, 123 compiled-mock, example |

The six full-suite failures are the separately tracked baseline findings
recorded by NATIVE-QA-001. Five are RF guard-page cases
(`rf-product-rx-large-registration-throw-active`,
`rf-product-rx-large-mid-callback-close`,
`rf-product-rx-extra-large-registration-throw-active`,
`rf-product-rx-extra-large-mid-callback-close`,
`rf-product-rx-extra-large-pages`), where ASan intercepts the intentional
fault in `native/tests/mock_rf_provider.cpp`. The sixth is
`ir_track_metadata_contract`: UBSan reports the invalid `HotRegionTypeEnum`
value 4 at `HotRegion.h:47:17`. None is in Scheduling, no native source
changed, and none counts as a pass.

The mixed run's executables link the instrumented `build-asan/lib` through
`DT_RUNPATH`; `nm -D` shows `__asan_report` and `__ubsan_handle` imports in
the facade and mock. A first attempt instrumented Rust while linking the
`-shared-libasan` facade. It aborted at start-up with "incompatible ASan
runtimes", so three Cargo invocations exited 1 before any test ran. It is not
counted; the two compatible configurations above replaced it.

### Production ABI

`cmake -G Ninja -S <base|feature>/native -B <tree> -DAMS_MEL_BUILD_TESTS=OFF
-DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++`
followed by `cmake --build` exited 0 for both trees. Both
`libams_mel_c.so.0` files have SONAME `libams_mel_c.so.0` and identical bytes
(SHA-256 `793074a00c947528b27e7f9657bf743ddd9f24f08a8977517e2b76d8230750af`).
Each has 362 defined `AMS_MEL_0.1` exports, exactly matching
`native/src/exports.map`, and no test symbols. Their sorted `name type
binding visibility` inventories from `readelf --dyn-syms --wide` are identical
(SHA-256 `011d2010062cc81afb0eb9d5674be41793d7a29db53c0ad687bed35f426351e5`).
These starting-base production builds used system GCC 14.2.
**Native ABI delta: zero.**

### Integrated delivery qualification

Tested commit: merge `caef4196fe359c6914624387fdb46f7511b2e445` (tree
`1b265b693fbaa4f90b3d794fe28290e878043d26`) of `main` `cd687db9` into the
feature. The commit that publishes this record changes only this document.
Integrated `main` adds one Scheduling compiled-mock scenario (from #280), and
the native suite grows to 1,117 cases.

| Command (integrated commit) | Result |
| --- | --- |
| `make check`, with Alire's GNAT 16.1.0 and GPRbuild 26.0.1 prepended to `PATH` for Ada (native trees still configured with system GCC 14.2 through `cc`/`c++`) | exit 0; build-tree isolation, native 1,117/1,117, Ada formatting, smoke tests, examples, final newlines, `git diff --check` |
| `make test-policy` | exit 0; 14 suites, 339 tests, all OK |
| `make check-ir-api-coverage` | exit 0; 127 headers, 148 operations, 93 regression tests (`safe_ada` 66, unchanged by this task) |
| `python3 scripts/check_final_newlines.py` | exit 0 |
| `python3 scripts/check_doc_source_integrity.py` | exit 0; 825 vendor files, 8 workflows |
| `git diff --check cd687db9 HEAD` | exit 0 |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | exit 0 each |
| `make test-rust` | exit 0; native 1,117/1,117, then 834 passed, 16 ignored, 0 failed (71 doctests) |
| Focused Rust on the `make check` tree | exit 0; 33 private, 124 compiled-mock (97 + 1 + 26), 6 raw ABI |
| 20 repeats of the 26 prioritized scenarios | 20/20 |
| Example | exit 0; same output |
| `cargo check`, `cargo clippy -- -D warnings`, `cargo fmt --check` | exit 0 each |
| Per-crate `cargo doc` with the flags above | exit 0 for all five crates |
| GCC 14.2 Release and Clang 19.1.7 Release trees: `ctest -R '^(ir_scheduling_\|channel_disable)'` | exit 0; 371/371 each |
| Cargo Debug and `--release` against each Release tree | exit 0; 33 / 124 / 6 in all 12 runs |
| Clang ASan/UBSan: prioritized, Scheduling+Disable | exit 0; 25/25, 371/371 |
| Clang ASan/UBSan: full `ctest` (1,117 registered, none skipped) | exit 8; 1,111/1,117, the same six baseline findings as above |
| Mixed (uninstrumented Rust, ASan+UBSan facade/mock) and Rust-instrumented ASan | exit 0; 33 private and 124 compiled-mock each; example exit 0 |

The integrated production ABI was compared in GCC 14.2 Release builds of
`main` `cd687db9` and of the integrated commit. Both have SONAME
`libams_mel_c.so.0` and identical bytes (SHA-256
`e6cc95a23d7ab4a1b00e7be63675a5a1d5d1de77c55e0852d18a7e08f326a9af`).
Each has 362 exports matching `exports.map`, with no test symbols, and the
same inventory SHA-256 `011d2010…51e5` as the starting base. **Native ABI
delta relative to current `main`: zero.**

A first GCC Release attempt accidentally used Alire's GCC 16.1.0. The
qualification script had prepended Alire's toolchain to `PATH` for the Ada
gates, so the unqualified `gcc`/`g++` resolved there. The build exited 1 at
`tests/binary_modulations_header_probe.cpp`. GCC 16's `-Werror=array-bounds`
reports `__builtin_memcpy` forming offset 8 in libstdc++ `stl_algobase.h`.
Downstream steps therefore had no executables (exit 8/101); they are not
counted. The same probe fails identically when building unchanged `main`
`cd687db9` with GCC 16.1.0 (exit 1), so this is a pre-existing GCC 16
warning-policy finding in an RF header probe outside this task. It is not
addressed here. The repository's GCC 14.2 lanes above passed. The Clang ASan
tree and the Clang Release tree used system Clang 19.1.7. Production builds
with GCC 16.1.0 of base and feature also have identical bytes (SHA-256
`7b93c6c5…ba0b`) and the same 362-export inventory.

### Pinned API documentation

With pinned GNATdoc 26.0.0, enhancer 0.1.8 and Rust 1.98.1, the current
documentation build ran from a clean, separate worktree of the tested commit:

```sh
export GNATDOC_PREFIX="$tools/gnatdoc-26.0.0"
alr -n -s "$tools/settings" -C docs/toolchain exec -- \
  sh -c 'cd ../..; make docs DOC_PYTHON=<enhancer-0.1.8>/bin/python'
```

It exited 0 with identity `caef4196…` / `1b265b69…` (`local-not-deployable`).
Rustdoc produced 1,814 HTML pages with no diagnostics in the four safe crates.
The pre-existing `ams-mel-sys` count of 2,550 `missing_docs` warnings is
informational under the pinned `--warn missing_docs` and unchanged by this
task. In `published/rust`, all seven new types and the
`method.send_prioritized_tracks` anchor on `SchedulingChannel` are present
under both `ams_mel_ir` and `ams_mel`. A first attempt with a stale 0.1.0
enhancer interpreter failed the build's own version check ("enhancer version
mismatch", exit 1). It is not counted.

Hosted CI results are recorded in the pull request, not here.

## Limitations and unresolved semantics

- Synthetic mock only. No real provider, Squall, hardware, physical tracking,
  schedule execution or non-LP64 platform is qualified. A receipt is not
  evidence of any of these.
- The upstream header defines no relation between `track_count` and the vector
  length, no epoch for `schedule_time_ns`, `timestamp_ns` or
  `time_to_live_ns`, and no meaning for the reserved priorities, precedences
  or tasks. Rust infers none.
- Whether a provider retains or replays an admitted command, and how it
  correlates `UpdateTrackListResponse.commandID`, are provider-defined. This
  task neither observes nor relies on that behavior.
- Scheduling metadata reception remains unimplemented in safe Rust.
- No leak-freedom claim: leak detection was disabled for the intentionally
  retained fixtures, as in prior tasks.
- The six native sanitizer baseline failures listed above remain separate work.

Independent technical review and hosted CI are separate gates from this local
record. Review should check the field and span fidelity, the independent
count and length, the receipt versus MEL-error distinction, byte-exact
descriptions with consistent cached re-reads, one-shot cleanup, and the
lifetime and retention scenarios.
