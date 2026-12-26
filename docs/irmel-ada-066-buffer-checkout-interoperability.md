# IRMEL-ADA-066 — Application-owned Buffer checkout interoperability

This qualifies the existing opaque checkout path, not the bridge-owned
`Frame_Lease` path from [062](irmel-ada-062-frame-storage-bounds.md) and
[065](irmel-ada-065-independent-image-channels.md). The [Ada witness][witness]
uses only public bridge packages for discovery, attachment and ownership. Its
three C imports drive and observe the recording fixture only. The [factory][fixture]
uses the companion's existing recording receiver and source vectors. MEL
Control, ImageChannel, HostBuffer, copy, callback delivery and release are all
from the unchanged companion provider; there is no mock MEL implementation in
this witness. Compilation and execution are opt-in; ordinary builds still do
not require a provider checkout.

## Baseline and profile matrix

- Exact bridge main: `c986cc451e463c9966e35f33b0f8ff2a801f87f6` (PR #400
  merge); tree `93826fc2f2c3a46d78fafb92e998b93ebc3fcf94`.
  Open PRs #394 and #388 touch other language release/Buffer evidence, not
  this Ada path or native implementation; #388 also touches coverage tooling.
  #399 touches local qualification tooling and the Makefile. None is a base
  for this task. No companion PR was open at baseline inspection.
- Published [companion main][provider]: `49b7f31523e0a5cff5612232d0f3620a5d1d5735`,
  tree `70e857b963c490a718abe6d80ed3a0dc082a409d`. Offline verification covered
  120 upstream and two JSON files: IR MEL `8d9224519f12b44e0b28815755c56a32a28d24a0`,
  Common MEL `f6908437d8fd2f7fb69896f9eb9cfd272d10c439`, AMS Math
  `00be45190f0e47d268cece8b8c2f8fb58b5418d2`, nlohmann/json 3.12.0
  `55f93686c01528224f448c19128836e7df245f72`. No camera SDK or build-time fetch.
- The bridge shares the upstream IR/Common/Math pins; its native vendor tree
  `f8bd9702a3793a96c0d3c6b2c2a1b6188468c379` and
  [other dependency pins](upstream-provenance.md) are unchanged.

| Mode | Admitted registered host product | Geometry | Source pitch / min. span (bytes) | Tight extent / allocation (bytes) |
| --- | --- | --- | --- | --- |
| `mono8` | 100, source 0, unsigned Mono8 | 8 × 5 | 8 / 40 | 40 / 53 |
| `mono16` | 300, source 0, unsigned full-width little-endian | 9 × 4 | 22 / 84 | 72 / 93 |
| `float32` | 200, source 1, bilateral little-endian IEEE binary32 | 13 × 3 | 57 / 166 | 156 / 197 |
| `mixed`, `mixed-reversed` | 300 and 200 in one Session, independent source and Buffer on each | as above | as above | as above |
| `missing-agreement`, `wrong-agreement` | Float32 without a matching provider-side agreement: Session admission rejected | — | — | — |
| `incompatible-acquisition` | Mono8 discovery and full-acquisition attach succeed; undersized application Buffer and opaque receiver rejected locally | 8 × 5 | 8 / 40 | 40 / 39 (rejected) |

The Float32 agreement is explicit in both the provider composition and the
consumer fixture. The control-only Ada API does not negotiate or accept a
representation parameter. The consumer agreement names the exact product and
order out of band; the capability check separately verifies what MEL actually
reports. `Mono` and a depth of 32 do not identify IEEE binary32 on their own.
The witness reads no payload in any mode and makes no claim about sample
fidelity. It checks the full channel identity, single-band layout advertisement,
and attachment against the discovered platform and location.

## Ownership and release attribution

The application opens one Host_Buffer per channel, sets Host, and registers it
before Start. Each first-channel sequence holds a lease while a second source
frame is processed. Provider statistics must report exactly one no-buffer drop,
no publication, and no validation, callback, or worker failures. Ada must find
the FIFO empty and observe one acceptance and zero releases. The first explicit
close must consume the lease and report `Released`, provider Return `0`, and
`Image_Cleanup = Not_Observed`. A second close must report `No_Operation`, no
Return, and no cleanup. A new delivery reuses the only registration; leaving
the lease's scope releases it, with the success counter and another delivery
proving the slot was returned.

The third lease survives receiver closure. A new frame still drops while
that lease is held. After Disable, premature unregister and Host_Buffer Close
are rejected. Closing the lease permits unregister; the standalone Buffer
owner is still open and its capacity and signed context are observable again.
Only then does the application close it. The Image detach result is checked
separately for returned Success / cleanup Succeeded. Shutdown must release the
manager, close the device, and retire each selected source exactly once, with
no pending frame, waiter, or source lease. This does not assert arbitrary
late-callback quiescence or provider code unloading.

The paired modes reverse which channel opens first, holds a lease, and retires
first. The peer explicitly releases and finalizes two deliveries while the
first lease is held, then finalizes a third after the first Image detaches.
Per-receiver checks reject stray FIFO items and release counts. Cross-channel
unregister, duplicate registration, default and closed receivers, and closed
Buffer and Image owners are also checked. There is no channel argument on
lease Close to misuse: the [debugger oracle][oracle] rejects cross-channel
release independently, using provider-object identity tagged by the unique
capacity passed to `HostBuffer::init`. This is not a storage provenance test:
no allocation address is read and no pointer is exposed to Ada. The oracle
checks the exact interleaved provider `publish`, `release`, and `unbind`
sequence, not just totals. Singles release A A A; pairs release B B A A A B,
with A unbound before the final B delivery and B unbound afterward. The oracle
also checks that no Buffer getter runs after each provider `publish` up to the
recording driver's delivery completion marker. Before `publish`, provider
destination access is expected. The copied consumer APIs and the bridge's
opaque admission source were not changed.

The recording submission waits up to three seconds for the next receiver
entry after dequeue and source-lease retirement. The worker can only reach
that state after its prior publication or drop. Checkout transfers are bounded
at two seconds, empty checks poll once, shutdown is bounded at ten seconds,
and processes have an outer timeout. No delay is used as an ownership barrier.

The companion has no switch to refuse or throw on a *valid held checkout*
or provide a different callback wrapper for this profile. Its `release()`
rejects a duplicate on an available slot, but MEL provides no generation token
that would make stale aliases safe after reuse. The existing C11 checkout and
registration fixtures qualify distinct wrapper identity, missing receiver or
registration admission, reentry, refused/throwing release, deferred cleanup,
and retention. The frame release-result regression separately distinguishes
successful release from deferred and failed Image teardown. Existing retention
rules remain in force: no forced cleanup, uncertain release retry, or fake
provider fault is introduced. In particular a negative registration test that
needs normal retirement uses the local full-acquisition size gate rather than
assuming the bridge can discard a potentially retained provider registration.

## Reproduction

Use separate clean checkouts. Below `b`, `p`, `q` are absolute bridge,
companion and disposable qualification paths. GCC/GNAT 14.2, GPRbuild, CMake,
Ninja, pinned GNATformat 26.0.0, and unstripped x86-64 SysV GDB were used. Log
each invocation's combined output and exit status separately. The native
production tree is the location imported by the existing GPR project.

```sh
cd "$b"
python3 "$p/scripts/vendor_upstream.py" --verify
python3 "$p/scripts/verify_json.py"
cmake -G Ninja -S "$p" -B "$q/provider" -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=ON -DGIGE_MEL_BUILD_EXAMPLES=OFF
cmake --build "$q/provider" -j 4 --target gige_mel_provider \
  provider_buffer_contract_tests provider_multistream_tests \
  synthetic_multistream_tests pixel_representation_tests
provider_cases='^(provider_(non_frame_buffers|frame_buffer_isolation|multistream|deployment_image_agreements)|pixel_representation_contract)$'
ctest --test-dir "$q/provider" -j 2 --output-on-failure \
  -R "${provider_cases%??}|synthetic_multistream)$"
cmake -G Ninja -S "$b/native" -B "$b/native/build" -DCMAKE_BUILD_TYPE=Release \
  -DAMS_MEL_BUILD_TESTS=OFF
cmake --build "$b/native/build" -j 5 --target ams_mel_c
cmake -G Ninja -S "$b/native" -B "$q/native-tests" -DCMAKE_BUILD_TYPE=Release \
  -DAMS_MEL_BUILD_TESTS=ON
cmake --build "$q/native-tests" -j 5 --target test_image_checkout \
  test_image_checkout_allocation test_ir_buffer test_ir_buffer_allocation \
  test_channel_buffer_registration test_ir_stream
native_cases='^(image_checkout_|ir_(buffer_|frame_release_result|image_automatic_release_)|channel_buffer_registration_(image|acquisition)_)'
ctest --test-dir "$q/native-tests" -j 5 --output-on-failure -R "$native_cases"

fixture() {
  profile=$1; shift
  mkdir -p "$q/fixture-$profile"
  c++ -std=c++20 -g -O2 -fPIC -shared -pthread -Wall -Wextra -Wpedantic -Werror \
    -I"$p/include" -isystem "$p/tests/support" \
    -isystem "$p/third_party/ir-mel/include" -isystem "$p/third_party/common-mel/include" \
    -isystem "$p/third_party/ams-math/include" \
    "$b/native/tests/manual/gige_buffer_checkout_factory.cpp" -Wl,--no-as-needed -Wl,-z,defs \
    -L"$q/$profile" "-Wl,-rpath,$q/$profile" -lgige_mel_provider "$@" \
    -o "$q/fixture-$profile/libgige_buffer_checkout.so"
}
fixture provider
make format-ada
export GPR_PROJECT_PATH="$b/native:$b/ada"
gprbuild -p -j5 -P "$b/ada/tests/ams_mel_tests.gpr" \
  ams_mel_ir_gige_buffer_checkout_example.adb \
  -largs -L"$q/fixture-provider" "-Wl,-rpath,$q/fixture-provider" -lgige_buffer_checkout
exe="$b/ada/tests/bin/ams_mel_ir_gige_buffer_checkout_example"
positive='mono8 mono16 float32 mixed mixed-reversed'
negative='incompatible-acquisition missing-agreement wrong-agreement'
for mode in $positive $negative; do
  timeout 30 "$exe" "$q/fixture-provider/libgige_buffer_checkout.so" "$mode"
done
for mode in $positive; do
  timeout 45 gdb -q -nx -batch -x "$b/native/tests/manual/gige_buffer_checkout_release.gdb" \
    --args "$exe" "$q/fixture-provider/libgige_buffer_checkout.so" "$mode"
done
make check-ada-format check-ada-docs-changed
```

For the existing Ada regressions, use the same GPR command without `-largs`
for `ams_mel_ir_<name>_example.adb`: `checkout`, `buffer`, `buffer_address`,
`image_buffer`, `registration`, `release_result`, `detach_result`,
`automatic_release`. Run with the Release library and the separate mock
`$q/native-tests/test-providers/libmock_ir_provider.so`; pass `foundation-normal`
to `buffer`. Use the eight mode and facade selections in
[`scripts/test_ada.sh`](../scripts/test_ada.sh) for `automatic_release`, using
`$q/native-tests/lib` for the two failpoint runs.

For focused sanitizer runs, reconfigure in new Release trees using the same
targets. GCC ASan/UBSan: `-DAMS_MEL_TEST_SANITIZER=address,undefined` for the
bridge (`bridge-asan`) and `-DGIGE_MEL_SANITIZERS=address,undefined
-DCMAKE_CXX_FLAGS=-fno-sanitize-recover=all` for the companion (`provider-asan`).
Use the following bridge selector (the standalone Buffer allocation executable
is not built in this lane) and `$provider_cases` for the companion. Set
`ASAN_OPTIONS=detect_leaks=1:abort_on_error=1` and
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. Run `ir_buffer_foundation`
separately with `detect_leaks=0` only to distinguish the deliberate-retention
finding from an ASan/UBSan memory-access result. Clang 19 TSan uses
`-DAMS_MEL_TEST_SANITIZER=thread` and the `test_image_checkout` and
`test_channel_buffer_registration` targets. Select:

```sh
asan_cases='^(image_checkout_|ir_(buffer_(foundation|addresses_)|frame_release_result|image_automatic_release_)|channel_buffer_registration_(image|acquisition)_)'
ctest --test-dir "$q/bridge-asan" -j 4 --output-on-failure -R "$asan_cases"
TSAN_OPTIONS=halt_on_error=1 ctest --test-dir "$q/bridge-tsan" -j 3 --output-on-failure \
  -R '^(image_checkout_(normal|concurrent-release|reentry-bound|wait-close|result-(success|refusal|throw|uncertain))|channel_buffer_registration_image_(normal|concurrent))$'
```

For the companion TSan contract tests use GCC, `-DGIGE_MEL_SANITIZERS=thread`,
and `$provider_cases` without `pixel_representation_contract`. Use a GCC bridge
TSan tree (`bridge-tsan-gcc`, target `ams_mel_c`) for the witness so the
provider, driver and facade load the same runtime. For the witness runs:

```sh
fixture provider-asan -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
fixture provider-tsan-gcc -fsanitize=thread -fno-omit-frame-pointer
for mode in $positive $negative; do
  timeout 30 env ASAN_OPTIONS=detect_leaks=1:abort_on_error=1 \
    UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
    LD_PRELOAD="$(c++ -print-file-name=libasan.so)" \
    LD_LIBRARY_PATH="$q/fixture-provider-asan:$q/bridge-asan/lib" \
    "$exe" "$q/fixture-provider-asan/libgige_buffer_checkout.so" "$mode"
done
for mode in $positive; do
  timeout 30 env TSAN_OPTIONS=halt_on_error=1 LD_PRELOAD="$(c++ -print-file-name=libtsan.so)" \
    LD_LIBRARY_PATH="$q/fixture-provider-tsan-gcc:$q/bridge-tsan-gcc/lib" \
    "$exe" "$q/fixture-provider-tsan-gcc/libgige_buffer_checkout.so" "$mode"
done
```

The Ada executable is not itself sanitizer-instrumented. The instrumented
bridge, fixture and provider DSOs are selected by `LD_LIBRARY_PATH`. For ABI
checks, use the same Release production library for Python and Rust:

```sh
lib=libams_mel_c.so.0.1.0
cmp "$exact_main_build/lib/$lib" "$b/native/build/lib/$lib"
nm -D --defined-only "$b/native/build/lib/$lib" | grep -c '@@AMS_MEL_0.1'
readelf -d "$b/native/build/lib/$lib" | grep SONAME
PYTHONPATH="$b/python" AMS_MEL_NATIVE_LIB="$b/native/build/lib/$lib" \
  python3 -W error -m unittest discover -s "$b/python/tests" -p 'test_abi*.py'
(cd "$b/rust" && CARGO_TARGET_DIR="$q/cargo" AMS_MEL_NATIVE_LIB_DIR="$b/native/build/lib" \
  cargo test --locked --offline -j 4 -p ams-mel-sys)
```

In a fresh worktree of the committed candidate, use `make
check-mel-api-coverage MEL_POLICY_WORKERS=2`, `MEL_BASE=origin/main make
check-mel-api-coverage-delta`, and `make test-policy-controls` for strict
validation, parallel control shards, the exact history delta and remaining
policy checks. The consolidated equivalent (one live validation and a
verified report) is `MEL_BASE=origin/main make qualify-policy` in a fresh
worktree. Do not commit the generated reports.

## Qualification ledger

| Check | Measured result |
| --- | --- |
| Public Ada witness / SDK-free recording | 8/8 modes: five delivery and three negative. In each delivery mode both deliberate no-buffer drops occurred; no other provider error counts changed. |
| Exact provider release oracle | 5/5, with three releases per singleton, six per pair and no getters in the callback windows. A changed oracle that swapped two release attributions while preserving both per-channel counts failed as intended. |
| Focused Release C11/C++ bridge and provider contracts | 101/101 bridge; 6/6 companion, including frame Buffer isolation and per-product agreements. |
| Existing compiled Ada examples | 15/15 invocations: checkout, standalone Buffer, addresses, Image Buffer, registration, explicit release result, detach result, eight automatic release modes. |
| GCC ASan + UBSan | Witness 8/8 and companion 5/5 with LSan. Native first run 99/100: unchanged `ir_buffer_foundation` reported 2,396 bytes in 30 allocations; exact-main native inputs reproduced it, and this one test passed with leak detection off. No claim of a 100/100 LSan pass. |
| Focused TSan | 10/10 Clang 19 native, 4/4 GCC companion contracts, and 5/5 GCC witness delivery modes; no suppressions. Initial Clang companion build failed in its external test module (`__tsan_*` unresolved); four CTests were not run in that tree. |
| ABI | 98 Python and 75 Rust sys ABI tests. Release bridge byte-identical to the previously built baseline whose compiled inputs match exact main (SHA-256 `8c655d1747a96ca7e32c7431be8151dc1e69f807cf84d54905aa628fd808b7d0`); 405 `AMS_MEL_0.1` exports, unchanged SONAME `libams_mel_c.so.0`. Companion Release DSO SHA-256 `ad56a7c131331368d0da76018a7c64f405563a7c5c787eebee912072a19d2f8a`. |
| Ada source | `make format-ada`, `make check-ada-format`, and `make check-ada-docs-changed` passed; zero public declarations to inspect. Existing imported C-project formatter warning only. |

First attempts and exit markers are retained under
`/home/zboll/git/ams-irmel-ada-066-qa` on the qualification host. The initial
GPR invocation used unsupported `-j 5` spelling. The first compiled witness
tried to re-register after a provider GPU flag refusal, which leaves ownership
uncertain at the bridge boundary; the final negative case uses a rejection
with no provider entry, and the unchanged mock/companion regressions cover
other refusals. Subsequent iterations corrected a stray syntax token, the Ada
block that catches an empty-poll timeout during lease elaboration, and the
test's assumption that Image detach consumes the independently owned Channel
view handle. The first standalone Buffer example invocation omitted its
required instance argument. The first strict policy attempt stopped on
missing final newlines in four new files; these were added. Neither the
existing native sanitizer finding nor these harness failures are counted as
passes. The LSan result matches the
deliberate retention documented in [PY-MEL-044](py-mel-044-buffer-foundation.md).

## R1 — Negative-control oracle correction

The pre-R1 witness (`d176ff4e`) accepted any `Provider_Error` from the entire
attempt, including from `Close` after an unexpected success. It could also
mistake any Session initialization failure for a Float32 agreement rejection.
R1 checks the exception identity and the exact diagnostic of the operation
under test. A normal return records `unexpected acceptance` **before** cleanup.
If cleanup fails, the primary failure is reported with the cleanup exception
name and message. A live returned lease, receiver or Session is closed once
through its public owner. A successful registration is reconciled using one
normal unregister attempt; a lease already held during a failed assertion is
closed once. No uncertain release is retried or retained graph forced to retire.

| Negative assertion | Existing diagnostic or status required |
| --- | --- |
| Default or explicitly closed checkout receiver | `Provider_Error`, `Checkout bridge status 1` (`INVALID_ARGUMENT`) with untouched Return |
| Empty live receiver | `Timeout_Error`, `No opaque checkout available`; no cleanup exception can satisfy this check |
| Frame acquisition on control-only or closed Image | `Provider_Error`, respectively `image receive unavailable on control-only attachment` or the binding's `native full IR frame operation failed` fallback for the null owner with no native text |
| Install checkout on full acquisition | `Provider_Error`, `Checkout bridge status 11` (`PROVIDER_FAILED`) with untouched Return |
| Duplicate/undersized registration; wrong-channel/held unregister; registered Buffer Close | `Provider_Error`, operation-specific `Buffer … bridge status 11` with untouched Return; a closed Buffer registration must give status `1` |
| Missing or contradictory Float32 agreement | `Provider_Error`, `Control::init failed`, **and** the pinned provider's exact missing or mismatched publication-agreement diagnostic for product 200, respectively |

The untouched Return is `4294967295`. Where Ada exposes only a status or
fallback, the prepared lifecycle and arguments isolate the intended guard;
the witness does not claim those generic diagnostics identify all causes
uniquely. The Float32 modes use a recording-device close observer to sample
the real provider's `last_error` while its manager is still available, after
normal recording-device close. The observer does not change the close result
or retain the manager. Both failed opens now also require exactly one device
open and close, expired manager ownership, and zero source start/retire cycles.

Focused requalification reused the same production bridge and pinned provider
DSOs; only the Ada witness and three recording-fixture variants were rebuilt.
The commands in [Reproduction](#reproduction) gave Release **8/8**, GDB
**5/5** with unchanged attribution/getter assertions, and GCC ASan/UBSan with
LSan and GCC TSan **8/8 each** (use `$positive $negative` for both sanitizer
loops for R1). `make format-ada`, `make check-ada-format` and
`make check-ada-docs-changed` passed. The broader leak-enabled native result
remains **99/100**, not a clean LSan pass. The original integrated policy
campaign also finished with exit 0. The unchanged native, companion, Python
and Rust campaigns were not repeated; the Release ABI comparison still
matches byte for byte with 405 exports and the same SONAME.

The isolated control driver was run with `python3 "$r/negative-controls.py"
"$b" "$q" "$r/final/controls"` (`r` is
`/home/zboll/git/ams-irmel-ada-066-r1-qa`). It builds throwaway witness copies
with the existing GPR project dependency and the same compiler checks. No
mutations to the witness, bridge or companion were committed. The intended
refusals passed in the unmodified 8-mode run. The old oracle falsely accepted
one delivered mock checkout whose release returned `Fail`. All eight R1
fault controls failed the witness as expected:

- Route the real witness's `Reject_Receive` to a live receiver containing one
  mock checkout. `checkout021-normal` releases and destroys the checkout and
  allows normal Buffer cleanup, but the witness still reports unexpected
  acceptance. `checkout021-fail` and `checkout021-throw` each call release once,
  retain the checkout and Control, and leave the Buffer nonclosable. Both
  reports retain the unexpected-acceptance failure and the cleanup diagnostic
  (`status 11 / Return 2` or `status 6 / untouched Return`). Mock lifetime
  records verify no second provider release occurs at finalization.
- In the missing-agreement attempt, use a nonexistent provider library, a
  `Constraint_Error` with the expected text, an unsupported aperture producing
  the same bridge diagnostic, or the contradictory agreement producing the
  other provider diagnostic. All four are rejected by the oracle. A fifth
  Session control substitutes a valid Float32 open: it closes the returned
  Session but still reports unexpected acceptance.

The R1 `.log` and `.done` files and per-control lifetime traces are retained
under `$r` (final run in `$r/final`). Before requalification, the formatter
rejected an intermediate syntax edit; two disposable-control builds also
failed on warnings-as-errors or a missing type visibility clause. These are
retained as failed attempts, not counted as regression results.

## Semantic coverage and remaining upstream dependencies

One source-only evidence record. Ada IR remains **76/84 operations, 114/117
representations, and 56/56 inherited exposures**. No declaration, qualification
class, limit, exclusion, denominator or production ABI delta. The common
registration/unregistration operations and the inherited Image registration
exposures were already complete for the defined consumer contract. More
real-provider evidence does not promote `Buffer::release`,
`ImageListener::onImage`, or the generic application Buffer profile.

The unresolved requirements remain separate: MEL does not describe ordinary
scalar encoding, byte order, arbitrary layout or readable extent; it gives no
general provider pointer/ownership contract or safe retry for uncertain
release; generic `Config` listener/flags and arbitrary attach/detach still lack
their contracts; detach does not prove callback quiescence. The pinned ordinary
`StackedImageListener::onImage` override remains a no-op; the separate stacked
delivery still has no pixel layout, extent and checkout/reuse contract.
`TempPoint::tempError` still lacks a public getter, limiting `TempPoint` and
`NUC_TempData` independently. No hardware, Squall, GPU/RDMA, packed/multiband
or StackedImage payload interoperability is claimed.

Independent manual technical review should check the source-to-callback
barrier, release attribution order, and the boundary between local refusal
and uncertain provider ownership. R1 re-review should also check that
neither cleanup nor an unrelated refusal can satisfy the negative oracle.
Candidate, base and prospective merge
identities are recorded on the PR, not self-referentially in this file.

[provider]: https://github.com/zackboll/ams-gra-gige-mel-provider/tree/49b7f31523e0a5cff5612232d0f3620a5d1d5735
[witness]: ../ada/tests/src/ams_mel_ir_gige_buffer_checkout_example.adb
[fixture]: ../native/tests/manual/gige_buffer_checkout_factory.cpp
[oracle]: ../native/tests/manual/gige_buffer_checkout_release.gdb
