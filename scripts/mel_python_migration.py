"""Exact crosswalk for merged Python evidence retired by MEL-PARALLEL-002.

The historical task records stay byte-identical. Their whole-module
checkpoints on python/ams_mel/_native.py, the package/domain export modules
and the former monolithic ABI test/probe are projected, through a separately
pinned and reproducible artifact, onto exact declaration-scoped units:

* ``_native.py#@context``  -> ``decl:<domain>.<name>`` (with dependency closure)
  for the raw ABI each affected decision names, recovered from the historical
  Git object of the task's own merge-time source;
* ``{__init__,common,ir}.py#@context`` -> ``export:<Name>`` on the owning
  domain module for every public export present in the reviewed source;
* ``test_abi.py#AbiTests.<test>`` / ``abi_probe.c#file`` -> the byte-identical
  moved test, or the domain inventory test that replaces it.

``project`` substitutes only those reviewed replacements. Every replacement
is re-verified against the current checkout, so a later change to a shared
dependency still requires new review.
"""
from collections import defaultdict
import json

from mel_inventory import load, require, sha
import mel_python_abi as python_abi
import mel_python_exports as python_exports

FILE = 'docs/coverage/history/mel-parallel-002-python.json'
PIN = '7c25c315d21ba75381d282dd5d650c800cf9f849c7e94cb83283f198d5cb9182'


def record_hash(task):
    return sha(json.dumps(task, sort_keys=True).encode())


def read(root):
    path = root / FILE
    require(path.resolve() == path and path.is_file(), 'missing Python evidence migration')
    require(PIN is not None and sha(path.read_bytes()) == PIN, 'immutable Python evidence migration changed')
    return load(path)


def retired(root):
    return read(root)['retired']


def project(root, task, source):
    """Replacement checkpoints for one retired historical checkpoint, else None.

    Each replacement unit is emitted once per task, by the first retired
    checkpoint that names it, carrying the union of the affected IDs of every
    retired checkpoint of that task that names it. Affected IDs therefore come
    only from the immutable task record, never from the crosswalk.
    """
    entry = retired(root).get(task['task'])
    if entry is None:
        return None
    key = source['path']+'#'+source['unit']
    mapping = entry['checkpoints'].get(key)
    if mapping is None:
        return None
    require(entry['record_sha256'] == record_hash(task), 'rewritten Python migration task: '+task['task'])
    require(mapping['checkpoint'] == source, 'forged or altered retired checkpoint: '+task['task']+' '+key)
    require(mapping['replacements'], 'retired checkpoint without replacements: '+key)
    projected = []
    for unit in mapping['replacements']:
        replacement = entry['replacements'].get(unit)
        require(replacement and unit == replacement['path']+'#'+replacement['unit'],
                'incomplete Python migration crosswalk: '+unit)
        if replacement['emitted_by'] != key:
            require(unit in entry['checkpoints'][replacement['emitted_by']]['replacements'],
                    'forged Python migration emission: '+unit)
            continue
        affected = set()
        for other in entry['checkpoints'].values():
            if unit in other['replacements']:
                ids = set(other['checkpoint']['affected'])
                if 'affected' in other:
                    require(set(other['affected'][unit]) <= ids and other['affected'][unit],
                            'forged Python migration affected IDs: '+unit)
                    ids = set(other['affected'][unit])
                affected |= ids
        projected.append(dict({k: v for k, v in replacement.items() if k != 'emitted_by'},
                              affected=sorted(affected)))
    return projected


def preserve(root, tasks):
    for name, entry in retired(root).items():
        require(name in tasks and record_hash(tasks[name]) == entry['record_sha256'],
                'missing or rewritten Python migration task: '+name)
        sources = {s['path']+'#'+s['unit'] for s in tasks[name]['sources']}
        require(set(entry['checkpoints']) <= sources, 'crosswalk names a checkpoint the task never had: '+name)


def retired_scopes(root):
    """Frozen scopes.json units retired by the export partition, with successors."""
    result = {}
    for item in read(root)['scopes']:
        result[item['path'], item['unit']] = (item['sha256'], [tuple(s) for s in item['successors']])
    return result


def checkpoint(index, key):
    return python_abi.checkpoint(index, key)


def validate(root, sources, checkpoints):
    """Every declaration change is reviewed; every reviewed closure is current."""
    index = sources.python_abi()
    python_abi.check_exports(index, sources.read('native/src/exports.map'))
    baseline = read(root)['baseline']['declarations']
    missing = sorted(set(baseline) - set(index.local))
    require(not missing, 'required Python ctypes declarations missing: '+', '.join(missing))
    reviewed = {unit.removeprefix(python_abi.PREFIX) for path, unit in checkpoints
                if path in python_abi.PATHS and unit.startswith(python_abi.PREFIX)}
    unaccounted = sorted(key for key, value in index.local.items() if baseline.get(key) != value and key not in reviewed)
    require(not unaccounted, 'unreviewed Python ctypes declaration additions/changes: '+', '.join(unaccounted))
    for (path, unit), evidence in checkpoints.items():
        if path not in python_abi.PATHS:
            continue
        require(unit.startswith(python_abi.PREFIX), 'unsupported Python ctypes unit: '+unit)
        key = unit.removeprefix(python_abi.PREFIX)
        require(key in index.local and index.owner[key] == path, 'required Python ctypes declaration missing: '+unit)
        require(evidence == checkpoint(index, key), 'Python ctypes declaration or dependencies require review: '+unit)


def validate_exports(sources, checkpoints, retired):
    """New domain exports need their own review; frozen digests stay in scopes.validate."""
    from mel_scopes import units

    baseline = {(p, u) for _, successors in retired.values() for p, u, _ in successors}
    for path in python_exports.MODULES:
        actual = units(path, sources.read(path))
        require('file' not in actual, 'unsupported Python export module: '+path)
        for unit in sorted(actual):
            if unit.startswith(python_exports.PREFIX):
                require((path, unit) in baseline or (path, unit) in checkpoints,
                        'unreviewed Python public export: '+path+'#'+unit)
