# IRMEL-ADA-058 — Ada IR owner roll-ups and live profile limits

This is a reporting and evidence-policy transition, not an API change. The
[055 audit](irmel-ada-055-completeness-audit.md) and its gap inventory remain
historical. The starting point is refreshed `origin/main`,
`c2695eebc2f95e8b1f35d652f59fc92fcc28c01c` (tree
`c39941a9147613714a2062fac91b8acfeb2b7043`).

## Recount and exact delta

Counts were recalculated from the generated ledgers, excluding catalog rows
with an exclusion. Interface owners and profiles are separate metrics.

| Ada IR metric | Complete before → after | Partial before → after | Missing before → after | Applicable |
| --- | ---: | ---: | ---: | ---: |
| Unique operations | 76 → 76 | 7 → 7 | 1 → 1 | 84 |
| Inherited channel exposures | 56 → 56 | 0 → 0 | 0 → 0 | 56 |
| Value representations | 114 → 114 | 3 → 3 | 0 → 0 | 117 |
| Interface owners | 3 → 8 | 8 → 4 | 1 → 0 | 12 |
| Acquisition profiles | 2 → 2 | 3 → 3 | 5 → 5 | 10 |

| Corrected owner | Complete/applicable declared calls | Complete/applicable inherited exposures | Before → after |
| --- | ---: | ---: | --- |
| Channel | 8/8 | — | Partial → Complete |
| C2 | 15/15 | 8/8 | Partial → Complete |
| HealthStatus | 8/8 | 8/8 | Partial → Complete |
| Image | 13/13 | 8/8 | Partial → Complete |
| StackedImage | 1/1 | 8/8 | Partial → Complete |
| StackedImageListener | 0/2 | — | Missing → Partial |

The listener has one partial `onImageStack` delivery and one missing ordinary
`onImage` override. The latter is a counted upstream no-op, not an exclusion.
The Channel row measures the base declarations; the family exposures enter
their respective owners, not a second time on Channel. Independently, complete
Image and Health operation paths still carry partial NUC values. The delta
contains six owner status corrections and sixteen limitation changes, with
zero denominator, exclusion, qualification, regression or unverified-promotion
changes. Native, Rust, Python, Common and RF classifications and limitations
are unchanged.

## Live contract boundaries

- **Ordinary Image:** owned copies and checked `Frame_Lease` cover registered,
  tight single-band host Mono8 and explicitly agreed unpacked unsigned
  Mono10/12/14/16 in 16-bit containers. IEEE binary32 requires a separate opt-in
  and explicit byte order; Mono/32 alone does not prove the encoding. No
  packed, multiband, RGB, Bayer, arbitrary-stride or device-storage acquisition.
  See [048](irmel-ada-048-higher-depth-monochrome.md) and
  [049](irmel-ada-049-float32.md).
- **Control-only Image and Buffer:** no image layout, pool or readable frame;
  the optional `Checkout_Lease` is opaque. All seven families support disabled-
  only host registration. On an idle standalone host owner the two address
  observations classify null, outside or exact in-allocation byte offset;
  they give no arbitrary provider address or storage extent. See
  [021](irmel-ada-021-checkout-release.md) and
  [052](irmel-ada-052-buffer-address-observation.md).
- **Release:** explicit `Close_With_Result` on `Frame_Lease` and `Checkout_Lease`
  reports an exact provider Return when available, or an explicit absence.
  Automatic ordinary Image results cover owned-copy, rejection, drain, private
  cleanup and lease finalization paths as qualified in
  [057A](irmel-ada-057a-automatic-image-release.md). Opt-in StackedImage
  delivers owned headers after successful checkout return, with an independent
  automatic release observer as qualified in
  [057B](irmel-ada-057b-automatic-stacked-release.md). Both observers are bounded
  and lossy; empty is not quiescence and a refusal or exception does not
  establish hand-back or justify retry. No arbitrary descriptor release, stack
  pixels or generic checkout/reuse contract. The `Buffer::release` limit from
  057B already states this boundary and is unchanged.
- **Detach:** [056/056A](irmel-ada-056-detach-outcomes.md) (Stacked, with or
  without the header listener), [056B](irmel-ada-056b-c2-detach-outcomes.md),
  [056C](irmel-ada-056c-health-detach-outcomes.md),
  [056D](irmel-ada-056d-instrumentation-detach-outcomes.md),
  [056E](irmel-ada-056e-scheduling-detach-outcomes.md),
  [056F](irmel-ada-056f-track-detach-outcomes.md), and
  [056G](irmel-ada-056g-image-detach-outcomes.md) cover all seven typed families.
  Immediate and deferred Close observations distinguish exact Return, throw,
  pending and no attempt, independently of cleanup and Disable results.
  Image Close can follow pending Stop cleanup, not replay a finished Stop's
  Return. No arbitrary Control/channel pairing, external handles, arbitrary
  listeners, unsupported Config flags, cancellation or physical detach,
  callback quiescence, provider unload or Session shutdown guarantee. The
  current 056G limitation already reflects these results and is unchanged.
- **NUC and qualification:** the pinned private optional temperature error
  has no public accessor. `TempPoint` and `NUC_TempData` stay partial. Nothing
  here changes the scope or results of prior mock, reference-consumer or Squall
  qualification, or establishes physical-provider interoperability.

## Replay and parallel evidence

The [task record](coverage/changes/ada/ir/irmel-ada-058.json) activates the
derivation only for Ada IR and only in snapshots that contain the record. An
owner is complete only with a nonempty all-complete set of applicable
operation/exposure rows; supported but incomplete sets are partial. Provider
infrastructure, values and profiles are not inputs. Owner status is computed
after validating the evidence, and the existing owner qualification field is
preserved: the newly partial listener roll-up does not inherit mock qualification
from the child. The pre-transition exact-main ledger digest was
`0563d0be0ec983cbf332a9db94104bdbc28cca5a9f1ded9830a4c530015dbdf8`.
The sealed historical ledger still reconstructs to
`c864b58b2a32f45fd363aef29415e1b7fa3685aed008e4d30111344cd95ad96d`.
No historical ledger, map, audit, scope lock or review anchor was edited.

Prose-only successors enter the normal per-cell predecessor graph, but cannot
carry a status, qualification, facet or ABI claim. They inherit the preceding
decision and its original implementation evidence; unchanged scoped tests
cross-reference the current descriptions. Parallel unrelated cells compose;
competing decisions on the same cell still require explicit reconciliation.

## Local qualification

| Command or check | Result |
| --- | --- |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed against the exact main above. Twenty changed rows, all Ada IR; the proposed ledger SHA-256 is `fb818e5462cfb68d3bb64391de7fffc6636ca85391715c030b83ca1a74fca1cc`. |
| `make generate-mel-api-coverage`; independent ledger comparison; `check_mel_api_coverage.compare` on all freshly validated outputs | Passed. The only field changes were six owner statuses and sixteen limits (ten profiles, three operations and three owners). Aggregates, API Map HTML, parity, backlog and historical Ada report are byte-identical to main. No generated output is tracked. |
| `python3 -W error scripts/check_doc_source_integrity.py`; local task-note link check | Passed: 827 vendor files, eight workflows and 15 local links. |
| `make check-ada-format`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`; `python3 scripts/check_final_newlines.py`; `git diff --check` | Passed. GNATformat retained its existing warning for the imported C project with no C sources. |
| Policy tests: `python3 -W error -m unittest discover` for `test_doc_source_integrity.py`, `pol002_source_tests.py`, `test_qualify_history.py`, `pol002_epoch_tests.py`, `test_bootstrap_ci_policy.py`; `make test-docs-ci` | Passed: 357 tests. These are the non-coverage steps of `make test-policy`, run separately to avoid repeating the integrated coverage suite. |

The diff against exact main leaves all production source, public declarations,
ABI, vendor pins, runtime fixtures and workflows unchanged. Native, Ada,
Python, Rust, provider and sanitizer runtime campaigns were not repeated.
This change requests independent manual technical review; it is not an
approval or an interoperability claim.
