# IRMEL-ADA-061 — Image and StackedImage storage contract closure

**Recommendation:** expose a copied storage description for an already admitted
ordinary host `Frame_Lease`, starting with Mono8 qualification. It answers where
the checked-out image starts and ends inside its registered allocation without
exposing a pointer, granting a new read, or changing who returns the Buffer.
Do not add a new pixel encoding or stack pixel access in that slice.

## Baseline and revisions

The isolated bridge worktree was fast-forwarded to refreshed `origin/main`
`98e4b2326561f001657953dee0c768e6dd74de9a`, tree
`ea7e4f22a295b8c284a220d38c7c7f26e520fa1e` (includes PR #385).
The integrated ledger gives Ada IR **76/84 operations** complete (7 partial,
1 missing), **114/117 representations**, and **56/56 inherited exposures**.
This assessment does not change any status, limit, denominator, exclusion or
qualification class. NUC temperature error and generic attachment/advertisement
are separate dependencies, not storage candidates.

| Source | Pinned or examined commit | Tree |
| --- | --- | --- |
| IR MEL, bridge and provider pin | `8d9224519f12b44e0b28815755c56a32a28d24a0` | `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec` |
| [IR MEL, authoritative GitLab `main`][ir] | `9b2c682dd526a42af1ad989eb6cc5a38d9f28b21` | `cb3e99402ae4f2ce84faeb0b781c2325039ffbc9` |
| Common MEL, bridge pin | `f6908437d8fd2f7fb69896f9eb9cfd272d10c439` | `f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f` |
| [Common MEL, authoritative GitLab `main`][common] (supporting ID/value types) | `db098c0674e25917de228c942e2179c90bd7790f` | `5e687eb5e3516743d25b7017031d71854e5e99f0` |
| [GigE provider, published `main`][provider] | `f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde` | `6e44b507786aae8000b0becd163fa1c5378f4e5b` |

GitLab and GitHub mirror default-branch tips matched for IR and Common.
The entire IR `include/` tree is byte-identical between pin and current
(`08d90f5bdccb7fbc78469cf16b8f9785ecf1bdfc`); no newer storage declaration
changes the result. Common `include/` did change, but supplies no IR storage
descriptor. The bridge's [frozen declaration evidence](reference/irmel-upstream-api.json)
and the provider's [upstream lock][provider-lock] remain unchanged. Provider
inspection was read-only against the published Git object, not local branch files.

Review lineage: [048](irmel-ada-048-higher-depth-monochrome.md) and
[049](irmel-ada-049-float32.md) define the admitted byte layouts;
[050](irmel-ada-050-stacked-image-listener.md) and
[050 R1](irmel-ada-050-r1-qualification-closure.md) define owned stack headers;
[052](irmel-ada-052-buffer-address-observation.md) defines standalone address
observation; [053](irmel-ada-053-buffer-release-outcomes.md) defines explicit
lease close results; [055](irmel-ada-055-completeness-audit.md) and its
[inventory](irmel-ada-055-remaining-gaps.json) list the remaining gaps;
[057A](irmel-ada-057a-automatic-image-release.md) and
[057B](irmel-ada-057b-automatic-stacked-release.md) add bounded automatic
observations; [060](irmel-ada-060-attachment-configuration-contract.md)
owns the separate attachment/listener-retirement questions.

## What IR MEL promises, and what it does not

| Area | Explicit in the pin and current declarations | Not established by those declarations |
| --- | --- | --- |
| Starts and capacity | [`Buffer`][buffer] takes a start, a byte size and signed context at `init`; the two `void*` getters name the start of the Buffer and the start of the image **in** that Buffer, separately. `getSize()` is signed and reports Buffer bytes, not image bytes. | Equality of starts, a fixed displacement, exact mapping to the original allocation, initialized/readable bytes, null/error conventions for delivered starts, and alignment for typed loads. A return value numerically inside an allocation is not a provenance proof. |
| Layout and extents | [`FrameHeader`][frame] describes raster/row-major storage and says `bitsPerPixel × columns` must be divisible by eight (byte-aligned rows). It carries actual dimensions, pixel width, format, bands and band index, frame/subframe identifiers, and sensor-coordinate offsets. [`ChannelCapability`][cap] carries dimensions, dynamic-range bit depth (e.g. 12-bit ADC), byte row pitch, image/buffer size fields, format and a band map. | The header has no per-delivery byte pitch or readable extent; the size getters do not define those bounds or invariance across subframes, ROI, generations or formats. Raster order does not mean tight rows, and sensor offsets are not byte offsets. No rule for row/final padding, prefix/trailers or packed samples. |
| Encoding and address space | [`CommonIR_MEL`][enums] lists `Mono`, `RGB`, `Bayer` and Buffer flags `Host`, `GPU`, `RDMA`; [`BandInfo`][band] describes spectral band and wavelength bounds, not storage. Band index keys the capability band map. | No signedness, scalar encoding, significant-bit placement, byte order, component/plane layout, exclusive flag semantics, mapping/synchronization rules, or CPU read right for GPU/RDMA. `Mono` plus 32 bits cannot distinguish integer from binary32. |
| Ordinary delivery and return | [`ImageListener::onImage`][image] takes a `const Channel&`, a `const FrameHeader&` and a `shared_ptr<Buffer>` by value. Its note says the service supplies memory, registers with the associated [Channel][channel] and signals completion for reuse. `Buffer::release()` is required after an image-produced checkout to allow reuse; it returns a separate `Return` (uint32 backing, known codes 0–4). | No header/reference lifetime beyond the call, general guarantee that a retained wrapper pins the readable payload after callback/disable/detach, specified release executor or thread affinity, or hand-back/retry meaning after refusal or throw. Wrapper destruction, callback completion and channel shutdown are not release receipts. No assumption of cross-epoch callback retirement. |
| Stack delivery | [`StackFrameHeader`][stack-header] describes stack depth as number of constituent frames; width/height are frame dimensions, bit depth is stored bits per field (multiple of eight), pixel depth is logical camera bits, and the mask describes dead-pixel information. [`onImageStack`][stack-listener] takes one Buffer and separately returns a listener `Return`, default `NotSupported`. | No normative packed-size units (the comment's product computes **bits**), frame offsets/ordering/pitch, padding, encoding/order, or rule making every constituent frame readable as a checked span. One shared wrapper is not proof of complete stack lifetime or permission to transfer/retain it. The distinct inherited ordinary override is `void` and just returns, despite its `NotSupported` comment; it does not release or forward anything. |

The bridge treats the callback references as call-scoped, owns copies of the
needed headers, and retains an exact checkout only on an admitted path. These
are bridge safeguards, not a proof of general provider quiescence. An idle
standalone `Host_Buffer` is not a checkout, even when later registered.

## Compatibility with the published GigE provider

The provider checks the source descriptor against the selected route and copies
validated logical rows into a separate consumer-registered slot before calling
MEL. Native source pitches may include padding; the published MEL destination
does not. Only the checked `height × row_bytes` image prefix is part of the
ordinary product; capacity after it is not image data. See the provider
[representation contract][pixels], [consumer instructions][consumer],
and [row copy and publication implementation][delivery].

| Profile or property | Established GigE contract | Current Ada path and boundary |
| --- | --- | --- |
| Host Mono8 | One unsigned octet per pixel, one band, tight `width`-byte rows, no byte-order choice. SDK-free default; separately documented native cases are backend-specific. | Legacy `AMS.MEL.IR.Open_Image_Stream`, owned receive and borrowed `Frame_Lease` already match at the storage-contract level. No new layout is needed. |
| Unpacked higher-depth mono | Published Mono12 only in this sub-width class: unsigned 12 significant bits in a 16-bit little-endian LSB-aligned word (high nibble zero per profile; shared MEL copy does not validate each sample). Frame bpp 16, capability depth 12, pitch `2 × width`. See [Mono12 profile][mono12]. | Matches 048's Mono12 LE/LSB agreement. Ada also accepts agreed Mono10/14-in-16, BE and MSB-aligned sub-width profiles; the reviewed provider does not publish those. Packed Mono12p/Mono12Packed do not match. |
| Mono16 | Unsigned 16/16 LE, full-width, pitch `2 × width`; no unused bits to mask. | Matches explicit Mono16 LE/full-width. Ada's BE option is not a GigE claim. Do not treat Mono12 as Mono16 just because the byte count matches. |
| Explicit binary32 | One IEEE 754 binary32 LE scalar, tight `4 × width` rows, 32 reported capability and storage bits, no integer significant bits/alignment. One exact provider agreement per Float32 product (legacy product ID 0); missing/wrong/duplicate agreements fail initialization before discovery. Factory deployment schema 3 uses `ieee754_binary32_le`. No encoded-float inference or camera reconfiguration. | Matches 049 when the consumer is independently provisioned for the same session, advertised UUID **and** label, and LE, with capability checks. Ada `Full_Width` is the bridge's whole-container tag, not an integer alignment claim. Exact bits use `Float32_Bits`; the BE mock case is not supported by this GigE agreement. |
| Registered host storage | Same-manager `HostBuffer`, exactly the Host flag, stable nonoverlapping consumer allocations, sufficient capacity, disabled registration; unregistration refuses if held or enabled. Both starts equal the initialized base, `getSize()` is slot capacity, not payload length. Internal SDK pools are separate. | Matches bridge-managed internal and eligible registered application host slots, subject to both sides' configured capacity limits. Bridge admits a checked image displacement; current GigE always reports zero. It cannot qualify the distinct-start case. No exposed pointer or provider-memory discovery is needed. |
| Per-product identity | [Capabilities][g-cap] derive distinct UCI UUID/label per product (singleton `/image`; multi `/image/<id>`, separate UUID namespace). Route, source and logical product are separate identities; equal shape/encoding can occur on different channels. | Select the advertised identity from the intended Session; match it to deployment outside MEL and verify layout. Never pick by width/depth, route order or pixel count. No bridge calls into provider-private backend APIs. |
| Checkout and reuse | [`HostBuffer`][host] transitions available → filling → delivered → available on successful release. Registration requires same affinity; [ChannelCore][g-channel] rejects overlap and held unregister. Retention across callback return is supported with the allocation kept alive and one releaser. Disable/detach do not revoke held bytes; a callback throw faults acquisition, not the checkout. Full pool drops incoming images. | Consistent with admitted Frame Lease and existing release executor/retention. Keep registrations/storage alive through hand-back; externally serialize lifecycle with use. Do not elevate provider's documented external retirement behavior to a generic bridge guarantee. Opaque control-only checkouts still expose no image description or bytes. |
| StackedImage | Actual common-provider implementation for explicitly supplied pre-formed test sources only. Tight unsigned Mono8, frame-major then row-major, fixed dimensions/depth and complete byte count. No production backend stack source. | Existing StackedImage header delivery can be evaluated against the test source; there is no Ada stack-pixel owner. Do not infer production TSI interoperability or reuse ordinary Image layout for a stack. |
| Other storage | No published packed, arbitrary-pitch MEL destination, multiband, GPU, RDMA or direct native-to-registered acquisition contract in these profiles. A descriptor enum or pitched native input is not a MEL publication guarantee. | Unsupported; no promotion and no inference from apparently readable memory. |

These are compatibility findings, not live bridge/provider results. For example,
the provider documents native Aravis Float32 loopback observations and Pleora
padded SDK-memory fixtures (not Pleora live Float32 reception), controlled GenTL
feature admission (not streaming), and Cognex Mono8 only in the Float32 review.
Test clocks and injected SDK-free products do not show physical-camera encoding,
timing or interoperability for the bridge.

## Implementation candidates, in order

### 1. Copied bounds on the existing ordinary host Frame Lease — selected

- **Inputs and agreement.** Use an ordinary running acquisition selected for
  its Session and advertised channel UUID/label. Initially qualify tight
  single-band unsigned Mono8 with a published host agreement; preserve the
  already admitted explicit U16 and binary32 profiles unchanged. The accessor
  is independent of encoding and can serve those existing profiles once their
  regression matrix also passes. Use the existing Open/profile selection, not
  a new negotiation handshake or deployment key. GigE's published agreement
  is sufficient; do not narrow legacy Open's checks as part of this change.
- **Provenance and exact extent.** At ordinary callback admission capture the
  matched bridge-owned registered range (internal pool or admitted application
  host registration), the reported positive Buffer capacity, and the checked
  displacement. Current validation in [the layout helper](../native/src/internal/ir_image_layout.hpp)
  requires the reported Buffer start to be the registered base (offset zero).
  Keep that rule. The image start can differ; use integer lower-bound checks
  before subtraction, never unrelated-pointer subtraction or address-addition
  wrap. Validate the existing profile and actual frame dimensions. Let
  `row_bytes = width × container_bytes`, `S = row_bytes` and
  `N = (height − 1) × S + row_bytes`, with checked positive dimensions and
  arithmetic. Require a nonwrapping registered range and
  `0 < capacity <= allocation_bytes`, `N <= capacity`,
  `image_offset <= capacity − N`. The only readable image interval is
  `[image_offset, image_offset + N)` within that allocation, under the
  admitted provider contract. Capacity or numeric containment alone cannot
  prove that bytes are initialized or that a device address is host-readable.
  No prefix, row padding, tail capacity or raw storage read is authorized.
- **Public Ada design.** Add a query such as `Storage_Bounds (Lease) return
  Frame_Storage_Bounds` in `AMS.MEL.IR.Image`. Return a copied value with
  registered allocation byte count, reported Buffer capacity, zero-based
  Buffer and image start offsets relative to the registered base, and the
  exact readable image byte count. Use the existing frame `Representation`
  for pitch, geometry and encoding; no second format authority. The value is
  descriptive, not a slot identifier or a capability. It remains readable after
  closure, but a query needs a live Frame Lease (closed owner: `Provider_Error`).
  Bytes still use existing `Copy_Pixels` or scoped `With_Pixels`. No method on
  `Full_Frame`, the standalone allocation, or control-only `Checkout_Lease`
  should imply that it owns the original frame storage.
- **Native ABI.** Add one versioned C11 scalar-query export on the existing
  opaque frame snapshot (for example `ams_mel_ir_frame_snapshot_storage_bounds_v1`),
  writing a fixed-width byte-count/offset record on success only. Store the
  admitted scalars with the queued frame while the matched registration is
  known. Query the saved value, not the provider getters, even after logical
  parent Close if the lease is still valid. No new allocation, checkout, borrowed
  pointer, provider call, or change to existing structs, signatures or SONAME.
  Reject invalid C slots without touching output or the owner; use private Ada
  imports, keep the Ada value independent of native storage, and coordinate raw
  ABI mirrors and C11 layout probes as required by repository policy.
- **Ownership and failure.** Keep the existing armed release guard, admission
  epoch, FIFO and bounded return paths in [ordinary Image delivery](../native/src/ir_stream.cpp).
  Malformed data never publishes a description. Queue overflow still drops
  incoming; snapshot Close/finalization still consumes the exact lease once,
  separate from any cleanup result. Release refusal, exception or unsafe
  admission must not return ownership to the consumer, retry, or let teardown
  free uncertain backing. Logical parent Close may defer physical cleanup;
  it is not revocation of an independently held supported internal lease.
  Serialize owner queries and Close; copying the description never extends
  the lease. Keep application-buffer drain/unregister-before-terminal-Close rules.
- **Coverage limitation addressed.** Adds precise checkout-relative observation
  for `getBufferAddress` and `getImageAddress` **within the validated host frame
  path**; does not expose generic outside addresses or wider `onImage` layouts.
  No release or stack promotion follows even after this slice is implemented.

### 2. Another ordinary layout — only with a new provider agreement

A fixed-pitch, padded-row host Mono8 stream would be a small follow-on **if a
provider actually publishes it and a consumer needs it**. Neither reviewed
source offers that MEL destination. Require exact session/channel agreement
on actual-dimension rules, immutable or explicitly delivered byte pitch,
readable extent and provenance from the same active registration, one unsigned
octet per pixel, and no hidden packing or trailer. Validate `stride >= width`
and checked `N = (height − 1) × stride + width`; establish which inter-row bytes
are readable before giving any span (otherwise copy only proved row segments).
Expose an opt-in Ada Open/row-copy or scoped row view on a limited Frame Lease,
never silently pass padding through an API that promises tight pixels. Requires
an additive native admission/profile and row access contract; leave old APIs
unchanged. Existing failure, return and retention behavior must apply; reject
contradictions before reading. This would narrow the arbitrary-stride gap in
ordinary `onImage` for that one agreed profile, not solve generic stride.

### 3. Stack — qualify the header path; do not extend it to pixels now

The provider's [stack profile][stack-provider] is concrete **for the declared
test source**: `StackSupport` fixes dimensions/depth (greater than one), ordering
and packed **bytes**; the provider validates and copies one complete span.
With `W × H` checked bytes per frame the `i`th zero-based frame occupies
`[i × W × H, (i+1) × W × H)`; one unsigned octet per pixel, no word byte order,
no padding. The documented example is two 4×3 planes, bytes 1–12 and 101–112.
The provider writes the whole stack to one registered Host slot at offset zero;
the consumer owns the allocation and the exact checkout can remain held past
callback return with one releaser. The provider observes `onImageStack`'s
return and terminates acquisition on non-success/throw; that return never hands
back the checkout. This is stronger than the upstream declarations, but not a
production product agreement or a generic ownership-transfer rule.

Keep `Receive_Header` and automatic release observations. A useful later
interoperability check (no new Ada or C ABI) would compare exact test-source
header values, successful return before accepted header visibility and
independent observer outcomes. On header FIFO saturation the bridge can return
the Buffer successfully but return `Fail` to the listener caller because no
header was published. The GigE provider's contract predicts termination in
that case, not another delivery. Exercise that case explicitly instead of
equating “returned checkout” with “provider will continue delivery.”

If a real consumer/product later needs stack bytes, require an explicit opt-in
provider agreement tied to Session/channel and product defining the above facts
for that source, the lease's post-callback/post-disable/close validity, a
single-return protocol and listener-result behavior (including drops/deferred
return). A bounded owned `Stack_Value` copied before return and published only
after successful hand-back is the narrower candidate than a public borrowed
stack lease; it would require an additive C snapshot ABI and a separate safe
Ada receive, not reinterpretation of `Stack_Header`. Refuse malformed count,
layout or extent, return if safely admitted, retain on uncertain hand-back. Do
not start this candidate based on test planes alone. `onImageStack` would still
be partial outside that agreement.

## Operation dispositions

“Ready” below refers to the bounded candidate, **not** the complete upstream
operation or a coverage promotion.

| Operation | Ada ledger | Disposition and next action |
| --- | --- | --- |
| `Buffer::getBufferAddress` | Partial | `IMPLEMENTATION_READY` for the admitted host-lease observation. Arbitrary pointer identity or an unregistered/interior Buffer start as a new base stays intentionally restricted. |
| `Buffer::getImageAddress` | Partial | `IMPLEMENTATION_READY` for the admitted offset and exact image extent. Other address spaces and layouts need their own agreement; never turn a start into a generic byte span. |
| `Buffer::release` | Partial | `UPSTREAM_CONTRACT_CLARIFICATION_REQUIRED` for broader checkout validity and hand-back semantics. Keep explicit one-shot results and automatic observations (bounded and lossy), not arbitrary release or retries. Standalone `Host_Buffer` must not acquire `Release`. |
| `ImageListener::onImage` | Partial | `PROVIDER_AGREEMENT_REQUIRED` for any additional ordinary layout; existing host profiles and the bounds candidate need no new layout. A generic descriptor and portable delivery semantics need upstream clarification. |
| `StackedImageListener::onImageStack` | Partial | `PROVIDER_AGREEMENT_REQUIRED` for a named, non-fixture storage product plus independent qualification. Generic stack layout, callback return and checkout semantics still need upstream clarification. |
| `StackedImageListener::onImage` | Missing | `UPSTREAM_CONTRACT_CLARIFICATION_REQUIRED`; leave the pinned no-op, no forwarding shim, no fabricated release, no exclusion. |

Raw pointer escape, public GPU/RDMA access, and generic release of storage not
known to be a checkout are `INTENTIONALLY_RESTRICTED_PENDING_POLICY_REVIEW`,
not features implied by any of these candidates.

## Draft GitLab issues — for review, not submitted

Target: [IR MEL][ir]. The public issue list showed the separate NUC question;
these drafts do not ask about temperature error, Config flags, listener object
retirement or generic channel attachment.

**What byte range can an ordinary Image consumer read?**

> `Buffer` gives separate Buffer/image starts and a Buffer size, but the
> per-frame header doesn't carry a readable extent or row pitch. Can we rely
> on the same registered allocation and the advertised byte pitch for every
> frame, including ROI/subframes? What exactly do image size and buffer size
> include, and who supplies any image displacement, row padding or trailer?
> For a provider supporting more than a single agreed host format, what
> descriptor gives us the memory domain/CPU access, sample encoding,
> significant-bit placement, byte order, and plane/row bounds before we read?

**What keeps a delivered Buffer valid until it is returned?**

> Can a consumer move a delivered `shared_ptr<Buffer>` to another thread and
> read the agreed bytes and release it after the callback returns, including
> after disable or detach? When exactly may the provider overwrite the slot?
> If `release()` returns non-success or throws, does the checkout still belong
> to the consumer, or can the slot already have been reclaimed? We currently
> treat the outcome as uncertain and never retry. Please specify any thread
> restrictions and which operation, if any, can resolve that uncertainty.

**How should a consumer interpret and return a stack?**

> `stackDepth` names the frame count, but `packedPixelsSize`'s comment multiplies
> by a bit depth. Is the field bits or bytes, and what determines ordering,
> per-frame offsets, pitch, encoding/order and readable extent of the whole
> stack? Does one checkout cover the whole payload until release, and what
> does the listener's `Return` mean if the consumer drops or defers that return?
> Finally, is ordinary `onImage` on a `StackedImageListener` intentionally never
> invoked for a checkout? Its default body is void and does nothing; if it can
> receive one, who is meant to release it?

## Future qualification for the selected slice

Use a separate deterministic mock DSO, explicit gates/barriers and release
sequence logs (no sleeps as ordering oracles). Native tests must include a
strict C11 consumer with checks active in Release; Ada tests use only public
packages to exercise the same facade. Preserve existing ownership and release
tests; do not replace them with checks of the copied bounds alone.

| Case | C11 witness | Public Ada witness |
| --- | --- | --- |
| Layout, encoding and distinct starts | Example: `4×3` Mono8, stride 4, registration 32 bytes, reported capacity 17, Buffer offset 0 and image offset 5; exactly 12 oracle bytes end at byte 17, followed by a canary. Also exercise equal starts and a smaller actual subframe with independent sensor offsets. Log exact getter returns at admission; querying bounds again makes no provider calls. | Check all copied counts and offsets, `Representation`, and `Copy_Pixels`/`With_Pixels` against literal bytes, not merely against the C view. Assert no prefix/tail byte appears and geometry offsets are not treated as Buffer offsets. |
| Malformed extent and layout | Reject null/wrong/unregistered base, image below base or one-past, nonpositive/oversized capacity, extent short by one, nonmatching channel, malformed dimensions/overflow, bad format/band/bpp, and contradictory explicit-profile advertised pitch. Test arithmetic wrap/stride-short cases in the pure layout/containment helper where the C ABI cannot express stride or fake address ranges safely. Use guarded bytes and sentinel destinations; no invalid read or partially written output. Undisclosed row padding within sufficient capacity cannot be detected; do not claim otherwise. | Rejected Open or no published lease for the corresponding fixture; distinguish timeout from provider failure as appropriate, confirm rejected events/return observations and still receive a later valid frame where lifecycle permits. Check copied bounds from the earlier frame remain unchanged. |
| State and closure | Test null output/owner, both internal and application registrations, exact-span boundary and both a live internal lease after logical stream/Session Close and a standalone/opaque path that cannot obtain this description. Never call through a freed C handle. Stop/Disable/restart must not admit stale epochs. | Check copied description and independent pixel copy after lease and parent Close; a consumed Ada lease rejects a new query. Live internal lease remains readable after logical parent Close until lease Close. Held application slot prevents unregister/reuse; drain and unregister before terminal Close. |
| Release-before-reuse and failures | With a bounded pool, hold a checkout across the next producer attempt; verify distinct event IDs, no overwrite and exactly one successful hand-back in the provider state machine before any same-slot fill/publication. Do not order reuse against a later caller-side observation. Inject known refusal, unknown `UINT32_MAX`, exception and unsafe admission; verify exact observation or explicit absence, retention and no retry/unload. Force concurrent/reentrant return handoff with barriers; no successful observation for work still deferred. | Assert existing `Close_With_Result` outcomes and separate cleanup status, and automatic observations only for automatic paths. Check consumed owner versus a copied description and deferred final-child cleanup; observer poll/close never retries or cancels. |
| Overflow and shutdown | Saturate frame FIFO separately from observer ring and provider pool; log drop-incoming return, drain ordering, and no false success if a deferred return cannot execute. Exercise callback racing admission closure and a held internal lease across timed shutdown; retained graph must not be destroyed. | Drain or time out via public APIs, check FIFO and bounded observer loss, inspect saved values after Close, and demonstrate cleanup after final successful release. No empty poll or timeout is a quiescence assertion. |
| Regression and ABI | Check C11 record layout/signature and unchanged prior ABI; cover legacy Mono8 and explicit Mono10/12/14/16 (including accepted orders/alignment), binary32 exact special bit patterns, and unchanged Stacked/opaque paths. Run against production facade as well as the test facade where no failpoint is needed. | Verify legacy receives and explicit-profile gates, owned/borrowed byte fidelity, Float32 bit-level checks, standalone observation, opaque release and Stacked owned headers. Reuse existing Ada examples as regression, not proof of new access on those other owners. |

**Actual-provider interoperability is a separate gate.** First run the same
public C11/Ada approach against a separately built, ABI-compatible GigE provider
at a recorded revision, using its exported factory, published SDK-free Mono8
configuration and discovered identities. Check its zero offsets, exact prefix,
retention/return lifecycle and independent same-slot reuse. Record the provider
build, selected backend/configuration, IDs and known byte oracle, and distinguish
this from bridge mock qualification. Next verify the separately provisioned
Mono12, Mono16 and binary32 contracts with provider fixtures (including two
same-shaped products where possible); GigE cannot substitute for the mock's
nonzero displacement or injected provider failure cases. Claim a physical
camera only after an opt-in run recording model/firmware, SDK/transport and
numeric and symbolic format/order readback, observed dimensions/stride/extent,
reference bytes, configuration changes and release behavior on the actual link.
No hardware or provider runtime work is claimed by this assessment.

## Assessment qualification

The [source-only record](coverage/changes/ada/ir/irmel-ada-061.json) names
unchanged source units; previous runtime evidence is referenced, not rerun.
No executables, shared mock fixtures, CMake, public interfaces, frozen evidence
or report artifacts are changed. Runtime and sanitizer campaigns are out of
scope for this documentation-only change.

| Local check | Result |
| --- | --- |
| `make generate-mel-api-coverage` (baseline); `python3 scripts/check_mel_api_coverage.py` (candidate) | Passed, with the same Ada IR counts. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed against the exact main above. Zero changed rows; ledger SHA-256 `af22123c117478dfb24f8dce49a073d9c7211878fafb4c81775314900a9e040b`. |
| `make test-docs-ci`; `python3 -W error scripts/check_doc_source_integrity.py` | Passed 152 documentation controls; verified 827 vendor files and eight workflows. |
| `make check-ada-format`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`; `python3 scripts/check_final_newlines.py`; `git diff --check` | Passed. GNATformat reports the existing imported C project warning (no C sources in that GPR project). |
| Markdown link, table and whitespace check | Passed: 15 local links and 21 external references located by Git object or remote project, with consistent table columns. |

Independent manual review should challenge the range and lifetime assumptions,
the fixture-only stack boundary and the proposed ABI query's lack of ownership
effects. Do not interpret a source hash or a zero coverage delta as approval.

[ir]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel
[common]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/common-mel
[buffer]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/irmel-types/Buffer.h
[frame]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/irmel-types/FrameHeader.h
[cap]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/irmel-types/ChannelCapability.h
[enums]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/irmel-types/CommonIR_MEL.h
[band]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/irmel-types/BandInfo.h
[image]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/irmel-types/ImageListener.h
[channel]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/irmel-types/Channel.h
[stack-header]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/stacked-image/StackFrameHeader.h
[stack-listener]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/9b2c682dd526a42af1ad989eb6cc5a38d9f28b21/include/irmel/library/stacked-image/StackedImageListener.h
[provider]: https://github.com/zackboll/ams-gra-gige-mel-provider/tree/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde
[provider-lock]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/docs/traceability/upstream-lock.json
[pixels]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/docs/pixel-representation.md
[consumer]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/docs/consumer-integration.md
[delivery]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/src/provider/frame_delivery.cpp
[mono12]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/docs/mono12-image-profile.md
[g-cap]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/src/provider/capabilities.cpp
[host]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/src/provider/host_buffer.cpp
[g-channel]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/src/provider/channel_core.cpp
[stack-provider]: https://github.com/zackboll/ams-gra-gige-mel-provider/blob/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde/docs/stacked-image-provider.md
