# RUST-IR-058 — Safe StackedImage headers and release observations

## Contract and scope

`ams-mel-ir` and `ams-mel` expose the same `StackFrameHeader` and
`StackedRelease{Observer,Poll,Event,Reason}` types. The starting main is
`02fe3406d64c4ca61343482d6bcd02efee45eb1f` (PR #404); open PRs #403 and
#388 were Ada Image metadata and Python Buffer flag work, respectively.
This slice builds on RUST-IR-015/056/057, IRMEL-ADA-050/057B and PY-MEL-050.
The pinned IR source is `8d9224519f12b44e0b28815755c56a32a28d24a0`.

`Session::open_stacked_channel_with_listener` attaches once with a 1–64 item
header queue. Both attachment methods return the existing unique owner in
Attached state. Neither enables it or allocates or registers Buffers; the old
method remains listener-free. Existing common Channel views, metadata and
completion operations are independent. Register host Buffers with the common
view, explicitly Enable, receive, Disable, drain, unregister, and Close.
Serialize channel operations, including those on associated views.

`receive_header` copies both complete UUIDs and both UTF-8 labels and returns
the exact getter widths: five `u32` values (stack ID, packed size, width,
height and dead-pixel mask), two `u16` values (numeric platform ID and stack
depth), and three `u8` values (TXA FOM, bit depth and pixel depth). Width
and height are `u32` even though the pinned backing members are `u16`.
Empty labels and all scalar values are forwarded, not interpreted. View or
conversion errors do not publish a partially populated header. A valid native
transfer is closed once even on diagnostic or copy failure. Contradictory
status/handle outputs do not establish ownership; they are not dereferenced or
closed speculatively. Owned values outlive both parents and provider shutdown.

The native listener drops incoming headers on full and publishes only after
successful hand-back. Listener-free receive reports `InvalidArgument`;
before Enable and after draining a disabled queue it reports `StreamStopped`.
An empty enabled queue reports `Timeout`; an uncertain checkout fails receive.
Disable does not discard already queued headers. The inherited ordinary
`onImage` is still the pinned no-op. No pixels, layout, provider addresses,
acquisition engine or Rust callback trampolines are added.

## Release observation and ownership

`StackedChannel::observe_automatic_releases` is data-only, with a positive
capacity independent of the header FIFO. Only one observer may be live per
listener. A listener-free, locally closed or detach-retry-only owner is not a
valid subscription source. The latter check does not change Close results or
disable/reattach behavior. A Close rejected by a Buffer guard leaves admission
unchanged. Existing observation owners do not prevent typed or legacy Close.

The following are exact v1 reason codes; `Return` is kept as an unsigned
32-bit value, including `u32::MAX`, distinct from absence. All observations
reuse `ReleaseResult` with cleanup `NotObserved`.

| Code | Reason | Allowed release observations |
| ---: | --- | --- |
| 1 | `HeaderAccepted` | Attempted success only. |
| 2 | `HeaderCopyRejected` | Attempted success, refusal or exception. |
| 3 | `HeaderQueueFull` | Attempted success, refusal or exception. |
| 4 | `InactiveOrMismatched` | Attempted success, refusal or exception. |
| 5 | `NullBuffer` | No attempt; `NoOperation`. |
| 6 | `DeferredReturn` | Attempted success, refusal or exception; otherwise definitive unattempted uncertainty when the slot is retained. |
| 7 | `UnsafeAdmission` | No attempt; `Uncertain`. |
| 8 | `HeaderNotPublished` | Attempted success, refusal or exception; success is possible if a different deferred checkout failed. |

Native publication order is FIFO, not necessarily callback arrival order. Poll
copies one optional event and the native cumulative saturating loss count.
The observer drops incoming records on full or reader contention; observer
loss does not alter header acceptance. Empty polls keep the counter and do
not establish completion. Subscription is determined at publication; a
replacement starts empty without replay. Closing or dropping an observer
discards only copied observations, never cancels or retries provider work.
Observers are not `Clone`, `Send`, or `Sync` and own no channel, Session,
Buffer, provider library or host storage. Buffered values remain readable
after successful shutdown. Uncertain hand-back does not authorize a retry;
native failure and retention policy is unchanged.

## Coverage and qualification

The [task record](coverage/changes/rust/ir/rust-ir-058.json) advances Rust
`onImageStack` from `raw_binding_only` to `partial / mock_profile`.
`StackFrameHeader` moves from `missing` to `partial / mock_profile`: all
twelve projected fields and 25 catalog facets are audited, but Rust's nested
Common `UCI_ID` is still `unverified`. This task does not broaden that separate
Common audit. `Buffer::release()` remains `partial / mock_profile`, now
including bounded Stacked automatic observations. No denominator, exclusions,
or unrelated operation/representation credit changes. The listener interface is
an operation-derived roll-up; the ordinary no-op is not promoted.

[The compiled example](../rust/ams-mel-ir/examples/stacked_header_observation.rs)
uses the existing synthetic `stack-listener:rich` fixture. Run with
`cargo run --manifest-path rust/Cargo.toml --locked --offline -p ams-mel-ir --example stacked_header_observation -- /absolute/path/to/libmock_ir_provider.so`
using the corresponding facade library. The mock delivers during Enable; that
timing is not a real-provider expectation.

Focused logged qualification (commands use `--manifest-path rust/Cargo.toml`
and `--locked --offline`):

| Command or profile | Result |
| --- | --- |
| `cargo test -p ams-mel-ir --lib stacked` | 13 controls passed, including malformed spans, exact one-shot snapshot cleanup and the full reason/outcome/attempt matrix. |
| `cargo test -p ams-mel --test ir_stacked_headers --test ir_stacked --test ir_image_stacked_detach --test ir_image_checkout_exports` | 43 groups passed, 2 ignored subprocess entry points. New cases include independent listeners, FIFO/overflow, common traffic, both Close retry paths, shutdown lifetime and exact retained releases. |
| `cargo test -p ams-mel-ir --test image_checkout --test buffer_registration` | 18 groups passed. |
| `cargo run -p ams-mel-ir --example stacked_header_observation -- <mock DSO>` | Passed; owned stacks 41 and 42, buffered events read after shutdown. |
| `ctest -j3 -R '^(ir_stack\|ir_channel_lifecycle_stacked\|ir_image_automatic_release\|image_checkout_\|ir_frame_release_result\|ir_image_detach_result)'` | 137/137 passed in a fresh execution using source- and hash-verified #404 Debug tests and mock artifacts. The C11 contracts supply in-flight publication/replacement and executor reentry evidence; no new native failpoints. |
| Focused Rust ASan (`-Zsanitizer=address`, x86-64 Linux) | 13 unit controls and 6 integration entries in the leak-clean lane; the retained-graph group passed separately. The native facade and Rust standard library were not instrumented in this run. |
| `cargo fmt --all -- --check`, affected `cargo check --all-targets` and Clippy with `-D warnings`, strict `cargo doc --no-deps` | Passed; all three observer ownership compile-fail controls passed. |

The first focused attempt exposed a nonexistent `Session::is_open` test call.
The next run confirmed the rich fixture's KeepAlive is intentionally held;
the separate interop fixture now exercises a ready common KeepAlive during
header acquisition. Both first failures are retained. Durable logs and exit
markers are in `/tmp/rust-ir-058-qualification`. Intentionally retained cases
are process-isolated and separate from leak-clean ASan evidence. Exact base,
prospective integration, policy and documentation manifest evidence is recorded
in the delivery PR; independent manual technical review is required.

There is no claim of physical provider or hardware qualification, arbitrary
Buffer release, GPU/RDMA, stack pixel representation, complete StackedImage
acquisition, callback quiescence or successful physical hand-back on failure.
