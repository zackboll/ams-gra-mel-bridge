# NATIVE-QA-009A — CameraProtect test-control DSO lifetime

The separate NATIVE-QA-009 qualification saw `finalize-observer` SIGSEGV in
4/30 starts on exact main (`c2695eeb`) and 2/30 on its candidate. In one
exact-main core, the fault was an instruction fetch in the unmapped IR mock
at offset `0x151222`, immediately after the futex wake in `promise::set_value`.
The recovered stack led through `mock_completion_release_family(8, 2)` to
Python's `ctypes` call. This explains that crash, not necessarily every
historical failure or either failure rate. The core and original logs remain
in the QA-009 worktree under `build/qa009/log/python-camera-protect-core/`.

Only the CameraProtect Python test now retains a temporary `RTLD_NOLOAD`
reference for lookup and invocation, and closes it in `finally` immediately
after the call. The fixture still checks native retention after both parents
close, before acquiring that temporary reference. It still checks timeout,
observer close/collection, admission, result caching and exactly one ordered
destruction/unload. A new `RTLD_NOLOAD` check after the existing unload
assertions verifies the mock is no longer resident. The ordering test checks
open → invoke → close on normal and exceptional return. No production,
provider, public binding, ABI, shutdown or sanitizer change.

Neighboring Python promise gates already pin across invocation: Calibration
Configuration and Status commands, Erase, and C2 SystemTrack response scope
their release pins to the call. Image Control, Stacked, Common Comms metadata,
and Calibration Status metadata hold a reference across their release calls
and explicitly close it. Calibration command observers borrow lookup pointers
while a live parent owns the DSO; these do not publish the last promise. No
neighboring fixture was modified. The native CameraProtect parent-first
fixture also pins across release; its other call sites keep an open native
owner or intentionally retain the graph. Some neighboring pins cover more
than one call and delay the unload observation until their explicit close;
this is not the stale-control-pointer defect.

Coverage: source-only revalidation of the CameraProtect send test, from the
frozen PY-MEL-020 evidence. No coverage credit or contract change.

## Local qualification

Exact main at intake: `33885153f0a0cd7a96c173f892ec8dd3a8910845`.
Raw logs and exit files are retained under `build/qa009a/log/`.

| Gate | Observed result |
|---|---|
| `python3 -W error -m unittest -v test_ir_camera_protect_command` | 19/19, including five real subprocess lifetime cases and the new deterministic call-order test. |
| `timeout 30s python3 -W error python/tests/test_ir_camera_protect_command.py --child <case>` | 30/30 starts for each of the five cases (150/150), each checking ordered teardown and actual unload. |
| `python3 -W error -m unittest -v` on the eight neighboring modules listed above | 199/199. These and the focused/repeat runs used the stable GCC Debug test tree. |
| `CMAKE_GENERATOR=Ninja CTEST_PARALLEL_LEVEL=12 make test-python` | Exit 0: 1,668/1,668 native, 1,519/1,519 Python, and `compileall` passed. |
| `python3 scripts/check_mel_api_coverage.py`; exact-main and PR-shaped `make check-mel-api-coverage-delta` | Exit 0; no coverage decisions, denominator, qualification or limitation changes. Ledger SHA-256 `af22123c117478dfb24f8dce49a073d9c7211878fafb4c81775314900a9e040b`. |
| GCC Release, `-DAMS_MEL_BUILD_TESTS=OFF` | `cmp` against the retained exact-main library passed; the native and production Python source trees are unchanged from that baseline. 404 versioned exports, no test exports or RPATH/RUNPATH, SONAME `libams_mel_c.so.0`; binary SHA-256 `cd2ea358ecae7eabe9bb3a656fe483d3148f49cdb81c3a71cad3f845cfdd8601`. |
| Whitespace and documentation-source policy | `git diff --check`, `scripts/check_final_newlines.py`, `scripts/check_doc_source_integrity.py`, and `scripts/check_ada_doc_annotations.py --base 33885153` passed; there were no changed public Ada declarations. |

The initial focused, repeat and neighboring runs overlapped the mandatory
gate's native relink. The focused run recorded four child import failures,
the neighboring run stopped on import, and five of the 150 launches failed
to import (`file too short` or `invalid ELF header`). Those failures and the
initial missing-final-newline check are retained, not relabeled as passes.
After the native link and CTest completed, the focused lanes were executed
once against the stable binaries (hashes checked before and after). The
mandatory full Python gate ran once and did not overlap a writer to its
native artifacts while executing Python. No hardware, real provider, or
additional sanitizer qualification is claimed.
