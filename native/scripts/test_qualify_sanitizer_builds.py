"""Exercise the real QA-011 shell runner without building or running the matrix."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parent
MARKER = 'NATIVE-QA-011-QUALIFICATION-COMPLETE rc='
FAKE_TOOL = r'''#!/usr/bin/env bash
set -eu
case ${0##*/}:$1 in
    *:--version) echo 'test double';;
    *:-print-file-name=*) echo /bin/true;;
    *:-print-resource-dir) dirname "$0";;
    readelf:*) echo 'Build ID: test';;
    setarch:*) shift 2; exec "$@";;
    cmake:-S) mkdir -p "$4";;
    cmake:--build)
        mkdir -p "$2/lib" "$2/test-providers"
        touch "$2/lib/libams_mel_c.so.0" "$2/test-providers/mock.so"
        cp /bin/true "$2/fixture";;
    ninja:*) echo 'fixture: C_EXECUTABLE_LINKER';;
    ctest:*) exec python3 -I "$(dirname "$0")/ctest_fixture.py" "$@";;
    *) exit 90;;
esac
'''

CTEST_FIXTURE = r'''
import json
import os
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

args = sys.argv[1:]
names = ('ir_stream_contract', 'ir_image_control_contract', 'rf-job-request')
if '--show-only=json-v1' in args:
    print(json.dumps({'tests': [{'name': name} for name in names]}))
    sys.exit(0)

path = Path(args[args.index('--output-junit') + 1])
mode = os.environ['QA_FIXTURE'] if path.name == 'gcc-tsan-historical.xml' else 'pass'
selected = [name for name in names if re.search(args[args.index('-R') + 1], name)]
assert selected
if mode == 'missing':
    sys.exit(8)
if mode == 'malformed':
    path.write_text('<testsuite><testcase')
    sys.exit(8)

suite = ET.Element('testsuite', tests=str(len(selected)), failures='0', skipped='0', disabled='0')
for name in selected:
    case = ET.SubElement(suite, 'testcase', name=name, status='run')
    ET.SubElement(case, 'system-out')
if mode != 'pass':
    assert len(suite) == 2
    case = suite[0]
    case.set('status', 'fail')
    ET.SubElement(case, 'failure', message='Failed')
    case.find('system-out').text = 'WARNING: ThreadSanitizer: thread leak'
    suite.set('failures', '1')
    if mode == 'incomplete':
        suite.remove(suite[1])
    if mode == 'skipped':
        suite[1].set('status', 'notrun')
        ET.SubElement(suite[1], 'skipped')
        suite.set('skipped', '1')
    if mode == 'notrun':
        suite[1].set('status', 'disabled')
    if mode == 'invalid-count':
        suite.set('failures', '0')
    if mode == 'duplicate':
        suite[1].set('name', case.get('name'))
    if mode == 'unexpected-test':
        suite[1].set('name', 'wrong-test')
    if mode == 'missing-failure':
        case.remove(case.find('failure'))
    if mode == 'timeout':
        case.find('failure').set('message', 'Timeout')
    if mode == 'tsan-startup':
        case.find('system-out').text = 'FATAL: ThreadSanitizer: unexpected memory mapping'
    if mode == 'passing-diagnostic':
        suite[1].find('system-out').text = 'WARNING: ThreadSanitizer: data race'
    if mode == 'not-tsan':
        case.find('system-out').text = 'error while loading shared libraries'
    if mode == 'exit-without-failure':
        case.set('status', 'run')
        case.remove(case.find('failure'))
        case.find('system-out').text = ''
        suite.set('failures', '0')
ET.ElementTree(suite).write(path, encoding='utf-8', xml_declaration=True)
sys.exit(127 if mode == 'launcher' else 0 if mode in ('pass', 'inconsistent-exit') else 8)
'''


class RunnerControls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='qa011-control-')
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)
        self.repo = self.temp / 'repo'
        scripts = self.repo / 'native/scripts'
        scripts.mkdir(parents=True)
        self.runner = scripts / 'qualify-sanitizer-builds.sh'
        shutil.copyfile(SCRIPTS / self.runner.name, self.runner)
        shutil.copyfile(SCRIPTS / 'validate-sanitizer-results.py', scripts / 'validate-sanitizer-results.py')
        self.git('init', '-q')
        self.git('add', 'native')
        self.git('-c', 'user.name=QA-011 Control', '-c', 'user.email=qa011@example.invalid',
                 '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Fixture')
        tools = self.temp / 'bin'
        tools.mkdir()
        tool = tools / 'fake-tool'
        tool.write_text(FAKE_TOOL, encoding='utf-8')
        tool.chmod(0o755)
        for name in ('cmake', 'ctest', 'ninja', 'cc-stub', 'readelf', 'setarch'):
            (tools / name).symlink_to(tool.name)
        (tools / 'ctest_fixture.py').write_text(CTEST_FIXTURE, encoding='utf-8')
        self.env = dict(os.environ, PATH=f'{tools}{os.pathsep}{os.environ["PATH"]}',
                        QA_GCC='cc-stub', QA_GXX='cc-stub', QA_CLANG='cc-stub', QA_CLANGXX='cc-stub',
                        PYTHONOPTIMIZE='1')

    def git(self, *args):
        subprocess.run(['git', '-C', str(self.repo), *args], check=True, capture_output=True)

    def run_fixture(self, mode, ctest_status, accepted):
        out = self.temp / mode
        result = subprocess.run(['bash', str(self.runner), str(out), 'HEAD'],
                                env=dict(self.env, QA_FIXTURE=mode), timeout=60,
                                capture_output=True, text=True)
        expected = 0 if accepted else 1
        diagnostic = 'gcc-tsan historical TSan failures (CTest 8, evidence validated): review required'
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines()[-1], f'{MARKER}{expected}')
        self.assertEqual(diagnostic in result.stdout, accepted and ctest_status == 8)
        self.assertEqual((out / 'gcc-tsan-historical.status').read_text(), f'{ctest_status}\n')
        self.assertEqual((out / 'gcc-tsan-historical-counts.status').read_text(), f'{expected}\n')
        counts = (out / 'gcc-tsan-historical-counts.log').read_text()
        if accepted:
            self.assertIn('executed=2', counts)
        else:
            self.assertIn('CTest result validation failed:', counts)
        return out

    def test_passing_results(self):
        self.run_fixture('pass', 0, True)

    def test_valid_historical_failure_preserves_raw_evidence(self):
        out = self.run_fixture('tsan', 8, True)
        self.assertIn('validated historical TSan failures: ir_image_control_contract',
                      (out / 'gcc-tsan-historical-counts.log').read_text())
        self.assertIn('WARNING: ThreadSanitizer: thread leak', (out / 'gcc-tsan-historical.xml').read_text())

    def test_missing_malformed_and_inconsistent_evidence(self):
        for mode in ('missing', 'malformed', 'invalid-count', 'duplicate', 'unexpected-test',
                     'missing-failure', 'passing-diagnostic', 'exit-without-failure'):
            with self.subTest(mode=mode):
                self.run_fixture(mode, 8, False)
        self.run_fixture('inconsistent-exit', 0, False)

    def test_incomplete_and_skipped_execution(self):
        for mode in ('incomplete', 'skipped', 'notrun'):
            with self.subTest(mode=mode):
                self.run_fixture(mode, 8, False)

    def test_infrastructure_failure_cannot_be_diagnostic(self):
        for mode in ('timeout', 'tsan-startup', 'not-tsan'):
            with self.subTest(mode=mode):
                self.run_fixture(mode, 8, False)
        self.run_fixture('launcher', 127, False)


if __name__ == '__main__':
    unittest.main()
