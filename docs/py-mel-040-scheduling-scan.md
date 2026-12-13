# PY-MEL-040 — Safe Python Scheduling ScanTask binding

`ams_mel.SchedulingScanTask` and `ams_mel.ir.SchedulingScanTask` are the same
frozen, pickleable value type. `SchedulingChannel.exec_scan(task)` submits the
existing ScanTask overload. Scheduling-specific Python coverage goes from 8/11
to 9/11; all six Scheduling metadata families and inherited communications
metadata are unchanged. TrackTask and PrioritizedTrackListCmd remain outside
the safe Python API. No native declaration, export, raw binding, provider code,
or Ada coverage classification changes.

## Representation

The fields are `command_id: int`, `parameters: ScanParameters`, and
`task_info: SchedulingTaskInfo`, matching [Rust](rust-ir-025-scheduling-scan.md)
and the [existing Ada and C contract](irmel-ada-024-scheduling-scan-task.md).
The task owns copies of both nested values, including `ScanType`. Command,
scan and request IDs are independent. Command ID, scan ID, range and altitude,
the three scan controls, request ID, precedence and priority are exact unsigned
32-bit integers; TaskInfo time is signed 64-bit nanoseconds. The elevation
selector is a Boolean and does not suppress range or altitude. Both frames,
degradation method and task-list action are independently validated enum
members. Floating fields convert to binary64, preserving signed zero,
subnormals, infinities and quiet NaN payloads on the qualified target. No
units, angles, frames, IDs, timestamps or operational constraints are inferred
or changed.

Construction rejects missing and invalid nested fields and owns plain float
values rather than numeric subclass instances. Submission revalidates the
complete graph, including values deliberately changed after construction. It
marshals only the captured, validated fields: conversion of a numeric input
may call Python code, so it never rereads the source after conversion starts.
The 144-byte, alignment-8 LP64 `IrScanTaskV1` has the existing scan record at
offset 0, TaskInfo at 112 and command ID at 136.

Scheduling uses a private converter rather than extracting C2's outbound
converter: C2 validates through the existing dataclass hooks and then reads
and converts fields again during packing. Sharing the Scheduling snapshot
validation there would change C2's conversion order, accepted inputs, or
diagnostics. The published scan field mapping is the same. Both C2 and the
inbound ScanPerformanceReport converter are unchanged.

## Submission and ownership

Enable explicitly before submitting. `exec_scan` validates and prepares the
request owner before the shared publication helper dispatches once. The helper
rechecks the parent immediately before dispatch, validates native diagnostics
and rejects success without an owner. It attempts unexpected owner cleanup at
most once without masking the primary failure or retrying submission.

Submission success is not completion. The shared `ReturnRequest` can outlive
the channel and Session. `wait(0)` polls; finite timeout does not cancel, and
terminal results are cached. Completed Return codes are `ReturnCompleted`;
structured rejections preserve the error code and description in
`ReturnRejected`. Provider errors and failed deferred cleanup are errors, not
Return values. Closing the observer does not retire native work; the native
owner graph retains the provider until retirement, or conservatively retains
it if deferred detach fails. Serialize operations and close on each owner.

The request does not register, consume or synthesize metadata. Even a matching
ExecuteTaskAck delivered by a separately registered mock observer cannot
complete the request. No worker, callback dispatcher or scheduling policy is
added.

## Compiled mock example

Set `AMS_MEL_TEST_PROVIDER_DIR` to the repository's compiled test-provider
directory. This example uses only the public API and the existing mock. A
mock completion does not establish sensor performance or physical execution.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, ReturnCompleted, ScanParameters, ScanType,
    SchedulingConfig, SchedulingScanTask, SchedulingTaskInfo, Session,
    TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
task = SchedulingScanTask(
    command_id=0xFFFFFFFF,
    parameters=ScanParameters(center_az_rad=-0.0, scan_type=ScanType(2, 7, 0xFFFFFFFF)),
    task_info=SchedulingTaskInfo(-1, 0xF1234567, TaskListAction.NORMAL, 0, 0x80000001),
)
with Session.open(mock, "sched-scan-success", "") as session:
    with session.open_scheduling_channel(config) as channel:
        channel.enable()
        with closing(channel.exec_scan(task)) as request:
            channel.close()
            session.close()
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print(f"Mock ScanTask Return: {result.value.name}")
```

## Qualification ledger

Starting `origin/main` was PR #313 merge `5cdec8134ac4ae2e26b1c4cc817db587c2b8ac9e`
(tree `6144c50145d28dd19d08f0ab3c5144b2a76fc6f8`). During qualification main
advanced to PR #315 merge `97a608811a8b5f367196e785c92376de882e8a86`
(tree `b6390de1d2031d47a028dfc16634c375591efdb6`), now incorporated. The
implementation, tests and example were qualified at
`c75617ec082fdea60f8dedf3eba61d8bf64557d5`, tree
`f9543f9fac4967439c0f533968abc3c5be96ead1`. This ledger is a documentation-only
follow-up; the PR records the delivered HEAD and hosted synthetic merge.
Commands below ran in the isolated feature worktree; local logs and exit
records are under `/tmp/py-mel-040`.

| Gate | Result |
| --- | --- |
| `ctest --test-dir native/build-tests -N -R '^ir_scheduling_scan_'` and `ctest --test-dir native/build-tests -R '^ir_scheduling_scan_' --no-tests=error --output-on-failure` | The inventory remained 37 after incorporating main; 37/37 passed, including C11 layout/signature and C++ conversion. |
| Focused `python3 -W error -m unittest -v` | 434/434 passed, including 15 ScanTask tests and the AbortTask, StareTask, C2 general-mode, ScanPerformanceReport, Scheduling metadata and foundation, communications, public-module and ABI regressions. |
| `PYTHONFAULTHANDLER=1 python3 -W error -m unittest discover -s python/tests -v` | Full Python suite: 1,240/1,240 passed. |
| `CMAKE_GENERATOR='Unix Makefiles' CMAKE_BUILD_PARALLEL_LEVEL=8 make check` | Exit 0: 1,350 native tests, 13 production shutdown cases, build-tree isolation, Ada formatting, coverage, smoke and public examples, final-newline and whitespace checks. The existing external GPR no-C-sources warning remains. |
| `timeout 180` bounded lifetime runner | 20/20 iterations passed (80 isolated scenarios total: parent-first, observer-first, deferred detach failure and independent metadata). Uses completion notifications, not sleeps. |
| Clang 19 ASan/UBSan focused native qualification | 37/37 ScanTask tests and 7/7 Image Candidate/PreProc integration cases. Eight non-retaining ScanTask cases also passed with leak detection enabled; leak detection was off in the broader selection. |
| Instrumented facade: `python3 -W error -m unittest -v test_ir_scheduling_scan test_ir_scheduling_abort test_ir_scheduling_stare test_ir_general_mode test_ir_scheduling_scan_performance test_common_channel test_abi` | 208/208 passed, with the matching Clang shared ASan runtime preloaded and leak detection off. |
| `CC=clang-19 python3 -W error -m unittest -v test_abi` plus the mock-only example against the production facade | 79/79 passed, including the authoritative C11 header comparison and exact 365-symbol ctypes inventory. Three focused Clang Scan/Stare/Abort layout tests separately passed with the test facade. |
| `python3 -W error scripts/test_scheduling_scan_python_mutations.py` and `python3 -W error scripts/test_scheduling_stare_python_mutations.py` | 7 new and 10 previous controls passed. Each isolated intact/mutated/restored run returned `0/1/0` at the expected assertion: swapped frames, lost negative zero, raw discriminators, missing TaskInfo validation, source reread, missing cleanup and missing cleanup disarm for ScanTask. |
| `make test-policy`; `make check-ir-api-coverage` | 340 and 100 tests passed, respectively. Reviewed inventory: 127 headers, 148 operations, 72 `safe_ada` (the increase is from #315 only). |
| `make format-ada`, `make check-ada-format`, and `scripts/check_ada_doc_annotations.py --base 5cdec8134ac4ae2e26b1c4cc817db587c2b8ac9e` | No formatter edits; all seven incorporated public declarations had valid annotations. No Ada changes in the feature diff. |
| `docs_ci.py build` and `verify --manifest-sha` | Passed with GNATdoc 26.0.0, GNAT 16.1.0, GPRbuild 26.0.0, enhancer 0.1.8 and Rustdoc 1.98.1. Manifest SHA-256 `cb431b4d388660ecb54333495a81aa7bb2ce6210d01b2b1cbf16de5954e7dea1`, 3,351 sealed files, 3,131 published files, 123 informational GNATdoc warnings. |
| `scripts/qualify_python_reference.py --inventory /tmp/py-mel-040/mixed/python-reference.json` against the production facade | 269 exports, 248 methods and 41 properties matched runtime reflection. The new generated-reference regression verifies the canonical constructor and creation-path link. |
| `python3 -W error -m compileall -q`, `scripts/check_doc_source_integrity.py`, `scripts/check_final_newlines.py`, `git diff --check` | Passed; all 825 vendored files are unchanged. No C2, ScanPerformanceReport, native bindings or shared request-engine source changes. |

### Artifact and ABI provenance

The starting tree's native subtree was exactly R1's
`93b3fa387cb8e48a9efbcd4477a951d803f192a3`. R1's GCC Debug production and test
facades, mocks and Clang ASan/UBSan artifacts matched the saved hashes,
configuration and runtime dependencies. Initial Python gates used read-only
copies of the DSOs, and the R1 sanitizer build compiled just the three ScanTask
test targets without relinking the facade or mock. PR #315 changed the native
subtree to `0a232caf745ecd9c1036a4977034064de148c481`, so the final gates used
fresh artifacts from that subtree. Ordinary Python gates used read-only copies
of the GCC 14.2 Debug test facade and separate mocks, isolated from the mutable
native/Ada build trees. The sanitizer build used Clang 19.1.7 Debug with
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan`.

| Final artifact | SHA-256 |
| --- | --- |
| Independent incorporated-main production facade | `6d44199378b4dc95be62d97fb4904a9e73ca1314bb5336b1083757115b017645` |
| Feature worktree production facade | `16d3e04ddcf2b22344d1c6a3530f48ff1c97d6a33c7eb95c84df2e5bb7333c0a` |
| Ordinary test facade snapshot | `138f58b54d2bdbb609a7fecbadc3efaa9f3759374d8ab1115b215b2686459821` |
| Ordinary IR mock snapshot | `146509dd0c28e09f5959bb1cd78d8e80c8273662b752e46c16a4ce52a3a87e62` |
| Instrumented facade | `7037b76022afbf36289f2f6fea2062026ec366eab28f4b8070bdeb6466c45710` |
| Instrumented IR mock | `a1f9354d5c39eec6f54f0d12c20451ce34b58392243141ffeb7a33f2d08a3c5b` |

Sorted `readelf --dyn-syms -W` rows match between independently built main
and feature production facades: 365/365 versioned symbols with matching
types, bindings and visibility, no test hooks, SONAME `libams_mel_c.so.0`.
The only difference from the verified 364-export R1 baseline is mainline
`ams_mel_ir_image_candidate_preproc_open@@AMS_MEL_0.1`. ScanTask has zero
production ABI delta. `ldd` found all runtime dependencies; no production
RPATH/RUNPATH.

The initial example used the wrong attribute and the production C probe needed
the snapshot under its SONAME; those preflight runs did not pass. Mutation
preflights caught an ineffective swap at both ends of the mapping and
incorrect expected failure markers; all final mutants failed at the intended
assertions. One aggregate check crossed the rebase and encountered inconsistent
Ada coverage inputs; the reconciled check ran separately.

### Limits and unresolved baseline findings

Qualification is Linux LP64/CPython 3.13.5 with the compiled mock. No real
provider, hardware, physical control, 32-bit target, ThreadSanitizer or full
Scheduling parity claim. The full sanitizer campaign was not restarted.
The five RF protected-page cases, Track invalid-enum UBSan finding, separate
RF interval-event timeout and historical lifetime/teardown findings remain
open; see [PY-MEL-039](py-mel-039-scheduling-stare.md#qualification-ledger),
[PY-MEL-038](py-mel-038-scheduling-abort.md#qualification-ledger) and
[RUST-IR-030](rust-ir-030-scheduling-schedule-created.md#sanitizer-findings).
