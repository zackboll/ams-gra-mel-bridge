# NATIVE-QA-012-R1 — Shutdown runner evidence integrity

This responds to the two independent manual review findings on PR #402.
The campaign disposition remains `CAMPAIGN_COMPLETE_WITH_LIMITATIONS`.

## Runner contract

`qualify-native-shutdown.sh` is **not resumable**. Pass a new path under an
existing parent. Atomic directory creation claims the output path; an existing
path, even an empty directory, is refused without writing to it or emitting a
completion marker. The owner acquires a nonblocking exclusive `flock` on the
directory before installing the status-writing exit handler. A lock failure
does not publish a qualification status. Use a different path for a new run,
and retain interrupted and completed runs as separate evidence. The matrix
runner's separate resumption rules are unchanged.

The shutdown runner no longer reads any previous step status. It records the
commands, raw exits, logs, and test evidence of the new invocation only. In
particular, an old directory cannot provide a pass, regardless of whether its
status is valid or malformed, its evidence is missing or modified, or its mock
DSOs have changed. Refusing the directory does not authenticate or invalidate
it: review completed evidence against its original sealed manifest, outside
the runner.

## Validation and evidence reuse

- `bash -n native/scripts/qualify-native-shutdown.sh` passed.
- `python3 -W error -m unittest discover -s scripts -p test_native_shutdown_qualification.py -v`
  passed eight controls without building or running native code. The live
  concurrency control pauses an actual runner after it has acquired the lock
  and written evidence. The competing invocation leaves that evidence untouched
  and emits no completion marker; the original runner publishes its own exit.
  The suite also covers lock-acquisition failure before status publication.
  `make test-policy-controls` discovers these controls through its own recipe.
- `sha256sum --strict -c` verified all three historical campaign manifests:
  738 QA-012 entries, 395 QA-012A entries, and 333 QA-012B entries. No historical
  seal, result, or sanitizer failure disposition is changed. Native shutdown,
  sanitizer, and language executions were not repeated for this tooling change.
- Exact delivered-head policy, coverage, and pinned documentation results are
  recorded in the PR re-review handoff, separately from the historical seals.

There are no production, public ABI, retention, sanitizer instrumentation, or
coverage decision changes. The controls exercise output ownership and refusal,
not the native shutdown behavior or the integrity of an arbitrary directory
modified by another process.
