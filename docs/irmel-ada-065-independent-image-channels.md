# IRMEL-ADA-065 — Independent multichannel Image interoperability

This SDK-free qualification extends [IRMEL-ADA-064](irmel-ada-064-image-profile-interoperability.md)
using the same executable, recording receiver, and provider Buffer debugger
check. It covers ordinary, one-band, registered-host Images through the public
Ada API. It does not model a sensor architecture, select a production
deployment, or qualify hardware. No production or companion source changed.

## Updated profile qualification matrix

| Profile | Agreement | SDK-free evidence |
|---|---|---|
| Mono8 | Tight unsigned octets | 062/064 synthetic witness rerun on this pin |
| Mono10 / Mono14 | Explicit unsigned 10/14-in-16 | Bridge mock only; not admitted by the pinned companion |
| Mono12 | Explicit little-endian, LSB-aligned 12-in-16 | `integers`: product 200, 064 regression |
| **A: Mono16 + Mono16** | Two unsigned little-endian, full-width agreements | `mono-pair` / `mono-pair-reversed`: 300 + 301 |
| **B: Float32 + Float32** | One exact binary32 agreement per product on both sides | `concurrent` / `concurrent-reversed`: 100 + 200; 064 witness now with unequal geometry and rate |
| **C: Mono16 + Float32** | Unsigned full-width for 300; bilateral binary32 for 200 | `mixed` / `mixed-reversed`: 300 + 200 |
| **D: Mono16 singleton** | Unsigned little-endian, full-width | `mono-control`: 300, exactly one discoverable ordinary Image and one source receiver |

All pair cases use one Session and one independently selectable receiver per
product. Reversal swaps which owner opens/enables first, holds a retained lease,
and is disabled/detached first. No replay clock controls the acquisition rate:
the fixtures declare different fixed rates on their products, and the provider
matches the full effective frame configuration against its route. Ada checks
the separately published integration durations, not FPS; the ordinary Image
capability/header does not expose a measured acquisition rate.

## Pins and fixture oracle

- Bridge base `e77a6912f484b4d87d4100c2b557d112f7c0a717`, tree
  `8d39f307bd1a457be4fecc71dbb27c393e3e307a`, contains PR #395 merge
  `02c16dac43bfe7ab6425630279bd5d2a41513f06`.
- Companion [main at qualification][provider]: `49b7f31523e0a5cff5612232d0f3620a5d1d5735`,
  tree `70e857b963c490a718abe6d80ed3a0dc082a409d`. Build its vendored IR MEL
  `8d9224519f12b44e0b28815755c56a32a28d24a0`, Common MEL
  `f6908437d8fd2f7fb69896f9eb9cfd272d10c439`, AMS Math
  `00be45190f0e47d268cece8b8c2f8fb58b5418d2`, and private nlohmann/json
  `55f93686c01528224f448c19128836e7df245f72`. Offline manifest verification
  passed for 120 upstream files and two JSON dependency files. No SDK or fetch.
- The bridge uses the same IR/Common/Math pins and its already locked RF MEL
  `762ce84c5555dd0f3ea66f36b321fecf8839b89f`, AMS VITA
  `8e12a4cd7ac8ea8776d40b9d0b22fc4a22adaad8`, and Boost 1.83.0
  `564e2ac16907019696cdaba8a93e3588ec596062` ([provenance](upstream-provenance.md));
  `native/vendor` tree `f8bd9702a3793a96c0d3c6b2c2a1b6188468c379`.

| Product | Receiver | Size (pixels) | Fixed FPS / integration | Source pitch / minimum span (bytes) | MEL pitch / extent / allocation (bytes) |
|---|---:|---:|---:|---:|---:|
| 300 (Mono16) | 0 | 9 × 4 | 7 / 2 ms | 22 / 84 | 18 / 72 / 93 |
| 301 (Mono16) | 1 | 7 × 5 | 11 / 4 ms | 18 / 86 | 14 / 70 / 109 |
| 100 (Float32) | 0 | 13 × 3 | 10 / 1 ms | 57 / 166 | 52 / 156 / 181 |
| 200 (Float32) | 1 | 11 × 4 | 17 / 3 ms | 49 / 191 | 44 / 176 / 197 |

The [fixture factory][fixture] uses the companion's published `StreamTopology`
and the existing `recording_multistream::Backend`. It reuses the companion's
Float32 cycles and product 300's existing Mono16 cycle. The companion's integer
generator masks other ordinary product IDs, so the fixture supplies only
product 301's padded, owned source vector using the published `FrameLease`
contract and existing recording queue. Its host-endian-independent byte cycle
is `fedc 1234 8001 0abc ffff 4000 0102 1001`, indexed by
`(column + 5 × row + frame_id) mod 8` with zero-based coordinates. The companion
copies and routes all payloads, including 301: no fake MEL listener, alternative
Buffer implementation, or bridge test seam services acquisition. Only source
routes, one source vector, and exact agreement inputs change.

The [Ada witness][witness] checks all UUID bytes and labels at discovery and
attachment, frame ID, product-derived timestamp, ROI offsets, integration time,
representation, and every little-endian byte. Both Mono16 vectors include
values above 4095. Float32 also checks every sample's `Float32_Bits` (including
both zeros, subnormal, infinities and distinct NaN payloads) and typed `1.5`
and `-2.5` without converting non-finite samples. Source padding must not enter
the copied extent. Both storage offsets must be zero and reported provider
capacity must match the separately configured allocation, not the image extent.

Each `Start` registers one bridge-owned host Buffer. The witness acquires an
owned copy and retained leases from each stream, verifies explicit Release
Success/no-op and automatic `Owned_Copy`/`Lease_Finalized` on the right observer,
and checks the peer observer for stray events. B reuses its sole Buffer while
A still holds its original lease; A's payload and bounds remain unchanged. B
also reuses storage after A's `Disable` and successful `Close_With_Result`.
Saved owned frames and bounds are rechecked after closure. The [debugger][gdb]
observes the real companion `HostBuffer` object and distinguishes it by the
expected capacity assigned at init. Release must hit these objects in the
exact order B B A A A A B B (four returns for the singleton); the copied bounds
queries must make no provider address/size/release calls. The Ada API exposes
no addresses. The recording driver uses a bounded condition-variable wait for
the next receiver wait, plus bounded Ada reads and process timeouts. After
Session Close and Shutdown, each chosen source must have started/retired
exactly once with no live receiver, pending frame, or retained source lease;
the device must have opened/closed exactly once.

The client rejects a contradictory Mono12 depth against each Mono16 product,
and wrong UUID, same UUID/wrong label, and wrong expected order against each
Float32 product. It checks the second product while the first is enabled, then
opens the second correctly in the same Session. Independently, the provider
rejects a missing Float32 peer agreement, a wrong order on either Float32
product, and a wrong Float32 order in the mixed topology. Its contract rejects
the whole Session at `Control::init`; there is no claim that discovery or the
Mono16 route survives that failed init. Admitted integer products advertise
their explicit source representation; the provider agreement list is reserved
for Float32. Neither `Mono` nor storage width supplies an encoding.

## Reproduction

Use separate clean checkouts of bridge and companion at the stated pins (for
bridge test code, the commit containing this document). Use GCC/GNAT 14.2,
GNATformat 26.0.0 (Alire's pinned Linux archive SHA-256
`0b48324da93001db700ca8e4e38b057499f4e4893ac917a4bac9477ef585d955`),
GPRbuild, CMake, and optionally unstripped Linux x86-64 SysV GDB for attribution.
Use a disposable build root outside both repositories. `bridge`, `provider`
and `q` below are absolute paths; start in the bridge worktree. Run the shell
with `set -eu`. Preserve each invocation's combined output and status as
separate `.log` and `.done` files, including failures.

```sh
python3 "$provider/scripts/vendor_upstream.py" --verify
python3 "$provider/scripts/verify_json.py"
cmake -S "$provider" -B "$q/provider" -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=ON -DGIGE_MEL_BUILD_EXAMPLES=OFF
cmake --build "$q/provider" -j 4 --target gige_mel_provider \
  provider_multistream_tests synthetic_multistream_tests pixel_representation_tests
ctest --test-dir "$q/provider" -j 2 --output-on-failure \
  -R '^(provider_multistream|provider_deployment_image_agreements|synthetic_multistream|pixel_representation_contract)$'
cmake -S "$bridge/native" -B "$bridge/native/build" \
  -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=OFF
cmake --build "$bridge/native/build" -j 4 --target ams_mel_c
cmake -S "$bridge/native" -B "$bridge/native/build-tests" \
  -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=ON
cmake --build "$bridge/native/build-tests" -j 4 --target test_ir_stream \
  test_ir_frame_storage_bounds test_ir_buffer test_channel_buffer_registration test_ir_channel_lifecycle
ctest --test-dir "$bridge/native/build-tests" -j 2 --output-on-failure \
  -R '^(ir_(stream_contract|float32_contract|frame_release_result|frame_storage_bounds_|image_automatic_release_|unpacked_|buffer_(foundation|addresses_)|channel_lifecycle_(image|unpacked|float32))|channel_buffer_registration_(image|acquisition)_)'

fixture() {
  c++ -std=c++20 -g -fPIC -shared -pthread -Wall -Wextra -Wpedantic -Werror \
    -I"$provider/include" -isystem "$provider/tests/support" \
    -isystem "$provider/third_party/ir-mel/include" \
    -isystem "$provider/third_party/common-mel/include" \
    -isystem "$provider/third_party/ams-math/include" \
    "$bridge/native/tests/manual/gige_image_profiles_factory.cpp" \
    -Wl,--no-as-needed -Wl,-z,defs "$@" -lgige_mel_provider
}
fixture -O2 -L"$q/provider" "-Wl,-rpath,$q/provider" -o "$q/libgige_image_profiles.so"
make format-ada
make check-ada-format
export GPR_PROJECT_PATH="$bridge/native:$bridge/ada"
gprbuild -p -j3 -P "$bridge/ada/tests/ams_mel_tests.gpr" \
  ams_mel_ir_gige_image_profiles_example.adb \
  -largs -L"$q" "-Wl,-rpath,$q" -lgige_image_profiles
example="$bridge/ada/tests/bin/ams_mel_ir_gige_image_profiles_example"
positive='integers mono-control mono-pair mono-pair-reversed concurrent concurrent-reversed mixed mixed-reversed'
negative='missing-agreement wrong-agreement wrong-peer-agreement mixed-wrong-agreement'
for mode in $positive $negative; do
  timeout 30 "$example" "$q/libgige_image_profiles.so" "$mode"
done
for mode in $positive; do
  timeout 45 gdb -q -nx -batch -x "$bridge/native/tests/manual/gige_image_profiles_bounds.gdb" \
    --args "$example" "$q/libgige_image_profiles.so" "$mode"
done
```

To repeat the focused ASan+UBSan lanes, use separate Release trees:

```sh
cmake -S "$provider" -B "$q/provider-sanitized" -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=ON -DGIGE_MEL_BUILD_EXAMPLES=OFF \
  -DGIGE_MEL_SANITIZERS=address,undefined -DCMAKE_CXX_FLAGS=-fno-sanitize-recover=all
cmake --build "$q/provider-sanitized" -j 3 --target gige_mel_provider \
  provider_multistream_tests pixel_representation_tests
cmake -S "$bridge/native" -B "$q/bridge-sanitized" -DCMAKE_BUILD_TYPE=Release \
  -DAMS_MEL_BUILD_TESTS=ON -DAMS_MEL_TEST_SANITIZER=address,undefined
cmake --build "$q/bridge-sanitized" -j 3 --target test_ir_stream test_ir_frame_storage_bounds
export ASAN_OPTIONS=detect_leaks=1:abort_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
ctest --test-dir "$q/provider-sanitized" --output-on-failure \
  -R '^(provider_multistream|provider_deployment_image_agreements|pixel_representation_contract)$'
ctest --test-dir "$q/bridge-sanitized" --output-on-failure \
  -R '^ir_(stream_contract|float32_contract|frame_release_result|frame_storage_bounds_)'
mkdir -p "$q/fixture-sanitized"
fixture -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer \
  -L"$q/provider-sanitized" "-Wl,-rpath,$q/provider-sanitized" \
  -o "$q/fixture-sanitized/libgige_image_profiles.so"
for mode in $positive $negative; do
  timeout 30 env LD_PRELOAD="$(c++ -print-file-name=libasan.so)" \
    LD_LIBRARY_PATH="$q/fixture-sanitized:$q/bridge-sanitized/lib" \
    "$example" "$q/fixture-sanitized/libgige_image_profiles.so" "$mode"
done
```

For the existing Ada regressions, use the same `gprbuild` command without
`-largs`, and build `ams_mel_ir_<name>_example.adb` for `float32`, `unpacked`,
`channel_lifecycle`, `frame_storage_bounds`, `release_result`, `image_buffer`
and `automatic_release`. Pass the separate mock DSO
`$bridge/native/build-tests/test-providers/libmock_ir_provider.so` to each.
For `automatic_release` use the eight modes and matching facade/failpoint
selection in [`scripts/test_ada.sh`](../scripts/test_ada.sh). Resolve the
production facade for the other six examples. For the existing Mono8 witness,
build `ams_mel_ir_gige_storage_bounds_example.adb` in that same GPR project
and pass `$q/provider/libgige_mel_provider.so` with
`GIGE_MEL_DEPLOYMENT_CONFIG="$provider/examples/deployment.json"`.
In the following ABI check,
`baseline` is the absolute path of a separate checkout of the exact base.

```sh
cmake -S "$baseline/native" -B "$q/bridge-baseline" \
  -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=OFF
cmake --build "$q/bridge-baseline" -j 4 --target ams_mel_c
lib=libams_mel_c.so.0.1.0
cmp "$q/bridge-baseline/lib/$lib" "$bridge/native/build/lib/$lib"
nm -D --defined-only "$bridge/native/build/lib/$lib" | grep -c '@@AMS_MEL_0.1'
readelf -d "$bridge/native/build/lib/$lib" | grep SONAME
PYTHONPATH="$bridge/python" AMS_MEL_NATIVE_LIB="$bridge/native/build/lib/$lib" \
  python3 -m unittest discover -s "$bridge/python/tests" -p 'test_abi*.py'
(cd "$bridge/rust" && CARGO_TARGET_DIR="$q/cargo" \
  AMS_MEL_NATIVE_LIB_DIR="$bridge/native/build/lib" \
  cargo test --locked --offline -j 3 -p ams-mel-sys)
make check-ada-docs-changed
```

In a **fresh** worktree of the committed candidate with refreshed
`origin/main`, run `MEL_BASE=origin/main make -j1 qualify-policy` (consolidated
IR/MEL coverage controls, strict current-tree validation, policy controls,
exact-base delta and verified reports). The shorter exact-tree replay for an
evidence-only documentation commit is `MEL_BASE=origin/main make -j1
qualify-mel-api-coverage`. Neither command uses the runtime build directories.

## Local qualification results

| Check | Result |
|---|---|
| Compiled public Ada / pinned recording factory | 12/12 modes on the first run (eight delivery, four provider rejections); 35/35 further runs of the seven matrix modes. No provider drops, rejected payloads, callback or receiver failures in positive modes. |
| Real-provider Buffer debugger oracle | 8/8 first run. Seven bounds windows and eight returns per pair; three/four for the singleton; six/eight for `integers`. No address, size or release calls during bounds queries. A changed mixed-case expected order with the same total and per-product counts failed as intended. |
| Native C11 and companion contract checks | 116/116 focused bridge tests and 4/4 companion tests. |
| Focused GCC ASan+UBSan with leak detection | 13/13 bridge and 3/3 provider native tests; 12/12 witness modes with the C++ fixture, provider and facade instrumented. The Ada executable was not ASan-instrumented; it used the instrumented DSOs with the ASan runtime preloaded. No full sanitizer campaign was repeated. |
| Existing compiled Ada examples | 15/15: Float32, unpacked, Image lifecycle, bounds, explicit release, application Image Buffer, eight automatic release modes, and SDK-free synthetic Mono8. |
| ABI checks | 98 Python ABI tests and 75 Rust sys tests passed. Release production bridge DSO byte-identical to exact main (SHA-256 `8c655d1747a96ca7e32c7431be8151dc1e69f807cf84d54905aa628fd808b7d0`); **405** `AMS_MEL_0.1` exports and SONAME `libams_mel_c.so.0`, zero delta. Companion Release DSO SHA-256 `ad56a7c131331368d0da76018a7c64f405563a7c5c787eebee912072a19d2f8a`. |
| Source controls | Pinned `make format-ada` and `make check-ada-format`, `make check-ada-docs-changed` (no changed public declarations), dependency/workflow integrity, final newlines, and `git diff --check` passed. |
| Strict integrated coverage and exact-main history delta | `make check-mel-api-coverage-current` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. One source-only record; zero declaration, denominator, exclusion, status, qualification, or limitation changes. |

First-attempt logs and `.done` exit-status markers are retained separately in
`/home/zboll/git/ams-irmel-ada-065-evidence` on the qualification host. The first
native CTest invocation over-selected lifecycle/registration cases (266
selected, 209 passed, 57 not run because the lifecycle target was not built).
The recorded 116-case run builds that target and selects the relevant cases.
The first formatter command exceeded the caller's 30-second tool timeout;
running the same pinned targets in a logged background job completed. The
first documentation source check found missing final newlines in the two new
evidence files; the next run after fixing them passed. No first-attempt
witness, debugger, or sanitizer failure was discarded.

## Coverage and remaining upstream dependencies

The integrated baseline is **76/84 operations, 114/117 representations,
56/56 inherited exposures**. This is one source-only qualification record;
all semantic classifications, limits, qualification classes, denominators
and exclusions stay fixed. No declarations or production ABI records,
functions, enums, ownership, or symbols are added or changed.

Separate upstream dependencies remain: MEL does not describe scalar encoding,
byte order, arbitrary layouts, or readable storage extent for ordinary Images;
the checked host profile must be agreed out of band. There is no generic
listener/flag/identity attachment contract ([060](irmel-ada-060-attachment-configuration-contract.md)),
nor permission to infer callback quiescence from detach. Buffer observation and
release remain scoped to checked storage and supported checkouts. The pinned
StackedImageListener ordinary callback is a no-op; its stack callback lacks
the payload layout, extent, and checkout/reuse contract needed for stack pixels.
`TempPoint::tempError` remains inaccessible on receive, also limiting
`NUC_TempData`. None of these are barriers to the four tested configurations.

Physical capture, runtime rate control or measured arrival cadence, arbitrary
camera configurations, read access beyond the checked image extent, packed
formats, UInt32, multi-band and StackedImage payloads, GPU and RDMA are excluded.
Independent manual review should check the representation agreements, the
source-to-callback routing/independent progress, and the release oracle.

[provider]: https://github.com/zackboll/ams-gra-gige-mel-provider/tree/49b7f31523e0a5cff5612232d0f3620a5d1d5735
[fixture]: ../native/tests/manual/gige_image_profiles_factory.cpp
[witness]: ../ada/tests/src/ams_mel_ir_gige_image_profiles_example.adb
[gdb]: ../native/tests/manual/gige_image_profiles_bounds.gdb
