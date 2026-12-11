# RUST-IR-031 — Safe Rust Scheduling UpdateTrackListResponse metadata reception

`SchedulingChannel::open_update_track_list(queue_capacity)` explicitly
registers the upstream `UpdateTrackListResponse` callback through the
[existing native ABI](irmel-ada-028-update-track-list-response.md). It returns
an `UpdateTrackListStream` with `is_open`, `receive(timeout_ms)`, `counters`
and `close`. Both `ams_mel_ir` and `ams_mel` export the same concrete
`UpdateTrackListResponse`, `UpdateTrackListStream`, `UpdateTrackListCounters`
and `UpdateTrackListOpenError` types.

Scheduling-specific safe Rust coverage is **8/11 → 9/11**. The two remaining
metadata families are `TaskEvents` and `ScanPerformanceReport`. No native
source, raw sys binding, vendor, Ada, Python, historical coverage prose or
authoritative Ada classification changes. Production ABI delta: **zero**.

## Fields and receipt semantics

| Upstream getter | Native field | Rust field |
| --- | --- | --- |
| `UpdateTrackListResponse::getCommandID()` → `std::uint32_t` | `uint32_t command_id` | `command_id: u32` |
| `getTrackListResponse()` → `const TrackListResponse&` | `ams_mel_ir_track_list_response_t response` | `response: TrackListResponse` |

| Native value | Upstream | Rust `TrackListResponse` |
| ---: | --- | --- |
| 0 | `None` | `None` |
| 1 | `Rejected` | `Rejected` |
| 2 | `RejectedExpired` | `RejectedExpired` |
| 3 | `Accepted` | `Accepted` |

The report reuses the existing `TrackListResponse` enumeration from
[RUST-IR-027](rust-ir-027-prioritized-track-list.md). No equivalent enum is
added. The checked conversion in `prioritized.rs` now takes the name of its
native source, so diagnostics identify either `native wait` (typed Wait text
unchanged) or `Scheduling UpdateTrackListResponse view`. `Rejected` and
`RejectedExpired` are valid metadata values, not MEL errors or malformed input.
Any other discriminator gives `ProtocolInconsistency` for the whole report.
Command IDs are copied verbatim: zero, `u32::MAX`, high-bit, duplicate and
numerically out-of-order IDs are preserved and never correlated.

The native view is eight bytes, alignment four, offsets 0 and 4. That layout
is checked by the existing raw test. The public Rust report is an owned
`Copy` value, not an FFI record, and contains no pointer or borrow.

## Ownership reuse

`update_track_list.rs` supplies only the six existing raw operations and a
two-field copy to the shared private helpers in `metadata.rs`: `Owned`,
`EventOps`, `open_owned`, `receive_owned`, `counters_with` and `OpenFailure`.
No unsafe ownership logic is duplicated. Consequently:

- Open calls native once, publishes the stream only when status, provider
  Return and owner agree, and gives one cleanup to an unexpected owner. The
  open error exposes the native/safe `Error` and the actual recognized
  provider `CommandReturn` independently; unpublished or unknown Returns are
  `None`.
- Receive guards the event immediately, validates and copies the view, then
  releases the event exactly once, including after a conversion failure.
- Stream and event handles are cleared before release, so Close and Drop
  never retry an uncertain release.

The stream is neither `Send`, `Sync`, `Clone` nor `Copy`, and borrows neither
Scheduling nor Session.

## Registration, queue and lifetime

These remain native behavior and are unchanged:

- Explicit one-shot registration while Attached or Enabled; zero capacity
  fails locally without consuming it. Any provider attempt consumes it,
  including refusal, unknown Return and exception. Synchronous delivery during
  registration, including Scheduling capability reentry, is supported.
- An independent bounded FIFO drops valid incoming reports when full and never
  evicts. Malformed input (null payload or unknown receipt) is counted
  independently of saturation. A native snapshot allocation failure rejects
  one report. The three `u64` counters saturate and are not reset by reads.
- Scheduling Close stops admission. Queued reports drain before
  `StreamStopped`, or `ProviderFailed` after failed cleanup. Stream Close
  discards unread reports and deactivates consumption without unregistering.
  Native provider retention and drainage of admitted payload reads are
  unchanged. Returned reports remain valid after every native owner and the
  provider DSO are released.

## Independence

ExecuteTaskAck, TaskExecutingRep, SchedCreatedRep and UpdateTrackListResponse
have separate registration attempts, queues, counters and stream closure.

The UpdateTrackListResponse callback and the `TrackListRequest` future are
separate upstream mechanisms. Registration submits nothing and submission
registers nothing. Matching command IDs neither complete nor change a pending
request, request completion enqueues no metadata, metadata cannot change a
cached receipt, and stream Close does not cancel a pending request. No
correlation, scheduling algorithm, automatic response or provider behavior is
added. A provider receipt — metadata or future — is not independent proof of
task execution, schedule feasibility or physical sensor behavior.

## Example

From the repository root after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_update_track_list
```

The public-only example uses `sched-update-sync` while Attached, with no Enable
or request. It receives the four synchronously delivered reports, prints the
counters, then closes the stream, channel and session in order. Finally, it
prints the retained receipts `None`, `Rejected`, `RejectedExpired` and `Accepted`.

## Verification scope

Five private tests cover the conversion. Four go through `receive_owned` with
a live scripted event and assert exactly one release. They cover all four
receipts with zero, maximum, high-bit, duplicate and out-of-order IDs, and
both rejections as values. Unknown discriminators 4, 5, `0x8000_0000` and
`u32::MAX` each reject the whole report, after which a valid report converts.
They also show the report stays valid after its event is released. The fifth
test calls the shared conversion directly to check both diagnostic sources,
including the unchanged Wait text. Shared-helper hostile-output tests from
RUST-IR-028 are reused, not duplicated.

Thirteen compiled-mock subprocess scenarios cover:

- Attached registration with capability reentry and synchronous delivery.
- Enabled registration, zero capacity and repeated attempts.
- Refusal by Fail, NotSupported, NotImplemented and BadPointer; unknown
  Return; and exception.
- FIFO saturation without eviction; unknown and null payloads counted while
  full; and native snapshot allocation failure and recovery.
- Four-family coexistence with independent closure.
- Parent-first closure, queue drainage and owned reports after provider unload.
- Direct failed detach and retry.
- Deferred cleanup, including failed detach, behind a matching-ID CommsTest
  request.
- `sched-prioritized-update-independent`, showing that the stream and
  `TrackListRequest` never complete, change, enqueue into or cancel each
  other.

The existing deterministic mock hooks and completion-owner barriers order
teardown. No delays are used, and environment variables are unchanged while
mock threads run. Native counter saturation, blocked Receive wakeup,
overlapping callbacks and admitted-copy teardown remain covered by the
existing 16 CTest cases. Four compile-fail ownership doctests, one owned-value
doctest and a concrete crate-boundary identity test cover the public API.

Qualification uses the compiled mock on Linux x86-64 only. No real provider,
Squall, hardware, ThreadSanitizer, general callback quiescence or non-LP64
target is qualified.

## Source identities and production ABI

- Starting and incorporated `origin/main`: PR #292 merge
  `e3f5bcdcd4768ca411fcdfb5eea5ed7e8febfd17` (tree
  `225af7765766ffae720c8309f04e1a5e5d5ec0a5`). It remained current through
  qualification. Open PRs #290 (Python) and #293 (Ada Track) do not touch
  this feature's files.
- Qualified source: `9654517e4f0f2a63892b232a497c1ac9c0cf9968` (tree
  `a0d7b25a74b8fb0daaa240863dd177240aec71e3`). Native tree, unchanged from
  RUST-IR-030 and main: `d30ef5e91984f74f04cd079425712f3f635df0ac`.
- Native artifacts were reused, not rebuilt. They are the RUST-IR-030 GCC Release, Clang
  Debug/Release, Clang ASan/UBSan and two production trees. Their caches record
  that task's worktree at the identical native tree. Toolchains
  (GCC 14.2, Clang 19.1.7) and instrumentation flags are unchanged, and that
  worktree is clean. `make check` separately rebuilt this worktree's
  `native/build-tests` for `make test-rust` and the Python tests.
- Production DSO: SHA-256
  `841ad070d5cbfcfe1939face11c0323045f615d5f91ca1023f624562397157b3`.
  It has 362 exports at `AMS_MEL_0.1` (including the six
  `ams_mel_ir_scheduling_update_track_list_*` functions), no test exports and
  SONAME `libams_mel_c.so.0`. It matches the base inventory, and
  `git diff origin/main` is empty for `native` and `rust/ams-mel-sys`.
  Production ABI delta: **zero**.

Local evidence (runner, identities, status files with exit codes, logs and
export inventories) is in `/home/zboll/git/ams-rust-ir-031-evidence/`.
Rust 1.98.1 was used.

## Local qualification

| Gate | Result |
| --- | --- |
| `cargo test --locked -p ams-mel-sys --test scheduling_update_track_list_abi` | Passed on each of the three native trees, including the strict C11 layout probe. |
| CTest inventory | The `^ir_scheduling_update_track_list_` regex matches **zero** tests. The 16 cases, including `ir_scheduling_update_layout`, are registered as `^ir_scheduling_update_`, which qualification uses. |
| GCC Release, Clang Debug, Clang Release | Per tree: 16/16 UpdateTrackListResponse and 297/297 Scheduling CTest cases. Per profile: 59 private Scheduling Rust tests (5 new), 189 compiled-mock Scheduling tests (13 new) and 4 crate-boundary tests. One ignored subprocess entry point per suite. |
| Deterministic native lifetime repetitions | 160/160 on Clang Debug (8 cases × 20): sync, wake, unpin, close-during-copy, overlap, detach failure, four-family coexistence and request independence. |
| Deterministic Rust repetitions | 325/325 against GCC Release (13 scenarios × 25). |
| Clang ASan/UBSan (fatal) | 16/16 UpdateTrackListResponse and 297/297 Scheduling cases; 80/80 lifetime repetitions (8 × 10). |
| Rust ASan (`-Zsanitizer=address`) vs GCC Release | 59 private and 189 compiled-mock tests and the example passed. |
| Mixed: uninstrumented Rust vs sanitized facade/mock | 59 private and 189 compiled-mock tests passed. |
| `make check` | Exit 0: build-tree isolation, 1,259/1,259 native CTest, Ada format and full Ada smoke suite, newline and whitespace checks. |
| `make test-policy`; `make check-ir-api-coverage`; source integrity; final newlines; `git diff --check` | Exit 0 each. |
| No shared-contract delta | `git diff --exit-code origin/main` passed for native, Ada, Python, `ams-mel-sys`, `docs/coverage.md`, the Ada coverage inventories and `docs/reference`. |
| `make test-python` | Exit 0; 1,041 tests. |
| `make test-rust` and `cargo test --locked --workspace` | 945 passed, including 89 doctests; 17 ignored; none failed. |
| `cargo check`/`clippy -D warnings` (all targets); `cargo fmt --check` | Passed. |
| `cargo doc --no-deps` | Passed with `-D warnings`; the four safe crates also deny `missing_docs`. |
| Pinned `make docs` (GNATdoc 26.0.0) | Exit 0 at the qualified source. All four new types, `TrackListResponse` and `method.open_update_track_list` exist under both `ams_mel_ir` and `ams_mel` in `.doc-tools/current/published/rust`. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Exit 0 each. |
| Example | 4 callbacks, no drops or malformed reports; four retained receipts printed after closure. |

The first run of the docs HTML check exited 1. It checked the wrong output
directory (`_site/`) after `make docs` had succeeded. The rerun against the
actual directory is the result above. It is not a documentation failure and
is not counted as an earlier pass.

None of the documented qualification exceptions occurred in these runs. That
includes the Python KeepAlive/CameraProtect lifetime failures and the Ada
`bad_function_call` failure. That is not evidence that they are fixed. The
full native sanitizer suite was not rerun because the native tree and its
instrumented artifacts are unchanged. The six documented baseline
findings and the RF interval-event timeout recorded by
[RUST-IR-030](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings)
therefore remain unresolved, unsuppressed and not counted as passes.
