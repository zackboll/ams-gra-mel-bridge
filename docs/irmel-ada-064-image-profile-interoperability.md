# IRMEL-ADA-064 — GigE Image profile interoperability

This is SDK-free interoperability qualification of ordinary, one-band,
registered-host Images through the existing Ada API. It is not physical
two-color qualification, an extension to the admitted storage domain, or an
upstream API fidelity claim. No production, public declaration, vendor,
companion repository, or ordinary build input changed.

| Profile | Bridge support | Provider agreement | SDK-free qualification | Physical qualification |
|---|---|---|---|---|
| Mono8 | Existing tight unsigned one-band path | `mono8`, octets | IRMEL-ADA-062 witness rerun on this pin, 64 × 48 | Not performed |
| Mono10 | Explicit unsigned 10-in-16 | No admitted `mono10` profile on this pin | Bridge mock regression only | Not performed |
| Mono12 | Explicit unsigned 12-in-16 | `mono12`, little endian, LSB aligned | Recording product 200 | Not performed |
| Mono14 | Explicit unsigned 14-in-16 | No admitted `mono14` profile on this pin | Bridge mock regression only | Not performed |
| Mono16 | Explicit unsigned 16-in-16 | `mono16`, little endian, full width | Recording product 300 | Not performed |
| Float32 | Explicit IEEE binary32, channel and order agreement | Explicit per-product `b::float32`; little endian only on this pin | Recording products 100 and 200; signed zero, subnormal, infinities and NaN payloads included | Not performed |
| Concurrent Float32 products | Two independently attached ordinary Image owners in one Session | Both products explicitly agreed, one receiver per route | Matching geometry, different channel IDs and payloads; B receives while A's lease is held and after A is disabled and closed | Not performed |

## Contracts and pin

- Bridge main: `5494c97ecc29b7009ed072ef86dc34aa9b5e287e`
  (tree `773ba4bcba740f22ada67f20052f4e192a2872be`), inclusive of IRMEL-ADA-062,
  IRMEL-ADA-063, RUST-IR-056 and NATIVE-QA-010A. The only open PR observed
  during setup, PY-MEL-053 (#388), touched Python BufferFlag evidence and
  coverage tooling, not these fixture paths or scoped source units.
- GigE provider: [`3703419ce265b40018ec0b6b7850660498be12b1`][provider]
  (tree `60253b87ae0ebd76f8329ee618b64e338e07185c`), the refreshed companion
  `main`; production provider DSO SHA-256
  `ee4bac7e2e9e9fd12f977b65ad87ea2863757889f9fee3fd33f71bb689975f3c`
  for the local GCC 14.2 Release build. Provider and bridge use the pinned
  IR MEL revision `8d9224519f12b44e0b28815755c56a32a28d24a0`.
- The [provider contract][pixels] admits normalized Mono8/12/16 and, with a
  bilateral agreement, binary32. Its committed `recording_multistream_backend.hpp`
  offers `topology()` and `mixed_topology()` with deterministic frame patterns
  and padded source rows. The driver does not replace descriptors or generate
  bytes; the provider compacts rows into the registered host destination and
  the witness checks that no source row padding enters the copy. The existing
  SDK-free synthetic backend is separately exercised by Mono8 and the
  companion `synthetic_multistream` regression. No SDK, camera, or device
  address is used.
- IRMEL-ADA-049 supplies `Image.Open` with an independent `Float32_Agreement`
  and expected order; `Float32_Bits` preserves all bits and `Float32_Value`
  is used only on finite encodings. Neither MEL `Mono` nor 32 bits proves
  Float32. The other `Image.Open` overload uses `Acquisition_Agreement` with
  explicit integer depth, order, and significant-bit placement; 16-bit
  storage does not prove Mono12. `Discovery.Capabilities`, `Channel.Channel_ID`
  and `Image.Capabilities` copy and confirm product identity and geometry.
- `Image.Receive` yields an owned `Full_Frame`; `Image.Acquire_Frame` yields a
  retained `Frame_Lease`. Both expose `Representation` and `Alignment` and
  copy the image extent, not the Buffer capacity. IRMEL-ADA-052's standalone
  `IR.Buffer.Observe_Addresses` is distinct from IRMEL-ADA-062's copied
  `Image.Storage_Bounds` on a retained ordinary lease, selected in the
  IRMEL-ADA-061 storage-contract audit. IRMEL-ADA-053 and IRMEL-ADA-057A supply
  `Close_With_Result` and `Observe_Automatic_Releases`/`Poll` respectively.

## Reference vectors and lifecycle

The [compiled Ada witness][ada] uses only public Ada packages to interact
with the bridge. Its two test-only C imports inject a recording frame and
mark a query window; neither is a bridge call. The [fixture factory][factory]
composes the pinned provider with its unchanged recording backend; its
`getControl` and `getBuffer` come from the linked production provider DSO.
The following identities are verified as **all 16 UUID bytes and label** in
discovery and after attachment. For the UUID, `49` is byte 0, short ID bytes
are at positions 14–15, and all intervening bytes are zero.

| Channel label | UUID suffix (hex) | Geometry | Source row pitch → published pitch | Allocation / reported capacity / Buffer offset / image offset / extent |
|---|---|---|---|---|
| `image-profiles/image/200` | `00 c8` | 10 × 3 | 26 → 20 | 79 / 79 / 0 / 0 / 60 |
| `image-profiles/image/300` | `01 2c` | 9 × 4 | 22 → 18 | 93 / 93 / 0 / 0 / 72 |
| `float-profiles/image/100` | `00 64` | 13 × 3 | 57 → 52 | 181 / 181 / 0 / 0 / 156 |
| `float-profiles/image/200` | `00 c8` | 13 × 3 | 57 → 52 | 197 / 197 / 0 / 0 / 156 |

Mono12 frames 1864/3229/5960/7325 alternate literal tables starting with
`0000 0011 0022` and `0fff 0010 0021` (hex). Mono16 frames 20/21/30/31
alternate phases 0/1 of the ten literal words including `1000`, `8000` and
`ffff`. Float32 A frames 26/27/39/40 use phases 0/1/0/1; B frames
26/27/28/40 use phases 5/6/7/6. With zero-based row `r` and column `c`, the
Mono16 and Float32 literal tables use `(c + 3*r + phase) mod cycle length`.
For example A frame 26 begins `00000000 80000000 3f800000`; B frame 26 begins
`c0200000 00000001 00800000`. Compare every byte to little-endian serialized
reference words, and every Float32 sample's bits separately to the reference
word. Finite-value checks use the separate literals `1.5` and `-2.5`.
The matched frame ID on both channels deliberately does not identify the
product by itself: timestamps, layout agreement, allocation sizes and bytes
provide independent routing checks. Copies are rechecked after owner closure.

Exactly one destination per channel makes every subsequent accepted delivery
proof of reuse, not selection of another Buffer. Both explicit success and
automatic `Owned_Copy`/`Lease_Finalized` are followed by reuse; a second
explicit close returns `No_Operation`, with no observer event. The provider
driver waits for the next receiver wait and checks the delivery count and
zero rejects, no-buffer drops, callback failures and stream failures. The
concurrent scenario checks no misattributed observer events and compares both
saved bounds after subsequent acquisitions and closure. In all profiles,
sensor offsets differ from storage offsets; positive image offsets and
capacity smaller than allocation remain covered by the existing mock, not
invented for the GigE `HostBuffer`. Refusal, exception, uncertain ownership and
one-shot retention are exercised by existing regressions, not injected into
the companion Buffer.

The client rejects wrong UUID, wrong label with matching UUID, and a
contradictory order. Two separate Session attempts reach `Control::init`
and fail before discovery with missing or wrong-endian provider agreements.
The successful run uses the same backend with both agreements present. The
bridge does not independently discover or certify the provider encoding.

## Reproduction

The shell variables below resolve to absolute paths. Use a clean bridge
worktree and a separate, detached provider worktree at the pin above. This
opt-in build does not affect the ordinary provider-free test targets. The
companion Release build used `BUILD_TESTING=ON`, examples off, and defaults
for SDK options (all off). Use CMake/GCC 14.2, GNAT 14.2 and pinned GNATformat;
limit builds to the job counts shown and `ctest` to two workers.

```sh
bridge=$(pwd -P)
# Set provider to the absolute path of the pinned companion checkout.
q="$bridge/build/qualification"
mkdir -p "$q"
cmake -S "$bridge/native" -B "$bridge/native/build" \
  -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=OFF
cmake --build "$bridge/native/build" -j 3
cmake -S "$provider" -B "$q/provider" \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DGIGE_MEL_BUILD_EXAMPLES=OFF
cmake --build "$q/provider" -j 2 --target gige_mel_provider \
  provider_multistream_tests synthetic_multistream_tests pixel_representation_tests
ctest --test-dir "$q/provider" -j 2 --output-on-failure \
  -R '^(provider_multistream|provider_deployment_image_agreements|synthetic_multistream|pixel_representation_contract)$'
c++ -std=c++20 -O2 -g -fPIC -shared -pthread -Wall -Wextra -Wpedantic -Werror \
  -I"$provider/include" -isystem "$provider/tests/support" \
  -isystem "$provider/third_party/ir-mel/include" \
  -isystem "$provider/third_party/common-mel/include" \
  -isystem "$provider/third_party/ams-math/include" \
  "$bridge/native/tests/manual/gige_image_profiles_factory.cpp" -L"$q/provider" \
  -Wl,-rpath,'$ORIGIN/provider' -Wl,--no-as-needed -lgige_mel_provider \
  -Wl,-z,defs -o "$q/libgige_image_profiles.so"
make format-ada check-ada-format
GPR_PROJECT_PATH="$bridge/native:$bridge/ada" gprbuild -p -j3 \
  -P "$bridge/ada/tests/ams_mel_tests.gpr" ams_mel_ir_gige_image_profiles_example.adb \
  -largs -L"$q" "-Wl,-rpath,$q" -lgige_image_profiles
example="$bridge/ada/tests/bin/ams_mel_ir_gige_image_profiles_example"
for mode in integers concurrent missing-agreement wrong-agreement; do
  timeout 30 "$example" "$q/libgige_image_profiles.so" "$mode" || exit 1
done
for mode in integers concurrent; do
  timeout 45 gdb -q -nx -batch \
    -x "$bridge/native/tests/manual/gige_image_profiles_bounds.gdb" \
    --args "$example" "$q/libgige_image_profiles.so" "$mode" || exit 1
done
```

The [GDB check][gdb] (Linux x86-64 SysV, unstripped provider DSO) breaks on
the actual `HostBuffer` getters and `release`; it requires their breakpoints
to be exercised outside the marked windows and none inside. This verifies
the two `Storage_Bounds` calls per window against the companion itself,
complementing the mock's exact admission getter counts. It also counts real
provider releases, not just results reported by the facade.

## Local qualification results

| Check | Actual result |
|---|---|
| Ada/GigE commands above | All four modes passed; ten further runs of each passed (40/40). Both delivering modes published eight frames with no rejects, no-buffer drops, callback failures, or stream failures; each completed Session shutdown. |
| GDB bounds/release check | Both modes exited zero. Integer: 6 windows; concurrent: 7. Each mode observed 18 Buffer-address calls, 8 image-address calls, 12 size calls and 8 releases in total; none inside a bounds window. A temporary wrong window-count expectation exited nonzero as intended. |
| Provider CTest command above | 4/4, including the companion's independent native multistream and deployment-agreement witnesses. |
| Bridge C11 acquisition, Buffer and release regressions | 50/50, using the Release test facade and the CTest selection below. |
| Existing compiled Ada examples | 13/13 using the same GPR project: Float32, unpacked, frame storage bounds, explicit release result, all eight automatic-release modes, and the Mono8 GigE storage-bounds example. Mock failpoints `snapshot-cleanup` and `unattempted` used the test facade as in `scripts/test_ada.sh`; the other examples used production. For Mono8, `GIGE_MEL_DEPLOYMENT_CONFIG` pointed at the companion's unchanged `examples/deployment.json`. |
| Cross-language ABI | `PYTHONPATH=python AMS_MEL_NATIVE_LIB=<production-lib> python3 -m unittest discover -s python/tests -p 'test_abi*.py'`: 98/98. In `rust/`, `AMS_MEL_NATIVE_LIB_DIR=<production-libdir> cargo test --locked --offline -j 3 -p ams-mel-sys`: 75/75. `nm -D --defined-only` and `readelf -d` on the isolated main and task Release builds agree: 405 versioned exports (`AMS_MEL_0.1`), SONAME `libams_mel_c.so.0`, zero delta. The two DSOs were byte-identical. |
| Existing Python Float32 regression | `python3 -m unittest discover -s python/tests -p test_ir_image_float32.py` with the production facade and test mock: 15/15. |
| Formatting, declarations and source policy | Pinned `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`, `python3 scripts/check_doc_source_integrity.py`, `python3 scripts/check_final_newlines.py` and `git diff --check` passed. No public Ada declarations changed. |
| Coverage | `python3 scripts/check_mel_api_coverage.py` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. Exact-main delta: no declaration, denominator, exclusion, qualification, or limitation change. |

```sh
cmake -S "$bridge/native" -B "$bridge/native/build-tests" \
  -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=ON
cmake --build "$bridge/native/build-tests" -j 3 --target test_ir_stream \
  test_ir_frame_storage_bounds test_ir_buffer test_channel_buffer_registration
ctest --test-dir "$bridge/native/build-tests" -j 2 --output-on-failure \
  -R '^(ir_(stream_contract|float32_contract|frame_release_result|frame_storage_bounds_|image_automatic_release_|unpacked_|buffer_(foundation|addresses_)))'
```

First-attempt failures were in the qualification code or invocation: GNAT
required visibility for octet equality and then flagged an unused array
visibility clause; Python ABI discovery required `AMS_MEL_NATIVE_LIB` rather
than the initially supplied variable; GDB with pending provider breakpoints
exited nonzero despite a successful inferior, so the final probe installs
those breakpoints after the loader maps the DSOs. The initial positive replay repeated
older frame IDs after newer ones. The companion derives timestamps from those
IDs and rejected the regression. The corrected replay uses increasing IDs
with the same sample cycles, without changing provider or bridge behavior.
The negative agreement attempts correctly failed at `Control::init` on the
first run. No sanitizer campaigns were repeated: production and existing
runtime fixture inputs are unchanged; the new opt-in driver orchestrates
committed source vectors without changing either runtime's logic.

## Coverage and exclusions

The task-owned source evidence adds no coverage decision. Ada IR remains
76/84 unique operations, 114/117 representations, and 56/56 inherited
exposures; statuses, denominators, exclusions and qualification classes
remain unchanged in every layer. No packed Mono12, Mono10/14 agreement on
this provider, padding in the MEL destination, multi-plane or interleaved
two-color interpretation, StackedImage pixels, GPU/RDMA, or hardware claims.
This does not change NUC or attachment configuration semantics.

Independent manual review should check the recording-to-MEL routing and
release oracle, the separation between native pitch and published extent, and
that the two agreement sides cannot be replaced by width inference.

[provider]: https://github.com/zackboll/ams-gra-gige-mel-provider/tree/3703419ce265b40018ec0b6b7850660498be12b1
[pixels]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/3703419ce265b40018ec0b6b7850660498be12b1/docs/pixel-representation.md
[ada]: ../ada/tests/src/ams_mel_ir_gige_image_profiles_example.adb
[factory]: ../native/tests/manual/gige_image_profiles_factory.cpp
[gdb]: ../native/tests/manual/gige_image_profiles_bounds.gdb
