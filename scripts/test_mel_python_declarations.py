"""Negative and positive controls for MEL-PARALLEL-002 Python declaration evidence.

Every mutation is applied to an in-memory copy of the real sources; the
checkout is never edited. Each control asserts the specific rejection.
"""
import copy
import json
import unittest

import mel_changes as changes
import mel_python_abi as abi
import mel_python_exports as exports
import mel_python_migration as migration
from mel_inventory import ROOT, ir
from mel_scopes import units

IR, RF, COMMON = abi.PARTITIONS['ir'], abi.PARTITIONS['rf'], abi.PARTITIONS['common']
EXPORTS_MAP = 'native/src/exports.map'


def replace(source, before, after):
    assert source.count(before) >= 1, before
    return source.replace(before, after, 1)


class Declarations(unittest.TestCase):
    def setUp(self):
        self.texts = {path: (ROOT / path).read_text() for path in abi.PATHS}
        self.index = abi.Inventory(self.texts)

    def mutate(self, path, before, after):
        changed = dict(self.texts)
        changed[path] = replace(changed[path], before, after)
        return changed

    def closure(self, changed, key):
        return abi.checkpoint(abi.Inventory(changed), key)

    def test_complete_and_exact_inventory(self):
        self.assertEqual(len(self.index.local), 1300)
        self.assertEqual({d: len(n) for d, n in self.index.bound.items()}, {'common': 6, 'ir': 250, 'rf': 124})
        abi.check_exports(self.index, (ROOT / EXPORTS_MAP).read_text())
        self.assertEqual(migration.read(ROOT)['baseline']['declarations'], self.index.local)

    def test_unrelated_sibling_additions_keep_both_domains(self):
        keys = ('ir.ams_mel_ir_buffer_get_flags', 'rf.ams_mel_rf_admin_open', 'common.ams_mel_session_open')
        before = {k: abi.checkpoint(self.index, k) for k in keys}
        changed = dict(self.texts)
        changed[IR] = replace(changed[IR], '\nBOUND_FUNCTION_NAMES', '\nAMS_MEL_IR_FIXTURE = 7\n\nBOUND_FUNCTION_NAMES')
        changed[RF] = replace(changed[RF], '\nBOUND_FUNCTION_NAMES', '\nAMS_MEL_RF_FIXTURE = 9\n\nBOUND_FUNCTION_NAMES')
        after = abi.Inventory(changed)
        self.assertEqual(before, {k: abi.checkpoint(after, k) for k in keys})

    def test_shared_dependency_changes_invalidate_dependents(self):
        key = 'rf.ams_mel_rf_admin_open'
        for before, after in (('CharPointer = ctypes.POINTER(ctypes.c_char)', 'CharPointer = ctypes.POINTER(ctypes.c_byte)'),
                              ('_LIBRARY = ctypes.CDLL(str(_library_path()))',
                               '_LIBRARY = ctypes.CDLL(str(_library_path()), use_errno=True)')):
            with self.subTest(shared=before):
                self.assertNotEqual(abi.checkpoint(self.index, key), self.closure(self.mutate(COMMON, before, after), key))

    def test_signature_layout_constant_and_alias_changes_are_detected(self):
        mutations = {
            'argtypes': ('ir.ams_mel_ir_buffer_close', IR,
                         'ams_mel_ir_buffer_close.argtypes = [ctypes.POINTER(IrBufferHandle), *_CHANNEL_DIAGNOSTIC]',
                         'ams_mel_ir_buffer_close.argtypes = [IrBufferHandle, *_CHANNEL_DIAGNOSTIC]'),
            'restype': ('ir.ams_mel_ir_buffer_close', IR, 'ams_mel_ir_buffer_close.restype = ctypes.c_int32',
                        'ams_mel_ir_buffer_close.restype = ctypes.c_uint32'),
            'layout': ('ir.ams_mel_ir_buffer_get_info', IR, '("storage_size", ctypes.c_uint64),',
                       '("storage_size", ctypes.c_uint32),'),
            'packing': ('ir.ams_mel_ir_buffer_get_info', IR, 'class IrBufferInfoV1(ctypes.Structure):\n',
                        'class IrBufferInfoV1(ctypes.Structure):\n    _pack_ = 1\n'),
            'alias': ('ir.ams_mel_ir_buffer_close', IR, 'IrBufferHandle = ctypes.c_void_p',
                      'IrBufferHandle = ctypes.c_size_t'),
            'opaque handle': ('rf.ams_mel_rf_va_status_subscription_wait', RF,
                              'RfVaSubscriptionHandle = ctypes.POINTER(_RfVaSubscription)',
                              'RfVaSubscriptionHandle = ctypes.c_void_p'),
        }
        for name, (key, path, before, after) in mutations.items():
            with self.subTest(mutation=name):
                self.assertNotEqual(abi.checkpoint(self.index, key), self.closure(self.mutate(path, before, after), key))

    def test_transitive_constant_changes_are_detected(self):
        # The current ABI has no constant-sized array; inject one to prove the
        # closure follows constants, then change only that constant.
        fixture = self.mutate(IR, '("storage_size", ctypes.c_uint64),',
                              '("storage_size", ctypes.c_uint64 * AMS_MEL_IR_TIGHT_U16),')
        changed = dict(fixture)
        changed[IR] = replace(changed[IR], 'AMS_MEL_IR_TIGHT_U16 = 2', 'AMS_MEL_IR_TIGHT_U16 = 3')
        key = 'ir.ams_mel_ir_buffer_get_info'
        self.assertIn('ir.AMS_MEL_IR_TIGHT_U16', abi.Inventory(fixture).closure([key]))
        self.assertNotEqual(self.closure(fixture, key), self.closure(changed, key))

    def test_fail_closed_grammar(self):
        rejections = {
            'contradictory function': (IR, '\nBOUND_FUNCTION_NAMES',
                                       '\nams_mel_ir_buffer_close = _LIBRARY.ams_mel_ir_buffer_close\n\nBOUND_FUNCTION_NAMES',
                                       'repeated declaration'),
            'renamed native symbol': (IR, 'ams_mel_ir_buffer_close = _LIBRARY.ams_mel_ir_buffer_close',
                                      'ams_mel_ir_buffer_close = _LIBRARY.ams_mel_ir_buffer_open',
                                      'differs from its symbol'),
            'missing dependency': (IR, 'IrBufferHandle = ctypes.c_void_p\n', '', 'unresolved dependency'),
            'dynamic attribute': (RF, 'RfAdminHandle = ctypes.c_void_p',
                                  'RfAdminHandle = getattr(ctypes, "c_void_p")', 'dynamic attribute lookup'),
            'exec': (RF, 'RfAdminHandle = ctypes.c_void_p', 'exec("RfAdminHandle = 1")', 'unsupported statement'),
            'conditional declaration': (RF, 'RfAdminHandle = ctypes.c_void_p',
                                        'if True:\n    RfAdminHandle = ctypes.c_void_p', 'unsupported conditional'),
            'late import': (RF, 'RfAdminHandle = ctypes.c_void_p', 'from . import _native_ir', 'late or nested import'),
            'stale inventory': (RF, '    "ams_mel_rf_admin_open",\n', '', 'differs from the bound functions'),
            'detached comment': (RF, '\nBOUND_FUNCTION_NAMES', '\n# orphan\n\nBOUND_FUNCTION_NAMES', 'detached comment'),
            'callback factory': (RF, 'RfAdminHandle = ctypes.c_void_p',
                                 'RfAdminHandle = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p)', None),
        }
        for name, (path, before, after, message) in rejections.items():
            with self.subTest(control=name):
                if message is None:
                    # A callback type is a supported ctypes declaration; its
                    # signature is part of the reviewed closure.
                    key = 'rf.ams_mel_rf_admin_open'
                    self.assertNotEqual(abi.checkpoint(self.index, key), self.closure(self.mutate(path, before, after), key))
                    continue
                with self.assertRaisesRegex(abi.Unsupported, message):
                    abi.Inventory(self.mutate(path, before, after))

    def test_ambiguous_ownership_and_cross_domain_dependency(self):
        moved = self.mutate(RF, '\nBOUND_FUNCTION_NAMES', '\nIrBufferHandle = ctypes.c_void_p\n\nBOUND_FUNCTION_NAMES')
        with self.assertRaisesRegex(abi.Unsupported, 'ambiguous declaration ownership'):
            abi.Inventory(moved)
        cross = self.mutate(RF, 'RfAdminHandle = ctypes.c_void_p', 'RfAdminHandle = IrBufferHandle')
        with self.assertRaisesRegex(abi.Unsupported, 'unresolved dependency'):
            abi.Inventory(cross)
        missing = self.mutate(RF, '\nBOUND_FUNCTION_NAMES', '\nams_mel_rf_fixture = _LIBRARY.ams_mel_rf_fixture\n'
                              'ams_mel_rf_fixture.argtypes = []\nams_mel_rf_fixture.restype = ctypes.c_int32\n'
                              '\nBOUND_FUNCTION_NAMES')
        missing[RF] = replace(missing[RF], 'BOUND_FUNCTION_NAMES = (\n', 'BOUND_FUNCTION_NAMES = (\n    "ams_mel_rf_fixture",\n')
        with self.assertRaisesRegex(ir.Invalid, 'declaration/export inventory mismatch'):
            abi.check_exports(abi.Inventory(missing), (ROOT / EXPORTS_MAP).read_text())

    def test_consumer_references_reject_partition_bypass(self):
        self.assertEqual(self.index.references('x = _native.ams_mel_ir_buffer_close'), {'ir.ams_mel_ir_buffer_close'})
        for fragment in ('from ._native_ir import ams_mel_ir_buffer_close', 'getattr(_native, name)'):
            with self.subTest(fragment=fragment), self.assertRaises(abi.Unsupported):
                self.index.references(fragment)
        with self.assertRaises(ir.Invalid):
            self.index.references('_native.ams_mel_ir_not_declared')


class Exports(unittest.TestCase):
    @staticmethod
    def reader(overrides=None):
        return lambda path: (overrides or {}).get(path) or (ROOT / path).read_text()

    def test_domain_units_are_independent(self):
        path = 'python/ams_mel/ir.py'
        text = (ROOT / path).read_text()
        before = units(path, text)
        added = replace(text, 'from ._buffer import (\n', 'from ._fixture import (\n    FixtureValue,\n)\n\nfrom ._buffer import (\n')
        added = replace(added, '__all__ = [\n', '__all__ = [\n    "FixtureValue",\n')
        after = units(path, added)
        self.assertEqual({k: v for k, v in after.items() if k != 'export:FixtureValue'}, before)
        moved = replace(text, 'from ._buffer import (\n    BufferFlag,\n', 'from ._buffer import (\n')
        moved = replace(moved, 'from ._comms_metadata import (\n',
                        'from ._other import (\n    BufferFlag,\n)\n\nfrom ._comms_metadata import (\n')
        self.assertNotEqual(units(path, moved)['export:BufferFlag'], before['export:BufferFlag'])

    def test_composition_rejects_conflicts_removals_and_dynamic_exports(self):
        rf = (ROOT / 'python/ams_mel/rf.py').read_text()
        conflict = replace(rf, 'from ._rf_admin import (\n', 'from ._session import (\n    Session,\n)\n\nfrom ._rf_admin import (\n')
        conflict = replace(conflict, '"RFAdmin",\n', '"RFAdmin",\n    "Session",\n')
        with self.assertRaisesRegex(ir.Invalid, 'conflicting public export: Session'):
            exports.exported(self.reader({'python/ams_mel/rf.py': conflict}))
        common = (ROOT / 'python/ams_mel/common.py').read_text()
        removed = replace(replace(common, '    UciId,\n', ''), '    "UciId",\n', '')
        with self.assertRaisesRegex(ir.Invalid, 'removed or duplicate original public export'):
            exports.exported(self.reader({'python/ams_mel/common.py': removed}))
        for dynamic in (rf + '\n__all__.append("RFAdmin")\n', replace(rf, '    RFAdmin,\n', '    RFAdmin as Admin,\n')):
            with self.assertRaises(exports.Unsupported):
                exports.parse(dynamic)


class Migration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import check_mel_api_coverage as checker
        cls.records = checker.validate()[0]

    def tasks(self):
        return changes.read(ROOT / changes.CHANGES)

    def test_reproducible_crosswalk(self):
        import freeze_mel_python_migration as freeze
        self.assertEqual(json.loads((ROOT / migration.FILE).read_text()), json.loads(json.dumps(freeze.reproduce())))

    def test_forged_dropped_or_rewritten_evidence_is_rejected(self):
        tasks = self.tasks()
        migration.preserve(ROOT, tasks)
        rewritten = copy.deepcopy(tasks)
        rewritten['rfmel-ada-001-provider-version']['qualification'] += ' '
        with self.assertRaisesRegex(ir.Invalid, 'rewritten Python migration task'):
            migration.preserve(ROOT, rewritten)
        dropped = copy.deepcopy(tasks)
        del dropped['py-mel-044-buffer-foundation']
        with self.assertRaisesRegex(ir.Invalid, 'missing or rewritten Python migration task'):
            migration.preserve(ROOT, dropped)
        task = tasks['irmel-ada-048']
        source = next(s for s in task['sources'] if s['path'] == abi.FACADE and s['unit'] == '@context')
        forged = dict(source, affected=source['affected']+['ir:type:ams::iface::irmel::Buffer'])
        with self.assertRaisesRegex(ir.Invalid, 'forged or altered retired checkpoint'):
            migration.project(ROOT, task, forged)

    def test_projection_preserves_predecessors_and_exact_affected_ids(self):
        tasks = self.tasks()
        projected = {}
        for name in ('irmel-ada-048', 'rfmel-ada-001-provider-version'):
            for source in tasks[name]['sources']:
                for entry in migration.project(ROOT, tasks[name], source) or ():
                    projected[name, entry['unit']] = entry
        snapshot = projected['rfmel-ada-001-provider-version', 'decl:ir.ams_mel_ir_stream_receive_snapshot_v2']
        self.assertEqual(snapshot['predecessors'], ['irmel-ada-048'])
        self.assertEqual(snapshot['affected'], ['ir:profile:Higher-bit-depth monochrome'])
        admin = projected['rfmel-ada-001-provider-version', 'decl:rf.ams_mel_rf_admin_get_provider_version']
        self.assertEqual(admin['affected'], ['AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const'])

    def test_stale_or_unreviewed_declarations_are_rejected(self):
        from mel_evidence import Sources
        sources = Sources(ROOT)
        _, checkpoints = changes.resolve(self.tasks(), self.records, ROOT)
        migration.validate(ROOT, sources, checkpoints)
        stale = dict(checkpoints)
        key = next(k for k in stale if k[0] == IR)
        stale[key] = dict(stale[key], sha256='0'*64)
        with self.assertRaisesRegex(ir.Invalid, 'require review'):
            migration.validate(ROOT, sources, stale)


if __name__ == '__main__':
    unittest.main()
