# RUST-IR-056 — Safe Rust Image and StackedImage detach outcomes

`ImageStream::close_with_result(&mut self)` and
`StackedChannel::close_with_result(&mut self)` return
`Result<(DetachResult, DetachObservation), Error>` in both `ams-mel-ir` and
`ams-mel` (the same concrete owners). They use the existing v1 ABI and the
original attachment and Control. No new teardown, acquisition, ABI, or sys
declaration is introduced. See the native contract audits for
[ordinary Image](irmel-ada-056g-image-detach-outcomes.md) and
[StackedImage](irmel-ada-056-detach-outcomes.md).

## Initial Close: Image

`OK` means snapshot delivery, not provider success. `Returned(n)` preserves
all 32 bits (`0` is Success); `ProviderException` carries no Return. Table
rows describe affirmative validation, not a claim that every defensive
uncertainty combination is fixture-reachable. “Unchanged” means exactly the
non-null original pointer, and “cleared” requires a non-null input.

| Disposition | Attempt | Cleanup | Native owner slot | Ticket | Safe Rust result for owner |
| --- | --- | --- | --- | --- | --- |
| Absent | NotAttempted | NotObserved | null at entry and exit | none | empty |
| Rejected | NotAttempted | NotObserved | unchanged | none | restore operation; unresolved application Buffer |
| Retained | Returned(nonzero) or ProviderException | Retained | unchanged | none | restore for explicit Close retry |
| Retained | NotAttempted | Retained | unchanged | none | disarm; no recorded retry boundary |
| Retained | Uncertain, Returned(any), or ProviderException | Uncertain | unchanged | none | disarm |
| Consumed | Pending, InProgress, Returned(any), or ProviderException | Pending | cleared | live | empty |
| Consumed | NotAttempted | Succeeded, Failed, or Retained | cleared | none | empty |
| Consumed | Returned(0) | Succeeded or Failed | cleared | none | empty |
| Consumed | Returned(any) or ProviderException | Retained | cleared | none | empty |
| Consumed | Uncertain, Returned(any), or ProviderException | Uncertain | cleared | none | empty |

`disable_failed` is false for Absent, Rejected and Succeeded. Otherwise it
reflects an actual Disable failure, including sticky failure from an earlier
cycle or cleanup attempt. Image `Failed` does not imply Disable failure. A
failed lifecycle or earlier detach refusal can produce aggregate `Failed`
even though a new detach returns zero and no Disable failed.

Image clears historical attribution when no physical cleanup is active. A
completed Stop therefore yields `NotAttempted` and the applicable terminal
cleanup status rather than its old Return. Close that starts physical cleanup
reports that attempt. Close that joins an active cleanup observes that attempt
if it does not initiate a new one; after an explicit retry the receipt only
describes the new attempt. Close adopts, rather than duplicates, deferred
cleanup. A child can progress or finish before the initial owner decision;
only the pending snapshot publishes a ticket. The same native mutex/condition
variable protects the join and publication.

Stop leaves queued frames available. Close discards unreceived frames through
the existing path without revoking live native frame or checkout leases.
Safe Rust acquisition currently returns owned frame copies, not a public
`FrameLease`. Safe `ImageCheckoutLease` requires a live application Buffer
registration, and unregister is blocked while a lease is live. Typed Close
therefore rejects and leaves that lease and registration intact; this is not
a safe-Rust deferred-detach claim for an outstanding checkout lease.
Outstanding admitted requests still defer physical cleanup. Before-detach
release uncertainty can give `NotAttempted / Retained`; post-drain uncertainty
can leave storage retained despite `Returned(0)`. Neither authorizes retry.

Image propagates `INTERNAL_ERROR` directly, without publishing its local
snapshot. Although observation reservation precedes admission change, the
same status can escape from Stop or Close after admission, queue, or cleanup
changes. An unchanged owner pointer with untouched outputs cannot distinguish
these cases. Rust disarms even in that case, potentially leaving the native
owner/resources retained and unable to reach shutdown. It never offers that
owner to legacy Close, typed Close, or Drop again. For the other exports,
including StackedImage, the documented pre-admission `INTERNAL_ERROR` with
all outputs untouched leaves the original safe owner armed. Contradictory
outputs, malformed discriminants and unexpected pointers disarm; a ticket
from an inconsistent delivery is not made a Drop owner, either. Legacy Image
`close`, `try_close`, `stop`, and Drop are unchanged.

## Initial Close: listener-free StackedImage

| Disposition | Attempt | Cleanup | Native owner slot | Ticket | Safe Rust result for owner |
| --- | --- | --- | --- | --- | --- |
| Absent or Rejected | NotAttempted | NotObserved | null or unchanged respectively | none | empty or original owner respectively |
| Retained | Returned(nonzero) or ProviderException | Retained | unchanged | none | restore for explicit Close retry |
| Retained | NotAttempted, Uncertain, Returned(any), or ProviderException | Uncertain | unchanged | none | disarm |
| Consumed | Pending | Pending | cleared | live | empty |
| Consumed | Returned(0) | Succeeded or Failed | cleared | none | empty |

The Stacked cleanup catch can preserve `NO_ATTEMPT` after claiming cleanup
but before reaching detach. It cannot turn an unchanged slot into retry
authority. The initial pending snapshot is the fixed native handoff value
with `disable_failed == false`; later observation reports the actual flag.
For immediate successful detach, final `Failed` is due to Disable, including
a sticky prior failure. Cleanup clears the outstanding Enable obligation
before Disable, so retrying a refusal or exception does not repeat Disable.
Deferred cleanup behind admitted common requests has no public owner to
retry. Registration rejection is unchanged; native listener-only Buffer
states are not qualified by the Rust binding. Legacy `close` and Drop are
unchanged.

## Independent observations

An open ticket only reports `Consumed` snapshots. Pending cleanup can show
Pending, InProgress, an exact Return, or an exception. Terminal success and
failure retain their independent Disable flag; retained or uncertain cleanup
does not erase an already known provider outcome. An observer can see
uncertainty before a detach call, including Stacked `NotAttempted` if cleanup
recorded that marker first, and the pre-attempt deferred C2 case from
RUST-IR-054-R1 remains valid. A disposed or empty ticket reports
`Unknown / Unavailable / NotObserved`. Poll does not wait; wait expiry
returns the latest snapshot. Tickets do not hold the Session, provider,
channel, or a lease. Disposing of a ticket does not cancel or retry anything;
after shutdown a terminal ticket is still readable. Neither detach nor
cleanup success certifies provider-wide quiescence or unload.

## Coverage and qualification boundaries

Only the Rust `Control::detachChannel` limitation changes in the
[task record](coverage/changes/rust/ir/rust-ir-056.json). All seven existing
owners—Image, StackedImage, C2, Health, Instrumentation, Scheduling, and
Track—now expose typed Close on their existing supported attachments.
Coverage remains **partial / mock_profile**: no arbitrary Control/channel
pairing, unsupported attachment configurations, typed open rollback,
StackedImage listener or acquisition, or real provider/hardware qualification.
No completeness or denominator credit follows from counting families.

The [unsafe-forbidden example](../rust/ams-mel-ir/examples/image_stacked_detach.rs)
uses `image-control-zero` and `stacked-detach056-example`, one profile per
process. It demonstrates no historical Image Return replay and a live
Stacked ticket through a held KeepAlive and shutdown. The runtime tests use
existing mock synchronization for parent-first Close, queue discard, lease
guard recovery, deferred success/refusal/exception, Disable failure, and
release uncertainty before and after detach. Native C11 tests separately
exercise both native Stacked profiles and Image frame-lease deferral. A
Stacked internal cleanup failure with no detach attempted has no deterministic
injection in the safe listener-free profile; Image delivery `INTERNAL_ERROR`
also has no suitable existing typed-Close injection. Those cases use private
decoder/ownership controls and the observed native control flow, not a
new production hook or runtime claim. The native Stacked unknown Return
fixture uses `UINT32_MAX`; the Image fixture also returns a distinct high-bit
value, and the shared decoder preserves arbitrary nonzero Return bits.
Intentional-retention children verify
shutdown timeout and provider residency, then exit separately from
leak-clean cases.

## Validation

Durable local commands, output and exit markers are under
`/tmp/rust-ir-056-qualification`. The native facade and mock artifacts from
RUST-IR-055 were not reused: native source changed between that build's
baseline and exact main. A fresh Debug fixture build used unchanged native
inputs at the RUST-IR-056 base. `native.sha256` binds the executables and DSOs.
The focused native run passed 99 tests (Image detach, Stacked foundation,
Image checkout/stream/frame-release and layout). An initial invocation
had not built the checkout-allocation executable and reported it `Not Run`;
the 99-test rerun included that executable.

| Command / scope | Result |
| --- | --- |
| `ctest --output-on-failure -j 4 -R 'ir_image_detach_result\|ir_stacked_foundation\|image_checkout_\|ir_detach_result_layout\|ir_frame_release_result\|ir_stream_contract'` in the fresh native test tree | 99 passed, including 25 typed Image and 13 typed Stacked test registrations. |
| `cargo test --manifest-path rust/Cargo.toml -p ams-mel-ir --lib ir_detach` | 8 shared decoder and owner controls passed. |
| `cargo test --manifest-path rust/Cargo.toml -p ams-mel --test ir_image_stacked_detach --test ir_c2_health_detach --test ir_instrumentation_scheduling_detach --test ir_track typed_detach` | 13 groups passed, including 31 new isolated scenarios and regressions for all five prior families. Both example CLI profiles also passed via `cargo run -p ams-mel-ir --example image_stacked_detach`. |
| Same focused Rust tests with `RUSTC_BOOTSTRAP=1`, `RUSTFLAGS=-Zsanitizer=address`, `--target x86_64-unknown-linux-gnu`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` | 21 passed; native code and Rust std were not instrumented. Isolated intentional-retention children are not leak-clean checks. |
| `cargo test --manifest-path rust/Cargo.toml --workspace --no-fail-fast` | 1,226 passed, 22 ignored (includes the existing frame/checkout lifecycle suites and doctests). |
| Workspace `cargo fmt --all -- --check`, `cargo check --all-targets --locked`, `cargo clippy --all-targets --locked -- -D warnings`, `cargo doc --no-deps --locked` with `RUSTDOCFLAGS='-D warnings -D rustdoc::broken_intra_doc_links'` | All passed. |

The fresh native input tree was `41f8ed68a5823328af8de183e3b112d7c4bc8aa0`.
The verified facade SHA-256 was
`6b2d5c4b48b1823ad15e2ed60ce80c224e5dda9d9fb0204a1173a07084c3db7e`,
and the IR mock SHA-256 was
`e899d4c23134f437a43b4de1f0142ac74b7782b56d3745a32aa95d6f43049493`.
The compiled native artifacts were reused for Rust runs and exact-main
comparison only with the same native input tree and verified binary hashes.
No full native compiler/sanitizer matrix, Ada, or Python runtime was repeated.

RUST-IR-055's unresolved `multiple_image_views_are_independent_and_weak`
failure remains relevant. The previous log showed `completion_owner_destroyed_2`
after `control_destroyed`, `manager_destroyed`, and `library_unloaded`, so
the test's exact suffix assertion failed despite unload being logged. The
test uses the legacy `stream.close()` path and unmodified common request
completion; the new typed Close dispatch is not used there. Thirty focused
exact-main runs against the fresh native artifacts did not reproduce it.
Neither fresh candidate workspace run reproduced it. The additional line
is compatible with worker bookkeeping being logged after provider unload,
not evidence that a weak view retained a provider. This does not establish
baseline attribution or resolve the finding; the test was not modified.
