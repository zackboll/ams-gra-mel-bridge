# PY-MEL-054 — Python IR imaging enum representation audit

## Inputs and boundary

- R4 integrated `origin/main`: `3112ba704a4cc6e77c2be2fe1d8de6a4269ce487`
  (tree `96b047face6e51bb2779d105064eea8ccf778e25`). The normal merge preserves
  #410's native worker retirement and shutdown changes, alongside #388 and
  #408. #410 did not change any source cited by the audit, so all declaration
  and regression checkpoints, their predecessors, and affected IDs are unchanged.
- R3 integrated `origin/main`: `6ef77a44787da725cfeb0bef22cac6cef5d9fa86`
  (tree `f6f7c2e6459498c21836de87e0c2c8713f76181a`). This includes the
  enum validator and BufferFlag baseline promotion from #388, the dependency
  classifier from #408 (MEL-QUAL-004), and the later #405 and #409 merges.
- R2 used `02fe3406d64c4ca61343482d6bcd02efee45eb1f` (tree
  `13f5b24c940cb83810bba300de54ed2011b949fa`); the initial audit used
  `14b65ea5268e70a56915b97ce7d40ba565278a1e` (tree
  `ad67ab0a93b81964d1a6e72688371b95f98aacb0`).
- Pinned IR MEL: `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
  `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`. The Git blobs of the vendored
  `include/irmel/library/irmel-types/CommonIR_MEL.h` and `BandInfo.h` match
  the pinned IR declaration inventory: `0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`
  and `3c30530680a827040049c7e4a3460d9731957329`, respectively.
- This change adds Python regressions and one task-owned coverage record. It
  changes no production code, exports, acquisition support, ABI declarations,
  validators, or hosted workflows. This audit does not change `BufferFlag`.

## Declaration and path decisions

All six declarations use implicit consecutive ordinals and have no aliases
or one-past-end sentinels. `Reserved13` is a real enumerator with ordinal **2**.
The C ABI uses `uint32_t` for the enum aliases, widening upstream `BandType`
(`uint8_t`) without narrowing the values from capabilities. The canonical
Python classes are exported by `ams_mel.ir`; every same-named compatibility
import from `ams_mel` resolves to the very same class. No class is exported
by `ams_mel.common` or `ams_mel.rf`.

| Upstream declaration | Exact domain and audited consumer paths | Python decision |
|---|---|---|
| `CommonIR_MEL.h:430` `PixelFormat` | `Mono=0`, `RGB=1`, `Bayer=2`; C `AMS_MEL_IR_PIXEL_*`. `ChannelCapability.pixel_format` preserves all three and unknown `uint32` codes, including `UINT32_MAX`. Legacy receive and both snapshot paths accept only Mono in their acquisition profiles. RGB, Bayer and multiband pixel acquisition do not follow from the vocabulary. | **Unverified → unverified** (runtime verified; coverage tooling cannot attest the inherited enum and disallows the actual `_ffi.py` converter). |
| `BandInfo.h:15` `BandType` | `Invalid=0`, `Multiband=1`, `IR_Far=2`, `IR_Near=3`, `IR_Longwave=4`, `IR_Midwave=5`, `IR_Shortwave=6`, `Visible_White=7`, `Visible_Red=8`, `Visible_Green=9`, `Visible_Blue=10`, `UVA=11`, `UVB=12`, `UVC=13`, `UV_Vacuum=14`; C `AMS_MEL_IR_BAND_*`. Capability band conversion preserves all codes, even above `UINT8_MAX`; Image/Health NUC share a converter that accepts all 15 published members (including `Invalid`) and rejects every unpublished code, regardless of capability use. | **Unverified → unverified** (same tooling limits as `PixelFormat`). |
| `CommonIR_MEL.h:442` `ImageFlip` | `None=0`, `Vertical=1`, `Horizontal=2`, `Both=3`; C `AMS_MEL_IR_FLIP_*`. All four codes map to the matching existing `ImageFlip` string-valued member in the legacy frame and in the shared Mono8/versioned snapshot conversion. Unpublished codes fail closed. Bytes and row/column offsets are not flipped, reordered or reinterpreted. | **Unverified → unverified** (runtime verified; coverage tooling requires a direct `IntEnum`, not this string `Enum`). |
| `CommonIR_MEL.h:355` `ImageType` | `Staring=0`, `Scanning=1`, `Reserved13=2`; the actual C `AMS_MEL_IR_IMAGE_{STARING,SCANNING,RESERVED13}` declarations. `SnapshotImageType` carries all three; legacy `ImageType` carries only the two existing string-valued members, and legacy conversion rejects `Reserved13`. Both conversion paths reject unpublished codes. The Image/C2 `CameraCommand` send interfaces remain private raw Python bindings; the C commands accept only Staring/Scanning. | **Unverified → partial**; `Reserved13` is not qualified on legacy receive. |
| `CommonIR_MEL.h:454` `ImageFlag` | `ScanFirst=0`, `ScanLast=1`, `StareSnapshot=2`, `StareRolling=3`; C `AMS_MEL_IR_IMAGE_FLAG_*`. Each snapshot span element maps to one `ImageFlag`, not a mask; order, repeated entries, zero and ordinal three are preserved. Invalid span elements reject the conversion. Legacy `Frame.image_flags` is a separate integer word with bits `1 << ordinal`; the word preserves presence, not order or multiplicity. | **Unverified → complete** for the published individual enum alternatives; no legacy list-fidelity claim. |
| `CommonIR_MEL.h:92` `BadPixelReason` | The entire published domain is `Unknown=0`, C `AMS_MEL_IR_BAD_PIXEL_REASON_UNKNOWN`. Metadata conversion preserves the actual enum member, unmodified row/column, tuple order, duplicates and independent reported size/count. Unpublished codes fail closed in both the native bridge and the Python converter; a rejected borrowed event is closed. | **Unverified → complete**. |

The inherited `_Uint32PreservingEnum` rejects negative and above-`uint32`
inputs rather than masking them. Closed enums reject unpublished ordinal
values; these tests do not strengthen the existing Enum constructors'
numeric equality/coercion semantics or the permissiveness of local dataclass
construction. An already-populated C `uint32_t`/ctypes field cannot represent
a value outside that width, so width violations are tested at Python enum
construction, not assigned to an already-narrowed typed field.

The exact `cabi:` names and Python `export:` / `decl:` owners are in
`docs/coverage/changes/python/ir/py-mel-054-imaging-enum-audit.json`. The
upstream decision IDs and facet IDs identify the exact catalog declarations;
the vendored header checkpoints are bound to those audited blobs (no
look-alike constants from other declarations). All six decisions supersede
`baseline`; shared source units name their own existing predecessor tips.
Do not treat unchanged hashes or an operation that carries an enum as proof
of completeness. A separate infrastructure task could add audited inherited
`IntEnum` support, exact string-enum code-to-member evidence, and recognize
scoped capability conversion in `_ffi.py`. This task does not change those
rules or manufacture evidence to pass them.

### Integrated ABI-test checkpoints

The MEL-QUAL-004 replay identified two stale units after integration. R3
recomputed both from the actual merged sources, not the replay fixture:

| Source unit | Integrated SHA-256 | Affected IDs retained and added |
|---|---|---:|
| `python/tests/abi_probe_ir.c#main` | `1e17994016420e7de0fdc1936aaf34adf81e5488cbf6b0a4212e5be2c45e6a60` | 25 |
| `python/tests/test_abi_ir.py#AbiTests.test_ctypes_declarations_match_compiled_ir_header` | `073e84dc926b1638a69acff67933e47ef19d2e7faa879f398002c6963cb69c3c` | 24 |

Both supersede the live `irmel-ada-069` tip, which descends from the replay's
`irmel-ada-068` tip. They retain the historical image, health, and C2 ABI-test
IDs as well as the six imaging enum IDs. The integrated probe still includes
the inherited image/health selection constants and the new C2 signature and
selection constants. No coverage decision for those inherited IDs changes.
The native declaration checks, upstream headers, and the `BadPixelReason`
receive checkpoint explicitly asserting `BadPixelReason.UNKNOWN` are unchanged.

## Regression and qualification evidence

- `make -j1 generate-mel-api-coverage` on the clean integrated base passed;
  the archived effective ledger had all six Python decisions `unverified`.
- One development test tree: `sh native/scripts/configure-build.sh tests`
  and `cmake --build native/build-tests --parallel 1` passed.
- The C++20 syntax-only probe of the pinned headers against `abi.h` passed
  with `-Wall -Wextra -Wpedantic -Werror` (30 alternative comparisons plus
  underlying types). `git hash-object` confirmed both upstream blobs.
- Focused `python3 -W error -m unittest -v` diagnostics on that tree passed:
  the new `test_ir_imaging_enums` matrix; `test_image_stream.LegacyImageEnumTests`;
  `test_abi_ir.AbiTests.test_ctypes_declarations_match_compiled_ir_header`
  (C11, including all fifteen spectral codes, RGB/Bayer, and carrier types);
  and `test_ir_image_metadata.ImageMetadataBoundaryTests.test_unknown_kind_and_bad_pixel_reason`.
  A 138-test carrier run passed, covering the final legacy tests, discovery,
  snapshot, integer representation, Float32, both NUC families and compiled
  image metadata mocks. The C++ probe and diagnostic logs are retained in
  `/tmp/py-mel-054.Aj28Af`.

| Python representation metric | Integrated baseline | Audit |
|---|---:|---:|
| IR | 14 / 117 (11.97%) | 16 / 117 (13.68%) |
| Pooled Common, IR and RF | 18 / 320 (5.63%) | 20 / 320 (6.25%) |

The audit makes two complete promotions and one partial decision; three rows
remain unverified. No operation or acquisition coverage is claimed by this audit.
No real-provider or hardware qualification is implied.

### Prior passing full qualification (R2)

Candidate `bd57fb44b343dc320609e054779eb8762fcba94b` (tree
`122fae57171ccbc1b4bcad1e8d97ff50065869ab`) passed the full profile on the
R2 base above: whitespace, full policy and history-aware coverage delta,
build-tree isolation, Ada formatting, native/Ada/Python/Rust runtime tests,
and Rust check, Clippy and formatting. All 12 report hashes verified. Its
official IR and pooled Python totals were respectively 13/117 → 15/117 and
17/320 → 19/320, before #388. The run emitted `LOCAL_FULL_QUALIFIED`.
Elapsed time was 2,051.7 s and peak aggregate
cgroup memory was 2,412.7 MiB (2,529,865,728 bytes), with no OOM or kill.
The delivery supervisor exited without pushing because `main` had advanced.
These results remain specific to the R2 commit, tree and base; see
`/tmp/py-mel-054.Aj28Af/qualification` and `/tmp/py-mel-054.Aj28Af/delivery`.

### R3 plan only; no targeted qualification result

On candidate `f81ece431913f3105a1a1040489254fd57f5658f` (tree
`6b0b447dca82b96749bcb4bcccb6c155faedc773`) against the R3 base above,
`make -j1 plan-local-qualification` exited 0 and selected `PROFILE python`
with one policy worker. The referenced C ABI and vendored headers were
unchanged. The admission supervisor exited 2 after `main` advanced while
queued, before it launched the targeted campaign. There is no R3 runtime
result, coverage delta, qualification timing, or `LOCAL_TARGETED_PASS`.
The delivery supervisor did not commit or publish anything. Both supervisors
are stopped with no automatic restart. The logs remain under
`/tmp/py-mel-054.Aj28Af/qualification-r3` and `/tmp/py-mel-054.Aj28Af/delivery-r3`.

### R4 delivery validation

`LOCAL_REPEAT_QUALIFICATION_OMITTED_BY_USER_AUTHORIZATION`

This authorization applies only to PY-MEL-054. No full or targeted local
qualification, runtime suite, policy campaign, or MEL-QUAL-004 benchmark was
repeated for R4. The prior R2 pass does not qualify the R4 tree.

`MEL_BASE=origin/main make -j1 qualify-mel-api-coverage` exited 0 on the clean
R4 merge commit `695f61f8cc6f2ba5ef085cb11966aeb94ec199b1` (tree
`62af66c9ac940b119eeb2411fa93a8d3bac5440a`) against the R4 base above.
This single static pass checked current declaration evidence and the exact-base
delta, and generated the reports without running policy controls or runtime
tests. The report confirms the totals above and exactly six Python IR
representation events: two complete promotions, one partial promotion, and
three limitation-only updates. No unrelated decisions, regressions, denominator
changes, or exclusion changes were reported. Effective ledger SHA-256:
`e487a2234f851617308d8b49a993f1f2aa21c5ac62919e456023bca2444f426f`.
The final delivery commit changes only this note relative to that static check.

The delivery requires independent manual technical review and the unchanged
mandatory hosted checks on the delivered HEAD and its integration: Python
runtime and ABI, strict coverage and historical delta enforcement, MEL and IR
controls, native and downstream qualification, and API documentation. The
hosted integration delta must confirm the coverage totals above before merge.

### Prior failures retained

Candidate `c03b82a16006edc46792248c0c2ef7a1eb8868c5` (tree
`81189b43a533bd6b20bcee92e12c0659028406c4`) planned the full profile, passed
whitespace, and then stopped on the policy final-newline check. The new task
note and `python/tests/test_ir_imaging_enums.py` lacked terminal newlines.
The command exited 2 after 1.5 s (aggregate cgroup peak 68.4 MiB); no strict
coverage, reports, or runtime tests ran in that attempt. The correction adds
the missing newlines and this record; no tests, assertions or gate rules were
altered. Original logs and identities are in
`/tmp/py-mel-054.Aj28Af/qualification-first-failed`.

A separate supervisor setup attempt stopped before any gate because its
temporary directory already existed. Its log is retained under
`/tmp/py-mel-054.Aj28Af/qualification-launcher-failed`.

Candidate `3b04aaeee4cbbffe389dee2c3506d177fe386471` (tree
`1f316d94eb35ed63f069e9d9ea28e7deb409ee62`) passed the file checks but
failed in `test-mel-api-coverage`. The BadPixelReason audit cited the right
regression file, but did not checkpoint a test body that names the enum;
the checked-in scope matcher therefore rejected the claim. The two policy
failures and two errors showed that same underlying cause. The campaign
exited 2 after 538.8 s with a 501.6 MiB aggregate cgroup peak and no OOM;
the exact-base delta, verified reports, and runtime qualification were
not reached. Its logs are retained at
`/tmp/py-mel-054.Aj28Af/qualification-evidence-failed`.

The correction attests the existing metadata receive regression which
checks `BadPixelReason.UNKNOWN` on owned duplicate pixels, alongside the
test that rejects unpublished reasons and checks event cleanup. The
production converter, regressions, coverage policy and qualification tool
are unchanged. The direct source-scope and facet checks passed for all
six decisions, and the newly attested receive test passed against the
existing development build. `make -j1 generate-mel-api-coverage` passed
on refreshed main. The task was reconciled with PRs #394 and #404 already
merged into refreshed main; neither changes these six Python baseline
classifications.
