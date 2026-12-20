"""Reproduce the reviewed source inventory from Git, never from a checkout."""
from collections import defaultdict
import json
import re
import subprocess
import sys

import mel_changes as changes
import mel_scopes as scopes
from mel_inventory import ROOT, require, sha
from mel_abi_migration import record_hash


# Exact repaired main, including the reviewed whole-file CMake join in #366.
# A different revision is not an ordinary way to update stale evidence.
BASE = 'dbe14a9608d717b1c8dc273d62c0b61b5334ae08'


def git(root, *args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', root, *args])


def blob(root, revision, path):
    entry = git(root, 'ls-tree', revision, '--', str(path)).split(b'\t', 1)[0].split()
    require(len(entry) == 3 and entry[:2] == [b'100644', b'blob'],
            f'expected regular historical blob: {revision}:{path}')
    return git(root, 'cat-file', 'blob', entry[2])


def inventory(root, revision):
    require(re.fullmatch(r'[0-9a-f]{40}', revision) and
            git(root, 'rev-parse', revision+'^{commit}').decode().strip() == revision,
            'expected an exact Git commit for source scope inventory')
    nodes = defaultdict(dict)
    owners = defaultdict(dict)
    frozen = json.loads(blob(root, revision, changes.DOC / 'scopes.json'))
    for path in git(root, 'ls-tree', '-r', '--name-only', revision, '--', str(changes.CHANGES)).decode().splitlines():
        task = json.loads(blob(root, revision, path))
        for source in task['sources']:
            p, unit = source['path'], source['unit']
            if p not in scopes.COMPOSABLE:
                continue
            name = task['task']
            require(unit == 'file' and name not in nodes[p], 'unexpected legacy source evidence: '+p)
            nodes[p][name] = source
            owners[p][name] = record_hash(task)
    result = {}
    for path in sorted(scopes.COMPOSABLE):
        raw = blob(root, revision, path)
        digest = changes.tip((path, 'file'), nodes[path], shared_source=True)
        require(sha(raw) == digest, 'source does not match reviewed live file: '+path)
        require(set(frozen.get(path, {})) <= {'file'}, 'unexpected frozen source units: '+path)
        result[path] = dict(file_sha256=digest, frozen=frozen.get(path, {}), tasks=owners[path],
                            units=scopes.hashes(scopes.scoped_parts(path, raw.decode())))
    return dict(schema=1, revision=revision, paths=result)


def render(data):
    return json.dumps(data, indent=2, sort_keys=True)+'\n'


if __name__ == '__main__':
    if len(sys.argv) != 1:
        sys.exit('the reproducer requires the reviewed adoption commit')
    print(render(inventory(ROOT, BASE)), end='')
