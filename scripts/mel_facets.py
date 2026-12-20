"""Consumer-visible value evidence. Declaration identity is independent of spelling in a binding."""
import ast
import re

import check_ir_api_coverage as ir
from mel_inventory import require, sha
import mel_rust_enums

STATES = {'represented', 'partial', 'not_represented', 'unverified', 'inaccessible_upstream', 'not_applicable'}
SENTINELS = {'MaxExclusive', 'MAXEXCLUSIVE', 'NumTaskTypes'}


def facets(t):
    declarations = []
    name = t['interface']
    if t['kind'] == 'alias':
        declarations.append(t['base_declaration'])
    for member in t['members']:
        text = member['declaration']
        if member['access'] != 'public':
            continue
        if t['kind'].startswith('enum'):
            declarations.extend(v.strip() for v in text.split(',') if v.strip())
        elif not (text.startswith((',', '~', 'virtual ~', 'enum ', 'class ', 'struct ')) or
                  'operator=' in text or '= default' in text or '= delete' in text or
                  re.match(r'(?:explicit )?'+name+r'\((?:const )?'+name+r'&', text)):
            # Include mutators and converting constructors: field fidelity, not
            # a requirement for mutable setters on a received snapshot.
            declarations.append(text.split(') : ')[0]+')' if ') : ' in text else text)
    # Alternatives behind public projections. The private storage itself is not a facet.
    if name == 'SensorNavState':
        declarations.extend(f'{field}:{kind}' for field in ('orientation', 'orientationVel', 'orientationAccel')
                            for kind in ('Euler', 'Quaternion'))
    if name == 'ErrorOr':
        declarations.extend(('alternative:Error', 'alternative:T'))
    if t['kind'] == 'alias' and t['base_declaration'].startswith('std::variant<'):
        declarations.extend('alternative:'+x.strip() for x in t['base_declaration'][13:-1].split(','))
    if name == 'TempPoint' and t['repository'] == 'ir':
        declarations.append('inaccessible:tempError')
    return {sha((t['id']+'|'+v).encode())[:20]: v for v in declarations}


def nested(t, records):
    # Unqualified enumerator names can coincide with unrelated class names.
    if t['kind'].startswith('enum'):
        return []
    return [k for k in t['dependencies'] if records[k]['metric'] == 'representation' and not records[k]['reason']]


def reachable(records, operation, key):
    pending = list(records[operation].get('required_types', []))
    visited = set()
    while pending:
        current = pending.pop()
        if current == key:
            return True
        if current not in visited and records[current]['metric'] == 'representation':
            visited.add(current)
            pending.extend(nested(records[current], records))
    return False


def check_facets(record, audit, complete):
    expected = facets(record)
    require(expected and audit.keys() == expected.keys(), 'missing or orphan facet: '+record['id'])
    for key, facet in audit.items():
        state, text = facet['state'], expected[key]
        require(state in STATES and facet['target'].strip(), 'invalid facet: '+text)
        if text in SENTINELS:
            require(state == 'not_applicable', 'sentinel credited: '+text)
        if state == 'not_applicable':
            require(text in SENTINELS and facet.get('reason', '').strip(), 'unreviewed exception: '+text)
        elif state == 'inaccessible_upstream':
            require(text.startswith('inaccessible:'), 'public facet excluded: '+text)
        elif complete:
            require(state == 'represented' and not text.startswith('inaccessible:'), 'incomplete facet: '+text)


def outbound_projection(code, symbol, marshal, capture, dispatch):
    """An outgoing value need not be constructed by its serializer."""
    def calls(nodes, name):
        return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name for n in nodes)

    functions = {node.name: node for node in ast.parse(code).body if isinstance(node, ast.FunctionDef)}
    if marshal not in functions or capture not in functions or not calls(ast.walk(ast.parse(dispatch)), marshal):
        return False
    pending, visited = [marshal], set()
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        pending.extend(n.func.id for n in ast.walk(functions[name]) if isinstance(n, ast.Call) and
                       isinstance(n.func, ast.Name) and n.func.id in functions)
    return capture in visited and any(
        isinstance(n, ast.Call) and any(isinstance(a, ast.Name) and a.id == symbol for a in n.args)
        for n in ast.walk(functions[capture]))


def binding_fields(lang, spec, sources, *, enum=False, dispatch=''):
    path, symbol = spec['public'], spec['symbol']
    body = sources.read(path)
    code = sources.read(spec['conversion'])
    test = sources.read(spec['test'])
    if lang == 'python':
        require(all(re.fullmatch(r'python/ams_mel/(?!_native|_ffi)\w+\.py', p)
                    for p in (path, spec['conversion'])) and spec['test'].startswith('python/tests/test_') and
                symbol in sources.python_exports(), 'unsafe Python type')
        classes = [cls for cls in ast.parse(body).body if isinstance(cls, ast.ClassDef) and cls.name == symbol]
        if enum:
            require(len(classes) == 1 and any(isinstance(base, ast.Name) and base.id == 'IntEnum'
                                               for base in classes[0].bases), 'missing Python IntEnum: '+symbol)
            fields = {target.id for node in classes[0].body if isinstance(node, ast.Assign)
                      for target in node.targets if isinstance(target, ast.Name)}
        else:
            fields = {node.target.id for cls in classes for node in cls.body
                      if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)}
    else:
        require(lang == 'rust' and all(re.fullmatch(r'rust/ams-mel-(ir|rf|common)/src/[\w/]+\.rs', p)
                                       for p in (path, spec['conversion'])) and
                re.fullmatch(r'rust/ams-mel(-ir)?/tests/[\w/]+\.rs', spec['test']), 'unsafe Rust type')
        match = re.search(r'\bpub struct '+re.escape(symbol)+r'\s*\{([^}]*)\}', ir.uncomment(body))
        require(match, 'missing public value: '+symbol)
        fields = set(re.findall(r'\bpub\s+(\w+)\s*:', match[1]))
    conversion = re.search(r'\b'+re.escape(symbol)+r'\s*[{(]', code)
    if 'marshal' in spec:
        require(lang == 'python' and not enum and dispatch, 'invalid outbound value audit: '+symbol)
        conversion = outbound_projection(code, symbol, spec['marshal'], spec['capture'], dispatch)
    require(fields and conversion and
            re.search(r'\b'+re.escape(spec['probe'])+r'\b', test), 'conversion or test: '+symbol)
    return fields


def validate(lang, rows, records, legacy, audits, sources):
    for key, item in rows.items():
        t = records[key]
        if t['metric'] != 'representation' or t['reason']:
            continue
        complete = item['status'] == 'complete'
        if key not in audits:
            require(not complete, 'no type-specific evidence: '+key)
            continue
        spec = audits[key]
        require(bool(spec.get('pure')) == bool(item.get('value_only')), 'inconsistent value-only contract')
        require(spec['contract'].strip() and spec['limitations'].strip(), 'missing semantics: '+key)
        check_facets(t, spec['facets'], complete)
        require(spec['nested'] == nested(t, records) and
                (not complete or all(rows[k]['status'] == 'complete' for k in spec['nested'])),
                'missing nested evidence: '+key)
        if spec.get('review') == 'irmel':
            require(lang in ('native', 'ada') and key in legacy and item.get('legacy') == key and
                    'via' not in item, 'invalid IR reuse: '+key)
            link = legacy[key]
            require(link[lang] and link['tests'] and link['notes'] and
                    (not complete or all(f['status'] == 'represented' for f in link['representation'])),
                    'insufficient IR evidence: '+key)
            op = spec['operation']
            require(op in rows and records[op]['metric'] == 'operation' and
                    rows[op]['status'] in ('complete','partial') and reachable(records, op, key),
                    'unrelated IR operation: '+key)
            # The old Return row names Mode (which returns MFA_Mode). The BIT
            # submission is the independently tested Return-valued alternative.
            path = legacy[op] if key == 'ir:type:ams::iface::irmel::Return' else link
            require(spec['entry'] in [v['symbol'] for v in path[lang]] and
                    {v['path'] for v in link['tests']} & {v['path'] for v in legacy[op]['tests']},
                    'wrong IR path: '+key)
            public, symbol = spec['public'], spec['symbol']
            require(re.fullmatch(r'\w+', symbol) and all(
                v['target'].split(' / ')[0] == symbol for v in spec['facets'].values()), 'facet projection: '+key)
            if lang == 'native':
                require(public == 'native/include/ams_mel/abi.h' and
                        re.search(r'\b'+symbol+r'\b', ir.uncomment(sources.read(public))), 'missing C value: '+key)
            else:
                text = re.sub('--[^\n]*', '', sources.read(public)).split('\nprivate\n')[0]
                require(public.startswith('ada/src/') and public.endswith('.ads') and 'c_api' not in public and
                        re.search(r'\b(?:type|subtype|function|procedure)\s+'+symbol+r'\b', text, re.I),
                        'missing safe Ada value: '+key)
            continue
        if not spec.get('pure'):
            op = spec['operation']
            require(item.get('via') == op and op in rows and rows[op]['status'] in ('partial','complete') and
                    reachable(records, op, key), 'unrelated operation: '+key)
            require(spec['test'] == rows[op]['test'], 'unrelated test: '+key)
        else:
            require(lang != 'native' and 'via' not in item and spec['pure'].strip(), 'invalid pure value')
        if t['repository'] == 'rf' and not spec.get('pure'):
            path = rows[op]['dispatch']
            require(spec['conversion'] == path and spec['symbol'].lower() in sources.read(path).lower(),
                    'missing RF conversion: '+key)
            public = sources.read(rows[op]['public'])
            if lang == 'ada':
                require(spec['symbol'].lower() in public.lower(), 'missing public scalar')
            elif lang == 'rust':
                require(re.search(r'pub (?:struct |enum )?'+spec['symbol']+r'\b', public), 'missing Rust RF type')
            if t['kind'].startswith('enum') and lang != 'native':
                for f, text in facets(t).items():
                    target = spec['facets'][f]['target']
                    require(target in public and target.replace('_','').lower() == text.lower(), 'RF enum: '+text)
        elif lang in ('python', 'rust'):
            if lang == 'rust' and t['repository'] in ('common', 'ir') and t['kind'].startswith('enum'):
                mel_rust_enums.validate(spec, facets(t), sources, complete)
                continue
            if lang == 'python' and t['kind'].startswith('enum'):
                fields = binding_fields(lang, spec, sources, enum=True)
                targets = [f['target'] for f in spec['facets'].values() if f['state'] == 'represented']
                require(set(targets) <= fields and len(set(targets)) == len(targets) and
                        (not complete or set(targets) == fields), 'incomplete public enum: '+key)
                continue
            dispatch = sources.read(rows[op]['dispatch']) if 'marshal' in spec and not spec.get('pure') else ''
            fields = binding_fields(lang, spec, sources, dispatch=dispatch)
            getters = [f for f, v in facets(t).items() if re.search(r'\bget\w*\(', v)]
            targets = [spec['facets'][f]['target'] for f in getters]
            require(set(targets) == fields and len(targets) == len(fields), 'incomplete public fields: '+key)
        else:
            # Direct Common/IR extensions do not edit the historical IR getter audit.
            public, symbol = spec['public'], spec['symbol']
            require(not spec.get('pure') and re.fullmatch(r'\w+', symbol) and
                    (lang == 'native' and public == 'native/include/ams_mel/abi.h' or
                     lang == 'ada' and re.fullmatch(r'ada/src/ams-mel-[\w-]+\.ads', public)),
                    'missing reviewed IR path: '+key)
            body = sources.read(public)
            if lang == 'ada':
                body = re.sub('--[^\n]*', '', body).split('\nprivate\n')[0]
            else:
                body = ir.uncomment(body)
            conversion = sources.read(spec['conversion'])
            require(spec['conversion'].startswith(lang+'/src/') and
                    re.search(r'\b'+symbol+r'\b', body, re.I) and
                    re.search(r'\b'+symbol+r'\b', conversion, re.I) and
                    re.search(r'\b'+re.escape(spec['probe'])+r'\b', sources.read(spec['test']), re.I),
                    'missing public conversion or regression: '+key)
            for field in spec['facets'].values():
                if field['state'] == 'represented':
                    target = field['target']
                    require(re.fullmatch(r'\w+', target) and re.search(r'\b'+target+r'\b', body, re.I)
                            and re.search(r'\b'+target+r'\b', conversion, re.I), 'missing field: '+target)
    require(all(k in records and records[k]['metric'] == 'representation' and not records[k]['reason']
                for k in audits), 'orphan type audit')
