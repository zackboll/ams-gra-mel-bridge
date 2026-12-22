# IRMEL-ADA-060 — Attachment configuration and Track service advertisement

**Disposition: `UPSTREAM_CONTRACT_CLARIFICATION_REQUIRED`.** The existing
typed attachment paths are useful and should remain unchanged. The public
headers describe what the two advertisements mean, but not how a consumer
can safely make either promise. They also do not define a listener retirement
boundary. This assessment does not implement or qualify a new profile.

## Baseline and upstream evidence

Bridge `origin/main` at intake: `33885153f0a0cd7a96c173f892ec8dd3a8910845`,
tree `da2d4e8d846855ef912c2826b6335c1f40976d66` (merged #381). The audit uses
[054](irmel-ada-054-control-contract.md), the [055 gap audit](irmel-ada-055-completeness-audit.md),
the detach-outcome work for [StackedImage (056A)](irmel-ada-056-detach-outcomes.md),
[C2](irmel-ada-056b-c2-detach-outcomes.md), [Health](irmel-ada-056c-health-detach-outcomes.md),
[Instrumentation](irmel-ada-056d-instrumentation-detach-outcomes.md),
[Scheduling](irmel-ada-056e-scheduling-detach-outcomes.md), [Track](irmel-ada-056f-track-detach-outcomes.md)
and [Image](irmel-ada-056g-image-detach-outcomes.md), and the
[058 roll-up](irmel-ada-058-interface-rollup.md). The [inventory schema](reference/irmel-api-schema.md)
and [coverage methodology](coverage/methodology.md) govern the evidence.

Cloned the public [GitLab project](https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel)
and [GitHub mirror](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel)
independently. `git ls-remote --symref` found `main` as the only published
branch on both; tags agreed, including their peeled commits. `git rev-parse`
and `git diff --exit-code <pin> <ref> -- include` verified these objects and
unchanged include trees at each ref on both hosts:

| IR MEL ref | Commit | Tree |
| --- | --- | --- |
| `v2026.06.01` (vendor pin; published tag) | `8d9224519f12b44e0b28815755c56a32a28d24a0` | `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec` |
| `v2026.10.01` | `6358209fefd1c9cf680f26b6336f8432f4d7b5ad` | `7023e3bddf0e5e418d4bf4ffc699432c98271124` |
| `v2026.10.02` | `28972b14bf42e32f1a9f264c0989efa3c8bbb776` | `a99f7f6165b070511bdf754562d2467b6a2c9c4a` |
| `v2026.11.01` and `main` | `9b2c682dd526a42af1ad989eb6cc5a38d9f28b21` | `cb3e99402ae4f2ce84faeb0b781c2325039ffbc9` |

GitLab's paginated releases API returned the October and November release
objects; GitHub's releases API returned none (the tags are present). The
[latest release notes](https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/releases/v2026.11.01)
do not supplement the attachment contract. Common MEL stays pinned to
`f6908437d8fd2f7fb69896f9eb9cfd272d10c439` (tree
`f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`). Both Common remotes reported
`main` at `db098c0674e25917de228c942e2179c90bd7790f` (tree
`5e687eb5e3516743d25b7017031d71854e5e99f0`). `UCI_ID.h` and `Directional.h`
are unchanged there; `MFA_Component.h` only corrects unrelated comments.
No vendor pin changes.

The following IR blobs are identical at all the verified IR refs. Paths are
under `include/irmel/library/`; the line numbers apply to the pin and current
release alike.

| Source | Blob |
| --- | --- |
| `irmel-types/Config.h:28–112` | `2602f2b4c9e03f43519adf16691ad7ead250c66f` |
| `irmel-types/Control.h:46–52` | `3f0bb20294374e37d88ea636c089d92bfab1d7a8` |
| `irmel-types/ChannelType.h:12–30` | `c2ed3133a719050ee20b74e5a142c9a500af5ca4` |
| `irmel-types/ImageListener.h:20–42` | `9ad79ecf4b1779309bb390bf883ceb074ba2b897` |
| `stacked-image/StackedImageListener.h:20–52` | `04e06b2a1a4355a79b7b637cbd80ba21348222e6` |
| `track/TrackChannel.h:31–71` | `d7cbb9bf704dcbc2436f0f51cf490b1ad9ec0ae0` |
| `irmel-types/RequestSystemTrackData.h` | `103c613b22d7cedd99284ea931eb5abe517e798b` |
| `irmel-types/SystemTrackDataResponse.h` | `848fd799df611a5f7e79d8da6e83b3ed825b5b20` |
| `track/TrackDataUpdate.h` | `990fbadd4a7e9ed1af802bfc37e57d44e5f5bdcc` |

## Seven Config fields

Every current path constructs the seven-argument MEL `Config` before its
`Control::attachChannel(const Config&)` call. None relies on a provider to
populate a default-constructed `Config`. The defaults below are C++ stored
values, not a contract for selecting or allocating a provider resource.

| Field | Pinned construction default | Ada coverage and boundary |
| --- | --- | --- |
| Channel identity (`chanID`) | Zeroed 16-byte UUID; empty label | Fully represented in the supported UTF-8/NUL-free text domain across all paths. UUID bytes and label are copied separately; nothing generates or normalizes either. Empty, wildcard, auto-assignment and equality semantics at the provider are not specified. |
| Channel type (`channelType`) | `IRSTTrack` | All seven meaningful families selected by the typed constructors/Open, not by a free enum setter. `Reserved1` and `Reserved2` are explicitly reserved and are not bridge attachment targets; unknown values or a mismatched raw type are rejected, not remapped. |
| Platform identity (`platform`) | Zeroed 16-byte UUID; empty label | Fully represented in the same text domain, independently of channel identity. No substitution from Session or from the channel UUID. The declaration does not establish whether empty identifies anything. |
| Sensor location (`sensorLocation`) | Zero X/Y/Z and empty `ForeignKey` strings | Fully represented as three meter offsets and independent key/system-name strings in `Component_Location`; no coordinate inference, unit conversion, normalization or substitution. Text follows the same supported domain. Default zeros do not encode absence. |
| Image listener (`imgLstnr`) | Empty `shared_ptr<ImageListener>` | Restricted to bridge-owned ordinary/control-only Image and opt-in Stacked listeners, or no listener on the existing Stacked and non-image paths. These are typed alternatives, not a raw listener, arbitrary deleter or general pairing promise. |
| `supportsSystemTrackData` | `false` | Fixed false, including Track; true is not exposed. Its consumer commitment is only partly specified. |
| `supportsTrackDataUpdates` | `false` | Fixed false, including Track; true is not exposed. The referenced update name and operational conditions need clarification. |

The copy path uses `UCI_ID` and `Component_Location` in each row below.
`IR` denotes `AMS.MEL.IR`; other package names below are its children.

| Family / `ChannelType` | Public typed Ada entry | Native attach path and listener passed |
| --- | --- | --- |
| C2 / `CommandAndControl` | `C2.Create_Config`, `C2.Open` | `ir_c2.cpp`, `ams_mel_ir_c2_open`: null |
| Health / `HealthAndStatus` | `Health_Status.Create_Config`, `Health_Status.Open` | `ir_health.cpp`, `ams_mel_ir_health_open`: null |
| Instrumentation | `Instrumentation.Create_Config`, `Instrumentation.Open` | `ir_instrumentation.cpp`, `ams_mel_ir_instrumentation_open`: null |
| Scheduling | `Scheduling.Create_Config`, `Scheduling.Open` | `ir_scheduling.cpp`, `ams_mel_ir_scheduling_open`: null |
| Track / `IRSTTrack` | `Track.Create_Config`, `Track.Open` | `ir_track.cpp`, `ams_mel_ir_track_open`: null |
| StackedImage | `Stacked_Image.Create_Config`, `Open` or `Open_With_Listener` | `ir_stacked.cpp`, `open_stacked`: null for `Open`, bridge `StackListener` and bounded header queue for the opt-in |
| Image / `IRSTImage` | `IR.Create_Image_Config` + `Open_Image_Stream`, `Image.Open` with explicit acquisition/Float32 agreement, or `Create_Image_Control_Config` + `Open_Image_Control` | `ir_stream.cpp`, `open_image`: the same bridge `Listener` type for acquisition and control-only, with control-only behavior selected internally |

Requested and returned identity are separate. The bridge forwards the requested
IDs, then obtains returned capability data from the provider, not by echoing
the configuration. `Control.h` does not say whether to preserve the UUID and
label verbatim, allow provider assignment or treat some input as a selector.
The explicit Float32 agreement is a **bridge** exception: `open_image` checks
the returned capability's `getChanID()` against the requested ID, and pinned
Common `UCI_ID::operator==` compares both UUID and label. Other typed paths
do not generally impose this equality. `Control::init`'s empty aperture ID
default has no stated relationship to `Config` identities. The existing
typed compatibility gates still apply: for example Stacked checks the
advertised category and returned concrete interface, and acquisition Image
validates the selected layout. Successful Open publishes an Attached, not
an Enabled or Running, owner.

## Track service advertisement

**Solicited data.** `Config.h:110` says true means that the *sender*
(Skill/Service) can provide track data through `RequestSystemTrackData`.
`RequestSystemTrackData.h` describes the opposite leg: the MFA requests data
from the MFP. `TrackChannel.h:57–63` exposes an optional request callback;
`Success` means registered, `NotSupported` means unimplemented, and `Fail`
means already registered for that datatype/channel. The matching published
outbound value is `SystemTrackDataResponse`, with optional send on Track and
an independent optional send on C2 (`C2Channel.h:70–73`). C2 includes the
request header but has no registration overload for it. The Track callback
comment explicitly allows requests from MFAs that do not support tracking;
that does not tell us which **attachment family** owns the advertisement or
whether to respond via C2 instead of Track.

Both request and response expose separate unsigned 32-bit `commandID`,
`requestId` and `trackId`, plus their own time fields. They are correlation
candidates, not a specified echo rule, uniqueness scope, timeout, retry,
ordering or response cardinality. A send future returns `CommandStatus`;
completion of that send is not proof the request was fulfilled or the data
incorporated by the MFA. The response has separate range and Az/El validity
bits, but no published rule identifies an all-invalid response as a
no-track reply or says when silence, a negative response or a MEL error is
appropriate. The request type warns of possible tracking/pointing
quality consequences when a service does not match an MFA's support; it does
not specify refusal behavior.

**Unsolicited updates.** `Config.h:112` calls the path `SystemTrackDataUpdate`;
searching the entire published include tree finds that spelling only in the
comment. The declared `TrackDataUpdate` is described as unsolicited service
→ MFA data and has a `TrackChannel::send(TrackDataUpdate)` returning
`RequestFor<CommandStatus>` (`@RequiredIfTrackUpdate` for MFAs allowing
updates). This is the evident candidate, not a verified equivalence or a
guarantee that true requires only that send. No named update registration,
subscription or link to the solicited request callback is specified.

| Attachment family | `(false, false)` | `(true, false)` | `(false, true)` | `(true, true)` |
| --- | --- | --- | --- | --- |
| Track | D | S | U | S + U; coexistence unknown |
| C2 | D | X (response send only) | X | X |
| Image (both profiles) | D | X | X | X |
| StackedImage (both profiles) | D | X | X | X |
| Health | D | X | X | X |
| Instrumentation | D | X | X | X |
| Scheduling | D | X | X | X |

- **D (default):** stored upstream defaults and the existing bridge profile;
  no affirmative service promise. This is not a universal promise of attach
  success or evidence that a provider suppresses requests or rejects sends.
- **S (solicited candidate):** Track exposes the request callback and response
  send, but the obligations of this isolated true flag are not specified.
- **U (update candidate):** Track exposes the unsolicited send candidate;
  correct name, obligations and independent enablement remain unconfirmed.
- **X (unestablished applicability):** no published basis for passing true on
  that family. `Config` can store it; neither a Track-only rule nor cross-family
  acceptance, rejection, ignoring, or negotiation is documented. The bridge
  should reject all S/U/X true profiles locally, not label them upstream-invalid.

The two C++ booleans are structurally independent; runtime independence is
unproven. The headers do not say whether true requires a successful
registration, at which point requests can arrive (during attach, synchronous
with registration, before enable, as enable returns, or later), how long the
handler must remain live, or whether registrations survive disable/re-enable.
The published Track method has no unregister counterpart. There is no specified
attachment-time provider behavior when an advertised service cannot be used,
nor a rule for withdrawal, degraded operation or in-flight requests at detach.

**Ada readiness.** `Track.Metadata.Open` is a separate post-attach,
one-shot registration on an Attached/Enabled owner. It groups the optional
request callback with other metadata (including the Track report); it allows
`NotSupported` for the system request while leaving the metadata owner usable.
It queues copied request data with bounded delivery, can lose events under
pressure, and does not auto-respond or bind a response to the callback source.
`Track.System_Data.Submit` and `Track.Updates.Submit` require an Enabled
owner, carry caller-supplied values and observe command completion separately.
Closing a metadata owner is local, not an upstream unregister. These are
useful components, not evidence of successful mandatory registration, timely
replies, a drop/backpressure policy suitable for a service, or proven request
routing. The bridge preserves the existing registration across reversible
Disable/Enable without re-registering; that is not a published true-flag
obligation. The C2 submit path cannot substitute for that missing contract.

## Listener combinations and retirement

| Attachment | Ordinary listener | Stacked listener | Null listener |
| --- | --- | --- | --- |
| Image acquisition | Documented `onImage` acquisition path; bridge owns listener and uses registered buffers | Type-convertible, not a supported bridge pairing: the published Stacked base's ordinary `onImage` override is a no-op | Cannot deliver images; whether a provider accepts an Image attachment without acquisition is unspecified |
| Control-only Image | Existing bridge-managed listener, no pixel acquisition/pool; late or unexpected delivery follows existing cleanup | Not a bridge choice; no upstream pairing rule established | Not used by the bridge; do not infer equivalence or provider portability |
| StackedImage | Cannot implement `onImageStack` through ordinary-only listener; pairing not established | Published `onImageStack` path; opt-in bridge copies headers and returns buffers, not a general stacked pixel stream | Existing typed non-acquisition path subject to provider acceptance and capability checks, not a universal requirement |
| C2, Health, Instrumentation, Scheduling, Track | No published use established; not exposed | No published use established; not exposed | Existing bridge choice; consistent with no image listener being needed by those typed paths |

The listener headers describe callbacks through the listener supplied at
attachment and Service responsibility to signal that the registered memory
may be reused. They do not specify an attach/detach callback schedule.
`Channel.h` says to register buffers before enable or after disable; that is
not a callback ordering or quiescence guarantee. `Config` exposes a shared
listener, so a provider can take a shared reference; the contract does not
say whether it may retain that reference or a Config copy after detach (or
after returning null or throwing on attach), nor when any running or queued
callbacks must stop. `detachChannel` takes a shared channel by value and its
Return documents neither listener retirement nor Buffer return completion.

Keep the existing local obligations: initialize listener state before exposing
it to provider code, hold no bridge lifecycle lock across provider calls that
can reenter, and keep the weak/strong state relationships, in-flight tracking,
Buffer returns, deferred cleanup and retention of unresolved provider code.
In particular, control-only Image already retains state on null/throw from
attach when the provider could still have the listener; Stacked uses a weak
owner link in its listener. Neither implementation is a provider guarantee
for a new pairing. The 056A–G outcomes observe the exact Return independently
of owner disposition and cleanup: local closure, a returned `Success`, bridge
drain, and Session shutdown do not prove provider-wide callback quiescence or
allow shortening listener/DSO lifetimes. Keep pending claims, leases and
fail-closed retention under the same rules.

## Draft GitLab issue (not submitted)

The paginated GitLab issue and merge-request lists returned one issue and
three MRs. Reviewed [issue #1](https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/work_items/1)
and the descriptions of [!1](https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/merge_requests/1),
[!2](https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/merge_requests/2)
and [!3](https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/merge_requests/3).
The MRs are release synchronization and had no non-system notes. Issue #1 is
the independent optional temperature-error question and remains open. No
matching public attachment discussion was found in those project lists.

**Title:** Clarify attachment service advertisements and image listener lifetime

We are building consumer bindings for IR MEL and currently attach typed
channels without advertising Track services. We'd like to expose only the
configurations callers can actually support. We checked `Config.h` and the
related declarations on `v2026.11.01`; they match the headers in our pin.

Can the two Track flags be set independently, and which channel families
should set them? For `supportsSystemTrackData`, should the consumer register
`RequestSystemTrackData` on Track and answer on that same channel, or can the
C2 response overload be used? Which IDs must be echoed, when can requests
start arriving, and what response is expected if a requested track is not
available? Does `SystemTrackDataUpdate` in the second flag's comment mean
`TrackDataUpdate`, and does that flag require any callback or setup beyond
sending updates? It would help to know how attach, registration and enable
should behave if either side cannot provide the advertised service, and when
the handler must stop accepting requests or finish those already delivered.

Can an Image channel be used for control without a listener? Which of null,
ordinary and Stacked listeners are valid on Image, StackedImage and non-image
attachments? May the provider call or retain the listener during attach or
detach, including after a null/throwing attach or successful detach? Which
operation, if any, guarantees both that no callback can start and that
callbacks already running have finished? The answer determines when the
binding can release callback state and storage safely.

Finally, are zero UUIDs, empty labels/keys and default offsets ordinary
values, selectors or requests for provider defaults? Must the returned
channel capability preserve the requested UUID and label, or can it report
a provider-assigned identity? A short clarification in the public headers or
a supported consumer example would help us map these behaviors without
depending on any one provider implementation.

## Smallest additive implementation and future qualification

**Implementable without new upstream facts, if useful:** add a safe Ada,
value-only attachment options facade that delegates to the existing typed
constructors and Opens. Start with the two Stacked choices: a discriminated
value selecting the existing no-listener Open or the existing bridge-owned
header listener with its validated queue capacity. Keep family-specific
owners and ordinary/control-only Image options separate. Preserve all
constructors, defaults, queue/Buffer contracts and ID/location components.
Make unsupported modes unrepresentable, or reject them before any provider
attach. Do not offer any true flags as inert values or silently clear them.
This adds no new upstream behavior, requires no C export and earns no coverage
credit. It is a convenience option, not a prerequisite for the contract fix.

**First new semantic profile, conditional on clarification:** if updates are
confirmed to mean `TrackDataUpdate` and independently valid on Track, and the
provider's readiness and failure contract can be satisfied, consider that
single opt-in first. Keep solicited service out until there is a registration,
routing/correlation and readiness design that holds across attach/enable and
teardown. If evidence instead supports a different minimal profile, scope the
change to that profile; do not promote coverage while any required consumer
case remains unresolved.

Existing C records have no flag fields. A new input that changes the upstream
Config would need an additive versioned typed entry. For the update-only
slice, one Track-open variant accepting the frozen v1 Track config (or a new
record nesting it) plus a closed, validated profile discriminator is enough;
reuse the existing Track handle, close and request machinery. Keep existing
exports, layouts, defaults and symbol versions intact. Validate discriminants
and any required readiness before attach; do not publish a partly ready owner
or downgrade to false/false on provider failure. Surface the documented
failure and follow the established rollback/retention rules. If callbacks
must be installed before provider use, design that lifecycle first; a flag
parameter alone cannot make it safe. No pointers to provider objects,
arbitrary listeners/deleters, or new cross-language owner model. C11 coverage,
map/ABI checks and private Ada imports are required for a new export; coordinate
Rust sys and private Python ctypes plus ABI tests without implying new safe
Rust or public Python capabilities.

Future qualification inventory (not run here):

1. Cite authoritative allowed family/flag/listener combinations and exact
   lifecycle rules; test every newly supported combination and prove rejected
   cases make zero attach calls. Keep legacy false/false and typed listeners
   unchanged. Verify null, incompatible, throwing and failed-rollback cases.
2. Capture exact Config at the provider boundary in compiled C11 and public
   Ada: both UUIDs and labels, requested vs returned identity, exact offsets
   and both key strings. Exercise empty and nondefault values without
   assuming upstream assignment. Include family/capability mismatch.
3. For an advertised service, exercise registration refusal/duplicate/throw,
   synchronous and early delivery, readiness at enable, out-of-order and
   repeated identifiers, unavailable data, bounded queue pressure, and
   completion vs actual service response. Test updates alone and any later
   coexistence only under the clarified contract.
4. Exercise callback/Buffer cleanup around attach, disable, detach and close
   (including late/in-flight delivery, exceptions, retry, pending work and
   deferred cleanup). Demonstrate intended retention and no premature unload.
   Use deterministic mock regression and appropriate sanitizer runs for new
   code; require separate evidence for provider interoperability and any claim
   of physical retirement. Mock acceptance is not a contract authority.
5. Compare exported symbols/layouts and run C/Ada qualification, applicable
   cross-language ABI tests, strict coverage and exact-main delta. Record the
   new scoped implementation/facet evidence and qualification for independent
   review before promoting `Control::attachChannel` or `Config`.

## Coverage and qualification

The [source-only record](coverage/changes/ada/ir/irmel-ada-060.json) records
unchanged named attachment sources and the existing Ada lifecycle example. It
changes no decisions, exclusions or qualification. The integrated baseline
reports 76/84 complete Ada IR unique operations, 114/117 representations and
56/56 inherited exposures; `Control::attachChannel` and `Config` stay partial.
The potential future 77/84 and 115/117 are not results of this task. No
production, runtime-test, mock-provider, CMake, frozen inventory or vendor
changes. No new runtime or sanitizer campaign is needed for this assessment.

| Local command or check | Result |
| --- | --- |
| `make generate-mel-api-coverage`; read `build/coverage/ledger.json` | Baseline totals reproduced; named operation and representation are partial. |
| `make test-policy` (includes `make check-mel-api-coverage`) | Passed: 103 legacy-IR controls, 132 integrated-MEL controls, the strict integrated validator, and 357 policy/documentation tests. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed: exact base above, zero changed rows, no count, qualification, exclusion or limitation changes. Proposed ledger SHA-256 `af22123c117478dfb24f8dce49a073d9c7211878fafb4c81775314900a9e040b`. |
| `python3 -W error scripts/check_doc_source_integrity.py`; task-note link check | Passed: 827 vendor files, eight workflows, and all 13 local link targets. Seven upstream destinations were checked by remote/API evidence. |
| `make check-ada-format`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`; `python3 scripts/check_final_newlines.py`; `git diff --check` | Passed. GNATformat reports the existing imported C project warning (no C sources in that GPR project). |

Requested review: independent manual technical review of the upstream
citations, obligation matrix and proposed readiness gates; no approval is
implied by source hashes or by the coverage delta.
