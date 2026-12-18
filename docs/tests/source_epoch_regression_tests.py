"""Actual current-source GNATdoc regeneration and artifact mutation controls.

Explicit qualification needs the pinned documentation environment; it is not a
provider-free Bootstrap dependency and never substitutes today's tests into an
immutable historical checkout.
"""

import copy
import html
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'docs/tools'), str(ROOT / 'scripts')]
import build_enhanced_site as presentation
import feature_source as source
import source_epoch as epoch
import docs_ci


class GeneratedSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='current-source-doc-regression-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.directory = Path(cls.temp.name)
        cls.repo = cls.directory / 'source'
        subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', str(ROOT), str(cls.repo)], check=True)
        cls.git('checkout', '-q', '--detach', source.revision(ROOT, 'HEAD'))
        cls.git('config', 'user.name', 'Documentation Regression Fixture')
        cls.git('config', 'user.email', 'fixture@example.invalid')
        cls.target = cls.git('rev-parse', 'HEAD')
        # Add a fixture-owned unit. The existing public MEL specifications
        # are covered by immutable evidence and may not be edited solely to
        # exercise a documentation-only synthetic source addition.
        cls.fixture_path = 'ada/src/ams-mel-rf-qualification_probe.ads'
        path = cls.repo / cls.fixture_path
        if path.exists():
            raise ValueError('documentation fixture would replace production source')
        path.write_text(
            'package AMS.MEL.RF.Qualification_Probe is\n'
            '   subtype Qualification_Observation_Count is Natural;\n'
            '   --  Count observed values without retaining a native owner.\n'
            'end AMS.MEL.RF.Qualification_Probe;\n')
        cls.git('add', '-A')
        cls.git('commit', '-qm', 'ordinary documented Ada addition')
        cls.candidate = cls.git('rev-parse', 'HEAD')
        cls.prefix = epoch.toolchain(os.environ['GNATDOC_PREFIX'])
        cls.output = cls.directory / 'epoch'
        cls.value = epoch.qualify(cls.repo, cls.target, cls.candidate, cls.output, cls.prefix)
        cls.publication_root = cls.directory / 'publication-source'
        epoch.export_publication(cls.repo, cls.candidate, cls.publication_root)

    @classmethod
    def git(cls, *args):
        return subprocess.check_output(['git', '-C', str(cls.repo), *args],
                                       stderr=subprocess.STDOUT, text=True).strip()

    def copy_epoch(self):
        temp = tempfile.TemporaryDirectory(dir=self.directory)
        self.addCleanup(temp.cleanup)
        destination = Path(temp.name) / 'epoch'
        shutil.copytree(self.output, destination)
        return destination

    def assembled_fixture(self, directory):
        """Keep Ada negatives behind the complete Ada/Rust/Python assembly boundary."""
        from check_doc_coverage import measure
        import rustdoc_publication as rustdoc
        import python_publication as pythondoc
        directory.mkdir()
        shutil.copytree(self.output / 'pristine', directory / 'pristine')
        shutil.copytree(self.output / 'published', directory / 'ada-qualified')
        # This synthetic child commit is not the hosted event's PR HEAD. Bind
        # its real Git identity as explicitly non-deployable fixture material;
        # do not weaken docs_ci's event-bound production identity checks.
        with mock.patch.dict(os.environ, {'GITHUB_ACTIONS': 'false'}):
            context = docs_ci.identity(self.repo)
        with tempfile.TemporaryDirectory(dir=self.directory) as temp:
            temp = Path(temp)
            epoch.export(self.repo, self.candidate, temp / 'source')
            files, record = rustdoc.generate(temp / 'source', temp / 'rust', context, temp / 'rust.log')
            python_files, python_record = pythondoc.generate(temp / 'source', context, temp / 'python.log')
            assembled = docs_ci.assemble(temp / 'source', presentation.files(directory / 'ada-qualified'), files, python_files)
        for name, data in assembled.items():
            path = directory / 'published' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        report = measure(directory / 'pristine', self.repo)
        docs_ci.write(directory / 'coverage.json', report)
        docs_ci.write(directory / 'native-anchors.json', report['native'])
        docs_ci.write(directory / 'rustdoc.json', record)
        docs_ci.write(directory / 'python-reference.json', python_record)
        docs_ci.write(directory / 'warnings.json', {})
        for name in ('gnatdoc.log', 'generation.log', 'rustdoc.log', 'python-reference.log'):
            (directory / name).touch()

    def test_documented_addition_uses_actual_source_anchor_and_catalog(self):
        self.assertEqual(self.value['status'], 'mechanically-qualified')
        self.assertEqual(self.value['candidate_commit'], self.candidate)
        added = next(item for item in self.value['publication']['symbols']
                     if item['canonical'].endswith('.Qualification_Observation_Count'))
        text = (self.output / 'published/guides/api-map.html').read_text()
        self.assertIn(added['page'] + '#' + added['anchor'], text)
        self.assertIn('Qualification_Observation_Count',
                      (self.output / 'pristine/api' / added['page']).read_text())

    def test_release_manifest_and_navigation_contract_from_current_source(self):
        manifest = json.loads((self.output / 'published/api/presentation.json').read_text())
        self.assertEqual(manifest['enhancer_version'], presentation.VERSION)
        index = (self.output / 'published/api/index.html').read_text()
        self.assertEqual(index.count(presentation.NAVIGATION_CONTROL.replace(
            'Filter navigation links', 'Search documentation')), 1)
        self.assertEqual(self.value['publication']['search']['records'],
                         sum(self.value['publication']['search']['counts'].values()))
        self.assertIn('data-default-package="AMS.MEL"', index)
        self.assertEqual(manifest['counts']['declaration_snippets'],
                         len(self.value['native']))

    def test_release_label_and_version_tampering_cannot_authorize_itself(self):
        for name, before, after in (
            ('api/index.html', b'Search documentation</label>', b'Filter navigation links</label>'),
            ('api/presentation.json', ('"enhancer_version": "' + presentation.VERSION + '"').encode(),
             b'"enhancer_version": "0.1.0.dev0"'),
        ):
            with self.subTest(path=name):
                directory = self.copy_epoch()
                path = directory / 'published' / name
                original = path.read_bytes()
                self.assertIn(before, original)
                path.write_bytes(original.replace(before, after))
                manifest_path = directory / 'published/api/presentation.json'
                manifest = json.loads(manifest_path.read_bytes())
                manifest['output_sha256']['api/index.html'] = epoch.sha(
                    (directory / 'published/api/index.html').read_bytes())
                manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
                report = json.loads((directory / 'epoch.json').read_bytes())
                from ada_examples import References
                with self.assertRaises(ValueError):
                    epoch.verify_presentation(directory / 'pristine', self.publication_root, {'native': report['native']},
                                              References(self.publication_root, directory / 'pristine', ledger=report['native']),
                                              directory / 'published', deep=True)

    def test_current_source_required_occurrences_include_operational_subtype(self):
        from local_type_audit import Authority, require_complete_additions
        report = json.loads((self.output / 'epoch.json').read_text())
        authority = Authority(self.repo, self.output / 'pristine', ledger=report['native'])
        required = authority.required_additions()
        # This is a current-source fixture, not the historical inventory.
        # Preserve the known package witnesses and prove completeness against
        # every independently derived occurrence, including later additions.
        subtypes = [r for r in required if r['context'] == 'subtype-base']
        self.assertLessEqual({
            'ams.mel.ir.c2.system_data', 'ams.mel.ir.calibration_status',
            'ams.mel.ir.camera', 'ams.mel.ir.camera_protection', 'ams.mel.ir.erase',
            'ams.mel.ir.image.metadata', 'ams.mel.ir.line_of_sight_quaternion',
            'ams.mel.ir.scheduling.metadata', 'ams.mel.ir.image', 'ams.mel.ir.los3d'},
            {r['containing']['package'] for r in subtypes})
        # Later public aliases are legitimate new obligations, not changes to
        # the historical count. Bind each to its actual source-owned target.
        for owner, name, target in (
                ('ams.mel.ir.image', 'Explicit_Order', 'ams.mel.ir.image.byte_order'),
                ('ams.mel.ir.los3d', 'Receiver', 'ams.mel.ir.los3d_receiver')):
            with self.subTest(owner=owner, name=name):
                self.assertEqual([r['target_identity'] for r in subtypes
                                  if r['containing']['package'] == owner and
                                  r['containing']['name'] == name], [target])
        record = next(r for r in required if r['containing']['name'] == 'Operational_Task_Kind')
        self.assertEqual(record['target_identity'], 'ams.mel.ir.scheduling.metadata.task_kind')
        self.assertEqual(record['containing']['source'], 'ada/src/ams-mel-ir-scheduling-metadata.ads')
        self.assert_operational_source_destination(record, report)
        self.assertEqual(record['visible'], 'Task_Kind')
        self.assertEqual(record['target']['name'], 'Task_Kind')
        require_complete_additions(self.value['publication']['type_occurrences'], required)
        # In particular, an omitted newly added link must not pass just because
        # the historical witnesses are still present.
        for record in subtypes:
            with self.subTest(omitted=record['containing']['identity']):
                with self.assertRaisesRegex(ValueError, 'required type-link occurrence'):
                    require_complete_additions(
                        [r for r in self.value['publication']['type_occurrences'] if r != record],
                        required)

    def assert_operational_source_destination(self, record, report):
        """Raw committed source and pristine HTML, not the occurrence's own line."""
        from local_type_audit import SECTION
        owner = 'ams.mel.ir.scheduling.metadata'
        path = 'ada/src/ams-mel-ir-scheduling-metadata.ads'
        raw = source.blob(self.repo, self.candidate, path).decode()
        self.assertRegex(raw, r'(?im)^package AMS\.MEL\.IR\.Scheduling\.Metadata is\s*$')
        declarations = list(re.finditer(
            r'(?m)^   subtype Operational_Task_Kind is Task_Kind range No_Task \.\. IRST_Update;', raw))
        self.assertEqual(len(declarations), 1)
        line = raw[:declarations[0].start()].count('\n') + 1
        self.assertEqual(record['source_line'], line)
        self.assertEqual(record['containing']['line'], line)
        self.assertEqual(record['containing']['source'], path)
        self.assertEqual(record['containing']['package'], owner)
        self.assertEqual(record['target']['package'], owner)
        self.assertEqual(record['target_identity'], owner + '.task_kind')
        for entry, name in ((record['containing'], 'Operational_Task_Kind'),
                            (record['target'], 'Task_Kind')):
            self.assertEqual(entry['name'], name)
            native = [value for key, value in report['native'].items()
                      if f'AMS.MEL.IR.Scheduling.Metadata.{name}:' in key]
            self.assertEqual(len(native), 1)
            self.assertEqual((entry['page'], entry['anchor']), (native[0]['page'], native[0]['anchor']))
            text = (self.output / 'pristine/api' / entry['page']).read_text()
            sections = [match for match in SECTION.finditer(text) if match[2] == entry['anchor']]
            self.assertEqual(len(sections), 1)
            self.assertIn('>' + name + '</h4>', sections[0][1])
            if name == 'Operational_Task_Kind':
                self.assertEqual(html.unescape(sections[0][3]).strip(), declarations[0][0].strip())
        self.assertEqual(record['href'], record['target']['page'] + '#' + record['target']['anchor'])
        self.assertEqual(record['context'], 'subtype-base')
        self.assertEqual(record['visible'], 'Task_Kind')

    def test_operational_identity_line_owner_anchor_and_target_mutations_rejected(self):
        from local_type_audit import Authority
        report = json.loads((self.output / 'epoch.json').read_text())
        required = Authority(self.repo, self.output / 'pristine', ledger=report['native']).required_additions()
        record = next(r for r in required if r['containing']['name'] == 'Operational_Task_Kind')
        self.assert_operational_source_destination(record, report)
        # Moving a declaration is valid; removing line validation entirely is
        # not. Use independently shifted raw source to exercise both outcomes.
        raw = source.blob(self.repo, self.candidate, record['containing']['source'])
        shifted = copy.deepcopy(record)
        shifted['source_line'] += 3
        shifted['containing']['line'] += 3
        with mock.patch.object(source, 'blob', return_value=b'\n\n\n' + raw):
            self.assert_operational_source_destination(shifted, report)
            with self.assertRaises(AssertionError):
                self.assert_operational_source_destination(record, report)
        for group, field, value in (
                (None, 'source_line', record['source_line'] - 2),
                (None, 'target_identity', 'other.task_kind'),
                (None, 'href', record['href'][:-1] + 'x'),
                ('containing', 'line', record['source_line'] - 2),
                ('containing', 'package', 'other'),
                ('containing', 'source', 'ada/src/other.ads'),
                ('containing', 'anchor', '0' * 64),
                ('target', 'package', 'other'),
                ('target', 'anchor', '0' * 64),
                ('target', 'name', 'Unknown')):
            with self.subTest(group=group, field=field):
                altered = copy.deepcopy(record)
                (altered if group is None else altered[group])[field] = value
                with self.assertRaises(AssertionError):
                    self.assert_operational_source_destination(altered, report)

    def test_normal_verifier_rejects_removed_subtype_link_with_resealed_manifest(self):
        from check_doc_coverage import measure
        from local_type_audit import LINK, SECTION
        # Source links are authorized siblings between the heading and snippet;
        # retain the exact native anchor and code capture for type-link mutation.
        source_section = re.compile(SECTION.pattern.replace(
            '</h4><pre', '</h4>(?:<a class="view-source" target="_top" '
            'href="source/[A-Za-z0-9_./-]+\\.html#L[0-9]+">View (?:source|specification)</a>'
            '(?: <a class="view-source" target="_top" '
            'href="source/[A-Za-z0-9_./-]+\\.html#L[0-9]+">View body</a>)?)?<pre'), re.S)
        with tempfile.TemporaryDirectory(dir=self.directory) as temp:
            directory = Path(temp) / 'normal'
            self.assembled_fixture(directory)
            record = next(r for r in self.value['publication']['type_occurrences']
                          if r['containing']['name'] == 'Operational_Task_Kind')
            path = directory / 'published/api' / record['containing']['page']
            original = path.read_text()
            section = next(m for m in source_section.finditer(original)
                           if m[2] == record['containing']['anchor'])
            wrapper = next(m[0] for m in LINK.finditer(section[3]))
            for replacement in ('Task_Kind', wrapper * 2,
                                wrapper.replace(record['href'], record['href'][:-1] + '0'),
                                wrapper.replace('>Task_Kind<', '>Unknown<')):
                with self.subTest(replacement=replacement):
                    body = section[3].replace(wrapper, replacement)
                    path.write_text(original[:section.start(3)] + body + original[section.end(3):])
                    qualified = directory / 'ada-qualified/api' / path.name
                    qualified.write_bytes(path.read_bytes())
                    # Make the presentation manifest and outer payload agree
                    # with the forgery; neither is independent authority.
                    inner = directory / 'published/api/presentation.json'
                    data = json.loads(inner.read_text())
                    data['output_sha256']['api/' + path.name] = presentation.sha(path.read_bytes())
                    if replacement == 'Task_Kind':
                        for counter in ('linked_types', 'linked_local_types'):
                            data['counts'][counter] -= 1
                    docs_ci.write(inner, data)
                    shutil.copyfile(inner, directory / 'ada-qualified/api/presentation.json')
                    with mock.patch.dict(os.environ, {'GITHUB_ACTIONS': 'false'}):
                        payload = presentation.files(directory)
                        payload.pop('manifest.json', None)
                        manifest = {'schema': 1, 'identity': docs_ci.identity(self.repo),
                                    'payload': presentation.hashes(payload)}
                        docs_ci.write(directory / 'manifest.json', manifest)
                        digest = epoch.sha((directory / 'manifest.json').read_bytes())
                        with self.assertRaisesRegex(ValueError, 'independent type audit'):
                            docs_ci.verify(self.repo, directory, digest)

    def test_wrong_source_and_manifest_identity_rejected(self):
        with self.assertRaises(ValueError):
            epoch.verify(self.repo, self.output, self.target, self.target)
        altered = self.copy_epoch()
        value = json.loads((altered / 'epoch.json').read_text())
        value['candidate_tree'] = '0' * 40
        (altered / 'epoch.json').write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, 'source/manifest'):
            epoch.verify(self.repo, altered, self.target, self.candidate)

    def test_changed_publication_and_pristine_bytes_rejected(self):
        for name in ('published/api/index.html', 'pristine/api/index.html'):
            with self.subTest(path=name):
                altered = self.copy_epoch()
                path = altered / name
                path.write_bytes(path.read_bytes() + b'<!-- unqualified content -->')
                with self.assertRaisesRegex(ValueError, 'artifact mismatch'):
                    epoch.verify(self.repo, altered, self.target, self.candidate)

    def test_forged_consistent_artifact_hashes_fail_independent_regeneration(self):
        altered = self.copy_epoch()
        path = altered / 'published/api/index.html'
        path.write_bytes(path.read_bytes() + b'<!-- forged content -->')
        value = json.loads((altered / 'epoch.json').read_text())
        value['publication']['files'] = presentation.hashes(presentation.files(altered / 'published'))
        (altered / 'epoch.json').write_text(json.dumps(value))
        # Self-consistency alone is explicitly insufficient.
        epoch.verify(self.repo, altered, self.target, self.candidate)
        with self.assertRaisesRegex(ValueError, 'independently regenerated'):
            epoch.verify_regenerated(self.repo, altered, self.target, self.candidate, self.prefix)

    def test_normal_verifier_rejects_corruption_even_with_recomputed_payload_hashes(self):
        from check_doc_coverage import measure

        def corrupt_python_record(data):
            record = json.loads(data)
            record['report']['counts']['exports'] += 1
            return epoch.canonical(record)

        with tempfile.TemporaryDirectory(dir=self.directory) as temp:
            directory = Path(temp) / 'normal'
            self.assembled_fixture(directory)
            with mock.patch.dict(os.environ, {'GITHUB_ACTIONS': 'false'}):
                manifest = {'schema': 1, 'identity': docs_ci.identity(self.repo),
                            'payload': presentation.hashes(presentation.files(directory))}
                docs_ci.write(directory / 'manifest.json', manifest)
                digest = epoch.sha((directory / 'manifest.json').read_bytes())
                docs_ci.verify(self.repo, directory, digest)
                for name, replacement in (
                    ('published/api/index.html', lambda data: data + b'<!-- forged -->'),
                    ('published/guides/getting-started.html', lambda data: data + b'<a href="missing.html">broken</a>'),
                    ('published/api/gnatdoc-navigation.js', lambda data: data + b'// modified'),
                    ('pristine/api/index.html', lambda data: data.replace(b'gnatdoc.css', b'missing.css')),
                    ('published/python/api-index.html', lambda data: data + b'<!-- forged -->'),
                    ('python-reference.json', corrupt_python_record),
                ):
                    with self.subTest(path=name):
                        path = directory / name
                        original = path.read_bytes()
                        path.write_bytes(replacement(original))
                        content = presentation.files(directory)
                        del content['manifest.json']
                        manifest['payload'] = presentation.hashes(content)
                        docs_ci.write(directory / 'manifest.json', manifest)
                        digest = epoch.sha((directory / 'manifest.json').read_bytes())
                        with self.assertRaises(ValueError):
                            docs_ci.verify(self.repo, directory, digest)
                        path.write_bytes(original)

    def test_undocumented_addition_is_reported_without_blocking_generation(self):
        temp = tempfile.TemporaryDirectory(dir=self.directory)
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        repo = directory / 'source'
        subprocess.run(['git', 'clone', '-q', '--shared', str(self.repo), str(repo)], check=True)
        path = repo / self.fixture_path
        path.write_text(
            'package AMS.MEL.RF.Qualification_Probe is\n'
            '   subtype Undocumented_Count is Natural;\n'
            '   function Undocumented_Value (Input : Natural) return Natural;\n'
            'end AMS.MEL.RF.Qualification_Probe;\n')
        # GNATdoc's native callable snippet is the declaration profile, not an
        # expression-function body. Use an ordinary declaration and provide the
        # implementation in a separate, fixture-owned body. Do not relax the
        # independent native signature or coverage checks for this test.
        body = path.with_suffix('.adb')
        self.assertFalse(body.exists())
        body.write_text(
            'package body AMS.MEL.RF.Qualification_Probe is\n'
            '   function Undocumented_Value (Input : Natural) return Natural is\n'
            '   begin\n'
            '      return Input;\n'
            '   end Undocumented_Value;\n'
            'end AMS.MEL.RF.Qualification_Probe;\n')
        subprocess.run(['git', '-C', str(repo), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Documentation Test',
                        '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'undocumented addition'], check=True)
        site, report, references = epoch.generate(
            repo, 'HEAD', directory / 'export', self.prefix, directory / 'generation.log')
        self.assertTrue(site.is_dir())
        gaps = [e for e in report['elements'] if not e['documented']]
        for kind, name in (('subtype', 'Undocumented_Count'), ('function', 'Undocumented_Value')):
            matches = [e for e in gaps if e['package'] == 'AMS.MEL.RF.Qualification_Probe'
                       and e['kind'] == kind and f'.{name}:' in e['identity']]
            self.assertEqual(len(matches), 1)
        self.assertIn('Undocumented_Count', (directory / 'export/obj/docs/gnatdoc.log').read_text())


if __name__ == '__main__':
    unittest.main()
