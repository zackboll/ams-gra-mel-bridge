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

## PY-MEL-046-R1 — reconciliation with IRMEL-ADA-049

Ordinary merge `f82ab325d7ec0b2f4d168fb05be4d0de6e4b2a21` (tree
`534b3e63eb810b043692a885b4534c592008f8c3`) incorporates main
`97552e0afdca8b4d7ff0e7798a8db0b17a2b2c9a` (tree
`1c392ee73e4cc139964fa26660142d422e85d4b5`, PR #333) into the original PR #343
head `d6484db374defe5d36e7b4b5f3f737c6c6e08356`. The earlier ledgers record
historical results; their native build, compiled-mock lifetime, and sanitizer
results are not carried forward as qualification of these binaries. The new
native tree is `12c2d8c060aa07e7ef0460945ab570475cb63a80`, identical on
incorporated main and the merge candidate.

- **Image core.** The shared `open_image` now checks the agreed channel identity
  for explicitly requested binary32 acquisition, and the shared layout/snapshot
  path carries binary32 storage width, pitch, sample kind, and profile. The
  control-only admission arm still bypasses acquisition capability checks. Its
  callback retains opaque Buffers rather than entering pixel layout or snapshot
  conversion. The five checkout entry points and their release, queue, and
  native retention logic were not changed by the merge.
- **Mock provider.** Main changed the common Image attach path to pass the channel
  ID, added `mixed-float32` dispatch and binary32 capability and payload cases,
  and extended registration/enable handling for acquisition. The checkout
  fixture still uses the `checkout021-*` scenarios. Rebuilding the mock and
  repeating those scenarios is necessary even though their dedicated fixtures did
  not change.
- **ABI and Python.** The public C header adds `AMS_MEL_IR_TIGHT_F32` and documents
  the additional explicit acquisition agreement without a new export or a
  checkout signature or layout change. Main mirrors the constant privately in
  `_native_ir.py` and checks it in the C11/Python ABI probe. R1 does not change
  either file, add a Python Float32 export, or extend Mono8 `ImageStream.receive`
  or the opaque checkout lease with pixel access.
- **Coverage dependencies.** IRMEL-ADA-049 adds native/Ada decisions for the
  higher-bit-depth profile and `ImageListener::onImage`, and evidence for
  `decl:ir.AMS_MEL_IR_TIGHT_F32`. It neither replaces the Python release decision
  nor changes the checkout declaration/export dependency closure. The 118
  PY-MEL-046 checkpoints and their predecessor references are unchanged. No
  historical map or unrelated task record was rewritten.


### R1 corrective scope and second integration

Main advanced again to `51e8755f77025d5df3a5e64789675ec39d24e7ae` (tree
`87d2e78aefeee32521302c0b90b8361d05568aae`, PR #342). Ordinary merge
`6b56d62b411a0a8f6df4273c7211e6f989755c99` (tree
`b1d600ceac11b70560a6a3bea9949eaca26844df`) preserved the Rust-only Track
Disable implementation, tests, and task-owned evidence. Native, Ada, and
Python FFI inputs were unchanged. The corrected source is
`6737c72b82f71d99cfa7509263442ef4c629f986` (tree
`21e348ddce44eb7a84886ab983e2fbe73de48568`).

- **P2-1:** Both Close methods recheck `is_open` after diagnostic preparation,
  before reading the original handle, resetting the Return slot, or dispatching.
  A nested Close that consumed or disarmed the owner cannot be followed by a
  second native call. This does not make the owners safe for concurrent use.
  The deterministic seam exercises both owner types after a successful inner
  Close and after an interruption that leaves a non-null slot. All four
  cases failed at the duplicate-dispatch assertion on baseline Python and
  passed in the corrected preflight. The two guard-removal mutations are
  independent and exercise the exact target assertions.
- **P2-2:** The generated receiver/lease reference, the workflow guide, and
  this note distinguish a successful Image Close from refusal while an
  application Buffer remains registered. `image-first` verifies refusal
  leaves the Image open and unregister remains blocked with a live lease;
  `receiver-last` now also explicitly verifies the Image is closed while
  the separate receiver remains open and reports `STREAM_STOPPED` on receive.

The unmerged coverage record now has 119 checkpoints. Official scope digests
changed for `_image_checkout.py#@context`, `ImageCheckoutLease.close`, and
`Scenario.receiver_last`. `ReleaseBoundaryTests.test_reentrant_close_preparation_rechecks_both_owners`
is new. The receiver Close method still cannot be separately claimed under the
same bare `close` symbol without making the validator's lease export resolution
ambiguous; its behavior is covered by that test and a separate mutation. The
mutation runner and documentation tests are outside the record's permitted
language-source directories. The existing ABI declaration closures, canonical
export attestations, and predecessors are unchanged. There is no Float32
Python API or new decision.

### Integrated baseline gates on `f82ab32`

- `make test-native`: 1,397/1,397. The compiled Python suite passed 44 focused
  tests and 283 selected regressions; 216 isolated lifetime cases and all 18
  original mutations passed.
- `make test-python`: native prerequisite passed; Python ran 1,434 tests,
  with one failure (`test_stacked_keepalive_throw`, child exit `-6`, no
  child diagnostic). `make` exited 2. The ordinary runner stopped there,
  before Rust, `make check`, or either Alire gate. An isolated invocation of
  the same test on exported current-main Python with the identical test
  binaries exited 0. This alone does not identify the cause of the original
  abort. The full corrected Python gate is logged separately.
- Standalone and history-aware MEL checks and `make test-policy` exited 0.
  The production ABI comparison, pinned docs build, standalone manifest
  verification, and runtime Python reference exited 0. Baseline manifest
  SHA-256: `116a1d2e8a8c0d663cbacd056eca687bfad905bea3db10105c4fcf6c148311d4`.
- The fresh R1 Clang ASan/UBSan gates exited 0, including 17 fully releasing
  and six retaining native checkout cases, native layout and Float32, and
  the baseline focused Python, releasing, and intentionally retaining cases.

### Reused binaries and outstanding gate evidence

The independent GCC Release, tests-off libraries from the R1 production
comparison are byte-identical, SHA-256
`0c3b252001ef2044ddfa08cb66ed88928f5d2cd6ec3391a9e45c65633c287433`.
Both have 380 defined `ams_mel_*` exports, SONAME `libams_mel_c.so.0`, identical
versioned exports and dependencies, no runtime search path, and no test
exports. The export map is unchanged. Both later commits retain the exact R1
native tree, so the production comparison and native ASan/UBSan results are
reused, not rerun. Corrected Python uses matching checksums for the R1 test and
sanitized binaries. The Rust workspace and Ada/Alire gates that the baseline
runner did not reach are executed separately on the corrected revision.

### Corrective campaign handoff

The first corrective Python lane passed 45 focused tests and both new
mutations. A later restoration check failed loading the test facade with
`file too short` while `make check` was relinking the shared build-tree
library. The original log remains in `p2-python/mutations.log`. The resumed
Python lane runs only the unfinished mutation, lifetime, full Python and
bytecode gates against the private `p2-stable-binaries/` copy; its facade and
IR mock hashes equal the R1 baseline's. No native or sanitizer result was
restarted because of this harness collision.

### Corrective results on `6737c72`

| Gate | Exit | Result |
| --- | ---: | --- |
| Focused checkout and C11 ABI probes | 0 | 45 tests |
| Mutation runner (isolated binaries) | 0 | 20/20 caught; both guard removals failed at the duplicate-dispatch assertion; intact and restored controls passed |
| Compiled mock lifetime repetitions (`AMS_MEL_CHECKOUT_REPEAT=12`) | 0 | 18 scenarios, 216 isolated runs |
| Full `python3 -W error -m unittest discover -s python/tests -v` and `compileall` | 0 | 1,435/1,435, including the Stacked scenario that aborted in the baseline run; bytecode check passed |
| Clang ASan/UBSan, fatal reports | 0 | All 45 focused tests; 12 separately releasing scenarios with leak detection; six deliberately retaining scenarios without leak detection |
| `make check-mel-api-coverage` and standalone/history-aware validation | 0 | 103 IR and 86 MEL tests; one unchanged scoped Python decision against `51e8755` |
| `make test-docs-ci` | 0 | 148 tests |
| Pinned `docs_ci.py build`, independent `docs_ci.py verify`, and `qualify_python_reference.py` | 0 | Manifest SHA-256 `37bb857fc033f69644cd3304d71d31d23a5a28921abfdb4e0a02ebe45760594b`; 288 exports, 274 methods and 45 properties |
| Rust workspace against rebuilt test facade/mock | 0 | 1,163 passed, 19 ignored |
| `make check` | 0 | Build isolation, 22 production shutdown tests, 1,397 native contracts, Ada formatting and Ada suite; Float32 contracts passed |
| `alr -n -C ada build` and `alr -n -C ada/tests run` | 0 | Both passed |
| Final newline, source integrity, and `git diff --check` | 0 | Clean |

The Stacked abort remains an unresolved, non-reproduced observation from the
integrated baseline run (`ordinary/python.log`). The isolated main pass does not
prove a baseline defect or a cause. The corrected full run did not omit the
failing test, and passed on its first complete attempt. No Stacked code or test
was changed. The corrected gate is a pass; neither this disposition nor the
passing isolated invocation converts the original failure to a pass.

The resumed ordinary Python lane verified all five private binaries against
`p2-stable-binaries/sha256.txt` before running and used only those binaries
through `AMS_MEL_NATIVE_LIB` and `AMS_MEL_TEST_PROVIDER_DIR`. Its facade hash
is `c27824129b25449ad7404cc577a30a05043619f007f8d009fe97230f910d3ba4` and its IR
mock hash is `c258d595a1fd21485889ddc80b7c3eb5b188445d12e5f312abf1f252d9a7e1f0`.
Fresh sanitizer build artifacts were not overwritten; the corrected sanitizer
lane checked those hashes separately. Logs, commands, source identities and
binary manifests are under `/tmp/py-mel-046/r1/`. No real provider was run.

### Refresh to PR #345

Main `a6c20358736242fad7d1093eff59a6682454ea05` (tree
`3997c097defdfbd886fb5698b0406a8021a4ec44`) was incorporated by ordinary merge
`49dc6ee63d8966e23ad2d5d758f6674723f22011` (tree
`e2c07039e401465251c8a6c2d7954447c7a09b1b`). The incoming changes are confined
to Rust Track Buffer registration, its tests and its task-owned evidence.
The native, Python and Ada trees, test and build inputs, and Python
predecessors did not change. Their qualification carries forward. The Rust
workspace, coverage against the refreshed base, and pinned documentation
bundle are verified separately because their inputs changed.

The refreshed Rust workspace passed 1,169 tests with 19 ignored against
all five checksum-verified private binaries. The first refreshed attempt
exited 101: its build-tree `libmissing_symbol_rf_provider.so` was absent, so
the RF Admin test reported `LibraryLoadFailed` instead of `SymbolNotFound`.
The passing workspace run used the preserved missing-symbol provider and did
not skip or change that test. Both logs are retained under `final-integration/`.
Standalone and history-aware MEL checks on the refreshed tree exited 0.
Complete Python IR operation coverage remains 64/84; mock qualification
increases 74/84 → 75/84 only for the opaque `Buffer::release()` decision.
There are no unrelated regressions, denominator or exclusion changes, or
unverified promotions. The refreshed pinned docs build, standalone manifest
verification, and runtime Python reference qualification all exited 0;
manifest SHA-256 `0db071dcee1a7706a3e6b651edd87b6ce537fa24e04d12de5614cb1da95b0095`.
The delivered commit differs from this refreshed tree only in this ledger.
The PR records the delivered and GitHub synthetic merge identities.

### Optional ThreadSanitizer observation (unchanged native inputs)

The baseline R1 GCC `-O0 -fsanitize=thread` wrapper returned 0, but native
CTest returned **8: 22/24 passed** (including `ir_float32_contract`). The
separate Python observations were 17/17; the executable example was not in
that selection. The native failures are:

- `image_checkout_allocation`: a **thread-leak report**, with the finished
  completion worker created at `native/src/shutdown.cpp:132`, through
  `ams_mel_ir_channel_send_keepalive` from the allocation test. This is
  consistent with NATIVE-QA-004 F1. The same test and stack were reported in
  the preserved GCC TSan full logs for main `3c91edb870745cf4ec99bcfa540b558112147ba1`
  and Float32 candidate `39d7d2bd12f5afa7edba50412ac75fd45dbc3e7c` under
  `/tmp/q049/logs/`. This comparison establishes prior occurrence, not that
  this worker was proven joined or that the report can be suppressed.
- `image_checkout_wait-close`: the receiver Close's `std::exchange` writes
  the shared handle while `wait_receive` reads it in the native C test.
  This reproduces NATIVE-QA-004 F4 (shared test handle) and matches both
  prior logs. It remains a race, not a TSan runtime limitation.

The baseline R1 native sources, tests and build inputs equal incorporated
main. The P2 changes do not alter them. Existing repository local and hosted
policy does not make the optional full TSan matrix a gate here. These are
recorded limitations, not passes or waived new failures; TSan qualification
is not claimed, and no suppression or policy change was made. Logs, matching
stacks and comparison-log hashes are in `/tmp/py-mel-046/r1/tsan/`.

### Final integration of the StackedImage and Track changes

The previous note-only candidate `7aa81de502fab3be5ae160a9974f063aefa951a4`
(tree `23d9d8be6e585f1e09ba425431cef548a750b865`) passed its final checks
against `a6c2035`. The next main refresh brought in IRMEL-ADA-050 and
RUST-IR-048 (PRs #344 and #346). Ordinary merge
`a46479e82e591536224dff26f658298098341298` (tree
`ac7936a55cd0d67a60196390a390cf8d98c208a0`) incorporates main
`88f98fe88ea63c55827cad5ff1d185506cf9e25d` (tree
`5dd566adb92212246bb1807ec6fb9d9ed71b07f9`). The resulting native tree
`b52466b235bd1f5745f17afa0d712735ef54039c` equals main's, as do the Ada,
Rust, and raw Python IR FFI sources.

Main added four StackedImage header listener exports and changed shared
mock-provider and native test inputs. The Python FFI declarations bind the
new symbols at import. The checkout implementation, both P2 corrections,
checkout scenarios, and 119 scope checkpoints are unchanged. The previous
results stand for their exact source identities; the changed binaries,
compiled-mock and sanitizer dependencies, language interfaces, and docs
bundle were qualified afresh. No Python StackedImage or Float32 acquisition
was added. No optional TSan rerun was used to replace the earlier exit 8.

| Gate on `a46479e` | Exit | Result |
| --- | ---: | --- |
| `make check` | 0 | Build-tree isolation, 22 production shutdown tests, 1,404 native contracts, Ada formatting and Ada suite |
| Focused Python checkout and ABI | 0 | 45 tests |
| Mutation runner | 0 | 20/20 caught, including separate receiver and lease recheck removal; intact and restored controls passed |
| Compiled-mock lifetime repetitions | 0 | 18 scenarios, 216 isolated runs |
| Full Python discovery and bytecode check | 0 | 1,436/1,436 tests; bytecode check passed |
| Rust workspace | 0 | 1,176 passed, 19 ignored |
| `alr -n -C ada build` and `alr -n -C ada/tests run` | 0 | Both passed |
| Fresh Clang ASan/UBSan | 0 | 45 focused Python tests, 12 separately releasing Python scenarios with leak detection, six intentionally retaining scenarios; native checkout releasing and retaining groups and Image layout/Float32 tests passed |
| Independent GCC Release production ABI | 0 | Byte-identical libraries, 384 versioned exports, SONAME `libams_mel_c.so.0`, identical dependencies, no RPATH/RUNPATH or test exports |
| `make test-policy` and history-aware MEL delta | 0 | Includes IR and MEL coverage checks and docs tests; intended task decision only |
| Pinned docs build, standalone manifest verification and Python runtime reference | 0 | All three passed |
| Newline, source integrity, and `git diff --check` | 0 | Clean |

Library SHA-256: `5d104cea01a745e21a42d6b76a52aa181dc890810735d716ddcae5312e721980`.
Documentation manifest SHA-256:
`67ede9f5ec326c31ca7c874f5ec45177a4f77c916e922d87d53c694a2f262107`.
Commands, exit codes, hashes and logs: `/tmp/py-mel-046/r1/live-346/`.

`test_stacked_keepalive_throw` passed in this full refreshed Python run as
well. The original child abort remains unexplained and non-reproduced; this
pass does not retroactively qualify that run. The earlier relink collision
and private binary checksums are retained separately as described above.

Against refreshed main, Python IR operation coverage remains 64/84 complete
and rises from 74/84 to 75/84 mock-qualified. Only Python `Buffer::release()`
changes from raw binding to partial (`mock_profile`) for opaque checkout.
There are no unrelated regressions, denominator or exclusion changes, or
unverified promotions. The delivery commit adds only this qualification note
to the refreshed qualified tree; the PR records the delivery and synthetic
merge identities. No real provider was tested.
