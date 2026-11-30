"""Source-owned mode selection; explicit controls are disposable and never sealed."""

from contextlib import contextmanager
import json
import re
import tomllib

import build_enhanced_site as p

CONFIG = 'docs/gnatdoc-enhance.toml'
OPTIONS = {
    1: dict(schema_version=1, mode='public-specifications',
            native_manifest='docs/gnatdoc-source-native.json', native_manifest_sha256='0' * 64),
    2: dict(schema_version=2, mode='public-specifications-and-bodies',
            native_manifest='docs/gnatdoc-body-native.json', native_manifest_sha256='0' * 64),
}


def selected(root):
    data = tomllib.loads((root / CONFIG).read_text())
    if 'source_view' not in data:
        return 0
    options = data['source_view']
    schema = options.get('schema_version') if isinstance(options, dict) else None
    p.require(type(schema) is int and OPTIONS.get(schema) == options,
              'unexpected source-view opt-in contract')
    return schema


def replace_table(raw, options):
    section = re.compile(r'^\[source_view\][^\S\n]*\n.*?(?=^\[|\Z)', re.M | re.S)
    table = ('[source_view]\n' + '\n'.join(f'{k} = {json.dumps(v)}' for k, v in options.items())
             + '\n\n') if options else ''
    result, count = section.subn(lambda _: table, raw)
    before = tomllib.loads(raw)
    if 'source_view' in before:
        p.require(count == 1, 'ambiguous source table')
    else:
        result = raw.rstrip() + '\n\n' + table
    before.pop('source_view', None)
    if options:
        before['source_view'] = options
    p.require(tomllib.loads(result) == before, 'unexpected source configuration delta')
    return result


@contextmanager
def control(root, mode):
    """Only for qualification in a disposable Git export, not a build override."""
    selected(root)
    path = root / CONFIG
    original = path.read_bytes()
    path.write_text(replace_table(original.decode(), OPTIONS[mode] if mode else {}))
    try:
        yield
    finally:
        path.write_bytes(original)
