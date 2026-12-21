"""Exhaustive, offline extractor for the deliberately restricted Rust sys dialect.

An unknown item, attribute, type or expression invalidates the *entire* split.
This is not a Rust compiler or a substitute for the compiled ABI probes.
"""
from dataclasses import dataclass
import json
import re

from mel_inventory import require, sha

PATH = 'rust/ams-mel-sys/src/lib.rs'
PREFIX = 'abi:'
IDENT = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
NUMBER = re.compile(r'(?:0[xX][0-9a-fA-F_]+|[0-9][0-9_]*)\Z')
STRING = re.compile(r'"[^"\\]*"')
LEX = re.compile(r'\s+|//[^\n]*|/\*|"(?:\\.|[^"\\\n])*"|'
                 r'0[xX][0-9a-fA-F_]+|[0-9][0-9_]*|[A-Za-z_][A-Za-z_0-9]*|'
                 r'::|->|=>|\.\.\.|[{}\[\](),:;=*!#$<>.\-]')
BUILTINS = set('u8 u16 u32 u64 i8 i16 i32 i64 usize isize f32 f64 c_char c_void'.split())
LINKAGE = {'link', 'link_name', 'link_section'}
# Reviewed Rust foreign identity -> imported symbol pairs that differ. Every
# other foreign function must import exactly its own name. None exist today.
REVIEWED_IMPORTS = {}
# Consumer (safe crate) source: skip comments and every literal form so that
# only code tokens can name an ABI declaration.
CONSUMER = re.compile(r'''\s+|//[^\n]*|/\*|[bc]?r(#*)"|[bc]?"(?:\\[\s\S]|[^"\\])*"|'''
                      r'''b?'(?:[^'\\\n]|\\(?:[nrt\\0'"]|x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]{1,6}\}))'|'''
                      r''''[A-Za-z_]\w*|(?:r#)?[A-Za-z_]\w*|\$[A-Za-z_]\w*|[0-9]\w*|::|\S''')
CRATE = ('sys', 'ams_mel_sys')
SPAN = '''macro_rules! span {
    ($n:ident,$t:ty) => {
        #[repr(C)] #[derive(Clone, Copy, Debug)]
        pub struct $n { pub data: *const $t, pub size: usize, }
    };
}'''


class Unsupported(ValueError):
    """No declaration-level evidence is available on this input."""


def consumer_tokens(text, *, keep_literals=False):
    """Keep literals opaque and never return comment text as code."""
    pos = 0
    while pos < len(text):
        match = CONSUMER.match(text, pos)
        token, pos = match[0], match.end()
        if token == '/*':
            depth = 1
            while depth:
                end = re.search(r'/\*|\*/', text[pos:])
                if end is None:
                    raise Unsupported('unterminated block comment in consumer source')
                depth += 1 if end[0] == '/*' else -1
                pos += end.end()
        elif match[1] is not None:
            end = text.find('"'+match[1], pos)
            if end < 0:
                raise Unsupported('unterminated raw literal in consumer source')
            pos = end + 1 + len(match[1])
            yield text[match.start():pos] if keep_literals else '"literal"'
        elif token == '"' or token[:2] in ('b"', 'c"') and len(token) == 2:
            raise Unsupported('unterminated literal in consumer source')
        elif not (token.isspace() or token.startswith('//')):
            if token[-1:] in ('"', "'") and (token[0] in ('"', "'") or token[:2] in ('b"', 'c"', "b'")):
                yield token if keep_literals else '"literal"'
            else:
                yield token


def tokens(text):
    pos = 0
    while pos < len(text):
        item = LEX.match(text, pos)
        if item is None:
            raise Unsupported(f'unknown token at byte/character {pos}')
        token = item[0]
        pos = item.end()
        if token == '/*':
            depth = 1
            while depth:
                end = re.search(r'/\*|\*/', text[pos:])
                if end is None:
                    raise Unsupported('unterminated block comment')
                depth += 1 if end[0] == '/*' else -1
                pos += end.end()
        elif not (token.isspace() or token.startswith('//')):
            yield token


def digest(value):
    return sha(json.dumps(value, ensure_ascii=True, separators=(',', ':')).encode())


@dataclass
class Declaration:
    kind: str
    own: tuple
    refs: set
    symbol: str = ''


class Parser:
    def __init__(self, text):
        self.items = list(tokens(text))
        self.pos = 0
        self.decls = {}
        self.symbols = set()
        self.imports = set()
        self.span = None
        self.defaults = {}

    def peek(self):
        return self.items[self.pos] if self.pos < len(self.items) else ''

    def eat(self, token):
        if self.peek() == token:
            self.pos += 1
            return True
        return False

    def take(self, expected=None, pattern=None):
        token = self.peek()
        if not token or (expected is not None and token != expected) or (pattern and not pattern.fullmatch(token)):
            raise Unsupported(f'expected {expected or pattern}, got {token!r} near token {self.pos}')
        self.pos += 1
        return token

    def name(self):
        return self.take(pattern=IDENT)

    def comma_list(self, close, element):
        while not self.eat(close):
            element()
            if not self.eat(','):
                self.take(close)
                break

    def attr(self):
        if self.eat('unsafe'):
            self.take('(')
            if self.attr() not in ('link_section',):
                raise Unsupported('unsupported unsafe attribute')
            self.take(')')
            return 'unsafe'
        name = self.name()
        if name == 'cfg_attr':
            self.take('(')
            self.predicate()
            self.take(',')
            self.comma_list(')', self.attr)
        elif name == 'cfg':
            self.take('(')
            self.predicate()
            self.take(')')
        elif name in ('link_name', 'link_section', 'doc', 'deprecated') and self.eat('='):
            self.take(pattern=STRING)
        elif name == 'link':
            self.take('(')

            def link_arg():
                self.take(pattern=re.compile('name|kind|modifiers|wasm_import_module|import_name_type'))
                self.take('=')
                self.take(pattern=STRING)

            self.comma_list(')', link_arg)
        elif name == 'derive':
            self.take('(')
            self.comma_list(')', lambda: self.take(pattern=re.compile('Clone|Copy|Debug|Default|PartialEq|Eq')))
        elif name == 'repr':
            self.take('(')

            def repr_arg():
                item = self.take(pattern=re.compile('C|transparent|packed|align'))
                if item == 'align' or item == 'packed' and self.peek() == '(':
                    self.take('(')
                    self.take(pattern=NUMBER)
                    self.take(')')

            self.comma_list(')', repr_arg)
        elif name in ('allow', 'warn', 'deny', 'forbid'):
            self.take('(')
            self.comma_list(')', self.name)
        elif name not in ('deprecated', 'must_use'):
            raise Unsupported('unsupported attribute '+name)
        return name

    def predicate(self):
        name = self.name()
        if self.eat('='):
            self.take(pattern=STRING)
        elif self.eat('('):
            if name not in ('all', 'any', 'not'):
                raise Unsupported('unsupported cfg predicate')
            self.comma_list(')', self.predicate)

    def attrs(self):
        result = []
        while self.eat('#'):
            start = self.pos - 1
            self.take('[')
            name = self.attr()
            self.take(']')
            result.append((name, tuple(self.items[start:self.pos])))
        return result

    def visibility(self):
        if self.eat('pub') and self.eat('('):
            self.take('crate')
            self.take(')')

    def atom(self, refs):
        negative = self.eat('-')
        if NUMBER.fullmatch(self.peek()):
            self.take()
        elif not negative:
            refs.add(('const', self.name()))
        else:
            raise Unsupported('unsupported constant expression')

    def type(self, refs):
        if self.eat('*'):
            self.take(pattern=re.compile('mut|const'))
            self.type(refs)
        elif self.eat('['):
            self.type(refs)
            self.take(';')
            self.atom(refs)
            self.take(']')
        elif self.eat('('):
            self.take(')')
        elif self.peek() in ('unsafe', 'extern'):
            self.eat('unsafe')
            self.take('extern')
            self.take(pattern=re.compile(r'"[A-Za-z0-9_-]+"'))
            self.take('fn')
            self.take('(')
            self.comma_list(')', lambda: self.type(refs))
            if self.eat('->'):
                self.type(refs)
        else:
            absolute = self.eat('::')
            name = self.name()
            if name in ('std', 'core'):
                self.take('::')
                module = self.take(pattern=re.compile('ffi|marker'))
                self.take('::')
                if module == 'marker':
                    self.take('PhantomData')
                    self.take('<')
                    self.type(refs)
                    self.take('>')
                else:
                    self.take(pattern=re.compile('c_char|c_void'))
            elif absolute:
                raise Unsupported('unresolved absolute type '+name)
            else:
                refs.add(('type', name))

    def add(self, kind, name, start, refs=(), context=(), symbol=''):
        if (name in self.decls or name in BUILTINS or name in {'std', 'core', 'Default'} or
                symbol and symbol in self.symbols):
            raise Unsupported('duplicate ABI namespace entry: '+name)
        if symbol:
            self.symbols.add(symbol)
        self.decls[name] = Declaration(kind, (context, tuple(self.items[start:self.pos])), set(refs), symbol)

    def extern(self, context):
        self.take(pattern=re.compile(r'"[A-Za-z0-9_-]+"'))
        self.take('{')
        owner = tuple(self.items[context:self.pos])
        # Block attributes (including conditional linkage) are hashed into
        # each enclosed declaration. With no declaration to carry them, an
        # added linkage requirement would be invisible to every review.
        if self.peek() == '}':
            raise Unsupported('unsupported empty foreign block')
        while not self.eat('}'):
            start = self.pos
            attrs = self.attrs()
            if any(t in {'link', 'link_section'} for _, raw in attrs for t in raw):
                raise Unsupported('unsupported linkage attribute on foreign function')
            if any(name == 'cfg_attr' and 'link_name' in raw for name, raw in attrs):
                raise Unsupported('conditional link name')
            self.visibility()
            if not self.eat('safe'):
                self.eat('unsafe')
            self.take('fn')
            name, refs = self.name(), set()
            self.take('(')

            def param():
                self.attrs()
                if not self.eat('...'):
                    self.name()
                    self.take(':')
                    self.type(refs)

            self.comma_list(')', param)
            if self.eat('->'):
                self.type(refs)
            self.take(';')
            links = [raw[-2][1:-1] for attr, raw in attrs if attr == 'link_name']
            if len(links) > 1 or links and not IDENT.fullmatch(links[0]):
                raise Unsupported('ambiguous or unsupported link name')
            self.add('fn', name, start, refs, owner, links[0] if links else name)

    def item(self):
        start = self.pos
        attrs = self.attrs()
        self.visibility()
        self.eat('unsafe')
        kind = self.take()
        if kind != 'extern' and any(LINKAGE & set(raw) for _, raw in attrs):
            # Never accept linkage that no foreign declaration carries.
            raise Unsupported('linkage attribute outside a foreign block')
        if kind == 'extern':
            if any('link_name' in raw or 'link_section' in raw for _, raw in attrs):
                raise Unsupported('unsupported linkage attribute on extern block')
            self.extern(start)
        elif kind in ('struct', 'union'):
            name, refs = self.name(), set()
            if not any(attr == 'repr' and 'C' in raw for attr, raw in attrs):
                raise Unsupported('missing unconditional repr(C): '+name)
            self.take('{')

            def field():
                self.attrs()
                self.visibility()
                self.name()
                self.take(':')
                self.type(refs)

            self.comma_list('}', field)
            self.add(kind, name, start, refs)
        elif kind in ('type', 'const'):
            name, refs = self.name(), set()
            if kind == 'const':
                self.take(':')
                self.type(refs)
            self.take('=')
            (self.type if kind == 'type' else self.atom)(refs)
            self.take(';')
            self.add(kind, name, start, refs)
        elif kind == 'use' and self.pos == start + 1:
            # Only these explicit standard-library imports cannot add declarations.
            for token in ('std', '::', 'ffi', '::', '{'):
                self.take(token)

            def imported():
                name = self.take(pattern=re.compile('c_char|c_void'))
                if name in self.imports:
                    raise Unsupported('duplicate standard ABI import')
                self.imports.add(name)

            self.comma_list('}', imported)
            self.take(';')
        elif kind == 'macro_rules' and self.pos == start + 1 and self.span is None:
            for token in tuple(tokens(SPAN))[1:]:
                self.take(token)
            self.span = tuple(self.items[start:self.pos])
        elif kind == 'span' and self.span is not None and self.pos == start + 1:
            self.take('!')
            self.take('(')
            name, refs = self.name(), set()
            self.take(',')
            self.type(refs)
            self.eat(',')
            self.take(')')
            self.take(';')
            self.add('span', name, start, refs, self.span)
        elif kind == 'impl' and self.pos == start + 1:
            # Explicit Default impls affect initialization, not layout. Retain
            # each one in the owning declaration (never silently discard it).
            self.take('Default')
            self.take('for')
            name = self.name()
            for token in ('{', 'fn', 'default', '(', ')', '->', 'Self', '{'):
                self.take(token)
            refs = set()
            self.take('Self')
            self.take('{')

            def initialization():
                self.name()
                self.take(':')
                refs.add(('type', self.name()))
                if self.eat('::'):
                    for token in ('default', '(', ')'):
                        self.take(token)
                else:
                    for token in ('{', 'data', ':', 'core', '::', 'ptr', '::', 'null', '(', ')',
                                  ',', 'size', ':', '0', ',', '}'):
                        self.take(token)

            self.comma_list('}', initialization)
            self.take('}')
            self.take('}')
            if name in self.defaults:
                raise Unsupported('duplicate Default impl '+name)
            self.defaults[name] = (tuple(self.items[start:self.pos]), refs)
        else:
            raise Unsupported('unsupported Rust ABI item: '+kind)

    def inventory(self):
        while self.peek():
            self.item()
        for name, (default, refs) in self.defaults.items():
            if name not in self.decls or self.decls[name].kind != 'struct':
                raise Unsupported('unresolved Default owner '+name)
            self.decls[name].own += (default,)
            self.decls[name].refs.update(refs)
        for decl in self.decls.values():
            refs = set()
            for kind, name in decl.refs:
                if kind == 'type' and name in (BUILTINS - {'c_char', 'c_void'}) | self.imports:
                    continue
                target = self.decls.get(name)
                if target is None or (target.kind == 'const') != (kind == 'const') or target.kind == 'fn':
                    raise Unsupported('unresolved ABI dependency '+name)
                refs.add(name)
            decl.refs = refs
        return self.decls


class Inventory:
    def __init__(self, text):
        try:
            self.declarations = Parser(text).inventory()
        except RecursionError as error:
            raise Unsupported('nesting exceeds extractor limits') from error
        self.local = {name: digest([PREFIX+'v1', name, decl.kind, decl.own])
                      for name, decl in self.declarations.items()}
        self.units = {PREFIX+name: digest(self.closure_hashes([name])) for name in self.declarations}
        self.exports = {decl.symbol for decl in self.declarations.values() if decl.symbol}

    def closure(self, roots):
        remaining, seen = list(roots), set()
        while remaining:
            name = remaining.pop()
            if name in seen:
                continue
            if name not in self.declarations:
                raise Unsupported('unknown ABI declaration '+name)
            seen.add(name)
            remaining.extend(self.declarations[name].refs)
        return seen

    def closure_hashes(self, roots):
        return [(name, self.local[name]) for name in sorted(self.closure(roots))]


    def imported(self, name):
        """The typed foreign function a claimed ABI identity must resolve to."""
        decl = self.declarations.get(name)
        require(decl is not None and decl.kind == 'fn',
                'claimed Rust ABI identity is not a foreign function: '+name)
        require(decl.symbol == REVIEWED_IMPORTS.get(name, name),
                f'Rust ABI import mismatch: {name} -> {decl.symbol}')
        return decl.symbol

    def references(self, fragment):
        """Every ABI declaration a consumer source fragment can name directly.

        Deliberately a superset: any code token spelling a declaration name
        counts, including bare names passed to local macros. Comments and
        literals are skipped. Spellings that could reach the crate without a
        recognizable name (renamed imports, unknown paths, unterminated
        literals) are rejected rather than ignored.
        """
        found = set()
        items = [token.removeprefix('r#') for token in consumer_tokens(fragment) if token != '"literal"']
        in_use = False
        for index, token in enumerate(items):
            following = items[index+1:index+3]
            previous = items[index-1] if index else ''
            if token == 'use':
                in_use = True
            elif token == ';':
                in_use = False
            if token in self.declarations:
                found.add(token)
            elif token in CRATE and following[:1] == ['::']:
                target = following[1:2]
                # `sys::$ty` in a local macro names its argument; `{` and `*`
                # import declarations whose uses are bare tokens. Both remain
                # visible because every bare declaration token is collected.
                require(target and (target[0] in self.declarations or target[0][0] in '${*'),
                        'unresolved Rust ABI reference: '+token+'::'+''.join(target))
            elif in_use and token == 'as' and (previous in self.declarations or
                                               previous in CRATE and following[:1] != ['sys']):
                # A renamed declaration or crate would hide later references.
                raise Unsupported('renamed Rust ABI import: '+previous+' as '+''.join(following[:1]))
        return found


def check_exports(abi, text):
    # Match the complete version script, not a bag of names from comments.
    match = re.fullmatch(r'\s*AMS_MEL_0\.1\s*\{\s*global:\s*'
                         r'((?:ams_mel_\w+\s*;\s*)+)local:\s*\*\s*;\s*\};\s*', text)
    require(match is not None, 'unsupported production export map/version')
    symbols = re.findall(r'ams_mel_\w+', match[1])
    require(len(symbols) == len(set(symbols)) and set(symbols) == abi.exports,
            'Rust ABI declaration/export inventory mismatch')
    # Set parity alone accepts exchanged link names. Each foreign identity
    # must import its own symbol unless the pair is explicitly reviewed.
    mismatched = sorted(f'{name} -> {decl.symbol}' for name, decl in abi.declarations.items()
                        if decl.kind == 'fn' and decl.symbol != REVIEWED_IMPORTS.get(name, name))
    require(not mismatched, 'Rust ABI import mismatch: '+', '.join(mismatched))
    stale = sorted(set(REVIEWED_IMPORTS) - {n for n, d in abi.declarations.items() if d.kind == 'fn'})
    require(not stale, 'reviewed Rust ABI import without a declaration: '+', '.join(stale))
