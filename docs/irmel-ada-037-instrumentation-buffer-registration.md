# IRMEL-ADA-037 — Instrumentation application Buffer registration

Use `AMS.MEL.IR.Buffer.Open` to allocate an independent `Host_Buffer`. Pass it
to `Channel.Register_Buffer` and `Channel.Unregister_Buffer` using the weak
view from `Instrumentation.As_Channel`. The public-only registration example in
`ada/tests/src/ams_mel_ir_registration_example.adb` registers before Enable,
disables, unregisters and closes the two owners independently. The existing C
entry points are `ams_mel_ir_channel_register_buffer` and
`ams_mel_ir_channel_unregister_buffer`. No typed Buffer API, C symbol, layout,
symbol version or SONAME changes.

## Admission and ownership

Only an Attached, disabled Instrumentation owner may register or unregister,
before the first Enable or after successful standalone Disable. The Buffer
must come from the exact native Session and can be registered to only one
concrete owner. Another weak View of that owner can unregister it; another
attachment with identical configuration cannot. No geometry, data layout or
metadata capability is required. This does not implement instrumentation-data
payload transfer, image acquisition, device-memory access or checkout release.

The shared Buffer state machine reserves the concrete association, its
persistent obligation and the exclusive operation flag before calling provider
code. The Buffer and lifecycle locks are released during the call. The original
provider `shared_ptr`, initialized context, fixed storage and limited public
owner are unchanged. The obligation retains the channel and Session/provider
graph independently of admitted request claims. The operation keeps its
temporary provider channel reference only while the reservation protects it;
that reference is dropped before publishing a state eligible for terminal Close.
Reconciliation retains a strong local family state until association reset and
mutex release. External wrapper-lifetime serialization remains required.

A local rejection neither enters the provider nor creates an obligation. Once
entered, any refusal or exception keeps the association even if no extra shared
owner is visible. C reports the actual numeric Return, including unknown values;
`UINT32_MAX` means no Return was obtained. Ada reports refusal as `Provider_Error`.
Explicit successful unregister on the original, eligible channel is required.

Successful unregister is logical, not evidence of callback quiescence. If the
provider still shares ownership, properties, bytes, flags, Buffer Close,
Instrumentation Close and re-enable stay blocked. A duplicate unregister is
refused. After the provider drops those references, the next ordinary Buffer
access or Close reconciles the obligation. It does not replay unregister,
poll, or call checkout release.

## Lifecycle and independent services

Known successful registrations do not block Enable. An active Buffer operation
or uncertain obligation blocks Enable; an active operation also blocks even a
normally no-op Disable. Standalone Disable leaves all associations intact. The
existing no-op and re-enable rules, sticky standalone Disable failure and
Close-only detach retry are unchanged. Failed Enable/Disable with an unresolved
obligation retains the graph; the bridge does not restore Attached, replay
Disable, or attempt speculative unregister. Finalization is non-raising and
does not discard unresolved ownership.

Typed Close refuses under the lifecycle mutex **before** publishing Closed,
stopping streams or handing off cleanup. The original typed owner and both
independent metadata queues (InstrumentationReport and ChannelCommsTestRep)
remain usable. No provider Disable/detach or request completion/cancellation
results from that refusal. InstrumentationLevelCmd, KeepAlive and CommsTest
still have separate futures and claims. Buffer transitions do not alter request
admission or either metadata registration or queue. Closing a metadata observer
does not release Buffer obligations.

After the last obligation resolves, terminal Close follows the existing
sequence: reject new admission, snapshot both streams under the lifecycle lock,
then stop both outside the lock and let any admitted scalar copies finish.
Only then does Close decide whether to clean up itself or defer to the last
claim. Accepted metadata drains, and the provider stays loaded through detach,
channel destruction and both bridge callback drains. The #036 guard preventing
receiver publication after reentrant terminal Close remains intact.

## Coverage and compatibility

The two Instrumentation-specific operations remain 2/2; inherited exposure
increases from 6/8 to 8/8, for **10/10**. The opaque InstrumentationChannel type
has no additional consumer data getters or fields and is now `safe_ada`.
Scheduling stays 19/19 and unique safe Ada operations stay 66. The two unique
Channel Buffer operations are still partial: Track and acquisition Image are
unsupported for application Buffer registration. Complete Instrumentation API
exposure does not mean every provider accepts every operation.

Python has an Instrumentation owner and common view but no public safe Buffer
registration API; its existing private ctypes declarations can call the common
ABI. Rust has safe common Buffer operations for its existing supported owners,
but no safe Instrumentation owner or constructor for its view. Raw Rust sys
can reach the same ABI. Neither language's API changes.

## Qualification scope

Fetched `origin/main` was `0722e3a06623188a61eeab16474508b6bdc80664` (tree
`c03921f3174e524e71ee9d7a0ede0bced283dc39`), the merge of #285. Standalone
Disable and both metadata receivers were present; neither Buffer operation was
implemented for Instrumentation. No overlapping open PR or remote feature
branch was found. The pinned upstream Channel, Buffer and InstrumentationChannel
headers and vendor bytes are unchanged. Qualification uses compiled mock
providers only; it is not real-provider, hardware or ThreadSanitizer evidence.

### Verified local results

The isolated native matrix and production ABI comparison tested commit
`08dcdbc83861dc2c0f53ad4fd12f5cef2c9e9fe8`, tree
`d0e982f87cd7d4a17756592b84266cac8b4ab17c`. The final Ada reconciliation
assertion and reviewed evidence are in `1c1d9fe8adf4e4ee3695146f3f1256a765ffd57b`,
tree `dd98f8ce24b2e8df3bb1c859927083a8d5dff3df`; the native sources are
byte-identical between these commits. The later commits only update this
record. Development logs are under `build/irmel037/logs`.

- Isolated GCC 14.2 Release and Clang 19.1 Debug/Release builds each passed
  **1,199/1,199** CTest cases, including the complete **100-case** common Buffer
  registration matrix, Instrumentation lifecycle and both metadata receivers,
  the #035 payload/handoff regressions, #036 two-stream handoff and publication
  guard, and the #033 Scheduling Buffer regression. Fourteen deterministic
  reentry, ownership, and handoff cases ran 30 times per isolated configuration
  (**1,260** executions). GCC and Clang strict C11/C++20 syntax checks passed
  with `-Wall -Wextra -Wpedantic -Werror` on the affected sources and public header.
- `make test-native` (GCC 14.2 Debug) passed **1,199/1,199** on the serial
  rerun. An earlier combined fixture refused to install the communications
  callback, and an incremental build retained that stale mock object. Those
  runs are not counted; the final build compiled the corrected mock.
- Clang ASan/UBSan passed **637/637** relevant cases with leak detection off,
  including deliberate graph retention after unresolved lifecycle failure.
  With leak detection on, **128/128** ordinary cleanup cases and **420** repeated
  executions passed. The leak-detected set excludes deliberate retention cases;
  no suppressions were added. The initial sanitizer launch failed to load the
  runtime and was rerun with the installed runtime directory on the loader path.
- `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`,
  `alr -n -C ada build` and `alr -n -C ada/tests run` passed. The latter uses
  GNAT 16.1.0 and passed the public six-family test, including retained-reference
  reconciliation. Thirty runs each of the #281 Scheduling example and negative
  companion and the Instrumentation example passed against the production facade
  and GCC Release mock. The initial Ada fixture incorrectly expected Scheduling's
  task-depth value on Instrumentation; each assertion now uses its actual fixture
  value and still verifies the original Buffer's context, flags and bytes.
- `make check-ir-api-coverage` passed **95** controls. Vendor integrity verified
  **825** source files. The vendor tree (`47a16b10c1382f84814d63549f1d082c852d1c79`),
  upstream pins/catalog and production export map are unchanged. `git diff --check`
  and the final-newline check passed. The first hosted policy run caught a missing
  newline in this document; the corrected hosted policy run and `make test-policy`
  passed. No workflow or policy controls changed.
- Isolated GCC Release production builds (tests off) match **362/362** exports
  by name, type, binding, visibility and version, with version node `AMS_MEL_0.1`,
  SONAME `libams_mel_c.so.0`, and no RPATH/RUNPATH. The sorted `nm -D --defined-only`
  type/name inventory SHA-256 (including the version node) is
  `37ccd7283581fdfd78c88dbb6b3bdfddcfe8fd669f7120b14a69306946604fdc` for both.
  A private Python ctypes smoke test confirmed baseline rejection and candidate
  registration, refused typed Close, Disable and unregister on the same fixture.
  `make test-python` passed **1,003** tests and `compileall`; `make test-rust`
  passed **834** tests with **16** existing ignores. Both native prerequisites
  passed **1,199/1,199**.
  `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` and workspace
  all-target `cargo clippy -- -D warnings` passed.
- The current-Git documentation build (`docs_ci.py build`, the `make docs`
  recipe with isolated output) passed for `1c1d9fe8adf4e4ee3695146f3f1256a765ffd57b`,
  using pinned GNATdoc 26.0.0 and enhancer 0.1.8. It reported 5,438/5,450
  documented elements and 123 advisory warnings. `make test-docs-ci` and all
  **11** `make test-documentation-source` controls passed, including navigation,
  removed links and tampered artifacts with recomputed hashes.
- `make test-ada` and `make check` passed with GNAT 16.1.0, including both
  native build-tree isolation directions, the full native/Ada suites, coverage,
  formatting and whitespace checks. The serial Make checks ran with source
  revision `34479b7f374b856cdcc224611113a11796182726`, tree
  `a7d7777157e94f964b62be65c5b7639b790261ed`; only this task document differs
  from the previous revision.

## Disposition

**READY_FOR_INDEPENDENT_REVIEW**: required local qualification passed. All ten
applicable hosted jobs passed for `34479b7f374b856cdcc224611113a11796182726` on
PR #286; deploy and live verification were skipped as expected for a PR. This
documentation-only record triggers checks on the new head; their status and
independent technical review remain separate gates. Auto-merge is disabled.
