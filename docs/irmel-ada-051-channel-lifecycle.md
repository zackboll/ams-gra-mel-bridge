# IRMEL-ADA-051 — IR channel and Control lifecycle

## Baseline and pinned contract

PR #344 merged at `9835060dcab054c7edcb59c7207b10ae4b9d350c`. The final
baseline also incorporates #346: `88f98fe88ea63c55827cad5ff1d185506cf9e25d`
(tree `5dd566adb92212246bb1807ec6fb9d9ed71b07f9`). At intake, #341 overlapped
`ir_c2.cpp` and native test registration (C2 metadata teardown, out of scope),
#343 covered Python Image checkout (out of scope), and #346 covered Rust Track
communications metadata. The latter's Track Enable evidence is a predecessor,
not a new operation in this task. The clean baseline integrated Ada IR ledger
remains 75 complete / 8 partial / 1 missing, and 114/117 complete representations.

The [frozen catalog and Git evidence](reference/irmel-api-schema.md) pin
[IR MEL](https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-ir-mel/tree/8d9224519f12b44e0b28815755c56a32a28d24a0)
at commit `8d9224519f12b44e0b28815755c56a32a28d24a0`, tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`, and Common MEL at
`f6908437d8fd2f7fb69896f9eb9cfd272d10c439` (tree
`f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`). In `include/irmel/library/irmel-types/`:

| Pinned declaration | Git blob |
| --- | --- |
| `Channel.h:42–59` (register-before-enable/after-disable, enable, disable) | `621238ed2d3512ac92d13d0558587ef875f51414` |
| `Control.h:46–52` (attach and detach) | `3f0bb20294374e37d88ea636c089d92bfab1d7a8` |
| `Config.h:28–112` (constructor, accessors and defaults) | `2602f2b4c9e03f43519adf16691ad7ead250c66f` |
| `ChannelType.h:19–30` | `c2ed3133a719050ee20b74e5a142c9a500af5ca4` |
| `CommonIR_MEL.h:398–413` (`Return`) | `0fc9bd51b6b4b08b58be85b65cd925d7d133f3a3` |

## Operation audit and decisions

- **`Channel::enable()` — complete (native and Ada, mock profile).** The
  required call enables frame data on the attached Channel and returns `Return`.
  The pin does not prescribe retry, delivery, idempotence or callback quiescence.
  All seven families already dispatched to their own attached provider object;
  Image `Start` handles both profiles, and both StackedImage Opens feed one
  Enable. The implementation gap was that every non-success `Return` collapsed
  to generic refusal. The existing diagnostic now includes the exact unsigned
  value (`1` BadPointer, `2` Fail, `3` NotSupported, `4` NotImplemented; unknown
  values are not reinterpreted). `Success` is normal return subject to the
  existing local lifecycle and cleanup checks. The additive human-readable
  diagnostic reaches Ada `Provider_Error`; C status codes and Ada exception types
  are unchanged. This is not a new typed status API or a reason to parse the
  diagnostic for application control flow. Exceptions and local rejections
  do not acquire a fabricated provider Return. StackedImage header delivery is
  not equivalent to pixel acquisition; neither is a requirement to execute the
  inherited lifecycle call on that channel.
- **`Control::attachChannel(const Config&)` — partial.** The required call
  attaches to the MFA with the supplied configuration and returns the new
  `Channel` shared owner. The typed Opens cover all seven non-reserved types,
  pass the complete requested channel and platform UCI IDs (UUID and label) and
  component location, and publish limited owners only after the applicable
  compatibility checks. Null/throw and incompatible-provider paths already
  refuse publication; discovery gating varies by family and profile. The
  pin also exposes a caller-selected `ImageListener` and two independent track
  advertisement booleans (`supportsSystemTrackData`, `supportsTrackDataUpdates`).
  The bridge uses profile-selected listeners and passes `false` for both flags.
  The pin does not establish a safe generic contract for foreign listener and
  storage lifetime, delivery/return rules across profiles, or the provider
  obligations associated with arbitrary flag/channel combinations. Existing
  typed paths do not represent those inputs; that is a real scope limit, not
  just missing tests. No generic Config, raw listener, or new track flag is
  introduced; the Config representation remains partial as well.
- **`Control::detachChannel(std::shared_ptr<Channel>)` — partial.** The
  required call detaches the supplied channel from the MFA and returns `Return`.
  Typed `Close` is the safe owner-mediated way to do that: it uses the original
  Control and passes the identical channel object and shared owner. Arbitrary
  foreign Control/channel pairing or exposing `shared_ptr` to Ada is not
  necessary. Cleanup can be deferred behind admitted work; refusal or throw
  never proves detach and is subject to the existing retry/retention policies.
  Individual detach return codes are still collapsed into cleanup status, and
  Close may also report failed Disable or a sticky prior failure. A deferred
  Close is not a synchronous receipt of a provider Return. The mock closes the
  identity/ownership evidence gap; it does not turn Close into full detach
  outcome parity. No synchronous wait, reordered cleanup, or new obligation
  to report the eventual provider result is invented.

## Qualified channel-family matrix

| Family/profile | Typed attachment | Activation | Standalone deactivation | Explicit detach path |
| --- | --- | --- | --- | --- |
| C2 | `C2.Open` / `c2_open` | `C2.Enable` / `c2_enable` | `Channel.Disable` | `C2.Close` / `c2_close` |
| Health and Status | `Health_Status.Open` / `health_open` | `Health_Status.Enable` / `health_enable` | `Channel.Disable` | `Health_Status.Close` / `health_close` |
| Instrumentation | `Instrumentation.Open` / `instrumentation_open` | `Instrumentation.Enable` / `instrumentation_enable` | `Channel.Disable` | `Instrumentation.Close` / `instrumentation_close` |
| Scheduling | `Scheduling.Open` / `scheduling_open` | `Scheduling.Enable` / `scheduling_enable` | `Channel.Disable` | `Scheduling.Close` / `scheduling_close` |
| Track | `Track.Open` / `track_open` | `Track.Enable` / `track_enable` | `Channel.Disable` | `Track.Close` / `track_close` |
| Image acquisition (legacy Mono8 fixture) | `IR.Open_Image_Stream` / `stream_open` | `IR.Start` / `stream_start`; register internal pool once | `Channel.Disable`; requires Running | `IR.Close` / `stream_close` |
| Image control-only | `IR.Open_Image_Control` / `image_control_open` | Same `Start`; no internal pool | `Channel.Disable` | Same `Close` |
| StackedImage without listener | `Stacked_Image.Open` / `stacked_open` | `Stacked_Image.Enable` / `stacked_enable` | `Channel.Disable` | `Stacked_Image.Close` / `stacked_close` |
| StackedImage with header listener | `Stacked_Image.Open_With_Listener` / `stacked_open_listener` | Same Enable; requires registered Buffer | `Channel.Disable`; unregister Buffer while disabled | Same Close; rejects while Buffer remains registered |

C names in the table omit `ams_mel_ir_`. The C11 matrix checks complete typed
input identity at the provider, compares reported identity through the typed
owner and its weak common view, counts actual Enable/Disable calls across
idempotent Enable and explicit re-enable, and checks the exact attach/detach
owner, parent-first lifetime and stale view rejection. The provider directly
checks listener selection and false flags. The five non-success fixtures
(including an unknown `UINT32_MAX`) and exception cover eight profiles. Stacked
listener reuses the exact same Enable, with a separate cycle qualifying its
required Buffer and Close guard. The fixture does not inject failed Enable into
an already registered listener graph that cannot then unregister safely.
The existing threaded StackedImage FIFO regression qualifies real synthetic
header callback/Buffer return alongside this no-delivery matrix. Other Image
acquisition formats reuse `stream_start`; their existing format-specific tests
run in the full suite, with no new acquisition coverage here.

## Ownership and limits

- Externally serialize consumer lifecycle operations (including shared owner
  calls through views), and serialize attachment against closing the Session.
  These are not new concurrent-owner guarantees. There is no generic Enable
  or Close-through-view API: views are weak, and closing one never detaches.
- Typed children retain native Session, Control and provider independently of
  the public Session. Closing the owner can release immediately or leave
  native claims holding it. Uncertain ownership can require retention rather
  than unload. Finalization is still a non-raising fallback, not an observable
  detach result. Disable never promises cancellation or callback quiescence.
- Standalone Disable preserves attachment, and Image acquisition retains its
  existing pool. Image terminal Stop is not reversible; Image Close can
  consume an owner and still report a prior failed Start. Nothing changes
  provider call ordering, ownership/publication, registration or cleanup policy.
- No additional credit for StackedImage pixels, its ordinary `onImage` no-op,
  generic Buffer checkout, GPU/RDMA, unsupported Config inputs, or physical
  provider interoperability. No public Ada declarations or C ABI layout/export
  changed. Rust/Python test changes assert the same status and the new exact
  diagnostic instead of the earlier text that discarded the provider value.

The compiled, public-only
[Ada lifecycle example](../ada/tests/src/ams_mel_ir_channel_lifecycle_example.adb)
is part of [the Ada test project](../ada/tests/ams_mel_tests.gpr) and run by
[the Ada regression script](../scripts/test_ada.sh). It
takes the mock provider library path, demonstrates parent-first ownership,
typed attach/enable, common Disable, re-enable and explicit Close in all nine
profiles, and verifies Ada receives the native refusal diagnostic.

## Qualification ledger

The task-owned record qualifies the supported Enable contract only. The Ada
operation count moves from **75/84 (89.29%) to 76/84 (90.48%)**; partial 8 → 7,
missing stays 1, complete representations stay 114/117. Attach and detach retain
their partial classification with corrected, operation-specific limits.

Initial C fixture compilation exposed incorrect struct ordering and span field
names. The first runtime matrix then caught a missing mock Image category and
the pre-existing Stacked listener Buffer prerequisite, and the next exposed
Image's sticky failed-Start status at Close. Fixed the fixture/assertions, not
the production lifecycle to make the matrix pass. The initial Ada compile used
the wrong package for C2 capabilities; corrected to `C2.Common.Capabilities`.
The first Rust run found an exact-text regression after enriching the diagnostic;
updated affected cross-language assertions to check the new full text and the
unchanged status. Intermediate formatter/source-check failures remained visible
in the local logs. The dual sanitizer linker first received a comma in the
build-tree path, which GNU's `-Wl,` split inside `--version-script`; a linker
alternative was unavailable. With a comma-free build path, GNU linking and
sanitizer execution passed without a flags or source exemption.

| Gate | Result |
| --- | --- |
| Release C11 `ctest -R '^ir_channel_lifecycle_' --output-on-failure` | 57/57 passed. |
| Clang 19 ASan, ASan+UBSan and TSan, `ctest --repeat until-fail:3` focused on `ir_channel_lifecycle_`, `ir_stacked_foundation_(open-enable-close\|close-before-enable)`, `channel_disable_acquisition_cycles`, `ir_stack_listener_thread_fifo` | 61 cases × 3 executions per build, all passed. `-O1 -g1 -fno-omit-frame-pointer -fno-sanitize-recover=all -fsanitize=…`; leak checks enabled on both ASan builds. Full native TSan is a separate QA campaign. |
| Baseline and candidate Debug production `nm -D --defined-only`, ignoring addresses and comparing name, type and version; checked native headers, export map and Ada public sources against main | Identical 384 `AMS_MEL_0.1` symbols, unchanged public declarations/layout sources. |
| `make test-native` | 1,461/1,461 passed (Debug). |
| Production CMake `AMS_MEL_BUILD_TESTS=OFF`, `AMS_MEL_BUILD_SHUTDOWN_REGRESSION=ON`, then `ctest --output-on-failure` | 22/22 passed against test providers, with no facade test hooks. |
| `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`; `alr -C ada/tests exec -- gprbuild -p -j8 -P <Ada test project> ams_mel_ir_channel_lifecycle_example.adb` | Formatting and annotations passed (zero changed public Ada declarations). The linked Ada example passed all nine profiles against the production facade. |
| `alr -C ada build`; `alr -C ada/tests run` | Both passed. The Alire run covers `ams_mel_smoke`; the compiled standalone matrix is separately exercised as above and by `make test-ada`. |
| `python3 -W error -m unittest discover -s python/tests -v` and `python3 -W error -m compileall -q python/ams_mel` | 1,393 tests passed, with a fixed copy of the test facade and mock libraries. |
| `cargo test --manifest-path rust/Cargo.toml --workspace --offline`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` | 1,176 passed, 19 ignored, no failures; formatting passed. Same fixed fixture set as Python. |
| `make test-policy`, `make check-mel-api-coverage`, `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed. The delta contains just the Enable promotion, partial-limit clarifications and the consequent native Channel interface roll-up. |
| Pinned GNATdoc 26.0.0 and GNAT 16.1.0: `docs/tools/docs_ci.py build` and `verify --manifest-sha …` under the pinned Alire documentation toolchain | Generation and independent artifact verification passed at implementation commit `297407c499e8626be36e97500d6efc3a8b22b304`. Manifest `d2b8ba940ae6899d0bc8e0a21435866998724e72af8438abe410ca2f2c58cb7c`; 3,434 files, 5,688/5,700 documented elements, 125 informational warnings. No public spec changed. |

First-attempt language and link failures are retained locally. An Ada link was
started while the production facade was being rebuilt; completing that build
before linking resolved it. Python and Rust attempts overlapping native build
tree reconfiguration saw missing/truncated libraries and binaries; serial or
immutable-fixture runs eliminated those errors. The first Python run also
failed two existing Buffer and CameraProtect cases during rebuild overlap;
both passed in the independently built refreshed baseline and in the complete
isolated candidate run. That does not establish a baseline defect or turn the
initial failures into passes. The first `make check` wrapper omitted `make -C`
after entering the Alire crate and did not execute the target. The first
integrated coverage check on edited sources correctly refused stale evidence
before the task record was added. No policy exceptions or test suppressions
were added.
