# NATIVE-QA-012B — Mandatory qualification gate recovery

This follow-up changes only the C, Ada and Python test fixtures. It changes no
production or mock provider code, public interface, admission policy, or
sanitizer settings. See the [consolidated dashboard](native-qa-012-final-sanitizer-qualification.md)
for gate and delivery status. The QA-012 and QA-012A manifests verified all 738
and 395 entries respectively, with their published checksums unchanged. The
QA-012A admission-observation token correction is unchanged.

## Python: log lifetime after provider unload

The failing assertion was `StackedIsolatedTests.isolated`'s comparison of the
child's exit status with zero. The child exited `-6` with `could not append mock
lifetime event completion_owner_destroyed` and the deleted temporary-log path.
The original mandatory gate ran 1,520 tests with one failure (Make exit 2);
QA-012A reproduced the exact failure 9/20 times.

The exact frozen main `ae39bc941c8f353809f1ad4118b933ab75a53c1e` and candidate
`cd806a656aba27152657a9d44ec0d965d166c3bf` used separate source checkouts. Their
Python, facade build and mock inputs matched. The shared GCC Debug test facade
and provider artifacts independently matched the sealed artifact manifest;
the facade SHA-256 is `df180819c4252ab7b5e1d2f8d391ed689f4fbc6562c856ca7cd17917fd63f674`
and the IR mock SHA-256 is `9d482811fe0619ecf1bf0fa8b1dd0e65d1675ec3144c00b2d91a5204b6d9ae1e`.
The same child-exit assertion failed 9/20 on frozen main and 8/20 on the
candidate. The mock throw occurs synchronously, after the facade prepares its
worker. The send catch abandons worker launch, finishes the graph claim and
returns `PROVIDER_EXCEPTION`; a facade-only owner may still log afterward.
Neither the exception nor the observed provider unload orders the final
facade log write. The Python fixture removed the sink too early.

The Stacked subprocess now observes completion-owner retirement after the
existing exception, Close, unload-order and no-acquisition assertions and
before deleting the log. It also checks the single final Return owner event.
The focused test passed 40/40 times; all 53 Stacked tests passed. The first
full-gate attempt exposed the same sink-lifetime mistake in the Common
Channel cached-result test: the process aborted when writing
`worker_return_boundary`. The Common Channel fixture now uses its existing
bounded test-probe wait at teardown before restoring its environment and
deleting the log. The weak-view assertions still observe and validate unload
separately. Neither change suppresses diagnostics or adds a production join
guarantee. The combined focused suite passed 101/101 and `make -o test-native
test-python TEST_TREE=<verified GCC Debug tree>` passed all 1,520 tests and
the byte-compilation step (Make exit 0). The earlier aborted gate is retained.

## Alire: result publication precedes admission retirement

The Alire crate runs `ada/tests/bin/ams_mel_smoke`. The failing test is
`AMS_MEL_IR_Calibration_Configuration_Tests.Test_Held`, at
`C2.Submit_Calibration_Configuration (Channel, (23, 230))`. The native
`ams_mel_calibration_configuration::submit` refuses before dispatch, with
`AMS_MEL_RESOURCE_EXHAUSTED` and `async request limit reached`, mapped to
`AMS.MEL.RESOURCE_EXHAUSTED`. This is the configured one-permit Session
limit, not a provider resource error, allocation failure or host exhaustion.

Separate source checkouts, settings, build outputs and runtime DSOs were used
for the same exact main and candidate above. Both Alire builds passed; the
frozen-main Alire smoke reproduced the exception (exit 1), whereas the
candidate smoke happened to pass on that run. An isolated executable calling
the unchanged CalibrationConfiguration suite passed 40/40 unforced repeats
on each revision. GDB then forced only the ordering: stop the worker just
after notifying Wait for command `(21, 210)`, let the Ada caller run without
that worker retiring, and observe `(23, 230)` at the native admission-refusal
branch. Both revisions produced the same exception, stack and inferior exit
1. Separately, the original smoke binary under GDB reproduced the unhandled
exception. This distinguishes scheduling sensitivity from any candidate-only
regression or host limit.

The fixture now uses the existing CalibrationConfiguration completion-owner
probe to observe retirement before reusing the slot. `Wait` publishes the
result; closing an observer does not retire the worker. The final-owner
counter advances after destruction of the worker's `CompletionPermit`.
The existing `(22, 220)` refusal, pending timeouts, parent-first completion,
and observer Close/finalization tests remain in place. No limit, timeout, or
retry was increased. Python and Ada share the general need to distinguish a
public milestone from the worker tail, but not the failing operation or root
cause: Python removed a diagnostic sink early; Ada consumed the result and
attempted to reuse an admission slot it did not yet own. Neither involves the
test-only observation token leak corrected in QA-012A.

After `make format-ada`, `make check-ada-format` passed and the focused Ada
suite passed 40/40. With the same forced ordering, GDB observed the corrected
caller enter the family-8 owner probe before `(23, 230)`. Releasing the worker
then allowed submission and the focused executable exited 0. The corrected
`alr -n -C ada build` and `alr -n -C ada/tests run` both exited 0 in the isolated
settings and build tree. The earlier check-only attempt included an untracked
diagnostic driver and failed its formatting check; it did not execute tests.
The successful format check excludes that driver, which is used only for the
local focused replay.

## Buffer Foundation: independent fixture cleanup vs. retained init graph

The original 2,396 bytes / 30 allocations in each leak-enabled profile have
two separate Buffer owners as their direct roots (144 bytes each). The
throwing mock init stores the address before throwing. The facade keeps the
Buffer, storage, Session, Manager, Control and loader alive and publishes no
handle. The C fixture closes its ordinary Session handle; it cannot release
the ambiguous-init Buffer independently. The mock destructor reads the
initialized storage. Freeing it on the strength of an exception, or freeing
only selected children, is not justified by this contract.

The second original graph belonged to the fixture once the refused Close
returned the original live Buffer handle. The original `foundation-retained`
mock pins its extra reference in the Manager and has no release control. The
C test now uses the existing `foundation-address052-retained` scenario with
an independently relinquishable extra reference in the *same mock DSO*.
It still closes the public Session first and demands that native Close refuse
without changing the Buffer handle or destroying the Buffer or unloading its
provider. It then uses the existing mock drop hook, with an invocation-local
loader pin, and verifies that only the subsequent successful native Close
destroys the Buffer with storage live and unloads the provider. The original
non-relinquishable mock scenario remains unchanged for the language fixtures.
No permanent provider graph is disarmed, masked or suppressed.

The replay rebuilt only `test_ir_buffer` using original compiler/link flags,
checked original runtime and artifact hashes, and preserved CTest commands and
properties except for the rebuilt executable path. GCC Debug passed 11/11.
Each GCC and Clang ASan and combined ASan/UBSan profile with LSan enabled
passed ten neighbors and failed `ir_buffer_foundation` (CTest 8, evidence
validator 0). Each reports exactly **1,201 bytes / 15 allocations**, with the
ambiguous-init retention stack only. The eliminated 1,195 bytes / 15
allocations were the refused-Close fixture graph. The remaining diagnostic is
intentional safety retention, not a pass or a newly established production
defect. The ten QA-012A cross-family retained graphs were not rerun or changed.

## Local evidence identities

Evidence root: `/home/zboll/git/ams-native-qa-012/build/qa012b`. These are local
artifacts, not hosted results. Failed and interrupted attempts remain separate.

| Evidence | SHA-256 |
| --- | --- |
| `python-frozen.log` | `df0632886b59ac51919021a9b2fe28c9c416fcf72f633aba55f2637579881a8f` |
| `python-fixed-full.log` (aborted) | `c27f980fe1a3539aa3972fc883661185ed66abfb7fdf2b81f8276c42176f93a8` |
| `python-second-full.log` | `c70ffe5c9a18f0a5ef3e976810ad14224e5293a4ab676c46afaf62f6d92836ae` |
| `ae39bc94-alire-tests.log` | `05f39eb0653d397da23d65d861d6feb1327d1b16cce4f8cab319b7e81c6cc9ac` |
| `cd806a65-alire-tests.log` | `1b9c983f64bd937ad3f058eac28d18055fc5e17f0045de37267a3267a0c10bf3` |
| `ae39bc94-forced-order-r2.log` | `b1bb6e705e9b4750e8c867ddf47e4bd983c6aa437669cbe1fe5d1c5e8fef2d74` |
| `cd806a65-forced-order-r2.log` | `aa4965a8969059ffde0b0a7fbb110f887cd731954b2f6d182dbffa47a7d8f762` |
| `ada-fixed-r2/focused.log` | `d0d2499e7c51990bfc3db0a05166b589ecf8a528e695483391b7c993529d0d09` |
| `ada-fixed-r2/build.log` | `5a6ef36fd1488c3d5714b5a5018a3c0045fe443c35aeed8cf7727095febae963` |
| `ada-fixed-r2/tests.log` | `b7353ec22b8f50830e0fea9beb39bdd301820f76b79ecf8108e0b54c758b77e2` |
| `buffer-r3/gcc-asan/ctest.xml` | `1ae368c65a7daf5023b154f3ef3691e38fc5c4304cb5ee4781c685fd1666ff1a` |
| `buffer-r3/gcc-asan-ubsan/ctest.xml` | `fa4e81306ee6dcc93356424e1e2d34c1302afcb098cd16c71c2b0462a4768bd0` |
| `buffer-r3/clang-asan/ctest.xml` | `4683d1907f6f60cbf5666d892e9e29d7af6ca644a3cbb3817c3680bf9122b10b` |
| `buffer-r3/clang-asan-ubsan/ctest.xml` | `6942aef121bf1e76e10307e3cd4da64568873b03ece146eedbfd387921a43a58` |
