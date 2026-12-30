# IRMEL-ADA-067 — Selective Image metadata

```ada
Queue : Metadata.Metadata_Stream :=
  Metadata.Open
    (Stream, Queue_Capacity => 2,
     Selection => [Metadata.Bad_Pixel_List_Event => True, others => False]);
```

`Metadata_Selection` is indexed by `Metadata_Kind`. The three other choices
are `Line_Of_Sight_Report_Event`, `Line_Of_Sight_Euler_Event` and
`Navigation_Response_Event`. The two-argument Open still registers all four
in that order (BadPixelList first). Both overloads share one registration
attempt per attached or running Image stream. An empty selection does not
consume it. The first requested refusal or exception raises the existing
`Provider_Error`, stops registration and publishes no owner. Previously
installed callbacks may still be invoked; their shared state is inactive and
no provider unregistration is assumed. Close the Image and attach a new one
to make a new attempt. Metadata Close does not stop Image acquisition.

The only new ELF export is `ams_mel_ir_image_metadata_open_v2@@AMS_MEL_0.1`.
Its `uint32_t` mask uses 1/2/4/8 in legacy order; zero or any unknown bit is
rejected before provider dispatch. There are no ABI layout, SONAME, existing
signature or symbol version changes. Python ctypes and Rust sys declarations
are raw only. NUC, CameraCommandResp, OpticalDistortionMap and quaternion
owners are unchanged. The same FIFO, counters, copies and timeout/stop
semantics apply. A successfully delivered empty defect list is a tagged value,
not a timeout, absent capability or refusal. No correction, coordinate
conversion or calibration is performed.

## Exact-main baseline and coverage

- Bridge main: `14b65ea5268e70a56915b97ce7d40ba565278a1e` (tree
  `ad67ab0a93b81964d1a6e72688371b95f98aacb0`), including PR #401 merge
  `0eb61fdae65efb08e4820a4c8c6ced1dda9c378d`.
- SDK-free companion: [PR #104 merge](https://github.com/zackboll/ams-gra-gige-mel-provider/pull/104),
  `452075e33399ff80089dcd83515b2d09d35363a9` (tree
  `d8a0fd39a1e32fb85dfddce9288dc72f7c01a22f`). No companion changes or private
  provider transport dependencies. The test fixture links the unmodified SDK-free
  library; only source facts and deterministic camera input are supplied by it.
- IR MEL pin `8d9224519f12b44e0b28815755c56a32a28d24a0`: the four selected
  `ImageChannel::registerMetadataCallback` overloads and all value facades were
  already represented. No coverage promotion: Ada IR operations **76/84**,
  representations **114/117**, inherited exposures **56/56**. The task-owned
  source record changes no decisions, exclusions, or qualification classes.
  Real-provider evidence describes this fixture, not universal behavior.

## Qualification commands

Run from the isolated bridge worktree `b=$PWD`. Set `q` to an absolute
external log/build directory and `p=$q/provider` to the pinned companion
checkout. Keep each run's output and status separately.

```sh
make format-ada check-ada-format check-ada-docs-changed
cmake -S "$b/native" -B "$b/native/build-tests" -DCMAKE_BUILD_TYPE=Release \
  -DAMS_MEL_BUILD_TESTS=ON
cmake --build "$b/native/build-tests" -j5
ctest --test-dir "$b/native/build-tests" -j5 --output-on-failure
make test-ada
make check-mel-api-coverage
MEL_BASE=origin/main make check-mel-api-coverage-delta
```

For each of `san=address,undefined` and `san=thread`, set `tree` to a fresh
absolute build directory. Qualify only the changed C contract, using the
existing CMake instrumentation and result validator:

```sh
CC=clang-19 CXX=clang++-19 cmake -G Ninja -S "$b/native" -B "$tree" \
  -DCMAKE_BUILD_TYPE=Debug -DAMS_MEL_BUILD_TESTS=ON -DAMS_MEL_TEST_SANITIZER="$san"
cmake --build "$tree" -j4 --target test_ir_image_metadata
selection='^ir_image_metadata_contract$'
ctest --test-dir "$tree" -N --show-only=json-v1 > "$tree/inventory.json"
status=0
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
  TSAN_OPTIONS=halt_on_error=1 ctest --test-dir "$tree" --output-on-failure \
  --output-junit "$tree/result.xml" -R "$selection" || status=$?
python3 "$b/native/scripts/validate-sanitizer-results.py" "$tree/inventory.json" \
  "$selection" "$tree/result.xml" "$status" required
```

The SDK-free witness uses the companion recording backend's fixed products
100 (Mono8), 300 (Mono16), and 200 (Mono12). The first two share a receiver but
have distinct defect facts. Product 200 is either explicitly empty or unknown,
depending on the run. The fixture supplies no LOS source and composes a
device-wide navigation sink with the static-defect source. The pinned provider
rejects fixed-product NavigationReportResp registration on such devices rather
than routing an untargeted report across products. The Ada witness asks for each
unsupported overload on a fresh Image and checks the registration-specific diagnostic,
outside cleanup.
Requested BadPixelList alone succeeds with these unsupported overloads omitted.
It checks every copied defect field, exact ordinary Mono8 pixels before and after
metadata Close, drain after Image Close, and copied lists after Session Close.

```sh
cmake -S "$p" -B "$q/provider-build" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
cmake --build "$q/provider-build" -j4
cmake -S "$b/native" -B "$b/native/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$b/native/build" -j4
c++ -std=c++20 -g -O2 -fPIC -shared -pthread -Wall -Wextra -Wpedantic -Werror \
  -I"$p/include" -isystem "$p/tests/support" \
  -isystem "$p/third_party/ir-mel/include" -isystem "$p/third_party/common-mel/include" \
  -isystem "$p/third_party/ams-math/include" \
  "$b/native/tests/manual/gige_image_defects_factory.cpp" -Wl,-z,defs \
  -L"$q/provider-build" "-Wl,-rpath,$q/provider-build" -lgige_mel_provider \
  -o "$q/libgige_image_defects.so"
GPR_PROJECT_PATH="$b/native:$b/ada" gprbuild -p -j5 -P "$b/ada/tests/ams_mel_tests.gpr" \
  ams_mel_ir_gige_image_defects_example.adb -largs -L"$q" "-Wl,-rpath,$q" -lgige_image_defects
for mode in defects-empty defects-absent; do
  timeout 30 "$b/ada/tests/bin/ams_mel_ir_gige_image_defects_example" \
    "$q/libgige_image_defects.so" "$mode" || exit "$?"
done

PYTHONPATH="$b/python" AMS_MEL_NATIVE_LIB="$b/native/build/lib/libams_mel_c.so.0" \
  python3 -W error -m unittest discover -s "$b/python/tests" -p 'test_abi*.py' -v
AMS_MEL_NATIVE_LIB_DIR="$b/native/build/lib" CARGO_TARGET_DIR="$q/cargo" \
  cargo test --manifest-path "$b/rust/Cargo.toml" -p ams-mel-sys
```

Compare independent Release production builds of refreshed main and the
candidate with `nm -D --defined-only` (sorted `ams_mel_*` versioned names)
and `readelf -d` (SONAME). No physical camera, SDK, or deployment backend
was used. Independent manual review is required.

## Qualification ledger

Local logs, exit markers, sanitizer JUnit and inventories, and versioned export
lists were retained outside the worktree in `/home/zboll/git/ams-irmel-ada-067-qa`.

| Gate | Result |
| --- | --- |
| Release CTest | 1,683/1,683 passed, including the compiled C11 Image metadata contract. The matrix covers all 15 nonempty masks, exact per-family registration records, legacy all-family registration, invalid masks without consuming registration, cross-entry-point one-shot, synchronous FIFO/drop, partial refusal, exception, and late delivery after close. |
| Ada regression and compiled examples | `make test-ada` passed, including the selective Image metadata suite in the Ada smoke executable and the existing compiled public examples. |
| Clang 19 ASan/UBSan and TSan | The same focused CTest case passed 1/1 in each isolated build. Existing sanitizer validation confirmed no skipped tests or diagnostics; ASan leak detection enabled. |
| Pinned SDK-free companion | 120 pinned headers verified offline. The compiled public Ada witness passed both `defects-empty` and `defects-absent` against the unmodified Release provider. |
| Cross-language ABI | 99 Python and 75 Rust sys tests passed. Exact-main comparison: all 1,458 existing C declaration/context units unchanged; 405 → 406 exports with only `ams_mel_ir_image_metadata_open_v2@@AMS_MEL_0.1` added; SONAME `libams_mel_c.so.0` unchanged. |
| GNATformat and GNATdoc | Format and changed-public-annotation gates passed (two declarations inspected, zero invalid annotations). Built `docs_api.gpr` with `gprbuild -p -u -c -gnatc`; GNATdoc 26.0.0 trailing/public HTML rendered both declarations and the selection parameter prose. |
| Exact-main coverage delta | Zero classification, denominator, exclusion, qualification, or limitation changes. |

Retained development failures are not qualification passes: initial test
compiles exposed the pinned BadPixelList constructor's lvalue requirement,
an Ada single-literal comparison warning, and a Rust probe spelling error.
The cross-language checks also caught an outdated Rust export count and a
missing Python expected vector entry. The initial witness assumed the
recording backend combined static defects with a device navigation sink; it
actually selects a single device variant. The final fixture composes the two
published interfaces, and all three registration-refusal controls now reach
the intended diagnostic. None of these results is attributed to a baseline
regression. The ordinary Alire GNATdoc invocation did not generate a usable
result; the repository documentation project and pinned GNATdoc were used.

### R1 — Rust ABI policy inventory correction

The original [hosted `policy-mel (3)` job][r1-failure] failed in
`AbiDeclarations.test_production_imports_match_their_identities` with
`AssertionError: 406 != 405`. The initial local full coverage-policy run
finished with the same failure; its consolidated coverage-only pass did not run
that policy test. Both original results are retained. R1 changes only the fixed
production count in `scripts/test_mel_rust_abi.py` from 405 to 406. The
identity, export-map, duplicate, alias, linkage and compatibility controls
are unchanged. No other active production assertion on the PR needed an update;
historical fixtures and records are unchanged.

The branch merged refreshed main `02fe3406d64c4ca61343482d6bcd02efee45eb1f`
(including #394 and #404) without conflicts. Main still has 405 production
exports. The Rust imports and version maps match the retained production ELF
inventories exactly: only `ams_mel_ir_image_metadata_open_v2@@AMS_MEL_0.1`
is added. All 1,458 pre-existing C declaration/context units and 1,377 existing
Rust ABI declaration closures are unchanged, and the SONAME remains
`libams_mel_c.so.0`. The integration preserves all 1,642 normalized CMake
commands across the upstream native test-registration split. R1 did not rerun
the existing runtime, companion-provider or sanitizer campaigns.

| R1 gate | Result |
| --- | --- |
| `python3 -B -W error -m unittest discover -s scripts -p test_mel_rust_abi.py -v` | 14/14 passed, including identity and export-map parity and the negative duplicate, alias and linkage controls. |
| `MEL_BASE=origin/main MEL_POLICY_WORKERS=2 make qualify-policy` | Passed at `4eb869788ecb695ed34ac2c11eb06460379d2ebd` before the ledger-only commit: 103 IR controls, 152 MEL controls (76 per shard), remaining policy and documentation controls, strict integrated coverage validation, exact-main delta and report generation. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed against refreshed main with zero semantic changes. Ada IR remains 76/84 complete operations, 114/117 complete representations and 56/56 complete inherited exposures. |
| `make check-ada-format`, `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`, `python3 -B scripts/check_final_newlines.py`, `python3 -B scripts/check_doc_source_integrity.py`, `git diff --check` | Passed. GNATformat retained its GPR warning about the source-free imported C project. |

R1's local logs and exact-main delta are retained in
`/home/zboll/git/ams-irmel-ada-067-qa/r1`. The original passing Python ABI
and two-mode witness runs are `python-abi-r2.log` and `witness-r2.log` in the
parent QA directory; the earlier failed runs remain there separately.
Independent manual technical re-review is required.

[r1-failure]: https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51984469679/job/160728257573
