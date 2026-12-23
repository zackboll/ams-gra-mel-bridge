"""Mutation controls for the declaration-specific Python enum evidence contract."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check_mel_api_coverage as checker
import mel_scoped_migration
from mel_changes import CHANGES, read, resolve
from mel_evidence import Sources, check_change
from mel_facets import facets
from mel_inventory import DOC, ROOT, inventory, ir, load, upstream
from mel_scopes import hashes, scoped_parts, validate


class BufferFlagEvidence(unittest.TestCase):
    header = 'native/include/ams_mel/abi.h'
    c_abi_units = tuple('cabi:AMS_MEL_IR_BUFFER_'+name for name in ('HOST', 'GPU', 'RDMA'))

    @classmethod
    def setUpClass(cls):
        cls.records, _ = inventory(*upstream(ROOT))
        cls.tasks = read(ROOT / CHANGES)
        cls.key = 'ir:type:ams::iface::irmel::BufferFlag'
        cls.name = 'py-mel-053-buffer-flag-audit'
        cls.change = cls.tasks[cls.name]['changes'][0]
        decisions, cls.scopes = resolve(cls.tasks, cls.records, ROOT)
        cls.owned = decisions['python', cls.key][2]
        cls.ids = {text: key for key, text in facets(cls.records[cls.key]).items()}
        cls.sources = Sources(ROOT)

    def check(self, sources, *, audit=None, owned=None):
        check_change('python', self.key, self.change['proposed'], self.records, sources,
                     self.change['audit'] if audit is None else audit, self.name,
                     self.owned if owned is None else owned)

    def altered_declaration(self, path, old, new):
        """Only the selected file is replaced in a disposable source fixture."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        target = root / path
        target.parent.mkdir(parents=True)
        reference = self.sources
        text = reference.read(path)
        self.assertEqual(text.count(old), 1)
        target.write_text(text.replace(old, new))

        class Fixture(Sources):
            def _read(self, name):
                return super()._read(name) if name == path else reference.read(name)

        fixture = Fixture(root)
        if path not in {partition for partition, unit in self.owned if unit.startswith('decl:')}:
            fixture.python_abi = reference.python_abi
        return fixture

    def test_complete_source_evidence(self):
        self.check(self.sources)

    def test_existing_enum_decisions_keep_their_mapping_and_gain_scopes(self):
        prior = 'mel-coverage-002-python-prioritized-audit'
        name = 'py-mel-053-r1-c-abi-enum-scopes'
        originals = {item['id']: item for item in self.tasks[prior]['changes']}
        decisions, _ = resolve(self.tasks, self.records, ROOT)
        for item in self.tasks[name]['changes']:
            key = item['id']
            with self.subTest(key=key):
                self.assertEqual(item, dict(originals[key], predecessors=[prior]))
                archived_scopes = {(s['path'], s['unit']) for s in self.tasks[prior]['sources']
                                   if key in s['affected']}
                owner, claim, owned, _ = decisions['python', key]
                self.assertEqual(owner, name)
                check_change('python', key, claim['proposed'], self.records, self.sources, claim['audit'],
                             owner, owned)
                self.assertTrue(owned - archived_scopes)
                with self.assertRaisesRegex(ir.Invalid, 'missing Python enum source scope: .*cabi:'):
                    check_change('python', key, claim['proposed'], self.records, self.sources, claim['audit'],
                                 owner, archived_scopes)
                check_change('python', key, item['proposed'], self.records, self.sources, item['audit'],
                             prior, archived_scopes)
                # The archived record, not an enum name, owns the exception.
                altered = dict(item['audit'], contract='Altered claim.')
                with self.assertRaisesRegex(ir.Invalid, 'missing Python enum source scope: .*cabi:'):
                    check_change('python', key, item['proposed'], self.records, self.sources, altered,
                                 prior, archived_scopes)

    def test_missing_or_invented_upstream_facet(self):
        for extra in (False, True):
            with self.subTest(extra=extra):
                audit = copy.deepcopy(self.change['audit'])
                if extra:
                    audit['facets']['0' * 20] = dict(state='represented', target='INVENTED')
                else:
                    del audit['facets'][self.ids['RDMA']]
                with self.assertRaisesRegex(ir.Invalid, 'missing or orphan facet'):
                    self.check(self.sources, audit=audit)

    def test_subset_cannot_be_complete(self):
        audit = copy.deepcopy(self.change['audit'])
        audit['facets'][self.ids['RDMA']]['state'] = 'unverified'
        with self.assertRaisesRegex(ir.Invalid, 'incomplete facet: RDMA'):
            self.check(self.sources, audit=audit)

    def test_invented_duplicate_and_swapped_targets(self):
        for host, gpu in [('INVENTED', 'GPU'), ('HOST', 'HOST'), ('GPU', 'HOST')]:
            with self.subTest(host=host, gpu=gpu):
                audit = copy.deepcopy(self.change['audit'])
                audit['facets'][self.ids['Host']]['target'] = host
                audit['facets'][self.ids['GPU']]['target'] = gpu
                diagnostic = 'duplicate target' if host == gpu else 'incorrect Python enum facet'
                with self.assertRaisesRegex(ir.Invalid, diagnostic):
                    self.check(self.sources, audit=audit)

    def test_incorrect_numeric_mapping_in_member_partition_and_header(self):
        public = self.change['audit']['public']
        for path, before, after, diagnostic in (
            (public, 'HOST = _native.AMS_MEL_IR_BUFFER_HOST', 'HOST = _native.AMS_MEL_IR_BUFFER_GPU',
             'incorrect pinned Python enum value: HOST'),
            ('python/ams_mel/_native_ir.py', 'AMS_MEL_IR_BUFFER_HOST, AMS_MEL_IR_BUFFER_GPU,',
             'AMS_MEL_IR_BUFFER_GPU, AMS_MEL_IR_BUFFER_HOST,', 'incorrect Python/C ABI enum value: HOST'),
            (self.header, 'AMS_MEL_IR_BUFFER_HOST UINT32_C(0)',
             'AMS_MEL_IR_BUFFER_HOST UINT32_C(4)', 'incorrect Python/C ABI enum value: HOST'),
        ):
            with self.subTest(path=path), self.assertRaisesRegex(ir.Invalid, diagnostic):
                self.check(self.altered_declaration(path, before, after))

    def test_missing_required_source_dependencies(self):
        for path, unit in (
            (self.change['audit']['public'], '@context'),
            (self.change['audit']['conversion'], 'HostBuffer.flags'),
            ('python/ams_mel/ir.py', 'export:BufferFlag'),
            ('python/ams_mel/_native_ir.py', 'decl:ir.AMS_MEL_IR_BUFFER_RDMA'),
        ):
            with self.subTest(unit=unit), self.assertRaisesRegex(ir.Invalid, 'missing .*scope'):
                self.assertIn((path, unit), self.owned)
                self.check(self.sources, owned=self.owned - {(path, unit)})

    def test_each_c_abi_declaration_scope_is_required(self):
        for unit in self.c_abi_units:
            scope = (self.header, unit)
            with self.subTest(unit=unit):
                self.assertIn(scope, self.owned)
                with self.assertRaisesRegex(ir.Invalid, 'missing Python enum source scope: .*'+unit):
                    self.check(self.sources, owned=self.owned - {scope})

    def test_full_validation_requires_the_exact_c_abi_evidence(self):
        host = self.c_abi_units[0]
        unrelated = 'cabi:AMS_MEL_IR_BUFFER_IMAGE_NULL'  # Also UINT32_C(0).
        for replace in (False, True):
            with self.subTest(replace=replace):
                tasks = dict(self.tasks)
                task = tasks[self.name] = copy.deepcopy(tasks[self.name])
                checkpoints = [s for s in task['sources'] if s['path'] == self.header and s['unit'] == host]
                checkpoint, = checkpoints
                if replace:
                    checkpoint.update(unit=unrelated, sha256=hashes(scoped_parts(
                        self.header, self.sources.read(self.header)))[unrelated])
                else:
                    task['sources'].remove(checkpoint)
                # Keep the real header and frozen native scopes intact; change
                # only the evidence this exact decision claims to own.
                with patch.object(checker.changes, 'read', return_value=tasks):
                    with self.assertRaisesRegex(ir.Invalid, 'missing Python enum source scope: .*'+host):
                        checker.validate()

    def test_stale_c_abi_evidence_rejected_without_numeric_drift(self):
        unit = self.c_abi_units[0]
        sources = self.altered_declaration(self.header, 'AMS_MEL_IR_BUFFER_HOST UINT32_C(0)',
                                           'AMS_MEL_IR_BUFFER_HOST  UINT32_C(0)')
        self.check(sources)  # Membership and numeric correspondence still pass.
        with self.assertRaisesRegex(ir.Invalid, 'composable source requires review: .*'+unit):
            mel_scoped_migration.expected(ROOT, sources, load(ROOT / DOC / 'scopes.json'), self.scopes)

    def test_stale_enum_source_scope(self):
        path = self.change['audit']['public']
        unit = (path, '@context')
        sources = self.altered_declaration(path, 'Published IR ``BufferFlag`` bookkeeping alternatives.',
                                           'Pinned IR ``BufferFlag`` bookkeeping alternatives.')
        self.check(sources)  # Semantics still pass; the reviewed source no longer does.
        with self.assertRaisesRegex(ir.Invalid, r'source requires review:\n.*_buffer\.py#@context'):
            validate(sources, {}, {unit: self.scopes[unit]})

    def test_noncanonical_export_and_enum_base(self):
        public = self.change['audit']['public']
        with self.assertRaisesRegex(ir.Invalid, 'unsupported Python IntEnum declaration'):
            self.check(self.altered_declaration(public, 'class BufferFlag(IntEnum):', 'class BufferFlag(int):'))
        with self.assertRaisesRegex(ir.Invalid, 'noncanonical Python enum'):
            self.check(self.altered_declaration('python/ams_mel/ir.py', 'from ._buffer import (',
                                                'from ._other import ('))

    def test_added_member_and_non_pinned_order(self):
        public = self.change['audit']['public']
        for old, new in (
            ('    RDMA = _native.AMS_MEL_IR_BUFFER_RDMA', '    RDMA = _native.AMS_MEL_IR_BUFFER_RDMA\n    SPARE = 3'),
            ('    HOST = _native.AMS_MEL_IR_BUFFER_HOST\n    GPU = _native.AMS_MEL_IR_BUFFER_GPU',
             '    GPU = _native.AMS_MEL_IR_BUFFER_GPU\n    HOST = _native.AMS_MEL_IR_BUFFER_HOST'),
        ):
            with self.subTest(new=new), self.assertRaisesRegex(ir.Invalid, 'incomplete or unordered Python enum'):
                self.check(self.altered_declaration(public, old, new))
