# MEL-DOC-QA-001 — Publication parity regression

[Run 50725302779, job 156526749467](https://github.com/zackboll/ams-gra-mel-bridge/actions/runs/50725302779/job/156526749467)
failed on `81a066f3dbc12fc8461e3b5d428432318befc845` at the Python fixture's
literal `__all__` assertion. The historical comparison source was
`769a4fbc1319c89335f152ae3bfed565a25cc8e9`. MEL-PARALLEL-002 moved export
ownership into the domain modules and made the flat package export list a
composition, so the old fixture could no longer make its source change.

The fixture now adds a documented class to the private `_types.py` in its
disposable clone, and imports and exports it through `common.py`. The package
initializer, frozen exports, and production source are untouched. Disposable
coverage evidence attests the new Common export unit and the changed `_types.py`
context, using the current live predecessor for the latter. The Ada RF child
package and Rust Common struct still use their existing source locations.
The Rust checkpoint covers only the changed file unit and the new Ada package
does not replace a reviewed source. No coverage decisions change.

The regression builds real publications and checks the canonical Python page
and Common ownership, byte equality outside Python after that stage, and the
new Ada search symbol and Rust struct page after the second stage. The existing
exact four-file resize comparison, cross-commit rejection, resealed mutation
tests, and source/artifact verification are unchanged.

## Qualification

The pinned local replay passed historical source-local parity at `769a4fbc`.
The exact-main coverage delta against `9766206b` has zero changed declarations
and no new coverage tasks. The delivery PR records the qualified HEAD, the
prospective merge tree, and the results of the full resize workflow replay
(three unittest suites, Chromium, artifact verification, and policy checks).
