"""Exercise the exact Git baseline and adversarial source-join inputs."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_delta as delta
import mel_reconciliation as repair
import mel_reports as reports
import mel_scoped_migration as scoped_migration
import mel_scopes
from mel_inventory import ROOT, ir, sha

def has_history():
    try:
        return delta.git('rev-parse', '--is-shallow-repository') == 'false'
    except subprocess.CalledProcessError:
        return False


@unittest.skipUnless(has_history(), 'immutable integration fixture requires Git history')
class TrackBase(unittest.TestCase):
    REVIEWED = '98b9a6de4718cfdaabe6033d175913043990e9b6'

    def test_reconstruct_only_pinned_track_source_scope(self):
        base = repair.TRACK_BASE
        prior = {name: json.loads(repair.blob(ROOT, base, changes.CHANGES / directory / (name+'.json')))
                 for name, (directory, _, _) in repair.TRACK_REVIEWS.items()}
        path, _ = repair.TRACK_KEY
        source = repair.blob(ROOT, self.REVIEWED, path)
        review = json.loads(repair.blob(ROOT, self.REVIEWED,
                                      changes.CHANGES / 'ada/ir' / (repair.TRACK_FIX+'.json')))
        patch_source = next(s for s in review['sources'] if (s['path'], s['unit']) == repair.TRACK_KEY)
        proposal = {repair.TRACK_FIX: review}
        original_read = Path.read_text

        def replay(path_obj, *args, **kwargs):
            return source.decode() if path_obj == ROOT / path else original_read(path_obj, *args, **kwargs)

        with patch.object(Path, 'read_text', replay):
            result = repair.track_baseline_tasks(ROOT, base, prior, proposal)
            self.assertEqual(result, {**prior, repair.TRACK_FIX: dict(review, changes=[], sources=[patch_source])})
            for field, wrong, diagnostic in (
                ('predecessors', ['irmel-ada-056f'], 'all and only pinned live tips'),
                ('affected', patch_source['affected'][:-1], 'exact union of affected IDs'),
                ('sha256', '0'*64, 'reconciliation source fingerprint mismatch'),
            ):
                edited = dict(review, sources=[{**patch_source, field: wrong}])
                with self.subTest(field=field), self.assertRaisesRegex(ir.Invalid, diagnostic):
                    repair.track_baseline_tasks(ROOT, base, prior, {repair.TRACK_FIX: edited})
            forged = {**prior, 'irmel-ada-056f': dict(prior['irmel-ada-056f'], reason='Forged historical review')}
            with self.assertRaisesRegex(ir.Invalid, 'historical Track review changed: irmel-ada-056f'):
                repair.track_baseline_tasks(ROOT, base, forged, proposal)
            with self.assertRaisesRegex(ir.Invalid, 'unexpected Track reconciliation baseline'):
                repair.track_baseline_tasks(ROOT, base+'^', prior, proposal)


@unittest.skipUnless(has_history(), 'immutable integration fixture requires Git history')
class ExactBase(unittest.TestCase):
    REVIEWED = '38d08342a297a0feadd69572a30714aa9e707947'

    @classmethod
    def setUpClass(cls):
        # Use immutable proposal/baseline objects even when future features add
        # records or change the mock. Never rewrite the real checkout.
        cls.prior = {Path(path).stem: json.loads(repair.blob(ROOT, repair.BASE, path))
                     for path in delta.git('ls-tree', '-r', '--name-only', repair.BASE, '--',
                                           str(changes.CHANGES)).splitlines()}
        cls.joined = repair.blob(ROOT, cls.REVIEWED, repair.JOIN_PATH)
        cls.join = json.loads(cls.joined)
        cls.reviewed = {name: sha(repair.blob(ROOT, ref, repair.SOURCE))
                        for name, (ref, _) in repair.REVIEWS.items()}

    def test_join_scope_is_exact(self):
        repair.validate_join(self.prior, self.join, repair.SOURCE_SHA, self.reviewed)
        mutations = (
            ('predecessors', ['irmel-ada-056b'], 'live tips'),
            ('predecessors', ['irmel-ada-056b', 'irmel-ada-056b'], 'live tips'),
            ('predecessors', [*repair.REVIEWS, 'irmel-ada-056'], 'live tips'),
            ('affected', self.join['sources'][0]['affected'][:-1], 'exact union'),
            ('affected', [*self.join['sources'][0]['affected'], 'unrelated'], 'exact union'),
            ('sha256', '0' * 64, 'source fingerprint'),
            ('unit', '@context', 'unexpected reconciliation scope'),
        )
        for field, value, message in mutations:
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ir.Invalid, message):
                join = copy.deepcopy(self.join)
                join['sources'][0][field] = value
                repair.validate_join(self.prior, join, repair.SOURCE_SHA, self.reviewed)

    def test_unrelated_join_input_or_decision_is_refused(self):
        for changes_, sources in (([{'id': 'other'}], self.join['sources']),
                                  ([], self.join['sources'] * 2)):
            with self.assertRaisesRegex(ir.Invalid, 'source-only and single-scope'):
                repair.validate_join(self.prior, dict(self.join, changes=changes_, sources=sources),
                                     repair.SOURCE_SHA, self.reviewed)
        with self.assertRaisesRegex(ir.Invalid, 'exactly the baseline tasks'):
            repair.baseline_rows(ROOT, repair.BASE, self.REVIEWED,
                                 dict(self.prior, **{repair.JOIN: self.join, 'extra': {}}), self.prior.keys())

    def test_extra_live_tip_and_forged_review_are_refused(self):
        prior = copy.deepcopy(self.prior)
        source = next(s for s in prior['irmel-ada-056b']['sources']
                      if (s['path'], s['unit']) == repair.KEY)
        with self.assertRaisesRegex(ir.Invalid, 'live tips'):
            repair.validate_join(dict(prior, extra={'sources': [source]}), self.join,
                                 repair.SOURCE_SHA, self.reviewed)
        source['sha256'] = repair.SOURCE_SHA
        with self.assertRaisesRegex(ir.Invalid, 'predecessor source fingerprint'):
            repair.validate_join(prior, self.join, repair.SOURCE_SHA, self.reviewed)

    def fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', ROOT, root], check=True)
        delta.git('checkout', '-q', '--detach', repair.BASE, root=root)
        path = root / repair.JOIN_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.joined)
        (root / self.join['evidence']).write_bytes(repair.blob(ROOT, self.REVIEWED, self.join['evidence']))
        # The fixture child contains only the source-only join and its note,
        # regardless of how far the real checkout has advanced.
        delta.git('add', '-A', root=root)
        delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                  '-c', 'commit.gpgsign=false', 'commit', '-qm', 'source-only join', root=root)
        return root

    def test_wrong_baseline_tree_and_record_are_refused(self):
        with self.assertRaisesRegex(ir.Invalid, 'baseline identity'):
            repair.check_objects(ROOT, self.REVIEWED, self.REVIEWED)
        with patch.object(repair, 'TREE', '0' * 40), self.assertRaisesRegex(ir.Invalid, 'baseline identity'):
            repair.check_objects(ROOT, repair.BASE, self.REVIEWED)
        with patch.object(repair, 'JOIN_SHA', '0' * 64), self.assertRaisesRegex(ir.Invalid, 'record changed'):
            repair.check_objects(ROOT, repair.BASE, self.REVIEWED)

    def test_exact_delta_runs_full_strict_validation_of_repaired_snapshot(self):
        root = self.fixture()
        records, legacy, layers, tasks = scoped_migration.validate_historical(checker.validate, root)
        with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence'):
            changes.resolve(self.prior, records, root)
        with patch.object(repair, 'SOURCE_SHA', '0' * 64), self.assertRaisesRegex(ir.Invalid, 'source fingerprint'):
            repair.check_objects(root, repair.BASE, 'HEAD')
        original = repair.validate_snapshot

        def test_snapshot(old, joined, note, join, reviewed, names):
            # Inject a second historical fault after export, and run the real
            # checker rather than trusting the candidate or the join's hashes.
            path = old / 'native/CMakeLists.txt'
            data = path.read_bytes()
            path.write_bytes(data + b'\n# unrelated historical change\n')
            with self.assertRaisesRegex(ir.Invalid, 'source requires review'):
                original(old, joined, note, join, reviewed, names)
            path.write_bytes(data)
            (old / repair.JOIN_PATH).unlink()
            (old / join['evidence']).unlink()
            return original(old, joined, note, join, reviewed, names)

        head = delta.git('rev-parse', 'HEAD', root=root)
        merge = delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                          '-c', 'commit.gpgsign=false', 'commit-tree',
                          delta.git('rev-parse', 'HEAD^{tree}', root=root), '-p', repair.BASE,
                          '-p', head, '-m', 'hosted merge fixture', root=root)
        delta.git('checkout', '-q', '--detach', merge, root=root)
        with patch.object(repair, 'validate_snapshot', side_effect=test_snapshot):
            base, reference, before = delta.baseline(root, repair.BASE, head, merge, '359',
                                                       'pull_request', (records, legacy, tasks))
        self.assertEqual(base, repair.BASE)
        self.assertEqual(reference, base)
        self.assertEqual(before, reports.ledger(records, layers))


@unittest.skipUnless(has_history(), 'immutable integration fixture requires Git history')
class ExactIrProbeBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = repair.IR_PROBE_BASE
        cls.prior = {Path(path).stem: json.loads(repair.blob(ROOT, base, path))
                     for path in delta.git('ls-tree', '-r', '--name-only', base, '--',
                                           str(changes.CHANGES)).splitlines()}
        cls.join = json.loads((ROOT / repair.IR_PROBE_JOIN_PATH).read_bytes())
        cls.reviewed = {
            (path, unit): {name: mel_scopes.units(path, repair.blob(ROOT, commit, path).decode())[unit]
                           for name, (commit, _) in repair.IR_PROBE_REVIEWS.items()}
            for path, unit in repair.IR_PROBE_SCOPES
        }

    def test_all_and_only_the_two_forks_are_joined(self):
        repair.validate_ir_probe_join(self.prior, self.join, self.reviewed)
        for sources in (self.join['sources'][:1], self.join['sources'][1:],
                        [*self.join['sources'], self.join['sources'][0]]):
            with self.subTest(scopes=len(sources)), self.assertRaisesRegex(ir.Invalid, 'pinned scopes'):
                repair.validate_ir_probe_join(self.prior, {**self.join, 'sources': sources}, self.reviewed)
        with self.assertRaisesRegex(ir.Invalid, 'source-only'):
            repair.validate_ir_probe_join(self.prior, {**self.join, 'changes': [{}]}, self.reviewed)

    def test_each_scope_requires_the_exact_tips_union_and_fingerprint(self):
        for index, source in enumerate(self.join['sources']):
            for field, wrong, message in (
                ('predecessors', source['predecessors'][:1], 'all and only pinned live tips'),
                ('affected', source['affected'][:-1], 'exact union of affected IDs'),
                ('sha256', self.reviewed[source['path'], source['unit']]['irmel-ada-070'],
                 'reconciliation source fingerprint mismatch'),
            ):
                join = copy.deepcopy(self.join)
                join['sources'][index][field] = wrong
                with self.subTest(scope=source['unit'], field=field), self.assertRaisesRegex(ir.Invalid, message):
                    repair.validate_ir_probe_join(self.prior, join, self.reviewed)

    def test_wrong_base_and_unrelated_task_are_refused(self):
        base = repair.IR_PROBE_BASE
        current = {**self.prior, repair.IR_PROBE_JOIN: self.join, 'fixture-unrelated': {}}
        with self.assertRaisesRegex(ir.Invalid, 'baseline identity'):
            repair.ir_probe_baseline_rows(ROOT, base+'^', 'HEAD', current, self.prior.keys())
        with self.assertRaisesRegex(ir.Invalid, 'exactly the baseline tasks and the pinned join'):
            repair.ir_probe_baseline_rows(ROOT, base, 'HEAD', current, self.prior.keys())


@unittest.skipUnless(has_history(), 'immutable integration fixture requires Git history')
class ExactCmakeBase(unittest.TestCase):
    REVIEWED = '6c16f9a3654e9114d90417498f30bf564b12d76f'

    def checkout(self, source, ref):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', source, root], check=True)
        delta.git('checkout', '-q', '--detach', ref, root=root)
        return root

    def commit(self, root, message):
        delta.git('add', '-A', root=root)
        delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                  '-c', 'commit.gpgsign=false', 'commit', '-qm', message, root=root)
        return delta.git('rev-parse', 'HEAD', root=root)

    def integration(self, source):
        base = repair.CMAKE_BASE
        policy = repair.CMAKE
        root = self.checkout(source, base)
        for record in (policy.path, changes.CHANGES / 'rust/ir' / (policy.companion + '.json')):
            data = repair.blob(source, self.REVIEWED, record)
            (root / record).write_bytes(data)
            note = Path(json.loads(data)['evidence'])
            (root / note).write_bytes(repair.blob(source, self.REVIEWED, note))
        # These are the only candidate inputs. The snapshot reconstructed by
        # cmake_baseline_rows will install only the join, not the enum evidence.
        head = self.commit(root, 'pinned CMake join and enum task')
        return root, head, set(delta.reviews(base, root))

    def test_only_pinned_join_is_added_to_the_old_snapshot(self):
        base = repair.CMAKE_BASE
        policy = repair.CMAKE
        root, head, prior = self.integration(ROOT)
        records, _, layers, tasks = scoped_migration.validate_historical(checker.validate, root)
        with self.assertRaisesRegex(ir.Invalid, 'requires exactly the pinned'):
            repair.cmake_baseline_rows(root, base, head, dict(tasks, other={}), prior)
        wrong = copy.deepcopy(tasks)
        wrong[policy.companion]['changes'][0]['id'] = 'unrelated'
        with self.assertRaisesRegex(ir.Invalid, 'unrelated exact-base'):
            repair.cmake_baseline_rows(root, base, head, wrong, prior)
        earlier = repair.cmake_baseline_rows(root, base, head, tasks, prior)
        self.assert_enum_delta(earlier, reports.ledger(records, layers))

    def test_historical_fixture_survives_reviewed_successor(self):
        base = repair.CMAKE_BASE
        policy = repair.CMAKE
        source = self.checkout(ROOT, self.REVIEWED)
        path = source / policy.key[0]
        path.write_bytes(path.read_bytes() + b'\nmessage(VERBOSE "Fixture: later CMake revision")\n')
        join = json.loads(repair.blob(source, self.REVIEWED, policy.path))
        successor = 'fixture-cmake-successor'
        note = 'docs/' + successor + '.md'
        (source / note).write_text('# Fixture-only CMake successor\n')
        record = dict(join, task=successor, evidence=note,
                      reason='Review the later CMake revision without changing coverage decisions.',
                      sources=[dict(join['sources'][0], sha256=sha(path.read_bytes()),
                                    predecessors=[policy.join])])
        (source / policy.path.with_name(successor + '.json')).write_text(json.dumps(record) + '\n')
        later_head = self.commit(source, 'CMake revision with successor evidence')
        records, _, layers, later_tasks = scoped_migration.validate_historical(checker.validate, source)
        later = reports.ledger(records, layers)

        # The exception must still reject the later tree, even if handed only
        # the historical task names (the original regression's mistake).
        prior = set(delta.reviews(base, source))
        with self.assertRaisesRegex(ir.Invalid, 'requires exactly the pinned'):
            repair.cmake_baseline_rows(source, base, later_head, later_tasks, prior)
        del later_tasks[successor]
        with self.assertRaisesRegex(ir.Invalid, 'immutable CMake reconciliation source fingerprint'):
            repair.cmake_baseline_rows(source, base, later_head, later_tasks, prior)

        root, head, prior = self.integration(source)
        tasks = changes.read(root / changes.CHANGES)
        self.assertNotIn(successor, tasks)
        earlier = repair.cmake_baseline_rows(root, base, head, tasks, prior)
        self.assert_enum_delta(earlier, later)

    def assert_enum_delta(self, earlier, current):
        result = delta.delta(earlier, current)
        self.assertEqual({(entry['layer'], entry['id']) for entry in result['changes']}, repair.CMAKE.changed)
        for entry in result['changes']:
            previous = 'partial' if entry['id'].endswith('::IRSTTrackReport') else 'unverified'
            self.assertEqual(entry['previous']['status'], previous)
            self.assertEqual(entry['proposed']['status'], 'complete')
            self.assertEqual(entry['proposed']['qualification'], 'mock_profile')
