# MEL-QUAL-004 — Evidence dependency classification

Local qualification separates a record's campaign and decision layers from
the paths cited as source evidence. A Python-owned record can cite a C ABI
declaration (`cabi:` in `native/include/ams_mel/abi.h`) or a whole-file vendored
Common/IR/RF MEL header without adding a native decision layer. The regular
file's Git blob and mode must match at both the integrated base and candidate;
an unchanged declaration digest alone is not enough if the file changed.

Use `make -j1 plan-local-qualification` in a clean committed worktree integrated
with fetched `origin/main`. A plan is not qualification. The selector resolves
current checkpoints with the existing source-scope and declaration extractors,
including ctypes dependency maps. A narrow record-bearing candidate must also
pass the existing strict current-tree validator before selection. The selected
execution profile still runs the unchanged strict, historical, integration
delta, and report checks; the preflight does not replace them.

Native changes anywhere in the diff, shared infrastructure, mixed-language
implementations or decision owners, unrecognized dependencies, and invalid
evidence require full local qualification (or fail snapshot verification before
a plan can be made). No ABI, validator, coverage ledger, workflow, hosted gate,
or historical evidence changes here. No coverage task record is needed.

An eligible Python implementation/test diff selects Python; an eligible
evidence-only diff selects evidence qualification. `LOCAL_TARGETED_PASS` is
not `LOCAL_FULL_QUALIFIED`, and neither status satisfies hosted CI or independent
manual technical review.
