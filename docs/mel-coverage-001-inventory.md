# MEL-COVERAGE-001 — Multi-language consumer inventory

**Disposition:** coverage infrastructure and audit; independent technical review
required. No feature implementation, certification or provider/hardware claim.

## Scope and reconciliation

Starting `origin/main` was `d8878734286b45265e714c5b98f4399f3feb1256`,
tree `a014bb3ab0c6f2f9819c137c04c29a29c35d2e08`. Work was isolated on
`feature/mel-coverage-001`. The first implementation was
`b9c4fbe6f1b552bd2441c30449a420d59b0fbca8` (tree
`d3d050507eff47bb317d50db846e7a3ccc05ceb7`). The following **merged**
changes were reconciled rather than crediting open PRs:

* #318, `06d44bcbbd3e12433dc84d55fb592bef8220725c`, tree
  `058a0cc7ecff843587101f43db5206018595370f`: [Python TrackTask](py-mel-041-scheduling-track.md),
  including validation of all 255 stored entries. Python IR 55 → 56 operations,
  90 → 93 representations. Qualified mapping `400e4f8da18e452f752909f4f6c315280dade7a0`,
  tree `73f63f5481a277483f71e1a78672f7b6b07fb2af`.
* #317, `eade866aaf90fadd47d5c6ee6db118eda83b7fe8`, tree
  `a5b774e7eb45af0f92e846afdba14bac8c3265cc`: [Rust Instrumentation Disable](rust-ir-041-instrumentation-disable.md)
  adds qualification on the weak view, not a unique operation. Rust inherited
  IR 41 → 42. The same merge splits seven native test scenarios. It does not
  change the production implementation. Instrumentation communications metadata
  and both buffer operations remain unverified in Rust.

[Generated counts](https://github.com/zackboll/ams-gra-mel-bridge/blob/02e4107fba0fd8c401c13865c2b2612c432aac86/docs/coverage/summary.md) · [method](coverage/methodology.md) ·
[parity](https://github.com/zackboll/ams-gra-mel-bridge/blob/02e4107fba0fd8c401c13865c2b2612c432aac86/docs/coverage/parity.md) · [backlog](https://github.com/zackboll/ams-gra-mel-bridge/blob/02e4107fba0fd8c401c13865c2b2612c432aac86/docs/coverage/backlog.md).
The IR/Ada archive and structured authority remain byte-identical. The original
IR schema's operation taxonomy is extended to RF. No implicit fetching or
additional native build inputs. Verified repository commit/tree pairs:

| Source | Commit | Tree | Headers (vendored) |
|---|---|---|---:|
| Common | `f6908437d8fd2f7fb69896f9eb9cfd272d10c439` | `f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f` | 29 (28) |
| IR | `8d9224519f12b44e0b28815755c56a32a28d24a0` | `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec` | 98 (89) |
| RF | `762ce84c5555dd0f3ea66f36b321fecf8839b89f` | `f5b9d4a8601cae5639785bad7d3d2f1f8b3d9ae8` | 105 (57) |

## Boundaries

* Common has 68 definitions minus two reviewed infrastructure types; all eight
  virtual helpers are provider-only. Rust calibration values and Directional
  are unverified. Common BIT_Command is not the IR or RF command.
* IR has 140 operations minus 56 exclusions. The 56 derived exposures are a
  separate set. Host Mono8 does not establish other formats. Python/Rust
  Frame is not full FrameHeader; stack acquisition, generic buffers, and
  TempPoint's inaccessible optional error remain gaps. Typed Config credit is
  partial only; see the methodology for the evidence behind that distinction.
* RF has 282 operations minus 56 provider entries, not six operations inferred
  from factory families. Direct pointer factories, registry calls, static factory
  declarations and VADB loader remain distinct. Only Data, Admin and C2 dynamic
  creation have native paths. Inherited shutdown is not globally complete.
  The VA/Job ownership graph, immutable snapshots and callbacks are limited to
  their reviewed profiles; completion or observer close never implies cancellation
  or callback quiescence. ProductRx copies selected host formats only. No generic
  device address access, full metadata, arbitrary `std::any` schema, endpoint
  interoperability or execution is inferred. UCI, EndpointFail and
  VirtualApertureFailReason are forwards without definitions at this pin.
* All unique operation entries have a state. Unverified value counts in
  Common/IR/RF order: native and Ada each 0/0/57, Rust 8/31/107, Python 0/9/111.
  Additionally 22 auxiliary constants and three unresolved forwards per layer
  receive no credit. The audit does not assert all these paths are absent.
  Existing QA findings in #317/#318 are not resolved by measuring APIs.

## Qualification ledger

The delivery PR records the final commit/tree (the ledger cannot contain its own
Git identity). Commands run from this worktree, with logs under `/tmp/mel001-*`.

* Verified `git log -1 --format='%H %T'` and `git ls-tree -r` at the three
  upstream pins. Ran `python3 scripts/rf_catalog.py` on the pinned RF checkout;
  compared regenerated declarations, object hashes and vendor bytes offline.
  A separate exploratory all-header compiler probe lacked the full Boost
  development includes. The lexical audit requires no such compile or substitute
  headers. This is not a successful all-header C++ compilation claim.
* `make generate-mel-api-coverage`, `make test-mel-api-coverage` and the
  `make check-mel-api-coverage` prerequisite of `make test-policy`: deterministic
  regeneration, 100 legacy controls and 18 new controls. The independent test
  recounts all 119 report groups and a second reconciliation selected catalog
  IDs directly against the ledger, without averaging rates.
* `make check` on initial implementation inputs: passed after correcting new
  script final newlines; 1,350 native registrations, 13 production shutdown
  cases, build-tree isolation, reviewed IR gate, Ada formatting, smoke and public
  examples. Existing external GPR no-C-sources warning. `make test-rust test-python`:
  1,094 Rust passed, 18 ignored; 1,240 Python passed. No feature changes to these
  production paths. After #318 `make test-python` passed 1,258 tests; production
  `AMS_MEL_NATIVE_LIB="$PWD/native/build/lib/libams_mel_c.so.0" python3 scripts/qualify_python_reference.py`
  qualified 273 exports, 249 methods and 41 properties. `make test-policy`
  passed 460 tests including both coverage gates and documentation policy.
* `python3 scripts/check_doc_source_integrity.py` passed 825 vendor files and
  eight workflows; `make check-ada-docs-changed` passed, no changed public Ada.
  Cargo workspace check, Clippy (all targets, `-D warnings`) and fmt check passed.
* Documentation preflights rejected untracked input and an outdated local enhancer.
  Installed the pinned wheel via `sh docs/tools/install_enhancer.sh .doc-tools/mel001-enhancer`.
  Using pinned `alr -n -s "$PWD/.doc-tools/settings" -C docs/toolchain exec`
  from the repository root, ran `docs/tools/docs_ci.py build` and `verify`
  (`--gnatdoc-prefix` GNATdoc 26.0.0, fresh `--directory`, `--manifest-sha` on
  verify) under that interpreter. Initial and #318 builds and verification passed,
  including Rustdoc 1.98.1 and Python reference. Local only, not deployable.
* ABI: a stale local build was discarded as comparison evidence. Exported the
  starting `native` tree with `git archive`, ran `sh native/scripts/build.sh`
  independently and compared sorted `nm -D --defined-only` names with version
  suffixes to the worktree production facade and baseline export map. Identical
  365 `AMS_MEL_0.1` exports (SHA-256 of sorted versioned list
  `ba7c2173cc9b507ae9b436801cfe5c8109110a439dcf557b29d7919df3c2248f`),
  SONAME `libams_mel_c.so.0` via `readelf -d`. No feature ABI delta.
* After #317, on the production and test inputs of `d40196ce72230180be9ebdf66b33be50b874d5ca`
  (tree `0ddfe65e3447e69371b7c9f2151ead574127720c`), `make test-rust` passed
  all 1,357 native tests and 1,104 Rust tests, 18 ignored. After updating the
  Instrumentation evidence, `make test-mel-api-coverage` passed 18/18, including
  the independent recount. Two `make generate-mel-api-coverage` runs yielded
  identical SHA-256s for all five outputs and the embedded guide. The final
  dashboard JSON SHA-256 is `734178f2092289155ce3b65436b4cd96742aebf14dd9ff9c3fe33fc24c952b4a`.
