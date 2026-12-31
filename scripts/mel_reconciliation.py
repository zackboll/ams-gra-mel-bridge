"""Historical validation for reviewed, exact-base source reconciliations.

No working-tree input can opt into this policy. Other baselines never use it.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_reports as reports
import mel_scoped_migration as scoped_migration
import mel_scopes
from mel_inventory import require, sha

BASE = '63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80'
TREE = '7af0f6b8317ee481348256798f097b17527d1ff4'
SOURCE = 'native/tests/mock_provider.cpp'
KEY = SOURCE, 'file'
JOIN = 'mel-coverage-mock-provider-lineage'
JOIN_PATH = changes.CHANGES / 'native/ir' / (JOIN + '.json')
JOIN_SHA = '86722ab5a4b29dddba78291140a7ea2488934cfc3ba58329066f8d3a7a332cd6'
SOURCE_SHA = '978851474652bf87561e42332c4fab294bd4d778c33cc99061408c44471703f1'
REVIEWS = {
    'irmel-ada-056b': ('4c11107733664c60c07b1ce33dba5be32a6331e4',
                       changes.CHANGES / 'ada/ir/irmel-ada-056b.json'),
    'py-mel-050-stacked-image-headers': ('a5ee96913623101f2424023926493d9593d38be4',
                                        changes.CHANGES / 'python/ir/py-mel-050-stacked-image-headers.json'),
}


@dataclass(frozen=True)
class Reconciliation:
    tree: str
    key: tuple
    join: str
    path: Path
    digest: str
    source_digest: str
    reviews: dict
    companion: str = ''
    changed: frozenset = frozenset()


CMAKE_BASE = '9b078ec6204786c38ef1fff1444beffc30eec4ae'
CMAKE_JOIN = 'mel-coverage-003-cmake-lineage-repair'
ENUM_TASK = 'mel-coverage-003-rust-enum-facets'
CMAKE = Reconciliation(
    '6fd684fde932db83b8021e93b0bc3ccf2cdd4f06', ('native/CMakeLists.txt', 'file'),
    CMAKE_JOIN, changes.CHANGES / 'native/common' / (CMAKE_JOIN+'.json'),
    '926c0dfcb8f7074ba345f42249dfc8284df0ec32f8a40ac5e571ae0d6c96cb73',
    '2a70222fea469a4f944307cbcee14a134c878f21f475a043f9090a814d194ce0',
    {
        'irmel-ada-056d': ('bbb8b96ee859bff42e3f6029798b0f83d0dc01dc',
                           changes.CHANGES / 'ada/ir/irmel-ada-056d.json'),
        'native-qa-007-r2-retention': ('a745e2dde676aba9b0fb00db70a17323dff60df7',
                                       changes.CHANGES / 'native/common/native-qa-007-r2-retention.json'),
    }, ENUM_TASK, frozenset(('rust', 'ir:type:ams::iface::irmel::'+name)
                            for name in ('IRSTTrackReport', 'IrstTrackState', 'IrstTrackMode')))

TRACK_BASE = '9149fe6f77a91e7e3c8f2839138a23f8b42c1187'
TRACK_TREE = '7578606e4b511b7a67e0dcfd60df13353cca79ee'
TRACK_KEY = SOURCE, 'mock:namespace.MockTrackChannel'
TRACK_FIX = 'irmel-ada-056g'
TRACK_REVIEWS = {
    'irmel-ada-056f': ('ada/ir', '3f188c39c1295eb661171bcb7ad91ef737ec8f5c84c3cb9b6053d99a1b14ca7d',
                      'd7d67aa2e54a1f1eabeb207789835edfddf7f5e05111a380c120fd372a14d748'),
    'rust-ir-051': ('rust/ir', 'b71dcec6d78215758adb6bc537c5cf139c4a958935ccc875145f5b413da4a1f1',
                    'fc2d7bb329db719019b7e866efbcf6a65f85239cf558edbf7d82f293f91b58e5'),
}

IR_PROBE_BASE = 'd77d396d0875b61066d1ae6a706c4d5d0dbfab64'
IR_PROBE_TREE = 'de863207b6af1cb0ecc79201028a3b1f0f65b106'
IR_PROBE_JOIN = 'mel-coverage-abi-probe-lineage'
IR_PROBE_JOIN_PATH = changes.CHANGES / 'python/ir' / (IR_PROBE_JOIN+'.json')
IR_PROBE_JOIN_SHA = 'd95c74edcc3852fd9eb627ddb5cb89357b49c966d22620c1151dbc38b4dfe27c'
IR_PROBE_SCOPES = {
    ('python/tests/abi_probe_ir.c', 'main'):
        'b55aa943d3a42846e5ed1b01dbec7d65e39a81e77df2d0fbbdc181e24c717291',
    ('python/tests/test_abi_ir.py', 'AbiTests.test_ctypes_declarations_match_compiled_ir_header'):
        'a3e43e077028025add285378153d190552c54f996969b676bf228ec4bfc4b5a6',
}
IR_PROBE_REVIEWS = {
    'irmel-ada-070': ('4a65f78137d236fccbcb1cd88d806da83ef8755a',
                      changes.CHANGES / 'ada/ir/irmel-ada-070.json'),
    'py-mel-054-imaging-enum-audit': ('f81ece431913f3105a1a1040489254fd57f5658f',
                                     changes.CHANGES / 'python/ir/py-mel-054-imaging-enum-audit.json'),
}


def git(root, *args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', root, *args])


def blob(root, commit, path):
    entry = git(root, 'ls-tree', commit, '--', str(path)).split(b'\t', 1)[0].split()
    require(len(entry) == 3 and entry[:2] == [b'100644', b'blob'],
            f'expected regular historical blob: {commit}:{path}')
    return git(root, 'cat-file', 'blob', entry[2])


def validate_join(prior, join, source_sha, reviewed, key=None):
    """Check the conflict, exact live tips, and scope without selecting a winner."""
    key = key or KEY
    require(join['changes'] == [] and len(join['sources']) == 1,
            'reconciliation must be source-only and single-scope')
    patch, = join['sources']
    require((patch['path'], patch['unit']) == key, 'unexpected reconciliation scope')
    nodes = {}
    for name, task in prior.items():
        for source in task['sources']:
            if (source['path'], source['unit']) == key:
                require(name not in nodes, 'duplicate historical source checkpoint')
                nodes[name] = source
    _, leaves = changes.lineage(key, nodes)
    require(leaves == reviewed.keys() and set(patch['predecessors']) == leaves and
            len(patch['predecessors']) == len(leaves), 'reconciliation must name all and only pinned live tips')
    require(all(nodes[name]['sha256'] == digest for name, digest in reviewed.items()),
            'historical predecessor source fingerprint mismatch')
    require(len(set(reviewed.values())) > 1, 'expected contradictory historical source fingerprints')
    affected = set().union(*(nodes[name]['affected'] for name in leaves))
    require(set(patch['affected']) == affected and len(patch['affected']) == len(affected),
            'reconciliation must retain the exact union of affected IDs')
    require(patch['sha256'] == source_sha, 'reconciliation source fingerprint mismatch')


def track_baseline_tasks(root, base, prior, current_tasks):
    """Repair only the pinned Track source fork, never import candidate decisions."""
    require(base == TRACK_BASE and git(root, 'rev-parse', base+'^{tree}').decode().strip() == TRACK_TREE,
            'unexpected Track reconciliation baseline identity')
    reviewed = {}
    for name, (directory, record_digest, unit_digest) in TRACK_REVIEWS.items():
        record = blob(root, base, changes.CHANGES / directory / (name+'.json'))
        require(sha(record) == record_digest and json.loads(record) == prior[name],
                'historical Track review changed: '+name)
        reviewed[name] = unit_digest
    path, unit = TRACK_KEY
    historical = mel_scopes.hashes(mel_scopes.scoped_parts(path, blob(root, base, path).decode()))
    candidate = mel_scopes.hashes(mel_scopes.scoped_parts(path, (root / path).read_text()))
    source_sha = historical[unit]
    require(source_sha == reviewed['irmel-ada-056f'] == candidate[unit],
            'Track mock scope changed after its historical reconciliation')
    patches = [s for s in current_tasks.get(TRACK_FIX, {}).get('sources', [])
               if (s['path'], s['unit']) == TRACK_KEY]
    join = {'changes': [], 'sources': patches}
    validate_join(prior, join, source_sha, reviewed, TRACK_KEY)
    # The historic comparison uses decisions only; resolve still validates the
    # task shape, all predecessor edges and affected-ID union. No candidate
    # classification or unrelated source checkpoint enters this snapshot.
    return {**prior, TRACK_FIX: {**current_tasks[TRACK_FIX], **join}}


def check_objects(root, base, current):
    """Bind the repair and the conflicting evidence to immutable Git objects."""
    require(base == BASE and git(root, 'rev-parse', base + '^{tree}').decode().strip() == TREE,
            'unexpected reconciliation baseline identity')
    joined = blob(root, current, JOIN_PATH)
    require(sha(joined) == JOIN_SHA and (root / JOIN_PATH).read_bytes() == joined,
            'immutable reconciliation record changed')
    source = blob(root, base, SOURCE)
    require(sha(source) == SOURCE_SHA and source == blob(root, current, SOURCE) and
            source == (root / SOURCE).read_bytes(), 'immutable reconciliation source fingerprint mismatch')
    reviewed = {}
    for name, (commit, record) in REVIEWS.items():
        require(subprocess.run(['git', '--no-replace-objects', '-C', root, 'merge-base',
                                '--is-ancestor', commit, base], check=False).returncode == 0,
                'predecessor review is not in baseline history: '+name)
        require(blob(root, base, record) == blob(root, commit, record),
                'historical predecessor review changed: '+name)
        reviewed[name] = sha(blob(root, commit, SOURCE))
    return joined, reviewed


def validate_snapshot(old, joined, note, join, reviewed, prior_names):
    require(sha((old / SOURCE).read_bytes()) == SOURCE_SHA, 'historical snapshot source fingerprint mismatch')
    prior = changes.read(old / changes.CHANGES)
    require(prior.keys() == prior_names, 'historical archive evidence inventory mismatch')
    validate_join(prior, join, SOURCE_SHA, reviewed)
    path = old / JOIN_PATH
    note_path = old / join['evidence']
    require(not path.exists() and not note_path.exists(), 'reconciliation inputs already in baseline')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(joined)
    note_path.write_bytes(note)
    # Full strict validation: no suspension of other source fingerprints,
    # decision lineages, frozen inputs, or path and facet evidence.
    records, _, layers, _ = scoped_migration.validate_historical(checker.validate, old)
    return reports.ledger(records, layers)


def export_base(root, base, destination):
    with tempfile.TemporaryFile() as archive:
        subprocess.run(['git', '--no-replace-objects', '-C', root, 'archive', base], stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as tar:
            tar.extractall(destination, filter='data')


def baseline_rows(root, base, current, current_tasks, prior_names):
    """Validate the base with only its verified join; do not execute its code."""
    require(current_tasks.keys() == prior_names | {JOIN},
            'exact-base reconciliation requires exactly the baseline tasks and the pinned join')
    joined, reviewed = check_objects(root, base, current)
    join = json.loads(joined)
    require(join == current_tasks[JOIN], 'reconciliation record differs from validated input')
    # The pinned join binds this single evidence path. Its prose adds no decisions.
    note = blob(root, current, Path(join['evidence']))
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp).resolve()
        export_base(root, base, old)
        return validate_snapshot(old, joined, note, join, reviewed, prior_names)


def cmake_baseline_rows(root, base, current, current_tasks, prior_names):
    """Reconstruct the newer exact base without importing candidate decisions."""
    policy = CMAKE
    require(base == CMAKE_BASE and git(root, 'rev-parse', base+'^{tree}').decode().strip() == policy.tree,
            'unexpected CMake reconciliation baseline identity')
    require(current_tasks.keys() == prior_names | {policy.join, policy.companion},
            'CMake reconciliation requires exactly the pinned source join and enum task')
    joined = blob(root, current, policy.path)
    require(sha(joined) == policy.digest and joined == (root / policy.path).read_bytes(),
            'immutable CMake reconciliation record changed')
    join = json.loads(joined)
    require(join == current_tasks[policy.join], 'CMake reconciliation record differs from validated input')
    claims = current_tasks[policy.companion]['changes']
    require({(entry['layer'], entry['id']) for entry in claims} == policy.changed and len(claims) == len(policy.changed),
            'unrelated exact-base CMake reconciliation decisions')
    path = policy.key[0]
    source = blob(root, base, path)
    require(sha(source) == policy.source_digest and source == blob(root, current, path) and
            source == (root / path).read_bytes(), 'immutable CMake reconciliation source fingerprint mismatch')
    reviewed = {}
    for name, (commit, record) in policy.reviews.items():
        require(git(root, 'merge-base', commit, base).decode().strip() == commit and
                blob(root, base, record) == blob(root, commit, record), 'historical CMake review changed: '+name)
        reviewed[name] = sha(blob(root, commit, path))
    note = Path(join['evidence'])
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp).resolve()
        export_base(root, base, old)
        require((old / path).read_bytes() == source, 'historical CMake snapshot fingerprint mismatch')
        prior = changes.read(old / changes.CHANGES)
        require(prior.keys() == prior_names, 'historical CMake archive evidence inventory mismatch')
        validate_join(prior, join, policy.source_digest, reviewed, policy.key)
        require(not (old / policy.path).exists() and not (old / note).exists(), 'CMake join already in baseline')
        (old / policy.path).write_bytes(joined)
        (old / note).write_bytes(blob(root, current, note))
        records, _, layers, _ = scoped_migration.validate_historical(checker.validate, old)
        return reports.ledger(records, layers)


def validate_ir_probe_join(prior, join, reviewed):
    scopes = {(s['path'], s['unit']): s for s in join['sources']}
    require(scopes.keys() == IR_PROBE_SCOPES.keys() and len(join['sources']) == len(scopes),
            'IR probe reconciliation requires exactly the pinned scopes')
    for key, digest in IR_PROBE_SCOPES.items():
        validate_join(prior, {'changes': join['changes'], 'sources': [scopes[key]]},
                      digest, reviewed[key], key)


def ir_probe_baseline_rows(root, base, current, current_tasks, prior_names):
    """Strictly reconstruct the broken IR ABI probe base, with only its pinned join."""
    require(base == IR_PROBE_BASE and git(root, 'rev-parse', base+'^{tree}').decode().strip() == IR_PROBE_TREE,
            'unexpected IR probe reconciliation baseline identity')
    require(current_tasks.keys() == prior_names | {IR_PROBE_JOIN},
            'IR probe reconciliation requires exactly the baseline tasks and the pinned join')
    joined = blob(root, current, IR_PROBE_JOIN_PATH)
    require(sha(joined) == IR_PROBE_JOIN_SHA and joined == (root / IR_PROBE_JOIN_PATH).read_bytes(),
            'immutable IR probe reconciliation record changed')
    join = json.loads(joined)
    require(join == current_tasks[IR_PROBE_JOIN], 'IR probe reconciliation differs from validated input')
    for name, (commit, record) in IR_PROBE_REVIEWS.items():
        require(git(root, 'merge-base', commit, base).decode().strip() == commit and
                blob(root, base, record) == blob(root, commit, record), 'historical IR probe review changed: '+name)
    sources, reviewed = {}, {}
    for (path, unit), digest in IR_PROBE_SCOPES.items():
        source = blob(root, base, path)
        require(source == blob(root, current, path) == (root / path).read_bytes() and
                mel_scopes.units(path, source.decode()).get(unit) == digest,
                'immutable IR probe source fingerprint mismatch: '+path)
        sources[path] = source
        reviewed[path, unit] = {name: mel_scopes.units(path, blob(root, commit, path).decode())[unit]
                                for name, (commit, _) in IR_PROBE_REVIEWS.items()}

    note = Path(join['evidence'])
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp).resolve()
        export_base(root, base, old)
        require(all((old / path).read_bytes() == source for path, source in sources.items()),
                'historical IR probe snapshot fingerprint mismatch')
        prior = changes.read(old / changes.CHANGES)
        require(prior.keys() == prior_names, 'historical IR probe archive evidence inventory mismatch')
        validate_ir_probe_join(prior, join, reviewed)
        require(not (old / IR_PROBE_JOIN_PATH).exists() and not (old / note).exists(),
                'IR probe join already in baseline')
        (old / IR_PROBE_JOIN_PATH).write_bytes(joined)
        (old / note).write_bytes(blob(root, current, note))
        # The source-scope inventory already existed at this base. Use the
        # current strict validator, not the pre-adoption compatibility mode.
        records, _, layers, _ = checker.validate(old)
        return reports.ledger(records, layers)
