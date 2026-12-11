# IRMEL-ADA-040 — Safe Ada Track application Buffer registration

Use the existing `AMS.MEL.IR.Buffer` and `AMS.MEL.IR.Channel` APIs through
`Track.As_Channel`. The [compiled public Ada example](../ada/tests/src/ams_mel_ir_registration_example.adb)
writes a `Host_Buffer`, registers it, enables Track, verifies that the Buffer
and typed owner are still protected, closes the public Session first, then
disables, unregisters, verifies the original storage and closes both owners.
No separate Track Buffer API or production export is added. The C entry points
remain `ams_mel_ir_channel_register_buffer` and
`ams_mel_ir_channel_unregister_buffer`.

## Admission and ownership

- Both operations require an Attached, disabled Track owner, either before the
  first Enable or after successful standalone Disable. The original initialized
  provider Buffer, storage, context and flags are passed unchanged. Registration
  requires the exact native Session. Unregister requires the same concrete
  attachment: two weak views of one owner agree, but two attachments with
  identical configurations do not. Neither geometry nor a metadata capability
  is required.
- The shared Buffer helper reserves a persistent association and exclusive
  operation before provider entry, then unlocks both the Buffer and Track
  lifecycle mutexes. The registration count, uncertainty count and operation
  flag are Track-local and independent of request claims. The association
  retains Track and its Session/provider graph even after public Session Close.
- Local rejection does not call the provider or create an obligation. Any
  refusal or exception after provider entry retains the association, even if
  no extra shared owner is visible. C returns the actual numeric provider
  `Return`, including unknown values; `UINT32_MAX` means none was obtained.
  Ada reports refusal as `Provider_Error`. Explicit successful unregister on
  the original channel is required, not an inference from provider refusal.
- Successful unregister is a logical transition, not callback quiescence.
  Extra provider references block Buffer byte, flag and property access,
  Buffer Close, Track Close and re-enable. Duplicate unregister is refused.
  Once those references are gone, ordinary Buffer access or Close reconciles
  the association without replay, checkout release, polling or a worker.
  Providers must honor shared ownership; the bridge cannot account for use
  of unowned addresses outside that contract.

## Track lifecycle and independent services

Known registered Buffers permit Enable, unlike an active Buffer operation or
uncertain ownership. Standalone Disable preserves associations and does not
implicitly unregister; even a normally no-op Disable refuses during a Buffer
operation. Failed Enable or Disable does not restore Attached or attempt
speculative recovery. Unresolved obligations retain the graph, including on
non-raising finalization. Public wrapper lifetimes still require external
serialization; shared state handles incompatible synchronous reentry without
waiting for the provider.

Typed Close refuses under the lifecycle mutex **before** publishing Closed,
snapshotting or stopping either receiver, waiting for payload copies, or
handing off cleanup. It preserves the exact owner, both queues, all accepted
events and pending requests, and does not call provider Disable or detach.
The four-kind `Track.Metadata` FIFO still receives IRSTTrackReport,
CandidateObjectMessage, RequestSystemTrackData and CandidateObjectPreProcMessage.
`Channel.Metadata` independently receives ChannelCommsTestRep. TrackDataUpdate,
SystemTrackDataResponse, KeepAlive and CommsTest keep independent provider
futures. Buffer operations and metadata observer Close do not resolve any
future; observers do not release Buffer obligations. Conditional and optional
registration policy is unchanged.

Once the last obligation reconciles, Close follows the #039 order: publish
Closed, snapshot both receivers, stop Track admission, stop common admission,
wait for admitted variable-length Track reads, then take or hand off cleanup
responsibility. Physical Disable/detach follows outstanding claim completion
when applicable. Provider code remains loaded through channel destruction and
both callback drains. The shared helper drops its temporary provider channel
reference before making Close eligible. The Track reconciliation adapter keeps
its own strong state reference until association reset and lifecycle unlock.
The #039 reentrant common-receiver publication guard is unchanged.

## Coverage and compatibility

| Measure | Before | After |
| --- | ---: | ---: |
| Track-specific | 6/6 | 6/6 |
| Track inherited | 6/8 | 8/8 |
| Track consumer total | 12/14 | 14/14 |
| Buffer registration families | 6/7 | 7/7 |
| Communications metadata families | 7/7 | 7/7 |
| Instrumentation | 10/10 | 10/10 |
| Scheduling | 19/19 | 19/19 |
| Unique safe Ada operations | 67 | 67 |
| Production ABI exports | 362 | 362 |

The opaque TrackChannel has no additional consumer fields to represent and is
now `safe_ada`. Both unique Channel Buffer methods remain `partial`: acquisition
Image does not support these application Buffer transitions or standalone
Disable. Control-only Image is a separate eligible profile. No ABI declaration,
record layout, export version, SONAME, upstream pin or vendor byte changes.

Python can get a Track common view, and the existing private ctypes bindings
can call the common Buffer ABI. Safe Rust has common Buffer operations but no
safe Track owner/view constructor; raw Rust sys can reach the same ABI. Neither
language gains a new public safe API.

This is mock-only ownership and API qualification, not universal provider
support, operational tracking, hardware or ThreadSanitizer qualification. It
does not implement image acquisition, device memory, or Buffer checkout.

## Preflight

Fetched `origin/main` was `f35c584061b9f92ecb52bc6b3825f029d5666121`, tree
`6ee404285a7f5383b45041aa7cb221a17e4f0e76`. GitHub confirmed #291 merged at
`698b31ccc480f53826b9f554e823c891f3e7efb2`; its qualified Track implementation
remained present. No overlapping open PR or remote feature branch was found.
The pinned Channel, Buffer and TrackChannel declarations were inspected.

Before delivery, main advanced to `e3f5bcdcd4768ca411fcdfb5eea5ed7e8febfd17`
(tree `225af7765766ffae720c8309f04e1a5e5d5ec0a5`, merge of #292). It changes
only safe Rust Scheduling SchedCreatedRep files and its task document. The
merge `1db53ea243a9a90079f50dc6b164ce96414757dd` (tree
`2ec317ee4898532c05f4e228a208757edb9b10ab`) was conflict-free. Its native,
Ada, Python, script, coverage and reference inputs are byte-identical to the
qualified head `38ca3f93f604d570f5381ff176edeaa0fb5f7500`. Therefore only
the Rust tests and Cargo static gates were rerun after merging; the native,
sanitizer, ABI, Ada and Python evidence below remains applicable.
On the merge, workspace Cargo formatting and all-target Clippy
(`-D warnings`) passed. `cargo test --workspace` passed **921** tests with
**17** ignored against the isolated Clang Debug facade and complete
test-provider directory. An initial run against the shared
`native/build-tests` tree failed one RF Admin test. That directory lacked
`libmissing_symbol_rf_provider.so`, so the expected `SymbolNotFound` became
`LibraryLoadFailed`. That incomplete-artifact result is not counted.

## Qualification evidence

The native implementation and native tests are in
`99a02390046c3682f39a49862afb81362f221e91` (tree
`5c99c94694d7466c2c673deb5249617017010ca0`). The reviewed candidate
`7d63ac36cfb28c4eb131856be16717b130c6d96a` (tree
`47ff1090d3ba1a76fd468132eda8c5dc4b4b50ec`) adds C header comments and
their integrity anchor only. The qualification record changes neither
implementation nor test source. Logs are under `build/irmel040/logs`.

The first hosted Ada run on `7d63ac3` failed with `STORAGE_ERROR`. A GNAT 13
reproduction with ASan showed that the Ada reconciliation test initialized a
weak `Channel.View` from a conditional expression. GNAT finalized the temporary
view, freeing its native handle before `Register_Buffer` used it. This was a
test-source lifetime error, not a native adapter or ownership defect. The
follow-up commit returns the view from a function, matching the existing
seven-family helper. That makes the native, Ada and documentation qualification
above specific to `7d63ac3`; the corrected Ada results below run on the PR head.
Native and production sources are unchanged.

- GCC 14.2 and Clang 19.1 Debug and Release: **1,284/1,284** CTest cases
  per build, including `make test-native` (GCC Debug). The 123-case Buffer
  matrix requalifies the six older families and includes 23 Track cases.
  The full runs include 178 common communications cases, the #038 and #039
  Track request/receiver race controls and both #037 Instrumentation Buffer
  cases. The two new combined cases verify refused Close and separate
  completion of four futures while both receivers stay active; they drain
  accepted fixed and variable-length metadata after terminal Close. Strict
  C11/C++20 checks passed for the affected translation units and public
  header with both compiler families. Release assertions remain active.
- With `ctest --repeat until-fail:25`, 19 selected ownership/lifecycle cases
  passed on GCC Release and both Clang modes (**1,425** executions); 21
  selected cases passed under each of ASan and ASan/UBSan with leak detection
  (**525** executions per build).
- Separate test-disabled GCC Release builds of fetched main and the candidate
  matched **362** exports by name, type, binding, visibility and version. The
  version definitions and SONAME `libams_mel_c.so.0` match; neither has
  RPATH/RUNPATH. Sorted `nm -D --defined-only` type/name inventory SHA-256
  (including the version node):
  `f0c2a5bb6b308eeeeab4ce4dd524a1eb95b617c0450e8eb86a2f078ac760955f`.
- Public Ada formatting and changed-declaration annotation checks passed.
  `make check-ir-api-coverage` passed **96** controls and `make test-docs-ci`
  passed **134** controls. The current-Git documentation build and navigation
  verification passed on `7d63ac3` using GNAT 16.1, GNATdoc 26.0.0 and enhancer
  0.1.8: **3,216** manifest files, **5,438/5,450** documented elements and
  **123** informational warnings. Vendor integrity verified 825 files;
  the vendor tree remains `47a16b10c1382f84814d63549f1d082c852d1c79`.
  Git whitespace and final-newline checks passed.
- Private Python ctypes and raw Rust sys probes passed against the compiled
  facade and mock: register through the Track view, enable, preserve the
  original native owner on refused Close, reject enabled unregister, then
  close the Session first, disable, unregister and close independently.
  Workspace Cargo formatting and all-target Clippy (`-D warnings`) passed.

### Sanitizer boundaries and initial failures

- Corrected Ada qualification: with GNAT 13.2 and GNAT 16.1 under ASan, the
  registration probe passed. GNAT 13 also passed 30 consecutive normal runs.
  `make format-ada`, `make check-ada-format`, `make test-ada`,
  `alr -n -C ada build` and `alr -n -C ada/tests run` passed with GNAT 16.1,
  and 10 consecutive runs of the full Ada smoke executable passed. The first
  corrected `alr run` was invoked with an inherited
  `AMS_MEL_TEST_PROVIDER_DIR`, which Alire rejects; the clean rerun passed.
  With the
  original test, the GNAT 16 local `make test-ada` instead reported
  `PROVIDER_ERROR: bad_function_call` in the checkout suite after the
  registration suite completed. That symptom was not reproduced after the
  correction, but no causal link to the freed view was established.

- Full ASan with leaks off and default signal handling passed **1,279/1,284**.
  The five RF ProductRx controls require raw child `SIGSEGV`; the same five
  failures reproduce on fetched main. All **1,284/1,284** passed with
  `ASAN_OPTIONS=detect_leaks=0:handle_segv=0`; the five baseline controls also
  passed with that setting. Full default ASan with leak detection did not
  pass (**1,200/1,284**); it includes the RF signal controls and legacy
  retention/leak cases outside the scoped leak campaign.
- Scoped ASan passed **722/722** with leak detection, including the malformed
  Track metadata executable. ASan/UBSan passed **758/758** scoped cases with
  leaks off, including intentional graph retention, and **721/721** scoped
  cases with leaks on. The leak-gated selections omit intentional retention
  controls (which run in the normal suites); the combined selection also
  omits the legacy malformed Track metadata executable. That executable
  independently reproduced the baseline UBSan invalid `HotRegionTypeEnum`
  diagnostic at pinned `HotRegion.h:47`. No sanitizer suppression or vendor
  modification was made, and excluded tests are not counted as passes.
- The first focused run exposed a test fixture that tried to overwrite the
  already populated wrong-Track view output. The corrected run passed
  **162/162**. An initial combined sanitizer build overlapped a header comment
  edit and failed to compile one C test; the clean-header rerun succeeded.
  The first documentation-source invocation missed `GNATDOC_PREFIX`, and a
  current-Git documentation verification rejected a revision change during
  its run. The successful current-Git rerun used the exact, unchanged
  candidate above. These initial failures are not counted as passes.
