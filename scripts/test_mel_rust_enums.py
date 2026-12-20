"""Positive and deliberately stale/relocked Rust enum facet evidence."""
import copy
import unittest

import mel_evidence
import mel_facets
import mel_rust_enums
import mel_scopes
from mel_inventory import DOC, ROOT, inventory, ir, load, upstream


class RustEnumFacets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.legacy = inventory(*upstream(ROOT))
        cls.task = load(ROOT / DOC / 'changes/rust/ir/mel-coverage-003-rust-enum-facets.json')
        old = load(ROOT / DOC / 'changes/rust/ir/rust-ir-050.json')
        cls.operation = old['changes'][0]
        cls.ned = old['changes'][-1]

    def setUp(self):
        self.state, self.mode, self.report = copy.deepcopy(self.task['changes'])
        self.rows = {row['id']: row['proposed'] for row in (self.operation, self.ned, self.state, self.mode, self.report)}
        self.audits = {row['id']: row['audit'] for row in (self.ned, self.state, self.mode, self.report)}
        self.spec = self.state['audit']
        self.path = self.spec['public']
        self.private_test = self.spec['enum']['test']
        self.checkpoints = {(source['path'], source['unit']) for source in self.task['sources']
                            if self.state['id'] in source['affected']}

    def sources(self, edits):
        class Edited(mel_evidence.Sources):
            def _read(self, path):
                text = super()._read(path)
                if path in edits:
                    original, replacement = edits[path]
                    if original not in text:
                        raise AssertionError('mutation did not apply: '+path)
                    return text.replace(original, replacement, 1)
                return text

        return Edited(ROOT)

    def validate(self, edits=None):
        mel_facets.validate('rust', self.rows, self.records, self.legacy, self.audits, self.sources(edits or {}))

    def test_complete(self):
        self.validate()

    def test_common_enum_uses_the_same_source_checks(self):
        key = self.state['id']
        # Upstream domain changes the validator lane, not the Rust ABI profile.
        self.records = {**self.records, key: dict(self.records[key], repository='common')}
        self.validate()

    def partial(self):
        self.rows.pop(self.report['id'])
        self.audits.pop(self.report['id'])
        self.state['proposed']['status'] = 'partial'
        self.spec['facets']['28f84f8ee9f0da9385ba'].update(state='not_represented', target='not credited')

    def test_partial(self):
        self.partial()
        # Both an explicitly uncredited implemented variant and an absent one
        # are legal for a partial audit, but the converter cannot invent one.
        self.validate()
        source = (ROOT / self.path).read_text()
        changed = source.replace('    Dropped,\n', '').replace(
            '        sys::AMS_MEL_IR_TRACK_STATE_DROPPED => IrstTrackState::Dropped,\n', '')
        self.validate({self.path: (source, changed)})

    def test_facets_must_be_complete_and_unambiguous(self):
        facets = self.spec['facets']
        dropped = facets.pop('28f84f8ee9f0da9385ba')
        with self.assertRaisesRegex(ir.Invalid, 'missing or orphan facet'):
            self.validate()
        facets['28f84f8ee9f0da9385ba'] = dropped
        for swapped in (False, True):
            with self.subTest(swapped=swapped), self.assertRaisesRegex(ir.Invalid, 'wrong Rust enum facet'):
                dropped['target'] = 'Coast'
                if swapped:
                    facets['bf40a85a6114daf4cec8']['target'] = 'Dropped'
                self.validate()

    def test_partial_child_does_not_qualify_parent(self):
        self.mode['proposed']['status'] = 'partial'
        with self.assertRaisesRegex(ir.Invalid, 'missing nested evidence.*IRSTTrackReport'):
            self.validate()

    def test_nested_comment_string_private_and_nonunit_declarations(self):
        for replacement, diagnostic in (
            ('pub enum Unrelated', 'missing or ambiguous Rust enum'),
            ('pub(crate) enum IrstTrackState', 'unsupported public Rust enum'),
            ('enum IrstTrackState', 'unsupported public Rust enum'),
            ('#[cfg(test)] pub enum IrstTrackState', 'unsupported public Rust enum'),
            ('pub enum IrstTrackState<T>', 'unsupported public Rust enum'),
        ):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ir.Invalid, diagnostic):
                self.validate({self.path: ('pub enum IrstTrackState', replacement)})
        for replacement in ('Coast(u32),', 'Coast { code: u32 },', 'Coast = 2,', '#[cfg(test)] Coast,'):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ir.Invalid, 'not a Rust unit enum'):
                self.validate({self.path: ('Coast,', replacement)})
        for decoy in ('// pub enum IrstTrackState { Idle }\n',
                      'const S: &str = r#"pub enum IrstTrackState { Idle }"#;\n',
                      'mod implementation { pub enum IrstTrackState { Idle } }\n'):
            path = self.path
            text = (ROOT / path).read_text()
            with self.subTest(decoy=decoy), self.assertRaisesRegex(ir.Invalid, 'missing or ambiguous Rust enum'):
                self.validate({path: (text, decoy+text.replace('pub enum IrstTrackState', 'pub enum Other'))})

    def test_conversion_and_unknown_discriminants(self):
        arm = 'sys::AMS_MEL_IR_TRACK_STATE_COAST => IrstTrackState::Coast,'
        for old, new, why in (
            (arm, '// '+arm, 'incomplete Rust ABI enum mapping'),
            (arm, arm.replace('::Coast', '::Dropped'), 'invalid Rust ABI enum arm'),
            ('match raw.state', 'match raw.mode', 'missing Rust ABI enum conversion'),
            ('other => return Err(protocol(&format!("unknown IRST track state {other}"))),',
             '_ => IrstTrackState::Idle,', 'unknown Rust discriminant rejection'),
            ('        state,\n', '        state: IrstTrackState::Idle,\n', 'does not return the projected field'),
        ):
            with self.subTest(old=old), self.assertRaisesRegex(ir.Invalid, why):
                self.validate({self.path: (old, new)})

    def test_export_chain(self):
        for index, path in enumerate(mel_rust_enums.export_chain(self.sources({}), self.path, self.spec['symbol'])[1:]):
            old = 'IrstTrackReport, IrstTrackState'
            with self.subTest(path=path, index=index), self.assertRaisesRegex(ir.Invalid, 'missing.*public Rust re-export'):
                self.validate({path: (old, 'IrstTrackReport /* IrstTrackState */')})

    def test_missing_or_unrelated_regression(self):
        variants = '(2, IrstTrackState::Coast),'
        for old, new, why in (
            (variants, '// '+variants, 'unrelated Rust enum alternatives regression'),
            ('fn report_zero_and_enum_alternatives', 'fn unrelated', 'missing Rust enum evidence scope'),
            ('(expected_state, expected_mode)', '(report.state, expected_mode)', 'missing Rust variant comparison'),
            ('malformed_report_view::<false>,', 'unknown_view,', 'unrelated Rust unknown discriminant regression'),
            ('[4, 0].map', '[3, 0].map', 'does not inject unknown Rust discriminant'),
        ):
            with self.subTest(old=old), self.assertRaisesRegex(ir.Invalid, why):
                self.validate({self.private_test: (old, new)})

    def test_task_scope_ownership(self):
        check = mel_evidence.check_change
        row = self.state
        args = ('rust', row['id'], row['proposed'], self.records, self.sources({}), self.spec, self.task['task'])
        check(*args, self.checkpoints)
        for path, unit, why in (
            (self.path, '@context', 'missing Rust enum source scope'),
            (self.path, 'convert_report', 'missing Rust enum source scope'),
            (self.private_test, 'report_zero_and_enum_alternatives', 'missing Rust enum source scope'),
            ('rust/ams-mel-sys/src/lib.rs', 'abi:AMS_MEL_IR_TRACK_STATE_IDLE', 'missing Rust enum ABI declaration scope'),
        ):
            with self.subTest(path=path, unit=unit), self.assertRaisesRegex(ir.Invalid, why):
                check(*args, self.checkpoints - {(path, unit)})

    def test_stale_source_fingerprints(self):
        fingerprints = {(source['path'], source['unit']): source['sha256'] for source in self.task['sources']
                        if source['path'] == self.path}
        mel_scopes.validate(self.sources({}), {}, fingerprints)
        with self.assertRaisesRegex(ir.Invalid, 'source requires review.*\n.*#@context'):
            mel_scopes.validate(self.sources({self.path: ('/// Idle.', '/// Idle variant.')}), {}, fingerprints)


if __name__ == '__main__':
    unittest.main()
