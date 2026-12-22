# RUST-IR-053 — Safe Rust Track detach outcomes

`TrackChannel::close_with_result(&mut self)` returns an owned
`(DetachResult, DetachObservation)` on successful snapshot delivery, including
when the provider refuses or throws. The types are exported from `ams-mel-ir`
and re-exported from `ams-mel`. `close()` and `Drop` still call the legacy
entry point; their status, diagnostics, and best-effort cleanup are unchanged.
There is no new native entry point or teardown path.

## Close contract

The safe binding uses the existing [Track](irmel-ada-056f-track-detach-outcomes.md)
and [shared](irmel-ada-056-detach-outcomes.md) v1 contracts, as implemented in
the native facade and mirrored by the private Ada decoder and observation
owner. `DetachResult` is a copyable snapshot with independent owner
disposition, attempt, aggregate cleanup, and sticky `disable_failed` fields.

| Disposition | Meaning in safe Track |
| --- | --- |
| `Absent` | Already closed. No detach attempt or replay. |
| `Rejected` | The Buffer registration/operation guard refused Close without changing admission. The same public owner remains usable. |
| `Retained` | The native slot remained occupied after admission closed. Immediate refusal or exception with `DetachCleanup::Retained` leaves a Close-only owner for explicit retry. `DetachCleanup::Uncertain` instead disarms the safe wrapper, even if the slot was unchanged. |
| `Consumed` | No public owner remains. Cleanup can still be pending, or the native graph can be retained after a deferred failure or lost claim. There is no owner to retry. |
| `Unknown` | Empty or disposed observation; no disposition is known from that read. |

`DetachAttempt::Returned(u32)` preserves all bits of the upstream `Return`
(success is zero; nonzero is refusal). `ProviderException` carries no Return.
`Pending` precedes `InProgress` at the provider call boundary; a Return or
exception can be visible before cleanup is terminal. `Uncertain` is not
failure or success inferred from an absent Return. Cleanup uncertainty can
also follow a known Return or exception without erasing it. An empty or closed
observation reports `Unavailable`, not `NotAttempted`. A native delivery
error is distinct from the recorded provider outcome. Observation reservation
failure precedes admission changes; inconsistent outputs disarm Track rather
than reconstructing ownership from an unknown pointer or result.

The original Control and Track attachment are used even after parent-first
Session Close. Close still stops admission, retains queued metadata, and
defers physical teardown until the admitted Track claims retire. An explicit
retry after an immediate refusal or exception repeats an owed Close Disable.
A Close Disable failure remains sticky even if that retry's Disable succeeds.
A failed standalone Disable is never replayed. `Returned(0)` can therefore
coexist with `DetachCleanup::Failed`; the public owner is consumed in that
case. `disable_failed == false` does not prove there was a Disable call.

## Deferred observation

The ticket owns only a native result cell (values and synchronization), not
the provider, Session, channel, or Buffers. It outlives consumption and can
be read after successful runtime shutdown. `poll()` does not wait for
provider work; `wait(timeout_ms)` forwards the existing bounded read and can
return a pending snapshot rather than a timeout error. Do not wait inside
provider reentry that must return before cleanup can progress. A pending
attempt can stay pending indefinitely. Explicit observation Close and Drop
release only the ticket. They do not wait for teardown, cancel, or retry.
The observer is non-cloneable, `!Send`, and `!Sync`, consistent with existing
safe owners. Neither a successful detach nor a successful cleanup certifies
provider destruction, callback quiescence, unload, or Session shutdown.

The [unsafe-forbidden mock example](../rust/ams-mel-ir/examples/track_detach.rs)
inspects the original Close and its deferred snapshot after the provider work
completes, then reads it again after shutdown. The existing mock's second
Track Enable releases a held KeepAlive; no private import, timing guess, or
new provider fixture is used.

## Coverage scope

Only the Rust `Control::detachChannel` limitation changes, with a direct
Track typed Close path instead of the frozen aggregate Image carrier. The
decision remains `partial`, `mock_profile`: other Rust channel families,
arbitrary Control/channel pairs, and open-rollback outcomes are not qualified
by this task. This does not advance the upstream `Return` representation
audit, outbound Track operations, or automatic Buffer-return observation.
The inherited Track paths and all four inbound metadata families retain
their existing decisions and coverage. No real-provider or hardware claims.

## Local qualification

Run from the isolated RUST-IR-053 worktree. Logs and original exit codes are
retained at `/tmp/rust-ir-053-qualification`. Exact comparison base:
`9766206b41f0469162e0347165acb03432dd10f0`.

| Check | Result |
| --- | --- |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml -p ams-mel --test ir_track` | 33 passed, one subprocess entry ignored. Includes 15 typed detach child cases, existing Track lifecycle/Drop and seven Track metadata test parents. |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace` | 1,208 passed, 19 ignored, including the private decoder and owner-slot controls and observation trait compile-fail doctests. |
| Focused Rust ASan | Same 33 Track test parents and both private controls passed with `RUSTC_BOOTSTRAP=1`, `RUSTFLAGS=-Zsanitizer=address`, `--target x86_64-unknown-linux-gnu`, and `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`. Used an isolated copy of the GCC Debug test facade and providers; native code and Rust std were not instrumented in this run. Retained-graph children use the existing `_exit` isolation, so these cases do not certify graph reclamation. |
| `ctest --output-on-failure -R '^ir_(track_detach_result_\|detach_result_layout\|track_metadata_contract\|track_request_system_data_contract)'` | 22/22 passed (19 Track detach cases, shared layout, and both metadata contracts). Ran fresh against the existing compiled C11 suite, GNU Debug test facade and mock. |
| `cargo fmt --all -- --check`; `cargo check --locked --offline --workspace --all-targets`; `cargo clippy --locked --offline --workspace --all-targets -- -D warnings` | Passed. |
| `cargo doc --locked --offline --workspace --no-deps` and `cargo doc --locked --offline -p ams-mel -p ams-mel-ir --no-deps` | Passed with workspace `RUSTDOCFLAGS='-D warnings'` and both safe crates `-D warnings -D missing-docs`. |
| `make generate-mel-api-coverage` twice | All ten reports matched byte-for-byte. SHA-256 of the sorted per-report manifest: `e518788935cefe5a6e5e5c84caa23aaba5daf997b12f7553c529d478c0b4743a`. |
| Production ABI | Fresh GNU Debug `cmake -S native -B <out> -DAMS_MEL_BUILD_TESTS=OFF -DCMAKE_BUILD_TYPE=Debug` and `cmake --build <out> -j 6`; `nm -D --defined-only` and `readelf --version-info -d` matched the same-config baseline: 404 `AMS_MEL_0.1` exports, identical version definitions and `libams_mel_c.so.0` SONAME. |

The reused native build inputs were checked against the clean IRMEL-ADA-057B
worktree `c56d3805a0f816b8cce39270adee8c0c2b398a98`: its `native` tree was
`919e01d35df9104b47c0c5ebd772fa68bd01330c`, identical to exact main and the
candidate. The Cargo runs used stable copies, not live build paths. No full
native compiler/sanitizer matrix, Ada, Python, or build-isolation campaign is
claimed fresh locally. The first two Rust attempts exited 101: the decoder
test needed an explicit array type and the Buffer test had attempted unregister
after Enable, which the unchanged native admission contract forbids. Both
corrections are included in the successful runs above.
