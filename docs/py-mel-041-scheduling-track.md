# PY-MEL-041 — Safe Python Scheduling TrackTask binding

`SchedulingChannel.exec_track` exposes the existing `exec(IRSTTrackTask)`
overload. The public `ams_mel` and `ams_mel.ir` imports share the same classes
and capacity constant. Scheduling-specific Python coverage advances from
**9/11 to 10/11**: four task overloads and six metadata streams. The metadata
coverage stays **6/6**, and inherited communications reception is unchanged.
PrioritizedTrackListCmd is not exposed by the safe Python API. This feature
does not change native declarations or authoritative Ada coverage.

## Owned values and validation

- `SchedulingTrackTarget` holds a signed 32-bit `target_id`, location azimuth
  and elevation in radians, and azimuth and elevation rates in radians per
  second. Each angle or rate is an independent binary64 value.
- `SchedulingTrackParameters` holds a signed 64-bit `duration_ns`, an active
  `count` in 0..255, and `targets`. Supply exactly
  `SCHEDULING_TRACK_TARGET_CAPACITY` (255) entries as a tuple or list. The
  owned tuple preserves order and duplicates, including inactive entries.
  A zero count still requires 255 valid stored entries; nothing is inferred,
  padded, sorted, deduplicated or truncated.
- `SchedulingTrackTask` holds an unsigned 32-bit `command_id`, owned
  parameters and the existing `SchedulingTaskInfo`. The command, request and
  target identifiers are independent. `TaskListAction` is not rewritten.

Construction owns the nested values. Submission revalidates and copies them,
even if frozen objects have been deliberately changed. The converter captures
the complete set of fields before converting numeric inputs that could run
Python code. It passes those validated values to the existing ctypes records.
No arithmetic, unit or coordinate conversion, tracking, target association,
physical feasibility check or scheduling policy is added. Binary64 signed
zero, subnormals, infinities and quiet NaN payloads are preserved on the
qualified target.

## Submission and request ownership

Enable the channel explicitly. `exec_track` prepares a `ReturnRequest`, checks
the parent again immediately before dispatch, and attempts submission once.
The existing shared helper validates native diagnostics and rejects success
without an owner. Unexpected publication gets at most one best-effort cleanup
without replacing the primary error. A submission error is not proof that
the provider did no work.

`wait(0)` polls; timeout and observer close do not cancel. Completion is
separate from submission, and terminal outcomes are cached. A completed
`CommandReturn` is distinct from a structured MEL rejection. Native admission,
provider and deferred-cleanup failures are errors, not Return values. Pending
native work retains its parent and provider independently of the observer or
public parent owners. Serialize operations, including close, on each owner.

Submission and observation do not register, consume or fabricate metadata.
Even a separately delivered acknowledgement with matching identifiers cannot
complete the request. No new completion engine, worker or dispatcher is added.

## Compiled mock example

Set `AMS_MEL_TEST_PROVIDER_DIR` to the repository's compiled test-provider
directory. This example uses only the public API and the existing mock.

```python
from contextlib import closing
from os import environ
from pathlib import Path

from ams_mel import (
    CommandReturn, ComponentLocation, ReturnCompleted, SCHEDULING_TRACK_TARGET_CAPACITY,
    SchedulingConfig, SchedulingTaskInfo, SchedulingTrackParameters, SchedulingTrackTarget,
    SchedulingTrackTask, Session, TaskListAction, UciId,
)

mock = Path(environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock channel"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock location", "mock system"),
)
target = SchedulingTrackTarget(-42, -0.0, 0.125, 0.25, -0.5)
task = SchedulingTrackTask(
    command_id=0xFFFFFFFF,
    parameters=SchedulingTrackParameters(0, 1, (target,) * SCHEDULING_TRACK_TARGET_CAPACITY),
    task_info=SchedulingTaskInfo(-1, 0xF1234567, TaskListAction.NORMAL, 0, 0x80000001),
)
with Session.open(mock, "sched-track-success", "") as session:
    with session.open_scheduling_channel(config) as channel:
        channel.enable()
        with closing(channel.exec_track(task)) as request:
            channel.close()
            session.close()
            result = request.wait(timeout_ms=5000)

assert result == ReturnCompleted(CommandReturn.SUCCESS)
print("Mock TrackTask Return:", result.value.name)
```

Qualification is for the compiled mock on Linux LP64; mock success does not
establish real-provider interoperability, physical execution, or tracking
performance.

## Qualification ledger

Starting and incorporated `origin/main`: PR #316 merge
`d8878734286b45265e714c5b98f4399f3feb1256`, tree
`a014bb3ab0c6f2f9819c137c04c29a29c35d2e08`. The worktree was created only
after fetching and verifying ancestry of both the merge and PR head.
The only open PR at that check changed Rust Instrumentation, not the
TrackTask surface. Implementation and compatibility tests are at
`5c28b96f560177f09c2c824bbf87cb542ff095d9`, tree
`6c48b14179ca09e186a3c176546605c247fd520d`. The PR records the delivered
documentation follow-up and hosted synthetic merge identities. Local logs and
exit records are under `/tmp/py-mel-041`.

| Gate | Result |
| --- | --- |
| `ctest --test-dir <test-build> -R '^ir_scheduling_track_' --no-tests=error --output-on-failure` | 38/38, including the strict C11 layout and signature probe, C++ published-getter conversion, admission and native lifecycle cases. |
| Focused `python3 -W error -m unittest -v` | 438/438, including 18 TrackTask tests and AbortTask, StareTask, ScanTask, Scheduling foundation and metadata, common channel and communications, public namespace and ABI regressions. The additive package-compatibility suite separately passed 8/8. |
| `PYTHONFAULTHANDLER=1 python3 -W error -m unittest discover -s python/tests -v` | 1,258/1,258 on the final run using the ordinary test snapshot. See the earlier Stacked preflight finding below. |
| `CMAKE_GENERATOR='Unix Makefiles' CMAKE_BUILD_PARALLEL_LEVEL=8 make check` | Exit 0: 1,350 native tests, 13 production shutdown cases, build-tree isolation, Ada formatting and coverage, smoke and public examples. The existing imported GPR project's no-C-sources warning remains. |
| Clang ASan/UBSan, focused native TrackTask CTest selection | 38/38 with leak detection off, then 13/13 selected non-retaining cases with leak detection on. Only the three TrackTask test executables were missing and rebuilt. |
| Instrumented facade with matching shared ASan runtime preloaded | 188/188 Python tests: TrackTask, AbortTask, StareTask, ScanTask, common channel and ABI. Leak detection off for this selection. |
| `timeout 180` lifetime repetitions | 20/20 iterations, 100 isolated cases: parent-first, observer-first, deferred detach failure, admission and metadata independence. Uses native notifications, not timing sleeps. |
| `python3 -W error scripts/test_scheduling_track_python_mutations.py` | 9/9 mutation controls returned intact/mutated/restored `0/1/0` at the intended assertions: immutable storage, complete capacity, inactive validation, nested rates, signed zero, source reread, TaskInfo validation, cleanup and cleanup disarm. Shared helper body and earlier mutation inputs did not change. |
| `make test-policy`; `make check-ir-api-coverage` | 342 and 100 tests passed respectively. Reviewed inventory remains 127 headers, 148 operations and 72 `safe_ada`. |
| `CC=clang-19 python3 -W error -m unittest -v test_abi` and mock-only example against production | 79 total passed. The focused C11/ctypes layout and example also passed against the newly built feature production facade. |
| Generated Python reference unit tests and production-backed reflection | 23 reference tests passed. Runtime reflection matched 273 exports, 249 methods and 41 properties, including the literal integer constant and the new ReturnRequest creation path. |
| Pinned `docs_ci.py build` on the implementation tree | Passed the build's sealed-artifact verification with GNATdoc 26.0.0, GNAT 16.1.0, GPRbuild 26.0.0, enhancer 0.1.8 and Rustdoc 1.98.1. Manifest SHA-256 `834d1b4a3f6f55c301625493bdf0105d39b8b646fb141efcddffd97b540983f5`; 3,356 sealed files and 123 informational GNATdoc warnings. |
| `python3 -W error -m compileall -q`, `scripts/check_doc_source_integrity.py`, `scripts/check_final_newlines.py`, `git diff --check` | Passed. All 825 vendored files are unchanged. |

### Artifact and ABI provenance

The native subtree is exactly PY-MEL-040's qualified
`0a232caf745ecd9c1036a4977034064de148c481`. The ordinary native gate used
the existing GCC 14.2 Debug Unix Makefiles test tree. Python used the
read-only ordinary test snapshot and a separate read-only copy of the
instrumented facade and mocks, insulated from the aggregate CMake/Ada run.
The Clang 19.1.7 Debug configuration used
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan`.
Source identity, cache configuration, flags, runtime dependencies and prior
exit records were checked before reuse. Focused sanitizer builds did not
relink the facade or mock; hashes were checked again afterward.

| Artifact | SHA-256 |
| --- | --- |
| Previous independent production facade | `6d44199378b4dc95be62d97fb4904a9e73ca1314bb5336b1083757115b017645` |
| PY-MEL-040 production facade | `16d3e04ddcf2b22344d1c6a3530f48ff1c97d6a33c7eb95c84df2e5bb7333c0a` |
| PY-MEL-041 production facade | `129fc93f2411f94b10f5593f777bd6955517d45c73763c98b99404b9a04d2235` |
| Ordinary test facade | `138f58b54d2bdbb609a7fecbadc3efaa9f3759374d8ab1115b215b2686459821` |
| Ordinary IR mock | `146509dd0c28e09f5959bb1cd78d8e80c8273662b752e46c16a4ce52a3a87e62` |
| Instrumented facade | `7037b76022afbf36289f2f6fea2062026ec366eab28f4b8070bdeb6466c45710` |
| Instrumented IR mock | `a1f9354d5c39eec6f54f0d12c20451ce34b58392243141ffeb7a33f2d08a3c5b` |

`readelf --dyn-syms -W` rows match at **365 versioned exports** with
matching types, bindings and visibility, no test hooks, SONAME
`libams_mel_c.so.0`, and no RPATH/RUNPATH. `ldd` found all production
runtime dependencies. The feature-attributable production ABI delta is zero.

### Preflights and unresolved findings

The first native sanitizer invocation could not load the shared Clang ASan
runtime. The measured native runs used its matching runtime directory. The
first docs invocation used the correct enhancer wheel bytes but a local file
origin; the policy guard required installation from the pinned release URL.
Another docs preflight crossed a compatibility-test commit and correctly
rejected mismatched Git identity. Subsequent docs runs use detached sources.
Mutation preflight rejected one import-time failure before the controls
were corrected. The first complete Python suite exposed the compatibility
suite's class/function-only assumption; the expanded compatibility checks
accept literal integer exports without relaxing legacy assertions.

That first complete Python run also recorded one unrelated
`stacked-keepalive-throw` subprocess abort (`-6`). Thirty isolated repetitions
on each of the incorporated base and the feature passed; these did not
reproduce or explain the abort. It remains open QA evidence, together with
the five RF protected-page sanitizer cases, the Track invalid-enum UBSan
finding, the RF interval-event timeout and earlier lifetime/teardown
findings in [PY-MEL-040](py-mel-040-scheduling-scan.md#limits-and-unresolved-baseline-findings).
The full sanitizer campaign was not restarted. There is no real-provider,
32-bit, ThreadSanitizer, hardware or full Scheduling parity claim.
