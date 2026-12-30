"""Focused controls for QA-012 inventory and full-evidence reporting."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET


def load(filename):
    spec = importlib.util.spec_from_file_location(filename, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


matrix = load('qualify-native-matrix.py')
validator = load('validate-sanitizer-results.py')


class FullEvidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.inv = self.root / 'inventory.json'
        self.inv.write_text(json.dumps({'tests': [{'name': 'alpha'}, {'name': 'beta'}]}))

    def evidence(self, message=None, status='fail', output='', unexpected=None):
        suite = ET.Element('testsuite', tests='2', disabled='0', skipped='0',
                           failures=str(int(status == 'fail')))
        for name in ('alpha', unexpected or 'beta'):
            case = ET.SubElement(suite, 'testcase', name=name, status='run' if name != 'alpha' else status)
            ET.SubElement(case, 'system-out').text = output if name == 'alpha' else ''
            if name == 'alpha' and message is not None:
                ET.SubElement(case, 'failure', message=message)
        xml = self.root / 'ctest.xml'
        ET.ElementTree(suite).write(xml)
        return xml

    def test_full_pass(self):
        validator.validate(self.inv, '.*', self.evidence(status='run'), 0, 'full-evidence')

    def test_complete_failure_does_not_waive_required_gate(self):
        xml = self.evidence('Failed', output='ERROR: LeakSanitizer: detected memory leaks')
        validator.validate(self.inv, '.*', xml, 8, 'full-evidence')
        with self.assertRaisesRegex(ValueError, 'required tests failed'):
            validator.validate(self.inv, '.*', xml, 8, 'required')

    def test_reject_reduced_selection_and_swapped_case(self):
        with self.assertRaisesRegex(ValueError, 'requires all registrations'):
            validator.validate(self.inv, '^alpha$', self.evidence(), 8, 'full-evidence')
        with self.assertRaisesRegex(ValueError, 'JUnit selection differs'):
            validator.validate(self.inv, '.*', self.evidence('Failed', unexpected='gamma'), 8, 'full-evidence')

    def test_reject_abnormal_startup_and_timeout(self):
        for message, output in [('Failed', 'FATAL: ThreadSanitizer: unexpected memory mapping'),
                                ('Timeout', ''), ('SEGFAULT', '')]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, 'requires investigation'):
                validator.validate(self.inv, '.*', self.evidence(message, output=output), 8, 'full-evidence')

    def test_reject_status_disagreement_skip_and_false_pass(self):
        with self.assertRaisesRegex(ValueError, 'disagrees'):
            validator.validate(self.inv, '.*', self.evidence('Failed'), 0, 'full-evidence')
        with self.assertRaisesRegex(ValueError, 'incomplete or skipped'):
            validator.validate(self.inv, '.*', self.evidence(status='notrun'), 8, 'full-evidence')
        with self.assertRaisesRegex(ValueError, 'diagnostic in passing test'):
            validator.validate(self.inv, '.*', self.evidence(status='run', output='runtime error:'), 0, 'full-evidence')

    def test_registration_normalization_preserves_arguments_and_properties(self):
        source = self.root / 'src'

        def registration(build, timeout):
            tests = [{'name': 'alpha', 'command': [str(build / 'test'), f'-Dfile={source / "data"}', 'mode'],
                      'properties': [{'name': 'TIMEOUT', 'value': timeout},
                                     {'name': 'ENVIRONMENT', 'value': [f'TRACE={build / "trace"}']}]}]
            self.inv.write_text(json.dumps({'tests': tests}))
            return matrix.inventory(self.inv, build, source)

        self.assertEqual(registration(self.root / 'a', 25), registration(self.root / 'b', 25))
        self.assertNotEqual(registration(self.root / 'a', 25), registration(self.root / 'b', 30))


if __name__ == '__main__':
    unittest.main()
