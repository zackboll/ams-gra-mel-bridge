# IRMEL-ADA-048 — Opt-in higher-bit-depth monochrome acquisition

## Contract

This is a byte transport contract between consumer and provider, not a new
MEL PixelFormat, a PFNC mapping or a negotiation. The [pinned declarations](irmel-ada-047-pixel-representation-foundation.md#what-the-pin-says)
report dynamic range separately from frame bits per pixel. The bridge copies
the agreement before attachment and never switches it, including on restart.

| Agreement | Capability depth | Frame bpp / storage bits | Alignment |
|---|---:|---|---|
| Legacy Mono8 | 8 | 8 / 8 | Full_Width, byte order irrelevant |
| Mono10 | 10 | 16 / 16 | Least_Significant or Most_Significant |
| Mono12 | 12 | 16 / 16 | Least_Significant or Most_Significant |
| Mono14 | 14 | 16 / 16 | Least_Significant or Most_Significant |
| Mono16 | 16 | 16 / 16 | Full_Width only |

The last four require explicit little or big endian order. One unsigned,
byte-aligned scalar per column, one band, Mono. Alignment concerns the low
or high bits of a scalar, not the position of its first octet. For example,
12 significant bits do not become 16 just because the container is 16 bits.
The bridge neither validates unused bits nor swaps, masks or decodes bytes.

At v2 Open the capability must match format, band count and depth. Its
positive nominal dimensions must fit the configured Buffer and its pitch
must equal twice its width. Nonzero advertised image size must match that
tight nominal span; nonzero buffer size must cover it and fit the allocation.
Zero size fields supply no additional size constraint, never a substitute for
checking dimensions, pitch or checkout bounds. Control-only attachment and
the legacy Mono8 capability checks do not acquire these new requirements.

Each callback independently checks FrameHeader format, bands, bpp and actual
positive dimensions. [Acquisition::admit and checked_layout](../native/src/internal/ir_image_layout.hpp)
check width against SIZE_MAX / 2 before multiplication and the remaining rows
against (SIZE_MAX - row) / pitch. Tight pitch equals row, so the result is
exactly 2 × width × height, without final padding. A smaller subframe has its
own row length. Sensor offsets are not byte offsets. **Providers must deliver
tight rows for every frame**: MEL supplies no per-frame stride or payload
length, so hidden padding or falsely labelled samples cannot be detected from
capacity. Reject a contradictory advertised pitch rather than guessing.

## ABI and public Ada

Two additional `AMS_MEL_0.1` exports. No existing record, signature, enum,
symbol version or SONAME (`libams_mel_c.so.0`) changes.

* `ams_mel_ir_stream_open_v2` takes the existing stream config plus a required
  `ams_mel_ir_acquisition_v1`. `TIGHT_U16` fixes frame/storage width, unsigned
  interpretation and row policy. Invalid agreements return `INVALID_ARGUMENT`;
  incompatible capabilities return `INITIALIZATION_FAILED` after successful
  detach. The original Open remains Mono8 only.
* `ams_mel_ir_stream_receive_snapshot_v2` takes a required representation
  output. It copies the queued admitted profile, depth, byte order, alignment
  and actual pitch on success for **either** Open. The ordinary snapshot view
  gives the other reported fields and `pixels.size`. Together these describe
  the entire frame without another capability query or another accessor.
  Keep using snapshot Close. Both old receives refuse v2 streams with
  `INITIALIZATION_FAILED` before waiting or touching the FIFO. Root Ada
  `IR.Receive` raises `Provider_Error` there. Safe Rust and Python stay on
  legacy Open and retain their Mono8 checks; only sys and ctypes mirror v2.

With `IR` and `Image` renaming `AMS.MEL.IR` and its Image child, respectively,
and an open Parent and sized Config:

```ada
declare
   use type Image.Bit_Alignment;
   Stream : IR.Image_Stream := Image.Open
     (Parent, Config, (Image.Mono12, Image.Little_Endian, Image.Least_Significant));
begin
   IR.Start (Stream);
   declare
      Frame : constant Image.Full_Frame := Image.Receive (Stream, 1_000);
      Layout : constant Image.Image_Representation := Image.Representation (Frame);
      Position : constant Image.Bit_Alignment := Image.Alignment (Frame);
      Bytes : constant IR.Pixel_Array := Image.Pixels (Frame);
   begin
      if Layout.Payload_Bytes /= Bytes'Length
        or else Position /= Image.Least_Significant
      then
         raise Program_Error;
      end if;
   end;
   IR.Stop (Stream);
   IR.Close (Stream);
end;
```

The [compiled public example and matrix](../ada/tests/src/ams_mel_ir_unpacked_example.adb)
also uses `Acquire_Frame`, `Copy_Pixels`, callback-scoped `With_Pixels` and
explicit lease Close. Both owners copy the native description after checking
Ada bounds and dimensions. `Alignment` complements the unchanged public
record. `Pixel_Count` and `Payload_Byte_Count` count bytes. Independent copies
survive Close, not borrowed views. A closed lease has zero bytes.

## Ownership and limits

The existing registered range must match the actual checkout base, not the
identity of a descriptor. The provider's signed capacity must be positive
and fit that non-wrapping range. The displacement from base to image must
fit capacity minus the complete span. Prefix bytes and spare capacity are
excluded. The same armed callback release handles malformed, stale and
drop-incoming cases. The existing bounded internal pool plus at most 16
application registrations retains actual checkouts; release failure or
exception parks the graph without retry. Disable separates epochs and does
not unregister. Drain and unregister application Buffers before terminal
Close. An internal lease can outlive logical Close and defer physical cleanup.
Shutdown still fences active and uncertain ownership. No new promise of
callback quiescence.

Packed, signed, ambiguous 32-bit Mono, floating-point, multiband, RGB, Bayer,
GPU/RDMA and StackedImage acquisition remain unsupported. IRMEL-ADA-049 can
use a distinct explicit IEEE binary32 profile with 32-bit field and frame
width, explicit order, full alignment and checked four-byte rows. Require
positive provider agreement on IEEE semantics and test exceptional bit
patterns without numeric conversion. Reuse Report, Agreement, checked_layout,
the queued representation and lifetime engine; never infer float from bpp.

## Coverage and identity

Baseline #325 `0583557467a1afd7211df0199f0edc3169d8133a`, tree
`e68c8a9b6d67d8294497d22aa5c2a9199fa836d6`. Implementation
`e1664294dabd217cc12c72fadf2af3a902d3965f`, tree
`f0eec3c7dc89811701592b4c8255c71c5e40dfd1`. Qualification candidate
`e5ee023dc14cdfca4ee7a1d6e5656df7d35b95df`, tree
`5b4e3b28acb21b57443f0fe2e78772474130b5bf`. Final head and integration
identities are recorded outside their own trees in the PR. Concurrent
#326 (Rust Instrumentation), #327 (RF provider versions) and #328 (Python
Scheduling Disable) were open, not baseline evidence.

Ada IR remains 75 fully supported, 7 partial, 2 missing, 0 native-only of
84 consumer operations, plus 64 provider-only and 38/38 metadata registrations.
ImageListener and generic application-managed buffers remain partial. The
The original pre-migration candidate's 14 exact transitions covered the
higher-depth profile (missing to partial native/Ada, raw only Rust/Python),
the listener and four carrier limitations on native and Ada. No change to
denominators, exclusions or complete counts. Only merged work is included.

## Qualification — Linux x86-64, synthetic providers only

GCC Release production `readelf --dyn-syms --wide`, sorted defined
`ams_mel_*@@AMS_MEL_0.1` type/binding/visibility/name: 376 → 378,
SHA-256 `b24d2fe566cc45f967cdd64fdeda9ff9c1ad251457c18d5d1ce29207764e8ae2`
→ `71dc589d66464bf39063c10783fe8cefd7313afc3c22297a4859fb350752b6a2`.
GCC and Clang C11 baseline/candidate size/alignment/offset probes unchanged:
frame 136/8/required 128, snapshot 232/8/pixels 216, config 152/8/buffer size
136, capability 248/8/row pitch 44. New acquisition 16/4/alignment 12,
representation 24/8/row pitch 16. No 32-bit, real-provider or hardware claim.

* `cmake -S native -B <tree> -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=<mode>`,
  `cmake --build <tree>` and `ctest --test-dir <tree> --output-on-failure`:
  GCC 14.2.0 and Clang 19.1.7, Debug and Release, **1,394/1,394 each**.
  The first matrix caught a mock scenario prefix matching legacy unregister
  tests. Narrowed that fixture selector and reran; no production workaround.
  With tests OFF, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON` and separate
  `AMS_MEL_SHUTDOWN_IR_MOCK` and `AMS_MEL_SHUTDOWN_RF_MOCK` paths, GCC
  Debug and Release **21/21 each**, including uncertain unpacked release,
  metadata coexistence and shutdown while application registrations persist.
* Both toolchains, `-std=c11` (stream, registration and shutdown tests) and
  `-std=c++20` (stream, mock, layout test), `-Wall -Wextra -Werror
  -pedantic-errors -fsyntax-only`: passed. `sha256sum -c` checked all 825
  vendor entries; unchanged tree `47a16b10c1382f84814d63549f1d082c852d1c79`.
* Clang `-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all`,
  `-fsanitize=address` and `-fsanitize=address,undefined`, executable linker
  flag `--driver-mode=g++`, `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1`,
  `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. CTest `--repeat
  until-fail:3 -R '^(ir_unpacked_|ir_image_layout$|ir_stream_contract$|channel_buffer_registration_acquisition_)'`:
  **58/58 in each configuration**, 348 executions, no sanitizer findings.
  No leak claim for deliberately retained graphs. Includes exact fit, offset,
  invalid base/capacity, overflow, malformed headers, queue saturation,
  reentry, release failure/throw, disabled callback and restart.
* `make format-ada`, `make check-ada-format check-ada-docs-changed` (17
  declarations, zero invalid), `make check`, `alr -n -C ada build` and
  `alr -n -C ada/tests run` passed. `make check` includes build isolation,
  native and Ada suites and the compiled example. Also ran the example
  against the production Release facade. The imported native GPR emits its
  existing no-C-sources warning. After the first full run, only comments
  changed in library sources; added public Ada refusal cases and reran
  the example, `make test-ada` and both Alire commands successfully.
  `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`
  and `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets
  -- -D warnings` passed.
* `make test-rust test-python` passed: Rust 1,143 passed and 18 ignored,
  Python 1,283 passed plus byte compilation with warnings as errors.
* `make test-policy` passed 486 controls, including `check-ir-api-coverage`
  (103), `test-mel-api-coverage` (36) and `check-mel-api-coverage`.
  `make generate-mel-api-coverage` repeated without diff. The first
  `MEL_BASE=origin/main make check-mel-api-coverage-delta` correctly refused
  14 unreviewed events; exact records now pass. Baseline ledger SHA-256
  `c864b58b2a32f45fd363aef29415e1b7fa3685aed008e4d30111344cd95ad96d`,
  candidate `2f7e839d04ff3ff1ed7c0c9b393cc321eeb03fb98de88176ea4c4f59b34b2c34`.

### Pinned source-derived publication

Local-only clean detached candidate, pinned Alire 2.1.1, GNAT 16.1.0,
GPRbuild 26.0.1, GNATdoc 26.0.0 and enhancer environment. No deployment.

```sh
export PATH="$PWD/.doc-tools/bin:$PATH" ALIRE_SETTINGS_DIR="$PWD/.doc-tools/settings"
export GNATDOC_PREFIX="$PWD/.doc-tools/gnatdoc-26.0.0" OUT="$PWD/.doc-tools/current"
python3 scripts/check_doc_source_integrity.py
alr -n -s "$ALIRE_SETTINGS_DIR" -C docs/toolchain exec -- sh -ec '
  cd ../..
  .doc-tools/enhancer/bin/python docs/tools/docs_ci.py build --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUT"
  .doc-tools/enhancer/bin/python docs/tools/docs_ci.py verify --gnatdoc-prefix "$GNATDOC_PREFIX" --directory "$OUT" --manifest-sha "$(sha256sum "$OUT/manifest.json" | cut -d" " -f1)"'
```

Build and separate verification passed. Candidate manifest SHA-256
`f4b0a7c0aa488803f5b4ee3419ba7a884ffa32d9c88e7c1ce928bfc3b454f672`.
Rechecked all 3,410 payload hashes against the candidate identity. Ada
5,630/5,642 documented (99.7873%), 125 informational GNATdoc warnings;
Rustdoc 1,976 HTML plus 707 assets, Python 342 HTML plus 3 assets.

## R1 — Reconciliation with MEL-COVERAGE-002

Main `4633f93694f3b8df8a863c979842c58c3c9b963f` introduces immutable baseline inventories and append-only task-owned evidence. This integration preserves the frozen inputs and leaves generated reports under `build/coverage/`. The four acquisition-profile decisions and two ImageListener carrier decisions are recorded in [task-local evidence](coverage/changes/ada/ir/irmel-ada-048.json). The eight earlier limitation-only header/type entries remain the historical frozen facet audit; the new acquisition and operation limits describe the expanded carrier profile without claiming a new type-facet audit. No operation or representation completeness promotion, denominator or exclusion change is requested.

The named `Open_Image_Stream` forwarding body and the original `Mono8_Representation` helper remain real implementation units, preserving the frozen source identities. The helper supplies the same checked Mono8 layout on the nonempty legacy path; the new profile continues using its admitted snapshot description. Changed declaration checkpoints were calculated using the current scope-extraction rules and cross-checked against the frozen baseline for the previously tracked split native and Ada bodies. The existing local qualification above applies to the original candidate. No new local compiler, sanitizer or publication run is claimed; fresh hosted qualification of the integrated candidate is required.
