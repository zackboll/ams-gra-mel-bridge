# IRMEL-ADA-052 — Safe Buffer address observation

## Pinned contract audit

IR MEL commit `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`,
[`include/irmel/library/irmel-types/Buffer.h`](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/blob/8d9224519f12b44e0b28815755c56a32a28d24a0/include/irmel/library/irmel-types/Buffer.h#L27-L72),
blob `e98b1f84aa55aea128f01ee10da2d893290143b9`. The vendored header
and independently pinned declaration catalog agree on the blob identity.

| Item | Source and treatment |
|---|---|
| Original allocation capacity | The bridge fixes the size of a zero-initialized byte vector before `init(void*, size_t, int64_t)`. Its size, not the provider's reported size or the vector's reserved capacity, bounds copied storage and address observations. |
| Buffer start | `getBufferAddress() const` returns `void*`. The existing `Properties` reports equality with the original base; `Observe_Addresses` separately classifies the actual getter result and preserves a valid interior byte offset. |
| Image start | `getImageAddress() const` independently returns `void*`. The new observation classifies that value relative to the same original allocation, not relative to the provider's Buffer start. |
| Reported size | `getSize() const` returns a signed `int64_t`. Existing `Properties` preserves it verbatim, including negative values or values larger than the allocation. It is not an address bound or an image extent. |
| Initialized and reported context | `init` takes a signed `int64_t`, and `getContext() const` independently returns a signed `int64_t`. Both remain separate in `Properties`, even if they differ or are negative. The upstream description mentions an address; its declared type is not a pointer and the bridge does not reinterpret it. |

## Safe Ada contract

`AMS.MEL.IR.Buffer.Observe_Addresses` returns an ordinary, copyable
`Buffer_Addresses` value with independent `Buffer_Start` and `Image_Start`
observations: `Null_Address`, `In_Owned_Storage`, or `Outside_Owned_Storage`.
`Byte_Offset` returns the exact zero-based byte offset only for an in-storage
start; it raises `Constraint_Error` otherwise. Offset zero denotes the first
byte, and capacity minus one denotes the last. The one-past address is outside
even though an empty copied storage operation at that offset is valid. Neither
provider address is dereferenced. The native comparison checks the numeric
lower bound before subtraction and does not form `base + capacity`. This is a
location comparison for the supported flat host ABI, not a proof of pointer
provenance, address lifetime, alignment, format, stride, image length, or safe
access through the provider pointer. Outside starts retain no identity or offset.

Observations are published only when both getters and conversions succeed. An
owned observation remains a location value after ordinary Buffer closure; it
does not keep any storage, owner, or provider alive. The standalone `Host_Buffer`
remains limited. The new call refuses a closed owner, active/in-progress/uncertain
registration, or an outstanding provider shared owner. It participates in the
existing reconciliation after successful unregister but does not unregister,
retry failed provider calls, establish callback quiescence, or release a
checkout. Consumers must still externally serialize Buffer operations and
lifecycle. `Buffer_Properties`, `Properties`, `Read_Storage`, and `Write_Storage`
retain their existing behavior. Explicit `Close` and non-raising finalization
continue to retain the native graph when cleanup cannot safely proceed.

The [compiled public-only example](../ada/tests/src/ams_mel_ir_buffer_address_example.adb)
uses the production facade and synthetic mock provider under `make test-ada`.
It closes the Buffer and Session before reading the two saved offsets.

## ABI decision

The old `ams_mel_ir_buffer_get_info` record cannot carry both classifications
and offsets without changing its layout or overloading fields. One additive
`AMS_MEL_0.1` export, `ams_mel_ir_buffer_observe_addresses_v1`, writes a separate
versioned record with two `uint64_t` offsets and two `uint32_t` classifications.
The C record uses zero for inactive offsets; Ada does not expose them. No output
record bytes are written on failure. The old symbol, its 40-byte LP64 record,
all other existing export signatures, and the SONAME remain unchanged. The new
record is 24 bytes (LP64 alignment 8; offsets 0, 8, 16, 20). Python ctypes and
Rust sys mirror the C declaration and test layout only; neither safe API changes.

## Coverage decisions

On integrated main, Ada IR has 76/84 complete operations, 7 partial and 1
missing; 114/117 representations are complete. `getBufferAddress() const`
remains partial: it now preserves exact location for a bounded host subset but
does not expose generic pointer identity or storage. `getImageAddress() const`
independently remains partial: it adds the image start's host offset, not an
image span, format, layout or access right. These four native/Ada decision
updates are limit and evidence revisions only. No coverage credit changes for
release, generic Config attachment, Control detachment, ordinary or stacked
image delivery, GPU/RDMA storage, or the Rust/Python safe surfaces.

The integrated evidence resolver now accepts a separately scoped secondary ABI
for a direct partial native operation. Here it verifies that the frozen
`get_info` definition still calls each exact pinned getter, alongside the
new primary ABI. This keeps already-reviewed Python `info()` evidence valid
without claiming that Python exposes offsets. Missing scopes, duplicate paths,
and a compiled but unrelated storage ABI are rejected by negative controls.

## Qualification ledger

All Buffer address fixtures are deterministic and synthetic. The C regression
compares the observation to test-provider logs of the actual getter returns;
the bridge contains no fixture dispatch. Ada tests exercise value conversion,
inactive-offset rejection, existing storage operations and ownership restrictions.
No hardware, Squall, real provider, or whole-repository TSan qualification is claimed.

Base: `245ee83e695e2aa531852f734a5e771d6baf8ba4`, including #347 at
`b302f259b73dbacbcb29e21670a5c4831878fad3` and Python checkout #343. Open
native QA #341 touches C2 metadata and shares the CMake file, not the Buffer
target or implementation. No changes were made to either PR's branch.

| Command or gate | Result |
| --- | --- |
| `make test-native` | 1,470/1,470, including nine new address cases. |
| `make check` | Passed in an isolated checkout: build-tree isolation, native suite, formatting, full Ada smoke and public example, and final newlines. |
| `alr -n -C ada build`; `alr -n -C ada/tests run` | Both passed after serializing native builds. Alire smoke includes the Buffer regression. |
| Clang 19 ASan, ASan+UBSan and TSan, `ctest --repeat until-fail:3` | 18/18 cases × 3 per build, focused on `ir_buffer_addresses_` and registration retain/reentry callbacks. Both ASan builds used `detect_leaks=1`; no suppression. |
| Production Release: `AMS_MEL_BUILD_TESTS=OFF`, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`; `ctest --output-on-failure` | 22/22 shutdown cases. Separately linked strict C11 `-O2 -DNDEBUG` regression against that facade: 9/9 address cases. |
| `nm -D --defined-only`, `readelf -d`, strict C11 `_Generic` and record layout probes | 384 → 385 versioned exports, exactly one addition; `libams_mel_c.so.0` unchanged. Old and new Buffer layouts verified by C, ctypes and Rust sys. |
| Rust workspace `cargo test --locked --offline --manifest-path rust/Cargo.toml --workspace`, rustfmt, and Clippy with `-D warnings` | 1,176 passed, 19 ignored, zero failures; formatting and lint passed. |
| Python `python3 -W error -m unittest discover -s python/tests -v` and `compileall` | 1,437 run on the final native fixture snapshot, two failures in existing suites. Both Buffer ABI tests pass, and compileall passes. `stacked-keepalive-throw` aborted in 8/12 focused main runs and 12/12 candidate runs; `finalize-observer` CameraProtect segfaulted in 1/12 in each. Both reproduce with main's unchanged native/provider sources and are not counted as passes. |
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed` | Passed; five public declarations inspected, zero annotation gaps. Standalone production-linked example printed `Image start byte offset: 7`. |
| `python3 scripts/check_mel_api_coverage.py`, `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed. Four limitation changes; no regressions, denominator, exclusion, promotion or qualification changes. |
| `make check-mel-api-coverage`; `make test-policy` | Passed on stable sources; integrated coverage included 103 historical IR controls and 87 MEL controls. |
| Pinned GNAT 16.1.0, GNATdoc 26.0.0, enhancer 0.1.8: `docs_ci.py build` and `verify --manifest-sha` | Both passed on detached implementation `97953db081e6bd7c65eacf137e8128e1cfae9568`. Manifest `680f2cc9eac541e3e294092b38db4f1b260916f48e913c69fb6c4eee7505941b`; 3,446 files, 5,703/5,715 documented elements, 125 informational warnings. |
| `make test-docs-ci`, source integrity, final newlines, `git diff --check` | Passed; 827 vendor files and eight workflows verified. Vendor tree unchanged. |

First-attempt results were retained: the interactive tool time budget expired
during the first formatter launch; a logged formatter run succeeded. Initial
annotation checks rejected the public variant, then required a field tag for
the private discriminant. The first ASan and ASan+UBSan runs flagged the
permanently retained fixture's graph; the final test verifies refusal, explicitly
drops the test-provider reference, and verifies ordinary closure without disabling
leak detection. Rust initially failed the stale 384-export assertions. The first
Python run failed the legacy layout probe output contract and the existing
StackedImage subprocess; legacy probe output is now unchanged by default.
Early coverage checks rejected unreviewed declarations, stale shared scopes and
the unrecognized second native ABI before the corresponding evidence was added.
The first full coverage/policy runs also crossed an Ada specification edit and
correctly reported a stale checkpoint; the three affected controls passed when
rerun against the stable tree. The first `make check` and overlapping Alire
test run failed at link while the shared native build directory was being
recreated. A separate direct smoke invocation exercised the Buffer regression
but could not run its later Scheduling subprocess until all Ada mains were built.
The first docs wrapper selected a development enhancer rather than pinned 0.1.8;
the second was invalidated by a concurrent HEAD change. The next run used a
detached source tree and the pinned tools and passed. No test, coverage or sanitizer
exception was introduced to accept the feature.
