"""Source-derived generation and presentation verification.

The normal docs_ci runner generates once. Explicit qualification may repeat
generation and enumerate every eligible type-link occurrence. Neither path
compares current warnings or coverage to a frozen completeness baseline.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import feature_source as source

def production_fingerprint(root, candidate):
    """Complete compiled/binding/provider/vendor/test inputs, not artifact claims."""
    entries = source.tree(root, candidate)
    protected = {name: list(value) for name, value in entries.items()
                 if name.startswith(('native/', 'ada/', 'rust/', 'python/', 'integration/'))
                 or name == 'Makefile' or name.endswith('.gpr')}
    require(protected, 'empty production-source identity')
    return sha(canonical(protected))


def publication_authority(root, candidate, *, target=None, pristine=None, published=None):
    """Bind publication to qualified main CI, with no per-feature approval ledger."""
    import os
    import build_enhanced_site as p
    commit = source.revision(root, candidate)
    require(os.environ.get('GITHUB_EVENT_NAME') == 'push' and
            os.environ.get('GITHUB_REF') == 'refs/heads/main' and
            os.environ.get('GITHUB_SHA') == commit, 'only event-bound main may publish')
    require(source.revision(root, 'HEAD') == commit, 'publication checkout differs')
    require(pristine and published, 'missing publication fingerprints')
    return {'kind': 'qualified-main-ci', 'commit': commit,
            'tree': source.git(root, 'rev-parse', commit + '^{tree}').decode().strip(),
            'production_sha256': production_fingerprint(root, commit),
            'pristine_sha256': p.fingerprint(pristine), 'published_sha256': p.fingerprint(published)}


def require(condition, message):
    if not condition:
        raise ValueError("source epoch: " + message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def export(root, commit, destination):
    objects = source.tree(root, commit)
    for name, (mode, oid) in objects.items():
        require(mode in {"100644", "100755"}, "nonregular source object: " + name)
        path = destination / name
        require(not path.is_absolute() or path.is_relative_to(destination), "unsafe source path")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source.git(root, "cat-file", "blob", oid))
        path.chmod(0o755 if mode == "100755" else 0o644)


def coverage_guide(directory):
    """Derive the authored guide only inside a disposable Git export."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
    import check_mel_api_coverage as coverage
    records, _, layers, tasks = coverage.validate(directory)
    guide = coverage.outputs(directory, records, layers, tasks)['api-map.html']
    (directory / 'docs/guides/api-map.html').write_text(guide)


def export_publication(root, commit, destination):
    """Reconstruct immutable source and its derived guide for every renderer/audit.

    Historical source without structured MEL coverage retains its tracked
    guide. Current source must pass the coverage gate before the guide is
    derived. Git objects and the original checkout remain unmodified.
    """
    export(root, commit, destination)
    if (destination / 'docs/coverage/scopes.json').exists():
        coverage_guide(destination)


def run(command, cwd, log):
    result = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    with log.open("ab") as stream:
        stream.write(("$ " + " ".join(map(str, command)) + "\n").encode() + result.stdout)
    require(result.returncode == 0, "command failed; see " + str(log))


def compiler():
    path = shutil.which('gnat')
    require(path, 'qualified GNAT unavailable')
    gnat = Path(path).resolve()
    require(subprocess.check_output([gnat, '--version'], text=True).splitlines()[0] == 'GNAT 16.1.0',
            'unqualified GNAT')
    require(subprocess.check_output([gnat.with_name('gnatmake'), '--version'], text=True).splitlines()[0] ==
            'GNATMAKE 16.1.0', 'unqualified GNATMAKE')
    return gnat


def toolchain(prefix):
    prefix = Path(prefix).resolve()
    version = subprocess.run([str(prefix / "bin/gnatdoc"), "--version"], capture_output=True, text=True)
    require((version.stdout + version.stderr).strip() == "GNATdoc 26.0.0 (20260415)", "unqualified GNATdoc")
    compiler()
    require(subprocess.check_output(["gprbuild", "--version"], text=True).startswith("GPRBUILD 26.0.0 (2026-04-15)"), "unqualified GPRbuild")
    return prefix


def generate(root, commit, directory, prefix, log, *, native_only=False):
    """Generate in a fresh exported tree, using trusted Python consumers only."""
    import sys
    trusted = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(trusted / "scripts"))
    from gnatdoc_inventory import specifications
    from check_doc_coverage import measure
    from ada_examples import References

    export_publication(root, commit, directory)
    public, _ = specifications(directory)
    obj = directory / "obj/docs"
    obj.mkdir(parents=True)
    (obj / "public-sources.txt").write_text("".join(p.name + "\n" for p in public.values()))
    run(["gprbuild", "-p", "-P", "docs_api.gpr", "-u", "-c", "-gnatc"], directory, log)
    site = directory / "_site"
    native = subprocess.run([str(prefix / "bin/gnatdoc"), "-P", "docs_api.gpr", "--backend", "html",
                             "--generate", "public", "--style", "trailing", "--warnings", "-O", str(site / "api")],
                            cwd=directory, capture_output=True, text=True)
    warning_text = native.stdout + native.stderr
    (obj / "gnatdoc.log").write_text(warning_text)
    with log.open("ab") as stream:
        stream.write(warning_text.encode())
    require(native.returncode == 0 and not re.search(r"(^|\s)(error:|fatal:|ignore file due to)", warning_text, re.I), "incomplete native generation")
    # Diagnostics are information, never a documentation-completeness gate.
    from classify_gnatdoc_warnings import classify
    from compare_gnatdoc_warnings import WarningComparisonError
    try:
        warnings = classify(warning_text, directory)
    except (ValueError, WarningComparisonError) as error:
        warnings = {"classification_error": str(error), "raw_log": "gnatdoc.log"}
    (obj / "warnings.json").write_bytes(canonical(warnings))
    report = measure(site, directory)
    (obj / "coverage.json").write_bytes(canonical(report))
    ledger = report["native"]
    (obj / "native-anchors.json").write_bytes(canonical(ledger))
    references = References(directory, site, ledger=ledger)
    if native_only:
        return site, report, references
    # The official enhancer is the only production portal renderer. Keep this
    # source/native site pristine: copy only the nine authored assets from its
    # full publication; API enhancement is independently checked below.
    portal = directory / "_authored-publication"
    enhance(site, directory, report, references, portal, deep=False, verify_output=False)
    references.authored_publication = portal
    import authored_html
    data = authored_html.manifest(directory)
    for name in [data['home'], *(e['path'] for e in data['guides']), data['stylesheet']]:
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((portal / name).read_bytes())
    from validate_docs import validate
    validate(site, directory, ledger)
    return site, report, references


def prepare_source(root, site):
    import source_modes
    import source_view_audit
    if source_modes.selected(root) != 2:
        return source_view_audit.prepare(root, site)
    import body_source_inventory as ownership
    import body_view_audit as body
    specs, bodies = ownership.inventory(root)
    return body.bind(root, site, specs, bodies, body.evidence(root, site, specs, bodies))


def enhance(site, root, report, references, output, *, deep=True, verify_output=True):
    """Pinned renderer plus consumer-owned restoration and independent catalog."""
    import build_enhanced_site as p
    require(not output.exists() and not any(q.is_symlink() for q in (output, *output.parents)),
            'publication output must be fresh with no symlink ancestors')
    require(not output.absolute().is_relative_to(site.absolute()), 'publication output inside pristine')
    retained = getattr(references, 'authored_publication', None)
    if retained is not None and retained.exists():
        shutil.copytree(retained, output)
        references.authored_publication = None
        shutil.rmtree(retained)
        if deep:
            # Qualification (unlike the ordinary single pass) re-executes the
            # actual renderer and verifier on the complete candidate.
            import authored_html
            from dataclasses import replace
            from ada_gnatdoc_enhancer.config import load
            from ada_gnatdoc_enhancer.pipeline import enhance as renderer, verify
            config = replace(load(root, prepare_source(root, site)),
                             guide_sha256=sha(canonical(authored_html.contract(root, site, report))))
            before = p.files(output)
            renderer(config, output)
            verify(config, output)
            require(p.files(output) == before, 'non-idempotent complete publication')
        if verify_output:
            return verify_presentation(site, root, report, references, output, deep=deep)
        return None
    from ada_gnatdoc_enhancer.pipeline import enhance as renderer, verify
    p.tool()
    # Renderer needs a native ledger; supply only the independently measured one
    # in the disposable export, never authorize/modify the candidate's ledger.
    (root / "docs/gnatdoc-native-anchors.json").write_text(json.dumps(report["native"]))
    import authored_html
    # The manifest is local build material, not a tracked or output authority.
    manifest_path = root / 'docs/gnatdoc-authored.json'
    if manifest_path.exists():
        expected = canonical(authored_html.contract(root, site, report))
        require(manifest_path.read_bytes() == expected, 'authored authority changed')
        manifest_path.unlink()
    config = authored_html.bind(root, site, report, prepare_source(root, site))
    api_stage = output.parent / (output.name + "-api")
    api_stage.mkdir()
    shutil.copytree(site / "api", api_stage / "api")
    renderer(config, api_stage)
    verify(config, api_stage)
    if deep:
        before = p.files(api_stage)
        renderer(config, api_stage)
        verify(config, api_stage)
        require(p.files(api_stage) == before, "non-idempotent enhancement")
    shutil.copytree(api_stage, output)
    if verify_output:
        return verify_presentation(site, root, report, references, output, deep=deep)
    return None


def verify_presentation(site, root, report, references, output, *, deep=False, source_result=None):
    """Restore every native byte and check all destinations without regenerating."""
    import build_enhanced_site as p
    from local_type_audit import (Authority, restore_page, lex, IDENT, occurrence_key,
                                 require_complete_additions)
    from ada_gnatdoc_enhancer.util import sorted_json
    import api_catalog
    import symbol_audit
    p.tool()
    authority = Authority(root, site, ledger=report["native"])
    required_additions = authority.required_additions()
    symbols = symbol_audit.inventory(authority, site)
    raw, actual = p.files(site), p.files(output)
    from build_docs_portal import manifest as portal_manifest
    portal = portal_manifest(root)
    portal_names = {portal['home'], portal['stylesheet'], *(e['path'] for e in portal['guides'])}
    import search_audit
    import resize_audit
    import tomllib
    import source_view_audit
    import source_modes
    body_mode = source_modes.selected(root) == 2
    if body_mode:
        import body_source_inventory as ownership
        import body_view_audit as body
        specs, bodies = ownership.inventory(root)
        with tempfile.TemporaryDirectory(prefix='mel-gnat-xrefs-') as temp:
            compiled = ownership.compile_units(root, Path(temp) / 'compiled', specs, bodies)
        evidence = body.evidence(root, site, specs, bodies)
        source_pages, source_insertions, source_manifest, details = body.reconstruct(
            root, site, authority, specs, bodies, compiled, evidence)
        source_view_audit.check_pages(actual, source_pages)
        if source_result is not None:
            source_result.update(pages=source_pages, details=details, coverage=body.metrics(specs, bodies, details))
    else:
        source_pages, source_insertions, source_manifest = source_view_audit.qualify(root, site, authority, actual)
        if source_result is not None:
            source_result.update(pages=source_pages)
    source_extras = set(source_pages) | ({source_view_audit.CSS} if source_manifest else set())
    resizing = tomllib.loads((root / 'docs/gnatdoc-enhance.toml').read_text())['navigation'].get(
        'resizable_sidebar', False)
    require(set(actual) == set(raw) | p.EXTRAS | portal_names | search_audit.EXTRAS |
            (resize_audit.EXTRAS if resizing else set()) | source_extras,
            "unexpected/missing publication files")
    # Reverse feature order: resize, full search, symbols/navigation, native.
    index = resize_audit.qualify(actual) if resizing else actual['api/index.html'].decode()
    search_insertion, search_report = search_audit.qualify(root, site, report, authority, actual)
    audit = []
    for name, data in raw.items():
        if name.startswith("api/") and name.endswith(".html"):
            text = actual[name].decode()
            safe = (p.restore_navigation(search_audit.restore(index, search_insertion), symbols)
                    if name == "api/index.html" else
                     source_view_audit.restore(text, data.decode(), source_insertions[name], with_bodies=body_mode)
                    if source_manifest else text)
            require(not p.Page(safe).issues, "unsafe publication HTML")
            restored = p.restore_document(safe, data.decode(), name, authority)
            restored, occurrences = restore_page(Path(name).name, restored, authority)
            require(restored.encode() == data, "incomplete/fabricated native publication: " + name)
            audit.extend(occurrences)
        else:
            require(actual[name] == data, "changed CSS or authored page: " + name)
            if name.endswith(".html"):
                require(not p.Page(data.decode()).issues, "unsafe authored publication HTML")
            elif name.endswith(".css"):
                css = re.sub(r"/\*.*?\*/", "", data.decode(), flags=re.S)
                require("\\" not in css and not re.search(
                    r"@import|url\s*\(|expression\s*\(|-moz-binding|behavior\s*:", css, re.I),
                    "unsafe authored publication CSS")
    # Theme CSS is an additional renderer asset, not native input. Its complete
    # immutable installed bytes remain authority even for a changed source epoch.
    require_complete_additions(audit, required_additions)
    from ada_gnatdoc_enhancer.theme import asset
    require(actual['api/gnatdoc-theme.css'] == asset('gnatdoc-theme.css'), 'theme asset identity mismatch')
    manifest = {
        "schema_version": 1, "enhancer_version": p.VERSION, "gnatdoc_version": "26.0.0",
        "project": "AMS MEL Bridge", "original_api_html": {n: d.decode() for n, d in raw.items() if n.startswith("api/") and n.endswith(".html")},
        "native_css_sha256": sha(raw["api/gnatdoc.css"]),
        "source_sha256": {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in __import__('gnatdoc_inventory').specifications(root)[0].values()},
        "output_sha256": p.hashes({n: d for n, d in actual.items() if n not in {"api/gnatdoc.css", "api/presentation.json"}}),
        "counts": {"declaration_snippets": len(authority.sections), "linked_external_types": 0,
                   "linked_local_types": len(audit), "linked_types": len(audit),
                   "public_packages": len(authority.packages), "unrendered_renderer_exceptions": 1},
    }
    import authored_html
    authored = authored_html.contract(root, site, report)
    manifest['authored_source_blocks'] = {
        'manifest': 'docs/gnatdoc-authored.json', 'sha256': sha(canonical(authored)),
        'profile': 'executable-ada-catalog-v1', 'inputs': authored['inputs']}
    if source_manifest:
        manifest['source_view'] = source_manifest
        manifest['counts'].update(source_pages=len(source_insertions),
                                  source_links=sum(len(r[2]) for r in source_insertions.values()))
        if body_mode:
            manifest['counts'].update(body.counts(source_manifest))
    # Native-only input during generate still requires complete authored audits.
    from portal_audit import verify_portal
    from build_docs_portal import package_map
    verify_portal(output, root, portal, package_map(site, root, report['native']), references)
    # Enumerate every eligible occurrence from plain native snippets, independently
    # of renderer wrappers and counts, including newly added declarations.
    expected_occurrences = []
    for (page, anchor), entry in (authority.sections.items() if deep else ()):
        words = lex(entry['native'])
        for i, token in enumerate(words):
            if not IDENT.fullmatch(token[0]) or (i and words[i - 1][0] == '.'):
                continue
            end = i
            while end + 2 < len(words) and words[end + 1][0] == '.' and IDENT.fullmatch(words[end + 2][0]):
                end += 2
            spelling = entry['native'][token[1]:words[end][2]]
            try:
                identity, destination = authority.destination(spelling, entry['package'], entry)
                expected_occurrences.append(authority.occurrence(
                    page, anchor, entry['native'], token[1], words[end][2], spelling,
                    destination['page'] + '#' + destination['anchor'], identity))
            except ValueError:
                continue  # Ineligible grammar cannot acquire a type link.
    require(not deep or (len(audit) == len(expected_occurrences) and
            {occurrence_key(r): r for r in audit} == {occurrence_key(r): r for r in expected_occurrences}),
            "missing/extra source-derived type-link occurrence")
    require(actual["api/presentation.json"] == sorted_json(manifest).encode(), "source/renderer manifest mismatch")
    api_catalog.verify(actual["guides/api-map.html"].decode(), root, references)
    # Every old/new link must resolve; allowed navigation script is already pinned.
    pages = {n: p.Page(d.decode()) for n, d in actual.items() if n.endswith('.html')}
    from urllib.parse import urlsplit, unquote
    import posixpath
    for name, page in pages.items():
        require(len(page.ids) == len(set(page.ids)), "duplicate publication anchor")
        for link in page.links:
            parts = urlsplit(link)
            require(not parts.scheme and not parts.netloc, "external publication link")
            dest = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(parts.path))) if parts.path else name
            require(dest in actual, "missing publication destination")
            if parts.fragment:
                require(dest in pages and unquote(parts.fragment) in pages[dest].ids, "missing publication fragment")
    from check_live_docs_site import graph
    graph(actual, source_pages=source_pages)
    return {"symbols": symbols, "type_occurrences": audit, "files": p.hashes(actual),
            "search": search_report}


def qualify(root, target, candidate, output, prefix):
    root, output = Path(root).absolute(), Path(output).absolute()
    require(not output.exists(), "output must be fresh")
    evidence = source.qualify(root, target, candidate)
    return qualify_evidence(root, evidence, output, prefix)


def qualify_evidence(root, evidence, output, prefix):
    """Generate from an already established trusted policy/source classification.

    Only the orchestrator's Git/event checks may establish this classification;
    this Python entry is not an artifact manifest authorization interface.
    """
    root, output = Path(root).absolute(), Path(output).absolute()
    # Candidate generation must never mutate the caller's source classification;
    # the outer seal binds that small Git-derived record independently.
    evidence = __import__('copy').deepcopy(evidence)
    require(not output.exists(), "output must be fresh")
    target, candidate = evidence['target_commit'], evidence['candidate_commit']
    prefix = toolchain(prefix)
    output.parent.mkdir(parents=True, exist_ok=True)
    retained_log = output.parent / (output.name + "-generation.log")
    with tempfile.TemporaryDirectory(prefix="pol002-epoch-") as temp:
        workspace = Path(temp)
        log = retained_log
        new_site, report, references = generate(root, candidate, workspace / "candidate", prefix, log)
        publication = enhance(new_site, workspace / "candidate", report, references, workspace / "published")
        # A second completely separate export and native generation is mandatory.
        second_site, second_report, second_refs = generate(root, candidate, workspace / "second", prefix, log)
        second = enhance(second_site, workspace / "second", second_report, second_refs, workspace / "published-second")
        require(publication == second, "nondeterministic source/native/presentation regeneration")
        import build_enhanced_site as p
        require(p.files(new_site) == p.files(second_site), "nondeterministic pristine generation")
        evidence.update(native=report["native"], documented_elements=report["documented_elements"],
                        total_elements=report["total_elements"],
                        pristine=p.hashes(p.files(new_site)), publication=publication,
                        status="mechanically-qualified")
        output.mkdir(parents=True)
        shutil.copytree(new_site, output / "pristine")
        shutil.copytree(workspace / "published", output / "published")
        shutil.copyfile(log, output / "generation.log")
        (output / "epoch.json").write_bytes(canonical(evidence))
    return evidence


def verify(root, directory, target, candidate):
    """Artifacts cannot change source identity or grant approval to themselves."""
    import build_enhanced_site as p
    directory = Path(directory)
    value = json.loads((directory / "epoch.json").read_bytes())
    expected = source.qualify(root, target, candidate)
    require(all(value.get(k) == v for k, v in expected.items()), "source/manifest epoch mismatch")
    require(value.get("status") == "mechanically-qualified", "unapproved epoch status")
    require(p.hashes(p.files(directory / "pristine")) == value["pristine"], "pristine artifact mismatch")
    require(p.hashes(p.files(directory / "published")) == value["publication"]["files"], "publication artifact mismatch")
    return value


def verify_regenerated(root, directory, target, candidate, prefix):
    """Independently rebuild; a self-consistent artifact/manifest is not authority."""
    value = verify(root, directory, target, candidate)
    with tempfile.TemporaryDirectory(prefix="pol002-independent-") as temp:
        regenerated = qualify(root, target, candidate, Path(temp) / "epoch", prefix)
        require(value == regenerated, "artifact differs from independently regenerated source epoch")
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("qualify", "verify"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--gnatdoc-prefix", type=Path)
    args = parser.parse_args()
    target = source.trusted_target(args.root)
    result = (qualify(args.root, target, "HEAD", args.directory, args.gnatdoc_prefix)
              if args.command == "qualify" else verify_regenerated(
                  args.root, args.directory, target, "HEAD", args.gnatdoc_prefix))
    print(json.dumps({k: result[k] for k in ("target_commit", "candidate_commit", "candidate_tree", "status")}, indent=2))
