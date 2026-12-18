# PY-MEL-046 — Safe Python opaque Image checkout

`ImageStream.open_checkout_receiver(queue_capacity, max_checkouts)` installs the
existing native checkout FIFO on a control-only Image and returns an
`ImageCheckoutReceiver`. `receive(timeout_ms=0)` returns an
`ImageCheckoutLease`, and `lease.close()` releases the exact Buffer delivered by
the provider's `onImage` callback. `ImageCheckoutCounters` and
`CheckoutReleaseError` complete the surface. The four names are defined in the
private `python/ams_mel/_image_checkout.py`. They are exported only by
`ams_mel.ir` and composed into `ams_mel`, so both namespaces expose the same
objects.

This is the safe equivalent of `rust/ams-mel-ir/src/ir_image_checkout.rs`
(RUST-IR-021). It uses the five existing native exports and the existing
private ctypes declarations unchanged. There is no native, ABI, ctypes, Ada
or Rust change, and no Python queue, callback, worker or lock. Pixels,
headers, layout, addresses, views and full-frame snapshots are also excluded.

## Lease versus HostBuffer

A `HostBuffer` is application-owned storage that the application registers with
`ChannelView.register_buffer`. An `ImageCheckoutLease` is the unique obligation
to return the provider callback Buffer once. A lease never registers,
unregisters or closes the HostBuffer, and the opaque ABI provides no access to
the Buffer's memory. While a lease or queued checkout is outstanding, native
code refuses to unregister the HostBuffer. The call raises
`ChannelOperationError` with `PROVIDER_FAILED` and no Return. While the Buffer
remains registered, Image Stop and Close are also refused. The pixel-bearing
FrameLease and the copied Mono8 `Frame` from `ImageStream.receive()` are
separate contracts and are unchanged.

## Installation and capacities

- Exactly one installation is allowed per Image, on an Attached control-only
  owner before its first Start. Native code raises `PROVIDER_FAILED` for a
  started, disabled-after-Start or stopped Image, a Mono8 acquisition Image, or
  a second installation, including one after receiver Close. A closed Python
  Image raises `INVALID_ARGUMENT` locally.
- Both capacities must be exact `int` values. A `bool` or `int` subclass is
  rejected. Both must be positive, with
  `queue_capacity <= max_checkouts <= SIZE_MAX - 2`; native reserves two extra
  release slots. They are validated before any allocation and passed to
  `size_t` without narrowing. `queue_capacity` limits queued checkouts.
  `max_checkouts` limits queued and leased checkouts together. Excess callbacks
  are rejected, released natively and counted as `queue_overflow`.
- Installation makes no provider call. It does not Start, allocate image
  buffers or install another listener, and the compiled mock log is unchanged.
- Diagnostic preparation can run Python code, so the Image is checked again
  immediately before dispatch.

## Receive, FIFO and counters

`receive` makes one native call against the native bounded FIFO, so delivery
order is the native order. A timeout of `0` polls, and `timeout_ms` accepts the
full `uint32_t` range. `TIMEOUT` consumes nothing and changes no registration
or lifecycle. Once the Image is stopped and its FIFO is drained, `receive`
raises `STREAM_STOPPED`. Native code raises the same error after this receiver
is closed, and `PROVIDER_FAILED` after a failed lifecycle. Queued checkouts can
still be received after Stop until the FIFO is empty. As in Rust, a locally
closed receiver raises `STREAM_STOPPED` without dispatch. Receive and counters
have no provider Return, so their plain `MelError` does not carry one.

Each receiver or lease owner is fully allocated before the native call,
including the lease's Return slot. No Python construction can therefore fail
after a native transfer. The binding validates the output before adopting it.
Success requires a non-null handle and an empty, valid diagnostic. Failure
requires a null handle.

The binding disowns the output in any of these cases:

- a malformed diagnostic or invalid UTF-8;
- an invalid or oversized diagnostic size;
- an unknown status with a handle;
- interrupted validation.

A disowned output is never armed, closed or finalized. Its native graph is
conservatively retained rather than risking an ownership call on an untrusted
handle. Open uses the same validation path.

`counters()` copies all six `uint64_t` fields into a frozen, validated
dataclass. It does not narrow, reset or consume anything. The counts include
releases of independently held leases and drained queue items.

## Exact release and Close reconciliation

`CheckoutReleaseError(MelError)` follows `HostBufferError`. It keeps the
`kind`, `diagnostic` (or protocol failure), `diagnostic_required`, exact
`native_status` and exact numeric `provider_return` separately. The Return slot
starts at `UINT32_MAX`, which maps to `None`, including on a provider
exception. Unknown values remain integers. `is_open` reports ownership after a
failure.

Each Close first marks its owner consumed and calls native code once. It then
checks the handle slot before interpreting the status or diagnostic:

| Slot after the call | Status / Return | Outcome |
| --- | --- | --- |
| null | any, including a malformed diagnostic or unknown status | Consumed; any error is raised; never retried |
| exact original | `INVALID_ARGUMENT`, no Return | Pre-admission refusal: owner restored and error raised |
| original with another status or a Return; replacement; success without consumption | — | `PROTOCOL_INCONSISTENCY`; slot disowned and never closed or retried |

Lease success also requires provider `Success`. If native code succeeds with a
missing or non-Success Return, the consumed lease reports a protocol failure.
A provider Fail, NotSupported or exception also consumes the lease. Native code
retains the uncertain callback graph permanently and never retries the
release. An interrupted native call is treated as consumed.

Receiver Close stops admission and drains queued checkouts through the native
release engine. It does not disable, unregister or detach, and live leases
survive it. If draining fails, Close raises after the receiver has been
consumed.

## Ownership, finalization and serialization

Neither owner can be constructed directly, copied or pickled. Neither keeps a
reference to the Python Image, Session, ChannelView or receiver. Instead, the
native receiver and each lease retain the native graph they need. A lease
therefore survives receiver Close, Session Close and collection of these
Python objects. It also survives Image Close, which becomes possible after the
Buffer is unregistered.

The context managers close on exit and preserve an exception raised in the
`with` body. A finalizer makes one silent attempt only while its owner is
still live. It uses no diagnostics and reuses the preallocated Return slot,
because the ABI refuses a null slot. It never acts after an explicit Close,
including a failed Close that consumed the handle.

Serialize all operations and Close on each owner, with one Receive at a time.
The GIL does not provide a lifetime or thread-safety guarantee. Prefer explicit
Close: finalizer failures are not reported. An uncertain release also retains
the graph and prevents unregistering the HostBuffer for the rest of the
process.

The following orderly cleanup sequence is derived from the native and Rust
qualification:

1. Register the HostBuffer.
2. Install the checkout receiver.
3. Start the Image and receive leases.
4. Disable the channel. Unregister is refused before this.
5. Close every lease.
6. Close the receiver, which drains the queue.
7. Unregister the HostBuffer, then close it.
8. Close the Image, View and Session.

Stop is not required. It is refused while a Buffer is registered and is
terminal afterward. The same native obligations remain whether the receiver
closes before or after lease release, the Session closes first, or Python
parents are collected.

## Example

[`python/examples/image_checkout.py`](../python/examples/image_checkout.py) uses
only the public API with the compiled mock. Its `checkout021-normal` scenario
delivers `onImage` during KeepAlive; real cameras need not. To run it, put the
repository `python` directory on `PYTHONPATH`, set `AMS_MEL_NATIVE_LIB` to the
test facade and set `AMS_MEL_TEST_PROVIDER_DIR` to the mock directory. A
successful run prints `checkout released; application Buffer unregistered`.

## Tests

`python/tests/test_ir_image_checkout.py` contains 42 tests.

**Public surface (5 tests)**

- The four types have canonical identity and pickle by reference.
- No raw mirror, address, data, view, header or release method is exposed.
- Signatures are exact.
- Owners cannot be constructed, copied or pickled.
- Counters accept the full `uint64` range, and errors preserve their fields
  through pickling.

**Hostile ABI results (19 tests)**

- Open and Receive each receive 14 injected acquisition outputs. An untrusted
  output is never closed or finalized.
- Capacity and timeout validation rejects `bool`, a hooked `int` subclass,
  values above `SIZE_MAX - 2` and values above `UINT32_MAX` without dispatch.
  Boundary values reach native code unchanged.
- Reentrant preparation, a closed receiver and preparation failure are checked
  before dispatch.
- The lease release matrix covers 17 handle-slot, status and Return cases. The
  receiver Close matrix covers nine cases.
- Other checks cover interrupted Close, oversized diagnostics that are not
  replayed, and no finalizer release after a consuming failure. They also cover
  silent finalizers, context managers, exact counter conversion and the absence
  of invented Returns.

**Compiled mock (18 isolated subprocesses, `checkout021-*`)**

| Group | Cases | Coverage |
| --- | --- | --- |
| Installation | `installation` | Capacity validation, one-shot installation and every ineligible owner. |
| FIFO | `fifo` | Timeouts, rejected and null callbacks, overflow, outstanding limit, six-counter snapshots and FIFO order. It also checks finalizer release, drain, post-Close delivery, unregister and a storage round trip. |
| Lifetimes | `receiver-first`, `image-first`, `session-first`, `parent-gc`, `receiver-last`, `context-exit` | Teardown orders, parent collection and context-manager exception preservation. |
| Release order | `reentry` | Synchronous reentry during release and deferred rejection order. |
| Stop and drain | `stop-drain` | Refused Stop, drain after Disable and terminal Stop after the queue drains. |
| Coexistence | `coexistence` | Metadata is unchanged, Mono8 acquisition rejects checkout and copied Mono8 is unchanged. |
| Example | `example` | Public example. |
| Uncertain release | `fail`, `throw`, `not-supported`, `finalize-failure`, `explicit-then-gc`, `drain-provider-fail` | Exact Return, no retry and no destruction or unload. |

The native C `image_checkout_*` and Rust scenarios map to Python as follows:

| Native or Rust scenario | Python coverage |
| --- | --- |
| `installation` (duplicate, after Start, acquisition) | `installation` |
| `overflow`, `enable-callback`, `normal`/FIFO | `fifo` |
| `not-supported`, `fail`, `throw`, `drain-provider-fail` | Cases of the same names |
| `reentry` | `reentry` |
| Rust receiver-first, image-first, session-first and receiver-last closure orders | Cases of the same names |

These native cases exercise bridge internals and are not repeated in Python:

- `concurrent-release`
- `wait-close`
- `admission-failure`
- `drain-fail`
- `hold-exhaustion`
- `registration-reentry`
- `unregister-reentry`
- `disable-reentry`
- `destruction-reentry`
- `close-reentry`
- `reentry-bound`
- `no-receiver`

For those cases, Python relies on the unchanged native result. The
`STREAM_STOPPED` wakeup race in `wait-close` remains native-only evidence.

`scripts/test_image_checkout_python_mutations.py` provides 18 controls. Each
must pass intact, fail when mutated and pass again when restored. They cover:

- retrying an interrupted release;
- a finalizer release after a consuming failure;
- adopting failed or malformed outputs;
- restoring after provider failure, a replacement handle or a published Return;
- losing the Return or its sentinel, both at the seam and in compiled
  `not-supported`;
- accepting a missing provider Success;
- narrowing or ignoring a timeout;
- swapping counter fields, both at the seam and in compiled `fifo`;
- releasing a lease with its Python parent in `parent-gc`;
- skipping the drain on context exit;
- hiding a drain failure.

`docs/tests/test_python_api_reference.py` adds `ImageCheckoutReferenceTests`.
It checks the canonical module, signatures, fields, anchors and
cross-references, and that no raw handle names appear.
