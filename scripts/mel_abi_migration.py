"""Exact crosswalk for the merged Rust sys whole-file evidence retired by MEL-PARALLEL-001."""
from collections import defaultdict
import json

from mel_inventory import load, require, sha
from mel_rust_abi import PATH, PREFIX, check_exports

# Separate from the #331 frozen inputs: adding this reviewed, immutable artifact
# must not rotate their hash or make it possible to replace that baseline.
FILE = 'docs/coverage/history/mel-parallel-001-rust-sys.json'
PIN = '148c74351fa717060562dc41e86c3eaad691c174a6485d578a3cc83e19104ed9'


def record_hash(task):
    return sha(json.dumps(task, sort_keys=True).encode())


def read(root):
    path = root / FILE
    require(path.resolve() == path and sha(path.read_bytes()) == PIN,
            'immutable Rust ABI migration changed')
    return load(path)


def project(root, task, source):
    mapping = read(root)['retired'].get(task['task'])
    require(mapping and mapping['record_sha256'] == record_hash(task) and source == mapping['checkpoint'],
            'unreviewed Rust ABI whole-file checkpoint: '+task['task'])
    projected = defaultdict(set)
    for affected, declarations in mapping['affected'].items():
        for unit in declarations:
            projected[unit].add(affected)
    return [dict(path=PATH, unit=unit, affected=sorted(ids), predecessors=mapping['predecessors'].get(unit, ['baseline']),
                 **mapping['replacements'][unit]) for unit, ids in sorted(projected.items())]


def checkpoint(abi, name):
    return dict(sha256=abi.units[PREFIX+name], dependencies=dict(abi.closure_hashes([name])))


def preserve(root, tasks):
    for name, entry in read(root)['retired'].items():
        require(name in tasks and record_hash(tasks[name]) == entry['record_sha256'],
                'missing or rewritten Rust ABI migration task: '+name)


def validate(root, sources, checkpoints):
    abi = sources.rust_abi()
    check_exports(abi, sources.read('native/src/exports.map'))
    expected = read(root)['baseline']['declarations']
    require(expected.keys() <= abi.local.keys(),
            'required Rust ABI declarations missing: '+', '.join(sorted(expected.keys() - abi.local.keys())))
    unaccounted = sorted(name for name, value in abi.local.items()
                         if expected.get(name) != value and (PATH, PREFIX+name) not in checkpoints)
    require(not unaccounted, 'unreviewed Rust ABI declaration additions/changes: '+', '.join(unaccounted))

    for (path, unit), evidence in checkpoints.items():
        if path != PATH:
            continue
        name = unit.removeprefix(PREFIX)
        require(unit in abi.units, 'required Rust ABI declaration missing: '+unit)
        require(evidence == checkpoint(abi, name), 'Rust ABI declaration or dependencies require review: '+unit)


def dispatch_roots(fragment, abi):
    """Direct ABI references; local aliases and called helpers need human review.

    Delegates to the fail-closed token extractor, which also sees fully
    qualified `ams_mel_sys::` paths and declaration names passed to macros.
    """
    return abi.references(fragment)
