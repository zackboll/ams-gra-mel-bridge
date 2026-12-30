"""Task DAG, scoped evidence and real Git integration qualification."""
import copy
import itertools
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_delta as delta
import mel_evidence as evidence
import mel_facets as facets
import mel_python_abi as python_abi
import mel_python_exports as python_exports
import mel_reports as reports
import mel_scopes as scopes
import mel_abi_migration as migration
from mel_rust_abi import PATH as SYS, PREFIX as ABI, Inventory, digest as rust_abi_digest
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

    def test_additional_abi_requires_scoped_same_operation_dispatch(self):
        name = 'irmel-ada-052'
        record = load(ROOT / DOC / 'changes/ada/ir' / (name+'.json'))
        for change in record['changes']:
            if change['layer'] != 'native':
                continue
            key, row = change['id'], change['proposed']
            owned = {(s['path'], s['unit']) for s in record['sources'] if key in s['affected']}
            sources = evidence.Sources(ROOT)
            verify = lambda r, scopes: evidence.check_change('native', key, r, self.records, sources,
                                                             None, name, scopes)
            verify(row, owned)
            secondary = row['additional_abis'][0]
            with self.assertRaisesRegex(ir.Invalid, 'does not dispatch the pinned operation'):
                verify(row, owned - {(secondary['dispatch'], secondary['abi'])})
            duplicate = dict(row, additional_abis=[secondary, secondary])
            with self.assertRaisesRegex(ir.Invalid, 'duplicate additional ABI path'):
                verify(duplicate, owned)
            # The unrelated storage call is a real compiled/tested ABI and is
            # in the same source file. It cannot support an address getter.
            wrong = 'ams_mel_ir_buffer_read_storage'
            unrelated = dict(row, additional_abis=[dict(secondary, abi=wrong, symbol=wrong)])
            with self.assertRaisesRegex(ir.Invalid, 'does not dispatch the pinned operation'):
                verify(unrelated, owned | {(secondary['dispatch'], wrong)})

    def test_additional_abi_dispatch_chain_requires_each_scoped_hop(self):
        name = 'irmel-ada-053'
        record = load(ROOT / DOC / 'changes/ada/ir' / (name+'.json'))
        change = next(row for row in record['changes'] if row['layer'] == 'native')
        key, row = change['id'], change['proposed']
        owned = {(s['path'], s['unit']) for s in record['sources'] if key in s['affected']}
        sources = evidence.Sources(ROOT)
        evidence.check_change('native', key, row, self.records, sources, None, name, owned)
        first = row['additional_abis'][0]
        helper = first['dispatch_chain'][0]
        for candidate, checkpoints in (
            (row, owned - {(first['dispatch'], helper)}),
            (dict(row, additional_abis=[dict(first, dispatch_chain=first['dispatch_chain'][1:])]), owned),
        ):
            with self.assertRaisesRegex(ir.Invalid, 'does not dispatch the pinned operation'):
                evidence.check_change('native', key, candidate, self.records, sources, None, name, checkpoints)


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

    def test_prioritized_task_requires_scoped_python_evidence(self):
        tasks = changes.read(ROOT / changes.CHANGES)
        decisions, checks = changes.resolve(tasks, self.records, ROOT)
        key = 'ir:type:ams::iface::irmel::PrioritizedTrackListCmd'
        owner, decision, owned, historical = decisions['python', key]
        self.assertFalse(historical)
        sources = evidence.Sources(ROOT)

        def verify(checkpoints):
            evidence.check_change('python', key, decision['proposed'], self.records, sources,
                                  decision['audit'], owner, checkpoints)

        verify(owned)
        for scope, diagnostic in (
                (('python/ams_mel/_native_ir.py', 'decl:ir.IrPrioritizedTrackListCmdV1'),
                 r'missing Python ABI declaration scopes: .*\bir\.IrPrioritizedTrackListCmdV1\b'),
                (('python/ams_mel/ir.py', 'export:SchedulingPrioritizedTrackListCommand'),
                 r'missing canonical Python export scope: .*#export:SchedulingPrioritizedTrackListCommand$')):
            with self.subTest(scope=scope):
                # Ownership is separate from the live checkpoint graph. A
                # globally reviewed declaration cannot substitute for the
                # declaration attested by this decision.
                self.assertIn(scope, checks)
                self.assertIn(scope, owned)
                with self.assertRaisesRegex(ir.Invalid, diagnostic):
                    verify(owned - {scope})

    def test_prioritized_task_rejects_incomplete_declaration_closures(self):
        tasks = changes.read(ROOT / changes.CHANGES)
        for path, unit, dependency, digest, diagnostic in (
                ('python/ams_mel/_native_ir.py', 'decl:ir.IrPrioritizedTrackListCmdV1',
                 'ir.IrTrackDataV1', python_abi.digest,
                 'Python ctypes declaration or dependencies require review'),
                (SYS, ABI+'ams_mel_ir_health_lf_status_open', 'AmsMelIrLfStatusMetadata', rust_abi_digest,
                 'Rust ABI declaration or dependencies require review')):
            with self.subTest(unit=unit):
                scope = path, unit
                nodes = {name: entry for name, record in tasks.items() for entry in record['sources']
                         if (entry['path'], entry['unit']) == scope}
                _, tips = changes.lineage(scope, nodes)
                self.assertTrue(tips)
                # Add a source-only successor of every live tip, retaining
                # all affected IDs from the current declaration lineage.
                entry = dict(copy.deepcopy(self.current_scopes[scope]), path=path, unit=unit,
                             predecessors=sorted(tips),
                             affected=sorted({key for node in nodes.values() for key in node['affected']}))
                del entry['dependencies'][dependency]
                entry['sha256'] = digest(sorted(entry['dependencies'].items()))
                proposal = task('incomplete-declaration-closure', self.python, 'python')
                proposal.update(changes=[], sources=[entry])
                decisions, checks = changes.resolve(tasks | {proposal['task']: proposal}, self.records, ROOT)
                self.assertEqual(checks[scope], {key: entry[key] for key in ('sha256', 'dependencies')})
                with self.assertRaisesRegex(ir.Invalid, diagnostic+': '+re.escape(unit)+'$'):
                    evidence.classifications(ROOT, self.records, self.legacy, decisions, checks)

    def test_rf_version_raw_decision_requires_its_own_rust_declaration(self):
        # A second attestation in this Python proposal is not a substitute
        # for the checkpoint owned by the merged Rust raw-binding decision.
        tasks = changes.read(ROOT / changes.CHANGES)
        decisions, _ = changes.resolve(tasks, self.records, ROOT)
        key = 'AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const'
        task_name, decision, checkpoints, _ = decisions['rust', key]
        row = decision['proposed']
        unit = (SYS, ABI+row['abi'])
        self.assertIn(unit, checkpoints)
        with self.assertRaisesRegex(ir.Invalid, 'missing raw declaration scope'):
            evidence.check_change('rust', key, row, self.records, evidence.Sources(ROOT),
                                  None, task_name, checkpoints - {unit})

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
        sources = evidence.Sources(ROOT)
        if lang == 'rust':
            roots = {entry['abi'] for entry in entries}
            for source in result['sources']:
                if '/src/' in source['path']:
                    roots |= migration.dispatch_roots(sources.fragments(source['path'])[source['unit']],
                                                      sources.rust_abi())
            for name in sorted(roots):
                result['sources'].append(dict(path=SYS, unit=ABI+name, affected=[key], predecessors=['baseline'],
                                              **migration.checkpoint(sources.rust_abi(), name)))
        elif lang == 'python':
            index = sources.python_abi()
            roots = set()
            for source in result['sources'][::2]:
                path, unit = source['path'], source['unit']
                roots |= index.references(sources.read(path), unit)
                owner = python_exports.PREFIX+unit.split('.')[0]
                export_path, _ = sources.python_composition()[1][unit.split('.')[0]]
                result['sources'].append(dict(path=export_path, unit=owner, predecessors=['baseline'], affected=[key],
                                              sha256=scopes.units(export_path, sources.read(export_path))[owner]))
            for name in sorted(roots):
                result['sources'].append(dict(path=index.owner[name], unit=python_abi.PREFIX+name,
                                              predecessors=['baseline'], affected=[key],
                                              **python_abi.checkpoint(index, name)))
        return result

    def abi_task(self, key, scopes_, test, roots, *, root=ROOT, stale=None):
        """Existing direct Rust row, owned dispatch scopes and ABI declarations."""
        row = load(ROOT / DOC / 'rust' / 'ir.json')[key]
        result = task('abi', key, 'rust')
        result['evidence'] = row['task']
        result['changes'][0]['proposed'] = row
        for path, unit in [*((row['dispatch'], s) for s in scopes_), (row['test'], test)]:
            result['sources'].append(dict(path=path, unit=unit, predecessors=['baseline'], affected=[key],
                                          sha256=scopes.units(path, (root / path).read_text())[unit]))
        index = evidence.Sources(root).rust_abi()
        for name in sorted(roots):
            review = migration.checkpoint((stale or {}).get(name, index), name)
            result['sources'].append(dict(path=SYS, unit=ABI+name, affected=[key], predecessors=['baseline'],
                                          **review))
        return result

    def check_abi(self, result, root=ROOT):
        """The production gates: declaration closures, then the change rules."""
        decisions, checks = changes.resolve({'abi': result}, self.records, ROOT)
        sources = evidence.Sources(root)
        if root != ROOT:
            # The copied tree holds only the Rust inputs under test. Native
            # definitions and binding paths are checked against ROOT elsewhere;
            # the Rust import identity, scopes and closures are not stubbed.
            sources.abi = sources.binding = lambda *args: None
        migration.validate(root, sources, {k: v for k, v in (self.current_scopes | checks).items() if k[0] == SYS})
        ((lang, key), (name, item, owned, _)), = decisions.items()
        evidence.check_change(lang, key, item['proposed'], self.records, sources, None, name, owned)

    def test_direct_abi_dependencies_of_precise_scopes(self):
        key = 'ir:operation:ams::iface::irmel::C2Channel::send(ConfigSetCommand)'
        dispatch = 'rust/ams-mel-ir/src/ir_config_set.rs'
        test = 'public_construction_and_compiled_provider_field_fidelity'
        caller, sibling = 'impl ControlChannel.submit_config_set', 'impl ConfigSetCommand.to_raw'
        index, docs = evidence.Sources(ROOT).rust_abi(), evidence.Sources(ROOT).fragments(dispatch)
        primary = 'ams_mel_ir_c2_submit_config_set'
        self.assertEqual(index.references(docs[caller]), {primary})
        helper = index.references(docs[sibling])
        self.assertTrue(helper and primary not in helper)
        # Valid: the precise calling scope and its direct ABI dependency.
        self.check_abi(self.abi_task(key, [caller], test, {primary}))
        # Missing primary ABI declaration.
        with self.assertRaisesRegex(ir.Invalid, 'missing Rust ABI declaration scopes: '+primary+'$'):
            self.check_abi(self.abi_task(key, [caller], test, set()))
        # An unrelated sibling cannot substitute for the dispatching scope.
        with self.assertRaisesRegex(ir.Invalid, 'no attested dispatch scope references Rust ABI '+primary):
            self.check_abi(self.abi_task(key, [sibling], test, helper | {primary}))
        # Each additional owned scope contributes its own direct dependencies,
        # independent of the scope's name; supplying them makes it valid.
        both = [caller, sibling]
        with self.assertRaisesRegex(ir.Invalid, 'missing Rust ABI declaration scopes: '+', '.join(sorted(helper))):
            self.check_abi(self.abi_task(key, both, test, {primary}))
        self.check_abi(self.abi_task(key, both, test, helper | {primary}))
        # A stale review of a dependency fails its own closure check.
        changed = Inventory((ROOT / SYS).read_text().replace('pub struct AmsMelIrConfigSetCommandV1 {',
                                                             'pub struct AmsMelIrConfigSetCommandV1 {\n    pub x: u8,'))
        stale = {name: changed for name in helper}
        with self.assertRaisesRegex(ir.Invalid, 'require review: abi:'+sorted(helper)[0]):
            self.check_abi(self.abi_task(key, both, test, helper | {primary}, stale=stale))

    def test_whole_file_dispatch_dependencies(self):
        # R1 P2 reproduction: a direct constant inside submit_mode, whose file
        # falls back to `file` (local macro_rules!), refreshed as a whole.
        key = 'ir:operation:ams::iface::irmel::C2Channel::send(ModeCmd)'
        mode, primary = 'rust/ams-mel-ir/src/ir_mode.rs', 'ams_mel_ir_c2_submit_mode'
        test = 'every_published_state_and_mode_including_standby_unused'
        constant = 'AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for path in (mode, 'rust/ams-mel/tests/ir_mode.rs', SYS, 'native/src/exports.map', migration.FILE,
                         'docs/rust-ir-009-general-mode-command.md'):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes((ROOT / path).read_bytes())
            anchor = '        let command = command.to_raw()?;\n'
            text = (root / mode).read_text()
            self.assertEqual(text.count(anchor), 1)
            (root / mode).write_text(text.replace(anchor, anchor+'        let _ = sys::'+constant+';\n'))
            sources = evidence.Sources(root)
            self.assertEqual(set(sources.fragments(mode)), {'file'})
            every = sources.rust_abi().references(sources.fragments(mode)['file'])
            self.assertLess({primary, constant}, every)
            changed = Inventory(re.sub(r'(pub const '+constant+r': u32 = )(\d+);',
                                       lambda m: m[1]+str(int(m[2])+100)+';', (root / SYS).read_text()))
            for name, roots, stale, error in (
                    ('primary only', {primary}, None, 'missing Rust ABI declaration scopes: .*\\b'+constant),
                    ('missing constant', every - {constant}, None,
                     'missing Rust ABI declaration scopes: '+constant+'$'),
                    ('stale constant', every, {constant: changed}, 'require review: abi:'+constant+'$'),
                    ('complete', every, None, None)):
                result = self.abi_task(key, ['file'], test, roots, root=root, stale=stale)
                with self.subTest(name=name):
                    if error is None:
                        self.check_abi(result, root)
                    else:
                        with self.assertRaisesRegex(ir.Invalid, error):
                            self.check_abi(result, root)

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
