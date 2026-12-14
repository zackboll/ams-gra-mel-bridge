# PY-MEL-043 — Safe Python Scheduling standalone Disable

`ChannelView.disable()` calls the existing `ams_mel_ir_channel_disable` once.
There is no typed `SchedulingChannel.disable()` or Python lifecycle state
machine. A view retains neither the typed Python owner nor the Session,
provider channel or provider library. Closing one view releases only that
wrapper. Even after the target expires, another view remains locally open
until closed; its operations then fail natively. Serialize operations and
Close on the same wrapper; this is not a GIL guarantee.

For Scheduling, a never-enabled or already-disabled attachment succeeds as a
no-op. Successful Disable leaves the channel attached. Re-enable explicitly
using the typed owner. Each Enable attempt owes at most one Disable; a failed
Disable consumes that attempt and leaves a sticky failure. Terminal Close
wins over in-flight Disable; it stops admission and permits queued metadata
to drain. A retained synchronous detach failure permits explicit Close retry,
not another Disable. Deferred teardown can report failure through a request
observer and retain the graph without publishing a retry owner. Disable
does not release Buffer obligations, cancel or complete admitted work, stop
streams, clear queues, reset counters or repeat registration.

`ChannelOperationError` is the same `MelError` subclass in `ams_mel`,
`ams_mel.common` and `ams_mel.ir`. It carries `kind`, `native_status`,
`diagnostic`, `diagnostic_required`, and `provider_return` independently.
The last field is the exact integer (known or unknown), or `None` for no
published Return (`UINT32_MAX` on the wire). For example, refusal with raw
Return 3 and unknown Return 77 both map to `PROVIDER_FAILED` (11) but remain
distinct. A provider exception maps to `PROVIDER_EXCEPTION` (6) with no Return.
Local closed-view and preparation errors have no native status, diagnostic
size or Return. A malformed record reports protocol inconsistency or invalid
UTF-8 with the original native status, required size and Return. If a failure
diagnostic does not fit, the text is `None`, the required size includes the
terminator, and the operation is never replayed.

## Compiled-mock example

Use the repository's compiled IR mock in `AMS_MEL_TEST_PROVIDER_DIR`, with an
already built facade in `AMS_MEL_NATIVE_LIB` and the package on `PYTHONPATH`.
This example makes no requests and runs only the synthetic mock lifecycle.

```python
import os
from pathlib import Path

from ams_mel import ComponentLocation, SchedulingConfig, Session, UciId

mock = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"]) / "libmock_ir_provider.so"
config = SchedulingConfig.new(
    UciId(bytes(range(16)), "mock Scheduling"),
    UciId(bytes(range(16, 32)), "mock platform"),
    ComponentLocation(0.0, 0.0, 0.0, "mock station", "mock system"),
)
with Session.open(mock, "sched-disable031-cycles", "") as session:
    with session.open_scheduling_channel(config) as channel:
        with channel.channel_view() as view:
            view.disable()  # Attached: no provider Disable call.
            channel.enable()
            view.disable()  # Nonterminal: the attachment stays live.
            channel.enable()
            print("Mock Scheduling attachment re-enabled explicitly")
```

## Scope and coverage

Scheduling-specific operations remain **11/11** (five request operations and
**6/6** metadata receivers). Inherited communications reception is unchanged.
Under the campaign convention, explicitly qualified inherited operations
advance **5/8 → 6/8**, and combined Scheduling coverage **16/19 → 17/19**.
Existing exposure is not the same as formal campaign qualification. Existing
Buffer obligations are regression-tested; Python Buffer registration is not
added. The authoritative Ada coverage classifications are unchanged.

The shared method delegates all eligibility to native. Representative mock
checks cover C2, Health, Instrumentation, Track, Stacked and control-only Image
alongside acquisition Image, which refuses Disable before Start and after a
successful Disable and can explicitly Start again on the same attachment.
This does not qualify the full lifecycle of those other families.

Evidence is Linux LP64 and compiled-mock only. Provider-generated reports in
the mock are not evidence of callback quiescence, scheduling policy, physical
sensor behavior or real-provider compatibility.

## Qualification ledger

### Revisions and integration

- Starting main: `bc295f9d67b05c87b7375c09bafc76639ccac6f6` (tree
  `68110500506ac109491b57ef95bb2e536002db49`). Verified that PR #322 at
  `c7d11202f36712b6ad61b371084386d331424bd2` is an ancestor.
- Incorporated main: `a9e598afd08686561dad5c5af3fc7a2451998432` (tree
  `77c31ecdfc05a6f729cd0eca28f5e3967961cf7f`). PR #320 was the only open
  overlap on the initial fetch and merged during qualification. It did not
  change native or Python sources. It introduced structured inventories and
  arrived with stale coverage evidence for already merged PY-MEL-042,
  RUST-IR-043 and IRMEL-ADA-046. Commit `3b21186296517e4ff82f045a99d3ef6a4c1f0bb9`
  reconciles those existing decisions in separate transition records. The
  authoritative Ada-only inventory and its classifications are unmodified.
- Qualified implementation and tests: `20bdcd1b7b275da43c8aa4d5ec81d2cae9e76f0d`
  (tree `558509a94ecbeb832b2bd19e7705e6a62cc6792c`). Delivered HEAD and
  hosted synthetic merge identities are recorded in the PR body, together
  with the sealed publication evidence for that HEAD.

### Native artifacts and ABI parity

The native subtree is `59e193c8cdda13b6532a464fedfff7af0d8aa9c6` on both
fetched bases and the feature. Vendor tree `47a16b10c1382f84814d63549f1d082c852d1c79`
and the private ctypes declaration are unchanged by this task. The earlier
PY-MEL-042-R1 tree `c92d7e3d9f960b2aed3a59aa51f573c8a7bdad48` has LOS3D but
its retained sanitizer artifacts predate LOS3D. The current native tree adds
LFStatus after PY-MEL-042-R1, including changes to the shared public header,
Health adapter, CMake facade source list, export map and shared IR mock.
Both the facade and the mock were rebuilt for the current combined tree;
none of the retained sanitizer binaries qualify it.

Ordinary artifacts used GCC 14.2 Debug and Unix Makefiles; instrumented ones
used Clang 19.1.7, ASan+UBSan, frame pointers, and the matching dynamically
loaded ASan runtime (preloaded for CPython). The focused C11 executables use
non-PIE linking and the compiler's C++ sanitizer runtime support. The test
facade and provider directories were copied read-only to separate snapshots
before the aggregate gate, which builds in its own trees. The instrumented
native test tree is separate and not rebuilt by the aggregate gate. SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Ordinary test facade | `6dd3e98d527f81c03d76fd098e2daa1fad389b0dd99e08f61ebfad9c30a7b39b` |
| Ordinary IR mock | `fe8b27f75ac39f07e275759c81dea3596dbf7821f376c1da4a59216568bf153a` |
| Instrumented facade | `76ba911fa82b033078c8c2b8793795ae3275bbc93f11bc752aec3d7af445b36e` |
| Instrumented IR mock | `de723120d811b2118b5adebca8c073e2fca7a99d410b3cdd8e82e8de969c7f74` |
| Production base | `75f1ef1e90dc5719b2b8e2ed2d7c2996898cd722348e510db926442d04b74d06` |
| Fresh production feature | `ede7996449b8e8c3f2cbf20d12753e3de08c0e2f9db4c11c557284e21d1ed47b` |

The two production builds (`AMS_MEL_BUILD_TESTS=OFF`) match all **376**
`readelf --dyn-syms -W` versioned name/type/binding/visibility rows
(sorted inventory SHA-256 `b24d2fe566cc45f967cdd64fdeda9ff9c1ad251457c18d5d1ce29207764e8ae2`).
Compared against the measured **370** PY-MEL-042-R1 exports, the six additions
are exactly the merged LFStatus exports from PR #324. No feature-attributable
ABI changes, test exports or runtime search paths; SONAME `libams_mel_c.so.0`
unchanged. Dynamic dependencies resolved with `ldd`.

### Commands and results

Python ran with `-W error`, the repository `python` and `python/tests`
directories on `PYTHONPATH`, and the snapshot paths in `AMS_MEL_NATIVE_LIB`
and `AMS_MEL_TEST_PROVIDER_DIR`. The ABI/public-module run used production
and `CC=clang-19`. No test required a real provider.

| Gate | Observed result |
| --- | --- |
| Fresh-main `ctest -N -R '^channel_disable_scheduling_'` and `ctest -N -R '^ir_scheduling_performance_sched-disable031-metadata$'` | Exactly 20 matrix tests and 1 separate metadata test. |
| Ordinary `ctest --output-on-failure -R '^(channel_disable_\|ir_scheduling_performance_sched-disable031-metadata$\|channel_buffer_registration_scheduling_\|scheduling_buffer_registration020-)'` | **185/185**, including both requested native selections, representative family profiles, and 24 explicit Scheduling Buffer/metadata cases. Native concurrency, reentry and terminal-Close precedence use the existing C fixtures. |
| `python3 -W error -m unittest -v test_ir_scheduling_disable` | **17/17**, including 19 isolated scenarios and the public-only example. |
| New tests, `test_common_channel`, `test_ir_common_comms_metadata`, `test_admission` and all existing `test_ir_scheduling*` modules | **384/384** on the combined implementation before the final diagnostic/continuity refinement; the new suite was rerun on the refinement. |
| Focused instrumented `ctest -R '^(channel_disable_scheduling_\|ir_scheduling_performance_sched-disable031-metadata$)'` | **21/21** with ASan+UBSan and `detect_leaks=0`. **20/20** with `detect_leaks=1`, excluding the deliberately retained `pending-failed-detach` graph. `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. |
| Instrumented Python: Disable, common ChannelView, Scheduling foundation, prioritized requests and ScanPerformance | **131/131** on the qualified implementation, with no ASan/UBSan findings. Python leak detection was not enabled. |
| Deterministic lifetime repetitions | **80/80** native invocations (eight existing cases with `ctest --repeat until-fail:10`); **84/84** Python subprocess invocations (seven cases at 12 repetitions each). No sleeps added. |
| `python3 -W error scripts/test_scheduling_disable_python_mutations.py` | **5/5**: exact raw Return, sentinel absence, final weak-view validation, contradictory success, and native status category. Each intact/mutated/restored run was `0/1/0` with its targeted assertion, not import or syntax failure. |
| Prior request and metadata Python mutation scripts | All nine existing `test_scheduling_*_python_mutations.py` suites passed, including all 12 PY-MEL-042-R1 controls. Existing ExecuteTaskAck compiled mutations passed 9/9. See the PR for the additional TaskExecuting compiled-control rerun. |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel python/tests scripts/test_scheduling_disable_python_mutations.py` | **1,301/1,301** on the qualified implementation; compileall passed. |
| `python3 -W error -m unittest -v test_abi test_public_modules test_package_layout` | **108/108** with the independently rebuilt production facade, including exact C11/ctypes Disable signature checks and canonical alias identity. |
| `CMAKE_GENERATOR='Unix Makefiles' make check` | Exit 0: **1,373/1,373** ordinary native, **19/19** production shutdown, build isolation, Ada format/test and IR coverage gates. An earlier run caught missing final newlines in new files; the combined rerun passed. |
| `make test-policy` / `make check-ir-api-coverage` | **487** policy/coverage tests on the qualified implementation, including **103** IR controls and **36** mixed-language coverage controls. The final stable run passed after resealing changed Python evidence. |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace` | **1,142** passing, **18** ignored against the ordinary snapshot; includes the already merged Instrumentation Buffer regressions. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed with eight feature transitions and 24 separately recorded integration corrections; no change to the denominator. |
| `scripts/check_doc_source_integrity.py`, `scripts/check_final_newlines.py`, vendor SHA-256 verification and `git diff --check` | Passed: 825/825 vendor hashes and unchanged vendor tree. |

Pinned mixed-language documentation was generated in a clean detached
worktree with `alr -n -s "$ALIRE_SETTINGS_DIR" -C docs/toolchain exec` running
`docs/tools/docs_ci.py build --directory <isolated-output> --gnatdoc-prefix
<pinned-prefix>`. The toolchain uses Alire 2.1.1, GNAT Native 16.1.0,
GPRbuild 26.0.1, GNATdoc 26.0.0, enhancer 0.1.8, Python 3.13.5 and Rustdoc
1.98.1. Direct production-backed `scripts/qualify_python_reference.py`
matched **279** canonical exports, **253** methods, **42** properties and
**280** domain export entries (one shared alias). The PR records the
manifest digest and separate sealed-reference verification for delivery.

### Open findings

Existing intermittent Stacked KeepAlive subprocess abort and CameraProtect
observer-finalization crash remain unresolved. A passing run is not clearance.
The historical RF protected-page sanitizer findings, Track invalid-enum UBSan
finding, RF interval-event timeout, and other recorded teardown failures are
unchanged; see [PY-MEL-042](py-mel-042-prioritized-track-list.md#unresolved-teardown-evidence-and-limits).
The focused sanitizer campaign does not replay those cases or qualify every
facade export. No provider hardware, callback quiescence, or 32-bit behavior
was established. No tests were weakened to clear these findings.

## PY-MEL-043 — reconcile task-owned coverage

Incorporated main `4633f93694f3b8df8a863c979842c58c3c9b963f` after the transition to task-owned coverage evidence. The original PR head was `59558dfd68ee5642bf1f67e0332918bc58f28d42`. The feature's implementation, tests, and mutation scripts are retained byte-for-byte. The eight existing Disable decisions are moved into `docs/coverage/changes/python/ir/py-mel-043-scheduling-disable.json`, with scoped source checkpoints and baseline predecessors. The obsolete shared generated reports, layer-lock edits, and already-incorporated reconciliation transitions are not carried forward. Main's frozen coverage inputs and generated-report workflow remain unchanged. The original qualification above refers to its original source and native artifacts; the combined revision requires fresh hosted validation. This integration was assembled from verified Git objects and source scopes; full local builds and the coverage resolver were not available in this environment. No new runtime qualification is claimed.
