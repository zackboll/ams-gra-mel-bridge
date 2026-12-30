"""Git replays and fail-closed controls for independently reviewed source units."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_mel_api_coverage as checker
import freeze_mel_source_scopes as freeze
import mel_cmake_scopes as cmake
import mel_changes as changes
import mel_delta as delta
import mel_native_scopes as native
import mel_reports as reports
import mel_scoped_migration as migration
import mel_scopes as scopes
from mel_inventory import ROOT, ir, sha
from mel_reconciliation import export_base


CMAKE = 'native/CMakeLists.txt'
MOCK = 'native/tests/mock_provider.cpp'
ABI = 'native/include/ams_mel/abi.h'
ADA = 'ada/src/ams-mel_c_api.ads'
MOCK_PR = ('4dc0e5ba7b38e0f10fe705d2c61c3bf657310666',
           '4c11107733664c60c07b1ce33dba5be32a6331e4',
           'a5ee96913623101f2424023926493d9593d38be4',
           '63ea7b2cfd2a657c27e6b5637e6d44cc5db11a80')
CMAKE_PR = ('111f16f83c82def1054195770ec60afc9e60950b',
            'a745e2dde676aba9b0fb00db70a17323dff60df7',
            '8b29a198ecbacb4f7699e6d6fb9537c4001b215b',
            '849e12b4dd8a59b30f64aa9aa93db705816640a9')
SCHEDULING_367 = 'dc902961d94408ee78496fcb71a7337a6d25e23e'


def units(path, text):
    return scopes.hashes(scopes.scoped_parts(path, text))


def reviewed_snapshot(root, revision, paths):
    """Apply the production mechanism to a historical, pre-adoption fork."""
    data = freeze.inventory(ROOT, revision)
    data['paths'] = {path: data['paths'][path] for path in paths}
    manifest = freeze.render(data).encode()
    path = root / migration.FILE
    path.write_bytes(manifest)
    return patch.object(migration, 'PIN', sha(manifest))


def merge_tree(left, right):
    return freeze.git(ROOT, 'merge-tree', '--write-tree', left, right).decode().strip()


def ported_commit(repo, revision, records, index):
    def git(*args, data=None):
        return subprocess.check_output(['git', '--no-replace-objects', '-C', repo,
                                        '-c', 'user.name=Coverage Replay', '-c', 'user.email=replay@example.invalid',
                                        '-c', 'commit.gpgsign=false', *args], input=data,
                                       env={**os.environ, 'GIT_INDEX_FILE': str(index)}).decode().strip()

    git('read-tree', revision)
    for path, value in records.items():
        blob = git('hash-object', '-w', '--stdin', data=value)
        git('update-index', '--add', '--cacheinfo', f'100644,{blob},{path.as_posix()}')
    return git('commit-tree', git('write-tree'), '-p', revision, '-m', 'Fixture: install lane-local inputs')


def read_report(root):
    records, _, layers, tasks = checker.validate(root)
    return reports.ledger(records, layers), tasks


class Extractors(unittest.TestCase):
    def test_native_registration_include_context(self):
        rf, ir_path = cmake.REGISTRATION_PATHS
        rf_test = 'add_test(NAME fixture_rf COMMAND test_rf_job)\n'
        ir_test = 'add_test(NAME fixture_ir COMMAND test_ir_track_update)\n'
        fragments = {rf: rf_test, ir_path: ir_test}
        main = ('if(AMS_MEL_BUILD_TESTS)\ninclude(tests/cmake/rf.cmake)\n'
                'include(tests/cmake/ir.cmake)\nendif()\n')

        def extract(source=main, files=fragments):
            return scopes.hashes(scopes.scoped_parts(CMAKE, source, read=files.__getitem__))

        baseline = units(CMAKE, 'if(AMS_MEL_BUILD_TESTS)\n'+rf_test+ir_test+'endif()\n')
        current = extract()
        self.assertNotEqual(current['@cmake-context'], baseline['@cmake-context'])
        self.assertEqual({k: v for k, v in current.items() if k != '@cmake-context'},
                         {k: v for k, v in baseline.items() if k != '@cmake-context'})

        extra = 'add_test(NAME fixture_extra COMMAND test_ir_track_update)\n'
        after = extract(files={**fragments, ir_path: ir_test+extra})
        self.assertIn('cmake.test.fixture_extra', after)
        del after['cmake.test.fixture_extra']
        self.assertEqual(after, current)
        with self.assertRaisesRegex(ValueError, 'duplicate CMake test registration'):
            extract(files={**fragments, rf: rf_test+ir_test})
        with self.assertRaisesRegex(ValueError, 'non-registration context'):
            extract(files={**fragments, ir_path: 'add_compile_options(-w)\n'})
        with self.assertRaisesRegex(ValueError, 'missing or reordered registration includes'):
            extract(main.replace('include(tests/cmake/ir.cmake)', ''))

    def test_cmake_registration_context_and_duplication(self):
        base = ('if(AMS_MEL_BUILD_TESTS)\n    add_executable(test_a tests/a.c)\n'
                '    foreach(case IN ITEMS one two)\n        add_test(NAME a_${case} COMMAND test_a ${case})\n'
                '        set_tests_properties(a_${case} PROPERTIES TIMEOUT 15)\n    endforeach()\nendif()\n')
        added = '    add_executable(test_b tests/b.c)\n    add_test(NAME b COMMAND test_b)\n'
        before = units(CMAKE, base)
        after = units(CMAKE, base.replace('endif()', added+'endif()'))
        self.assertEqual(before, {key: after[key] for key in before})
        item = 'cmake.test.a_${case}'
        for old, new in (('one two', 'one three'), ('15', '30'), ('BUILD_TESTS', 'OTHER_TESTS')):
            self.assertNotEqual(before[item], units(CMAKE, base.replace(old, new))[item])
        with self.assertRaisesRegex(ValueError, 'duplicate CMake test'):
            units(CMAKE, base.replace('        set_tests_properties',
                                      '        add_test(NAME a_${case} COMMAND wrong)\n        set_tests_properties'))
        with self.assertRaisesRegex(ValueError, 'unclosed CMake block'):
            units(CMAKE, base.replace('endif()', ''))

    def test_mock_keeps_owner_and_complete_class(self):
        base = 'namespace a {\nclass Mock { public: int fn() { return 1; } };\n}\n'
        before = units(MOCK, base)
        item = 'mock:namespace a.Mock'
        self.assertNotIn(item, units(MOCK, base.replace('namespace a', 'namespace b')))
        for changed in (base.replace('return 1', 'return 2'), base.replace('public:', 'private:')):
            self.assertNotEqual(before[item], units(MOCK, changed)[item])
        self.assertEqual(before[item], units(MOCK, base+'struct Other { int value; };\n')[item])
        with self.assertRaisesRegex(ValueError, 'ambiguous or overlapping'):
            units(MOCK, base + base)
        with self.assertRaisesRegex(ValueError, 'mock-provider directive'):
            units(MOCK, '#if SWITCH\n'+base+'#endif\n')

    def test_health_fragment_keeps_mock_units_and_shared_state(self):
        include = native.HEALTH_INCLUDE
        parent = ('namespace {\nclass MockC2Channel {};\n#undef C2_UNSUPPORTED_CALLBACK\n\n'
                  +include+'\nirmel::InstrumentationReport rich_instrumentation_report() {}\n}\n')
        fragment = ('void rich_mfa_status() {}\nvoid rich_subsystem_status() {}\n'
                    'void security_record() {}\nstd::function<void()> emit_lf;\n'
                    'extern "C" void mock_emit_lf() {}\nclass MockHealthStatusChannel {};\n')

        def extract(source=parent, child=fragment):
            return scopes.hashes(scopes.scoped_parts(MOCK, source,
                                 read={native.HEALTH_FRAGMENT: child}.__getitem__))

        before = units(MOCK, parent.replace(include, fragment))
        after = extract()
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual({key for key in after if before[key] != after[key]}, {'@mock-context'})
        self.assertNotEqual(after['@mock-context'], extract(parent.replace('namespace {',
                                                    'namespace {\nint shared = 1;'))['@mock-context'])
        edited = extract(child=fragment.replace('class MockHealthStatusChannel {};',
                                                'class MockHealthStatusChannel { int changed; };'))
        self.assertEqual({key for key in after if edited[key] != after[key]},
                         {'mock:namespace.MockHealthStatusChannel'})
        cases = (
            (parent, fragment.replace('class MockHealthStatusChannel {};\n', ''), 'missing HealthStatus'),
            (parent, fragment+'class MockHealthStatusChannel {};\n', 'duplicate HealthStatus'),
            (parent.replace('class MockC2Channel {};', 'class MockC2Channel {};\nvoid mock_emit_lf() {}'),
             fragment, 'ambiguous or overlapping'),
            (parent.replace(include, include*2), fragment, 'duplicate HealthStatus fragment include'),
            (parent.replace(include, '#include "mock_ir/other.inc"\n'), fragment, 'unsupported mock-provider include'),
            (include+parent.replace(include, ''), fragment, 'misplaced'),
            (parent.replace('namespace {', 'namespace other {'), fragment, 'misplaced'),
            (parent, fragment+'#include "other.h"\n', 'unsupported directive'),
            (parent, fragment+'#line 1\n', 'unsupported directive'),
            (parent, fragment.replace('mock_emit_lf() {}', 'mock_emit_lf() { (void)__FILE__; }'), 'source context'),
            (parent, fragment+'int extra_global = 1;\n', 'trailing context'),
            (parent, fragment+'struct Extra { inline static int value = 1; };\n', 'unexpected or reordered'),
            (parent, fragment.replace('void rich_mfa_status() {}\nvoid rich_subsystem_status() {}',
                                      'void rich_subsystem_status() {}\nvoid rich_mfa_status() {}'),
             'unexpected or reordered'),
        )
        for source, child, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                extract(source, child)
        with self.assertRaisesRegex(ValueError, 'missing HealthStatus fragment'):
            scopes.scoped_parts(MOCK, parent, read={}.__getitem__)

    def test_c_and_ada_declarations(self):
        c = freeze.blob(ROOT, CMAKE_PR[0], ABI).decode()
        ada = freeze.blob(ROOT, CMAKE_PR[0], ADA).decode()
        for path, base, key, added, old, new in (
                (ABI, c, 'cabi:ams_mel_get_abi_version', 'typedef uint32_t ams_mel_other_t;\n',
                 'ams_mel_get_abi_version(', 'ams_mel_get_abi_version(\n    uint32_t extra, '),
                (ADA, ada, 'ada-decl:ir_buffer_open', '   type Unrelated is new Interfaces.Unsigned_32;\n',
                 'ams_mel_ir_buffer_open"', 'ams_mel_other_buffer_open"')):
            with self.subTest(path=path):
                before = units(path, base)
                index = base.index('typedef int32_t') if path == ABI else base.index('end AMS.MEL_C_API;')
                self.assertEqual(before, {k: v for k, v in units(path, base[:index]+added+base[index:]).items()
                                          if k in before})
                self.assertNotEqual(before[key], units(path, base.replace(old, new))[key])

    def test_same_unit_needs_explicit_lineage_and_affected_union(self):
        key = CMAKE, 'cmake.target.test_a'
        a = dict(predecessors=['baseline'], affected=['id-a'], sha256='a'*64)
        b = dict(predecessors=['baseline'], affected=['id-b'], sha256='a'*64)
        both = dict(a=a, b=b)
        self.assertEqual(changes.tip(key, both, retain_affected=True), a['sha256'])
        successor = dict(predecessors=['a'], affected=['id-a', 'id-b'], sha256='b'*64)
        with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence'):
            changes.tip(key, dict(both, c=successor), retain_affected=True)
        successor['predecessors'].append('b')
        successor['affected'].remove('id-a')
        with self.assertRaisesRegex(ir.Invalid, 'omits previously affected IDs'):
            changes.tip(key, dict(both, c=successor), retain_affected=True)
        successor['affected'].append('id-a')
        self.assertEqual(changes.tip(key, dict(both, c=successor), retain_affected=True), successor['sha256'])

    def test_no_unapproved_legacy_or_scope_inventory_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / migration.FILE
            path.parent.mkdir(parents=True)
            original = dict(task='original', sources=[dict(path=CMAKE, unit='file')])
            data = dict(paths={CMAKE: dict(tasks={'original': migration.record_hash(original)})})
            path.write_text(json.dumps(data))
            with patch.object(migration, 'PIN', sha(path.read_bytes())):
                migration.preserve(root, {'original': original})
                for tasks in ({}, {'original': dict(original, reason='changed')},
                              {'original': original, 'second': dict(original, task='second')}):
                    with self.assertRaisesRegex(ir.Invalid, 'whole-file evidence after scope adoption'):
                        migration.preserve(root, tasks)
                path.unlink()
                with self.assertRaisesRegex(ir.Invalid, 'immutable composable source baseline'):
                    migration.read(root)
                path.write_text('{}')
                with self.assertRaisesRegex(ir.Invalid, 'immutable composable source baseline'):
                    migration.read(root)


class HistoricalReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            history = delta.git('rev-parse', '--is-shallow-repository') == 'false'
        except subprocess.CalledProcessError:
            history = False
        if not history:
            raise unittest.SkipTest('historical source replays require full Git history')

    def replay(self, revisions, paths, ledger_sha256):
        base, left, right, old_merge = revisions
        names = lambda prior, current: set(current) - set(prior)
        merged = merge_tree(left, right)
        self.assertEqual(merged, delta.git('rev-parse', old_merge+'^{tree}'))
        self.assertEqual(merged, merge_tree(right, left))
        with tempfile.TemporaryDirectory() as directory:
            top = Path(directory).resolve()
            roots = {revision: top / label for revision, label in
                     ((base, 'base'), (left, 'left'), (right, 'right'), (merged, 'legacy-merge'))}
            for revision, root in roots.items():
                root.mkdir()
                export_base(ROOT, revision, root)
            baseline, prior = migration.validate_historical(read_report, roots[base])
            positive = [migration.validate_historical(read_report, roots[r]) for r in (left, right)]
            with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence.*'+paths[0]):
                migration.validate_historical(read_report, roots[merged])

            # Port only the unmerged proposal's evidence entries in disposable
            # branches; use each lane's own reviewed source as the input. Never
            # fingerprint the merged result to make it pass the scoped checks.
            def port(revision, root, reviewed):
                current = changes.read(root / changes.CHANGES)
                additions = names(prior, current)
                for path in paths:
                    a = units(path, freeze.blob(ROOT, base, path).decode())
                    b = units(path, freeze.blob(ROOT, revision, path).decode())
                    self.assertFalse(a.keys() - b.keys())
                    changed = {u: digest for u, digest in b.items() if a.get(u) != digest}
                    owners = {name: [s for s in reviewed[name]['sources'] if s['path'] == path]
                              for name in additions}
                    owners = {name: s[0] for name, s in owners.items() if s}
                    if not owners:
                        self.assertFalse(changed)
                        continue
                    _, tips = changes.lineage((path, 'file'), {
                        name: next(s for s in item['sources'] if s['path'] == path)
                        for name, item in reviewed.items() if any(s['path'] == path for s in item['sources'])})
                    owner, = tips & owners.keys()
                    self.assertEqual(owners[owner]['sha256'], sha(freeze.blob(ROOT, revision, path)))
                    for name in owners:
                        current[name]['sources'].remove(owners[name])
                    current[owner]['sources'].extend(dict(path=path, unit=unit, sha256=digest,
                                                           predecessors=['baseline'], affected=owners[owner]['affected'])
                                                      for unit, digest in sorted(changed.items()))
                for file in (root / changes.CHANGES).rglob('*.json'):
                    if file.stem in additions:
                        file.write_text(json.dumps(current[file.stem], indent=2)+'\n')
                return additions

            lane_outputs = []
            for revision, (reviewed_ledger, reviewed) in zip((left, right), positive):
                root = roots[revision]
                additions = port(revision, root, reviewed)
                with reviewed_snapshot(root, base, paths):
                    actual, _ = read_report(root)
                self.assertEqual(actual, reviewed_ledger)
                lane_outputs.append({file.relative_to(root): file.read_bytes()
                                     for file in (root / changes.CHANGES).rglob('*.json') if file.stem in additions})
            self.assertFalse(lane_outputs[0].keys() & lane_outputs[1].keys())

            repo = top / 'git'
            subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', ROOT, repo], check=True)
            a, b = [ported_commit(repo, rev, output, top / ('index-'+str(i)))
                    for i, (rev, output) in enumerate(zip((left, right), lane_outputs))]
            after = freeze.git(repo, 'merge-tree', '--write-tree', a, b).decode().strip()
            reverse = freeze.git(repo, 'merge-tree', '--write-tree', b, a).decode().strip()
            self.assertEqual(after, reverse)
            diff = freeze.git(repo, 'diff', '--name-only', merged, after).decode().splitlines()
            self.assertTrue(set(diff) <= {str(path) for lane in lane_outputs for path in lane})
            root = top / 'scoped-merge'
            root.mkdir()
            export_base(repo, after, root)
            with reviewed_snapshot(root, base, paths):
                combined, task_set = read_report(root)
                self.assertEqual(set(task_set), set(prior) | names(prior, positive[0][1]) | names(prior, positive[1][1]))
                expected = {delta.event_key(c): c for ledger, _ in positive
                            for c in delta.delta(baseline, ledger)['changes']}
                actual = delta.delta(baseline, combined)
                self.assertEqual({delta.event_key(c): c for c in actual['changes']}, expected)
                self.assertEqual(actual['stats']['denominator_changes'], 0)
                self.assertEqual(actual['stats']['exclusion_changes'], 0)
                self.assertEqual(checker.digest(combined), ledger_sha256)
                if paths[0] == MOCK:
                    self.negative(root, lane_outputs, paths[0])

                print(f'{old_merge}: original tree {merged}; scoped replay tree {after}; '
                      f'{len(expected)} exact decision/rollup events; ledger {checker.digest(combined)}')

    def negative(self, root, lanes, path):
        task_path, = lanes[0].keys()
        task_file = root / task_path
        reviewed = task_file.read_bytes()
        task = json.loads(reviewed)
        selected = next(s for s in task['sources'] if s['path'] == path)
        raw = (root / path).read_text()
        self.assertIn('record("channel_detach_failed");', raw)
        (root / path).write_text(raw.replace('record("channel_detach_failed");', 'record("changed_review");', 1))
        with self.assertRaisesRegex(ir.Invalid, 'composable source requires review'):
            read_report(root)
        (root / path).write_text(raw)
        # Every live scoped checkpoint must resolve to a real unit, even if a
        # supplied digest matches some other content.
        typo = dict(selected, unit='mock:absent')
        task['sources'].append(typo)
        task_file.write_text(json.dumps(task))
        with self.assertRaisesRegex(ir.Invalid, r"missing \['mock:absent'\]"):
            read_report(root)
        task['sources'].remove(typo)
        task['sources'].remove(selected)
        task_file.write_text(json.dumps(task))
        with self.assertRaisesRegex(ir.Invalid, 'composable source requires review'):
            read_report(root)
        task_file.write_bytes(reviewed)
        task = json.loads(reviewed)
        task['task'] = 'fixture-contradictory-source'
        task['changes'] = []
        task['sources'] = [dict(selected, sha256='0'*64)]
        conflict = task_file.with_name(task['task']+'.json')
        conflict.write_text(json.dumps(task))
        with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence.*mock:'):
            read_report(root)
        conflict.unlink()

    def test_mock_provider_357_358(self):
        # The full ledger was independently reconstructed by the #359 repair.
        self.replay(MOCK_PR, (MOCK,), 'e6f18a65a4e403493983ebf47cc9b19b6fb856f38c7cda4699b6a8607d153304')

    def test_cmake_362_364(self):
        self.replay(CMAKE_PR, (CMAKE, ABI, ADA), '9ae4f2fd82985ea195997a282779a02978c4cff8ce6b01a2e1ecb260b6080525')

    def test_reproducible_pinned_inventory(self):
        self.assertEqual(freeze.render(freeze.inventory(ROOT, freeze.BASE)).encode(),
                         (ROOT / migration.FILE).read_bytes())

    def test_independent_cmake_successors_of_repaired_main(self):
        # Use the real adoption snapshot and #366's original records. Create
        # two source-only proposals independently, not from the merged bytes.
        # This fixture checks evidence composition, not CMake runtime behavior.
        raw = freeze.blob(ROOT, freeze.BASE, CMAKE)
        repair = delta.reconciliation.CMAKE
        joined_record = freeze.blob(ROOT, freeze.BASE, repair.path)
        affected = 'ir:operation:ams::iface::irmel::Control::detachChannel(std::shared_ptr<Channel>)'
        self.assertIn(affected, json.loads(joined_record)['sources'][0]['affected'])
        before = units(CMAKE, raw.decode())
        with tempfile.TemporaryDirectory() as directory:
            top = Path(directory).resolve()
            repo = top / 'git'
            subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', ROOT, repo], check=True)

            def commit(revision, files):
                return ported_commit(repo, revision, files, top / 'index')

            def checkout(revision):
                delta.git('checkout', '-q', '--detach', revision, root=repo)

            adoption = commit(freeze.BASE, {Path(migration.FILE): (ROOT / migration.FILE).read_bytes()})
            checkout(adoption)
            original, original_tasks = read_report(repo)
            heads, new_records = [], {}
            for family, timeout in (('c2', 61), ('instrumentation', 62)):
                name = 'fixture-cmake-'+family
                test = f'ir_{family}_detach_result_${{case}}'
                old = f'set_tests_properties({test} PROPERTIES TIMEOUT 60)'.encode()
                self.assertEqual(raw.count(old), 1)
                modified = raw.replace(old, old.replace(b'60)', f'{timeout})'.encode()))
                after = units(CMAKE, modified.decode())
                unit = 'cmake.test.'+test
                self.assertEqual(before.keys(), after.keys())
                self.assertEqual({key for key in after if after[key] != before[key]}, {unit})
                note = f'docs/{name}.md'
                record = dict(task=name, reason=f'Change only the {family} regression timeout.', evidence=note,
                              qualification='Fixture-only lexical review; no runtime qualification.', changes=[],
                              sources=[dict(path=CMAKE, unit=unit, sha256=after[unit],
                                            predecessors=['baseline'], affected=[affected])])
                task = repair.path.with_name(name+'.json')
                new_records[task] = (json.dumps(record)+'\n').encode()
                head = commit(adoption, {Path(CMAKE): modified, Path(note): b'# Fixture-only lexical review\n',
                                         task: new_records[task]})
                heads.append(head)
                checkout(head)
                self.assertEqual(read_report(repo), (original, dict(original_tasks, **{name: record})))

            merged = [freeze.git(repo, 'merge-tree', '--write-tree', *order).decode().strip()
                      for order in (heads, heads[::-1])]
            self.assertEqual(*merged)
            for base, head in (heads, heads[::-1]):
                synthetic = delta.git('-c', 'user.name=Coverage Replay', '-c', 'user.email=replay@example.invalid',
                                      '-c', 'commit.gpgsign=false', 'commit-tree', merged[0],
                                      '-p', base, '-p', head, '-m', 'Fixture: synthetic PR merge', root=repo)
                checkout(synthetic)
                records, legacy, layers, tasks = checker.validate(repo)
                self.assertEqual(set(tasks) - set(original_tasks), {path.stem for path in new_records})
                for path, value in {repair.path: joined_record, **new_records}.items():
                    self.assertEqual((repo / path).read_bytes(), value)
                self.assertEqual({name: tasks[name] for name in original_tasks}, original_tasks)
                _, _, old = delta.baseline(repo, base, head, synthetic, '1', 'pull_request',
                                           (records, legacy, tasks))
                self.assertEqual(old, original)
                current = reports.ledger(records, layers)
                self.assertEqual(current, old)
                result = delta.delta(old, current)
                self.assertFalse(result['changes'])
                self.assertFalse(any(result['stats'].values()))

            # A clean text merge does not authorize either lane's source on
            # its own; omitting one checkpoint must still reject the result.
            (repo / next(iter(new_records))).unlink()
            with self.assertRaisesRegex(ir.Invalid, 'composable source requires review.*ir_c2_detach_result'):
                read_report(repo)

    def test_scheduling_367_source_groups_are_independent(self):
        # #367 was open at the time of this investigation, so do not require
        # its Git object in every full clone. The named revision is a separate
        # optional replay, not part of any live coverage floor.
        try:
            freeze.git(ROOT, 'cat-file', '-e', SCHEDULING_367+'^{commit}')
        except subprocess.CalledProcessError:
            self.skipTest('fetch the inspected #367 head for this optional replay')
        base = '9b078ec6204786c38ef1fff1444beffc30eec4ae'
        one = units(CMAKE, freeze.blob(ROOT, base, CMAKE).decode())
        two = units(CMAKE, freeze.blob(ROOT, SCHEDULING_367, CMAKE).decode())
        self.assertEqual(one.keys() - two.keys(), set())
        self.assertEqual({key for key, digest in two.items() if one.get(key) != digest}, {
            'cmake.target.test_ir_scheduling_detach_result',
            'cmake.test.ir_scheduling_detach_result_${case}',
            'cmake.test.comms_metadata_${case}',
        })
