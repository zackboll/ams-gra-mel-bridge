# MEL-PARALLEL-002: Independent Python IR/RF development

This is infrastructure only. No public Python API, ctypes declaration, native
ABI, C/C++ source, header, version script, Ada binding or Rust binding changes
behavior. No coverage classification, numerator, denominator or qualification
changes. Production coverage is not awarded for any fixture.

Dependency: MEL-PARALLEL-001 (#335) merged at
`ce4631d76dc3644e6407526274e7fb5cf0669a33`, tree
`449d768c50360571f5fe267f891e3b0bfda3466c`. #338 later merged to main
(`1202e07e6c3ebc4dfa778aab2c2acb3aa434385c`). It changed documentation tooling
only, and this branch integrates it with an ordinary merge.

## 1. Original #329/#334 failure

`python3 scripts/replay_mel_parallel_002.py <out>` reproduces the failure in a
disposable worktree:

- Base: `1d1a34d` (main after #334, before #335).
- Merge: `git merge --no-ff 6077ab1` (#329), with no Git conflict.
- Resulting tree: `cebf85323febfc169cc8e95110b404b43bb985c5`.
- `check_mel_api_coverage.py` then exits 1 with:

  `contradictory evidence for ('python/ams_mel/__init__.py', '@context'):
  ['mel-coverage-002-python-prioritized-audit', 'py-mel-044-buffer-foundation']`

Mechanism: `__init__.py`, `ir.py` and `common.py` contained no function or
class bodies, so each file was a single `@context` unit. #334 added five
HostBuffer exports, which changed `__init__.py#@context`. #329 attested the
earlier text of the same unit. The resolver therefore correctly failed closed
on two contradictory reviews of one unit, even though the two features were
unrelated. The monolithic `_native.py` `@context` and the duplicated 380-entry
`BOUND_FUNCTION_NAMES` literal in `test_abi.py` were the next hotspots of the
same kind (#333 edits `_native.py`).

## 2. Module ownership

| Concern | Before (`ce4631d`) | After |
|---|---|---|
| Public exports | `__init__.py` (948 lines) listed each name three times: import, `__module__` loop and `__all__`. | Each export appears once, in its domain module (`common.py`, `ir.py` or `rf.py`). `__init__.py` (141 lines) holds the frozen 54-name order plus one `_compose(...)` call. |
| Composition rules | Implicit | Runtime: `_exports.py`. Source-only model: `docs/tools/python_api_reference.py`. Both implement the same rules. |
| Raw ctypes | `_native.py`, 3,920 lines, IR and RF interleaved | `_native_common.py` (268 lines), `_native_ir.py` (1,985) and `_native_rf.py` (1,753). `_native.py` is now a 59-line compatibility facade. |
| Function inventory | One 380-name tuple, copied verbatim into `test_abi.py` | One tuple per partition: Common 6, IR 250, RF 124. The facade composes them in Common, IR, RF order. |
| ABI tests | `test_abi.py` (3,437 lines) and `abi_probe.c` (1,371) | `test_abi_{common,ir,rf}.py` (196/1,794/1,112) and `abi_probe_{common,ir,rf}.c` (141/519/717), sharing `abi_probe.h` and `abi_support.py`. `test_abi.py` (73 lines) checks composition only. |
| Coverage units | Whole-module `@context` | `export:<Name>` on the domain modules; closure-bound `decl:<domain>.<name>` on the partitions |

Dependency direction: Common imports nothing from IR or RF. IR and RF import
only named Common declarations. A test and the source parser both enforce
this. The native library is loaded exactly once, in `_native_common.py`. No
implementation module imports a partition directly: every consumer still
dispatches through `_native.<name>`, so the 71 existing monkeypatch sites and
all mutation scripts behave as before.

## 3. Declaration inventory

`scripts/mel_python_abi.py` reads source only. It never imports or executes
the binding. It accepts:

- the fixed partition imports;
- `ctypes.Structure` and `ctypes.Union` classes (`_fields_`, `_pack_`,
  `_anonymous_`, `_align_`) and late `_fields_` assignments;
- constants and `range`-unpacked constants;
- aliases and opaque handles (`c_void_p`, `POINTER(<private struct>)`);
- callback types (`ctypes.CFUNCTYPE`);
- native bindings (`_LIBRARY.<symbol>` with the identical name);
- optional bindings (`getattr(_LIBRARY, "<symbol>", None)` guarded by
  `if <name> is not None:`);
- `argtypes`/`restype` assignments.

Everything else is rejected, including:

- late or nested imports, `exec` and dynamic `getattr`;
- conditional declarations, renamed symbols and repeated declarations;
- detached comments and unresolved names;
- cross-domain references and inventory drift.

| Partition | Declarations | Structures | Constants | Opaque handles / aliases | Native bindings (optional) |
|---|---:|---:|---:|---:|---:|
| Common | 142 | 47 | 83 | 1 / 0 | 6 (1: `ams_mel_shutdown`) |
| IR | 742 | 135 | 289 | 68 / 0 | 250 (13) |
| RF | 416 | 167 | 99 (80 `AMS_MEL_RF_*`, 19 `RF_*`) | 22 / 3 | 124 (2) |
| **Total** | **1,300** | **349** | **471** | **91 / 3** | **380 (16)** |

Common also holds `_library_path`, `_LIBRARY`, `CharPointer`, `SizePointer`
and `_CHANNEL_DIAGNOSTIC`. There are 2,063 dependency edges. Edge directions
observed: Common→Common, IR→IR, IR→Common, RF→RF and RF→Common. No edge runs
from IR to RF, RF to IR, or Common to a domain.

Preservation is exact:

- Every one of the 1,300 declarations of the base `_native.py` (`ce4631d`) has
  byte-identical statement text and the same dependency set in its new
  partition. `freeze_mel_python_migration.reproduce` enforces this.
- A runtime manifest of every `_native` attribute (kind, ctypes identity
  relations, `argtypes`/`restype`, structure size, alignment, packing, field
  types and offsets, constant values, alias identity, and
  `__module__ == 'ams_mel._native'` for moved types) is identical between
  base and candidate.
- The only differences are the facade's two private helpers (`_compose` and
  `_PARTITIONS`) and the documented reorder of the combined
  `BOUND_FUNCTION_NAMES`: the same set, now ordered Common, IR, RF.


## 4. Evidence units and historical migration

New units (see the methodology section "Python declaration identity"):

- `python/ams_mel/{common,ir,rf}.py#export:<Name>` records the canonical
  binding of one public export. Adding an export changes no other unit.
- `python/ams_mel/_native_<domain>.py#decl:<domain>.<name>` records the exact
  declaration statements plus their transitive closure (`dependencies`), like
  MEL-PARALLEL-001 `abi:` units.
  - Unrelated sibling additions change no existing digest.
  - A changed shared dependency (for example `CharPointer` or `_LIBRARY`)
    changes every dependent digest.
- `mel_python_migration.validate` enforces two rules:
  - every declaration added or changed relative to the pinned 1,300-declaration
    baseline needs a checkpoint, and every checkpoint's closure is re-verified;
  - a `raw_binding_only` decision needs the `decl:` checkpoint of its ABI.

The crosswalk is `docs/coverage/history/mel-parallel-002-python.json`. It is
pinned in `scripts/mel_python_migration.py`:

`PIN = 7c25c315d21ba75381d282dd5d650c800cf9f849c7e94cb83283f198d5cb9182`

It is separate from both the #331 frozen-input digest and the MEL-PARALLEL-001
crosswalk. Reproduce it with:

```sh
python3 scripts/freeze_mel_python_migration.py > /tmp/candidate.json
python3 -c "import json,sys; a,b=(json.load(open(p)) for p in sys.argv[1:]); assert a==b" \
  /tmp/candidate.json docs/coverage/history/mel-parallel-002-python.json
```

The freeze:

1. Reads each historical task from the base Git object and requires the
   checked-in record to be identical.
2. Recomputes each retired checkpoint from the task's own merge-time source
   object, using the pre-MEL-PARALLEL-002 scope rules. The digest must match.
3. Projects only onto units whose current statements are byte-identical:

| Task (merge-time revision) | Retired checkpoint | Replacement |
|---|---|---|
| irmel-ada-048 (`691c9fe`) | `_native.py#@context` | 11 `decl:ir.*`: snapshot/open v2, `IrAcquisitionV1`, `IrRepresentationV1` and the 7 acquisition constants. MEL-PARALLEL-001 pinned these same roots for this review. |
| irmel-ada-048 | `_native.py#_library_path` | `decl:common._library_path` |
| rfmel-ada-001 (`517eff0`) | `_native.py#@context` | The same 11 IR declarations (predecessor `irmel-ada-048`), plus `decl:rf.ams_mel_rf_{admin,c2}_get_provider_version`, each with only its own affected ID |
| rfmel-ada-001 | `abi_probe.c#file` | The compiled-layout tests in `test_abi_common.py` and `test_abi_rf.py` |
| rfmel-ada-001 | `test_abi.py#…complete_current_facade` | The retained aggregate test, plus the `test_abi_rf.py` domain inventory test |
| rfmel-ada-001 | `test_abi.py#…rf_{admin,c2}_signatures_are_exact` | The byte-identical moved tests in `test_abi_rf.py` |
| py-mel-043 (`ee17e96`) | `__init__.py#@context`, `common.py#@context`, `ir.py#@context` | One `export:` unit per reviewed export |
| py-mel-044 (`1d1a34d`) | `__init__.py#@context`, `ir.py#@context` | 284 `export:` units: 279 with predecessor `py-mel-043`, and the 5 new HostBuffer exports with `baseline` |

Frozen inputs:

- `docs/coverage/scopes.json` is unchanged. Its four retired `@context` digests
  (`__init__.py`, `common.py`, `ir.py`, `rf.py`) are released only through the
  pinned crosswalk, and only when the frozen digest equals the recorded one.
  Their successor units are then validated like any other checkpoint.
- `python/review.json` is unchanged. Its `sources` never included `_native.py`
  or the ABI tests.

Each replacement is stored once per task. Its affected IDs are derived from
the immutable task checkpoints (exact per-declaration subsets for
`_native.py`), so they are never stored as free data.

Tests reject:

- rewritten or dropped records;
- a forged checkpoint (for example, one extra affected ID);
- a stale `decl:` digest;
- an unreviewed changed or added declaration;
- a crosswalk that differs from reproduction.

All 151 `raw_binding_only` Python rows (52 IR, 99 RF) keep their frozen
`raw: python/ams_mel/_native.py`. The validator resolves each ABI through the
source inventory to its single owning partition and requires the binding to
declare its `argtypes` there. The frozen inventories are untouched.


## 5. Public API compatibility and the `__all__` ordering decision

Comparison of runtime manifests between base `ce4631d` and the candidate,
captured by importing the binding against the same test library:

- All 284 exports are the same set, and each has the same `__module__`
  (`ams_mel`), qualname, signature and domain membership.
- `ams_mel.{common,ir,rf}.__all__` are identical, including order.
- Object identity across the flat and domain imports, pickle round-trips, all
  six fresh import orders, and the explicit `AMS_MEL_NATIVE_LIB` ImportError for
  every namespace are unchanged. The existing `test_public_modules.py`,
  `test_package_layout.py` and `test_import_identity.py` cover these and pass.
- `ChannelOperationError` remains a shared export of `common` and `ir`. Any other
  repeated name fails the import (runtime) and the build (documentation).

**Ordering decision.** `ams_mel.__all__[:54]` is exactly the frozen
`tests/public_api_baseline.json` order. The 230 later exports follow in
Common, IR, RF declaration order. The previous order put later additions in
front of the frozen names (for example, `__all__[0]` was `BufferFlag`) and
depended on edit history, so it could not be composed without a shared index.
`ams_mel.__all__` order matters only to star-import order and to tools that
display `__all__` verbatim. The baseline test pins only the relative order of
the frozen 54 names, which is preserved.

## 6. Source-only Python documentation

`docs/tools/python_api_reference.py` still parses source with `ast` and never
imports or executes the binding. It now also models exactly two composition
forms:

- the package's `_compose(globals(), _ORIGINAL_EXPORTS, (common, ir, rf))`,
  with the same conflict, removal and shadowing rules as `_exports.py`;
- the `_native` facade's `_PARTITIONS`, binding each name to its single
  defining partition, so that enum values written `_native.X` still resolve.

Any other call-valued `__all__` is rejected with the existing "literal names"
error.

Generating from base and from the candidate gives byte-identical output for
all 349 HTML files, `assets/search-index.js`, `search.js` and `reference.css`,
because the reference sorts its directories. In `python-reference.json` only
two parts of the inventory differ:

- `exports` order (the content of every export record is identical);
- `sources`, which now lists `_exports.py` and the three partitions, and has
  new hashes for `__init__.py` and `_native.py`.

The API Map and the published names, aliases, signatures, values, domains and
links are unchanged.


## 7. Open proposals

States after refreshing on 2026-12-16 (`git fetch`, `gh pr view`):

| PR | State | Head | Python impact |
|---|---|---|---|
| #329 MEL-COVERAGE-002 | OPEN | `6077ab1` | Collides on `__init__.py#@context`, `_native.py#@context` and `lib.rs#file` |
| #332 RUST-IR-045 | OPEN | `76275c7` | None (Rust only) |
| #333 IRMEL-ADA-049 | OPEN | `b2fc664` | One raw constant, `AMS_MEL_IR_TIGHT_F32`, in `_native.py` |
| #334 PY-MEL-044 | MERGED (`1d1a34d`) | | Its merged evidence is migrated (section 4) |
| #335 MEL-PARALLEL-001 | MERGED (`ce4631d`) | | Dependency |
| #336 PY-MEL-045 | OPEN | `dce6e97` | Private modules and tests only |
| #337 NATIVE-QA-004 | OPEN | `e905683` | None |
| #339 documentation qualification | OPEN | `aaeb033` | None (`docs/tests/source_epoch_regression_tests.py` only) |

Results of `scripts/replay_mel_parallel_002.py`, run in disposable worktrees
(no proposal branch was edited or pushed):

- **#329 + #334.** The original rejection reproduces on `1d1a34d`. On current
  main, unported #329 also fails earlier, on its `lib.rs#file` checkpoint, as
  #335 intended. Porting it to the candidate, in a disposable replay only,
  takes these steps:
  1. Merge the candidate normally. There is one genuine conflict: both sides
     edit the same statement in `scripts/mel_facets.py`. Keep #329's
     outbound-projection extension and replace only its `__init__.py` text
     lookup with `sources.python_exports()`.
  2. Retire the record's three whole-module checkpoints.
  3. Cite the 7 `export:` units its consumers use, and 44 closure-bound `decl:`
     units (every ctypes name referenced by its attested scopes).
  4. Keep `AbiTests.test_lf_status_layout` by its byte-identical identity in
     `test_abi_ir.py`.

  Outcome: none of #329's production bytes change, the merged #334 record is
  byte-identical, and coverage validates. All four #329 decisions (→ complete
  `mock_profile`) and #334's Buffer decisions are retained. Python
  `ir/representation` is 13/117 (main: 9/117), which is exactly #329's
  intended +4. Every other cell is unchanged.
- **#336.** It merges onto the candidate with ordinary Git and no conflict
  (`a9905f8`). Coverage validates unchanged, with no port needed.
- **#333.** Its Python raw change (`AMS_MEL_IR_TIGHT_F32 = 3`) becomes the
  single new unit `decl:ir.AMS_MEL_IR_TIGHT_F32`. No existing IR, RF or Common
  digest changes. Without a checkpoint, validation fails with
  `unreviewed Python ctypes declaration additions/changes:
  ir.AMS_MEL_IR_TIGHT_F32`. To port it: add the constant to `_native_ir.py`,
  add its probe/expectation to `abi_probe_ir.c` and `test_abi_ir.py`, and cite
  the `decl:` checkpoint instead of `_native.py#@context`.

Migration steps for any open Python branch:

1. Merge main.
2. Move new exports from `__init__.py` into the domain module.
3. Move new ctypes and their `BOUND_FUNCTION_NAMES` entries into the domain
   partition.
4. Move ABI tests and probe lines into the domain files.
5. Replace whole-module checkpoints with `export:` and `decl:` units.
6. Run `make check-mel-api-coverage` and the delta check.

None of these steps rewrites merged evidence.


## 8. Parallel merge qualification

Command: `python3 scripts/qualify_mel_parallel_002.py <fresh-dir> --jobs 6`.
All four lanes branch from one exact candidate commit. Each commits its own
implementation, test, and task-owned source-revalidation record (`changes: []`,
so no fixture coverage is awarded). Each record cites this note:

| Lane | Files | Evidence units |
|---|---|---|
| python-ir-api | `ir.py`, `_parallel_ir_fixture.py`, `test_parallel_ir_api.py`, record | `export:FlagMembership`, method, test |
| python-rf-api | `rf.py`, `_parallel_rf_fixture.py`, `test_parallel_rf_api.py`, record | `export:StateAcceptance`, method, test |
| python-ir-raw | `_native_ir.py` (+3 header constants), `test_parallel_ir_raw.py`, record | 3 `decl:ir.*` with closures, test |
| python-rf-raw | `_native_rf.py` (+3 header constants), `test_parallel_rf_raw.py`, record | 3 `decl:rf.*` with closures, test |

No lane touches `__init__.py`, `_native.py`, `test_abi.py` or a Common file.
The script asserts this.

For each lane alone, and for each of the 96 intermediate merges across all 24
permutations (`git merge --no-ff`, each order in its own disposable worktree),
the script runs the following checks:

- `check_mel_api_coverage.py --write`;
- the history-aware `mel_delta.py` (no changes, no denominator change, exactly
  the merged tasks present);
- legacy `check_ir_api_coverage.py`;
- the Python effect tests for every merged lane, plus `test_abi*`,
  `test_public_modules`, `test_package_layout` and `test_import_identity`;
- the source-only API reference generation;
- that every merged task record is byte-identical to its lane branch.

Results (first run on `9a63e50`; rerun on `d85d4c3`, recorded in section 10):

- All 4 independent lanes pass, and all 24 orders × 4 steps = 96 intermediate
  validations pass.
- No Git conflict, manual reconciliation, custom merge driver or union strategy.
- Final integration tree is identical in all 24 orders (`a3651a15…` on
  `9a63e50`, `7ae7c5e4…` on `d85d4c3`).
- Generated coverage reports (`build/coverage/*`) are byte-identical across
  orders (canonical bundle sha256 `58032066…` on `9a63e50` and `b69285ac…` on `d85d4c3`).
- The generated Python API inventory is byte-identical across orders
  (`c79f101846fd37e3…`). It contains both new public exports, and the fixtures'
  raw constants resolve.

## 9. Negative controls

`python3 scripts/negative_controls_mel_parallel_002.py <fresh-dir>` mutates one
disposable worktree at a time and runs the gate that must reject each
mutation. It checks the exact rejection, restores the tree (verified clean)
before the next control, and finishes with the positive control.
`scripts/test_mel_python_declarations.py` (14 tests, part of
`make test-mel-api-coverage`) covers the in-memory controls. These include
unrelated IR and RF sibling additions leaving all other digests unchanged,
callback-signature changes, injected transitive constants, partition bypass,
and crosswalk reproduction.

| Control | Rejecting gate and evidence |
|---|---|
| Conflicting public export | Import: `conflicting public export 'Session': ams_mel.ir and ams_mel.rf` |
| Removed public export | Import: `removed original public exports: UciId` |
| Contradictory ctypes function | `test_abi.py` partition identity test fails |
| Incorrect argtypes | `test_buffer_abi.test_shapes` |
| Incorrect restype | `test_abi_rf` domain inventory test |
| Changed structure layout | `test_abi_ir` compiled C11 layout comparison |
| Layout-neutral field type change | Coverage: `unreviewed … ir.IrStreamConfigV1` |
| Changed packing/alignment | `test_abi_common` compiled C11 layout comparison |
| Missing declaration | `test_abi_rf` domain inventory test |
| Changed transitive constant | Coverage: `… require review: decl:ir.AMS_MEL_IR_TIGHT_U16` |
| Changed alias | Coverage: `unreviewed … ir.IrBufferHandle` |
| Shared Common contract without renewed evidence | Coverage: `unreviewed … common.CharPointer` |
| Stale closure (`_LIBRARY` changed) | Coverage: `unreviewed … common._LIBRARY` |
| Unresolved dependency | Coverage: `unresolved dependency of …: RfAdminHandle` |
| Unsupported dynamic syntax | Coverage: `dynamic attribute lookup` |
| Ambiguous ownership | Coverage: `ambiguous declaration ownership: IrBufferHandle` |
| Unsupported dynamic export | Reference generator `ReferenceError` |
| Forged migration crosswalk | Coverage: `immutable Python evidence migration changed` |
| Rewritten historical task record | Coverage: `missing or rewritten Python migration task` |
| Dropped coverage decision (record removed) | Coverage: `missing or rewritten Python migration task` |
| **Positive control (restored)** | Coverage and `test_abi*` pass (rc 0) |

All 20 negative controls were rejected for their stated reason. The positive
control passed. These expected failures are not counted as regression failures.

## 10. Local qualification ledger

All commands ran on Linux x86-64 in `/home/zboll/git/ams-mel-p002`, using
Python 3.13, system CC and the repository test tree `native/build-tests`. Exit
codes are as recorded. Logs are not committed.

| Gate | Command | Result |
|---|---|---|
| Baseline Python suite (base `ce4631d`) | `make test-python` | 1346 tests OK, rc 0 |
| Full Python suite (candidate) | `make test-python` | 1354 tests OK, rc 0. Includes compileall, public import, pickle, ownership, lifetime, shutdown and finalization regressions |
| Python IR/RF domain ABI tests | `unittest -p 'test_abi*.py'` | 89 tests OK |
| Compiled ABI signature and layout parity | `test_abi_{common,ir,rf}` C11 probes | 306 + 775 + 687 = 1768 values; same as the former monolithic probe |
| Native regression suite | `make test-native` | 100% of 1395 CTest tests passed, rc 0 |
| Ada regression suite | `make test-ada` | rc 0 |
| Rust regression suite | `make test-rust` | 65 `test result: ok`, 0 failed, rc 0 |
| Existing Python mutation tests | `python3 scripts/test_*python_mutations.py` (11) | 11/11 rc 0. In the first run, 4 (stare, task_events, task_executing, track) failed to load the library (`file too short` / `invalid ELF header`): I had started them while `make check` was relinking `native/build-tests/lib/libams_mel_c.so.0`. All 4 passed rerun on the stable library. This was my scheduling error, not a regression |
| Legacy IR coverage | `python3 scripts/check_ir_api_coverage.py`, `test_ir_api_coverage.py` | rc 0 |
| Comprehensive MEL coverage plus controls | `make check-mel-api-coverage` (inside `make test-policy`) | rc 0 |
| MEL coverage tests | `unittest -p 'test_mel_*.py'` | 79 OK (includes 14 new declaration controls) |
| History-aware delta | `MEL_BASE=1202e07… python3 scripts/mel_delta.py` | rc 0; 0 regressions, 0 denominator, exclusion, qualification or limitation changes; no changed declarations |
| Repository policy | `make test-policy` | rc 0 |
| Pinned documentation build | `make docs` with GNAT 16.1.0, gprbuild 26.0.1, gnatdoc 26.0.0, enhancer 0.1.8 | rc 0. Python reference 349 HTML, 3 assets; coverage 5636/5648 |
| Documentation verification | `docs_ci.py verify --manifest-sha f776b3b2…` | rc 0 |
| 24 merge permutations | `scripts/qualify_mel_parallel_002.py` on `d85d4c3` | 24/24 orders, 96/96 steps; tree `7ae7c5e4…`; reports `b69285ac…`; API inventory `c79f1018…` |
| Open-proposal replay | `scripts/replay_mel_parallel_002.py` on `89ecb07` | Original rejection reproduced; #329 ported and validating (`adapted` tree `3ddf94b1…`); #336 rc 0; #333 unreviewed declaration rejected |
| Negative controls | `scripts/negative_controls_mel_parallel_002.py` | 20/20 rejected; positive control rc 0 |
| Whitespace | `git diff --check ce4631d HEAD`, `check_final_newlines.py` | Clean |
| `make check` | `make check` (build isolation, native tests, Ada format check, Ada tests, final newlines, `git diff --check`) | rc 0 |

Two documentation build attempts failed for environmental reasons before the
pinned run succeeded. They are recorded here, not suppressed:

1. System GNAT 14.2 was first on PATH (`source epoch: unqualified GNAT`).
2. The pre-existing local enhancer venv was 0.1.0.dev0 (`enhancer version
   mismatch`).

I then installed the pinned 0.1.8 with `docs/tools/install_enhancer.sh` into
a fresh venv.

Migration-only comparison against base `ce4631d`:

| Item | Result |
|---|---|
| Public export manifest (284 names: module, qualname, signature, domains) | Identical |
| Domain `__all__` lists | Identical |
| Flat `__all__` | Same set; frozen 54-name prefix exact; later order documented (section 5) |
| Raw ctypes manifest (1,303 attributes) | Identical, except the two private facade helpers and the reordered combined tuple (same set) |
| Native exported symbols (`nm -D`, 380 `ams_mel_*`) | Identical |
| Native binary (fresh `make native` in disposable worktrees, same absolute path) | Byte-identical: `1384e76f…` for both |
| Coverage classifications, qualifications, numerators and denominators | All `build/coverage/*` reports byte-identical to base |
| Historical task records | Byte-identical (`git diff ce4631d -- docs/coverage/changes` is empty) |
| Frozen inventories (`scopes.json`, layer and review files, upstream, #331 digest) | Unchanged; `mel_changes.frozen` passes |

## 11. Remaining genuine shared-source constraints

These are intentional shared contracts that still require coordination:

- Common: `_native_common.py`, `common.py`, `test_abi_common.py` and
  `abi_probe_common.c` are shared contracts. A change there invalidates every
  dependent closure and needs renewed evidence.
- Two features adding exports to the same domain module edit adjacent lines
  of one `__all__` list, which can produce a textual Git conflict. Their
  evidence never conflicts: each export is its own unit.
- Two features adding raw declarations to the same partition may
  conflict textually at the partition's `BOUND_FUNCTION_NAMES` tuple. Changes
  to one declaration or its dependencies always need coordination.
- Native ABI, C header, version script, Ada and Rust bindings are unchanged and
  remain shared contracts.
- `scripts/mel_facets.py` and the other validators are shared infrastructure.
  #329's own validator extension needed one manual merge (section 7).
- `ams_mel.__all__` order after the frozen 54 names is derived (section 5),
  not historical.

## 12. MEL-PARALLEL-002-R1 — independent review corrections

The independent technical review was against `f6148e3b0876cc3d6c0c9ba052f32d6a2f96177f`.
The correction integrates `origin/main` at `ba247bd44f20d91069f1b122c39a13dffa71ce8f`
by ordinary merge; the incoming change is the #339 documentation regression
fixture update. Sections 1–11 retain the original qualification record.

### Reproduction before the fix

- **P1:** In a detached worktree at the reviewed HEAD, use the IR raw lane's
  header-constant fixture with only `AMS_MEL_IR_PIXEL_VALUE_UINT32` and its
  exact checkpoint. Production `check_mel_api_coverage.validate()` accepted
  it. `python3 -m unittest discover -s scripts -p test_mel_python_declarations.py`
  exited 1 with both `1301 != 1300` and `the ctypes partition is not a
  byte-preserving move of the base declarations`.
- **P2:** In the same reviewed worktree without the raw fixture, append a
  disposable RF `StatusControl::commandState` task using the real RF method and
  regression scopes but no `decl:` or `export:` checkpoints. The production
  validator accepted the otherwise valid safe-Python override.

### Policy and preservation

- The crosswalk generator reads the original partition, export, map and ABI
  test blobs from `ba41b6567b09e313ab895ca1c848c29f8f5c3e66` and the original
  pre-migration and task-review blobs from their existing pins. It does not read
  today's source. Both normal reconstruction and reconstruction with only the
  Git object database produce the exact checked-in bytes (SHA-256
  `7c25c315d21ba75381d282dd5d650c800cf9f849c7e94cb83283f198d5cb9182`).
- Live declarations are checked against the pinned baseline and the resolved
  task-owned checkpoints, not a frozen count. Declared functions still match
  the production export map exactly. Additive Python exports need exact
  domain `export:` checkpoints; frozen, missing and stale evidence is still
  checked even when there are no new coverage decisions.
- New implemented Python decisions require their own closure checkpoints for
  the named function and the direct references in the affected public,
  dispatch and conversion scopes. A helper contributes its own direct
  dependencies when attested; a whole-file scope contributes all of its
  references. Static facade import aliases are resolved from module source.
  Dynamic or ambiguous facade expressions cannot witness a dependency. The
  check is scoped source qualification, not a transitive Python call-graph
  analysis; the task must still attest the applicable helper/conversion units.
  The matching canonical class or value export must be attested where
  applicable. Exact task hashes in the existing crosswalk preserve the
  mapped historical decisions without exempting replacements or successors.
- Rust validation is unchanged. Comparing against the reviewed HEAD shows no
  changes to production bindings, native code, API/ABI inventories, upstream
  pins, coverage layer inputs, `scopes.json`, the crosswalk or task records.
  The regenerated Python API reference is byte-identical to the reviewed HEAD
  (`b33570365b39401927e4c1f63fd3b18941a5ae45a0feeea5a8252da4e4238406`).
  All generated MEL coverage reports match the existing base evidence except
  the copied methodology text documenting the new rule. The history-aware
  delta against refreshed main reports no regressions, changed declarations,
  denominator, qualification, exclusion or limitation changes.

### R1 qualification ledger

| Gate | Command or fixture | Result |
|---|---|---|
| Historical evidence | `python3 scripts/freeze_mel_python_migration.py \| cmp - docs/coverage/history/mel-parallel-002-python.json` | Exact match; crosswalk kept byte-identical |
| Full policy on the corrected checkout | `make test-policy` | 535 tests pass, including production-validator controls for absent/stale declaration evidence, missing canonical export, dispatch, helper, conversion, ambiguity and whole-file evidence |
| Standalone lanes | `make test-policy` in each of the four matrix lane worktrees | 535 policy tests and 120 Python tests per lane; all four pass independently with zero coverage delta |
| History-aware delta | `MEL_BASE=origin/main make check-mel-api-coverage-delta` and a local two-parent PR-shaped integration with `MEL_BASE`, `MEL_HEAD`, `MEL_BUILD`, `MEL_PR=340` | Both pass; identical integration/head trees and no coverage delta |
| Existing negative controls | `python3 scripts/negative_controls_mel_parallel_002.py /tmp/mp002/r1-neg-delivery` | 20/20 rejected; restored positive coverage and ABI controls pass |
| Unreviewed export | Remove only the RF API fixture task in a detached worktree | Production validator rejects `rf.py#export:StateAcceptance` |
| Python runtime suite | `python3 -W error -m unittest discover -s python/tests` with `PYTHONPATH=python` and the existing test library/provider paths in `native/build-tests` | 1,354 tests pass; no provider hardware |
| Proposal replay | `python3 scripts/replay_mel_parallel_002.py /tmp/mp002/r1-replay-delivery` | Pass: original collision reproduced, #329 port validates after retaining both adjacent test imports, #336 validates with 22 Python checkpoints in its disposable proposal record, unreviewed #333 declaration rejected |
| Pinned documentation | `docs/tools/docs_ci.py build` with GNAT 16.1.0, gprbuild 26.0.1, GNATdoc 26.0.0 and enhancer 0.1.8 | Build and internal verification pass in a clean detached worktree at `5a682a8`; the earlier mutable checkout run failed the exact-source gate as intended |
| Current-source documentation controls | `make test-documentation-source` with the same pinned toolchain | 11/11 pass on the #339-integrated checkout |

The policy-enabled matrix initially exposed a native regression fixture that
discarded valid additive Python evidence before reaching the native mutation.
The corrected fixture retains applicable current checkpoints and requires the
rejection to name `native/src/ir_health.cpp`; it does not omit the native gate.

`python3 scripts/qualify_mel_parallel_002.py /tmp/mp002/r1-matrix-policy --jobs 24`
passed on `cbbc0c6a1e9e5df41dbc930675e709d5da1bd92e` (the subsequent commit
records this ledger only). All **24 orders and 96 intermediate merge states**
passed: 95 ran `make check-mel-api-coverage` (including both legacy IR and
MEL policy regression suites); the representative combined state ran all of
`make test-policy` (535 tests). All 96 also ran report generation, the
history-aware delta, the applicable lane effects and the existing ABI/import
controls. Lane task blobs survived every intermediate merge. There was no
conflict, merge driver or coverage credit for the synthetic lane features.

| Matrix identity | Value |
|---|---|
| Independent IR public export | `843db130418ad9ef2cff76c7853e236233f18e53` |
| Independent RF public export | `815e9cf2c70d3a3c5e0df933f5e611e7af19b66e` |
| Independent IR declarations | `e6ec571ebb04c56a257be02a2a25cd0e735ea8b4` |
| Independent RF declarations | `37661dadb785b1a364530502099fb9b0e835b598` |
| Identical final tree | `19b6e742527e131c27b9a53f7de99d5bb281eb0e` |
| Identical final report bundle SHA-256 | `ccfe817ba0a382f38f388710449a3ce80aebb1434ad64f4bae5384ba2b3d80e2` |
| Identical final Python API inventory SHA-256 | `c79f101846fd37e3c367d8d16ea513aa7cf71891c2f8816c149f3817e2fffd05` |
| Local `qualification.json` SHA-256 | `4e01f9d86de0c38e63916e50eee072780f010b27f450f4f5883cceabc8a20088` |

Historical/production artifact comparisons and the full local policy reruns
do not replace hosted qualification or independent review of the delivered HEAD.
