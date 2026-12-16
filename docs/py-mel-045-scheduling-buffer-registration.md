# PY-MEL-045 — Safe Python IR Buffer registration on Scheduling

Use `ChannelView.register_buffer(buffer)` and `ChannelView.unregister_buffer(buffer)`
with an existing `HostBuffer` from `Session.open_host_buffer`. Both calls are
synchronous and use the existing C ABI and private ctypes declarations. The
view is weak and the Buffer has one Python owner. The native bridge checks exact
Session and attachment identity (matching configuration is not sufficient) and
family-specific lifecycle eligibility. Serialize operations and Close on each
wrapper; the GIL is not a lifetime guarantee.

Scheduling permits registration before Enable or after successful Disable.
Known registrations permit Enable and survive Disable. Neither operation closes
the Buffer or transfers ownership. Even a provider refusal or exception that
retains no extra reference can leave an obligation: explicitly unregister on a
live view of the same attachment. Successful logical unregister can leave extra
provider ownership. Buffer access, Buffer Close and Scheduling Enable/Close can
remain blocked until the provider releases the reference and Buffer access or
Close reconciles it. Repeating unregister in that state will not reconcile it.
If the lifecycle has failed and no legal reconciliation is possible, the native
graph is conservatively retained. No automatic unregister, retry, forced release
or callback-quiescence claim is made.

Both methods raise `ChannelOperationError`. Native status, `ErrorKind`, diagnostic
text, diagnostic capacity (including NUL) and exact provider Return are separate.
Return starts at `UINT32_MAX` and maps to `None` if not published. An explicit
provider Success and valid empty diagnostic are required for success. A missing
or unknown Return is not silently converted to Success. An oversized failure
diagnostic retains its size but not partial text; the call is never replayed.

## Typed Close recovery

The baseline disarmed ordinary operations on Scheduling, Track and Stacked even
when native refused to close a still-live owner. A baseline probe registered the
16-byte, context −20 Buffer through the existing private mirror, closed the
original weak view and called typed Close. In all three cases the native handle
was unchanged and Python set the owner to `uncertain`; a fresh view was refused.
The probe used a separately prepared cleanup view to release each baseline graph.

The correction recognizes only native `PROVIDER_FAILED` on the same non-null
original handle with the validated family diagnostic and a previously live owner:

| Owner | Diagnostic (required bytes, including NUL) |
| --- | --- |
| Scheduling | `Scheduling Close requires explicit Buffer unregister and reconciliation` (72) |
| Track | `Track Buffer registrations outstanding` (39) |
| Stacked | Empty diagnostic (1) |

The refusal still raises; a new weak view can then explicitly unregister on the
original attachment. The fix does not resurrect an owner in detach retry state,
reinterpret failed Disable, or grant admission on a changed or merely non-null
pointer. Native lifecycle admission still applies (including after failed
Enable/Disable). Malformed and oversized diagnostics do not prove live ownership.

## Example

Run the executable [Scheduling Buffer example](../python/examples/scheduling_buffer_registration.py)
with the repository `python` directory on `PYTHONPATH`, the compiled facade in
`AMS_MEL_NATIVE_LIB`, and the compiled mock directory in `AMS_MEL_TEST_PROVIDER_DIR`.
It uses only public Python API, the `registration020-normal` fixture, explicit
Enable/Disable and unregister, and verifies that the original bytes round-trip.

## Coverage delta and revalidation

| Python IR metric | Incorporated main | PY-MEL-045 |
| --- | ---: | ---: |
| Scheduling-specific | 11/11 | 11/11 |
| Scheduling inherited | 6/8 | 8/8 |
| Scheduling combined | 17/19 | 19/19 |
| IR complete operations | 64/84 | 64/84 |
| IR mock-qualified operations | 72/84 | 74/84 |

The task-owned record proposes 16 transitions: the two declaring Channel
operations become partial/mock-qualified, their two Scheduling exposures become
complete/mock-qualified, and 12 remaining family exposures become partial without
qualification credit. C2, Health, Instrumentation, Track, Stacked and control-only
Image round trips are compatibility checks, not whole-family qualification.
`BufferFlag` remains unverified in the inventory. Frozen maps, historical task
records, layer locks, exclusions and denominators are untouched.

The changed `_common.py` and `_errors.py` contexts supersede PY-MEL-043
checkpoints and revalidate its 40 existing identities (Disable, common
capabilities, KeepAlive, CommsTest and inherited Comms metadata where applicable,
plus the Scheduling Enable path). The typed Close scopes revalidate previously
credited Scheduling, Track and Stacked operations against their baseline
predecessors. The HostBuffer `_live`, ownership and storage paths are reused with
their PY-MEL-044 checkpoints, not replaced for new functionality. Validation
does not infer new coverage merely because a hash changed.

## Scope and limits

No Image checkout, FrameLease, Buffer release, new acquisition functionality,
GPU/RDMA allocation, native/ABI/raw binding changes, enum coverage changes,
or Ada/Rust changes. Qualification is against the Linux LP64 compiled mock only;
no claim is made about real-provider support, hardware, callbacks outside shared
ownership, 32-bit platforms, or concurrent Close of the same Python wrapper.

## Qualification ledger

- Starting and incorporated main: `1d1a34d8815a4b21c59ce50851cc10ab8b49f385`
  (tree `d28389195dd53a9242b725c6dfa7c7951e8430b8`, merge of #334).
- Implementation: `30282f9cc5cd60f6b0b201ad297f983f5082a4cd`
  (tree `f2b50d0b32be2c84497a685c78fa7d8d96fcd0a8`); test harness environment
  isolation and resealed test scopes: `aa4e4eaaca115f5cbe45d9b50ffb437c17703eb8`
  (tree `9799da5ccf1e34d1692cce6b43eee90c1c78b4bf`). The PR records delivered
  HEAD, its tree, and the separate hosted integration identity.
- Unchanged native tree `4a9c7b853dffce8e2ca9c4ccb687801d342e1b28`; vendor tree
  `47a16b10c1382f84814d63549f1d082c852d1c79`. Separate GCC Release CMake builds
  with `AMS_MEL_BUILD_TESTS=OFF` were byte-identical (SHA-256
  `67bbd5c167ca8830aa814b0b8446ba05be364a34b8caa01e44fd7ca20e141bbe`).
  `readelf --dyn-syms -W` comparison: **380** identical versioned `ams_mel_*`
  name/type/binding/visibility rows (`AMS_MEL_0.1`); SONAME
  `libams_mel_c.so.0`, same `NEEDED` entries, no RPATH/RUNPATH and no test exports.

### Local commands and results

| Command or selection | Observed result |
| --- | --- |
| `make test-native` | 1,395/1,395. Focused native CTest selection `^(channel_buffer_registration_scheduling_\|scheduling_buffer_registration020-)`: 24/24. |
| `make test-rust` | 1,146 passed, 18 ignored, none failed. |
| `make test-ada`; `alr -n -C ada build`; `alr -n -C ada/tests run` | Passed; no Ada source or pin changes. |
| `python3 -W error -m unittest -v test_ir_scheduling_buffer_registration` | 38/38: 23 Scheduling scenarios corresponding to RUST-IR-036, two additional deterministic overlapping operations, six family smoke tests, six boundary tests and the example. |
| Focused Python revalidation (`test_ir_scheduling_buffer_registration`, `test_ir_scheduling_disable`, `test_ir_scheduling_foundation`, `test_ir_track_foundation`, `test_ir_stacked_foundation`, `test_ir_buffer`, `test_ir_common_comms_metadata`, `test_common_channel`) | 263/263. |
| `python3 -W error scripts/test_scheduling_buffer_registration_python_mutations.py` | 10/10, each intact/mutated/restored 0/1/0. Exact Return and sentinel, explicit Success, both final owner checks, all three refusal recoveries, changed pointer and oversized empty-looking diagnostic controls. |
| Deterministic lifetime repetitions | 120/120 Python subprocess invocations (ten scenarios ×12). 72/72 native Clang sanitizer invocations (six scenarios ×12 with CTest `--repeat until-fail:12`). |
| `make check-mel-api-coverage`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | 103 IR/49 MEL controls; delta passed, 16 explicit transitions and one derived Scheduling interface roll-up, zero regressions, denominator/exclusion changes or unverified promotions. |
| `make test-docs-ci` | 145 tests in nine suites, including 27 generated Python reference tests. |
| `python3 scripts/check_final_newlines.py`; `python3 scripts/check_doc_source_integrity.py`; `git diff --check origin/main HEAD` | Passed; 825 vendor hashes and eight workflows verified. |

Both seven-stream scenarios assert exact delivery order for registration,
Enable/CommsTest, Disable and unregister, and count the Comms drop independently
of the Scheduling FIFOs. Refused Close preserves admission and queues; terminal
Close stops admission, preserves queued reports, and defers detach across two
pending common requests. The last request is released through a mock barrier;
the completion-owner and native wait-and-seal probes verify worker retirement
and DSO unload independently. Probes are test-fixture evidence, not a public
quiescence guarantee.

### Sanitizer and development observations

Clang 19.1.7 Debug CMake facade and mock were built separately with
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan`.
The focused C matrix passed 22/22 with LeakSanitizer and 2/2 intentionally
retaining failed Enable/Disable cases with leak detection off. Python preloaded
the matching runtime and passed all 38 focused tests with fatal ASan/UBSan and
`detect_leaks=0`. The releasing public-only example passed with leak detection
on. The distro CPython test harness also exposed a 741-byte allocation from
Python bytecode loading under LeakSanitizer; a no-registration fixture on the
incorporated base reproduced the same allocation. All **29/29** fully releasing
compiled-mock Python cases passed with `detect_leaks=1` against the same
instrumented binaries when using a fresh empty `PYTHONPYCACHEPREFIX` and
`PYTHONDONTWRITEBYTECODE=1` to load source instead of cached bytecode. No sanitizer
suppression was added.

Early test iterations corrected fixture names and a documentation link
expectation. A full Python attempt exposed the required `ChannelView` public
member baseline update. Later concurrent validation of the mutable CMake test
build caused subprocess `file too short`/`invalid ELF header` errors; independent
focused runs used a read-only-by-convention binary snapshot, and aggregate gates
were rerun serially. The first documentation attempt used an old enhancer at an
existing path, and a later run detected a moving source revision during its
identity check. Final document qualification uses a fixed checkout and pinned
tools, without modifying the documentation policy or its pins. Previously
recorded intermittent Stacked KeepAlive and CameraProtect finalization findings
are unrelated and are not cleared by this focused campaign.
