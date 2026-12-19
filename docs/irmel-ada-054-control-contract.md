# IRMEL-ADA-054 — Control attachment and detachment contract

## Scope and pinned sources

This is an assessment of the consumer contract, not a lifecycle change. The
worktree was based on refreshed `origin/main` at
`86e630d6687c8a51bd28354e15cfe3ff36507c53` (tree
`bfd85942e085f16575088bc1b90c34f7ab63fc1e`), which already includes PR #350
(IRMEL-ADA-053). PR #341 (C2 metadata lifetime) and #351 (Track mock enum
validation) were open at intake. This task changes neither their branches nor
their native sources, test fixtures or QA scope.

Authority: the [frozen Git evidence and catalog](reference/irmel-api-schema.md),
not an implementation on a provider's default branch. IR MEL is pinned to
[`8d9224519f12b44e0b28815755c56a32a28d24a0`](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/tree/8d9224519f12b44e0b28815755c56a32a28d24a0)
(tree `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`); Common MEL to
[`f6908437d8fd2f7fb69896f9eb9cfd272d10c439`](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-common-mel/tree/f6908437d8fd2f7fb69896f9eb9cfd272d10c439)
(tree `f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`). The IR paths below are
relative to `include/irmel/library/`, the Common paths to `include/mel/library/`.

| Pinned source | Git blob | Contract read |
| --- | --- | --- |
| IR `irmel-types/Control.h:46–52` | `3f0bb20294374e37d88ea636c089d92bfab1d7a8` | Both methods are `@Required`. Attach takes `const Config&` and returns `shared_ptr<Channel>`; detach takes the shared owner by value and returns `Return`. |
| IR `irmel-types/Config.h:28–112` | `2602f2b4c9e03f43519adf16691ad7ead250c66f` | Default and seven-argument construction; copy/move operations; seven getter/setter pairs. |
| IR `irmel-types/ChannelType.h:19–30` | `c2ed3133a719050ee20b74e5a142c9a500af5ca4` | Seven named categories and two reserved values. |
| IR `irmel-types/CommonIR_MEL.h:398–413` | `0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3` | `Return : uint32_t`: `Success=0`, `BadPointer=1`, `Fail=2`, `NotSupported=3`, `NotImplemented=4`. Not a detach-specific error or ownership specification. |
| IR `irmel-types/Channel.h:42–63` | `621238ed2d3512ac92d13d0558587ef875f51414` | Register before enable or after disable; separate unregister, enable, disable and capability calls. |
| IR `irmel-types/ImageListener.h`, `stacked-image/StackedImageListener.h` | `9ad79ecf4b1779309bb390bf883ceb074ba2b897`, `04e06b2a1a4355a79b7b637cbd80ba21348222e6` | Listener supplied via Config; service storage and reuse responsibility. Stacked `onImageStack` is separate from ordinary `onImage` (the Stacked override is a no-op). |
| Common `UCI_ID.h`, `Directional.h` | `df08fafc7d3f8c8152ea6bb22d8473bee1e8523f`, `db9f29b7f079502e19b278c58e846dd0f73e87c0` | Complete UUID/label, `ForeignKey` and `ComponentLocation` values. |

## Config field and alternative mapping

There is no additional tagged configuration payload, option bag, provider
default selector or failure code in `Config.h`. Its alternatives are the
category enum, the null/non-null shared listener, and the two independent
booleans below. Construction of a safe Ada config does not contact the
provider. At Open the facade constructs the full-argument C++ Config, not a
default Config that the provider or the bridge later fills in.

| Pinned field (also the corresponding setter) | Pinned construction default | Safe Ada input and mapping | Qualification / limit |
| --- | --- | --- | --- |
| `getChanID` / `setChanID` | Zero UUID (16 bytes), empty label | **Fully represented on the supported text domain:** `IR.UCI_ID` / `Create_UCI_ID`; both UUID and label copied to `channel_id` and then MEL `UCI_ID`. | No UUID generation or identifier normalization. Requested identity is not a guarantee that the returned capability reports the same identity; Float32 is a separate checked agreement. |
| `getChannelType` / `setChannelType` | `IRSTTrack` | **Narrower typed selection:** the chosen Ada Open fixes the C `channel_type` and the upstream value; no generic category setter. | `IRSTTrack=0`, `IRSTImage=1`, `CommandAndControl=2`, `Scheduling=3`, `HealthAndStatus=4`, `Instrumentation=5`, `StackedImage=6` all have typed paths. `Reserved1=7` and `Reserved2=8` can be represented in capability data, but are deliberately not attachment targets. No semantics are assigned to reserved or unknown values. |
| `getPlatform` / `setPlatform` | Zero UUID, empty label | **Fully represented on the supported text domain:** independent `Platform_ID` in every config, copied to `platform_id` with all UUID bytes and label. | Not derived from the session, channel ID or location key. |
| `getSensorLocation` / `setSensorLocation` | Three zero doubles; empty key and system name | **Fully represented on the supported value domain:** `Create_Component_Location` carries X/Y/Z (`Long_Float` to C `double`, in metres in the bridge) and both independent `ForeignKey` texts. No coordinate or unit conversion. | `Directional.h` itself leaves offset direction to resolve. No frame, calibration, location resolution, or physical interpretation is qualified. |
| `getImgLstnr` / `setImgLstnr` | Empty shared pointer | **Narrower selection / bridge fixed:** null for non-image families and Stacked `Open`; bridge-owned `ImageListener` for every Image profile including control-only; bridge-owned Stacked listener for `Open_With_Listener`. | No arbitrary C++/Ada listener, null-listener Image Open, listener replacement, caller-chosen deleter or arbitrary listener/category pairing. The existence of the setter says nothing about which combinations a provider accepts or when it retires the listener. |
| `getSupportsSystemTrackData` / `setSupportsSystemTrackData` | `false` | **Fixed** `false` on every path. The pin describes `true` as advertising that the sender can provide track data via `RequestSystemTrackData` and `SystemTrackDataResponse`. | `true` unsupported. Typed request/response calls do not in themselves establish the advertised service obligation. |
| `getSupportsTrackDataUpdates` / `setSupportsTrackDataUpdates` | `false` | **Fixed** `false` independently on every path. The pin describes `true` as the sender being able to provide `SystemTrackDataUpdate`. | `true` unsupported. Of `(false,false)`, `(false,true)`, `(true,false)`, `(true,true)` only the first is sent; the latter three have no inferred valid channel combinations, timing or delivery behavior. |

Ada config values own the supplied data; their private C string views and the
temporary native Config are for the synchronous attachment call. Label/key/
system-name text is bounded by the bridge's UTF-8/no-NUL policy, not arbitrary
`std::string` bytes. There is no obligation to replicate the C++ object layout,
copy/move mechanics or setters one for one: supported data can be selected by
constructing a different typed value. There is no provider default negotiation
or readback of an effective Config in these declarations. The constructor
defaults above do not establish what empty IDs, zero offsets, a null listener
or false flags mean to a provider. Ada's Image buffer count, byte capacity,
queue capacity, acquisition agreements and Stacked header queue depth are
bridge-side choices, not fields of the upstream Config.

## Attachment paths

Ada names are under `AMS.MEL.IR` and C names below omit `ams_mel_ir_`. Private
imports stay in `AMS.MEL.C`; native state is in the corresponding `native/src`
translation unit. The C facade takes a family-specific `ams_mel_ir_*_config_v1`
record defined in [`abi.h`](../native/include/ams_mel/abi.h); explicit Image
acquisition additionally takes `ams_mel_ir_acquisition_v1`. “Capability” here
means bridge validation or sampling of published data, not evidence that
hardware will perform the requested action.

| Family/profile | Ada config and Open | Native entry / implementation | Attach listener | Additional Open gate before owner publication |
| --- | --- | --- | --- | --- |
| C2 | `C2.Control_Config` / `Create_Config`, `Open` | `c2_open` / `ir_c2.cpp` | Null | Control advertises C2 before attach; returned concrete C2 and capability category. |
| Scheduling | `Scheduling.Scheduling_Config` / `Create_Config`, `Open` | `scheduling_open` / `ir_scheduling.cpp` | Null | Control advertises Scheduling before attach; returned concrete Scheduling and capability category. |
| Health and Status | `Health_Status.Health_Config` / `Create_Config`, `Open` | `health_open` / `ir_health.cpp` | Null | Returned concrete HealthStatus and HealthAndStatus capability (`inspect_health`). No pre-attach category discovery gate. |
| Instrumentation | `Instrumentation.Instrumentation_Config` / `Create_Config`, `Open` | `instrumentation_open` / `ir_instrumentation.cpp` | Null | Returned concrete Instrumentation and capability category. No pre-attach category discovery gate. |
| Track | `Track.Track_Config` / `Create_Config`, `Open` | `track_open` / `ir_track.cpp` | Null | Returned concrete Track and IRSTTrack capability; reads metadata advertisement. No pre-attach category discovery gate. |
| Image control-only | `Image_Control_Config` / `Create_Image_Control_Config`, `Open_Image_Control` | `image_control_open` → `open_image` / `ir_stream.cpp` | Bridge `Listener` | Concrete Image, queried capability/metadata; no acquisition dimension/pixel gate, no internal pool. Not a null-listener Open. |
| Image acquisition, Mono8 | `Image_Config` / `Create_Image_Config`, `Open_Image_Stream` | `stream_open` → `open_image` / `ir_stream.cpp` | Bridge `Listener` | Buffer factory; concrete Image, supported Mono capability, dimensions and size. Internal buffers are a bridge resource used on Start, not attachment input to MEL. |
| Image acquisition, unpacked integers and Float32 | `Image_Config`, `Image.Open` with explicit acquisition or Float32 agreement | `stream_open_v2` → same `open_image` | Bridge `Listener` | Same typed acquisition checks with the selected layout. Float32 also checks the agreed identity; the binary32 encoding and byte order are external facts, not inferred from the capability. |
| StackedImage without listener | `Stacked_Image.Stacked_Config` / `Create_Config`, `Open` | `stacked_open` → `open_stacked` / `ir_stacked.cpp` | Null | Control advertises Stacked before attach; returned concrete StackedImage and Stacked capability. |
| StackedImage with header listener | Same config, `Stacked_Image.Open_With_Listener` | `stacked_open_listener` → `open_stacked` | Bridge `StackListener` | Same checks plus bounded header inbox and attachment checkout safety check. Register an application Buffer before listener Enable. Not a Stacked pixel-acquisition path. |

After bridge validation, the route attempts one attachment, not a discovery or
retry loop. On verified success it keeps the original base shared owner and
the compatible typed projection, plus Session, Control and provider residency.
It publishes a limited Ada owner, Attached and not enabled. A weak common view
does not own the attachment; closing it is not Detach. Serialize lifecycle
calls on a shared owner and attachment against parent Close as in
[IRMEL-ADA-051](irmel-ada-051-channel-lifecycle.md).

Null returns, provider exceptions, incompatible channels or local preparation
failures do not publish an Ada owner; Ada reports a failed Open (normally
`Provider_Error` on native failure). Where a returned object is incompatible,
the bridge normally tries to detach the same shared owner; if ownership is not
established it keeps the graph rather than publishing it or assuming it can
unload. Exception and allocation rollback are not uniform: for example,
Health and Instrumentation can retain a returned graph on exception, and
control-only Image retains listener state even on null/throw from attach.
That last precaution is not a generic listener retirement contract for other
profiles. Null/throw has no provider Return and cannot establish that the
provider took no action. Later capability data are not a receipt for Config.

## Detachment and public Close

In each case Detach uses the **original** Control and base shared owner, not a
new lookup by UUID or a weak view. Native cleanup code compares the call result
to `Success` and catches provider exceptions; it does not save the individual
value for Ada. On the Ada side `Close` is a procedure that may raise
`Provider_Error`; `Is_Open` on a typed owner checks handle presence, not whether
the channel still admits operations or whether the MFA has detached it.

| Family/profile | Ada Close / C Close | Admission and deferred path | Immediate and retained outcomes |
| --- | --- | --- | --- |
| C2 | `C2.Close` / `c2_close` | Outstanding application registration blocks Close. Otherwise logical Close ends admission; admitted C2/common work can defer `cleanup` to the final claim. | Cleanup handles Disable if owed and detach independently. Direct refusal/throw keeps the logically closed owner for explicit Close retry; deferred failure can orphan and retain the graph. Successful detach can still report Disable failure. |
| Health and Status | `Health_Status.Close` / `health_close` | Registration guard; closes admission, stops/deactivates the relevant metadata, and may defer `cleanup` to admitted work. | Same immediate retry vs deferred retention distinction. Cleanup and callback/receiver state, not the exact Return, drive reporting. |
| Instrumentation | `Instrumentation.Close` / `instrumentation_close` | Registration/operation guard; deactivates metadata and hands cleanup to admitted work if necessary. | `cleanup` preserves sticky Disable failure and distinguishes an unproven detach by keeping the channel; immediate Close can retry, deferred failure can retain without an owner. |
| Scheduling | `Scheduling.Close` / `scheduling_close` | Registration/reconciliation guard; ends new admissions, stops metadata receivers and can defer cleanup behind admitted work. | `cleanup` can retain on unproven detach; explicit retry only if the handle survived. Sticky Disable failure can affect overall Close regardless of detach. |
| Track | `Track.Close` / `track_close` | Registration/operation guard; stops admission and coordinates in-flight metadata with teardown. Admitted work can defer cleanup. | `cleanup` separates Disable from finding a detached channel internally. Direct retry and orphan retention as above; sticky Disable failure can survive retry. |
| Image control-only | `IR.Close` / `stream_close` | Uses Stop and queue/release reconciliation; outstanding application registration can block Close. Requests, checkout/release obligations and transition state affect when or whether `image_stream_cleanup` can run. | Ordinary unproven detach with owner still present can be retried. Close can consume a handle by handing off cleanup, or consume it and fail on uncertain return/retention. A successful detach can still leave failed cleanup, including late Buffer hazards. |
| Image acquisition (all formats) | Same `IR.Close` / `stream_close` | Same teardown engine, including internal pool, queued frame disposal and live frame leases; defers until its cleanup conditions are met. | Image may also adopt a prior or concurrent cleanup result. Failed Start/Disable, failed release/disposal, or unsafe ownership can affect Close independently of detach. |
| StackedImage without listener | `Stacked_Image.Close` / `stacked_close` | Registration/reconciliation guard; logical Close stops admission; last admitted common request can run deferred `cleanup`. | Immediate refusal/throw preserves the owner for retry; deferred failure retains; successful detach can consume the owner but report failed Disable. |
| StackedImage with header listener | Same `Stacked_Image.Close` / `stacked_close` | Also requires the listener's Buffer obligations to be reconciled. Unregister application Buffers while disabled; Close itself is not unregister or a checkout return. | Same detach path; uncertain Buffer ownership may prevent a detach attempt. No assurance about physical listener quiescence. |

Image `Stop` (`stream_stop`) can itself run physical teardown without consuming
the Ada owner. A later Close can adopt that cleanup result without a new
provider call, or retry cleanup if it still owns the attached channel. This
is different from reversible `Channel.Disable`.

**Consequences observable at the public boundary:**

- A local guard can reject with no detach call and a still-owned handle.
  A retryable immediate detach failure can also leave a handle present, but
  with admission already closed. A second Close on a consumed owner is a
  no-op, not replay of a previous result.
- Immediate cleanup can complete with no error, or fail independently of
  detach. In particular, a failed Disable does not imply a failed detach;
  the Stacked foundation fixture proves a successful detach with a failing
  Close. For a call that reaches detach, every nonzero `Return` (including
  unknown values) and a throw are collapsed to “not proven detached”. Some
  diagnostics indicate this stage; none exposes the actual per-attempt value.
- Deferred Close may return normally before detach is entered. Final-child
  processing may report aggregate cleanup failure (for example via an
  existing completion or frame cleanup result), not a detachable receipt
  indexed by channel or attempt. Deferred work is not guaranteed to finish.
  Retention is a safety fallback, not a completed detach or cancellation.
- Finalization calls the same native Close with no diagnostic storage, discards
  the status, and is non-raising. It may run cleanup, hand it off, or leave
  ownership conservatively retained with no usable Ada retry handle. It
  is not a second independent outcome channel.
- `AMS.MEL.Close(Session)` / `ams_mel_session_close` drops the public parent
  handle; it does not enumerate/detach children. They can retain the native
  Session, Control and provider. Process-level `AMS.MEL.Shutdown` /
  `ams_mel_shutdown` closes new provider admission and waits for loader and
  worker retirement; it can time out on outstanding or retained state. It
  supplies no individual detach receipt, does not cancel admitted work, and
  does not promise that a provider has stopped physical activity.

**Conclusion:** no existing safe Ada entry point independently reports the
provider's individual `Control::detachChannel` Return, immediately or later.
An exception, diagnostic, finalization, loader retirement or a null handle
cannot substitute for that observation.

## Future additive contract (proposal only)

Use the separation of provider Return, local disposition and cleanup from
[IRMEL-ADA-053](irmel-ada-053-buffer-release-outcomes.md), not its release
semantics or snapshot-only API. An Image Buffer release and channel detach are
separate calls, even when final-child processing invokes both.

- Add an opt-in typed Close overload per owner, with an immediate
  `Close_Disposition` (owner absent, local rejection with owner unchanged,
  owner retained and admission closed, or owner consumed) and a separate
  `Detach_Observation`. Do not change legacy Close, Stop, or finalization.
- The detach observation should discriminate `Not_Attempted` (with reason,
  e.g. no owner, guard, or earlier cleanup already detached), `Pending`,
  `Returned` (exact unsigned 32-bit value, including zero and unknown values),
  `Provider_Exception`, and `Uncertain` (no reliable result, with conservative
  ownership disposition). A presence check must not use a numeric sentinel.
  Separately record cleanup as not observed, pending, succeeded, failed or
  retained, with Disable/other cleanup failure distinguishable from detach.
  `Returned(0)` does not certify quiescence, destruction, unload or shutdown.
- If Close hands off cleanup, return a limited observation ticket backed by
  the existing teardown claim, with nonblocking `Poll` and bounded `Wait`.
  Observe one identified attempt, caching its eventual detach result and
  separate cleanup disposition even after owner or Session Close. Include a
  pending cleanup state if the detach call has returned but cleanup has not
  completed. Timeout leaves the observation pending and never cancels. Dropping
  the ticket stops observation only, must not hold up teardown/unload, and
  must not release retained provider objects. Retrying via a surviving owner
  is a new observation; it must never overwrite an earlier attempt. No
  automatic retries. If safe tracking cannot be arranged, reject before
  changing the owner or return an explicit unobservable/uncertain state; never
  fabricate a Return from an aggregate status or a prior Stop.
- A future additive C11 extension would use versioned fixed value records and
  opaque observation handles. Snapshot/status outputs distinguish local
  observation failure from a delivered provider outcome. No `shared_ptr`,
  C++ enum layout, generic Control/channel pairing or provider exception crosses
  the C boundary. Before implementation, define the capture/retirement points
  under the existing cleanup claim, including Image Stop and final-child races,
  and reconcile the separate native QA work. Then qualify known and unknown
  values, throw vs no attempt, successful detach with failed cleanup, repeated
  observation, retention, retry, local rejection, deferral, timeout and ticket
  drop in compiled C and public Ada. No such API is implemented in this task.

## Outstanding requirements and upstream questions

1. **Track flags:** which families/directions allow each true flag, are the
   combinations independent in practice, what commands and responses become
   mandatory, and what are the registration, ordering, correlation, delivery
   and failure responsibilities? Do not add a pass-through boolean before
   establishing what enabling it commits the consumer to do.
2. **Listener ownership:** which categories accept no listener, ordinary Image
   listeners, or Stacked listeners? May attach copy or retain the Config or
   listener, invoke it synchronously or after null/throw/detach, or keep buffer
   references after returning? Establish lifetime, reentry, delivery and Buffer
   return rules before adding another typed listener profile. Do not infer a
   foreign listener/deleter contract or add physical acquisition here.
3. **Identity and defaults:** clarify the interpretation of empty/default IDs,
   default location, frame/direction and required units, duplicate attach or
   identity substitution, and whether any provider-selected effective values
   are discoverable. No undocumented alternative is translated into a default.
4. **Detach ownership:** clarify allowed preconditions and concurrency,
   attachment side effects after null/throw, detach side effects per non-success
   or throw, retry/idempotence, and whether/when callback, channel, listener and
   Buffer references retire. None of this prevents a bridge from observing the
   exact returned bits once its ownership/QA boundary is settled; it does
   prevent treating that observation as a general physical-state guarantee.

## Evidence and coverage decision

Reuse the [051 lifecycle matrix](irmel-ada-051-channel-lifecycle.md):
[compiled C11](../native/tests/test_ir_channel_lifecycle.c) and the mock's
`lifecycle051:` branch verify complete configuration at the provider, listener
choice and false flags, exact attached object **and** shared control block at
detach, parent-first lifetime, stale/weak view behavior and the Stacked listener
registration guard. Existing per-family fixtures cover incompatible Open and
request/lease-owned teardown on their supported paths, including the
`public_channel_c2_pending`, `common_health_deferred-detach-fail`,
`channel_disable_instrumentation_deferred-detach`,
`channel_disable_track_deferred-detach`, `ir_stacked_foundation_deferred-detach-fail`
and `comms_metadata_scheduling_scheduling-deferred-detach` C cases, plus Image
last-lease cleanup in [`test_ir_stream.c`](../native/tests/test_ir_stream.c).
Stacked and Scheduling already have scope-exit tests in the Ada smoke suite.
The [Stacked foundation cases](../native/tests/test_ir_stacked_foundation.c) for
`enabled-detach-fail`, `detach-throw`, and `disable-fail` provide independent
provider-call, lifetime and owner-disposition evidence. The added assertions in
the [compiled public-only Ada example](../ada/tests/src/ams_mel_ir_channel_lifecycle_example.adb)
reuse those three fixtures after dropping the public Session. They confirm
that refusal and throw have the same public exception/diagnostic and leave a
retry handle, while a failed Disable can raise and consume the owner. Exact
diagnostic assertions characterize current behavior, not a parsing API. No
new mock behavior, native test, public declarations or ABI are needed.

The integrated ledger on refreshed main reports **76/84 complete (90.48%),
7 partial, 1 missing**, and **114/117 complete representations** (3 partial).
Independent decisions:

| Ada IR identity | Decision | Reason |
| --- | --- | --- |
| `Control::attachChannel(const Config&)` | `partial` → `partial` | All seven typed families do not represent meaningful true flags, the generic listener choice or unspecified combinations. |
| `Control::detachChannel(std::shared_ptr<Channel>)` | `partial` → `partial` | Exact owner is passed, but the individual and deferred Return is not independently observable. |
| `Config` | `partial` → `partial` | IDs and location survive in supported typed profiles, not the full listener/flag domain. |

Qualification remains `mock_profile`. The [task record](coverage/changes/ada/ir/irmel-ada-054.json)
revalidates the existing example's source unit, explicitly succeeding 051;
no classification, limit, qualification, denominator, or exclusion changes.
No additional credit for Buffer release, Image acquisition or StackedImage
listener operations. No real provider, physical hardware, or full repository
TSan claim. Independent technical review requested at delivery.

## Local qualification ledger

Logs are kept outside the repository in `/tmp/irmel-ada-054-qa`. Python and
Rust used an immutable copy of the compiled test facade and mock providers,
not the tree rebuilt by the Ada and Alire commands. No known-failure exceptions
or sanitizer suppressions were used.

| Gate | Result |
| --- | --- |
| `make test-native` | Passed: 1,476/1,476, including the C11 tests. |
| `ctest --test-dir native/build-tests --output-on-failure -R '^(ir_channel_lifecycle_\|ir_stacked_foundation_(enabled-detach-fail\|detach-throw\|disable-fail)$)'` | Passed: 60/60 (57 existing lifecycle matrix cases and the three paired Stacked foundation fixtures). |
| Build-tree isolation and production shutdown (the isolation stage of `make check`) | Passed: distinct production and test trees, 1,476/1,476 tests after production rebuild, and 22/22 shutdown cases against a test-disabled facade. |
| `make test-ada` (first attempt); direct compiled Ada runs | Build passed. The first smoke run stopped in the existing C2 calibration configuration section with `AMS.MEL.RESOURCE_EXHAUSTED: async request limit reached`, before reaching the example. The public-only example passed against both the test and production facades with the synthetic provider, and four direct smoke reruns against the immutable test fixture set passed. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Both passed with GNAT 16.1.0 and GPRbuild 26.0.1. The Alire test run executes the smoke suite, not the standalone example. |
| `make native`; `nm -D --defined-only`, `readelf -d`, `readelf -V` on the production library | Built successfully; all 387 `AMS_MEL_0.1` exports match the version script exactly, SONAME `libams_mel_c.so.0`. Native headers, native implementation and public Ada declarations match integrated main. |
| `python3 -W error -m unittest discover -s python/tests -v`; `python3 -W error -m compileall -q python/ams_mel` | Passed on the first run: 1,451 tests, no exceptions or skips applied to prior failures; package compilation passed. |
| `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace` | Passed: 1,177 tests, 19 ignored, zero failures. |
| `make format-ada`; `make check-ada-format`; `make check-ada-docs-changed` | Passed. GNATformat/GPR reported the existing imported C project has no C sources; no public Ada declarations changed. |
| `python3 scripts/check_doc_source_integrity.py` | Passed: 827 vendor files and eight workflows checked. Relative evidence links resolve. |
| `make test-policy`; `make check-mel-api-coverage` | Both passed, including documentation policy/security, ABI evidence and integrated coverage controls. No public documentation extraction inputs changed. |
| `make generate-mel-api-coverage` (baseline); `MEL_BASE=origin/main make check-mel-api-coverage-delta` (candidate) | Passed. No changed declarations, denominator/exclusion changes, regressions, promotions, qualification changes or limitation changes. Integrated ledger SHA-256: `ee529afb8172467e62dd7a6fbe7c81d708e1122590d3213207be2d948fc022e3`. |
| Focused sanitizer qualification | Not applicable to this delta: no native behavior, test translation unit, or mock changes. Prior sanitizer evidence is scoped to the profiles tested by 051 and 053. |

The first standalone final-newline check found that the two new evidence files
lacked terminal newlines. Both were fixed and the check passed. A shell wait
used to read in-progress logs timed out without interrupting the tests.

The first Ada failure is preserved separately from reruns. The existing
calibration test submits again with a one-request quota immediately after
`Wait` and observer Close; the worker publishes the result before it drops
its admission permit, so result visibility alone does not establish that the
quota is free. This is consistent with the diagnostic, not proof of the exact
schedule in the failed run. The smoke executable, calibration test and
production code are unchanged from main; the new assertions run in a separate
executable. No tests were suppressed and no calibration behavior was changed.
