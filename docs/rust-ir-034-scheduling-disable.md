# RUST-IR-034 — Safe Rust Scheduling standalone Disable

Scheduling-specific safe Rust coverage stays **11/11** (five commands, six
metadata registrations). This slice adds explicit Scheduling qualification of
inherited standalone Disable, not whole-channel completeness. It changes no
signature, native lifecycle, ownership contract, ABI, raw binding, provider
fixture, historical coverage prose or authoritative Ada classification.

## Public usage and contract

Use the existing weak view; it does not own the typed Scheduling channel:

```rust,ignore
let mut view = scheduling.channel_view()?;
view.disable()?;
scheduling.enable()?;
```

An attached, never-enabled or already-disabled owner returns success without a
provider call. Successful standalone Disable leaves the same owner attached;
capabilities remain available and the next Enable is explicit. Closing one
weak view releases only that view. Compare typed `close()`: terminal Close
stops admission, stops stream consumption after queued reports drain, and
detaches when native claims allow it. An **Enable attempt owes one Disable per
cycle**, not one per attachment. Standalone Disable consumes that attempt even
on failure. Neither a subsequent Disable nor Close replays it.

`ChannelView::disable(&mut self) -> Result<(), ChannelOperationError>` keeps
the error category and diagnostic independently of the exact native status and
raw provider `Return`. The mock exercises these outcomes:

| Outcome | `error.kind()` | `native_status` | `provider_return` |
| --- | --- | --- | --- |
| Fail | `ProviderFailed` | `Some(11)` | `Some(2)` |
| NotSupported | `ProviderFailed` | `Some(11)` | `Some(3)` |
| NotImplemented | `ProviderFailed` | `Some(11)` | `Some(4)` |
| BadPointer | `ProviderFailed` | `Some(11)` | `Some(1)` |
| Unknown Return | `ProviderFailed` | `Some(11)` | `Some(77)` |
| Provider exception | `ProviderException` | `Some(6)` | `None` |
| Failed or transient Scheduling lifecycle | `ProviderFailed` | `Some(11)` | `None` |
| Expired weak target | `ProviderFailed` | `Some(11)` | `None` |
| Locally closed weak view | `ProviderFailed` | `None` | `None` |

The native `UINT32_MAX` sentinel means no Return was published. Scheduling's
Disable diagnostic is `Scheduling Disable failed or unavailable` for both
provider and lifecycle failures. The expired view instead reports `channel is
expired, ineligible, or standalone Disable is unsupported`; the locally closed
view reports `disable on a closed channel view` without entering native code.
After a failed Disable, Enable cannot start another cycle. Close can consume
the owner while reporting `Scheduling disable failed`; if synchronous detach
fails first, Close reports `Scheduling detach failed; provider state retained`.
Retrying that Close only retries detach and still reports any sticky Disable
failure. If an admitted request finishes deferred cleanup and detach fails,
there is no public retry owner; the graph stays retained.

Standalone Disable does not close, clear, reset or re-register any metadata
stream; it does not cancel or complete admitted requests or release application
Buffers. **The mock provider** calls the registered callbacks during its own
Enable and Disable. Rust does not synthesize those events or promise callback
quiescence. Terminal Close can refuse an outstanding Buffer obligation
without consuming the owner or stopping its streams. Reconcile with the
existing `ChannelView::unregister_buffer`; broader Buffer qualification remains
RUST-IR-036.

## Regression evidence

- Before this slice, `ack_survives_standalone_disable` covered Ack lifecycle
  callbacks, cycling and one-shot registration. `registration_through_existing_common_view`
  covered application Buffer registration, Disable and unregister, and
  `ack_buffer_close_refusal_keeps_stream` covered a non-consuming Close
  refusal. Both Buffer regressions now check the obligation after Disable.
  The generic Rust Buffer matrix covers Disable on other families, and
  private shared-helper tests already cover malformed diagnostics, independent
  status/Return fields and accepting no-Return success only for Disable.
  The older `disable_failure_consumes_owner` tests Disable **inside Close**,
  not a failed standalone call.
- The new Scheduling subprocess module checks no-ops, exact call counts,
  repeated cycles on one attachment, weak-view closure and expiration, all
  provider outcomes and sticky failure, retained-detach retry, and same-thread
  provider reentry through independent safe Rust owners/views. Existing C tests
  cover concurrent Enable, Disable and Close; no Rust owner is sent across
  threads.
- `sched-disable031-metadata` checks all six registration attempts, ordered
  delivery to independent capacity-two queues, counters and DROP-INCOMING,
  continued delivery on re-enable without re-registration, and independent
  closure of Ack while the other five streams keep receiving. A separate test
  holds existing KeepAlive and AbortTask futures through Disable, and abandons
  the KeepAlive observer while its claim still defers detach. Another covers
  sticky Disable failure plus deferred failed detach. Release is controlled by
  the mock; both tests wait on native final-owner notifications before process
  exit. No test adds a command submission API.

## Example

From the repository root after `make test-native`:

```sh
export AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib"
export AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"
cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir \
  --example scheduling_disable
```

The example uses the existing `sched-disable031-success` synthetic fixture:
attach, Enable, standalone Disable, re-enable, close the view, then close the
typed owner and Session. It submits no requests.

## Preflight

Starting and incorporated `origin/main`: `b8b7c8aea80f167261086a6c51535657d8bdfd80`
(PR #298's merge, tree `15baa60720180f357646068870b8e5567b853e3d`). Native tree:
`fdfa5863b1b50fad835646a84e04a3709b9ac181`. At preflight, #295 (Ada Image
standalone Disable) touched the shared native helper and generic Rust source,
but neither is edited here; #297 touched Python Scheduling only. Neither
edited the files in this slice.