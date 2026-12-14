"""Combine verified source catalogs without duplicating the IR/Ada ceiling."""
import re
from pathlib import Path

import check_ir_api_coverage as ir
import rf_catalog as rf
from check_ir_api_coverage import indexed, load, require, sha

ROOT = Path(__file__).resolve().parents[1]
DOC = Path('docs/coverage')
RF_HASH = '186701aeb64eee7919424ada3d8e5fdafdab987efa640464118021787ed36c50'
DOMAINS = ('common', 'ir', 'rf')
LANGS = ('native', 'ada', 'rust', 'python')
STATES = ('complete', 'partial', 'native_only', 'raw_binding_only', 'missing', 'unverified')
# Reviewed exceptions are keyed by exact identity, never by family or language.
# No optional or conditional declarations are currently excluded this way.
NOT_APPLICABLE = {}


def upstream(root):
    base, ada = ir.validate(root)
    path = root / DOC / 'upstream'
    objects = load(path / rf.EVIDENCE)
    catalog = load(path / rf.CATALOG)
    require(catalog == rf.catalog(objects, base), 'RF declaration/blob/signature mismatch')
    require(sha((path / rf.CATALOG).read_bytes()) == RF_HASH, 'RF catalog anchor')
    require(sha((path / rf.EVIDENCE).read_bytes()) ==
            '032d5bad4cc15315583e4c684153ad913d480972d1b21b413e31926549878ae0', 'RF evidence anchor')
    vendor = root / 'native/vendor/rf-mel'
    sources = {p: b for _, p, _, b in ir.frozen_sources(objects, rf.PINS)}
    for file in (vendor / 'include').rglob('*'):
        if file.suffix in ('.h', '.hpp'):
            require(sources.get(str(file.relative_to(vendor))) == file.read_bytes(), str(file))
    for key in ('headers', 'operations', 'types'):
        base[key].extend(catalog[key])
    base['repositories'].update(catalog['repositories'])
    base['constants'] = catalog['constants']
    base['unresolved'] = catalog['unresolved']
    for domain, file, blob, data in ir.frozen_sources(load(root / ir.EVIDENCE)):
        text = ir.uncomment(data.decode())
        for match in re.finditer(r'^\s*(?:static )?(?:constexpr|const) [\w:]+ (\w+)\s*=[^;]+;', text, re.M):
            ns = re.search(r'namespace ([\w:]+)\s*\{', text)[1]
            base['constants'].append(dict(id=f'{domain}:constant:{ns}::{match[1]}', path=file,
                                          signature=ir.normalized(match[0])))
    return base, ada


def exclusion(record, legacy):
    key = record['id']
    if key in legacy:
        if legacy[key]['status'] == 'provider_only':
            return legacy[key]['notes']
        return ''
    if record.get('category') == 'destructor':
        return 'Provider virtual destruction; consumer lifecycle measured through owners, not delete.'
    if 'Exception' in record['symbol']:
        return 'Provider C++ exception machinery; consumers receive translated errors.'
    if '/factory/' in record['path'] and record.get('category') != 'factory' and not record['symbol'].endswith('::RFFactory::loadRegistry'):
        return 'C++ registry/storage or function pointer type; callable factory contracts counted separately.'
    return ''


def descendants(parents, domain, owner, overload, declared):
    """Walk every public base edge, stopping at the nearest override."""
    pending = [owner]
    visited = set()
    while pending:
        current = pending.pop()
        require(current not in visited, 'cyclic inheritance: '+current)
        visited.add(current)
        for (repo, child), parent in parents.items():
            if repo == domain and parent == current and (domain, child, overload) not in declared:
                yield child
                pending.append(child)


def inventory(base, ada):
    legacy = indexed(ada['operations'] + ada['types'] + ada['inherited'], 'IR review')
    records = indexed(base['operations'] + base['types'], 'MEL')
    require(NOT_APPLICABLE.keys() <= records.keys(), 'orphaned exclusion')
    interfaces = {(o['repository'], o['interface']) for o in base['operations']
                  if not exclusion(o, legacy) and o['category'] != 'destructor'}
    # Concrete values with virtual getters are still representation targets.
    interfaces.discard(('rf', 'SubsystemConfiguration'))
    parents = {}
    for t in base['types']:
        name = t['symbol'].split('::')[-1]
        base_name = t['base_declaration'].split()
        if 'public' in base_name:
            require(',' not in t['base_declaration'], 'review multiple inheritance')
            parents[t['repository'], name] = base_name[-1]
    while True:
        more = {child for child, parent in parents.items() if (child[0], parent) in interfaces}
        if more <= interfaces:
            break
        interfaces.update(more)
    declared = {(o['repository'], o['interface'], o['overload']) for o in base['operations']}
    for key, record in list(records.items()):
        domain = record['repository']
        record['reason'] = exclusion(record, legacy)
        if key in NOT_APPLICABLE:
            reason, blob = NOT_APPLICABLE[key]
            require(not record['reason'] and reason.strip() and blob == record['blob'],
                    'unsupported exclusion: '+key)
            record['reason'] = reason
            record['not_applicable'] = True
        if ':type:' in key:
            name = record['symbol'].split('::')[-1]
            record['metric'] = 'interface' if (domain, name) in interfaces else 'representation'
            record['interface'] = name
            record['category'] = record['kind']
            continue
        record['metric'] = 'operation'
        if domain == 'ir' and record['interface'] == 'FactoryFunctions':
            record['category'] = 'factory'
        if record['reason'] or record['category'] == 'factory':
            continue
        if record['symbol'].endswith('::RFFactory::loadRegistry'):
            record['category'] = 'registry_setup'
        for child in descendants(parents, domain, record['interface'], record['overload'], declared):
            identity = child + '|' + key
            require(identity not in records, 'duplicate inherited ID')
            records[identity] = dict(record, id=identity, metric='inherited', interface=child, parent=key)
    for item in ada['image_capabilities']:
        key = 'ir:profile:' + item['name']
        records[key] = dict(id=key, repository='ir', interface='Image', metric='acquisition',
                            category='profile', reason='', symbol=item['name'])
        legacy[key] = item
    for kind in ('constants', 'unresolved'):
        for item in base[kind]:
            key = item['id']
            require(key not in records, 'duplicate auxiliary identity')
            records[key] = dict(item, repository=key.split(':')[0], interface=kind, metric=kind,
                                category=kind, reason='', symbol=key.split(':', 2)[2])
    return records, legacy
