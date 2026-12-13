# PY-MEL-038 — Safe Python Scheduling AbortTask binding

`SchedulingChannel.exec_abort(info)` exposes only the published
`SchedulingChannel::exec(AbortTask)` overload. Scheduling-specific Python
interface coverage advances from **6/11 to 7/11**. The six Scheduling metadata
receivers remain **6/6**; the inherited communications receiver is unchanged
and is not counted among those six. Stare, Scan, Track and PrioritizedTrackList
commands are outside this slice. There is no scheduling algorithm, physical
sensor behavior or real-provider qualification.

## Value and ABI mapping

`ams_mel` and `ams_mel.ir` export the same `SchedulingTaskInfo` frozen owned
dataclass and `TaskListAction` enum. The fields match the pinned `TaskInfo.h`,
`CommonIR_MEL.h`, `ams_mel_ir_task_info_v1`, and the existing Rust/Ada mapping:

| Python and C field | Published getter | Exact domain |
| --- | --- | --- |
| `system_time_ns` | `getSystemTime` | signed 64-bit nanosecond count |
| `request_id` | `getReqId` | unsigned 32-bit integer |
| `action` | `getAction` | `NORMAL=0`, `NEXT=1`, `IMMEDIATE=2`, `ABORT=3` |
| `precedence_within_priority` | `getPrecedenceWithinPriority` | unsigned 32-bit integer |
| `priority` | `getPriority` | unsigned 32-bit integer |

All five fields are explicit. There is no inferred epoch, identifier correlation
or priority normalization. The overload does not rewrite or require the `ABORT`
action. Construction and marshaling both validate the same fields; numeric fields
require plain Python integers (no Boolean or enum substitution), and the action
requires a member of the canonical enum. Marshaling validates a snapshot and passes
it through private `IrTaskInfoV1` to the existing `ams_mel_ir_scheduling_exec_abort`.
The compiled C11 check verifies the exact signature and the LP64 record layout:
size 24, alignment 8, and offsets 0, 8, 12, 16, 20. No raw declarations, provider
code, native exports or shared request-engine behavior change.

## Submission and observation

Native admission requires Enabled; Python does not enable implicitly. Serialize
operations and closure on the same owner. The Python request and output storage
are prepared before dispatch, and the channel is checked again after diagnostic
and argument preparation. A success with no owner is a protocol error. If a failed
or malformed call nevertheless publishes an owner, the binding offers it once
to best-effort close without replacing the original exception. There is no retry:
submission failure is not proof that the provider performed no work.

Submission returns the existing `ReturnRequest`, not a completed result. Wait
preserves a completed `CommandReturn` (including non-success values) separately
from a structured `ReturnRejected` with its MEL code and complete description.
A finite timeout leaves the request open; terminal waits repeat the cached
outcome. Closing the observer does not cancel admitted work. An admitted request
can outlive public channel, weak view, and Session owners. The existing native
engine controls retirement and provider residency, including deferred or uncertain
cleanup. A result is not evidence of physical execution.

Metadata registration is explicit and independent. Neither submission nor Wait
registers a receiver, drains a queue, fabricates a report, or correlates IDs.
Closing a metadata observer does not complete or cancel an AbortTask request.
The provider-defined metadata lifecycle and callback contracts are unchanged.

## Compiled mock example

Set `AMS_MEL_TEST_PROVIDER_DIR` to the repository's compiled test-provider output
directory and use this example only with that mock. The code uses public bindings
only.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, ReturnCompleted, SchedulingConfig,
    SchedulingTaskInfo, Session, TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
info = SchedulingTaskInfo(-17, 0xF1234567, TaskListAction.NORMAL, 0xFFFFFFFF, 0x80000001)
with Session.open(mock, "sched-abort-success", "") as session:
    with session.open_scheduling_channel(config) as channel:
        channel.enable()
        with closing(channel.exec_abort(info)) as request:
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print(f"Mock AbortTask Return: {result.value.name}")
```

## Qualification ledger

Starting and incorporated `origin/main`:
`406f7db7c85e7b25cf27b66242199346c355c3cd` (tree
`a6bff7fad6e3ce1b2705887363c23eef9205d30a`), which contains the PR #306
prerequisite `ae98acfd75193a8c58c78094ff9536c42ef0e6c2`. The implementation,
tests and example were qualified at `61bffefaed71dbeb91e2bdf435ed641621a2377f`
(tree `29894340ea966ab849054a4e018f4ab67a3ac794`). This ledger is a subsequent
documentation-only change. The PR records the delivered commit and hosted
synthetic merge separately.

| Check | Result |
| --- | --- |
| `ctest --test-dir native/build-tests -R '^ir_scheduling_abort_' --no-tests=error --output-on-failure` | Exit 0, 20/20: freshly configured inventory, including C11 layout/signature and C++ getter conversion. |
| Focused `python3 -W error -m unittest -v` | Exit 0, 404 tests, including 14 new tests, all six Scheduling metadata families, common communications, ReturnRequest, public modules and ABI. The AbortTask C11/ctypes checks also passed with `CC=clang-19` (exit 0, 2 tests). |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel python/tests` | Both exit 0; 1,209 tests passed. |
| Clang 19 ASan/UBSan focused qualification | Native AbortTask 20/20 and focused Python 180/180, both exit 0; fatal diagnostics, no suppressions, leak detection off for the broad focused selection. Leak detection on for 11 non-retaining native cases: 11/11, exit 0. |
| Bounded deterministic repetitions | Exit 0: 48 ordinary and 48 instrumented Python subprocess scenarios; 48 instrumented native case executions (`--repeat until-fail:12` on four cases). |
| Focused mutation controls on a temporary Python copy | Harness exit 0: five unmodified cases and five restored cases passed. Five mutations exited 1 as intended: swapped fields, bypassed revalidation, omitted cleanup, omitted cleanup disarm and omitted final parent validation. |
| `make check` (Unix Makefiles) | Exit 0: tree isolation, 13 production shutdown cases, 1,342 native cases, Ada formatting, coverage, smoke and public examples. |
| `make test-policy`; `make check-ir-api-coverage` | Both exit 0: 339 policy unittest executions; 96 coverage controls and an audit of 127 headers and 148 operations, 70 `safe_ada`. The reviewed IR inventory tracks native/Ada evidence, which this Python-only change does not alter. |
| `docs/tools/docs_ci.py build` and `verify`; `scripts/qualify_python_reference.py` against the production facade | Exit 0 with GNATdoc 26.0.0, GNAT 16.1.0, GPRbuild 26.0.0, enhancer 0.1.8 and Rustdoc 1.98.1. Sealed mixed-language site and standalone reference passed; runtime verified 266 exports and 287 methods/properties. The public mock example also passed with the production facade. |
| `scripts/check_final_newlines.py`, `scripts/check_doc_source_integrity.py`, `git diff --check` | Exit 0; 825 vendored files unchanged. |
| Production `nm -D` and `readelf -d` | Exit 0; 363 identical `AMS_MEL_0.1` exports, no test hooks, SONAME `libams_mel_c.so.0`. ABI delta zero. |

Qualification used Linux x86-64 and CPython 3.13.5. Native subtree
`dc8da9458781ee4b77216a23523033af13c4b857` is identical between current main
and the feature, but differs from PY-MEL-037's native subtree
`7a7a390e620275b43253c01331463dbc5b3c62c6`. No old binaries were reused.
Fresh ordinary test/production builds used GCC 14.2.0, Debug, Unix Makefiles;
the focused sanitizer build used Clang 19.1.7, Debug, Ninja and
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan`.
ELF dependencies and ASan/UBSan imports were checked. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Production facade | `233b9deade2c585301e0f92081acfef2379af2e0ecced6fbcbcfd79480355219` |
| Ordinary test facade | `3949c29976240fad320475d033ed383c9b6cf218cdb15d6153b8a82b0ec56d46` |
| Ordinary IR mock | `226a0a0bd3f0f7676c59cf7ca72367bb1e13d119747f4a755be16dab30aee9de` |
| Instrumented facade | `252995600b21aae8416fab435045153cfaf3dbebca94b2a75611a32d0b71f387` |
| Instrumented IR mock | `1a519a96b94962dd2b1f176d28fa38cc1d271ca9e6f01c92b3e978cc52132b2f` |
| Production exports, byte-identical to PY-MEL-037's inventory | `38d7f7c236f3db9fd3bf50e65c15474684aab52be26ba66c153b0f7caa7b7170` |

The full native sanitizer campaign was not repeated. Prior QA findings remain
open: five RF protected-page cases, the Track invalid-enum UBSan diagnostic,
the separate RF interval-event timeout, and the historical lifetime/teardown
findings (see the [PY-MEL-037 ledger](py-mel-037-scheduling-scan-performance.md#qualification-boundary)
and [RUST-IR-030 findings](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings)).
The results do not qualify a real provider, hardware execution, 32-bit,
ThreadSanitizer, or complete Python Scheduling parity.
