# PY-MEL-042 — Safe Python Scheduling PrioritizedTrackList binding

`SchedulingChannel.send_prioritized_tracks(command)` binds only the existing
Enabled-only `SchedulingChannel::send(PrioritizedTrackListCmd)` overload. The
command and the distinct typed request use the existing five C records and
three native functions; there is no change to the production C ABI, native
completion engine, or provider. Scheduling-specific Python coverage advances
from **10/11 to 11/11**. The six Scheduling-specific metadata receivers and
the inherited communications receiver are unchanged. This is **not** full
Python parity for all 19 Scheduling operations; inherited-interface
qualification remains outstanding. The Ada-only inventory is unchanged.

## Command and result contracts

`SchedulingPrioritizedTrackListCommand` accepts a tuple or list of
`SchedulingTrackData` and owns a tuple of independently copied values. The
collection may be empty or have more than 255 entries. Order and duplicates
are preserved. The unsigned 32-bit `track_count` is supplied independently:
it is never inferred from the collection or used to truncate it. Schedule
time, TTL, and track timestamps are signed 64-bit nanoseconds; no epoch is
inferred. Both track IDs are signed 32-bit. Priorities, precedences and
command IDs are unsigned 32-bit. The flags are exact Booleans. Each of the
position and velocity fields is the canonical `RangeAzimuthElevation`, with
four independent exact Python floats, including signed zeros, infinities and
NaNs. All 17 canonical `TaskKind` members are supported, not the count sentinel.
No numeric normalization, physical validation or association is performed.

Submission validates one complete snapshot before building the ctypes
records and calls native at most once. All backing storage lives through
that synchronous call. `TrackListRequest` holds neither the Python input nor
the public channel or Session. Serialize operations on each owner. The
request cannot be copied, pickled or directly constructed; close releases
only observation. If local Close preparation raises, the observer remains
open for explicit closure or finalization. Once the native Close call is
attempted, uncertain consumption is never retried. Waits are finite
uint32 milliseconds, with zero polling. Timeout is not cancellation.

`TrackListCompleted(response)` represents **all four** `TrackListResponse`
values, including `REJECTED` and `REJECTED_EXPIRED`. A MEL ErrorOr rejection
instead returns `TrackListRejected(code, description)` with a canonical
`MelErrorCode` and exact `bytes` (embedded NUL and invalid UTF-8 included;
the ABI's final terminator is excluded). Other failure paths still raise
`MelError` with ordinary UTF-8 diagnostics. A larger diagnostic is obtained
via one zero-timeout read of the same terminal cache, not by submitting again.
Malformed or inconsistent outputs are refused. The owned result values can
be pickled. `UpdateTrackListResponse` is a different output: observing the
request never registers, consumes or correlates callbacks, and a matching
metadata ID cannot complete or change a request. No receipt demonstrates
physical tracking or schedule execution.

## Runnable compiled-mock example

After the normal native test build, run from the repository root with
`PYTHONPATH="$PWD/python"`,
`AMS_MEL_NATIVE_LIB="$PWD/native/build-tests/lib/libams_mel_c.so.0"` and
`AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers"`.
Use only the repository's compiled mock fixtures, not a real provider.

```python
from contextlib import closing
import os
from pathlib import Path

from ams_mel.common import ComponentLocation, UciId
from ams_mel.ir import (
    MelErrorCode, RangeAzimuthElevation, SchedulingConfig,
    SchedulingPrioritizedTrackListCommand, SchedulingTrackData, Session,
    TaskKind, TrackListCompleted, TrackListRejected, TrackListResponse,
)

mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(16), "mock channel"), UciId(bytes(range(16)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "", ""),
)
sample = RangeAzimuthElevation(0.0, -0.0, 0.0, 0.0)
row = SchedulingTrackData(0, -1, 0, 0, 0, 0, False, False, 2,
                          sample, sample, TaskKind.NO_TASK, 11)
command = SchedulingPrioritizedTrackListCommand(0, -1, 42, 7, (row, row))

def observe(scenario):
    with Session.open(mock, scenario, "") as session:
        with session.open_scheduling_channel(config) as channel:
            channel.enable()
            request = channel.send_prioritized_tracks(command)
    with closing(request):
        return request.wait(5000)

receipt = observe("sched-prioritized-rejected")
if receipt != TrackListCompleted(TrackListResponse.REJECTED):
    raise RuntimeError("unexpected mock receipt")
rejection = observe("sched-prioritized-mel-error")
if rejection != TrackListRejected(MelErrorCode.INVALID_STATE, b"err\0\xff" + b"x" * 1024):
    raise RuntimeError("unexpected mock MEL rejection")
print("Mock completed receipt: REJECTED; exact MEL rejection: 1029 bytes")
```

## Qualification ledger

- Starting and incorporated base: fetched `origin/main`
  `eade866aaf90fadd47d5c6ee6db118eda83b7fe8` (tree
  `a5b774e7eb45af0f92e846afdba14bac8c3265cc`). PR #318's
  `06d44bcbbd3e12433dc84d55fb592bef8220725c` is an ancestor. No overlapping
  branch or open PR was found. Implementation and test checkpoint:
  `42f7387d2872de012ab46da79c9c6fda9baa7545` (tree
  `a1b7383761b94952d543b2a6adc5ad33fda9b866`). The subsequent changes qualify
  the ledger and disambiguate the unchanged Abort/Stare mutation target; see
  the PR body for the delivered HEAD and hosted synthetic merge identities.
- Native tree `f30acb09fd4b306af09c98afa54eb3db093ef515` differs from the
  PY-MEL-041 qualified tree `0a232caf745ecd9c1036a4977034064de148c481` only
  in Track Update test orchestration and the CMake entries for those tests.
  Native `src`, `include`, vendor headers, mock source and all three focused
  probe/test sources are byte-identical to their qualified predecessors.
  No feature-attributable native delta.

| Qualification | Observed result |
| --- | --- |
| `ctest --test-dir native/build-tests -R '^ir_scheduling_prioritized_' --no-tests=error --output-on-failure` | **25/25**, including strict C11 layout/signatures and C++ published-getter conversion. Fresh-base inventory confirmed. |
| `ctest --test-dir native/build-tests -R '^ir_track_update_' --no-tests=error --output-on-failure` | **8/8** for the incorporated Track Update harness changes. |
| `python3 -W error -m unittest -v` on the new, four prior Scheduling command, six Scheduling metadata, Scheduling foundation, inherited communications, common channel, Track Update, admission, ABI and public-module suites | **486/486** with the immutable ordinary test snapshot and `CC=clang-19`; **21/21** in the new suite, including the runnable example. |
| Clang ASan/UBSan native CTest selection above; leak detection separately enabled, excluding `detach-fail` and `pre-detach` | **25/25** instrumented; **23/23** non-retaining cases with leak detection on. Only the three missing focused executables were built against the already-qualified instrumented libraries. |
| ASan/UBSan `python3 -W error -m unittest -v test_ir_scheduling_prioritized test_ir_scheduling_update_track_list test_ir_scheduling_track test_common_channel` | **113/113** with the matching Clang ASan runtime preloaded; leak detection off for the Python process. |
| Native `ctest --repeat until-fail:20` on `concurrent-close`, `observer-close`, `resource` and `detach-fail`; bounded subprocess repetitions of Python parent-first, observer-first, detach-failure, resource and metadata cases | **80/80** native, **100/100** Python. No timing sleeps were used to establish completion or retirement. |
| `python3 -W error scripts/test_scheduling_prioritized_python_mutations.py` | **11/11** intact/mutated/restored outcomes `0/1/0`, with the intended assertion each time. Prior Track (9), Scan (7), Abort/Stare (10) and TaskExecuting (24) mutation checks also passed; the final-parent Abort target was narrowed to the existing Return helper so it does not match the new typed helper. |
| `CC=clang-19 python3 -W error -m unittest discover -s python/tests -v` | **1,279/1,279** on one complete repeat. The first complete run and bounded comparison remain recorded below. |
| `CMAKE_GENERATOR='Unix Makefiles' CMAKE_BUILD_PARALLEL_LEVEL=8 make check` | Exit 0: **1,357** native tests, **13** production shutdown cases, build-tree isolation, Ada formatting, API coverage, smoke tests and public examples. The existing imported GPR project's no-C-sources warning remains. |
| `make test-policy`; `make check-ir-api-coverage` | **343/343** policy and **100/100** coverage regressions; 127 headers, 148 operations and 72 `safe_ada` unchanged. |
| `CC=clang-19 python3 -W error -m unittest -v test_abi test_public_modules test_ir_scheduling_prioritized.CompiledMock.test_documented_example` using the fresh production facade and compiled mock | **98/98**. |
| Pinned `docs_ci.py build` and standalone `docs_ci.py verify --manifest-sha` on the implementation checkpoint | Passed with GNAT 16.1.0, GNATdoc 26.0.0, GPRbuild 26.0.0, enhancer 0.1.8 and Rustdoc 1.98.1. **3,363** sealed files, **342** Python HTML pages, and 123 informational GNATdoc warnings. Manifest SHA-256 `8466d8a169f0846e36c42bfbe21a8f71bb1b7d5e2da46603366a8e7c39b8fd2e`. |
| `python3 -W error scripts/qualify_python_reference.py --inventory …/python-reference.json` against the production facade | Sealed implementation inventory matched runtime: **278 exports, 252 methods, 42 properties**, and three public modules, without opening a provider for reflection. |
| `python3 -W error -m compileall -q python/ams_mel python/tests scripts/test_scheduling_prioritized_python_mutations.py`; `python3 scripts/check_doc_source_integrity.py`; `python3 scripts/check_final_newlines.py`; `git diff --check` | Passed; 825 vendor files and eight workflows checked. |

### Artifact provenance and ABI parity

The ordinary focused and complete Python runs used the read-only GCC 14.2
Debug test snapshot. The sanitizer facade and mocks came from the earlier
read-only Clang 19.1.7 Debug snapshot. We checked native input identity,
CMake configuration, instrumentation flags, ELF dependencies and SHA-256
before reuse. The three focused C11/C++20 executables used
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -shared-libasan`;
their linked facade, provider and executable hashes were rechecked after the
focused passes. Completed PY-MEL-041 exit records were recovered, including
the initial shared-ASan-runtime loader failures and the successful corrected
runs. The full native sanitizer campaign was not restarted.

| Artifact | SHA-256 |
| --- | --- |
| Immutable ordinary test facade | `138f58b54d2bdbb609a7fecbadc3efaa9f3759374d8ab1115b215b2686459821` |
| Immutable ordinary IR mock | `146509dd0c28e09f5959bb1cd78d8e80c8273662b752e46c16a4ce52a3a87e62` |
| Immutable ASan/UBSan facade | `7037b76022afbf36289f2f6fea2062026ec366eab28f4b8070bdeb6466c45710` |
| Immutable ASan/UBSan IR mock | `a1f9354d5c39eec6f54f0d12c20451ce34b58392243141ffeb7a33f2d08a3c5b` |
| PY-MEL-041 production facade | `129fc93f2411f94b10f5593f777bd6955517d45c73763c98b99404b9a04d2235` |
| Fresh Unix Makefiles GCC 14.2 Debug production facade | `748e2a22a612129842a8c8714374a379867791106bf26ef00befba149b12b850` |

`readelf --dyn-syms -W` reports **365 → 365** `AMS_MEL_0.1` exports, matching
in version, symbol type, binding and visibility. The production facade has
no test exports, no RPATH/RUNPATH and unchanged SONAME `libams_mel_c.so.0`.
`ldd` resolved all dependencies. The facade bytes need not be identical
between Debug build paths.

### Unresolved teardown evidence and limits

The first complete Python run (`python3 -W error -m unittest discover -s
python/tests -v`, **1,279** tests) had two failures outside this feature:
`stacked-keepalive-throw` exited `-6`
and CameraProtect `finalize-observer` exited `-11`. The complete repeat passed;
it does not clear these failures. A separate bounded
comparison on the fetched base and implementation, using the same ordinary
artifacts and four-way execution, observed Stacked `-6` on **27/30 base** and
**25/30 feature** runs (one additional base run reported a temporary-directory
cleanup race), and CameraProtect `-11` on **4/30 base** and **2/30 feature**
runs. This is new comparative evidence, not a retroactive classification of
PY-MEL-041's unexplained Stacked abort or proof that both runs had the same
cause. No shared lifecycle implementation was changed to pass these tests.
The earlier RF protected-page sanitizer findings, Track invalid-enum UBSan
finding, RF interval-event timeout and prior teardown issues remain open;
see [PY-MEL-040](py-mel-040-scheduling-scan.md#limits-and-unresolved-baseline-findings)
and [PY-MEL-041](py-mel-041-scheduling-track.md#preflights-and-unresolved-findings).
Qualification is Linux LP64/CPython with the compiled mock only. No
real-provider, 32-bit, ThreadSanitizer, hardware or operational claim.

## R1 qualification — Close failure atomicity

Review baseline: `9157a9f9f2343871e183ec8ec49ce85711f56a49`. Reconciled
with `origin/main` at `dae32c3c2c606d127b092c41a8605d037915d080` (tree
`6f93c942a510b524612f963f59ed14dcccf6949d`) via
`33f77e187c43a3478c2151a9f28638064acd5871`. R1 changes only the typed Python
owner, its tests and mutation control, and this feature document. It has no
coverage-count delta, no shared request-engine changes, and no native source
or ABI delta against that main. Earlier qualification above remains evidence
for its recorded revisions, not a rerun on R1.

`close()` now resolves the callable and prepares the owner slot, diagnostic
capacity and required-size pointer before marking the observer locally closed.
The existing diagnostic helper and exception propagation are unchanged. With
real compiled-mock handles, a `MemoryError` injected at `ctypes.byref` is
propagated by identity, makes zero Close invocations, and leaves the request
usable. A subsequent explicit Close or actual Python finalization consumes the
handle once. After invocation, a failure diagnostic, an exception after real
consumption, and contradictory success without consumption all leave the
observer closed, with no second attempt through explicit Close or finalization.
The tests release real handles left behind by injected nonconsuming responses
via separate fixture cleanup.

Ordinary Python commands used `PYTHONPATH="$PWD/python:$PWD/python/tests"`,
`CC=clang-19`, and the reconciled CMake test facade and mock. The ABI/public
module run used the production facade instead.

| Command | Observed result |
| --- | --- |
| `python3 -W error -m unittest -v test_ir_scheduling_prioritized` | **23/23**, including exact representation, typed receipts, 1,029-byte binary diagnostic, cached reread, metadata independence, and the runnable example. |
| `python3 -W error -m unittest -v test_ir_scheduling_abort test_ir_scheduling_stare test_ir_scheduling_scan test_ir_scheduling_track test_ir_scheduling_foundation test_ir_scheduling_update_track_list test_common_channel test_admission` | **160/160** affected request and admission regressions. |
| `python3 -W error scripts/test_scheduling_prioritized_python_mutations.py` | **12/12** intact/mutated/restored `0/1/0` outcomes. Moving invalidation before `ctypes.byref` fails at `close preparation must preserve live ownership`, not during setup or cleanup. |
| `python3 -W error -m unittest -v test_ir_scheduling_prioritized test_ir_scheduling_update_track_list test_ir_scheduling_track test_common_channel` with Clang 19.1.7 ASan/UBSan facade and mock, matching runtime preloaded, `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1`, `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1` | **115/115**, no sanitizer findings. This is focused Python/FFI qualification, not a native sanitizer or leak-campaign rerun. |
| `python3 -W error -m unittest -v test_abi test_public_modules` | **98/98** with the reconciled production facade. |
| `make test-policy` | Exit 0, including Python source-reference and documentation regressions. |
| `python3 -W error -m compileall -q python/ams_mel python/tests scripts/test_scheduling_prioritized_python_mutations.py`; `python3 scripts/check_doc_source_integrity.py`; `python3 scripts/check_final_newlines.py`; `git diff --check` | Passed. |

Reused the previously qualified sanitizer artifacts from the table above:
the facade and IR mock SHA-256 values matched before and after the run, the
matching ASan runtime resolved for both DSOs, and the prior focused native
executable hashes matched. The Scheduling and common-request implementation
and vendor headers are unchanged from the reviewed baseline. The retained
instrumented binaries predate main's LOS3D changes; this run does not qualify
those changes. The reconciled ordinary run used rebuilt GCC 14.2 Debug Unix
Makefiles targets: `cmake --build native/build-tests --target ams_mel_c
mock_ir_provider --parallel 6` (exit 0). Facade SHA-256
`818dc41bc0ae6e534ebcab701315e222515c4108b826b66bc1f2b4012c159f37`;
IR mock SHA-256
`8bac4424c52200d5c5f85d79f376cc37b12f7861fb702f462224cc3c780d8159`.

Production was rebuilt with `cmake --build native/build --target ams_mel_c
--parallel 6` (exit 0, `AMS_MEL_BUILD_TESTS=OFF`). Native tree
`c92d7e3d9f960b2aed3a59aa51f573c8a7bdad48` is identical to current main.
The **370** defined `AMS_MEL_0.1` exports match the sorted `readelf --dyn-syms
-W` type/binding/visibility/name inventory qualified by
[IRMEL-ADA-045](irmel-ada-045-los3d-metadata.md#additive-abi-and-reviewed-coverage)
(SHA-256 `96d2a72a4c25c18f2d100eb69973ae3609de48bef54be666fd59ceb459986adb`).
The only difference from the reviewed 365-export inventory is main's five
LOS3D additions. No test symbols or RPATH/RUNPATH; SONAME remains
`libams_mel_c.so.0` and `ldd` resolved all dependencies. Production facade
SHA-256 `de28522c7166874e20470c033ed135da245070880d174a32e25c7a3fb59ade24`.

The earlier unrelated teardown and sanitizer findings remain open. R1 does
not rerun the full Python suite, full native sanitizer campaign, or sealed
mixed-language publication build.
