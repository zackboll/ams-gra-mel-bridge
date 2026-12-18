# IRMEL-ADA-050-R1 — Qualification closure

This corrects PR #344 at reviewed HEAD `1e35b1e595fba5e90385c17a9f23d04fad8f6136`
(tree `465a456e8cc8704b3892b90e34a87668d00d7c41`). Reconciled main is
`51e8755f77025d5df3a5e64789675ec39d24e7ae` (tree
`87d2e78aefeee32521302c0b90b8361d05568aae`). The original
[feature ledger](irmel-ada-050-stacked-image-listener.md) remains intact.

## Corrections

- **Multi-Buffer and FIFO:** the StackedImage mock now retains distinct Buffer
  owners in registration order. A C11 fixture delivers three registered
  Buffers to a two-entry queue from a provider thread. It requires FIFO IDs
  40 then 7, rejection and return of the third Buffer, and a disjoint ID 21
  from the second listener. It disables and unregisters the first listener's
  Buffers out of order, checks an independent byte marker on every Buffer,
  drains headers, and reads all three owned snapshots after provider shutdown.
  The compiled Ada example now receives two headers on the first listener and
  one on the other, checks exact snapshots after cleanup, and retains the
  independent LOS3D assertion and timeout check.
- **Zero-capacity diagnostic:** the early return now uses the same diagnostic
  writer and message as other invalid Stacked configuration. C11 checks the
  full string, length-only query, truncated NUL-terminated output and untouched
  canary. It tests both an initially null output and an existing owner;
  neither changes and the return remains `AMS_MEL_INVALID_ARGUMENT`.
- **Live ABI inventory:** at the reviewed HEAD, coverage policy and the Rust
  workspace each failed because the live regression expected 380 rather than
  384 imports. The two counts now include the four previously declared
  listener symbols; sorted export identity, uniqueness and function-signature
  checks are unchanged. No new exports or bindings in R1.

## Boundaries and accounting

The qualified multi-Buffer profile is three registered Buffers and queue depth
two under deterministic synthetic delivery, plus the independent second
listener. This is not qualification of every supported count up to 64,
simultaneous delivery from independent producer threads, a hardware provider,
or provider callback quiescence. The existing single-Buffer reentry and
uncertain-return cases remain separate. No stack pixel access, layout
inference, processing or new safe Python/Rust functionality is added.

No declaration changes status: Ada IR remains **75/84** complete operations,
8 partial, 1 missing, and **114/117** complete representations. `onImageStack`
is still partial; the ordinary `onImage` no-op is uncredited. R1 only adds
successor source checkpoints for affected evidence; the original task and
frozen historical mappings remain unchanged.

## Qualification policy

Run the focused ordinary cleanup cases with ASan leak detection enabled.
Run the deliberately retained failure/throw cases separately with leak
detection disabled; do not interpret that run as a leak-free claim. The
baseline-only full TSan findings in the
[IRMEL-ADA-049 qualification ledger](irmel-ada-049-float32.md) remain open;
no baseline suppressions or full native TSan requirement are added. Measured
R1 results and exact commit/tree identities are recorded on PR #344.
