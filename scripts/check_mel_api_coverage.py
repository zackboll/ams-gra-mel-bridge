"""Validate pinned MEL catalogs, classifications, source paths and reports offline."""
import argparse
import json
import re
import sys

from mel_inventory import ROOT, DOC, LANGS, inventory, upstream, require, sha, ir
from mel_evidence import classifications
from mel_reports import render, summary, ledger
import mel_changes as changes
import mel_abi_migration as migration
import mel_python_migration as python_migration
import mel_scoped_migration as scoped_migration
import mel_rf_audit


def compare(folder, outputs, write=False):
    for filename, text in outputs.items():
        path = folder / filename
        if write:
            path.write_bytes(text.encode())
        require(path.read_bytes() == text.encode(), 'stale generated report: '+filename)


def portal(root, table):
    # The published guide contract permits only local links. Embed the actual
    # matrix in the existing guide, without relaxing the publication policy.
    path = root / 'docs/guides/api-map.html'
    text = path.read_text()
    items = []
    for domain in ('common', 'ir', 'rf'):
        for metric in ('operation', 'representation', 'inherited'):
            values = table[domain+'/'+metric]
            if values['native']['total']:
                cells = [f"{lang.title()} {values[lang]['complete']}/{values[lang]['total']}"
                         for lang in LANGS]
                label = 'inherited exposures' if metric == 'inherited' else metric+'s'
                items.append(f'<li>{domain.upper()} {label}: '+', '.join(cells)+'.</li>')
    expected, count = re.subn(r'(<ul id="mel-coverage-matrix">)(</ul>)',
                              lambda m: '\n'.join([m[1], *items, m[2]]), text, flags=re.S)
    require(count == 1, 'missing or repeated portal coverage section')
    return expected


def digest(rows):
    return sha((json.dumps(rows, indent=2)+'\n').encode())


def validate(root=ROOT):
    changes.frozen(root)
    records, legacy = inventory(*upstream(root))
    mel_rf_audit.audit(records, mel_rf_audit.sources(root))
    initial = classifications(root, records, legacy, historical=True)
    require(digest(ledger(records, initial)) == changes.LEDGER_SHA, 'baseline reconstruction mismatch')
    tasks = changes.read(root / changes.CHANGES)
    migration.preserve(root, tasks)
    python_migration.preserve(root, tasks)
    scoped_migration.preserve(root, tasks)
    layers = classifications(root, records, legacy, *changes.resolve(tasks, records, root),
                             derive_ada_ir=changes.ADA_IR_ROLLUP in tasks)
    return records, legacy, layers, tasks


def outputs(root, records, layers, tasks):
    reports = render(records, layers)
    reports['api-map.html'] = portal(root, json.loads(reports['summary.json']))
    reports['methodology.md'] = (root / DOC / 'methodology.md').read_text()
    reports['irmel-ada-coverage.md'] = (root / ir.REPORT).read_text()
    reports['evidence.json'] = json.dumps(tasks, indent=2, sort_keys=True)+'\n'
    return reports


def _write_reports(root, records, layers, tasks):
    folder = root / 'build/coverage'
    folder.mkdir(parents=True, exist_ok=True)
    compare(folder, outputs(root, records, layers, tasks), True)


def _print_summary(table):
    for name, values in table.items():
        if name.count('/') == 1:
            print(name, *(f"{lang}={values[lang]['complete']}/{values[lang]['total']}" for lang in LANGS))


def run(root=ROOT, write=False):
    records, _, layers, tasks = validate(root)
    table = summary(records, layers)
    if write:
        _write_reports(root, records, layers, tasks)
    _print_summary(table)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='regenerate only derived outputs')
    try:
        run(write=parser.parse_args().write)
    except (OSError, ValueError, TypeError, KeyError) as error:
        sys.exit(f'MEL coverage validation failed: {error}')
