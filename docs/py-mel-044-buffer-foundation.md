# PY-MEL-044 — Safe Python IR host Buffer foundation

`Session.open_host_buffer(size, context=0)` returns a unique `HostBuffer`
owning one standalone, application-owned IR Buffer. The existing native
bridge allocates fixed, zero-filled host storage, calls the provider
`getBuffer` factory and `Buffer::init` exactly once, and retains the provider
Buffer, Session, Control, API manager and provider library. Python allocates
no long-lived storage and never passes a Python address to the provider.
The eight existing `ams_mel_ir_buffer_*` exports are reused; there is no
native, export-map, header or vendor change.

This is **standalone host storage only**. It is not an acquired image, frame,
channel registration, checkout lease, image layout, GPU allocation or RDMA
transfer, and `Buffer::release` is never called.

## Public API

`ams_mel` and `ams_mel.ir` export the same canonical objects (module
`ams_mel`): `HostBuffer`, `BufferInfo`, `BufferFlag`, `BufferImageLocation`
and `HostBufferError`. The implementation is private (`ams_mel._buffer`).

- `HostBuffer.info() -> BufferInfo`, `flags() -> tuple[BufferFlag, ...]`,
  `set_flags(flags)`, `add_flag(flag)`, `read_storage(offset, count) -> bytes`,
  `write_storage(offset, data)`, `close()`, `is_open`, and context-manager use.
- `BufferInfo` is a frozen, picklable value: `storage_size`,
  `initialized_context` (the original values), `provider_size`,
  `provider_context` (the actual signed provider getters, never normalized
  or substituted, possibly negative or different), `buffer_address_matches`
  (exact Boolean) and `image_location`.
- `BufferFlag` preserves `HOST`, `GPU` and `RDMA` (0, 1, 2).
  `BufferImageLocation` preserves `NULL`, `IN_STORAGE` and `OUTSIDE_STORAGE`.
  `IN_STORAGE` establishes no readable image extent, format or stride.
- No handle, ctypes structure, address, view or borrowed native slice is
  public. `HostBuffer()` raises `TypeError`; `copy`, `deepcopy` and pickling
  of an owner are rejected.

## Validation, storage and flags

`size` must be an exact `int` in `1..min(INT64_MAX, SIZE_MAX, sys.maxsize)`;
`context` an exact `int` in the complete signed 64-bit range. `bool`, int
subclasses, floats and out-of-range values fail locally before dispatch.
Native allocation limits and failures remain authoritative. Only a live
Session may create a Buffer; the Session is rechecked after preparation.

Open initializes the output to NULL and the Return to `UINT32_MAX` and calls
native once. A Buffer is published only for `AMS_MEL_OK`, a non-null owner,
Return `0` (Success) and an empty well-formed diagnostic. Any other outcome
that published an owner receives exactly one best-effort Close; its failure
cannot replace the original error and leaves the native graph retained.

Reads return an independent `bytes` object. Writes accept exact `bytes`,
`bytearray` or a one-dimensional C-contiguous `memoryview` of format `'B'`;
other formats, strided or multidimensional views, released views and other
types are rejected. The input is snapshotted before validation and copied
into a temporary ctypes array for the synchronous call; nothing is retained.
Bounds are checked against the immutable original capacity, never
`provider_size`, as `offset <= size` and `count <= size - offset`, before
allocation or native access. An empty span at exactly the end is valid; one
past the end is not. A failed read returns no bytes.

Flags are bookkeeping only: GPU/RDMA never change the host allocation.
`set_flags` accepts any iterable of `BufferFlag` members (not `str`, bytes,
ints, Booleans or other enumerations), validates all elements first and
dispatches once. `flags()` performs a zero-capacity count query, validates
status/count/diagnostic/Return, allocates once and performs at most one copy.
A shrinking vector is accepted. Growth returns `BUFFER_TOO_SMALL` without
retry. Contradictory status/count relationships, missing or non-Success
Returns, impossible counts, counts beyond capacity and unknown or unwritten
elements are protocol inconsistencies. Order, duplicates and emptiness are
preserved in an immutable tuple.

## Ownership and Close

A successful `HostBuffer` keeps no reference to the Python `Session` and
remains usable after the Session is closed or collected. Operations and Close
on one owner require external serialization; the GIL is not a lifetime
guarantee. The native bridge serializes operations on a live handle.

- Successful Close consumes the handle; repeated Close is a no-op and later
  operations fail locally (`PROVIDER_FAILED`, no native status).
- A failed Close that leaves the **same** handle (for example
  `foundation-retained`, where the provider holds another shared owner)
  keeps `is_open` true for an explicit retry; nothing is claimed destroyed.
- A Close that consumed the handle is never retried, even with a malformed
  diagnostic. A contradictory result (success with the handle left, or a
  different handle) makes ownership unresolved: no further native call is
  made, the owner is reported closed and the graph is conservatively retained.
- The finalizer makes one silent Close attempt with null diagnostics, never
  loops, never raises and never calls `shutdown`.
- Context exit closes; an exception from the body is never masked.

Native destruction is the existing order: provider Buffer while host storage
is valid, host storage, then Control, API manager and finally the provider
library. `ams_mel_shutdown` is unchanged and times out while a Buffer owner
is outstanding.

## Errors

`HostBufferError(MelError)` carries `kind`, `native_status`, `diagnostic`,
`diagnostic_required` and `provider_return` independently and pickles
canonically. `provider_return` is the exact `Buffer::init` Return for Open or
the latest `Buffer::getFlags` Return for `flags()`, including unknown values,
and `None` for `UINT32_MAX` or for operations without an upstream Return
(getters, void setters, storage copies and Close). A Success Return with a
native failure stays distinct, for example `foundation-unknown-flag` is
`PROVIDER_FAILED` (11) with Return `0`. Local, closed-owner and preparation
errors have no native status. Malformed or oversized diagnostics retain the
native status, required size and Return; no operation is replayed.

## Compiled-mock example

Use the repository's compiled IR mock in `AMS_MEL_TEST_PROVIDER_DIR`, an
already built facade in `AMS_MEL_NATIVE_LIB` and the package on `PYTHONPATH`.

```python
import os
from pathlib import Path

from ams_mel import BufferFlag, BufferImageLocation, Session

mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
with Session.open(mock, "foundation-normal", "") as session:
    buffer = session.open_host_buffer(4096, context=-20)

# The Session wrapper is closed; the Buffer retains its own native graph.
with buffer:
    info = buffer.info()
    assert (info.storage_size, info.initialized_context) == (4096, -20)
    assert (info.provider_size, info.provider_context) == (4096, -20)
    assert info.buffer_address_matches
    assert info.image_location is BufferImageLocation.IN_STORAGE
    assert buffer.read_storage(0, 4) == bytes(4)  # zero-filled host storage

    buffer.write_storage(0, b"\x00\x01\xfe\xff")
    assert buffer.read_storage(0, 4) == b"\x00\x01\xfe\xff"

    buffer.set_flags((BufferFlag.HOST, BufferFlag.GPU))
    buffer.add_flag(BufferFlag.HOST)  # bookkeeping only; still host memory
    assert buffer.flags() == (BufferFlag.HOST, BufferFlag.GPU, BufferFlag.HOST)
    print(info)
    print(buffer.flags())
assert not buffer.is_open
```

## Scope and coverage

Python IR operations (`ir/operation`) advance by nine: seven complete
(`getBuffer`, `init`, `getSize`, `getContext`, `getFlags`, `setFlags`,
`addFlag`) and two partial (`getBufferAddress` as an equality, and
`getImageAddress` as a three-way classification, because no raw address is
exposed). `BufferFlag` is implemented and regression-tested for all three
published alternatives, but its representation credit stays unverified
(see below). `Buffer::release`,
`Channel::registerBuffer`/`unregisterBuffer`, Scheduling Buffer registration,
image checkout, FrameLease, zero-copy and GPU/RDMA allocation are outside this
task. Scheduling campaign coverage remains **17/19**. Ada classifications,
frozen mappings and earlier task records are unchanged.

Evidence is Linux LP64 and compiled-mock only; no real provider, hardware,
32-bit platform or callback quiescence is established.

### Coverage record and delta

`docs/coverage/changes/python/ir/py-mel-044-buffer-foundation.json` holds ten
Python decisions with `baseline` predecessors, all naming the existing native
ABI symbols. Scoped checkpoints cover 118 units: every public body, dispatch
helper, conversion and owner in `_buffer.py`; `Session.open_host_buffer`; the
changed `@context` units of `_session.py`, `__init__.py` and `ir.py`; and the
regression bodies. `__init__.py#@context` and `ir.py#@context` name PY-MEL-043
as predecessor and revalidate its 40 identities unchanged. No frozen
mapping, scope snapshot, layer lock, earlier task record, Ada classification or
generated report is edited.

`MEL_BASE=origin/main make check-mel-api-coverage-delta` against
`ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7` reports exactly these transitions,
with 0 regressions, denominator, exclusion or unverified-promotion changes:

| Python metric | Before | After |
| --- | ---: | ---: |
| `ir/operation` complete | 57/84 | **64/84** |
| `ir/operation` mock-qualified (complete or partial) | 63 | **72** |
| `ir/operation/Buffer` | 0/9 complete, 9 raw | **7/9 complete, 2 partial** |
| `all/operation` complete | 59/311 | **66/311** |
| `ir/representation` complete | 9/117 | 9/117 |
| `ir/interface` `Buffer` roll-up | raw_binding_only | partial |

`BufferFlag` stays **unverified** with a revised limit. The safe enum exists
and all three alternatives are regression-tested, but the current Python facet
resolver audits annotated dataclass fields only; an enum audit failed with
`conversion or test: BufferFlag`. Complete representation credit is therefore
not claimed and the resolver was not changed. Representation totals are
unchanged.

## Qualification ledger

Starting and incorporated main: `ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7`
(tree `1e245ce1d2c067da79cee158d9104d2622dc9129`), which contains merged PR
#328 (PY-MEL-043) and PR #331 (MEL-COVERAGE-002, `4633f936`). No open PR or
remote branch implemented Python Buffers. The pre-change baseline passed:
native `ir_buffer_foundation`/`ir_buffer_allocation` 2/2, Python 1,301/1,301,
focused ABI/public modules 112/112, and coverage generation. The delivered
commit and hosted results are recorded in the PR, not in this file.

All Python ran with `-W error`. Ordinary artifacts: GCC 14.2 Debug, CMake
3.31.6, Python 3.13.5. Instrumented: Clang 19.1.7 Debug with
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan`
in a separate tree; Python preloaded the matching shared ASan runtime.

| Gate | Result |
| --- | --- |
| `python3 -m unittest test_ir_buffer` | **43/43**: 37 in-process boundary tests plus six groups running 27 isolated compiled-mock subprocess cases. |
| Focused ABI, public modules, package layout, import identity, common channel | **204/204** on the test facade; **112/112** `test_abi test_buffer_abi test_public_modules test_package_layout` on the production facade with `CC=clang-19`. |
| Focused regressions: Buffer, ABI, common channel, Session, shutdown, Image stream/control, Scheduling foundation/Disable | **177/177**. |
| `scripts/test_buffer_python_mutations.py` | **5/5**, each intact 0, mutated 1, restored 0 with its targeted assertion: lost init Return, accepted contradictory Open, unbounded span, discarded retained Close and accepted unknown flag. |
| Deterministic repetitions (`AMS_MEL_BUFFER_REPEAT=12`) | **72/72** subprocesses: parent-close-first, parent-GC-first, context exit (normal and exceptional), retained Close and shutdown fence. |
| ASan/UBSan native `ir_buffer_foundation`, `ir_buffer_allocation` | **2/2** with `detect_leaks=0`. With leak detection on, allocation passed; foundation reports the expected leaks from its deliberately retained `foundation-retained` and `foundation-init-throw` graphs. |
| ASan/UBSan Python Buffer, ABI, public modules, common channel, Session, shutdown, Scheduling foundation/Disable, Image stream | **176/176**, `detect_leaks=0`, no findings. |
| ASan/UBSan leak-checked Python subprocesses | **24/24** non-retaining cases with `detect_leaks=1`; `retained` and `init-throw` passed with leak detection off. Negative control: discarding a live owner without native Close made LeakSanitizer fail (1,093 bytes). **60/60** instrumented repetitions of the five lifetime cases. |
| `CMAKE_GENERATOR='Unix Makefiles' make check` | Exit 0 (263 s): build isolation, **1,394/1,394** native, **21/21** production shutdown, Ada format/tests, newline and diff checks. |
| `make test-python` | **1,346/1,346** and compileall (129 s). |
| `make test-rust` | **1,146** passed, 18 ignored, 0 failed. |
| `make check-mel-api-coverage`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed (103 IR and 49 MEL controls); delta above. |
| `make test-policy`; `make test-docs-ci` | **501** policy tests in 16 suites; **144** docs-CI tests in 9 suites (including the new HostBuffer reference test). |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Both passed (56 s and 124 s) on a detached checkout of the committed implementation tree. |
| C11 `buffer_layout_probe.c` (GCC and Clang 19, `-std=c11 -pedantic-errors -Werror`) | `40 8 0 8 16 24 32 36 0 1 2`, matching ctypes. |
| `check_final_newlines.py`, `check_doc_source_integrity.py` (825 vendor files, 8 workflows), `git diff --check`, `compileall` | Passed. |

The pinned docs build (`docs_ci.py build` under Alire 2.1.1 with GNATdoc
26.0.0 and enhancer 0.1.8) ran on a detached checkout of the committed tree:
349 Python HTML pages, GNATdoc 5,630/5,642 and 125 informational warnings.
Standalone `docs_ci.py verify --manifest-sha` passed. The sealed
`python-reference.json` matched production-facade runtime reflection: 284
exports, 263 methods, 43 properties and three public modules. `ams_mel.ir`
publishes `HostBuffer`, `HostBufferError`, `BufferInfo`, `BufferFlag` and
`BufferImageLocation`; no handle or ctypes name appears.

Independently built production facades (`AMS_MEL_BUILD_TESTS=OFF`) for main
and this branch have identical sorted `readelf --dyn-syms -W` rows for **378**
`ams_mel_*` exports (SHA-256 `0f87265a86b19344dfcc55f320ca29a0c61322e0808b3eccd3eacbf5a8f61071`),
SONAME `libams_mel_c.so.0`, no RPATH/RUNPATH, an identical export map and no
`native/` diff. The production ABI delta is zero.

Development failures, fixed before qualification: Python tests first ran
against a relative library path; test fixtures had wrong diagnostic lengths and
a mutation ordering; the first doc-reference expectation used another default
format; the first docs build used an older local enhancer; a first focused
sanitizer tree omitted the RF and missing-symbol mocks; and three files lacked
final newlines. The ctypes-header comparison in `test_abi` cannot link against
the instrumented facade without the ASan runtime and was run on the ordinary
and production facades instead.

### Limitations

The retained-ownership mock has no relinquish hook, so successful retry after
retention is shown with injected native outputs, not the compiled provider.
Python cannot defend against a native implementation that writes past a
supplied capacity; the bridge remains the trusted boundary. Python
leak detection was off for the broad instrumented selection. No real provider,
hardware, 32-bit target, ThreadSanitizer or callback quiescence is claimed.
Remaining work: Python `ChannelView.register_buffer`/`unregister_buffer`,
Scheduling Buffer registration, image checkout and FrameLease.
