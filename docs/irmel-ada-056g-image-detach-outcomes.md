# IRMEL-ADA-056G — Typed ordinary Image detach outcomes

`AMS.MEL.IR.Close_With_Result (Image_Stream, Detach_Result, Detach_Observation)`
observes the existing Image Stop/Close and physical cleanup paths, using the
[shared result and ticket](irmel-ada-056-detach-outcomes.md). It adds no provider
call, wait for provider work, cancellation, or retry. The ticket owns only
synchronization and copied values. Polling reads the latest snapshot, bounded
Wait may return a pending snapshot, and disposal does not affect cleanup.

## Attribution and ownership

| Image lifecycle at Close | Result attribution |
| --- | --- |
| Close initiates physical cleanup | Reports that physical call's exact unsigned Return or exception and separate aggregate cleanup. |
| Stop finished with successful detach before Close | Consumes the owner, reports `Not_Attempted`, and reports the prior terminal cleanup status without replaying its Return. This also applies if detach was successful but Stop's aggregate cleanup failed. |
| Stop failed to detach before Close | Close may explicitly retry through the existing path; the result describes the new attempt. No automatic retry is added. Image's legacy Failed lifecycle can still make aggregate cleanup fail even when this retry returns Success and consumes the owner. |
| Physical cleanup already in progress at Close | Close joins through the existing cleanup condition variable. If no new attempt takes place, the result describes the still-active cleanup that Close joined, even if its Return was already known to the cleanup thread. If the legacy Close path retries a joined failure, only the retry is represented. |
| Stop is logical; a lease, admitted request, or acquisition transition defers cleanup | Close adopts the existing obligation. If cleanup finishes before Close's owner decision, Close returns that result directly. Otherwise the consumed owner returns a pending ticket that follows the same obligation to completion. |
| An application Buffer registration is still unresolved | `Owner_Rejected`, `Not_Attempted`, with owner and frames unchanged. |

The callback mutex and `cleanup_in_progress`/`cleanup_done` order capture,
handoff, dispatch and publication. The result preserves all 32 bits of a
provider Return, including zero and `UINT32_MAX`. An exception has no Return.
Actual Disable failures, including an earlier Image cleanup Disable failure,
are reported separately. Prior failed lifecycle operations, provider detach
refusal, and uncertain Buffer release do not by themselves set `Disable_Failed`.

Stop keeps queued frames; Close discards only unconsumed frames. Acquired
leases and host storage keep their existing validity and release boundary.
Navigation and other admitted Image operations, common Channel requests, and
counted acquisition transitions keep the existing cleanup ownership. A
reentrant Close during acquisition transfers queue disposal as well as cleanup
to the transition. Callback-side releases may publish uncertainty but never
take physical teardown ownership. Metadata gates, payload copy and callback
drain remain where they were. Uncertain release can prevent detach entirely
(`Not_Attempted`, `Cleanup_Retained`); uncertainty detected after a successful
detach preserves `Returned(0)` while reporting retained cleanup and storage.

The result is not a ledger of Stop attempts or transition events. It does not
turn a retired child, a lost cleanup handoff, or provider work that never
completes into a new cleanup owner. A known bookkeeping failure can yield
`Uncertain`; an outstanding operation with no eventual completion can leave a
ticket pending. A provider Return does not prove Buffer release, Session
shutdown, provider unload, or provider-wide callback quiescence. The existing
Frame_Lease and Checkout_Lease Buffer release-result APIs are unchanged.

## ABI and completeness

Against refreshed `main` at `9149fe6f77a91e7e3c8f2839138a23f8b42c1187`
(merged #371), `nm -D --defined-only` reports **395 → 396** production
`AMS_MEL_0.1` exports. The only addition is
`ams_mel_ir_stream_close_with_result_v1@@AMS_MEL_0.1`. The fixed detach
record, existing signatures, symbol versions, and `libams_mel_c.so.0` SONAME
are unchanged. C11, private Ada, Python ctypes, and Rust sys use the existing
record and opaque ticket types. No safe Python or Rust API is added.

The pinned IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0` declares
required `Return Control::detachChannel(std::shared_ptr<Channel>)` in
`Control.h` (blob `3f0bb20294374e37d88ea636c089d92bfab1d7a8`).
`CommonIR_MEL.h` (blob `0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`)
defines `Return : uint32_t`, with Success, BadPointer, Fail, NotSupported and
NotImplemented. It does not define detach-specific side effects, retry safety,
or callback retirement. See the [pinned Control audit](irmel-ada-054-control-contract.md).

All seven typed owners now expose immediate and deferred results in their
supported profiles: ordinary Image (`Image_Stream`, control-only and supported
acquisition), StackedImage (listener-free and bridge header-listener), C2,
Health Status, Instrumentation, Scheduling, and Track. Control-only Image
does not acquire images, but its pinned Config still installs the bridge's
listener to handle unsolicited callbacks safely; it is not an arbitrary
null-listener profile. The bridge uses the original Control and channel
identity. It does not accept independent or foreign Control/channel pairs,
provider-owned channels acquired outside the bridge, arbitrary null/custom
listener alternatives, full Stacked acquisition through the header listener,
or the two alternate Track Config flags. Open rollback and plain Stop do not
publish typed receipts. None of these omissions is filled by a family count.
Native and Ada `Control::detachChannel` remain **partial**, mock-qualified;
only their limitation descriptions change. No denominator, exclusion,
qualification class, or unrelated classification changes.

## Coverage reconciliation

The unmodified #371 merge failed both offline coverage validation and the
exact-main delta before this implementation: `irmel-ada-056f` and `rust-ir-051`
had conflicting checkpoints for `mock:namespace.MockTrackChannel`. #370's
Rust witness used the original CandidateObject fixture; #371 changed only
the disjoint `enable()` branch for its Track detach example within that mock
class. The class is unchanged by 056G. Its source checkpoint joins those two
tips and carries their exact affected-ID union, without importing any new
classification. The historical delta path is restricted to the exact #371
commit/tree, both immutable review records, the matching class digest, and
that one source join. It does not import the candidate's Image decisions into
the comparison base. No historical record, scope lock, or generated report
is changed. Independent review should check the source join as well as Image
lifecycle behavior; matching a digest does not establish qualification.

`MEL_BASE=origin/main make check-mel-api-coverage-delta` reports two limitation
changes and zero promotions, regressions, qualification, denominator or
exclusion changes. Native and Ada IR each remain **76/84 complete**, with 7
partial and 1 missing, **114/117** complete representations and **56/56**
complete inherited exposures. Shared evidence uses MEL-INTEGRATION-001
CMake/mock/header/private-declaration scopes and existing Python `decl:` and
Rust `abi:` scopes.

`make test-policy` passed, including `make check-mel-api-coverage` (**103**
IR controls and **116** MEL controls), the source-only Track reconciliation
negative controls, and the documentation and Bootstrap policy groups.

## Local qualification

Worktree: `/home/zboll/git/ams-irmel-ada-056g`; logs and independent build
trees: `/home/zboll/git/ams-irmel-ada-056g-qa`.

- Compiled C11 cases cover invalid/absent owners, both immediate profiles,
  full-width and named refusals, provider throw, Disable failure, explicit
  retry, completed Stop, registration guards, queued disposal, lease and
  request cleanup in both orders, active Stop cleanup, reentrant Disable,
  retained release, observation disposal, and exact Return through a later
  failure. The retained cases explicitly assert shutdown timeout and use the
  existing exact-case retention policy; the healthy cases assert shutdown OK.
- `make format-ada`, `make check-ada-format`, and `make check-ada-docs-changed`
  passed; one new public declaration was checked. The production-linked
  public example passed, exercising immediate and lease-deferred Image via
  the shared result and independent Buffer release result.
- `alr -n -C ada build` and `alr -n -C ada/tests run` both passed on the
  isolated implementation checkout `70fa73a1`.
- On that same commit, `docs/tools/docs_ci.py build` and `verify --manifest-sha`
  passed with GNAT 16.1, GNATdoc 26.0.0, and the pinned enhancer 0.1.8. The
  manifest SHA-256 was `299c4e950e9b24e234bd3167e9cdb54827b295aa0b44fb0bd180145b0932e89e`.
  The first attempts rejected the system GNAT and a development enhancer
  installation respectively; neither check was bypassed.
- `python3 -W error -m unittest discover -s python/tests -p test_abi_ir.py -v`
  passed **43/43**; `cargo test --locked --offline --manifest-path
  rust/Cargo.toml -p ams-mel-sys --tests` passed **72/72**; `cargo fmt
  --manifest-path rust/Cargo.toml --all --check` passed.
- Focused Clang 19 ASan, ASan+UBSan and TSan used separate Debug trees and
  covered 28 cases (new Image cases, C layout and release-result). ASan and
  TSan re-ran only the affected request refusal after changing that fixture
  to the existing held promise; the rest of each focused run was retained.
  ASan+UBSan passed 28/28 after correcting the runtime loader path to Clang's
  `lib/linux` directory. No sanitizer or leak check was disabled.
- The first Ada compile rejected a primitive operation with two tagged
  operands. The public types and overload profiles remain limited private;
  observation now uses a private controlled component so its finalization
  and all six existing clients keep the same ownership behavior. The first
  formatting retry caught a malformed C2 argument replacement, fixed before
  the successful format and compile.
- The first focused C run exposed an incorrect mock Buffer descriptor,
  a post-unload pool query, and missing exact-case retention declarations.
  The second run caught a fixture write to registered storage, which the
  existing API correctly rejects. The final tests use the mock's required
  descriptor, record release order before detach with the existing lifetime
  log, and preserve the shutdown wrapper. TSan also caught a joinable mock
  Navigation producer in the deliberately retained refusal path; the held
  promise avoids introducing that fixture thread, without changing production
  behavior. The original failures remain in the qualification logs.
- The single `make check` run passed build-tree isolation, **1644/1644**
  native tests, **25/25** tests-disabled production shutdown cases (including
  the Image, retained Image Buffer, unpacked, Float32 lease and worker paths),
  **103/103** pinned IR controls and all Ada runtime suites/examples. Its
  final source check rejected a missing newline in this note; only the
  newline and Git whitespace checks were repeated after fixing it.
