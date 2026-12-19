# PY-MEL-049 — Safe Python-owned Float32 Image acquisition

Starting main: `0b90cc0f24cb48fd41ff0d89b03cec36b1b3e983` (PR #352), tree
`18b9d5933ffe79abac3a966238ed16a7b2c2f904`.

## Contract and implementation boundary

The existing `Session.open_image_stream_with_agreement` and
`ImageStream.receive_representation_snapshot` accept `PixelStorageProfile.TIGHT_F32`
with depth 32, `FULL`, and explicit `LITTLE` or `BIG`. Depth 32 describes the
IEEE 754 binary32 encoding width, not significand precision. This is a
single-band `MONO` host-memory profile: every pixel takes four bytes; pitch
and payload length use the actual width and height. No ABI layout, export,
default, owner hierarchy, or public method signature changes.

The pinned IR MEL headers (`8d9224519f12b44e0b28815755c56a32a28d24a0`)
expose format, dimensions, band count, depth and nominal capability pitch,
not a scalar encoding tag or byte order. Native v2 additionally checks the
Float32 capability channel identity and advertised pitch and capacities.
On delivery it checks the actual frame layout and registered buffer span.
Python checks all four descriptor fields against the explicit agreement,
requires exact tight pitch and payload size, and uses the existing checked
span and complete metadata copy. Neither layer can detect a provider that
silently substitutes another same-shaped encoding or byte order.

The snapshot owns exact bytes: no decoding, swapping, scaling, normalization,
or NaN canonicalization. Both unversioned receives refuse an explicit
Float32 stream without dequeuing. Start is explicit; Stop drains the FIFO;
poll and timeout semantics are unchanged. Callers serialize Image operations
externally. Control-only Images cannot acquire pixels; metadata and opaque
checkout retain their separate contracts. The native snapshot is closed once
before publication, and a failed close is not retried. A copy exception takes
precedence over a simultaneous close failure. The resulting value has no Close
obligation and survives Image, Session and provider closure.

No ImageStack/StackedImage, multiband, packed or arbitrary-stride layouts,
rendering, arithmetic, calibration, sensor-specific processing, borrowed
pixel views, numerical decoding API, or real-provider/hardware qualification.
Unrelated native sanitizer work is out of scope.

## Evidence scope

The existing compiled mock provides both orders, exact signed-zero, finite,
subnormal, infinity and distinct quiet NaN payloads, application and internal
checkouts, metadata coexistence, a narrower actual frame, and refusal cases.
Python boundary fixtures cover malformed descriptors and spans, copied nonempty
metadata collections, signaling NaN bytes, and ownership/error precedence.
There are no new mock fixtures. The corresponding Ada value decoders are not
used by Python. The example is `python/examples/image_float32_snapshot.py`;
run with the compiled mock, using `--byte-order little` or `--byte-order big`.

The only coverage decision extended is Python IR's `Higher-bit-depth
monochrome` acquisition profile; it remains `partial / mock_profile`. The
existing integer evidence remains applicable. No upstream representation
declaration gets credit for being carried by the shared route.

## Qualification — frozen implementation

Incorporated main was the starting main above (`0b90cc0f24cb48fd41ff0d89b03cec36b1b3e983`); no merge was needed.
Qualified implementation: `b961d800cedc02537aacef6602df4fc05fcf91e8`, tree `f8a08b2a25aeed361ed6a6f32edfea35fd231311`. Linux x86-64, GCC/GNAT
14.2.0, Clang 19.1.7, Python 3.13.5, Rust 1.98.1 and Alire 2.1.1. Full logs,
exit markers, exact driver scripts and separate build directories are under
`/tmp/py-mel-049.LAPJR2`. The final note-only commit does not enter the runtime, coverage or API
documentation inputs. The PR records the delivered and synthetic identities.

Changed implementation: `python/ams_mel/_image_snapshot.py`, `_session.py`,
and `_image.py`. Tests: `test_ir_image_float32.py`, one updated diagnostic
assertion in `test_ir_image_representation.py`, and the Python reference
regression. Documentation: the Python IR workflows page, the executable
example, this note, and one task-owned declaration-scoped coverage record.
Native/Ada/Rust sources, the compiled mock, raw ctypes declarations, vendored
headers, dependency pins and CI are unchanged. The existing C11 ABI probe
already checks the Float32 value, layouts and versioned signatures.
The pinned IR Git evidence was reconstructed with `frozen_sources` from
`scripts/check_ir_api_coverage.py`. `ImageChannel.h`, `Buffer.h`,
`ChannelCapability.h`, `CommonIR_MEL.h`, `FrameHeader.h` and `ImageListener.h`
each match the corresponding vendored file byte-for-byte (exit 0, object
identities in `pinned-ir-headers.log`).

### Focus and negative controls

The `registration020-acquisition-f32-pixel-` cases `binary32` and `big`
deliver 4 × 3 frames from a checkout offset by one byte. The compiled oracles
check all twelve words byte-for-byte, including both signed zeros, positive
and negative finite values, subnormals, infinities and two quiet NaN payloads.
Application and internal frames (33 then 32) have separate releases. The
`subframe` case advertises 4 × 3 but returns 2 × 3, yielding an 8-byte pitch
and 24 bytes. Refusal cases: `padded`, `narrow`, `cap-bands`, `wrong-id`,
undersized capacity, and callbacks `short`, `bands`, `integer`, `overflow`,
`zero`, and `rgb`. The control-only case is `image-control-zero`. Nonempty
flags and state records and two signaling NaNs are **Python boundary**
fixtures, not compiled-mock fixtures. The existing full rich Mono8 snapshot
still exercises the complete compiled metadata payload.

With `PYTHONPATH=$PWD/python:$PWD/python/tests`, `AMS_MEL_NATIVE_LIB` set to
`native/build-tests/lib/libams_mel_c.so.0` and `AMS_MEL_TEST_PROVIDER_DIR` set
to `native/build-tests/test-providers` (absolute paths):

```sh
python3 -W error -m unittest -v test_ir_image_float32 test_ir_image_representation test_abi_ir test_ir_image_snapshot test_ir_image_checkout test_image_stream test_ir_image_control test_ir_image_metadata test_session
python3 -W error python/examples/image_float32_snapshot.py --byte-order little
python3 -W error python/examples/image_float32_snapshot.py --byte-order big
ctest --test-dir native/build-tests --output-on-failure --no-tests=error -R '^ir_float32_contract$'
```

Each exited 0: 223 Python tests, two after-cleanup byte dumps,
and one CTest. First Python run (`focused.log`, exit 1) counted malformed
callbacks incorrectly in six subtests. The corrected test independently
checks the received count, malformed count and absence of delivery. The
focused native build command first hit the tool's 30-second limit while
building the mock; the resumed build exited 0. No incomplete command is
counted as a pass.

`python3 /tmp/py-mel-049.LAPJR2/mutations.py` exited 0. Three clean-control processes exited 0;
three isolated mutants exited 1 as expected: admitting depth 16 or skipping
Float32 pitch validation caused `MelError not raised`; reversing copied
Float32 bytes caused an exact-byte assertion failure. All copied inputs were
restored; the repository never contained mutations.

### Repository and documentation gates

| Command | Actual result |
| --- | --- |
| `CTEST_PARALLEL_LEVEL=6 make check` | Exit 0; build isolation, 22 production shutdown tests, 1491 native CTests, Ada format, direct GPR Ada tests/examples, newlines/whitespace |
| `make -o test-native test-python` | Exit 0; 1480 tests and package bytecode compilation |
| `CARGO_BUILD_JOBS=8 make -o test-native test-rust` | Exit 0; 1177 passed, 19 ignored |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Exit 0 / 0 |
| `python3 -W error -m compileall -q python/ams_mel python/tests python/examples` | Exit 0 |
| `make test-policy` | Exit 0; includes `make check-mel-api-coverage` and `make check-ir-api-coverage` (103 historical IR tests, 88 MEL controls), plus policy/documentation regressions |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta`; `make generate-mel-api-coverage` | Exit 0 / 0; one limitation change only |
| `python3 scripts/check_doc_source_integrity.py`; `python3 scripts/check_final_newlines.py`; `git diff --check origin/main HEAD` | Exit 0 / 0 / 0 and clean candidate working tree |

The Python and Rust Make targets reuse the native prerequisite completed by
`make check` rather than rebuilding the test facade during a campaign. Alire
ran after both consumers. The import-only native GPR emits its existing
no-C-sources warning; no Ada sources changed.

Pinned documentation used GNAT 16.1.0, GNATdoc 26.0.0, and the checked
enhancer 0.1.8 environment. In the detached candidate checkout:

```sh
tool=/tmp/py-mel-046/enhancer-0.1.8/bin/python
prefix=/home/zboll/git/ams-mel-doc/.doc-tools/gnatdoc-26.0.0
site=/tmp/py-mel-049.LAPJR2/site
"$tool" docs/tools/docs_ci.py build --directory "$site" --gnatdoc-prefix "$prefix"
"$tool" docs/tools/docs_ci.py verify --directory "$site" --gnatdoc-prefix "$prefix" --manifest-sha f42b03fd9c7791f3a3f4b617c399181aeacd1f882ebe70aa68373bf375d7bed8
AMS_MEL_NATIVE_LIB=/tmp/py-mel-049.LAPJR2/release-candidate/lib/libams_mel_c.so.0 python3 scripts/qualify_python_reference.py --root "$PWD" --inventory "$site/python-reference.json"
```

All three exited 0. The manifest contains 3475 payloads; GNATdoc
reported 5735/5747 documented elements and
125 informational warnings. Runtime verification reflected
71 Python sources and 301 public module exports.

### Production ABI and coverage

Both revisions were independently configured with `cmake -S <native> -B
<build> -DAMS_MEL_BUILD_TESTS=OFF -DCMAKE_BUILD_TYPE=Release`, built with
`cmake --build <build> -j6`, and compared (`cmp`, `readelf --dyn-syms --wide`,
`readelf -d`, and comparison with `native/src/exports.map`); both lanes
exited 0. Binaries are byte-identical: SHA-256
`aaa8adde90a29aa5d933ed18a9cfddee78cbf5cd3fe4c7c80090f79fa5330ee9`.
Refreshed main and candidate both define 387 `AMS_MEL_0.1` functions, all and
only the production export map entries. SONAME `libams_mel_c.so.0` and NEEDED
`libstdc++.so.6`, `libgcc_s.so.1`, `libc.so.6`, `ld-linux-x86-64.so.2` match;
neither has test exports or RPATH/RUNPATH.

Baseline and candidate `summary.json` and `aggregates.json` are byte-identical.
The ledger differs only in the Python acquisition limitation described above.

| Python metric | Complete / applicable before → after | Other statuses (unchanged) |
| --- | --- | --- |
| IR acquisitions | 2/10 → 2/10 | 2 partial, 1 raw, 5 missing |
| IR operations | 64/84 → 64/84 | 11 partial, 8 raw, 1 missing |
| IR representations | 13/117 → 13/117 | 4 partial, 10 raw, 1 missing, 89 unverified |
| IR inherited | 38/56 → 38/56 | 18 partial |
| IR interfaces | 1/12 → 1/12 | 10 partial, 1 raw |
| IR constants | 0/4 → 0/4 | 4 unverified |
| Pooled operations | 66/311 → 66/311 | 14 partial, 96 raw, 135 missing |
| Pooled representations | 18/320 → 18/320 | 4 partial, 10 raw, 28 missing, 260 unverified |
| Pooled inherited | 39/140 → 39/140 | 18 partial, 13 raw, 70 missing |

Zero unrelated regressions, denominator changes, exclusions, qualification
changes or promotions. The task record names the existing Python Image
profile decision and each active declaration/export predecessor. This is
evidence for the restricted profile, not independent technical approval.

### Sanitizers and preserved diagnostics

Clang 19 with `-g1 -fsanitize=address,undefined -fno-sanitize-recover=all
-fno-omit-frame-pointer -shared-libasan`, Debug and separate CMake/Ninja tree.
Python preloaded the matching Clang ASan runtime. Fatal sanitizers, no
suppressions; see `focused-controls.sh` and the sanitizer logs in the evidence
directory. The native CTests (Float32, layout, and selected checkout paths)
passed 5/5 (exit 0), and releasing cases passed 4/4 with leak detection on
(exit 0). Focused Python Float32, all 14 U16 agreements, full metadata and
checkout ownership passed 71 tests (exit 0). The
leak-enabled Python matrix passed 16 tests
(exit 0) with a fresh `PYTHONPYCACHEPREFIX` and `PYTHONDONTWRITEBYTECODE=1`;
both leak-enabled examples also exited 0.

The earlier broad Python sanitizer run `san-python.log` exited 1 because
the Mono8 shared FIFO test expected a timeout after two frames while the
asynchronous fixture can deliver a third rich frame. That frame carries
Reserved13, which legacy Receive reports as an unknown type. The same
diagnostic reproduced on unchanged main with the same sanitized facade and
provider (1/16, `san-baseline-mono8-1.log`); no test was weakened and the
fixture timing remains unchanged.

The initial leak-enabled Python run `lsan-python.log` passed its assertions
but exited 1 with a 741-byte allocation rooted in CPython import, not in a
native acquisition stack. The exact report also reproduced when running
the baseline agreement test and when merely importing unchanged main's
`test_common_channel` without opening a Session
(`lsan-baseline-boundary.log`, `lsan-main-load-test_common_channel.log`).
The clean-cache leak runs and examples above do not suppress reports or
claim that the CPython/import behavior is fixed. No device, real-provider,
big-endian host, or full native sanitizer qualification is claimed.
