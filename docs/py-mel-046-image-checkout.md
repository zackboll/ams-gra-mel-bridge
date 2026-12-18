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

Each Close checks ownership again after diagnostic preparation, which may
reenter Close. If the nested call consumed or disarmed the owner, the outer
Close returns without another native call. Otherwise Close marks the owner
consumed and calls native code once. It then checks the handle slot before
interpreting the status or diagnostic:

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
Python objects. Native retention is not permission to close the Image early.
A registered application Buffer causes Image Close to be refused with
`PROVIDER_FAILED`; the Image still owns its handle. A queued or acquired
checkout can prevent unregistering that Buffer. Release live leases, drain
queued obligations, and unregister before closing the Image. By contrast, a
successful Image Close leaves a separate receiver open; receive reports
`STREAM_STOPPED` after its queue drains. This is not a claim that a live lease
on a registered Buffer can accompany a successful Image Close.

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

`python/tests/test_ir_image_checkout.py` contains 43 tests. The R1 Close
admission regression exercises receiver and lease reentry, both after inner
success and after an interrupted inner call that leaves a non-null slot.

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

`scripts/test_image_checkout_python_mutations.py` provides 20 controls. Each
must pass intact, fail when mutated and pass again when restored. They cover:

- removing the post-preparation admission check, separately for each Close;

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

## Coverage delta

`MEL_BASE=origin/main make check-mel-api-coverage-delta` derives
the same delta against initial main `19429bc` and incorporated main
`2fc3ac6` from one task record,
`docs/coverage/changes/python/ir/py-mel-046-image-checkout.json`:

| Python IR metric | Incorporated main `2fc3ac6` | PY-MEL-046 |
| --- | ---: | ---: |
| IR complete operations | 64/84 | 64/84 |
| IR mock-qualified operations | 74/84 | 75/84 |
| IR inherited / interface / representation complete | 38/56, 1/12, 13/117 | unchanged |

There is one transition. Python
`ir:operation:ams::iface::irmel::Buffer::release()` moves from
`raw_binding_only` (`not_established`) to `partial` (`mock_profile`). Its limit
is "Opaque Image checkout lease only.", which matches the reviewed Rust
decision.

The delta reports zero regressions, denominator changes, exclusion changes and
unverified promotions. It reports one qualification change and one limitation
change. No declaration becomes `complete`.

`ImageListener::onImage` keeps its existing Python decision: copied Mono8
`Frame` only. The record does not broaden it. It makes no claim for:

- pixel-bearing acquisition;
- full-frame metadata or zero-copy access;
- higher bit depths or Float32;
- StackedImage acquisition;
- GPU/RDMA Buffer access;
- real-provider support.

The original record had 118 checkpoints:

- every `_image_checkout.py` unit except one;
- the `_image.py` context and `ImageStream.open_checkout_receiver`;
- test, ABI-test and example units;
- five canonical exports: the four new types and `ImageStream`;
- eleven `decl:` checkpoints with complete dependency closures: the five
  checkout functions, the three checkout ctypes types,
  `common.AMS_MEL_OK`, `common.AMS_MEL_INVALID_ARGUMENT` and
  `ir.AMS_MEL_IR_RETURN_SUCCESS`.

The `decl:` checkpoints were derived with
`mel_python_abi.Inventory.references` and `checkpoint`.

Three units already had live tips: `export:ImageStream`,
`decl:common.AMS_MEL_OK` and `decl:ir.AMS_MEL_IR_RETURN_SUCCESS`. Each names
`py-mel-045-scheduling-buffer-registration` as predecessor, with the same
digest and dependencies. All other units name `baseline`.

`ImageCheckoutReceiver.close` is deliberately not attested for this ID. The
validator resolves the claimed public method `close` to exactly one owned
class in the module, so attesting a second `close` would make the claim
ambiguous. The tests and mutations above still qualify receiver Close.

No frozen mapping, crosswalk, historical baseline, layer lock or other task
record changed.

## Qualification ledger

| Identity | Commit | Tree |
| --- | --- | --- |
| Starting `origin/main` (merge of #336) | `19429bc184d2025bda64da0eca4e5de24ec5683d` | `4f86d66f9ebfb286284ee34bc69098da34ad7d58` |
| Qualified implementation | `23bfda89c4e0ec0f38a9d9581bd97cc8608addcb` | `406497081ee08fd4d0e798d9c7328feb4a23242d` |

The PR records the delivered HEAD (this ledger commit) and the hosted
integration identity. The native tree is
`389d691c60727ff7d4297af50836ac0c90dab135` at both checkpoints and both main
commits.

### Production ABI

Separate GCC Release CMake builds with `AMS_MEL_BUILD_TESTS=OFF` were made
from `git archive` of `origin/main:native` and `HEAD:native`. Results:

- The two libraries are **byte-identical**. Their SHA-256 is
  `67bbd5c167ca8830aa814b0b8446ba05be364a34b8caa01e44fd7ca20e141bbe`, the same
  hash recorded by PY-MEL-045.
- `readelf --dyn-syms -W` reports 380 identical defined `ams_mel_*` rows.
- SONAME is `libams_mel_c.so.0`, and the `NEEDED` entries are identical.
- There is no RPATH/RUNPATH and no `ams_mel_test_` export.

### Documentation

The pinned `docs_ci.py build` ran on a detached worktree of `23bfda8` with:

- the docs-toolchain Alire environment (GNAT 16.1.0 and GPRBUILD 26.0.0);
- GNATdoc 26.0.0;
- enhancer 0.1.8, installed by `docs/tools/install_enhancer.sh` into a fresh
  virtual environment from the pinned, hash-verified wheel.

The build exited 0 and produced 354 Python HTML pages. Standalone
`docs_ci.py verify --manifest-sha
68f940b931f90900b98fafcc01e89c5b4dbe3a6dc1db6548bd28f04af8db3a8d` also exited
0.

`scripts/qualify_python_reference.py --inventory <sealed python-reference.json>`
ran against the production facade above. It returned `qualified`, with 288
exports (+4), 274 methods, 45 properties and three public modules.

The published pages include:

- `python/api/{ImageStream,ImageCheckoutReceiver,ImageCheckoutLease,ImageCheckoutCounters,CheckoutReleaseError}.html`;
- the `#open_checkout_receiver` anchor;
- the `ir-workflows.html#image-checkout` guide section.

No `IrImageCheckout` name appears in the published pages.

Two earlier attempts are not counted as evidence. The source epoch rejected the
first because it used system GNAT 14.2. The second used a stale local
`.doc-tools` enhancer development build and failed the version check.
`.doc-tools` was not modified.

### Checkpoint commands and results

The following completed on implementation commit `23bfda8`, before the Rust
Track merge. Raw commands, exit codes and source identities are preserved in
`/tmp/py-mel-046/q1/` and `/tmp/py-mel-046/q1b/`.

| Command | Exit | Result |
| --- | ---: | --- |
| `python3 scripts/check_final_newlines.py`; `python3 scripts/check_doc_source_integrity.py`; `git diff --check origin/main HEAD` | 0 | Clean; 825 vendor files and 8 workflows checked |
| `make test-policy` | 0 | 542 tests in 16 suites; intentional failing CTest fixtures checked failure propagation |
| `make check-ir-api-coverage` | 0 | 103 tests |
| `make check-mel-api-coverage` | 0 | 103 IR and 86 MEL tests |
| `python3 scripts/check_mel_api_coverage.py`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | 0 | One scoped Python release decision changed |
| `python3 -W error -m unittest -v test_ir_image_checkout test_checkout_abi` from `python/tests` with the test facade and mock | 0 | 44 tests |
| `python3 -W error -m unittest -v test_ir_buffer test_buffer_abi test_ir_scheduling_buffer_registration test_image_stream test_ir_image_control test_ir_image_metadata test_common_channel test_public_modules test_package_layout test_import_identity test_abi_ir` with the same environment | 0 | 283 tests |
| `python3 -W error scripts/test_image_checkout_python_mutations.py` | 0 | 18/18 intended mutations caught; intact and restored controls passed |
| `AMS_MEL_CHECKOUT_REPEAT=12 python3 -W error -m unittest -v test_ir_image_checkout.CompiledMockTests` with the same test environment | 0 | 216 isolated scenario runs |
| `make check` | 0 | Native 1,396/1,396; build isolation, Ada formatting and Ada qualification passed |
| `make test-python` | 0 | Native 1,396/1,396; Python 1,434/1,434 |
| `make test-rust` | 0 | 1,146 passed, 18 ignored, none failed before integration |
| `make test-ada` | 0 | Ada qualification passed |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | 0 | Build and test run passed |
| `make test-docs-ci` | 0 | 148 tests in 9 suites |

The initial campaign incorrectly exported `AMS_MEL_TEST_PROVIDER_DIR` for
Alire, which rejected the conflict with its crate-local setting. This caused
`make check` (exit 2) and `alr -n -C ada/tests run` (exit 1) to stop before
completing. The rerun cleared the Python-only variables and passed both gates
on the same clean commit and tree. No other gate was restarted.

### Main integration

Ordinary merge `204c43e71a22dabd886d611cf0fd26f363eca497` (tree
`21a56fb438a56dde0722a7b0e7944261530db9ce`) incorporates main
`2fc3ac69f689487bdc2f69b3ae1bd24bf33d768a` (tree
`26532b7979b7076a40d39187d7d2ee0d90c4800f`, PR #332). The only upstream
delta was RUST-IR-045 (Rust Track and its task-owned evidence). Native, Ada,
Python, their checkout tests, coverage tooling, and live Python predecessor
records were byte-identical across the merge. The native export map is
unchanged against both bases. The completion and sanitizer logs retain their
original source identities; no new sanitizer run was needed.

On the clean integrated tree, `/tmp/py-mel-046/integrated/` records:

| Gate | Exit | Result |
| --- | ---: | --- |
| Final newline, documentation source integrity, and `git diff --check origin/main HEAD` | 0 | Clean |
| `make check-mel-api-coverage` | 0 | 103 IR and 86 MEL tests |
| `python3 scripts/check_mel_api_coverage.py` | 0 | Standalone validation passed |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | 0 | Same scoped delta against `2fc3ac6` |
| `make test-rust` | 0 | 1,157 passed, 19 ignored, none failed |

The pinned documentation build, standalone manifest verification, and runtime
Python reference qualification all exited 0 on the same integrated commit
(`/tmp/py-mel-046/docs-integrated/`). The integrated manifest SHA-256 is
`3d9c4f45690e242fd156a55a865ba3079c98f25b4402398e3123643faa5de873`;
the Python reference still has 288 exports, 274 methods and 45 properties.

Python and native tests, ownership and lifetime controls, production ABI
comparison, sanitizer results, Ada validation and Alire results carry forward
from `23bfda8`. The merge did not change those sources, test harnesses,
workflows, or native build inputs. The final task-note-only commit does not
change those inputs; the documentation tests and both MEL validators are
checked again on the delivery evidence.

### Sanitizers

The test facade and mock were built out of tree with Clang 19.1.7 Debug from
native tree `389d691c60727ff7d4297af50836ac0c90dab135`, using:

```text
-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan
```

Python preloaded `libclang_rt.asan-x86_64.so` and used
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. Each process had a fresh,
empty `PYTHONPYCACHEPREFIX` and `PYTHONDONTWRITEBYTECODE=1`.

| Selection | Leak detection | Result |
| --- | --- | --- |
| All 44 focused tests (boundary and compiled mock) | `detect_leaks=0` | 44/44 |
| 12 fully releasing compiled-mock cases, one process each | `detect_leaks=1` | 12/12 leak-clean |
| 6 intentionally retaining uncertain cases (`fail`, `throw`, `not-supported`, `finalize-failure`, `explicit-then-gc`, `drain-provider-fail`) | `detect_leaks=0` | 6/6; no leak claim |
| Native `image_checkout_*` CTest, releasing | `detect_leaks=1` | 17/17 |
| Native retaining (`fail`, `throw`, `not-supported`, `drain-fail`, `drain-provider-fail`, `hold-exhaustion`) | `detect_leaks=0` | 6/6 |

There were no ASan/UBSan reports, and no suppressions were added. In the
retaining cases, an uncertain release keeps the callback wrapper, storage and
provider graph for the process lifetime. The mock logs confirm that the
provider is neither destroyed nor unloaded in those cases.

The first sanitizer harness attempt did not set `AMS_MEL_TEST_LIFETIME_LOG`
for direct scenario invocations. As a result, every case failed in `setUp`
before making a native call. The corrected harness sets the variable before
each process starts.

### ThreadSanitizer (non-gating)

The repository has no mandatory complete TSan gate. NATIVE-QA-004 records that
the complete matrix is not qualified and lists pre-existing findings. A
focused GCC 14.2 `-O0 -fsanitize=thread` build of the facade, IR mock and
checkout test was run with `TSAN_OPTIONS=halt_on_error=1`.

- **Native checkout CTest: 21/23 passed.**
  - `image_checkout_wait-close` reproduced pre-existing finding F4 from
    NATIVE-QA-004: `std::exchange` in receiver Close races the C test's read of
    a global handle. NATIVE-QA-004 classifies this as test handle sharing, and
    this task changes neither file.
  - `image_checkout_allocation` did not run because it was not part of the
    focused build targets.
- **Python: 17/17 passed.** This is every compiled-mock scenario except the
  example, with the TSan runtime preloaded.

These results do not qualify the code under TSan.

## Scope and limits

- Qualification covers Linux x86-64, CPython 3.13.5 and the compiled mock only.
  There is no claim for real providers, hardware, 32-bit platforms or other
  platforms.
- There is no claim of callback quiescence. Concurrent use of one Python
  wrapper is not supported.
- This task covers opaque checkout only. It excludes pixel-bearing FrameLease,
  full-frame snapshot conversion, higher bit depths and StackedImage
  acquisition.
- Bridge-internal concurrency, fault-injection and reserve-exhaustion cases
  remain native evidence; see the list above.
- The `BufferFlag` and `Return` representations remain unverified in Python.
