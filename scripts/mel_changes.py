"""Immutable inputs and append-only task decisions; no filesystem precedence."""
from collections import defaultdict
import json
from pathlib import Path
import re

from mel_inventory import DOC, LANGS, DOMAINS, STATES, ir, load, require, sha

CHANGES = DOC / 'changes'
BASE = '0583557467a1afd7211df0199f0edc3169d8133a'
LEDGER_SHA = 'c864b58b2a32f45fd363aef29415e1b7fa3685aed008e4d30111344cd95ad96d'
INPUT_SHA = '03896768832902e27380d483acfb7a05a4207148430a0924288145efdfb6fc81'


def frozen(root):
    files = [p for p in (root / DOC).rglob('*') if p.is_file() and
             not p.is_relative_to(root / CHANGES) and p != root / DOC / 'methodology.md']
    files.extend(root / p for p in (ir.COVERAGE, ir.REPORT, ir.REVIEW, ir.REFERENCE, ir.EVIDENCE))
    require(all(p.resolve() == p for p in files), 'unsafe baseline input')
    hashes = {str(p.relative_to(root)): sha(p.read_bytes()) for p in files}
    require(sha(json.dumps(hashes, sort_keys=True).encode()) == INPUT_SHA, 'immutable MEL baseline changed')


def read(folder):
    tasks = {}
    require(not folder.is_symlink() and (not folder.exists() or folder.is_dir()), 'invalid evidence folder')
    for path in folder.rglob('*'):
        require(not path.is_symlink(), 'symlink in coverage evidence')
        if path.is_dir():
            continue
        parts = path.relative_to(folder).parts
        require(len(parts) == 3 and parts[0] in LANGS and parts[1] in DOMAINS and
                re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*\.json', path.name), 'invalid task path: '+str(path))
        task = load(path)
        require(task['task'] == path.stem and path.stem not in tasks and path.stem != 'baseline',
                'duplicate or mismatched task: '+path.stem)
        tasks[path.stem] = task
    return tasks


def tip(key, nodes, *, shared_source=False):
    """A fork has no winner until a node explicitly joins all competing tips."""
    parents = {}
    for name, node in nodes.items():
        refs = node['predecessors']
        require(isinstance(refs, list) and refs and len(set(refs)) == len(refs) and
                (refs == ['baseline'] or set(refs) <= nodes.keys()), 'invalid predecessors: '+str(key))
        parents[name] = set(refs)
    ancestors = {'baseline': set()}
    while parents:
        ready = [name for name, refs in parents.items() if refs <= ancestors.keys()]
        require(ready, 'cyclic predecessors: '+str(key))
        for name in ready:
            refs = parents.pop(name)
            earlier = set().union(*(ancestors[r] for r in refs))
            require(not earlier & refs, 'redundant reconciliation: '+name)
            ancestors[name] = earlier | refs
    leaves = nodes.keys() - set().union(*ancestors.values())
    if shared_source and len({nodes[n]['sha256'] for n in leaves}) == 1:
        # Independent consumers may attest the identical dependency. No task
        # wins; the next change must supersede every distinct live reference.
        return nodes[next(iter(leaves))]['sha256']
    require(len(leaves) == 1, f'contradictory evidence for {key}: {sorted(leaves)}')
    return next(iter(leaves))


def resolve(tasks, records, root):
    cells, checkpoints = defaultdict(dict), defaultdict(dict)
    for name, task in tasks.items():
        require(set(task) == {'task', 'reason', 'qualification', 'evidence', 'changes', 'sources'} and
                name == task['task'] and len(task['reason'].strip()) >= 20 and task['qualification'].strip()
                and isinstance(task['changes'], list) and isinstance(task['sources'], list)
                and (task['changes'] or task['sources']), 'incomplete task: '+name)
        note = root / task['evidence']
        require(note.resolve() == note and note.is_relative_to(root / 'docs') and note.suffix == '.md'
                and note.is_file() and note.read_text().strip(), 'missing qualification evidence: '+name)
        for item in task['changes']:
            key, layer = item['id'], item['layer']
            record = records[key]
            require(set(item) in ({'id','layer','predecessors','proposed'},
                                  {'id','layer','predecessors','proposed','audit'}) and
                    layer in LANGS and not record['reason'] and record['metric'] in
                    ('operation','representation','inherited','acquisition') and
                    name not in cells[layer, key], 'invalid or duplicate decision: '+key)
            row = item['proposed']
            require(row['status'] in STATES and row['qualification'] in ('mock_profile','not_established')
                    and (row['qualification'] == 'not_established' or row['status'] in ('complete','partial'))
                    and (row['status'] not in ('partial','unverified') or row['limit'].strip()),
                    'invalid classification or qualification: '+key)
            if 'audit' in item:
                require(record['metric'] == 'representation', 'audit on non-value: '+key)
            cells[layer, key][name] = item
        for source in task['sources']:
            path, unit = source['path'], source['unit']
            require(set(source) == {'path','unit','sha256','predecessors','affected'} and
                    Path(path).parts[0] in LANGS and str(Path(path)) == path and '..' not in Path(path).parts
                    and unit and re.fullmatch('[0-9a-f]{64}', source['sha256']) and
                    name not in checkpoints[path, unit] and isinstance(source['affected'], list) and
                    source['affected'] and all(k in records and not records[k]['reason'] for k in source['affected']),
                    'invalid source checkpoint: '+path)
            checkpoints[path, unit][name] = source
    decisions = {key: (tip(key, nodes), nodes) for key, nodes in cells.items()}
    sources = {key: tip(key, nodes, shared_source=True) for key, nodes in checkpoints.items()}
    selected = {}
    for key, (name, nodes) in decisions.items():
        owned = {(s['path'], s['unit']) for s in tasks[name]['sources'] if key[1] in s['affected']}
        selected[key] = (name, nodes[name], owned)
    return selected, sources
