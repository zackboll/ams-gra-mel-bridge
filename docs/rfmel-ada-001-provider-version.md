# RFMEL-ADA-001 — Safe Ada RF provider versions

## Contract and implementation

The required declaration in `native/vendor/rf-mel/include/rfmel/rfmeltypes/RFMEL.h`
is `[[nodiscard]] virtual mel::VersionInfo getVersionInfo() const = 0`.
The two inherited evidence IDs are:

- `AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `C2MEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

`ams_mel_rf_admin_get_provider_version` in `native/src/rf_admin.cpp` and
`ams_mel_rf_c2_get_provider_version` in `native/src/rf_c2.cpp` call only the
corresponding live provider. Neither opens another family, negotiates the
bridge ABI, takes a child claim nor changes shutdown or retention. Serialize
access to each owner, including Close. A closed C owner means the null handle
left by Close; never reuse a dangling alias.

Pass a zero-initialized `ams_mel_provider_version_v1` for sizing. On
`AMS_MEL_BUFFER_TOO_SMALL`, only the two required byte counts (including
terminators) change in the record. Supply both caller-owned buffers and call
again. The shared publisher in `native/src/provider.cpp` validates UTF-8 and
rejects embedded NUL before publishing either string or number. Empty strings
need one byte. Null handles, absent output and null buffers with nonzero
capacity are invalid arguments. Invalid text and provider throws return
`AMS_MEL_PROVIDER_EXCEPTION`, except allocation failure maps to
`AMS_MEL_INTERNAL_ERROR`. Diagnostics are optional; their required size also
includes the terminator.

`AMS.MEL.RF.Admin.Query_Provider_Version` and
`AMS.MEL.RF.C2.Query_Provider_Version` in the corresponding public specs and
bodies (`ada/src/ams-mel-rf-admin.*`, `ada/src/ams-mel-rf-c2.*`) use private
imports in `ada/src/ams-mel_c_api.ads`. All three RF owners share the private
size/copy helper in `ada/src/ams-mel-rf.adb`. Each call queries twice; the
provider need not be stable between calls. If the second value grows beyond
the supplied space, Ada raises `AMS.MEL.Provider_Error` rather than truncating
or retrying. Closed owners, invalid lengths, malformed text and native failures
also raise that exception. `AMS.MEL.Provider_Version` owns both unsigned 32-bit
numbers and both byte strings, with no provider reference. Read with
`AMS.MEL.API_Version`, `Library_Version`, `Vendor` and `Description` after Close.

## Runnable mock examples

From the checkout root after `make native test-native`:

```sh
ctest --test-dir native/build-tests --output-on-failure -R '^rf-(admin|c2-lifecycle|provider-version)$'
GPR_PROJECT_PATH="$PWD/native:$PWD/ada" gprbuild -p -P ada/tests/ams_mel_rf_only.gpr
LD_LIBRARY_PATH="$PWD/native/build-tests/lib:$PWD/native/build/lib" ada/tests/bin/ams_mel_rf_smoke
```

See `native/tests/test_rf_provider_version.c` for C sizing, atomicity and
error handling. `ada/tests/src/ams_mel_rf_tests.adb` exercises both owners
while DataMEL remains live. For example, with `Path` naming the mock DSO:

```ada
declare
   package A renames AMS.MEL.RF.Admin;
   package C renames AMS.MEL.RF.C2;
   Admin : A.Admin_MEL := A.Open (Path, "admin:version-full");
   C2 : C.C2_MEL := C.Open (Path, "c2:version-full");
   AV : constant AMS.MEL.Provider_Version := A.Query_Provider_Version (Admin);
   CV : constant AMS.MEL.Provider_Version := C.Query_Provider_Version (C2);
begin
   A.Close (Admin);
   C.Close (C2);
   Ada.Text_IO.Put_Line (AMS.MEL.Description (AV)); -- Admin 📡
   Ada.Text_IO.Put_Line (AMS.MEL.Description (CV)); -- C2 📡
end;
```

## Coverage and reconciliation

Started from fetched `origin/main` `a9e598afd08686561dad5c5af3fc7a2451998432`,
tree `77c31ecdfc05a6f729cd0eca28f5e3967961cf7f` (#320). Native and Ada RF
inherited coverage moves 12/84 → 14/84, provider version exposures 1/6 → 3/6.
DataMEL was already complete. COSITEMEL, DEAMEL and MonitorMEL remain missing;
the unique declaration remains partial, so both operation counts stay 65/227.
Rust sys and private Python ctypes add raw declarations only, with no safe
credit. No real-provider, hardware, callback-quiescence or compliance claim.

The merged ledger predates three changes already in #320's first parent.
Separate transition evidence reconciles only those changes: #322 Python
Scheduling prioritized send (no value-facet promotion), #323 Rust
Instrumentation buffer registration and unregistration, and #324 HealthStatus
LFStatus registration, snapshot and two enumerations. The latter reuse the
existing IR/Ada reviewed entries; Rust and Python LFStatus remain raw only.
No IR implementation, authoritative IR/Ada inventory, vendor or policy edits.

## Qualification

Local Linux, separate mock providers only. Baseline `a9e598a` failed its
[hosted policy job](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49192119436)
on stale source checkpoints. The RF record covers eight layer events; the
separate `-merged-main` record covers 21 events, including derived interface
roll-ups. No denominator change or regression. The pooled operation change
267 → 269 of 933 is entirely merged IR work, not RF.

- `make format-ada`, `make check-ada-format`, `make check-ada-docs-changed`:
  passed; two public declarations, no annotation gaps. The external native
  GPR emits its existing no-C-sources project warning.
- `make native`, `make test-native`: passed; 1,374/1,374. Focused CTest
  selection above: 3/3. Production Release builds from the baseline Git
  archive and candidate with `cmake -S native -B "$build" -DCMAKE_BUILD_TYPE=Release -DAMS_MEL_BUILD_TESTS=OFF`
  and `cmake --build "$build"` passed. Sorted `nm -D --defined-only` facade
  names grew 376 → 378: only the two named queries, both `@@AMS_MEL_0.1`.
  The installed header diff is additive, with no layout or status changes.
- `make test-ada` and the focused RF executable above passed, including
  safe version errors and snapshots. The full gate also ran 103 IR controls,
  smoke and examples. No real provider was loaded.
- `make test-rust test-python`: passed; Rust 1,142 passed, 18 ignored;
  Python 1,283 passed. Both include compiled C ABI probes and exact export
  inventories. `cargo check --manifest-path rust/Cargo.toml --workspace --all-targets`,
  `cargo clippy --manifest-path rust/Cargo.toml --workspace --all-targets -- -D warnings`
  and `cargo fmt --manifest-path rust/Cargo.toml --all -- --check` passed.
  A separate import against the baseline DSO exposed an eager ctypes lookup;
  after switching to optional lookup, baseline import passed with both raw
  names unavailable. Current ABI tests still require both functions.
  `python3 scripts/qualify_python_reference.py` with `AMS_MEL_NATIVE_LIB`
  pointing at the candidate production library passed (278 public exports).
- `make generate-mel-api-coverage`, `make test-mel-api-coverage` (36 tests)
  and `MEL_BASE=origin/main make check-mel-api-coverage-delta` passed after
  reviewing and recording the 29 initially unmatched transitions.
- `python3 scripts/check_doc_source_integrity.py` passed (825 vendor files,
  eight workflows); `python3 scripts/check_final_newlines.py` passed after
  correcting the new C test's final newline. `git diff --check` passed.

### Documentation and requalification notes

`make test-policy` passed (486 controls), as did `make check-mel-api-coverage`.
On `2353afda257ad5d3942fca0bff83fdddf1465192` (tree
`b23ec3299acadcd6d8687f9274e8ed8f7b663227`), pinned `make docs` exposed
`GNATDOC.NOT_IMPLEMENTED` on a generic subprogram in the RF private spec.
Use a synchronous access-to-function parameter instead. Each family binds its
own typed handle in a local function. No callback goes to the provider or is
stored. No public profile, ABI, coverage decision or documentation policy
changed in this correction. A Python rerun that overlapped Alire replacing
its native test tree lost the mock DSOs; that run failed and is not evidence.
Use a separate copy of the test tree for independent Python reruns.

## Integration after MEL-COVERAGE-002-R1

Reconciled the previously reviewed HEAD `76cd178b2fc6816074c0ea9d993648f3dfef6efc` with merged main `4633f93694f3b8df8a863c979842c58c3c9b963f` (PR #331). The original RF implementation and test blobs are preserved. The CMake test registration was combined with the intervening #325 changes; no other implementation file overlapped. The earlier shared inventory edits and generated aggregates are superseded by the immutable merged baseline. The #322–#324 decisions are already represented in that baseline and are not replayed.

Current coverage authority: [task-owned RF evidence record](coverage/changes/ada/rf/rfmel-ada-001-provider-version.json), containing eight decisions and 33 scoped source checkpoints over 22 paths. Native/Ada Admin and C2 inherited version queries become complete; Rust/Python remain raw-only. No unique RF operation is promoted, and no denominator change is intended. The original qualification above applies to the earlier feature tree; exact reconciled-tree coverage validation, regression suites and documentation are required in hosted CI. This connector-based integration did not execute a fresh local build.

## Reconciliation with merged higher-bit-depth acquisition and Scheduling Disable

The previous migrated head `b76aaef6ea78e9c19aad5cdbd2d260cbbcdf18ed` passed all nine Bootstrap jobs and API Documentation ([Bootstrap](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49216209293), [Documentation](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/49216209344)). Those results apply to the prior integration, not the current candidate.

Main has advanced to `ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7` (merged #328). The current GitHub integration tree retained the independent #330 IR ABI additions and both RF version query additions. The export map contains 378 entries on main and 380 on the proposed combined tree, with two additive RF exports. Updated only the exact Rust and Python export-inventory count assertions from the previously independent 378 to 380; the exact-name checks remain intact. The RF implementation and functional regressions are unchanged.

In the unmerged task-owned RF evidence record, refreshed eight scoped fingerprints, including five shared dependencies now explicitly following `irmel-ada-048`: the private Ada import spec, C header, export map, Rust sys declarations and Python raw context. The affected identities include the merged IR predecessor's affected IDs. Existing merged records and frozen inventory inputs remain unchanged. The same eight RF inherited decisions and 33 checkpoints are retained. No additional safe coverage, denominator or exclusion changes are intended.

This connector-based integration verified the export-map count, source checkpoints against the prior merged IR digests, and current integration identity. It did not run a fresh local build or the repository coverage checker. Exact new-head hosted Bootstrap and documentation qualification remain mandatory; the 380 count is a source inventory result, not a newly executed production binary audit.
