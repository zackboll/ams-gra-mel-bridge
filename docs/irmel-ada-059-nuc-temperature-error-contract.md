# IRMEL-ADA-059 — NUC temperature error contract and upstream readiness

**Disposition: `UPSTREAM_ACCESSOR_REQUIRED`.** Neither the bridge pin nor the
newer authoritative IR MEL revisions inspected expose the stored temperature
error. Request a public accessor and clarification of units and the numerical
domain upstream. Start implementation only after maintainer approval and a
separately reviewed, authorized pin update. This assessment does not change the
pin, patch vendored headers, publish an upstream issue or implement bindings.

## Upstream evidence

The [frozen Git evidence](reference/irmel-upstream-git-evidence.json) identifies
the bridge pin as [`open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel` at
`8d9224519f12b44e0b28815755c56a32a28d24a0`][pin] (`v2026.06.01`), tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`. Compared both vendored headers
byte-for-byte against that commit:

| Pinned header | Git blob |
| --- | --- |
| [`irmel-types/TempPoint.h`](../native/vendor/ir-mel/include/irmel/library/irmel-types/TempPoint.h) | `772e0da1aafb70a3fe06deba418e5006c08a6794` |
| [`irmel-types/NUC_TempData.h`](../native/vendor/ir-mel/include/irmel/library/irmel-types/NUC_TempData.h) | `8a2c2ef07b48d00cc46acf20d6a0a0c97be643c9` |

Read-only `git ls-remote --symref` checks on the pinned GitHub repository and
the [GitLab project linked by the upstream changelog][gitlab] returned the same
public branch and tag refs. On the cloned GitHub source, `git rev-parse`
resolved the tags to the commits below; both header blobs were identical to
the pin at every revision. `git log --all` for the two header paths found no
changes after the initial release.

| Published ref | Commit |
| --- | --- |
| `v2026.10.01` | `6358209fefd1c9cf680f26b6336f8432f4d7b5ad` |
| `v2026.10.02` | `28972b14bf42e32f1a9f264c0989efa3c8bbb776` |
| `main`, `v2026.11.01` | `9b2c682dd526a42af1ad989eb6cc5a38d9f28b21` |

- **`TempPoint`:** The default constructor leaves `std::optional<double>
  tempError` disengaged. The six-argument constructor stores the supplied
  optional directly; it does not substitute a number or validate the value.
  The destructor, copy/move constructors and copy/move assignments are
  defaulted and operate memberwise, including the optional in the destination.
  The five public getters expose timestamp, `BandInfo`, the exact
  `variant<uint8_t,uint16_t,uint32_t>` alternative, temperature and point
  type. There is no public error getter or setter.
- **`NUC_TempData`:** Default construction yields an empty vector. The explicit
  constructor copies the supplied `const std::vector<TempPoint>&`;
  `setTempPoints` replaces it by copy, `addTempPoint` takes a point by value and
  appends a copy, and `getTempPoints() const` returns a vector copy. Copy/move
  construction and assignment and destruction are defaulted. The vector
  retains order and duplicates. Its by-value getter does not make the private
  error inside each copied point publicly readable.
- **Delivery:** Both [`ImageChannel`](../native/vendor/ir-mel/include/irmel/library/image/ImageChannel.h)
  and [`HealthStatusChannel`](../native/vendor/ir-mel/include/irmel/library/health-status/HealthStatusChannel.h)
  declare an independent `@Optional` registration with the same payload type:
  `registerMetadataCallback(std::function<void(Channel&, const NUC_TempData* const)>)`.
  That is an interface contract, not evidence that any particular provider emits NUC.
- **Semantics:** The header describes a *one-sigma error on the temperature*
  and explains that absence accommodates MFAs that do not know or compute
  it. The error can be measured during NUC or estimated from analysis or lab
  data. Kelvin is explicit for `temperature`, not for `tempError`. No explicit
  error units, range, sign, finiteness, signed-zero or NaN/Infinity rules were
  found in the pin or the latest release's published headers, README, docs
  or changelog. The constructor's ability to store a `double` is not a
  guarantee that all values are physically or contractually valid.

**Unavailable is not absent.** Under the pin, the consumer cannot determine
whether a received point's optional is engaged. With an approved accessor,
`nullopt` would be observable absence; an engaged `0.0` would still be present.
Do not report unavailable as `nullopt`, zero, NaN or another sentinel, and do
not use private-member access, layout assumptions or memory inspection.

## Upstream issue draft (not submitted)

**Title:** Expose the stored optional one-sigma temperature error on `TempPoint`

Consumers of Image and Health `NUC_TempData` can read `getTempPoints()` but
cannot read an uncertainty a provider supplied to the `TempPoint` constructor.
This prevents complete NUC snapshots and makes it impossible to distinguish
an omitted uncertainty from a provider-supplied zero. The problem is present
in `v2026.06.01` and `v2026.11.01`.

Please expose the stored `std::optional<double>` by value from a public const
getter. Preserve engagement and the full value, including present zero. No
setter, new member, constructor change or change to copying/moving is needed.
Please confirm the accessor name/signature and document the units and meaning
of one sigma, when providers may omit it, and whether zero, negative values
or non-finite values are valid. Specify any bounds or special-value rules, or
explicitly state if consumers should simply transport the value unchanged.
Please identify the authoritative release or commit carrying that contract.

Minimal proposed patch, subject to maintainer guidance. The spelling follows
`getTemperature()` and the by-value `[[nodiscard]] … const` convention for
scalar getters; `<optional>` is already included. The zero-context hunk inserts
the getter immediately before `getPointType()` in the exact blob above.

```diff
diff --git a/include/irmel/library/irmel-types/TempPoint.h b/include/irmel/library/irmel-types/TempPoint.h
--- a/include/irmel/library/irmel-types/TempPoint.h
+++ b/include/irmel/library/irmel-types/TempPoint.h
@@ -78,0 +79,5 @@ namespace ams::iface::irmel
+		/// @brief Returns the stored optional one-sigma temperature error for this point.
+		[[nodiscard]] std::optional<double> getTemperatureError() const
+		{
+			return this->tempError;
+		}
```

The inline, non-virtual member adds no storage or virtual dispatch, returns
an independent copy and leaves the special members and callback signatures
unchanged. That is a source-level compatibility assessment, not approval for
mixing class definitions across provider and bridge builds. Review C++ ABI,
ODR and toolchain compatibility and qualify provider and bridge against the
authorized header set. No C++ type crosses the bridge's C ABI.

## Bridge readiness

| Path | Current conversion and ownership |
| --- | --- |
| Image | [`ams_mel_ir_image_nuc_open`](../native/src/ir_image.cpp) and Ada [`Image.Metadata.Open_NUC` / `Receive_NUC`](../ada/src/ams-mel-ir-image-metadata.adb) use the opt-in Image owner, not the ordinary metadata registration. |
| Health | [`ams_mel_ir_health_nuc_open`](../native/src/ir_health.cpp) and Ada [`Health_Status.Metadata.Open_NUC` / `Receive_NUC`](../ada/src/ams-mel-ir-health_status-metadata.adb) use the independent Health owner. |
| Shared native | [`open_nuc_owner`](../native/src/internal/ir_nuc.hpp) registers the typed callback and captures `NucState`. [`NucState::receive`](../native/src/ir_nuc.cpp) calls `copy_nuc_temp_data` before publishing to the bounded drop-incoming queue. The converter takes the upstream vector copy, walks it in order and populates immutable `NucEventData`. The dequeued opaque event owns the v1 points/span; `ams_mel_ir_nuc_event_view` borrows them until event close. |
| Shared Ada | [`NUC_Conversion.Receive` / `Copy`](../ada/src/ams-mel-ir-nuc_conversion.adb) use the [private C declarations](../ada/src/ams-mel_c_api.ads) to receive, view and copy points into a `Positive`-indexed Ada-owned vector. The event is closed on success and on exceptions after receive. [`AMS.MEL.IR.NUC`](../ada/src/ams-mel-ir-nuc.ads) exposes concrete public `Temp_Point` and `NUC_Temp_Data` records; no error component is exposed. |

### Proposed additive implementation after the pin update

1. In the shared native converter, read the approved accessor once per point.
   Store its engagement and unchanged `double` in an immutable event-owned
   error array indexed exactly like the existing point array. Lengths agree,
   including zero; nothing is sorted, deduplicated or borrowed from provider
   storage. Complete both arrays before queuing the event. Allocation failure
   must reject the whole event, not silently downgrade it to a v1 snapshot.
   The additional storage raises per-event memory use even for v1 consumers;
   review that cost without changing the existing failure or queue contract.
2. Prefer **one new bulk error-view export** on the existing opaque NUC event
   (working name `ams_mel_ir_nuc_event_temperature_errors`), returning a
   borrowed C11 pointer/`size_t` count span of
   `{ uint32_t present; double value; }` entries. Define
   `present` as exactly 0 (ignore the inactive value) or 1 (read the value),
   with NULL/0 for an empty vector. The span is valid until event close, not
   tied to either channel or Session. No new registration, receive or close
   functions, no ABI-wide version bump, and no changes to existing v1 records,
   array strides, export signatures or behavior. In particular, do not insert
   fields into v1 padding or reinterpret a larger record as a v1 array.
3. Keep the public Ada records and existing `Receive_NUC` signatures intact
   (existing record aggregates and the vector instantiation must still
   compile). Add distinct owned enriched point and snapshot types and a
   separately named receive on each existing owner; it consumes the same
   queue, not a second subscription or a peek. Share the private conversion
   across families. Read both views of the same native event, validate span
   lengths/pointers, stride bounds and the discriminator, then copy into the
   owned Ada snapshot and close the native event on every exit. Use a public Ada
   scalar with verified C `double` fidelity on supported targets; keep C types
   private. Read the numeric payload only when present. Preserve existing
   timestamp, band, pixel variant, temperature and point type conversions.
4. The enriched API requires a library built against the approved pin that
   provides the new export. Older runtimes or v1-only views do not establish
   absence. Document the minimum native library for new clients; if runtime
   fallback is offered, return an explicit unavailable outcome, not a vector
   of absent errors. Provider registration `NotSupported`, malformed events
   and allocation failures also remain distinct from point-level absence.

The same future span could serve the existing [Python NUC path](../python/ams_mel/_nuc.py)
and [safe Rust NUC path](../rust/ams-mel-ir/src/ir_nuc.rs). Those clients can
copy the full ordered projection before releasing the event and use
`float | None` or `Option<f64>` for known availability, with unsupported
library behavior kept outside that optional. Existing Python dataclasses and
Rust point structs need their own compatibility review; no language changes
or representation credit for them are part of this task.

## Future qualification inventory (not run)

Use the separate [mock provider](../native/tests/mock_provider.cpp), the
[compiled-C NUC suite](../native/tests/test_ir_nuc.c), the Ada
[Image](../ada/tests/src/ams_mel_ir_image_metadata_tests.adb) and
[Health](../ada/tests/src/ams_mel_ir_health_status_tests.adb) suites and the
[shared Ada NUC checks](../ada/tests/src/ams_mel_ir_nuc_checks.adb).

| Case | Required assertions |
| --- | --- |
| Upstream value semantics | Getter returns disengaged default/explicit absence and engaged zero/nonzero. Public construction, copy/move construction and assignment and NUC vector copies preserve the destination's engagement and value. No assertion about a moved-from vector's contents. |
| Optional and numeric fidelity | Distinguish absent, present zero and present finite nonzero values. Use at least one double not exactly representable in binary32 to catch narrowing. Confirm an inactive value is not read. Cover signed zero, boundaries and non-finite values as warranted by the approved contract and target representation. |
| Vector shape | Exercise empty, single and mixed vectors. Include exact duplicate points and points identical in v1 fields but differing in error state/value, to catch index mixups and deduplication. Verify count, order and engagement independently at each index. |
| Legacy fields | Retain signed nanosecond counts, band kind and wavelength limits in meters, all three pixel alternatives (including equal magnitudes in different widths), Kelvin temperature and all three point types. Retain malformed input handling. |
| Both deliveries and ownership | Run the matrix through both Image and Health registrations, including synchronous delivery. Hold a native event and an owned Ada value after their NUC owner, channel and Session close. Check both C views until event close and the Ada copy even after event close, with no provider storage or native pointers retained. |
| Failure and cleanup | Retain registration failure/`NotSupported`, late callback, queue-full, drain and close tests. Retain `AMS_MEL_TEST_NUC_CALLBACK_FAILURE=allocation` (rejects and counts one event; next valid event delivers), and add a fault during new backing allocation to prove no partial publication. Check receive-owner allocation failure does not consume the queued event; exercise Ada copy failure cleanup and repeated close. |
| ABI and source compatibility | Compile a C11 caller against frozen v1 headers and run it against the new library; check all existing exports/layouts/stride and values. Probe the new span layout in C and Ada. Verify existing Ada record aggregates, vector users and receive calls compile unchanged. Verify unavailable on a legacy runtime cannot be mistaken for absent. |

Do not add clamping, absolute value, unit conversion, finiteness or range
checks without authoritative upstream requirements. A mock can demonstrate
transport fidelity, not that a real MFA reports the error or that its
reported uncertainty is valid for a particular application.

## Coverage and qualification

[`IRMEL-ADA-002`](irmel-ada-002-nuc-temperature-metadata.md) established the
receive paths; the [completeness audit](irmel-ada-055-completeness-audit.md) and
[interface rollup](irmel-ada-058-interface-rollup.md) explain the current
coverage limits. `TempPoint` remains **partial** (facet `35928be673973476161c`,
`inaccessible_upstream`). `NUC_TempData` remains **partial** transitively per
the [Ada correction](coverage/ada/corrections.json); there is no independent
missing container field. Both existing registration operation statuses are
unchanged. The [task record](coverage/changes/ada/ir/irmel-ada-059.json) names
the `baseline` predecessor for each of its three source checkpoints and
contains no coverage decisions.

| Ada IR metric | Before | After |
| --- | ---: | ---: |
| Representations complete | 114/117 | 114/117 |
| Operations complete | 76/84 | 76/84 |
| Inherited exposures complete | 56/56 | 56/56 |

An approved pin alone earns no coverage credit. After a working, qualified
implementation, submit reviewed native and Ada facet evidence for the point
and nested container using the [IR audit schema](reference/irmel-api-schema.md)
and [coverage methodology](coverage/methodology.md). Expected eventual Ada IR
representation count: **116/117 (99.15%)**. No operation or exposure promotion
is proposed here.

Local qualification used an isolated worktree based on `origin/main`
`33885153f0a0cd7a96c173f892ec8dd3a8910845` (PR #381 was already merged
when fetched).

| Check | Result |
| --- | --- |
| `python3 -W error scripts/check_mel_api_coverage.py` | Passed: strict inventory, evidence and source-checkpoint validation. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed. One source-only task record, zero changed declarations, and no status, qualification, limitation, exclusion or denominator changes. |
| `python3 -W error scripts/check_doc_source_integrity.py` | Passed: 827 vendor files and eight workflows validated. |
| `make check-ada-format`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` | Passed. GNATformat reported its existing warning about the imported native project having no C sources. |
| `python3 scripts/check_final_newlines.py`; `git diff --cached --check`; local Markdown link check | Passed. All 28 relative links resolved. |
| `git apply --check --unidiff-zero` against the upstream checkout | Passed for the proposed hunk; the upstream checkout remains unmodified. |

No native or language runtime qualification was run; no runtime inputs
changed. The proposal and readiness assessment require independent manual
technical review before any binding or upstream pin change.

[pin]: https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/tree/8d9224519f12b44e0b28815755c56a32a28d24a0
[gitlab]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel
