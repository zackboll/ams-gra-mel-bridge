"""Control mutations use isolated files and the same validation as CI."""
import collections
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_ir_api_coverage as ir
import check_mel_api_coverage as checker
import mel_evidence as evidence
import mel_inventory as inventory
import mel_reports as reports
from mel_inventory import DOC, ROOT, LANGS, STATES, load


class Coverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.ada = inventory.upstream(ROOT)
        cls.records, legacy = inventory.inventory(cls.base, cls.ada)
        cls.layers = evidence.classifications(ROOT, cls.records, legacy)
        cls.sources = evidence.Sources(ROOT)

    def test_catalog_and_exposure_partitions(self):
        for domain, numbers in [('common', (29, 68, 8)), ('ir', (98, 145, 140)), ('rf', (105, 195, 282))]:
            self.assertEqual(numbers, tuple(sum(o['repository'] == domain for o in self.base[k])
                                            for k in ('headers','types','operations')))
        groups = reports.groups(self.records)
        self.assertEqual([len(groups[k]) for k in ('common/representation','ir/operation','rf/operation',
                         'ir/inherited','rf/inherited','ir/category/outgoing','ir/category/metadata')],
                         [66, 84, 227, 56, 84, 21, 38])
        self.assertEqual(len([k for k in self.records if k.endswith('::BIT_Command')]), 3)
        self.assertEqual(len([k for k in groups['rf/operation'] if 'getTxPowerModeCharacteristics(' in k]), 2)
        self.assertIn('rf:operation:ams::iface::rfmel::JobDetail::getJobIntervalStatusCallback() const', self.records)
        self.assertNotIn('ProductRxEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const', self.records)

    def test_arithmetic_independent_recount(self):
        # Do not use the report grouper, percentages or generated ledger.
        table = json.loads(reports.render(self.records, self.layers)['summary.json'])
        for name, section in table.items():
            domain, metric, *tail = name.split('/')
            ids = []
            for key, entry in self.records.items():
                if entry['reason'] or domain not in ('all', entry['repository']):
                    continue
                if metric in ('category', 'requirement'):
                    if entry['metric'] != 'operation':
                        continue
                    tags = entry['requirements']
                    tag = tags[0].lower() if len(tags) == 1 and tags[0] in ('Required','Optional','unspecified') else 'conditional'
                    if tail != [tag if metric == 'requirement' else entry['category']]:
                        continue
                elif metric != entry['metric'] or tail and tail != [entry['interface']]:
                    continue
                ids.append(key)
            for lang in LANGS:
                actual = section[lang]
                states = collections.Counter(self.layers[lang][i]['status'] for i in ids)
                self.assertEqual(actual['total'], len(ids), name)
                self.assertEqual([actual[s] for s in STATES], [states[s] for s in STATES], name)
                percent = round(states['complete']*100/len(ids), 2) if ids else None
                self.assertEqual(actual['percent'], percent, name)

    def test_strict(self):
        self.assertEqual(reports.counts(STATES)['percent'], 16.67)
        self.assertIsNone(reports.counts([])['percent'])
        with self.assertRaises(ir.Invalid):
            reports.counts(['provider_only'])

    def test_deleted_upstream_operation(self):
        def deleted(path):
            data = load(path)
            if path.name == 'rf-api.json':
                data['operations'].pop()
            return data
        with patch.object(inventory, 'load', deleted), self.assertRaisesRegex(ir.Invalid, 'declaration'):
            inventory.upstream(ROOT)

    def test_duplicate_identity(self):
        base = copy.deepcopy(self.base)
        base['operations'].append(base['operations'][-1])
        with self.assertRaisesRegex(ir.Invalid, 'duplicate'):
            inventory.inventory(base, self.ada)

    def test_corrupt_object(self):
        objects = load(ROOT / DOC / 'upstream/rf-git-evidence.json')
        obj = next(iter(objects['repositories']['rf']['objects'].values()))
        obj['kind'] = 'blob'
        with self.assertRaisesRegex(ir.Invalid, 'Git object identity'):
            ir.frozen_sources(objects, inventory.rf.PINS)

    def reject(self, change, reason):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / DOC / 'python'
            folder.mkdir(parents=True)
            original = ROOT / DOC / 'python'
            data = load(original / 'ir.json')
            change(data)
            (folder / 'ir.json').write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
            (folder / 'review.json').write_bytes((original / 'review.json').read_bytes())
            with self.assertRaisesRegex(ir.Invalid, reason):
                evidence.load_layer(root, 'python', 'ir', self.records, self.sources)

    def test_denominator_reduction(self):
        self.reject(lambda data: data.popitem(), 'missing or orphaned')

    def test_orphan(self):
        self.reject(lambda data: data.update(invented={}), 'orphaned')

    def test_provider_exclusion(self):
        self.reject(lambda d: next(v for v in d.values() if v['status']=='missing').update(status='provider_only'),
                    'unsupported state')

    def test_unjustified_exclusion(self):
        key = next(k for k, o in self.records.items() if o['metric']=='operation' and not o['reason'])
        with patch.dict(inventory.NOT_APPLICABLE, {key: ('', 'invented')}), self.assertRaisesRegex(ir.Invalid, 'exclusion'):
            inventory.inventory(copy.deepcopy(self.base), self.ada)

    def test_no_fabricated_dispatch(self):
        name = 'rf:operation:ams::iface::rfmel::DataMEL::getRFMFAInfo() const'
        item = dict(self.layers['native'][name], dispatch='native/src/rf_admin.cpp')
        with self.assertRaisesRegex(ir.Invalid, 'RF dispatch'):
            self.sources.provider_call(item, self.records[name])

    def test_raw_promotion(self):
        def promote(d):
            item = next(v for v in d.values() if 'raw' in v)
            item.update(status='complete', public=item['raw'], dispatch=item['raw'], symbol=item['abi'],
                        test='python/tests/test_abi.py')
        self.reject(promote, 'safe Python paths|test evidence')

    def test_fabricated_evidence(self):
        self.reject(lambda d: next(v for v in d.values() if 'test' in v).update(abi='ams_mel_fake'),
                    'definition')

    def test_incorrect_inheritance(self):
        self.reject(lambda d: next(v for v in d.values() if 'owner' in v).pop('owner'), 'typed owner')

    def test_unreviewed_promotion_even_with_real_evidence(self):
        def promote(d):
            target = next(k for k, v in d.items() if v['status']=='missing')
            d[target] = next(v for v in d.values() if 'test' in v and v['status']=='complete')
        self.reject(promote, 'unreviewed mapping')

    def test_unexplained_regression(self):
        self.reject(lambda d: next(v for v in d.values() if v['status']=='complete').update(
                    status='missing', qualification='not_established'), 'unreviewed mapping')

    def test_stale_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'summary.md').write_text('stale')
            with self.assertRaisesRegex(ir.Invalid, 'stale'):
                checker.compare(folder, {'summary.md':'current'})

    def test_determinism(self):
        outputs = reports.render(self.records, self.layers)
        self.assertEqual(outputs, reports.render(self.records, self.layers))
        with tempfile.TemporaryDirectory() as tmp:
            checker.compare(Path(tmp), outputs, True)
            checker.compare(Path(tmp), reports.render(self.records, self.layers))
        guide = checker.portal(ROOT, json.loads(outputs['summary.json']))
        self.assertIn('IR operations: Native ', guide)
        self.assertNotIn('IR operations: Native ', (ROOT / 'docs/guides/api-map.html').read_text())
