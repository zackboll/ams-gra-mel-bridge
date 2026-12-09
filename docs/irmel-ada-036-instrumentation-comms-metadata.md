# IRMEL-ADA-036 — Instrumentation inherited communications metadata

`AMS.MEL.IR.Instrumentation.As_Channel` supplies the weak view for
`AMS.MEL.IR.Channel.Metadata.Open`. Use the existing `Receive`, `Counters`,
`Is_Open` and `Close` on its limited `Comms_Metadata_Stream`. The existing C
operations are `ams_mel_ir_channel_comms_metadata_{open,receive,get_counters,close}`.
There is no new receiver implementation, request engine or public declaration.

| Pinned getter | Existing C field (`uint32_t`) | Existing Ada field |
| --- | --- | --- |
| `getCommandID()` | `command_id` | `Command_ID` |
| `getRequestID()` | `request_id` | `Request_ID` |

`ams_mel_ir_channel_comms_test_report_v1` and `Channel.Comms_Test_Report`
own both scalars, including zero, high-bit, maximum, duplicate and descending
identifiers. There is no channel-ID field. The stream identifies the association.
In the mock, a direct send invokes that destination's callback; a C2 send can
route there using selector 5, the pinned `ChannelType::Instrumentation` ordinal
in the mock's routing table. That ordinal is not a universal routing identity.
The bridge does not route, synthesize reports or correlate them with requests.

## Registration, Disable and requests

Registration is opt-in, without a metadata capability gate. Only Attached and
Enabled admit registration. Invalid local inputs and preparation failures before
provider entry do not consume an attempt. The provider call runs unlocked,
under the existing temporary Instrumentation claim, and can deliver
synchronously. Actual provider entry consumes the one-shot on the typed
owner, even through a second view. The shared registration maps known Returns
exactly; unknown Returns and exceptions are not reported as Success. A partially
installed callback retains inactive queue state. Reentrant terminal Close stops
the queue and prevents publication of a new receiver even if the provider returned
Success. There is no upstream unregister operation.

`Instrumentation.Metadata` remains the independent receiver of the four-field
InstrumentationReport (command ID, size, signed nanosecond timestamp and
priority). Both callback families have separate registration attempts, bounded
drop-incoming FIFOs, counters, failure state and public owners. Closing or
failing one registration does not close or consume the other. Communications
counters saturate, null reports are diagnosed, zero timeout polls, and finite
timeout does not cancel anything. The scalar copies survive provider unload.

Successful standalone `Channel.Disable` preserves both registrations and all
queued reports. Counters continue to reflect actual callbacks, including during
Disable and while Attached. Disable is not quiescence. Explicit re-enable is
required for new InstrumentationLevelCmd submissions; common KeepAlive and
CommsTest still admit Attached and Enabled. All three futures retain their own
claims, survive Disable, and are independent of both queues, including when
the command and request identifiers match. Neither receiver Close nor a callback
can complete or cancel a request, and future completion does not enqueue reports.

## Terminal Close and provider lifetime

Close publishes Closed and snapshots both queues under the lifecycle lock. It
then stops both admissions and wakes receivers outside that lock. The two leaf
locks protect any already admitted scalar reads; stopping does not wait for
callback frames paused before admission. Only after both stops does Close
decide whether to clean up synchronously or hand cleanup to the last outstanding
claim. A claim that finishes between the stops leaves cleanup to Close.

Accepted reports drain after logical closure. The Session/provider stays alive
through detach, channel destruction and both bridge drains. Provider invocation
frames outside the bridge remain the provider's responsibility. Sticky standalone
Disable failure is reported at Close without replaying Disable; Close-only Disable
keeps its established detach-retry behavior. Both receivers report shared cleanup
failure after draining, without clearing any independent prior failure. Failed
synchronous detach retains the owner for retry; failed deferred detach retains the
graph. Successful cleanup does not retain a provider reference in either receiver.

## Compatibility and coverage

Python's existing `InstrumentationChannel.channel_view().open_comms_metadata()`
can now succeed on an accepting provider. It is separate from `open_metadata()`.
Safe Rust has no Instrumentation owner or constructor for that view; the existing
raw sys ABI can reach the native adapter. No language API was added. C2 still
uses its dedicated queue. HealthStatus, ordinary and control-only Image,
StackedImage and Scheduling use the unchanged shared receiver. Track remains
unsupported, as do both Instrumentation application Buffer transitions.

| Measure | Before | After |
| --- | --- | --- |
| Instrumentation-specific operations | 2/2 | 2/2 |
| Instrumentation inherited operations | 5/8 | 6/8 |
| Total Instrumentation consumer operations | 7/10 | 8/10 |
| Scheduling consumer operations | 19/19 | 19/19 |
| Unique safe Ada operations | 66 | 66 |
| Production exports | 362 | 362 |

Only the Instrumentation inherited `Channel::registerMetadataCallback` overload
for `ChannelCommsTestRep` moves from `missing` to `safe_ada`. Track keeps the
unique operation partial. The two Buffer gaps keep InstrumentationChannel
partial. The payload and existing future are not counted again. No production
symbol, version, SONAME or record layout changes.

## Qualification scope

Fetched baseline `5600e18cef3fb702407e3aa5f5ebfda599260889` (tree
`6ffc94c1eaf4cb4599b804f32d97d3a4e855f519`) is the merge of #284. Its
standalone Disable and shared receiver precede this change. Qualification uses
compiled mock providers only: no real-provider, hardware or ThreadSanitizer
qualification is claimed.

## Local qualification record

The compiled-source candidate is `e32457594e45f802e7e088c010c4e9243b59cdde`
(tree `8921366fc1b2acd5f26f04d2ae8551dd19b76e26`). Qualification logs are in
`build/irmel036/logs` in the development checkout. This record changes only this
document. The shared Make/Alire build trees were used serially; the compiler
matrix, sanitizers, ABI comparison, Clippy and docs had isolated output.

- `make test-native` (GCC 14.2 Debug), GCC Release, and Clang 19.1 Debug and
  Release passed **1,174/1,174 each**. The focused shared communications and
  Instrumentation Disable matrix passed **171/171**, including #035's
  handoff/sticky failure and the new two-stream pause between stops. Fourteen
  registration, callback, ownership and handoff cases passed 25 times each in
  GCC Release and both Clang modes (**1,050** executions).
- Strict C11/C++20 (`-pedantic-errors -Wall -Wextra -Werror`) passed on both
  compiler families for the affected translation units and public ABI header.
- Clang ASan/UBSan passed **607/607** broad communications, Instrumentation and
  Scheduling lifecycle/metadata cases with leak detection off, including
  intentional failure retention. A **57/57** run and **420** deterministic
  repeat executions passed with leak detection on, excluding the deliberate
  deferred-detach retention cases. No sanitizer suppressions were added.
- `make format-ada`, `make check-ada-format` and `make check-ada-docs-changed`
  passed. `make test-ada` passed under Alire's GNAT 16.1.0/GPRbuild 26.0.0
  environment. The public parity test verifies **12 actual callbacks and 12
  independent futures**; the #281 complete Scheduling example and negative
  companion also passed 30 times each against the isolated production facade
  and Release mock.
- `make check`, `alr -n -C ada build` and `alr -n -C ada/tests run` passed.
  The aggregate check exercised both build-isolation directions, the full
  native and Ada suites, coverage, formatting and whitespace checks.
- `make test-python` passed **1,003** tests and `compileall`. `make test-rust`
  passed **834** tests with **16** existing ignores. Each Make target's native
  prerequisite passed **1,174/1,174**. `cargo fmt --manifest-path rust/Cargo.toml
  --all -- --check` and workspace all-target Clippy with `-D warnings` passed.
- `make check-ir-api-coverage` passed **94** controls. All **825** vendor files
  and eight workflows passed source integrity. Vendor tree
  `47a16b10c1382f84814d63549f1d082c852d1c79`, upstream evidence, and export map
  are unchanged; final newline and Git whitespace checks passed.
- Isolated GCC Release production builds from the exact baseline and candidate
  (tests off) matched **362/362** defined functions, including names, types,
  binding, visibility and versions. The sorted `nm -D --defined-only` type/name
  inventory (including the version node) SHA-256 is
  `f0c2a5bb6b308eeeeab4ce4dd524a1eb95b617c0450e8eb86a2f078ac760955f` for both.
  `readelf` confirmed the identical version node `AMS_MEL_0.1` and SONAME
  `libams_mel_c.so.0`, with no RPATH/RUNPATH. C and Ada public declaration
  changes are comments only.
- `make docs` built and verified **3,176** files from the exact candidate in
  current-Git mode with GNATdoc 26.0.0 and the hash-verified enhancer 0.1.8.
  It reported **5,438/5,450** documented elements and **123** advisory warnings.
  `make test-docs-ci` and all **11** `make test-documentation-source` controls
  passed, including navigation and rejection of removed links and tampered
  artifacts with recomputed hashes.

### Initial and baseline failures (not counted as passes)

- The initial native shared matrix passed **1,165/1,165** before the combined
  companion cases were added. The first focused companion run passed 170/171:
  the new handoff fixture incorrectly reused a pause that asserted lifecycle
  reentry was already refused, before it had called Close. Separating the pure
  pause from those assertions yielded **171/171**; the original #035 reentry
  assertions remain active. The initial final-newline check also caught this
  document's missing newline, corrected before the candidate commit.
- The extra legacy `scripts/test_docs_portal.py` invocation first used system
  Python without the enhancer. With the pinned interpreter it failed six of
  thirteen cases: the local `_site` fixture omitted 17 public package pages.
  The same six inventory failures reproduced at the untouched baseline with
  the same fixture and interpreter. No fixture or control was suppressed or
  changed. This is separate from the passing current-Git documentation build.

## Disposition

**READY_FOR_INDEPENDENT_REVIEW**: the requested local qualification passed.
Hosted checks and independent technical review remain separate gates.
Auto-merge is disabled.
