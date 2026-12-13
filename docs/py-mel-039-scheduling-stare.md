# PY-MEL-039 — Safe Python Scheduling StareTask binding

`SchedulingChannel.exec_stare(task)` exposes the published
`SchedulingChannel::exec(IRSTStareTask)` overload using the existing C facade.
Scheduling-specific Python interface coverage advances **7/11 → 8/11**; the
six Scheduling-specific metadata receivers remain **6/6**. The inherited
communications receiver is unchanged and is not counted among those six. Scan,
Track and PrioritizedTrackList submission remain outside the Python surface.
The reviewed native/Ada inventory and its classifications are unchanged.

## Values and ABI

`ams_mel` and `ams_mel.ir` export the same frozen owned dataclasses,
`SchedulingStareParameters` and `SchedulingStareTask`. Their fields match the
[Rust binding](rust-ir-024-scheduling-stare.md), the
[native/Ada binding](irmel-ada-023-scheduling-stare-task.md) and the published
`IRSTStareTask`, `StareTaskParam` and `TaskInfo` at IR MEL revision
`8d9224519f12b44e0b28815755c56a32a28d24a0`.

| Public field | C representation | LP64 offset |
| --- | --- | ---: |
| `parameters.center_azimuth_rad` | binary64 radians | 0 |
| `parameters.center_elevation_rad` | binary64 radians | 8 |
| `parameters.duration_ns` | signed int64 nanosecond count | 16 |
| `parameters.elevation_frame` | uint32, `INERTIAL=0` or `AIRCRAFT=1` | 24 |
| `parameters.azimuth_frame` | independent uint32 frame | 28 |
| `command_id` | unsigned uint32 | 32 |
| `task_info` | unchanged 24-byte `SchedulingTaskInfo` mirror | 40 |

The existing `IrStareTaskV1` is 64 bytes with alignment 8. The C11 Stare and
TaskInfo probes verify the signature and offsets, including the nested relative
offsets 0, 8, 12, 16 and 20. The angles are stored as plain Python floats using
the existing numeric-to-double validation. Binary64 inputs pass without angle
normalization; qualification includes signed zero, subnormal, finite extreme,
infinity and quiet NaN test patterns on the tested platform. Duration and
command ID require plain integers of the indicated widths; Booleans, integer
subclasses and enum substitutions are rejected. Both frame fields require
members of the canonical `CoordinateFrameReference` enum independently. The
canonical `SchedulingTaskInfo` and `TaskListAction` are reused. Construction and
submission reject malformed or incomplete values. Submission marshals the
validated snapshot rather than rereading the public values. No unit or frame
conversion, epoch, inferred identifiers, or physical feasibility checks are
introduced. The production ABI delta is zero.

## Submission, metadata and ownership

Enable explicitly before submission. Serialize operations and Close on the same
owner. Stare and Abort share a private publication helper, not a new completion
engine. It prepares the Python request owner before dispatch, checks the channel
again after argument and diagnostic preparation, and rejects success without an
owner. An unexpected output owner is offered once to best-effort cleanup without
replacing the primary failure. There is no automatic retry; a submission error
does not prove the provider did no work.

`ReturnRequest.wait(timeout_ms)` observes completion separately from submission.
A completed `CommandReturn` (including non-success Return values) is distinct
from a structured `ReturnRejected` with the full MEL diagnostic. A zero timeout
polls. A finite timeout does not cancel; terminal waits observe the cached
outcome. Observer Close does not cancel admitted work. An admitted request can
outlive the public channel, weak view and Session. Existing native semantics
govern deferred cleanup and provider residency: successful retirement can unload
the provider after the final owner releases, while a failed deferred detach can
leave the provider retained and report a completion error.

Submission and observation neither register nor consume metadata, fabricate a
report, nor correlate identifiers. Even an independently delivered matching
acknowledgement does not complete the future. Metadata observer closure does not
cancel it, and the other registered receivers remain independent.

## Compiled mock example

This public-only example requires `AMS_MEL_TEST_PROVIDER_DIR` to name the
repository's compiled test-provider directory. Use it only with that mock. A
mock completion does not establish physical execution, pointing accuracy or
image acquisition. No hardware, operational scheduling algorithm or real
provider is used or qualified here.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, CoordinateFrameReference, ReturnCompleted,
    SchedulingConfig, SchedulingStareParameters, SchedulingStareTask,
    SchedulingTaskInfo, Session, TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
task = SchedulingStareTask(
    command_id=0xFFFFFFFF,
    parameters=SchedulingStareParameters(
        -0.0, 1.25, CoordinateFrameReference.INERTIAL, CoordinateFrameReference.AIRCRAFT, -17,
    ),
    task_info=SchedulingTaskInfo(-1, 0xF1234567, TaskListAction.NORMAL, 0, 0x80000001),
)
with closing(Session.open(mock, "sched-stare-success", "")) as session:
    with closing(session.open_scheduling_channel(config)) as channel:
        channel.enable()
        with closing(channel.exec_stare(task)) as request:
            channel.close()
            session.close()
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print(f"Mock StareTask Return: {result.value.name}")
```

## Qualification ledger

Starting and incorporated `origin/main` (PR #309):
`dbff5ce21027fc71b6469e4da5be7cb173064a9f`, tree
`a1dd0c9271a9154c46438a30712cd0a59f8e92cd`. The implementation, tests and
example were qualified at `edd7894ac397c9363200ba53653c62d33a3cd679`, tree
`70c1dfcd47aa7eb53ad44599715d033c9bfd7ec2`. This ledger is a subsequent
documentation-only change; the PR records delivered HEAD and its hosted
synthetic merge identity separately. Local logs and exit files are retained in
`/tmp/py-mel-039`.

| Gate | Result |
| --- | --- |
| `ctest --test-dir native/build-tests -R '^ir_scheduling_stare_' --no-tests=error --output-on-failure` | Exit 0, all 37 enumerated cases, including the C11 layout and C++ conversion probes. |
| Focused `python3 -W error -m unittest -v` | Exit 0, 431 tests: 15 StareTask, all AbortTask and other Scheduling regressions, common channel, admission, C2 Return consumers, exact public modules and ABI. Clang C11 Stare/TaskInfo probes also passed (exit 0, 2 tests). |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel python/tests` | Both exit 0; all 1,225 Python tests passed. |
| Focused Clang 19 ASan/UBSan | Exit 0: 37 native cases and 155 Python tests (Stare, Abort, common channel and ABI). Leak detection was off for the broad focused selection, and on for eight non-retaining Stare cases (exit 0). No sanitizer suppressions. |
| Bounded deterministic lifetime repetitions | Exit 0: 48 ordinary and 48 instrumented Python subprocesses for parent-first, observer-first, detach failure and independent metadata; 48 instrumented native case executions (four cases × 12). |
| `python3 -W error scripts/test_scheduling_stare_python_mutations.py` | Exit 0 against both ordinary and instrumented test facades. Five Stare and five equivalent Abort controls; all originals and restorations exited 0, all mutations exited 1 at the intended assertions. |
| `make check` (Unix Makefiles) | Exit 0: native tree isolation, 13 shutdown cases, 1,342 native cases, Ada formatting, coverage, smoke and public examples. |
| `make test-policy`; `make check-ir-api-coverage` | Both exit 0: 339 policy tests, 96 IR coverage controls; 127 headers and 148 operations, including the unchanged 70 `safe_ada` operations. |
| Pinned `docs_ci.py build` and `verify --manifest-sha` | Both exit 0: GNATdoc 26.0.0, GNAT 16.1.0, GPRbuild 26.0.0, enhancer 0.1.8, Rustdoc 1.98.1. The local sealed site has 3,323 files; 123 informational GNATdoc warnings. |
| Python reference and mock example with production facade | Exit 0: standalone and mixed-site reference source inventories checked with runtime reflection; 268 exports, 247 methods and 41 properties. Public-only mock example returned `SUCCESS`. |
| Final newline, source integrity and whitespace | Exit 0: 825 vendored files unchanged; historical coverage archive and workflows unchanged. |
| `nm -D` / `readelf -d` | Exit 0: 363 byte-identical `AMS_MEL_0.1` export names/types versus PY-MEL-038; no test hooks; SONAME `libams_mel_c.so.0`. |

Qualification used Linux x86-64 and CPython 3.13.5. The current native tree
`d575a373a13e6751fd8ef20d1e6cc11a60398de6` differs from PY-MEL-038's
`dc8da9458781ee4b77216a23523033af13c4b857` only in the mainline mock provider
fixture; **this feature changes no native source**. The prior production
facade was reused only for an additional reference cross-check after verifying
the production source identity, compiler configuration, ELF dependencies, lack
of instrumentation and binary hash. Ordinary builds used GCC 14.2.0, Debug,
Unix Makefiles. Focused instrumented builds used Clang 19.1.7, Debug, Ninja,
and `-fsanitize=address,undefined -fno-sanitize-recover=all
-fno-omit-frame-pointer -shared-libasan`; dependencies and ASan/UBSan imports
were checked. The changed mock was rebuilt in both configurations.

| Artifact | SHA-256 |
| --- | --- |
| Fresh production facade | `faa8508ef7a415673d1aacf284114ff32fd5f1338b31fed60d04145115c0c216` |
| Verified prior production facade | `233b9deade2c585301e0f92081acfef2379af2e0ecced6fbcbcfd79480355219` |
| Ordinary test facade | `bc3aa72d9cc9b4c404f119b3adf5a8e1d0ffaef22cea653a3fecbd4214b6aa14` |
| Ordinary IR mock | `87b997c6d239552e98c126589dfc156ac2a1d9b30a288c2b9056c33203df6f62` |
| Instrumented facade | `be55094d7d7a25ec0505a8b31f8c83ec69edd2b8dfa138b5dd2dbcc7ffec633c` |
| Instrumented IR mock | `68e0318eec4bd5147446c639d6b97fdbca64e8c32bfc8054da999014179e87c8` |
| Production export inventory | `38d7f7c236f3db9fd3bf50e65c15474684aab52be26ba66c153b0f7caa7b7170` |

Development retries are not passing evidence: the first sanitizer invocation
exited 8 with an unresolved Clang runtime search path; the initial Python
fixture and broad instrumented selection exited 1 (injected diagnostic call
shape and an unbuilt RF mock, respectively). The first mutation run exited 1
when the Abort revalidation test also hit unrelated ctypes conversion errors;
the targeted truncation test isolates the intended assertion. A missing final
newline check, a superseded-source docs run and a verify run without the
manifest digest each exited 1 before correction. The Ada portion of `make
check` reconfigured the test tree for provider targets only; the subsequent
focused CTest initially exited 8 without the test executables. Rebuilding only
the three named targets restored all 37 cases. The first complete Python run
also exited 1 because that reconfiguration left `missing_symbol_rf_provider`
unbuilt. Building that target restored its isolated negative test and the full
Python suite without changing any test or production source.

The full native sanitizer campaign was not repeated. The five RF protected-page
cases, Track invalid-enum UBSan finding, separate RF interval-event timeout and
historical lifetime/teardown findings remain open (see the
[PY-MEL-038 ledger](py-mel-038-scheduling-abort.md#qualification-ledger) and
[RUST-IR-030 findings](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings)).
No real provider, physical execution, 32-bit target, ThreadSanitizer or complete
Python Scheduling parity is qualified.

## R1 — Main reconciliation

The original ledger above records the qualification of the original tree and
is not rewritten. R1 starts from independently reviewed PR #313 HEAD
`8ab8e00269989ca3167c371d7287ddb1c469756d` (tree
`de92405956ef6ef54fc68893def0372dbd14aa1d`). Requested main
`f46614574589a52c06646311f2049851a4de7aaf` (PR #311) was already an ancestor
of fetched main `0914d063440e20cbd0c3e92eecf216344d9bf1a1` (tree
`18d624e51e767b81c93d196d63183b54fc1ea929`). The later PR #312 adds Rust
Instrumentation level commands and its task document; it does not change the
native or Python baseline. The ordinary two-parent merge qualified here is
`057a7ece05566e7b255758f593f16a613aff8703` (tree
`c4aacaf654c4670b20cc8935ebd44c1cdfe2b2f9`). The PR records the ledger-only
delivery commit and its hosted synthetic merge identity separately.

Git merged the shared Python ABI test without a conflict. It retains the
StareTask and nested TaskInfo layout checks and main's CandidateObject symbol
and 364-entry inventory checks. All previously reviewed Python feature source
and feature tests, except for main's independent additions to the shared ABI
test, are byte-identical. Main's private `_native.py` change is untouched, as
are its native, Ada, Rust and reviewed coverage inventory changes. Python
Scheduling coverage stays **8/11**, with metadata **6/6**. The count of 71
`safe_ada` operations on current main includes Image CandidateObject from #311,
not a PY-MEL-039 coverage change.

### R1 build inputs and ABI

PR #311 changed the public ABI header and export map, the Image lifecycle and
shared Track metadata queue, the IR mock's Image and detach fixtures, the C11
Image and Track contracts, and the shutdown regression. The native subtree
changed from `d575a373a13e6751fd8ef20d1e6cc11a60398de6` to
`93b3fa387cb8e48a9efbcd4477a951d803f192a3`. The Scheduling translation unit,
common channel dispatch, Stare/Abort native contract sources and the mock's
Scheduling class are unchanged. The production facade, contract facade, IR
mock and dependent native tests were rebuilt with GCC 14.2.0, Debug, Unix
Makefiles. The focused Clang 19.1.7 ASan/UBSan build used a separate Debug Ninja
tree for the facade, mocks and selected test targets, with the original
instrumentation flags and no suppressions. The rebuilt instrumented facade
and IR mock load `libclang_rt.asan-x86_64.so` and import ASan and UBSan handlers.

An independent tests-off production build from the exact fetched main was
compared with the reconciled production build using `nm -D` and `readelf`.
The only addition over the original 363-export inventory is main's
`ams_mel_ir_image_candidate_open@@AMS_MEL_0.1`. All 364 versioned exports
match current main, including type, binding, and visibility; the only other
defined dynamic symbol is the version node. **Zero exports are attributable
to PY-MEL-039.** Both facades have SONAME `libams_mel_c.so.0`, the same ELF
dependencies (libstdc++, libm, libgcc_s, libc, and the ELF loader), no
RPATH/RUNPATH, no sanitizer instrumentation, and no test hooks.

| Rebuilt artifact or inventory | SHA-256 |
| --- | --- |
| Current main production facade | `767e6ef3bbd259b63c906633b44d45a0660d3be9167324dacb0f75d4eddda43e` |
| Reconciled production facade | `6d9d3cfed6f5a107d9b44f6ebd2ff2b579f7242bff9f756bb76a2822e90de69a` |
| Ordinary contract facade | `aa7a7f713ce9e89da9dff94b4fd74c5977d268f8c34cacc81a12d0c99e185370` |
| Ordinary IR mock | `d4ca5cb7dd0f9b877b753052352678cdf8cc8ee64a2a4230fa8d19c5606b3477` |
| Instrumented facade | `3e12dab017d0e69032ef91ef2cb7b484317b0551b22be66058cc1bbe0be57d3d` |
| Instrumented IR mock | `cf5f33acc90853bb6c1ae0dc13b7d4101be24379ed93154114b4aaeb05a34ede` |
| Export inventory (`nm` type and versioned name) | `05cdf98796798b61951aaaeae0878d8f88e959883dfba0d8cdaa4469ade6130e` |
| Export inventory (`readelf` type/binding/visibility/versioned name) | `caa74c9870264162c6b5ad4b391697c978d3efe2eb18a070652d47ad495818f8` |

### R1 requalification

All passing results below use R1 source and rebuilt artifacts. Ordinary
Python tests use an isolated binary snapshot of the rebuilt test facade and
provider fixtures so that the build-tree isolation and Ada checks cannot
rewrite a library under active tests. The snapshot includes the RF
missing-symbol fixture. Local commands and results are retained under
`/tmp/py-mel-039-r1`; the original evidence remains under `/tmp/py-mel-039`.

| Gate | Result |
| --- | --- |
| `python3 -W error -m unittest -v test_ir_scheduling_stare test_ir_scheduling_abort test_abi` | Exit 0, 108 tests; the Clang C11 StareTask and AbortTask/TaskInfo layout probes also passed (2/2). |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel python/tests` | Both exit 0; all 1,225 Python tests passed. |
| `python3 -W error -m unittest -v test_abi` with the production facade | Exit 0, 78 tests, including the authoritative ABI header probe and the exact 364-entry ctypes inventory. |
| `ctest --test-dir native/build-tests -R '^(ir_(scheduling_(stare\|abort)_\|image_\|stream_\|nuc_\|track_metadata_)\|channel_disable_(image\|acquisition)_\|channel_buffer_registration_(image\|acquisition)_\|image_checkout_)' --no-tests=error --output-on-failure` | Exit 0, all 174 affected native cases, including the Stare/Abort layout and conversion probes, new Image CandidateObject C11 contracts and existing Track contract. |
| `CMAKE_GENERATOR='Unix Makefiles' make check` | Exit 0, 1,346 native tests, 13 production shutdown cases, build-tree isolation, Ada formatting, coverage, smoke and public examples. |
| Focused ASan/UBSan `ctest -R '^ir_(scheduling_(stare\|abort)_\|image_candidate_)' --no-tests=error --output-on-failure` | Exit 0, all 61: 37 StareTask, 20 AbortTask, and 4 Image CandidateObject cases. Eight selected non-retaining StareTask cases also passed with leak detection enabled. |
| Focused ASan/UBSan `python3 -W error -m unittest -v test_ir_scheduling_stare test_ir_scheduling_abort test_common_channel test_abi` | Exit 0, all 155; leak detection was off for this selection. |
| `make test-policy`; `make check-ir-api-coverage` | Both exit 0: 339 policy tests and 98 inventory controls. Coverage: 127 headers, 148 operations, 71 `safe_ada`. |
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`, annotation check against the original base, and source integrity | Exit 0; no formatter edits, 7 mainline public declarations had valid annotations, all 825 vendor files unchanged. |
| Pinned `docs_ci.py build` and `verify --manifest-sha` | Both exit 0. GNATdoc 26.0.0, GNAT 16.1.0, GPRbuild 26.0.0, enhancer 0.1.8 and Rustdoc 1.98.1; 3,340 sealed files, including 3,120 published files; 123 informational GNATdoc warnings. Manifest SHA-256 `1736262c6f30c08a5f04f4d3e97833264e02cc75b05b649a51ea6c53e1de9b48`. |
| `scripts/qualify_python_reference.py --inventory` with the verified mixed-site reference and production facade | Exit 0, 268 exports, 247 methods and 41 properties matched runtime reflection. The documented mock-only example against the production facade returned `SUCCESS`. |

The first R1 ASan/UBSan invocations failed to load Clang's shared ASan
runtime (native and leak subsets exit 8, Python exit 1). Pointing the runner
at the installed `lib/linux/libclang_rt.asan-x86_64.so`, with the same
instrumented artifacts, recovered all three gates. The first documentation
preflight stopped before generation on GNATdoc's `--version` exit status 1;
the pinned driver validates its expected version text and completed both
build and digest-based verification.

On the superseded PR HEAD, hosted Ada smoke succeeded but the hosted format
step failed while fetching the Alire index and GNATformat (HTTP 403). The
local R1 formatter passed with the pinned tools already installed. The PR
tracks hosted results separately for the new combined tree.

The original mutation controls and bounded lifetime repetitions are retained
as evidence for the unchanged Scheduling code, test bodies and scenarios.
The rebuilt library and mock were exercised by the focused and full ordinary
regressions and focused sanitizer selection; the full sanitizer and mutation
campaigns were not restarted. The separate RF, Track and teardown caveats in
the original ledger stay open. No real-provider or physical execution claim
is made.
