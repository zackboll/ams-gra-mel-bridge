"""Source evidence for direct Python IntEnum projections of pinned uint32 values."""
import ast
import re
import symtable
from pathlib import Path
from textwrap import dedent

from mel_inventory import require
from mel_python_abi import PREFIX
from mel_rust_enums import raw_values


def integer(node):
    return isinstance(node, ast.Constant) and type(node.value) is int


def raw_constant(index, key):
    """Read an integer or a slot in the partition's fixed range assignment."""
    name = key.split('.', 1)[1]
    body = ast.parse(''.join(index.partitions[index.owner[key]].statements[name])).body
    require(len(body) == 1 and isinstance(body[0], ast.Assign) and len(body[0].targets) == 1,
            'unsupported Python enum constant: '+key)
    target, = body[0].targets
    value = body[0].value
    if isinstance(target, ast.Name) and target.id == name and integer(value):
        return value.value
    require(isinstance(target, ast.Tuple) and isinstance(value, ast.Call) and
            isinstance(value.func, ast.Name) and value.func.id == 'range' and 'range' not in index.by_name and
            not value.keywords and len(value.args) == 1 and integer(value.args[0]) and
            value.args[0].value == len(target.elts), 'unsupported Python enum constant: '+key)
    return [element.id for element in target.elts].index(name)


def validate(spec, upstream, sources, complete, checkpoints=None, *, require_header_scopes=True):
    path, symbol = spec['public'], spec['symbol']
    require(all(re.fullmatch(r'python/ams_mel/_(?!native|ffi)\w+\.py', p)
                for p in (path, spec['conversion'])) and spec['test'].startswith('python/tests/test_') and
            re.search(r'\b'+re.escape(spec['probe'])+r'\b', sources.read(spec['test'])) and
            'marshal' not in spec, 'unsupported Python enum evidence: '+symbol)
    _, owners = sources.python_composition()
    require(symbol in owners and owners[symbol][1] == 'ams_mel.'+Path(path).stem,
            'noncanonical Python enum: '+symbol)
    text = sources.read(path)
    tree = ast.parse(text)
    body = tree.body
    classes = [n for n in body if isinstance(n, ast.ClassDef) and n.name == symbol]
    require(len(classes) == 1, 'missing or ambiguous Python enum: '+symbol)
    cls, = classes
    symbols = symtable.symtable(text, path, 'exec')
    declaration = symbols.lookup(symbol)
    imports = [(node, alias) for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
               for alias in node.names if (alias.asname or alias.name.split('.')[0]) == 'IntEnum']
    require(len(imports) == 1 and imports[0][0] in body and isinstance(imports[0][0], ast.ImportFrom) and
            imports[0][0].module == 'enum' and imports[0][0].level == 0 and imports[0][1].name == 'IntEnum' and
            'IntEnum' in symbols.get_identifiers() and not symbols.lookup('IntEnum').is_assigned() and
            not symbols.lookup('IntEnum').is_namespace() and
            not any(isinstance(n, ast.Name) and n.id == symbol and not isinstance(n.ctx, ast.Load)
                    for n in ast.walk(tree)) and
            not declaration.is_imported() and len(declaration.get_namespaces()) == 1 and
            len(cls.bases) == 1 and isinstance(cls.bases[0], ast.Name) and cls.bases[0].id == 'IntEnum' and
            not (cls.decorator_list or cls.keywords or getattr(cls, 'type_params', [])),
            'unsupported Python IntEnum declaration: '+symbol)
    # The ordinary Python scope extractor keeps class data and the imports
    # that give it meaning in @context. Do not substitute a sibling method.
    roots = sources.python_references(path, '@context')
    required = {(path, '@context')}
    members, constants = {}, {}
    statements = cls.body[1:] if ast.get_docstring(cls, clean=False) is not None else cls.body
    for stmt in statements:
        require(isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and
                isinstance(stmt.targets[0], ast.Name) and re.fullmatch(r'[A-Z][A-Z0-9_]*', stmt.targets[0].id),
                'unsupported Python enum member: '+symbol)
        member, value = stmt.targets[0].id, stmt.value
        require(member not in members, 'duplicate Python enum member: '+member)
        if integer(value):
            members[member] = value.value
            continue
        require(isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name) and
                value.value.id == '_native' and re.fullmatch(r'AMS_MEL_\w+', value.attr),
                'unsupported Python enum expression: '+member)
        index = sources.python_abi()
        key = index.key(value.attr)
        require(key in roots, 'unresolved Python enum constant: '+key)
        numeric = raw_constant(index, key)
        header = 'native/include/ams_mel/abi.h'
        unit = 'cabi:'+value.attr
        c_value = re.fullmatch(r'\s*#define\s+'+value.attr+r'\s+UINT32_C\(([0-9]+)\)\s*',
                               sources.fragments(header).get(unit, ''))
        require(c_value and int(c_value[1]) == numeric, 'incorrect Python/C ABI enum value: '+member)
        required.add((index.owner[key], PREFIX+key))
        if require_header_scopes:
            required.add((header, unit))
        constants[member] = value.attr
        members[member] = numeric

    values = raw_values(upstream.values())
    normalized = {name.replace('_', '').upper(): name for name in values}
    require(len(normalized) == len(values), 'ambiguous upstream Python enum names: '+symbol)
    targets = [entry['target'] for entry in spec['facets'].values() if entry['state'] == 'represented']
    require(len(targets) == len(set(targets)), 'incomplete public enum: duplicate target in '+symbol)
    mapped = {}
    for facet, text in upstream.items():
        entry = spec['facets'][facet]
        if entry['state'] != 'represented':
            continue
        target, name = entry['target'], text.split('=')[0].strip()
        # Bind spelling either directly or via the ABI constant's suffix (e.g.
        # an expanded friendly name for an abbreviated upstream alternative).
        parts = constants.get(target, '').split('_')
        spellings = [target.replace('_', ''), *(''.join(parts[i:]) for i in range(1, len(parts)))]
        require(target in members and any(normalized.get(s) == name for s in spellings),
                'incorrect Python enum facet: '+text)
        require(members[target] == values[name], 'incorrect pinned Python enum value: '+target)
        mapped[target] = name
    require(mapped and (not complete or list(mapped) == list(members)), 'incomplete or unordered Python enum: '+symbol)
    if not spec.get('pure'):
        conversion = spec['conversion']
        units = sources.fragments(conversion)
        candidates = {spec['converter']} if 'converter' in spec else units.keys()
        if checkpoints is not None:
            require('converter' not in spec or (conversion, spec['converter']) in checkpoints,
                    'missing Python enum conversion scope: '+symbol)
            candidates = candidates & {u for p, u in checkpoints if p == conversion}
        require(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == symbol
                    for unit in candidates if unit in units for n in ast.walk(ast.parse(dedent(units[unit])))),
                'missing Python enum conversion: '+symbol)
    if checkpoints is not None:
        require(required <= checkpoints, 'missing Python enum source scope: '+str(sorted(required - checkpoints)))
