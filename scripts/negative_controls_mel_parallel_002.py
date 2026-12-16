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
    text = target.read_text()
    require(text.count(before) >= 1, 'control anchor missing: '+path+': '+before[:60])
    target.write_text(text.replace(before, after, 1))
