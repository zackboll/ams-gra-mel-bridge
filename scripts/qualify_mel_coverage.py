"""Run local MEL qualification on one clean, dedicated Git worktree."""

import argparse
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys

import check_mel_api_coverage as checker
import mel_delta
from mel_inventory import ROOT, require


DELTA_ARTIFACTS = frozenset({Path('build/mel-delta.json'), Path('build/mel-delta.md')})
ARTIFACTS = DELTA_ARTIFACTS | frozenset(Path('build') / name for name in (
    'coverage/summary.json',
    'coverage/aggregates.json', 'coverage/ledger.json', 'coverage/summary.md',
    'coverage/parity.md', 'coverage/backlog.md', 'coverage/api-map.html',
    'coverage/methodology.md', 'coverage/irmel-ada-coverage.md', 'coverage/evidence.json',
))
OUTPUT_DIRS = {Path('build'), Path('build/coverage')}


class Snapshot:
    """Verify raw checkout bytes, not just Git's index/stat cache."""

    def __init__(self, root, base):
        self.root = root
        self.base_ref = base
        self.base, head, tree = self.identities()
        self.identity = (self.base, head, tree)
        git = mel_delta.git
        require(Path(git('rev-parse', '--show-toplevel', root=root)) == root,
                'qualification must start at the worktree root')
        algorithm = git('rev-parse', '--show-object-format', root=root)
        self.algorithm = algorithm
        self.files = {}
        self.dirs = {Path('.')}
        for entry in git('ls-tree', '-rz', '--full-tree', tree, root=root).split('\0'):
            if not entry:
                continue
            meta, name = entry.split('\t', 1)
            mode, kind, oid = meta.split()
            path = Path(name)
            require(kind == 'blob' and mode in ('100644', '100755') and
                    not path.is_relative_to('build'), 'unsupported qualification input: '+name)
            self.files[path] = (mode, oid)
            self.dirs.update(path.parents)
        # Ensure these are directories before any output is opened. The new
        # outputs are the only untracked paths admitted by this campaign.
        self.scan(set())
        (root / 'build/coverage').mkdir(parents=True, exist_ok=True)
        self.stamps = self.scan(set())

    def identities(self):
        git = mel_delta.git
        return (git('rev-parse', '--verify', self.base_ref+'^{commit}', root=self.root),
                *git('rev-parse', 'HEAD', 'HEAD^{tree}', root=self.root).splitlines())

    def scan(self, outputs):
        stamps = {}
        seen_outputs = set()

        def visit(path):
            full = self.root / path
            info = full.lstat()
            mode = info.st_mode
            if path in OUTPUT_DIRS:
                require(stat.S_ISDIR(mode), f'unsafe qualification output directory: {path}')
            elif path in self.dirs:
                require(stat.S_ISDIR(mode), f'not a qualification source directory: {path}')
            elif path in outputs:
                require(stat.S_ISREG(mode) and info.st_nlink == 1,
                        f'unsafe qualification output: {path}')
                seen_outputs.add(path)
                return
            else:
                require(path in self.files and stat.S_ISREG(mode),
                        f'unexpected or non-regular qualification input: {path}')
                expected_mode, oid = self.files[path]
                data = full.read_bytes()
                digest = hashlib.new(self.algorithm, f'blob {len(data)}\0'.encode())
                digest.update(data)
                require(digest.hexdigest() == oid and
                        bool(mode & stat.S_IXUSR) == (expected_mode == '100755'),
                        f'qualification input differs from HEAD: {path}')
            if path not in OUTPUT_DIRS:
                stamps[path] = (info.st_dev, info.st_ino, mode, info.st_ctime_ns)
            if stat.S_ISDIR(mode):
                for child in full.iterdir():
                    if child != self.root / '.git':
                        visit(child.relative_to(self.root))

        visit(Path('.'))
        require(stamps.keys() == self.files.keys() | self.dirs, 'missing qualification input')
        require(seen_outputs == outputs, 'incomplete qualification output inventory')
        return stamps

    def check(self, outputs=frozenset()):
        require(self.identities() == self.identity, 'qualification Git identity changed')
        require(not mel_delta.git('diff', '--cached', '--name-only', 'HEAD', root=self.root),
                'qualification requires an unchanged index')
        require(self.scan(outputs) == self.stamps, 'qualification source changed during campaign')


def _command(root, env, *argv):
    subprocess.run(argv, cwd=root, env=env, check=True)


def run(root, env, *, policy=False):
    base = env.get('MEL_BASE', '')
    require(base and not base.startswith('-'), 'set MEL_BASE to an explicit merged commit')
    require(not any(env.get(key) for key in ('MEL_HEAD', 'MEL_BUILD', 'MEL_PR',
                                            'GITHUB_EVENT_NAME', 'GITHUB_STEP_SUMMARY')),
            'local qualification only; use standalone targets for hosted event validation')
    snapshot = Snapshot(root, base)
    # Child Make runs the named recipes, not inherited flags that may suppress
    # execution or failure (-n, -t, -i, etc.) or inject other makefiles.
    env = {key: value for key, value in env.items() if key not in
           ('MAKEFLAGS', 'MFLAGS', 'GNUMAKEFLAGS', 'MAKEFILES', 'MAKEOVERRIDES')}
    env.update(MEL_BASE=snapshot.base, PYTHONDONTWRITEBYTECODE='1')

    snapshot.check()
    if policy:
        _command(root, env, sys.executable, '-B', 'scripts/check_final_newlines.py')
        _command(root, env, sys.executable, '-B', 'scripts/check_doc_source_integrity.py')
        _command(root, env, 'make', '-j1', 'check-ir-api-coverage', 'test-mel-api-coverage')
        snapshot.check()
    validated = checker.validate(root)
    snapshot.check()
    records, _, layers, tasks = validated
    checker._print_summary(checker.summary(records, layers))
    if policy:
        _command(root, env, 'make', '-j1', 'test-policy-controls')
        snapshot.check()
    mel_delta._run_validated(root, validated, env)
    snapshot.check(DELTA_ARTIFACTS)
    checker._write_reports(root, records, layers, tasks)
    snapshot.check(ARTIFACTS)
    checker._print_summary(checker.summary(records, layers))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', action='store_true', help='also run every Bootstrap policy control')
    try:
        run(ROOT, os.environ, policy=parser.parse_args().policy)
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError, TypeError) as error:
        sys.exit(f'MEL qualification failed: {error}')
