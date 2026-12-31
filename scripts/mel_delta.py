"""Compare a checked integration inventory with immutable Git objects; never refresh reviews."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import check_mel_api_coverage as checker
import mel_changes as tasks
import mel_abi_migration as migration
import mel_python_migration as python_migration
import mel_scoped_migration as scoped_migration
import mel_evidence as evidence
import mel_reports as reports
import mel_reconciliation as reconciliation
from mel_inventory import ROOT, DOC, LANGS, load, require, sha

LEDGER = DOC / 'ledger.json'
REVIEWS = tasks.CHANGES


def git(*args, root=ROOT):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', root, *args], text=True).strip()


def preserve_proposal(root, base, head, current):
    # Deliberately do not execute a script from either parent. Changes to the
    # proposed evidence cannot disappear behind an integration report refresh.
    fork = git('merge-base', '--all', base, head, root=root)
    require(len(fork.splitlines()) == 1, 'ambiguous proposal merge base')
    changed = git('diff', '--name-only', fork, head, '--', str(REVIEWS), root=root)
    for path in changed.splitlines():
        require(git('rev-parse', head+':'+path, root=root) == git('rev-parse', current+':'+path, root=root),
                'lost or rewritten proposal transition: '+path)
    if git('ls-tree', head, '--', str(LEDGER), root=root):
        proposed = delta(read_ledger(root, fork), read_ledger(root, head))
        integrated = read_ledger(root, current)
        for change in proposed['changes']:
            require(snapshot(integrated.get(change['id']), change['layer']) == change['proposed'],
                    'lost proposed classification: '+change['id'])


def read_ledger(root, reference):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'ledger.json'
        path.write_text(git('show', f'{reference}:{LEDGER}', root=root))
        return load(path)


def baseline(root, base, head='', build='', pr='', event='', inventory=None):
    require(git('rev-parse', '--is-shallow-repository', root=root) == 'false',
            'full Git history required; fetch/unshallow or run the offline inventory check only')
    current = git('rev-parse', 'HEAD', root=root)
    parents = git('show', '-s', '--format=%P', current, root=root).split()
    if event in ('pull_request', 'push', 'workflow_dispatch'):
        require(build, 'missing hosted integration SHA')
    if build:
        require(build == current and not git('status', '--porcelain', root=root), 'not clean integration HEAD')
        if event == 'pull_request':
            require(pr and head and parents == [base, head], 'wrong integration parents')
            preserve_proposal(root, base, head, current)
        elif event in ('push', 'workflow_dispatch'):
            if event == 'workflow_dispatch':
                base = parents[0]
            require(base in git('rev-list', '--first-parent', current, root=root).split()[1:],
                    'incorrect post-merge baseline')
        else:
            raise ValueError('unsupported hosted event')
    require(base and not base.startswith('-'), 'set MEL_BASE to an explicit merged commit')
    base = git('rev-parse', '--verify', base+'^{commit}', root=root)
    require(git('merge-base', '--all', base, current, root=root) == base,
            'baseline is not integrated; reconcile current main first')
    if git('ls-tree', base, '--', str(LEDGER), root=root):
        rows = read_ledger(root, base)
        if inventory is not None:
            require(base == tasks.BASE and checker.digest(rows) == tasks.LEDGER_SHA,
                    'unexpected migration base; reconcile merged evidence')
    else:
        require(inventory is not None and git('ls-tree', base, '--', str(DOC / 'scopes.json'), root=root),
                'missing frozen integration baseline')
        records, legacy, current_tasks = inventory
        immutable = [str(DOC), 'docs/irmel-ada-coverage.json', 'docs/irmel-ada-coverage.md',
                     'docs/reference/irmel-*.json', ':(exclude)docs/coverage/changes',
                     ':(exclude)docs/coverage/methodology.md', ':(exclude)'+migration.FILE,
                     ':(exclude)'+python_migration.FILE, ':(exclude)'+scoped_migration.FILE]
        require(not git('diff', '--name-only', base, '--', *immutable, root=root), 'baseline replacement')
        if git('ls-tree', base, '--', migration.FILE, root=root):
            require(not git('diff', '--name-only', base, '--', migration.FILE, root=root),
                    'immutable Rust ABI migration replacement')
        if git('ls-tree', base, '--', python_migration.FILE, root=root):
            require(not git('diff', '--name-only', base, '--', python_migration.FILE, root=root),
                    'immutable Python evidence migration replacement')
        if git('ls-tree', base, '--', scoped_migration.FILE, root=root):
            require(not git('diff', '--name-only', base, '--', scoped_migration.FILE, root=root),
                    'immutable composable source baseline replacement')
        prior_names = set(reviews(base, root))
        if base == reconciliation.BASE:
            rows = reconciliation.baseline_rows(root, base, current, current_tasks, prior_names)
        elif base == reconciliation.CMAKE_BASE:
            rows = reconciliation.cmake_baseline_rows(root, base, current, current_tasks, prior_names)
        elif base == reconciliation.IR_PROBE_BASE:
            rows = reconciliation.ir_probe_baseline_rows(root, base, current, current_tasks, prior_names)
        else:
            prior = {name: current_tasks[name] for name in prior_names}
            if base == reconciliation.TRACK_BASE:
                prior = reconciliation.track_baseline_tasks(root, base, prior, current_tasks)
            decisions, _ = tasks.resolve(prior, records, root)
            layers = evidence.classifications(root, records, legacy, decisions, historical=True,
                                              derive_ada_ir=tasks.ADA_IR_ROLLUP in prior)
            rows = reports.ledger(records, layers)
    return base, base, rows


def snapshot(row, layer):
    if row is None:
        return None
    if layer == 'catalog':
        return {k: v for k, v in row.items() if k not in ('status', 'qualification', 'limits', 'members')}
    return dict(status=row['status'][layer], qualification=row['qualification'][layer],
                limitation=row.get('limits', {}).get(layer))


def counts(rows):
    totals = Counter()
    for row in rows.values():
        if 'exclusion' in row:
            continue
        for lang in LANGS:
            group = '/'.join([lang, row['domain'], row['metric']])
            totals[group, 'total'] += 1
            totals[group, 'complete'] += row['status'][lang] == 'complete'
            totals[group, 'qualified'] += row['qualification'][lang] == 'mock_profile'
    return totals


def delta(old, new):
    changes = []
    stats = dict(regressions=0, denominator_changes=0, exclusion_changes=0,
                 unverified_promotions=0, qualification_changes=0, limitation_changes=0)
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        buckets = [(r['domain'], r['metric']) if r and not r.get('exclusion') else None for r in (a, b)]
        stats['denominator_changes'] += buckets[0] != buckets[1]
        stats['exclusion_changes'] += (a or {}).get('exclusion') != (b or {}).get('exclusion')
        for layer in ('catalog', *LANGS):
            before, after = snapshot(a, layer), snapshot(b, layer)
            if before == after:
                continue
            if layer != 'catalog':
                x, y = (before or {}).get('status'), (after or {}).get('status')
                stats['regressions'] += (x == 'complete' and y != x or
                                         x == 'partial' and y not in ('complete', 'partial'))
                stats['unverified_promotions'] += x == 'unverified' and y in ('complete', 'partial')
                for field in ('qualification', 'limitation'):
                    stats[field+'_changes'] += (before or {}).get(field) != (after or {}).get(field)
            changes.append(dict(id=key, layer=layer, metric=(b or a)['metric'], previous=before, proposed=after))
    left, right = counts(old), counts(new)
    groups = {name: {k: [left[name, k], right[name, k]] for k in ('complete', 'total', 'qualified')}
              for name in sorted({g for g, _ in left.keys() | right.keys()})}
    return dict(stats=stats, groups=groups, changes=changes)


def event_key(change):
    return (change['id'], change['layer'])


def verify(result, reviews, root=ROOT):
    """Only new records, each consuming one exact event, including limit and qualification."""
    pending = {event_key(c): c for c in result['changes']}
    for review in reviews:
        require(review['changes'] and len(review['reason'].strip()) >= 20 and
                review['qualification'].strip(), 'incomplete transition rationale')
        path = root / review['evidence']
        require(path.resolve() == path and path.is_relative_to(root) and path.is_file() and
                path.stat().st_size, 'missing transition evidence')
        for record in review['changes']:
            change = pending.pop(event_key(record), None)
            require(change and record == change, 'stale or contradictory transition: '+record['id'])
    require(not pending, f'unreviewed transitions ({len(pending)}): {list(pending)[:3]}')


def reviews(base, root=ROOT):
    prior = git('ls-tree', '-r', '--name-only', base, '--', str(REVIEWS), root=root).splitlines()
    for name in prior:
        require((root / name).is_file() and git('hash-object', name, root=root) ==
                git('rev-parse', base+':'+name, root=root),
                'immutable historical transition: '+name)
        yield Path(name).stem


def enforce(result, additions):
    # A batch may contain a chain, including a reversal. Resolve tips first;
    # never add up task deltas or allow a gain to pay for another cell's loss.
    covered = {(c['id'], c['layer']) for task in additions.values() for c in task['changes']}
    for change in result['changes']:
        require(change['layer'] != 'catalog', 'catalog or exclusion drift: '+change['id'])
        if change['metric'] == 'interface':
            continue  # Deterministic roll-up, not an editable decision.
        require(event_key(change) in covered, 'unreviewed transition: '+change['id'])


def markdown(result):
    lines = ['# MEL coverage delta', '', 'Integration base: `'+result['base']+'`.',
             'Evidence: '+(', '.join(result['tasks']) or 'no new records')+'.',
             '', '| Layer/domain/metric | Baseline | Proposed | Δ complete | Qualified before → after |',
             '|---|---:|---:|---:|---:|']
    for name, group in result['groups'].items():
        a, b = group['complete']
        n, m = group['total']
        q, r = group['qualified']
        lines.append(f'| {name} | {a}/{n} | {b}/{m} | {b-a:+} | {q} → {r} |')
    lines += ['', *(f'- {k}: {v}' for k, v in result['stats'].items()), '', '## Changed declarations', '']
    for change in result['changes']:
        def label(row):
            if not row:
                return 'absent'
            if 'status' not in row:
                return row.get('exclusion', row['category'])
            return row['status']+' ('+row['qualification']+')'+(': '+row['limitation'] if row['limitation'] else '')
        lines.append(f"- {change['layer']} {change['metric']} `{change['id']}`: " +
                     label(change['previous'])+' → '+label(change['proposed']))
    return '\n'.join(lines)+'\n'


def _run_validated(root, validated, env):
    records, legacy, layers, current = validated
    base, reference, old = baseline(root, env.get('MEL_BASE'), env.get('MEL_HEAD'), env.get('MEL_BUILD'),
                                    env.get('MEL_PR'), env.get('GITHUB_EVENT_NAME'), (records, legacy, current))
    new = reports.ledger(records, layers)
    added = {name: current[name] for name in sorted(current.keys() - set(reviews(base, root)))}
    result = dict(base=base, reference=reference, proposed_ledger_sha256=checker.digest(new),
                  tasks=added, **delta(old, new))
    if base in (reconciliation.BASE, reconciliation.IR_PROBE_BASE):
        require(not result['changes'] and old == new,
                'exact-base reconciliation must not change coverage decisions')
    if base == reconciliation.CMAKE_BASE:
        actual = {(v['layer'], v['id']) for v in result['changes']}
        require(actual == reconciliation.CMAKE.changed and len(result['changes']) == len(actual) and
                all(v['previous']['status'] == ('partial' if v['id'].endswith('::IRSTTrackReport') else 'unverified')
                    and v['proposed']['status'] == 'complete' and v['proposed']['qualification'] == 'mock_profile'
                    for v in result['changes']), 'unexpected exact-base CMake reconciliation coverage delta')
    out = root / 'build'
    out.mkdir(exist_ok=True)
    (out / 'mel-delta.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    text = markdown(result)
    (out / 'mel-delta.md').write_text(text)
    print(text)
    if env.get('GITHUB_STEP_SUMMARY'):
        with open(env['GITHUB_STEP_SUMMARY'], 'a') as stream:
            stream.write(text)
    enforce(result, added)


def run():
    _run_validated(ROOT, checker.validate(), os.environ)


if __name__ == '__main__':
    try:
        run()
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError, TypeError) as error:
        sys.exit(f'MEL transition check failed: {error}')
