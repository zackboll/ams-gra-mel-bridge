# DOC-RESIZE-CI-002 — schema-2 baseline toolchain resolution

## Failure and source identity

Main `2d144f02c4fed3ce0520aa92411fb07764b7952a` (PR #276) failed
[resize qualification run 47976718649](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/47976718649/job/147175780085)
in reconstruction, before Chromium. The actual baseline was
`b1275e0d438e36f3d9f7f692e9547ba318444580` (PR #271). The prior main
resize run 46352860293 passed when its baseline still selected schema 1.

The hosted traceback reaches the baseline checkout's `resize_parity.qualify`,
`docs_ci._verify` and `source_epoch.toolchain`, then raises
`FileNotFoundError` for
`.doc-tools/resize-baseline-source/.doc-tools/gnatdoc-26.0.0/bin/gnatdoc`.
The baseline now selects schema 2, which independently regenerates native
documentation during verification. Its implicit ROOT-relative installation
path is wrong: the official tools are installed once in the current workspace.
The build and qualification invocations already pass that installation path
explicitly; the baseline parity invocation did not supply it.

## Correction and boundaries

Set the resize workflow's top-level `GNATDOC_PREFIX` to the absolute
`${{ github.workspace }}/.doc-tools/gnatdoc-26.0.0`, matching the ordinary API
documentation workflow. Both source-local parity verifiers inherit it,
including the baseline subprocess with `GITHUB_ACTIONS=false`. The baseline
still runs its own checked-out scripts and enhancer, with independent native
regeneration and exact source identity checks. No production source, ABI,
source-mode selection, provider behavior, toolchain pin, artifact authority,
workflow trigger, permission, or qualification gate changes.

The fast workflow fixture protects the absolute environment declaration.
The fast verifier fixture exercises the real schema-2 verification path with
an isolated baseline ROOT: no prefix reproduces the missing executable
before generation; a workspace prefix must reach independent regeneration
with the correct path. Toolchain and generation are mocked at the positive
boundary; this is not a substitute for running the actual pinned tools.

## Qualification

The diagnosis was verified against the hosted log and exact main/baseline
source. The changes are prepared via GitHub; this environment has no local
repository checkout, pinned GNATdoc/GPRbuild toolchain or Chromium campaign
available. The full repository tests and real schema-2 to schema-2 resize
campaign have not been executed here.

Required before merge: pass the PR's ordinary Bootstrap and API Docs checks
(including `make test-docs-ci`), and manually dispatch the non-deploying
Documentation resize qualification workflow on the exact PR head with the
schema-2 main commit `2d144f02c4fed3ce0520aa92411fb07764b7952a` as its
strict ancestor baseline (or reconcile to the actual reviewed main if it
advances). Confirm the two source-local parity controls, repeated publication,
tampering and source-change regressions, and Chromium sidebar/search tests.
A pending workflow or a mocked path-selection test is not complete
qualification.
