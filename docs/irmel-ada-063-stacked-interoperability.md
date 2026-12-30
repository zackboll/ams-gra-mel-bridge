# IRMEL-ADA-063 — StackedImage header delivery under queue saturation

## Contract and decision

The bridge remains a header-only consumer. The IR MEL pin is
`8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`). Its
[`StackedImageListener.h`][listener] declares
`Return onImageStack(Channel&, const StackFrameHeader&, std::shared_ptr<Buffer>)`
as `@RequiredIfImageStack` and defaults to `NotSupported`. It does not define
success as publication to an application queue, prescribe backpressure or
specify what providers must do with a non-success result. The separate
[`Buffer::release()`][buffer] call returns the checkout for reuse; neither a
listener result nor dropping a `shared_ptr` substitutes for that call.

[IRMEL-ADA-061](irmel-ada-061-image-storage-contract.md) identified a real
interoperability problem: the bridge returned the Buffer but returned `Fail`
for the header it intentionally dropped on a full FIFO. In the examined GigE
implementation, `ChannelCore::run_stacks` marks acquisition failed, increments
`callback_failures` and stops the source on any non-success or throw. The
provider does not interpret the result as a Buffer return. This is that
provider's documented behavior, not a universal upstream rule. There is no
upstream requirement to call an intentional, fully handled discard a failure.

| Delivery outcome | Bridge callback result | Buffer and observer disposition |
| --- | --- | --- |
| Header accepted | `Success` | Return succeeds first; publish the owned header and attribute the release to `Header_Accepted`. |
| Queue full, intentional discard, still active | `Success` (was `Fail`) | Return succeeds; leave the FIFO untouched and report `Header_Queue_Full`. Success acknowledges handling, not enqueue. |
| Invalid/unsupported header on the copy path | `Fail` (unchanged) | An invalid copied label or whole-header copy failure publishes no header. Return the Buffer if safe and report `Header_Copy_Rejected` with its exact release result. There is no payload/layout validation; full queues do not copy or validate the dropped header. Null Buffer is a separate `Null_Buffer` no-attempt failure. |
| Provider refuses Buffer return | `Fail` (unchanged) | Record the full unsigned provider return, including unknown values. Retain uncertain ownership; no retry. |
| Provider throws during Buffer return | `Fail` (unchanged) | Record exception with no provider return code. Retain uncertain ownership; no retry. |
| Disabling, retired or mismatched listener/source | `Fail` (unchanged) | No header is published. Existing live-state safe-return and unsafe-admission/retention rules still apply. A delivery already classified as full can still have a successful return attributed to `Header_Queue_Full` if retirement wins before the callback completes. |

The change is after the return executor drains successfully. Refusal,
exception, deferred callback handoff, and unsafe-admission paths keep their
previous result and ownership rules. Capacity is not reconsidered for a dropped
header, even if a receiver drains the queue while release is in progress. The
existing admission predicate is checked under the existing lock before
acknowledging the discard, so shutdown is not turned into success. There is no
new wait, lock, provider call, allocation, observation dependency or retry.

The header queue remains bounded, FIFO, and drop-incoming. It contains only
owned copies published after successful return. A successful drop keeps no
provider Buffer. The [057B observer](irmel-ada-057b-automatic-stacked-release.md)
continues to distinguish header disposition from exact release outcome, and its
own loss counter is independent of header drops. Full-queue release refusal or
exception still carries `Header_Queue_Full`, but not a successful return.

## Regression and witness design

The process-isolated C11 cases use three distinct registered Buffers. A mock
provider stops a batch on any non-success. In capacities one and two, it
delivers three batches without re-enabling: the first from Enable and the
others via a test-only keep-alive trigger. The test checks FIFO IDs, rejects
extra headers, counts exactly ten release attempts including one inactive
delivery during Disable, and checks that the bridge retains no successful
delivery wrapper after the callback. It drains the last saturated
FIFO after Disable and checks every saved field and both labels after channel
and Session shutdown. A separate ordinary Image stream in the same Session
delivers its own three frames without populating the stack FIFO or observer.
Two isolated cases make the third checkout fail on a full queue: they check
three exact attempts, callback failure, refusal `UINT32_MAX` or exception with
absent code, and retained ownership with no retry. Existing tests cover
release-before-publication and observation-ring loss independently.

The compiled public-only Ada example now drains a capacity-two queue after two
three-item batches, checks FIFO recovery without a lifecycle reset, checks
exact automatic release observations and closes normally. The keep-alive is a
mock trigger, not a general MEL delivery mechanism.

The GigE source is committed revision
[`f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde`][gige] (tree
`6e44b507786aae8000b0becd163fa1c5378f4e5b`). The stock synthetic factory does
not advertise a stack. The opt-in bridge witness composes the companion's
unchanged `tests/support/recording_stack_backend.hpp` through
`gige_mel::make_api_manager`; Control, Buffer, worker, statistics and retirement
are from the unmodified provider library. The shim only selects the recording
backend and drives/observes its receive barrier. Using one registered Buffer
makes successful reuse across the drop observable. The Ada consumer discovers
the channel, attaches via its advertised IDs and location, checks all twelve
header fields (including both UUIDs and labels), and checks ordered delivery,
overflow, subsequent delivery, automatic returns and cleanup. It never reads
stack pixels. The recording uses a 4 × 3 × 2 pre-formed test product, 24 bytes,
default `ProviderSettings` (`synthetic`, `synthetic-0`) and no deployment file.

To reproduce the opt-in witness (paths below are for an isolated checkout and
build; the provider source can be a `git archive` of the stated commit):

```sh
bridge=/home/zboll/git/ams-irmel-ada-063
qa=/tmp/irmel-ada-063-qa
source="$qa/provider-src"
build="$qa/provider-build"
cmake -S "$source" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=ON -DGIGE_MEL_BUILD_EXAMPLES=OFF -DGIGE_MEL_BUILD_ARAVIS=OFF \
  -DGIGE_MEL_BUILD_PLEORA=OFF -DGIGE_MEL_BUILD_NATIVE_FACTORY=OFF \
  -DGIGE_MEL_BUILD_GENTL_PROBE=OFF -DGIGE_MEL_BUILD_GENTL_BACKEND=OFF \
  -DCMAKE_INSTALL_PREFIX="$qa/provider-install"
cmake --build "$build" --parallel 3 --target gige_mel_provider provider_stack_tests
ctest --test-dir "$build" -R '^provider_stacked_image$' --output-on-failure
g++ -std=c++20 -Wall -Wextra -Werror -fPIC -shared \
  -I"$source/include" -I"$source/tests/support" \
  -isystem "$source/third_party/ir-mel/include" \
  -isystem "$source/third_party/common-mel/include" \
  -isystem "$source/third_party/ams-math/include" \
  "$bridge/native/tests/manual/gige_stacked_recording_factory.cpp" \
  -L"$build" -lgige_mel_provider "$build/libgige_mel_backend.a" \
  -pthread -Wl,-rpath,"$build",-z,defs -o "$qa/libstack_recording_witness.so"
GPR_PROJECT_PATH="$bridge/native:$bridge/ada" gprbuild -p \
  -P "$bridge/ada/tests/ams_mel_tests.gpr" ams_mel_ir_gige_stacked_witness.adb \
  -largs -L"$qa" -lstack_recording_witness -Wl,-rpath,"$qa"
LD_LIBRARY_PATH="$bridge/native/build/lib" \
  "$bridge/ada/tests/bin/ams_mel_ir_gige_stacked_witness" "$qa/libstack_recording_witness.so"
```

## Scope and coverage

The baseline is refreshed `main` `e32babb55734d4fca027a39c6c4fe158159da596`
(tree `bd7de3d123a97dc6c7f13c76af32d2e6d5d36dae`). PR #390's ordinary Image
storage-bound changes and #391's native RF QA changes were already merged.
Their CMake targets, RF fixtures and evidence units are unaffected. Open
PR #388 touches only Python BufferFlag tests and coverage logic, not this
behavior or these fixtures. The existing scoped Stacked mock unit is a
successor to Native QA-008, not a refresh of the unrelated RF mock checkpoint.

No ABI additions, removals, layout or signature changes. The tested production
ELF inventory is **405 → 405** versioned functions, with `AMS_MEL_0.1` and
SONAME `libams_mel_c.so.0` unchanged. The production header and export map are
byte-identical to incorporated main. No public Ada declarations changed.

Ada IR coverage is unchanged: **76/84** complete operations, **114/117**
representations, **56/56** inherited exposures. The task record requalifies
source evidence only; the proposed ledger SHA-256 is
`9889729b18878f0fae53692a1f85dfcd3b1209c94a8e43d699498f12ee79cb38`.
`onImageStack` remains partial: the pin does not establish
drop/retry/terminal policy across providers, a portable stack storage model,
or retirement semantics for all callback delivery modes. This does not claim
physical camera, sensor/TSI, or production stack payload interoperability. No
ordinary `StackedImageListener::onImage` implementation, storage access,
pixel decoding, GPU/RDMA, NUC accessor, or attachment configuration change.

## Local qualification

| Profile | Command and result |
| --- | --- |
| Original callback negative control | GCC 14.2 Release, `ctest --test-dir native/build-tests -R '^ir_stack_interop_' --output-on-failure`: both healthy cases failed at Enable against the original bridge as expected. The refusal and exception cases first failed the exit wrapper because their deliberate retention was not yet registered. The corrected registry requires the existing explicit timeout/retention result; it does not suppress sanitizer diagnostics. |
| Native bridge | GCC 14.2 Release, `cmake --build native/build-tests --parallel 4` and `ctest --test-dir native/build-tests -j 6 --no-tests=error --output-on-failure`: 1,683/1,683, including the four new cases, Stacked lifecycle and both automatic-release observer families. The initial focused selection passed 88/88 after the fixture correction. All four new cases also passed as a separate `cc -std=c11 -O2 -DNDEBUG -Wall -Wextra -Wpedantic -Werror` executable linked to the production facade. |
| Sanitizers | Clang 19 Debug with `-fno-omit-frame-pointer` and ASan, ASan+UBSan, and TSan in separate builds. `ctest -R '^(ir_stack_\|ir_image_automatic_release_\|shutdown_wrapper_)' --repeat until-fail:3`: 38/38 in each profile, three executions per case. The combined build links the matching Clang C++ UBSan archive and `-lstdc++` into C-linked drivers. No leak detection disable or race suppression. |
| Production shutdown | Tests-disabled GCC Release, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON` with separately built IR and RF mock DSOs; `ctest --test-dir native/build -R '^production_shutdown_'`: 25/25. |
| Ada public examples | GNAT 14.2, `gprbuild -p -P ada/tests/ams_mel_tests.gpr` naming the stacked release, stack listener and automatic Image release mains. Both Stacked examples and all six production-facade Image release modes (`copy`, `finalize`, `saturated`, `checkout`, `unknown`, `throw`) passed; `snapshot-cleanup` and `unattempted` passed against the test facade with their existing failpoints. The initial GigE Ada compile needed direct visibility for release-code equality. The imported C-project warning is unchanged. |
| GigE witness | GCC 14.2 Release; provider `provider_stacked_image` CTest passed. Provider DSO SHA-256 `7195360e069f745f84a43049c760f83259acd98113fc1ada4beb82eb7bec936a`. With the original production bridge the third callback stopped the source: 3 deliveries, 1 callback failure, 0 no-buffer drops. With the fix, IDs 701 and 702 filled the queue, 703 was dropped and returned, and 704 arrived after drain. Four provider deliveries, zero callback failures, zero no-buffer drops and zero stream failures; one worker retired on Disable, followed by successful unregister, channel and Session Close, and shutdown. |
| Cross-language ABI | `nm -D --defined-only` and `readelf -d` on baseline and candidate production DSOs: identical versioned inventories and SONAME. Python `test_abi_common`, `test_abi_ir`, `test_abi_rf`: 94/94 against production; `test_ir_stacked_headers`: 20/20 with the test facade. The initial combined Python command used the production DSO for test-only completion hooks and reported 20 loader errors; the split invocation uses the intended libraries. Rust `cargo test --locked --offline -p ams-mel-sys --test abi --test stacked_abi --test stacked_release_abi --test frame_storage_bounds_abi`: 55/55 against production. |
| Evidence and source checks | `python3 scripts/check_mel_api_coverage.py --write` and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed with no ledger changes. The first evidence draft put the optional shim outside allowed source roots; it now lives with manual native fixtures. `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`, source integrity, final-newline and Git whitespace checks passed. |

First attempts and separate reruns are retained under `/tmp/irmel-ada-063-qa`.
The first `make test-policy` process was interrupted during coverage controls
and is not counted as a pass.
Independent manual review should challenge the admission recheck, the distinction
between header drops and release observation loss, and the witness's ability to
distinguish successful Buffer reuse from a provider that silently stops.

[listener]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/8d9224519f12b44e0b28815755c56a32a28d24a0/include/irmel/library/stacked-image/StackedImageListener.h
[buffer]: https://gitlab.com/open-arsenal/ams-gra/hello-world-sk/interfaces/ir-mel/-/blob/8d9224519f12b44e0b28815755c56a32a28d24a0/include/irmel/library/irmel-types/Buffer.h
[gige]: https://github.com/zackboll/ams-gra-gige-mel-provider/tree/f647d1839d81e1bcddbc4a0b17ea3b35cc4c3dde
