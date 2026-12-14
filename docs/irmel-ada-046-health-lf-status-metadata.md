# IRMEL-ADA-046 — HealthStatus LFStatus metadata

## Baseline and scope

Feature worktree from `origin/main` `dae32c3c2c606d127b092c41a8605d037915d080`,
tree `6f93c942a510b524612f963f59ed14dcccf6949d`. This contains #319 merge
`eaed8168faf7d1e5980961991b76dc9ff8918ffb`, including R1's type-link audit fix
and evidence through `4bc087f6fb8ead76b82e9efc3d6fd11a27bb0631`.
The existing IR inventory remains authoritative. #320 was open at inspection;
its cross-language reports must consume the reviewed IR classifications,
not independently award this operation to Rust or Python.

The IR pin `8d9224519f12b44e0b28815755c56a32a28d24a0` marks the by-value
`HealthStatusChannel::registerMetadataCallback` LFStatus overload
`@RequiredIfLFSupport`. The existing attachment query caches membership of
`ChannelMetadataCapabilityType::LFStatus` in `getChannelMetadataCapabilities()`.
No inference from other capabilities, extra query, implicit callback, local
function execution, or fault management. Neither the six-kind Health Open nor
NUC nor inherited communications registration uses this slot.

## Public Ada

[Compiled example](../ada/tests/src/ams_mel_ir_lf_status_example.adb) and
[public tests](../ada/tests/src/ams_mel_ir_lf_status_tests.adb). For a live
`Health_Channel` named `Channel`:

```ada
declare
   package M renames AMS.MEL.IR.Health_Status.Metadata;
   R : M.LF_Status_Stream := M.Open_LF_Status (Channel, 16);
   V : constant M.LF_Status := M.Receive_LF_Status (R, 1000);
   Counts : constant M.Metadata_Counters := M.LF_Status_Counters (R);
begin
   M.Close (R);
   -- V and Counts remain owned values.
end;
```

`Aperture_Config_ID` owns every byte from `getApertureConfigID` in an
`Unbounded_String`, including an empty ID or embedded NUL. This is a counted
identifier, not a C string or an inferred label. `LF_ID` preserves the full
uint32 `getLFID`. `State` maps `getLFStatus` to Initializing/Normal/Degraded
(0/1/2); `Fault` maps `getFault` to None/Caution/Warning/Failed (0/1/2/3).
No cross-field consistency rule. Unknown discriminants, null input or a byte
count beyond INT32_MAX (Ada string index limit here) reject the whole message
as malformed, even at capacity. The queue bounds event count, not total bytes.

`Open_LF_Status` accepts attached or enabled channels. Absent capability gives
`INITIALIZATION_FAILED` without provider entry. Preparation failure does not
consume the attempt. An ineligible or duplicate attempt gives `INVALID_ARGUMENT`.
Only a provider return writes the optional numeric registration output. Every
non-success including NotSupported or an unknown code gives `PROVIDER_FAILED`
with `Return=<number>`; throw gives `PROVIDER_EXCEPTION`. Ada reports open
failures via `Provider_Error`. No receiver is published until registration and
claim release succeed. A failed attempt retains inactive callback state.

`Receive_LF_Status` polls at zero; `Timeout_Error` never cancels. Producers
serialize admission and publish complete copies FIFO. A full queue drops the
incoming valid message without allocating it. Saturating counters distinguish
entries (including late callbacks), full drops and malformed payloads. Copy
failure is sticky and publishes no partial event. Accepted data drains before
`Stream_Stopped` or, on failure, `Provider_Error`. Serialize public operations
on the same owner. Receiver Close is idempotent and finalization non-raising;
there is no upstream unregister or second registration after Close.

## Lifetime

Registration reserves the queue and increments Health's request count under
the lifecycle mutex. Provider entry is unlocked and may synchronously deliver
or reenter Close. Only the captured graph is used afterward, not the consumed
wrapper. The temporary channel reference is dropped before finishing the claim.
Pending inherited requests can defer physical cleanup. Disable/Enable preserve
registration and queued values. Application Buffer obligations reject terminal
Close before lifecycle publication, deactivation, Disable or detach.

Terminal Close stops admission under the Health lock. Physical cleanup waits
outside that lock for an admitted copy **before** Disable or detach. Successful
detach and channel destruction precede callback-entry drain, with the Session
still held. This does not promise provider-wide quiescence. On detach refusal
there is no entry drain: publish sticky failure before releasing cleanup
ownership. Retained provider ownership blocks shutdown. Explicit Close may
retry detach, but cannot revive the receiver. Orphaned deferred failure follows
existing Health graph retention. No new worker, provider loader or shutdown
mechanism. Other Health receiver lifecycles are not redesigned.

## ABI and coverage

Six additive `AMS_MEL_0.1` exports: `ams_mel_ir_health_lf_status_open`,
`ams_mel_ir_lf_status_receive`, `ams_mel_ir_lf_status_get_counters`,
`ams_mel_ir_lf_status_close`, `ams_mel_ir_lf_status_event_view`,
`ams_mel_ir_lf_status_event_close`. Receive transfers one event owner. Its
immutable `ams_mel_ir_lf_status_v1` view borrows the event's string (NULL/0
when empty) until event Close. Neither event nor polling owner pins the
provider. Ada copies before releasing the event, including cleanup on exceptions.
LP64 size 32, alignment 8, offsets 0/16/20/24. Private Ada imports, Rust sys
and private ctypes only; no safe Rust or Python feature API.

GCC Release production `nm -D --defined-only`, `readelf -d -V` and `comm -3`
on C-locale sorted `readelf --dyn-syms --wide` defined `ams_mel_*`
type/binding/visibility/name rows: 370 → 376, only those additions. Unchanged
SONAME `libams_mel_c.so.0`, no RPATH/RUNPATH. Row SHA-256
`96d2a72a4c25c18f2d100eb69973ae3609de48bef54be666fd59ceb459986adb` →
`b24d2fe566cc45f967cdd64fdeda9ff9c1ad251457c18d5d1ce29207764e8ae2`.

Only LFStatus registration and LFStatus, LFStatusEnum and FaultEnum promoted.
Safe Ada operations 74 → 75, missing 3 → 2, partial 7, native-only 0,
consumer 84, provider-only 64. **38/38 metadata registrations** (was 37);
safe data declarations 179 → 182, missing 7 → 4. No inherited exposure,
StackedImage acquisition or additional pixel-format credit. IR inventory SHA-256
`c5a88ed87d5c389d625bc22f348da757106d891c6767a0b96c5ee1726ccff9c9` →
`40690bf5ca3f209511298ee9f6981426babd452fe87dcda4ab0134fa5acd8814`.

## Qualification — Linux x86-64, separate synthetic provider

Implementation `cd769419851f276f53b56e7c89f6b5acf89ac388`, tree
`dbced6f584f92c73eada680ae1421bb64d478d2a`, also the `git merge-tree
--write-tree origin/main HEAD` result on `dae32c3`. Final report-inclusive
candidate and integration identities are recorded on the PR.

* GCC 14.2 and Clang 19.1.7, Debug and Release: `cmake -S native -B <build>
  -DAMS_MEL_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=<config>`, `cmake --build <build>`
  and `ctest --test-dir <build> --output-on-failure` passed **1,373/1,373**
  each (GCC Debug via `make test-native`). Both Release builds additionally
  passed `ctest -R '^ir_lf_status_(refusal|drain|copy|reentry|deferred)$'
  --repeat until-fail:20 --output-on-failure` (200 executions total).
* Release production: tests OFF, `-DAMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`
  with `AMS_MEL_SHUTDOWN_IR_MOCK` and `AMS_MEL_SHUTDOWN_RF_MOCK` from the
  separate GCC Release test tree. **19/19** passed, including LFStatus
  reentry and retained detach/retry. No unrelated shutdown stress run.
* The C11 probe parks a counted callback before admission or immediately
  before the string copy. While parked, the provider log proves Disable and
  detach have not started for an admitted copy, but channel destruction has
  completed for the successful pre-admission drain. Refused detach must
  return while still parked; queued data, sticky failure, shutdown timeout,
  late nonpublication and retry are checked. Two isolated GCC Release negative
  controls replaced failure `stop(true)` by `drain(true)` or `await_copy()` by
  `stop()` respectively. The refusal and copy cases each failed their bounded
  monotonic deadline as intended. No sleeps or production probe exports.
* Clang `-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all` with
  `-fsanitize=address` and separately `-fsanitize=address,undefined`,
  `-DCMAKE_EXE_LINKER_FLAGS=--driver-mode=g++`, target `test_ir_lf_status`.
  `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` and again with `detect_leaks=1`,
  `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`, `ctest -R '^ir_lf_status_'
  --repeat until-fail:5 --output-on-failure`: **120/120** across four runs,
  no findings. Strict C11/C++20 `-Wall -Wextra -Werror -pedantic-errors
  -fsyntax-only` passed for the header and affected translation units with
  both compiler families. Removing just the additions restored the original
  header and export map byte-for-byte. `sha256sum -c` verified 825/825 vendor
  rows; unchanged vendor tree `47a16b10c1382f84814d63549f1d082c852d1c79`.
* `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`
  (8 declarations, zero invalid), `make test-policy` (346 tests),
  `python3 scripts/check_ir_api_coverage.py --write-report` and
  `make check-ir-api-coverage` (103 controls) passed. An intermediate audit
  overlapped regeneration and saw mismatched review hashes; the stable rerun
  passed without changing the verifier. Public tests and example compiled
  with GPRbuild; the example ran with the production Release facade and
  printed `Aperture bytes: 3 LF: 0 INITIALIZING WARNING` after cleanup.
* `make test-ada` passed, including both LFStatus mains. The imported native
  GPR emits its existing no-C-sources warning. The first focused test compile
  flagged an obsolete array aggregate, corrected to Ada 2022 brackets. GNAT
  could not statically evaluate a proposed alignment compile-time error;
  the private Ada layout assertion runs in assertion-enabled tests instead.
* Initial Rust and Python ABI inventory tests caught stale expected counts
  of 370. Updating those to the measured 376 retained exact export-set checks.
  `make test-rust test-python` passed (1,115 Rust passed, 18 ignored;
  1,260 Python passed). Final raw-binding-only refinement
  `a8ebb3c3b9853e735249e81c8dea731f4423b414`, tree
  `d545f796044f77113ae3b9a44b08777ecdea8c63`, mirrors all seven numeric
  constants and follows adjacent Rust opaque-handle auto-trait policy.
  Native, Ada and IR audit inputs are identical to `cd76941`.
  On this refinement, `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`,
  `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets -- -D warnings`,
  `cargo test --manifest-path rust/Cargo.toml --workspace`,
  `python3 -W error -m unittest discover -s python/tests -v` and
  `python3 -W error -m compileall -q python/ams_mel` with the test facade and
  separate mock directories passed with the same counts. Cross-checked all
  seven raw code constants against the C header. `make test-policy` passed again.
* `alr -n -C ada build` and `alr -n -C ada/tests run` passed in a separate
  detached worktree at `cd76941`. No admission limit or calibration test was
  changed. The intermittent calibration `RESOURCE_EXHAUSTED` already reproduced
  on main in [IRMEL-ADA-045](irmel-ada-045-los3d-metadata.md) is a separate
  timing issue, not addressed or claimed fixed here.
* `make check` passed on a clean detached `cd76941`: build isolation, Debug
  production shutdown 19/19, native 1,373/1,373, format, IR audit 103/103,
  full Ada suite and examples, newlines and Git whitespace. No calibration
  failure occurred during this qualification.

## Source-derived publication

Used an isolated copy of the pinned #319 installation (Alire 2.1.1, GNAT
Native 16.1.0, GPRbuild 26.0.1, GNATdoc 26.0.0, enhancer 0.1.8, Python
3.13.5, Rust/Cargo/rustdoc 1.98.1). Fresh local output, no deployment:

```sh
export PATH="$PWD/.doc-tools/bin:$PATH"
export ALIRE_SETTINGS_DIR="$PWD/.doc-tools/settings"
export GNATDOC_PREFIX="$PWD/.doc-tools/gnatdoc-26.0.0"
python3 scripts/check_doc_source_integrity.py
make test-docs-ci
alr -n -s "$ALIRE_SETTINGS_DIR" -C docs/toolchain exec -- sh -c \
  'cd ../..; .doc-tools/enhancer/bin/python docs/tools/docs_ci.py build --gnatdoc-prefix "$GNATDOC_PREFIX"'
```

Both `cd76941` (3,382 files) and `a8ebb3c` (3,390 files) passed, including
141 documentation controls, source identity, independent coverage and type-link
checks, pristine restoration, navigation, destinations, source views, Rust and
Python assembly, and manifest verification. Recomputed every payload hash,
checked the summary digest and verified Git commit/tree identities independently.
The two Ada outputs were byte-identical. Final implementation manifest SHA-256
`e8612fe65d68f01e9091c316024e7ad6b21b109723cb0a1a90c108da2c1557d6`;
5,566/5,578 Ada elements documented (99.7849%), 125 informational warnings.
Rustdoc 1,965 HTML and 705 assets; Python 335 HTML and 3 assets.

No real provider, hardware, 32-bit layout, callback after provider destruction,
or physical interpretation is qualified. Barrier, reentry and held-future
controls are native only; public Ada tests use no private imports.
