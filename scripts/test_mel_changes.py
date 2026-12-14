"""Task DAG, scoped evidence and real Git integration qualification."""
import itertools
import json
from pathlib import Path
import tempfile
import unittest

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_delta as delta
import mel_evidence as evidence
import mel_reports as reports
import mel_scopes as scopes
from mel_inventory import ROOT, DOC, inventory, upstream, load, sha, ir


def task(name, key, lang, status='unverified'):
    return dict(task=name, reason='Controlled mock audit; withhold credit pending review.',
                evidence='docs/coverage/methodology.md', qualification='Offline source and fixture recount',
                sources=[], changes=[dict(id=key, layer=lang, predecessors=['baseline'],
                    proposed=dict(status=status, qualification='not_established', limit='Fixture audit pending.'))])


def fixture_git(root, *args):
    return delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                     '-c', 'commit.gpgsign=false', *args, root=root)


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.legacy = inventory(*upstream(ROOT))
        _, cls.current_scopes = changes.resolve(changes.read(ROOT / changes.CHANGES), cls.records, ROOT)
        cls.first = 'ir:operation:ams::iface::irmel::Buffer::addFlag(BufferFlag)'
        cls.second = 'rf:operation:ams::iface::rfmel::DataPipe::associateEndpoint(const EndpointID)'
        cls.python = 'ir:operation:ams::iface::irmel::SchedulingChannel::send(PrioritizedTrackListCmd)'
        cls.rust = 'InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)'
        cls.audit = 'common:type:ams::iface::mel::ActiveBIT'

    def project(self, tasks, *, historical=False):
        decisions, checks = changes.resolve(tasks, self.records, ROOT)
        return evidence.classifications(ROOT, self.records, self.legacy, decisions,
                                        self.current_scopes | checks, historical=historical)

    def test_conflict_reconciliation_and_bad_edges(self):
        left = task('z', self.first, 'ada')
        right = task('a', self.first, 'ada', 'missing')
        with self.assertRaisesRegex(ir.Invalid, 'contradictory'):
            self.project({'z':left, 'a':right})
        join = task('m', self.first, 'ada')
        for refs in [['z','a'], ['a','z']]:
            join['changes'][0]['predecessors'] = refs
            result = self.project({'m':join,'a':right,'z':left}, historical=True)
            self.assertEqual(result['ada'][self.first]['status'], 'unverified')
        for refs in [['m'], ['z','z'], ['absent'], ['baseline','z'], []]:
            join['changes'][0]['predecessors'] = refs
            with self.assertRaises(ir.Invalid):
                self.project({'z':left, 'm':join})

    def test_scopes(self):
        for path, original, extra in [
                ('f.py', 'def dispatch():\n    return 1\n', 'def unrelated():\n    return 0\n'),
                ('f.rs', 'pub fn dispatch() { check(1); }\n', '#[test]\nfn unrelated() {}\n'),
                ('f.cpp', 'int dispatch() { return 1; }\n', 'void unrelated() {}\n'),
                ('f.adb', 'procedure Dispatch is\nbegin\n   Check (1);\nend Dispatch;\n',
                 'procedure Other is\nbegin\n   null;\nend Other;\n')]:
            with self.subTest(path=path):
                original_units = scopes.units(path, original)
                self.assertIn('dispatch', original_units)
                self.assertLessEqual(original_units.items(), scopes.units(path, original+'\n'+extra).items())
                self.assertNotEqual(original_units, scopes.units(path, original.replace('1','2')))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = 'shared.py'
            (root / path).write_text('def convert():\n    return 2\n')
            expected = {path: scopes.units(path, 'def convert():\n    return 1\n')}
            with self.assertRaisesRegex(ir.Invalid, 'shared.py#convert'):
                scopes.validate(evidence.Sources(root), expected, {})
        self.assertIn('other', scopes.units('f.adb', 'procedure Forward;\nprocedure Other is\n'
                                           'begin\n   null;\nend Other;\nprocedure Forward is\n'
                                           'begin\n   null;\nend Forward;\n'))

    def test_unsupported_and_unrelated_credit(self):
        proposal = task('credit', self.first, 'ada', 'complete')
        proposal['changes'][0]['proposed']['qualification'] = 'mock_profile'
        with self.assertRaises((ir.Invalid, KeyError)):
            self.project({'credit':proposal})
        borrowed = self.replay('python', self.python, ['Boundary.test_exact_ctypes_and_provider_getters'])
        borrowed['changes'][0]['id'] = self.first
        for check in borrowed['sources']:
            check['affected'] = [self.first]
        with self.assertRaisesRegex(ir.Invalid, 'unrelated native'):
            self.project({'python':borrowed})

    def replay(self, lang, key, tests):
        # Reuse the exact PY-MEL-042 (#322) and RUST-IR-043 (#323) evidence
        # reconciled in #325, including owner and actual regression functions.
        row = load(ROOT / DOC / lang / 'ir.json')[key]
        result = task(lang, key, lang)
        result['evidence'] = row['task']
        result['changes'][0]['proposed'] = row
        entries = [row] + ([row['owner']] if 'owner' in row else [])
        for entry, test in zip(entries, tests, strict=True):
            for path, unit in [(entry['dispatch'], entry['symbol']), (entry['test'], test)]:
                source = scopes.units(path, (ROOT / path).read_text())
                name = next(k for k in source if k.split('.')[-1] == unit.split('.')[-1])
                result['sources'].append(dict(path=path, unit=name, sha256=source[name],
                                              predecessors=['baseline'], affected=[key]))
        return result

    def test_merged_feature_replay(self):
        tasks = {'python': self.replay('python', self.python, ['Boundary.test_exact_ctypes_and_provider_getters']),
                 'rust': self.replay('rust', self.rust, ['admission','foundation'])}
        layers = self.project(tasks)
        self.assertEqual(checker.digest(reports.ledger(self.records, layers)), changes.LEDGER_SHA)

    def test_shared_checkpoint(self):
        a = dict(sha256='a'*64, predecessors=['baseline'])
        b = dict(a)
        self.assertEqual(changes.tip('unit', {'a':a, 'b':b}, shared_source=True), a['sha256'])
        b['sha256'] = 'b'*64
        with self.assertRaisesRegex(ir.Invalid, 'contradictory'):
            changes.tip('unit', {'a':a, 'b':b}, shared_source=True)

    def test_batched_regressions(self):
        initial = reports.ledger(self.records, self.project({}, historical=True))
        a = task('a', self.first, 'ada')
        b = task('b', self.first, 'ada', 'missing')
        b['changes'][0]['predecessors'] = ['a']
        both = {'a':a, 'b':b}
        final = reports.ledger(self.records, self.project(both, historical=True))
        result = delta.delta(initial, final)
        self.assertEqual(result['stats']['regressions'], 1)
        delta.enforce(result, both)
        with self.assertRaisesRegex(ir.Invalid, 'unreviewed'):
            delta.enforce(result, {})

    def test_real_git_every_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            def git(*args):
                return fixture_git(folder, *args)
            git('init', '-q', '-b', 'main')
            git('commit', '-qm', 'fixture baseline', '--allow-empty')
            lanes = [('ada','ir',self.first), ('ada','rf',self.second), ('rust','ir',self.rust),
                     ('python','ir',self.python), ('python','common',self.audit)]
            branches = []
            def branch(name, lang, domain, key, status='unverified'):
                git('switch', '-qc', name, 'main')
                path = folder / changes.CHANGES / lang / domain / (name+'.json')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(task(name, key, lang, status))+'\n')
                git('add', '.')
                git('commit', '-qm', name)
            for lang, domain, key in lanes:
                name = lang+'-'+domain
                branches.append(name)
                branch(name, lang, domain, key)
                tasks = changes.read(folder / changes.CHANGES)
                self.assertEqual(self.project(tasks)[lang][key]['status'], 'unverified')
            expected = None
            for order in itertools.permutations(branches):
                git('switch', '-q', '--detach', 'main')
                for name in order:
                    git('merge', '--no-ff', '-q', '--no-edit', name)
                tasks = changes.read(folder / changes.CHANGES)
                self.assertEqual(set(tasks), set(branches))
                # Source bytes are identical for all permutations. Check them
                # once together as well as independently on the five branches.
                layers = self.project(tasks, historical=expected is not None)
                for lang, _, key in lanes:
                    self.assertEqual(layers[lang][key]['status'], 'unverified')
                outputs = checker.outputs(ROOT, self.records, layers, tasks)
                digests = {n: sha(v.encode()) for n, v in outputs.items()}
                if expected is None:
                    expected = digests
                self.assertEqual(digests, expected)
            branch('disagreement', 'ada', 'ir', self.first, 'missing')
            git('merge', '--no-ff', '-q', '--no-edit', 'ada-ir')
            with self.assertRaisesRegex(ir.Invalid, 'contradictory'):
                self.project(changes.read(folder / changes.CHANGES))
            git('switch','-q','main')
            git('merge','--no-ff','-q','--no-edit','rust-ir')
            git('switch','-q','ada-rf')
            git('merge','--no-ff','-q','--no-edit','main')
            self.assertEqual(set(changes.read(folder / changes.CHANGES)), {'rust-ir','ada-rf'})
