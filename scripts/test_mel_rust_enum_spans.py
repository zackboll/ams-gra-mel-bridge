"""Mutation controls for scoped Rust span evidence and its coverage decisions."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import check_mel_api_coverage as checker
import mel_changes as changes
import mel_delta
import mel_evidence
import mel_facets
import mel_reconciliation as repair
from mel_inventory import ROOT, DOC, inventory, ir, load, upstream
from mel_reports import ledger
from mel_rust_abi import PATH as SYS
import mel_rust_enum_spans as span
import mel_rust_enums as enums
import mel_scopes

BASE = '38d08342a297a0feadd69572a30714aa9e707947'
INTEGRATION_BASE = '98b9a6de4718cfdaabe6033d175913043990e9b6'
TRACK_REVIEW = DOC / 'changes/ada/ir/irmel-ada-056g.json'
TASK = 'mel-coverage-004-rust-enum-spans'
NOTE = 'docs/'+TASK+'.md'
RECORD = DOC / 'changes/rust/ir' / (TASK+'.json')
PRIOR = DOC / 'changes/rust/ir/rust-ir-051.json'
V3 = DOC / 'changes/rust/ir/rust-ir-052.json'
TYPES = 'ir:type:ams::iface::irmel::'
ENUM = TYPES+'HotRegionTypeEnum'
STRUCTS = tuple(TYPES+n for n in ('HotRegion', 'CandidateObjectHeader', 'CandidateObjectMessage'))


def historical_fixture(revision=BASE):
    try:
        return subprocess.run(['git', '--no-replace-objects', '-C', str(ROOT), 'cat-file', '-e', revision+'^{tree}'],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode == 0
    except FileNotFoundError:
        return False


class RustEnumSpans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.legacy = inventory(*upstream(ROOT))
        cls.current = load(ROOT / V3)

    def setUp(self):
        self.spec = copy.deepcopy(next(c['audit'] for c in self.current['changes'] if c['id'] == ENUM))
        self.facets = mel_facets.facets(self.records[ENUM])
        self.checkpoints = {(s['path'], s['unit']) for s in self.current['sources'] if ENUM in s['affected']}

    def sources(self, edits=()):
        edits_by_path = {}
        for path, old, new, *scope_start in edits:
            edits_by_path.setdefault(path, []).append((old, new, scope_start))
        test = self

        class Edited(mel_evidence.Sources):
            def _read(self, path):
                text = super()._read(path)
                for old, new, scope_start in edits_by_path.get(path, ()):
                    # Anchor duplicated conversion/ownership assertions to the
                    # candidate fixture, not the neighboring PreProc regression.
                    start = text.index(scope_start[0]) if scope_start else 0
                    test.assertIn(old, text[start:], path)
                    text = text[:start] + text[start:].replace(old, new, 1)
                return text

        return Edited(ROOT)

    def validate(self, edits=()):
        enums.validate(self.spec, self.facets, self.sources(edits), True, self.checkpoints)

    def reject(self, path, old, new, diagnostic, *scope_start):
        with self.subTest(path=path, change=new), self.assertRaisesRegex(ir.Invalid, diagnostic):
            self.validate([(path, old, new, *scope_start)])

    def test_all_variants_and_exact_prefix(self):
        self.assertEqual(enums.raw_values(self.facets.values()), {
            'HOTREGIONTYPE_INVALID': 0, 'HOTREGIONTYPE_FLARE': 1,
            'HOTREGIONTYPE_SOLAR': 2, 'HOTREGIONTYPE_MASK': 3,
        })
        self.validate()

    def test_missing_extra_or_duplicate_variants(self):
        for replacement, diagnostic in (
            ('', 'incorrect upstream enum prefix mapping'),
            ('    Flare,\n    Extra,\n', 'incorrect upstream enum prefix mapping'),
            ('    Invalid,\n', 'duplicate Rust variants'),
        ):
            self.reject(span.CANDIDATE, '    Flare,\n', replacement, diagnostic)
        for alternative in ('HOTREGIONTYPE_EXTRA = 4', 'HOTREGIONTYPE_FLARE = 9'):
            with self.subTest(alternative=alternative), self.assertRaisesRegex(ir.Invalid, 'prefix|ambiguous upstream'):
                self.facets['extra'] = alternative
                self.validate()
        self.facets.pop('extra')
        key = next(k for k, text in self.facets.items() if text.startswith('HOTREGIONTYPE_MASK'))
        self.spec['facets'].pop(key)
        with self.assertRaisesRegex(ir.Invalid, 'missing or orphan facet'):
            mel_facets.check_facets(self.records[ENUM], self.spec['facets'], True)

    def test_prefix_cannot_normalize_or_permute(self):
        for prefix in ('HOTREGIONTYPE', 'HOTREGION_', 'hotregiontype_', 'HOTREGIONTYPE_I', ''):
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ir.Invalid, 'upstream enum prefix'):
                self.spec['enum']['upstream_prefix'] = prefix
                self.validate()
        self.spec['enum']['upstream_prefix'] = 'HOTREGIONTYPE_'
        key = next(k for k, text in self.facets.items() if text.startswith('HOTREGIONTYPE_MASK'))
        self.spec['facets'][key]['target'] = 'Solar'
        with self.assertRaisesRegex(ir.Invalid, 'wrong Rust enum facet'):
            self.validate()

    def test_discriminants_and_actual_abi_constant_associations(self):
        for path, old, new, diagnostic in (
            (SYS, 'HOT_REGION_FLARE: u32 = 1;', 'HOT_REGION_FLARE: u32 = 9;', 'incorrect or incomplete Rust ABI'),
            (span.CANDIDATE, 'HOT_REGION_SOLAR => HotRegionType::Solar',
             'HOT_REGION_SOLAR => HotRegionType::Flare', 'invalid Rust ABI enum arm'),
            (span.CANDIDATE, 'HOT_REGION_INVALID =>', 'TRACK_METADATA_IRST_TRACK_REPORT =>', 'invalid Rust ABI enum arm'),
        ):
            self.reject(path, old, new, diagnostic)
        with self.assertRaisesRegex(ir.Invalid, 'incorrect or incomplete Rust ABI'):
            self.validate([(SYS, 'HOT_REGION_FLARE: u32 = 1;', 'HOT_REGION_FLARE: u32 = 2;'),
                           (SYS, 'HOT_REGION_SOLAR: u32 = 2;', 'HOT_REGION_SOLAR: u32 = 1;')])

    def test_reexports_are_unconditional_and_same_name(self):
        for path in (span.META, span.LIB, 'rust/ams-mel/src/lib.rs'):
            for replacement in ('', 'HotRegionType as Other,', 'HotRegionType, HotRegionType,'):
                self.reject(path, 'HotRegionType,', replacement, 'public Rust re-export')

    def test_conversion_and_rejection_are_on_the_active_path(self):
        for path, old, new, diagnostic in (
            (span.CANDIDATE, '"Track hot regions", copy_hot_region)?',
             '"Track hot regions", |raw| Ok(HotRegion::default()))? /* copy_hot_region */', 'owned, fallible'),
            (span.CANDIDATE, '"Track hot regions", copy_hot_region)?',
             '"Track hot regions", copy_hot_region).unwrap_or_default()', 'owned, fallible'),
            (span.META, 'candidate::convert_candidate(&view.base.candidate_object_message)',
             'candidate::other_converter(&view.base.candidate_object_message)', 'fallible candidate event dispatch'),
            (span.LIB, 'owned.push(map(value)?);', 'if let Ok(value) = map(value) { owned.push(value); }',
             'element errors must prevent'),
            (span.CANDIDATE, 'other => return Err(protocol(&format!("unknown Track hot-region type {other}"))),',
             '', 'unknown Rust discriminant rejection'),
            (span.CANDIDATE, 'other => return Err(protocol(&format!("unknown Track hot-region type {other}"))),',
             '_ => HotRegionType::Invalid,', 'unknown Rust discriminant rejection'),
            (span.OWNER, '(self.release)(&mut raw, ptr::null_mut(), 0, ptr::null_mut())',
             'sys::AMS_MEL_OK', 'error path must release'),
            (span.META, 'event.release("Track metadata event")?;', 'drop(event);', 'guard conversion and release'),
        ):
            self.reject(path, old, new, diagnostic)

    def test_v3_exact_projection_and_abi(self):
        self.assertEqual(span.view_version(self.sources()), 3)
        self.validate()
        for path, old, new, diagnostic in (
            (span.META, 'match view.base.base.kind', 'match view.base.kind', 'missing active Rust v3 event dispatch'),
            (span.META, '&view.base.candidate_object_message', '&view.candidate_object_message', 'fallible candidate event dispatch'),
            (span.META, '&view.candidate_object_preproc_message', '&view.base.candidate_object_message', 'incorrect Rust v3 projection'),
            (span.META, '&view.base.base.track_report', '&view.base.track_report', 'incorrect Rust v3 projection'),
            (span.META, 'let request = view.base.base.request_system_track_data;',
             'let request = view.base.request_system_track_data;', 'incorrect Rust v3 projection'),
            (span.META, 'sys::ams_mel_ir_track_metadata_event_view_v3,',
             'sys::ams_mel_ir_track_metadata_event_view_v2,', 'bypasses audited owner path'),
            (span.TESTS, 'let raw = &mut view.base.candidate_object_message;',
             'let raw = &mut view.candidate_object_message;', 'does not convert and assert'),
        ):
            self.reject(path, old, new, diagnostic)
        for name in ('AmsMelIrTrackMetadataEventV3', 'ams_mel_ir_track_metadata_event_view_v3'):
            key = (SYS, 'abi:'+name)
            self.checkpoints.remove(key)
            with self.subTest(name=name), self.assertRaisesRegex(ir.Invalid, 'collection-element ABI declaration scope'):
                self.validate()
            self.checkpoints.add(key)

    def test_active_regression_assertions_not_keyword_hits(self):
        for old, new, diagnostic, *scope_start in (
            ('zip(0..4)', 'zip(0..3)', 'initialization of all'),
            ('(900, 4)', '(900, 3)', 'complete backing span'),
            ('(1, 0), (1, 1), (900, 4)]', '(1, 0), (1, 1), (900, 4)].into_iter().take(4)', 'complete backing span'),
            ('(unsafe { convert_event(&view) }).unwrap()', '(unsafe { unrelated(&view) }).unwrap()',
             'active candidate span', 'fn '+span.ALTERNATIVES+'()'),
            ('assert_eq!(region.kind, kind);', 'assert_eq!(kind, kind); /* assert_eq!(region.kind, kind); */',
             'compare the converted enum'),
            ('if let Some(object) = message.candidate_objects.first()',
             'if hot_count == 0 { return; } if let Some(object) = message.candidate_objects.first()', 'bypass a full-span'),
            ('kind: 4,', 'kind: 3,', 'inject an unknown discriminant'),
            ('raw.hot_regions.data = regions.as_ptr();\n            }\n            8 =>',
             'raw.hot_regions.data = valid_regions.as_ptr();\n            }\n            8 =>', 'not in the converted span'),
            ('let result = receive_with(', 'let result = unrelated(',
             'assert the actual result', 'fn '+span.FAILURE+'()'),
            ('let failure = result.unwrap_err();', 'let failure = fabricate_error(); // result.unwrap_err()',
             'assert the actual result', 'fn '+span.FAILURE+'()'),
            ('failure.diagnostic().unwrap().contains(expected)', 'expected.contains(expected)',
             'assert the actual result', 'fn '+span.FAILURE+'()'),
            ('assert_eq!(releases(), before + index + 1);\n    }\n}\n\n#[test]\nfn report_zero',
             'assert_eq!(releases(), releases());\n    }\n}\n\n#[test]\nfn report_zero', 'assert the actual result'),
        ):
            self.reject(span.TESTS, old, new, diagnostic, *scope_start)

    def test_fingerprints_and_required_units(self):
        source = next(s for s in self.current['sources'] if (s['path'], s['unit']) == (span.TESTS, span.ALTERNATIVES))
        key = source['path'], source['unit']
        edited = self.sources([(span.TESTS, 'fn candidate_prefix_and_float_bits() {',
                                'fn candidate_prefix_and_float_bits() {\n    // stale checkpoint')])
        with self.assertRaisesRegex(ir.Invalid, '(?s)source requires review:.*candidate_prefix'):
            mel_scopes.validate(edited, {}, {key: source['sha256']})
        for missing, diagnostic in ((key, 'collection-element source scope'),
                                    ((span.OWNER, 'impl<T> Drop for Owned<T>.drop'), 'collection-element source scope'),
                                    ((SYS, 'abi:AMS_MEL_IR_HOT_REGION_SOLAR'), 'collection-element ABI declaration scope'),
                                    (('rust/ams-mel/src/lib.rs', '@context'), 'enum source scope')):
            self.checkpoints.remove(missing)
            with self.subTest(missing=missing), self.assertRaisesRegex(ir.Invalid, diagnostic):
                self.validate()
            self.checkpoints.add(missing)


@unittest.skipUnless(historical_fixture(), 'pinned candidate baseline Git object unavailable')
class RustEnumSpanReconstruction(unittest.TestCase):
    def test_original_diagnostics_use_immutable_code_and_records(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            repair.export_base(ROOT, BASE, root)
            records, legacy = inventory(*upstream(root))
            sources = mel_evidence.Sources(root)
            old = load(root / PRIOR)
            rows = {item['id']: item['proposed'] for item in old['changes']}
            audits = {item['id']: item['audit'] for item in old['changes'] if 'audit' in item}
            audit = copy.deepcopy(load(ROOT / RECORD)['changes'][0]['audit'])
            upstream_enum = mel_facets.facets(records[ENUM])
            # Run only this repository's validator against pinned source. The
            # old paths are still present; turning off the two opt-in keys
            # exercises exactly the original rules without executing old code.
            audit['enum'].pop('upstream_prefix')
            audit['enum'].pop('regression')
            with self.assertRaisesRegex(ir.Invalid, 'wrong Rust enum facet: HOTREGIONTYPE_INVALID = 0'):
                enums.validate(audit, upstream_enum, sources, True)
            mapping = dict(Invalid=0, Flare=1, Solar=2, Mask=3)
            enums.convert(sources, audit, 'kind', 'HotRegionType', mapping)
            with self.assertRaisesRegex(ir.Invalid, 'unrelated Rust enum alternatives regression: HotRegionType'):
                enums.regression(sources, audit, 'kind', 'HotRegionType', mapping, mapping.values())
            for key in STRUCTS:
                requested = {**rows, key: dict(rows[key], status='complete')}
                with self.assertRaisesRegex(ir.Invalid, 'missing nested evidence: '+key):
                    mel_facets.validate('rust', requested, records, legacy, audits, sources)

    @unittest.skipUnless(historical_fixture(INTEGRATION_BASE), 'pinned parallel integration Git object unavailable')
    def test_reconstruction_and_independent_scoped_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(['git', 'clone', '-q', '--shared', '--no-checkout', ROOT, root], check=True)
            mel_delta.git('checkout', '-q', '--detach', INTEGRATION_BASE, root=root)
            (root / RECORD).write_bytes((ROOT / RECORD).read_bytes())
            (root / NOTE).write_bytes((ROOT / NOTE).read_bytes())
            # The frozen source still exercises the full v2 lane, including the
            # exact owner path and the original task's scoped evidence.
            self.assertEqual(span.view_version(mel_evidence.Sources(root)), 2)
            records, legacy, layers, tasks = checker.validate(root)
            expected = ledger(records, layers)
            inputs = records, legacy, tasks
            _, _, previous = mel_delta.baseline(root, INTEGRATION_BASE, inventory=inputs)
            delta = mel_delta.delta(previous, expected)
            self.assertCountEqual(
                [(c['layer'], c['metric'], c['id'], c['previous']['status'],
                  c['previous']['qualification'], c['proposed']['status'], c['proposed']['qualification'])
                 for c in delta['changes']],
                [('rust', 'representation', ENUM, 'unverified', 'not_established', 'complete', 'mock_profile'),
                 *(('rust', 'representation', key, 'partial', 'mock_profile', 'complete', 'mock_profile')
                   for key in STRUCTS)])
            for key in ('denominator_changes', 'exclusion_changes', 'regressions'):
                self.assertEqual(delta['stats'][key], 0)
            self.assertEqual(delta['stats']['unverified_promotions'], 1)

            prior = {name: tasks[name] for name in mel_delta.reviews(repair.TRACK_BASE, root)}
            with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence.*MockTrackChannel'):
                changes.resolve(prior, records, root)
            _, _, before_image = mel_delta.baseline(root, repair.TRACK_BASE, inventory=inputs)
            image_delta = mel_delta.delta(before_image, previous)['changes']
            self.assertCountEqual([(c['layer'], c['id']) for c in image_delta],
                                  [(layer, 'ir:operation:ams::iface::irmel::Control::detachChannel(std::shared_ptr<Channel>)')
                                   for layer in ('native', 'ada')])
            for c in image_delta:
                self.assertEqual(c['previous']['status'], c['proposed']['status'])
                self.assertEqual(c['previous']['qualification'], c['proposed']['qualification'])
                self.assertNotEqual(c['previous']['limitation'], c['proposed']['limitation'])

            reviewed = repair.blob(root, INTEGRATION_BASE, TRACK_REVIEW)
            self.assertEqual((root / TRACK_REVIEW).read_bytes(), reviewed)
            joined, successor = (next(s for s in task['sources'] if (s['path'], s['unit']) == repair.TRACK_KEY)
                                 for task in (json.loads(reviewed), tasks[TASK]))
            self.assertEqual(successor, dict(joined, predecessors=[repair.TRACK_FIX]))
            (root / TRACK_REVIEW).write_bytes(reviewed + b'\n')
            with self.assertRaisesRegex(ir.Invalid, 'immutable historical transition: .*irmel-ada-056g'):
                mel_delta.baseline(root, INTEGRATION_BASE, inventory=inputs)
            (root / TRACK_REVIEW).write_bytes(reviewed)

            for key in STRUCTS:
                # Reconstruct with the selected task's nested projection missing
                # (including when the aggregate child status is complete).
                audit = next(c['audit'] for c in tasks[TASK]['changes'] if c['id'] == key)
                child = audit['nested'][0]
                rows = {k: layers['rust'][k] for k in (key, audit['operation'], *audit['nested'])}
                for override, overrides in (({}, {'nested': []}), ({child: dict(rows[child], status='partial')}, {})):
                    with self.assertRaisesRegex(ir.Invalid, 'missing nested evidence: '+key):
                        mel_facets.validate('rust', {**rows, **override}, records, legacy,
                                            {key: {**audit, **overrides}}, mel_evidence.Sources(root))

            # Independent native source-only revalidation of a new CMake test
            # registration unit in the already-adopted shared file. No edits to
            # the Rust task, historical reviews, or scope crosswalk.
            path = 'native/CMakeLists.txt'
            source = root / path
            source.write_text(source.read_text()+'\nadd_test(NAME fixture_scoped_sibling COMMAND ${CMAKE_COMMAND} -E true)\n')
            unit = 'cmake.test.fixture_scoped_sibling'
            name = 'fixture-scoped-sibling'
            note = 'docs/'+name+'.md'
            (root / note).write_text('# Source-only sibling regression fixture\n')
            digest = mel_scopes.hashes(mel_scopes.scoped_parts(
                path, source.read_text(), read=mel_evidence.Sources(root).read))[unit]
            record = dict(task=name, evidence=note, reason='Independent scoped CMake test registration fixture.',
                          qualification='Lexical composition control only; no new runtime claim.', changes=[],
                          sources=[dict(path=path, unit=unit, sha256=digest, affected=[ENUM], predecessors=['baseline'])])
            sibling = root / changes.CHANGES / 'native/common' / (name+'.json')
            sibling.write_text(json.dumps(record)+'\n')
            together = checker.validate(root)
            self.assertEqual(ledger(together[0], together[2]), expected)
            self.assertEqual(together[3][TASK], tasks[TASK])
            sibling.unlink()
            with self.assertRaisesRegex(ir.Invalid, 'composable source requires review.*fixture_scoped_sibling'):
                checker.validate(root)

            # Outside the pinned Track base, historical reconstruction cannot
            # ignore a contradictory source fork, even with no new decisions.
            sibling.write_text(json.dumps(record)+'\n')
            fork_name = 'fixture-scoped-fork'
            fork = sibling.with_name(fork_name+'.json')
            fork.write_text(json.dumps(dict(record, task=fork_name,
                                           sources=[dict(record['sources'][0], sha256='0'*64)]))+'\n')
            mel_delta.git('add', path, note, str(sibling.relative_to(root)), str(fork.relative_to(root)), root=root)
            mel_delta.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                          '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Unresolved source fork fixture', root=root)
            unresolved = changes.read(root / changes.CHANGES)
            with self.assertRaisesRegex(ir.Invalid, 'contradictory evidence.*fixture_scoped_sibling'):
                mel_delta.baseline(root, 'HEAD', inventory=(records, legacy, unresolved))
