# IRMEL-ADA-057A — Automatic ordinary Image Buffer release observations

Based on refreshed `main` at `98b9a6de4718cfdaabe6033d175913043990e9b6`
(merge of #373). This slice covers ordinary Image, including control-only opaque
checkouts. It leaves StackedImage header returns to IRMEL-ADA-057B.

## Consumer contract

`AMS.MEL.IR.Image.Observe_Automatic_Releases` opens one limited, data-only
observer per live Image. Choose a positive capacity; all ring storage is
allocated at open. `Poll` removes the oldest published value, reports whether
there was a value, and returns cumulative loss even when empty. Publication drops
the incoming record if the ring is full or a reader holds its lock; the loss
counter saturates at `Unsigned_64'Last`. A poll does not wait for future records,
and an empty poll is not an end-of-stream or quiescence assertion. Serialize
operations on the same public observer, and subscription against Image Close.

Each copied value has its own reason, attempt flag and `Release_Result`, with
the full unsigned provider Return when present, including `UINT32_MAX`.
`No_Operation` and no attempt describe a null delivery; no attempt with
`Uncertain` describes an existing checkout the bridge could not safely return.
Refusal and exception do not establish hand-back. `Image_Cleanup` is always
`Not_Observed`: this is not a detach or shutdown receipt. Explicit `Close` and
`Close_With_Result` on leases do not publish automatic observations. No address,
frame bytes, provider identity or timestamp is exposed. FIFO orders publication,
not provider arrival; two identical outcomes are still separate records.

The observer owns neither the Image nor any Session, Buffer, host allocation,
callback or provider library. The producer holds only a weak queue reference,
briefly locked to copy a value. Buffered records survive Image and Session Close.
Disposal discards that observer's records and does not affect work. A replacement
observer starts empty. Attribution follows the release obligation, while the
recipient is the observer subscribed **at publication**. Thus a release already
in flight can publish to a replacement; no old records are replayed.

## Release-path audit

| Origin | Checkout and attempt | Definitive observation |
| --- | --- | --- |
| Native copy receive and Ada `Image.Receive` | The copy is not a checkout; the dequeued native Buffer is. Size-only/short receive does not dequeue or release. | `Owned_Copy`, at the actual executor call; existing copy status is unchanged. |
| Private snapshot cleanup | Ada conversion/copy failure or lease construction unwind returns the private snapshot, if one was acquired. | `Snapshot_Cleanup`, at the executor. No event when no owner was acquired. |
| Callback rejection or unsupported/malformed delivery | A non-null wrapper is returned if safe; null owns nothing. Getter/header/format/range rejection is `Malformed_Frame`, generic rejection (including queue allocation failure) is `Callback_Rejected`. | Actual `Return` or throw, or no attempt when no safe admission. Null is a value with no attempt, not success. |
| Full receive queue or stopped admission | The callback owns the incoming checkout, including a callback crossing the acquisition epoch. | `Queue_Overflow` or `Admission_Stopped`; an unmatched control-only callback can instead be generic rejection. No inference from the receive counters. |
| Public Close/drain | Each still-queued native Buffer is a separate checkout. This includes ordinary frames and the opaque checkout receiver's FIFO. | `Queue_Drain`, individually at release, including draining handed off to an existing external owner. Stop alone is not evidence of a release. |
| Reentrant or deferred execution | The callback path can accept an obligation without a provider call. No additional reference to the Buffer is taken. | The reason travels in the existing reservation. Only actual execution publishes an attempted result. A terminal no-slot decision on a selected wrapper reports no attempt; merely outstanding obligations are not reported as completed. |
| Automatic lease finalization | Both frame and opaque checkout leases use the same existing close helpers. A consumed/null owner has no second obligation. | `Lease_Finalized`; explicit lease results remain separate. |
| Standalone `Host_Buffer` | Not an Image checkout, even when used as an application registration. | No new release operation or observation for the standalone owner. |

The sole authoritative `Buffer::release()` call still runs unlocked. The result
is copied under the existing callback mutex; the added queue lock is only
try-acquired by writers, never held across provider work and never acquired in
the reverse order. Reasons are scalar data carried through the existing release
executor and reserved slots. Admission, counts used for teardown, handoff,
retention, one-attempt behavior and typed Image detach are unchanged. No new
cleanup owner, provider call, retry or callback-quiescence guarantee is added.

## ABI and coverage

Exactly five additive `AMS_MEL_0.1` exports, with unchanged `libams_mel_c.so.0`:

- `ams_mel_ir_frame_snapshot_return_v1`
- `ams_mel_ir_image_checkout_lease_finalize_v1`
- `ams_mel_ir_image_release_observer_close_v1`
- `ams_mel_ir_image_release_observer_open_v1`
- `ams_mel_ir_image_release_observer_poll_v1`

The new v1 event nests the frozen release-result record, at size/alignment 24/4
with offsets 0, 4 and 8 on the qualified platform. Python ctypes and Rust sys
mirror the C ABI only. The C11, Python and Rust signatures and layout probes
remain independent of Ada. No safe Python or Rust observer API is added.

The task record changes only the native/Ada limitations for `Buffer::release`.
Both remain **partial**, mock-qualified. The Ada IR totals remain **76/84**
complete operations, 7 partial and 1 missing; **114/117** complete representations.
No existing classification, exclusion or qualification is promoted. Evidence for
ordinary Image does not extend to StackedImage header releases or unsupported
storage/profiles, or establish real-provider behavior.

## Local qualification

First attempts and reruns are kept outside the repository at
`/tmp/irmel-ada-057a-qa`. The first native run assumed a live mock pool survived
healthy Close and that uncertain Close returned OK; both assumptions were
incorrect. The test now uses the provider's lifetime log and expects the
existing consumed-owner failure status. A second run clarified that the mock
logs refusal/throw in its attempt count. The Ada first compile rejected the
Boolean iteration expression; warnings-as-errors then flagged unchanged locals.
The corrected example uses a Boolean range and constant locals where applicable.

| Gate | Measured result |
| --- | --- |
| Focused C11 Release (`ctest -R '(automatic.release\|checkout_automatic\|release_result\|checkout_result\|ir_image_detach_result)'`) | 39/39; the added malformed-delivery case then passed separately. Both frame and opaque lease result regressions passed. |
| Focused Clang 19 `address`, `address,undefined`, and `thread` (`ctest --repeat until-fail:3`) | 21/21 per profile, including shutdown wrapper controls, plus the added malformed case repeated three times per profile. ASan leak checks enabled; no race suppression. |
| Tests-disabled facade, `ctest -R '^production_shutdown_'` | 25/25 using separate IR/RF mock DSOs. |
| Public Ada example, `gprbuild` | Six production-facade modes passed: copy, finalize, saturated, checkout, unknown and throw. Two test-facade modes passed: malformed snapshot conversion cleanup and no release admission. |
| Python ABI (`python3 -W error -m unittest test_abi_ir -v`) and Rust (`cargo test --locked --offline -p ams-mel-sys --test abi --test checkout_abi`) | 44 Python, 53 Rust passed; Rust format and sys all-targets Clippy with warnings-as-errors passed. |
| Production export comparison, exact-main rebuild | 396 → 401 versioned exports, only the five listed additions and no removals; both SONAMEs `libams_mel_c.so.0`. |
| Ada formatting and documentation annotations | `make format-ada`, `make check-ada-format`, and `make check-ada-docs-changed` passed; 10 public declarations checked. A first overlapping format check reported unrelated files while the formatter was writing; the serial check and exact-main baseline passed. |
| Isolated Alire (`alr -n -C ada build`, `alr -n -C ada/tests run`) | Both passed; the test crate runs the existing smoke suite. The standalone example is covered by the direct GPRbuild invocation. |
| Pinned documentation | `docs_ci.py build` and `verify --manifest-sha` passed on `1c510b5c1a5387f6ee4fecf377cc139a704a7b04` (identical public declarations), GNATdoc 26.0.0, enhancer 0.1.8; 5,837/5,849 documented elements and 130 informational warnings. The first verify omitted the installed GNATdoc prefix and was rerun with it. |
| Single `make check` | Native contract suite **1,653/1,653** and production shutdown **25/25** passed in isolation. The aggregate stopped at the existing build-tree isolation check: it looks for `flags.make`, absent in the isolated Ninja test tree. Separate inspection of Ninja and fresh Unix Makefiles configurations confirmed the test-only define is present only in the test profiles. No repository test was weakened. |
| Direct `make test-ada` after the aggregate stopped | The native/Ada smoke and public examples ran through the final Image Disable check. Editing the script during this run caused a late shell parse error; the stable script passed `sh -n`, and its final commands and both added failpoint modes were executed separately. |
| Strict data validation and exact-main delta | `python3 scripts/check_mel_api_coverage.py` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed: only two limitations changed. Source-integrity and documentation CI policy tests passed. |
| `make test-policy` controls | Pinned IR controls **103/103**. The first integrated control run passed **115/117**: one source-copy test caught a concurrent example/checkpoint edit, and one exact Rust import count still expected 396. The source-copy control passed on stable candidate and exact main; the import-count control passed with the new exact count of 401 and unchanged identity checks. Only the two affected controls were rerun. |

Independent technical review should check authoritative publication and its
separation from the teardown predicates, especially deferred admission versus
actual execution. No automated review, approval or merge is authorized.
