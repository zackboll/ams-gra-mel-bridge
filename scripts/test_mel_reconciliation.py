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
from mel_inventory import ROOT, ir, sha

def has_history():
    try:
        return delta.git('rev-parse', '--is-shallow-repository') == 'false'
    except subprocess.CalledProcessError:
        return False


@unittest.skipUnless(has_history(), 'immutable integration fixture requires Git history')
class ExactBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use immutable proposal/baseline objects even when future features add
        # records or change the mock. Never rewrite the real checkout.
        cls.prior = {Path(path).stem: json.loads(repair.blob(ROOT, repair.BASE, path))
                     for path in delta.git('ls-tree', '-r', '--name-only', repair.BASE, '--',
                                           str(changes.CHANGES)).splitlines()}
        cls.joined = repair.blob(ROOT, 'HEAD', repair.JOIN_PATH)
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
            repair.baseline_rows(ROOT, repair.BASE, 'HEAD',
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
        (root / self.join['evidence']).write_bytes(repair.blob(ROOT, 'HEAD', self.join['evidence']))
        # The fixture child contains only the source-only join and its note,
        # regardless of how far the real checkout has advanced.
        delta.git('add', '-A', root=root)
        delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                  '-c', 'commit.gpgsign=false', 'commit', '-qm', 'source-only join', root=root)
        return root

    def test_wrong_baseline_tree_and_record_are_refused(self):
        with self.assertRaisesRegex(ir.Invalid, 'baseline identity'):
            repair.check_objects(ROOT, 'HEAD', 'HEAD')
        with patch.object(repair, 'TREE', '0' * 40), self.assertRaisesRegex(ir.Invalid, 'baseline identity'):
            repair.check_objects(ROOT, repair.BASE, 'HEAD')
        with patch.object(repair, 'JOIN_SHA', '0' * 64), self.assertRaisesRegex(ir.Invalid, 'record changed'):
            repair.check_objects(ROOT, repair.BASE, 'HEAD')

    def test_exact_delta_runs_full_strict_validation_of_repaired_snapshot(self):
        root = self.fixture()
        records, legacy, layers, tasks = checker.validate(root)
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
class ExactCmakeBase(unittest.TestCase):
    def test_only_pinned_join_is_added_to_the_old_snapshot(self):
        base = repair.CMAKE_BASE
        policy = repair.CMAKE
        records, legacy, layers, tasks = checker.validate()
        prior = set(delta.reviews(base))
        tasks = {name: tasks[name] for name in prior | {policy.join, policy.companion}}
        with self.assertRaisesRegex(ir.Invalid, 'requires exactly the pinned'):
            repair.cmake_baseline_rows(ROOT, base, 'HEAD', dict(tasks, other={}), prior)
        wrong = copy.deepcopy(tasks)
        wrong[policy.companion]['changes'][0]['id'] = 'unrelated'
        with self.assertRaisesRegex(ir.Invalid, 'unrelated exact-base'):
            repair.cmake_baseline_rows(ROOT, base, 'HEAD', wrong, prior)
        earlier = repair.cmake_baseline_rows(ROOT, base, 'HEAD', tasks, prior)
        # Later work may add decisions. Compare this task's rows, independently
        # of unrelated future decisions in the real checkout.
        current = reports.ledger(records, layers)
        for layer, key in policy.changed:
            self.assertEqual(earlier[key]['status'][layer], 'partial' if key.endswith('::IRSTTrackReport') else 'unverified')
            self.assertEqual(current[key]['status'][layer], 'complete')
