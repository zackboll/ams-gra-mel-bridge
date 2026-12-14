"""Compare a checked integration inventory with immutable Git objects; never refresh reviews."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import check_mel_api_coverage as checker
from mel_inventory import ROOT, DOC, LANGS, load, require, sha

ADOPTION_BASE = 'dae32c3c2c606d127b092c41a8605d037915d080'
REVIEWED = '02e4107fba0fd8c401c13865c2b2612c432aac86'
LEDGER = DOC / 'ledger.json'
REVIEWS = DOC / 'transitions'


def git(*args, root=ROOT):
    return subprocess.check_output(['git', '-C', root, *args], text=True).strip()


def preserve_proposal(root, base, head, current):
    # Deliberately do not execute a script from either parent. Changes to the
    # proposed evidence cannot disappear behind an integration report refresh.
    fork = git('merge-base', '--all', base, head, root=root)
    require(len(fork.splitlines()) == 1, 'ambiguous proposal merge base')
    changed = git('diff', '--name-only', fork, head, '--', str(REVIEWS), root=root)
    for path in changed.splitlines():
        require(git('rev-parse', head+':'+path, root=root) == git('rev-parse', current+':'+path, root=root),
                'lost or rewritten proposal transition: '+path)
    if git('ls-tree', fork, '--', str(LEDGER), root=root):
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


def baseline(root, base, head='', build='', pr='', event=''):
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
    adoption = not git('ls-tree', base, '--', str(LEDGER), root=root)
    reference = base
    if adoption:
        require(base == ADOPTION_BASE and (not pr or pr == '320') and
                not git('ls-tree', base, '--', str(DOC), root=root), 'not the initial adoption baseline')
        require(git('merge-base', REVIEWED, head or current, root=root) == REVIEWED,
                'adoption requires the original reviewed PR')
        if build and event != 'pull_request':
            require(parents[0] == base and len(parents) == 2, 'adoption must be the first integration')
        reference = REVIEWED
    return base, reference, read_ledger(root, reference)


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
    folder = root / REVIEWS
    prior = git('ls-tree', '-r', '--name-only', base, '--', str(REVIEWS), root=root).splitlines()
    for name in prior:
        require((root / name).read_text() == git('show', base+':'+name, root=root)+'\n',
                'immutable historical transition: '+name)
    for path in sorted(folder.glob('*.json')):
        if str(path.relative_to(root)) not in prior:
            yield from load(path)


def markdown(result):
    lines = ['# MEL coverage delta', '', 'Integration base: `'+result['base']+'`.',
             'Inventory reference: `'+result['reference']+'`'+
             (' (initial PR #320 reconciliation, not merged coverage).' if result['reference'] != result['base'] else '.'),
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


def run():
    env = os.environ
    base, reference, old = baseline(ROOT, env.get('MEL_BASE'), env.get('MEL_HEAD'), env.get('MEL_BUILD'),
                                    env.get('MEL_PR'), env.get('GITHUB_EVENT_NAME'))
    checker.run()
    result = dict(base=base, reference=reference, proposed_ledger_sha256=sha((ROOT / LEDGER).read_bytes()),
                  **delta(old, load(ROOT / LEDGER)))
    out = ROOT / 'build'
    out.mkdir(exist_ok=True)
    (out / 'mel-delta.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    text = markdown(result)
    (out / 'mel-delta.md').write_text(text)
    print(text)
    if env.get('GITHUB_STEP_SUMMARY'):
        with open(env['GITHUB_STEP_SUMMARY'], 'a') as stream:
            stream.write(text)
    verify(result, reviews(base))


if __name__ == '__main__':
    try:
        run()
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError, TypeError) as error:
        sys.exit(f'MEL transition check failed: {error}')
