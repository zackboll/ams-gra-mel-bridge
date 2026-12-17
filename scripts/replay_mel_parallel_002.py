"""Replay the #329/#334 collision and port open Python proposals in disposable worktrees.

1. Reproduce the original rejection: merged #334 (main) plus open #329 fails
   with contradictory ``__init__.py#@context`` evidence on the old layout.
2. Install only the MEL-PARALLEL-002 candidate on top of that exact integration
   and port the #329 record: its retired whole-module checkpoints become the
   exact export/declaration units it relied on. Production bytes of #329 stay
   identical; #334's merged record is untouched; both intended decisions and
   every unaffected qualification survive.
3. Port #336 (PY-MEL-045) onto the candidate, adding only its required
   task-owned Python declaration and canonical export checkpoints.
4. Evaluate the Python raw ABI change of #333 (AMS_MEL_IR_TIGHT_F32) as a
   decl:ir unit with its closure, without porting the rest of #333.

Does not edit or push any proposal branch. Output: a fresh directory.
"""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import subprocess

from mel_inventory import ROOT, require

PR329 = '6077ab1b62d57d46f273225c56cf78073b8a551a'
PR333 = 'b2fc6647a94bc5a2edc3497bb45c40b03a98a4f8'
PR336 = 'dce6e979650057885c244dba170270340cbc2a2e'
PRE335 = '1d1a34d8815a4b21c59ce50851cc10ab8b49f385'  # main after #334, before #335
TASK329 = 'docs/coverage/changes/python/ir/mel-coverage-002-python-prioritized-audit.json'
TASK336 = 'docs/coverage/changes/python/ir/py-mel-045-scheduling-buffer-registration.json'
NOTE = 'docs/mel-parallel-002-python-parallel-development.md'


def run(root, *args, env=None, check=True):
    result = subprocess.run(args, cwd=root, env=env, text=True, capture_output=True)
    if check and result.returncode:
        raise RuntimeError(f'{" ".join(map(str, args))} failed:\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}')
    return result


def git(root, *args):
    return run(root, 'git', '-c', 'commit.gpgsign=false', '-c', 'advice.detachedHead=false', '-c',
               'user.name=MEL qualification', '-c', 'user.email=mel-qualification@invalid', *args).stdout.strip()


def coverage(root, base):
    env = os.environ | {'MEL_BASE': base}
    check = run(root, 'python3', 'scripts/check_mel_api_coverage.py', '--write', env=env, check=False)
    delta = run(root, 'python3', 'scripts/mel_delta.py', env=env, check=False)
    return check, delta


def units(root, path):
    out = run(root, 'python3', 'scripts/mel_scopes.py', path).stdout
    if path.startswith('python/ams_mel/_native_'):
        return json.loads(out)
    return {line[len(path)+1:].rsplit(': ', 1)[0]: line.rsplit(': ', 1)[1] for line in out.splitlines()}


def port_record(root, task_path, name, consumers):
    """Port a proposal record onto declaration-scoped evidence (new disposable record).

    Retired units: ``__init__.py#@context`` -> ``export:<Name>`` on the owning
    domain module for every export consumed by the record's own public sources;
    ``_native.py#@context`` -> ``decl:`` checkpoints for every ctypes name its
    attested consumer scopes reference (closure-bound); ``lib.rs#file`` is
    dropped where MEL-PARALLEL-001 requires declaration units it never cited
    (those IDs are re-attested only through their own retained sources);
    moved test units keep their exact identity in the domain test module.
    """
    import mel_python_abi as abi
    task = json.loads((root / task_path).read_text())
    index = abi.Inventory({p: (root / p).read_text() for p in abi.PATHS})
    kept, retired = [], []
    for source in task['sources']:
        if source['path'] in ('python/ams_mel/__init__.py', abi.FACADE, 'rust/ams-mel-sys/src/lib.rs'):
            retired.append(source)
        elif source['path'] == 'python/tests/test_abi.py':
            moved = [p for p in (f'python/tests/test_abi_{d}.py' for d in ('common', 'ir', 'rf'))
                     if source['unit'] in units(root, p)]
            require(len(moved) == 1 and units(root, moved[0])[source['unit']] == source['sha256'],
                    'moved ABI test changed: '+source['unit'])
            kept.append(dict(source, path=moved[0], predecessors=['baseline']))
        else:
            kept.append(source)
    affected = sorted({i for s in retired for i in s['affected'] if s['path'] != 'rust/ams-mel-sys/src/lib.rs'})
    python_ids = {c['id'] for c in task['changes'] if c['layer'] == 'python'}
    exported = set()
    for path in sorted({s['path'] for s in kept if s['path'].startswith('python/ams_mel/_')}):
        text = (root / path).read_text()
        exported |= {n for n in consumers if n in text}
    for path in ('python/ams_mel/common.py', 'python/ams_mel/ir.py', 'python/ams_mel/rf.py'):
        for unit, digest in units(root, path).items():
            if unit.removeprefix('export:') in exported:
                kept.append(dict(path=path, unit=unit, sha256=digest, predecessors=['baseline'],
                                 affected=sorted(python_ids & set(affected)) or affected))
    raw = set()
    for source in kept:
        if source['path'].startswith('python/ams_mel/_') and source['path'] not in abi.PATHS:
            raw |= index.references((root / source['path']).read_text(), source['unit'])
    for key in sorted(raw):
        kept.append(dict(path=index.owner[key], unit=abi.PREFIX+key, predecessors=['baseline'], affected=affected,
                         **abi.checkpoint(index, key)))
    ported = dict(task, task=name, evidence=NOTE, sources=kept)
    (root / task_path).unlink()
    (root / Path(task_path).with_name(name+'.json')).write_text(json.dumps(ported, indent=2)+'\n')
    return dict(retired=[f"{s['path']}#{s['unit']}" for s in retired], exports=sorted(exported), declarations=sorted(raw))



# #329's Python consumers of the package API (its Prioritized audit symbols).
CONSUMERS329 = ('SchedulingPrioritizedTrackListCommand', 'SchedulingTrackData', 'TaskKind', 'TrackListResponse',
                'TrackListRequest', 'TrackListCompleted', 'TrackListRejected')


def install(root, candidate):
    """Integrate the candidate exactly as a proposal owner would: an ordinary merge.

    Proposal-owned feature bytes and validator extensions (for example #329's
    outbound projection in mel_facets.py) are retained by Git; only genuinely
    overlapping hunks would require manual review and fail this replay.
    """
    merge = run(root, 'git', '-c', 'user.name=q', '-c', 'user.email=q@invalid', 'merge', '--no-ff', '--no-edit',
                candidate, check=False)
    if merge.returncode == 0:
        return []
    conflicts = git(root, 'diff', '--name-only', '--diff-filter=U').splitlines()
    expected = {'scripts/mel_facets.py', 'scripts/test_mel_changes.py'}
    require('scripts/mel_facets.py' in conflicts and set(conflicts) <= expected,
            'unexpected port conflict: '+', '.join(conflicts))
    # Documented port step: both sides edit the same binding_fields statement.
    # Keep the proposal's extension and replace only the retired __init__.py
    # text lookup with the source-composed export set.
    git(root, 'checkout', '--ours', '--', 'scripts/mel_facets.py')
    path = root / 'scripts/mel_facets.py'
    text = path.read_text()
    old = "'\"'+symbol+'\"' in sources.read('python/ams_mel/__init__.py')"
    require(text.count(old) == 1, 'port anchor changed in scripts/mel_facets.py')
    path.write_text(text.replace(old, 'symbol in sources.python_exports()'))
    git(root, 'add', 'scripts/mel_facets.py')
    steps = ['scripts/mel_facets.py: keep proposal hunk; export lookup -> sources.python_exports()']
    if 'scripts/test_mel_changes.py' in conflicts:
        path = root / 'scripts/test_mel_changes.py'
        text = path.read_text()
        import re
        text, count = re.subn(r'^<<<<<<< HEAD\n(import mel_facets as facets\n)=======\n'
                              r'(import mel_python_abi as python_abi\nimport mel_python_exports as python_exports\n)'
                              r'>>>>>>> [^\n]+\n', r'\1\2', text, flags=re.M)
        require(count == 1 and '<<<<<<<' not in text, 'unexpected test conflict beyond adjacent imports')
        path.write_text(text)
        git(root, 'add', 'scripts/test_mel_changes.py')
        steps.append('scripts/test_mel_changes.py: keep both adjacent test imports')
    git(root, 'commit', '-q', '--no-edit')
    return steps


def reproduce_original(folder):
    """The Python collision on the pre-#335 main that merged #334 (1d1a34d)."""
    root = folder / 'original-329-334'
    git(ROOT, 'worktree', 'add', '--detach', str(root), PRE335)
    try:
        git(root, 'merge', '--no-ff', '--no-edit', '-q', PR329)
        check, delta = coverage(root, PRE335)
        text = check.stdout + check.stderr
        require(check.returncode and "contradictory evidence for ('python/ams_mel/__init__.py', '@context')" in text,
                'original #329/#334 rejection not reproduced')
        (folder / 'original-329-334.log').write_text(text + '\n--- delta ---\n' + delta.stdout + delta.stderr)
        return dict(base=PRE335, merge=git(root, 'rev-parse', 'HEAD'), tree=git(root, 'rev-parse', 'HEAD^{tree}'),
                    rejection=text.strip().splitlines()[-1])
    finally:
        git(ROOT, 'worktree', 'remove', '--force', str(root))


def replay329(folder, candidate, base):
    root = folder / 'replay-329'
    git(ROOT, 'worktree', 'add', '--detach', str(root), base)
    try:
        git(root, 'merge', '--no-ff', '--no-edit', '-q', PR329)
        original = git(root, 'rev-parse', 'HEAD')
        check, _ = coverage(root, base)
        # On post-#335 main #329's Rust whole-file checkpoint is rejected first;
        # the Python collision remains behind it (reproduced separately above).
        require(check.returncode, 'unported #329 unexpectedly validates on current main')
        (folder / 'unported-329-current-main.log').write_text(check.stdout + check.stderr)
        steps = install(root, candidate)
        ported = port_record(root, TASK329, 'mel-parallel-002-replay-329', CONSUMERS329)
        git(root, 'add', '-A')
        git(root, 'commit', '-q', '-m', 'Replay #329 on MEL-PARALLEL-002 declaration evidence')
        # Every proposal-owned production byte survives: only candidate-owned files differ from #329.
        own = set(git(root, 'diff', '--name-only', git(root, 'merge-base', base, PR329), PR329).splitlines())
        changed = [p for p in git(root, 'diff', '--name-only', PR329, 'HEAD', '--', 'ada', 'native', 'rust', 'python').splitlines()
                   if p in own]
        require(not changed, 'replay changed proposal production inputs: '+', '.join(changed))
        record = 'docs/coverage/changes/python/ir/py-mel-044-buffer-foundation.json'
        require(git(root, 'rev-parse', 'HEAD:'+record) == git(root, 'rev-parse', base+':'+record),
                'merged #334 record changed')
        result = run(root, 'python3', 'scripts/check_mel_api_coverage.py', '--write',
                     env=os.environ | {'MEL_BASE': candidate}, check=False)
        (folder / 'replay-329.log').write_text(result.stdout + result.stderr)
        require(result.returncode == 0, 'ported #329 does not validate:\n'+result.stderr[-2000:])
        ledger = json.loads((root / 'build/coverage/ledger.json').read_text())
        task = json.loads((root / 'docs/coverage/changes/python/ir/mel-parallel-002-replay-329.json').read_text())
        decisions = {c['id']: c['proposed']['status'] for c in task['changes']}
        for key, status in decisions.items():
            require(ledger[key]['status']['python'] == status, 'lost #329 decision: '+key)
        flags = 'ir:operation:ams::iface::irmel::Buffer::getFlags(std::vector<BufferFlag>&) const'
        require(ledger[flags]['status']['python'] == 'complete', 'lost #334 decision')
        return dict(original=original, adapted=git(root, 'rev-parse', 'HEAD'),
                    adapted_tree=git(root, 'rev-parse', 'HEAD^{tree}'), decisions=decisions,
                    port_steps=steps, **ported)
    finally:
        git(ROOT, 'worktree', 'remove', '--force', str(root))


def replay336(folder, candidate):
    import mel_python_abi as abi
    import mel_python_exports as exports

    root = folder / 'replay-336'
    git(ROOT, 'worktree', 'add', '--detach', str(root), candidate)
    try:
        merge = run(root, 'git', '-c', 'user.name=q', '-c', 'user.email=q@invalid', 'merge', '--no-ff', '--no-edit',
                    PR336, check=False)
        require(merge.returncode == 0, '#336 does not merge cleanly onto the candidate:\n'+merge.stdout+merge.stderr)
        task_path = root / TASK336
        task = json.loads(task_path.read_text())
        read = lambda path: (root / path).read_text()
        index = abi.Inventory({path: read(path) for path in abi.PATHS})
        _, canonical = exports.composition(read)
        reviewed = {}
        for change in task['changes']:
            row = change['proposed']
            if change['layer'] != 'python' or row['status'] not in ('complete', 'partial'):
                continue
            affected = change['id']
            for entry in (row, row.get('owner', {}), change.get('audit', {})):
                paths = {entry[field] for field in ('public', 'dispatch', 'conversion') if field in entry}
                for source in task['sources']:
                    path, unit = source['path'], source['unit']
                    if path not in paths or affected not in source['affected']:
                        continue
                    for key in index.references(read(path), unit):
                        reviewed.setdefault((index.owner[key], abi.PREFIX+key), set()).add(affected)
                    if path == entry.get('public') and unit.endswith('.'+entry['symbol']):
                        owner = unit.split('.')[0]
                        reviewed.setdefault((canonical[owner][0], exports.PREFIX+owner), set()).add(affected)
        for (path, unit), affected in sorted(reviewed.items()):
            digest = units(root, path)[unit]
            evidence = digest if path in abi.PATHS else {'sha256': digest}
            task['sources'].append(dict(path=path, unit=unit, affected=sorted(affected),
                                        predecessors=['baseline'], **evidence))
        task_path.write_text(json.dumps(task, indent=2)+'\n')
        result = run(root, 'python3', 'scripts/check_mel_api_coverage.py', env=os.environ | {'MEL_BASE': candidate},
                     check=False)
        (folder / 'replay-336.log').write_text(result.stdout + result.stderr)
        require(result.returncode == 0, 'ported #336 does not validate:\n'+result.stderr[-2000:])
        return dict(merged=git(root, 'rev-parse', 'HEAD'), coverage_returncode=result.returncode,
                    added_checkpoints=len(reviewed),
                    coverage_tail=(result.stdout + result.stderr)[-600:])
    finally:
        git(ROOT, 'worktree', 'remove', '--force', str(root))



def evaluate333(folder, candidate):
    """Port only #333's Python raw declaration onto _native_ir.py and review it."""
    import mel_python_abi as abi
    root = folder / 'replay-333'
    git(ROOT, 'worktree', 'add', '--detach', str(root), candidate)
    try:
        path = abi.PARTITIONS['ir']
        text = (root / path).read_text()
        require(text.count('AMS_MEL_IR_TIGHT_U16 = 2\n') == 1, '#333 anchor changed')
        (root / path).write_text(text.replace('AMS_MEL_IR_TIGHT_U16 = 2\n',
                                              'AMS_MEL_IR_TIGHT_U16 = 2\nAMS_MEL_IR_TIGHT_F32 = 3\n'))
        new = abi.Inventory({p: (root / p).read_text() for p in abi.PATHS})
        old = abi.Inventory({p: run(ROOT, 'git', 'show', candidate+':'+p).stdout for p in abi.PATHS})
        changed = sorted(k for k in new.units if old.units.get(k) != new.units[k])
        result = run(root, 'python3', 'scripts/check_mel_api_coverage.py', env=os.environ | {'MEL_BASE': candidate},
                     check=False)
        (folder / 'replay-333.log').write_text(result.stdout + result.stderr)
        require(result.returncode and 'unreviewed Python ctypes declaration additions/changes: ir.AMS_MEL_IR_TIGHT_F32'
                in result.stdout + result.stderr, 'unreviewed #333 raw declaration was not rejected')
        return dict(changed_units=changed, unreviewed_rejection=True,
                    checkpoint=abi.checkpoint(new, 'ir.AMS_MEL_IR_TIGHT_F32'))
    finally:
        git(ROOT, 'worktree', 'remove', '--force', str(root))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=lambda p: Path(p).resolve())
    parser.add_argument('--candidate', default='HEAD')
    parser.add_argument('--base', default='origin/main', help='merged main containing #334')
    args = parser.parse_args()
    args.output.mkdir()
    candidate = git(ROOT, 'rev-parse', args.candidate+'^{commit}')
    base = git(ROOT, 'rev-parse', args.base+'^{commit}')
    manifest = dict(candidate=candidate, base=base, original=reproduce_original(args.output),
                    pr329=replay329(args.output, candidate, base),
                    pr336=replay336(args.output, candidate), pr333=evaluate333(args.output, candidate))
    (args.output / 'replay.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n')
    print(json.dumps(manifest, indent=2, sort_keys=True)[:4000])
