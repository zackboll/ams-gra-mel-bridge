# NATIVE-QA-006 — Track metadata invalid-enum UBSan finding

## Outcome

- **Root cause: confirmed fixture defect (test construction), not a
  production defect.** Three mock-provider scenarios built a
  `HotRegionTypeEnum` with `static_cast<irmel::HotRegionTypeEnum>(4U)`. The
  pinned type is an unscoped enumeration **without a fixed underlying type**,
  so its values are exactly `0..3` and that cast is undefined behavior. UBSan
  reports it inside the vendored setter the mock calls, before any facade code
  sees the value.
- **Correction: test-only.** The three scenarios now deliver every published
  alternative (`INVALID`, `FLARE`, `SOLAR`, `MASK`) through the published
  setter. The C11, Ada and Python regressions assert the exact converted
  values. Static assertions in the mock pin the "no fixed underlying type"
  contract that makes an out-of-domain fixture illegal.
- **No production change.** `native/src/ir_track.cpp`, `abi.h`, the export map,
  Rust sys, the Ada/Python/Rust public interfaces, vendored sources, upstream
  pins and hosted CI policy are unchanged. Fresh GCC Release production
  libraries are byte-identical to base.
- **Coverage: zero promotions and zero delta.** The task record carries
  source checkpoints only (`changes: []`).

## Original diagnostic

`ir_track_metadata_contract` under Clang ASan+UBSan with
`UBSAN_OPTIONS=halt_on_error=1`, recorded by RUST-IR-047 and RUST-IR-048 and
earlier by NATIVE-QA-001/002/004 and IRMEL-ADA-049:

```text
HotRegion.h:47:17: runtime error: load of value 4, which is not a valid value for type 'HotRegionTypeEnum'
```

Reproduced here on unchanged main `88f98fe8` (fresh tree `base-san`). The
stack shows where the value first appears:

```text
#0 ams::iface::irmel::HotRegion::setType(HotRegionTypeEnum)      HotRegion.h:47:17
#1 MockTrackChannel::emit_synchronous_candidates()               mock_provider.cpp:6413:24
#2 MockTrackChannel::registerMetadataCallback(CandidateObjectMessage callback)
#3 ams_mel_ir_track_metadata_open                                ir_track.cpp:1639
```

The same build also reproduces the sibling finding already listed by
NATIVE-QA-004 and IRMEL-ADA-049, `ir_image_candidate_preproc-malformed`:
`setType` called from `MockImageChannel::registerMetadataCallback`
(`mock_provider.cpp:3333`). A third instance in
`emit_synchronous_preprocs` (`mock_provider.cpp:6512`, scenario
`track-preproc-bad-region`) runs in the same process as
`ir_track_metadata_contract`. It was never reported separately because
`halt_on_error=1` stops the process at the first instance.

## Upstream type contract

`native/vendor/ir-mel/include/irmel/library/irmel-types/HotRegion.h` (pinned,
unchanged):

```cpp
enum HotRegionTypeEnum
{
    HOTREGIONTYPE_INVALID = 0,
    HOTREGIONTYPE_FLARE = 1,
    HOTREGIONTYPE_SOLAR = 2,
    HOTREGIONTYPE_MASK = 3
};
```

- It is unscoped and has **no enum-base**, so it has no fixed underlying type.
  Under [dcl.enum]/8 its values are those of the smallest bit-field that can
  hold every enumerator: `0..3`. Under [expr.static.cast]/10, converting an
  integer outside that range is undefined behavior. Clang's constant evaluator
  rejects `constexpr auto v = static_cast<HotRegionTypeEnum>(4U);` with
  `integer value 4 is outside the valid range of values [0, 3]`.
- `HotRegion` stores the enum directly and publishes `getType`/`setType` with
  the enum type, so no published path carries a wider integer.
- A scan of `native/vendor/ir-mel` and `native/vendor/common-mel` found
  `HotRegionTypeEnum` to be the only unscoped enumeration. Every other
  "bad enum" mock fixture (`IrstTrackState`, `IrstTrackMode`, `ImageType`,
  `CommandState`, `BandType`, …) targets an `enum class`. A scoped
  enumeration always has a fixed underlying type, so those out-of-domain
  values are well-defined provider-misbehavior tests and are unchanged.

## Root-cause analysis

| Question | Finding | Status |
|---|---|---|
| Exact upstream definition and legal values | `0..3`; unscoped, no fixed underlying type | Confirmed: pinned source and compiler diagnostics |
| Does the fixture construct an invalid typed value? | Yes: `static_cast<HotRegionTypeEnum>(4U)` at three mock sites | Confirmed: source and stack |
| Where is it first observed? | In the mock, at the vendored `setType` (`HotRegion.h:47`), before `copy_hot_region` executes | Confirmed: UBSan stack |
| Fixture or production? | Fixture. A conforming provider cannot produce the value. | Confirmed |
| Does native conversion rely on unguaranteed assumptions? | No. `copy_hot_region` converts the enum to `uint32_t` and rejects `> MASK`. For a valid enum that check is never true, so it is a harmless defensive check, not a reliance. | Confirmed: source review |

Unverified hypotheses, not relied on:

- *An ABI-incompatible real provider might store a wider integer in the enum
  object.* That would already be undefined behavior on the provider side, no
  well-defined C++ test can produce it, and it is outside the pinned contract.
  The production check is left unchanged rather than "hardened": hardening
  would need a byte-level read of a provider object.
- *An optimizer could fold the `> MASK` check away.* That would be legal given
  the type's value range. It is not a defect, and it is not affected by this
  task, since both production libraries are byte-identical.

## Correction (fixture-only)

Exact changed files:

- `native/tests/mock_provider.cpp`
  - New `hot_region_domain()`: four regions typed `INVALID`, `FLARE`, `SOLAR`
    and `MASK`, in declaration order, through the published `setType`. Entry
    *i* has geometry `0xF000 + 0x100·i + 1..5` for size/top/left/right/bottom,
    so every value is distinct and above `INT16_MAX`.
  - `track-candidate-bad-region`, `track-preproc-bad-region` and
    `preproc44-bad-region` become `track-candidate-hot-region-domain`,
    `track-preproc-hot-region-domain` and `preproc44-hot-region-domain`. Each
    replaces only the rich fixture's HotRegion vector with
    `hot_region_domain()`.
  - `static_assert`s: `HotRegionTypeEnum` is an enumeration **without** a
    fixed underlying type, and its four enumerators are `0..3`. GCC 14.2 and
    Clang 19.1.7 accept the pinned type and reject a probe with the same
    enumerators and a fixed `unsigned` base. If upstream ever fixes the
    underlying type, an out-of-domain fixture becomes legal again, and the
    assertion forces a deliberate re-review.
- `native/tests/check_hot_region_domain.h` (new, compiled as C11): exact
  fidelity of the four-region vector. Each type is compared with both the ABI
  macro and its literal upstream number.
- `native/tests/test_ir_track_metadata.c`: the two `bad-region`
  malformed-harness calls are removed. New `test_candidate_hot_region_domain`
  and `test_preproc_hot_region_domain` assert counters `1/0/0`, exact domain
  fidelity, unchanged neighboring header/inertial/candidate/PreProc fields,
  an empty queue after one receive, and ordinary close.
- `native/tests/test_ir_image_candidate.c`, `native/CMakeLists.txt`: CTest
  case `ir_image_candidate_preproc-malformed` becomes
  `ir_image_candidate_preproc-hot-region-domain`. It asserts counters `2/0/0`,
  the rich message, the domain message, then an empty queue.
- `ada/tests/src/ams_mel_ir_track_metadata_tests.ads`/`.adb`: new
  `Check_Hot_Region_Domain_Entry`, `Check_Hot_Region_Domain` (spec-visible for
  the Image test), `Test_Candidate_Hot_Region_Domain` and
  `Test_PreProc_Hot_Region_Domain`. They check the kind, `'Enum_Rep` and every
  geometry field, and replace the two `bad-region` malformed calls.
- `ada/tests/src/ams_mel_ir_image_candidate_tests.adb`: the Image PreProc
  block uses `preproc44-hot-region-domain` and asserts counters `2/0/0`, the
  rich message, then the domain message.
- `python/tests/test_ir_track_metadata.py`: the two `bad-region` suffixes leave
  `test_empty_and_malformed_callbacks`. New
  `test_every_hot_region_type_is_converted` compares the complete owned
  snapshot of both message kinds with the rich expectation, `hot_regions`
  replaced by the four-entry domain.
- `docs/coverage/changes/native/ir/native-qa-006.json`: source checkpoints
  only.
- This document.

Ownership and lifecycle semantics are unchanged. The new tests use the
existing open/receive/event-close/close order, and the 35 retention and
exit-order controls pass unchanged.

### Retained rejection coverage

- Null payload (all four kinds), `numberOfCOs = 901`, unknown report
  state/mode and every registration refusal: unchanged in C, Ada and Python.
- `TrackMetadataFFITests.test_invalid_discriminator_enums_bool_and_candidate_count`
  (`field='region'`) still injects `kind = 4` into a native-shaped
  `IrHotRegionV1` view and requires `PROTOCOL`. That is defined behavior on a
  `uint32_t` ABI field. The Ada converter's `> Mask` check and the production
  `> MASK` check are unchanged.
- No out-of-domain `HotRegionTypeEnum` C++ object is constructed anywhere.
  Such an object cannot exist in a well-defined provider, so no native fixture
  reaches the production `> MASK` branch any more. That branch was only ever
  reached through undefined behavior, so no defined-behavior test is lost.

### Why the regression detects recurrence without UB

- Reintroducing the original fixture is caught by the sanitizer profile used
  here (mutation M1). The static assertion records why the fixture is invalid,
  and it stops compiling if that premise changes.
- A production change that rejects a legal category, or drops or mistranslates
  one, fails the domain tests on valid input (M2–M4). The fixtures themselves
  contain no undefined behavior.

## Qualification

Base `88f98fe88ea63c55827cad5ff1d185506cf9e25d` (tree
`5dd566adb92212246bb1807ec6fb9d9ed71b07f9`) includes #346. Implementation
commit `a93302fc9a6ab700b9d4ca060a19a822621a6c7d` (tree
`6def2d6497b4bfea59a7315ba2a6adff274a0819`). Final integration identities are
recorded in the PR to avoid self-referential Git identities here. Tools:
GCC/G++ 14.2.0, Clang/Clang++ 19.1.7, CMake 3.31.6, Ninja, Rust/Cargo 1.98.1,
Python 3.13.5, Alire 2.1.1, Linux x86-64. Every native build is a fresh,
separate `cmake -G Ninja -S native -B <dir>` tree with
`AMS_MEL_BUILD_TESTS=ON` and explicit compiler and build type.

Native selection (346 tests). This is the RUST-IR-048 Track/common
Channel/metadata selector, plus the Image candidate cases that share the
HotRegion copy and the neighboring Image metadata conversions:

```text
^(comms_metadata_|channel_disable_(track|instrumentation)_|ir_track_|ir_image_candidate_|ir_image_metadata|common_(track_|instrumentation_|c2_|image_|acquisition_|held|expired)|public_channel_track_|channel_buffer_registration_track_|unload_quiescence_|ir_stack_listener)
```

| Profile (`ctest -j8 -R "$selector" --no-tests=error --output-on-failure`) | Candidate |
|---|---|
| GCC 14.2 Debug | **346/346** |
| GCC 14.2 Release | **346/346** |
| Clang 19.1.7 Debug | **346/346** |
| Clang 19.1.7 Release | **346/346** |

### Sanitizer

Clang 19.1.7 Debug. C and C++ flags:
`-fsanitize=address,undefined -fsanitize=enum -fno-omit-frame-pointer -shared-libasan`.
`enum` is listed explicitly even though `undefined` includes it. The matching
Clang runtime is on `LD_LIBRARY_PATH`, with
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`, and no suppressions. Fresh
`base-san` and `cand-san` trees. Retention controls are separated by name
before execution: the 33 preselected RUST-IR-048 r2 retention/exit-order
names, plus the two documented StackedImage intentional-retention controls
`ir_stack_listener__fail` and `ir_stack_listener__throw`. All 35 are present
in the selection.

| Run | Base `88f98fe8` | Candidate |
|---|---|---|
| `ir_track_metadata_contract` + Image PreProc sibling, `detect_leaks=1` | **0/2**, both `HotRegion.h:47:17 … value 4`, CTest exit 8 | **2/2** |
| Same pair, `--repeat until-fail:100 -j2`, `detect_leaks=1` | — | **200/200** (100 each), 0 runtime errors |
| Leak-checked retirement selection (311), `detect_leaks=1` | **309/311**, exactly the two `HotRegion.h:47:17` failures | **311/311**, 0 runtime errors |
| Retention/exit-order controls (35), `detect_leaks=0` | 35/35 | **35/35** |

The two StackedImage listener controls are intentional retention by their
documented contract (RUST-IR-048 recorded 160 bytes outstanding under leak
checking). They are not classified as leak-clean retirement tests and were run
only in the separate no-leak-check group.

### Negative controls

Disposable detached worktrees of the implementation commit, same sanitizer
profile, running `ir_track_metadata_contract` and
`ir_image_candidate_preproc-hot-region-domain`:

| Mutation | Result |
|---|---|
| M1: reintroduce `static_cast<HotRegionTypeEnum>(4U)` in the Track candidate domain fixture | `ir_track_metadata_contract` **fails** with `HotRegion.h:47:17: runtime error: load of value 4` from `emit_synchronous_candidates` |
| M2: production rejects `MASK` (`>=`) | **both fail**: domain events counted as malformed |
| M3: production rejects `INVALID` | **both fail** |
| M4: production writes a constant category | **both fail**: rich and domain type checks |

The static assertion was exercised separately with GCC and Clang: it accepts
the pinned definition and rejects the fixed-underlying-type variant.

### Production library and ABI

Fresh GCC 14.2 Release, `AMS_MEL_BUILD_TESTS=OFF`, separate base and candidate
trees. `libams_mel_c.so.0.1.0` is **byte-identical**: SHA-256
`5d104cea01a745e21a42d6b76a52aa181dc890810735d716ddcae5312e721980`.
`nm -D --defined-only --with-symbol-versions` reports the same **384**
`@@AMS_MEL_0.1` exports (sorted list SHA-256
`d64aaadaca4f3fd37216b7d6aeebd8b36ea0518f6de05b7c75777f175527f8e4`).
`readelf -VW` version definitions (`libams_mel_c.so.0`, `AMS_MEL_0.1`) and
SONAME `libams_mel_c.so.0` are identical. Nothing under `native/src`,
`native/include`, the export map, `rust/`, `ada/src`, `python/ams_mel`,
`native/vendor` or `.github/` changed.

### Coverage

`make check-mel-api-coverage` output, and the complete `mel_reports.summary`
table, are byte-identical between base and candidate (summary SHA-256
`a8ad65b101f3586e05a670dc9d8c89e04750285592b1356d715b765448f310c1`):

- Track inherited: native 8/8, Ada 8/8, **Rust 8/8**, Python 5/8.
- Track-specific (`ir/operation/TrackChannel`): **Rust 0/6**.
- IR inherited: **Rust 53/56**.

There are no promotions, regressions, denominator, exclusion, limitation or
evidence-validation changes. The changed frozen test units need a reviewed
checkpoint. `native-qa-006.json` attests each one, with `affected` limited to
the Track/Image candidate registrations and the `CandidateObjectHeader`,
`CandidateObjectMessage`, `CandidateObjectPreProcMessage`, `HotRegion` and
`HotRegionTypeEnum` representations they exercise.
After integration with main `6bbbfe03` (#343 PY-MEL-046, #347
IRMEL-ADA-051, #349 IRMEL-ADA-052), `native/tests/mock_provider.cpp#file` and
`native/CMakeLists.txt#file` (the latter also changed by #347 and #349) each
succeed the current tip, `irmel-ada-052`. Every other unit succeeds
`baseline`. The first post-merge checker run failed with `contradictory
evidence for ('native/tests/mock_provider.cpp', 'file')` and the second with
`native/CMakeLists.txt#file` requiring review. After the second merge, the
next run failed with `contradictory evidence for ('native/CMakeLists.txt',
'file'): ['irmel-ada-052', 'native-qa-006']`. All of these logs are kept. The
integrated summary table is byte-identical to refreshed main's (SHA-256
`817b9f2bd90b368587e2e9db0ba866ce3a759f271730ea7b1082a63a16a166a5`), with
the same Track 8/8, Track-specific Rust 0/6 and Rust IR inherited 53/56.

## Integration

`origin/main` advanced twice during qualification: from `88f98fe8` to
`245ee83e695e2aa531852f734a5e771d6baf8ba4` (#343, #347), then to
`6bbbfe030344ed1af2f07c4d4864215df4c84881` (#349, which adds Buffer address
exports). Each was incorporated by an ordinary `git merge` without conflicts. The merge shares two files with this
task: `native/CMakeLists.txt` and `native/tests/mock_provider.cpp`, changed
in disjoint hunks. Neither #341 (NATIVE-QA-005, still open) nor the merged
PRs touch the HotRegion fixtures or tests. A `make test-policy` run that had
started on the pre-merge commit was stopped when main moved. Its partial log
is preserved; it was not completed and is not counted. All gates, the
profile matrix, the sanitizer campaign and the ABI comparison were rerun on
the integrated tree against refreshed main.

### Integrated requalification

Integration commit `73e77dc5c9cdf80920d765db22021c2008d308c5` (tree
`630526645c85c470158ba9b6e201c8385df12c78`) against refreshed main
`245ee83e`, all in fresh build trees. The native sources built are an exact
`git archive` of that commit.

| Check | Refreshed main `245ee83e` | Integration |
|---|---|---|
| GCC/Clang × Debug/Release selection (346) | — | **346/346** in each of the four profiles |
| ASan+UBSan leak-checked retirement (311), `detect_leaks=1`, `halt_on_error=1` | **309/311**: the same two `HotRegion.h:47:17 … value 4` failures | **311/311**, 0 runtime errors |
| Retention/exit-order controls (35), `detect_leaks=0` | 35/35 | **35/35** |
| Focused pair `--repeat until-fail:100` | — | **200/200**, 0 runtime errors |
| GCC Release `libams_mel_c.so.0.1.0` | SHA-256 `1561eb59…587b2959f` | **byte-identical**; same 384 `AMS_MEL_0.1` exports (list SHA-256 `d64aaada…27f8e4`), version definitions and SONAME |

### Second integrated requalification (#349)

Integration commit `93cb05d42f740fa7796bf378ecee3f1300981ddb` (tree
`8b1b65d27df31b5f486978c09b2968cf2ddad6b5`) against refreshed main
`6bbbfe03`, all in fresh build trees. The native sources built are an exact
`git archive` of that commit. Logs: `/tmp/native-qa-006/int3*`, `main3*`,
`prod-int3`, `prod-main3`, `abi-int3.*`, `abi-main3.*`.

| Check | Refreshed main `6bbbfe03` | Integration `93cb05d4` |
|---|---|---|
| GCC/Clang × Debug/Release selection (346) | — | **346/346** in each of the four profiles |
| ASan+UBSan leak-checked retirement (311), `detect_leaks=1`, `halt_on_error=1` | **309/311**: the same two `HotRegion.h:47:17 … value 4` failures | **311/311**, 0 runtime errors |
| Retention/exit-order controls (35), `detect_leaks=0` | 35/35 | **35/35** |
| Focused pair `--repeat until-fail:100` | — | **200/200**, 0 runtime errors |
| GCC Release `libams_mel_c.so.0.1.0` | SHA-256 `f661844b…4f176b5d` | **byte-identical**; same 385 `AMS_MEL_0.1` exports (384 + one Buffer export from #349; list SHA-256 `a5c2c6c8…3f891`), version definitions and SONAME |
| Coverage summary table | SHA-256 `817b9f2b…16a166a5` | **byte-identical** |

### Final integration (#348)

`origin/main` then advanced to `09daacd239f44d1e3ca101dcc4cac7ca234dcaca`
(#348, PY-MEL-047 Python Image frame snapshot). It was incorporated by an
ordinary merge without conflicts. #348 touches no file this task changes and
no file under `native/`, `ada/`, `rust/`, `Makefile` or `.github/`, so
`git diff 93cb05d4 <final> -- native ada rust Makefile .github` is empty and
the native profile, sanitizer, repetition and ABI evidence above applies
unchanged. Only the affected inputs were rerun on the final commit (policy,
coverage, coverage delta, Ada docs and Python gates, plus the pinned
documentation build and verification). Those results are reported in the PR,
because recording them here would change the commit being verified.

### R1: integration with #350 (IRMEL-ADA-053)

After delivery of `2a504943`, `origin/main` advanced to
`86e630d6687c8a51bd28354e15cfe3ff36507c53` (#350, IRMEL-ADA-053 structured
Ada Image lease release outcomes). That change touches native implementation
(`ir_stream.cpp`), adds two versioned ABI exports, and changes Rust sys,
Python ctypes, Ada and the mock provider. It was incorporated by an ordinary
merge without textual conflicts. The NATIVE-QA-006 HotRegion fixture
correction and all IRMEL-ADA-053 functionality (for example the
`release053-*` and `checkout021-*` mock scenarios) are both present in the
merged files.

**Evidence reconciliation.** `native/CMakeLists.txt` and
`native/tests/mock_provider.cpp` are whole-file (`unit: file`) source
checkpoints. Both `native-qa-006` and `irmel-ada-053` named `irmel-ada-052`
as their predecessor with different digests. After the merge, that fork had
two live tips for the same file, which `mel_changes.tip` correctly rejects as
contradictory evidence. Only this task's record was changed:
`docs/coverage/changes/native/ir/native-qa-006.json` now names
`irmel-ada-053` as the predecessor of those two checkpoints and records the
merged-file digests:

| File | Previous native-qa-006 digest | Merged digest |
|---|---|---|
| `native/CMakeLists.txt` | `ac7da175…2d2127` | `1ff26333…67721` |
| `native/tests/mock_provider.cpp` | `fc68f6fe…236c6d` | `be5f6f05…9115d` |

The affected-ID lists, `changes: []` and every other checkpoint are
unchanged. The merged `irmel-ada-052`/`irmel-ada-053` records and the
validator are untouched. The predecessor chain for both files is now
`irmel-ada-052 → irmel-ada-053 → native-qa-006`, so `native-qa-006` is the
single tip whose digest equals the merged file. The fork is joined rather
than bypassed.

All native, mock, ABI and language inputs were requalified on the R1
integration. The previous native results are not attributed to it. R1
results are kept in separate `/tmp/native-qa-006/r1*` logs and posted to the
PR, because recording them here would change the commit being verified.

R1 qualified `d9e7526f` against base `86e630d6`; the ledger is
[PR #351 comment 7856878922](https://github.com/zackboll/ams-gra-mel-bridge/pull/351#issuecomment-7856878922).
It is not evidence for R2.

### R2: integration with #341, #353 and #352

While R1 was being finalized, `origin/main` advanced to
`0b90cc0f24cb48fd41ff0d89b03cec36b1b3e983`:

- **#341 (NATIVE-QA-005):** C2 metadata lifetime. Changes native production code
  (`native/src/ir_c2.cpp`), `native/CMakeLists.txt`, and adds
  `test_c2_metadata_lifetime.c`.
- **#353 (IRMEL-ADA-054):** Ada control-contract example and documentation.
- **#352 (PY-MEL-048):** Python higher-bit-depth image acquisition. Changes the
  Python implementation and tests.

The merge was ordinary and had no textual conflicts. The only file changed by
both sides is `native/CMakeLists.txt`, and Git combined it automatically.

**Evidence reconciliation.** With the R1 predecessors, the repository's
`mel_changes.tip` rejected the merged tree with two errors:

- For `native/CMakeLists.txt`, `native-qa-005` and `native-qa-006` both named
  `irmel-ada-053`, with different digests.
- For `native/tests/mock_provider.cpp`, the `py-mel-048-higher-bit-depth-image-acquisition`
  record joined `irmel-ada-053` with digest `0840a701…`. `native-qa-006` therefore
  became a second live tip with a different digest.

Only `docs/coverage/changes/native/ir/native-qa-006.json` was changed. The
digests were recomputed from the merged files:

| File | Effective main tip | New predecessor | Merged digest |
|---|---|---|---|
| `native/CMakeLists.txt` | `native-qa-005` (`f3690c13…`) | `native-qa-005` | `6f742ba3…37ea7f` |
| `native/tests/mock_provider.cpp` | `py-mel-048-higher-bit-depth-image-acquisition` (`0840a701…`) | `py-mel-048-higher-bit-depth-image-acquisition` | `be5f6f05…9115d` (content unchanged by the merge) |

The current validator now resolves both files to a single `native-qa-006` tip
equal to the merged file. The affected IDs, `changes: []`, the other
checkpoints, the merged historical records and the validator are unchanged.
Because #341 changes native production code and #352 changes Python, all native,
ABI, gate and documentation qualification is rerun on the R2 commit. Results are
kept in separate `/tmp/native-qa-006/r2*` logs and posted to the PR.

R2 qualified `f66c7585` against base `0b90cc0f`; the ledger is
[PR #351 comment 7859762647](https://github.com/zackboll/ams-gra-mel-bridge/pull/351#issuecomment-7859762647).

### R3: integration with #354 and #355

`origin/main` then advanced to `7fcc8e226df5a2bc36f1b2cc8df1349a2813f51d`:

- **#354 (IRMEL-ADA-055):** completeness audit. Documentation and a coverage
  record only.
- **#355 (PY-MEL-049):** Python float32 image acquisition. Changes the Python
  implementation, tests and documentation.

Neither changes `native/`, `ada/`, `rust/`, `scripts/` or the `Makefile`. The
ordinary merge had no conflicts and no file changed on both sides.

**Evidence reconciliation.** `py-mel-049-float32-image-acquisition` joins
`py-mel-048-higher-bit-depth-image-acquisition` for the whole-file
`native/tests/mock_provider.cpp` checkpoint with digest `0840a701…`. That made
`native-qa-006` a second live tip, which the validator rejects. Only this task's
predecessor for that file was changed, to `py-mel-049-float32-image-acquisition`.
The merged-file digest is recomputed and unchanged at `be5f6f05…9115d`, because
the merge does not alter the file. The `native/CMakeLists.txt` checkpoint
(`native-qa-005` → `6f742ba3…`) is still the single tip.

Native, Ada, Rust and build inputs are byte-identical to R2, so the R2 native
compiler, sanitizer and ABI results still apply. The gates affected by the new
Python, documentation and coverage inputs are rerun on R3, and the PR records
which results were reused and which were refreshed.

## Gate results

Run on integration commit `93cb05d4`, sequentially in one worktree, with no
gate sharing a build directory concurrently. Logs are retained in
`/tmp/native-qa-006/gates/`. The earlier run on `73e77dc5` is kept in
`/tmp/native-qa-006/gates-int1-245ee83e/`; its results are listed below.
The test counts differ between the runs because #349 added tests.

| Gate | Result on `93cb05d4` |
|---|---|
| `make test-policy` | rc 0 |
| `make check-mel-api-coverage` | rc 0 |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | rc 0; regressions, denominator, exclusion, unverified-promotion, qualification and limitation changes all 0 |
| `make check-ada-docs-changed` | rc 0; 0 public declarations inspected |
| `make check` | rc 0: build-tree isolation 22/22; native **1470/1470**; Ada suite including `PASS: Ada IR Track metadata contract for all four inbound kinds`; final newlines; `git diff --check` |
| `make test-rust` | rc 0: native 1470/1470; Rust 1176 passed, 0 failed, 19 ignored across 66 test binaries |
| `make test-python` | **rc 2: 1437/1438**. The one failure is `test_ir_stacked_foundation.StackedIsolatedTests.test_stacked_keepalive_throw` (`AssertionError: -6 != 0`). All Track metadata tests passed, including `test_every_hot_region_type_is_converted` and the raw-view `kind = 4` rejection |

### StackedImage `stacked-keepalive-throw` baseline comparison

The isolated child process aborts with SIGABRT (return code -6) and produces
no stdout or stderr. This task changes no StackedImage code; its only Python
change is `python/tests/test_ir_track_metadata.py`. To compare with the
baseline, the single test was repeated 30 times in isolation on each tree,
with the same command and environment
(`python3 -W error -m unittest test_ir_stacked_foundation.StackedIsolatedTests.test_stacked_keepalive_throw`):

| Tree | Passed | Failed | Failure signature | Log |
|---|---|---|---|---|
| Unchanged main `6bbbfe03` (fresh Debug test build) | 28 | 2 | `AssertionError: -6 != 0 : stacked-keepalive-throw`, empty child output | `/tmp/native-qa-006/stacked-keepalive.main3.log` |
| Candidate `93cb05d4` (gate build tree) | 27 | 3 | identical | `/tmp/native-qa-006/stacked-keepalive.cand.log` |

The failure reproduces on unchanged main with the identical signature, at a
comparable rate. It is the known intermittent Python Stacked subprocess
failure, outside this task's scope. It was not suppressed, retried away or
excluded, and the failed gate log is kept.

### Earlier gate run on `73e77dc5`

| Gate | Result |
|---|---|
| `make test-policy` | rc 0 |
| `make check-mel-api-coverage` | rc 0 |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | rc 0; all 56 rows `+0`; regressions, denominator, exclusion, unverified-promotion, qualification and limitation changes all 0 |
| `make check-ada-docs-changed` | rc 0; 0 public declarations inspected (test-only Ada changes) |
| `make check` | rc 0: build-tree isolation 22/22; native **1461/1461**; Ada format clean; Ada suite including `PASS: Ada IR Track metadata contract for all four inbound kinds`; final newlines; `git diff --check` |
| `make test-rust` | rc 0: native 1461/1461; Rust 1176 passed, 0 failed, 19 ignored across 66 test binaries |
| `make test-python` | rc 0: **1437 tests OK**, including `test_every_hot_region_type_is_converted` and the raw-view `kind = 4` rejection |
| `make format-ada` / `make check-ada-format` | rc 0 / rc 0 (implementation commit; no Ada source changed by the merge) |

The intermittent Python CameraProtect and Stacked subprocess failures did
**not** occur in that earlier run. No failure was suppressed or discarded.

The pinned documentation build and its separate verification run on the
final delivered commit. Their results are recorded in the PR, because
recording them here would change the commit being verified.

## Remaining unrelated baseline exceptions

- RF ProductRx guard-page cases (F5) under ASan and the NATIVE-QA-004 TSan
  backlog: outside this selection and not addressed.
- Python CameraProtect/Stacked subprocess intermittency: separate corrective
  work. `stacked-keepalive-throw` failed once in the `93cb05d4` gate run, and
  failed 3/30 on the candidate and 2/30 on unchanged main `6bbbfe03`, each
  time with the identical SIGABRT signature (see the baseline comparison
  above). CameraProtect was not observed failing.
- #341 (NATIVE-QA-005) remains open and touches none of these files.

## Limitations

- Mock-provider qualification only. No hardware, real provider or Squall.
- The sanitizer campaign covers the 346-test Track/common Channel/metadata
  selection, not the complete native suite under sanitizers. The complete
  suite ran without sanitizers in `make check`.
- The production `> MASK` branch is no longer exercised by any native
  fixture, because only undefined behavior can reach it. It stays unchanged
  as defense against a non-conforming provider. The Python and Ada converters'
  equivalent checks on the `uint32_t` ABI field remain tested (Python
  raw-view test).
- Hosted CI status is reported in the PR, not here.
