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
