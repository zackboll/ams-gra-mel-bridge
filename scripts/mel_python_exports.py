"""Source-only public export identities for the Python domain modules.

``ams_mel.common``, ``ams_mel.ir`` and ``ams_mel.rf`` may contain only a
docstring, relative imports of named objects from private implementation
modules, and one literal ``__all__`` naming exactly those imports. Each export
is its own unit ``export:<Name>`` bound to its canonical source module; the
residual ``@context`` is the module documentation. Adding an export therefore
does not change any other unit; changing or removing one does. Any other
construct is Unsupported and falls back to whole-file evidence (fail closed).

``exported()`` reproduces the flat package ``__all__`` exactly as
python/ams_mel/_exports.py composes it, without importing the binding.
"""
import ast
import json
import re

from mel_inventory import require

PACKAGE = 'python/ams_mel/__init__.py'
MODULES = {'python/ams_mel/common.py': 'ams_mel.common', 'python/ams_mel/ir.py': 'ams_mel.ir',
           'python/ams_mel/rf.py': 'ams_mel.rf'}
PREFIX = 'export:'
NAME = re.compile(r'[A-Za-z][A-Za-z0-9_]*\Z')


class Unsupported(ValueError):
    """The module is not a pure declarative export list."""


def parse(text):
    """Return (docstring, {export: source module}, ordered __all__)."""
    tree = ast.parse(text)
    body = list(tree.body)
    doc = ast.get_docstring(tree, clean=False) or ''
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    sources, order = {}, None
    for node in body:
        if isinstance(node, ast.ImportFrom) and node.module == '__future__' and \
                [a.name for a in node.names] == ['annotations']:
            continue
        if isinstance(node, ast.ImportFrom):
            if not (node.level == 1 and node.module and node.module.startswith('_') and '.' not in node.module):
                raise Unsupported('export modules import only from private implementation modules')
            for alias in node.names:
                if alias.asname is not None or not NAME.match(alias.name) or alias.name in sources:
                    raise Unsupported('aliased, starred or repeated export import: '+alias.name)
                sources[alias.name] = 'ams_mel.'+node.module
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                isinstance(node.targets[0], ast.Name) and node.targets[0].id == '__all__':
            if order is not None or not isinstance(node.value, ast.List) or not all(
                    isinstance(e, ast.Constant) and isinstance(e.value, str) for e in node.value.elts):
                raise Unsupported('__all__ must be one literal list')
            order = [e.value for e in node.value.elts]
        else:
            raise Unsupported('unsupported statement in export module: '+type(node).__name__)
    if order is None or len(order) != len(set(order)) or set(order) != set(sources):
        raise Unsupported('__all__ must name exactly the imported exports')
    return doc, sources, order


def blocks(text):
    """mel_scopes blocks: one canonical text per export and the documentation."""
    doc, sources, _ = parse(text)
    result = {PREFIX+name: [((), json.dumps(['pyexport:v1', name, sources[name]]))] for name in sorted(sources)}
    result['@context'] = [((), json.dumps(['pyexports:v1', doc]))]
    return result


def composition(read):
    """Return the flat export order and canonical (domain path, implementation module)."""
    tree = ast.parse(read(PACKAGE))
    names = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            names[node.targets[0].id] = node.value
    value = names.get('__all__')
    require(value is not None, 'missing package __all__')
    if isinstance(value, (ast.List, ast.Tuple)):
        return [e.value for e in value.elts], {}
    require(isinstance(value, ast.Call) and ast.unparse(value) ==
            '_compose(globals(), _ORIGINAL_EXPORTS, (common, ir, rf))' and
            isinstance(names.get('_ORIGINAL_EXPORTS'), ast.List), 'unsupported package export composition')
    original = [e.value for e in names['_ORIGINAL_EXPORTS'].elts]
    owners, order = {}, []
    for path in MODULES:
        _, sources, exports = parse(read(path))
        for name in exports:
            if name in owners:
                require(owners[name][0] == 'python/ams_mel/common.py' and owners[name][1] == sources[name],
                        'conflicting public export: '+name)
                continue
            owners[name] = (path, sources[name])
            order.append(name)
    require(len(set(original)) == len(original) and set(original) <= set(owners),
            'removed or duplicate original public export')
    return original + [n for n in order if n not in set(original)], owners


def exported(read):
    """The flat ``ams_mel.__all__`` from source; read(path) returns text."""
    return composition(read)[0]
