"""Fail-closed, source-only declaration inventory for the Python ctypes partitions.

Never imports or executes binding source. Each module-level declaration of
python/ams_mel/_native_{common,ir,rf}.py (constant, alias, opaque handle,
Structure, late ``_fields_`` assignment, native function binding with its
``argtypes``/``restype`` and optional-symbol guard) becomes one unit
``decl:<domain>.<name>``. Its review digest covers the exact declaration
statements plus the complete transitive closure of local and imported Common
dependencies, including the shared native library loader. Anything outside
the supported grammar raises Unsupported instead of being grouped silently.
"""
import ast
from collections import defaultdict
import re

from mel_inventory import require
from mel_rust_abi import digest

PREFIX = 'decl:'
PARTITIONS = {'common': 'python/ams_mel/_native_common.py', 'ir': 'python/ams_mel/_native_ir.py',
              'rf': 'python/ams_mel/_native_rf.py'}
PATHS = {path: domain for domain, path in PARTITIONS.items()}
FACADE = 'python/ams_mel/_native.py'
COMMON = 'common'
EXTERNAL = {'ctypes', 'os', 'Path', 'annotations'}
BUILTINS = {'range', 'str', 'getattr', 'ImportError'}
IDENT = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
HEADER_IMPORTS = {'common': ['from __future__ import annotations', 'import ctypes', 'import os',
                             'from pathlib import Path'],
                  'ir': ['from __future__ import annotations', 'import ctypes'],
                  'rf': ['from __future__ import annotations', 'import ctypes']}
CLASS_MEMBERS = ('_fields_', '_pack_', '_anonymous_', '_align_')


class Unsupported(ValueError):
    """The partition cannot be represented by exact declaration evidence."""


def _loads(node, local=()):
    return {c.id for c in ast.walk(node) if isinstance(c, ast.Name) and isinstance(c.ctx, ast.Load)
            and c.id not in local}


def _comprehension_locals(node):
    names = set()
    for child in ast.walk(node):
        if isinstance(child, (ast.ListComp, ast.GeneratorExp, ast.SetComp, ast.DictComp)):
            for generator in child.generators:
                names |= {n.id for n in ast.walk(generator.target) if isinstance(n, ast.Name)}
    return names


def _check_expression(node):
    """Reject constructs that could hide a declaration or run arbitrary code."""
    for child in ast.walk(node):
        if isinstance(child, (ast.Lambda, ast.NamedExpr, ast.Await, ast.Yield, ast.YieldFrom, ast.Subscript)):
            raise Unsupported('unsupported expression: '+ast.unparse(child)[:80])
        if isinstance(child, ast.Starred) and not isinstance(child.value, ast.Name):
            raise Unsupported('unsupported unpacking: '+ast.unparse(child)[:80])
        if isinstance(child, ast.Call):
            function = ast.unparse(child.func)
            if not (re.fullmatch(r'ctypes\.\w+', function) or function in ('range', 'str', '_library_path',
                                                                            'getattr', 'ctypes.CDLL')):
                raise Unsupported('unsupported call: '+function)
            if function == 'getattr' and not (
                    len(child.args) == 3 and ast.unparse(child.args[0]) == '_LIBRARY' and
                    isinstance(child.args[1], ast.Constant) and isinstance(child.args[1].value, str) and
                    isinstance(child.args[2], ast.Constant) and child.args[2].value is None):
                raise Unsupported('dynamic attribute lookup: '+ast.unparse(child)[:80])
        if isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name) and \
                child.value.id not in ('ctypes', 'os', '_LIBRARY') and child.attr not in ('argtypes', 'restype'):
            raise Unsupported('unsupported attribute: '+ast.unparse(child)[:80])



class Partition:
    def __init__(self, path, text, legacy=False):
        # legacy: the historical single-module _native.py, parsed with the
        # Common grammar so moved declarations can be compared byte for byte.
        require(legacy and path == FACADE or path in PATHS, 'not a Python ctypes partition: '+path)
        self.path, self.domain = path, COMMON if legacy else PATHS[path]
        self.module = 'ams_mel._native_'+self.domain
        try:
            tree = ast.parse(text)
        except SyntaxError as error:
            raise Unsupported('syntax: '+str(error)) from error
        lines = text.splitlines(keepends=True)
        self.statements = defaultdict(list)   # name -> [exact source, in order]
        self.refs = defaultdict(set)
        self.functions, self.optional, self.imports, self.bound = [], set(), {}, None
        body = list(tree.body)
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            body = body[1:]
        count = len(HEADER_IMPORTS[self.domain])
        if [ast.unparse(n) for n in body[:count]] != HEADER_IMPORTS[self.domain]:
            raise Unsupported('unexpected partition imports: '+self.path)
        body = body[count:]
        if self.domain != COMMON:
            first = body.pop(0) if body else None
            if not (isinstance(first, ast.ImportFrom) and first.level == 1 and first.module == '_native_common'
                    and all(a.asname is None and IDENT.match(a.name) for a in first.names)):
                raise Unsupported('domain partition must import only named Common declarations')
            self.imports = {a.name: a.name for a in first.names}
        covered = set()
        for node in body:
            if any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in ast.walk(node)):
                raise Unsupported('late or nested import')
            start = node.lineno-1
            while start and lines[start-1].lstrip().startswith('#'):
                start -= 1
            covered.update(range(start, node.end_lineno))
            self._statement(node, ''.join(lines[start:node.end_lineno]))
        detached = [i+1 for i, line in enumerate(lines) if line.lstrip().startswith('#') and i not in covered]
        if detached:
            raise Unsupported(f'detached comment outside a declaration: {self.path}:{detached[0]}')
        if self.bound is None:
            raise Unsupported('missing BOUND_FUNCTION_NAMES inventory: '+self.path)
        names = set(self.statements)
        if names & set(self.imports):
            raise Unsupported('Common import shadowed by a local declaration')
        for name, refs in self.refs.items():
            unknown = refs - names - set(self.imports) - EXTERNAL - BUILTINS
            if unknown:
                raise Unsupported(f'unresolved dependency of {name}: '+', '.join(sorted(unknown)))
        if sorted(self.bound) != sorted(self.functions) or len(set(self.bound)) != len(self.bound):
            raise Unsupported('BOUND_FUNCTION_NAMES differs from the bound functions: '+self.path)
        unused = set(self.imports) - set().union(set(), *self.refs.values())
        if unused:
            raise Unsupported('unused Common import: '+', '.join(sorted(unused)))

    def _own(self, name, node, source, local=()):
        if not IDENT.match(name):
            raise Unsupported('invalid declaration name')
        self.statements[name].append(source)
        self.refs[name] |= _loads(node, set(local) | _comprehension_locals(node)) - {name}

    def _new(self, name):
        if name in self.statements:
            raise Unsupported('repeated declaration: '+name)

    def _statement(self, node, source):
        if isinstance(node, ast.ClassDef):
            self._new(node.name)
            if node.decorator_list or node.keywords or [ast.unparse(b) for b in node.bases] not in (
                    ['ctypes.Structure'], ['ctypes.Union']):
                raise Unsupported('unsupported ctypes class: '+node.name)
            for item in node.body:
                if isinstance(item, ast.Pass):
                    continue
                if not (isinstance(item, ast.Assign) and len(item.targets) == 1 and
                        isinstance(item.targets[0], ast.Name) and item.targets[0].id in CLASS_MEMBERS):
                    raise Unsupported('unsupported ctypes class body: '+node.name)
                _check_expression(item.value)
            self._own(node.name, node, source)
        elif isinstance(node, ast.FunctionDef):
            if node.name != '_library_path' or self.domain != COMMON or node.decorator_list:
                raise Unsupported('function definition in a ctypes partition: '+node.name)
            self._new(node.name)
            local = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            self._own(node.name, node, source, local | {'Path', 'os', 'ImportError', 'str'})
        elif isinstance(node, ast.If):
            test = node.test
            name = test.left.id if isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) else None
            if not (name in self.optional and [type(o) for o in test.ops] == [ast.IsNot] and
                    isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value is None
                    and not node.orelse):
                raise Unsupported('unsupported conditional declaration')
            for item in node.body:
                if not (isinstance(item, ast.Assign) and len(item.targets) == 1 and
                        isinstance(item.targets[0], ast.Attribute) and
                        ast.unparse(item.targets[0].value) == name and
                        item.targets[0].attr in ('argtypes', 'restype')):
                    raise Unsupported('unsupported optional binding body: '+name)
                _check_expression(item.value)
            self._own(name, node, source)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            self._assign(node, source)
        else:
            raise Unsupported('unsupported statement: '+ast.unparse(node)[:80])

    def _assign(self, node, source):
        target, value = node.targets[0], node.value
        if isinstance(target, ast.Name) and target.id == 'BOUND_FUNCTION_NAMES':
            if self.bound is not None or not (isinstance(value, ast.Tuple) and all(
                    isinstance(e, ast.Constant) and isinstance(e.value, str) for e in value.elts)):
                raise Unsupported('BOUND_FUNCTION_NAMES must be one literal tuple')
            self.bound = [e.value for e in value.elts]
            return
        _check_expression(value)
        if isinstance(target, ast.Attribute):
            owner = ast.unparse(target.value)
            if not (IDENT.match(owner) and target.attr in ('argtypes', 'restype', '_fields_')):
                raise Unsupported('unsupported attribute declaration: '+ast.unparse(target))
            if owner not in self.statements:
                raise Unsupported('attribute before declaration: '+owner)
            self._own(owner, node, source)
            return
        if isinstance(target, ast.Tuple):
            names = [e.id for e in target.elts if isinstance(e, ast.Name)]
            if len(names) != len(target.elts):
                raise Unsupported('nested constant unpacking')
            for name in names:
                self._new(name)
                # Each unpacked constant depends on the complete shared statement.
                self._own(name, node, source)
            return
        if not isinstance(target, ast.Name):
            raise Unsupported('unsupported declaration target')
        name = target.id
        self._new(name)
        symbol = None
        if isinstance(value, ast.Attribute) and ast.unparse(value.value) == '_LIBRARY':
            symbol = value.attr
        elif isinstance(value, ast.Call) and ast.unparse(value.func) == 'getattr':
            symbol = value.args[1].value
            self.optional.add(name)
        if symbol is not None:
            if symbol != name or not name.startswith('ams_mel_'):
                raise Unsupported(f'native binding name differs from its symbol: {name} -> {symbol}')
            self.functions.append(name)
        self._own(name, node, source)



class Inventory:
    """Declarations of all three partitions; Common resolves domain imports."""

    def __init__(self, texts):
        require(set(texts) == set(PATHS), 'incomplete Python ctypes partitions')
        self.partitions = {path: Partition(path, texts[path]) for path in sorted(PATHS)}
        common = self.partitions[PARTITIONS[COMMON]]
        self.local, self.refs, self.owner = {}, {}, {}
        for path, part in self.partitions.items():
            for name, sources in part.statements.items():
                key = part.domain+'.'+name
                self.owner[key] = path
                self.local[key] = digest(['pydecl:v1', key, sources])
                refs = set()
                for ref in part.refs[name] - EXTERNAL - BUILTINS:
                    if ref in part.statements:
                        refs.add(part.domain+'.'+ref)
                    else:
                        require(ref in part.imports and ref in common.statements, 'unresolved Common import: '+ref)
                        refs.add(COMMON+'.'+ref)
                self.refs[key] = refs
        names = defaultdict(list)
        for key in self.local:
            names[key.split('.', 1)[1]].append(key)
        duplicate = sorted(n for n, keys in names.items() if len(keys) > 1)
        if duplicate:
            raise Unsupported('ambiguous declaration ownership: '+', '.join(duplicate))
        self.by_name = {n: keys[0] for n, keys in names.items()}
        self.units = {PREFIX+key: digest(self.closure_hashes([key])) for key in self.local}
        self.functions = {n: p.domain for p in self.partitions.values() for n in p.functions}
        self.bound = {p.domain: list(p.bound) for p in self.partitions.values()}

    def closure(self, roots):
        remaining, seen = list(roots), set()
        while remaining:
            key = remaining.pop()
            if key in seen:
                continue
            if key not in self.local:
                raise Unsupported('unknown declaration '+key)
            seen.add(key)
            remaining.extend(self.refs[key])
        return seen

    def closure_hashes(self, roots):
        return [(key, self.local[key]) for key in sorted(self.closure(roots))]

    def key(self, name):
        require(name in self.by_name, 'missing Python declaration: '+name)
        return self.by_name[name]

    def references(self, fragment):
        """Declarations a consumer fragment names through ``_native.<name>``.

        A deliberate superset: any attribute of a name bound to the facade.
        Unknown attribute names are errors, not silently ignored references.
        """
        try:
            tree = ast.parse(fragment)
        except SyntaxError:
            tree = None
        names = set()
        if tree is None:
            names = set(re.findall(r'\b_native\.([A-Za-z_]\w*)', fragment))
        else:
            aliases = {'_native'}
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and any(a.name == '_native' for a in node.names):
                    aliases |= {a.asname or a.name for a in node.names if a.name == '_native'}
                if isinstance(node, ast.ImportFrom) and node.module in ('_native', 'ams_mel._native') or \
                        isinstance(node, ast.ImportFrom) and (node.module or '').startswith(('_native_', 'ams_mel._native_')):
                    raise Unsupported('direct ctypes import bypasses the reviewed facade')
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases:
                    names.add(node.attr)
                if isinstance(node, ast.Call) and ast.unparse(node.func) == 'getattr' and node.args and \
                        isinstance(node.args[0], ast.Name) and node.args[0].id in aliases:
                    if not (len(node.args) >= 2 and isinstance(node.args[1], ast.Constant)):
                        raise Unsupported('dynamic ctypes facade lookup')
                    names.add(node.args[1].value)
        names -= {'BOUND_FUNCTION_NAMES', '_LIBRARY', '_compose', '_PARTITIONS'}
        return {self.key(n) for n in names}


def checkpoint(index, key):
    """Exact review evidence for one declaration and its transitive closure."""
    return dict(sha256=index.units[PREFIX+key], dependencies=dict(index.closure_hashes([key])))


def check_exports(index, exports_map):
    match = re.fullmatch(r'\s*AMS_MEL_0\.1\s*\{\s*global:\s*((?:ams_mel_\w+\s*;\s*)+)local:\s*\*\s*;\s*\};\s*',
                         exports_map)
    require(match is not None, 'unsupported production export map/version')
    symbols = re.findall(r'ams_mel_\w+', match[1])
    require(len(symbols) == len(set(symbols)) and set(symbols) == set(index.functions),
            'Python ctypes declaration/export inventory mismatch')
    for name, domain in sorted(index.functions.items()):
        owner = name[8:10] if name.startswith(('ams_mel_ir_', 'ams_mel_rf_')) else COMMON
        require(domain == owner, f'native binding in the wrong partition: {name} ({domain})')

