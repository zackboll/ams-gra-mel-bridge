"""Historical validation for one reviewed, exact-base source reconciliation.

No working-tree input can opt into this policy. Other baselines never use it.
"""
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_reports as reports
import mel_scoped_migration as scoped_migration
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


def git(root, *args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', root, *args])


def blob(root, commit, path):
    entry = git(root, 'ls-tree', commit, '--', str(path)).split(b'\t', 1)[0].split()
    require(len(entry) == 3 and entry[:2] == [b'100644', b'blob'],
            f'expected regular historical blob: {commit}:{path}')
    return git(root, 'cat-file', 'blob', entry[2])


def validate_join(prior, join, source_sha, reviewed):
    """Check the conflict, exact live tips, and scope without selecting a winner."""
    require(join['changes'] == [] and len(join['sources']) == 1,
            'reconciliation must be source-only and single-scope')
    patch, = join['sources']
    require((patch['path'], patch['unit']) == KEY, 'unexpected reconciliation scope')
    nodes = {}
    for name, task in prior.items():
        for source in task['sources']:
            if (source['path'], source['unit']) == KEY:
                require(name not in nodes, 'duplicate historical source checkpoint')
                nodes[name] = source
    _, leaves = changes.lineage(KEY, nodes)
    require(leaves == reviewed.keys() and set(patch['predecessors']) == leaves and
            len(patch['predecessors']) == len(leaves), 'reconciliation must name all and only pinned live tips')
    require(all(nodes[name]['sha256'] == digest for name, digest in reviewed.items()),
            'historical predecessor source fingerprint mismatch')
    require(len(set(reviewed.values())) > 1, 'expected contradictory historical source fingerprints')
    affected = set().union(*(nodes[name]['affected'] for name in leaves))
    require(set(patch['affected']) == affected and len(patch['affected']) == len(affected),
            'reconciliation must retain the exact union of affected IDs')
    require(patch['sha256'] == source_sha, 'reconciliation source fingerprint mismatch')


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
