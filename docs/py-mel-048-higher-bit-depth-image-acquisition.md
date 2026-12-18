# PY-MEL-048 — Python-owned higher-bit-depth IR Image snapshots

Baseline: `09daacd239f44d1e3ca101dcc4cac7ca234dcaca`, tree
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

## Local qualification evidence

Implementation: `061ee9cf512d5f805f295e5c1f23f68b817b47d8`, tree
`1e2a45892d0dfbbe29ca690812306a77e66b8e6a`. The preceding candidate
`a755fab558a340ba74cefe71d10ad23038902f3e` differed only in three missing final
newlines and their two evidence hashes. The running and completed attempts
below are preserved under `/tmp/py-mel-048/logs`; this is not a delivery record.

| Gate | Observed result |
| --- | --- |
| `python3 -W error -m unittest test_ir_image_representation test_abi_ir test_ir_image_snapshot test_ir_image_checkout test_image_stream test_ir_image_control test_ir_image_metadata -v` | Exit 0, 194 tests; final compiled signature/layout and new acquisition repeat: exit 0, 15 tests |
| `python3 -W error -m unittest discover -s python/tests -v` | Stable rerun exit 0, 1,464 tests; see first attempt below |
| `python3 -W error -m compileall -q python`; executable example | Both exit 0; example prints `202122232425262728292a2b` after shutdown |
| `make test-native`; `make test-ada` | Both exit 0; 1,470 CTests; Ada example/test campaign including 103 IR coverage controls |
| `cargo test --manifest-path rust/Cargo.toml --workspace` | Exit 0, 1,176 passed, 19 ignored |
| `alr -C ada build`; `alr -C ada/tests run` | Build exit 0; tests still active at checkpoint |
| `make check` | First exit 2 at final-newline check after 22 production shutdown tests, 1,470 native tests, formatting and Ada; repeat queued after the isolated Alire lane |
| Clang ASan/UBSan focused Python, including Mono8 and opaque checkout | Exit 0, 70 tests with ASan and UBSan enabled; leak checks run separately on releasing cases |
| Clang ASan/UBSan native `ir_stream_contract` | Exit 0, 1 test, including the C unpacked matrix; this aggregate has intentional retention cases and ran with `detect_leaks=0` |
| Leak checks, `detect_leaks=1` | Exit 0 for all five compiled Python tests (including 14 matrix entries), example, native `ir_image_layout` and `image_checkout_normal`; no suppressions |
| Standalone MEL data validation; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Both exit 0; policy/control-suite repeat active |
| Python generated reference tests | Exit 0, 30 tests |
| Pinned documentation build, standalone manifest verification and runtime reflection | Build exit 0; standalone verify and reflection sequenced separately |
| Final newline, source integrity and `git diff --check origin/main HEAD` | All exit 0 after correction; source integrity checks 827 vendored files and eight workflows |

Native builds and test consumers used separate CMake trees or frozen copies.
Toolchain: Python 3.13.5, GCC 14.2.0, Clang 19.1.7, CMake 3.31.6,
Rust 1.98.1, Alire 2.1.1. The documentation lane uses GNAT 16.1.0,
GPRbuild 26.0.0, GNATdoc 26.0.0, and the pinned enhancer 0.1.8 wheel.

First attempts are retained. The initial full Python run (exit 1, 1,464
tests) had a `gc-parents` camera-protection subprocess return `-11`. With
the same frozen facade and provider this exact child ran 24/24 on both
unchanged main and the candidate; the failure was not reproduced and its
cause is unknown. The subsequent full run passed without changing that test.
Earlier focused acquisition attempts caught test-fixture lifecycle and
diagnostic expectation errors. An initial sanitizer CTest name matched no
tests; the exact native target subsequently ran. Initial Python leak runs
with `PYTHONMALLOC=malloc` exited 1 with stacks rooted in CPython; a control
importing only standard-library modules also reported leaks (exit 1).
Releasing cases passed with the ordinary allocator, leak detection enabled,
and fresh cache paths. Documentation bootstrap attempts with the wrong GNAT
and an unpinned enhancer exited 1 and are not qualification evidence.

## Production ABI comparison

Independently built refreshed-main and candidate `Release` production
libraries (`AMS_MEL_BUILD_TESTS=OFF`) compare byte for byte. Each has 385
identical `AMS_MEL_0.1` exports, SONAME `libams_mel_c.so.0`, and the same
dynamic dependencies (`libstdc++.so.6`, `libgcc_s.so.1`, `libc.so.6`,
`ld-linux-x86-64.so.2`). Neither has test exports or RPATH/RUNPATH.
Both binaries have SHA-256
`f661844ba86edfc462de62e43e26aca189dd400442986ac242166575f4176b5d`.
The native, Ada and Rust trees, native headers/export map, vendor files and
dependency pins are unchanged.
