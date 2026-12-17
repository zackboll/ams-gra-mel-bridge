"""Positive and negative Python policy controls; never edit the checkout."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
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

    def test_current_bindings_match_native_exports(self):
        abi.check_exports(self.index, (ROOT / EXPORTS_MAP).read_text())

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
        prelude = 'from . import _native\n'
        self.assertEqual(self.index.references(prelude+'x = _native.ams_mel_ir_buffer_close'),
                         {'ir.ams_mel_ir_buffer_close'})
        for fragment in ('from ._native_ir import ams_mel_ir_buffer_close', 'getattr(_native, name)',
                         'import ams_mel._native_ir as raw', 'raw = _native', 'ams_mel._native.foo',
                         'getattr(_native, 1)', 'def shadow(_native):\n    return _native.foo',
                         'getattr = custom\ngetattr(_native, "ams_mel_ir_buffer_close")',
                         'globals()["_native"].ams_mel_ir_buffer_close',
                         'from . import _native as raw\nraw = None\ndef helper():\n    return raw.foo'):
            with self.subTest(fragment=fragment), self.assertRaises(abi.Unsupported):
                self.index.references(prelude+fragment)
        with self.assertRaisesRegex(abi.Unsupported, 'unresolved ctypes facade name'):
            self.index.references('_native.ams_mel_ir_buffer_close')
        with self.assertRaises(ir.Invalid):
            self.index.references(prelude+'_native.ams_mel_ir_not_declared')
        module = '''from . import _native as raw
class Buffer:
    def close(self):
        return getattr(raw, 'ams_mel_ir_buffer_close')
    def flags(self):
        return raw.ams_mel_ir_buffer_get_flags
'''
        self.assertEqual(self.index.references(module, 'Buffer.close'), {'ir.ams_mel_ir_buffer_close'})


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
        reconstructed = json.dumps(freeze.reproduce(), sort_keys=True, indent=2)+'\n'
        self.assertEqual(reconstructed.encode(), (ROOT / migration.FILE).read_bytes())

    def test_bare_git_reconstructs_without_current_sources(self):
        import freeze_mel_python_migration as freeze

        # Only the object database is available. A live declaration, export,
        # regression probe or task record cannot affect reconstruction.
        with tempfile.TemporaryDirectory() as folder:
            git_dir = freeze.git('rev-parse', '--path-format=absolute', '--git-common-dir').decode().strip()
            (Path(folder) / '.git').write_text(f'gitdir: {git_dir}\n')
            self.assertEqual(json.dumps(freeze.reproduce(Path(folder)), sort_keys=True, indent=2)+'\n',
                             (ROOT / migration.FILE).read_text())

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


class SafeClaims(unittest.TestCase):
    KEY = 'rf:operation:ams::iface::rfmel::StatusControl::commandState(ams::iface::mel::MFA_State)'
    PUBLIC = 'python/ams_mel/_rf_admin.py'
    DISPATCH = 'python/ams_mel/_policy_dispatch_fixture.py'
    CONVERSION = 'python/ams_mel/_policy_convert_fixture.py'
    METHOD = 'RFAdmin.command_state'
    ABI = 'rf.ams_mel_rf_admin_command_state'
    CONSTANT = 'common.AMS_MEL_PROVIDER_EXCEPTION'
    CONVERTED = 'rf.RfAdminHandle'
    EXPORT = 'export:RFAdmin'

    def test_safe_claim_in_production_validator(self):
        import check_mel_api_coverage as checker

        # Real catalogs, tokenized evidence, native bindings and current task
        # records; no stubs for binding, digest, source or coverage checks.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            tracked = subprocess.check_output(['git', 'ls-files', '-z', 'ada', 'docs', 'native', 'python', 'rust'],
                                              cwd=ROOT).decode().split('\0')
            for path in filter(None, tracked):
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, dest)
            task_name = 'rf-python-policy-regression-fixture'
            path = root / changes.CHANGES / 'python/rf' / (task_name+'.json')
            path.parent.mkdir(parents=True, exist_ok=True)
            row = json.loads((root / 'docs/coverage/python/rf.json').read_text())[self.KEY]
            row.update(dispatch=self.DISPATCH, conversion=self.CONVERSION)
            test = 'RFAdminTests.test_missing_interfaces_and_command_exceptions'
            # Use the real RF ABI and wrapper with a separately scoped
            # dispatch fixture. The constant occurs only in its helper.
            dispatch = '''from . import _native as raw

def dispatch(*args):
    return raw.ams_mel_rf_admin_command_state(*args)

def helper():
    return raw.AMS_MEL_PROVIDER_EXCEPTION
'''
            conversion = '''from . import _native as raw

def convert():
    return raw.RfAdminHandle()
'''
            (root / self.CONVERSION).write_text(conversion)
            (root / self.DISPATCH).write_text(dispatch)
            task = dict(task=task_name, reason='Exercise task-owned Python safe claim policies.',
                        evidence='docs/mel-parallel-002-python-parallel-development.md',
                        qualification='Synthetic source-evidence regression only.',
                        changes=[dict(id=self.KEY, layer='python', predecessors=['baseline'], proposed=row)])
            index = abi.Inventory({p: (root / p).read_text() for p in abi.PATHS})

            def scope(p, u):
                return dict(path=p, unit=u, sha256=units(p, (root / p).read_text())[u],
                            predecessors=['baseline'], affected=[self.KEY])

            def declaration(key):
                return dict(path=index.owner[key], unit=abi.PREFIX+key, predecessors=['baseline'],
                            affected=[self.KEY], **abi.checkpoint(index, key))

            def check(checkpoints, error=None):
                path.write_text(json.dumps(dict(task, sources=checkpoints)))
                if error:
                    with self.assertRaisesRegex((ir.Invalid, abi.Unsupported), error):
                        checker.validate(root)
                else:
                    self.assertEqual(checker.validate(root)[2]['python'][self.KEY]['status'], 'complete')

            primary, helper, conversion_decl = map(declaration, (self.ABI, self.CONSTANT, self.CONVERTED))
            export = scope('python/ams_mel/rf.py', self.EXPORT)
            common = [scope(self.PUBLIC, self.METHOD), scope(self.CONVERSION, 'convert'),
                      scope(row['test'], test), export]
            dispatch_scopes = [scope(self.DISPATCH, unit) for unit in ('dispatch', 'helper')]
            complete = common + dispatch_scopes + [primary, helper, conversion_decl]
            check(complete)
            for omitted, expected in ((primary, self.ABI), (helper, self.CONSTANT), (conversion_decl, self.CONVERTED)):
                with self.subTest(omitted=omitted['unit']):
                    check([c for c in complete if c != omitted], 'missing Python ABI declaration scopes: '+expected)
            check([c for c in complete if c != export], 'missing canonical Python export scope')
            check([c for c in complete if c != dispatch_scopes[0]], 'no attested dispatch scope references Python ABI')
            changed = {p: (root / p).read_text() for p in abi.PATHS}
            # Keep this fixture's helper independent of production claims on
            # AMS_MEL_OK, which would reject at the predecessor check before
            # reaching the stale-dependency check against source.
            changed[COMMON] = replace(changed[COMMON], 'AMS_MEL_PROVIDER_EXCEPTION = 6',
                                      'AMS_MEL_PROVIDER_EXCEPTION = 99')
            stale = dict(helper, **abi.checkpoint(abi.Inventory(changed), self.CONSTANT))
            check([stale if c == helper else c for c in complete], 'require review: decl:'+self.CONSTANT)
            # Attest the whole file after making a conditional helper trigger
            # fallback. The aliased constant is still a direct dependency.
            (root / self.DISPATCH).write_text(dispatch.replace(
                'def helper():\n    return raw.AMS_MEL_PROVIDER_EXCEPTION',
                'if True:\n    def helper():\n        return raw.AMS_MEL_PROVIDER_EXCEPTION'))
            whole = common+[scope(self.DISPATCH, 'file'), primary, conversion_decl]
            check(whole, 'missing Python ABI declaration scopes: '+self.CONSTANT)
            check(whole + [helper])
            for helper_body, expected in (('return getattr(raw, name)', 'dynamic ctypes facade lookup'),
                                          ('return raw.NO_SUCH_DECLARATION', 'missing Python declaration')):
                (root / self.DISPATCH).write_text(dispatch.replace('return raw.AMS_MEL_PROVIDER_EXCEPTION', helper_body))
                check(common+[scope(self.DISPATCH, unit) for unit in ('dispatch', 'helper')]+
                      [primary, conversion_decl], expected)


if __name__ == '__main__':
    unittest.main()
