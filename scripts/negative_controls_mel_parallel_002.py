"""Runtime/end-to-end negative controls for MEL-PARALLEL-002 in one disposable worktree.

Each control mutates the worktree, runs the specific gate that must reject it,
asserts the expected failure text, then restores the exact tree (verified by
``git status``) before the next control. The positive control runs last on the
restored tree. In-memory source controls live in scripts/test_mel_python_declarations.py.
"""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import shutil
import subprocess

from mel_inventory import ROOT, require

NATIVE = os.environ.get('AMS_MEL_NATIVE_LIB', str(ROOT / 'native/build-tests/lib/libams_mel_c.so.0'))
PROVIDERS = os.environ.get('AMS_MEL_TEST_PROVIDER_DIR', str(ROOT / 'native/build-tests/test-providers'))
DOCS_OUT = '/tmp/mel-parallel-002-negative-docs'
PYTEST = ('python3', '-W', 'error', '-m', 'unittest', 'discover', '-s', 'python/tests', '-p')
COVERAGE = ('python3', 'scripts/check_mel_api_coverage.py')
DOCS = ('python3', 'docs/tools/python_api_reference.py', '--root', '.', '--output', DOCS_OUT)
IR, RF, COMMON = ('python/ams_mel/_native_ir.py', 'python/ams_mel/_native_rf.py', 'python/ams_mel/_native_common.py')
TAIL = '\n# Domain-owned ABI inventory'


def run(root, *args):
    env = os.environ | {'PYTHONPATH': str(root / 'python'), 'AMS_MEL_NATIVE_LIB': NATIVE,
                        'AMS_MEL_TEST_PROVIDER_DIR': PROVIDERS}
    return subprocess.run(args, cwd=root, env=env, text=True, capture_output=True)


def edit(root, path, before, after):
    target = root / path
    if before is None:
        target.unlink()  # restored by git checkout
        return
    text = target.read_text()
    require(text.count(before) >= 1, 'control anchor missing: '+path+': '+before[:60])
    target.write_text(text.replace(before, after, 1))


CONTROLS = [
    ('conflicting public export', [('python/ams_mel/rf.py', 'from ._rf_admin import (\n',
                                    'from ._session import (\n    Session,\n)\n\nfrom ._rf_admin import (\n'),
                                   ('python/ams_mel/rf.py', '"RFAdmin",\n', '"RFAdmin",\n    "Session",\n')],
     PYTEST + ('test_public_modules.py',), "conflicting public export 'Session'"),
    ('removed public export', [('python/ams_mel/common.py', '    UciId,\n', ''),
                               ('python/ams_mel/common.py', '    "UciId",\n', '')],
     PYTEST + ('test_public_modules.py',), 'removed original public exports: UciId'),
    ('contradictory ctypes function', [(RF, TAIL, '\nams_mel_ir_buffer_close = _LIBRARY.ams_mel_ir_buffer_close\n'+TAIL)],
     PYTEST + ('test_abi.py',), 'FAIL: test_partitions_are_disjoint_and_identical_to_the_facade'),
    ('incorrect argtypes', [(IR, 'ams_mel_ir_buffer_close.argtypes = [ctypes.POINTER(IrBufferHandle), *_CHANNEL_DIAGNOSTIC]',
                             'ams_mel_ir_buffer_close.argtypes = [IrBufferHandle, *_CHANNEL_DIAGNOSTIC]')],
     PYTEST + ('test_buffer_abi.py',), 'FAIL: test_shapes'),
    ('incorrect restype', [(RF, 'ams_mel_rf_admin_close.restype = ctypes.c_int32',
                            'ams_mel_rf_admin_close.restype = ctypes.c_uint32')],
     PYTEST + ('test_abi_rf.py',), 'FAIL:'),
    ('changed structure layout', [(IR, '_fields_ = [("continuous_scan", ctypes.c_uint32)',
                                   '_fields_ = [("continuous_scan", ctypes.c_uint64)')],
     PYTEST + ('test_abi_ir.py',), 'FAIL: test_ctypes_declarations_match_compiled_ir_header'),
    ('layout-neutral field type change without evidence',
     [(IR, '("queue_capacity", ctypes.c_size_t),', '("queue_capacity", ctypes.c_uint32),')],
     COVERAGE, 'ir.IrStreamConfigV1'),
    ('changed packing/alignment', [(COMMON, 'class ProviderVersionV1(ctypes.Structure):\n',
                                    'class ProviderVersionV1(ctypes.Structure):\n    _pack_ = 4\n')],
     PYTEST + ('test_abi_common.py',), 'FAIL: test_ctypes_declarations_match_compiled_common_header'),
    ('missing declaration', [(RF, '    "ams_mel_rf_admin_open",\n', '')],
     PYTEST + ('test_abi_rf.py',), 'FAIL: test_partition_binds_exactly_its_domain_exports'),
    ('changed transitive constant without evidence', [(IR, 'AMS_MEL_IR_TIGHT_U16 = 2\n', 'AMS_MEL_IR_TIGHT_U16 = 3\n')],
     COVERAGE, 'ir.AMS_MEL_IR_TIGHT_U16'),
    ('changed alias without evidence', [(IR, 'IrBufferHandle = ctypes.c_void_p', 'IrBufferHandle = ctypes.c_size_t')],
     COVERAGE, 'ir.IrBufferHandle'),
    ('changed shared Common contract without renewed evidence',
     [(COMMON, 'CharPointer = ctypes.POINTER(ctypes.c_char)', 'CharPointer = ctypes.POINTER(ctypes.c_byte)')],
     COVERAGE, 'common.CharPointer'),
    ('stale reviewed declaration (closure)', [(COMMON, '_LIBRARY = ctypes.CDLL(str(_library_path()))',
                                               '_LIBRARY = ctypes.CDLL(str(_library_path()), use_errno=True)')],
     COVERAGE, 'common._LIBRARY'),
    ('unresolved dependency', [(RF, 'RfAdminHandle = ctypes.c_void_p\n', '')], COVERAGE, 'unresolved dependency'),
    ('unsupported dynamic syntax', [(RF, 'RfAdminHandle = ctypes.c_void_p', 'RfAdminHandle = getattr(ctypes, "c_void_p")')],
     COVERAGE, 'dynamic attribute lookup'),
    ('ambiguous declaration ownership', [(RF, TAIL, '\nIrBufferHandle = ctypes.c_void_p\n'+TAIL)],
     COVERAGE, 'ambiguous declaration ownership'),
    ('unsupported dynamic export', [('python/ams_mel/rf.py', '\n__all__ = [', '\n__all__ = list(RFAdmin.__dict__)\n__all__ = [')],
     DOCS, 'ReferenceError'),
    ('forged historical migration', [('docs/coverage/history/mel-parallel-002-python.json', '"baseline"', '"forged"')],
     COVERAGE, 'immutable Python evidence migration changed'),
    ('rewritten historical task record', [('docs/coverage/changes/python/ir/py-mel-044-buffer-foundation.json',
                                           '"qualification": "', '"qualification": "Rewritten. ')],
     COVERAGE, 'rewritten Python migration task'),
    ('dropped coverage decision', [('docs/coverage/changes/python/ir/py-mel-043-scheduling-disable.json', None, None)],
     COVERAGE, 'missing or rewritten Python migration task: py-mel-043-scheduling-disable'),
]



def main(root):
    results = []
    require(not run(root, 'git', 'status', '--porcelain').stdout, 'negative controls need a clean worktree')
    for name, edits, command, expected in CONTROLS:
        for path, before, after in edits:
            edit(root, path, before, after)
        result = run(root, *command)
        output = result.stdout + result.stderr
        ok = result.returncode != 0 and expected in output
        subprocess.run(['git', 'checkout', '--', '.'], cwd=root, check=True)
        shutil.rmtree(DOCS_OUT, ignore_errors=True)
        require(not run(root, 'git', 'status', '--porcelain').stdout, 'control not restored: '+name)
        results.append(dict(control=name, rejected=ok, returncode=result.returncode,
                            evidence=next((l.strip() for l in output.splitlines() if expected in l), output[-300:])))
        print(('REJECTED     ' if ok else 'NOT REJECTED ')+name, flush=True)
    positive = run(root, *COVERAGE)
    tests = run(root, *PYTEST, 'test_abi*.py')
    results.append(dict(control='positive control (restored tree)', rejected=False,
                        returncode=positive.returncode or tests.returncode))
    print('positive control rc', positive.returncode, tests.returncode, flush=True)
    return results


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=lambda p: Path(p).resolve())
    parser.add_argument('--candidate', default='HEAD')
    args = parser.parse_args()
    root = args.output / 'worktree'
    args.output.mkdir()
    subprocess.run(['git', 'worktree', 'add', '--detach', str(root), args.candidate], cwd=ROOT, check=True)
    try:
        results = main(root)
    finally:
        subprocess.run(['git', 'worktree', 'remove', '--force', str(root)], cwd=ROOT, check=True)
    (args.output / 'negative-controls.json').write_text(json.dumps(results, indent=2)+'\n')
    require(results[-1]['returncode'] == 0, 'positive control failed')
    require(all(r['rejected'] for r in results[:-1]), 'a negative control was not rejected')
    print('positive control passed;', len(results)-1, 'negative controls rejected')

