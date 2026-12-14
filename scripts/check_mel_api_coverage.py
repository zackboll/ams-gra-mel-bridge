"""Validate pinned MEL catalogs, classifications, source paths and reports offline."""
import argparse
import json
import re
import sys

from mel_inventory import ROOT, DOC, LANGS, inventory, upstream, require
from mel_evidence import classifications
from mel_reports import render
import mel_rf_audit


def compare(folder, outputs, write=False):
    for filename, text in outputs.items():
        path = folder / filename
        if write:
            path.write_bytes(text.encode())
        require(path.read_bytes() == text.encode(), 'stale generated report: '+filename)


def portal(root, table, write):
    # The published guide contract permits only local links. Embed the actual
    # matrix in the existing guide, without relaxing the publication policy.
    path = root / 'docs/guides/api-map.html'
    text = path.read_text()
    items = []
    for domain in ('common', 'ir', 'rf'):
        for metric in ('operation', 'representation'):
            values = table[domain+'/'+metric]
            if values['native']['total']:
                cells = [f"{lang.title()} {values[lang]['complete']}/{values[lang]['total']}"
                         for lang in LANGS]
                items.append(f'<li>{domain.upper()} {metric}s: '+', '.join(cells)+'.</li>')
    expected, count = re.subn(r'(<ul id="mel-coverage-matrix">).*?(</ul>)',
                              lambda m: '\n'.join([m[1], *items, m[2]]), text, flags=re.S)
    require(count == 1, 'missing or repeated portal coverage section')
    if write:
        path.write_text(expected)
    require(path.read_text() == expected, 'stale published coverage matrix')


def run(root=ROOT, write=False):
    records, legacy = inventory(*upstream(root))
    mel_rf_audit.audit(records, mel_rf_audit.sources(root))
    layers = classifications(root, records, legacy)
    reports = render(records, layers)
    compare(root / DOC, reports, write)
    table = json.loads(reports['summary.json'])
    portal(root, table, write)
    for name, values in table.items():
        if name.count('/') == 1:
            print(name, *(f"{lang}={values[lang]['complete']}/{values[lang]['total']}" for lang in LANGS))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='regenerate only derived outputs')
    try:
        run(write=parser.parse_args().write)
    except (OSError, ValueError, TypeError, KeyError) as error:
        sys.exit(f'MEL coverage validation failed: {error}')
