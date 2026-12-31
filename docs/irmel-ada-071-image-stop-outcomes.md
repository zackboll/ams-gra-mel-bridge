# IRMEL-ADA-071 — Typed Image Stop outcomes

`AMS.MEL.IR.Stop_With_Result` observes the existing ordinary Image Stop path
for control-only and supported acquisition streams. It returns a snapshot of
the current detach attempt and, only when cleanup is pending, a result-only
observation. Legacy Stop and both Close operations use the same Stop path.

## Contract

- `Owner_Retained` means the caller still owns the public stream and must close
  it explicitly; it does not imply failed detach or a retryable channel.
  `Owner_Rejected` means an unresolved application registration prevented Stop
  without changing admission or discarding frames. An empty owner gives
  `Owner_Absent`. Stop does not report `Owner_Consumed`.
- Exact unsigned 32-bit Returns, provider exceptions, no invocation, pending,
  in-progress and uncertain outcomes are distinct. An empty or disposed ticket
  reads as unavailable. Disable failure and aggregate cleanup are independent.
- Already queued frames remain drainable. Acquired frame leases retain the
  original Buffer and can defer cleanup, as can admitted requests. An opaque
  `Checkout_Lease` is acquired only with a live application Buffer registration.
  The existing registration and checkout guards forbid reconciling it while a
  lease is held, so that case rejects Stop instead of deferring. The checkout
  remains valid and new deliveries remain admissible after rejection. Neither
  the guard nor checkout ownership is changed to manufacture a deferred case.
- Both observations use the same physical-attempt snapshot. A Stop ticket
  always reports the Stop owner disposition; Close can consume the public
  handle while joining that attempt. Terminal Stop tickets stop receiving
  updates before a retry can begin. A later Stop or Close after terminal
  detach reports no new invocation, but may still report aggregate cleanup.
- Poll and bounded Wait do not cancel, expedite or retry. Disposing or
  finalizing a ticket only drops result data. Tickets can be read after Image
  and Session closure and successful runtime shutdown. Return zero is not a
  guarantee of callback quiescence, Buffer return or provider shutdown.

## Coverage and ABI scope

One C11 export, `ams_mel_ir_stream_stop_with_result_v1`, reuses the unchanged
five-`uint32_t` result and opaque observation. The baseline version map has
409 entries; the candidate adds one. Ada gains a public operation; Python and
Rust sys gain raw declarations only. No Scheduling subscription is added.

The only semantic coverage changes are the native and Ada detach limitations:
the exact Return can be captured at Stop rather than recovered retrospectively
through Close. `Control::detachChannel` remains partial: arbitrary or externally
acquired Control/channel pairing and unsupported attachment alternatives remain
out of scope. Ada remains 76/84 complete operations (90.48%), 114/117 complete
representations (97.44%), and 56/56 inherited exposures. No promotion, exclusion,
denominator, or qualification-class change is claimed.

## Regression and qualification

The process-isolated C11 tests cover immediate success, refusal, `UINT32_MAX`,
throw, Disable failure, repeated and legacy Stop, queued frame draining, frame
lease and request deferral, pending and active Close joins, observation disposal,
bounded waiting, explicit retry with a stable prior ticket, retained cleanup,
parent-first closure and post-shutdown reads. Dedicated checkout and Disable
reentry cases exercise the registration guard and existing transition handoff.
The [compiled Ada example](../ada/tests/src/ams_mel_ir_image_stop_example.adb)
uses only public packages; it is not a canonical documentation inventory input.

Intake main: `d77d396d0875b61066d1ae6a706c4d5d0dbfab64`, tree
`de863207b6af1cb0ecc79201028a3b1f0f65b106`. PR #411 is that merge; no
other PR was open at intake. Local logs are in `/tmp/irmel-ada-071-qa`.

PR #413 opened during development. It changes CI and the isolation runner,
not Image lifecycle, native ABI, mock provider, or coverage records.
