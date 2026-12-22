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
neighboring fixture was modified.

Coverage: source-only revalidation of the CameraProtect send test, from the
frozen PY-MEL-020 evidence. No coverage credit or contract change.
