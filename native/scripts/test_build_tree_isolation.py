"""Exercise the actual wrappers with tiny CTest trees and simulated build tools."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parent
WRAPPERS = ('build-tree.sh', 'configure-build.sh', 'build.sh', 'test.sh',
            'test-build-tree-isolation.sh')


def simulate_tool():
    tool = Path(sys.argv[0]).name
    args = sys.argv[1:]
    root = Path(os.environ['FIXTURE_ROOT'])
    fault = os.environ['FIXTURE_FAULT']
    facade = 'lib/libams_mel_c.so.0.1.0'

    def event(action, tree):
        with (root / 'events').open('a') as trace:
            trace.write(f'{action} {tree.name}\n')

    if tool == 'cmake' and '-B' in args:
        tree = Path(args[args.index('-B') + 1])
        event('configure', tree)
        if fault == 'configure-error':
            return 3
        enabled = 'ON' if '-DAMS_MEL_BUILD_TESTS=ON' in args else 'OFF'
        if fault == f'wrong-{tree.name}':
            enabled = 'OFF' if enabled == 'ON' else 'ON'
        tree.mkdir(exist_ok=True)
        (tree / 'CMakeCache.txt').write_text(
            f'AMS_MEL_BUILD_TESTS:BOOL={enabled}\n'
            'AMS_MEL_SANITIZED_BUILD_ENVIRONMENT:BOOL=ON\n'
            f'CMAKE_C_COMPILER:FILEPATH={shutil.which("cc")}\n'
            f'CMAKE_CXX_COMPILER:FILEPATH={shutil.which("c++")}\n')
    elif tool == 'cmake':
        tree = Path(args[args.index('--build') + 1])
        event('build', tree)
        if fault == 'build-error':
            return 4
        (tree / 'lib').mkdir(exist_ok=True)
        (tree / facade).write_text(tree.name)
        if tree.name == 'build-tests':
            (tree / 'test_ir_navigation').touch()
            (tree / 'CTestTestfile.cmake').write_text(
                'add_test(navigation true)\nadd_test(contract true)\n')
            if fault == 'rewrite-production' and (root / 'build' / facade).exists():
                (root / 'build' / facade).write_text('rewritten')
                with (root / 'build/CMakeCache.txt').open('a') as cache:
                    cache.write('# rewritten\n')
        elif tree.name == 'build':
            test_tree = root / 'build-tests'
            if fault == 'rewrite-tests':
                for path in (facade, 'CMakeCache.txt', 'test_ir_navigation'):
                    with (test_tree / path).open('a') as artifact:
                        artifact.write('\n# rewritten\n')
            if fault == 'remove-test':
                (test_tree / 'CTestTestfile.cmake').write_text('add_test(navigation true)\n')
        else:
            command = 'false' if fault == 'shutdown-failed' else 'true'
            (tree / 'CTestTestfile.cmake').write_text(
                f'add_test(production_shutdown_poll {command})\n'
                'add_test(production_shutdown_ready true)\n')
    elif tool == 'nm':
        tree = Path(args[-1]).parents[1]
        if fault == 'nm-error' and tree.name == 'build':
            return 5
        if fault == 'nm-empty' and tree.name == 'build':
            return 0
        if ((tree.name == 'build-tests' and fault != 'missing-failpoint') or
                (tree.name == 'build' and fault == 'production-failpoint')):
            print('ams_mel_test_completion_boundary@@AMS_MEL_0.1 T 123 4')
        else:
            print('ams_mel_abi_version@@AMS_MEL_0.1 T 123 4')
    elif tool == 'ctest':
        tree = Path(args[args.index('--test-dir') + 1])
        if '-N' in args:
            event('list', tree)
            if fault == 'inventory-error':
                return 6
        else:
            event('run', tree)
            if tree.name == 'build-tests':
                if fault == 'no-execution':
                    return 0
                if fault in ('skipped', 'disabled', 'failed'):
                    definition = {'skipped': 'add_test(contract false)\n'
                                             'set_tests_properties(contract PROPERTIES SKIP_RETURN_CODE 1)',
                                  'disabled': 'add_test(contract true)\n'
                                              'set_tests_properties(contract PROPERTIES DISABLED TRUE)',
                                  'failed': 'add_test(contract false)'}[fault]
                    (tree / 'CTestTestfile.cmake').write_text(f'add_test(navigation true)\n{definition}\n')
        os.execv(os.environ['REAL_CTEST'], [tool, *args])
    return 0


class Isolation(unittest.TestCase):
    def invoke(self, script='test-build-tree-isolation.sh', args=(), fault='', alias=''):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = root / 'scripts'
            scripts.mkdir()
            for wrapper in WRAPPERS:
                shutil.copyfile(SCRIPTS / wrapper, scripts / wrapper)
            if alias == 'same-path':
                selector = scripts / 'build-tree.sh'
                selector.write_text(selector.read_text().replace('$root/build-tests', '$root/build'))
            elif alias == 'symlink':
                (root / 'build').mkdir()
                (root / 'build-tests').symlink_to('build', target_is_directory=True)

            tools = root / 'tools'
            tools.mkdir()
            # Use real CTest for discovery, pass, skip, disable and fail reports.
            # Only the compiler and ELF tooling are simulated.
            for tool in ('cmake', 'ctest', 'nm'):
                path = tools / tool
                path.write_text(f'#!/bin/sh\nexec {json.dumps(sys.executable)} '
                                f'{json.dumps(__file__)} --simulate {tool} "$@"\n')
                path.chmod(0o755)
            real_ctest = shutil.which('ctest')
            self.assertIsNotNone(real_ctest)
            env = dict(os.environ, PATH=f'{tools}:{os.environ["PATH"]}', TMPDIR=temp,
                       FIXTURE_ROOT=temp, FIXTURE_FAULT=fault, REAL_CTEST=real_ctest)
            run = subprocess.run(['sh', scripts / script, *args], env=env, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
            trace = root / 'events'
            return run, trace.read_text().splitlines() if trace.exists() else []

    def test_isolation_order_and_exact_execution_count(self):
        run, events = self.invoke()
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn('ok   native suite 2/2', run.stdout)
        self.assertIn('ok   production shutdown regression', run.stdout)
        self.assertEqual(events, [
            'configure build-tests', 'build build-tests', 'list build-tests',
            'configure build', 'build build', 'run build-tests',
            'configure build', 'build build', 'configure build-tests', 'build build-tests',
            'configure shutdown', 'build shutdown', 'list shutdown', 'run shutdown',
        ])

    def test_reject_shared_directory_before_building(self):
        for alias in ('same-path', 'symlink'):
            with self.subTest(alias=alias):
                run, events = self.invoke(alias=alias)
                self.assertNotEqual(run.returncode, 0, run.stdout)
                self.assertIn('resolve to the same directory', run.stdout)
                self.assertEqual(events, [])

    def test_reject_invalid_isolation_evidence(self):
        for fault, messages in {
            'wrong-build-tests': ('test tree AMS_MEL_BUILD_TESTS=OFF (expected ON)',),
            'wrong-build': ('production tree AMS_MEL_BUILD_TESTS=ON (expected OFF)',),
            'rewrite-tests': ('test facade was rewritten', 'test CMakeCache.txt was rewritten',
                              'test Navigation contract executable was rewritten'),
            'rewrite-production': ('production facade was rewritten', 'production CMakeCache.txt was rewritten'),
            'missing-failpoint': ('completion failpoint is absent in build-tests/',),
            'production-failpoint': ('completion failpoint is present in build/',),
            'nm-error': ('cannot inspect dynamic symbols',),
            'nm-empty': ('cannot inspect dynamic symbols',),
            'inventory-error': ('cannot discover a nonempty native test inventory',),
            'remove-test': ('did not pass the complete inventory',),
            'no-execution': ('did not pass the complete inventory',),
            'skipped': ('***Skipped', 'did not pass the complete inventory'),
            'disabled': ('(Disabled)', 'did not pass the complete inventory'),
            'failed': ('did not pass the complete inventory',),
            'shutdown-failed': ('production_shutdown_poll', 'FAIL production shutdown regression'),
        }.items():
            with self.subTest(fault=fault):
                run, _ = self.invoke(fault=fault)
                self.assertNotEqual(run.returncode, 0, run.stdout)
                for message in messages:
                    self.assertIn(message, run.stdout)

    def test_default_wrapper_runs_every_test_but_build_only_does_not(self):
        steps = ['configure build-tests', 'build build-tests']
        run, events = self.invoke('test.sh')
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn('100% tests passed, 0 tests failed out of 2', run.stdout)
        self.assertEqual(events, steps + ['run build-tests'])
        run, events = self.invoke('test.sh', ('--build-only',))
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertEqual(events, steps)

    def test_wrapper_rejects_invalid_arguments_and_propagates_failure(self):
        for args in (('',), ('--bogus',), ('--build-only', '--build-only')):
            with self.subTest(args=args):
                run, events = self.invoke('test.sh', args)
                self.assertEqual(run.returncode, 2, run.stdout)
                self.assertEqual(events, [])
        for fault, code in (('configure-error', 3), ('build-error', 4), ('failed', 8)):
            with self.subTest(fault=fault):
                run, events = self.invoke('test.sh', fault=fault)
                self.assertEqual(run.returncode, code, run.stdout)
                self.assertEqual('run build-tests' in events, fault == 'failed')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--simulate']:
        sys.argv = sys.argv[2:]
        sys.exit(simulate_tool())
    unittest.main()
