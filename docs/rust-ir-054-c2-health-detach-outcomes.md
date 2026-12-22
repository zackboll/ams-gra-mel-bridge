# RUST-IR-054 — Safe Rust C2 and Health detach outcomes

`ControlChannel::close_with_result(&mut self)` and
`HealthStatusChannel::close_with_result(&mut self)` extend the existing owners
without changing `close()` or `Drop`. Both return the shared
`(DetachResult, DetachObservation)` introduced by
[RUST-IR-053](rust-ir-053-track-detach-outcomes.md). They use the existing v1
native Close exports; the native adapter, provider fixtures and Rust sys
declarations are unchanged.

## Ownership and cleanup

| Native outcome | Safe Rust behavior |
| --- | --- |
| Already closed | `Absent / NotAttempted / NotObserved`; no replay. |
| Registered application Buffer | `Rejected / NotAttempted / NotObserved`; preserve the original owner and admission. |
| Immediate detach refusal or exception with retained cleanup | Preserve only the unchanged original slot for explicit Close retry. Refusal preserves the exact `u32`; exception carries no Return. |
| Successful immediate detach | `Consumed / Returned(0)`; cleanup may still report a sticky Disable failure. |
| Deferred Close | `Consumed / Pending` with a live observation. Refusal or exception can retain the native graph, but never returns a public owner for retry. |
| Uncertainty | Preserve the reported attempt and disposition, but disarm the safe owner. Never reconstruct it from an unexpected pointer. |

The common private slot helper checks the native status, owner slot, result and
observation together. A pre-admission `INTERNAL_ERROR` with untouched slots
(e.g. observation reservation failure) leaves the original owner usable. An
inconsistent output returns a protocol error, with the channel slot disarmed.
The shared decoder now permits `NotAttempted / Uncertain` for a retained C2
snapshot: C2 can fail internally before recording a detach attempt. The Close
helper does not accept that combination for Health or Track. It also distinguishes
Health's consumed immediate uncertainty without a ticket from Track's uncertain
ticket profile. The helper never retries or waits; legacy Close and Drop still
dispatch as before.

### Family-specific behavior

- **C2** uses the original Control/attachment after parent-first Session Close.
  It stops admission and defers physical cleanup behind the existing shared C2
  claim count (inherited and C2-specific requests). Base and optional receivers
  keep their native retirement behavior; cleanup releases the channel before
  waiting for in-flight callbacks on the receiver paths that drain. A deferred
  first snapshot has a clear Disable flag; the flag can become sticky in later
  snapshots. See the [native C2 contract](irmel-ada-056b-c2-detach-outcomes.md).
- **Health** also uses the original attachment. Inherited requests and admitted
  registrations can defer cleanup. Close stops LFStatus and common CommsTest
  admission and deactivates base and NUC reception; cleanup waits for an admitted
  LFStatus copy before Disable and detach. Successful detach releases the
  provider channel before the remaining bridge receiver drains. A refusal or
  exception fails the receivers without waiting for a callback that may still
  depend on the live channel. The initial pending snapshot can already report a
  sticky standalone Disable failure. See the
  [native Health contract](irmel-ada-056c-health-detach-outcomes.md).
- For both, native Close may repeat a still-owed Close Disable on explicit retry;
  a failed standalone Disable has already consumed that cycle's obligation and
  is not replayed. A nonzero `Return` or a provider exception does not establish
  that a retry is safe for an arbitrary provider; the Rust slot is kept only
  when this native owner authorizes it.

An observation owns only snapshot data and synchronization. `poll()` reads
without waiting for provider work; `wait(timeout_ms)` may return an incomplete
snapshot, including a known Return before cleanup is terminal. Observation Close
and Drop do not cancel or retry anything. Do not wait from provider reentry that
must return for cleanup to proceed. Uncompleted work may leave an observation
pending indefinitely. A terminal snapshot remains readable after successful
shutdown; neither provider Return nor cleanup alone guarantees callback
quiescence, DSO unload, Session shutdown or hardware state.

The [unsafe-forbidden example](../rust/ams-mel-ir/examples/c2_health_detach.rs)
uses existing synthetic profiles to exercise deferred Close and post-shutdown
observation in both families.

## Coverage and qualification boundary

The [append-only record](coverage/changes/rust/ir/rust-ir-054.json) updates
only the Rust `Control::detachChannel` limitation. The decision remains
`partial / mock_profile`. Track, C2 and Health have qualified typed outcomes
on their original attachments. Instrumentation, Scheduling, Image and
StackedImage typed outcomes, arbitrary Control/channel pairing, open rollback,
automatic Buffer-return observers, outbound Track, and real providers and
hardware remain out of scope. No representation or operation promotion,
denominator or exclusion change is requested.

The exact-main history-aware delta confirmed one limitation change and no other
decision or count changes. Rust IR remains **46/84 complete operations**,
**21/117 complete representations**, and **53/56 complete inherited exposures**.
The validator allows one primary ABI carrier for this Rust operation (Track);
the same record independently scopes both new safe methods, their regression
bodies, the shared slot and decoder controls, and the existing C2 and Health
Rust sys declarations with their transitive declaration reviews.

## Local qualification

Intake main was `8c189821b859315a3bf38d8ba5a78ecf058163fc`; the final base is
`33885153f0a0cd7a96c173f892ec8dd3a8910845` (tree
`da2d4e8d846855ef912c2826b6335c1f40976d66`, PR #381). That intervening merge
changed coverage and documentation inputs, not native or Rust inputs. Logs and
completion markers are in `/tmp/rust-ir-054-qualification`. Test commands below
use `/home/zboll/git/ams-rust-ir-054/rust/Cargo.toml` and locked, offline Cargo.

| Fresh check | Result |
| --- | --- |
| `cargo test -p ams-mel --test ir_c2_health_detach --test ir_track` | 35 C2/Health child scenarios through 3 test parents; 33 Track test parents, including the 15 typed-detach child scenarios. Two subprocess entries ignored by the top-level harness. |
| `cargo test -p ams-mel-ir --lib detach` and `--lib typed_close` | Both filters passed: shared decoder, family-specific validation and existing Track slot regression. |
| CTest `-R '^ir_(c2_detach_result_\|health_detach_result_\|detach_result_layout$)'` | 38/38 compiled C11 cases, including receiver retirement and Health LFStatus registration reentry. |
| Focused Rust ASan | Both integration binaries and both private filters passed, with `RUSTC_BOOTSTRAP=1`, `RUSTFLAGS=-Zsanitizer=address`, `--target x86_64-unknown-linux-gnu` and `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`. Native C++ and Rust std were not instrumented. Intentionally retained cases exit their isolated subprocess without certifying graph reclamation. |
| `cargo test --workspace` | 1,212 passed, 0 failed, 20 ignored, including doctests. |
| `cargo fmt --all -- --check`, `cargo check --workspace --all-targets`, `cargo clippy --workspace --all-targets -- -D warnings` | Passed. |
| `cargo doc --workspace --no-deps`; `cargo doc -p ams-mel -p ams-mel-ir --no-deps` | Passed with `RUSTDOCFLAGS='-D warnings'` for the workspace and `-D warnings -D missing-docs` for the safe crates. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed against exact #381 main; one Rust limitation change only. |
| `make generate-mel-api-coverage` twice | All ten reports were byte-identical. SHA-256 of the sorted per-report manifest: `f0066720a57df19bfd4df0bb4036cf8654691c837947c02fc0a1c9c2f60ab316`. |

The two initial focused Rust attempts found a missing private import and a test
that incorrectly expected the NUC queue to contain only one item. Both were
fixed before the successful runs. The tests use existing mock profiles and
completion barriers; in particular the existing C2 throw profile's ready
KeepAlive is parked at the facade completion boundary to exercise deferred
throw deterministically without changing the native fixture. C2's fixture
provides `UINT32_MAX` but not a separate high-bit pattern; Health qualifies
both `0x80000051` and `UINT32_MAX`, and both use the same exact `u32` decoder.
No command delivery API or new mock behavior was added.

### Native artifact reuse

The GCC 14.2.0 Debug, test-enabled CMake build at
`/tmp/native-qa-008-r2.1A9Dbj/native` came from clean QA-008 source commit
`6c8f0738d8e48b48d7093bf2efd8a6541cb88746`. Its `native` tree
`713334d767f8b49b56136150487f609e9355f62e` matches both intake and final main
and the candidate, including `native/src` (`2c33c9a72cf3eb6eab25ac94902cc52270829c5d`),
`native/tests` (`49fe206d651c850abe3544dc73b756cbce8ddfb3`), and
`native/CMakeLists.txt` (`3972eee2d190573c8886f4d0fb2d48dab31f2390`). The
facade and IR mock were reused. The selected C11 binaries, RF mock and
missing-symbol fixtures were built in that same CMake tree as needed. Cargo
used isolated copies: facade SHA-256
`e4d3ba45a1255396311c7173d0d016dae6b697cdc430f2c2b2b80aadef9c4c80` and
IR mock SHA-256 `e2baa6139b5b104c0095064dcfbc54d8b672863c46e97cc6e9028fcea66bb843`.
No fresh full native, Ada, Python or historical sanitizer matrix is claimed.

## RUST-IR-054-R1 — Deferred C2 pre-attempt uncertainty

PR #383 review found that the accepted `Retained / NotAttempted / Uncertain`
snapshot did not cover the corresponding deferred C2 path. In `ir_c2.cpp`,
deferred `cleanup` starts from `detach_pending` (`Consumed`). Once
`cleanup_unrecorded` takes the cell, it sets `NO_ATTEMPT` and copies the sticky
Disable flag. An exception before the provider call boundary (for example,
acquiring the metadata mutex) reaches the wrapper's catch, which preserves
`NO_ATTEMPT` and publishes `CLEANUP_UNCERTAIN` with the consumed disposition.
This is distinct from failure before taking the cell, when `abandon_deferred`
can publish `Consumed / Uncertain / Uncertain`.

The shared decoder now accepts `Consumed / NotAttempted / Uncertain` with
either valid Disable flag. The observation reader still requires `Consumed`
with a live cell and `Unknown` without one. The initial typed Close owner-slot
validation is unchanged: the new snapshot is not an initial result for C2,
Health or Track and cannot restore or retry an owner. Observation disposal
only releases result data. Legacy Close, Drop, native code, ABI declarations,
mock profiles and exact `u32` Return decoding are unchanged.

The new private synthetic regression failed with `ProtocolInconsistency`
before the decoder correction (Cargo exit 101). After the correction it
passes through both the general decoder and the same observation validator
used by `wait`. It preserves all fields, rejects mismatched observation slots,
and covers both Disable flag values. The separate initial Close control
rejects the exact tuple across all three families, checking both a cleared
and an unchanged native owner slot. No native failpoint was added.

R1 integrated `662d2beb64cdcfca7e497964a42183cf9c93801b` (PR #384). Its only
changes since the previous base are a CameraProtect Python test, its source-only
coverage record and its qualification note. Those inputs are taken unchanged
from main; they do not overlap the Rust evidence lineage. The native tree and
both reused artifact hashes match the preceding qualification. This revision
refreshes only the decoder, observation and focused test checkpoints in the
unmerged RUST-IR-054 record. The proposed decision is unchanged:
`partial / mock_profile` and the same limitation and counts.

Fresh locked/offline `cargo test -p ams-mel-ir --lib ir_detach::tests` and
`--lib typed_close` passed (4 and 3 cases respectively, with overlap).
`cargo test -p ams-mel --test ir_c2_health_detach --test ir_health --test ir_track`
passed (49 test parents, 3 ignored child entries). `cargo fmt --all -- --check`,
`cargo check --workspace --all-targets`, `cargo clippy --workspace --all-targets -- -D warnings`,
and both strict Rustdoc invocations above passed. Focused ASan with leak
detection passed the private filters and the typed C2/Health and Track suites.
The broader ASan invocation including the unchanged legacy `ir_health` suite
exited 101: its deliberate Drop-retention child completed its assertions but
LeakSanitizer reported 1,728 bytes in 15 allocations at process exit. The exact
legacy case on reviewed HEAD `37fe6f57e8af35564dbfa690a5db0a06da1a6c61`, with
the same native binaries and sanitizer settings, reproduced that report and
exit 101. No suppression or test change was made; this is not a claim that the
broader suite is leak-clean. The native compiler/sanitizer matrices and the full
Rust, Ada and Python suites were not rerun for R1.

R1 qualification logs and exit markers are preserved in
`/tmp/rust-ir-054-r1-qualification`, separately from the original qualification.
The PR qualification update records the exact delivered identities and results
for the policy, history-aware coverage, deterministic reports and pinned
documentation checks.
