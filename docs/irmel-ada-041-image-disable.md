# IRMEL-ADA-041 — Acquisition Image standalone Disable

## Pinned contract

The IR MEL pin is `8d9224519f12b44e0b28815755c56a32a28d24a0`
(tree `bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`). `ImageChannel.h`
virtually inherits `Channel`; it has no separate lifecycle overloads.
`Channel.h` makes `enable()` and `disable()` required virtual operations
for frame delivery. Its buffer-registration window explicitly includes
the period after Disable. `Control.h` supplies separate attach and detach
operations. The pinned interface supports a new Enable attempt on the
same attachment: it does not make Disable terminal, promise a successful
next Enable, or define a callback or buffer-reclamation fence at return.

`ImageListener.h` locates the image callback in the listener supplied in
`Config` at attach, not in Enable. Image metadata registrations are separate,
per-channel registrations; they are not reinstalled or stopped by standalone
Disable. `Buffer.h` requires the consumer to call `Buffer::release()` when
finished with a supplied checkout, before the MEL may reuse its storage.
This also applies to a checkout delivered while Disable is running or to one
already held at its return. There is no implicit release or registered-memory
transfer. Providers must keep honoring that ownership after Disable; otherwise
their behavior is not compatible with the acquisition lease contract.

A successful provider Return represents disabled delivery, not cancellation of
requests, completion of an in-flight callback, or destruction. The headers do
not specify rollback, retry, or quiescence when Disable refuses or throws. The
bridge therefore consumes the attempt, leaves acquisition failed, preserves an
actual Return exactly in the C result, and requires terminal cleanup. A provider
exception has no Return. Successful detach and the existing destruction/drain
path, not a successful Disable, allow disposal of the provider graph. Failed
detach or uncertain buffer release retains what is still needed for safety.

## Design and lifecycle

`Image.As_Channel` makes the existing weak common view.
`AMS.MEL.IR.Channel.Disable` calls `ams_mel_ir_channel_disable`, which locks
the weak state and uses `disable_attached` to dispatch the concrete virtual.
There is no new public operation, C export, or alternate acquisition owner.
`AMS.MEL.IR.Start` is the explicit Enable operation on the existing stream.
It allocates and registers the internal pool only on first acquisition Start.
Re-enable does not reset counters, slots, ranges, queued frames, or metadata.

| Acquisition state | Start | Standalone Disable | Terminal Stop / Close |
| --- | --- | --- | --- |
| Attached, before first Start | Prepare pool once; attempt Enable | Reject locally | Terminal; no Disable owed |
| Running | Existing successful no-op | Stop admitting frames; call provider once | Terminal; one cleanup Disable owed |
| Disable succeeded | Attempt Enable with the same pool | Reject locally | Terminal; detach without another Disable |
| Start or Disable in progress | Reject conflicting call | Reject conflicting call | Publish terminal intent; defer physical work while counted |
| Standalone Disable failed | Reject locally | Reject locally; no implicit retry | Report failure; try safe detach without retrying Disable |
| Stopping / stopped / closed | Cannot restart | Reject | Existing deferred cleanup or idempotent completion |

The existing Image mutex covers admission and publication, never provider
Enable/Disable. Admission reserves a counted claim before entering provider
code. Terminal intent wins publication on reentry. A Close on the provider
stack can transfer queue discard and cleanup to the counted operation instead
of joining provider work or releasing buffers on that stack. The temporary
provider reference is dropped before retiring the claim. Pending requests,
checks on callback/release obligations and application-held frames, the callback
drain after destruction, and provider retention still govern physical teardown.
View closure itself is not stream closure; serialize access to the same public
wrapper as before.

Admission stops before the native Disable call. Already queued frames may
still be received and a held frame remains usable and owes exactly one
release. A listener callback overlapping Disable can finish after it; a frame
not yet queued when local admission closes cannot enqueue on its behalf. A
cycle identifier prevents an already-entered callback crossing a full Disable
and Start from enqueuing into the new cycle. Rejected checkouts go through the
existing release/retention machinery. No application-owned pixels are copied,
invalidated, or recycled by Disable. If an empty stream is paused, ordinary
receive times out rather than reporting terminal Stop. A failed stream can
drain frames already queued before reporting failure. Stop is terminal but
keeps queued frames receivable; Close additionally discards unclaimed frames
and can defer detach until a held lease is released.

## Minimal safe Ada example

Run the example with the compiled mock provider as its only argument.
`image-disable041-cycles` deliberately delivers one image synchronously on
each Enable and another inside each Disable. The latter image is returned to
the provider, not queued for the application.

```ada
with Ada.Command_Line;
with AMS.MEL;
with AMS.MEL.IR;
with AMS.MEL.IR.Channel;
with AMS.MEL.IR.Image;

procedure Pause_Image is
   package IR renames AMS.MEL.IR;
   ID       : constant IR.UCI_ID := IR.Create_UCI_ID ([others => 0], "image");
   Location : constant IR.Component_Location :=
     IR.Create_Component_Location (0.0, 0.0, 0.0, "", "");
   Parent   : AMS.MEL.Session :=
     AMS.MEL.Open (Ada.Command_Line.Argument (1), "image-disable041-cycles");
   Stream   : IR.Image_Stream :=
     IR.Open_Image_Stream (Parent, IR.Create_Image_Config (ID, ID, Location, 3, 64, 4));
   View     : constant IR.Channel.View := IR.Image.As_Channel (Stream);
begin
   IR.Start (Stream);
   declare
      Frame : IR.Image.Frame_Lease := IR.Image.Acquire_Frame (Stream, 1_000);
   begin
      IR.Channel.Disable (View);  -- not Stop; the lease is still valid
      IR.Image.Close (Frame);     -- hand the buffer back independently
   end;
   IR.Start (Stream);             -- same attachment, listener and pool
   IR.Channel.Disable (View);
   IR.Close (Stream);            -- terminal; discard the unclaimed second frame
   AMS.MEL.Close (Parent);
end Pause_Image;
```

## Scope and source baseline

Fetched `origin/main`: `cd5acdc0bbcd21735f874b3f52c6cd4eaa9fdc05`,
tree `09efc8eed53c0bc3642abd85a99c9739aaaccd3a`, GitHub PR #293's merge
commit. No competing IRMEL-ADA-041 branch or PR was found in the fetched
refs and hosted search. This is compiled mock-provider qualification, not
real-provider, hardware, or ThreadSanitizer qualification.

Acquisition still uses the existing bounded Mono8 single-band profile.
Application Buffer registration/unregistration on acquisition Image is still
unsupported; this task adds no opaque-buffer, pixel, geometry, metadata, or
processing capability. Image `CandidateObjectMessage`,
`CandidateObjectPreProcMessage`, and `LOS3D_KinematicsType` callback bindings
remain missing. Stacked acquisition and higher-bit-depth, RGB, Bayer and
multiband acquisition are unchanged.

## Reconciliation, coverage and ABI

- Reconciled against `fad2d84cd4e5856073a53ea431f94c00f2d44ae8` (PR #294),
  tree `2ee8600534c8b520ffe730d23e8fe8ff4679340b`. The incoming changes were
  confined to Rust Scheduling and its documentation; native sources, vendor
  and the Ada inventory matched the initial baseline. The independent
  `git merge-tree --write-tree` result for the implementation merge was
  `ed0a3135ca5820ffffdfae6031b6608ed789efaf`, equal to the recorded merge tree.
- Qualified code and API inventory: `ce33dbe45c869d590cb46fa873025aa1a6b37060`,
  tree `7e4792db3300289a18bd340a83e37a172aa32bfd`. This report is a follow-up
  to that source; the PR head and exact integration tree are identified in the
  PR description. No code, test or generated inventory changes in the report
  follow-up.
- `make check-ir-api-coverage`: **96/96** controls on main and candidate.
  Both report **127 headers, 148 unique operations**. Safe Ada **67 → 68**,
  partial **10 → 9**, missing **7**, provider-only **64**, native-only **0**.
  The Image inherited row already credited control-only; its acquisition gap
  is closed without adding another inherited row or unique overload.
  Scheduling **19/19**, Instrumentation **10/10**, Track **14/14** unchanged.
  Unique inherited `registerBuffer` and `unregisterBuffer` remain partial.
- Independently built test-disabled GCC Release main and candidate: **362 → 362**
  defined production exports; exact names, versions, symbol types, binding and
  visibility match. The normalized `readelf --dyn-syms` export inventory digest
  is `011d2010062cc81afb0eb9d5674be41793d7a29db53c0ad687bed35f426351e5`.
  SONAME `libams_mel_c.so.0`, `AMS_MEL_0.1` version definitions and absence of
  RPATH/RUNPATH match. No test exports, no export map change and only comments
  changed in the public C header. Vendor integrity: 825 verified files; unchanged
  tree `47a16b10c1382f84814d63549f1d082c852d1c79`.

## Local qualification and sanitizer limits

- `make native`, `make test-native`, `make test-python` (**1,041 tests**),
  `make test-rust` (**945 passed, 17 ignored**) and `make test-policy`
  (**339 tests**) passed. GCC 14.2 and Clang 19.1 Debug and Release each passed
  **1,297/1,297** native CTest cases. Strict C11 and C++20 syntax checks with
  both toolchains passed for the public header and affected translation units.
- The 13 new native cases passed `ctest --repeat until-fail:50` in each of
  those four builds (**2,600 executions**). They use provider virtual dispatch,
  actual buffer callbacks/releases, an attachment/registration timeline and
  condition-variable gates, including one callback held across Disable/Start.
  They verify distinct weak views, a wrong concrete provider type at attachment,
  callback reentry, concurrent Stop/Close, sticky refusal/exception, exact
  unknown Return, leases, deferred teardown, unload, and retention on refused
  deferred detach. No cast of an unrelated opaque handle is a supported ABI use.
- `make format-ada` and `make test-ada` passed. The acquisition-focused public
  Ada test also passed **50 consecutive runs** linked to the test-disabled
  Release facade with the compiled mock. The `Pause_Image` source above was
  extracted, strictly compiled, and run against the production facade.
- `make check` (including native build-tree isolation), `make check-ada-format`,
  `make check-ada-docs-changed`, `alr -n -C ada build`, and
  `alr -n -C ada/tests run` passed. Workspace `cargo fmt --all -- --check` and
  `cargo clippy --workspace --all-targets -- -D warnings` passed. Final-newline
  and Git diff checks passed.
- `docs/tools/docs_ci.py build` passed current-source GNATdoc generation,
  source-mode 2 navigation and artifact verification on `ce33dbe`: GNAT 16.1,
  GNATdoc 26.0.0, pinned enhancer 0.1.8; **3,246** manifest files and
  **5,438/5,450** documented elements, with **123** informational warnings.
  The first invocation failed on the installed development enhancer; the
  repository's hash-pinned installation passed without a policy change.
- Clang ASan and combined ASan/UBSan: all 13 new scenarios exercised with
  leaks off. Leak-enabled focused runs passed **12/12 × 50** for each build
  (**600 executions each**); the sole excluded scenario intentionally keeps
  the provider graph alive after detach refusal and is covered with leaks off.
  The broader `^(channel_disable_|ir_stream|ir_image|image_checkout)` selection
  passed **192/192** under combined ASan/UBSan and **191/192** on the initial
  ASan run. Five subsequent ASan runs passed **192/192** on the candidate and
  **179/179** on independently built main (which lacks the 13 new cases).
- **Unresolved ASan failure:** `channel_disable_track_comms-requests` crashed
  in `__cxa_finalize` on a Track update completion thread. An isolated 200-run
  loop on main passed; under load (800 invocations per revision, 12 parallel
  per revision), the same signature reproduced **8/800** on unmodified main
  and **3/800** on the candidate. This is not a passing broader ASan gate.
  No failures were suppressed. A full-suite sanitizer run, real provider,
  hardware and ThreadSanitizer are not claimed.

## Hosted gates

[PR #295](https://github.com/zackboll/ams-gra-mel-bridge/pull/295) is open and
non-draft. At the first hosted snapshot, Bootstrap policy passed; the other
nine Bootstrap/documentation jobs were still running. That snapshot was of
report head `a5d5ac16a3ec62a3f12b6cd7e81b67a17d255219`; its hosted merge ref
had the verified integration tree `c1c29c56fe907831a74a50814af04f0d367c006a`.
Use the PR checks for the current head; a previous check does not qualify a
new head. The PR asks for independent technical review of the exact candidate;
no independent collaborator was listed for formal reviewer assignment.
Hosted CI and review remain separate merge gates. This change is not marked
`READY_FOR_INDEPENDENT_REVIEW` because the broader ASan gate recorded a
reproducible baseline failure. No self-approval, auto-merge or merge has been
performed.
