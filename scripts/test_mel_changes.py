"""Task DAG, scoped evidence and real Git integration qualification."""
import copy
import itertools
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_delta as delta
import mel_evidence as evidence
import mel_facets as facets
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


class SourceCheckpoints(unittest.TestCase):
    def validate_edit(self, suffix, before, after, *, valid=False, fallback=False, symbol='query'):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = 'fixture.'+suffix
            target = root / path
            target.write_text(before)
            baseline = scopes.units(path, before)
            if fallback:
                self.assertEqual(baseline, {'file': sha(before.encode())})
            else:
                self.assertIn('@context', baseline)
                self.assertIn(symbol, [name.split('.')[-1] for name in baseline])
            # Exercise both a frozen source and an independently attested
            # declaration with no reliance on the residual @context guard.
            for frozen in (True, False):
                expected = {path: baseline} if frozen else {}
                checks = {} if frozen else {(path, n): h for n, h in baseline.items() if n != '@context'}
                target.write_text(before)
                scopes.validate(evidence.Sources(root), expected, checks)
                target.write_text(after)
                if valid:
                    (root / 'other.rs').write_text('fn another() {}\n')
                    scopes.validate(evidence.Sources(root), expected, checks)
                else:
                    with self.assertRaisesRegex(ir.Invalid, 'source requires review'):
                        scopes.validate(evidence.Sources(root), expected, checks)

    def test_owner_relocation(self):
        for suffix, template, body in [
                ('rs', 'impl FirstOwner {\n%s}\n\nimpl SecondOwner {\n%s}\n',
                 '    pub fn query(&self) -> u32 {\n        42\n    }\n'),
                ('rs', 'impl A {\n%s}\nimpl Read for A {\n%s}\n', '    fn query(&self) {}\n'),
                ('rs', 'mod a {\n%s}\nmod b {\n%s}\n', '    pub fn query() {}\n'),
                ('cpp', 'namespace A {\n%s}\nnamespace B {\n%s}\n', 'int query() { return 42; }\n'),
                ('cpp', 'struct A {\n%s};\nstruct B {\n%s};\n', 'int query() const { return 1; }\n'),
                ('cpp', 'extern "C" {\n%s}\n%s', 'int query() { return 42; }\n'),
                ('cpp', '#if FEATURE\n%s#else\n%s#endif\n', 'int query() { return 42; }\n'),
                ('adb', 'procedure First is\n%sbegin\n   null;\nend First;\n'
                 'procedure Second is\n%sbegin\n   null;\nend Second;\n',
                 '   procedure Query is\n   begin\n      null;\n   end Query;\n'),
                ('py', 'class A:\n    pass\n%sclass B:\n    pass\n%s', '    def query(self): pass\n')]:
            with self.subTest(template=template):
                self.validate_edit(suffix, template % (body, ''), template % ('', body),
                                   symbol='first' if suffix == 'adb' else 'query')

    def test_context_and_signatures(self):
        for suffix, template, old, new in [
                ('rs', '#[cfg(%s)]\nimpl A { fn query(&self) {} }', 'test', 'unix'),
                ('rs', 'impl A { #[cfg(\n%s\n)]\n// gap\nfn query(&self) {} }', 'test', 'unix'),
                ('rs', 'impl<T> Read for A<T> where T: %s { fn query(&self) {} }', 'Copy', 'Clone'),
                ('rs', 'impl %s for A { fn query(&self) {} }', 'Read', 'Write'),
                ('rs', 'impl A { %s fn query(&self) {} }', 'pub', 'pub(crate)'),
                ('rs', 'impl A {\n    /// %s\n    pub fn query(&self) {}\n}', 'one', 'two'),
                ('cpp', '[[%s]] int query() { return 1; }', 'nodiscard', 'maybe_unused'),
                ('c', '#ifdef %s\nint query(void) { return 1; }\n#endif\n', 'ONE', 'TWO'),
                ('c', '#define FEATURE %s\n#if FEATURE\nint query(void) {}\n#endif\n', '1', '0'),
                ('cpp', 'namespace A { int query() { return 1; } } namespace B { int query() '
                 '{ return %s; } }', '2', '3'),
                ('cpp', 'class A { %s: int query() const { return 1; } };', 'public', 'private'),
                ('cpp', 'int %s::query() const { return 1; }', 'A', 'B'),
                ('cpp', 'int query(int x) {return x;} int query(%s x) {return x;}', 'long', 'short'),
                ('adb', 'package body %s is\n   procedure Query is\n   begin\n      null;\n'
                 '   end Query;\nend %s;\n', 'First', 'Second'),
                ('adb', 'generic\n   type T is %s;\nprocedure Query;\nprocedure Query is\n'
                 'begin\n   null;\nend Query;\n', 'private', 'limited private'),
                ('py', 'class A:\n    @%s\n    def query(self): pass\n', 'staticmethod', 'classmethod'),
                ('py', '@%s\nclass A:\n    def query(self): pass\n', 'public', 'hidden'),
                ('py', 'def query():\n    def nested(): return %s\n', '1', '2')]:
            with self.subTest(template=template):
                self.validate_edit(suffix, template.replace('%s', old), template.replace('%s', new))

    def test_ambiguous_files(self):
        for suffix, text in [
                ('cpp', '#if A\nnamespace B {\n#endif\nint query() {}\n}'),
                ('cpp', '#define METHOD(name) int name() { return 1; }\nMETHOD(query)\n'),
                ('cpp', 'int (*query(int x))(double) { return nullptr; }'),
                ('rs', 'impl First { fn query() {}'),
                ('rs', 'impl<T> First<Vec<T>> { fn query() {} }'),
                ('rs', 'methods! { fn query() {} }'),
                ('rs', 'methods!(query);'),
                ('adb', 'package body A is\n   package body B is\n   end B;\nend A;\n'),
                ('py', 'if enabled:\n    def query(): pass\n')]:
            with self.subTest(text=text):
                self.validate_edit(suffix, text, text+'\n', fallback=True)

    def test_independent_additions(self):
        for suffix, template, extra in [
                ('rs', 'impl A {\n    pub fn query(&self) {}\n%s}\n', '    pub fn other(&self) {}\n'),
                ('rs', 'impl A { fn query() {} %s}', 'fn other() {} '),
                ('rs', 'impl A {\n    fn query() {}\n%s}', '    /// Another method\n    pub fn other() {}\n'),
                ('c', 'int query(void) { return 1; }\n%s', 'void other(void) {}\n'),
                ('cpp', 'namespace A {\nint query() { return 1; }\n%s}\n', 'void other() {}\n'),
                ('adb', 'package body A is\n   procedure Query is\n   begin\n      null;\n'
                 '   end Query;\n%send A;\n', '   procedure Other is\n   begin\n      null;\n   end Other;\n'),
                ('py', 'class A:\n    def query(self): pass\n%s', '    def other(self): pass\n')]:
            with self.subTest(suffix=suffix):
                self.validate_edit(suffix, template % '', template % extra, valid=True)

    def test_same_name_different_owners(self):
        for suffix, source in [
                ('rs', 'impl A { fn query() {} } impl B { fn query() {} }'),
                ('cpp', 'namespace A { int query() {} } namespace B { int query() {} }')]:
            path = 'fixture.'+suffix
            first = scopes.units(path, source)
            self.assertEqual(first, scopes.units(path, source))
            self.assertEqual(len({v for n, v in first.items() if n.endswith('.query')}), 2)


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


    def test_prioritized_representation_audit_controls(self):
        # Exercise the live facet validator against the reviewed, task-owned
        # decisions, not a mutation of the immutable migration maps.
        record = load(ROOT / DOC / 'changes/python/ir/mel-coverage-002-python-prioritized-audit.json')
        rows = {self.python: load(ROOT / DOC / 'python/ir.json')[self.python]}
        audits = {}
        for change in record['changes']:
            rows[change['id']] = change['proposed']
            audits[change['id']] = change['audit']
        sources = evidence.Sources(ROOT)
        facets.validate('python', rows, self.records, self.legacy, audits, sources)

        key = 'ir:type:ams::iface::irmel::PrioritizedTrackListCmd'
        incomplete = copy.deepcopy(audits)
        del incomplete[key]
        with self.assertRaisesRegex(ir.Invalid, 'no type-specific evidence'):
            facets.validate('python', rows, self.records, self.legacy, incomplete, sources)
        incomplete = copy.deepcopy(audits)
        incomplete[key]['facets'].popitem()
        with self.assertRaisesRegex(ir.Invalid, 'missing or orphan facet'):
            facets.validate('python', rows, self.records, self.legacy, incomplete, sources)

        key = 'ir:type:ams::iface::irmel::Task'
        duplicate = copy.deepcopy(audits)
        enum = duplicate[key]['facets']
        represented = [row for row in enum.values() if row['state'] == 'represented']
        represented[0]['target'] = represented[1]['target']
        with self.assertRaisesRegex(ir.Invalid, 'incomplete public enum'):
            facets.validate('python', rows, self.records, self.legacy, duplicate, sources)

        path = 'python/ams_mel/_scheduling_prioritized.py'
        original = sources.read(path)
        disconnected = original.replace('snapshots = tuple(_capture_track(track) for track in tracks)',
                                        'snapshots = ()')
        self.assertNotEqual(original, disconnected)
        read = sources.read
        with patch.object(sources, 'read', side_effect=lambda p: disconnected if p == path else read(p)):
            with self.assertRaisesRegex(ir.Invalid, 'conversion or test: SchedulingTrackData'):
                facets.validate('python', rows, self.records, self.legacy, audits, sources)

    def test_lf_status_safe_credit_requires_its_own_native_path(self):
        # The historical raw declarations remain raw; a real neighbor
        # receiver and a real LFStatus export are not a safe LFStatus binding.
        key = ('ir:operation:ams::iface::irmel::HealthStatusChannel::registerMetadataCallback'
               '(std::function<void(Channel&,const LFStatus*const)>)')
        neighbor = key.replace('const LFStatus', 'const NUC_TempData')
        for lang in ('rust', 'python'):
            with self.subTest(lang=lang):
                rows = load(ROOT / DOC / lang / 'ir.json')
                self.assertEqual(rows[key]['status'], 'raw_binding_only')
                borrowed = dict(rows[neighbor], abi=rows[key]['abi'])
                with self.assertRaisesRegex(ir.Invalid, 'ABI link: ams_mel_ir_health_lf_status_open'):
                    evidence.Sources(ROOT).check(lang, borrowed, key)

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
                if path == 'rust/ams-mel/tests/ir_instrumentation/buffer_registration.rs':
                    # scenarios! generates regression bodies alongside admission.
                    self.assertEqual(set(source), {'file'})
                    name = 'file'
                else:
                    name, = [k for k in source if k.split('.')[-1] == unit.split('.')[-1]]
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

    def test_shared_file_independent_tasks_and_revalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = 'rust/shared.rs'
            target = root / path
            target.parent.mkdir()
            template = 'impl Shared {\n    fn query(&self) {}\n%s}\n'
            original = template % ''
            baseline = {path: scopes.units(path, original)}
            target.write_text(original)
            scopes.validate(evidence.Sources(root), baseline, {})
            tasks, additions = {}, ''
            for name, key in [('first', self.first), ('second', self.rust)]:
                extra = f'    fn {name}(&self) {{}}\n'
                additions += extra
                target.write_text(template % extra)
                record = task(name, key, 'rust')
                unit = 'impl Shared.'+name
                record['sources'].append(dict(path=path, unit=unit, affected=[key], predecessors=['baseline'],
                                              sha256=scopes.units(path, target.read_text())[unit]))
                _, checks = changes.resolve({name:record}, self.records, ROOT)
                scopes.validate(evidence.Sources(root), baseline, checks)
                tasks[name] = record
            target.write_text(template % additions)
            for order in itertools.permutations(tasks):
                decisions, checks = changes.resolve({n:tasks[n] for n in order}, self.records, ROOT)
                self.assertEqual(len(decisions), 2)
                scopes.validate(evidence.Sources(root), baseline, checks)
            target.write_text(target.read_text().replace('fn first', 'pub fn first'))
            with self.assertRaisesRegex(ir.Invalid, 'impl Shared.first'):
                scopes.validate(evidence.Sources(root), baseline, checks)
            refresh = task('refresh', self.first, 'rust')
            refresh['changes'] = []
            refresh['sources'] = [dict(tasks['first']['sources'][0], predecessors=['first'],
                                       sha256=scopes.units(path, target.read_text())['impl Shared.first'])]
            _, renewed = changes.resolve(tasks | {'refresh':refresh}, self.records, ROOT)
            scopes.validate(evidence.Sources(root), baseline, renewed)
            self.assertEqual(baseline, {path: scopes.units(path, original)})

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
