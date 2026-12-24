# IRMEL-ADA-062 — Validated frame lease storage bounds

`AMS.MEL.IR.Image.Storage_Bounds (Lease)` returns `Frame_Storage_Bounds`, an
ordinary Ada value with five `Interfaces.Unsigned_64` fields:

| Field | Meaning |
| --- | --- |
| `Allocation_Bytes` | Size of the matched registered host allocation. |
| `Buffer_Capacity_Bytes` | Positive `Buffer::getSize()` report at admission, not the image extent. |
| `Buffer_Offset_Bytes` | Zero-based offset of `getBufferAddress()` from the allocation base. Always zero under the existing admission rule. |
| `Image_Offset_Bytes` | Zero-based offset of `getImageAddress()` from the same base. Zero is a valid value, not a sentinel. |
| `Image_Bytes` | Exact validated readable image extent, equal to `Representation (Lease).Payload_Bytes`. |

Use `Representation` for actual frame dimensions, row pitch, encoding and byte
order. Storage offsets are unrelated to the sensor row and column offsets. A
closed or consumed lease raises `Provider_Error`; an independently held
internal lease can still be queried after logical stream and Session closure.
Do not race a query against Close of the same lease. The returned value holds
no address, provider reference, allocation claim or release obligation and can
be saved across lease closure and provider shutdown. It grants no new read
capability. Neither `Full_Frame` nor opaque `Checkout_Lease` has this query.

The [compiled public Ada example](../ada/tests/src/ams_mel_ir_frame_storage_bounds_example.adb)
registers 32 bytes and checks an actual 4 × 3 Mono8 image with reported capacity
17, offsets 0 and 5, and extent 12. The final image byte is byte 16 (zero-based),
not the end of the allocation. It also checks the pixel oracle and separate
sensor offsets, rejects queries on consumed owners, and uses a saved value
after successful shutdown. The
[C11 regression](../native/tests/test_ir_frame_storage_bounds.c) additionally
checks a 2 × 3 subframe, equal starts, malformed deliveries, getter/release
counts, and one-shot refusal/exception with retained provider ownership.

## Admission and ABI

The ordinary Image callback uses its existing profile and extent calculation.
While matching the host registration, it checks the address range without
forming out-of-allocation pointers. The Buffer address must equal the
registered base; the signed capacity must be positive and fit the registration;
and the image start and full nonempty extent must fit the capacity. The
containment check yields the scalars directly, with no second layout calculation.
Malformed deliveries are rejected before queue publication. Scalars travel
with the existing queued frame into its retained snapshot. Queries perform no
provider call, allocation, release, or new retention. Close, deferred cleanup,
registration and automatic release observations use the existing paths.

The sole new export is `ams_mel_ir_frame_snapshot_storage_bounds_v1` at
`AMS_MEL_0.1`. It copies `ams_mel_ir_frame_storage_bounds_v1`: five `uint64_t`
fields in the Ada field order above (LP64 size 40, alignment 8, offsets
0/8/16/24/32). Null owner or output returns `AMS_MEL_INVALID_ARGUMENT` without
an output write; a consumed C handle must be treated as null, never dereferenced
through a stale alias. All existing layouts, signatures, symbol versions and
the SONAME are unchanged (404 → 405 production exports). Ada private imports,
private ctypes, and Rust sys mirror the ABI; no safe Rust or public Python
query is added.

## Coverage boundary

Both Buffer address operations remain **partial** for native and Ada. The
existing standalone Host_Buffer address classification is unchanged. The new
projection applies only to validated registered-host ordinary frame leases,
not arbitrary provider addresses, opaque checkouts, stacked images, GPU/RDMA,
packed or multiband acquisition. The ABI getter is a saved-value projection;
it is not a second dispatch of either upstream getter. The existing direct
operation evidence remains in place; the task record also scopes the callback,
containment, query, bindings and regression evidence for the new projection.
There are no operation/representation promotions or denominator, exclusion, or
qualification-class changes. Ada IR remains 76/84 operations, 114/117
representations and 56/56 inherited exposures complete.

## Provider interoperability

The [opt-in public Ada witness](../ada/tests/src/ams_mel_ir_gige_storage_bounds_example.adb)
passed against the separately built SDK-free GigE provider at
`f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde`. Its published
`examples/deployment.json` selects `camera-test-a`, backend `synthetic`,
profile `mono_free_running_v1`, device `synthetic-0`. Discovery identified
the 64 × 48 single-band Mono8 profile; the observed allocation, reported
capacity, and image extent were all 3,072 bytes. Both offsets were zero.
The provider was built from a Git archive using CMake/Ninja Release with
`BUILD_TESTING=OFF`, target `gige_mel_provider`; only the synthetic provider
was loaded, with `GIGE_MEL_DEPLOYMENT_CONFIG` pointing at that archived
configuration. No provider-repository edits, optional camera SDK, physical
camera, Squall or hardware qualification were involved.

## Qualification

Main was refreshed from `dfcadf8301dd256d588414930c829c5fb399122f`
(already including #386) to `6fdef202c39ebed61608a028f534b47a709be59c`.
Open PR #387 touched the checkout test, not the added tests; it merged into
the latter baseline. Its checkout test/QA note/record did not change the
inputs of the focused bounds, GPR example, sanitizer or SDK-free provider
checks. Open PR #382 was documentation/evidence for another operation.

| Isolated check | Result |
| --- | --- |
| GCC Release CTest `^ir_(frame_storage_bounds\|image_layout\|float32_contract\|frame_release_result\|image_automatic_release)` | 20/20 passed. |
| `gprbuild -p -P ada/tests/ams_mel_tests.gpr ams_mel_ir_frame_storage_bounds_example.adb`, run with production facade and separate mock provider | Passed. |
| `python3 -W error -m unittest test_abi_ir` (production facade) and `cargo test --manifest-path rust/Cargo.toml -p ams-mel-sys --test frame_storage_bounds_abi` | 46 Python tests and one Rust test passed; fixed-width layout checked against compiled C11. Ada verifies all five values through the private C import. |
| Clang 19 ASan + UBSan (including C++ vptr), `detect_leaks=0`, `halt_on_error=1` | 76/76 passed: bounds, layout, Float32, release, automatic release, unpacked and registration/acquisition selection. |
| Clang 19 TSan, `halt_on_error=1` | 12/12 passed: the ten bounds cases plus Float32 and frame release result. No full-repository TSan rerun. |
| GCC Release, tests-disabled production shutdown build, `^production_shutdown_(image\|reentry\|unpacked\|float32-lease)` | 7/7 passed using separately built mocks. |
| `make check` | Passed: build isolation (25 selected CTest cases), 1,678 native CTest cases, and full direct-GPR Ada regressions including the new example and the existing unpacked and Float32 examples. |
| `alr -n -C ada build`; `alr -n -C ada/tests run`; separate `alr -n -C ada/tests exec -- ...` for the new example | Crate build, Ada smoke suite, and compiled bounds example passed from a separate source export. |
| `cargo test --manifest-path rust/Cargo.toml --workspace` | 1,215 passed, 20 ignored. Production symbol inspection matched the complete map and found no removals. |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel` | 1,520 tests passed against the stable test facade; package byte-compilation passed. |
| `python3 scripts/check_mel_api_coverage.py`; `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed on incorporated main `6fdef202`: four limitation cells for two getters, zero other changes. Ledger SHA-256 `d7c27fac9ec0e917109bd6e758f27aa8288f926220cb03d4e3a7f2d77d53172e`. |
| `make test-docs-ci`; `python3 -W error scripts/check_doc_source_integrity.py` | 152 documentation controls passed; 827 vendor files and eight workflows verified. |
| `docs/tools/docs_ci.py build` with GNAT 16.1.0, GNATdoc 26.0.0, enhancer 0.1.8, and Rust 1.98.1 | Passed source-derived generation and verification at `8f644758`, before this qualification-only prose update. Both Ada declarations appear in the published API. The 138 GNATdoc warnings are informational. |
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`, `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` | Passed; two documented public declarations, zero invalid annotations. GNATformat emits the existing imported C-project warning. |

The first focused run stopped at the intentionally retained release-refusal
case during normal process-exit drain. Like the production shutdown retention
fixture, the dedicated child now checks bounded shutdown/retention before
calling `_Exit`, and CTest enforces a timeout. The first sanitizer builds
exposed a missing final newline in the new C source. ASan/UBSan link attempts
then exposed missing C++ UBSan runtime symbols for the C linker, duplicate
runtime definitions when linked wholesale, unevaluated CMake linker flag
syntax, and missing `libstdc++` for the C runtime link. The passing Clang run
uses `-fsanitize=address,undefined -fno-omit-frame-pointer` in both compiler
flags and sets `CMAKE_C_STANDARD_LIBRARIES` to the Clang 19 C++ UBSan archive
followed by `-lstdc++`, without changing repository flags. The first
production-shutdown configure attempt predated the RF mock build and
correctly rejected the missing separate DSO. The initial Rust aggregate run
found the stale hard-coded export count; the updated exact inventory test is
also covered by the task's successor checkpoint. A policy and documentation
attempt made before that checkpoint correctly rejected the stale evidence.
The first pinned documentation attempt used the wrong local enhancer version;
the pinned toolchain requires enhancer 0.1.8. The first Python aggregate run
overlapped a facade relink by `make check`, causing four child loader errors
(`file too short` / `invalid ELF header`); the isolated lifetime rerun passed
once the DSO was stable. The first separate Alire example invocation passed an
environment override owned by Alire; removing it let Alire resolve the provider
directory itself. No existing finding from
[NATIVE-QA-009](native-qa-009-ir-concurrency.md#remaining-backlog-and-limits)
is changed; no LeakSanitizer or general provider-retirement claim is made.

### R1 — ABI inventory policy correction

The [hosted policy job for PR #390](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/51101286009/job/157796825263)
failed on reviewed head `484916d8`. The local policy rerun reproduced its sole
failure: `test_production_imports_match_their_identities` saw 405 imports but
still expected 404. R1 updates only that exact expected count; the import
identity and export-map checks are unchanged. No scoped evidence needed a refresh.

R1 first validated against `6fdef202`, then incorporated refreshed `origin/main`
at `5d91e642` (#382, NUC documentation and coverage evidence only). The C
prototypes, Rust declaration inventory and versioned export map showed no
removals or changes to existing identities. `nm -D --defined-only` on the
previously qualified production library matched all 405 map entries. The sole
addition over main is `ams_mel_ir_frame_snapshot_storage_bounds_v1` at
`AMS_MEL_0.1`.

- `python3 -W error -m unittest discover -s scripts -p test_mel_rust_abi.py -v`:
  all 14 tests passed, including exact inventory and negative controls.
- `python3 scripts/check_mel_api_coverage.py` and
  `MEL_BASE=origin/main make check-mel-api-coverage-delta`: passed on `5d91e642`.
  The same four limitation cells changed over main, with the same ledger digest.
- `make test-policy` (includes `make check-mel-api-coverage`): passed on
  `6fdef202`, including all 132 MEL policy controls and the corrected regression.
- `make check-ada-format`, `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`,
  `git diff --check`, `python3 scripts/check_final_newlines.py`, and
  `python3 -W error scripts/check_doc_source_integrity.py`: passed.

Apart from the two files merged from #382, the diff from `484916d8` is limited
to the policy test and this note. Production and runtime test inputs are
byte-identical. Prior native, Ada (including Alire), Python, Rust runtime,
sanitizer, shutdown and SDK-free GigE results above carry forward; those
campaigns were not repeated for R1.

Independent technical review is requested. Scoped hashes record evidence
inputs; they are not approval or proof of full MEL fidelity.
