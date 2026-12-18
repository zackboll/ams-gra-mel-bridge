# PY-MEL-048 — Python-owned higher-bit-depth IR Image snapshots

Initial baseline: `09daacd239f44d1e3ca101dcc4cac7ca234dcaca`, tree
`630986cbc790cf5029e59f3d54e9c6f66ad3529a` (PR #348, reviewed implementation
`14841b4b6e5de2739b72611b857d42a3d24e37f5`). This task uses a separate worktree.

## Public contract

`Session.open_image_stream_with_agreement(config, agreement)` uses the existing
`ams_mel_ir_stream_open_v2`. `ImageConfig` supplies the same identities and
capacities as before. `ImageAcquisitionAgreement` is frozen and requires
explicit enum members for the storage profile, byte order and bit alignment.
For this factory, `PixelStorageProfile.TIGHT_U16` admits exactly:

| Profile | Significant bits | Storage bits | Byte order | Bit alignment |
| --- | ---: | ---: | --- | --- |
| Mono10 | 10 | 16 | LITTLE or BIG | LSB or MSB |
| Mono12 | 12 | 16 | LITTLE or BIG | LSB or MSB |
| Mono14 | 14 | 16 | LITTLE or BIG | LSB or MSB |
| Mono16 | 16 | 16 | LITTLE or BIG | FULL |

Mono12 and Mono16 both occupy two bytes per pixel, but only Mono16 uses all
16 bits as significant. LSB and MSB anchor significant bits at the low or
high end of the scalar. LITTLE puts the low byte first, BIG the high byte.
These are independent choices. The agreement describes the required storage;
it is **not proof that a provider emits the agreed encoding**. Native
admission checks capability depth, monochrome single-band layout, nominal
tight pitch, and configured capacity, not the provider's bit placement or
byte order. Python does not infer these from the host, pixels or MEL `MONO`.

`ImageStream.receive_representation_snapshot(timeout_ms)` uses the existing
`ams_mel_ir_stream_receive_snapshot_v2` and returns a distinct frozen
`RepresentationFrameSnapshot`. It contains the same complete metadata fields
and units as the [Mono8 snapshot](py-mel-047-image-frame-snapshot.md#field-inventory)
and an `ImageRepresentation` with the admitted agreement and per-frame
`row_pitch_bytes`. Python checks the native agreement against the requested
one and checks the actual dimensions, single band, format, storage width,
row pitch and payload byte count. A subframe need not have the advertised
nominal width. Pixels are immutable bytes, unchanged, with no padding,
normalization, scaling, shifting, byte swapping or numerical decoding.

Start is explicit. Zero milliseconds polls; a finite timeout bounds the
native queue wait, not copying or cleanup. Stop drains frames already queued.
Serialize operations on each owner externally. Existing Mono8 open and both
unversioned receives are unchanged; on TIGHT_U16, those receives fail without
consuming a queued frame. The new receive also supports legacy Mono8 from the
same FIFO (`TIGHT_U8`, depth 8, `NOT_APPLICABLE` byte order, `FULL` alignment).
That descriptor is not an explicit open option. Control-only Images refuse
pixel acquisition. Metadata reception and counters remain separate.

Like PY-MEL-047, the versioned path copies the metadata and payload and
closes the native snapshot before the result is returned. A contradictory
status and handle is not a reliable transfer. Confirmed transfers are
cleaned up once on conversion or diagnostic failure. If copy and cleanup
both fail, the primary exception wins and cleanup is its cause. This is not
an opaque checkout lease: no returned object retains native memory or needs
Close. Results remain usable after subsequent receives and after Image,
Session and provider cleanup.

No Float32, packed pixels, arbitrary strides, RGB, Bayer, multiband,
ImageStack, camera integration, numerical decoding, zero-copy or NumPy.
There is no real-provider or device qualification.

## Example

After `make test-native`, set `PYTHONPATH` to `python`,
`AMS_MEL_NATIVE_LIB` to the test facade and `AMS_MEL_TEST_PROVIDER_DIR` to
the compiled test providers. Run
`python3 -W error python/examples/image_representation_snapshot.py`. It
prints the exact synthetic Mono12 bytes only after all owners are closed
and the native shutdown fence has completed.

## Coverage scope

Only the Python **Higher-bit-depth monochrome** profile changes from
`raw_binding_only` to `partial` / `mock_profile`. It remains partial for
the broader acquisition identity. This does not promote generic
`ImageListener::onImage`, `FrameHeader` or any representation identity.
The task record revalidates the shared Mono8 conversion/ownership path,
affected Image exports and compiled ctypes evidence without rewriting
predecessors or historical records.

| Python metric | Complete before → after | Mock-qualified before → after |
| --- | --- | --- |
| IR acquisition | 2/10 → 2/10 | 3 → 4 |
| IR operations | 64/84 → 64/84 | 75 → 75 |
| IR representations | 13/117 → 13/117 | 17 → 17 |
| Pooled operations | 66/311 → 66/311 | 80 → 80 |
| Pooled representations | 18/320 → 18/320 | 22 → 22 |

The history-aware delta reports zero regressions, denominator changes,
exclusion changes and unverified promotions. There is one qualified change
and one limitation change, both for the named acquisition profile.

## Initial local qualification

Implementation: `061ee9cf512d5f805f295e5c1f23f68b817b47d8`, tree
`1e2a45892d0dfbbe29ca690812306a77e66b8e6a`. The preceding candidate
`a755fab558a340ba74cefe71d10ad23038902f3e` differed only in three missing final
newlines and their two evidence hashes. All attempts are preserved under
`/tmp/py-mel-048/logs`.

| Gate | Observed result |
| --- | --- |
| `python3 -W error -m unittest test_ir_image_representation test_abi_ir test_ir_image_snapshot test_ir_image_checkout test_image_stream test_ir_image_control test_ir_image_metadata -v` | Exit 0, 194 tests; final compiled signature/layout and new acquisition repeat: exit 0, 15 tests |
| `python3 -W error -m unittest discover -s python/tests -v` | Stable rerun exit 0, 1,464 tests; see first attempt below |
| `python3 -W error -m compileall -q python`; executable example | Both exit 0; example prints `202122232425262728292a2b` after shutdown |
| `make test-native`; `make test-ada` | Both exit 0; 1,470 CTests; Ada example/test campaign including 103 IR coverage controls |
| `cargo test --manifest-path rust/Cargo.toml --workspace` | Exit 0, 1,176 passed, 19 ignored |
| `alr -C ada build`; `alr -C ada/tests run` | Both exit 0 |
| `make check` | First exit 2 at the final-newline check; repeat exit 0, including 22 production shutdown tests, 1,470 native tests, Ada format and Ada tests |
| Clang ASan/UBSan focused Python, including Mono8 and opaque checkout | Exit 0, 70 tests with ASan and UBSan enabled; leak checks run separately on releasing cases |
| Clang ASan/UBSan native `ir_stream_contract` | Exit 0, 1 test, including the C unpacked matrix; this aggregate has intentional retention cases and ran with `detect_leaks=0` |
| Leak checks, `detect_leaks=1` | Exit 0 for all five compiled Python tests (including 14 matrix entries), example, native `ir_image_layout` and `image_checkout_normal`; no suppressions |
| `make test-policy` (includes `make check-mel-api-coverage`); `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Both exit 0; 103 IR audit tests and 87 MEL regression controls passed |
| Python generated reference tests | Exit 0, 30 tests |
| Pinned `docs_ci.py build`, standalone `docs_ci.py verify --manifest-sha`, and `qualify_python_reference.py --inventory` | Each exit 0; manifest SHA-256 `03d53aa9cc261c270e2ca4ffa7fc33bbbd01c299e3a42224b78e3fa503e3b1a8` |
| Final newline, source integrity and `git diff --check origin/main HEAD` | All exit 0 after correction; source integrity checks 827 vendored files and eight workflows |

Native builds and test consumers used separate CMake trees or frozen copies.
Toolchain: Python 3.13.5, GCC 14.2.0, Clang 19.1.7, CMake 3.31.6,
Rust 1.98.1, Alire 2.1.1. The documentation lane uses GNAT 16.1.0,
GPRbuild 26.0.0, GNATdoc 26.0.0, and the pinned enhancer 0.1.8 wheel.

The initial full Python run (exit 1, 1,464 tests) observed `SIGSEGV` (child
return `-11`) in `test_pending_parent_and_provider_lifetimes_in_isolated_processes`
for `gc-parents`, with no child output. The original `python-full.log` has
SHA-256 `f1a926d3cef46b65ed6bf1124ed505724fe987adbc8db72ac0e9685dbb8451fb`.
With the same frozen facade and provider, this exact child passed 24/24 on
unchanged main and 24/24 on the candidate (`camera-baseline.txt`, SHA-256
`af332b4b3dd5911a23525fab5bcc90d2ba73919eb01aab0c6c0950effe7719b7`).
The subsequent full run passed without changing that test. The crash is
unexplained and was not reproduced: neither a fix nor a baseline defect
was established.

The first policy run exited 2 with stale newline-sensitive scopes. Three
focused controls passed on unchanged main (exit 0), and the full corrected
candidate passed; the failed policy run is not baseline evidence.
Earlier focused acquisition attempts caught test-fixture lifecycle and
diagnostic expectation errors. An initial sanitizer CTest name matched no
tests; the exact native target subsequently ran. Initial Python leak runs
with `PYTHONMALLOC=malloc` exited 1 with stacks rooted in CPython; a control
importing only standard-library modules also reported leaks (exit 1).
Releasing cases passed with the ordinary allocator, leak detection enabled,
and fresh cache paths. Documentation bootstrap attempts with the wrong GNAT
and an unpinned enhancer exited 1 and are not qualification evidence.

## Initial production ABI comparison

Independently built initial-main and candidate `Release` production
libraries (`AMS_MEL_BUILD_TESTS=OFF`) compare byte for byte. Each has 385
identical `AMS_MEL_0.1` exports, SONAME `libams_mel_c.so.0`, and the same
dynamic dependencies (`libstdc++.so.6`, `libgcc_s.so.1`, `libc.so.6`,
`ld-linux-x86-64.so.2`). Neither has test exports or RPATH/RUNPATH.
Both binaries have SHA-256
`f661844ba86edfc462de62e43e26aca189dd400442986ac242166575f4176b5d`.
The native, Ada and Rust trees, native headers/export map, vendor files and
dependency pins are unchanged.

## Integration with IRMEL-ADA-053

Refreshed `origin/main`: `86e630d6687c8a51bd28354e15cfe3ff36507c53`, tree
`bfd85942e085f16575088bc1b90c34f7ab63fc1e` (PR #350). The ordinary merge
`3c8c31ce29ebda50980f1f065967f1b864774c9a`, tree
`b29c86c35a73df261c040829df9cd4dba7c30e7f`, combined the two independent
additions to `test_abi_ir.py` without conflicts. The Python safe implementation,
example, acquisition tests, ABI probe, workflows page and reference tests are
byte-identical to the initial qualification. The merged native, Ada, Rust and
tooling trees match refreshed main exactly.

The first integrated policy, coverage delta and docs build failed on
conflicting shared-source attestations. Only this unmerged task record was reconciled:
it names `irmel-ada-053-r1` for the header, export map, legacy snapshot close and
C stream tests, and `irmel-ada-053` for the mock provider and the shared close
helper. The projected status and its predecessor (`irmel-ada-048`) are unchanged.
Python still calls the legacy close entry point, which now delegates to the
shared release implementation with no structured-result observer. No merged
evidence, locks, or upstream contracts were edited.

The reconciled qualification inputs are commit
`d48c8c1912b2f75a16939d3fbaa722d9b0ca4702`, tree
`f24bbe02df152870359d5fd5db275e47ce7c832d`. The native, Ada, Python and Rust
runtime evidence was repeated because the release engine, fixture and raw ABI
inputs changed. The MEL checks and pinned docs were repeated because the
catalog evidence, validators and Ada/Rust reference inputs changed. The
original camera failure and reproducer belong to the original frozen binaries;
neither was rerun as a standalone gate or reclassified on the new base.

Separate production CMake Release builds (`-DAMS_MEL_BUILD_TESTS=OFF`) of
refreshed main and the candidate passed byte comparison, including all **387**
`AMS_MEL_0.1` exports, SONAME and dynamic dependencies. The two new release
exports belong to PR #350; PY-MEL-048 adds none. Neither build has test exports
or RPATH/RUNPATH. Both libraries have SHA-256
`ab2ead480700051dc1ba31112bd9eabce4ccbdb74e0b3152ea8ba53bb7b0d4c7`.

| Integration gate | Result |
| --- | --- |
| `make test-policy` (includes `make check-mel-api-coverage`) | Exit 0; 103 IR audit tests, 88 MEL regression controls and remaining policy/documentation controls passed |
| `make check` | Exit 0; build-tree isolation, 22 production shutdown tests, 1476 native CTests, Ada formatting and tests, final newlines and whitespace |
| `make test-python` | Exit 0; 1465 Python tests with the rebuilt native facade and compiled mock, followed by package bytecode compilation |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace` | Exit 0; 1177 passed and 19 ignored against the rebuilt contract-test native facade |
| `MEL_BASE=86e630d6687c8a51bd28354e15cfe3ff36507c53 make check-mel-api-coverage-delta` | Exit 0; one qualification and one limitation change, exactly the Python acquisition row above |
| `make check-ada-format`; `alr -n -C ada build`; `alr -n -C ada/tests run` | Each exit 0; the Alire run used a separate detached checkout |
| Clang ASan/UBSan `ctest --no-tests=error -R '^ir_stream_contract$'` and focused Python (representation, snapshot, checkout, and checkout ABI) | Both exit 0: 1 CTest and 70 Python tests; `detect_leaks=0` for these runs |
| Clang ASan/UBSan with `detect_leaks=1`: `ctest --no-tests=error -R '^(ir_image_layout\|image_checkout_normal)$'`, `python/tests/test_ir_image_representation.py` and the executable example | Each exit 0: 2 CTests, 5 Python tests (14 agreement combinations) and expected post-cleanup bytes; no suppressions |
| Pinned documentation build and separate manifest verification (commands below) | Both exit 0; 125 informational GNATdoc warnings |
| Runtime Python reference verification (command below) | Exit 0 with the reconciled release facade; 71 source files, 301 public module exports |

The docs tools verified the enhancer 0.1.8 wheel digest
`baa45c742383d4057444ba7562bce2a8af1c6ab36ac4523d13305daa8ea1393b`
and its installed package bytes. Direct Ada checks used system GNAT 14.2.0;
documentation used the pinned toolchain listed above.

```sh
cd /tmp/py-mel-048/docs-integration-src
tools=/home/zboll/git/ams-mel-doc/.doc-tools
prefix="$tools/gnatdoc-26.0.0"
export PATH="$tools/settings/cache/toolchains/gnat_native_16.1.0_9f74f58a/bin:$tools/settings/cache/toolchains/gprbuild_26.0.1_e3f27f25/bin:$prefix/bin:$PATH"
enhancer=/tmp/py-mel-046/enhancer-0.1.8/bin/python
site=/tmp/py-mel-048/site-reconciled
manifest_sha=d33a95ef923d9568bff670a6b853c58f52b16620abba2e3b041b09cf99703370
"$enhancer" docs/tools/docs_ci.py build --directory "$site" --gnatdoc-prefix "$prefix"
"$enhancer" docs/tools/docs_ci.py verify --directory "$site" --manifest-sha "$manifest_sha" --gnatdoc-prefix "$prefix"
AMS_MEL_NATIVE_LIB=/tmp/py-mel-048/abi-candidate/lib/libams_mel_c.so.0 \
  python3 scripts/qualify_python_reference.py --root "$PWD" --inventory "$site/python-reference.json"
```

Only this task note changes after the reconciled qualification inputs. The
published HTML, implementation, tests, manifests' source inputs and coverage
record are unchanged; the standalone docs manifest remains tied to its exact
source commit, not to the later note commit. MEL-derived reports and the API
Map were compared from both checkouts and did not change with the note edit.
