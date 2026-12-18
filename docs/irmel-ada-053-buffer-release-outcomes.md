# IRMEL-ADA-053 — Buffer release outcome observability

## Pinned consumer contract

IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`:

- [Buffer.h](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/blob/8d9224519f12b44e0b28815755c56a32a28d24a0/include/irmel/library/irmel-types/Buffer.h),
  blob `e98b1f84aa55aea128f01ee10da2d893290143b9`: required `virtual Return
  release() = 0`. A Buffer delivered through an image-produced callback must
  be released so the library can reuse it. That is not a release obligation
  on a standalone `getBuffer`/`init` object. The declaration gives no retry
  contract after non-success and no callback-thread affinity guarantee.
- [CommonIR_MEL.h](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/blob/8d9224519f12b44e0b28815755c56a32a28d24a0/include/irmel/library/irmel-types/CommonIR_MEL.h),
  blob `0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3`: `Return` has fixed
  `std::uint32_t` backing. `Success`, `BadPointer`, `Fail`, `NotSupported` and
  `NotImplemented` are 0–4. All other bit patterns are preserved without
  interpretation beyond non-success, including `UINT32_MAX`.
- `ImageListener::onImage` and `StackedImageListener::onImageStack` deliver a
  `shared_ptr<Buffer>`; the latter separately returns a listener `Return`.
  Neither the listener return nor a wrapper destructor is an individual
  `Buffer::release` result. See the [pinned inventory](reference/irmel-upstream-api.json)
  and [release executor audit](corrective-provider-buffer-release-handoff.md).

## Release-path matrix

| Path | Genuine checkout? | Invokes `Buffer::release()` / automatic return | Individual return and cleanup | Uncertain ownership |
|---|---|---|---|---|
| `Buffer.Host_Buffer.Close` | No. Owns standalone provider Buffer and bridge host storage. Registration does not make it a checkout. | No. It destroys the standalone owner after registration reconciliation and only with no extra provider reference. | No release result. Closure may fail without consuming the native owner. | Keeps the standalone owner/storage/provider when closure is unsafe. |
| `Image.Checkouts.Checkout_Lease` | Yes. Owns the exact opaque callback wrapper transferred from the control-only Image FIFO. | Explicit closure or non-raising finalization submits the wrapper to the existing release executor. | `Close_With_Result` captures only this checkout. No Image teardown is run by this path. Legacy `Close` still raises on failure and has the legacy ambiguous diagnostic sentinel. | Refusal/throw/no safe admission can consume the public lease without handing back the checkout. Retains the exact wrapper and graph by the existing policy; never retries. |
| `Image.Frame_Lease` | Yes. Owns the snapshot with a checked-out internal or registered application host buffer. | Explicit closure or non-raising finalization uses the same snapshot-close and release path; the borrowed span is invalidated on consumption. | `Close_With_Result` captures only the original release plus a separate Image cleanup observation. Legacy `Close` retains its combined failure behavior. | The existing graph/storage retention and deferred final-child teardown remain in force. |
| Owned `Image.Receive` snapshot and Image copy receive | Temporarily, privately, during receive; the published Ada frame is a copy, not a lease. | The temporary snapshot is closed automatically after copy/conversion (also on unwind). Copy-out C receive also returns the buffer internally. | No public per-buffer result. Ada's private owned-snapshot helper discards the close status; the C copy path has its existing aggregate error behavior. | Uses the same native release executor/retention; the independent Ada copy is not an ownership or cleanup token. |
| Automatic Image callback rejection, reentry, and queue drain | Sometimes. Null is not a checkout, and some deliveries cannot be safely admitted for release. | Automatically returns wrappers when safe, including when the receiver closes; reentrant callback returns may be queued for the existing executor. | Existing counters/aggregate status only. This task does not relabel deferred calls as synchronous releases or attach their results to the explicit lease. | Quarantines uncertain wrappers according to existing reserved-slot and fail-stop rules. |
| StackedImage header listener | Yes for admitted `onImageStack` callback Buffers, but no public pixel lease. | `StackListener::onImageStack` returns the Buffer via its existing listener path, independently of accepting the copied header; reentrant callbacks can leave an obligation for its executor. | No individual public result. The callback's `Return` is a header-delivery result, not the raw Buffer return. | Refusal/throw and unsafe registration/teardown overlap retain the graph and exact return slots. No change to StackedImage. |

## Ada result and ABI

`Image.Close_With_Result` and `Image.Checkouts.Close_With_Result` return a
copyable `Image.Release_Result`: `Released`, `Provider_Refused`,
`Provider_Exception`, `No_Operation`, `Local_Rejection`, or `Uncertain`.
`Has_Provider_Return` distinguishes absence from *every* numeric value;
`Provider_Return` raises `Constraint_Error` only if there is no value to read.
`No_Operation` includes an already-consumed lease and does not replay a prior
result. `Local_Rejection` leaves the lease untouched and corresponds to native
argument validation; normal type-safe Ada calls supply usable output storage
and have no public means of forging invalid native slots. A retained checkout
that could not safely be submitted gives `Uncertain`, not `No_Operation`.

`Image_Cleanup` is separately `Not_Observed`, `Deferred`, `Succeeded`, or
`Failed`. `Deferred` includes outstanding ownership that may never be
resolved. `Not_Observed` also covers a still-usable stream, an application
registration that prevents teardown, or checkout closure, which does not run
the Image cleanup path. This is a snapshot of the cleanup path at close, not
a promise or future that updates once a sibling closes. In particular a zero
provider Return can coexist with `Failed` (e.g. subsequent detach refusal)
or `Deferred` (e.g. a live sibling). No value attests Session shutdown,
provider unloading, callback quiescence, or physical hardware behavior.

The old checkout ABI collides at `UINT32_MAX` and the old snapshot ABI combines
release and cleanup status. The additive `ams_mel_ir_image_checkout_lease_close_v1`
and `ams_mel_ir_frame_snapshot_close_v1` use one fixed C11 record (four `uint32_t`
fields). Their status reports whether the observation was produced, not whether
the provider accepted release. A local ABI rejection leaves both the lease and
result unchanged. The legacy symbols, signatures, data layouts, diagnostics and
SONAME are unchanged. Both versions consume through shared close helpers; release
admission, retry policy, lock ordering, finalization, and teardown predicates
are unchanged. Python ctypes and Rust sys mirror the additions privately/raw;
their safe interfaces do not change.

The [compiled public-only example](../ada/tests/src/ams_mel_ir_release_result_example.adb)
drives two leases with the deterministic mock, explicitly closes their Image
and Session owners, and observes `Released/Deferred` followed by
`Released/Succeeded`. It then reads both independent values after the leases
are gone. No handles or native imports are required by the example.

## Coverage and scope

`Buffer::release()` remains **partial** in native and Ada: explicit opaque and
frame lease closure preserves the exact individual return and separately
reports Image cleanup, but automatic Image return and StackedImage header
return do not expose individual results. No new Buffer acquisition, StackedImage
pixel delivery, arbitrary release, GPU/RDMA or unsupported-memory access is
provided. On `origin/main` at `6bbbfe030344ed1af2f07c4d4864215df4c84881` (PR #349),
the Ada IR report was 76/84 complete, 7 partial, 1 missing (90.48%); 114/117
representations complete. No operation or representation is promoted. The
task-owned record updates only the two limitations for this operation and
attests ABI and source evidence. Qualification is synthetic mock only.

Open-PR audit at start: #348 (Python owned snapshots) adds a Python client of
the existing snapshot flow and also edits the raw IR partition, but does not
modify the native release engine. #341 concerns C2 metadata lifetimes, not
Image Buffer ownership. No full repository-wide TSan claim is made here.

The integrated checker now accepts an explicit same-file `dispatch_chain`
for an additional partial native ABI. Each hop must name an attested source
unit, call the next named unit, and end in the pinned method call. This lets
the evidence describe the shared ownership engine rather than duplicating it
in a facade entry point merely to satisfy lexical evidence. Controls reject
missing and disconnected hops. This is source evidence, not C++ call-graph
inference or a substitute for the compiled tests.

## Local qualification ledger

The native and Ada behavior checks use synthetic fixtures only. Python and
Rust were run against an isolated copy of the test facade and its provider
DSOs. Raw first-attempt and rerun logs are kept outside the source tree in
`/tmp/irmel-ada-053-qa/`.

| Gate | Measured result |
|---|---|
| `make check` | Passed with build-tree isolation, the full native suite, Ada formatting, Ada regression and compiled examples. |
| `make test-native` | 1,476/1,476 on a detached implementation checkout. |
| Focused compiled C regression | Six new CTest cases passed: frame results (including sibling deferral and detach refusal), and opaque checkout success, documented refusal, `UINT32_MAX`, throw and no safe submission. Rejected arguments leave caller output and owner intact. |
| Focused Clang 19.1.7 ASan, ASan+UBSan and TSan | Each passed 12/12 cases with `ctest --repeat until-fail:3`, including existing concurrent and reentrant checkout cases. ASan used `detect_leaks=1`. No suppression. |
| Production Release | 22/22 production shutdown cases (`AMS_MEL_BUILD_TESTS=OFF`, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, separate IR/RF mock DSOs). Separately linked strict C11 `-O2 -DNDEBUG` checkout regression passed all four non-failpoint result scenarios. |
| Binary and layout compatibility | `nm -D --defined-only` shows 385 → 387 `AMS_MEL_0.1` production exports, no removal. `readelf -d` shows unchanged `libams_mel_c.so.0`. Strict C11 `_Generic`, ctypes, and Rust sys agree on both signatures, all result tags and size/alignment/offsets `16/4/0,4,8,12`. Existing checkout probe output is unchanged. |
| Rust workspace | `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace`: 1,177 passed, 19 ignored, 0 failed. `cargo fmt --all -- --check` and workspace/all-targets Clippy with `-D warnings` passed. |
| Alire and compiled example | `alr -n -C ada build` and `alr -n -C ada/tests run` passed in an isolated worktree, including the release regression. The production-linked public example printed `First release succeeded; Image cleanup completed on the last lease.` |
| Ada formatting and documentation policy | `make format-ada`, `make check-ada-format`, and `make check-ada-docs-changed` passed; 10 changed public declarations checked, no annotation errors. `make test-docs-ci` and source integrity passed; 827 vendor files and eight workflows checked. |
| Pinned documentation | `docs_ci.py build` and `verify --manifest-sha` passed with GNAT 16.1.0, GNATdoc 26.0.0 and enhancer 0.1.8 on `13ebf33f3963244a1eecf3149be0d5c451b0a271` (before this ledger-only update). Manifest `e09012d3cfde7b643e3016fc1c59aeeac69a0cc700686db10813029a3a5c8c85`; 3,462 files, 5,735/5,747 documented elements, 125 informational warnings. |
| Python `python3 -W error -m unittest discover -s python/tests -v` | Stable candidate: 1,438 tests run, two failing subprocess cases (`stacked-keepalive-throw`, `gc-parents`). `compileall` and 41 focused ABI and package identity checks passed. See the baseline comparisons below; the full gate is not a pass. |
| Integrated report and transition | `make generate-mel-api-coverage` at the baseline, `python3 scripts/check_mel_api_coverage.py`, and `MEL_BASE=origin/main make check-mel-api-coverage-delta`: two limitation changes only, zero status, qualification, denominator, or exclusion changes. |

First attempts are not overwritten. Ada initially failed to compile the private
record type reference; qualification fixed the package name. An overlapping
Ada bind then correctly rejected sources changed while compiling. Initial TSan
found two joinable mock producer threads stranded by deliberately retained
graphs; the fixture now delivers a fixed synchronous batch, with ownership
logic unchanged and no TSan suppressions. The first production configuration
was missing its two separate mock DSO paths and was rerun with both supplied.
Initial Rust verification with isolated artifacts lacked the linker's `.so`
symlink; the next runs found the expected tag list in the wrong probe position,
which was fixed and both layout probes rerun. Early policy/data-only checks
found missing/stale declaration checkpoints while the sources and evidence
were being edited. The first clean policy run found one stale Rust import-count
assertion (`385` instead of `387`); the count was updated and the import identity
and exact export-map checks retained. The first pinned GNATdoc
generation flagged four accessor summaries as undocumented despite parameter
and return tags. The accessors now have summaries, and those warnings no longer
appear. Initial newline validation
caught two new text files without final newlines; both were corrected.

Python first ran 1,438 tests with seven Scheduling subprocess failures
(`invalid ELF header`) during a concurrent test-facade rebuild. An isolated
rerun caught a package-layout import/source mismatch during addition of the raw
tags, and `stacked-keepalive-throw` aborted. The final focused IR ABI and package
identity checks passed 41/41 with stable source. Main's full run completed
1,437/1,437 once. Directly comparing the same child probes 12 times per tree
with immutable DSOs reproduced `stacked-keepalive-throw` (SIGABRT: main 10/12,
candidate 11/12) and `finalize-observer` (SIGSEGV: main 1/12, candidate 3/12).
The stable full candidate run also hit CameraProtect `gc-parents` (SIGSEGV).
The same probe initially passed 24/24 in both trees via direct import;
using the suite's `--child gc-parents` entry point, both trees reproduced
SIGSEGV 5/64 times with six subprocesses in parallel.
This identifies existing failures, not statistical equivalence or a waiver;
the task does not change those safe Python paths or their native operations.

## R1 — Integration with PY-MEL-047

- Reviewed release HEAD: `82f16d7e4ef5fd87e925969ba6de38f2fec5dcdd`.
- Incorporated `origin/main`: `09daacd239f44d1e3ca101dcc4cac7ca234dcaca`, the merge of PR #348.
- Integration merge: `ebadd8a507f3d127b5488a018e4c57115338aed1`, tree
  `8ad2c596451c8f251456677cd32f375c3ad10c9c`, with the reviewed HEAD first
  and refreshed `main` second. The delivery commit adds the qualification
  ledger; its exact HEAD, tree, GitHub synthetic merge identity, and hosted
  status are recorded in [PR #350](https://github.com/zackboll/ams-gra-mel-bridge/pull/350).

Git combined the raw Python declarations and both ABI test additions without
manual source changes. The Python owned snapshot code matches refreshed main.
The `native/`, `ada/`, and `rust/` trees match the reviewed release HEAD
byte for byte, including ownership, finalization, C declarations, and Ada
public API. The export set on main was unchanged by #348; the combined facade
still exports exactly 387 `AMS_MEL_0.1` symbols under `libams_mel_c.so.0`.

The first integrated coverage run rejected competing checkpoints for
`abi.h`; the same overlap affected `exports.map`, the legacy
`ams_mel_ir_frame_snapshot_close` definition, and `test_ir_stream.c`.
The [R1 source-only record](coverage/changes/ada/ir/irmel-ada-053-r1.json)
names both live predecessors and preserves their affected IDs for each unit.
Neither the original IRMEL-ADA-053 record nor either PY-MEL-047 record was
rewritten. Relative to refreshed main, the combined ledger changes only the
two native/Ada limitations for `Buffer::release()`; the Python single-band
Mono8 snapshot coverage and qualification are unchanged. Ada IR remains
76/84 complete (90.48%), 7 partial, 1 missing, and 114/117 representations
complete. No real-provider or repository-wide TSan claim is made.

R1 logs, including first attempts, are separate from the original ledger's
logs at `/tmp/irmel-ada-053-r1-qa/`.

| R1 gate | Result |
|---|---|
| `make check` | Passed: build-tree isolation, native 1,476/1,476, Ada formatting, direct Ada regression, and compiled public examples. |
| `alr -n -C ada build` and `alr -n -C ada/tests run` | Passed in the isolated Alire checkout with the byte-identical native and Ada trees. |
| Pinned documentation | `docs_ci.py build` and `verify --manifest-sha` passed on the integration merge using GNATdoc 26.0.0. Manifest `ba2d17ae33f96dd26147bc1e7a1d11ae8483198a05b3a5b7d6e0505f9061108d`; 5,735/5,747 documented elements, 125 informational warnings. The first verify (after the successful build) rejected an in-progress ledger edit; it was rerun on a clean detached checkout of the manifest commit. |
| Full integrated Python discovery (`python3 -W error -m unittest discover -s python/tests -v`) and `compileall` | Passed: 1,451 tests, including both layout probes. First complete candidate run, with immutable test facade and mock DSOs. |
| Focused Python ABI, snapshot and package layout | 61/61; the compiled-mock public snapshot example also printed `4x3 Mono8 after cleanup: a0a1a2a3a4a5a6a7a8a9aaab`. |
| Focused Python snapshot, checkout and ABI under Clang 19 ASan+UBSan | 57/57; leak detection disabled for the Python interpreter run. |
| Rust workspace (`cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace`), formatting and all-targets Clippy | Passed: 1,177 tests, 19 ignored; formatting and lint clean. |
| ABI inventory and layout | Exact comparison of the production ELF export set to `exports.map`, unchanged SONAME, strict C11/Python/Rust layout and signatures, and raw declaration inventory checks passed. Reviewed binaries were reused only where the compiled source and build definitions were byte-identical. |
| Focused native ASan, ASan+UBSan and TSan; production shutdown | Re-executed byte-identical instrumented native cases: 12/12 in each profile, three runs per case; production shutdown 22/22. |
| Coverage report and integration delta | `make generate-mel-api-coverage` on refreshed main, integrated report, and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed. Combined ledger SHA-256 `ee529afb8172467e62dd7a6fbe7c81d708e1122590d3213207be2d948fc022e3`. |
| `make test-policy` | Passed on the integrated source, including `make check-mel-api-coverage` (103 historical IR and 88 integrated MEL controls) and documentation/source policy. |

The first refreshed-main Python discovery ran 1,450 tests with one harness
failure: the `missing_symbol_rf_provider` fixture had not been built, so the
test got `LIBRARY_LOAD_FAILED` instead of `SYMBOL_NOT_FOUND`. The corrected
baseline run passed 1,450/1,450 after building the missing fixture. Both logs
are preserved. The prior release's
Python failures above are not erased or waived by the successful R1 candidate
run.

In independent R1 comparisons with immutable DSOs and six workers, 24 child
processes per case per tree reproduced these failures:

| Child case | Refreshed main | Integrated candidate |
|---|---:|---:|
| `stacked-keepalive-throw` | 17 SIGABRT | 16 SIGABRT; 1 temporary-directory cleanup error (`ENOTEMPTY`) |
| CameraProtect `finalize-observer` | 5 SIGSEGV | 2 SIGSEGV |
| CameraProtect `gc-parents` | 2 SIGSEGV | 6 SIGSEGV |

The remaining children in each row exited normally. These counts show that
the crashes persist despite the passing full candidate run, not that their
rates are equivalent. The one cleanup error was candidate-only in these runs.
