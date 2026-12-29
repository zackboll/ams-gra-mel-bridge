# RUST-IR-057 — Image Buffer release outcomes and observations

Both `ams-mel-ir` and `ams-mel` expose the same owned `ReleaseResult` and
ordinary Image release observer. The existing ABI, executor, retention and
acquisition rules are unchanged. In particular, `ImageStream::receive` still
uses native copy-out receive and returns a Rust-owned frame, not a lease.

## Explicit checkout closure

`ImageCheckoutLease::close_with_result` reports `Released` (provider Return
zero), `ProviderRefused(u32)` (every nonzero value, including `u32::MAX`),
`ProviderException`, `NoOperation`, or `Uncertain`. `provider_return()` is
`None` only when no numeric Return was obtained. The v1 record's presence
flag determines presence; invalid tags, flags, and contradictory values are
errors, not coerced outcomes. Image cleanup is separate (`NotObserved`,
`Deferred`, `Succeeded`, `Failed`) and always `NotObserved` on checkout close.

Native `OK` means result delivery, not successful hand-back. A live checkout
must be consumed on `OK`; repeated close is a local `NoOperation`, without
replaying its previous result. A recognized pre-admission rejection with
unchanged result and original native slot is the only case that leaves a
usable owner. Contradictory outputs disarm the owner rather than adopt an
unexpected pointer or attempt a release again. Refusal, exception and
uncertainty consume the public owner, following native retention rules. A
registered application Buffer is not itself a callback checkout; unregister
can proceed after a successful reconciliation, but remains blocked if the
checkout obligation is unresolved. The legacy `close` and
`CheckoutReleaseError` remain unchanged: `None` in the legacy diagnostic may
mean an absent Return or an actual `UINT32_MAX`. Prefer `close_with_result`
when exact attribution matters.

## Automatic observation

Use `ImageStream::observe_automatic_releases(capacity)` for one live
subscription per Image, with positive capacity. Each `poll` copies the
oldest published `ImageReleaseEvent`, if any, and returns the native cumulative
loss counter, including when empty. No wait for a record, Rust-side queue,
thread, callback trampoline, or release executor is added. The native bounded
queue drops the incoming observation when full or contended by a reader; the
counter saturates at `u64::MAX`. FIFO is publication order, not callback
arrival order, and an empty poll is neither end of stream nor quiescence.

| Reason | Origin |
| --- | --- |
| `OwnedCopy` | Native copy-out receive returns the dequeued Buffer. |
| `SnapshotCleanup` | Cleanup of a private native snapshot. |
| `CallbackRejected` | Generic rejection, such as a running control-only Image without a checkout receiver. |
| `MalformedFrame` | Null delivery or rejected frame data/layout. |
| `QueueOverflow` | The incoming callback exceeded the receive queue or checkout bound. |
| `AdmissionStopped` | Callback could not enter the active acquisition window. |
| `QueueDrain` | Closure returned an unreceived, queued checkout. |
| `LeaseFinalized` | Implicit lease closure, including Rust checkout `Drop`. |

A null delivery is `MalformedFrame / attempted=false / NoOperation`. A
known provider result or exception requires `attempted=true`. An `Uncertain`
event may be unattempted (e.g. executor admission failed) or attempted (e.g.
bookkeeping failed without an authoritative observation). Cleanup is always
`NotObserved`. Explicit legacy and typed checkout closes do not publish
`LeaseFinalized`; Drop uses the same native release helper with that reason.

The non-`Clone`, non-`Send`, non-`Sync` subscription owns the data queue only.
It does not retain the Image, Session, provider library, Buffer, lease or
host storage. Buffered observations survive destruction of both public
parents and successful runtime shutdown. Close and Drop discard records
without cancelling or retrying work. A replacement starts empty with its
own loss counter. An in-flight release is attributed to the observer live
at publication, so it can appear in the replacement, but history is not
replayed. A successful Buffer release does **not** establish Image detach,
callback quiescence, provider unload, or Session shutdown.

See the [unsafe-forbidden example](../rust/ams-mel-ir/examples/image_release_observations.rs).
Run it with `cargo run --locked --offline --manifest-path rust/Cargo.toml -p
ams-mel-ir --example image_release_observations -- <path to libmock_ir_provider.so>`
and link against the corresponding test facade. KeepAlive is a deterministic
synthetic delivery trigger in this example, not a camera contract.

## Qualification and coverage

The [task record](coverage/changes/rust/ir/rust-ir-057.json) updates only the
Rust `Buffer::release()` limitation, which remains `partial / mock_profile`.
Public Rust `FrameLease` typed release, StackedImage automatic header release
observation, unsupported memory or acquisition profiles, arbitrary Buffer
release, and real-provider/hardware qualification are outside this slice.

Evidence uses only synthetic providers. Rust private controls validate all
reasons and release outcomes, invalid records, ownership and empty polls;
compile-fail doctests check the observer restrictions. The process-isolated
Rust cases cover explicit and automatic outcomes, lifecycle and at-most-once
release. The native release-observer contracts cover the private snapshot and
reentrant executor boundaries, rather than adding Rust acquisition or test
hooks. See the [native contract audit](irmel-ada-057a-automatic-image-release.md)
for the native queue locking and publication mechanism. The defensive
attempted-uncertainty combination is a decoder control, not a claim of a
deterministic runtime injection. The existing weak Image view teardown-log
ordering finding from RUST-IR-056 is not resolved by this task.

| Command / evidence | Result |
| --- | --- |
| `cargo test --locked --offline -p ams-mel-ir --lib release` | 35 controls passed, including the checkout ownership and new result/event decoders. |
| `cargo test --locked --offline -p ams-mel-ir --test image_checkout --test buffer_registration --test ir_buffer` | 26 passed. The first attempt incorrectly expected `CallbackRejected` before Start; the corrected test checks `AdmissionStopped` there and drives generic rejection separately. Both logs retained. |
| `cargo test --locked --offline -p ams-mel --test image_stream --test ir_image_checkout_exports --test ir_image_control` | 28 passed. The public-only example also ran and read a `LeaseFinalized` result after shutdown. |
| `cargo test --locked --offline -p ams-mel --test ir_image_stacked_detach --test ir_c2_health_detach --test ir_instrumentation_scheduling_detach --test ir_track typed_detach` | 13 groups passed across the seven owner families. |
| Focused CTest `-R 'ir_image_automatic_release\|image_checkout_\|ir_frame_release_result\|ir_image_detach_result\|ir_stream_contract'` | 64 compiled native cases passed. Release executables and DSOs reused from IRMEL-ADA-063 after native tree and SHA-256 checks. The earlier RUST-IR-056 native tree differed and was not reused. |
| Focused Rust ASan (`-Zsanitizer=address`, x86-64 Linux) | 35 unit controls and 8 integration groups passed; native and Rust std were not instrumented. Leak detection enabled for healthy runs; deliberately retained children ran separately with leak detection disabled. |
| `cargo test --locked --offline --workspace --no-fail-fast` | 1,242 passed, 22 ignored, no failures, including the observer ownership doctests. |
| `cargo fmt --all -- --check`, workspace `cargo check --all-targets`, `cargo clippy --all-targets -- -D warnings`, `cargo doc --no-deps` with `-D warnings -D rustdoc::broken_intra_doc_links` | Passed. |

Cargo commands use `--manifest-path rust/Cargo.toml`. Durable logs, first
attempts, native hashes and gate completion markers are in
`/tmp/rust-ir-057-qualification`. Delivery-specific identities, coverage
deltas, and documentation manifest verification are recorded in the PR.
Full native compiler/sanitizer matrices and Ada/Python runtime campaigns were
not repeated for this Rust-only change. Independent technical review is
required; recorded hashes are not approval.
