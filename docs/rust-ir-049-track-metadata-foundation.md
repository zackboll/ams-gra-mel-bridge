# RUST-IR-049 — Track metadata receiver foundation

## Coverage and operation trace

The starting point is `add665b5e85594e5be14a67f195f0eafcb7935a7`, the merge of
NATIVE-QA-006 (#351), tree `e6635346da8a9041d5f43704cecea13fab245273`.
RUST-IR-045 through -048 establish all 8 inherited operations. The strict
inventory starts at 0/6 complete Track-specific and 8/14 complete overall.

`TrackChannel::open_metadata` calls `ams_mel_ir_track_metadata_open` once. The
native function registers `IRSTTrackReport`, `CandidateObjectMessage` (only
when advertised), `RequestSystemTrackData`, then
`CandidateObjectPreProcMessage`. Both optional callbacks accept
`NotSupported` without failing Open; other non-success results abort
registration. The ABI exposes no separate optional registration result. In
particular, successful Open is not evidence that request registration took.
The required report and the other applicable callbacks are not optional from
the Rust caller's point of view. There is no independent request subscription.

`TrackMetadataStream::receive` uses native `_receive`, then the frozen
`_event_view` (v1), which carries the request and the exact kind for all four
families. The owned snapshot preserves `getSystemTime().count()` as `i64`
nanoseconds (no epoch inference), and `getCommandID()`, `getRequestId()` and
`getTrackId()` independently as `u32`. This is inbound metadata, not a
`RequestFor` or an instruction to send a response. No response processing,
implicit correlation or Track-specific outbound API is added.

The other three known tags return `TrackMetadataEvent::Unsupported(kind)` at
their original position in the FIFO. The payload has been dequeued and is not
recoverable through this owner. Unknown tags return `ProtocolInconsistency`
and release the event. Neither outcome changes callback counters. Counters
cover the entire native FIFO, and even unconverted events occupy slots and
can contribute to queue saturation. No per-family filter, Rust queue, callback
bridge, thread or lifecycle state machine is added.

The [declaration record](coverage/changes/rust/ir/rust-ir-049.json) qualifies
the four-field value as complete under `mock_profile`. The specific operation
is partial under `mock_profile`: the request is received completely when
registered but the shared receiver cannot select it or report an optional
refusal separately. Counts remain **8/8 inherited, 0/6 Track-specific
complete (one partial), 8/14 complete overall**. No coverage is granted to
other Track metadata families or outbound operations.

## Ownership and cleanup

The receiver is a unique `!Send`, `!Sync`, `!Clone`, `!Copy` consumer, not a
strong Session/channel owner. Rust uses the existing release guard for
`_close` and `_event_close`. It captures diagnostics before cleanup, frees
unexpected partial outputs and releases each event on view or conversion
failure. Explicit `close` reports native errors, disarms the handle before the
call, and does not retry an uncertain release. Drop is best effort. Receiver
Close deactivates consumption only; it does not unregister or promise callback
quiescence. Synchronous delivery during Open is supported. If native admission
already consumed the one-shot, neither failure nor Close permits reopening.

Channel Close stops callback admission and leaves the queue drainable; the
public Session owner may close first without stopping a still-open Track
channel. Native teardown and provider residency continue to obey outstanding
Buffer and request obligations. An empty active queue returns `Timeout` even
for a zero-millisecond poll; empty stopped and failed queues report the native
terminal error instead. The observer and copied values can outlive the native
provider graph. `shutdown` is the retirement fence, not receiver Close.
Inherited communications metadata keeps its independent native receiver.

The [public example](../rust/ams-mel-ir/examples/track_metadata.rs) forbids
unsafe code and uses the compiled mock's synthetic mixed FIFO. It prints
snapshots only after Track, receiver and Session Close and successful shutdown.

## Qualification

All runtime evidence here uses the separately compiled mock provider and
synthetic values. No real provider, Squall deployment or hardware was tested.

| Check | Result |
|---|---|
| `make test-native` (GCC Debug) | 1,522/1,522 passed. A subsequent Track, Buffer, common metadata and retirement CTest selection passed 106/106. |
| `cargo test --locked --offline -p ams-mel --test ir_track track_metadata` | Four parents drive 12 watchdog-bounded child scenarios; 25 additional GCC Debug repetitions passed (300 children). |
| `cargo test --locked --offline -p ams-mel-ir --lib ir_track::metadata` | Three private tests qualified integer extrema, partial-open ownership/diagnostics and event release on malformed output or unknown tag. |
| Clang 19 Debug native ASan/UBSan | Four Track contracts passed with leak checking; metadata and request contracts passed 10 repeats each; the wider affected selection passed 103/103, excluding intentional-retention cases. |
| Rust tests against Clang ASan/UBSan native facade/mock; Rust ASan with GCC Debug native facade/mock | All four focused public parents and all three private tests passed per profile. The native runtime was preloaded only for the Rust test executables. Rust ASan used `RUSTC_BOOTSTRAP=1 RUSTFLAGS=-Zsanitizer=address` on `x86_64-unknown-linux-gnu`, not an instrumented standard library. |
| `cargo fmt --all -- --check`, `cargo check --locked --offline --workspace --all-targets`, `cargo clippy --locked --offline --workspace --all-targets -- -D warnings` | Passed. Rustdoc passed workspace `-D warnings` and `-D warnings -D missing-docs` for `ams-mel-ir` and `ams-mel`. |
| Production GCC Release, independent base/candidate CMake directories | 22/22 `production_shutdown_` tests each. `cargo run --release --locked --offline -p ams-mel-ir --example track_metadata -- <compiled-mock-path>` passed with the production facade, including 10 additional runs. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed. The tool counts one transition out of `unverified` (the now fully audited value); both qualification/limitation changes are task-owned. No regression, denominator change, exclusion change, or unrelated promotion. |
| `make check` | Passed: native build-tree isolation, 1,522 native tests, Ada formatting and regressions, final newlines and Git whitespace. |
| `make test-rust` | Passed: 1,522 native tests, 1,189 Rust tests and doctests, 19 ignored test entries (including separately driven subprocess entry points). This includes all four negative owner trait doctests. The public Track/common/Buffer/shutdown subset also passed 46 tests; the four focused public parents passed independently with Cargo `--release`. |
| `make test-python` | First run: one CameraProtect subprocess segfault and six Scheduling subprocess loader failures while `make check` was rebuilding the test tree. Rerun with `make -o test-native TEST_TREE=<isolated snapshot> test-python`: 1,502/1,502 passed, including byte-compilation. |

The Clang native flags were `-fsanitize=address,undefined
-fno-omit-frame-pointer -shared-libasan` with the matching runtime and
`UBSAN_OPTIONS=halt_on_error=1`. The startup probes for ASan/UBSan and TSan
worked; no TSan regression campaign is claimed. The initial Rust sanitizer
launches (preloading into Cargo itself or placing the runtime after another
DT_NEEDED library) did not qualify any tests; the executable-only preload did.
No sanitizer suppressions were used. The initial Rust integration attempt
used a fixture that refuses inherited communications registration; the final
test uses the existing `registration020-track-metadata` fixture, with both
receivers active and separate observations across Buffer register/unregister.
The three excluded native retention controls separately passed with leak
checking off; they are not clean-retirement evidence. The original GCC focused
CTest run also overlapped the test tree rebuild and was not counted; the
sequential rerun passed. The unchanged `origin/main` Python CameraProtect
`finalize-observer` subprocess reproduced the initial segfault 7 times in 75
attempts with the isolated unchanged native artifacts. This was not corrected
or treated as Track evidence.

Production libraries were byte-identical (`cmp`); `readelf -dW`,
`readelf -VW` and `nm -D --defined-only --with-symbol-versions` confirmed
SONAME `libams_mel_c.so.0`, matching version information and **391** versioned
exports. ELF SHA-256:
`d8d3a117fab8f9351bd4a154907a39d25e71d31394270186e0513a7f21e329fc`.
The native input, public C ABI, Rust sys, Ada, Python, vendors and hosted CI
policy are unchanged. The coverage ledger SHA-256 is
`480fbe59084d546f96fb3ba598975688a8c9116a4a1fa3f2705909eacfe36bad`.
Two `make generate-mel-api-coverage` runs produced ten identical reports;
the sorted report checksum manifest SHA-256 is
`65325c6a9f25d29aac7d03a7c5125f7594cd40a2ae657442022fb89864f97040`.

Full `make check-mel-api-coverage` passed on the clean detached baseline.
The candidate strict generator and exact-base delta passed with only the two
intended declaration changes. The pinned documentation qualification uses
GNAT 16.1.0, GNATdoc 26.0.0, GPRbuild 26.0.0, enhancer 0.1.8 and Rustdoc 1.98.1:
`docs/tools/docs_ci.py build` followed by `verify --manifest-sha` in a separate
worktree and artifact directory. The PR handoff records the exact commit,
integration tree, final gate results and manifest digest (the manifest binds
the commit, so its digest cannot be embedded in that same commit).
