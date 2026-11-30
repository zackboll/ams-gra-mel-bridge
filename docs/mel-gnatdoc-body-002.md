# MEL-GNATDOC-BODY-002 — Ada specification and implementation browsing

**Proposed publication only. Do not merge until a maintainer explicitly approves
the complete implementation-source scope below and an independent reviewer
qualifies the final PR head.** No feature-branch deployment is authorized.

## Visibility assessment

Reviewed `main`: `f15c87dbf139d5827d5fb6083a8c8c57cf9e6012`, tree
`4bda11208c7c5ff94f79da68a74d1b5b3bf48ae4`. This incorporates PR #268;
PR #267 (`af80237c9e6fa5eeca40687e8c579de89dbb9c4b`) and PR #261
(`1a4d50ea99b6cbcbb344ca02beefce89ebc163cd`) remain ancestors.
The immutable export has 46 public specifications and 43 eligible bodies
(705,435 bytes; 16,778 physical lines). Three public packages are bodyless:
`AMS`, `AMS.MEL.IR.Line_Of_Sight_Quaternion`, and `AMS.MEL.IR.NUC`. Eleven
private specifications and ten bodies belonging to private units are excluded.

The [complete reviewed inventory](mel-gnatdoc-body-002-inventory.json) records
every eligible path, package, SHA-256, byte and line count. It is review
evidence, **not an allowlist**. Review used the complete immutable files,
including private helpers, all comments and literals, package dependencies,
and Git introduction history. The bodies contain bridge ownership and FFI
code, value conversion, validation and cleanup, request/receive handling and
representation checks. Credential, key, URL, long encoded value and marking
checks found no apparent embedded credentials or confidentiality/proprietary
markings. Configuration labels, UCI keys/identifiers, provider paths and
diagnostics are caller-supplied or descriptive, not embedded access material.
No generated bodies, vendored implementation, or source outside `ada/src`
was identified. References to upstream MEL concepts and C ABI representations
are not evidence that vendor/provider implementation code was copied.
Since the initial BODY-002 review, PR #268 changed only one eligible body,
`AMS.MEL.IR.Scheduling.Metadata`. The reviewed delta adds report registration,
conversion, counters and cleanup. The changed Scan Conversion body still
belongs to a private unit and is excluded.
The subsequent PR #272 merge (`e13782c562051b8a3f2c32a6bb3cc1cf63cad398`)
changes the repository newline policy, not the reviewed Ada source bytes.

The root and Ada licenses are byte-identical Apache-2.0 texts (SHA-256
`8173d5c29b4f956d532781d2b86e4e30f83e6b7878dce18c919451d6ba707c90`). The complete
site carries the exact license as `ada-source-license.txt`; source comments
and any notices are preserved as source text. No separate applicable NOTICE or
third-party body notice was identified. The native vendor notices and enhancer
adapted-source notices remain separate and unchanged. This is an engineering
assessment of tracked bytes and provenance, not independent legal clearance or
proof of the absence of disguised secrets, undocumented provenance, or
applicable distribution restrictions. The maintainer must confirm redistribution
authority, including any restrictions not visible in Git. Repository visibility
alone does not establish that authority. If any eligible body is not cleared,
do not merge or omit it from the generated ledger to simulate an allowlist.
Reassess the complete eligible inventory if Ada source changes before merge.

## Production contract

The tracked `[source_view]` selects schema `2`, mode
`public-specifications-and-bodies`, and `docs/gnatdoc-body-native.json` with a
zero digest. No output metadata or CLI override selects the mode. Only a
disposable export binds the pristine native HTML/CSS and complete eligible
specification/body identities to a real evidence digest. The release is
official [enhancer v0.1.8](https://github.com/zackboll/ada-gnatdoc-enhancer/releases/tag/v0.1.8):
commit `1245720eb962f8a68a74dae13ab15ce370ef74f5`, tree
`c86e6c015251ce01ab51180b157f81ac98a59df6`, wheel SHA-256
`baa45c742383d4057444ba7562bce2a8af1c6ab36ac4523d13305daa8ea1393b`,
installed package fingerprint
`4c523e698ae9f839f889d5bd7eee3468f54670884c7d0c62a822c6730ba4039a`.

The independent auditor reuses BODY-001's inventory, lexical profiles,
compile-only GNAT 16.1.0 unit and defining-token cross-references, exact
source-page serialization, and native HTML restoration. It checks every
source byte, token, line anchor, omission, correspondence link, and output
manifest field. Search, resize, navigation, authored HTML, API Map, language
assembly and active-content policies remain separate checks. Deploy and live
verification reacquire GNATdoc 26.0.0 native bytes from the exact Git revision
and do not accept uploaded `.ali` evidence. Neither GNAT cross-reference
generation nor GNATdoc requires native linking or a provider. The live check
compares each entity to the qualified artifact; it cannot enumerate arbitrary
unlinked URLs on a static server with no directory inventory endpoint.

Only a successful push to `refs/heads/main` can create a deployable transfer
bundle. Deploy and live verify its exact same-run artifact ID, bundle and
manifest digests, source/tree, event, run and attempt. PR and manual builds
verify complete output locally on the runner; qualification uploads name
individual JSON evidence only, with no archives, source HTML, ALI files,
compiler logs, browser traces or screenshots. Local `make docs` retains a
non-deployable working site, not a transfer archive.

## Navigation and rollback

Use **View specification** from a native declaration. Eligible package pages
also expose **View body** at the package-body opening. Ordinary supported
operations get a direct **View body** at the verified overload-specific line;
source pages link back to the corresponding specification and offer reciprocal
operation links. Line URLs are addressable within the published revision;
edits can move physical lines in later revisions. Expression completions,
renamings, ambiguous or unsupported profiles and non-callable declarations do
not acquire operation-body links. Their text can still appear in the complete
eligible body.

The qualification report records the current direct-link counts and omission
breakdown; unchanged source-wide counts are not an acceptance threshold.
For this source inventory it measured 403 direct destinations in 1,108 public
callables, including 83 overload destinations. The 705 omissions are 601
implementation expressions, 93 unsupported or unresolved specification
profiles, 8 unsupported or nonconformant body profiles, 2 ambiguous body
candidates and 1 specification renaming.

To roll back, restore `[source_view]` to `schema_version = 1`,
`mode = "public-specifications"`, `native_manifest = "docs/gnatdoc-source-native.json"`,
and keep the 64-zero digest. Removing the table disables source browsing.
Rebuild from the exact rollback commit; neither control contains implementation
pages or **View body** links. The previous official v0.1.7 wheel is used only
with disabled and schema-1 controls, never schema 2.

## Qualification

`documentation-body.yml` runs the non-deploying three-mode check. It builds all
three modes from one pristine acquisition per export, repeats the complete
build from a second export, checks idempotence, compares the independently
qualified schema-2 bytes with the production build, applies mutation controls,
and runs Chromium and loopback HTTP acceptance. `documentation-source.yml`
retains the previous-release checks and independent schema-1 controls. See the
PR for exact-head terminal results; [BODY-001](mel-gnatdoc-body-001.md) is the
historical research record, not the production release decision.
