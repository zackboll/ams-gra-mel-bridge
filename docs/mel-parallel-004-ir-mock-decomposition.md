# MEL-PARALLEL-004 — Independent IR mock-provider development

Baseline: `02fe3406d64c4ca61343482d6bcd02efee45eb1f` (PR #404), tree
`13f5b24c940cb83810bba300de54ed2011b949fa`. The two open PRs at intake
were #403 (selective Image metadata) and #388 (BufferFlag). This pilot
changes neither feature area nor any production source or public interface.

## Family and runtime boundary

`native/tests/mock_ir/health_status.inc` owns `MockHealthStatusChannel`,
the Health-only rich MFA, subsystem and security payloads, and the LFStatus
delivery route and its exported `mock_emit_lf` test control. The literal
include follows the C2 callback macro teardown, before Instrumentation,
inside the original anonymous namespace. It is not a header or another
compiled source. CMake still builds one `libmock_ir_provider.so` from one
translation unit. The LF delivery function object has its original static
storage, initialization and destruction order; this refactor does not
extend the scenarios in which it is safe to use.

The class consumes `MockRouteOwner` and the owning Control's route table,
`MockCommonComms`, `MockNuc`, `ApplicationRegistration`, the shared BIT
payload builder, ready/held request helpers and their completion gate/worker
controls. Shared reentry, callback barriers, lifecycle and logging helpers
remain in the parent. Health-specific callback storage, producer join,
registration behavior and barrier calls move only as part of the class.
`MockControl` still constructs the same concrete channel, binds routes and
uses the same dynamic type checks on detach. No factory or control signature,
provider reference, lock, owner, admission rule or callback lifetime changed.

## Evidence

`python3 scripts/mel_scopes.py native/tests/mock_provider.cpp` interprets
only the fixed literal include. The fragment is read by the repository
source reader, not by resolving a C++ include search path. Its declarations
are parsed in the parent's lexical scope; they retain their existing path,
identity and digest. The literal directive and the existing `emit_lf` global
remain in `@mock-context`. No other global, directive, linkage/namespace
wrapper or source-location construct is accepted in the fragment. The
legacy inline layout remains readable for historical validation.

Of 216 source units, 215 are identical. The sole
[source-only migration record](coverage/changes/native/ir/mel-parallel-004-ir-mock-decomposition.json)
advances `@mock-context` from `native-qa-008` and carries forward its affected
IDs. No frozen record, decision, exclusion or denominator changed.

## Follow-up order

Extract Track next (parallel feature demand and existing scoped contracts),
then Scheduling (separate its payload helpers from the common request
machinery). Follow with Instrumentation (small boundary with shared buffer
registration), then StackedImage (observer and listener lifetimes need a
joint qualification). Defer C2 (shared completion and command helpers) and
Image (the widest buffer, control and callback dependencies, and active
feature work). Recheck open work and name tied ownership before each move.
This pilot reduces shared Git edit points, not compilation work: a change
to the fragment still rebuilds the entire mock translation unit.
