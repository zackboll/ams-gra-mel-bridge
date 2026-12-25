"""Controls for local, same-snapshot qualification (no production fixtures changed)."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import qualify_mel_coverage as qualification


class Campaign(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git('init', '-q')
        self.source = self.root / 'source'
        self.source.write_text('original\n')
        self.git('add', 'source')
        self.git('commit', '-qm', 'fixture')
        self.git('update-ref', 'refs/heads/base', 'HEAD')
        self.env = {'MEL_BASE': 'refs/heads/base'}

    def git(self, *args):
        return qualification.mel_delta.git('-c', 'user.name=Fixture', '-c',
                                           'user.email=fixture@example.invalid',
                                           *args, root=self.root)

    def test_raw_bytes_and_untracked_paths_required(self):
        self.git('update-index', '--assume-unchanged', 'source')
        self.source.write_text('changed\n')
        self.assertEqual(self.git('status', '--porcelain'), '')
        with self.assertRaisesRegex(ValueError, 'differs from HEAD'):
            qualification.run(self.root, self.env)
        self.source.write_text('original\n')
        (self.root / '.gitignore').write_text('ignored\n')
        self.git('add', '.gitignore')
        self.git('commit', '-qm', 'ignore rule')
        (self.root / 'ignored').touch()
        with self.assertRaisesRegex(ValueError, 'unexpected or non-regular.*ignored'):
            qualification.run(self.root, self.env)

    def test_output_directory_must_not_redirect(self):
        (self.root / 'build').symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'unsafe qualification output directory'):
            qualification.run(self.root, self.env)

    def test_changed_source_cannot_reach_delta_even_if_restored(self):
        def edited(root):
            self.source.write_text('changed\n')
            self.source.write_text('original\n')
            return self.validated

        with patch.object(qualification.checker, 'validate', side_effect=edited), \
                patch.object(qualification.mel_delta, '_run_validated') as delta:
            with self.assertRaisesRegex(ValueError, 'source changed during campaign'):
                self.run_with_summary_stub()
        delta.assert_not_called()

    def test_moving_base_cannot_reach_delta(self):
        self.git('commit', '--allow-empty', '-qm', 'advance')

        def advance(root):
            self.git('update-ref', 'refs/heads/base', 'HEAD')
            return self.validated

        with patch.object(qualification.checker, 'validate', side_effect=advance), \
                patch.object(qualification.mel_delta, '_run_validated') as delta:
            with self.assertRaisesRegex(ValueError, 'Git identity changed'):
                self.run_with_summary_stub()
        delta.assert_not_called()

    validated = ({}, {}, {}, {})

    def write_output(self, paths):
        for path in paths:
            (self.root / path).write_text('fixture\n')

    def run_with_summary_stub(self, **options):
        with patch.object(qualification.checker, 'summary', return_value={}):
            qualification.run(self.root, self.env, **options)

    def test_policy_stages_and_one_validation_per_invocation(self):
        stages = []

        first_head = self.git('rev-parse', 'HEAD')

        def delta(root, validated, env):
            self.assertIs(validated, self.validated)
            self.assertEqual(env['MEL_BASE'], first_head)
            stages.append('delta')
            self.write_output(qualification.DELTA_ARTIFACTS)

        def reports(*args):
            stages.append('reports')
            self.write_output(qualification.ARTIFACTS - qualification.DELTA_ARTIFACTS)

        def command(root, env, *argv):
            stages.append(argv[2:] if argv[0] == 'make' else argv[-1])
            self.assertNotIn('MAKEFLAGS', env)

        self.env['MAKEFLAGS'] = '--ignore-errors'
        with patch.object(qualification.checker, 'validate', side_effect=lambda root: (
                stages.append('validate') or self.validated)) as validate, \
                patch.object(qualification, '_command', side_effect=command), \
                patch.object(qualification.mel_delta, '_run_validated', side_effect=delta), \
                patch.object(qualification.checker, '_write_reports', side_effect=reports):
            self.run_with_summary_stub(policy=True)
            self.assertEqual(stages, ['scripts/check_final_newlines.py',
                                      'scripts/check_doc_source_integrity.py',
                                      ('check-ir-api-coverage', 'test-mel-api-coverage'),
                                      'validate', ('test-policy-controls',), 'delta', 'reports'])
            for path in qualification.ARTIFACTS:
                (self.root / path).unlink()
            self.source.write_text('new committed input\n')
            self.git('commit', '-qam', 'new input')
            self.run_with_summary_stub()
        self.assertEqual(validate.call_count, 2)

    def test_failed_validation_and_failed_policy_control_stop_campaign(self):
        with patch.object(qualification.checker, 'validate', side_effect=ValueError('invalid')), \
                patch.object(qualification.mel_delta, '_run_validated') as delta:
            with self.assertRaisesRegex(ValueError, 'invalid'):
                self.run_with_summary_stub()
            delta.assert_not_called()
        with patch.object(qualification.checker, 'validate', return_value=self.validated), \
                patch.object(qualification, '_command', side_effect=[None, None, None,
                    subprocess.CalledProcessError(1, 'test-policy-controls')]), \
                patch.object(qualification.mel_delta, '_run_validated') as delta:
            with self.assertRaises(subprocess.CalledProcessError):
                self.run_with_summary_stub(policy=True)
            delta.assert_not_called()

    def test_missing_historical_base_stops_reports(self):
        # The actual delta cannot reconstruct this pre-policy Git fixture.
        with patch.object(qualification.checker, 'validate', return_value=self.validated), \
                patch.object(qualification.checker, '_write_reports') as write:
            with self.assertRaisesRegex(ValueError, 'missing frozen integration baseline'):
                self.run_with_summary_stub()
            write.assert_not_called()

    def test_missing_artifact_is_failure(self):
        with patch.object(qualification.checker, 'validate', return_value=self.validated), \
                patch.object(qualification.mel_delta, '_run_validated',
                             side_effect=lambda *args: self.write_output(qualification.DELTA_ARTIFACTS)), \
                patch.object(qualification.checker, '_write_reports'):
            with self.assertRaisesRegex(ValueError, 'incomplete qualification output inventory'):
                self.run_with_summary_stub()


if __name__ == '__main__':
    unittest.main()
