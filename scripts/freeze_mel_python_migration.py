"""Reproduce the MEL-PARALLEL-002 Python crosswalk from exact historical Git objects.

Writes a candidate to stdout only. Does not approve, overwrite or refresh evidence.
Every retired checkpoint is recomputed from the merge-time source the task
attested (its digest must match) and mapped only onto declarations whose exact
statements are unchanged in the migration candidate.
"""
from collections import defaultdict
import argparse
import ast
from functools import lru_cache
import json
import subprocess

from freeze_mel_rust_abi import ACQUISITION, PROFILE
from mel_inventory import ROOT, require
import mel_python_abi as python_abi
import mel_python_exports as python_exports
from mel_python_migration import checkpoint, record_hash
from mel_scopes import units

BASE = 'ce4631d76dc3644e6407526274e7fb5cf0669a33'
# Original declaration partition, export composition and ABI test split.
MIGRATION = 'ba41b6567b09e313ab895ca1c848c29f8f5c3e66'
# Merge-time revisions whose exact Python sources each historical task attested.
REVIEWED = {
    'irmel-ada-048': ('691c9fed7c5b0e5509395e6ac68c8f7a8e6be3f1', 'docs/coverage/changes/ada/ir/irmel-ada-048.json'),
    'rfmel-ada-001-provider-version': ('517eff08f93248728842c2b0f324245a3e0edcd8',
                                       'docs/coverage/changes/ada/rf/rfmel-ada-001-provider-version.json'),
    'py-mel-043-scheduling-disable': ('ee17e96ffde3624186c6f52c5bc3b5f7b1aedbc7',
                                      'docs/coverage/changes/python/ir/py-mel-043-scheduling-disable.json'),
    'py-mel-044-buffer-foundation': ('1d1a34d8815a4b21c59ce50851cc10ab8b49f385',
                                     'docs/coverage/changes/python/ir/py-mel-044-buffer-foundation.json'),
}
NATIVE = python_abi.FACADE
EXPORTS = ('python/ams_mel/__init__.py', *python_exports.MODULES)
TEST, PROBE = 'python/tests/test_abi.py', 'python/tests/abi_probe.c'
# The former aggregate test/probe are replaced by per-domain inventory and
# compiled-layout tests; byte-identical moved tests keep their own identity.
INVENTORY_TEST = {'common': 'AbiTests.test_partition_binds_exactly_its_domain_exports',
                  'ir': 'AbiTests.test_partition_binds_exactly_its_domain_exports',
                  'rf': 'AbiTests.test_partition_binds_exactly_its_domain_exports'}
LAYOUT_TEST = {d: f'AbiTests.test_ctypes_declarations_match_compiled_{d}_header' for d in ('common', 'ir', 'rf')}


def git(*args, root=ROOT):
    return subprocess.check_output(['git', '-C', str(root), *args])


def blob(commit, path, root=ROOT):
    return git('show', f'{commit}:{path}', root=root).decode()


def raw_roots(task):
    """Reviewed raw roots per affected ID: each ABI a decision names, plus the
    acquisition representation already pinned for the same historical review
    by MEL-PARALLEL-001 (freeze_mel_rust_abi.ACQUISITION)."""
    roots = defaultdict(set)
    for change in task['changes']:
        for row in (change['proposed'], change['proposed'].get('owner', {})):
            if 'abi' in row:
                roots[change['id']].add(row['abi'])
    if PROFILE in roots:
        roots[PROFILE] |= set(ACQUISITION) | {'IrAcquisitionV1', 'IrRepresentationV1'}
    return roots


def native_replacements(index, legacy, source, task, inherited):
    """Project a whole _native.py checkpoint onto the declarations it reviewed.

    A reconciliation that re-attests an affected ID decided by its predecessor
    on the same unit inherits that predecessor's reviewed roots.
    """
    affected = defaultdict(set)
    roots = raw_roots(task)
    for predecessor in source['predecessors']:
        for coverage_id, names in inherited.get(predecessor, {}).items():
            roots.setdefault(coverage_id, set()).update(names)
    for coverage_id in source['affected']:
        require(coverage_id in roots or source['unit'] == '_library_path',
                f'no ABI root for retired _native.py evidence: {task["task"]} {coverage_id}')
        names = {'_library_path'} if source['unit'] == '_library_path' else roots[coverage_id]
        for name in names:
            require(name in legacy.statements, 'declaration absent from the reviewed source: '+name)
            affected[index.key(name)].add(coverage_id)
    result = []
    for key, ids in sorted(affected.items()):
        for dependency, _ in index.closure_hashes([key]):
            name = dependency.split('.', 1)[1]
            require(legacy.statements.get(name) == index.partitions[index.owner[dependency]].statements[name],
                    'moved declaration differs from the reviewed source: '+dependency)
        result.append(dict(path=index.owner[key], unit=python_abi.PREFIX+key, affected=sorted(ids),
                           predecessors=['baseline'], **checkpoint(index, key)))
    return result


def export_replacements(migrated, source, reviewed_text):
    """Project a package/domain export @context onto per-export units."""
    owners = {}
    for path in python_exports.MODULES:
        _, _, names = python_exports.parse(migrated(path))
        for name in names:
            owners.setdefault(name, path)
    if source['path'] == 'python/ams_mel/__init__.py':
        tree = ast.parse(reviewed_text)
        names = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == '__all__')
        reviewed = [e.value for e in names.value.elts]
    else:
        _, _, reviewed = python_exports.parse(reviewed_text)
        reviewed = [n for n in reviewed if owners.get(n) == source['path']]
    result = []
    for name in sorted(set(reviewed)):
        require(name in owners, 'reviewed export removed: '+name)
        path = owners[name]
        result.append(dict(path=path, unit=python_exports.PREFIX+name, affected=sorted(source['affected']),
                           predecessors=['baseline'], sha256=units(path, migrated(path))[python_exports.PREFIX+name]))
    return result


def test_replacements(migrated, source):
    """Moved byte-identical tests keep identity; aggregate tests map to their split."""
    if source['path'] == PROBE:
        targets = [(f'python/tests/test_abi_{d}.py', LAYOUT_TEST[d]) for d in ('common', 'rf')]
    elif source['unit'] == 'AbiTests.test_private_layer_binds_complete_current_facade':
        targets = [(TEST, source['unit']), ('python/tests/test_abi_rf.py', INVENTORY_TEST['rf'])]
    else:
        targets = [(path, source['unit']) for path in (f'python/tests/test_abi_{d}.py' for d in ('common', 'ir', 'rf'))
                   if source['unit'] in units(path, migrated(path))]
        require(len(targets) == 1, 'moved ABI test is not uniquely relocated: '+source['unit'])
        path = targets[0][0]
        require(units(path, migrated(path))[source['unit']] == source['sha256'],
                'relocated ABI test changed: '+source['unit'])
    return [dict(path=path, unit=unit, affected=sorted(source['affected']), predecessors=['baseline'],
                 sha256=units(path, migrated(path))[unit]) for path, unit in targets]


def reproduce(root=ROOT):
    @lru_cache(None)
    def migrated(path):
        return blob(MIGRATION, path, root)

    index = python_abi.Inventory({path: migrated(path) for path in python_abi.PATHS})
    python_abi.check_exports(index, migrated('native/src/exports.map'))
    base = python_abi.Partition(NATIVE, blob(BASE, NATIVE, root), legacy=True)
    moved = {k.split('.', 1)[1]: index.partitions[index.owner[k]].statements[k.split('.', 1)[1]] for k in index.local}
    require(base.statements == moved, 'the ctypes partition is not a byte-preserving move of the base declarations')
    retired, inherited, seen = {}, {}, {}
    for name, (revision, task_path) in REVIEWED.items():
        task = json.loads(blob(BASE, task_path, root))
        legacy = python_abi.Partition(NATIVE, blob(revision, NATIVE, root), legacy=True)
        checkpoints = {}
        for source in task['sources']:
            path = source['path']
            if path not in (NATIVE, TEST, PROBE, *EXPORTS):
                continue
            reviewed_text = blob(revision, path, root)
            require(units(path, reviewed_text, historical=True).get(source['unit']) == source['sha256'],
                    f'historical checkpoint does not match its merge-time object: {name} {path}#{source["unit"]}')
            if path == NATIVE:
                replacements = native_replacements(index, legacy, source, task, inherited)
                if source['unit'] == '@context':
                    inherited[name] = raw_roots(task)
            elif path in EXPORTS:
                replacements = export_replacements(migrated, source, reviewed_text)
            else:
                replacements = test_replacements(migrated, source)
            checkpoints[path+'#'+source['unit']] = dict(checkpoint=source, revision=revision,
                                                        replacements=replacements)
        if not checkpoints:
            continue
        # One replacement per projected unit within a task (affected IDs merged).
        # It is emitted by the first retired checkpoint, in task source order,
        # that references it. Successive tasks keep their predecessor chain.
        merged, order = {}, {}
        for key, mapping in checkpoints.items():
            units_here = []
            for replacement in mapping['replacements']:
                unit = replacement['path']+'#'+replacement['unit']
                units_here.append(unit)
                if unit in merged:
                    same = ('path', 'unit', 'sha256', 'dependencies')
                    require({k: merged[unit].get(k) for k in same} == {k: replacement.get(k) for k in same},
                            'inconsistent projection: '+unit)
                    merged[unit]['affected'] = sorted(set(merged[unit]['affected']) | set(replacement['affected']))
                    continue
                previous = seen.get(unit)
                if previous:
                    require(previous in mapping['checkpoint']['predecessors'],
                            'historical predecessor not projected: '+unit)
                    replacement['predecessors'] = [previous]
                merged[unit] = replacement
                order[unit] = key
            if mapping['checkpoint']['path'] == NATIVE:
                # Exact per-declaration subsets of the retired checkpoint's IDs.
                mapping['affected'] = {r['path']+'#'+r['unit']: sorted(r['affected'])
                                       for r in mapping['replacements']}
            else:
                require(all(sorted(r['affected']) == sorted(mapping['checkpoint']['affected'])
                            for r in mapping['replacements']), 'unexpected affected subset')
            mapping['replacements'] = sorted(set(units_here))
        seen.update({unit: name for unit in merged})
        # Affected IDs are not duplicated: projection derives each unit's IDs
        # from the immutable historical checkpoints that list it.
        retired[name] = dict(record_sha256=record_hash(task), checkpoints=checkpoints,
                             replacements={unit: dict({k: v for k, v in entry.items() if k != 'affected'},
                                                      emitted_by=order[unit]) for unit, entry in merged.items()})
    scopes = json.loads(blob(BASE, 'docs/coverage/scopes.json', root))
    retired_scopes = []
    for path in EXPORTS:
        now = units(path, migrated(path))
        for unit, digest in sorted(scopes.get(path, {}).items()):
            if now.get(unit) != digest:
                retired_scopes.append(dict(path=path, unit=unit, sha256=digest,
                                           successors=sorted([path, u, d] for u, d in now.items())))
    baseline = dict(commit=BASE, declarations=dict(sorted(index.local.items())), bound=index.bound)
    return dict(schema=1, base=BASE, baseline=baseline, retired=retired, scopes=retired_scopes)


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(reproduce(), sort_keys=True, indent=2))
