"""Replay #327/#332 and qualify four real consumers in disposable Git worktrees.

Run from a committed MEL-PARALLEL-001 candidate with the original objects
available. Does not edit the candidate, original feature branches, or remotes.
"""
from argparse import ArgumentParser
from collections import defaultdict
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess

from freeze_mel_rust_abi import ACQUISITION, PROFILE, RF
from mel_abi_migration import checkpoint, dispatch_roots
from mel_inventory import ROOT, require
from mel_rust_abi import Inventory, PATH, PREFIX
from mel_scopes import fragments

TRACK = '76275c7bb389a93893836dc9fdedc5ca8d02c312'
FLOAT = 'b2fc6647a94bc5a2edc3497bb45c40b03a98a4f8'
TRACK_TASK = 'docs/coverage/changes/rust/ir/rust-ir-045.json'
FLOAT_TASK = 'docs/coverage/changes/ada/ir/irmel-ada-049.json'
RF_TASK = 'docs/coverage/changes/ada/rf/mel-parallel-001-fixture-rf.json'
PY_TASK = 'docs/coverage/changes/python/ir/mel-parallel-001-fixture-python.json'
NOTE = 'docs/mel-parallel-001-abi-declaration-evidence.md'


def run(root, *args, env=None):
    return subprocess.check_output(args, cwd=root, env=env, text=True).strip()


def git(root, *args):
    return run(root, 'git', '-c', 'commit.gpgsign=false', '-c', 'advice.detachedHead=false', *args)


def edit(root, path, before, after):
    source = root / path
    text = source.read_text()
    require(text.count(before) == 1, 'fixture anchor changed: '+path)
    source.write_text(text.replace(before, after))


def save(root, path, task):
    (root / path).write_text(json.dumps(task, indent=2)+'\n')


def source_checks(root, task, requested, replaced=None):
    index = Inventory((root / PATH).read_text())
    for name, ids in sorted(requested.items()):
        task['sources'].append(dict(path=PATH, unit=PREFIX+name, affected=sorted(ids),
                                    predecessors=(replaced or {}).get(name, ['baseline']),
                                    **checkpoint(index, name)))


def track_evidence(root):
    original = json.loads((root / TRACK_TASK).read_text())
    migrated = dict(original, task='mel-parallel-001-fixture-track', evidence=NOTE,
                    sources=[s for s in original['sources'] if s['path'] != PATH])
    requested = defaultdict(set)
    for item in original['changes']:
        for row in (item['proposed'], item['proposed'].get('owner', {})):
            if 'abi' in row:
                requested[row['abi']].add(item['id'])
    rust_paths = {s['path'] for s in migrated['sources'] if s['path'].startswith('rust/')}
    index = Inventory((root / PATH).read_text())
    for path in sorted(rust_paths):
        docs = fragments(path, (root / path).read_text())
        for source in migrated['sources']:
            if source['path'] == path:
                for name in dispatch_roots(docs[source['unit']], index):
                    requested[name].update(source['affected'])
    source_checks(root, migrated, requested)
    (root / TRACK_TASK).unlink()
    save(root, 'docs/coverage/changes/rust/ir/'+migrated['task']+'.json', migrated)


def rust(root):
    git(root, 'cherry-pick', 'a3b8ae982cb33900fbbc9b33eada03ed72a55be7', TRACK)
    track_evidence(root)


def ada_ir(root):
    first = git(root, 'merge-base', FLOAT, RF)
    patch = run(root, 'git', 'diff', '--binary', first, FLOAT)+'\n'
    subprocess.run(['git', 'apply', '--3way', '-'], input=patch, text=True, cwd=root, check=True)
    task = json.loads((root / FLOAT_TASK).read_text())
    task['sources'] = [s for s in task['sources'] if s['path'] != PATH]
    source_checks(root, task, {'AMS_MEL_IR_TIGHT_F32': [PROFILE], **{n: [PROFILE] for n in ACQUISITION}},
                  {n: ['rfmel-ada-001-provider-version'] for n in ACQUISITION})
    # The original PR predates the merged RF changes in these other whole-file
    # units. Reconcile the exact current-main inputs here, before branching the
    # independent matrix. No other matrix lane touches these units.
    from mel_scopes import units
    shared = {'ada/src/ams-mel_c_api.ads', 'native/include/ams_mel/abi.h', 'python/ams_mel/_native.py'}
    for entry in task['sources']:
        path = entry['path']
        if path in shared:
            entry['sha256'] = units(path, (root / path).read_text())[entry['unit']]
            entry['predecessors'] = ['rfmel-ada-001-provider-version']
    save(root, FLOAT_TASK, task)
    run(root, 'make', 'format-ada')
    run(root, 'make', 'check-ada-format')


def review_source(root, path, unit, affected):
    from mel_scopes import units
    return dict(path=path, unit=unit, affected=[affected], predecessors=['baseline'],
                sha256=units(path, (root / path).read_text())[unit])


def ada_rf(root):
    # New child API over the existing owning, checked provider-version path.
    stem = 'ada/src/ams-mel-rf-version_numbers'
    (root / (stem+'.ads')).write_text('''package AMS.MEL.RF.Version_Numbers is
   function Query_Library_Version (Object : Data_MEL) return AMS.MEL.Provider_Version_Number;
   --  Query the RF DataMEL provider and return its exact library version number.
   --  @param Object Open DataMEL; serialize against closure.
   --  @return Provider library version, not the bridge ABI version.
   --  @exception Provider_Error Query_Provider_Version fails.
end AMS.MEL.RF.Version_Numbers;
''')
    (root / (stem+'.adb')).write_text('''package body AMS.MEL.RF.Version_Numbers is
   function Query_Library_Version (Object : Data_MEL) return AMS.MEL.Provider_Version_Number is
   begin
      return AMS.MEL.Library_Version (Query_Provider_Version (Object));
   end Query_Library_Version;
end AMS.MEL.RF.Version_Numbers;
''')
    test = 'ada/tests/src/ams_mel_parallel_rf.adb'
    (root / test).write_text('''with Ada.Command_Line;
with AMS.MEL.RF.Version_Numbers;

procedure AMS_MEL_Parallel_RF is
   package RF renames AMS.MEL.RF;
   use type AMS.MEL.Provider_Version_Number;
   Object : RF.Data_MEL := RF.Open (Ada.Command_Line.Argument (1), "version-long");
begin
   if RF.Version_Numbers.Query_Library_Version (Object)
     /= AMS.MEL.Library_Version (RF.Query_Provider_Version (Object))
   then
      raise Program_Error with "incorrect copied RF version";
   end if;
   RF.Close (Object);
end AMS_MEL_Parallel_RF;
''')
    run(root, 'make', 'format-ada')
    run(root, 'make', 'check-ada-format')
    key = 'DataMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const'
    task = dict(task=Path(RF_TASK).stem, reason='Fixture RF child API over the checked provider version query.',
                qualification='Mock RF DataMEL version copy and explicit owner close.', evidence=NOTE, changes=[],
                sources=[review_source(root, stem+'.ads', 'file', key), review_source(root, stem+'.adb',
                         'ams.mel.rf.version_numbers.query_library_version', key),
                         review_source(root, test, 'ams_mel_parallel_rf', key)])
    source_checks(root, task, {'ams_mel_rf_data_get_provider_version': [key]})
    save(root, RF_TASK, task)


def python_ir(root):
    path = 'python/ams_mel/_buffer.py'
    edit(root, path, '    def read_storage(', '''    def has_flag(self, flag: BufferFlag) -> bool:
        """Return whether the provider's copied flag list contains ``flag``."""
        if not isinstance(flag, BufferFlag):
            raise TypeError("flag must be a BufferFlag")
        return flag in self.flags()

    def read_storage(''')
    test = 'python/tests/test_parallel_python_ir.py'
    (root / test).write_text('''from pathlib import Path
import os
import unittest

import ams_mel as mel


class ParallelPythonIR(unittest.TestCase):
    def test_has_flag(self):
        providers = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"])
        with mel.Session.open(providers / "libmock_ir_provider.so", "foundation-normal", "") as session:
            with session.open_host_buffer(16) as buffer:
                buffer.set_flags((mel.BufferFlag.GPU,))
                self.assertTrue(buffer.has_flag(mel.BufferFlag.GPU))
                self.assertFalse(buffer.has_flag(mel.BufferFlag.RDMA))
                with self.assertRaises(TypeError):
                    buffer.has_flag(1)
''')
    edit(root, 'docs/tests/test_python_api_reference.py',
         '"info", "flags", "set_flags", "add_flag", "read_storage", "write_storage", "close",',
         '"info", "flags", "set_flags", "add_flag", "has_flag", "read_storage", "write_storage", "close",')
    edit(root, 'python/tests/test_ir_buffer.py',
         '{"add_flag", "close", "flags", "info", "is_open", "read_storage",',
         '{"add_flag", "close", "flags", "has_flag", "info", "is_open", "read_storage",')
    coverage_id = 'ir:operation:ams::iface::irmel::Buffer::getFlags(std::vector<BufferFlag>&) const'
    task = dict(task=Path(PY_TASK).stem, reason='Fixture Python owned-buffer flag projection through the checked getter.',
                qualification='Mock host Buffer set/read round trip and invalid flag rejection.', evidence=NOTE, changes=[],
                sources=[review_source(root, path, 'HostBuffer.has_flag', coverage_id),
                         review_source(root, test, 'ParallelPythonIR.test_has_flag', coverage_id)])
    canonical = review_source(root, 'python/tests/test_ir_buffer.py',
                              'PublicSurfaceTests.test_canonical_identity_and_pickle', coverage_id)
    prior = json.loads((root / 'docs/coverage/changes/python/ir/py-mel-044-buffer-foundation.json').read_text())
    old, = [s for s in prior['sources'] if (s['path'], s['unit']) == (canonical['path'], canonical['unit'])]
    canonical.update(predecessors=[prior['task']], affected=old['affected'])
    task['sources'].append(canonical)
    source_checks(root, task, {'ams_mel_ir_buffer_get_flags': [coverage_id]})
    save(root, PY_TASK, task)


def check(root, base, dest):
    dest.mkdir()
    commands = [('coverage', ('python3', 'scripts/check_mel_api_coverage.py', '--write')),
                ('delta', ('python3', 'scripts/mel_delta.py')),
                ('legacy', ('python3', 'scripts/check_ir_api_coverage.py'))]
    for name, command in commands:
        (dest / (name+'.log')).write_text(run(root, *command, env=os.environ | {'MEL_BASE': base})+'\n')
    delta = json.loads((root / 'build/mel-delta.json').read_text())
    require(delta['stats']['denominator_changes'] == 0, 'matrix changed a denominator')
    outputs = root / 'build/coverage'
    return {path.name: path.read_bytes() for path in outputs.iterdir()}, delta


def matrix(folder, candidate):
    root = folder / 'matrix'
    git(ROOT, 'worktree', 'add', '--detach', str(root), candidate)
    lanes = {'ada-rf': ada_rf, 'ada-ir': ada_ir, 'rust-ir': rust, 'python-ir': python_ir}
    branches = {}
    stamp = folder.name.lower().replace('.', '-')
    for lane, implement in lanes.items():
        branch = stamp+'/'+lane
        git(root, 'switch', '-c', branch, candidate)
        implement(root)
        git(root, 'add', '-A')
        git(root, 'commit', '-m', 'Qualification fixture: '+lane)
        branches[lane] = git(root, 'rev-parse', 'HEAD')
        check(root, candidate, folder / lane)
    added = {name: branch for branch in branches.values() for name in
             git(root, 'diff', '--name-only', candidate, branch, '--', 'docs/coverage/changes').splitlines()}
    require(len(added) == 4, 'the matrix needs four independent task records')
    expected = None
    results = {}
    for order in permutations(lanes):
        git(root, 'switch', '--detach', candidate)
        for lane in order:
            git(root, 'merge', '--no-ff', '--no-edit', branches[lane])
        name = '-'.join(order)
        outputs, delta = check(root, candidate, folder / name)
        require(len(delta['tasks']) == 4, 'lost task evidence in '+name)
        for path, branch in added.items():
            require(git(root, 'rev-parse', 'HEAD:'+path) == git(root, 'rev-parse', branch+':'+path),
                    'rewritten branch task in '+name+': '+path)
        if expected is None:
            expected = outputs
        require(outputs == expected, 'non-identical coverage output in '+name)
        results[name] = dict(commit=git(root, 'rev-parse', 'HEAD'), tree=git(root, 'rev-parse', 'HEAD^{tree}'))
        print(name, results[name], flush=True)
    require(len({result['tree'] for result in results.values()}) == 1, 'integration trees differ')
    return dict(branches=branches, orders=results)


def replay(folder, candidate):
    root = folder / 'replay'
    git(ROOT, 'worktree', 'add', '--detach', str(root), RF)
    git(root, 'merge', '--no-ff', '--no-edit', TRACK)
    original = git(root, 'rev-parse', 'HEAD')
    before = subprocess.run(['python3', 'scripts/check_mel_api_coverage.py'], cwd=root,
                            capture_output=True, text=True, check=False)
    require(before.returncode and "contradictory evidence for ('rust/ams-mel-sys/src/lib.rs', 'file')"
            in before.stderr, 'original #327/#332 rejection not reproduced')
    (folder / 'original-replay.log').write_text(before.stderr)

    # Install validation code and pinned crosswalk only; leave feature bytes
    # identical. Port the *open* proposal as a separate disposable record.
    git(root, 'restore', '--source='+candidate, '--', 'scripts',
        'docs/coverage/history/mel-parallel-001-rust-sys.json', NOTE)
    track_evidence(root)
    git(root, 'add', '-A')
    git(root, 'commit', '-m', 'Replay original #327/#332 features with declaration evidence')
    require(not git(root, 'diff', '--name-only', original, '--', 'ada', 'native', 'rust', 'python'),
            'replay changed the original production inputs')
    _, delta = check(root, RF, folder / 'replay-qualified')
    require(delta['groups']['rust/ir/inherited']['complete'] == [45, 49], 'Track qualification lost')
    return dict(original=original, original_tree=git(root, 'rev-parse', original+'^{tree}'),
                adapted=git(root, 'rev-parse', 'HEAD'), adapted_tree=git(root, 'rev-parse', 'HEAD^{tree}'))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=lambda p: Path(p).resolve(), help='fresh output directory')
    parser.add_argument('--candidate', default='HEAD')
    args = parser.parse_args()
    args.output.mkdir()
    candidate = git(ROOT, 'rev-parse', args.candidate+'^{commit}')
    manifest = dict(replay=replay(args.output, candidate), **matrix(args.output, candidate))
    save(args.output, 'qualification.json', manifest)
