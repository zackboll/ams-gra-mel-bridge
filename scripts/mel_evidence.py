"""Check evidence chains and their independently pinned review ceilings."""
import ast
import re
from functools import lru_cache
from pathlib import Path

import check_ir_api_coverage as ir
import mel_facets
import mel_scopes
import mel_scoped_migration as scoped_migration
import mel_abi_migration as migration
import mel_python_abi as python_abi
import mel_python_exports as python_exports
import mel_python_migration as python_migration
import mel_python_enums
import mel_rust_abi as rust_abi
import mel_rust_enums
from mel_inventory import DOC, LANGS, DOMAINS, STATES, require, sha, load

# The historical/frozen Python raw path is the compatibility facade; it resolves
# through the source inventory to the one owning partition, which is also valid.
RAW = {'python': (python_abi.FACADE, *python_abi.PATHS), 'rust': ('rust/ams-mel-sys/src/lib.rs',)}
IMPLEMENTED = ('complete', 'partial')


class Sources:
    def __init__(self, root):
        self.root = root
        self.native = {}
        self.read = lru_cache(None)(self._read)
        self.fragments = lru_cache(None)(lambda path: mel_scopes.fragments(path, self.read(path), read=self.read))
        self.binding = lru_cache(None)(self._binding)
        self.abi = lru_cache(None)(self._abi)
        self.rust_abi = lru_cache(None)(lambda: rust_abi.Inventory(self.read(rust_abi.PATH)))
        self.python_abi = lru_cache(None)(lambda: python_abi.Inventory(
            {path: self.read(path) for path in python_abi.PATHS}))
        self.python_composition = lru_cache(None)(lambda: python_exports.composition(self.read))
        self.python_exports = lru_cache(None)(lambda: frozenset(self.python_composition()[0]))
        self.python_references = lru_cache(None)(lambda path, unit: self.python_abi().references(self.read(path), unit))
        for file in sorted((root / 'native/src').glob('*.cpp')):
            path = str(file.relative_to(root))
            for name in re.findall(r'extern\s+"C"\s+ams_mel_status_t\s+(ams_mel_\w+)\s*\(',
                                   ir.uncomment(self.read(path))):
                self.native.setdefault(name, []).append(path)

    def _read(self, path):
        require(isinstance(path, str) and not Path(path).is_absolute() and '..' not in Path(path).parts,
                'unsafe evidence path')
        target = self.root / path
        require(target.resolve() == target and target.is_relative_to(self.root), 'unsafe evidence: '+path)
        # Cache only within this validation snapshot. The legacy IR reader's
        # process-wide cache can outlive an edit or branch switch.
        require(target.is_file(), 'missing evidence path: '+path)
        return target.read_text()

    def _abi(self, name):
        require(re.fullmatch(r'ams_mel_\w+', name) and len(self.native.get(name, [])) == 1,
                'missing or ambiguous definition: '+name)
        path = self.native[name][0]
        ir.single_evidence_check(self.root, path, name, 'native')
        return path

    def _binding(self, language, path, symbol, dispatch, abi, test):
        body, regression = self.read(path), self.read(test)
        require(re.fullmatch(r'[a-zA-Z]\w*', symbol), 'invalid symbol')
        require(re.search(r'\b'+symbol+r'\b', regression, re.I), 'test evidence: '+test+':'+symbol)
        code = self.read(dispatch)
        if language == 'ada':
            ir.single_evidence_check(self.root, path, symbol, 'ada')
            require(test.startswith('ada/tests/src/') and test.endswith('.adb') and
                    dispatch == path[:-1]+'b', 'Ada path')
            imports = self.read('ada/src/ams-mel_c_api.ads')
            prior, sep, _ = imports.partition('"'+abi+'"')
            names = re.findall(r'\bfunction (\w+)', prior)
            require(sep and names and re.search(r'\b'+names[-1]+r'\b', re.sub('--[^\n]*', '', code), re.I),
                    'Ada import link: '+abi)
        elif language == 'rust':
            require(all(re.fullmatch(r'rust/ams-mel-(ir|rf)/src/[\w/]+\.rs', p) and 'test' not in p
                        for p in (path, dispatch)) and re.fullmatch(r'rust/ams-mel(-ir)?/tests/[\w/]+\.rs', test),
                    'safe Rust paths')
            require(re.search(r'\bpub\s+fn\s+'+symbol+r'\s*\([^;{}]*\)[^;{}]*\{', ir.uncomment(body)),
                    'Rust public body: '+path+':'+symbol)
            require(re.search(r'\bsys::'+abi+r'\b', ir.uncomment(code)), 'Rust ABI link: '+abi)
            # The claimed identity must be the typed foreign function that
            # imports that exact native symbol, not merely an exported name.
            require(self.rust_abi().imported(abi) == abi, 'Rust ABI link: '+abi)
        elif language == 'python':
            require(all(re.fullmatch(r'python/ams_mel/\w+\.py', p) and p not in RAW['python'] and
                        p != python_abi.FACADE
                        for p in (path, dispatch)) and re.fullmatch(r'python/tests/test_\w+\.py', test),
                    'safe Python paths')
            public = self.python_exports()
            require(any(isinstance(cls, ast.ClassDef) and cls.name in public and
                        any(isinstance(fn, ast.FunctionDef) and fn.name == symbol and
                            any(isinstance(n, ast.Call) for n in ast.walk(fn)) for fn in cls.body)
                        for cls in ast.parse(body).body), 'Python public body: '+path+':'+symbol)
            require(any((isinstance(n, ast.Attribute) and n.attr == abi) or
                        (isinstance(n, ast.Constant) and n.value == abi)
                        for n in ast.walk(ast.parse(code))), 'Python ABI link: '+abi)
        else:
            require(language == 'native' and path == self.abi(abi) and symbol == abi and
                    test.startswith('native/tests/test_') and test.endswith('.c') and
                    re.search(r'\b'+abi+r'\s*\(', ir.uncomment(regression)), 'compiled C path: '+abi)

    def check(self, language, item, key):
        status = item['status']
        require(status in STATES, 'unsupported state: '+key)
        if status in ('missing', 'unverified'):
            require(status == 'missing' or item.get('limit'), 'missing uncertainty explanation')
            return
        if 'via' in item:
            require(status in IMPLEMENTED and (status != 'complete' or ':type:' in key), 'invalid shared evidence')
            return
        abi = item['abi']
        self.abi(abi)
        if status == 'raw_binding_only':
            require(language in RAW and item['raw'] in RAW[language], 'raw path')
            if language == 'rust':
                require(self.rust_abi().imported(abi) == abi, 'raw declaration: '+abi)
            else:
                index = self.python_abi()
                require(index.functions.get(abi) and item['raw'] in (python_abi.FACADE,
                                                                     python_abi.PARTITIONS[index.functions[abi]]) and
                        re.search(r'\b'+abi+r'\.argtypes\s*=', ''.join(index.partitions[python_abi.PARTITIONS[index.functions[abi]]].statements[abi])),
                        'raw declaration: '+abi)
            return
        if status == 'native_only':
            require(language != 'native', 'native-only language')
            return
        if 'task' in item:
            require(item['task'].startswith('docs/') and self.read(item['task']).strip(), 'task evidence')
        self.binding(language, item['public'], item['symbol'], item['dispatch'], abi, item['test'])
        if 'owner' in item:
            self.check(language, item['owner'], key)

    def provider_call(self, item, record):
        name = record['symbol'].split('::')[-1]
        path = item['dispatch'] if name != 'removeStatusCallback' else 'native/src/rf_va_status.cpp'
        body = ir.uncomment(self.read(path))
        if record['interface'] == 'RFCreateFunctions':
            require('rfmel::'+name in body and '"create'+name[2:]+'"' in body,
                    'missing typed factory resolution: '+name)
        else:
            require(re.search(r'\b'+re.escape(name)+r'\s*\(', body), 'RF dispatch: '+name)


def load_layer(root, language, domain, records, sources, overrides=None):
    folder = root / DOC / language
    name = domain+'.json'
    data = load(folder / name)
    expected = {k for k, o in records.items() if o['repository'] == domain and not o['reason']
                and o['metric'] not in ('constants', 'unresolved', 'interface')}
    require(data.keys() == expected, 'missing or orphaned classification: '+language+'/'+domain)
    data.update({k: v for k, v in (overrides or {}).items() if k in data})
    if sources is None:
        return data
    for key, item in data.items():
        require(item['qualification'] in ('mock_profile', 'not_established') and
                (item['qualification'] == 'not_established' or item['status'] in IMPLEMENTED),
                'unsupported qualification: '+key)
        if item.get('value_only'):
            require(records[key]['metric'] == 'representation' and language != 'native' and
                    item['status'] in IMPLEMENTED and 'via' not in item, 'invalid value-only evidence')
        else:
            sources.check(language, item, key)
        if domain == 'rf' and language == 'native' and 'dispatch' in item and records[key]['metric'] in ('operation', 'inherited'):
            sources.provider_call(item, records[key])
        if records[key]['metric'] == 'inherited' and domain == 'ir' and item['status'] in IMPLEMENTED:
            require(item.get('owner', {}).get('status') == 'complete', 'missing typed owner: '+key)
    review = load(folder / 'review.json')
    require(sha((folder / name).read_bytes()) == review['mappings'][name], 'unreviewed mapping: '+name)
    return data


def native_review(root, domain, records, legacy, sources, overrides=None):
    """Independent decisions; reuse definitions, not the Ada status, by ID."""
    data = load(root / DOC / 'native' / (domain+'.json'))
    expected = {k for k, r in records.items() if r['repository'] == domain and not r['reason'] and
                r['metric'] not in ('interface', 'constants', 'unresolved')}
    require(data.keys() == expected, 'missing or orphaned native decision: '+domain)
    data.update({k: v for k, v in (overrides or {}).items() if k in data})
    if sources is None:
        return data
    for key, item in data.items():
        state = item['status']
        require(state in (*IMPLEMENTED, 'missing', 'unverified') and
                item['qualification'] in ('not_established', 'mock_profile'), 'invalid native status')
        if state not in IMPLEMENTED:
            require(item['qualification'] == 'not_established' and (state == 'missing' or item.get('limit')),
                    'unsubstantiated native qualification')
        elif 'legacy' in item:
            source = records[key].get('parent', key)
            require(item['legacy'] == source, 'unrelated native evidence: '+key)
            link = legacy[source]
            symbols = [x['symbol'] for x in link['native']]
            for symbol in symbols:
                sources.abi(symbol)
            tests = [ir.uncomment(sources.read(x['path'])) for x in link['tests'] if x['path'].endswith('.c')]
            # Four Scheduling fixtures spell CALL(open) with a token-paste macro.
            for test in tests:
                prefix = re.search(r'#define CALL\(name\) (ams_mel_\w+)##name', test)
                if prefix:
                    test = re.sub(r'CALL\((\w+)\)', lambda m: prefix[1]+m[1], test)
                if any(re.search(r'\b'+s+r'\b', test) for s in symbols):
                    break
            else:
                raise ir.Invalid('no compiled-C evidence: '+key)
        else:
            require('via' not in item or records[key]['metric'] == 'representation', 'native contract needs direct evidence')
            sources.check('native', item, key)
    return data


def native_support(key, item, native, record, audit):
    if item.get('value_only'):
        require(record['metric'] == 'representation' and audit.get('pure'), 'not a pure language value')
        return
    if item['status'] in (*IMPLEMENTED, 'raw_binding_only', 'native_only'):
        require(native['status'] in IMPLEMENTED, 'no native support: '+key)
        if item['status'] == 'complete' and record['metric'] != 'interface':
            require(native['status'] == 'complete', 'incomplete native contract: '+key)


def owner_status(children):
    states = set(children)
    return ('complete' if states == {'complete'} else
            'partial' if states.intersection(IMPLEMENTED) else
            'raw_binding_only' if 'raw_binding_only' in states else
            'missing' if states == {'missing'} else 'unverified')


def derive_ada_ir_interfaces(records, rows, limits):
    children = {}
    for key, record in records.items():
        if record['repository'] == 'ir' and not record['reason'] and record['metric'] in ('operation', 'inherited'):
            children.setdefault(record['interface'], []).append(rows[key]['status'])
    for key, record in records.items():
        if record['repository'] == 'ir' and not record['reason'] and record['metric'] == 'interface':
            # Owner qualification and prose are independent of the derived status.
            rows[key].update(status=owner_status(children.get(record['interface'], ())))
            rows[key].update(limits.get(key, {}))


def classifications(root, records, legacy, decisions=None, checkpoints=None, *, historical=False,
                    derive_ada_ir=False):
    # Historical projections use only sealed data. Never run a parent's code or
    # validate its retired source references against the proposed checkout.
    sources = None if historical else Sources(root)
    decisions = decisions or {}
    if sources:
        if checkpoints is None:
            # Baseline mutation controls still exercise today's implementation,
            # including scoped requalifications already applied to its sources.
            from mel_changes import CHANGES, read, resolve
            _, checkpoints = resolve(read(root / CHANGES), records, root)
        migration.validate(root, sources, checkpoints or {})
        python_migration.validate(root, sources, checkpoints or {})
        retired = python_migration.retired_scopes(root)
        python_migration.validate_exports(sources, checkpoints or {}, retired)
        ordinary = {key: value for key, value in (checkpoints or {}).items()
                    if key[0] != rust_abi.PATH and key[0] not in python_abi.PATHS}
        scopes = load(root / DOC / 'scopes.json')
        ordinary = scoped_migration.expected(root, sources, scopes, ordinary)
        mel_scopes.validate(sources, scopes, ordinary, retired)
    layers = {}
    for language in LANGS:
        review_path = root / DOC / language / 'review.json'
        require(sha(review_path.read_bytes()) == review_path.with_suffix('.sha256').read_text().strip(),
                'review anchor: '+language)
        proposed = {k: dict(item['proposed']) for (lang, k), (_, item, _, _) in decisions.items() if lang == language}
        limits = {k: row for k, row in proposed.items() if row.keys() == {'limit'}}
        overrides = {k: row for k, row in proposed.items() if k not in limits}
        audits = load(review_path.with_name('facets.json'))
        for key, row in overrides.items():
            name, change, owned, historical_claim = decisions[language, key]
            if 'audit' in change:
                if change['audit'] is None:
                    audits.pop(key, None)
                else:
                    audits[key] = change['audit']
            if sources:
                check_change(language, key, row, records, sources, audits.get(key), name, owned,
                             historical_python=historical_claim)
        rows = layers[language] = {}
        for domain in DOMAINS:
            if language == 'native' and domain != 'rf':
                rows.update(native_review(root, domain, records, legacy, sources, overrides))
            elif language == 'ada' and domain != 'rf':
                for key, record in records.items():
                    if record['repository'] == domain and key in legacy:
                        state = legacy[key]['status']
                        if state == 'safe_ada':
                            state = 'complete'
                        rows[key] = dict(status=state, legacy=key,
                                         qualification='mock_profile' if state in IMPLEMENTED else 'not_established')
                        if legacy[key].get('limitations'):
                            rows[key]['limit'] = ' '.join(legacy[key]['limitations'])
                if domain == 'ir':
                    # Generic Config is missing in the IR-only review. Typed
                    # attach does marshal IDs and location. Preserve that review
                    # verbatim, but record the narrower representation here.
                    rows['ir:type:ams::iface::irmel::Config'] = dict(
                        status='partial', via='ir:operation:ams::iface::irmel::Control::attachChannel(const Config&)',
                        limit='Typed attachments only. Listener and flags are bridge selected.',
                        qualification='mock_profile')
            else:
                rows.update(load_layer(root, language, domain, records, sources, overrides))
        if language == 'ada':
            for key, correction in load(review_path.with_name('corrections.json')).items():
                require(key in legacy and records[key]['metric'] == 'representation' and
                        correction['status'] in ('partial','unverified') and correction['limit'], 'invalid Ada correction')
                rows[key].update(correction)
            rows.update(overrides)
        for key, record in records.items():
            if record['reason']:
                status = 'not_applicable' if record.get('not_applicable') else 'provider_only'
                rows[key] = dict(status=status, reason=record['reason'])
            elif record['metric'] in ('constants', 'unresolved'):
                rows[key] = dict(status='unverified', limit='Auxiliary constant or forward without a definition.')
            elif key not in rows and record['metric'] == 'interface':
                # Interface declarations are not additional values or commands.
                children = [v['status'] for k, v in rows.items() if records[k]['metric'] in ('operation','inherited')
                            and records[k]['interface'] == record['interface'] and
                            records[k]['repository'] == record['repository'] and v['status'] in STATES]
                rows[key] = dict(status=owner_status(children),
                                 limit='Interface owner roll-up; consult individual operations.')
        require(rows.keys() == records.keys(), 'incomplete layer: '+language)
        for key, limit in limits.items():
            if records[key]['metric'] != 'interface':
                rows[key].update(limit)
        if historical:
            merge_limits(rows, audits)
            continue
        for key, item in rows.items():
            if 'via' in item:
                link = item['via']
                require(link in rows and rows[link]['status'] in IMPLEMENTED and 'via' not in rows[link],
                        'unsubstantiated conversion: '+key)
                if records[key]['metric'] == 'representation':
                    require(mel_facets.reachable(records, link, key), 'unrelated operation: '+key)
                if records[key]['metric'] == 'operation':
                    require(records[link].get('parent') == key, 'unrelated inherited path: '+key)
            record = records[key]
            if language != 'native' and record['metric'] != 'interface':
                native_support(key, item, layers['native'][key], record, audits.get(key, {}))
                if key in overrides and 'abi' in item:
                    contract = layers['native'][key]
                    if 'legacy' in contract:
                        allowed = {v['symbol'] for v in legacy[contract['legacy']]['native']}
                    elif 'via' in contract:
                        allowed = {layers['native'][contract['via']]['abi']}
                    else:
                        allowed = {contract.get('abi'), *(path['abi'] for path in contract.get('additional_abis', []))}
                    require(item['abi'] in allowed, 'unrelated native evidence: '+key)
            if record['metric'] == 'operation' and item['status'] == 'complete':
                require(all(rows[k]['status'] == 'complete' for k, o in records.items() if o.get('parent') == key),
                        'incomplete inherited path: '+key)
        mel_facets.validate(language, rows, records, legacy, audits, sources)
        merge_limits(rows, audits)
    if derive_ada_ir:
        # Reporting only: never use an owner roll-up to validate a claim.
        limits = {k: item['proposed'] for (lang, k), (_, item, _, _) in decisions.items()
                  if lang == 'ada' and item['proposed'].keys() == {'limit'}}
        derive_ada_ir_interfaces(records, layers['ada'], limits)
    return layers


def merge_limits(rows, audits):
    for key, audit in audits.items():
        row = rows[key]
        if audit['limitations'] != row.get('limit'):
            row['limit'] = ' '.join(filter(None, [row.get('limit'), audit['limitations']]))


def require_rust_roots(entry, sources, checkpoints, key):
    """Bind a Rust ABI claim to the attested scopes that actually reach it.

    Scope labels are not trusted: the ABI must be referenced by an owned
    dispatch scope, and every declaration named by any owned public, dispatch
    or conversion scope (including a whole-file `file` fallback and residual
    `@context`) needs its own declaration checkpoint. Each checkpoint's
    complete transitive closure is verified separately by the migration gate.
    """
    abi = sources.rust_abi()
    claimed = entry['abi']
    abi.imported(claimed)
    require('dispatch' in entry, 'Rust ABI evidence without a dispatch: '+key)
    roots, callers = {claimed}, []
    for field in ('public', 'dispatch', 'conversion'):
        path = entry.get(field)
        if not path:
            continue
        units = sources.fragments(path)
        for owned_path, unit in sorted(checkpoints):
            if owned_path != path:
                continue
            require(unit in units, 'stale Rust source scope: '+path+'#'+unit)
            names = abi.references(units[unit])
            roots |= names
            if field == 'dispatch' and claimed in names:
                callers.append(unit)
    require(callers, 'no attested dispatch scope references Rust ABI '+claimed+': '+entry['dispatch'])
    names = {u.removeprefix(rust_abi.PREFIX) for p, u in checkpoints if p == rust_abi.PATH}
    require(roots <= names, 'missing Rust ABI declaration scopes: '+', '.join(sorted(roots - names)))


def require_python_roots(entry, sources, checkpoints, key):
    index = sources.python_abi()
    claimed = entry.get('abi')
    roots = set()
    if claimed:
        require(claimed in index.functions, 'missing Python ABI binding: '+claimed)
        roots.add(index.key(claimed))
    dispatch_roots = set()
    for path in sorted({entry[field] for field in ('public', 'dispatch', 'conversion') if field in entry}):
        require(re.fullmatch(r'python/ams_mel/\w+\.py', path) and path not in RAW['python'],
                'unsafe Python consumer path: '+path)
        units = sources.fragments(path)
        for p, unit in sorted(checkpoints):
            if p != path:
                continue
            require(unit in units, 'stale Python source scope: '+path+'#'+unit)
            names = sources.python_references(path, unit)
            roots |= names
            if path == entry.get('dispatch'):
                dispatch_roots |= names
    if claimed:
        require(index.key(claimed) in dispatch_roots,
                'no attested dispatch scope references Python ABI '+claimed+': '+key)
    missing = [name for name in sorted(roots) if (index.owner[name], python_abi.PREFIX+name) not in checkpoints]
    require(not missing, 'missing Python ABI declaration scopes: '+', '.join(missing))


def require_python_export(entry, sources, checkpoints, *, method):
    path, symbol = entry['public'], entry['symbol']
    module = 'ams_mel.'+Path(path).stem
    _, owners = sources.python_composition()
    names = []
    for cls in ast.parse(sources.read(path)).body:
        if not isinstance(cls, ast.ClassDef):
            continue
        if method:
            if not any(isinstance(fn, ast.FunctionDef) and fn.name == symbol and
                       any(isinstance(n, ast.Call) for n in ast.walk(fn)) for fn in cls.body):
                continue
            if not ({(path, cls.name+'.'+symbol), (path, 'file')} & checkpoints):
                continue
        elif cls.name != symbol:
            continue
        if cls.name in owners and owners[cls.name][1] == module:
            names.append(cls.name)
    require(len(names) == 1, 'unresolved or ambiguous canonical Python export: '+path+':'+symbol)
    name = names[0]
    require((owners[name][0], python_exports.PREFIX+name) in checkpoints,
            'missing canonical Python export scope: '+owners[name][0]+'#'+python_exports.PREFIX+name)


def archived_python_enum_claim(sources, name, key, row, audit):
    # Historical replays run the current validator against old Git trees. Keep
    # just the exact merged predecessor on its original header-scope policy;
    # every successor must attest its own C ABI declarations.
    if name != 'mel-coverage-002-python-prioritized-audit':
        return False
    task = load(sources.root / DOC / 'changes/python/ir' / (name+'.json'))
    return (python_migration.record_hash(task) == 'ff5807b6edd659a012e83ecd3c5b6d49d2a11ba08c30cb69094036c56d39fa6d'
            and any(item['layer'] == 'python' and item['id'] == key and item['proposed'] == row and
                    item.get('audit') == audit for item in task['changes']))


def check_change(lang, key, row, records, sources, audit, name, checkpoints, *, historical_python=False):
    record = records[key]
    require('legacy' not in row, 'new evidence must identify current implementation: '+name)
    if row['status'] in ('missing', 'unverified'):
        require(row.keys() <= {'status','qualification','limit'}, 'unsupported evidence on unknown state')
    if row['status'] == 'raw_binding_only':
        if lang == 'rust':
            require((rust_abi.PATH, rust_abi.PREFIX+row['abi']) in checkpoints, 'missing raw declaration scope')
        else:
            index = sources.python_abi()
            require(row['abi'] in index.functions, 'raw declaration: '+row['abi'])
            key = index.key(row['abi'])
            require((index.owner[key], python_abi.PREFIX+key) in checkpoints, 'missing raw declaration scope')
    if row.get('value_only'):
        require(lang != 'native' and record['metric'] == 'representation' and row['status'] in IMPLEMENTED
                and audit and audit.get('pure') and 'via' not in row, 'invalid pure value')
    else:
        sources.check(lang, row, key)
    additional = row.get('additional_abis', [])
    if 'additional_abis' in row:
        require(lang == 'native' and record['metric'] == 'operation' and row['status'] == 'partial' and
                isinstance(additional, list) and additional and 'via' not in row,
                'additional ABI paths require a direct partial native operation: '+key)
        seen = {row['abi']}
        method = record['symbol'].split('::')[-1]
        for path in additional:
            fields = {'abi', 'public', 'symbol', 'dispatch', 'test'}
            require(set(path) in (fields, fields | {'dispatch_chain'}) and path['abi'] not in seen,
                    'invalid or duplicate additional ABI path: '+key)
            seen.add(path['abi'])
            sources.check(lang, {**path, 'status': row['status']}, key)
            chain = path.get('dispatch_chain', [])
            require(isinstance(chain, list) and all(isinstance(unit, str) for unit in chain),
                    'invalid additional ABI dispatch chain: '+key)
            units = [path['abi'], *chain]
            fragments = sources.fragments(path['dispatch'])
            require(len(set(units)) == len(units) and
                    all((path['dispatch'], unit) in checkpoints and unit in fragments for unit in units) and
                    all(re.search(r'\b'+re.escape(callee)+r'\s*\(', ir.uncomment(fragments[unit]))
                        for unit, callee in zip(units, [u.split('.')[-1] for u in chain] + [method])),
                    'additional ABI path does not dispatch the pinned operation: '+key)
    if row['status'] not in IMPLEMENTED:
        return
    if 'via' in row:
        require(record['metric'] in ('representation', 'operation'), 'unsupported evidence reuse')
    if record['metric'] == 'inherited' and record['repository'] == 'ir' and lang != 'native':
        require(row.get('owner', {}).get('status') == 'complete', 'missing typed owner: '+key)
    if record['metric'] == 'representation':
        require(audit and audit.get('review') != 'irmel', 'new value requires direct facet audit: '+key)
        if lang == 'python' and record['kind'].startswith('enum'):
            mel_facets.check_facets(record, audit['facets'], row['status'] == 'complete')
            mel_python_enums.validate(
                audit, mel_facets.facets(record), sources, row['status'] == 'complete', checkpoints,
                require_header_scopes=not archived_python_enum_claim(sources, name, key, row, audit))
        if lang == 'rust' and record['repository'] in ('common', 'ir') and record['kind'].startswith('enum'):
            mel_facets.check_facets(record, audit['facets'], row['status'] == 'complete')
            mel_rust_enums.validate(audit, mel_facets.facets(record), sources, row['status'] == 'complete', checkpoints)
    if lang == 'native' and 'dispatch' in row and record['metric'] in ('operation', 'inherited'):
        sources.provider_call(row, record)
    for entry in (row, *additional, row.get('owner', {}), audit or {}):
        if lang == 'rust' and 'abi' in entry:
            require_rust_roots(entry, sources, checkpoints, key)
        for field in ('public', 'dispatch', 'conversion', 'test'):
            if field in entry:
                path = entry[field]
                units = {u for p, u in checkpoints if p == path}
                require(units, 'missing task source scope: '+path)
                if field == 'public' and entry is not audit:
                    symbols = {u.removeprefix('cabi:').removeprefix('ada-decl:').split('.')[-1].lower() for u in units}
                    require('file' in units or entry['symbol'].lower() in symbols,
                            'unrelated declaration scope: '+path)
                if field == 'test':
                    require(units - {'@context'}, 'missing regression body: '+path)
                    probe = entry.get('probe', entry.get('symbol'))
                    require(probe and any(re.search(r'\b'+re.escape(probe)+r'\b',
                                                    sources.fragments(path).get(u, ''), re.I)
                                          for u in units), 'unrelated regression scope: '+path)
        if lang == 'python' and not historical_python:
            require_python_roots(entry, sources, checkpoints, key)
            # Methods are exposed through their owner class. A direct value
            # audit must attest its exported class (not a C-only/legacy audit).
            if 'public' in entry:
                require_python_export(entry, sources, checkpoints, method=entry is not audit)
