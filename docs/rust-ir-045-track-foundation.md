# RUST-IR-045 — Safe Rust IR TrackChannel foundation

This is a consumer lifecycle over the existing ABI, qualified with a separately
compiled mock and synthetic values only. It neither operates a physical sensor
nor establishes real-provider interoperability. No tracking algorithm, automatic
response, report reception or Track-specific command is implemented.

## Pinned inventory and coverage boundary

IR MEL `8d9224519f12b44e0b28815755c56a32a28d24a0` (upstream tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`), Common MEL
`f6908437d8fd2f7fb69896f9eb9cfd272d10c439`. TrackChannel virtually inherits
Channel. The following are the 14 consumer signatures in the pinned catalog;
destruction, Open, view construction, Wait, Close and shutdown are not extra rows.

| Declaring interface | Operation | Safe Rust evidence in this task |
|---|---|---|
| TrackChannel | `registerMetadataCallback(std::function<void(Channel&,const CandidateObjectMessage*const)>)` | none |
| TrackChannel | `registerMetadataCallback(std::function<void(Channel&,const CandidateObjectPreProcMessage*const)>)` | none |
| TrackChannel | `registerMetadataCallback(std::function<void(Channel&,const IRSTTrackReport*const)>)` | none |
| TrackChannel | `registerMetadataCallback(std::function<void(Channel&,const RequestSystemTrackData*const)>)` | none |
| TrackChannel | `send(SystemTrackDataResponse)` | none |
| TrackChannel | `send(TrackDataUpdate)` | none |
| Channel | `enable()` | `TrackChannel::enable` |
| Channel | `getCapabilities() const` | typed and weak `capabilities`, counted once |
| Channel | `sendKeepAliveRep()` | `ChannelView::send_keepalive` |
| Channel | `send(ChannelCommsTestReq)` | `ChannelView::submit_comms_test` |
| Channel | `disable()` | no standalone qualification |
| Channel | `registerMetadataCallback(std::function<void(Channel&,const ChannelCommsTestRep*const)>)` | none |
| Channel | `registerBuffer(std::shared_ptr<Buffer>)` | Close obligation only |
| Channel | `unregisterBuffer(std::shared_ptr<Buffer>)` | Close obligation only |

**0/6 specific, 0/8 → 4/8 inherited, 0/14 → 4/14 total.** Only the four
Track-prefixed inherited exposures advance from `raw_binding_only / not_established`
to `complete / mock_profile` in the [task record](coverage/changes/rust/ir/rust-ir-045.json).
The other ten remain raw. Reachability via the existing generic view confers
no additional family, generic operation or representation credit.

## Consumer workflow and native path

The [direct crate](../rust/ams-mel-ir/src/ir_track.rs) and [umbrella](../rust/ams-mel/src/lib.rs)
export identical types, checked by `config` and `open` in the [integration suite](../rust/ams-mel/tests/ir_track.rs).
`TrackConfig::new` takes both complete `UciId`s and a `ComponentLocation` by
value. It has no provider dependency. Borrowing it for Open preserves every
UUID byte, label, key, system name and three `f64` metre offsets without
normalization. Only `IRSTTrack` (0) is emitted. No C++ layout crosses Rust.

* `Session::open_track_channel` → `ams_mel_ir_track_open` in
  [ir_track.cpp](../native/src/ir_track.cpp) calls `attachChannel` once, checks
  the dynamic Track interface and the attached channel's `getCapabilities`.
  Control discovery is not a gate. Null is `FactoryFailed`, a throwing attach
  is `ProviderException`; wrong concrete type, missing capability or throwing
  getter after successful rollback are `InitializationFailed`. Failed rollback
  is `ProviderFailed` with retained native state, not a Rust owner. A null
  success is inconsistent; on failed publication with an unexpected non-null
  output the wrapper attempts one cleanup and preserves the primary error.
* The unique, non-Clone, non-Copy, non-Send, non-Sync owner starts Attached,
  without registration, requests or Enable. It keeps its original native Session
  graph even after public Session Close. `ams_mel_ir_track_enable` calls
  `Channel::enable` explicitly, once per successful cycle. Failure or exception
  makes the lifecycle failed; repeated calls cannot replay provider work.
* `ams_mel_ir_track_get_capabilities` and `ams_mel_ir_channel_get_capabilities`
  converge on `track_capability` → `snapshot_capability`. The Rust snapshot
  guard copies identifiers, locations, ordered metadata, bands and all other
  fields before releasing native storage. Attached and Enabled queries are
  read-only. `foundation` compares both paths and checks nested values after
  shutdown; `lifecycle_failure` checks ineligibility. Shared malformed snapshot
  and cleanup controls run in `ir_stacked::tests::shared_snapshot_*`.
* `channel_view` → `ams_mel_ir_channel_from_track` → `common_from_track` creates
  a weak view, not another attachment. Local Close rejects further work in
  Rust; still-open expired views fail natively without provider dispatch.
  Views neither require parent-first closure nor keep the provider alive.
* [Common request dispatch](../native/src/common_channel_requests.cpp):
  `ams_mel_ir_channel_send_keepalive` → `submit_common_keepalive` →
  `sendKeepAliveRep`; `ams_mel_ir_channel_submit_comms_test` →
  `submit_common_comms` → `send(ChannelCommsTestReq)`. `held`,
  `future_failure_and_admission`, `provider_rejections` and `lifecycle_failure`
  cover independent `ReturnRequest` / `CommsRequest` observers, full-width
  outbound command/channel/request identifiers (reply carries only command and
  request IDs), zero polls, cached success, refusal and exception, synchronous
  throws, shared Session limits across attachments, and abandonment. These
  Track fixtures do not inject invalid futures or malformed common payloads;
  no such Track-specific result qualification is claimed. Completion is not
  metadata delivery or evidence of execution.

## Ownership and retirement

`is_open` tests the local slot, not health. `ams_mel_ir_track_close` owns the
terminal Disable obligation after an Enable attempt and subsequent detach.
Close is idempotent after consumption. A failed Disable with successful detach
consumes the slot even on `ProviderFailed`. Retry requires that status, the
unchanged non-null slot and a valid exact diagnostic: `Track Buffer registrations
outstanding` leaves the attachment usable for reconciliation; `Track detach
failed; provider state retained` means retry only Close. A null, replaced or
uncertain slot or malformed diagnostic cannot authorize replay. Success with a
non-null slot is a protocol inconsistency. Drop makes one best-effort attempt
for a remaining owner, not forced reclamation. See [private controls](../rust/ams-mel-ir/src/ir_track/tests.rs).

Admitted work can defer physical cleanup beyond parent and observer closure.
Observer Close never cancels work. Each scenario runs in a new process with a
25-second watchdog. Held futures use mock family release and a final-owner
notification, not a delay. Neither Wait nor notification joins workers or proves
physical unload. The test releases its loader pin before public shutdown and
keeps the log/environment alive until child exit. Only successful shutdown
establishes facade retirement. Intentionally retained rollback and deferred
detach children require Timeout, flush their markers and `_exit` without
running teardown handlers. They are not retirement or leak-clean successes.

## Mock-only example

From the checkout root, after `make test-native`:

```sh
AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
  cargo +1.98.1 run --offline --locked --manifest-path rust/Cargo.toml \
  -p ams-mel-ir --example track_foundation -- \
  "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
```

The [example](../rust/ams-mel-ir/examples/track_foundation.rs) forbids unsafe
code, selects `track-ada-common`, closes observers, view, channel and Session,
then uses both snapshots after successful shutdown. It uses no test hooks.

## Qualification inputs and ABI

Fetched `origin/main` `ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7`, tree
`1e245ce1d2c067da79cee158d9104d2622dc9129`, includes #331 and #326
(`df9e60506128be35f7e986412d16d00746f28f61`), then #330 and #328. No overlapping
safe owner was present. The native tree `bfaa2528e966dccdb55e15aaf06681c04fbdf7b6`
and vendor tree `47a16b10c1382f84814d63549f1d082c852d1c79` are unchanged.
Vendor Git subtrees: IR `45f8f54b5e68d9dc1cbfcdb5c619213b68b7962d`, Common
`fe825231beda39fbc6e0cf410b657278968171c1`, RF `b21e0092b57745a87b8a0ed03c1103910957e52e`,
math `4eeefc471466c18dea68718e492335ffaa5d528a`, VITA `9d0ecd310dcb28814368a406087d733e0ddbe5dd`,
Boost `9ad34c8747cc54e5dd38a34c3e245b6a0ab0a57d`.

The refreshed baseline includes `ams_mel_ir_stream_open_v2` and
`ams_mel_ir_stream_receive_snapshot_v2` from #330: **378 → 378**, not 376.
`nm -D --defined-only` sorted third fields matching `@@AMS_MEL_0.1` give SHA-256
`493db2b7dfb8796678d4d568f60cef5a39b375ac4d60c6ccd6741a9196e9625b`.
`readelf -d` SONAME `libams_mel_c.so.0`. No changed export, version, layout or
SONAME: identical native sources, public include tree `8d872f6215b80e365cbbbed13973ae384566476f`,
version map blob `01e57e6b23e8de995c8e62d7bdf9dfb05b9c49e2`, sys tree
`63b878b607fc8afdb22c4190eb9b05c38d00bc10`. No production, provider, C ABI,
Ada, Python, hosted FULL_STRESS or vendor changes. The same authenticated
production library was used rather than rebuilding identical inputs.

Linux x86_64, GCC/G++ 14.2.0, Clang/Clang++ 19.1.7, CMake 3.31.6, Ninja
1.12.1, Rust/Cargo/Rustdoc 1.98.1, Python 3.13.5. Fresh native trees from
the above source, not artifacts from earlier PRs. Local ledger directory
`D=/tmp/rust-ir-045.NwJPkW` holds the commands' logs, CMake cache and Ninja
command digests, binary and `ldd`-resolved library SHA-256 manifests. Key hashes:

| Profile | Facade SHA-256 | IR mock SHA-256 |
|---|---|---|
| GCC Debug Ninja | `49c3274e8e4409da932cb46d4f494961acce9c130f0679d470485a55727a2e61` | `463b5c5bb10dfe51bb9f4e32814ce0790b31825cb9054ffbcd4879b8d1657d9d` |
| GCC Release test | `5420d0ea8c49bab3f11494ae0cbe91dc6538917c81b7793c9a4e125a56a22248` | `af54879ae661d37a40cd45d8cece6aeb4b65658922e92978bc05d8fdab30a2ac` |
| GCC Release production | `684b013f1e179e6a7a6c4e29bf9fc5b4754490a438049bdf0a1ec9046ef8506a` | separate GCC Debug mock |
| Clang Debug | `d55ee7b41a94d24812a239dfe1215ab9477df677db248f6b4491f4de5fe5b3d6` | `ec2d72c83326f6f18aa7d4044eb4388f82be5939fe705c8e2b30955fc00e4343` |
| Clang Release | `36608f09ac0858fe7491b13edb9ee233a7ec9134d860fdaa9ac4d690e691c312` | `4949a435cbde343e6d1bb9ed52be910c27ffe61e84b47ce0bce2d60c7407352c` |
| Clang ASan/UBSan | `cabe60ba5ed2362211543553facef37150a1614a6c4acf16ba622d3e6911a939` | `9b3636319b834b3e8c9372076d8997f878b5afb62dfc24822f0fdf8356d07712` |

## Local qualification ledger

Commands below are from the worktree root unless stated. The GCC Debug contract
tree was built with `CMAKE_GENERATOR=Ninja sh native/scripts/configure-build.sh tests`
and `cmake --build native/build-tests -j 8`. Release GCC and Debug/Release Clang
used `cmake -G Ninja -S native -B "$b" -DCMAKE_BUILD_TYPE="$t" -DAMS_MEL_BUILD_TESTS=ON`
(`CC=clang CXX=clang++` for Clang) and `cmake --build "$b" -j 10 --target mock_ir_provider test_ir_track_foundation test_common_channel_instrumentation_track test_common_channel_view`.

| Command or profile | Result |
|---|---|
| `ctest --test-dir native/build-tests --output-on-failure -R 'track_foundation\|common_.*track\|common_.*instr\|track_.*deferred\|common_.*held' --no-tests=error` | GCC Debug 52/52 |
| `ctest --test-dir "$b" -R '^(ir_track_foundation_contract\|common_(track\|instrumentation)[_-])' --output-on-failure --no-tests=error` | GCC Release, Clang Debug, Clang Release each 48/48 |
| Same selection, Clang Debug with both C and C++ flags `-fsanitize=address,undefined -fno-omit-frame-pointer -shared-libasan`, `UBSAN_OPTIONS=halt_on_error=1` | 38/38 `ASAN_OPTIONS=detect_leaks=1` excluding `_detach$\|post-.*(allocation\|launch)$`; separately 10/10 detach and post-return/post-comms allocation/launch cases with `detect_leaks=0`, no leak claim |
| GCC Release `-DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON` with `AMS_MEL_SHUTDOWN_IR_MOCK` and `AMS_MEL_SHUTDOWN_RF_MOCK` set to the separate Debug test DSOs, `ctest --test-dir "$D/production" -R '^production_shutdown_' --no-tests=error --output-on-failure` | 21/21 |
| `PYTHONPATH="$PWD/python"` with `AMS_MEL_NATIVE_LIB` pointing at the Debug test facade and `AMS_MEL_TEST_PROVIDER_DIR` at its mocks, `python3 -W error -m unittest discover -s python/tests -v` and `python3 -W error -m compileall -q python/ams_mel` | 1,301 passed; compileall passed |

Rust commands in `rust/` with `AMS_MEL_NATIVE_LIB_DIR` and `AMS_MEL_TEST_PROVIDER_DIR`
set to the absolute Debug test `lib` and `test-providers` directories. Cargo
commands use `cargo +1.98.1` and `--locked --offline` except `fmt`.

| Cargo command | Result |
|---|---|
| `test -p ams-mel-ir --lib ir_track` and `test -p ams-mel --test ir_track` | 2 private tests, 5 parent tests driving 21 isolated scenarios; ignored child entry explicitly invoked |
| `for i in {1..20}; do timeout 90 cargo +1.98.1 test --offline --locked -p ams-mel --test ir_track; done` | 20/20 suites including retained cases and example |
| `LD_LIBRARY_PATH="$lib" timeout 25 target/debug/examples/track_foundation "$AMS_MEL_TEST_PROVIDER_DIR/libmock_ir_provider.so"` | 20/20 each with Debug test and Release production facade; paths confirmed with `ldd` |
| `test -p ams-mel --test ir_instrumentation --test ir_scheduling --test common_channel --test ir_buffer_exports` and `test -p ams-mel-ir --test ir_buffer` | 61 Instrumentation, 274 Scheduling, 16 common Channel, 2 Buffer export, 8 IR Buffer passed |
| `test --workspace` and separate `test --workspace --doc` | 1,157 passed, 19 ignored harness entries; 115 doctests passed including four Track compile-fail controls |
| `fmt --all -- --check`, `check --workspace --all-targets`, `clippy --workspace --all-targets -- -D warnings`, `RUSTDOCFLAGS='-D warnings -D missing-docs' cargo +1.98.1 doc --offline --locked --no-deps -p ams-mel-ir -p ams-mel` | all passed |
| `RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address`, separate target dir, `test --target x86_64-unknown-linux-gnu` against GCC Release test tree | `-p ams-mel-ir --lib ir_track` 2 passed; `-p ams-mel --test ir_track -- --skip intentionally_retained` 4 passed with leak checks; separate `-p ams-mel --test ir_track intentionally_retained` passed with leaks disabled. Standard library not rebuilt. |

### Coverage and failed-run disposition

All four baseline gates passed. `python3 scripts/mel_scopes.py` on the Rust
sources, shared helpers, native adapters and C regression supplied the exact
units. `build/coverage/evidence.json` showed baseline predecessors except the
sys file unit (`irmel-ada-048`). Both shared crate contexts were revalidated.
The first generation and delta attempts rejected the historical generic Enable
link, which lists only C2 and Stacked. The same task now reattests **unchanged**
native Track Enable `complete / mock_profile` directly against its actual
export and compiled C test. No other record or gate was changed.

`MEL_BASE=origin/main make check-mel-api-coverage-delta` and two runs of
`make generate-mel-api-coverage` passed; `sha256sum --check` matched all ten
outputs. The 1,013-entry ledger changes only the four Rust exposures and the
derived raw → partial Track interface. Rust IR inherited 45/56 → 49/56;
operations 46/84 and representations 7/117 unchanged. Ledger SHA-256
`5eed5832e5952e929840000d72ba68a34a52250fe3201cbf068ef78784eb3dc6` →
`a797bdf792f3b3fa5dddf9c36591d10fac9b37f65b902f818d28c1e78f45e7c5`.
No generated reports are committed.

First Clang sanitizer run failed at loader startup (`native-tests.log`):
`clang -print-runtime-dir` did not locate Debian's shared ASan runtime.
The same binaries passed with `LD_LIBRARY_PATH=$(dirname "$(clang -print-file-name=libclang_rt.asan-x86_64.so)")`.
First `make check` (`check.log`) passed 1,394 native tests but failed isolation:
the check reads `flags.make` and the Ninja test build had only `build.ninja`.
The flag was in the actual commands. CMake reconfiguration changed the generated
Ninja file hash, not the cache, command digest, dependencies or binaries.
The Ninja tree was preserved; the required Unix Makefiles test build used
`sh native/scripts/configure-build.sh tests; cmake --build native/build-tests -j 10`.
The resulting Debug facade and IR mock matched the original SHA-256 values.
`make check` then passed unmodified (`check2.log`): isolation, 1,394 native
tests, 21 production shutdown cases, Ada formatting, IR coverage and Ada
tests/examples, newlines and diff checks. An initial newline check on this
note found a missing final LF; a later diff check found an extra blank line.
Both were corrected before their respective commits. No failed test was
removed. Local logs include `delta1.log`, `generate1.log`, `native-tests.log`,
`san-clean.log`, `san-retained.log`, `check.log` and `check2.log`.

On implementation commit `a3b8ae982cb33900fbbc9b33eada03ed72a55be7`, tree
`73f134cf690ce74f9d3eb1bf0eaeaf0989fb7666`, the entire gate sequence passed
again: `make test-mel-api-coverage` (49), `make check-mel-api-coverage`
(103 IR and 49 MEL controls plus validation), `MEL_BASE=origin/main make
check-mel-api-coverage-delta`, `make generate-mel-api-coverage` and all ten
report hash checks. All 129 scoped units in 11 files were independently
matched to `mel_scopes.py` output. No frozen inputs were edited.

### Current-Git documentation

Pinned local tools: Alire 2.1.1, GNAT 16.1.0, GPRbuild 26.0.1, GNATdoc
26.0.0, repository enhancer environment and Rustdoc 1.98.1. With `DOC_PY`
pointing to the enhancer Python, `OUTPUT` a fresh absolute directory and
the pinned GNATdoc prefix and isolated settings directory exported:

```sh
alr -n -s "$ALIRE_SETTINGS_DIR" -C docs/toolchain exec -- sh -ec '
  cd ../..
  "$DOC_PY" docs/tools/docs_ci.py build --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUTPUT"
  "$DOC_PY" docs/tools/docs_ci.py verify --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUTPUT" \
    --manifest-sha "$(sha256sum "$OUTPUT/manifest.json" | cut -d" " -f1)"'
```

Build and separate verification passed on the implementation commit above,
manifest SHA-256 `e2f3dce5697356d4d7a6f5129bab6301f77ccef618e8412cde3f710c8d96c08f`.
1,983 Rust HTML pages include both crate entry points with all five channel
methods and both request links. The portal's informational warnings (125
GNATdoc; Rust diagnostics confined to the unchanged sys crate) are distinct
from the strict safe-crate Rustdoc gate. A bounded status poll timed out
without terminating the background build; both completion markers were
verified. Local verification is not publication, hosted CI or independent
review. The PR records the exact delivery revision and final manifest to
avoid self-referential Git identities in this note.

## R1 — reconciliation with current main

Everything above is the historical record of original head
`76275c7bb389a93893836dc9fdedc5ca8d02c312` and is not edited by R1.

### Merge and preserved functionality

Fetched `origin/main` `9c007f2ecec89644cb01f6f0f08389f1bf98adad`, tree
`68f76f42b4489847dd8fda26aef7c0dc5aeb179a` (59 commits after the original
base, including #327 RF provider version, #334, #335 MEL-PARALLEL-001,
#338, #339, #340 and #329). Merged with an ordinary `git merge --no-ff` into
the existing branch: no rebase, no force-push and **no Git conflicts**. The
merge produced the same Rust IR and RF export surface as both parents:
`ams-mel-ir` keeps `mod ir_track` and `pub use ir_track::{TrackChannel,
TrackConfig}`, the umbrella `ams-mel` re-exports both, and main's two RF
provider-version imports in `ams-mel-sys` are unchanged. Relative to main the
PR still changes only the eight original task files; `native/`, `ada/`,
`python/`, `rust/ams-mel-sys/`, `scripts/`, `Makefile` and workflows are
byte-identical to main. All six Rust files the PR changes (Track module,
private tests, integration suite, example and both crate roots) are
byte-identical to the original head.

### Evidence migration

On the merged tree the unmodified record failed `check_mel_api_coverage.py`
with `unreviewed Rust ABI whole-file checkpoint: rust-ir-045`: its single
`rust/ams-mel-sys/src/lib.rs#file` checkpoint (predecessor `irmel-ada-048`) is
not one of the two records sealed by the MEL-PARALLEL-001 crosswalk, and the
note for that task requires open proposals to port their own checkpoints. R1
replaces only that entry, using the same derivation as
`scripts/qualify_mel_parallel_001.py:track_evidence`:

- roots: each `abi`, including the `owner` ABI, of the five change rows,
  plus every ABI that `Inventory.references` finds in each of the task's own
  attested Rust scopes, with that scope's affected IDs;
- one `abi:<name>` entry per root, predecessor `baseline`, with the
  `mel_abi_migration.checkpoint` digest and complete transitive dependency
  map. **135 roots, 139 distinct declarations in their closure.**

`task`, `reason`, `qualification`, `evidence`, all five `changes` and the 128
other source checkpoints (order included) are unchanged. The migrated source
set is identical (sorted) to the record in the MEL-PARALLEL-001 qualification
fixture `5a39d3d9c5c77fec6b3f3f5215528be23613d4e3` that was independently
replayed. All 263 checkpoints (11 files) were rechecked against current source:
263 match, 0 mismatch. The crosswalk
`docs/coverage/history/mel-parallel-001-rust-sys.json` is still at its pin
`148c7435…04ed9`, and no historical or other task record changed. Record
SHA-256 changed `bb9f2d80…a793a` → `51e79b26…564fb`.

### Promotions and inherited contracts

The four Rust promotions are preserved exactly: Track-prefixed inherited
`enable()`, `getCapabilities() const`, `sendKeepAliveRep()` and
`send(ChannelCommsTestReq)` move `raw_binding_only / not_established` →
`complete / mock_profile`, plus the unchanged native Track Enable
reattestation. Main changed none of `native/src/ir_track.cpp`,
`native/src/common_channel_requests.cpp`, the IR mock provider, the Track C
test or any `ams-mel-ir`/`ams-mel` source, so the ownership, Close retry,
diagnostic (`Track Buffer registrations outstanding`, `Track detach failed;
provider state retained`) and deferred-retirement contracts were rerun rather
than re-derived; results are below.

### R1 commands and results

Run serially in one worktree on the merge commit; the gates sharing
`native/build-tests` and `rust/target` were never concurrent.

| Command | Result |
|---|---|
| `make test-policy` | passed; 16 suites, 540 tests (103 legacy IR, 86 MEL coverage) |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | passed; only Rust IR inherited **45/56 → 49/56**; regressions, denominator, exclusion, unverified-promotion and limitation changes 0; 4 qualification changes; Track interface roll-up raw → partial |
| `make generate-mel-api-coverage` twice | all ten reports byte-identical (`sha256sum --check`) |
| `make check` | passed: build isolation, 1,395/1,395 native, 21/21 production shutdown, Ada format and tests, newline and diff checks |
| `make test-rust` | 66 suites: 1,157 passed, 0 failed, 19 ignored; `ir_track` 5 passed plus the ignored child entry |
| `make test-python` | 1,354 tests OK; compileall passed |
| `cargo +1.98.1 fmt --all -- --check`; `clippy --workspace --all-targets -- -D warnings`; `RUSTDOCFLAGS='-D warnings -D missing-docs' doc --no-deps -p ams-mel-ir -p ams-mel` | all passed |
| `test -p ams-mel-ir --lib ir_track` | 2 passed |
| `test -p ams-mel --test ir_track` ×10 | 10/10 (5 passed each) |
| `track_foundation` example ×5 against the test facade and IR mock | 5/5 |
| `ctest -R 'track_foundation\|common_.*track\|track_.*deferred\|common_.*held'` | 29/29 |
| `make check-ada-docs-changed` | passed; 0 public Ada declarations changed |

The production library has 380 `AMS_MEL_0.1` exports, equal to
`native/src/exports.map` (main's #327 count). SONAME `libams_mel_c.so.0` is
unchanged. The test facade additionally exports 76 `ams_mel_test_*` hooks. No
ABI, export, version or layout change is attributable to this task.

Not repeated in R1: the separate Release/Clang/sanitizer profiles and the
Rust ASan run in the original ledger. ~~Their inputs (native sources and Track
Rust sources) are byte-identical to that run.~~ **Corrected in R2:** that
statement was wrong. The Track-specific sources were unchanged, but the shared
build inputs of those profiles were not: `native/CMakeLists.txt`,
`native/include/ams_mel/abi.h`, `native/src/exports.map`, the RF
implementation and `rust/ams-mel-sys/src/lib.rs` all changed (see the R2 input
comparison). Every profile was re-executed in R2; see below. Current-Git documentation results
and hosted CI identities are recorded on the pull request for the delivery
commit, to avoid self-referential identities here. This is local
qualification only, not hosted authorization or independent review.

## R2 — qualification provenance correction and requalification

The independent review of `2918385bbfac82a67884206ce55a7a421430147e` found no
implementation or coverage-evidence defect. It raised one P2 finding: the R1
claim that the original profiles' inputs were byte-identical was false. R2
corrects that claim (struck through above; the historical ledger is otherwise
unedited) and re-executes every original profile. Historical results stay in
their own sections. **Every result in this section was newly executed in R2.**

The results immediately below describe the first local R2 checkpoint, before
PR #336 landed. The delivery rerun against refreshed main is recorded separately
in [R2 — final integration](#r2--final-integration).

### Merge

Fetched `origin/main` `3c91edb870745cf4ec99bcfa540b558112147ba1`, tree
`fc5cac8b117083bc99f27838d30892fc4ff06ea0`. It adds #337 (NATIVE-QA-004:
native test threads via pthreads, a no-C11-threads CTest check and its task
record). An ordinary `git merge --no-ff` produced merge
`505e122442edf867ae722b7f11911d65fbee909e`, tree
`b6a87d64eff72f1b6a5a38381e497ab208b4902f`, with no conflicts, rebase or
force-push. The merges of #335 (`ce4631d7`), #340 (`e7d3760b`) and #337
(`3c91edb8`) are ancestors of the candidate. Relative to main the PR still
changes only its eight task files. `rust-ir-045.json` is unchanged since R1,
and no other task or history record differs from main.

### Input comparison: original qualification vs candidate

Original qualified head `76275c7bb389a93893836dc9fdedc5ca8d02c312` vs merge
`505e1224` (Git object IDs, 12-hex prefix):

| Input | Original | Candidate | Status |
|---|---|---|---|
| `native/src/ir_track.cpp` | `1b15c8c31d3c` | same | unchanged |
| `native/src/common_channel_requests.cpp` | `d39b8c276924` | same | unchanged |
| `native/tests/test_ir_track_foundation.c` | `015696a8cfc6` | same | unchanged |
| `native/tests/test_common_channel_instrumentation_track.c` | `c6d117ffd847` | same | unchanged |
| `native/tests/test_common_channel_view.c` | `0ed01211ae9b` | same | unchanged |
| `native/tests/manual/native_qa_003_shutdown.c` | `9d2cbc8369d6` | same | unchanged |
| `native/tests/mock_provider.cpp`, other `native/src` units | — | same | unchanged |
| `native/vendor` | `47a16b10c138` | same | unchanged |
| `rust/ams-mel-ir`, `rust/ams-mel`, `rust/ams-mel-common` | `d7dca9d86a5e`, `1e330d2937b0`, `f9aedba288aa` | same | unchanged |
| `rust/Cargo.lock` | `123de6463756` | same | unchanged |
| `native/CMakeLists.txt` | `393a6a7f4c24` | `cd3841318cbd` | **changed** (#327 RF version test; #337 Threads links, no-C11 check) |
| `native/include/ams_mel/abi.h` | `c290749ef418` | `fd7843e52ccf` | **changed** (#327 two RF declarations) |
| `native/src/exports.map` | `01e57e6b23e8` | `23970603ac81` | **changed** (#327, 378 → 380) |
| `native/src/rf_admin.cpp`, `rf_c2.cpp` | — | — | **changed** (#327) |
| `native/tests/` RF mock/tests, `test_ir_stream.c`, `test_ir_image_metadata.c`, `test_thread.h`, TSan probes | — | — | **changed/added** (#327, #337) |
| `rust/ams-mel-sys` (`src/lib.rs`) | `63b878b607fc` (`b919cdfee150`) | `d6ff7d93cc8c` (`91dfbd1f7f3b`) | **changed** (#327 two RF imports, ABI tests) |

The original artifacts are therefore not evidence for the candidate. All of
the profiles below were rebuilt from the candidate.

### Environment and fresh trees

Linux x86_64; GCC/G++ 14.2.0 (Debian 14.2.0-19); Clang 19.1.7; CMake 3.31.6;
Ninja 1.12.1; Rust/Cargo 1.98.1; Python 3.13.5. Ledger directory
`R=/tmp/rust-ir-045-r2.Z4swwi`: new trees only, with no reuse of `native/build*`,
`rust/target` or the original ledger. Clean worktree at `505e1224`. Steps
ran strictly sequentially. Each step's exit status is recorded in `$R/status`
(39 steps, all `rc=0`), and each tree has a `.manifest` with its CMake cache
and artifact hashes. The machine was heavily loaded by unrelated jobs, which
slowed the steps but did not fail any.

| Tree | Facade SHA-256 | IR mock SHA-256 |
|---|---|---|
| GCC Debug (all targets) | `513bab5667af4305b27e26cebeda9bf89a91d39808a0f572ad4aac7432d39ab7` | `3dc97d2d39e1df929a3cc84ab43a7c053a394831ec70fbbea94ec76bc02510f0` |
| GCC Release | `3f77462b846161b560ad0ec6dbe5859311147f836e6b30360ab3368deb05f5ad` | `af54879ae661d37a40cd45d8cece6aeb4b65658922e92978bc05d8fdab30a2ac` |
| Clang Debug | `2005894d6efdd13380934e5ec87fff1a6b6fdf437a47970b7d5ac0d984995409` | `d96970c2885202789ce47c98447426bd4efa6eee6166254a6b198bcb2bf379df` |
| Clang Release | `fd6c19a722c542de25c1efc4f6ade5c53b5894af313c1334a426e010e8b7d6b7` | `4949a435cbde343e6d1bb9ed52be910c27ffe61e84b47ce0bce2d60c7407352c` |
| Clang ASan/UBSan | `451ab418aab630a45b3b8b594613f8ebc74e70095737a782ccac54328ec34e91` | `1b294a58bd4b37764452eb4a795b85390cb8bc85cda87cdc8f0126929262ec7c` |
| GCC Release production (candidate) | `67bbd5c167ca8830aa814b0b8446ba05be364a34b8caa01e44fd7ca20e141bbe` | separate GCC Debug mock |
| GCC Release production (`git archive origin/main native`) | `67bbd5c167ca8830aa814b0b8446ba05be364a34b8caa01e44fd7ca20e141bbe` | — |

The facades of all test trees differ from the original hashes, as expected
from the changed shared inputs. The GCC Release and Clang Release IR mocks are
byte-identical to the original ones, because their inputs did not change and
optimized builds carry no build-path debug information.

### Native profiles (original commands, selections and criteria)

| Profile | Command | Result |
|---|---|---|
| GCC Debug | `cmake -G Ninja -DCMAKE_BUILD_TYPE=Debug -DAMS_MEL_BUILD_TESTS=ON -DAMS_MEL_SANITIZED_BUILD_ENVIRONMENT=ON`, full build; `ctest -R 'track_foundation\|common_.*track\|common_.*instr\|track_.*deferred\|common_.*held'` | **52/52**; names identical to original |
| GCC Release, Clang Debug, Clang Release | original four targets; `ctest -R '^(ir_track_foundation_contract\|common_(track\|instrumentation)[_-])'` | **48/48** each; names identical to original |
| Clang Debug ASan/UBSan, leak-checked | C and C++ `-fsanitize=address,undefined -fno-omit-frame-pointer -shared-libasan`; `LD_LIBRARY_PATH` = Clang runtime dir; `ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1`; 48-selection `-E '_detach$\|post-.*(allocation\|launch)$'` | **38/38**; names identical; no ASan, LSan or UBSan report |
| Clang Debug ASan/UBSan, intentionally retained | same build, `detect_leaks=0`; the 10 `common_{track,instrumentation}_{detach,post-*-allocation,post-*-worker-launch}` | **10/10**; names identical; no leak claim |
| Production shutdown | GCC Release `-DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, IR/RF mocks from the fresh GCC Debug tree; `ctest -R '^production_shutdown_'` | **21/21** |

No suppression, sanitizer relaxation beyond the original retained-case lane,
or test edit was introduced. The retained lane remains separate, and it is not
evidence of retirement or of leak-clean shutdown.

### Rust profiles

Run with `cargo +1.98.1 … --offline --locked`, isolated `CARGO_TARGET_DIR` under `$R`.

| Profile | Result |
|---|---|
| `test -p ams-mel-ir --lib ir_track` (GCC Debug facade) | 2 passed |
| `test -p ams-mel --test ir_track` | 5 passed; child entry ignored (spawned by parents) |
| same, `timeout 90` ×20 | 20/20 |
| `track_foundation` example ×20 with the GCC Debug test facade, then ×20 with the **fresh candidate production facade** (`ldd` confirmed), fresh IR mock | 20/20 and 20/20 |
| `RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address --target x86_64-unknown-linux-gnu`, GCC Release test tree, `ASAN_OPTIONS=detect_leaks=1`: `-p ams-mel-ir --lib ir_track` | 2 passed |
| same: `-p ams-mel --test ir_track -- --skip intentionally_retained` | 4 passed (leak-checked) |
| same with `detect_leaks=0`: `-p ams-mel --test ir_track intentionally_retained` | 1 passed (retained; no leak claim) |

Both ASan test binaries contain `__asan_report*` instrumentation, and no
sanitizer report was emitted. The standard library was not rebuilt with ASan
(same limitation as the original).

### Coverage, ABI and evidence preservation

- `make check-mel-api-coverage` passed.
- `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. The integration base is `3c91edb8`. Of 56 metric rows, only Rust IR inherited changes: **45/56 → 49/56** (qualified 48 → 52), so main had not advanced it. There are exactly four promotions: Track `enable()`, `getCapabilities() const`, `sendKeepAliveRep()` and `send(ChannelCommsTestReq)` go raw → `complete / mock_profile`, and the derived Track interface roll-up goes raw → partial. Regressions, denominator, exclusion, unverified-promotion and limitation changes are all 0.
- Two clean `make generate-mel-api-coverage` runs: all ten reports byte-identical (`sha256sum --check`). Ledger SHA-256 `71c3e72d32af01e163ec3836cf8734febbb2f165302775ebdc5d72a33b6348bc` is the same as in R1.
- All 263 task checkpoints (135 `abi:` declarations, 128 scoped units) still match current source.
- `mel-parallel-001-rust-sys.json` still matches its `PIN` (`148c7435…04ed9`), and `mel-parallel-002-python.json` still matches its `PIN` (`7c25c315…9182`). Both are byte-identical to main.
- The fresh candidate production facade has 380 `AMS_MEL_0.1` exports (list SHA-256 `429c0f42645a9da75cb98ca35f48fc6fc5d69b1e94fd4da5626a29a6c1c543d4`). They are identical to `exports.map` and to a facade built from `git archive origin/main`. SONAME `libams_mel_c.so.0` is identical, and the two facade binaries are byte-identical.
- `cargo +1.98.1 fmt --all -- --check`, `clippy --workspace --all-targets -- -D warnings` and `RUSTDOCFLAGS='-D warnings -D missing-docs' doc --no-deps -p ams-mel-ir -p ams-mel` passed.

The repository regression gates (`make test-policy`, `make check`, `make
test-rust`, `make test-python` and the pinned documentation build/verify) are
run on the final committed candidate. Their identities and results are
recorded on the pull request, to avoid self-referential identities here.

### Limitations

Mock provider and synthetic values only; no real provider or Squall. The
sanitizer lanes are Clang ASan/UBSan and Rust ASan; there is no TSan or MSan
claim for this task. Retained lifecycle cases prove deliberate retention
under Timeout, not retirement. Hosted CI and independent review are separate
from this local qualification.

## R2 — final integration

`git fetch origin` and the PR head ref confirmed reviewed HEAD
`2918385bbfac82a67884206ce55a7a421430147e`. The first local R2 evidence
commit `a72bd342ff5d6e960f52ca1deedb78fa0c140266` was preserved. An ordinary
`git merge --no-ff origin/main` brought in PR #336 with no conflicts. Main is
`19429bc184d2025bda64da0eca4e5de24ec5683d` (tree
`4f86d66f9ebfb286284ee34bc69098da34ad7d58`); the merge used for the profiles
below is `634160008a7e8d527200dad9d8564582a266bab0` (tree
`e427eeff6a65a299d917e54b86c4f20ceb2f7dd8`). PRs #335, #337, #340 and #336
are ancestors. Only the original eight task paths differ from main. All
previously merged coverage records and both pinned migration artifacts are
unchanged; the Track record and all six Rust feature files match the reviewed
head. The only corrective edits are in this note.

### Build input identities

The original-to-candidate comparison above still applies: `git diff --raw
76275c7b 63416000 -- native rust` showed the same input changes as the first
R2 checkpoint. The IR mock (`cf30ca181358`), Track adapter, common dispatch,
Track/common C tests, safe Rust inputs, Cargo lockfile and vendor headers did
not change. The shared CMake configuration, public ABI header, export map,
RF adapter, RF/adjacent native test inputs and Rust sys declarations/tests
did change. In particular, `rf_admin.cpp` is `e6fb522fae0d` → `a906584fdf65`
and `rf_c2.cpp` is `194762392156` → `5c4e444722e5`. Current native tree
`389d691c60727ff7d4297af50836ac0c90dab135`, public include tree
`02007d55a02a7bc0a010d553cfbd423c2f97c26a`, vendor tree
`47a16b10c1382f84814d63549f1d082c852d1c79` and Rust sys tree
`d6ff7d93cc8c108ac3490aab75c109a1f346ab33` match main. PR #336 changes
Python sources, tests and evidence, not the native or Rust profile inputs.
The final evidence commit changes only this Markdown file after the merge.

### Fresh profile results

New native and Cargo trees, CMake caches, commands, logs and exit statuses:
`R=/tmp/rust-ir-045-r2-main336.huy6SQ`. Linux x86_64, GCC/G++ 14.2.0
(Debian 14.2.0-19), Clang/Clang++ 19.1.7, CMake 3.31.6, Ninja 1.12.1,
Rust/Cargo/Rustdoc 1.98.1 and Python 3.13.5. The `native.sh` and `rust.sh`
drivers ran sequentially. These are newly executed results, not carried over
from either earlier ledger.

| Profile | Commands and result |
|---|---|
| GCC Debug | `CC=cc CXX=c++ cmake -G Ninja -S native -B "$R/gcc-Debug" -DCMAKE_BUILD_TYPE=Debug -DAMS_MEL_BUILD_TESTS=ON -DAMS_MEL_SANITIZED_BUILD_ENVIRONMENT:BOOL=ON`; `cmake --build "$R/gcc-Debug" -j 20`; original 52-test CTest selection above: **52/52**. |
| GCC Release, Clang Debug, Clang Release | Same Ninja configure with the respective compiler and build type, omitting the sanitized-build-environment option; `cmake --build "$b" -j 20 --target mock_ir_provider test_ir_track_foundation test_common_channel_instrumentation_track test_common_channel_view`; original 48-test CTest selection above: **48/48 each**. |
| Clang ASan/UBSan | Same Clang Debug targets; both C and C++ flags `-fsanitize=address,undefined -fno-omit-frame-pointer -shared-libasan`; `LD_LIBRARY_PATH=$(dirname "$(clang -print-file-name=libclang_rt.asan-x86_64.so)")` and `UBSAN_OPTIONS=halt_on_error=1`. Original split: **38/38** with `ASAN_OPTIONS=detect_leaks=1`; separately **10/10** intentional retention cases with `detect_leaks=0`. No sanitizer report or new suppression. |
| Rust Track | `cargo +1.98.1 test --offline --locked --manifest-path rust/Cargo.toml`, against the fresh GCC Debug test tree: `-p ams-mel-ir --lib ir_track` **2 passed**; `-p ams-mel --test ir_track` **5 passed**, one ignored child entry driven by the parents; repeated 20 times with `timeout 90`, **20/20**. |
| Rust ASan | Same Cargo selections with isolated `CARGO_TARGET_DIR`, `RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address`, `--target x86_64-unknown-linux-gnu`, fresh GCC Release test facade and mock. Private **2 passed** and public `-- --skip intentionally_retained` **4 passed** with `ASAN_OPTIONS=detect_leaks=1`; public `intentionally_retained` **1 passed** separately with `detect_leaks=0`. ASan symbols present in both binaries; no sanitizer report. The standard library and native GCC Release libraries were not rebuilt with Rust ASan. |
| Production example and shutdown | GCC Release Ninja, `-DAMS_MEL_BUILD_TESTS=OFF -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, with `AMS_MEL_SHUTDOWN_IR_MOCK` and `AMS_MEL_SHUTDOWN_RF_MOCK` pointing to the separate GCC Debug mock DSOs. `ctest --test-dir "$R/production" --output-on-failure --no-tests=error -R '^production_shutdown_'`: **21/21**. `cargo +1.98.1 build --offline --locked --manifest-path rust/Cargo.toml -p ams-mel-ir --example track_foundation`: example **20/20 per facade** (GCC Debug test and GCC Release production, `ldd` verified), with `timeout 25` and the fresh GCC Debug IR mock. |

All CTest selections used `--no-tests=error --output-on-failure`; test names
matched the original logs, including the two sanitizer subsets. The fresh
Track tests keep the original failure, ownership, diagnostic and retirement
assertions. Intentional retention is not leak-clean or successful shutdown
evidence. The qualification uses synthetic values and mock providers only;
no Squall, hardware, TSan or MSan qualification is claimed.

| Fresh artifact | Facade SHA-256 | IR mock SHA-256 |
|---|---|---|
| GCC Debug | `c2366f063c07809996e7ef82af71e85eb065b30d66e21d0f23d9af4923f527ed` | `6965f69b12844eab61654138c461e98b89d98a18d878d95c996736bcb439948a` |
| GCC Release | `3f77462b846161b560ad0ec6dbe5859311147f836e6b30360ab3368deb05f5ad` | `af54879ae661d37a40cd45d8cece6aeb4b65658922e92978bc05d8fdab30a2ac` |
| Clang Debug | `d91c65034c66fb6fb0c1d54e32b89a8f482e70f64f915455a83b2b1909673820` | `e8d158fc4a84a714a2ce76cf0ec0116f1531b2a58863578efec137a092afd91d` |
| Clang Release | `fd6c19a722c542de25c1efc4f6ade5c53b5894af313c1334a426e010e8b7d6b7` | `4949a435cbde343e6d1bb9ed52be910c27ffe61e84b47ce0bce2d60c7407352c` |
| Clang ASan/UBSan | `1ac688c5af7f9fad693d7b53f3640106c9aac484c1055e958e49432f20b88efe` | `5ff3a9de28f9970eed129c5d3814de7502f7cad1b226b9291b24f958ec948f43` |
| GCC Release production and independently built main | `67bbd5c167ca8830aa814b0b8446ba05be364a34b8caa01e44fd7ca20e141bbe` | separate GCC Debug mock |

### Coverage, ABI and final handoff

- `MEL_BASE=origin/main make check-mel-api-coverage-delta` on the merge passed:
  Rust IR inherited **45/56 → 49/56**, with only the same four Track promotions
  and their derived interface roll-up. Zero regressions, denominator changes,
  exclusion changes, unverified promotions or limitation changes. Candidate
  ledger SHA-256 `30c9408261d8ba39267c61e28506d52375b3a9304bacb28b490611e9227b0590`.
- Separately recomputed all Track checkpoints with `mel_abi_migration.checkpoint`
  and `mel_scopes.units`: **135** Rust ABI roots (**139** closure declarations)
  and **128** other scoped units matched. Both migration artifacts matched
  their full SHA-256 pins and main.
- A fresh build from `git archive 19429bc1 native` matched the production facade
  byte-for-byte (`cmp`). `nm -D --defined-only` and `readelf -d` confirmed the
  identical dynamic export set (380 `AMS_MEL_0.1` functions, matching the map)
  and SONAME `libams_mel_c.so.0`.
- The serialized final-commit gate driver is `$R/final.sh`: policy, coverage
  and delta, two clean report generations, `make check`, `make test-rust`,
  `make test-python`, pinned Cargo fmt/clippy and strict safe-crate Rustdoc,
  then separate pinned `docs_ci.py build` and `verify` invocations (as above,
  verification uses the manifest SHA-256). The default native, Ada and Cargo
  output directories were set aside before running the final gates. The exact
  final commit/tree, outcomes, documentation manifest SHA-256, hosted state
  and GitHub integration comparison are recorded on PR #332 to avoid
  self-referential identities in this file.
