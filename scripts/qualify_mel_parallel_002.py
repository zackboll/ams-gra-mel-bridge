"""Qualify independent Python IR/RF development in disposable Git worktrees.

Four synthetic lanes start from one exact migration candidate: an IR public
API addition, an RF public API addition, an IR raw ABI consumer and an RF raw
ABI consumer. Each lane commits its own implementation, test, task note and
task-owned coverage record (non-credit source revalidation only; no fixture
coverage is awarded). Every lane is qualified alone, then all 24 merge orders
are replayed with ordinary ``git merge --no-ff`` and every one of the 96
intermediate merges is validated. Final trees, coverage reports and the
generated Python API inventory must be identical across orders.

Never edits the candidate, feature branches or remotes. Run from a committed
candidate; output goes to a fresh directory.
"""
from argparse import ArgumentParser
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess

from mel_inventory import ROOT, require

LANES = ('python-ir-api', 'python-rf-api', 'python-ir-raw', 'python-rf-raw')
NOTE = 'docs/mel-parallel-002-python-parallel-development.md'
NATIVE = os.environ.get('AMS_MEL_NATIVE_LIB', str(ROOT / 'native/build-tests/lib/libams_mel_c.so.0'))
PROVIDERS = os.environ.get('AMS_MEL_TEST_PROVIDER_DIR', str(ROOT / 'native/build-tests/test-providers'))


def run(root, *args, env=None, check=True):
    result = subprocess.run(args, cwd=root, env=env, text=True, capture_output=True)
    if check and result.returncode:
        raise RuntimeError(f'{" ".join(args)} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}')
    return result


def git(root, *args):
    return run(root, 'git', '-c', 'commit.gpgsign=false', '-c', 'advice.detachedHead=false',
               '-c', 'user.name=MEL qualification', '-c', 'user.email=mel-qualification@invalid', *args).stdout.strip()


def edit(root, path, before, after):
    source = root / path
    text = source.read_text()
    require(text.count(before) == 1, 'fixture anchor changed: '+path)
    source.write_text(text.replace(before, after))


def write(root, path, text):
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)


def units(root, path):
    """Current checkpoints, computed by the candidate's own scope tool."""
    out = run(root, 'python3', 'scripts/mel_scopes.py', path).stdout
    if path.startswith('python/ams_mel/_native_'):
        return json.loads(out)
    prefix = path+'#'
    return {line[len(prefix):].rsplit(': ', 1)[0]: line.rsplit(': ', 1)[1] for line in out.splitlines()}


def source(root, path, unit, affected):
    if path.startswith('python/ams_mel/_native_'):
        entry = units(root, path)[unit]
        return dict(path=path, unit=unit, affected=[affected], predecessors=['baseline'], **entry)
    return dict(path=path, unit=unit, affected=[affected], predecessors=['baseline'], sha256=units(root, path)[unit])


def record(root, lane, domain, reason, sources):
    task = dict(task='mel-parallel-002-fixture-'+lane.removeprefix('python-'), evidence=NOTE, reason=reason,
                qualification='Synthetic qualification fixture; source revalidation only, no coverage credit.',
                changes=[], sources=sources)
    write(root, f'docs/coverage/changes/python/{domain}/{task["task"]}.json', json.dumps(task, indent=2)+'\n')


IR_ID = 'ir:operation:ams::iface::irmel::Buffer::getFlags(std::vector<BufferFlag>&) const'
RF_ID = 'rf:operation:ams::iface::rfmel::StatusControl::commandState(ams::iface::mel::MFA_State)'

IR_VALUE = '''"""Synthetic qualification fixture (MEL-PARALLEL-002); not a supported API."""
from __future__ import annotations

from dataclasses import dataclass

from ._buffer import BufferFlag


@dataclass(frozen=True)
class FlagMembership:
    """Copied Buffer flag membership; constructed only from validated flags."""

    flags: tuple[BufferFlag, ...]

    def contains(self, flag: BufferFlag) -> bool:
        """Return whether ``flag`` is present."""
        if not isinstance(flag, BufferFlag):
            raise TypeError("flag must be a BufferFlag")
        return flag in self.flags
'''
IR_TEST = '''import pickle
import unittest

import ams_mel
from ams_mel import ir


class ParallelIrApi(unittest.TestCase):
    def test_flag_membership(self):
        value = ir.FlagMembership((ir.BufferFlag.GPU,))
        self.assertIs(ams_mel.FlagMembership, ir.FlagMembership)
        self.assertEqual(ir.FlagMembership.__module__, "ams_mel")
        self.assertTrue(value.contains(ir.BufferFlag.GPU))
        self.assertFalse(value.contains(ir.BufferFlag.RDMA))
        self.assertEqual(pickle.loads(pickle.dumps(value)), value)
        with self.assertRaises(TypeError):
            value.contains(1)
'''
RF_VALUE = '''"""Synthetic qualification fixture (MEL-PARALLEL-002); not a supported API."""
from __future__ import annotations

from dataclasses import dataclass

from ._types import MFAState


@dataclass(frozen=True)
class StateAcceptance:
    """Copied RF Admin acceptance of one requested MFA state."""

    state: MFAState
    accepted: bool

    def describe(self) -> str:
        """Return a stable diagnostic label."""
        return self.state.name + (":accepted" if self.accepted else ":rejected")
'''
RF_TEST = '''import pickle
import unittest

import ams_mel
from ams_mel import common, rf


class ParallelRfApi(unittest.TestCase):
    def test_state_acceptance(self):
        value = rf.StateAcceptance(common.MFAState.STANDBY, True)
        self.assertIs(ams_mel.StateAcceptance, rf.StateAcceptance)
        self.assertEqual(rf.StateAcceptance.__module__, "ams_mel")
        self.assertEqual(value.describe(), "STANDBY:accepted")
        self.assertEqual(pickle.loads(pickle.dumps(value)), value)
'''


def export(root, path, module, name):
    edit(root, path, '\n__all__ = [\n', f'\nfrom .{module} import (\n    {name},\n)\n\n\n__all__ = [\n    "{name}",\n')


def ir_api(root):
    """New IR public export added only through ams_mel.ir."""
    write(root, 'python/ams_mel/_parallel_ir_fixture.py', IR_VALUE)
    export(root, 'python/ams_mel/ir.py', '_parallel_ir_fixture', 'FlagMembership')
    write(root, 'python/tests/test_parallel_ir_api.py', IR_TEST)
    record(root, 'python-ir-api', 'ir', 'Fixture IR public export added only through ams_mel.ir.', [
        source(root, 'python/ams_mel/ir.py', 'export:FlagMembership', IR_ID),
        source(root, 'python/ams_mel/_parallel_ir_fixture.py', 'FlagMembership.contains', IR_ID),
        source(root, 'python/tests/test_parallel_ir_api.py', 'ParallelIrApi.test_flag_membership', IR_ID)])


RAW = {
    'ir': ('AMS_MEL_IR_PIXEL_VALUE_UINT8 = 1\nAMS_MEL_IR_PIXEL_VALUE_UINT16 = 2\nAMS_MEL_IR_PIXEL_VALUE_UINT32 = 3\n',
           ('AMS_MEL_IR_PIXEL_VALUE_UINT8', 'AMS_MEL_IR_PIXEL_VALUE_UINT16', 'AMS_MEL_IR_PIXEL_VALUE_UINT32'),
           'ir:type:ams::iface::irmel::TempPoint::PixelValue'),
    'rf': ('AMS_MEL_RF_POINTING_ECEF = 0\nAMS_MEL_RF_POINTING_LLA = 1\nAMS_MEL_RF_POINTING_PLATFORM_RELATIVE = 2\n',
           ('AMS_MEL_RF_POINTING_ECEF', 'AMS_MEL_RF_POINTING_LLA', 'AMS_MEL_RF_POINTING_PLATFORM_RELATIVE'),
           RF_ID),
}
RAW_TEST = '''import subprocess
import os
from pathlib import Path
import tempfile
import unittest

from ams_mel import _native

NAMES = {names!r}


class ParallelRaw(unittest.TestCase):
    def test_header_constants(self):
        root = Path(__file__).resolve().parents[2]
        source = "#include <ams_mel/abi.h>\\n#include <stdio.h>\\nint main(void) {{\\n" + "".join(
            '    printf("%llu\\\\n", (unsigned long long)(' + name + '));\\n' for name in NAMES) + "    return 0;\\n}}\\n"
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "probe"
            subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Werror", "-I", str(root / "native/include"),
                            "-x", "c", "-", "-o", str(program)], input=source, text=True, check=True)
            values = [int(v) for v in subprocess.check_output([str(program)], text=True).split()]
        self.assertEqual(values, [getattr(_native, name) for name in NAMES])
'''


def raw(root, domain):
    text, names, coverage_id = RAW[domain]
    path = f'python/ams_mel/_native_{domain}.py'
    edit(root, path, '\n\n# Domain-owned ABI inventory', '\n\n' + text.rstrip('\n') + '\n\n# Domain-owned ABI inventory')
    test = f'python/tests/test_parallel_{domain}_raw.py'
    write(root, test, RAW_TEST.format(names=names))
    lane = f'python-{domain}-raw'
    record(root, lane, domain, f'Fixture {domain.upper()} raw ctypes constants mirrored from the C header.', [
        *(source(root, path, f'decl:{domain}.{name}', coverage_id) for name in names),
        source(root, test, 'ParallelRaw.test_header_constants', coverage_id)])


def ir_raw(root):
    raw(root, 'ir')


def rf_raw(root):
    raw(root, 'rf')


def rf_api(root):
    """New RF public export added only through ams_mel.rf."""
    write(root, 'python/ams_mel/_parallel_rf_fixture.py', RF_VALUE)
    export(root, 'python/ams_mel/rf.py', '_parallel_rf_fixture', 'StateAcceptance')
    write(root, 'python/tests/test_parallel_rf_api.py', RF_TEST)
    record(root, 'python-rf-api', 'rf', 'Fixture RF public export added only through ams_mel.rf.', [
        source(root, 'python/ams_mel/rf.py', 'export:StateAcceptance', RF_ID),
        source(root, 'python/ams_mel/_parallel_rf_fixture.py', 'StateAcceptance.describe', RF_ID),
        source(root, 'python/tests/test_parallel_rf_api.py', 'ParallelRfApi.test_state_acceptance', RF_ID)])


IMPLEMENT = {'python-ir-api': ir_api, 'python-rf-api': rf_api, 'python-ir-raw': ir_raw, 'python-rf-raw': rf_raw}
# Each lane's effect test; all lane tests present in a state must pass there.
EFFECT = {'python-ir-api': 'test_parallel_ir_api.py', 'python-rf-api': 'test_parallel_rf_api.py',
          'python-ir-raw': 'test_parallel_ir_raw.py', 'python-rf-raw': 'test_parallel_rf_raw.py'}
SUITES = ('test_parallel_*.py', 'test_abi*.py', 'test_public_modules.py', 'test_package_layout.py',
          'test_import_identity.py')


def check(root, base, dest, lanes, *, full_policy=False):
    """Mandatory coverage policy, delta, Python effects and API inventory."""
    dest.mkdir(parents=True)
    env = os.environ | {'MEL_BASE': base, 'AMS_MEL_NATIVE_LIB': NATIVE, 'AMS_MEL_TEST_PROVIDER_DIR': PROVIDERS,
                        'PYTHONPATH': str(root / 'python')}
    for name, command in (('policy', ('make', 'test-policy' if full_policy else 'check-mel-api-coverage')),
                          ('coverage', ('python3', 'scripts/check_mel_api_coverage.py', '--write')),
                          ('delta', ('python3', 'scripts/mel_delta.py'))):
        result = run(root, *command, env=env, check=False)
        log = dest / (name+'.log')
        log.write_text(result.stdout + result.stderr)
        require(result.returncode == 0, f'{" ".join(command)} failed ({result.returncode}): {log}')
    delta = json.loads((root / 'build/mel-delta.json').read_text())
    require(delta['stats']['denominator_changes'] == 0 and not delta['changes'], 'fixture changed coverage')
    require(sorted(delta['tasks']) == sorted('mel-parallel-002-fixture-'+l.removeprefix('python-') for l in lanes),
            'lost or unexpected task evidence')
    for suite in SUITES:
        result = run(root, 'python3', '-W', 'error', '-m', 'unittest', 'discover', '-s', 'python/tests', '-p', suite,
                     env=env, check=False)
        (dest / ('python-'+suite.replace('*', 'all')+'.log')).write_text(result.stderr)
        require(result.returncode == 0, 'Python regression failed: '+suite+'\n'+result.stderr[-2000:])
        if suite == 'test_parallel_*.py':
            ran = int(result.stderr.rsplit('Ran ', 1)[1].split()[0])
            require(ran == len(lanes) and ('NO TESTS RAN' not in result.stderr), 'missing lane effect test')
    api = dest / 'python-api'
    run(root, 'python3', 'docs/tools/python_api_reference.py', '--root', str(root), '--output', str(api), env=env)
    reports = {p.name: p.read_bytes() for p in (root / 'build/coverage').iterdir()}
    return reports, (api / 'python-reference.json').read_bytes(), delta


def lane_branches(folder, candidate):
    root = folder / 'lanes'
    git(ROOT, 'worktree', 'add', '--detach', str(root), candidate)
    branches = {}
    stamp = 'mel-parallel-002-qualification/'+folder.name
    for lane in LANES:
        git(root, 'switch', '-c', stamp+'/'+lane, candidate)
        IMPLEMENT[lane](root)
        git(root, 'add', '-A')
        git(root, 'commit', '-q', '-m', 'Qualification fixture: '+lane)
        branches[lane] = git(root, 'rev-parse', 'HEAD')
        files = git(root, 'diff', '--name-only', candidate, branches[lane]).splitlines()
        print(lane, branches[lane], files, flush=True)
    for lane, branch in branches.items():
        others = {f for o, b in branches.items() if o != lane for f in git(root, 'diff', '--name-only', candidate, b).splitlines()}
        mine = set(git(root, 'diff', '--name-only', candidate, branch).splitlines())
        shared = mine & others
        require(shared <= {'python/ams_mel/ir.py', 'python/ams_mel/rf.py', 'python/ams_mel/_native_ir.py',
                           'python/ams_mel/_native_rf.py'} and not any(
                    f in git(root, 'diff', '--name-only', candidate, b).splitlines()
                    for o, b in branches.items() if o != lane and o.split('-')[1] != lane.split('-')[1]
                    for f in shared), 'lanes share an unexpected file: '+', '.join(sorted(shared)))
        require('python/ams_mel/__init__.py' not in mine and 'python/ams_mel/_native.py' not in mine and
                'python/tests/test_abi.py' not in mine, 'lane edited a shared composition hotspot: '+lane)
    return root, branches



def independent(folder, candidate, lane, branch):
    root = folder / 'standalone' / lane
    git(ROOT, 'worktree', 'add', '--detach', str(root), branch)
    try:
        check(root, candidate, folder / 'independent' / lane, [lane], full_policy=True)
        return lane
    finally:
        git(ROOT, 'worktree', 'remove', '--force', str(root))


def replay(folder, candidate, branches, order):
    """One merge order in its own worktree: validate all four intermediate merges."""
    name = '-'.join(lane.removeprefix('python-') for lane in order)
    root = folder / 'orders' / name
    git(ROOT, 'worktree', 'add', '--detach', str(root), candidate)
    steps = []
    try:
        for step, lane in enumerate(order, 1):
            git(root, 'merge', '--no-ff', '--no-edit', '-q', branches[lane])
            require(not git(root, 'status', '--porcelain'), 'merge left a dirty tree')
            full_policy = step == len(LANES) and order == LANES
            reports, inventory, _ = check(root, candidate, folder / 'logs' / name / str(step), order[:step],
                                           full_policy=full_policy)
            for added in order[:step]:
                for path in git(root, 'diff', '--name-only', candidate, branches[added], '--',
                                'docs/coverage/changes').splitlines():
                    require(git(root, 'rev-parse', 'HEAD:'+path) == git(root, 'rev-parse', branches[added]+':'+path),
                            'rewritten task record: '+path)
            steps.append(dict(lane=lane, commit=git(root, 'rev-parse', 'HEAD'), tree=git(root, 'rev-parse', 'HEAD^{tree}'),
                              policy='test-policy' if full_policy else 'check-mel-api-coverage'))
        return name, steps, reports, inventory
    finally:
        git(ROOT, 'worktree', 'remove', '--force', str(root))


def matrix(folder, candidate, jobs):
    from concurrent.futures import ThreadPoolExecutor
    lanes_root, branches = lane_branches(folder, candidate)
    results, outputs = {}, {}
    with ThreadPoolExecutor(jobs) as pool:
        standalone = [pool.submit(independent, folder, candidate, lane, branch) for lane, branch in branches.items()]
        for name, steps, reports, inventory in pool.map(lambda o: replay(folder, candidate, branches, o),
                                                        permutations(LANES)):
            results[name] = steps
            outputs[name] = (reports, inventory)
            print(name, steps[-1]['tree'], flush=True)
        qualified = sorted(future.result() for future in standalone)
    require(len(results) == 24 and sum(len(s) for s in results.values()) == 96, 'incomplete merge matrix')
    trees = {steps[-1]['tree'] for steps in results.values()}
    require(len(trees) == 1, 'integration trees differ')
    reports = {name: json.dumps({k: v.decode() for k, v in sorted(out[0].items())}) for name, out in outputs.items()}
    require(len(set(reports.values())) == 1, 'coverage reports differ between merge orders')
    require(len({out[1] for out in outputs.values()}) == 1, 'Python API inventories differ between merge orders')
    any_output = next(iter(outputs.values()))
    inventory = json.loads(any_output[1])
    exported = [e['name'] for e in inventory['inventory']['exports']]
    require({'FlagMembership', 'StateAcceptance'} <= set(exported), 'lost public feature in API inventory')
    git(ROOT, 'worktree', 'remove', '--force', str(lanes_root))
    return dict(candidate=candidate, branches=branches, final_tree=trees.pop(), orders=results,
                independent_policy=dict.fromkeys(qualified, 'test-policy'),
                coverage_reports_sha256=__import__('hashlib').sha256(next(iter(reports.values())).encode()).hexdigest(),
                api_inventory_sha256=__import__('hashlib').sha256(any_output[1]).hexdigest())


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=lambda p: Path(p).resolve(), help='fresh output directory')
    parser.add_argument('--candidate', default='HEAD')
    parser.add_argument('--jobs', type=int, default=6)
    args = parser.parse_args()
    args.output.mkdir()
    candidate = git(ROOT, 'rev-parse', args.candidate+'^{commit}')
    manifest = matrix(args.output, candidate, args.jobs)
    (args.output / 'qualification.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n')
    print('qualified', manifest['final_tree'])
