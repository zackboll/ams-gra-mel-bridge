# IRMEL-ADA-038 — Safe Ada Track standalone Disable

## Scope and baseline

PR #286 merged at `ab24e0f0729b14c61b2e4ea15ce3c134fa911728`. Fetched main
was `4db4c3c9e498dc04efd7060b5db290213c2bd16a` (tree
`90e06e3a46aaf03f10b09baab3e6489af661191e`), one merge ahead with only Python
Scheduling changes. No open PR or remote Track lifecycle branch overlapped this
work. The pinned `TrackChannel` virtually inherits `Channel` and declares no
separate Disable. The upstream pins and vendor bytes are unchanged.

```ada
declare
   View : AMS.MEL.IR.Channel.View := AMS.MEL.IR.Track.As_Channel (Channel);
begin
   AMS.MEL.IR.Track.Enable (Channel);
   AMS.MEL.IR.Channel.Disable (View);
   AMS.MEL.IR.Track.Enable (Channel);
end;
```

The existing weak view dispatches `ams_mel_ir_channel_disable` through the
Track adapter and `disable_attached`. No new public Ada declaration, ABI
export, request engine or provider abstraction is needed. Python's safe Track
owner has a common view but no safe Disable method; Rust has a safe common
Disable but no safe Track owner. No new language API is introduced. Existing
raw bindings dispatch the same C operation qualified by the native tests.

## Lifecycle and failure

- Attached Disable and duplicate Enabled Enable are successful local no-ops.
  Actual Enable/Disable calls publish Enabling/Disabling, take one temporary
  claim retaining the channel and Session, and call the provider without the
  lifecycle mutex. Incompatible reentry rejects immediately. Terminal Close
  wins publication. Public owners and their Close still require external
  serialization; separately owned weak views can race typed Close.
- An actual Enable attempt owes cleanup Disable even if Enable fails. Only
  actual standalone provider Success returns the owner to Attached. Every
  standalone attempt consumes its cycle; refusal or exception makes the owner
  Failed and must never be replayed. Explicit re-enable starts a new cycle.
- The existing C output distinguishes Success, Fail, NotSupported,
  NotImplemented, BadPointer and unknown numeric Return. `UINT32_MAX` means
  no Return, including local no-op and provider exception. Ada refusal raises
  `Provider_Error`. Sticky Disable failure remains reportable after detach.
- Close still attempts detach after Disable failure. Failed synchronous detach
  keeps the owner for Close retry; failed deferred detach retains the orphaned
  graph. Only a Close-only Disable obligation can be retried after failed
  detach. A subsequent successful detach does not erase the earlier cleanup
  failure. Finalization is non-raising.

## Request and metadata boundaries

TrackDataUpdate, SystemTrackDataResponse, KeepAlive and CommsTest share one
Track claim count but have independent futures and result owners. Standalone
Disable, metadata delivery and observer Close do not cancel or resolve them.
Both typed sends require Enabled; Attached still admits both common sends,
capability queries and eligible Track registration. Both typed sends drop the
temporary provider reference before worker publication or exceptional claim
release, so immediately completing futures cannot overtake channel destruction.

IRSTTrackReport, advertised CandidateObjectMessage, optional
RequestSystemTrackData and optional CandidateObjectPreProcMessage still feed
the same bounded drop-incoming FIFO in successful enqueue order. The four
owned representations, existing versioned views, nested vectors and spans,
registration order and one-shot refusal policy, and counters are unchanged.
Successful Disable leaves the receiver and accepted events intact; re-enable
does not re-register. Required and advertised refusal is fatal; for the two
optional registrations only NotSupported is non-fatal. No unregister is
invented.

Track distinguishes the provider invocation frame, the bridge callback entry,
and an admitted payload copy. All four builders recheck Active at the payload
gate, then copy outside the leaf mutex while counted. This preserves concurrent
variable-size copies and enqueue-order FIFO behavior. Deactivation closes the
gate and wakes receivers under that mutex, then waits only for admitted copies.
The final copy notifies under the same mutex; bridge frame drainage uses atomic
wait/notification after channel destruction. This is not a guarantee of
quiescence for arbitrary provider-owned invocation frames, nor does standalone
Disable establish callback quiescence.

Terminal Close publishes Closed, snapshots metadata, stops payload admission
and waits for the admitted copies outside the lifecycle lock. Only then does
it decide synchronous versus deferred cleanup. A last claim finishing before
the handoff leaves teardown to Close. Session and provider code stay retained
through provider channel destruction and the remaining bridge callback drain.
Accepted events drain before stopped or failed status. Native tests separately
pause pre-admission fixed and variable payloads until detach retires their
storage, pause a variable copy between collections, and prove channel
destruction can complete while each typed submission is still returning.

## Coverage and ABI

| Measure | Before | After |
|---|---:|---:|
| Track-specific | 6/6 | 6/6 |
| Track inherited | 4/8 | 5/8 |
| Track consumer total | 10/14 | 11/14 |
| Instrumentation consumer total | 10/10 | 10/10 |
| Scheduling consumer total | 19/19 | 19/19 |
| Unique safe Ada operations | 66 | 66 |
| Production ABI exports | 362 | 362 |

`TrackChannel|ir:operation:ams::iface::irmel::Channel::disable()` moves
`partial → safe_ada`. All seven families have a qualified standalone Disable
profile. Unique `Channel::disable()` remains `partial`: acquisition Image
still rejects that operation and has only terminal Stop. Track remains
`partial` because inherited CommsTest metadata registration and both
application Buffer operations remain unsupported.

Qualification uses compiled mock providers and deterministic fixtures, not
tracking calculations, real hardware or an operational provider. No
ThreadSanitizer claim is made.

## Local qualification

The implementation candidate was `52367db88a258c4dcb1dc179fcba693eb749b518`,
tree `656871a207f6ecf4106af314f57685ca1718c6b3`. The delivery commit only adds
this record. Log files are under `/tmp/irmel038`. The Make and Alire build
commands ran serially; compiler, sanitizer, ABI, Clippy and current-Git docs
qualification used separate output trees.

- GCC 14.2 and Clang 19.1, Debug and Release: **1,228/1,228** native tests per
  build, including the complete Track command, metadata and lifetime contracts,
  existing Instrumentation/Track common lifetimes, common Disable matrix,
  completion-probe and Session limits, and #035–#037 Instrumentation regressions.
  Strict `-pedantic-errors -Wall -Wextra -Werror` C11/C++20 checks passed for
  both affected C tests, the Track adapter, the mock provider and the public
  header. The C assertions remain active under `NDEBUG`.
  Each build repeated the 29 new Track cases and two existing held-callback
  cases 25 times, for **3,100** additional executions across the four builds.
- Clang ASan/UBSan: **546/546** focused tests with leak detection off, including
  intentionally retained failed-detach graphs. **31 × 25 = 775** focused
  executions passed with leak detection on, excluding the intentional
  retained-detach case. The complete existing Track metadata contract, including
  malformed cases, also passed under separate ASan with leak detection on.
- `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`
  (five declarations, no gaps), `make check`, `alr -n -C ada build` and
  `alr -n -C ada/tests run` passed. `make check` exercised both build-isolation
  directions, the public Ada Disable suite, and the positive and negative #281
  complete Scheduling integration examples, including against the production
  facade. `make check-ir-api-coverage` passed **96 controls**.
- Standalone `make test-native` and `make test-ada` passed. `make test-python`
  passed **1,040** tests and `compileall`; `make test-rust` passed **834** tests
  with 16 ignored. Both language targets also passed their native prerequisites.
- Test-disabled GCC Release builds of fetched main and the candidate have
  identical symbol types, names, versions and version definitions, and identical
  SONAME `libams_mel_c.so.0`. The comparison includes 362 functions versioned
  `AMS_MEL_0.1` plus the version node. Sorted `nm -D --defined-only` type/name
  inventory SHA-256: `37ccd7283581fdfd78c88dbb6b3bdfddcfe8fd669f7120b14a69306946604fdc`.
  The export map is unchanged. Vendor integrity verified 825 files; the vendor
  tree is still `47a16b10c1382f84814d63549f1d082c852d1c79`. Git whitespace and
  first-party final newline checks passed.
- Pinned GNATdoc 26.0.0, GNAT 16.1.0, and enhancer 0.1.8 passed the current-Git
  build and navigation verification on the exact candidate: 3,181 manifest
  files, 5,438/5,450 documented elements, 123 informational GNATdoc warnings.
  `make test-docs-ci`, workspace `cargo fmt --check`, and workspace all-target
  Clippy with `-D warnings` passed.

### Initial failures and reruns

- The first native focused run used an incorrect candidate hot-region count
  and expected the unsupported common-metadata registration to set a Return
  on local refusal. Both test expectations were corrected; the first targeted
  rerun had two unbuilt legacy held-callback targets. They ran and passed in
  the complete native matrix and race repeats.
- The first Ada build found a test Session that should be constant. The
  candidate above corrects it and adds the task document's final newline;
  the previous committed implementation was
  `1deb3bedd5843c458e2b73e0618d3bc33df752f7`, tree
  `d031679ffb41820dc007aaa51c80efb08a67ec3f`, with byte-identical native code.
- The broad ASan/UBSan run reported the existing malformed fixture's
  out-of-range `HotRegionTypeEnum` in pinned `HotRegion.h`. This reproduces
  on the fetched baseline. The 546-case rerun omits that one test executable;
  it has separate ASan+leak coverage without UBSan's enum instrumentation.
  No suppressions or vendor changes were added. The initial ABI command used
  a count filter that missed the already-matching symbol format; the corrected
  comparison checked all 362 exports and exact inventory equality.
- Initial docs runs picked unqualified GNAT from `PATH`, then an unpinned
  workspace enhancer. The pinned toolchain and verified enhancer rerun above
  passed without relaxing either check.

## Disposition

**READY_FOR_INDEPENDENT_REVIEW** for the mock-qualified scope above. Hosted CI
and independent technical review remain separate gates. Auto-merge is off.
