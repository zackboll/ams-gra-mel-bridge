#!/usr/bin/env python3
"""Validate CTest evidence without waiving a failing test."""

import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


SANITIZER_MARKERS = ('AddressSanitizer', 'LeakSanitizer', 'ThreadSanitizer',
                     'UndefinedBehaviorSanitizer', 'runtime error:')
TSAN_REPORT = re.compile(r'^(?:WARNING|SUMMARY): ThreadSanitizer: .+', re.MULTILINE)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(inventory, selection, junit, status, mode):
    require(status in (0, 8), f'unexpected CTest or launcher exit status {status}')
    names = [test['name'] for test in json.loads(inventory.read_text(encoding='utf-8'))['tests']]
    require(all(isinstance(name, str) and name for name in names), 'invalid inventory test name')
    registered = set(names)
    require(len(registered) == len(names), 'duplicate inventory test name')
    selected = {name for name in registered if re.search(selection, name)}
    require(selected, 'empty expected CTest selection')
    if mode == 'full-evidence':
        require(selected == registered, 'full-suite evidence requires all registrations')

    # CTest emits a single testsuite with direct testcase children. Reject
    # unexpected formats rather than counting arbitrary nested testcases.
    suite = ET.parse(junit).getroot()
    require(suite.tag == 'testsuite' and all(child.tag == 'testcase' for child in suite),
            'not a CTest JUnit testsuite')
    reported = [case.get('name') for case in suite]
    require(len(reported) == len(set(reported)), 'duplicate JUnit testcase')
    require(set(reported) == selected,
            f'JUnit selection differs: missing={sorted(selected - set(reported))}, '
            f'unexpected={sorted(set(reported) - selected, key=str)}')

    failures = []
    abnormal = []
    for case in suite:
        name = case.get('name')
        children = [child.tag for child in case]
        require(case.get('status') in ('run', 'fail') and 'skipped' not in children,
                f'{name}: incomplete or skipped execution (status={case.get("status")})')
        require(all(tag in ('properties', 'system-out', 'failure') for tag in children)
                and len(children) == len(set(children)), f'{name}: invalid JUnit testcase elements')
        output = case.find('system-out')
        require(output is not None and not len(output), f'{name}: missing or invalid CTest output')
        text = output.text or ''
        failure = case.find('failure')
        if case.get('status') == 'run':
            require(failure is None, f'{name}: passing status with failure element')
            require(not any(marker in text for marker in SANITIZER_MARKERS),
                    f'{name}: sanitizer diagnostic in passing test')
        else:
            require(failure is not None, f'{name}: failed status without failure element')
            message = failure.get('message')
            require(message and not len(failure), f'{name}: invalid CTest failure element')
            if message != 'Failed':
                require(mode == 'full-evidence',
                        f'{name}: CTest did not report a normal test failure ({message})')
                abnormal.append((name, message))
            if mode == 'full-evidence' and 'FATAL: ThreadSanitizer:' in text:
                abnormal.append((name, 'TSan fatal diagnostic; inspect startup and execution'))
            failures.append((name, text))

    for key, count in (('tests', len(selected)), ('failures', len(failures)),
                       ('disabled', 0), ('skipped', 0), ('errors', 0)):
        if key != 'errors' or key in suite.attrib:
            require(suite.get(key) == str(count), f'inconsistent JUnit testsuite {key} count')
    require(status == (8 if failures else 0), 'CTest exit status disagrees with JUnit results')
    print(f'registered={len(registered)} selected={len(selected)} executed={len(reported)} '
          f'passed={len(reported) - len(failures)} failed={len(failures)} skipped=0 '
          f'selected_not_run=0 unselected={len(registered - selected)}')
    if failures:
        names = ', '.join(name for name, _ in failures)
        if mode == 'full-evidence':
            require(not abnormal, f'failed execution requires investigation: {abnormal}')
            print(f'validated full-suite evidence; CTest failed (not a pass): {names}')
            return
        require(mode == 'historical', f'required tests failed: {names}')
        for name, text in failures:
            # A TSan startup failure (FATAL) is not an executed diagnostic.
            require(TSAN_REPORT.search(text) and 'FATAL: ThreadSanitizer:' not in text,
                    f'{name}: failure is not a historical TSan diagnostic')
        print(f'validated historical TSan failures: {names}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('selection')
    parser.add_argument('junit', type=Path)
    parser.add_argument('status', type=int)
    parser.add_argument('mode', choices=('required', 'historical', 'full-evidence'))
    args = parser.parse_args()
    try:
        validate(args.inventory, args.selection, args.junit, args.status, args.mode)
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError, re.error) as error:
        parser.exit(1, f'CTest result validation failed: {error}\n')


if __name__ == '__main__':
    main()
