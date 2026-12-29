# IRMEL-ADA-068 — Selective HealthStatus metadata

```ada
Stream : Metadata.Metadata_Stream :=
  Metadata.Open
    (Channel,
     Selection => [Metadata.MFA_Status_Event | Metadata.MFA_Status_Detailed_Event => True,
                   others => False]);
```

`Metadata_Selection` is a Boolean array indexed by the existing `Metadata_Kind`.
The original `Open` still registers all six families; both overloads default to
capacity 16. Registration order is MFA status, BIT status, subsystem status,
discrete status, security audit, then detailed MFA status. Only requested
families are called. The first refusal or exception stops registration; no
owner is published. The one attempt per attachment is shared with legacy Open;
empty selections do not consume it. No provider unregistration is assumed.
Callbacks retained after any failed registration are inactive, including after
a provider allocation exception or public owner allocation failure. Optional NUC,
LFStatus and inherited common metadata owners remain independent.

Queue, copy, overflow, timeout, stop and failure behavior are otherwise unchanged.
The single new production symbol is
`ams_mel_ir_health_metadata_open_v2@@AMS_MEL_0.1`. Its fixed-width mask accepts
bits 1, 2, 4, 8, 16 and 32 in legacy order, and rejects zero and unknown bits
before consuming registration or dispatching to the provider. Existing layouts,
signatures, symbol versions and `libams_mel_c.so.0` are unchanged. Python and
Rust only add raw ABI mirrors and probes, not new safe APIs.

## Scope and evidence

- Bridge base `866d0b26eeb0e61c69cd536c6e290473dd3e5cee` includes merged PR #403
  (IRMEL-ADA-067). Independently built Release ELF inventories show **406 → 407**,
  with one additive symbol and unchanged SONAME.
- SDK-free companion pin `452075e33399ff80089dcd83515b2d09d35363a9`, tree
  `d8a0fd39a1e32fb85dfddce9288dc72f7c01a22f`, as in IRMEL-ADA-067. The compiled
  Ada witness uses the companion's standard factory and built-in synthetic
  instance, without a test factory, companion changes, Image activity, BIT
  execution, SDK or hardware. Subsystem identifiers, criticality, versions and
  BIT revision are the provider's documented software-only profile; the CSCI
  connection flag describes an in-process software association, not reachability.
- No semantic coverage promotion or qualification reclassification. The six
  upstream registration operations already had complete representations of their
  consumer binding. Ada IR operations remain **76/84**, representations
  **114/117**, inherited channel exposures **56/56**. The task record updates
  source evidence without altering decisions or historical fixtures.

## Reproduction

Run from the isolated bridge checkout (`b=$PWD`). Use an external absolute
build and log directory (`q`), with the companion pin extracted at `$q/provider`.

```sh
make format-ada check-ada-format check-ada-docs-changed
cmake -G Ninja -S "$b/native" -B "$b/native/build-tests" \
  -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=ON
cmake --build "$b/native/build-tests" -j3 --target test_ir_health
ctest --test-dir "$b/native/build-tests" --output-on-failure -R '^ir_health_contract$'
cmake -G Ninja -S "$b/native" -B "$b/native/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$b/native/build" -j3
cmake -G Ninja -S "$q/provider" -B "$q/provider-build" \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
cmake --build "$q/provider-build" -j2
GPR_PROJECT_PATH="$b/native:$b/ada" gprbuild -p -j4 -P "$b/ada/tests/ams_mel_tests.gpr" \
  ams_mel_ir_gige_health_metadata_example.adb
timeout 45 "$b/ada/tests/bin/ams_mel_ir_gige_health_metadata_example" \
  "$q/provider-build/libgige_mel_provider.so.0"
PYTHONPATH="$b/python" AMS_MEL_NATIVE_LIB="$b/native/build/lib/libams_mel_c.so.0" \
  python3 -B -W error -m unittest discover -s "$b/python/tests" -p 'test_abi*.py' -v
AMS_MEL_NATIVE_LIB_DIR="$b/native/build/lib" CARGO_TARGET_DIR="$q/cargo" \
  CARGO_BUILD_JOBS=3 cargo test --manifest-path "$b/rust/Cargo.toml" -p ams-mel-sys --offline
```

For `san=address,undefined` and `san=thread`, use separate absolute build trees
and Clang 19. Keep the CTest inventory and JUnit for each:

```sh
CC=clang-19 CXX=clang++-19 cmake -G Ninja -S "$b/native" -B "$tree" \
  -DCMAKE_BUILD_TYPE=Debug -DAMS_MEL_BUILD_TESTS=ON -DAMS_MEL_TEST_SANITIZER="$san"
cmake --build "$tree" -j3 --target test_ir_health
selection='^ir_health_contract$'
ctest --test-dir "$tree" -N --show-only=json-v1 > "$tree/inventory.json"
status=0
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
  TSAN_OPTIONS=halt_on_error=1 ctest --test-dir "$tree" --output-on-failure \
  --output-junit "$tree/result.xml" -R "$selection" || status=$?
python3 "$b/native/scripts/validate-sanitizer-results.py" "$tree/inventory.json" \
  "$selection" "$tree/result.xml" "$status" required
```

The focused native regression iterates every nonempty mask, checks exact ordered
overload entries and copied payloads (including after shutdown), races the two
entry points behind a provider barrier, and tests all six refusal, exception and
allocation-failure boundaries. Late-callback probes distinguish actual provider
invocation from bridge conversion; the active positive control proves the probe
can detect conversion. It also checks the legacy all-family call, invalid masks,
one-shot persistence, owner allocation failure and bounded queue behavior.

For the complete policy path use `MEL_BASE=origin/main MEL_POLICY_WORKERS=2
make qualify-local-full` from a clean committed checkout. Standalone coverage
commands are `make check-mel-api-coverage` and
`MEL_BASE=origin/main make check-mel-api-coverage-delta`.

## Local results

| Gate | Result |
| --- | --- |
| GCC Release C11 Health contract | Passed, including all 63 selective masks and legacy all-family registration. |
| Public Ada Health mock regression | Passed in the Ada smoke executable, including mixed selection, empty/refused selection, common metadata and NUC independence. |
| Public Ada SDK-free GigE witness | Passed all four singleton selections, the combined selection, both unsupported-family controls, and post-shutdown reads. |
| Clang 19 ASan/UBSan and TSan | The selected Health CTest passed 1/1 in each build; the result validator confirmed no skip. |
| Python ctypes and Rust sys ABI | All 100 Python ABI cases and the Rust sys suite passed; Release ELF export/SONAME comparison passed. |
| Ada format and annotations | GNATformat and changed-public-declaration checks passed. GNATdoc rendered the selection type and overload in the public HTML. |

Durable local logs, completion markers, sanitizer inventories and exact export
lists are under `/home/zboll/git/ams-irmel-ada-068-qa`. Initial compilation caught
a misplaced header declaration and an Ada warning; these were corrected before
the passing runs. The focused smoke invocation built only selected mains, so it
could not execute later unbuilt Scheduling helper mains; it is not a full Ada
suite result. The full local campaign builds them before running the smoke suite.
