"""Provider-free controls for the shutdown runner's evidence directory."""

import fcntl
import hashlib
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest


RUNNER = Path(__file__).resolve().parents[1] / 'native/scripts/qualify-native-shutdown.sh'
COMPLETE = 'NATIVE-QA-012-SHUTDOWN-COMPLETE'
TRIAL = 'ordinary-candidate-pidfd'


class ShutdownEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='native-shutdown-policy-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.out = self.root / 'shutdown'
        self.tools = self.root / 'bin'
        self.tools.mkdir()
        self.env = {**os.environ, 'PATH': f'{self.tools}:{os.environ["PATH"]}'}
        self.matrix = self.root / 'matrix'
        self.mock = self.matrix / 'gcc-debug/build/test-providers/libmock_ir_provider.so'
        self.mock.parent.mkdir(parents=True)
        self.mock.write_bytes(b'original mock DSO fixture\n')
        self.argv = ['bash', RUNNER, self.root / 'main', self.root / 'candidate',
                     self.matrix, self.out, self.root / 'nopidfd', self.root / 'pidfd-probe.c']
        self.stub('git', 'touch -- "$0.called"\nexit 97\n')

    def stub(self, name, body):
        path = self.tools / name
        path.write_text(f'#!/bin/bash\n{body}')
        path.chmod(0o700)

    def recorded_pass(self):
        self.out.mkdir()
        (self.out / 'identity.txt').write_text('recorded source identity\n')
        (self.out / 'automated.status').write_text('0\n')
        (self.out / f'{TRIAL}.status').write_text('0\n')
        (self.out / f'{TRIAL}-validation.status').write_text('0\n')
        (self.out / f'{TRIAL}.log').write_text('Command: ctest\n100% tests passed\n')
        (self.out / f'{TRIAL}.LastTest.log').write_text('Test Passed.\n')
        (self.out / f'{TRIAL}.xml').write_text('<testsuite tests="1"><testcase name="shutdown"/></testsuite>\n')
        (self.out / 'ordinary-candidate.inventory.json').write_text('{"tests":[{"name":"shutdown"}]}\n')
        digest = hashlib.sha256(self.mock.read_bytes()).hexdigest()
        (self.out / 'ordinary-candidate-artifacts.log').write_text(f'{digest}  {self.mock}\n')

    def snapshot(self):
        def stamp(path):
            st = path.stat()
            return (st.st_ino, st.st_mode, st.st_mtime_ns, st.st_ctime_ns,
                    path.read_bytes() if path.is_file() else None)

        return {path.relative_to(self.out): stamp(path)
                for path in (self.out, *self.out.rglob('*'))}

    def run_runner(self):
        return subprocess.run(self.argv, env=self.env, capture_output=True, text=True, timeout=10)

    def assert_refused_unchanged(self):
        before = self.snapshot()
        result = self.run_runner()
        self.assertEqual(self.snapshot(), before)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('requires a new output directory', result.stderr)
        self.assertNotIn(COMPLETE, result.stdout + result.stderr)
        self.assertFalse((self.tools / 'git.called').exists())

    def test_missing_evidence_cannot_be_reused(self):
        self.recorded_pass()
        (self.out / f'{TRIAL}.xml').unlink()
        self.assert_refused_unchanged()

    def test_modified_evidence_cannot_be_reused(self):
        self.recorded_pass()
        (self.out / f'{TRIAL}.LastTest.log').write_text('Test Failed.\n')
        self.assert_refused_unchanged()

    def test_changed_mock_cannot_reuse_pass(self):
        self.recorded_pass()
        self.mock.write_bytes(b'changed mock DSO fixture\n')
        self.assert_refused_unchanged()

    def test_malformed_status_cannot_be_reused(self):
        self.recorded_pass()
        for status in ('', 'not-a-status\n', '0\nunexpected data\n', '256\n'):
            with self.subTest(status=status):
                (self.out / f'{TRIAL}.status').write_text(status)
                self.assert_refused_unchanged()

    def test_existing_pass_is_preserved(self):
        self.recorded_pass()
        self.assert_refused_unchanged()

    def test_existing_empty_directory_is_not_claimed(self):
        self.out.mkdir()
        self.assert_refused_unchanged()

    def test_lock_failure_does_not_publish_status(self):
        self.stub('flock', 'exit 1\n')
        result = self.run_runner()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Cannot acquire shutdown qualification output lock', result.stderr)
        self.assertNotIn(COMPLETE, result.stdout + result.stderr)
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertFalse((self.tools / 'git.called').exists())

    def test_competitor_cannot_write_to_live_run(self):
        # Pause the actual runner after it has locked and written identity.txt,
        # at the first recorded command. No compiler or provider is executed.
        self.stub('git', '''case "$3" in
    status) exit 0 ;;
    rev-parse) printf 'fixture source identity\\n' ;;
    diff)
        printf R >&"$TEST_SYNC_FD"
        IFS= read -r -u "$TEST_SYNC_FD"
        exit 42 ;;
    *) exit 97 ;;
esac
''')
        for path in self.argv[-2:]:
            path.write_text('fixture\n')
        observer, runner = socket.socketpair()
        with observer, runner, subprocess.Popen(
                self.argv, env={**self.env, 'TEST_SYNC_FD': str(runner.fileno())},
                pass_fds=(runner.fileno(),), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True) as active:
            runner.close()
            observer.settimeout(10)
            try:
                self.assertEqual(observer.recv(1), b'R')
                self.assertTrue((self.out / 'identity.txt').is_file())
                self.assertTrue((self.out / 'production-inputs.log').is_file())
                self.assertFalse((self.out / 'automated.status').exists())
                self.assert_refused_unchanged()
                self.assertIsNone(active.poll())
                fd = os.open(self.out, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                finally:
                    os.close(fd)
            finally:
                observer.close()  # EOF releases the paused command.
                try:
                    stdout, stderr = active.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    active.kill()
                    active.communicate()
                    raise
        self.assertEqual(active.returncode, 42, stdout + stderr)
        self.assertEqual((self.out / 'production-inputs.status').read_text(), '42\n')
        self.assertEqual((self.out / 'automated.status').read_text(), '42\n')
        self.assertIn(f'{COMPLETE} rc=42', stdout)
