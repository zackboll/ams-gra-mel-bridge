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

## PY-MEL-045-R1 — Reconciliation with declaration-scoped Python evidence

PR #336 passed review and hosted CI at `dce6e979650057885c244dba170270340cbc2a2e`
(tree `f3fad0b907d68cc1f375cc324eaa7386f7cd308f`) on main `1d1a34d`. Then
MEL-PARALLEL-002 (#340) made Python ctypes partitions and domain export modules
reviewable only through `decl:<domain>.<name>` and `export:<Name>` units (see
the [methodology](coverage/methodology.md)). This record did not have those units.
R1 merges current main into the existing branch with an ordinary merge, then
adds only the missing task-owned checkpoints. No implementation, test, example,
decision, status, qualification, limit or existing checkpoint changes.

| Identity | Commit | Tree |
|---|---|---|
| Previously reviewed HEAD | `dce6e979650057885c244dba170270340cbc2a2e` | `f3fad0b907d68cc1f375cc324eaa7386f7cd308f` |
| Original merge base | `1d1a34d8815a4b21c59ce50851cc10ab8b49f385` | `d28389195dd53a9242b725c6dfa7c7951e8430b8` |
| Incorporated `origin/main` (#337 merge) | `3c91edb870745cf4ec99bcfa540b558112147ba1` | `fc5cac8b117083bc99f27838d30892fc4ff06ea0` |
| R1 merge of `origin/main` (no conflicts) | `ef27f276a9db1fba41eaa293d3e95fc567866051` | `e33380e9a6d6bf14ba9d8878b73bf05fb4ba84bb` |
| R1 evidence commit (before this ledger) | `6af8993e297e37be880bfdc88b9c71ede97f0e84` | `17b938235b602c6a7aa78bc19b6670bfa93a15c0` |

### Original diagnostic

A disposable worktree merged `dce6e97` into `3c91edb` with `git merge --no-ff`.
The merge had no conflicts and produced tree `e33380e…`, the same tree as the
R1 merge. With the record unchanged, `python3 scripts/check_mel_api_coverage.py`
exited **1**, with and without `MEL_BASE=origin/main`:

```text
MEL coverage validation failed: missing Python ABI declaration scopes: common.AMS_MEL_OK,
ir.AMS_MEL_IR_RETURN_SUCCESS, ir.IrChannelHandle, ir.ams_mel_ir_channel_close,
ir.ams_mel_ir_channel_register_buffer, ir.ams_mel_ir_channel_unregister_buffer
```

The validator stops at the first failing decision. It therefore lists only the
declarations reached through the shared `_common.py` scopes. The table below
also includes the per-family owner roots and canonical exports.

### Checkpoints added (22)

The derivation repeats `replay336()` in `scripts/replay_mel_parallel_002.py`.
For each implemented Python decision, it resolves the direct facade references
in that decision's attested `public`/`dispatch` scopes (row and typed owner)
with `mel_python_abi.Inventory.references`. When an attested public scope is a
method, the derivation adds the canonical `export:` unit of its class. A
checkpoint's `affected` set lists only the decisions whose own attested scopes
reach it. Digests and complete dependency closures come from
`mel_python_abi.checkpoint` and `mel_scopes.units`. They were also compared
with the output of `python3 scripts/mel_scopes.py` for both partitions and `ir.py`.

The result is **22** checkpoints (14 `decl:`, 8 `export:`), the same count as
the #340 replay. Between the replay candidate `cbbc0c6` and current main, these
files are byte-identical: `_native_common.py`, `_native_ir.py`, `_native_rf.py`,
`ir.py`, `common.py`, `__init__.py`, `_native.py` and every consumer source
attested by PY-MEL-045. The later main merges (#329, #337) changed other units
only, so the required set did not change.

| Unit | Digest | Affected | Predecessors | Reached from |
|---|---|---:|---|---|
| `_native_common.py#decl:common.AMS_MEL_OK` | `3d4700e11ec8…` | 16 | `mel-coverage-002-python-prioritized-audit` | `ChannelView._change_buffer_registration` |
| `_native_common.py#decl:common.AMS_MEL_PROVIDER_FAILED` | `3e48ea80acc8…` | 6 | `baseline` | Scheduling, Track, Stacked `close` |
| `_native_ir.py#decl:ir.AMS_MEL_IR_RETURN_SUCCESS` | `ca99aca02ed3…` | 16 | `baseline` | `ChannelView._change_buffer_registration` |
| `_native_ir.py#decl:ir.IrChannelHandle` | `c4784da5aee9…` | 16 | `baseline` | `ChannelView._from_owner`, `_open_channel_view` |
| `_native_ir.py#decl:ir.ams_mel_ir_channel_close` | `bbb1d4f27269…` | 16 | `baseline` | `ChannelView._from_owner`, `_open_channel_view` |
| `_native_ir.py#decl:ir.ams_mel_ir_channel_register_buffer` | `1db8d51db0db…` | 16 | `baseline` | `ChannelView.register_buffer` |
| `_native_ir.py#decl:ir.ams_mel_ir_channel_unregister_buffer` | `70a0d2fa756a…` | 16 | `baseline` | `ChannelView.unregister_buffer` |
| `_native_ir.py#decl:ir.ams_mel_ir_channel_from_{c2,health,instrumentation,scheduling,stacked,stream,track}` (7) | per unit | 2 each | `baseline` | the family's `channel_view` |
| `ir.py#export:ChannelView` | `09842dbf1813…` | 16 | `py-mel-044-buffer-foundation` | `ChannelView.register_buffer`, `unregister_buffer` |
| `ir.py#export:{ControlChannel,HealthStatusChannel,ImageStream,InstrumentationChannel,StackedChannel,TrackChannel}` (6) | per unit | 2 each | `py-mel-044-buffer-foundation` | the family's `channel_view` |
| `ir.py#export:SchedulingChannel` | `ec54b03beee4…` | 2 | `mel-coverage-002-python-prioritized-audit` | `SchedulingChannel.channel_view` |

Scopes are narrow. `AMS_MEL_PROVIDER_FAILED` covers only the six Scheduling,
Track and Stacked exposures whose typed Close scopes reach it. Each
`channel_from_*` declaration and each family export covers only that family's
two exposures.

**Predecessors.** The #340 replay used `["baseline"]` everywhere. Here each
unit instead names its live tips on the incorporated main, as the methodology
requires. The tips were taken from the production resolver over every other
merged record, including crosswalk projections. Every live tip attests the
same digest, and for `decl:` units the same dependency map, so no earlier
review is contradicted or superseded.

### Implementation unchanged

Each path PY-MEL-045 changed relative to `1d1a34d`, apart from this record and
this note, has the same blob in `dce6e97` and in the R1 delivery: `_common.py`,
`_errors.py`, `_scheduling.py`, `_stacked.py`, `_track.py`, the example,
`test_ir_scheduling_buffer_registration.py`, `test_common_channel.py`,
`docs/tests/test_python_api_reference.py` and the mutation script. Relative to
`origin/main`, the delivered tree differs only in the 12 PR-owned paths. The
`native/src`, `native/include`, `native/vendor`, `ada` and `rust` trees are the
same at `1d1a34d`, `3c91edb` and the delivery. In between, main changed only
native *tests* and their CMake wiring (NATIVE-QA-004 pthread harness), plus
the Python ctypes/export/ABI-test partitioning (#340). The production facade,
mock providers, ABI and PY-MEL-045 sources are untouched. The 61 original
checkpoints, all 16 decisions, `reason`, `qualification` and `evidence` are
unchanged. The record diff adds 477 lines and deletes none.

### Coverage

Relative to the incorporated main `3c91edb`,
`MEL_BASE=origin/main make check-mel-api-coverage-delta` reports the same 16
transitions and one derived Scheduling interface roll-up as the original
qualification. It also reports 0 regressions, 0 denominator or exclusion
changes, 0 unverified promotions, 4 qualification changes and 14 limitation
changes.

| Python IR metric | Incorporated main `3c91edb` | PY-MEL-045-R1 |
| --- | ---: | ---: |
| Scheduling-specific operations | 11/11 | 11/11 |
| Scheduling inherited | 6/8 | 8/8 |
| Scheduling combined | 17/19 | 19/19 |
| IR complete operations | 64/84 | 64/84 |
| IR mock-qualified operations | 72/84 | 74/84 |
| IR inherited complete | 36/56 | 38/56 |
| IR interface complete | 0/12 | 1/12 |
| IR complete representations | 13/117 | 13/117 |

The only main-side difference from the original table is in IR
representations: 9/117 on `1d1a34d`, now 13/117 on `3c91edb`. #329 contributed
those four mock-qualified representation audits. PY-MEL-045 changes no
representation. Pooled complete operations (276/933) and three-language
operation parity (47/311) are unchanged. The shared `Channel` declarations stay
partial (qualified for Scheduling only). The other 12 family exposures stay
partial without qualification credit.

### Negative controls

Each control edits only this record in a fresh detached worktree of `6af8993`
and runs the production validator. It then restores the record and runs the
validator again. Every restored run exited 0.

| Control | Expected | Exit | Restored exit | Diagnostic |
|---|---|---:|---:|---|
| `drop-decl-register` | reject | 1 | 0 | missing Python ABI declaration scopes: ir.ams_mel_ir_channel_register_buffer |
| `drop-decl-ok` | reject | 1 | 0 | missing Python ABI declaration scopes: common.AMS_MEL_OK |
| `drop-decl-provider-failed` | reject | 1 | 0 | missing Python ABI declaration scopes: common.AMS_MEL_PROVIDER_FAILED |
| `drop-decl-from-scheduling` | reject | 1 | 0 | missing Python ABI declaration scopes: ir.ams_mel_ir_channel_from_scheduling |
| `drop-export-channelview` | reject | 1 | 0 | missing canonical Python export scope: python/ams_mel/ir.py#export:ChannelView |
| `drop-export-scheduling` | reject | 1 | 0 | missing canonical Python export scope: python/ams_mel/ir.py#export:SchedulingChannel |
| `stale-dependency-closure` | reject | 1 | 0 | Python ctypes declaration or dependencies require review: decl:ir.ams_mel_ir_channel_close |
| `fork-export-predecessor-same-digest` | accept | 0 | 0 | validation succeeds (same digest and dependencies on an independent branch) |
| `fork-decl-predecessor-same-digest` | accept | 0 | 0 | validation succeeds (same digest and dependencies on an independent branch) |
| `predecessor-without-node-on-unit` | reject | 1 | 0 | invalid predecessors: ('python/ams_mel/ir.py', 'export:ChannelView') |
| `predecessor-unknown-task` | reject | 1 | 0 | invalid predecessors: ('python/ams_mel/_native_common.py', 'decl:common.AMS_MEL_OK') |
| `redundant-reconciliation` | reject | 1 | 0 | redundant reconciliation: py-mel-045-scheduling-buffer-registration |
| `wrong-affected-only` | reject | 1 | 0 | missing Python ABI declaration scopes: ir.ams_mel_ir_channel_from_track |

Result: **13/13** controls matched expectation.

The two same-digest fork controls record existing validator behaviour:
`mel_changes.tip` accepts identical evidence from independent consumers. They
do not relax anything, and the delivered record names the live tips regardless.

### Local qualification of the R1 delivery

All gates ran serially on `6af8993e297e37be880bfdc88b9c71ede97f0e84`
(tree `17b938235b602c6a7aa78bc19b6670bfa93a15c0`), with `origin/main` = `3c91edb`.

| Gate | Command | Exit | Result |
|---|---|---:|---|
| test-policy | `make test-policy` | 0 | 541 tests in 16 suites, OK |
| check-ir-api-coverage | `make check-ir-api-coverage` | 0 | 103 tests, OK |
| check-mel-api-coverage | `make check-mel-api-coverage` | 0 | 103 + 86 tests, OK |
| mel-check-standalone | `python3 scripts/check_mel_api_coverage.py` | 0 | Python IR inherited 38/56, operations 64/84, interface 1/12 |
| mel-delta | `env MEL_BASE=origin/main make check-mel-api-coverage-delta` | 0 | 16 transitions + 1 derived roll-up; 0 regressions/denominator/exclusion/unverified |
| check | `make check` | 0 | production shutdown 21/21; native 1396/1396; build isolation PASS; Ada format; IR coverage 103 tests |
| test-python | `make test-python` | 0 | native 1396/1396; Python 1392 tests, OK |
| focused-045 | focused `test_ir_scheduling_buffer_registration` (`-W error`, test build) | 0 | 38 tests, OK |
| focused-revalidation | focused revalidation of 8 Python test modules (`-W error`) | 0 | 263 tests (8 modules), OK |
| mutations | `python3 -W error scripts/test_scheduling_buffer_registration_python_mutations.py` | 0 | 10/10 mutants killed; intact and restored pass |
| test-rust | `make test-rust` | 0 | 1146 passed, 0 failed, 18 ignored |
| alr-build | `alr -n -C ada build` | 0 | build succeeded |
| alr-tests | `alr -n -C ada/tests run` | 0 | Ada test build and run succeeded |
| final-newlines | `python3 scripts/check_final_newlines.py` | 0 | clean |
| source-integrity | `python3 scripts/check_doc_source_integrity.py` | 0 | clean |
| diff-check | `git diff --check origin/main HEAD` | 0 | clean |
| status-clean | `git status --porcelain --untracked-files=no` is empty | 0 | no tracked modifications |
| api-docs | pinned `docs/tools/docs_ci.py build`, then separate `verify` on a fixed checkout | 0 | build and verify exit 0; manifest SHA-256 `da9973d2720319d12f956cc7f0a2a028b46dfe806e466c220e688a51693dda03` |
| production facade | GCC Release CMake, `AMS_MEL_BUILD_TESTS=OFF` | 0 | SHA-256 `67bbd5c1…` byte-identical to original; 380 identical exported symbols |
| Python reference | `scripts/qualify_python_reference.py` against that facade | 0 | 284 exports, 265 methods, 43 properties; both new `ChannelView` anchors present |

In the `test-policy` log, two `0% tests passed` CTest blocks are intended
failing fixtures inside `test_real_ctest_failure_propagation`, which itself passes.

Sanitizer and ABI evidence from the original delivery is **reused, not
rerun**. It still applies because these inputs are byte-identical: the
production native sources, headers, vendor tree, mock providers and every
PY-MEL-045 Python implementation and test source. NATIVE-QA-004 changed only
native test threading and records its own focused TSan qualification. The
ordinary native, Python, Rust and Ada suites were rerun on the R1 tree as
listed above.

### Remaining limitations

All earlier limits stand: compiled mock only, Scheduling as the only qualified
family, and no claim about real providers, hardware, callback quiescence or
32-bit platforms. `BufferFlag` remains unverified. R1 claims no additional API
completeness.
