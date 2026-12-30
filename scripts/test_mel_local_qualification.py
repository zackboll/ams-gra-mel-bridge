"""Policy controls for local profile selection, execution and status boundaries."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import qualify_local as q


class Profiles(unittest.TestCase):
    def test_hierarchy_and_escalation(self):
        for language in q.LANGUAGES:
            with self.subTest(language=language):
                self.assertEqual(q.select({language, 'evidence', 'documentation'}, {language}), language)
                self.assertEqual(q.select({language, 'evidence'}, {'native'}), 'full')
        self.assertEqual(q.select({'evidence', 'documentation'}, {'python'}), 'evidence')
        self.assertEqual(q.select({'evidence'}, {'python', 'rust'}), 'full')
        self.assertEqual(q.select({'evidence'}, {'native'}), 'full')
        self.assertEqual(q.select({'evidence-note'}, {'python'}), 'evidence')
        self.assertEqual(q.select({'documentation'}, set()), 'documentation')
        for labels in (set(), {'python', 'ada'}, {'python', 'rust'}, {'rust', 'ada'},
                       {'python', 'ambiguous'}, {'documentation', 'shared-validation'}, {'native-abi'}):
            self.assertEqual(q.select(labels, set()), 'full')
        self.assertEqual(q.select({'python'}, set(), force_full=True), 'full')
        self.assertEqual(q.select({'python'}, set(), main_base=False), 'full')

    def test_path_and_change_type_boundaries(self):
        groups = {
            'python': ['python/tests/abi_probe_common.c', 'python/ams_mel/_native_ir.py',
                       'docs/tests/test_python_api_reference.py', 'python/examples/run.py'],
            'ada': ['ada/src/ams-mel.adb', 'ada/tests/src/ams-mel-test.ads'],
            'rust': ['rust/ams-mel-ir/src/lib.rs', 'rust/ams-mel-sys/tests/abi_probe.c'],
            'documentation': ['docs/python/ir-workflows.html'],
            'evidence-note': ['docs/py-mel-051-common-uci-id-audit.md'],
            'native-abi': ['native/tests/mock_provider.cpp', 'native/include/ams_mel.h', 'CMakeLists.txt'],
            'shared-validation': ['docs/coverage/python/ir.json', 'docs/coverage/history/history.json',
                                  '.github/workflows/ci.yml', 'scripts/test_mel_api_coverage.py', 'Makefile',
                                  'docs/tools/python_api_reference.py', 'docs/tests/future_fixture.py',
                                  'docs/tests/test_python_publication.py'],
            'ambiguous': ['docs/examples/manifest.json', 'rust/Cargo.lock', 'rust/ams-mel-sys/build.rs',
                          'python/tests/shim.so', 'ada/alire.toml', 'unclassified.txt'],
        }
        for expected, paths in groups.items():
            for path in paths:
                with self.subTest(path=path):
                    self.assertEqual(q.kind(q.Change(path, 'M', '100644', '100644')), expected)
        record = 'docs/coverage/changes/python/ir/task-001.json'
        self.assertEqual(q.kind(q.Change(record, 'A', '000000', '100644')), 'evidence')
        self.assertEqual(q.kind(q.Change(record, 'M', '100644', '100644')), 'shared-validation')
        self.assertEqual(q.kind(q.Change('python/examples/run.py', 'A', '000000', '100755')), 'python')
        self.assertEqual(q.kind(q.Change('python/examples/run.py', 'M', '100644', '100755')), 'ambiguous')
        for status, before, after in (('D', '100644', '000000'), ('T', '100644', '120000'),
                                      ('M', '100644', '100755')):
            self.assertEqual(q.kind(q.Change('python/ams_mel/ir.py', status, before, after)), 'ambiguous')

    def test_required_check_matrix(self):
        common = {'whitespace', 'check_final_newlines', 'check_doc_source_integrity',
                  'qualify-mel-api-coverage', 'test-docs-ci'}
        rust = {'rust-check', 'rust-format', 'rust-clippy'}
        matrix = {
            'documentation': common,
            'evidence': {'whitespace', 'qualify-policy'},
            'python': common | {'test-python'},
            'ada': common | {'check-ada-format+test-ada'},
            'rust': common | rust | {'native+test-rust'},
            'full': {'whitespace', 'qualify-policy',
                     'test-build-isolation+check-ada-format+test-ada+test-python+test-rust'} | rust,
        }
        for profile, expected in matrix.items():
            with self.subTest(profile=profile):
                steps = q.required_steps(profile, 'base', [])
                self.assertCountEqual([step.name for step in steps], expected)
                for step in steps:
                    if step.argv[0] == 'make':
                        self.assertEqual(step.argv[1:], ('-j1', *step.name.split('+')))
                    if step.runtime:
                        self.assertGreater(steps.index(step), 1)
        with self.assertRaisesRegex(ValueError, 'unknown local qualification profile'):
            q.required_steps('unknown', 'base', [])
        spec = q.Change('ada/src/test.ads', 'A', '000000', '100644')
        for profile in ('ada', 'full'):
            steps = q.required_steps(profile, 'base-sha', [spec])
            index = [s.name for s in steps].index('check_ada_doc_annotations')
            self.assertEqual(steps[index].argv[-2:], ('--base', 'base-sha'))
            self.assertFalse(any(s.runtime for s in steps[:index+1]))


class Campaign(unittest.TestCase):
    ABI = 'native/include/ams_mel/abi.h'
    UPSTREAM = 'native/vendor/ir-mel/include/irmel/types/Demo.h'
    PYTHON = 'python/ams_mel/ir.py'
    HEADER = ('#ifndef DEMO_H\n#define DEMO_H\n#define AMS_MEL_DEMO_WIDTH UINT32_C(2)\n'
              '#ifdef __cplusplus\nextern "C" {\n#endif\n#ifdef __cplusplus\n}\n#endif\n#endif\n')

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git('init', '-q')
        self.write(self.PYTHON, '__all__ = []\n')
        self.write(self.ABI, self.HEADER)
        self.write(self.UPSTREAM, 'enum class Demo { Wide = 2 };\n')
        self.write('native/src/api.cpp', 'int width() { return 2; }\n')
        self.write('ada/src/demo.ads', 'package Demo is end Demo;\n')
        self.write('README.md', 'original\n')
        self.commit('base')
        self.base = self.git('rev-parse', 'HEAD')
        self.git('update-ref', q.MAIN, self.base)
        self.write('python/tests/test_demo.py', 'def test_demo():\n    assert True\n')
        self.write('docs/py-mel-demo.md', 'candidate\n')
        self.record = 'docs/coverage/changes/python/ir/demo.json'
        self.evidence = {'changes': [{'layer': 'python'}], 'sources': [
            self.checkpoint(self.ABI, 'cabi:AMS_MEL_DEMO_WIDTH'), self.checkpoint(self.UPSTREAM, 'file'),
            self.checkpoint('python/tests/test_demo.py', 'test_demo'),
        ]}
        self.write(self.record, json.dumps(self.evidence)+'\n')
        self.commit('candidate')
        # Minimal Git fixture: exercise real scope extraction and snapshot
        # selection, but leave actual inventory validation to coverage tests.
        self.strict = self.enterContext(patch.object(q.checker, 'validate'))

    def checkpoint(self, path, unit):
        text = (self.root / path).read_text()
        hashes = (q.mel_scopes.hashes(q.mel_scopes.scoped_parts(path, text)) if path == self.ABI
                  else q.mel_scopes.units(path, text))
        return dict(path=path, unit=unit, sha256=hashes[unit])

    def amend_evidence(self):
        self.write(self.record, json.dumps(self.evidence)+'\n')
        self.commit('replace synthetic record')

    def git(self, *args):
        return q.git(self.root, '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
                     '-c', 'commit.gpgsign=false', *args).decode().strip()

    def write(self, path, data):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(data, encoding='utf-8')

    def commit(self, message):
        self.git('add', '--all')
        self.git('commit', '-qm', message)

    def plan(self, env=None):
        with redirect_stdout(StringIO()) as log:
            q.run(self.root, env or {}, plan_only=True)
        return log.getvalue()

    def test_real_git_plan(self):
        output = self.plan()
        self.assertIn('PROFILE python', output)
        self.assertIn('HOSTED_CI_PENDING', output)
        self.assertIn('PLAN_ONLY', output)
        self.assertNotIn('LOCAL_', output)
        self.strict.assert_called_once_with(self.root)
        self.git('rm', '-q', 'python/ams_mel/ir.py')
        self.write('python/ams_mel/renamed.py', 'candidate\n')
        self.commit('rename')
        self.assertIn('PROFILE full', self.plan())

    def test_record_layer_escalates_and_native_fixture_escalates(self):
        self.write(self.record, json.dumps({'changes': [{'layer': 'rust'}], 'sources': []})+'\n')
        self.commit('cross-layer')
        self.assertIn('PROFILE full', self.plan())
        self.git('reset', '--hard', 'HEAD^')
        self.write('native/tests/mock_provider.cpp', 'fixture\n')
        self.commit('native mock')
        self.assertIn('CHANGE native-abi', self.plan())
        self.assertIn('PROFILE full', self.plan())

    def test_evidence_only_can_cite_unchanged_declarations(self):
        self.git('rm', '-q', 'python/tests/test_demo.py')
        self.evidence['sources'].pop()
        self.amend_evidence()
        self.assertIn('PROFILE evidence', self.plan())
        self.strict.assert_called_once_with(self.root)

    def test_source_only_record_still_has_a_campaign_owner(self):
        self.evidence['changes'] = []
        self.amend_evidence()
        self.assertIn('PROFILE python', self.plan())

    def test_native_changes_with_fresh_digests_still_require_full(self):
        candidate = self.git('rev-parse', 'HEAD')
        for path, text in ((self.ABI, self.HEADER.replace('UINT32_C(2)', 'UINT32_C(3)')),
                           (self.UPSTREAM, 'enum class Demo { Wide = 3 };\n'),
                           ('native/src/api.cpp', 'int width() { return 3; }\n')):
            with self.subTest(path=path):
                self.git('reset', '--hard', candidate)
                self.write(path, text)
                before = self.evidence
                self.evidence = {**before, 'sources': [
                    self.checkpoint(path, s['unit']) if s['path'] == path else s for s in before['sources']
                ]}
                self.amend_evidence()
                self.evidence = before
                plan = self.plan()
                self.assertIn('CHANGE native-abi', plan)
                self.assertIn('PROFILE full', plan)
        self.strict.assert_not_called()

    def test_foreign_declaration_requires_same_blob_even_with_same_scope(self):
        # No path selection shortcut: the scoped digest stays the same after
        # changing a sibling macro, but the whole dependency identity differs.
        self.write(self.ABI, self.HEADER.replace('#define DEMO_H\n',
                                                '#define DEMO_H\n#define AMS_MEL_SIBLING UINT32_C(4)\n'))
        self.commit('change unrelated ABI declaration')
        self.assertEqual(self.checkpoint(self.ABI, 'cabi:AMS_MEL_DEMO_WIDTH'), self.evidence['sources'][0])
        snapshot = q.Snapshot(self.root, self.base)
        with self.assertRaisesRegex(ValueError, 'differs from integrated base'):
            q.record_owners(snapshot, [self.record])

    def test_invalid_source_dependencies_require_full(self):
        candidate = self.git('rev-parse', 'HEAD')
        abi, upstream, python = self.evidence['sources']
        for source in ({**abi, 'sha256': '0'*64}, {**abi, 'unit': 'cabi:ABSENT'},
                       {**abi, 'unit': []}, {k: v for k, v in abi.items() if k != 'sha256'},
                       {**upstream, 'path': self.UPSTREAM.replace('Demo', 'Missing')},
                       {**upstream, 'path': self.UPSTREAM.replace('/Demo', '/../types/Demo')},
                       self.checkpoint('ada/src/demo.ads', 'file'),
                       {**python, 'sha256': '0'*64}):
            with self.subTest(source=source):
                self.git('reset', '--hard', candidate)
                self.evidence['sources'] = [source]
                self.amend_evidence()
                plan = self.plan()
                self.assertIn('Full required: evidence classification failed:', plan)
                self.assertIn('PROFILE full', plan)
                self.assertNotIn('LOCAL_', plan)
        self.strict.assert_not_called()

    def test_cross_language_decisions_alone_escalate(self):
        self.git('rm', '-q', 'python/tests/test_demo.py')
        self.evidence['sources'].pop()
        self.evidence['changes'].append({'layer': 'ada'})
        self.amend_evidence()
        self.assertIn('PROFILE full', self.plan())

    def test_strict_validation_is_required_even_with_matching_checkpoints(self):
        for error in (ValueError('invalid predecessors'), SyntaxError('invalid source syntax')):
            with self.subTest(error=error):
                self.strict.side_effect = error
                plan = self.plan()
                self.assertIn('PROFILE full', plan)
                self.assertIn(str(error), plan)
                self.assertNotIn('LOCAL_', plan)

    def test_unverified_inputs_fail_before_any_plan(self):
        self.git('update-index', '--assume-unchanged', 'README.md')
        self.write('README.md', 'dirty\n')
        with self.assertRaisesRegex(ValueError, 'differs from HEAD'):
            self.plan()
        self.write('README.md', 'original\n')
        head = self.git('rev-parse', 'HEAD')
        self.git('checkout', '-q', '--detach', self.base)
        with self.assertRaisesRegex(ValueError, 'not integrated'):
            self.plan({'MEL_BASE': head})
        with self.assertRaisesRegex(ValueError, 'hosted event'):
            self.plan({'GITHUB_EVENT_NAME': 'pull_request'})

    def test_each_target_command_runs_before_targeted_status(self):
        calls = []
        run = subprocess.run

        def command(argv, **kwargs):
            if kwargs.get('check') is not True or argv[0] == 'git':
                return run(argv, **kwargs)
            calls.append(argv)
            self.assertNotIn('MAKEFLAGS', kwargs['env'])
            self.assertNotIn('AMS_MEL_TEST_PROVIDER_DIR', kwargs['env'])
            if 'qualify-mel-api-coverage' in argv:
                for artifact in q.ARTIFACTS:
                    self.write(artifact, 'output\n')
            if 'test-python' in argv:
                self.assertNotEqual(kwargs['cwd'], self.root)
                self.assertEqual(q.git(kwargs['cwd'], 'rev-parse', 'HEAD').strip().decode(),
                                 self.git('rev-parse', 'HEAD'))

        with patch.object(q.subprocess, 'run', side_effect=command), redirect_stdout(StringIO()) as log:
            q.run(self.root, {'PATH': os.environ['PATH'], 'MAKEFLAGS': '-in',
                              'AMS_MEL_TEST_PROVIDER_DIR': '/foreign'})
        steps = q.required_steps('python', self.base, [])
        self.assertEqual(calls, [s.argv for s in steps if s.name != 'whitespace'])
        self.assertEqual(log.getvalue().splitlines()[-1], 'LOCAL_TARGETED_PASS')
        self.assertNotIn('LOCAL_FULL_QUALIFIED', log.getvalue())

    def test_missing_outputs_and_failed_checks_never_pass(self):
        run = subprocess.run
        attempted = []

        def command(argv, **kwargs):
            if kwargs.get('check') is not True or argv[0] == 'git':
                return run(argv, **kwargs)
            if argv[0] == 'make' and argv[-1] == 'qualify-mel-api-coverage':
                attempted.append(failure)
                if failure == 'missing-command':
                    raise FileNotFoundError('fixture check is unavailable')
                if failure == 'interrupted':
                    raise KeyboardInterrupt
                if failure == 'signal':
                    raise subprocess.CalledProcessError(-15, argv)
                if failure == 'exit':
                    raise subprocess.CalledProcessError(7, argv)
                return None
            self.assertNotIn('test-python', argv)

        failures = ('missing', 'missing-command', 'exit', 'signal', 'interrupted')
        for failure in failures:
            with (self.subTest(failure=failure), patch.object(q.subprocess, 'run', side_effect=command),
                  patch.object(q, 'ROOT', self.root), patch.object(sys, 'argv', ['qualify_local.py']),
                  patch.dict(os.environ, {'PATH': os.environ['PATH']}, clear=True),
                  redirect_stdout(StringIO()) as log, self.assertRaisesRegex(SystemExit, 'QUALIFICATION_FAILED')):
                q.main()
            self.assertNotIn('LOCAL_TARGETED_PASS', log.getvalue())
            self.assertNotIn('LOCAL_FULL_QUALIFIED', log.getvalue())
        # In a hosted shard the fixture must reach the intended failure, not
        # pass this test merely because the local driver refuses hosted context.
        self.assertEqual(attempted, list(failures))

    def test_runtime_checkout_verifies_raw_source_before_build(self):
        clone = q.mel_policy.checkout

        def modified(source, target, commit):
            clone(source, target, commit)
            q.git(target, 'update-index', '--assume-unchanged', 'README.md')
            (target / 'README.md').write_text('not the checked input\n')

        snapshot = q.Snapshot(self.root, self.base)
        with patch.object(q.mel_policy, 'checkout', side_effect=modified), self.assertRaisesRegex(
            ValueError, 'differs from HEAD',
        ):
            q.execute(snapshot, {}, [q.make('test-python', runtime=True)])

    def test_submodule_removal_cannot_be_hidden_by_config(self):
        # A gitlink can exist in the base even though the candidate Snapshot
        # does not allow one. Git's local diff setting must not hide its removal.
        self.git('update-index', '--add', '--cacheinfo', f'160000,{self.base},dependency')
        self.git('commit', '-qm', 'base with gitlink')
        self.git('update-ref', q.MAIN, 'HEAD')
        self.git('update-index', '--force-remove', 'dependency')
        self.git('commit', '-qm', 'remove gitlink')
        self.git('config', 'diff.ignoreSubmodules', 'all')
        result = self.plan()
        self.assertIn("CHANGE ambiguous D 'dependency'", result)
        self.assertIn('PROFILE full', result)

    def test_full_status_is_distinct_and_moving_main_fails(self):
        with (patch.object(q, 'execute') as execute, redirect_stdout(StringIO()) as log):
            q.run(self.root, {}, force_full=True)
        self.assertEqual(execute.call_args.args[2], q.required_steps('full', self.base, []))
        self.assertEqual(log.getvalue().splitlines()[-1], 'LOCAL_FULL_QUALIFIED')
        self.assertNotIn('LOCAL_TARGETED_PASS', log.getvalue())
        with (patch.object(q, 'execute', side_effect=lambda *_: self.git('update-ref', q.MAIN, 'HEAD')),
              redirect_stdout(StringIO()) as log, self.assertRaisesRegex(ValueError, 'origin/main moved')):
            q.run(self.root, {'MEL_BASE': self.base})
        self.assertNotIn('LOCAL_TARGETED_PASS', log.getvalue())


if __name__ == '__main__':
    unittest.main(verbosity=2)
