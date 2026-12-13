# IRMEL-ADA-042 — Acquisition Image application Buffer registration

The existing `Channel.Register_Buffer` and `Channel.Unregister_Buffer` now work
through `Image.As_Channel` on a Mono8 acquisition stream as well as on a
control-only attachment. There is no new public operation. The
[compiled public Ada example](../ada/tests/src/ams_mel_ir_image_buffer_example.adb)
uses the separate mock provider. `make test-ada` builds and runs it.

## Pool and lifecycle

`Buffer_Count = N` still requests **N internal buffers**. `Buffer_Size` is
their individual byte capacity. A stream can also accept **up to 16**
application host buffers, each at least `Buffer_Size` bytes. The maximum is
N + 16, subject to representability, allocation and provider acceptance. This
is an adapter bound, not an upstream capability. The provider chooses the
next buffer; it need not prefer application storage. `Queue_Capacity` and
the drop-incoming policy are unchanged. No application buffer is required.

1. Open the stream, get its weak view and open a limited `Buffer.Host_Buffer`
   on the same Session. Initialize bytes and flags **before** registration.
   Register while attached and disabled. A second attachment with identical
   configuration is not the same channel.
2. `IR.Start` builds and registers the internal pixel pool once and enables
   the channel. Use `Image.Receive` for a copy, or `Image.Acquire_Frame` and
   `Image.Close` for a lease. The example closes the parent Session first,
   then verifies two cycles with the same registration. In this mock only,
   the application frame arrives first and has a four-byte prefix.
3. `Channel.Disable` preserves the registrations, accepted frames, leases,
   metadata and attachment. It is not a callback fence. Explicit Start can
   reuse the pool while old leases are held; the provider may reuse only
   released storage. A callback crossing a restart cannot publish in the new
   epoch. Start never registers the same pool again.
4. To change membership, stay disabled, drain the queue and close all leases.
   Registration and unregistration reject even unrelated outstanding Image
   checkouts, in-flight image callbacks, active or deferred release work,
   uncertain release and conflicting lifecycle/Buffer transitions. Re-register
   only after successful unregister and reconciliation. No queue, slot array
   or free list is rebuilt between cycles.
5. Explicitly unregister every application buffer before terminal Stop or
   Close. Reconcile retained references through Buffer access or Close, then
   close the owners. Stop and Close refuse unresolved registrations under the
   lifecycle lock **before** publishing terminal intent or discarding frames
   or metadata. Neither these operations nor finalization unregisters for you.
   Public handle lifetime must still be externally serialized.

The stream allocates the range table capacity and HOLD, deferred, pending,
uncertain-owner and free-list storage for N + 16 **before attach**, including
for synchronous registration callbacks. Addition overflow is rejected and
allocation failure aborts Open without entering the provider. Pixel storage
is still allocated by `Buffer.Open` or first Start. Normal HOLD admission is
bounded by current membership, not spare capacity. In particular, a provider
may reuse a physical buffer inside `release()`; the previous wrapper has to
transfer to the release executor first. The existing executor serializes
release, defers callback reentry and retains the exact wrapper on uncertainty.
The existing queue can allocate; failed insertion keeps the releaser armed.

## Ownership evidence and limits

At IR pin `8d9224519f12b44e0b28815755c56a32a28d24a0`, `Channel.h` specifies
the registration window; `ImageListener.h` ties delivery to storage supplied
by the service and registered on that channel. `Buffer.h` requires release
of the delivered checkout before reuse. No declaration requires the callback
wrapper and registered object to be identical or defines unregister as a
callback drain.

The shared helper reserves the association and operation under both locks,
calls the provider unlocked with the original initialized Buffer, and publishes
membership under both locks. C preserves the numeric Return (including 77 in
the tests); `UINT32_MAX` denotes no Return. Local refusal does not reserve
ownership. Refusal or exception after entry leaves an explicit same-attachment
unregister obligation, even without an extra visible reference. Uncertainty
blocks Start. Failed Enable or Disable does not restore the registration
window; outstanding obligations can then require process-lifetime retention.

Confirmed registration publishes only the stable allocation base and actual
owned size, never a provider-supplied capacity. The listener checks the source
channel, complete existing Mono8 header rules, non-null addresses, signed size,
base equality, size within the allocation, overflow and the full image span
before exposing pixels. It never identifies a checkout by context or wrapper
address. Invalid deliveries are not read or queued; the normal releaser returns
the checkout. An uncertain release is never retried. Excess delivery beyond
the physical pool retains the existing nonconforming-provider fail-safe.

Successful unregister immediately revokes the range. Storage access, properties,
flags and closure remain blocked until the original provider reference is sole
and the stream has no checkout or callback work. The native Buffer retains the
stream and Session while associated; unsuccessful finalization cannot delete
that owner. A provider must honor shared ownership, keep outstanding storage
alive and exclusive until release, and not resurrect an unowned address after
unregister. A raw pointer used outside those rules cannot be proven safe by
this interface. Failed detach retains the graph for existing cleanup handling.
No new thread, loader or shutdown path is introduced. `ams_mel_shutdown` can
time out during drain or permanent retention; it succeeds after ordinary cleanup.

## Source, coverage and ABI

Fetched `origin/main` commit `76a3f72b19f2fbe6aae8c37878bec048758f52b1`, tree
`b74cc63bb233f7dece6277a8baf08417e4cb1530`, contains #293, #295, #301 and #305.
Baseline coverage JSON SHA-256:
`40bbc83543de155c8efc60fec7cbfcc0e0d58335cc9743813bf55854c7500738`.
Implementation and reviewed inventory: `f585eb95ad1896d3980b5faa82c9b2faa52f07ff`;
source tree and `git merge-tree --write-tree` integration tree against that
base both `9bd8d845760abe749d5209c60da3cb01ef1abec0`. The PR identifies the
final documentation-inclusive head and integration tree separately.

Only the two unique inherited Channel operations move from partial to safe Ada:
**68 → 70 safe, 9 → 7 partial, 7 missing, 0 native-only, 84 consumer, 64
provider-only**. No double-counting the 56 inherited rows. Generic Buffer,
StackedImage acquisition, non-Mono8 formats and GPU/RDMA are not promoted.
The reviewed mapping and checker digest changed, not the historical source
hashes or pinned catalog. No hardware or real-provider qualification is claimed.

Test-disabled GCC Release baseline and candidate: **363 → 363** defined facade
exports. `readelf --dyn-syms --wide` fields type, binding, visibility and
versioned name for defined `ams_mel_*` symbols, C-locale sorted, SHA-256
`7913ea393b249c3d381b38c322292676a54abe41be3ee2082053c06687d295e2` on both.
`nm -D --defined-only` sorted type/name including the version node also matched.
SONAME `libams_mel_c.so.0`, `AMS_MEL_0.1`, no RPATH/RUNPATH, unchanged export
map and identical comment-stripped C header (including record layouts).
`sha256sum -c` on the vendor manifest verified 825 files; vendor tree unchanged
at `47a16b10c1382f84814d63549f1d082c852d1c79`.

## Local qualification

- `cmake -S native -B <build> -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=<config>`,
  `cmake --build <build>` and `ctest --test-dir <build> --output-on-failure`:
  GCC 14.2 and Clang 19.1.7, Debug and Release **1,342/1,342 each**. All 36
  `^channel_buffer_registration_acquisition_` cases passed `--repeat until-fail:20`
  in each build (2,880 executions). The 16+1 case holds the entire pool at once.
  Other controls cover pre-Start callback reentry, wrong Session/attachment,
  blocking register and unregister, release reentry, an in-flight getter across
  Disable, stale and malformed spans, metadata survival, duplicate operations,
  parent-first Close, retained references and failed detach/retry.
- `make test-native`, `make test-ada`, `make test-rust` (1,051 passed, 17
  ignored), `make test-python` (1,170), `make test-policy` (339) and
  `make check-ir-api-coverage` (96) passed. `cargo fmt --all -- --check` and
  `cargo clippy --workspace --all-targets -- -D warnings` passed with the Rust
  workspace manifest. Both compilers passed `-Wall -Wextra -Werror -pedantic-errors
  -fsyntax-only` with `-std=c11` or `-std=c++20` for the public header and
  changed C/C++ translation units. The new Ada example also passed 50 consecutive
  runs against the production Release facade and separate Release mock.
- `alr -n -C ada build` and `alr -n -C ada/tests run` passed both in the
  worktree and in a fresh archive of the exact implementation commit. The
  final public Ada regression checks the lease bytes after unregister and
  the copied frame after overwriting its former backing storage. The check
  uses only public packages, not native addresses or test hooks.
- `make format-ada`, `make check-ada-format` and `make check-ada-docs-changed`
  passed (8 public declarations, no annotation failures). The external native
  import project still emits its informational no-C-sources GPR warning.
- Production Release: `-DAMS_MEL_BUILD_TESTS=OFF
  -DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON` with separately built IR/RF mocks;
  `ctest --repeat until-fail:10 --output-on-failure` passed 13/13 × 10,
  including ordinary application-buffer cleanup during drain and permanent
  release uncertainty. No contract-test facade, wrapper or loader pin in those
  two cases.

### Sanitizers and initial failures

Clang builds used `-g1 -O1 -fno-omit-frame-pointer -fno-sanitize-recover=all`
with `-fsanitize=address` and separately `-fsanitize=address,undefined` for C
and C++. Combined C executables linked via `--driver-mode=g++` for the vptr
runtime; the translation units were compiled as C. The initial combined build
directory contained a comma that split the version-script flag, and the first
C link lacked the C++ UBSan runtime. Both setup errors were corrected outside
the source tree, without disabling any sanitizer checks.

For **each** build, `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1` and:

- `ASAN_OPTIONS=detect_leaks=0 ctest -R '^channel_(buffer_registration|disable)_acquisition|^ir_stream_contract$' --repeat until-fail:10`:
  50/50 × 10. The complete registration matrix (159/159) and `^image_checkout`
  (23/23 × 5) also passed with leaks off.
- `ASAN_OPTIONS=detect_leaks=1 ctest -R '^channel_(buffer_registration|disable)_acquisition' -E 'enable-failed|disable-failed|pixel-release-|deferred-detach' --repeat until-fail:20`:
  44/44 × 20. The legacy stream aggregate contains deliberate poison controls;
  four new permanent-retention cases and the existing deferred-detach case are
  also excluded from leak gating, not counted as leak-clean. No unexpected
  leak or unrelated baseline sanitizer failure was observed in these selections.
  This is not a whole-repository sanitizer claim.

The first native runs caught a real regression: spare HOLD slots masked the
existing negative release-handoff mutation. Admission now counts only current
members; the test was not weakened. The new in-flight test initially inherited
a signalled mock barrier from wrong-attachment destruction; rearming before
launch made the ordering explicit. One early Ada smoke run reported
`bad_function_call` in the checkout suite. The mock's process-global delivery
function could be cleared by an older attachment's destructor. Provider calls
now use the attachment's own function; the external test hook uses a weak
reference. Three consecutive full smoke runs passed after this change.

The first `make check` passed native isolation, production shutdown and all
1,342 native cases, then Ada smoke raised `RESOURCE_EXHAUSTED: async request
limit reached` between the CameraProtection and CalibrationConfiguration pass
markers, before the registration suite. Three more full smoke runs on the
implementation commit passed. No request limit, completion machinery or
calibration test was changed. The cause was not established; this is not
classified as a reproduced baseline failure. The unchanged `make check` rerun
passed, including the test-disabled Debug shutdown suite (13/13), native build
isolation, 1,342 native tests, Ada formatting, the coverage audit, the full Ada
suite and final-newline/whitespace checks.
