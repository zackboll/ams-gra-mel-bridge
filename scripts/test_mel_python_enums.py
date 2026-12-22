"""Mutation controls for the declaration-specific Python enum evidence contract."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mel_changes import CHANGES, read, resolve
from mel_evidence import Sources, check_change
from mel_facets import facets
from mel_inventory import ROOT, inventory, ir, upstream
from mel_scopes import validate


class BufferFlagEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, _ = inventory(*upstream(ROOT))
        tasks = read(ROOT / CHANGES)
        cls.key = 'ir:type:ams::iface::irmel::BufferFlag'
        cls.name = 'py-mel-053-buffer-flag-audit'
        cls.change = tasks[cls.name]['changes'][0]
        decisions, cls.scopes = resolve(tasks, cls.records, ROOT)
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
            ('native/include/ams_mel/abi.h', 'AMS_MEL_IR_BUFFER_HOST UINT32_C(0)',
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
