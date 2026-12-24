"""Inventory and failure propagation controls for the Bootstrap policy gate."""

from collections import Counter
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
from unittest.mock import patch

import mel_policy as policy


class Assignment(unittest.TestCase):
    def test_every_discovered_case_is_assigned_once(self):
        cases = policy.discover()
        sequential, _ = policy.expected(cases, 1)
        self.assertEqual(sequential[0], [case.id() for case in cases])
        for count in (2, 4, 6, 8):
            with self.subTest(count=count):
                assigned, _ = policy.expected(cases, count)
                self.assertEqual(Counter(x for shard in assigned for x in shard), Counter(sequential[0]))

    def test_ties_and_unknown_timings_are_deterministic(self):
        names = ['test.f', 'test.e', 'test.d', 'test.c', 'test.b', 'test.a']
        weights = {'test.f': 17, 'test.e': 8, 'test.d': 3}
        original = policy.plan(names, 2, weights)
        self.assertEqual(original, policy.plan(list(reversed(names)), 2, weights))
        self.assertEqual(original[0], [['test.f', 'test.e'], ['test.a', 'test.b', 'test.c', 'test.d']])

    def test_invalid_partitions_are_rejected(self):
        names = ['a', 'b']
        for count, shards in ((2, [['a']]), (2, [['a', 'b'], []]), (2, [['a'], ['a']]),
                              (1, [['a']]), (1, [['a', 'c']])):
            with self.subTest(shards=shards), self.assertRaises(ValueError):
                policy.validate_plan(names, shards, count)
        for names, count in (([], 1), (['a', 'a'], 1), (['a'], 0), (['a'], 2)):
            with self.subTest(names=names, count=count), self.assertRaises(ValueError):
                policy.plan(names, count, {})


class Gate(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.identity = dict(commit='fixture', run='12', attempt='2')
        self.bins = [['suite.first'], ['suite.second']]
        self.reports = []
        for index, selected in enumerate(self.bins):
            report = dict(schema=1, identity=self.identity, count=2, index=index, assigned=selected,
                          rows=[dict(id=selected[0], status='success', seconds=1)],
                          unittest_ok=True, tests_run=1, skipped=0)
            self.reports.append(report)
            policy.write_json(self.path(index), report)

    def path(self, index):
        return self.root / f'mel-policy-2-{index}' / 'report.json'

    def aggregate(self):
        policy.aggregate(self.root, self.bins, self.identity)

    def test_complete_set_only(self):
        self.aggregate()
        extra = self.root / 'mel-policy-2-2'
        extra.mkdir()
        with self.assertRaisesRegex(ValueError, 'shard artifacts'):
            self.aggregate()
        extra.rmdir()
        self.path(1).unlink()
        with self.assertRaisesRegex(ValueError, 'artifact layout'):
            self.aggregate()
        self.path(1).parent.rmdir()
        with self.assertRaisesRegex(ValueError, 'shard artifacts'):
            self.aggregate()

    def test_incomplete_duplicate_failed_and_stale_reports(self):
        row, = self.reports[0]['rows']
        for update in (dict(rows=[]), dict(rows=[row, row]), dict(rows=self.reports[1]['rows']),
                       dict(assigned=self.bins[1]), dict(tests_run=0), dict(skipped=1),
                       dict(index=1), dict(count=4), dict(identity=dict(self.identity, attempt='1')),
                       dict(unittest_ok=False), dict(rows=[dict(row, status='not_passed')]),
                       dict(rows=[dict(row, seconds=-1)])):
            with self.subTest(update=update), self.assertRaises(ValueError):
                self.path(0).write_text(json.dumps(dict(self.reports[0], **update)))
                self.aggregate()
        with self.assertRaisesRegex(ValueError, 'duplicate JSON member'):
            self.path(0).write_text('{"index": 0, "index": 1}')
            self.aggregate()

    def test_dependency_results_fail_closed(self):
        jobs = {name: {'result': 'success'} for name in policy.JOBS}
        policy.check_jobs(jobs)
        for name in jobs:
            missing = copy.deepcopy(jobs)
            del missing[name]
            with self.subTest(missing=name), self.assertRaisesRegex(ValueError, 'job dependencies'):
                policy.check_jobs(missing)
            for status in ('failure', 'cancelled', 'skipped', 'pending'):
                with self.subTest(name=name, status=status), self.assertRaisesRegex(ValueError, status):
                    policy.check_jobs(dict(jobs, **{name: {'result': status}}))

    def test_failed_git_replay_reaches_the_aggregate(self):
        import test_mel_composable_sources as sources

        case = sources.HistoricalReplay('test_cmake_362_364')
        self.bins[0] = [case.id()]
        self.path(0).unlink()
        base, _, right, merged = sources.CMAKE_PR
        # Exercise the real historical test and its Git merge command with a
        # missing input. No changes to preserved objects or the historical test.
        revisions = (base, 'absent-policy-test-replay', right, merged)
        with (patch.object(policy, 'identity', return_value=self.identity),
              patch.object(sources, 'CMAKE_PR', revisions)):
            with self.assertRaisesRegex(ValueError, 'failed, skipped'):
                policy.run_shard([case], self.bins, 0, self.path(0))
        self.assertIn('not_passed', self.path(0).read_text())
        with self.assertRaisesRegex(ValueError, 'failed, skipped'):
            self.aggregate()

    def test_warnings_skip_and_class_fixture_failure_are_not_passes(self):
        class Outcomes(unittest.TestCase):
            def test_warning(self):
                warnings.warn('fixture warning')

            @unittest.skip('fixture skip')
            def test_skip(self):
                self.fail('skip was not honored by unittest')

        class BrokenSetup(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                raise RuntimeError('fixture setup error')

            def test_unreached(self):
                self.fail('unreachable')

        with patch.object(policy, 'identity', return_value=self.identity):
            for case in (Outcomes('test_warning'), Outcomes('test_skip'), BrokenSetup('test_unreached')):
                with self.subTest(case=case), self.assertRaises(ValueError):
                    self.path(0).unlink()
                    policy.run_shard([case], [[case.id()]], 0, self.path(0))


class Repository(unittest.TestCase):
    def test_checkout_preserves_live_sources_but_isolates_git_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo, clone = root / 'source', root / 'clone'
            repo.mkdir()
            policy.git(repo, 'init', '-q')
            tracked = repo / 'file'
            tracked.write_text('committed')
            policy.git(repo, 'add', 'file')
            policy.git(repo, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                       '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture')
            tracked.write_text('live')
            (repo / 'untracked').write_text('also live')
            policy.checkout(repo, clone)
            self.assertEqual((clone / 'file').read_text(), 'live')
            self.assertEqual((clone / 'untracked').read_text(), 'also live')
            self.assertEqual(policy.git(clone, 'show', 'HEAD:file'), b'committed')
            (clone / 'file').write_text('private')
            blob = policy.git(clone, 'hash-object', '-w', 'file').decode().strip()
            self.assertEqual(tracked.read_text(), 'live')
            with self.assertRaises(subprocess.CalledProcessError):
                policy.git(repo, 'cat-file', '-e', blob)

    def test_cli_rejects_shallow_history(self):
        command = [sys.executable, '-W', 'error', str(policy.ROOT / 'scripts/mel_policy.py'), 'plan', '--count', '1']
        with tempfile.TemporaryDirectory() as directory:
            # Override only Git's repository discovery, not the script or loader.
            env = {**os.environ, 'GIT_DIR': str(Path(directory) / 'shallow' / '.git')}
            subprocess.run(['git', 'clone', '-q', '--depth=1', policy.ROOT.as_uri(),
                            str(Path(directory) / 'shallow')], check=True)
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('requires a full Git history', result.stderr)
