# IRMEL-ADA-049 — Explicit binary32 Image acquisition

Base `ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7`, tree
`1e245ce1d2c067da79cee158d9104d2622dc9129` includes #330
(`691c9fed7c5b0e5509395e6ac68c8f7a8e6be3f1`) and #325. The pull request
records the delivered commit/tree, synthetic merge, hosted checks and review
request outside the tree being identified.

## What must be agreed

The [pinned IR headers](irmel-ada-047-pixel-representation-foundation.md#what-the-pin-says)
at `8d9224519f12b44e0b28815755c56a32a28d24a0` have no floating-point
PixelFormat, scalar tag or byte-order getter. This is an **external bilateral
agreement**, not an in-band negotiation. Do not select a representation from
Mono, 32 bpp, frame length, or the contents of a pixel. A deployment must
provision the session and exact channel UCI ID (UUID and label) with the
provider's encoding and order. A wrong deployment record or a provider silently
substituting same-shaped UInt32 or byte-swapped data cannot be detected by MEL.

The [GigE agreement](https://github.com/zackboll/ams-gra-gige-mel-provider/blob/a813a1e8a4ca5432a483d3fa646b03e31d295b40/docs/pixel-representation.md)
uses the same pin. Its explicit per-product `backend::float32` is IEEE 754
binary32, little endian, **no** integer significant-bit count or alignment.
Its provider checks native representation and order, then copies tight rows to
MEL. Configure it separately; this bridge does not select its product, change
its transport or invoke a provider-specific API. Big endian is a separate
agreement tested with the mock, not a GigE support claim.

See the [compiled example](../ada/tests/src/ams_mel_ir_float32_example.adb).
Pass `Image.Open` a `Float32_Agreement` and independently selected
`Expected_Order`. A mismatch with the configuration identity or expected order
raises `Constraint_Error` before attachment. The native v2 Open also verifies
the returned capability identity for this profile. Mono, one band, depth 32
(encoding width, not ADC depth or significand precision), positive dimensions,
tight nominal pitch and compatible sizes are required. Contradictions fail
Open. `AMS_MEL_IR_TIGHT_F32` is a bridge constant only. Use alignment FULL
and LITTLE or BIG, never order zero. No signature, record, symbol version,
integer profile or default changed. Rust sys and private ctypes mirror only
the constant. Neither safe binding gains acquisition support.

Each ordinary callback still checks Mono, one band, actual dimensions, 32
frame bits/pixel, registered base, displacement and signed checkout capacity.
Width is bounded before multiplying by four. The checked span is
`(height - 1) * pitch + 4 * width`, with division before multiplication to
exclude overflow. Pitch is four times the **actual** width, including for
subframes. Padded rows are only modelled by the internal layout helper;
neither padding nor a payload length is reported per frame. Reject non-tight
nominal pitch; undisclosed padding or unwritten bytes within capacity cannot
be verified. Frame offsets are sensor coordinates, not byte displacements.

## Reading and releasing frames

`Image.Receive` copies into `Full_Frame` and releases the snapshot. The copy
survives buffer reuse and closure. `Image.Acquire_Frame` dequeues from the same
FIFO and retains the actual checkout until `Image.Close`. Never race Close
with an accessor or retain a `With_Pixels` view. A held internal lease can
defer teardown across stream and Session Close. Disable preserves registrations;
drain and close leases, unregister application buffers, then close them. Use
explicit Close to observe release failures. No additional queues, owners,
callback quiescence or cancellation guarantees. Legacy receives refuse this
stream without consuming its first frame. Mono8 and agreed unsigned
Mono10/12/14/16 streams may coexist.

`Representation` reports `IEEE_Float`, order, dimensions, storage width,
byte pitch and byte span. Pixel counts remain **bytes**. `Float32_Bits` reads
four octets at one-based storage row/column, without an aligned word overlay or
floating-point evaluation. `Float32_Value` bit-casts only finite words to
`Interfaces.IEEE_Float_32`; all-ones exponents raise `Constraint_Error` before
conversion. Inspect infinities and NaN payloads as bits. No arithmetic, clipping,
calibration, swapping of stored bytes or integer conversion. Integer frames and
out-of-range indices raise `Constraint_Error`; empty or closed frames raise
`Provider_Error`. No Float16/64, packed, multiband, interleaved, stacked, GPU
or RDMA acquisition. Qualification is host-only, not physical camera validation.

## Coverage

The [task evidence](coverage/changes/ada/ir/irmel-ada-049.json) extends the
existing higher-depth monochrome carrier and ImageListener limits, not the
catalog. Both remain partial. Ada IR stays 75 complete / 7 partial / 2 missing
of 84 operations; 113 complete / 3 partial / 1 missing of 117 representations.
No new upstream operation, facet credit or exclusion. The earlier task's
decisions and source checkpoints are predecessors, not files to rewrite.

## Qualification ledger — Linux x86-64, separate mock only

Implementation `b985d16f011188316e805d924f91ccad2de61ce7`, tree
`49aaf766c3b049614b840328d902513fd85c27b1`. Evidence-only follow-up;
final identities and hosted results are in the PR. Test directories below
are separate CMake trees, not switches applied to a reused configuration.

### Oracles and mutation controls

The public example compared both owners and both orders against these
literal words, at all twelve positions in a 4 × 3 frame with one prefix
byte. Both typed paths also matched the first eight numerical values:

```
3fc00000 c0100000 00000000 80000000   +1.5, -2.25, +0, -0
00000001 807fffff 7f7fffff ff7fffff   +min subnormal, -max subnormal, ±max finite
7f800000 ff800000 7fc12345 ffc54321   ±infinity, two signed quiet NaNs
```

Independent Python `struct.pack('>f', v)` / `struct.pack('<f', v)` for
`1.5, -2.25, 0., -0., 2.**-149, -(2.**-126-2.**-149), ±(2.-2.**-23)*2.**127, ±inf`
confirmed the first ten encodings. The C oracle checked `45 23 c1 7f` /
`7f c1 23 45` directly, including after stream Close. No NaN evaluation.
The mock delivered application frame 33 before internal frame 32; restart
returned 64. Disabling one channel did not stop the others. Inspected the
registered bytes after unregistration and the independent copies after Close.

An external GPR importing `ams_mel.gpr` built the public example against
an isolated copy of the Ada source and production facade (`-gnat2022 -gnata
-gnatVa -gnatwa -gnatwe`). For each single edit to the copied Image body:
`GPR_PROJECT_PATH=$client/native:$client/ada gprbuild -p -j5 -P "$client/client.gpr"`
then `LD_LIBRARY_PATH=$PWD/native/build/lib "$client/bin/ams_mel_ir_float32_example" "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"`.
All compiled; clean controls before/after exited 0. Every mutant exited 1:

| Change | Detected by |
|---|---|
| Reverse the endian condition in Assemble | word 1 1 |
| Subtract one byte from row pitch in First_Byte | word 2 1 |
| Require both ID and order mismatches to reject instead of either | agreement mismatch accepted |
| Exchange IEEE_Float and Unsigned_Integer | Float32 representation |
| XOR the assembled word with 1 | word 1 1 |
| Leave one byte reported after lease Close | lease not released |

`cmp` confirmed restoration. No mutation entered the delivery checkout.
The external example also passed 50 invocations using the Release facade.

### Native, lifetime and ABI checks

* `CC=$cc CXX=$cxx cmake -S native -B "$t" -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE="$mode"`,
  `cmake --build "$t" -j6`, `ctest --test-dir "$t" --output-on-failure`,
  `cmake --install "$t" --prefix "$t/install"` (build parallelism 4–7).
  GCC 14.2 and Clang 19.1.7, Debug and Release: **1,395/1,395 each**.
  Ordinary CTest includes C11
  `ir_float32_contract`, the unchanged full stream sequence plus Float32,
  layout, registration, metadata and all other channel regressions.
* Focus filter `R='^(ir_float32_contract$|ir_unpacked_|ir_image_layout$|ir_stream_contract$|channel_buffer_registration_acquisition_|channel_disable_acquisition_)'`.
  `ctest --test-dir "$t" -j4 --repeat until-fail:50 --output-on-failure -R "$R"`:
  72/72 each on GCC and Clang Debug and Release. A separate GCC Debug
  repeat in the default tree overlapped the isolation rebuild and failed to
  load a partially linked DSO (`file too short`); a fresh separate tree was
  used for the successful focused rerun and full stress. No failure was counted as a pass.
* GCC Debug (via `make check`) and Release: tests OFF,
  `-DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON -DAMS_MEL_SHUTDOWN_IR_MOCK="$PWD/native/build-tests/test-providers/libmock_ir_provider.so" -DAMS_MEL_SHUTDOWN_RF_MOCK="$PWD/native/build-tests/test-providers/libmock_rf_provider.so"`.
  CTest 22/22 each; Release `--repeat until-fail:50 -R 'production_shutdown_(float32-lease|unpacked|image|reentry)'`
  7/7. Shutdown timed out with a retained Float32 snapshot, the NaN bytes
  remained readable and shutdown completed after release. The initial
  multi-provider run used a stale RF mock missing a fixture symbol; rebuilt
  `mock_rf_provider` before qualification. Early focused runs also exposed
  a layout-test variable collision and an invalid mock start-failure setup:
  now simulate refusal after enable side effects, check exactly one disable
  and require the established `PROVIDER_FAILED` on subsequent Start and Close.
* Both compilers: `-std=c11` for stream/shutdown and `-std=c++20` for
  stream, layout test and mock with CMake includes/defines and
  `-Wall -Wextra -Werror -pedantic-errors -fsyntax-only` passed. GCC Release
  tests-OFF baseline (`git archive origin/main native`) and candidate:
  `readelf --dyn-syms --wide` defined `ams_mel_*@@AMS_MEL_0.1` sorted
  type/binding/visibility/name identical, **378 → 378**, SHA-256
  `71dc589d66464bf39063c10783fe8cefd7313afc3c22297a4859fb350752b6a2`.
  `readelf -d` SONAME `libams_mel_c.so.0` unchanged. GCC/Clang C11 probes
  on both headers, size/alignment/offset: frame 136/8/required 128,
  snapshot 232/8/pixels 216, config 152/8/buffer size 136, capability
  248/8/pitch 44, agreement 16/4/alignment 12, representation 24/8/pitch 16.
  `sha256sum -c` verified all 825 vendor rows. No 32-bit claim.

### Sanitizers

For `san=address`, `address,undefined` and `thread` in separate trees:

```sh
flags="-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=$san"
CC=clang-19 CXX=clang++-19 cmake -S native -B "$t" -DAMS_MEL_BUILD_TESTS=ON \
  -DCMAKE_C_FLAGS="$flags" -DCMAKE_CXX_FLAGS="$flags" -DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++
cmake --build "$t" -j5 --target test_ir_image_layout test_ir_stream test_channel_buffer_registration test_channel_disable_image
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 TSAN_OPTIONS=halt_on_error=1 \
  ctest --test-dir "$t" --repeat until-fail:3 --output-on-failure -R "$R"
```

ASan and combined ASan/UBSan **72/72 each**, three executions apiece. No
leak qualification for intentionally retained graphs. TSan **71/72**:
Float32 passed three times, but `ir_stream_contract` failed with TSan
SEGV at `0x18`. The identical compiler/flags on the untouched baseline
also failed. `gdb -batch -ex 'set disable-randomization off' -ex run -ex 'bt 5' --args "$t/test_ir_stream"`
showed `__tsan_func_entry` at `handoff_close_thread` on both revisions.
This is an unresolved gate, not evidence of race freedom or a waiver.

A second compiler check (`CC=gcc CXX=g++` with the same thread flags,
no `--driver-mode`, target `test_ir_stream`) stopped at `-O1` on
`-Werror=stringop-overread` in the existing malformed-image-flag fixture's
`FrameHeader::setFlags` vector copy. Reproduced by building `mock_ir_provider`
from the untouched base. No warning suppression or vendored changes.
GCC `-O0` with `--repeat until-fail:3 -R '^ir_(stream|float32)_contract$'`
passed the three Float32 runs but also hit the stream TSan SEGV at `0x18`.

### Inventory, formatting and documentation

* `make format-ada`, `make check-ada-format check-ada-docs-changed`: passed,
  13 inspected, zero invalid. `make test-policy` passed 500 controls;
  `make check-mel-api-coverage` passed 103 historical and 49 current controls.
  The first policy attempt detected a stale C test checkpoint while adding
  the standalone Float32 CTest invocation. Revalidated that body and reran
  on fixed sources. `make generate-mel-api-coverage` and
  `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. Four
  limitation changes only. Ledger file SHA-256
  `5eed5832e5952e929840000d72ba68a34a52250fe3201cbf068ef78784eb3dc6` →
  `814fe6c9daebd2beaf293ca60f7917575d72b9dfd818eb7a771a6de6aa8691d3`.
* The pre-existing documentation environment had the wrong enhancer version
  and was rejected. Installed the repository's digest-checked 0.1.8 wheel in
  a fresh isolated environment. No publication or policy edits.

```sh
sh docs/tools/install_enhancer.sh .doc-tools/irmel049-enhancer
export PATH="$PWD/.doc-tools/bin:$PATH" ALIRE_SETTINGS_DIR="$PWD/.doc-tools/settings"
export GNATDOC_PREFIX="$PWD/.doc-tools/gnatdoc-26.0.0" OUT="$PWD/.doc-tools/irmel049-pinned-$(git rev-parse --short HEAD)"
python3 scripts/check_doc_source_integrity.py
alr -n -s "$ALIRE_SETTINGS_DIR" -C docs/toolchain exec -- sh -ec '
  cd ../..
  .doc-tools/irmel049-enhancer/bin/python docs/tools/docs_ci.py build --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUT"
  .doc-tools/irmel049-enhancer/bin/python docs/tools/docs_ci.py verify --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUT" --manifest-sha "$(sha256sum "$OUT/manifest.json" | cut -d" " -f1)"'
```

Build and separate verification passed. GNATdoc 26.0.0 with GNAT 16.1.0: 5,659/5,671 documented, 125 informational
warnings. All 29 Image elements with Float32 in their identities documented,
including the agreement, Open and both raw and typed overload pairs.
The implementation manifest SHA-256 was
`3c4b8f038544cf1e733741c6f621e87f65f3b5b4909c30473d31c601ac403792`;
independent Python SHA-256 checks matched all 3,411 payload entries.

### Language and regression gates

`make check` passed (build isolation, production shutdown, native, Ada smoke,
Image regression and compiled examples, formatting, historical inventory and
newline checks). The imported native GPR retains its no-C-sources warning.
`cargo fmt --manifest-path rust/Cargo.toml --all -- --check`,
`cargo check --manifest-path rust/Cargo.toml --workspace` and
`cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets -- -D warnings`
passed.

The external GPR also passed directly against the checkout, without source
copies of the library (`GPR_PROJECT_PATH=$PWD/native:$PWD/ada gprbuild -p -j5 -P /tmp/irmel049-external/client.gpr` followed by the compiled example with the production facade and separate mock).

`alr -n -C ada build` passed. The separate `alr -n -C ada/tests run`
result is recorded with final HEAD in the PR.

`make test-rust test-python` passed, including `make test-native`:
1,146 Rust tests passed, 18 ignored; 1,301 Python tests passed and
warnings-as-errors `compileall` passed.

Full stress `ctest --test-dir "$t" --parallel 4 --repeat until-fail:50 --output-on-failure`
passed all 1,395 tests in each of the four dedicated GCC/Clang Debug/Release
trees (69,750 executions each, 279,000 total). These are non-sanitized runs;
they do not resolve the TSan blocker. **BLOCKED** pending sanitizer resolution
and independent review. No merge or waiver.
