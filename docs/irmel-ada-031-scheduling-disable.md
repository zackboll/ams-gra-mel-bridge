# IRMEL-ADA-031 — Safe Ada Scheduling standalone Disable

## Baseline and scope

Fetched `origin/main` at `f15c87dbf139d5827d5fb6083a8c8c57cf9e6012` (tree
`4bda11208c7c5ff94f79da68a74d1b5b3bf48ae4`). GitHub confirmed that this is
the merge of PR #268 and matches the planning baseline. All five Scheduling
commands and six Scheduling-specific metadata registrations are present. The
open Scheduling PR #269 changes Rust only; open PRs #270 and #271 and the
remote Scheduling/Disable branches showed no overlapping lifecycle work.

Use `AMS.MEL.IR.Channel.Disable` with `Scheduling.As_Channel`. No typed
Disable, new ABI symbol/record, request engine, provider abstraction, or vendor
modification is needed. The view remains weak. This does not implement inherited
ChannelCommsTestRep metadata or application buffer registration/unregistration
for Scheduling, and does not change Instrumentation, Track or acquisition Image
standalone Disable eligibility.

## Lifecycle and ownership

- Attached (never enabled or already disabled) is a successful no-op. Enabled
  Disable calls the pinned `Channel::disable()` through IRMEL-ADA-019's
  `disable_attached`, without detach. Success publishes Attached and permits a
  new explicit Enable. An actual Return, even an unknown value, is preserved;
  `UINT32_MAX` means no Return was obtained. Provider exceptions cannot cross C.
- Enable and Disable claim their transient state and retain the channel and
  graph before invoking provider code without the family lock. Incompatible
  reentry refuses rather than waiting. Close is terminal and wins publication.
  Serialize operations on a shared public owner against its Close; distinct
  weak views do not require serialization with one another.
- An Enable attempt owes one Disable, including failed Enable. Standalone
  Disable consumes the obligation even on refusal or exception. Failure rejects
  new work, is not retried, and remains reportable by Close and final deferred
  cleanup even if detach succeeds. Only an uncertain synchronous detach keeps
  the owner for Close retry. An uncertain deferred detach retains the graph
  without a public owner. Finalization is non-raising.
- Close first closes admission, then stops/wakes all six streams, then either
  cleans up itself or hands cleanup to the last outstanding claim. Teardown
  cannot overtake stop publication or an admitted lifecycle call. Pending
  futures and existing callback drains retain their prior contracts. Disable
  itself does not stop, clear, reset or re-register streams, make a callback
  quiescence promise, or synthesize/cancel a request or event. Attached still
  admits common KeepAlive and CommsTest; all five typed commands require Enabled.

## Coverage and qualification boundary

Scheduling inherited `Channel::disable()` goes `partial → safe_ada`. Unique
`Channel::disable()` remains `partial` (Instrumentation and Track), unique
safe Ada operations remain **66**, and Scheduling remains `partial` overall
with **11/11** Scheduling-specific operations implemented. The reviewed
mapping and generated report are updated without changing the upstream catalog.
Qualification uses mock providers only; neither real providers nor hardware
were exercised. Successful bridge return is not evidence of physical execution,
provider callback quiescence, or guaranteed success on a subsequent Enable.

## Local qualification record

Native, Ada and Rust validation used the repository's separate production and
contract-test trees; the compiler matrix, sanitizer build, documentation build,
and baseline and feature Release ABI measurements each used isolated output.
The final implementation candidate is `e7cdf3e52af6aaa886cdd21904f01b4176ea8bca`,
tree `5db9ead3d80389d3cb6e38681ab54e63f07c75aa`. Results are mock-provider only.

- GCC 14.2 and Clang 19.1, each Debug and Release: **1,064/1,064** native
  tests per build. Each build also ran 21 focused Scheduling Disable cases
  25 times (`ctest --repeat until-fail:25`), **2,100** additional executions.
- Strict C11 and C++20 (`-pedantic-errors -Wall -Wextra -Werror`): both
  compilers passed the C layout/Disable checks and the C++ ABI header and
  Scheduling source/header probes.
- Clang ASan/UBSan, with leak detection enabled: **165/165** focused tests
  and **525** repeated lifecycle and ownership executions passed.
- Release production `nm -D --defined-only` compared sorted symbol types,
  names and versions against the pinned base above: **362 → 362** exact
  versioned exports, no additions or removals, `libams_mel_c.so.0` SONAME
  unchanged. The normalized inventory SHA-256 on both sides is
  `f0c2a5bb6b308eeeeab4ce4dd524a1eb95b617c0450e8eb86a2f078ac760955f`.
  The C header differs only in comments; the export map is unchanged.
- `make check-ir-api-coverage`: **92 controls passed**. `make
  check-ada-docs-changed`: five declarations, zero annotation gaps.
  Source integrity verified all 825 vendor files. `git diff --check`, final
  newline checks, and the hosted-compatible `cargo fmt --manifest-path
  rust/Cargo.toml --all -- --check` passed.
- Isolated `cargo test --manifest-path rust/Cargo.toml --workspace` against
  the final GCC Debug build: **762 passed, 16 ignored**. Workspace all-target
  `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets --
  -D warnings` passed against that build.
- `make test-native` on `aa7a2451e17f01280fa990ae3b7204639acb81ac`
  (tree `934e4cb0b3e6c2e3dfb8e2972575418c17f7e41f`) passed **1,064/1,064**;
  the full matrix above independently reran the final native source.
- `make test-python`: **929 passed**, including ABI inventory, using native
  and Python sources from `a122c5cd1a40aa3429645ac62d05c66641ee07e2`
  (tree `27a68a3a27b36d667756c3914a416b5dc53d42c6`). Pinned current-Git
  GNATdoc publication also passed on that exact tree; the updated Disable
  annotations were verified in the rendered API. GNATdoc reported 123
  informational warnings overall; no zero-warning claim is made.
- `make check`, `make test-ada`, `alr -n -C ada build`, and
  `alr -n -C ada/tests run` passed on `e7cdf3e`, with the pinned GNAT
  16.1.0/GPRbuild 26.0.1 toolchain. Both build-isolation directions and
  the public Ada Disable suite passed. The standalone `make test-rust`
  rerun passed on the same source, including its native prerequisite.
- `make format-ada` and `make check-ada-format` passed after the Ada
  test-constant correction, on the Ada source recorded in `0b96249` below;
  that Ada source is unchanged in `e7cdf3e` and the reconciliation.

### Initial failures (not counted as passes)

- The clean baseline lacked final newlines in eight documentation files
  (including one workflow). Preparatory commit
  `bc4b6148d9a4a8ef44d791bde9442a23f8e73aad` changes only those EOF bytes;
  it does not alter the checker or workflow behavior. The overlapping EOF
  subset of PR #272 was still open when the fix was prepared; the upstream
  merge later supplied identical EOF bytes and the separate CI policy change.
- Development caught a C fixture type typo and assertions expecting a
  CommsTest metadata marker for Scheduling, which does not support that
  inherited callback. The corrected tests observe actual Scheduling provider
  entry/exit and leave the other profiles' callback assertions intact.
- The initial sanitizer link lacked a C++ UBSan runtime for the C executables.
  The shared Clang runtime fixed linking. The next selection also lacked two
  layout targets and detected a pre-existing mismatched TaskExecuting mock
  hook type. The hook now uses its exact C record type, and the final run
  builds both layout targets with no sanitizer suppressions.
- The first pinned GNATdoc run found an unpinned workspace enhancer; the
  isolated, hash-verified 0.1.8 wheel resolved it. Ada's initial
  warnings-as-errors run at `aa7a245` required six test objects to be
  `constant`. Rust's initial run at `0b9624902eaaa0583a906f80ade74a9ac7732d2f`
  (tree `1bb7f6836401d357fbb140c9797145bdf529967d`) detected changes to two
  existing Enable diagnostics. The original messages were restored without
  changing the Rust assertions or the new lifecycle contract.

### Main reconciliation and review gates

Main advanced through #272 (qualification), #269 (Rust-only Scheduling
TrackTask binding), and #270 (Python-only Track binding) to
`5f224d1c932fd0ec67f335a79586cba238152a8d`. The conflict-free reconciliation
keeps native, vendor and Ada sources byte-identical to `e7cdf3e`.

- Rust format, workspace tests (**789 passed, 16 ignored**) and all-target
  Clippy, and source integrity/final newline and Bootstrap policy checks
  (**76 controls**) passed on `5452d2feb693e117b8c0ca22e62f46fa8b710c8c`,
  tree `02a674898f29b70e2fa3fcbbb93a060d3fd73259`.
- The combined Python suite (**955 passed**) and compileall passed on
  `7c8de4c2b439e502659610a9b916ad5ea376f04e`, tree
  `5b1006f749eeeb0f31559696a727112231466cd0`, using the qualified GCC Debug
  native build. Rust sources are unchanged between the two reconciliations.

Local disposition: **READY_FOR_INDEPENDENT_REVIEW**. This is not a merge
recommendation or a hosted result. Hosted CI for the delivered head and an
independent technical reviewer remain separate gates on PR #273. Auto-merge
is off. An independent review is requested in the PR; GitHub listed only the
author as assignable, so no formal reviewer was assigned.
