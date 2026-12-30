# IRMEL-ADA-069 — Selective C2 metadata

```ada
package Metadata renames AMS.MEL.IR.C2.Metadata;
Stream : Metadata.Metadata_Stream :=
  Metadata.Open
    (Channel,
     Selection => [Metadata.BIT_Configuration_Event | Metadata.BIT_Status_Event => True,
                   others => False]);
```

`Metadata_Selection` is indexed by the three base event kinds. Both overloads
default to a queue capacity of 16. Legacy `Open` selects all three families.
Both register in the same order: BIT Configuration, Command Status, BIT Status.
Only selected callbacks are attempted. Both share one attempt per C2 attachment;
an empty selection raises `Provider_Error` without consuming that attempt.
`Enable_Comms_Test_Events`, generic channel communications metadata, Camera
Protection, Calibration Configuration and Calibration Status are not selected
implicitly. On C2, the existing explicit communications opt-in uses the C2
metadata queue; it is not a second generic C2 queue.

## Registration and lifetime

- The lifecycle mutex protects one-shot admission and publishes the private
  queue before synchronous callbacks can arrive. One `CommonRequestClaim`
  covers the registration sequence. Provider calls run without the lifecycle
  mutex. If a provider reenters C2 Close, Close consumes the public C2 handle
  and defers physical cleanup until the claim finishes. Open holds a local
  channel state, does not revisit the public handle, and does not call later
  families or publish an owner if Close won. The temporary provider reference
  is released before deferred teardown. The detach observation reports actual
  deferred cleanup, including provider retention on failed detach.
- The first selected refusal or exception stops registration. Failure publishes
  no owner, leaves the attempt consumed, and stops retained callbacks from
  converting/enqueuing new payloads without assuming unregistration. Legacy
  statuses remain distinct: refusal returns `PROVIDER_FAILED` with the family
  diagnostic; standard exceptions other than `bad_alloc` retain the existing
  `PROVIDER_FAILED` and exception text, unknown exceptions return
  `PROVIDER_EXCEPTION`, and allocation failures return `INTERNAL_ERROR`.
  Operational failure takes precedence over deferred cleanup failure.
- Queue behavior is unchanged: bounded FIFO by successful enqueue, drop incoming
  when full, saturating counters, and independent owned copies. An inactive or
  stopped receiver drains existing events before `STREAM_STOPPED`; failed
  consumption drains before `PROVIDER_FAILED`. Neither polling nor metadata
  Close sends a command, cancels work, or unregisters provider callbacks.

## ABI, baseline and companion

- Refreshed bridge main: `8f0678cfb14a7254f1e3f3ffa676890af0e569b1`, tree
  `18fd071d02bb0084794506d10846c2a7cd81878d`, the merge of PR #406
  (IRMEL-ADA-068). The production main build has 407 versioned exports. The
  sole intended addition is `ams_mel_ir_c2_metadata_open_v2@@AMS_MEL_0.1`.
  Mask bits are explicitly `uint32_t` 1/2/4 in legacy order; zero or an unknown
  bit is invalid before any provider call. No existing layout, signature or
  SONAME change; Python ctypes and Rust sys mirror the raw ABI only.
- Unmodified SDK-free GigE pin `452075e33399ff80089dcd83515b2d09d35363a9`,
  tree `d8a0fd39a1e32fb85dfddce9288dc72f7c01a22f`. The synthetic instance
  advertises and registers all three base families. BIT Configuration publishes
  the fixed software catalogue inline; BIT Status publishes the initially empty
  active/completed/fault collections without executing BIT. Command Status
  installs a slot but publishes only on a command, so the witness checks
  successful registration and no initial event, not an invented status value.
  The three independent Camera Protection and calibration registrations return
  NotSupported. The witness checks each singleton and the combined selection,
  validates copies after clean shutdown, and sends no commands. This is not SDK,
  physical camera, BIT execution, calibration or hardware qualification.
- The three upstream operations already have complete consumer bindings. This
  is source revalidation only, with no semantic credit or qualification-tier
  change. Refreshed main Ada IR: 76/84 complete operations (7 partial, 1 missing),
  114/117 complete representations and 56/56 complete inherited exposures.

## Local qualification

Use a clean committed worktree with `MEL_BASE=origin/main MEL_POLICY_WORKERS=2
make plan-local-qualification`, then `make qualify-local` with the same
environment. The selected profile, strict integrated coverage, history-aware
delta and policy stages are reported by the planner. Run the C2 contract and
related lifecycle/communications tests in separate Release, Clang 19
ASan/UBSan (`detect_leaks=1`) and TSan build trees. The SDK-free standard-factory
Ada example is `ams_mel_ir_gige_c2_metadata_example.adb`; compile it using
`ada/tests/ams_mel_tests.gpr` and pass the companion's Release
`libgige_mel_provider.so.0` as its single argument. No provider downloads are
required for the ordinary build or test suite.

Local logs and exit-status markers are retained outside the worktree under
`/home/zboll/git/ams-irmel-ada-069-qa`. Initial compilation found a mock logger
argument type mismatch and a missing Ada operator visibility clause. The first
executed retained-detach test reached expected provider retention but failed the
process teardown check because the new case was not yet declared as an expected
retention scenario. The regression explicitly checks the retained provider
state and is listed with the existing shutdown observation cases. The first
Clang sanitizer compile also rejected a missing final newline in the C test.

Independent manual technical review is required.
