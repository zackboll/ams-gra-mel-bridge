"""Preserve old file reviews at a reviewed, immutable source-scope boundary."""
from contextvars import ContextVar

from mel_abi_migration import record_hash
from mel_inventory import load, require, sha
import mel_scopes


FILE = 'docs/coverage/history/mel-integration-001-source-scopes.json'
# Live checkouts must carry the inventory. Only pre-adoption archive
# reconstruction explicitly uses the old whole-file scope rules.
PIN = '84c1410c9b2e787d0ef172372c8ebf360adc0cc671361a7f80f0ad330b8cad41'
_historical = ContextVar('legacy source scope reconstruction', default=None)


def read(root):
    if root == _historical.get():
        require(not (root / FILE).exists() and not (root / FILE).is_symlink(),
                'pre-adoption reconstruction includes a scope inventory')
        return {}
    path = root / FILE
    require(path.resolve() == path and path.is_file() and sha(path.read_bytes()) == PIN,
            'immutable composable source baseline changed')
    return load(path)['paths']


def validate_historical(validator, root):
    """Used only by the existing Git-bound pre-adoption repair replays."""
    token = _historical.set(root)
    try:
        return validator(root)
    finally:
        _historical.reset(token)


def preserve(root, tasks):
    """Check the immutable legacy owners on the full candidate only."""
    for path, anchor in read(root).items():
        owners = {name: tasks[name] for name in tasks if any(s['path'] == path and s['unit'] == 'file'
                                                            for s in tasks[name]['sources'])}
        require(owners.keys() == anchor['tasks'].keys() and
                all(record_hash(owners[name]) == digest for name, digest in anchor['tasks'].items()),
                'missing, rewritten or new whole-file evidence after scope adoption: '+path)


def check_units(root, checkpoints):
    if not any(path in mel_scopes.COMPOSABLE and unit != 'file' for path, unit in checkpoints):
        return
    anchors = read(root)
    for path, unit in checkpoints:
        if path in mel_scopes.COMPOSABLE and unit != 'file':
            require(path in anchors, 'no reviewed composable source baseline for '+path)
    return anchors


def expected(root, sources, frozen, checkpoints):
    """All extracted units (including residue) need an unchanged or reviewed digest."""
    anchors = read(root)
    for path, anchor in anchors.items():
        require(frozen.pop(path, {}) == anchor['frozen'], 'unexpected frozen scopes for '+path)
        require(checkpoints.get((path, 'file')) == anchor['file_sha256'],
                'composable source baseline does not match reviewed file: '+path)
        actual = mel_scopes.hashes(mel_scopes.scoped_parts(path, sources.read(path), read=sources.read))
        expected = {**anchor['units'], **{unit: digest for (p, unit), digest in checkpoints.items()
                                        if p == path and unit != 'file'}}
        missing = expected.keys() - actual.keys()
        unreviewed = {unit for unit, digest in actual.items() if expected.get(unit) != digest}
        require(not missing and not unreviewed,
                f'composable source requires review: {path}: missing {sorted(missing)}; '
                f'changed or new {sorted(unreviewed)}')
    return {key: digest for key, digest in checkpoints.items() if key[0] not in anchors}
