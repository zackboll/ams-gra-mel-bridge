"""Offline source checkpoints. Split only recognizable declarations, seal the residue."""
import ast
from collections import defaultdict
import json
from pathlib import Path
import re

from mel_inventory import DOC, LANGS, ROOT, load, require, sha
import mel_python_abi as python_abi
import mel_python_exports as python_exports
import mel_ada_declarations
import mel_cmake_scopes
import mel_native_scopes


COMPOSABLE = {
    mel_cmake_scopes.PATH: mel_cmake_scopes.blocks,
    mel_native_scopes.MOCK_PATH: mel_native_scopes.mock_blocks,
    'native/include/ams_mel/abi.h': mel_native_scopes.abi_blocks,
    mel_ada_declarations.PATH: mel_ada_declarations.blocks,
}


def scoped_parts(path, text, *, read=None):
    try:
        if path == mel_cmake_scopes.PATH:
            text = mel_cmake_scopes.registration_source(text, read)
        if path == mel_native_scopes.MOCK_PATH:
            return mel_native_scopes.mock_blocks(text, read=read)
        return COMPOSABLE[path](text)
    except (mel_cmake_scopes.Unsupported, mel_native_scopes.Unsupported) as error:
        raise ValueError(f'cannot extract composable evidence for {path}: {error}') from error


class Unsupported(ValueError):
    """The entire source must be revalidated, not just its apparent bodies."""


def python_units(text):
    tree = ast.parse(text)
    classes = set()
    # AST columns are UTF-8 offsets. Slice once-indexed lines rather than
    # rescanning a large module for each base and decorator.
    lines = text.encode().splitlines(keepends=True)

    def segment(node):
        span = lines[node.lineno-1:node.end_lineno]
        span[-1] = span[-1][:node.end_col_offset]
        span[0] = span[0][node.col_offset:]
        return b''.join(span).decode()

    for node in tree.body:
        owner = ''
        context = ()
        members = [node]
        if isinstance(node, ast.ClassDef):
            if node.name in classes:
                raise Unsupported('repeated Python class')
            classes.add(node.name)
            owner = node.name + '.'
            context = (node.name, [[segment(n) for n in group] for group in
                                   (node.decorator_list, node.bases, node.keywords,
                                    getattr(node, 'type_params', []))])
            members = node.body
        for fn in members:
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = min(d.lineno for d in [fn, *fn.decorator_list])
                yield owner + fn.name, start, fn.end_lineno, context
            elif any(isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                     for child in ast.walk(fn)):
                raise Unsupported('conditional definition or nested class')


def ada_units(text):
    # Only split direct siblings. Nested subprograms stay in the enclosing
    # body, including their declarative region. Do not infer package nesting
    # from indentation, or interpret generic formal subprograms as bodies.
    code = re.sub(r'"(?:""|[^"\n])*"|--[^\n]*', lambda m: ' '*len(m[0]), text)
    packages = list(re.finditer(r'\bpackage\s+(?:body\s+)?[\w.]+\s+is\b(?!\s+new\b)', code, re.I))
    if (re.search(r'\b(?:protected|task|separate)\b|^\s*#', code, re.I | re.M) or
            len(packages) > 1 or packages and not re.match(r'package body ', packages[0][0], re.I)):
        raise Unsupported('nested or nonstandard Ada owner')
    owner = packages[0][0].split()[2].lower() + '.' if packages else ''
    if packages and not re.search(r'\bend\s+'+re.escape(owner[:-1])+r'\s*;\s*\Z', code, re.I):
        raise Unsupported('no matching package end')
    end = 0
    starts = list(re.finditer(r'^( *)(?:overriding\s+)?(?:function|procedure) (\w+)\b', code, re.M | re.I))
    indent = min((len(m[1]) for m in starts), default=0)
    generics = {}
    for generic in re.finditer(r'^( *)generic\b', code, re.I | re.M):
        spec = next((m for m in starts if m.start() > generic.end()), None)
        if not spec or len(spec[1]) != indent or spec[2].lower() in generics:
            raise Unsupported('ambiguous generic ownership')
        generics[spec[2].lower()] = text[generic.start():spec.end()]
    for i, match in enumerate(starts):
        if match.start() < end or len(match[1]) != indent:
            continue
        # A forward declaration has no named end. Never swallow its siblings
        # while looking for the corresponding body (RF C2 Raw_Pointing).
        stop = next((m.start() for m in starts[i+1:] if len(m[1]) <= len(match[1])), len(code))
        close = re.compile('^'+match[1]+r'end '+match[2]+r';[ \t]*$', re.M | re.I).search(code, match.end(), stop)
        if close:
            end = close.end()
            name = match[2].lower()
            yield (owner + name, 1+code.count('\n', 0, match.start()),
                   1+code.count('\n', 0, end), (owner, generics.get(name)))
        else:
            # Stop at the first semicolon outside the parameter list. An
            # expression function or forward spec may precede unrelated types.
            header = re.sub(r'\([^()]*\)', '', code[match.end():stop]).partition(';')[0]
            if re.search(r'\bis\b(?!\s*(?:\(|new\b|null\b|abstract\b|$))', header, re.I):
                raise Unsupported('ambiguous Ada body boundary')


LEXEME = re.compile(r'''//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\\n])'|/\*|"''')
DIRECTIVE = re.compile(r'^[ \t]*#[ \t]*(\w+)[^\n]*', re.M)
BOUNDARY = re.compile(r'[{};()\[\]]|\b(?:public|protected|private)\s*:(?!:)')
RUST_PREFIX = r'(?:#\s*\[[^\[\]]*\]\s*)*(?:pub(?:\([^)]*\))?\s+)?'
OUTER_DOC = re.compile(r'^[ \t]*(///(?!/)[^\n]*|/\*\*(?!\*)[\s\S]*?\*/)', re.M)


def mask(match):
    token = match[0]
    if token in ('/*', '"') or token.startswith('/*') and '/*' in token[2:]:
        raise Unsupported('unterminated literal or nested comment')
    return re.sub('[^\n]', ' ', token)


def brace_units(text, rust):
    """Walk balanced items, never search for declarations inside a body.

    Retain exact owner headers and active conditional arms, not line numbers,
    sibling bodies or a digest of the whole file. Offsets are character offsets.
    """
    if re.search(r'\b(?:br|cr|r)#*"' if rust else r'R"[^\s()]*\(|\\[ \t]*\n|%:|<%|%>', text):
        raise Unsupported('raw literal, spliced line or alternate tokens')
    code = LEXEME.sub(mask, text)
    if rust and re.search(r'\bmacro_rules\s*!|#!\s*\[', code):
        raise Unsupported('macro definition or inner attribute')
    directives = {} if rust else {m.start(): m for m in DIRECTIVE.finditer(code)}
    if not rust:
        code = DIRECTIVE.sub(lambda m: ' '*len(m[0]), code)
        if '#' in code:
            raise Unsupported('unrecognized preprocessor directive')

    # Pair all delimiters, including those inside bodies. An #else or #endif
    # cannot close/reopen an owner or split a signature across alternatives.
    pairs, stack, arms, guards = {}, [], [], {}
    defines = []
    for pos in sorted([*directives, *(m.start() for m in re.finditer(r'[{}()\[\]]', code))]):
        if pos in directives:
            match = directives[pos]
            kind, raw = match[1], text[pos:match.end()].strip()
            if kind in ('if', 'ifdef', 'ifndef'):
                arms.append((tuple(stack), [raw]))
            elif kind in ('elif', 'else', 'endif'):
                if not arms or arms[-1][0] != tuple(stack):
                    raise Unsupported('conditional crosses a boundary')
                if re.match(r'#\s*else\b', arms[-1][1][-1]) and kind != 'endif':
                    raise Unsupported('repeated conditional alternative')
                if kind == 'endif':
                    arms.pop()
                else:
                    arms[-1][1].append(raw)
            elif kind == 'define' and re.fullmatch(
                    r'#\s*define\s+\w+(?:\s+\d+\w*|\([^)]*\)\s+do\s*\{.*\}\s*while\s*\(0\))?', raw):
                # Bind local configuration even for task-only checkpoints.
                if arms:
                    raise Unsupported('conditional macro definition')
                defines.append(raw)
                continue
            elif kind not in ('include', 'pragma', 'error'):
                raise Unsupported('macro definition or unsupported directive')
        elif code[pos] in '([{':
            stack.append(pos)
            if code[pos] == '{':
                guards[pos] = (tuple(defines), tuple(tuple(branch) for _, branch in arms))
        elif not stack or code[stack[-1]] != {')':'(', ']':'[', '}':'{'}[code[pos]]:
            raise Unsupported('unbalanced delimiters')
        else:
            pairs[stack.pop()] = pos
    if arms or stack:
        raise Unsupported('unclosed conditional or delimiter')

    def walk(start, stop, owners):
        access = ''
        pos = start
        while pos < stop:
            match = BOUNDARY.search(code, pos, stop)
            if not match:
                break
            left = match.start()
            pos = match.end()
            if code[left] in '([':
                pos = pairs[left]+1
                continue
            if match[0] == ';':
                if rust and re.search(r'\w+\s*!\s*[\[(]', code[start:left]):
                    raise Unsupported('macro item')
                # The pinned completion probe contributes a data member or
                # nothing, never a method or scope. Leave it in @context.
                if (not rust and re.match(r'\s*[A-Z_][A-Z_0-9]+\s*\(', code[start:left]) and
                        not re.match(r'\s*AMS_MEL_PROBE_OWNER\(\w+\)\s+CompletionPermit\s+admission\s*$',
                                     code[start:left])):
                    raise Unsupported('macro declaration')
                start = pos
                continue
            if match[0].endswith(':'):
                if rust:
                    raise Unsupported('unexpected access label')
                if any(start <= d < left for d in directives):
                    raise Unsupported('conditional access label')
                access = match[0]
                start = pos
                continue
            if code[left] != '{':
                raise Unsupported('unexpected delimiter')
            pos = pairs[left]+1
            begin = left - len(code[start:left].lstrip())
            # Rust outer documentation is an attribute, not shared setup.
            # Keep it in the hashed span, but out of the signature matcher.
            doc = OUTER_DOC.search(text, start, begin) if rust else None
            span = doc.start(1) if doc else begin
            start = pos
            if any(begin <= d < left for d in directives):
                raise Unsupported('directive splits item header')
            header = code[begin:left].rstrip()
            raw = text[span:left].rstrip()
            context = (access, guards[left])
            if rust:
                item = re.sub('^'+RUST_PREFIX, '', header)
                owner = re.match(r'(?:unsafe\s+)?(?:impl\b|mod\s+\w+|trait\s+\w+)', item)
                fn = re.match(r'(?:(?:unsafe|async|const|extern)\s+)*fn\s+(\w+)\b', item)
                if item == 'thread_local!' and not re.search(r'\b(?:fn|impl|mod)\b', code[left:pos]):
                    continue  # opaque data, not a method owner
                if '!' in item and not fn:
                    raise Unsupported('macro item')
            else:
                if re.match(r'enum\b', header):
                    continue
                owner = re.match(r'(?:(?:inline\s+)?namespace\b|(?:class|struct|union)\s+\w+)', header)
                owner = owner or re.fullmatch(r'extern\s+"C(?:\+\+)?"', raw)
                signature = re.sub(r'^(?:\[\[[^\[\]]*\]\]\s*)+', '', header)
                signature = re.sub(r'\b__attribute__\s*\(\(visibility\(\s*\)\)\)', '', signature)
                fn = re.match(r'[\w:*&<> ,\s]+[\s*&]((?:\w+::)*\w+)\s*\(', signature)
                if fn and fn[1] == '__attribute__':
                    raise Unsupported('complex declaration attribute')
                if re.match(r'[A-Z_][A-Z_0-9]+\s*\(', header) or re.fullmatch(r'\w+\s*\(.*\)', header, re.S):
                    raise Unsupported('macro declaration')
                if re.match(r'[^()]*\(\s*[*&]\s*\w+\s*\(', signature):
                    raise Unsupported('ambiguous function declarator')
            if owner:
                if (len(owners) >= 32 or '(' in (item if rust else header) or
                        rust and (item.count('<') != item.count('>') or re.search(r'<[^>]*<', item))):
                    raise Unsupported('complex owner header')
                yield from walk(left+1, pos-1, owners+((raw, context),))
            elif fn:
                name = fn[1].replace('::', '.')
                prefix = ''.join(' '.join(h.split())+'.' for h, _ in owners)
                yield prefix+name, span, pos, (owners, context)
            elif re.search(r'\b(?:impl|namespace|class|fn|mod|trait)\b|!', header):
                raise Unsupported('unsupported declaration owner')

    yield from walk(0, len(text), ())


def split(path, text, historical=False):
    """``historical`` applies the pre-MEL-PARALLEL-002 rules (crosswalk freeze only)."""
    suffix = Path(path).suffix
    if historical:
        pass
    elif path in python_exports.MODULES:
        # One unit per domain export and the module documentation.
        try:
            return python_exports.blocks(text)
        except python_exports.Unsupported as error:
            raise Unsupported(str(error)) from error
    elif path in python_abi.PATHS:
        # Only closure-bound decl: checkpoints (mel_python_migration) review a
        # ctypes partition; an isolated plain scope would omit dependencies.
        raise Unsupported('declaration-scoped ctypes partition')
    if suffix in ('.py', '.adb'):
        offsets = [0, *(m.end() for m in re.finditer('\n', text)), len(text)]
        spans = ((name, offsets[start-1], offsets[end], context) for name, start, end, context in
                 (python_units(text) if suffix == '.py' else ada_units(text)))
    elif suffix in ('.cpp', '.c', '.rs', '.hpp'):
        spans = brace_units(text, suffix == '.rs')
    else:
        raise Unsupported('whole-file format')
    blocks = defaultdict(list)
    residue = []
    last = 0
    for name, start, end, context in spans:
        if start < last or name == 'file' or (suffix == '.py' and name in blocks):
            raise Unsupported('ambiguous or overlapping declaration')
        # Drop only the horizontal gap immediately before an extracted body.
        # A second inline sibling must not leave a second gap in the residue.
        residue.append(text[last:start].rstrip(' \t'))
        blocks[name].append((context, text[start:end]))
        last = end
    residue.append(text[last:])
    remaining = ''.join(line for line in ''.join(residue).splitlines(keepends=True) if line.strip())
    blocks['@context'] = [((), remaining)]
    return blocks


def parts(path, text, historical=False):
    try:
        return split(path, text, historical)
    except (Unsupported, SyntaxError):
        return {'file': [((), text)]}


def fragments(path, text, *, read=None):
    # Only actual source, never synthetic owner labels, can witness a probe.
    result = parts(path, text)
    if path in COMPOSABLE:
        # Preserve historical file references even if the current source is
        # simple enough for an older generic splitter. This is not a valid
        # digest fallback for an adopted path.
        result.setdefault('file', [((), text)])
        try:
            result.update(scoped_parts(path, text, read=read))
        except ValueError:
            pass  # The pinned scoped validator, not a fragment lookup, fails closed.
    return {name: '\n'.join(body for _, body in group) for name, group in result.items()}


def units(path, text, historical=False):
    return hashes(parts(path, text, historical))


def hashes(blocks):
    return {name: sha((group[0][1] if len(group) == 1 and not group[0][0]
                       else json.dumps(group)).encode()) for name, group in blocks.items()}


def freeze(root):
    result = {}
    for lang in LANGS:
        for path, digest in load(root / DOC / lang / 'review.json')['sources'].items():
            require(sha((root / path).read_bytes()) == digest, 'not the frozen source: '+path)
            result[path] = units(path, (root / path).read_text())
    return result


def validate(sources, expected, replacements, retired=None):
    """``retired`` maps frozen (path, unit) identities to their pinned successors.

    Only an exact pinned retirement may drop a frozen unit, and only when the
    frozen digest is the one the crosswalk recorded. Its replacement units are
    then checked like any other current checkpoint.
    """
    expected = {path: dict(checks) for path, checks in expected.items()}
    for (path, unit), (digest, successors) in (retired or {}).items():
        require(expected.get(path, {}).get(unit) == digest, f'unpinned frozen scope retirement: {path}#{unit}')
        del expected[path][unit]
        for successor_path, successor_unit, successor_digest in successors:
            expected.setdefault(successor_path, {}).setdefault(successor_unit, successor_digest)
    for (path, name), digest in replacements.items():
        expected.setdefault(path, {})[name] = digest
    stale = []
    for path, checks in expected.items():
        text = sources.read(path)
        actual = units(path, text)
        if path in COMPOSABLE and any(name not in ('file', '@context') for name in checks):
            actual.update(hashes(scoped_parts(path, text, read=sources.read)))
        for name, digest in checks.items():
            if actual.get(name) != digest:
                stale.append(f'{path}#{name}: {actual.get(name, "absent")}')
    require(not stale, 'source requires review:\n'+'\n'.join(stale))


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--freeze']:
        print(json.dumps(freeze(ROOT), indent=2, sort_keys=True))
    else:
        legacy = '--legacy' in sys.argv[1:]
        for path in (arg for arg in sys.argv[1:] if arg != '--legacy'):
            if path in python_abi.PATHS:
                import mel_python_migration as python_migration
                index = python_abi.Inventory({p: (ROOT / p).read_text() for p in python_abi.PATHS})
                print(json.dumps({python_abi.PREFIX+key: python_migration.checkpoint(index, key)
                                  for key in sorted(index.local) if index.owner[key] == path}, indent=2))
                continue
            import mel_rust_abi as abi
            if path == abi.PATH:
                from mel_abi_migration import checkpoint
                text = (ROOT / path).read_text()
                try:
                    index = abi.Inventory(text)
                except abi.Unsupported as error:
                    print(f'{path}#file: {sha(text.encode())} (declaration evidence unavailable: {error})')
                    continue
                print(json.dumps({abi.PREFIX+name: checkpoint(index, name)
                                  for name in sorted(index.declarations)}, indent=2))
                continue
            text = (ROOT / path).read_text()
            result = (hashes(scoped_parts(path, text, read=lambda p: (ROOT / p).read_text()))
                      if path in COMPOSABLE and not legacy else units(path, text))
            for name, digest in sorted(result.items()):
                print(f'{path}#{name}: {digest}')
