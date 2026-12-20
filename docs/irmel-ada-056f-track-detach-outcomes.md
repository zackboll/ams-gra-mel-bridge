# IRMEL-ADA-056F — Typed Track detach outcomes

`AMS.MEL.IR.Track.Close_With_Result` observes the same physical teardown as
legacy `Close`. It reuses the [shared detach result and observation contract](irmel-ada-056-detach-outcomes.md).
The result separates owner disposition, detach attempt, aggregate cleanup,
and Disable failure. A provider Return preserves all 32 unsigned bits. An
exception does not have a Return. A Buffer guard reports rejection without
changing admission; an absent owner reports no attempt.

## Track lifecycle

The adapter uses the original attached Track channel and Control, including
after parent-first Session Close. An immediate detach refusal or exception
leaves the Track owner available for explicit Close retry. Unlike Scheduling,
Track retains the outstanding Close Disable obligation until successful
detach. A retry therefore repeats an owed Close Disable; any observed Close
Disable failure remains sticky across a detach retry. Standalone Disable
consumes its obligation before calling the provider and is not replayed, even
if it failed. Successful detach can consume the owner while aggregate cleanup
reports Disable failure. Legacy Close status, diagnostics and Ada finalization
still use the same path.

Logical Close stops the Track and inherited CommsTest receivers and awaits
admitted Track payload copies before permitting deferred detach. Queued
metadata remains available. TrackDataUpdate, SystemTrackDataResponse,
inherited KeepAlive and CommsTest, and temporary lifecycle calls share the
existing Track claim counter. The last admitted claim may finish this Close
attempt. Metadata delivery does not retire a request claim. Teardown still
disables when owed, detaches, releases the provider channel references, and
drains admitted callbacks. The observation can report progress before that
drain completes; it does not certify any provider-owned callback frame.

An observation owns only synchronization and result data. It neither retains
provider resources nor cancels, retries, or takes over teardown. A deferred
refusal or exception leaves the original orphan graph intentionally retained;
lost claim bookkeeping reports Uncertain and preserves the existing safety
retention. A later cleanup error does not overwrite a known Return or
exception. Polling after disposal reports Unavailable, and earlier snapshots
remain readable after owner consumption and provider unload.

## ABI and coverage scope

The only new export is `ams_mel_ir_track_close_with_result_v1@@AMS_MEL_0.1`.
Ada imports the existing result and observation layouts privately. Python
ctypes and Rust sys mirror the prototype only; neither gains a safe API.
Neither the existing ABI nor the SONAME changes.

The [task record](coverage/changes/ada/ir/irmel-ada-056f.json) advances the
native and Ada `Control::detachChannel` limitations from IRMEL-ADA-056E.
Both remain partial and mock-qualified: ordinary Image still exposes only
aggregate Close results. Existing denominator, qualification, and unrelated
operation, representation, and inherited-exposure decisions are unchanged.
No real-provider or hardware behavior, unload guarantee, or provider-wide
callback quiescence is established by these tests.

## Qualification

The implementation and qualification use a separate Git worktree and isolated
native build directories. The exact comparison base is merged PR #367,
`22126177e2bf171f08bd7838a99f3a94d87a618a`.

- Matched GNU Release builds with `AMS_MEL_BUILD_TESTS=OFF`, compared by
  `nm -D --defined-only` and `readelf -V -d`: **394 → 395** versioned exports,
  exactly the Track symbol above, no removals, unchanged version definitions
  and unchanged `libams_mel_c.so.0` SONAME. The shared C11 probe and GNAT
  `-gnatR3` agree on 20 bytes, alignment 4 and offsets 0/4/8/12/16.
- Python `python3 -W error -m unittest discover -s python/tests -p
  'test_abi_ir.py' -v` passed **43/43** against the production snapshot.
  Rust `cargo test --locked --offline --manifest-path rust/Cargo.toml -p
  ams-mel-sys --tests` passed **72/72** against the same production snapshot;
  `cargo fmt --all --check` passed. The first Rust ABI run caught the old
  hard-coded 394-export assertion. The test and the offline declaration
  inventory control were updated to the independently measured count.
- Clang 19 ASan with leak detection, ASan+UBSan with leak detection, and TSan
  each passed **20/20** on `ctest --output-on-failure -R
  '^ir_(track_detach_result_|detach_result_layout)'` in separate Debug trees.
  Initial ASan and TSan builds rejected a missing final newline in the new
  C test; the source was fixed. The first combined build used a comma in
  the build directory, which GNU ld rejected while reading the version
  script. The next link lacked the C++ UBSan vptr runtime in the C driver;
  using `-shared-libasan` for the executable and DSO link and adding Clang's
  `lib/linux` runtime directory to `LD_LIBRARY_PATH` resolved it. The
  intermediate run with an incorrect runtime path failed to start its
  executables. No sanitizer checking or leak detection was disabled.
- Against the tests-disabled Release facade, four existing shutdown cases
  (`pending`, `retained-detach`, `retirement`, `workers`) and four Track cases
  (`deferred-refusal`, `update`, `response-discard`, `enable-reentry`) passed
  **8/8** with pidfds available and **8/8** with QA-007's forced `EINVAL`
  fallback. The witness counted nine successful pidfd opens or nine forced
  failures, respectively. These are two paths on the same kernel, not
  qualification on an older kernel.
- `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. There are
  exactly two limitation changes, with no denominator, exclusion, regression,
  promotion, or qualification changes. Ada IR stays at **76/84** complete
  operations (7 partial, 1 missing), **114/117** complete representations,
  and **56/56** complete inherited exposures. The record uses MEL-INTEGRATION-001
  units for shared CMake, mock, C-header and Ada imports, plus Python `decl:`
  and Rust `abi:` units. Existing native dispatch chains are reattested only
  where the partial decision still depends on them.
- `make format-ada`, `make check-ada-format`, and `make check-ada-docs-changed`
  passed. The GNATdoc annotation check inspected one new public declaration
  and reported no missing or invalid annotations. The first pinned
  documentation build detected an in-progress edit to this note and rejected
  the dirty source tree; documentation qualification uses a detached worktree
  thereafter.
- `alr -n -C ada build` and `alr -n -C ada/tests run` passed in a separate
  worktree at implementation commit `e4800f435789e3a17386b678b7131344468a9742`.
- In `make check`, build-tree isolation, **1,618/1,618** native tests
  (including existing Track lifecycle, metadata payload-copy and drain, and
  pending-request regressions), **25/25** tests-disabled production shutdown
  cases, and **103/103** pinned IR controls passed. It then stopped when GNAT treated
  two unused-mutability warnings in the new example as errors. After adding
  explicit Request and Session closes, the changed example was rebuilt with
  `gprbuild -p -P ada/tests/ams_mel_tests.gpr ams_mel_ir_detach_result_example.adb`.
  The runtime portion of `scripts/test_ada.sh` (Ada smoke suite and all compiled
  examples, including the production-linked detach example) and the remaining
  newline and whitespace checks passed. The native aggregate was not rerun.
- The pinned `docs/tools/docs_ci.py build` and `verify --manifest-sha` passed
  on a clean worktree at `e4800f435789e3a17386b678b7131344468a9742`. The generated
  Track API includes `Close_With_Result`; the verified manifest was
  `05112d362bc95f33acde6c0dcf64a38832c84454710c40f2d4a8bb41dc09bd13`.
- The first `make test-policy` completed the pinned IR controls but its MEL
  controls encountered two stale-checkpoint errors while the Ada example and
  its task record were being updated. The other 110 MEL tests passed. The
  affected `test_mel_python_declarations.Migration` and `SafeClaims` cases
  passed **6/6** under `python3 -W error -m unittest` after the checkpoint update. The remaining
  `make test-policy` recipes (source integrity, POL-002, Bootstrap and
  `make test-docs-ci`) passed without rerunning the unaffected controls.
  Strict `scripts/check_mel_api_coverage.py` and the exact-main delta both
  passed again against the updated example.
