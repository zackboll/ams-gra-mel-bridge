"""Current-source pipeline identity, archive and security regression controls."""

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'docs/tools'), str(ROOT / 'scripts')]
import api_catalog
import docs_ci as ci
import docs_workflow
import example_sources
import source_epoch


class CanonicalExampleTests(unittest.TestCase):
    def test_current_manifest_inventory_matches_pinned_fingerprint(self):
        api_catalog.example_identity(ROOT, example_sources.inventory(ROOT))

    def test_unauthorized_track_example_edit_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree(ROOT / 'docs/examples', root / 'docs/examples',
                            ignore=shutil.ignore_patterns('obj', 'bin'))
            guide = root / 'docs/guides/examples.html'
            guide.parent.mkdir()
            shutil.copyfile(ROOT / 'docs/guides/examples.html', guide)
            main = root / 'docs/examples/src/track_metadata.adb'
            main.write_bytes(main.read_bytes() + b'\n-- Unreviewed edit\n')
            with self.assertRaisesRegex(ValueError, 'canonical example/support/manifest identity changed'):
                api_catalog.example_identity(root, example_sources.inventory(root))


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.name', 'Documentation Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        (self.repo / 'source.ads').write_text('package Source is end Source;\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        self.sha = self.git('rev-parse', 'HEAD').strip()
        self.environment = mock.patch.dict(os.environ, {}, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True)

    def hosted(self, kind='push', ref='refs/heads/main'):
        event = {'repository': {'full_name': 'owner/repo'}, 'ref': ref, 'after': self.sha}
        if kind == 'pull_request':
            event.update(number=1, pull_request={'head': {'sha': self.sha},
                         'base': {'ref': 'main', 'repo': {'full_name': 'owner/repo'}}})
        path = self.root / 'event.json'
        ci.write(path, event)
        os.environ.update(GITHUB_ACTIONS='true', GITHUB_EVENT_NAME=kind, GITHUB_REF=ref,
                          GITHUB_SHA=self.sha, DOC_SOURCE_SHA=self.sha,
                          GITHUB_REPOSITORY='owner/repo', GITHUB_EVENT_PATH=str(path),
                          GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='2')

    def sealed(self):
        directory = self.root / 'artifact'
        directory.mkdir()
        (directory / 'published').mkdir()
        (directory / 'published/index.html').write_text('<html>fixture</html>')
        value = {'schema': 1, 'identity': ci.identity(self.repo),
                 'payload': ci.presentation.hashes(ci.presentation.files(directory))}
        ci.write(directory / 'manifest.json', value)
        return directory, ci.epoch.sha((directory / 'manifest.json').read_bytes())

    def test_local_identity_is_not_deployment_authority(self):
        directory, digest = self.sealed()
        with self.assertRaisesRegex(ValueError, 'main pushes'):
            ci.verify(self.repo, directory, digest, deployment=True)

    def test_hosted_identity_binds_commit_tree_repository_run_attempt_and_event(self):
        self.hosted()
        value = ci.identity(self.repo)
        self.assertEqual(value['commit'], self.sha)
        self.assertEqual(value['tree'], self.git('rev-parse', 'HEAD^{tree}').strip())
        self.assertEqual((value['run_id'], value['run_attempt']), ('123', '2'))
        self.assertEqual(value['repository'], 'owner/repo')

    def test_wrong_event_commit_rejected(self):
        self.hosted()
        os.environ['DOC_SOURCE_SHA'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'event source'):
            ci.identity(self.repo)

    def test_pr_and_manual_artifacts_cannot_deploy(self):
        for kind, ref in (('pull_request', 'refs/pull/1/merge'),
                          ('workflow_dispatch', 'refs/heads/main'), ('push', 'refs/heads/feature')):
            with self.subTest(event=kind, ref=ref):
                self.hosted(kind, ref)
                directory, digest = self.sealed()
                with self.assertRaisesRegex(ValueError, 'main pushes'):
                    ci.verify(self.repo, directory, digest, deployment=True)
                shutil.rmtree(directory)

    def test_non_main_events_never_create_publication_bundles(self):
        for kind, ref in ((None, None), ('pull_request', 'refs/pull/1/merge'),
                          ('workflow_dispatch', 'refs/heads/main'), ('push', 'refs/heads/feature'),
                          ('schedule', 'refs/heads/main'), ('push', 'refs/heads/main')):
            with self.subTest(event=kind, ref=ref):
                if kind:
                    self.hosted(kind, ref)
                directory, digest = self.sealed()
                (directory / 'published/example.adb.html').write_text('body fixture')
                with mock.patch.object(ci, 'output') as output:
                    ci.seal_bundle(ci.identity(self.repo), directory, digest)
                allowed = (kind, ref) == ('push', 'refs/heads/main')
                self.assertEqual(directory.with_suffix('.tar').exists(), allowed)
                self.assertEqual(output.called, allowed)
                shutil.rmtree(directory)

    def test_source_mode_must_match_reviewed_configuration(self):
        import source_modes as modes
        path = self.repo / modes.CONFIG
        path.parent.mkdir()
        for version, options in [(0, {}), *modes.OPTIONS.items()]:
            path.write_text(modes.replace_table('schema_version = 1\n', options))
            self.assertEqual(modes.selected(self.repo), version)
        for options in (dict(modes.OPTIONS[1], schema_version=True), dict(modes.OPTIONS[1], schema_version=2),
                        dict(modes.OPTIONS[2], native_manifest='unreviewed.json'),
                        dict(modes.OPTIONS[2], native_manifest_sha256='a' * 64)):
            path.write_text(modes.replace_table('', options))
            with self.assertRaisesRegex(ValueError, 'unexpected source-view opt-in'):
                modes.selected(self.repo)

    def test_wrong_run_attempt_rejected(self):
        self.hosted()
        directory, digest = self.sealed()
        os.environ['GITHUB_RUN_ATTEMPT'] = '3'
        with self.assertRaisesRegex(ValueError, 'source/run identity'):
            ci.verify(self.repo, directory, digest)

    def test_wrong_manifest_digest_rejected(self):
        directory, digest = self.sealed()
        with self.assertRaisesRegex(ValueError, 'manifest digest'):
            ci.verify(self.repo, directory, '0' * 64)

    def test_changed_missing_and_extra_payload_rejected(self):
        directory, digest = self.sealed()
        path = directory / 'published/index.html'
        for mutation in ('change', 'remove', 'extra'):
            with self.subTest(mutation=mutation):
                path.write_text('modified') if mutation == 'change' else None
                path.unlink() if mutation == 'remove' else None
                (directory / 'extra').write_text('unlisted') if mutation == 'extra' else None
                with self.assertRaisesRegex(ValueError, 'payload mismatch'):
                    ci.verify(self.repo, directory, digest)

    def test_dirty_index_untracked_and_source_changes_rejected(self):
        (self.repo / 'source.ads').write_text('modified\n')
        with self.assertRaisesRegex(ValueError, 'working tree differs'):
            ci.identity(self.repo)
        self.git('add', '.')
        with self.assertRaisesRegex(ValueError, 'index differs'):
            ci.identity(self.repo)

    def archive(self, entries):
        path = self.root / 'inputs.tar'
        with tarfile.open(path, 'w') as archive:
            for name, data, kind in entries:
                member = tarfile.TarInfo(name)
                member.type = kind
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        return path, ci.epoch.sha(path.read_bytes())

    def test_archive_valid_roundtrip(self):
        raw = ci.epoch.canonical({'payload': {'published/index.html': ci.epoch.sha(b'page')}})
        bundle, digest = self.archive([('manifest.json', raw, tarfile.REGTYPE),
                                       ('published/index.html', b'page', tarfile.REGTYPE)])
        destination = self.root / 'unpacked'
        ci.unpack(bundle, destination, digest, ci.epoch.sha(raw))
        self.assertEqual((destination / 'published/index.html').read_bytes(), b'page')

    def test_archive_missing_manifest_inventory_and_manifest_digest_rejected(self):
        bundle, digest = self.archive([('page', b'content', tarfile.REGTYPE)])
        with self.assertRaisesRegex(ValueError, 'missing archive manifest'):
            ci.unpack(bundle, self.root / 'unpacked', digest, '0' * 64)
        raw = ci.epoch.canonical({'payload': {'missing': ci.epoch.sha(b'page')}})
        bundle, digest = self.archive([('manifest.json', raw, tarfile.REGTYPE)])
        with self.assertRaisesRegex(ValueError, 'archive manifest mismatch'):
            ci.unpack(bundle, self.root / 'unpacked', digest, '0' * 64)
        with self.assertRaisesRegex(ValueError, 'archive inventory mismatch'):
            ci.unpack(bundle, self.root / 'unpacked', digest, ci.epoch.sha(raw))

    def test_archive_symlink_output_ancestor_and_existing_directory_rejected(self):
        raw = ci.epoch.canonical({'payload': {}})
        bundle, digest = self.archive([('manifest.json', raw, tarfile.REGTYPE)])
        link = self.root / 'alias'
        link.symlink_to(self.repo, target_is_directory=True)
        for destination in (link / 'unpacked', self.repo):
            with self.subTest(destination=destination), self.assertRaisesRegex(ValueError, 'fresh'):
                ci.unpack(bundle, destination, digest, ci.epoch.sha(raw))

    def test_symlink_payload_rejected(self):
        directory, digest = self.sealed()
        (directory / 'published/alias').symlink_to(directory / 'published/index.html')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            ci.verify(self.repo, directory, digest)

    def test_hosted_pr_rejects_another_repository_destination(self):
        self.hosted('pull_request', 'refs/pull/1/merge')
        path = Path(os.environ['GITHUB_EVENT_PATH'])
        event = json.loads(path.read_bytes())
        event['pull_request']['base']['repo']['full_name'] = 'another/repo'
        ci.write(path, event)
        with self.assertRaisesRegex(ValueError, 'untrusted PR'):
            ci.identity(self.repo)

    def test_publication_export_regenerates_guide_without_mutating_git_source(self):
        import check_mel_api_coverage as coverage

        guide = self.repo / 'docs/guides/api-map.html'
        scope = self.repo / 'docs/coverage/scopes.json'
        guide.parent.mkdir(parents=True)
        scope.parent.mkdir(parents=True)
        guide.write_text('<ul id="mel-coverage-matrix"></ul>')
        self.git('add', '-A')
        self.git('commit', '-qm', 'historical authored template')
        old = self.git('rev-parse', 'HEAD').strip()
        scope.write_text('{}')
        self.git('add', '-A')
        self.git('commit', '-qm', 'structured coverage')
        head = self.git('rev-parse', 'HEAD').strip()
        derived = '<ul id="mel-coverage-matrix"><li>Current evidence</li></ul>'
        with mock.patch.object(coverage, 'validate', return_value=('records', None, 'layers', 'tasks')) as validate, \
             mock.patch.object(coverage, 'outputs', return_value={'api-map.html': derived}) as outputs:
            for name in ('generate', 'independent-audit', 'toggle'):
                target = self.root / name
                source_epoch.export_publication(self.repo, head, target)
                validate.assert_called_with(target)
                outputs.assert_called_with(target, 'records', 'layers', 'tasks')
                self.assertEqual((target / 'docs/guides/api-map.html').read_text(), derived)
            self.assertEqual(validate.call_count, 3)
            historical = self.root / 'historical'
            source_epoch.export_publication(self.repo, old, historical)
            self.assertEqual(validate.call_count, 3)
            self.assertEqual((historical / 'docs/guides/api-map.html').read_bytes(), guide.read_bytes())
        with mock.patch.object(coverage, 'validate', side_effect=ValueError('stale evidence')), \
             mock.patch.object(coverage, 'outputs') as outputs:
            with self.assertRaisesRegex(ValueError, 'stale evidence'):
                source_epoch.export_publication(self.repo, head, self.root / 'invalid')
            outputs.assert_not_called()
        self.assertEqual(guide.read_text(), '<ul id="mel-coverage-matrix"></ul>')
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_resize_baseline_controller_uses_only_selected_module_root(self):
        import resize_baseline

        baseline = self.root / 'baseline'
        baseline_tools = baseline / 'docs/tools'
        baseline_tools.mkdir(parents=True)
        chosen = {name: mock.Mock(__file__=str(baseline_tools / (name + '.py')))
                  for name in ('docs_ci', 'source_epoch')}
        with mock.patch.dict(sys.modules, chosen), \
             mock.patch.object(sys, 'argv', ['resize_baseline.py', '--root', str(baseline)]), \
             mock.patch.object(sys, 'path', list(sys.path)), \
             mock.patch.object(resize_baseline.runpy, 'run_path') as run:
            resize_baseline.main()
            self.assertEqual(sys.path[:2], [str(baseline_tools), str(baseline / 'scripts')])
            run.assert_called_once_with(str(ROOT / 'docs/tools/resize_parity.py'), run_name='__main__')
        with mock.patch.object(sys, 'argv', ['resize_baseline.py', '--root', str(baseline)]), \
             mock.patch.object(sys, 'path', list(sys.path)), \
             mock.patch.object(resize_baseline.runpy, 'run_path') as run:
            with self.assertRaisesRegex(ValueError, 'outside the selected checkout'):
                resize_baseline.main()
            run.assert_not_called()

    def test_warning_classification_failure_is_retained_not_a_gate(self):
        # Exercise actual generation control flow with isolated fake tool output;
        # the real GNATdoc source-addition case is in explicit source qualification.
        from compare_gnatdoc_warnings import WarningComparisonError
        import classify_gnatdoc_warnings
        import gnatdoc_inventory
        import check_doc_coverage
        import build_docs_portal
        import authored_html
        import ada_examples
        import validate_docs
        exported = self.root / 'export'

        def export(*args):
            exported.mkdir()

        def authored(*args, **kwargs):
            output = args[4]
            output.mkdir()
            (output / 'index.html').write_text('page')
            (output / 'style.css').write_text('text')

        with mock.patch.object(source_epoch, 'export', side_effect=export), \
             mock.patch.object(gnatdoc_inventory, 'specifications', return_value=({}, {})), \
             mock.patch.object(source_epoch, 'run'), \
             mock.patch.object(source_epoch.subprocess, 'run', return_value=mock.Mock(
                 returncode=0, stdout='new warning format\n', stderr='')), \
             mock.patch.object(classify_gnatdoc_warnings, 'classify',
                               side_effect=WarningComparisonError('unmapped diagnostic')), \
             mock.patch.object(check_doc_coverage, 'measure', return_value={'native': {}}), \
             mock.patch.object(ada_examples, 'References'), \
             mock.patch.object(authored_html, 'manifest', return_value={
                 'home': 'index.html', 'guides': [], 'stylesheet': 'style.css'}), \
             mock.patch.object(build_docs_portal, 'package_map', return_value={}), \
             mock.patch.object(build_docs_portal, 'regular', return_value='text'), \
             mock.patch.object(source_epoch, 'enhance', side_effect=authored), \
             mock.patch.object(validate_docs, 'validate'):
            source_epoch.generate(self.repo, self.sha, exported, self.root, self.root / 'generation.log')
        value = json.loads((exported / 'obj/docs/warnings.json').read_bytes())
        self.assertEqual(value['classification_error'], 'unmapped diagnostic')
        self.assertEqual((exported / 'obj/docs/gnatdoc.log').read_text(), 'new warning format\n')

    def test_real_build_failure_and_gnatdoc_errors_cannot_reach_coverage(self):
        import gnatdoc_inventory
        import check_doc_coverage

        def export(root, commit, destination):
            destination.mkdir()

        for number, (status, text) in enumerate(((1, ''), (0, 'error: failed'), (0, 'fatal: failed'),
                                                (0, 'ignore file due to parse failure'))):
            with self.subTest(status=status, text=text):
                destination = self.root / ('export-' + str(number))
                with mock.patch.object(source_epoch, 'export', side_effect=export), \
                     mock.patch.object(gnatdoc_inventory, 'specifications', return_value=({}, {})), \
                     mock.patch.object(source_epoch, 'run'), \
                     mock.patch.object(source_epoch.subprocess, 'run', return_value=mock.Mock(
                         returncode=status, stdout=text, stderr='')), \
                     mock.patch.object(check_doc_coverage, 'measure') as measure:
                    with self.assertRaisesRegex(ValueError, 'incomplete native generation'):
                        source_epoch.generate(self.repo, self.sha, destination, self.root,
                                              self.root / 'generation.log')
                    measure.assert_not_called()

        with mock.patch.object(source_epoch, 'export', side_effect=export), \
             mock.patch.object(gnatdoc_inventory, 'specifications', return_value=({}, {})), \
             mock.patch.object(source_epoch, 'run', side_effect=ValueError('compilation failed')), \
             mock.patch.object(source_epoch.subprocess, 'run') as gnatdoc:
            with self.assertRaisesRegex(ValueError, 'compilation failed'):
                source_epoch.generate(self.repo, self.sha, self.root / 'compile-export', self.root,
                                      self.root / 'generation.log')
            gnatdoc.assert_not_called()

    def test_archive_traversal_links_duplicates_missing_manifest_and_bad_digest_rejected(self):
        for name, kind in (('../escape', tarfile.REGTYPE), ('/escape', tarfile.REGTYPE),
                           ('published/link', tarfile.SYMTYPE), ('published/link', tarfile.LNKTYPE),
                           ('published//alias', tarfile.REGTYPE)):
            with self.subTest(name=name, kind=kind):
                bundle, digest = self.archive([(name, b'', kind)])
                with self.assertRaisesRegex(ValueError, 'unsafe archive'):
                    ci.unpack(bundle, self.root / 'unpacked', digest, '0' * 64)
        bundle, digest = self.archive([('x', b'', tarfile.REGTYPE)] * 2)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            ci.unpack(bundle, self.root / 'unpacked', digest, '0' * 64)
        with self.assertRaisesRegex(ValueError, 'bundle digest'):
            ci.unpack(bundle, self.root / 'unpacked', '0' * 64, '0' * 64)

    def test_current_workflow_security_contract(self):
        self.assertEqual(set(docs_workflow.check(ROOT)), {'build', 'deploy', 'verify-live'})

    def test_normal_generation_has_no_baseline_or_repeated_generation(self):
        import inspect
        body = inspect.getsource(source_epoch.generate)
        for forbidden in ('ratchet(', 'compare_gnatdoc_warnings.py', 'gnatdoc-warning-baseline',
                          'gnatdoc-coverage-baseline'):
            self.assertNotIn(forbidden, body)
        self.assertEqual(inspect.getsource(ci.build).count('epoch.generate('), 1)
        self.assertIn('deep=False', inspect.getsource(ci.build))

    def test_resize_artifact_verification_binds_source_and_keeps_candidate_event(self):
        import resize_parity
        directory, digest = self.sealed()
        self.hosted('pull_request', 'refs/pull/1/merge')
        observed = []

        def reject(root, artifact, seal):
            observed.append((root, artifact, seal, os.environ['GITHUB_ACTIONS']))
            ci.identity(root)  # Retain the real hosted/event-bound checkout gate.
            raise ValueError('independent verification failed')

        with mock.patch.object(ci, 'verify', side_effect=reject), \
             mock.patch.object(resize_parity.epoch, 'export') as export:
            with self.assertRaisesRegex(ValueError, 'independent verification failed'):
                resize_parity.qualify(self.repo, directory, self.root / 'result.json', digest)
        self.assertEqual(observed, [(self.repo, directory, digest, 'true')])
        export.assert_not_called()

    def test_schema2_baseline_verification_uses_workspace_toolchain(self):
        import source_modes as modes
        path = self.repo / modes.CONFIG
        path.parent.mkdir()
        path.write_text(modes.replace_table('', modes.OPTIONS[2]))
        self.git('add', '.')
        self.git('commit', '-qm', 'schema-2 baseline fixture')
        directory, digest = self.sealed()
        prefix = self.root / '.doc-tools/gnatdoc-26.0.0'
        baseline_prefix = self.repo / '.doc-tools/gnatdoc-26.0.0'
        self.assertFalse(baseline_prefix.exists())

        # Emulate running the verifier imported from the detached baseline,
        # whose own ROOT is not the workspace containing the installed tools.
        with mock.patch.object(ci, 'ROOT', self.repo):
            with mock.patch.object(ci.epoch, 'generate') as generate:
                with self.assertRaises(FileNotFoundError) as failure:
                    ci.verify(self.repo, directory, digest)
                self.assertEqual(failure.exception.filename, str(baseline_prefix / 'bin/gnatdoc'))
                generate.assert_not_called()

            # Stop at the independent regeneration boundary: this fast fixture
            # tests path selection, not real GNATdoc or publication qualification.
            with mock.patch.dict(os.environ, {'GNATDOC_PREFIX': str(prefix)}), \
                 mock.patch.object(ci.epoch, 'toolchain', return_value=prefix) as toolchain, \
                 mock.patch.object(ci.epoch, 'generate',
                                   side_effect=ValueError('independent regeneration reached')) as generate:
                with self.assertRaisesRegex(ValueError, 'independent regeneration reached'):
                    ci.verify(self.repo, directory, digest)
                toolchain.assert_called_once_with(str(prefix))
                self.assertEqual(generate.call_args.args[:2],
                                 (self.repo, ci.identity(self.repo)['commit']))
                self.assertEqual(generate.call_args.args[3], prefix)
                self.assertEqual(generate.call_args.kwargs, {'native_only': True})

    def test_resize_rejects_wrong_tree_old_candidate_and_wrong_event(self):
        import resize_parity
        directory, _ = self.sealed()
        manifest = json.loads((directory / 'manifest.json').read_bytes())
        changed = json.loads(json.dumps(manifest))
        changed['identity']['tree'] = '0' * 40
        ci.write(directory / 'manifest.json', changed)
        with self.assertRaisesRegex(ValueError, 'source/run identity'):
            resize_parity.qualify(self.repo, directory, self.root / 'result.json',
                                  ci.epoch.sha((directory / 'manifest.json').read_bytes()))
        ci.write(directory / 'manifest.json', manifest)
        (self.repo / 'source.ads').write_text('package Source is X : Integer; end Source;\n')
        self.git('commit', '-qam', 'ordinary API change')
        with self.assertRaisesRegex(ValueError, 'source/run identity'):
            resize_parity.qualify(self.repo, directory, self.root / 'result.json',
                                  ci.epoch.sha((directory / 'manifest.json').read_bytes()))
        self.hosted('workflow_dispatch', 'refs/heads/feature')
        os.environ['DOC_SOURCE_SHA'] = self.sha
        with self.assertRaisesRegex(ValueError, 'event source'):
            resize_parity.qualify(self.repo, directory, self.root / 'result.json',
                                  ci.epoch.sha((directory / 'manifest.json').read_bytes()))

    def test_resize_verifier_error_never_falls_back_to_cross_commit_delta(self):
        import resize_parity
        directory, digest = self.sealed()
        with mock.patch.object(ci, 'verify', side_effect=ValueError('reconstruction rejected')) as verify, \
             mock.patch.object(resize_parity, 'compare') as compare:
            with self.assertRaisesRegex(ValueError, 'reconstruction rejected'):
                resize_parity.qualify(self.repo, directory, self.root / 'result.json', digest)
        verify.assert_called_once_with(self.repo, directory, digest)
        compare.assert_not_called()

    def test_resize_repeated_input_pair_identity_and_bytes_are_mandatory(self):
        import resize_parity
        directory, digest = self.sealed()
        repeated = self.root / 'repeat'
        (directory / 'pristine').mkdir()
        (repeated / 'published').mkdir(parents=True)
        context = ci.identity(self.repo)
        for kwargs in ({'repeated': repeated}, {'repeated_manifest_sha': digest}):
            with self.subTest(kwargs=kwargs), \
                 mock.patch.object(ci, 'verify', return_value={'identity': context}), \
                 mock.patch.object(resize_parity.epoch, 'export') as export:
                with self.assertRaisesRegex(ValueError, 'supplied together'):
                    resize_parity.qualify(self.repo, directory, self.root / 'result.json', digest, **kwargs)
                export.assert_not_called()
        for identity, pattern in ((dict(context, tree='0' * 40), 'source/run identity'),
                                  (context, 'publication differs')):
            with self.subTest(identity=identity), \
                 mock.patch.object(ci, 'verify', side_effect=[{'identity': context}, {'identity': identity}]) as verify, \
                 mock.patch.object(resize_parity.epoch, 'export') as export:
                with self.assertRaisesRegex(ValueError, pattern):
                    resize_parity.qualify(self.repo, directory, self.root / 'result.json', digest,
                                          repeated=repeated, repeated_manifest_sha='b' * 64)
                self.assertEqual(verify.call_args_list, [mock.call(self.repo, directory, digest),
                                                        mock.call(self.repo, repeated, 'b' * 64)])
                export.assert_not_called()


if __name__ == '__main__':
    unittest.main()
