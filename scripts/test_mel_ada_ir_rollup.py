"""Keep Ada IR reporting policy separate from consumer evidence and qualification."""
from collections import Counter
import copy
import json
from pathlib import Path
import unittest

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_delta as delta
import mel_evidence as evidence
import mel_reports as reports
from mel_inventory import ROOT, inventory, ir, upstream
from test_mel_reconciliation import has_history


class Derivation(unittest.TestCase):
    def test_child_statuses_and_exclusions(self):
        def row(metric, *, owner='Example', domain='ir', reason=''):
            return dict(metric=metric, interface=owner, repository=domain, reason=reason)

        records = dict(owner=row('interface'), method=row('operation'), exposure=row('inherited'),
                       provider=row('operation', reason='Only for providers'),
                       empty=row('interface', owner='Excluded'),
                       excluded=row('operation', owner='Excluded', reason='Only for providers'),
                       other=row('operation', domain='rf'), value=row('representation'),
                       profile=row('acquisition'))
        for direct, inherited, expected in (
                ('complete', 'complete', 'complete'), ('complete', 'partial', 'partial'),
                ('missing', 'complete', 'partial'), ('missing', 'missing', 'missing')):
            with self.subTest(direct=direct, inherited=inherited):
                rows = {key: {'status': 'complete'} for key in records}
                rows.update(owner=dict(status='missing', qualification='not_established'),
                            method=dict(status=direct), exposure=dict(status=inherited),
                            provider=dict(status='provider_only'), excluded=dict(status='provider_only'),
                            other=dict(status='missing'), value=dict(status='partial'),
                            profile=dict(status='missing'))
                before = copy.deepcopy(rows)
                evidence.derive_ada_ir_interfaces(records, rows, {'owner': {'limit': 'profile only'}})
                self.assertEqual(rows.pop('owner'), dict(status=expected, qualification='not_established',
                                                        limit='profile only'))
                self.assertEqual(rows.pop('empty')['status'], 'unverified')
                self.assertEqual(rows, {k: v for k, v in before.items() if k not in ('owner', 'empty')})


@unittest.skipUnless(has_history(), 'exact transition fixture requires Git history')
class Policy(unittest.TestCase):
    BASE = 'c2695eebc2f95e8b1f35d652f59fc92fcc28c01c'
    BASE_LEDGER = '0563d0be0ec983cbf332a9db94104bdbc28cca5a9f1ded9830a4c530015dbdf8'

    @classmethod
    def setUpClass(cls):
        cls.records, cls.legacy = inventory(*upstream(ROOT))
        cls.transition = changes.read(ROOT / changes.CHANGES)[changes.ADA_IR_ROLLUP]
        # Pin this audit to its actual pre-transition records, not future live
        # tasks that may supersede its prose or change child coverage.
        paths = delta.git('ls-tree', '-r', '--name-only', cls.BASE, '--', str(changes.CHANGES)).splitlines()
        cls.prior = {Path(path).stem: json.loads(delta.git('show', f'{cls.BASE}:{path}')) for path in paths}
        cls.tasks = {**cls.prior, changes.ADA_IR_ROLLUP: cls.transition}

    def project(self, tasks):
        layers = evidence.classifications(ROOT, self.records, self.legacy,
                                          *changes.resolve(tasks, self.records, ROOT), historical=True,
                                          derive_ada_ir=changes.ADA_IR_ROLLUP in tasks)
        return reports.ledger(self.records, layers)

    def test_history_and_live_delta(self):
        initial = evidence.classifications(ROOT, self.records, self.legacy, historical=True)
        self.assertEqual(checker.digest(reports.ledger(self.records, initial)), changes.LEDGER_SHA)
        before, after = self.project(self.prior), self.project(self.tasks)
        self.assertEqual(checker.digest(before), self.BASE_LEDGER)
        result = delta.delta(before, after)
        delta.enforce(result, {changes.ADA_IR_ROLLUP: self.transition})
        self.assertEqual(result['stats'], dict(regressions=0, denominator_changes=0, exclusion_changes=0,
                                              unverified_promotions=0, qualification_changes=0,
                                              limitation_changes=len(self.transition['changes'])))
        owners = {}
        for event in result['changes']:
            self.assertEqual(event['layer'], 'ada')
            self.assertEqual(after[event['id']]['domain'], 'ir')
            previous, proposed = event['previous']['status'], event['proposed']['status']
            if previous != proposed:
                self.assertEqual(event['metric'], 'interface')
                owners[after[event['id']]['interface']] = (previous, proposed)
        self.assertEqual(owners, {**dict.fromkeys(('Channel', 'C2Channel', 'HealthStatusChannel',
                                                  'ImageChannel', 'StackedImageChannel'), ('partial', 'complete')),
                                  'StackedImageListener': ('missing', 'partial')})
        for rows, counts in ((before, {'complete': 3, 'partial': 8, 'missing': 1}),
                             (after, {'complete': 8, 'partial': 4})):
            self.assertEqual(Counter(row['status']['ada'] for row in rows.values() if row['domain'] == 'ir'
                                     and row['metric'] == 'interface' and not row.get('exclusion')), counts)

    def test_prose_cannot_award_credit(self):
        for what, mutation in (
                ('status', dict(proposed=dict(status='complete', qualification='mock_profile'))),
                ('audit', dict(audit={})), ('other layer', dict(layer='python')),
                ('other domain', dict(id='rf:operation:ams::iface::rfmel::DataPipe::associateEndpoint(const EndpointID)')),
                ('representation', dict(id='ir:type:ams::iface::irmel::Config')),
                ('missing predecessor', dict(predecessors=['not-a-task']))):
            with self.subTest(what=what), self.assertRaisesRegex(ir.Invalid, 'transition|limitation|predecessors'):
                original = self.transition['changes'][0]
                forged = dict(self.transition, changes=[dict(original, **mutation)])
                changes.resolve({changes.ADA_IR_ROLLUP: dict(forged, sources=[])}, self.records, ROOT)

    def test_parallel_records_and_same_cell_successor(self):
        # Model siblings as they would arrive via a clean merge, independent of
        # input order. A later decision on the same cell must name the prose tip.
        target = next(x for x in self.transition['changes'] if x['id'] == 'ir:profile:Higher-bit-depth monochrome')
        live, _ = changes.resolve(self.tasks, self.records, ROOT)
        py_owner = live['python', target['id']][0]
        python = dict(target, layer='python', predecessors=[py_owner],
                      proposed=dict(status='unverified', qualification='not_established', limit='Fixture only.'))
        later = dict(target, predecessors=[changes.ADA_IR_ROLLUP], proposed=dict(limit='Refined profile prose.'))
        siblings = {'parallel-python': dict(self.transition, task='parallel-python', changes=[python], sources=[]),
                    'later-ada': dict(self.transition, task='later-ada', changes=[later], sources=[])}
        a = self.project({**self.tasks, **siblings})
        b = self.project({**siblings, **self.tasks})
        self.assertEqual(a, b)
        self.assertEqual(a[target['id']]['status']['python'], 'unverified')
        self.assertEqual(a[target['id']]['status']['ada'], 'partial')
        self.assertEqual(a[target['id']]['limits']['ada'], later['proposed']['limit'])
        later['predecessors'] = target['predecessors']
        with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence'):
            self.project({**self.tasks, **siblings})
