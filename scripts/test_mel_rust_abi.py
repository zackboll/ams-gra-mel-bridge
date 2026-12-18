"""Negative controls for declaration evidence and the independently pinned migration."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import mel_abi_migration as migration
import mel_changes as changes
import mel_rust_abi as rust_abi
from mel_evidence import Sources
from mel_inventory import ROOT, inventory, ir, sha, upstream
from mel_rust_abi import Inventory, PATH, PREFIX, Unsupported, check_exports


FIXTURE = '''
use std::ffi::{c_char, c_void};
pub const WIDTH: usize = 2;
pub type Word = u16;
pub type Callback = unsafe extern "C" fn(*const Record) -> Word;
#[repr(C)]
pub union Value { pub integer: Word, pub bytes: [u8; WIDTH] }
#[repr(C)]
pub struct Record { pub value: Value, pub other: *const Record }
#[repr(C)]
pub struct Handle { _private: [u8; 0] }
#[cfg(unix)]
#[link(name = "ams_mel_c")]
unsafe extern "C" {
    #[cfg_attr(target_os = "linux", allow(dead_code))]
    pub fn ams_mel_read(arg: *const Record, owner: *mut Handle, cb: Callback) -> Word;
    pub fn ams_mel_other(arg: *const c_char) -> u32;
}
'''


class AbiDeclarations(unittest.TestCase):
    def test_complete_inventory_and_independence(self):
        base = Inventory(FIXTURE)
        self.assertEqual(base.closure(['ams_mel_read']),
                         {'ams_mel_read', 'WIDTH', 'Word', 'Callback', 'Value', 'Record', 'Handle'})
        self.assertEqual(set(base.declarations)-base.closure(['ams_mel_read']), {'ams_mel_other'})
        following = FIXTURE.replace('pub fn ams_mel_other', 'pub fn ams_mel_added() -> u32; pub fn ams_mel_other')
        self.assertLessEqual(base.units.items(), Inventory(following).units.items())
        self.assertEqual(base.units, Inventory('// comment\n'+FIXTURE.replace('u16;', 'u16 ;')).units)

    def test_signatures_aliases_layout_linkage_constants_and_ownership(self):
        original = Inventory(FIXTURE)
        root, sibling = PREFIX+'ams_mel_read', PREFIX+'ams_mel_other'
        for before, after, affects_sibling in (
                ('arg: *const Record', 'arg: *mut Record', False),
                ('Word = u16', 'Word = u32', False),
                ('pub value: Value,', 'pub extra: u32, pub value: Value,', False),
                ('repr(C)', 'repr(C, packed)', False),
                ('pub bytes: [u8; WIDTH]', 'pub bytes: [u16; WIDTH]', False),
                ('unsafe extern "C" {', 'unsafe extern "system" {', True),
                ('extern "C" fn(*const Record)', 'extern "system" fn(*const Record)', False),
                ('WIDTH: usize = 2', 'WIDTH: usize = 3', False),
                ('pub fn ams_mel_read', 'pub(crate) fn ams_mel_read', False),
                ('target_os = "linux"', 'target_os = "freebsd"', False),
                ('cfg(unix)', 'cfg(windows)', True),
                ('link(name = "ams_mel_c")', 'link(name = "other")', True),
                ('pub fn ams_mel_read', '#[link_name = "ams_mel_new"] pub fn ams_mel_read', False)):
            with self.subTest(before=before):
                after = Inventory(FIXTURE.replace(before, after, 1))
                self.assertNotEqual(original.units[root], after.units[root])
                self.assertEqual(original.units[sibling] != after.units[sibling], affects_sibling)

    def test_moving_to_another_owner_and_missing_declaration(self):
        start = FIXTURE.index('    #[cfg_attr')
        end = FIXTURE.index('    pub fn ams_mel_other')
        removed = FIXTURE[:start]+FIXTURE[end:]
        self.assertNotIn(PREFIX+'ams_mel_read', Inventory(removed).units)
        moved = Inventory(removed+'extern "C" {\n'+FIXTURE[start:end]+'}\n')
        self.assertNotEqual(Inventory(FIXTURE).units[PREFIX+'ams_mel_read'], moved.units[PREFIX+'ams_mel_read'])

    def test_fail_closed_on_unrecognized_syntax_or_dependencies(self):
        for extra in ('unseen!(Extra);', 'mod outer { pub type Word = u64; }', 'pub type New = Missing;',
                      'pub type Unsupported = [u32; WIDTH + 1];', 'pub static X: u32 = 0;',
                      '#[new_attribute] pub type New = u32;', '#![no_std]',
                      'pub use somewhere::*;', 'pub union NotC { field: u32 }',
                      '#[repr(C)] pub struct std {}', '#[link(name = include!("x"))] extern "C" {}',
                      '#[cfg(windows)] extern "C" { pub fn ams_mel_read(); }',
                      'extern "C" { #[link_name = "ams_mel_read"] pub fn duplicate(); }'):
            with self.subTest(extra=extra), self.assertRaises(Unsupported):
                Inventory(FIXTURE+'\n'+extra)
        with self.assertRaisesRegex(Unsupported, 'dependency c_char'):
            Inventory(FIXTURE.replace('c_char, c_void', 'c_void'))
        with self.assertRaisesRegex(Unsupported, 'dependency WIDTH'):
            Inventory(FIXTURE.replace('pub const WIDTH: usize = 2;', ''))

    def test_global_export_version_and_inventory(self):
        abi = Inventory(FIXTURE)
        exports = 'AMS_MEL_0.1 { global: ams_mel_read; ams_mel_other; local: *; };'
        check_exports(abi, exports)
        for bad in (exports.replace('0.1', '0.2'), exports.replace('ams_mel_read;', ''),
                    exports.replace('ams_mel_other;', 'ams_mel_read; ams_mel_other;')):
            with self.subTest(bad=bad), self.assertRaises(ir.Invalid):
                check_exports(abi, bad)

    def test_empty_foreign_block_linkage_is_rejected(self):
        # R1 P1: an empty block carries its linkage into no declaration hash.
        for block in ('#[link(name = "m")]\nextern "C" {}', '#[link(name = "m")]\nunsafe extern "C" {}',
                      '#[cfg_attr(unix, link(name = "m"))]\nextern "C" {}',
                      '#[cfg_attr(unix, link(name = "m"))]\nunsafe extern "C" {}',
                      '#[cfg(unix)]\n#[link(name = "m", kind = "static")]\nunsafe extern "C" { }',
                      'extern "C" {}', 'unsafe extern "C" { /* nothing */ }'):
            with self.subTest(block=block), self.assertRaisesRegex(Unsupported, 'empty foreign block'):
                Inventory(FIXTURE+'\n'+block+'\n')
        # Linkage on anything other than a foreign block is never carried.
        for item in ('#[link(name = "m")]\npub type Extra = u32;',
                     '#[cfg_attr(unix, link(name = "m"))]\npub const EXTRA: u32 = 1;',
                     '#[cfg_attr(unix, link_section = ".x")]\n#[repr(C)]\npub struct Extra { pub a: u32 }'):
            with self.subTest(item=item), self.assertRaisesRegex(Unsupported, 'linkage attribute'):
                Inventory(FIXTURE+'\n'+item+'\n')

    def test_nonempty_foreign_block_linkage_is_per_declaration(self):
        # Preserve existing ownership: block linkage (including conditional
        # linkage) is hashed into each enclosed declaration only.
        original = Inventory(FIXTURE)
        plain = Inventory(FIXTURE+'\nextern "C" {\n    pub fn ams_mel_added() -> u32;\n}\n')
        for block in ('#[link(name = "m")]\nextern "C" {\n    pub fn ams_mel_added() -> u32;\n}',
                      '#[cfg_attr(unix, link(name = "m"))]\nunsafe extern "C" {\n'
                      '    pub fn ams_mel_added() -> u32;\n}'):
            with self.subTest(block=block):
                added = Inventory(FIXTURE+'\n'+block+'\n')
                self.assertLessEqual(original.units.items(), added.units.items())
                self.assertNotEqual(added.units[PREFIX+'ams_mel_added'], plain.units[PREFIX+'ams_mel_added'])
        conditional = Inventory(FIXTURE.replace('#[link(name = "ams_mel_c")]',
                                                '#[cfg_attr(unix, link(name = "ams_mel_c"))]'))
        self.assertNotEqual(original.units[PREFIX+'ams_mel_read'], conditional.units[PREFIX+'ams_mel_read'])
        self.assertNotEqual(original.units[PREFIX+'ams_mel_other'], conditional.units[PREFIX+'ams_mel_other'])
        self.assertEqual(original.units[PREFIX+'Word'], conditional.units[PREFIX+'Word'])

    def test_imported_symbol_identity(self):
        # R1 P3: exchanged targets keep the export *set* but not the mapping.
        exports = 'AMS_MEL_0.1 { global: ams_mel_read; ams_mel_other; local: *; };'
        swapped = Inventory(FIXTURE.replace('    pub fn ams_mel_read', '    #[link_name = "ams_mel_other"]\n'
                                            '    pub fn ams_mel_read').replace(
            '    pub fn ams_mel_other', '    #[link_name = "ams_mel_read"]\n    pub fn ams_mel_other'))
        self.assertEqual(swapped.exports, Inventory(FIXTURE).exports)
        with self.assertRaisesRegex(ir.Invalid, 'import mismatch: ams_mel_other -> ams_mel_read, '
                                                'ams_mel_read -> ams_mel_other'):
            check_exports(swapped, exports)
        with self.assertRaisesRegex(ir.Invalid, 'import mismatch: ams_mel_read -> ams_mel_other'):
            swapped.imported('ams_mel_read')
        # An explicit same-name link_name is still the correct import.
        same = Inventory(FIXTURE.replace('    pub fn ams_mel_read', '    #[link_name = "ams_mel_read"]\n'
                                         '    pub fn ams_mel_read'))
        check_exports(same, exports)
        self.assertEqual(same.imported('ams_mel_read'), 'ams_mel_read')
        abi = Inventory(FIXTURE)
        for name in ('ams_mel_absent', 'Record', 'Word', 'WIDTH', 'Callback'):
            with self.subTest(name=name), self.assertRaisesRegex(ir.Invalid, 'not a foreign function'):
                abi.imported(name)
        # Only an explicitly reviewed alias may import another symbol, and the
        # reviewed table cannot name an absent declaration.
        alias = Inventory(FIXTURE.replace('    pub fn ams_mel_read', '    #[link_name = "ams_mel_new"]\n'
                                          '    pub fn ams_mel_read'))
        renamed = exports.replace('ams_mel_read;', 'ams_mel_new;')
        with self.assertRaisesRegex(ir.Invalid, 'import mismatch'):
            check_exports(alias, renamed)
        with mock.patch.dict(rust_abi.REVIEWED_IMPORTS, {'ams_mel_read': 'ams_mel_new'}):
            check_exports(alias, renamed)
            self.assertEqual(alias.imported('ams_mel_read'), 'ams_mel_new')
            with self.assertRaisesRegex(ir.Invalid, 'import mismatch: ams_mel_read -> ams_mel_read'):
                check_exports(abi, exports)
        with mock.patch.dict(rust_abi.REVIEWED_IMPORTS, {'ams_mel_gone': 'ams_mel_gone'}):
            with self.assertRaisesRegex(ir.Invalid, 'without a declaration: ams_mel_gone'):
                check_exports(abi, exports)
        self.assertEqual(rust_abi.REVIEWED_IMPORTS, {})

    def test_production_imports_match_their_identities(self):
        abi = Inventory((ROOT / PATH).read_text())
        functions = [n for n, d in abi.declarations.items() if d.kind == 'fn']
        self.assertEqual(len(functions), 387)
        self.assertTrue(all(abi.imported(n) == n for n in functions))
        check_exports(abi, (ROOT / 'native/src/exports.map').read_text())

    def test_consumer_references(self):
        abi = Inventory(FIXTURE)
        for text, expected in (
                ('fn f() { unsafe { sys::ams_mel_read(x, y, z) }; }', {'ams_mel_read'}),
                ('fn f() { ams_mel_sys::ams_mel_other(p) }', {'ams_mel_other'}),
                ('fn f() -> sys::Record { sys::Record { value: v, other: o } }', {'Record'}),
                ('span!(Value, x)', {'Value'}),
                ('fn f() { let _ = [0u8; sys::WIDTH]; }', {'WIDTH'}),
                ('fn f() { // sys::ams_mel_read\n /* sys::Word /* nested */ sys::Word */ "sys::WIDTH"; }', set()),
                ('fn f() { r#"sys::ams_mel_read"#; b"Record"; \'a\'; let x: &\'static str = "x"; }', set()),
                ('use crate::{sys, Error};\nfn f() { sys::Word::default(); }', {'Word'}),
                ('use ams_mel_sys as sys;', set()),
                ('macro_rules! m { ($t:ident) => { sys::$t { data } }; }', set())):
            with self.subTest(text=text):
                self.assertEqual(abi.references(text), expected)
        for text, error in (('fn f() { sys::ams_mel_absent() }', 'unresolved Rust ABI reference'),
                            ('use ams_mel_sys as raw;', 'renamed Rust ABI import'),
                            ('use sys::ams_mel_read as read;', 'renamed Rust ABI import'),
                            ('fn f() { "unterminated }', 'unterminated literal'),
                            ('fn f() { r#"unterminated }', 'unterminated raw literal'),
                            ('fn f() { /* unterminated }', 'unterminated block comment')):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, error):
                abi.references(text)
        # Every source tree that can carry Rust ABI dispatch evidence resolves.
        production = Inventory((ROOT / PATH).read_text())
        consumers = sorted(p for crate in ('ams-mel-ir', 'ams-mel-rf', 'ams-mel-common')
                           for p in (ROOT / 'rust' / crate / 'src').rglob('*.rs'))
        self.assertGreater(len(consumers), 50)
        for path in consumers:
            production.references(path.read_text())
        self.assertIn('ams_mel_shutdown', production.references(
            (ROOT / 'rust/ams-mel-rf/src/lib.rs').read_text()))

    def gate_copy(self, tmp):
        root = Path(tmp)
        for name in (PATH, 'native/src/exports.map', migration.FILE):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes((ROOT / name).read_bytes())
        records, _ = inventory(*upstream(ROOT))
        _, checkpoints = changes.resolve(changes.read(ROOT / changes.CHANGES), records, ROOT)
        return root, {key: value for key, value in checkpoints.items() if key[0] == PATH}

    def test_production_gate_rejects_empty_linkage_and_swapped_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, checks = self.gate_copy(tmp)
            target = root / PATH
            original = target.read_text()
            migration.validate(root, Sources(root), checks)
            for block in ('#[link(name = "m")]\nextern "C" {}',
                          '#[cfg_attr(unix, link(name = "m"))]\nunsafe extern "C" {}'):
                target.write_text(original+'\n'+block+'\n')
                with self.subTest(block=block), self.assertRaisesRegex(Unsupported, 'empty foreign block'):
                    migration.validate(root, Sources(root), checks)
            admin, c2 = 'ams_mel_rf_admin_get_provider_version', 'ams_mel_rf_c2_get_provider_version'
            swapped = original.replace('    pub fn '+admin+'(', '    #[link_name = "'+c2+'"]\n    pub fn '+admin+'(')
            swapped = swapped.replace('    pub fn '+c2+'(', '    #[link_name = "'+admin+'"]\n    pub fn '+c2+'(')
            self.assertEqual(swapped.count('link_name'), 2)
            target.write_text(swapped)
            index = Inventory(swapped)
            self.assertEqual(index.exports, Inventory(original).exports)
            # Correctly refreshed declaration reviews do not make it valid.
            refreshed = checks | {(PATH, PREFIX+n): migration.checkpoint(index, n) for n in (admin, c2)}
            with self.assertRaisesRegex(ir.Invalid, f'import mismatch: {admin} -> {c2}, {c2} -> {admin}'):
                migration.validate(root, Sources(root), refreshed)
            # Per-claim resolution: real native evidence, exchanged Rust imports.
            raw = dict(status='raw_binding_only', abi=admin, raw=PATH)
            Sources(ROOT).check('rust', raw, admin)
            exchanged = Sources(ROOT)
            exchanged.rust_abi = lambda: index
            with self.assertRaisesRegex(ir.Invalid, f'import mismatch: {admin} -> {c2}'):
                exchanged.check('rust', raw, admin)
            for name in ('AmsMelProviderVersionV1', 'AMS_MEL_OK'):
                with self.subTest(name=name), self.assertRaisesRegex(ir.Invalid, 'not a foreign function'):
                    Sources(ROOT).rust_abi().imported(name)

    def test_incompatible_parallel_reviews_and_affected_id_preservation(self):
        unit = (PATH, PREFIX+'ams_mel_read')
        old = dict(migration.checkpoint(Inventory(FIXTURE), 'ams_mel_read'),
                   predecessors=['baseline'], affected=['left'])
        new = dict(migration.checkpoint(Inventory(FIXTURE.replace('Word = u16', 'Word = u32')), 'ams_mel_read'),
                   predecessors=['baseline'], affected=['right'])
        with self.assertRaisesRegex(ir.Invalid, 'contradictory'):
            changes.tip(unit, {'left': old, 'right': new}, declaration=True)
        with self.assertRaisesRegex(ir.Invalid, 'omits previously affected IDs'):
            changes.tip(unit, {'left': old, 'right': dict(new, predecessors=['left'])}, declaration=True)

    def test_blind_refresh_and_absent_or_unreviewed_inventory(self):
        # Exercise the production gate with exact fixture copies, not a mock validator.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exports = 'native/src/exports.map'
            for name in (PATH, exports, migration.FILE):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes((ROOT / name).read_bytes())
            target = root / PATH
            original = target.read_text()
            name = 'ams_mel_rf_admin_get_provider_version'
            reviewed = migration.checkpoint(Inventory(original), name)
            records, _ = inventory(*upstream(ROOT))
            _, checkpoints = changes.resolve(changes.read(ROOT / changes.CHANGES), records, ROOT)
            abi_checks = {key: value for key, value in checkpoints.items() if key[0] == PATH}
            migration.validate(root, Sources(root), abi_checks | {(PATH, PREFIX+name): reviewed})
            changed = original.replace('pub type AmsMelStatus = i32;', 'pub type AmsMelStatus = u32;')
            self.assertNotEqual(changed, original)
            target.write_text(changed)
            changed_index = Inventory(changed)
            alias_review = migration.checkpoint(changed_index, 'AmsMelStatus')
            forgery = dict(reviewed, sha256=changed_index.units[PREFIX+name])
            with self.assertRaisesRegex(ir.Invalid, 'dependencies require review'):
                # Check the deliberately stale entry first; ambient feature
                # reviews also cover any additive declarations in this tree.
                migration.validate(root, Sources(root), {(PATH, PREFIX+name): forgery,
                    (PATH, PREFIX+'AmsMelStatus'): alias_review, **{
                        key: value for key, value in abi_checks.items()
                        if key[1] not in {PREFIX+name, PREFIX+'AmsMelStatus'}}})
            target.write_text(original+'\npub const MEL_PARALLEL_001_UNREVIEWED: usize = 1;')
            with self.assertRaisesRegex(ir.Invalid, 'unreviewed Rust ABI declaration'):
                migration.validate(root, Sources(root), abi_checks)
            target.write_text(original.replace('pub const AMS_MEL_IR_TIGHT_U8: u32 = 1;', ''))
            with self.assertRaisesRegex(ir.Invalid, 'required Rust ABI declarations missing'):
                migration.validate(root, Sources(root), abi_checks)
            target.write_text(original+'\nextra_items!(New);')
            with self.assertRaisesRegex(Unsupported, 'unsupported Rust ABI item'):
                migration.validate(root, Sources(root), {})

    def test_crosswalk_preserves_current_records_and_rejects_generic_retirement(self):
        tasks = changes.read(ROOT / changes.CHANGES)
        artifact = migration.read(ROOT)
        self.assertEqual(artifact['schema'], 1)
        self.assertEqual(artifact['path'], PATH)
        for name, retired in artifact['retired'].items():
            source = retired['checkpoint']
            self.assertIn(source, tasks[name]['sources'])
            rows = migration.project(ROOT, tasks[name], source)
            self.assertEqual({r['unit'] for r in rows}, retired['replacements'].keys())
            self.assertEqual(set(source['affected']), {key for r in rows for key in r['affected']})
            changed = deepcopy(tasks[name])
            changed['reason'] += ' changed'
            with self.assertRaisesRegex(ir.Invalid, 'unreviewed Rust ABI whole-file checkpoint'):
                migration.project(ROOT, changed, source)
        with self.assertRaisesRegex(ir.Invalid, 'missing or rewritten'):
            migration.preserve(ROOT, {})
        self.assertEqual(sha((ROOT / migration.FILE).read_bytes()), migration.PIN)
