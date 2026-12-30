"""Opt-in local qualification; never substitutes for hosted integration checks."""

import argparse
from dataclasses import dataclass
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

import check_mel_api_coverage as checker
import mel_policy
import mel_python_abi
import mel_rust_abi
import mel_scopes
from mel_abi_migration import checkpoint as rust_checkpoint
from mel_evidence import Sources
from qualify_mel_coverage import ARTIFACTS, ROOT, Snapshot, require


MAIN = 'refs/remotes/origin/main'
LANGUAGES = frozenset(('python', 'ada', 'rust'))
SLUG = r'[a-z0-9]+(?:-[a-z0-9]+)*'
RECORD = re.compile(rf'docs/coverage/changes/(ada|native|python|rust)/(common|ir|rf)/{SLUG}\.json')
UPSTREAM_HEADER = re.compile(r'native/vendor/(?:common|ir|rf)-mel/include/[\w./-]+\.h(?:pp)?', re.ASCII)
ABI_HEADER = 'native/include/ams_mel/abi.h'
PROSE = re.compile(rf'docs/(?:py-mel|irmel-ada|rfmel-ada|rust-ir|rust-rf|mel-qual)-{SLUG}\.md')
PYTHON_REFERENCE_TEST = 'docs/tests/test_python_api_reference.py'
PYTHON_DOC_PAGES = frozenset(f'docs/python/{file}.html' for file in (
    'getting-started', 'index', 'ir-workflows', 'ownership-and-errors', 'rf-admin',
))
PYTHON_EXAMPLE = re.compile(r'python/examples/[a-zA-Z0-9_./-]+\.py')
PLAIN_DOCS = frozenset(('README.md', 'CHANGELOG.md', 'ada/README.md', 'python/README.md'))
MAKE_ENV = frozenset(('MAKEFLAGS', 'MFLAGS', 'GNUMAKEFLAGS', 'MAKEFILES', 'MAKEOVERRIDES'))
HOSTED_ENV = ('MEL_HEAD', 'MEL_BUILD', 'MEL_PR', 'GITHUB_EVENT_NAME', 'GITHUB_STEP_SUMMARY')
HOSTED_GATES = ('Bootstrap policy (including IR/MEL shards and exact integration delta), native '
                'matrix, build-tree isolation, Ada, Rust, Python; API documentation build and '
                'existing event-specific documentation qualification/deployment requirements')


@dataclass(frozen=True)
class Change:
    path: str
    status: str
    old_mode: str
    new_mode: str


def git(root, *args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', root, *args])


def changes(root, base, head):
    # Disable rename detection so both old and new dependencies are seen; use
    # raw modes so type/permission changes cannot masquerade as ordinary edits.
    entries = git(root, 'diff', '--raw', '-z', '--no-renames', '--no-ext-diff',
                  '--ignore-submodules=none', base, head, '--').split(b'\0')
    require(entries[-1] == b'' and len(entries) % 2 == 1, 'invalid Git change inventory')
    result = []
    for meta, path in zip(entries[:-1:2], entries[1::2]):
        before, after, _, _, status = meta.removeprefix(b':').decode('ascii').split()
        result.append(Change(os.fsdecode(path), status, before, after))
    return result


def kind(change):
    path = change.path
    if path.startswith('native/') or path in {'CMakeLists.txt', 'CMakePresets.json'}:
        return 'native-abi'
    if PYTHON_EXAMPLE.fullmatch(path) and (change.status, change.old_mode, change.new_mode) in (
        ('A', '000000', '100755'), ('M', '100755', '100755'),
    ):
        return 'python'
    if (change.old_mode, change.new_mode) != {
        'A': ('000000', '100644'), 'M': ('100644', '100644'), 'D': ('100644', '000000'),
    }.get(change.status):
        return 'ambiguous'
    if RECORD.fullmatch(path) and change.status == 'A':
        return 'evidence'
    if path in PLAIN_DOCS | PYTHON_DOC_PAGES or (PROSE.fullmatch(path) and change.status == 'A'):
        return 'documentation'
    if PROSE.fullmatch(path):
        # An existing task note may be linked from an immutable evidence record.
        return 'evidence-note' if change.status == 'M' else 'ambiguous'
    # Removals of executable inputs (including one half of a rename) are not
    # routine changes: they can change discovery or remove a dependency.
    if change.status == 'D':
        return 'ambiguous'
    if (path == PYTHON_REFERENCE_TEST or
            re.fullmatch(r'python/(?:ams_mel|examples|tests)/[a-zA-Z0-9_./-]+\.py', path) or
            re.fullmatch(r'python/tests/(?:abi_probe(?:_common|_ir|_rf)?\.[ch]|public_api_baseline\.json)', path)):
        return 'python'
    if re.fullmatch(r'ada/(?:src|tests/src)/[a-zA-Z0-9_-]+\.ad[sb]', path):
        return 'ada'
    if (re.fullmatch(r'rust/ams-mel(?:-(?:common|ir|rf|sys))?/(?:src|tests|examples)/'
                     r'[a-zA-Z0-9_./-]+\.rs', path) or path == 'rust/ams-mel-sys/tests/abi_probe.c'):
        return 'rust'
    if path.startswith(('scripts/', 'docs/coverage/', 'docs/tools/', 'docs/tests/', '.github/')) or path == 'Makefile':
        return 'shared-validation'
    return 'ambiguous'


def select(kinds, evidence_owners, *, force_full=False, main_base=True):
    if force_full or not main_base or not kinds:
        return 'full'
    if kinds - (LANGUAGES | {'documentation', 'evidence', 'evidence-note'}):
        return 'full'
    languages = kinds & LANGUAGES
    if len(languages | evidence_owners) > 1 or evidence_owners - LANGUAGES:
        return 'full'
    if languages:
        return next(iter(languages))
    return 'evidence' if kinds & {'evidence', 'evidence-note'} else 'documentation'


def record_owners(snapshot, paths):
    """Classify new records, proving dependency identity, not coverage fidelity."""
    base, head, _ = snapshot.identity
    sources = Sources(snapshot.root)

    @lru_cache(None)
    def base_entry(path):
        entry = git(snapshot.root, 'ls-tree', '-z', '--full-tree', base, '--', f':(literal){path}')
        if not entry:
            return None
        meta, name = entry.split(b'\t', 1)
        mode, obj_type, oid = meta.decode('ascii').split()
        require(obj_type == 'blob' and name == os.fsencode(path) + b'\0',
                f'ambiguous base source: {path}')
        return mode, oid

    @lru_cache(None)
    def digests(path):
        text = sources.read(path)
        if path in mel_scopes.COMPOSABLE:
            return mel_scopes.hashes(mel_scopes.scoped_parts(path, text, read=sources.read))
        return mel_scopes.units(path, text)

    owners = set()
    for path in paths:
        owner = RECORD.fullmatch(path)[1]
        record = json.loads(git(snapshot.root, 'show', f'{head}:{path}'),
                            object_pairs_hook=mel_policy.unique_object)
        require(isinstance(record['changes'], list) and isinstance(record['sources'], list),
                f'invalid evidence record: {path}')
        layers = {decision['layer'] for decision in record['changes']}
        require(not layers - {owner}, f'cross-layer evidence decisions: {path}')
        owners.add(owner)
        for source in record['sources']:
            name, unit = source['path'], source['unit']
            require(isinstance(unit, str) and unit, f'invalid source unit: {name!r}')
            file = Path(name)
            require(str(file) == name and not file.is_absolute() and '..' not in file.parts and
                    file in snapshot.files, f'missing or unsafe evidence dependency: {name!r}')
            mode, oid = snapshot.files[file]
            shared_declaration = owner == 'python' and (
                (name == ABI_HEADER and unit.startswith('cabi:')) or
                (UPSTREAM_HEADER.fullmatch(name) and unit == 'file'))
            if shared_declaration:
                require(mode == '100644' and base_entry(name) == (mode, oid),
                        f'declaration dependency differs from integrated base: {name}')
            else:
                require(kind(Change(name, 'M', mode, mode)) == owner,
                        f'unrecognized or cross-language evidence dependency: {name}')

            if name in mel_python_abi.PATHS:
                index = sources.python_abi()
                key = unit.removeprefix(mel_python_abi.PREFIX)
                require(unit.startswith(mel_python_abi.PREFIX) and index.owner.get(key) == name,
                        f'unrecognized declaration checkpoint: {name}#{unit}')
                expected = mel_python_abi.checkpoint(index, key)
            elif name == mel_rust_abi.PATH:
                require(unit.startswith(mel_rust_abi.PREFIX), f'unrecognized Rust checkpoint: {unit}')
                expected = rust_checkpoint(sources.rust_abi(), unit.removeprefix(mel_rust_abi.PREFIX))
            else:
                expected = {'sha256': digests(name)[unit]}
            require({k: source[k] for k in ('sha256', 'dependencies') if k in source} == expected,
                    f'stale or malformed source checkpoint: {name}#{unit}')
    return owners


@dataclass(frozen=True)
class Step:
    name: str
    argv: tuple
    runtime: bool = False


def make(*targets, runtime=False):
    return Step('+'.join(targets), ('make', '-j1', *targets), runtime)


def script(name, *args):
    return Step(name, (sys.executable, '-B', f'scripts/{name}.py', *args))


def rust_checks():
    manifest = ('--manifest-path', 'rust/Cargo.toml')
    return (Step('rust-check', ('cargo', 'check', *manifest, '--workspace'), True),
            Step('rust-clippy', ('cargo', 'clippy', *manifest, '--workspace', '--all-targets', '--', '-D', 'warnings'), True),
            Step('rust-format', ('cargo', 'fmt', *manifest, '--all', '--', '--check'), True))


def required_steps(profile, base, changed):
    require(profile in LANGUAGES | {'documentation', 'evidence', 'full'}, 'unknown local qualification profile')
    steps = [Step('whitespace', ('git', '--no-replace-objects', 'diff', '--check', base, 'HEAD', '--'))]
    if profile in ('evidence', 'full'):
        steps.append(make('qualify-policy'))
    else:
        steps.extend((script('check_final_newlines'), script('check_doc_source_integrity'),
                      make('qualify-mel-api-coverage'), make('test-docs-ci')))
    if profile in ('ada', 'full') and any(re.fullmatch(r'ada/src/[^/]+\.ads', c.path) for c in changed):
        steps.append(script('check_ada_doc_annotations', '--base', base))
    if profile == 'full':
        steps.append(make('test-build-isolation', 'check-ada-format', 'test-ada', 'test-python', 'test-rust', runtime=True))
        steps.extend(rust_checks())
    elif profile == 'python':
        steps.append(make('test-python', runtime=True))
    elif profile == 'ada':
        steps.append(make('check-ada-format', 'test-ada', runtime=True))
    elif profile == 'rust':
        steps.append(make('native', 'test-rust', runtime=True))
        steps.extend(rust_checks())
    return steps


def checkout_clean(root):
    require(not git(root, 'status', '--porcelain=v1', '--untracked-files=all'), 'qualification checkout changed')


def execute(snapshot, env, steps):
    outputs = frozenset()
    runtime = None
    with tempfile.TemporaryDirectory(prefix='mel-qualify-local-') as temp:
        for step in steps:
            snapshot.check(outputs)
            cwd = snapshot.root
            if step.runtime:
                if runtime is None:
                    runtime = Path(temp) / 'runtime'
                    mel_policy.checkout(snapshot.root, runtime, snapshot.identity[1])
                    staged = Snapshot(runtime, snapshot.base)
                    require(staged.identity == snapshot.identity, 'runtime qualification snapshot differs')
                    staged.check()
                cwd = runtime
            print(f'RUN {step.name}: {shlex.join(step.argv)}', flush=True)
            subprocess.run(step.argv, cwd=cwd, env=env, check=True)
            if step.name in ('qualify-policy', 'qualify-mel-api-coverage'):
                outputs = ARTIFACTS
            if step.runtime:
                checkout_clean(cwd)
                require(git(cwd, 'rev-parse', 'HEAD').strip().decode() == snapshot.identity[1],
                        'runtime qualification HEAD changed')
            snapshot.check(outputs)
            print(f'PASS {step.name}', flush=True)


def run(root, env, *, force_full=False, plan_only=False):
    require(not any(env.get(key) for key in HOSTED_ENV), 'local qualification cannot run in hosted event mode')
    base_ref = env.get('MEL_BASE', MAIN)
    require(base_ref and not base_ref.startswith('-'), 'MEL_BASE must identify an integrated commit')
    require(env.get('MEL_POLICY_WORKERS', '1') in ('1', '2'), 'MEL_POLICY_WORKERS must be 1 or 2')
    # Plan uses the same verified snapshot as execution. No HEAD/worktree mix,
    # ignored build cache, staged change or moving input may yield a local pass.
    snapshot = Snapshot(root, base_ref)
    snapshot.check()
    base, head, tree = snapshot.identity
    require(git(root, 'rev-parse', '--is-shallow-repository').strip() == b'false', 'full Git history required')
    require(git(root, 'merge-base', '--all', base, head).strip().decode() == base,
            'baseline is not integrated; reconcile current main first')
    with_main = subprocess.run(['git', '--no-replace-objects', '-C', root, 'rev-parse', '--verify', MAIN],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    main_base = with_main.returncode == 0 and with_main.stdout.strip().decode() == base
    changed = changes(root, base, head)
    classified = [(c, kind(c)) for c in changed]
    evidence_owners = set()
    for change, label in classified:
        if label == 'evidence-note':
            prefix = change.path.removeprefix('docs/')
            for language, prefixes in (('python', ('py-mel-',)), ('ada', ('irmel-ada-', 'rfmel-ada-')),
                                       ('rust', ('rust-ir-', 'rust-rf-'))):
                if prefix.startswith(prefixes):
                    evidence_owners.add(language)
    kinds = {label for _, label in classified}
    profile = select(kinds, evidence_owners, force_full=force_full, main_base=main_base)
    records = [c.path for c, label in classified if label == 'evidence']
    if records and profile != 'full':
        try:
            evidence_owners.update(record_owners(snapshot, records))
            profile = select(kinds, evidence_owners)
            if profile != 'full':
                # Scope identity is not proof of valid decisions, predecessors,
                # or completeness of the supplied evidence. The execution gate
                # still runs the unmodified strict and historical validators.
                checker.validate(root)
        except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError,
                AttributeError, IndexError, SyntaxError, RecursionError) as error:
            print(f'Full required: evidence classification failed: {error}', flush=True)
            profile = 'full'
    steps = required_steps(profile, base, changed)
    print(f'PROFILE {profile} base={base} head={head} tree={tree} '
          f'policy_workers={env.get("MEL_POLICY_WORKERS", "1")}', flush=True)
    for c, label in classified:
        print(f'CHANGE {label} {c.status} {c.path!r}', flush=True)
    if not main_base:
        print(f'Full required: base is not {MAIN}', flush=True)
    for step in steps:
        print(f'REQUIRED {step.name}: {shlex.join(step.argv)}', flush=True)
    print(f'HOSTED_CI_PENDING: {HOSTED_GATES}', flush=True)
    snapshot.check()
    if plan_only:
        print('PLAN_ONLY: no qualification steps executed', flush=True)
        return
    child_env = {key: value for key, value in env.items() if key not in MAKE_ENV and
                 not key.startswith(('AMS_MEL_', 'PYTHON')) and key not in ('LD_LIBRARY_PATH', 'LD_PRELOAD')}
    child_env.update(MEL_BASE=base, PYTHONDONTWRITEBYTECODE='1')
    execute(snapshot, child_env, steps)
    # Catch a main ref moving even when the caller supplied an equivalent SHA.
    if main_base:
        require(git(root, 'rev-parse', '--verify', MAIN).strip().decode() == base,
                'origin/main moved during qualification')
    print('LOCAL_FULL_QUALIFIED' if profile == 'full' else 'LOCAL_TARGETED_PASS', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='require full local qualification even for a narrow diff')
    parser.add_argument('--plan', action='store_true', help='list required checks without claiming a pass')
    args = parser.parse_args()
    try:
        run(ROOT, os.environ, force_full=args.full, plan_only=args.plan)
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError, SyntaxError,
            AttributeError, IndexError, RecursionError, KeyboardInterrupt) as error:
        sys.exit(f'QUALIFICATION_FAILED: {error or type(error).__name__}')


if __name__ == '__main__':
    main()
