# MEL-PARALLEL-003 — Independent native IR/RF test registration

Baseline: `14b65ea5268e70a56915b97ce7d40ba565278a1e` (PR #402), tree
`ad67ab0a93b81964d1a6e72688371b95f98aacb0`. No implementation or API change.

## Source ownership and evidence

The native CMake entry point includes the RF value, Data/Admin/C2, VA and Job
contract registrations from `native/tests/cmake/rf.cmake`, and the IR Track
metadata and update/system-data registrations from `native/tests/cmake/ir.cmake`.
Use the respective fragment for new domain tests. Both fragments run in the
original CMake directory and at the original positions, before the common exit
wrapper census. Additional existing test groups (including ProductRx, header
closure probes and allocation interposition) remain where they were.

Production, warning and sanitizer configuration, mock-provider targets,
shared bootstrap and shutdown tests, the automatic wrapping pass, retention
declarations, and installation/export configuration remain centrally owned.
No test source, public header, export map, or build-tree selection changed.

The existing scoped validator reads the two literal includes in place. The
registration evidence keys are still `native/CMakeLists.txt#cmake.target.*`
and `native/CMakeLists.txt#cmake.test.*`; generate hashes with
`python3 scripts/mel_scopes.py native/CMakeLists.txt`. The include directives
themselves are part of `@cmake-context`, not the domain units. Unknown shared
commands in a fragment and unsupported parsing are errors, not fallback evidence.
The sole [migration record](coverage/changes/native/common/mel-parallel-003-native-test-isolation.json)
is a source-only successor to `native-qa-011` for that shared context. No existing
review was rewritten and no classification, denominator, exclusion or
qualification changed.
