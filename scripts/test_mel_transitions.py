"""Re-lock isolated evidence, including adverse corrections, then exercise the integration gates."""
import copy
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_mel_api_coverage as checker
import mel_delta as transition
import mel_evidence as evidence
import mel_facets as facets
import mel_inventory as inv
import mel_reports as reports
import mel_review
import mel_rf_audit as rf
from mel_inventory import ROOT, DOC, LANGS, load, sha, ir


class History(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git('init', '-q', '-b', 'main')
        self.original = self.commit('pre-inventory')
        self.row = dict(domain='ir', metric='operation', category='method',
                        status=dict.fromkeys(LANGS, 'partial'), qualification=dict.fromkeys(LANGS, 'mock_profile'))
        self.path = self.root / transition.LEDGER
        self.path.parent.mkdir(parents=True)
        write(self.path, {'id':self.row})
        self.base = self.commit('adopt')
        self.git('switch', '-qc', 'proposal')
        self.row['status']['rust'] = 'missing'
        write(self.path, {'id':self.row})
        self.head = self.commit('change')
        self.git('switch', '-q', 'main')
        self.main = self.commit('concurrent')
        tree = self.git('rev-parse', self.head+'^{tree}')
        self.merge = self.git('commit-tree', tree, '-p', self.main, '-p', self.head, '-m', 'integration')
        self.git('switch','-q','--detach', self.merge)

    def git(self, *args):
        return transition.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                              '-c', 'commit.gpgsign=false', *args, root=self.root)

    def commit(self, name):
        self.git('add', '.')
        self.git('commit', '-qm', name, '--allow-empty')
        return self.git('rev-parse', 'HEAD')

    def test_integration_uses_current_main_not_branch_point(self):
        for event, pr in [('pull_request','123'), ('push',''), ('workflow_dispatch','')]:
            base, ref, rows = transition.baseline(self.root, self.main, self.head, self.merge, pr, event)
            self.assertEqual(base, self.main)
            self.assertEqual(ref, base)
            self.assertEqual(rows['id']['status']['rust'], 'partial')
        with self.assertRaisesRegex(ir.Invalid, 'parents'):
            transition.baseline(self.root, self.base, self.head, self.merge, '123', 'pull_request')

    def test_missing_shallow_and_stale_adoption(self):
        with self.assertRaisesRegex(ir.Invalid, 'explicit'):
            transition.baseline(self.root, '')
        with self.assertRaises(subprocess.CalledProcessError):
            transition.baseline(self.root,'absent-ref')
        with patch.object(transition, 'ADOPTION_BASE', self.original), patch.object(transition,'REVIEWED',self.base):
            with self.assertRaisesRegex(ir.Invalid, 'initial adoption'):
                transition.baseline(self.root, self.original, pr='321')
        shallow = self.root.parent / (self.root.name+'-shallow')
        self.addCleanup(shutil.rmtree, shallow, True)
        self.git('clone', '-q', '--depth=1', '--branch=main', self.root.as_uri(), str(shallow))
        with self.assertRaisesRegex(ir.Invalid, 'history'):
            transition.baseline(shallow, self.main)

    def test_lost_integration_evidence(self):
        with self.assertRaisesRegex(ir.Invalid, 'lost proposed classification'):
            transition.preserve_proposal(self.root, self.main, self.head, self.main)

    def test_transition_replay(self):
        folder = self.root / transition.REVIEWS
        folder.mkdir()
        path = folder / 'prior.json'
        write(path, [rationale([{'id':'old'}])])
        previous = self.commit('prior review')
        self.assertEqual(list(transition.reviews(previous, self.root)), [])
        write(path, [])
        with self.assertRaisesRegex(ir.Invalid, 'immutable'):
            list(transition.reviews(previous, self.root))

    def test_exact_transition_requires_both_states_and_evidence(self):
        before = {'id': self.row}
        after = copy.deepcopy(before)
        after['id']['status']['rust'] = 'partial'
        result = transition.delta(before, after)
        path = self.root / 'feature.md'
        path.write_text('Evidence for the single fixture operation.\n')
        review = dict(rationale(result['changes']), evidence=path.name)
        transition.verify(result, [review], self.root)
        for state in ('previous', 'proposed'):
            wrong = copy.deepcopy(review)
            wrong['changes'][0][state]['qualification'] = 'not_established'
            with self.assertRaisesRegex(ir.Invalid, 'stale or contradictory transition'):
                transition.verify(result, [wrong], self.root)
        with self.assertRaisesRegex(ir.Invalid, 'stale or contradictory transition'):
            transition.verify(result, [review, review], self.root)
        path.unlink()
        with self.assertRaisesRegex(ir.Invalid, 'missing transition evidence'):
            transition.verify(result, [review], self.root)


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')


def relock(root, lang):
    path = root / DOC / lang / 'review.json'
    write(path, mel_review.candidate(lang, root))
    path.with_suffix('.sha256').write_text(sha(path.read_bytes())+'\n')


def rationale(changes):
    return dict(changes=changes, reason='Isolated audit correction to a previously reviewed profile.',
                evidence='docs/coverage/methodology.md', qualification='Mock regression suite and recount')


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.legacy = inv.inventory(*inv.upstream(ROOT))
        cls.sources = evidence.Sources(ROOT)
        cls.old = load(ROOT / transition.LEDGER)
        cls.rf_sources = rf.sources(ROOT)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for lang in LANGS:
            shutil.copytree(ROOT / DOC / lang, self.root / DOC / lang)
            for path in load(ROOT / DOC / lang / 'review.json')['sources']:
                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, self.root / path)
            for domain in inv.DOMAINS:
                mapping = ROOT / DOC / lang / (domain+'.json')
                if mapping.is_file():
                    for row in load(mapping).values():
                        for entry in (row, row.get('owner', {})):
                            if 'task' in entry:
                                path = entry['task']
                                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                                shutil.copyfile(ROOT / path, self.root / path)
        path = 'docs/reference/irmel-reviewed-bindings.json'
        (self.root / path).parent.mkdir(parents=True)
        shutil.copyfile(ROOT / path, self.root / path)

    def layer(self, lang):
        folder = self.root / DOC / lang
        self.assertEqual(load(folder / 'review.json'), mel_review.candidate(lang, self.root))
        rows = {}
        for domain in (['rf'] if lang == 'ada' else inv.DOMAINS):
            rows.update(evidence.load_layer(self.root, lang, domain, self.records, self.sources))
        audits = load(folder / 'facets.json')
        facets.validate(lang, rows, self.records, self.legacy, audits, self.sources)
        for key, spec in audits.items():
            if key in rows:
                rows[key]['limit'] = spec['limitations']
        return rows

    def change(self, lang, file, mutate):
        path = self.root / DOC / lang / (file+'.json')
        data = load(path)
        mutate(data)
        write(path, data)
        relock(self.root, lang)

    def classify(self):
        return evidence.classifications(self.root, self.records, self.legacy)

    def test_lf_status_native_and_raw_layers_are_independent(self):
        op = 'ir:operation:ams::iface::irmel::HealthStatusChannel::registerMetadataCallback(std::function<void(Channel&,const LFStatus*const)>)'
        baseline = self.classify()
        self.assertEqual([baseline[layer][op]['status'] for layer in LANGS],
                         ['complete', 'complete', 'raw_binding_only', 'raw_binding_only'])
        for lang in ('rust', 'python'):
            with self.subTest(lang=lang):
                path = self.root / DOC / lang / 'ir.json'
                original = path.read_bytes()
                # A real native ABI and a real safe Health receiver for another
                # overload are not evidence of a safe LFStatus receiver.
                neighbor = op.replace('const LFStatus', 'const NUC_TempData')
                self.change(lang, 'ir', lambda rows: rows.update({op: dict(
                    rows[neighbor], abi=rows[op]['abi'])}))
                with self.assertRaisesRegex(ir.Invalid, 'ABI link: ams_mel_ir_health_lf_status_open'):
                    self.classify()
                path.write_bytes(original)
                relock(self.root, lang)
        self.change('native', 'ir', lambda rows: rows.update({op: dict(
            status='missing', qualification='not_established')}))
        # The enum cannot retain field credit once its native carrier is missing.
        with self.assertRaisesRegex(ir.Invalid, 'unrelated IR operation: .*FaultEnum'):
            self.classify()

    def test_prioritized_carrier_requires_its_own_test(self):
        testcase = self.root / 'python/tests/test_ir_scheduling_prioritized.py'
        original = testcase.read_text()
        testcase.write_text(original.replace('send_prioritized_tracks', 'decoy_submit'))
        with self.assertRaisesRegex(ir.Invalid, 'source requires review: .*test_ir_scheduling_prioritized'):
            self.classify()
        relock(self.root, 'python')
        with self.assertRaisesRegex(ir.Invalid, 'test evidence: .*send_prioritized_tracks'):
            self.classify()

    def test_prioritized_operation_cannot_substitute_for_facets(self):
        key = 'ir:type:ams::iface::irmel::PrioritizedTrackListCmd'
        path = self.root / DOC / 'python/facets.json'
        audits = load(path)
        del audits[key]
        write(path, audits)
        relock(self.root, 'python')
        with self.assertRaisesRegex(ir.Invalid, 'no type-specific evidence: .*PrioritizedTrackListCmd'):
            self.classify()

    def test_prioritized_nested_task_cannot_reuse_one_alternative(self):
        key = 'ir:type:ams::iface::irmel::Task'
        names = {text: fid for fid, text in facets.facets(self.records[key]).items()}

        def duplicate(audits):
            rows = audits[key]['facets']
            rows[names['Reserved6']]['target'] = rows[names['Reserved5']]['target']

        self.change('python', 'facets', duplicate)
        with self.assertRaisesRegex(ir.Invalid, 'incomplete public enum: .*::Task'):
            self.classify()

    def test_outbound_facets_require_a_reachable_capture(self):
        path = self.root / 'python/ams_mel/_scheduling_prioritized.py'
        old = path.read_text()
        new = old.replace('snapshots = tuple(_capture_track(track) for track in tracks)', 'snapshots = ()')
        self.assertNotEqual(old, new)
        path.write_text(new)
        relock(self.root, 'python')
        with self.assertRaisesRegex(ir.Invalid, 'conversion or test: SchedulingTrackData'):
            self.classify()

    def test_parallel_orders_and_refreshed_regressions(self):
        # All fixtures start at the same fully checked layer. Withdraw one
        # real operation per lane; restore the original to exercise promotion.
        base = evidence.classifications(ROOT, self.records, self.legacy)
        keys = {'ada': 'DataPipe::associateEndpoint(', 'rust': 'RFMFAInfo::containsOpenAdditions(',
                'python': 'StatusControl::commandState('}
        proposals, reviews = {}, {}
        for lang, fragment in keys.items():
            key = next(k for k in base[lang] if fragment in k and k.startswith('rf:operation:'))
            self.assertEqual(base[lang][key]['status'], 'complete')
            self.change(lang, 'rf', lambda d: d[key].update(status='missing', qualification='not_established'))
            rows = self.layer(lang)
            proposals[lang] = {**base[lang], **rows}
            out = reports.render(self.records, {**base, lang: proposals[lang]})
            with self.assertRaisesRegex(ir.Invalid, 'stale'):
                checker.compare(ROOT / DOC, out)
            result = transition.delta(self.old, json.loads(out['ledger.json']))
            with self.assertRaisesRegex(ir.Invalid, 'unreviewed'):
                transition.verify(result, [])
            reviews[lang] = rationale(result['changes'])
            transition.verify(result, [reviews[lang]])
            self.assertEqual(result['stats']['regressions'], 1)
        combined = None
        for order in itertools.permutations(keys):
            work = dict(base)
            accepted = []
            for lang in order:
                work[lang] = proposals[lang]
                accepted.append(reviews[lang])
                outputs = reports.render(self.records, work)
                checker.compare(self.root, outputs, write=True)
                current = load(self.root / 'ledger.json')
                result = transition.delta(self.old, current)
                transition.verify(result, accepted)
                self.assertEqual(result['stats']['regressions'], len(accepted))
                aggregate = load(self.root / 'aggregates.json')['combined_operations']
                self.assertEqual(aggregate['complete'], reports.aggregates(self.old)['combined_operations']['complete']-len(accepted))
            if combined is not None:
                self.assertEqual(outputs, combined)
            combined = outputs
        conflict = copy.deepcopy(reviews['ada'])
        conflict['changes'][0]['proposed']['status'] = 'partial'
        with self.assertRaisesRegex(ir.Invalid, 'contradictory'):
            transition.verify(result, accepted+[conflict])
        with self.assertRaisesRegex(ir.Invalid, 'contradictory'):
            transition.verify(transition.delta(self.old, self.old), accepted)
        restored = transition.delta(current, self.old)
        transition.verify(restored, [rationale(restored['changes'])])
        self.assertEqual(restored['stats']['regressions'], 0)
        # One restored Rust operation cannot pay for an unrelated Python loss.
        rust = reports.ledger(self.records, {**base, 'rust': proposals['rust']})
        python = reports.ledger(self.records, {**base, 'python': proposals['python']})
        mixed = transition.delta(rust, python)
        self.assertEqual(mixed['stats']['regressions'], 1)
        with self.assertRaisesRegex(ir.Invalid, 'unreviewed'):
            transition.verify(mixed, [rationale([c for c in mixed['changes'] if c['layer']=='rust'])])

    def test_unverified_field_after_relock(self):
        def change(data):
            row = data['common:type:ams::iface::mel::About']
            next(v for v in row['facets'].values() if v['target']=='model')['state'] = 'unverified'
        self.change('python', 'facets', change)
        with self.assertRaisesRegex(ir.Invalid, 'incomplete facet'):
            self.layer('python')

    def test_enum_omission_after_relock(self):
        self.change('rust', 'facets', lambda d: d['rf:type:ams::iface::rfmel::JobDataFormat']['facets'].popitem())
        with self.assertRaisesRegex(ir.Invalid, 'missing or orphan facet'):
            self.layer('rust')

    def test_missing_nested_after_relock(self):
        self.change('rust', 'facets', lambda d: d['ir:type:ams::iface::irmel::OpticalDistortionMap'].update(nested=[]))
        with self.assertRaisesRegex(ir.Invalid, 'nested'):
            self.layer('rust')

    def test_unrelated_conversion_after_relock(self):
        key = 'common:type:ams::iface::mel::About'
        op = next(k for k in self.old if '::send(ModeCmd)' in k and self.old[k]['status']['python']=='complete')
        self.change('python', 'common', lambda d: d[key].update(via=op))
        self.change('python', 'facets', lambda d: d[key].update(operation=op))
        with self.assertRaisesRegex(ir.Invalid, 'unrelated operation'):
            self.layer('python')

    def test_unsupported_promotion_after_relock(self):
        def promote(d):
            d['common:type:ams::iface::mel::MFA_Status'] = d['common:type:ams::iface::mel::About']
        self.change('python', 'common', promote)
        with self.assertRaisesRegex(ir.Invalid, 'no type-specific'):
            self.layer('python')

    def test_native_changes_require_revalidation(self):
        path = self.root / 'native/src/ir_health.cpp'
        path.write_text(path.read_text()+'\n')
        with self.assertRaisesRegex(ir.Invalid, 'source requires review'):
            evidence.classifications(self.root, self.records, self.legacy)

    def test_source_scope_and_regression_revalidation(self):
        path = self.root / 'python/ams_mel/unrelated_module.py'
        path.write_text('"""No evidence dependencies."""\n')
        original = load(self.root / DOC / 'python/review.json')
        self.assertEqual(original, mel_review.candidate('python', self.root))
        test = self.root / 'python/tests/test_ir_health_metadata.py'
        test.write_text(test.read_text()+'\n')
        self.assertNotEqual(original, mel_review.candidate('python', self.root))

    def test_ir_public_field_and_nested_status(self):
        layer = evidence.classifications(ROOT, self.records, self.legacy)['ada']
        audits = load(ROOT / DOC / 'ada/facets.json')
        key = 'ir:type:ams::iface::irmel::RequestSystemTrackData'
        field = next(i for i, text in facets.facets(self.records[key]).items() if text.endswith(' commandID'))
        evidence_row = audits[key]['facets'][field]
        evidence_row['state'] = 'unverified'
        with self.assertRaisesRegex(ir.Invalid, 'incomplete facet'):
            facets.validate('ada', layer, self.records, self.legacy, audits, self.sources)
        evidence_row['state'] = 'represented'
        layer['ir:type:ams::iface::irmel::NUC_TempData']['status'] = 'complete'
        with self.assertRaisesRegex(ir.Invalid, 'nested'):
            facets.validate('ada', layer, self.records, self.legacy, audits, self.sources)

    def test_independent_native(self):
        key = next(k for k in self.legacy if k.startswith('ir:operation:') and '::send(ModeCmd)' in k)
        for status in ('partial','missing'):
            legacy = {**self.legacy, key: dict(self.legacy[key], status=status)}
            native = evidence.native_review(self.root,'ir',self.records,legacy,self.sources)[key]
            self.assertEqual(native['status'], 'complete')
            evidence.native_support(key, dict(status=status), native, self.records[key], {})
        for status in ('missing','partial','unverified'):
            with self.assertRaisesRegex(ir.Invalid, 'native'):
                evidence.native_support(key, dict(status='complete'), dict(status=status), self.records[key], {})
        evidence.native_support('value', dict(status='complete',value_only=True), dict(status='missing'),
                                dict(metric='representation'), dict(pure='Language constant; no FFI.'))

    def test_rf_audit_mutations(self):
        for mutation in ('delete','inheritance','factory','callback','exclusion'):
            with self.subTest(mutation=mutation):
                records = copy.deepcopy(self.records)
                if mutation=='delete':
                    del records[next(k for k in records if k.startswith('rf:operation:'))]
                elif mutation=='inheritance':
                    del records[next(k for k in records if '|rf:operation:' in k)]
                else:
                    op = next(o for o in records.values() if o['repository']=='rf' and o['metric']=='operation'
                              and o['category']==('callback' if mutation=='callback' else 'factory'))
                    if mutation=='factory':
                        op['overload'] = 'create()'
                    elif mutation=='callback':
                        op['delivery'] = 'void(int)'
                    else:
                        op['reason'] = 'provider'
                with self.assertRaises(ir.Invalid):
                    rf.audit(records, self.rf_sources)

    def test_indirect_inheritance_and_override(self):
        parents = {('rf','Mid'):'Base', ('rf','End'):'Mid'}
        self.assertEqual(list(inv.descendants(parents,'rf','Base','read()',set())), ['Mid','End'])
        self.assertEqual(list(inv.descendants(parents,'rf','Base','read()', {('rf','Mid','read()')})), [])

    def test_denominator_exclusion_and_deletion(self):
        key = next(k for k in self.old if '::RFFactory::loadRegistry(' in k)
        current = {key:self.old[key]}
        previous = {key:dict(self.old[key], exclusion='registry infrastructure')}
        for target in (previous, {}):
            with self.assertRaisesRegex(ir.Invalid, 'unreviewed'):
                transition.verify(transition.delta(current, target), [])
        correction = transition.delta(previous, current)
        transition.verify(correction, [rationale(correction['changes'])])
        self.assertEqual(correction['stats']['denominator_changes'], 1)

    def test_pooled_recount(self):
        result = load(ROOT / DOC / 'aggregates.json')
        for group, metric in [('combined_operations','operation'),('combined_representations','representation')]:
            rows = [r['status'] for r in self.old.values() if r['metric']==metric and not r.get('exclusion')]
            self.assertEqual(result[group]['total'], 3*len(rows))
            self.assertEqual(result[group]['complete'], sum(r[l]=='complete' for l in LANGS[1:] for r in rows))
            if metric=='operation':
                self.assertEqual(result['operation_parity']['complete'], sum(
                    r['ada']==r['rust']==r['python']=='complete' for r in rows))
