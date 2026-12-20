"""Narrow, source-scoped evidence for Common/IR Rust unit enum projections."""
import re
from pathlib import PurePosixPath

from mel_inventory import require
from mel_rust_abi import IDENT, PATH as SYS, PREFIX, consumer_tokens

SAFE = r'rust/ams-mel-(?:common|ir)/src/(?:\w+/)*\w+\.rs'
DECIMAL = r'(?:0|[1-9][0-9]*)'
DERIVE = r'# \[ derive \( (?:(?:Clone|Copy|Debug|Default|Eq|Hash|Ord|PartialEq|PartialOrd) (?:, )?)+\) \]'
ATTR = r'(?:'+DERIVE+r'|# \[ non_exhaustive \]) '


def groups(tokens):
    """Yield balanced groups as opaque siblings, not text inside other items."""
    stack = []
    for token in tokens:
        if token in ('(', '[', '{'):
            stack.append([token])
        elif token in (')', ']', '}'):
            require(stack and stack[-1][0] == {')': '(', ']': '[', '}': '{'}[token], 'unbalanced Rust evidence')
            value = tuple(stack.pop() + [token])
            if stack:
                stack[-1].append(value)
            else:
                yield value
        elif stack:
            stack[-1].append(token)
        else:
            yield token
    require(not stack, 'unbalanced Rust evidence')


def flatten(parts):
    return ' '.join(flatten(p) if isinstance(p, tuple) else p for p in parts)


def items(parts):
    start = []
    for part in parts:
        start.append(part)
        if part == ';' or (isinstance(part, tuple) and part[0] == '{' and
                          not any(token in start for token in ('let', 'use', '='))):
            yield tuple(start)
            start = []
    if start:
        yield tuple(start)


def declarations(text):
    return list(items(groups(consumer_tokens(text))))


def public_unit_enum(sources, path, symbol):
    candidates = [item for item in declarations(sources.read(path))
                  if any(item[i:i+2] == ('enum', symbol) for i in range(len(item)))]
    require(len(candidates) == 1, 'missing or ambiguous Rust enum: '+symbol)
    item, = candidates
    require(re.fullmatch(r'(?:'+ATTR+r')*pub enum '+symbol, flatten(item[:-1])), 'unsupported public Rust enum: '+symbol)
    require(isinstance(item[-1], tuple) and item[-1][0] == '{', 'unsupported Rust enum body: '+symbol)
    body = flatten(item[-1][1:-1])
    require(re.fullmatch(r'[A-Za-z_]\w*(?: , [A-Za-z_]\w*)*(?: ,)?', body, re.ASCII),
            'not a Rust unit enum: '+symbol)
    names = body.replace(',', '').split()
    require(len(set(names)) == len(names), 'duplicate Rust variants: '+symbol)
    return set(names)


def export_chain(sources, path, symbol):
    """Resolve literal module declarations and explicit same-name re-exports."""
    src, relative = path.split('/src/')
    module = PurePosixPath(relative).with_suffix('')
    chain = [path]
    if module.name != 'lib':
        for i in range(len(module.parts)-1, -1, -1):
            child = module.parts[i]
            parent = '/'.join(module.parts[:i])+'.rs' if i else 'lib.rs'
            chain.append(src+'/src/'+parent)
            check_export(sources, chain[-1], child, symbol, module=True)
    crate = src.rsplit('/', 1)[1].replace('-', '_')
    if crate == 'ams_mel_common':
        chain.append('rust/ams-mel-ir/src/lib.rs')
        check_export(sources, chain[-1], crate, symbol)
        crate = 'ams_mel_ir'
    chain.append('rust/ams-mel/src/lib.rs')
    check_export(sources, chain[-1], crate, symbol)
    return chain


def check_export(sources, path, owner, symbol, *, module=False):
    code = [flatten(item) for item in declarations(sources.read(path))]
    if module:
        require(sum(item in ('mod '+owner+' ;', 'pub mod '+owner+' ;') for item in code) == 1,
                'missing unconditional Rust module: '+path+'#'+owner)
    identifier = r'[A-Za-z_]\w*'
    matches = [m[1] for item in code if (m := re.fullmatch(
        r'(?:# \[ doc \( inline \) \] )?pub use '+owner+r' :: ('+identifier+
        r'|\{ '+identifier+r'(?: , '+identifier+r')*(?: ,)? \}) ;', item))]
    require(sum(match.replace(',', ' ').split().count(symbol) for match in matches) == 1,
            'missing or ambiguous public Rust re-export: '+path+'#'+symbol)


def scope(sources, path, unit):
    fragment = sources.fragments(path).get(unit, '')
    require(fragment, 'missing Rust enum evidence scope: '+path+'#'+unit)
    return fragment


def raw_values(upstream):
    """The supported ABI carries the original unsigned upstream discriminants."""
    result = {}
    value = 0
    for text in upstream:
        match = re.fullmatch(r'([A-Za-z_]\w*)(?:\s*=\s*('+DECIMAL+r'))?', text, re.ASCII)
        require(match, 'unsupported upstream enumerator: '+text)
        name = match[1]
        if match[2] is not None:
            value = int(match[2])
        require(name not in result and value not in result.values() and value < 2**32,
                'ambiguous upstream enumerator: '+text)
        result[name] = value
        value += 1
    return result


def convert(sources, spec, field, symbol, expected, *, constant_prefix=None):
    """Check a direct raw field match and its projection in a fallible snapshot."""
    unit = spec['enum']['converter']
    fragment = scope(sources, spec['conversion'], unit)
    entries = declarations(fragment)
    require(len(entries) == 1 and IDENT.fullmatch(unit), 'ambiguous Rust enum converter: '+unit)
    fn, = entries
    header = re.fullmatch(r'(?:pub \( (?:super|crate) \) )?fn '+unit+
                          r' \( raw : & sys :: (\w+) \) - > Result < (\w+) , Error >', flatten(fn[:-1]))
    require(header and isinstance(fn[-1], tuple) and fn[-1][0] == '{', 'unsupported Rust enum converter: '+unit)
    abi = sources.rust_abi()
    raw = abi.declarations.get(header[1])
    require(raw and raw.kind == 'struct' and 'pub '+field+' : u32 ,' in ' '.join(raw.own[1]),
            'missing Rust ABI enum field: '+field)
    statements = list(items(fn[-1][1:-1]))
    result = re.fullmatch(r'Ok \( '+header[2]+r' \{ ([^{}]+) \} \)', flatten(statements[-1])) if statements else None
    require(result and field in [member.strip() for member in result[1].split(',')],
            'Rust enum conversion does not return the projected field: '+symbol)
    matches = [m for statement in statements[:-1] if (m := re.fullmatch(
        r'let '+field+r' = match raw \. '+field+r' \{ ([^{}]+) \} ;', flatten(statement)))]
    require(len(matches) == 1 and all(re.fullmatch(r'let (\w+) = match raw \. \1 \{ [^{}]+ \} ;',
                                                    flatten(statement)) for statement in statements[:-1]),
            'missing Rust ABI enum conversion: '+symbol)
    arms = matches[0][1]
    known = {}
    while match := re.match(r'sys :: (AMS_MEL_\w+) = > '+symbol+r' :: (\w+) ,(?: |$)', arms):
        constant, variant = match.groups()
        decl = abi.declarations.get(constant)
        value = re.fullmatch(r'pub const '+constant+r' : u32 = ('+DECIMAL+r') ;', ' '.join(decl.own[1])) if decl else None
        require(value and decl.kind == 'const' and variant not in known and
                (constant_prefix is None or constant == constant_prefix+variant.upper()),
                'invalid Rust ABI enum arm: '+constant)
        known[variant] = int(value[1])
        arms = arms[match.end():]
    require(known == expected, 'incorrect or incomplete Rust ABI enum mapping: '+symbol)
    require(re.fullmatch(r'(?:_|[A-Za-z_]\w*) = > return Err \( protocol \( & format ! '
                         r'\( "literal" \) \) \) ,', arms), 'missing unknown Rust discriminant rejection: '+symbol)
    protocol_path = spec['public'].split('/src/')[0]+'/src/lib.rs'
    protocol = flatten(tuple(groups(consumer_tokens(scope(sources, protocol_path, 'protocol')))))
    require(protocol == 'fn protocol ( message : & str ) - > Error '
                        '{ Error :: new ( ErrorKind :: ProtocolInconsistency , message ) }',
            'unknown raw discriminants must produce a protocol error: '+symbol)


def regression(sources, spec, field, symbol, targets, raw_values):
    config = spec['enum']
    text = scope(sources, config['test'], config['alternatives'])
    unit = config['alternatives']
    converter = config['converter']
    code = flatten(tuple(groups(consumer_tokens(text))))
    loop = re.search(r'\bfor \( '+field+r' , (\w+) \) in \[ ([^\[\]]+) \] \{', code)
    require(code.startswith('# [ test ] fn '+unit+' ( ) { ') and loop and
            re.search(r'\b'+converter+r' \( & sys :: \w+ \{ [^{}]*\b'+field+r' , [^{}]*\} \)', code) and
            all(re.search(r'\( '+str(value)+r' , '+symbol+r' :: '+target+r' \)', loop[2])
                for target, value in targets.items()), 'unrelated Rust enum alternatives regression: '+symbol)
    binding = re.search(r'\blet (\w+) = (?:\w+ :: )?'+converter+r' \( & sys :: \w+ \{ '
                        r'[^{}]*\b'+field+r' , [^{}]*\} \) \. unwrap \( \) ;', code)
    comparison = re.search(r'\bassert_eq ! \( \( ([^()]+) \) , \( ([^()]+) \) \)', code)
    expected = comparison[2].split(' , ') if comparison else []
    actual = comparison[1].split(' , ') if comparison else []
    require(binding and loop[1] in expected and len(actual) == len(expected) and
            actual[expected.index(loop[1])] == binding[1]+' . '+field,
            'missing Rust variant comparison: '+symbol)
    unknown = flatten(tuple(groups(consumer_tokens(scope(sources, config['test'], config['unknown'])))))
    fixture = config['unknown_fixture']
    require(unknown.startswith('# [ test ] fn '+config['unknown']+' ( ) { ') and
            all(fixture+' :: < '+branch+' >' in unknown for branch in ('true', 'false')) and
            re.search(r'\breceive_with \( .+? \} , view , \) \. unwrap_err \( \)', unknown) and
            'assert_eq ! ( failure . kind ( ) , & ErrorKind :: ProtocolInconsistency )' in unknown,
            'unrelated Rust unknown discriminant regression: '+symbol)
    raw = flatten(tuple(groups(consumer_tokens(scope(sources, config['test'], fixture)))))
    values = re.search(r'= \[ ('+DECIMAL+r') , ('+DECIMAL+r') \] \. map \( \| (\w+) \|', raw)
    require(re.search(r'\bfn '+fixture+r'\b', raw) and values and 'sys ::' in raw,
            'missing Rust unknown discriminant fixture: '+symbol)
    if re.search(r'\| '+field+r' \| [^|]+ \{ '+field+r' ,', raw):
        invalid = int(values[1])
    else:
        branch = re.search(r'\b'+field+r' : if '+values[3]+r' = = '+values[2]+r' \{ ('+DECIMAL+r') \}', raw)
        require(branch, 'missing Rust invalid raw enum field: '+symbol)
        invalid = int(branch[1])
    require(invalid < 2**32 and invalid not in raw_values, 'regression does not inject unknown Rust discriminant: '+symbol)


def validate(spec, upstream, sources, complete, checkpoints=None):
    import mel_rust_enum_spans as spans

    path, symbol = spec['public'], spec['symbol']
    config = spec.get('enum', {})
    required_keys = {'field', 'converter', 'test', 'alternatives', 'unknown', 'unknown_fixture'}
    prefix = config.get('upstream_prefix')
    span = 'regression' in config
    require(IDENT.fullmatch(symbol) and re.fullmatch(SAFE, path) and spec['conversion'] == path and
            required_keys <= config.keys() <= required_keys | {'upstream_prefix', 'regression'} and
            all(IDENT.fullmatch(config[k]) for k in required_keys-{'test'}) and
            re.fullmatch(r'rust/ams-mel/tests/(?:\w+/)*\w+\.rs', spec['test']) and
            config['test'] == path.rsplit('/', 1)[0]+'/tests.rs' and
            not spec.get('pure') and 'marshal' not in spec, 'unsupported Rust enum evidence: '+symbol)
    variants = public_unit_enum(sources, path, symbol)
    values = raw_values(upstream.values())
    if 'upstream_prefix' in config:
        require(isinstance(prefix, str) and re.fullmatch(r'(?:[A-Z][A-Z0-9]*_)+', prefix) and
                all(re.fullmatch(r'[A-Z][a-z0-9]*', v) for v in variants),
                'invalid upstream enum prefix contract: '+symbol)
        names = {variant: prefix+variant.upper() for variant in variants}
        require(set(names.values()) == values.keys(), 'incorrect upstream enum prefix mapping: '+symbol)
    else:
        # Historical unprefixed enum dialect (including meaningful alternatives
        # spelled with underscores upstream).
        by_name = {name.replace('_', '').lower(): name for name in values}
        require(len(by_name) == len(values), 'ambiguous normalized upstream enumerators: '+symbol)
        names = {v: by_name[v.replace('_', '').lower()] for v in variants if v.replace('_', '').lower() in by_name}
    targets = {}
    for key, text in upstream.items():
        facet = spec['facets'][key]
        if facet['state'] != 'represented':
            continue
        target, name = facet['target'], re.split(r'\s*=', text)[0]
        require(target not in targets and names.get(target) == name, 'wrong Rust enum facet: '+text)
        targets[target] = values[name]
    require(targets and (not complete or targets.keys() == variants), 'incomplete public Rust enum: '+symbol)
    # A partial audit may decline to credit implemented alternatives. The
    # converter may expose only pinned alternatives, never a synthetic value.
    mapping = {variant: values[name] for variant, name in names.items()}
    require(mapping.keys() == variants and len(set(mapping.values())) == len(variants), 'ambiguous Rust variants: '+symbol)
    parent = path.rsplit('/', 1)[0]+'.rs'
    if span:
        spans.check_profile(spec, prefix)
    convert(sources, spec, config['field'], symbol, mapping,
            constant_prefix=spans.CONSTANT_PREFIX if span else None)
    require('# [ cfg ( test ) ] mod tests ;' in [flatten(item) for item in declarations(sources.read(parent))],
            'missing Rust enum regression module: '+symbol)
    if span:
        spans.validate(sources, mapping, checkpoints)
    else:
        regression(sources, spec, config['field'], symbol, targets, values.values())
    chain = export_chain(sources, path, symbol)
    if checkpoints is not None:
        required = {(p, '@context') for p in chain}
        required.add((path, config['converter']))
        required.add((path.split('/src/')[0]+'/src/lib.rs', 'protocol'))
        required.update((config['test'], config[k]) for k in ('alternatives', 'unknown', 'unknown_fixture'))
        require(required <= checkpoints, 'missing Rust enum source scope: '+symbol)
        abi = sources.rust_abi()
        roots = abi.references(scope(sources, path, config['converter']))
        for k in ('alternatives', 'unknown_fixture'):
            roots |= abi.references(scope(sources, config['test'], config[k]))
        require({(SYS, PREFIX+name) for name in roots} <= checkpoints, 'missing Rust enum ABI declaration scope: '+symbol)
