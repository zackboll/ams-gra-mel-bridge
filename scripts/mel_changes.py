"""Immutable inputs and append-only task decisions; no filesystem precedence."""
from collections import defaultdict
import json
from pathlib import Path
import re

from mel_inventory import DOC, LANGS, DOMAINS, STATES, ir, load, require, sha
import mel_abi_migration as migration
import mel_python_abi as python_abi
import mel_python_migration as python_migration
import mel_rust_abi as rust_abi
import mel_scopes
import mel_scoped_migration as scoped_migration

CHANGES = DOC / 'changes'
BASE = '0583557467a1afd7211df0199f0edc3169d8133a'
LEDGER_SHA = 'c864b58b2a32f45fd363aef29415e1b7fa3685aed008e4d30111344cd95ad96d'
INPUT_SHA = '03896768832902e27380d483acfb7a05a4207148430a0924288145efdfb6fc81'
# Presence in the snapshot's immutable task set selects the reporting policy.
ADA_IR_ROLLUP = 'irmel-ada-058'


def frozen(root):
    files = [p for p in (root / DOC).rglob('*') if p.is_file() and
             not p.is_relative_to(root / CHANGES) and p != root / DOC / 'methodology.md'
             and p not in (root / migration.FILE, root / python_migration.FILE, root / scoped_migration.FILE)]
    files.extend(root / p for p in (ir.COVERAGE, ir.REPORT, ir.REVIEW, ir.REFERENCE, ir.EVIDENCE))
    require(all(p.resolve() == p for p in files), 'unsafe baseline input')
    hashes = {str(p.relative_to(root)): sha(p.read_bytes()) for p in files}
    require(sha(json.dumps(hashes, sort_keys=True).encode()) == INPUT_SHA, 'immutable MEL baseline changed')
    migration.read(root)
    python_migration.read(root)
    scoped_migration.read(root)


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


def lineage(key, nodes):
    """Check all predecessor edges and return ancestors and live tips."""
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
    return ancestors, nodes.keys() - set().union(*ancestors.values())


def tip(key, nodes, *, shared_source=False, declaration=False, retain_affected=False):
    """A fork has no winner until a node explicitly joins all competing tips."""
    ancestors, leaves = lineage(key, nodes)
    if declaration or retain_affected:
        def review(name):
            return ({k: nodes[name][k] for k in ('sha256', 'dependencies')} if declaration
                    else nodes[name]['sha256'])

        # Changing a signature or dependency must explicitly join previous
        # reviews and cover their affected IDs, not just refresh a digest.
        for name, node in nodes.items():
            for earlier in ancestors[name] - {'baseline'}:
                require(review(name) == review(earlier) or set(nodes[earlier]['affected']) <= set(node['affected']),
                        ('ABI' if declaration else 'source')+' revalidation omits previously affected IDs: '+str(key))
        first = review(min(leaves))
        require(all(review(n) == first for n in leaves), f'contradictory evidence for {key}: {sorted(leaves)}')
        return first
    if shared_source and len({nodes[n]['sha256'] for n in leaves}) == 1:
        # Independent consumers may attest the identical dependency. No task
        # wins; the next change must supersede every distinct live reference.
        return nodes[next(iter(leaves))]['sha256']
    require(len(leaves) == 1, f'contradictory evidence for {key}: {sorted(leaves)}')
    return next(iter(leaves))


def resolve(tasks, records, root):
    cells, checkpoints = defaultdict(dict), defaultdict(dict)
    task_sources = defaultdict(list)
    historical_python = python_migration.retired(root)
    hex_digest = re.compile('[0-9a-f]{64}')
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
            row = item['proposed']
            limit_only = row.keys() == {'limit'}
            require(set(item) in ({'id','layer','predecessors','proposed'},
                                  {'id','layer','predecessors','proposed','audit'}) and
                    layer in LANGS and not record['reason'] and
                    name not in cells[layer, key], 'invalid or duplicate decision: '+key)
            if limit_only:
                require(ADA_IR_ROLLUP in tasks and layer == 'ada' and record['repository'] == 'ir' and
                        record['metric'] in ('operation', 'acquisition', 'interface') and 'audit' not in item and
                        isinstance(row['limit'], str) and row['limit'].strip() and
                        (record['metric'] == 'interface' or isinstance(item['predecessors'], list) and
                         len(item['predecessors']) == 1),
                        'invalid Ada IR limitation successor: '+key)
            else:
                require(name != ADA_IR_ROLLUP, 'reporting transition cannot change coverage evidence: '+key)
                require(record['metric'] in ('operation','representation','inherited','acquisition'),
                        'invalid decision metric: '+key)
                require(row['status'] in STATES and row['qualification'] in ('mock_profile','not_established')
                        and (row['qualification'] == 'not_established' or row['status'] in ('complete','partial'))
                        and (row['status'] not in ('partial','unverified') or row['limit'].strip()),
                        'invalid classification or qualification: '+key)
            if 'audit' in item:
                require(record['metric'] == 'representation', 'audit on non-value: '+key)
            cells[layer, key][name] = item
        for source in task['sources']:
            path, unit = source['path'], source['unit']
            projected = python_migration.project(root, task, source)
            if projected is not None:
                for entry in projected:
                    key = entry['path'], entry['unit']
                    require(name not in checkpoints[key], 'duplicate source checkpoint: '+str(key))
                    checkpoints[key][name] = entry
                    task_sources[name].append(entry)
                continue
            python_decl = path in python_abi.PATHS
            if python_decl:
                require(unit.startswith(python_abi.PREFIX), 'unsupported Python ctypes unit: '+unit)
                dep = source.get('dependencies')
                key = unit.removeprefix(python_abi.PREFIX)
                require(isinstance(dep, dict) and key in dep and key.split('.', 1)[0] == python_abi.PATHS[path] and
                        all(re.fullmatch(r'(common|ir|rf)\.[A-Za-z_]\w*', k) and hex_digest.fullmatch(v)
                            for k, v in dep.items()) and source['sha256'] == python_abi.digest(sorted(dep.items())),
                        'invalid Python ctypes dependency map: '+unit)
            else:
                require(not unit.startswith(python_abi.PREFIX), 'ctypes declaration outside a partition: '+path)
            declaration = path == rust_abi.PATH and unit.startswith(rust_abi.PREFIX) or python_decl
            fields = {'path','unit','sha256','predecessors','affected'}
            require(set(source) == (fields | {'dependencies'} if declaration else fields) and
                    Path(path).parts[0] in LANGS and str(Path(path)) == path and '..' not in Path(path).parts
                    and unit and hex_digest.fullmatch(source['sha256']) and isinstance(source['affected'], list) and
                    source['affected'] and all(k in records and not records[k]['reason'] for k in source['affected']),
                    'invalid source checkpoint: '+path)
            if declaration and not python_decl:
                dep = source['dependencies']
                require(isinstance(dep, dict) and unit.removeprefix(rust_abi.PREFIX) in dep and
                        all(rust_abi.IDENT.fullmatch(k) and hex_digest.fullmatch(v) for k, v in dep.items()) and
                        source['sha256'] == rust_abi.digest(sorted(dep.items())),
                        'invalid ABI review dependency map: '+unit)
            elif path == rust_abi.PATH and not declaration:
                require(unit == 'file', 'unsupported Rust ABI unit: '+unit)
            elif path != rust_abi.PATH:
                require(not unit.startswith(rust_abi.PREFIX), 'ABI declaration outside Rust sys: '+path)
            projected = migration.project(root, task, source) if path == rust_abi.PATH and unit == 'file' else [source]
            for entry in projected:
                key = path, entry['unit']
                require(name not in checkpoints[key], 'duplicate source checkpoint: '+str(key))
                checkpoints[key][name] = entry
                task_sources[name].append(entry)
    scoped_migration.check_units(root, checkpoints)
    decisions = {key: (tip(key, nodes), nodes) for key, nodes in cells.items()}
    sources = {key: tip(key, nodes, shared_source=True,
                        declaration=key[0] == rust_abi.PATH or key[0] in python_abi.PATHS,
                        retain_affected=key[0] in mel_scopes.COMPOSABLE and key[1] != 'file')
               for key, nodes in checkpoints.items()}
    selected = {}
    for key, (name, nodes) in decisions.items():
        decision = nodes[name]
        if decision['proposed'].keys() == {'limit'} and records[key[1]]['metric'] != 'interface':
            # Inherit the closest full decision (and its evidence owner), or
            # leave the baseline classification and evidence in place.
            limit = decision['proposed']
            owner = name
            while owner != 'baseline' and nodes[owner]['proposed'].keys() == {'limit'}:
                owner, = nodes[owner]['predecessors']
            if owner != 'baseline':
                name = owner
                decision = dict(nodes[name], proposed={**nodes[name]['proposed'], **limit})
        owned = {(s['path'], s['unit']) for s in task_sources[name] if key[1] in s['affected']}
        # Only the exact task records already sealed by the Python crosswalk
        # retain their historical qualification rules. A successor never does.
        mapped = historical_python.get(name)
        historical_claim = (key[0] == 'python' and mapped is not None and
                            python_migration.record_hash(tasks[name]) == mapped['record_sha256'])
        selected[key] = (name, decision, owned, historical_claim)
    return selected, sources
