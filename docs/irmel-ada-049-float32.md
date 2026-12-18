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

## IRMEL-ADA-049-R1 — main reconciliation and qualification

The sections above are the original record and are not rewritten. This
section covers R1 only. The final delivered HEAD, hosted results and review
request are recorded in the pull request, because a commit cannot name itself.

### Identities

| Item | Value |
|---|---|
| Incorporated main | `3c91edb870745cf4ec99bcfa540b558112147ba1` (merge of #337), tree `fc5cac8b117083bc99f27838d30892fc4ff06ea0` |
| Previous PR HEAD | `b2fc6647a94bc5a2edc3497bb45c40b03a98a4f8` (base `ee17e96`) |
| Merge commit | `39c189713ea9698c8dd922170e92fbf917a52c20` (parents `b2fc664`, `3c91edb`) |
| Evidence port, qualified candidate | `39d7d2bd12f5afa7edba50412ac75fd45dbc3e7c`, tree `83a2b4336b87f396b40c97993f6bfaec26ee5794` |

Main has advanced through #327, #334, #335, #338, #339, #340, #329 and #337.
#337 (NATIVE-QA-004) is an ancestor, including `133e5b4a` and `f85fc824`.
`test_thread.h`, `check_no_c11_threads.cmake`, `test_ir_image_metadata.c`, the
TSan probes and that task's note and coverage record are byte-identical to main.
`git merge-tree --write-tree origin/main 39d7d2bd` equals the candidate
tree, because the branch already contains main.

### Conflict resolution (ordinary Git merge, no custom resolver)

- `native/CMakeLists.txt`: both sides added a test after
  `ir_stream_contract`. Kept both `ir_float32_contract` and
  `native_tests_no_c11_threads`.
- `python/ams_mel/_native.py`: #340 (MEL-PARALLEL-002) replaced the monolith
  with a composition facade. Main's file is taken unchanged. As that design
  note prescribes for #333, the one raw constant is ported to its partition.
- Auto-merged: `test_ir_stream.c` uses #337's `test_thread` helper
  throughout; the Float32 scenario starts no threads. `abi.h`,
  `ams-mel_c_api.ads` and `lib.rs` combine #327's RF additions with this
  constant. Apart from the port below, only this task's files differ from main.

### Evidence port (`39d7d2bd`, separately reviewable)

- `python/ams_mel/_native_ir.py` gains `AMS_MEL_IR_TIGHT_F32 = 3`. The C11
  probe `python/tests/abi_probe_ir.c` prints the header macro and
  `test_abi_ir.py` compares the ctypes value against it. There is no other
  Python change and no safe API.
- `irmel-ada-049.json`: decisions, limits and qualification text are
  unchanged. The retired whole-file `rust/ams-mel-sys/src/lib.rs#file` and
  `_native.py#@context` checkpoints become `abi:AMS_MEL_IR_TIGHT_F32` and
  `decl:ir.AMS_MEL_IR_TIGHT_F32`, each with its dependency map and
  predecessor `baseline`, as in `scripts/qualify_mel_parallel_001.py::ada_ir`.
  `abi.h#file` and `ams-mel_c_api.ads#file` now succeed
  `rfmel-ada-001-provider-version`, and `test_ir_stream.c#file` succeeds
  `native-qa-004`. Added `abi_probe_ir.c#main` (predecessor
  `mel-coverage-002-python-prioritized-audit`) and
  `test_abi_ir.py#AbiTests.test_ctypes_declarations_match_compiled_ir_header`.
  No `--freeze` was used, and no other task record, history file or lock was edited.

### Implementation review against IRMEL-ADA-049

Re-read on the integrated tree; integration changes no Float32 logic. The
external per-product agreement (channel UUID and label, plus order) is
checked before attach in Ada. The native v2 Open compares the capability
channel ID for `TIGHT_F32` only. There is no PixelFormat, bpp or content
inference. `valid_explicit` requires depth 32, FULL and LITTLE/BIG. Every
callback rechecks Mono, one band, 32 bpp, tight actual-width pitch and the
checked span. `Float32_Bits` assembles four octets by explicit order without
aligned overlays. `Float32_Value` rejects all-ones exponents before the bit
cast. The FIFO, snapshot/lease ownership, shutdown path and non-consuming
legacy refusal are the same. Ada C imports remain private; there are no new
exports, signatures or layouts.

### Repository gates on the candidate

Local Linux x86-64 with the separate mock only, in a clean detached worktree
at `39d7d2bd`. GCC 14.2.0, Clang 19.1.7, GNAT and GPRbuild on PATH. The host
was shared with unrelated jobs (load average 40–90).

| Gate | Command | Result |
|---|---|---|
| Repository check | `make check` | First run **failed** in Ada smoke (below). Rerun **rc 0**: isolation, 22/22 shutdown, native **1,397/1,397**, Ada format, smoke, examples, newline and whitespace |
| Main baseline check | `make check` at `3c91edb` | rc 0: 21/21 shutdown, native 1,396/1,396 |
| Ada format / docs | `make check-ada-format`; `make check-ada-docs-changed` | rc 0; rc 0 |
| Alire | `alr -n -C ada build`; `alr -n -C ada/tests run` | rc 0; rc 0 (58 PASS lines) |
| External consumer | `GPR_PROJECT_PATH=$PWD/native:$PWD/ada gprbuild -p -j5 -P client.gpr` (`-gnat2022 -gnata -gnatVa -gnatwa -gnatwe`); Float32 example with production facade and mock ×20 | build rc 0; **20/20** exit 0 |
| Rust | `make test-rust`; `cargo fmt … --check`; `cargo clippy … --all-targets -- -D warnings` | **1,146 passed, 0 failed, 18 ignored**; rc 0; rc 0 |
| Python | `make test-python` | First run 5 failures, all `OSError: … libams_mel_c.so.0: file too short` while my concurrent `make check` relinked that tree. Isolated rerun **1,354 OK**, `compileall` rc 0 |
| Policy / coverage | `make test-policy` (includes `check-mel-api-coverage`) | rc 0 |
| Coverage delta | `MEL_BASE=origin/main make check-mel-api-coverage-delta`; `make generate-mel-api-coverage` | rc 0: regressions, denominator, exclusion, promotion and qualification changes all 0; **limitation changes 4** (same cells as before R1) |
| Source integrity | `python3 scripts/check_doc_source_integrity.py` | rc 0 |
| ABI vs main | tests-OFF GCC Release; `readelf --dyn-syms --wide`, defined `ams_mel_*` (type/binding/visibility/name) sorted; `readelf -d` | **380 → 380 identical**, SHA-256 `4d88c7a3da57df16e34b7723f7171432e5b7d1401bf2d4ca8699add866344b48`; SONAME `libams_mel_c.so.0` |
| Pinned docs | `docs_ci.py build`, then `verify --manifest-sha …` (GNATdoc 26.0.0, enhancer 0.1.8) | rc 0 / rc 0; 5,665/5,677 documented, 125 informational warnings |

**Ada smoke intermittency.** The first candidate `make check` stopped in
`ams_mel_smoke` after 14 PASS lines with `AMS.MEL.RESOURCE_EXHAUSTED : async
request limit reached`. That message is the admission refusal in the
unmodified `Calibration_Configuration_Tests` (`Max_Async_Requests => 1`).
The identical failure, after the same 14 PASS lines, reproduced on
**unmodified main** `3c91edb`: 1 of 10 isolated reruns of
`ada/tests/bin/ams_mel_smoke`, against 10/10 candidate reruns passing, all
under the same load. It is a baseline intermittent failure, not a pass, and is
not fixed here. Runs that failed with `file too short` or exit 127
while an Alire pre-build relinked the same facade are not counted either way.

### Focused Float32 sanitizer qualification

Separate Debug CMake trees per revision with
`-g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=…`. Clang
also uses `-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++`. Runtime options:
`ASAN_OPTIONS=detect_leaks=0:halt_on_error=1`,
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`,
`TSAN_OPTIONS=halt_on_error=1`. The focus filter is the one above plus
`native_tests_no_c11_threads`: 73 tests on the candidate, 72 on main (no
`ir_float32_contract`). No suppressions.

| Configuration | Candidate | Main `3c91edb` |
|---|---|---|
| Clang ASan `-O1`, focus `--repeat until-fail:3` | **73/73** | 72/72 |
| Clang ASan+UBSan `-O1`, focus ×3 | **73/73** | 72/72 |
| GCC TSan `-O0`, `test_ir_stream float32`, 100 processes | **exit 0 in 100/100**; zero SEGV, race, use-after-free or leak reports | n/a |
| Clang TSan `-O1`, same | **exit 0 in 100/100**; zero reports | n/a |
| GCC / Clang TSan, focus ctest ×3 | 72/73 each: `ir_float32_contract` passed, `ir_stream_contract` failed | 71/72 each: `ir_stream_contract` failed |

Focused Float32 TSan is clean on both compilers, and the #337 SEGV is gone.
`ir_stream_contract` (the full pre-existing stream sequence) is still not
TSan-clean on **either** revision:

| `test_ir_stream` (no argument), 30 processes | Candidate | Main |
|---|---|---|
| GCC TSan: exit 66 / SEGV / contract PASS | 30 / 0 / 24 | 30 / 0 / 22 |
| GCC: F1 thread leak / data race | 24 / 6 | 22 / 8 |
| Clang TSan: exit 66 / SEGV / contract PASS | 30 / 0 / 27 | 30 / 0 / 27 |
| Clang: F1 thread leak / data race | 27 / 3 | 27 / 3 |

All race reports have the same stack on both revisions. A navigation
completion worker's `ams_mel_test_completion::event` reads
`AMS_MEL_TEST_LIFETIME_LOG` via `getenv`/`fopen`
(`native/src/internal/completion_probe.hpp:71`). Meanwhile `main` calls
`setenv` right after `test_late_callback_close(2)` returns, with the worker
still running. The race is outside the Float32 path. It is **not** in
NATIVE-QA-004's F1–F8 backlog, which recorded no races for this executable,
so this records it as a newly observed baseline finding, **F9**. It is not
fixed or suppressed here.

### Broader native sanitizer qualification (full suites)

| Configuration | Candidate (1,397) | Main (1,396) | Difference |
|---|---|---|---|
| Clang ASan | **1,392**; the 5 F5 RF guard-page cases fail | 1,391; same 5 | none |
| Clang ASan+UBSan | **1,390**; 5 F5 + `ir_image_candidate_preproc-malformed` and `ir_track_metadata_contract` (vendored `HotRegion.h:47`) | 1,389; same 7 | none |
| GCC TSan `-O0` | 802 passed, **595 failed** | 800 passed, 596 failed | Only `ir_track_update_parent-first-close` (main-only); ×5 rerun fails on both (F1 leak), so intermittent |
| Clang TSan `-O1` | build rc 2 (F6 link clash, `test_ir_buffer_allocation.cpp`); 797 passed, **600 failed** | build rc 2 (same F6); 796 passed, 600 failed | `ir_track_update_timeout-then-success` (candidate-only) and `ir_lf_status_deferred` (main-only); both fail on both revisions in ×5 reruns (F1) |

`ir_float32_contract` failed in no sanitizer configuration, and no sanitizer
failure is attributable to this task. That does **not** turn the baseline
failures into passes.

### Disposition: BLOCKED

The candidate passes the repository gates that Bootstrap and
`CONTRIBUTING.md` make mandatory, except the baseline Ada smoke intermittency
described above. It also passes focused Float32 sanitizer qualification.
The complete native TSan matrix remains **unqualified** on both the candidate
and current main:

- F1: `pthread_clockjoin_np` false leak (runtime limitation).
- F2: production `ams_mel_ir_c2_metadata_close` use-after-free.
- F3/F4: races.
- F5: RF guard pages.
- F6: Clang TSan link failure.
- F7: GCC `-O1` warning.
- F8: TSan out-of-memory.
- F9: newly observed race.

Current hosted CI and `CONTRIBUTING.md` neither run nor require a full TSan
matrix, so under that policy alone it would not block merge. However, this
PR's own qualification record (above, and the earlier PR description) made
complete TSan qualification its gate, and NATIVE-QA-004 explicitly left that
gate blocked. No waiver is requested or implied.

Outstanding gates:
1. Full native TSan qualification (F1–F9), led by the F2 production corrective.
2. Independent re-review of the delivered HEAD.

No merge.

## IRMEL-ADA-049-R2 — qualification scope reconciliation

The repository owner authorized a limited exception for PR #333: the original
task-specific requirement for a completely passing native TSan matrix no longer
blocks on independently established pre-existing baseline failures. A result is
eligible only when the failure can be attributed to main, using the test or
build target identity and the failure classification. This does not waive any
repository-mandated local or hosted gate, focused Float32 TSan/ASan/UBSan, a new
or not-yet-reconciled candidate finding, or independent review. The full native
TSan matrix is still **not qualified**. No sanitizer or production test policy
was changed, no suppressions were added, and failed or unbuilt tests are not
passes. The records above retain their original results and dispositions.

### Source identity and evidence reuse

The ordinary, conflict-free merge `bc65924a100bc863f7589a481397345ea63e905b`
has parents `ffa093fc99f4273d379e6e666deb0ec957b3fb25` (R1) and
`19429bc184d2025bda64da0eca4e5de24ec5683d` (main, including #336), with tree
`ae73102c4e1a770900f62d85eec198f17972cde7`. The main tree is
`4f86d66f9ebfb286284ee34bc69098da34ad7d58`. The previous GitHub synthetic merge
`858a3e6a2d69297733f9ea7bba911d416dc34806` uses the previous main and is not
R2 qualification evidence. Exact delivered HEAD, GitHub's refreshed merge ref,
hosted checks and final review are recorded on PR #333.

The R1 candidate and the R2 integration have byte-identical `native/`, `ada/`
and `rust/` trees, as do the respective R1 and R2 main revisions. The Float32
private ctypes declaration, C/Python ABI probe and coverage record are also
unchanged by R2. The main update is confined to Python implementation, tests
and corresponding documentation/evidence. The native ABI and separate mock
results can therefore be audited using the retained, revision-specific R1
builds and logs; this is evidence reuse, not a claim of a fresh full rebuild of
every sanitizer lane. `/tmp/q049` is preserved, and R2 logs and per-test
classification tables are kept separately in `/tmp/q049-r2`.

### Sanitizer evidence

Using the unchanged R1 candidate native binaries, R2 ran
`ctest --no-tests=error -R '^ir_float32_contract$' --repeat until-fail:100
--output-on-failure` in each of four separate sanitizer trees. GCC `-O0` TSan,
Clang `-O1` TSan, Clang ASan and Clang ASan+UBSan each passed **100/100** with
zero reports. TSan, ASan and UBSan errors were fatal; the focused ASan lanes
also had leak detection enabled. The historical full ASan lanes above are
address/undefined-behavior checks, not a leak qualification for graphs that
those tests deliberately retain. A fresh Clang `-O1 -fsanitize=undefined`
Debug build of `test_ir_stream` and `mock_ir_provider` from the integrated R2
tree also passed the same **100/100** focused runs with fatal UBSan.

The broader comparison keys reports by **compiler/configuration, CTest name,
and diagnostic class**, not exit code or total. The old logs retain the exact
failure output. Missing executables and timeouts are separate classes, and a
TSan exit after a C contract prints `PASS` is a failed test.

- Full ASan reports on both revisions: the same five F5 ProductRx cases
  (`rf-product-rx-{large,extra-large}-{registration-throw-active,mid-callback-close}`
  and `rf-product-rx-extra-large-pages`), with `require_inaccessible` SEGVs.
  Full combined ASan/UBSan adds the same two enum diagnostics on both:
  `ir_image_candidate_preproc-malformed` and `ir_track_metadata_contract`,
  `HotRegion.h:47`, `HotRegionTypeEnum` value 4.
- Clang TSan F6 is a link failure, not an executed CTest failure. The retained
  `cmake --build … -- -k` logs on both revisions identify all four allocation
  binaries with duplicate allocation operators in `libclang_rt.tsan_cxx`:
  `test_ir_discovery_allocation`, `test_image_checkout_allocation`,
  `test_diagnostic_allocation` and `test_ir_buffer_allocation`. Their CTests
  are **Not Run** on both. Fresh GCC `-O1` TSan builds of `mock_ir_provider`
  stopped on both revisions with `-Werror=stringop-overread`, from the
  existing malformed-image-flag fixture through `FrameHeader::setFlags` (F7).
- The initial full TSan logs agree on the F2 C2-close use-after-free (19
  named tests), F3 mock `bind` races (four named tests), F4
  `image_checkout_wait-close`, F5 guard-page probes, and the F8 timeout in
  `rf-job-interval-event-controls`. They also show first-report differences,
  including reports of thread leaks on one revision and races on the other.
  Such differences require classification and baseline evidence; matching
  aggregate counts or matching the same test name is not sufficient.
- The same `completion_probe.hpp:71`/`setenv` race in
  `ir_track_system_response_contract` was observed on the candidate and
  reproduced by direct invocation on the unmodified main native build under
  Clang TSan. The separate mock Track thread leak is retained as a thread leak,
  not relabelled as the environment race.
- At this checkpoint, the Clang TSan exit-callback race in
  `channel_disable_instrumentation_comms-close-reports` is not reconciled.
  An exit-callback race in a different test, or a thread leak in the same
  test, is not a baseline match. The first-report F1 difference for
  `ir_track_update_timeout-then-success` is also subject to confirmation in
  each compiler configuration; a subsequent clean run alone is insufficient.
- Outstanding findings remain tracked in the
  [NATIVE-QA-004 backlog](native-qa-004-tsan-c11-threads.md#remaining-tsan-findings-corrective-backlog)
  (F1–F8), the [R1 Float32 ledger](#focused-float32-sanitizer-qualification)
  (F9), and the [NATIVE-QA-002 ledger](native-qa-002-track-teardown.md) (the
  invalid `HotRegionTypeEnum` diagnostics). F2 is a real production
  use-after-free, not a TSan runtime limitation. The R2 comparison is not a
  resolution of any of these findings.

### Local checks and disposition

On `bc65924a`, `make test-policy`, `MEL_BASE=origin/main make
check-mel-api-coverage-delta` and `make check-ada-docs-changed` exited 0. The
delta still has four limitation changes and no regressions, exclusions,
denominator changes, promotions or qualification changes. The pinned
GNATdoc current-source build and independent manifest verification exited 0
(5,665/5,677 documented, 125 informational warnings; manifest SHA-256
`e8492048c79cc20d21b72b182b4d6b10dd463aced83b53faccbe46ea56719de5`). This is
local qualification only; it cannot authorize deployment.

The R1 exact-HEAD Codex review completed with no findings; there were no open
review threads at the start of R2. That review does not cover R2. Final
readiness remains pending while the R2 comparison, gates and independent
review are verified; the PR ledger records the disposition for the exact
delivered HEAD. Nothing in this exception authorizes merging this PR.

## IRMEL-ADA-049-R3 — P1 sanitizer evidence reconciliation

This section answers the R2 review finding
([P1, `r4972034117`](https://github.com/zackboll/ams-gra-mel-bridge/pull/333#discussion_r4972034117)).
It covers two diagnostics only: the Clang TSan exit-callback race in
`channel_disable_instrumentation_comms-close-reports`, and the per-compiler
F1 classification of `ir_track_update_timeout-then-success`. The original, R1
and R2 records above are unchanged. No source, test, suppression, sanitizer
option, exception or coverage decision changed.

### Identity

Main is unchanged at `19429bc184d2025bda64da0eca4e5de24ec5683d` (tree
`4f86d66f…`), and the reviewed R2 HEAD
`60e61523bf2c7af1896b86910778d1d313cdbd59` (tree
`b33f33428d03dcf1c91cd904c08c7585e34d124b`) already contains it. GitHub's
synthetic merge `1d0e08dfd322372e21cf5f9164186c90991a6c18` has exactly that
tree. The candidate and main `native/` trees are
`12c2d8c0…` and `389d691c…`. Both are byte-identical to the R1 candidate
(`39d7d2bd`) and R1 main (`3c91edb`) native trees from which the retained
sanitizer builds were made. `native/src` differs only in
`ir_stream.cpp` and `internal/ir_image_layout.hpp`.
`test_channel_disable_instrumentation.c`, `test_ir_track_update.c`,
`ir_track.cpp`, `ir_instrumentation.cpp`, `shutdown.cpp` and
`unload_quiescence.c` are identical on both revisions. The mock's
`MockCommonComms`, `common_comms_routes` and `MockInstrumentationChannel`
are unchanged. The only mock edits are Image-only fixtures, which shift the
later line numbers by 32: 4934/4946 on main and 4966/4978 on the
candidate are the same destructor.

### Method

The same four retained Debug TSan trees were used for every run:
`/tmp/q049/trees/{main,cand}-{gcc,clang}-tsan`. GCC 14.2.0 uses `-O0`, and
Clang 19.1.7 uses `-O1` with `--driver-mode=g++`. Both use
`-g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=thread`,
`TSAN_OPTIONS=halt_on_error=1` and no suppressions. Each CTest name maps to the
same registered command (`test_channel_disable_instrumentation
comms-close-reports`, `test_ir_track_update timeout-then-success`) and working
directory in every tree. Runs alternate main and candidate in each round.
The [classifier](#classification-keys) uses only the first TSan report of the
named test. Each observation is keyed by **compiler configuration, revision
and CTest name**. It reads the revision and compiler from the CTest
`Test project` path, not a log name. Aggregate and other-test counts are not
used. Commands
(driver `/tmp/q049-r3/run-p1.sh`, SHA-256 `d658a1ea…`):

| Set | Command (per tree, per round) |
|---|---|
| isolated | `ctest --test-dir $t --no-tests=error --output-on-failure -j1 -R '^<test>$'`, 100 rounds |
| track | same, Track test only; GCC 100 rounds, Clang 500 + 4 × 400 concurrent streams |
| subset | the R2 78-test subset: `-j16 -R '^(admission_|completion_|channel_disable_instrumentation_|ir_track_update_|ir_track_metadata_contract$)'`, 60 rounds |
| full / full-j16 | complete suite `-j8 --timeout 600` (Clang ×2) and `-j16` (Clang ×6, GCC ×3) |
| comms-load / comms-pinned | registered command in its working directory, 16 concurrent processes ×40 (Clang), and 8 concurrent processes on one CPU (`taskset -c 7`) |

R2's `load-{gcc,clang}-*.log` files were executed against the
**main** trees (each log names its `Test project`), and are counted as main.

### Finding 1: `channel_disable_instrumentation_comms-close-reports`

The R1 candidate Clang report (`run-cand-clang-tsan-full.log`, SHA-256
`7573d8ea…`) is a data race on the mock global
`(anonymous namespace)::common_comms_routes`. Its first stack is:

- **Read (main thread):** a re-run of the mock DSO's static initialization
  (`__cxx_global_var_init` → `cxa_at_exit_callback_installed_at` → map
  destructor). This comes from the test's `release_request`
  (`test_channel_disable_instrumentation.c:175`, `dlopen`/`dlclose` pin) in
  `combined_streams:607`.
- **Previous write (completion worker):** `~MockCommonComms` →
  `common_comms_routes.erase` (`mock_provider.cpp:2136`) ←
  `~MockInstrumentationChannel` ← `cleanup` (`ir_instrumentation.cpp:333`) ←
  `run_worker:478` ← `submit_level:885`.

Same-test, same-configuration main evidence:

| Configuration | Revision | First report in this CTest | Evidence |
|---|---|---|---|
| Clang TSan `-O1` | candidate | race (above) 1; F1 1,109 | R1 full log |
| Clang TSan `-O1` | **main** | **same race, same stack 1**; F1 1,131 | `subset/clang-tsan/main/47.log` (`c4e19404…`), `Test project …/main-clang-tsan`, test #542 |
| GCC TSan `-O0` | main | same race, same stack 1; F1 459 | R2 `load-gcc-3.log` (`930f66c2…`), `main-gcc-tsan` |
| GCC TSan `-O0` | candidate | F1 437; race not observed | — |

In the Clang main report, the read is again `release_request:175` ←
`combined_streams:607`. The static initialization is `__cxx_global_var_init.16`
in `mock_provider.cpp`, and the write is `~MockCommonComms:2136` ←
`~MockInstrumentationChannel:4946` ← `cleanup:333` ← `run_worker:478` ←
`submit_level:885`. The location is the same global. All other first reports
of this test on both revisions and both compilers are F1 `launch_completion`
(`shutdown.cpp:132`) leaks. **Classification:** a pre-existing test-mock
race, independent of Float32. It occurs only when a completion worker
destroys the last mock channel concurrently with the test's
`dlopen`/`dlclose` pin, and the race window is rare (1 in about 1,100 per revision).
It is a newly identified baseline finding, **F10**, separate from F3
(mock `bind`), F4 and F9 (`completion_probe` environment). The baseline
match is for Clang TSan, where it was reported; GCC main evidence is also
recorded. The lack of a GCC candidate reproduction is not evidence that the
candidate is free of the race.

### Finding 2: `ir_track_update_timeout-then-success`

Every failure of this test, on both revisions and both compilers, has the
same first report: a `thread leak` whose thread was created at
`launch_completion` (`shutdown.cpp:132`) ← `start_completion_worker` ←
`ams_mel_ir_track_submit_update` (`ir_track.cpp:2021`) ←
`test_timeout_then_success` (`test_ir_track_update.c:468`). No other class
appears.

| Configuration | Revision | F1 leak at `:468` / pass | Main example |
|---|---|---|---|
| GCC TSan `-O0` | candidate | 4 / 291 | — |
| GCC TSan `-O0` | **main** | **7 / 312** | `isolated/gcc-tsan/main/84.log` (`dfd44f75…`), `track/gcc-tsan/main/24.log` (`798cb478…`) |
| Clang TSan `-O1` | candidate | 54 / 2,244 | — |
| Clang TSan `-O1` | **main** | **57 / 2,263** | `track/clang-tsan/main/p1-12.log` (`f755f039…`), plus 4 in the 78-test subset |

Both configurations reproduce it on main at comparable rates. It is the
known F1 class (NATIVE-QA-004: `pthread_clockjoin_np` thread leak after a
successful timed join). Whether this test's leak is purely F1, or a worker
not yet joined at exit, remains under that backlog's open per-test
follow-up. That follow-up is not resolved here.

### Classification keys

`/tmp/q049-r3/classify.py` (SHA-256 `0ac866d3…`) writes
`/tmp/q049-r3/p1-classification.json` (`1b516816…`). The R1 `/tmp/q049` and R2
`/tmp/q049-r2` logs are read in place, unmodified. Ten pinned process logs
interrupted when that run was stopped have no exit code; they were moved to
`/tmp/q049-r3/interrupted` and are not counted. Pinning (comms-pinned) and the
16-process comms-load produced only F1 on both revisions.

### Gates

The tested native, Ada, Rust, Python and coverage sources are unchanged
since R2 (`git diff bc65924a 60e61523` touches only this file). R2 results
therefore stay valid, including focused Float32 100/100 under GCC TSan, Clang
TSan, Clang ASan, Clang ASan+UBSan and standalone UBSan, plus pinned GNATdoc.
R3 reran the gates that R2 left unverified on the integrated tree
`bc65924a`, all rc 0:

- `make check`: build isolation, 22/22 production shutdown, native
  1,397/1,397, Ada format, smoke and examples, and final-newline and
  whitespace checks.
- `make test-python`: 1,392 tests, OK.
- `make check-mel-api-coverage` and
  `MEL_BASE=origin/main make check-mel-api-coverage-delta`: four limitation
  changes only.
- `make check-ada-docs-changed`, with 13 inspected and 0 invalid.
- `python3 scripts/check_doc_source_integrity.py`.

### Disposition

Both P1 diagnostics now have independently verifiable baseline evidence with
the same test identity, configuration and first-report class. They therefore
fall within the authorized baseline-only exception. This does not qualify the
full native TSan matrix: F1–F10 remain open on both revisions. F10 requires a
separate native QA test-mock corrective to serialize or remove the
`release_request` mock pin relative to the final worker-driven channel
destruction (mock `common_comms_routes` lifetime). This PR does not fix it.
Hosted checks and independent re-review of the exact delivered HEAD are
recorded on PR #333. No merge is authorized.
