"""Historical validation for two pinned, exact-base source reconciliations.

No working-tree input can opt into this policy. Other baselines never use it.
"""
import json
from dataclasses import dataclass
from pathlib import Path
import subprocess
import tarfile
import tempfile

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_reports as reports
from mel_inventory import require, sha

@dataclass(frozen=True)
class ExactBase:
    commit: str
    tree: str
    source: str
    source_sha: str
    join_path: Path
    join_sha: str
    reviews: tuple[tuple[str, Path], ...]

    @property
    def key(self):
        return self.source, 'file'

    @property
    def join(self):
        return self.join_path.stem


# These are reviewed Git identities, not options supplied by a candidate task.
MOCK_PROVIDER = ExactBase(
    '63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80', '7af0f6b8317ee481348256798f097b17527d1ff4',
    'native/tests/mock_provider.cpp', '978851474652bf87561e42332c4fab294bd4d778c33cc99061408c44471703f1',
    changes.CHANGES / 'native/ir/mel-coverage-mock-provider-lineage.json',
    '86722ab5a4b29dddba78291140a7ea2488934cfc3ba58329066f8d3a7a332cd6',
    (('4c11107733664c60c07b1ce33dba5be32a6331e4', changes.CHANGES / 'ada/ir/irmel-ada-056b.json'),
     ('a5ee96913623101f2424023926493d9593d38be4', changes.CHANGES / 'python/ir/py-mel-050-stacked-image-headers.json')),
)
CMAKE = ExactBase(
    '9b078ec6204786c38ef1fff1444beffc30eec4ae', '6fd684fde932db83b8021e93b0bc3ccf2cdd4f06',
    'native/CMakeLists.txt', '2a70222fea469a4f944307cbcee14a134c878f21f475a043f9090a814d194ce0',
    changes.CHANGES / 'native/common/mel-coverage-003-cmake-lineage-repair.json',
    '926c0dfcb8f7074ba345f42249dfc8284df0ec32f8a40ac5e571ae0d6c96cb73',
    (('bbb8b96ee859bff42e3f6029798b0f83d0dc01dc', changes.CHANGES / 'ada/ir/irmel-ada-056d.json'),
     ('a745e2dde676aba9b0fb00db70a17323dff60df7', changes.CHANGES / 'native/common/native-qa-007-r2-retention.json')),
)
EXACT_BASES = {repair.commit: repair for repair in (MOCK_PROVIDER, CMAKE)}


def git(root, *args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', root, *args])


def blob(root, commit, path):
    entry = git(root, 'ls-tree', commit, '--', str(path)).split(b'\t', 1)[0].split()
    require(len(entry) == 3 and entry[:2] == [b'100644', b'blob'],
            f'expected regular historical blob: {commit}:{path}')
    return git(root, 'cat-file', 'blob', entry[2])


def validate_join(repair, prior, join, reviewed):
    """Check the conflict, exact live tips, and scope without selecting a winner."""
    require(join['changes'] == [] and len(join['sources']) == 1,
            'reconciliation must be source-only and single-scope')
    patch, = join['sources']
    require((patch['path'], patch['unit']) == repair.key, 'unexpected reconciliation scope')
    nodes = {}
    for name, task in prior.items():
        for source in task['sources']:
            if (source['path'], source['unit']) == repair.key:
                require(name not in nodes, 'duplicate historical source checkpoint')
                nodes[name] = source
    _, leaves = changes.lineage(repair.key, nodes)
    require(leaves == reviewed.keys() and set(patch['predecessors']) == leaves and
            len(patch['predecessors']) == len(leaves), 'reconciliation must name all and only pinned live tips')
    require(all(nodes[name]['sha256'] == digest for name, digest in reviewed.items()),
            'historical predecessor source fingerprint mismatch')
    require(len(set(reviewed.values())) > 1, 'expected contradictory historical source fingerprints')
    affected = set().union(*(nodes[name]['affected'] for name in leaves))
    require(set(patch['affected']) == affected and len(patch['affected']) == len(affected),
            'reconciliation must retain the exact union of affected IDs')
    require(patch['sha256'] == repair.source_sha, 'reconciliation source fingerprint mismatch')


def check_objects(repair, root, base, current):
    """Bind the repair and the conflicting evidence to immutable Git objects."""
    require(base == repair.commit and git(root, 'rev-parse', base + '^{tree}').decode().strip() == repair.tree,
            'unexpected reconciliation baseline identity')
    joined = blob(root, current, repair.join_path)
    require(sha(joined) == repair.join_sha and (root / repair.join_path).read_bytes() == joined,
            'immutable reconciliation record changed')
    source = blob(root, base, repair.source)
    require(sha(source) == repair.source_sha and source == blob(root, current, repair.source) and
            source == (root / repair.source).read_bytes(), 'immutable reconciliation source fingerprint mismatch')
    reviewed = {}
    for commit, record in repair.reviews:
        name = record.stem
        require(subprocess.run(['git', '--no-replace-objects', '-C', root, 'merge-base',
                                '--is-ancestor', commit, base], check=False).returncode == 0,
                'predecessor review is not in baseline history: '+name)
        require(blob(root, base, record) == blob(root, commit, record),
                'historical predecessor review changed: '+name)
        reviewed[name] = sha(blob(root, commit, repair.source))
    return joined, reviewed


def validate_snapshot(repair, old, joined, note, join, reviewed, prior_names):
    require(sha((old / repair.source).read_bytes()) == repair.source_sha,
            'historical snapshot source fingerprint mismatch')
    prior = changes.read(old / changes.CHANGES)
    require(prior.keys() == prior_names, 'historical archive evidence inventory mismatch')
    validate_join(repair, prior, join, reviewed)
    path = old / repair.join_path
    note_path = old / join['evidence']
    require(not path.exists() and not note_path.exists(), 'reconciliation inputs already in baseline')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(joined)
    note_path.write_bytes(note)
    # Full strict validation: no suspension of other source fingerprints,
    # decision lineages, frozen inputs, or path and facet evidence.
    records, _, layers, _ = checker.validate(old)
    return reports.ledger(records, layers)


def export_base(root, base, destination):
    with tempfile.TemporaryFile() as archive:
        subprocess.run(['git', '--no-replace-objects', '-C', root, 'archive', base], stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as tar:
            tar.extractall(destination, filter='data')


def baseline_rows(root, base, current, current_tasks, prior_names):
    """Validate the base with only its verified join; do not execute its code."""
    repair = EXACT_BASES.get(base)
    require(repair is not None, 'unexpected reconciliation baseline identity')
    require(current_tasks.keys() == prior_names | {repair.join},
            'exact-base reconciliation requires exactly the baseline tasks and the pinned join')
    joined, reviewed = check_objects(repair, root, base, current)
    require(git(root, 'diff', '--no-renames', '--name-status', '-z', base, current,
                '--', str(changes.CHANGES)) == f'A\0{repair.join_path}\0'.encode(),
            'exact-base reconciliation must preserve all historical task objects')
    join = json.loads(joined)
    require(join == current_tasks[repair.join], 'reconciliation record differs from validated input')
    # The pinned join binds this single evidence path. Its prose adds no decisions.
    note = blob(root, current, Path(join['evidence']))
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp).resolve()
        export_base(root, base, old)
        return validate_snapshot(repair, old, joined, note, join, reviewed, prior_names)
