"""Exercise the exact Git baseline and adversarial source-join inputs."""
import copy
from dataclasses import replace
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
from mel_inventory import ROOT, ir, sha

def has_history():
    try:
        return delta.git('rev-parse', '--is-shallow-repository') == 'false'
    except subprocess.CalledProcessError:
        return False


class ExactBaseChecks:
    @classmethod
    def setUpClass(cls):
        # Use immutable proposal/baseline objects even when future features add
        # records or change the mock. Never rewrite the real checkout.
        spec = cls.spec
        cls.prior = {Path(path).stem: json.loads(repair.blob(ROOT, spec.commit, path))
                     for path in delta.git('ls-tree', '-r', '--name-only', spec.commit, '--',
                                           str(changes.CHANGES)).splitlines()}
        cls.joined = repair.blob(ROOT, 'HEAD', spec.join_path)
        cls.join = json.loads(cls.joined)
        cls.reviewed = {path.stem: sha(repair.blob(ROOT, ref, spec.source)) for ref, path in spec.reviews}

    def test_join_scope_is_exact(self):
        repair.validate_join(self.spec, self.prior, self.join, self.reviewed)
        first, second = self.reviewed
        unrelated = 'irmel-ada-056'
        mutations = (
            ('predecessors', [first], 'live tips'),
            ('predecessors', [second], 'live tips'),
            ('predecessors', [first, first], 'live tips'),
            ('predecessors', [first, second, unrelated], 'live tips'),
            ('affected', self.join['sources'][0]['affected'][:-1], 'exact union'),
            ('affected', [*self.join['sources'][0]['affected'], 'unrelated'], 'exact union'),
            ('sha256', '0' * 64, 'source fingerprint'),
            ('unit', '@context', 'unexpected reconciliation scope'),
            ('path', self.unrelated_path, 'unexpected reconciliation scope'),
        )
        for field, value, message in mutations:
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ir.Invalid, message):
                join = copy.deepcopy(self.join)
                join['sources'][0][field] = value
                repair.validate_join(self.spec, self.prior, join, self.reviewed)

    def test_unrelated_join_input_or_decision_is_refused(self):
        for changes_, sources in (([{'id': 'other'}], self.join['sources']),
                                  ([], self.join['sources'] * 2)):
            with self.assertRaisesRegex(ir.Invalid, 'source-only and single-scope'):
                repair.validate_join(self.spec, self.prior, dict(self.join, changes=changes_, sources=sources),
                                     self.reviewed)
        with self.assertRaisesRegex(ir.Invalid, 'exactly the baseline tasks'):
            repair.baseline_rows(ROOT, self.spec.commit, 'HEAD',
                                 dict(self.prior, **{self.spec.join: self.join, 'extra': {}}), self.prior.keys())

    def test_extra_live_tip_and_forged_review_are_refused(self):
        prior = copy.deepcopy(self.prior)
        source = next(s for s in prior[next(iter(self.reviewed))]['sources']
                      if (s['path'], s['unit']) == self.spec.key)
        with self.assertRaisesRegex(ir.Invalid, 'live tips'):
            repair.validate_join(self.spec, dict(prior, extra={'sources': [source]}), self.join, self.reviewed)
        source['sha256'] = self.spec.source_sha
        with self.assertRaisesRegex(ir.Invalid, 'predecessor source fingerprint'):
            repair.validate_join(self.spec, prior, self.join, self.reviewed)

    def fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', ROOT, root], check=True)
        delta.git('checkout', '-q', '--detach', self.spec.commit, root=root)
        path = root / self.spec.join_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.joined)
        (root / self.join['evidence']).write_bytes(repair.blob(ROOT, 'HEAD', self.join['evidence']))
        # The fixture child contains only the source-only join and its note,
        # regardless of how far the real checkout has advanced.
        self.commit(root, 'source-only join')
        return root

    @staticmethod
    def commit(root, message):
        delta.git('add', '-A', root=root)
        delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                  '-c', 'commit.gpgsign=false', 'commit', '-qm', message, root=root)

    def test_wrong_baseline_tree_and_record_are_refused(self):
        with self.assertRaisesRegex(ir.Invalid, 'baseline identity'):
            repair.baseline_rows(ROOT, delta.git('rev-parse', 'HEAD'), 'HEAD', {}, set())
        with self.assertRaisesRegex(ir.Invalid, 'baseline identity'):
            repair.check_objects(replace(self.spec, tree='0' * 40), ROOT, self.spec.commit, 'HEAD')
        with self.assertRaisesRegex(ir.Invalid, 'record changed'):
            repair.check_objects(replace(self.spec, join_sha='0' * 64), ROOT, self.spec.commit, 'HEAD')

    def test_exact_delta_runs_full_strict_validation_of_repaired_snapshot(self):
        root = self.fixture()
        records, legacy, layers, tasks = checker.validate(root)
        with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence'):
            changes.resolve(self.prior, records, root)
        with self.assertRaisesRegex(ir.Invalid, 'source fingerprint'):
            repair.check_objects(replace(self.spec, source_sha='0' * 64), root, self.spec.commit, 'HEAD')
        original = repair.validate_snapshot

        def test_snapshot(spec, old, joined, note, join, reviewed, names):
            # Inject a second historical fault after export, and run the real
            # checker rather than trusting the candidate or the join's hashes.
            self.assertEqual(spec, self.spec)
            path = old / self.unrelated_path
            data = path.read_bytes()
            path.write_bytes(data + b'\n# unrelated historical change\n')
            with self.assertRaisesRegex(ir.Invalid, 'source requires review'):
                original(spec, old, joined, note, join, reviewed, names)
            path.write_bytes(data)
            (old / spec.join_path).unlink()
            (old / join['evidence']).unlink()
            return original(spec, old, joined, note, join, reviewed, names)

        head = delta.git('rev-parse', 'HEAD', root=root)
        merge = delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                          '-c', 'commit.gpgsign=false', 'commit-tree',
                          delta.git('rev-parse', 'HEAD^{tree}', root=root), '-p', self.spec.commit,
                          '-p', head, '-m', 'hosted merge fixture', root=root)
        delta.git('checkout', '-q', '--detach', merge, root=root)
        with patch.object(repair, 'validate_snapshot', side_effect=test_snapshot):
            base, reference, before = delta.baseline(root, self.spec.commit, head, merge, '1',
                                                     'pull_request', (records, legacy, tasks))
        self.assertEqual(base, self.spec.commit)
        self.assertEqual(reference, base)
        self.assertEqual(before, reports.ledger(records, layers))


@unittest.skipUnless(has_history(), 'immutable integration fixture requires Git history')
class MockProviderExactBase(ExactBaseChecks, unittest.TestCase):
    spec = repair.MOCK_PROVIDER
    unrelated_path = 'native/CMakeLists.txt'


@unittest.skipUnless(has_history(), 'immutable integration fixture requires Git history')
class CMakeExactBase(ExactBaseChecks, unittest.TestCase):
    spec = repair.CMAKE
    unrelated_path = 'native/tests/mock_provider.cpp'

    def test_committed_semantic_replacement_is_refused(self):
        root = self.fixture()
        decision = next(change for old in self.prior.values() for change in old['changes'])
        join = dict(self.join, changes=[decision])
        (root / self.spec.join_path).write_text(json.dumps(join) + '\n')
        self.commit(root, 'replacement join with a semantic decision')
        with self.assertRaisesRegex(ir.Invalid, 'record changed'):
            repair.baseline_rows(root, self.spec.commit, 'HEAD', dict(self.prior, **{self.spec.join: join}),
                                 self.prior.keys())

    def test_unrelated_evidence_conflict_is_not_repaired(self):
        spec = self.spec
        with tempfile.TemporaryDirectory() as directory:
            old = Path(directory)
            repair.export_base(ROOT, spec.commit, old)
            prior = copy.deepcopy(self.prior)
            owner = next(name for name, task in prior.items() if any(
                (scope['path'], scope['unit']) == (self.unrelated_path, 'file') for scope in task['sources']))
            scope = next(s for s in prior[owner]['sources']
                         if (s['path'], s['unit']) == (self.unrelated_path, 'file'))
            scope = dict(scope, predecessors=['baseline'], sha256='0' * 64)
            extra = dict(self.join, task='unrelated-fork', sources=[scope])
            path = old / spec.join_path.with_name('unrelated-fork.json')
            path.write_text(json.dumps(extra) + '\n')
            # Simulate a second conflict in an exported baseline. Even after
            # the authorized join resolves CMake, the strict check must fail.
            with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence.*mock_provider'):
                repair.validate_snapshot(spec, old, self.joined, b'Fixture evidence\n', self.join,
                                         self.reviewed, prior.keys() | {extra['task']})

    def test_ordinary_valid_base_does_not_use_reconciliation(self):
        base = 'f844dc2'
        child = '111f16f'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', ROOT, root], check=True)
            delta.git('checkout', '-q', '--detach', child, root=root)
            records, legacy, layers, tasks = checker.validate(root)
            with patch.object(repair, 'baseline_rows', side_effect=AssertionError('unexpected reconciliation')):
                actual, reference, before = delta.baseline(root, base, inventory=(records, legacy, tasks))
            self.assertEqual(actual, delta.git('rev-parse', base, root=root))
            self.assertEqual(reference, actual)
            with tempfile.TemporaryDirectory() as snapshot:
                repair.export_base(root, actual, snapshot)
                old_records, _, old_layers, _ = checker.validate(Path(snapshot))
            self.assertEqual(before, reports.ledger(old_records, old_layers))
            self.assertTrue(delta.delta(before, reports.ledger(records, layers))['changes'])
