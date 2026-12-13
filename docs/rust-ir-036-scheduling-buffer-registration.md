# RUST-IR-036 — Qualify safe Rust Scheduling Buffer registration and unregistration

## Coverage and scope

| Published consumer operations | Before | After |
| --- | ---: | ---: |
| Scheduling-specific (five submissions, six metadata registrations) | 11/11 | 11/11 |
| Inherited Channel | 6/8 | 8/8 |
| Explicitly qualified | 17/19 | 19/19 |

The two new qualifications are inherited `registerBuffer` and
`unregisterBuffer`. Formal whole-channel sign-off remains RUST-IR-037. This
does not change any API signature, Rust implementation, native source, raw
binding, mock fixture, reviewed Ada classification or historical coverage
record. It covers application-owned host Buffer bookkeeping, not acquisition,
image checkout, device-address access, sensor processing or real-provider
interoperability.

The [safe example](../rust/ams-mel-ir/examples/scheduling_buffer_registration.rs)
uses `Session::open_host_buffer`, `HostBuffer`, `BufferInfo`, `BufferFlag` and
`SchedulingChannel::channel_view`. The inherited `ChannelView::register_buffer`
and `unregister_buffer` use `ams_mel_ir_channel_register_buffer` and
`ams_mel_ir_channel_unregister_buffer`. Register and unregister require a live
view of the exact native Session and attachment, while attached and disabled.
The application keeps the same unique, non-`Send` owner. Standalone Disable
preserves the association; it does not transfer ownership, detach, or stop
metadata delivery. Refused Buffer Close and typed Scheduling Close leave their
owners open.

Once provider entry occurs, even a failed call that retains no extra provider
reference leaves an obligation on the original attachment. A second Register
or takeover by another attachment cannot resolve it. Explicit Unregister on a
live view of the original attachment can reconcile; a failed Unregister leaves
the obligation intact. After **successful logical Unregister**, the provider
may still hold a reference. Repeating Unregister is then a local refusal.
Until release and reconciliation by Buffer access or Close, the Buffer stays
protected and Scheduling Enable and Close stay blocked. There is no automatic
retry, forced release or promise of a release deadline. In a failed lifecycle
where explicit reconciliation is no longer safe, the native graph remains
retained rather than attempting speculative cleanup.

## Evidence boundaries

- Existing `ams-mel-ir` coverage includes private Buffer error/conversion
  tests, host Buffer bounds and metadata, common registration lifecycle and
  ownership/error tests, and control-only Image checkout interactions. The
  Scheduling `registration_through_existing_common_view` and ExecuteTaskAck
  Buffer-obligation regressions are unchanged.
- The 23 new [Scheduling scenarios](../rust/ams-mel/tests/ir_scheduling/buffer_registration.rs)
  qualify exact Session and attachment identity (including identical Session
  configuration), before-Enable and after-Disable admission, provider counts,
  closed wrappers and expired weak views, original Buffer bytes, descriptor
  identity, signed context and ordered flags, and independent Buffers on the
  same attachment. The mock uses size 16 and context −20 for both Buffers;
  independent storage is distinguished by byte patterns and verified native
  identities, not by fabricating unsupported descriptor values.
- Both operations cover Fail, NotSupported, NotImplemented, BadPointer,
  unknown Return 77 and exception, with independent category, native status
  and raw Return assertions. The unpublished Return sentinel maps to `None`.
  No-retain refusals, retained successful Unregister (read/access and Close
  reconciliation), failed Enable/Disable and public Session closure are
  tested separately. The retained-owner hook only releases the fixture's
  provider reference.
- Synchronous reentry uses an independent typed owner, view, unregistered
  Buffer and another already-associated Buffer on the submitting thread. The
  native concurrent test covers overlapping registration and lifecycle calls;
  no Rust owner is sent across threads.
- Both all-stream fixtures exercise ExecuteTaskAck, TaskExecutingRep,
  SchedCreatedRep, UpdateTrackListResponse, TaskEvents, ScanPerformanceReport
  and ChannelCommsTestRep. Provider callbacks during Register, failed
  Unregister, and successful Unregister preserve each queue's one-shot
  registration, counters, FIFO order and capacity. The capacity-one Comms
  queue drops an incoming callback that the capacity-two queues keep. After
  the final obligation clears, queued reports drain after logical Close;
  already-admitted KeepAlive and CommsTest retain their own results and defer
  detach. Existing completion barriers and final-owner notifications precede
  unload checks. NATIVE-QA-002's test-only wait-and-seal separately checks
  completion-task and unload retirement before subprocess exit; an owner
  notification alone does not make that guarantee. The tests neither
  synthesize metadata nor complete a request from the binding.

## Source and artifact provenance

Starting `origin/main` was
`5241c6577dfd7148d39a17628e3d0a4dc22d1ae0` (PR #302), repository tree
`3119ba6ea0f28b802eaca4a1d089fbdef67aa01e`. Preflight used an isolated feature
worktree and found no overlapping Scheduling Buffer work. Main advanced twice:
first to `c2c92f20b3af620d79513e56ce1916807a6dd6d3` (PR #301,
NATIVE-QA-002; native tree `1e2acda7db3df500a657c9aed458b11efa69cd22`), then to
the incorporated base `d2261daed6d8266626802016531a38b646a63269` (PR #295,
Ada acquisition Image Disable; repository tree
`375eb05818b59257d6010467260eae8e421aec72`, native tree
`73eeb6e340871e5f822d4cfca068d558ddcca3c5`). Those native changes belong to
main, not to RUST-IR-036. The PR records the delivered commit/tree and hosted
synthetic-merge identity, which are not self-embedded in the commit.

For the initial qualification (native tree
`fdfa5863b1b50fad835646a84e04a3709b9ac181`), reused RUST-IR-035's GCC Debug
tree from RUST-IR-033 and GCC Release, Clang
Debug/Release, Clang ASan/UBSan, and production ABI artifacts from RUST-IR-032.
Verified clean originating native source trees, compiler IDs and versions,
compile/link settings, runtime dependencies, test vs. production mode,
sanitizer symbols and runtime, and facade/mock/all-stream binary SHA-256
against prior evidence. The additional `test_channel_buffer_registration`
executables matched scratch C object and executable rebuilds byte-for-byte in
each reused configuration. The scratch verification did not rewrite reused
artifacts or relink either production library. GCC 14.2.0, Clang 19.1.7, CMake
3.31.6 and Rust 1.98.1 were used. Prior byte-identical production binaries have
SHA-256 `19592e113c8cd02a612c403d35e2860597d9b0d5f3df8dbe658808c9486d3090`,
362 versioned `AMS_MEL_0.1` exports (no test hooks), and SONAME
`libams_mel_c.so.0`. Production ABI delta for the initial comparison: **zero**.

## Initial qualification results

The CMake source and `ctest -N` inventory select **24** cases (22 registration,
two all-stream), using
`ctest --test-dir <test-build> -R '^channel_buffer_registration_scheduling_|^scheduling_buffer_' --no-tests=error --output-on-failure`.

| Check | Result |
| --- | --- |
| Focused native GCC/Clang Debug/Release | 24/24 in each of four configurations. |
| Related native GCC Debug | 107/107: Scheduling Disable and Comms metadata, general Buffer and registration. |
| Focused native Clang ASan/UBSan | 22/22 with leak detection; 2/2 intentionally retained failed lifecycles checked separately without leak detection. |
| Native deterministic repetitions | 5 scenarios (concurrent, reentry, retained, both all-stream fixtures), 10 runs each. |
| `cargo test -p ams-mel --test ir_scheduling buffer_registration::` | 23/23 on GCC/Clang Debug/Release; ten further GCC Release runs, 230 case executions. |
| Rust Scheduling integration suite | 274 passed, one ignored subprocess entry point. |
| `cargo test -p ams-mel-ir --test buffer_registration --test ir_buffer --test image_checkout`; `cargo test -p ams-mel-ir --lib ir_buffer` | 19 integration tests and 12 private tests passed. The initial standalone selector used the example name `host_buffer` instead of test target `ir_buffer`; it ran no tests. |
| Rust with instrumented native facade/mock; separately Rust ASan with GCC Release facade/mock | In each: 21/21 with leak detection, and 2/2 intentionally retained failed lifecycles without leak detection. The Rust ASan example also passed with leak detection. |
| `cargo test --workspace` | 1,050 passed, 17 ignored. |
| Cargo check and Clippy (`--workspace --all-targets`, Clippy `-D warnings`), `cargo fmt --all -- --check`, Rustdoc (`--no-deps`, warnings denied) | All passed; missing docs also denied for the safe crates. |
| `cargo run -p ams-mel-ir --example scheduling_buffer_registration` | Passed against both test and production facades with the compiled mock. |
| `make test-policy`, `make check-ir-api-coverage`, `make test-docs-ci` | All passed. |

Cargo checks used `--locked` where supported. The test-specific sanitizer runs
do not requalify the full native sanitizer suite, and no finding was
suppressed. The two intentionally retained graphs are not leak-free claims.

Previously documented Python KeepAlive/CameraProtect lifetime failures, Ada
`bad_function_call` and calibration admission failures, and C2 request
retirement/log-observation failures remain open. See
[RUST-IR-033](rust-ir-033-scheduling-scan-performance.md),
[RUST-IR-034](rust-ir-034-scheduling-disable.md) and
[RUST-IR-035](rust-ir-035-scheduling-comms-metadata.md) for specific assertions
and the distinction between exact reproduction and adjacent failure variants.
No test, timeout, fixture or ownership contract was weakened.

The initial Python discovery run passed **1,143 tests**. An unchanged
checkout of the starting base, using the same GCC Debug test facade and
mock, failed `StackedIsolatedTests.test_stacked_keepalive_throw` with exit
`-6` (`stacked-keepalive-throw`); 1,143 ran with one failure. That is a
baseline-only observation, not a reproduction of a different KeepAlive or
CameraProtect assertion. The PR records refreshed results on the incorporated
native tree, including the repository and pinned-documentation gates.
