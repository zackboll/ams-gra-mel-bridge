"""Conservative source units for the shared C ABI and IR mock provider."""
from bisect import bisect_right
import re


class Unsupported(ValueError):
    """The source falls outside the reviewed declaration dialect."""


IDENT = r'[A-Za-z_]\w*'
LEXEME = re.compile(r'''//[^\n]*|/\*[\s\S]*?\*/|\b[0-9][\da-fA-FxXbB]*(?:'[\da-fA-F]+)+|(?:u8|[LuU])?"(?:\\[^\n]|[^"\\\n])*"|(?:[LuU])?'(?:\\[^\n]|[^'\\\n])+'|/\*|["']''')
COMMENT = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/')
DIRECTIVE = re.compile(r'^[ \t]*#[ \t]*(\w+)[^\n]*(?:\n|\Z)', re.M)
MOCK_MACRO = re.compile(r'''#define (?:C2_)?UNSUPPORTED_CALLBACK\(Type\) \\
    Return registerMetadataCallback\(std::function<void\(irmel::Channel&, const Type \*const\)>\) override \\
    \{ return Return::NotSupported; \}''')
SPAN_MACRO = re.compile(r'''#define AMS_MEL_DECLARE_SPAN\(name, element\) \\
    typedef struct name \{ const element \*data; size_t size; \} name''')


def blank(text):
    return re.sub(r'[^\n]', ' ', text)


def lex(text, multiline):
    """Mask comments/strings and the two audited multiline macro forms."""
    def macro(match):
        return blank(match[0]) if multiline.fullmatch(match[0]) else match[0]

    probe = re.sub(r'^#[^\n]*\\\n(?:[^\n]*\\\n)*[^\n]*', macro, text, flags=re.M)
    if re.search(r'\\[ \t]*\n|\?\?/|%:|<%|%>|<:|:>|\bR"[^\s()]*\(', probe):
        raise Unsupported('unsupported alternate token, raw literal or line splice')

    def literal(match):
        if match[0] in ('/*', '"', "'"):
            raise Unsupported('unterminated literal or comment')
        return blank(match[0])

    # Keep recognized macros as data in the shared context, but their braces
    # must never look like declarations. Other directives are handled below.
    return LEXEME.sub(literal, probe)


def pairs(code, delimiters='(){}[]'):
    stack, closing = [], {}
    for token in re.finditer('[' + re.escape(delimiters) + ']', code):
        ch = token[0]
        if ch in '({[':
            stack.append((ch, token.start()))
        else:
            if not stack or stack[-1][0] != {')': '(', '}': '{', ']': '['}[ch]:
                raise Unsupported('unbalanced delimiters')
            closing[stack.pop()[1]] = token.start()
    if stack:
        raise Unsupported('unclosed delimiter')
    return closing


def collect(text, spans, context, *, docs=LEXEME, comments=COMMENT):
    blocks, residue, last = {}, [], 0
    # Append adjacent standalone comments while staying in the same gap. Use
    # actual comment tokens, not regex searches for comment-looking literals.
    notes = {m.end(): m.start() for m in docs.finditer(text)
             if comments.fullmatch(m[0]) and not text[text.rfind('\n', 0, m.start())+1:m.start()].strip()}
    for name, start, stop, identity in sorted(spans, key=lambda item: item[1]):
        while start > last:
            ws = text[last:start]
            previous = last+len(ws.rstrip())
            comment = notes.get(previous, -1)
            if comment < last or text[previous:start].count('\n') != 1:
                break
            start = max(last, text.rfind('\n', last, comment)+1)
        if name in blocks or start < last:
            raise Unsupported('ambiguous or overlapping declaration: '+name)
        residue.append(text[last:start].rstrip(' \t'))
        blocks[name] = [(identity, text[start:stop])]
        last = stop
    residue.append(text[last:])
    blocks[context] = [((), ''.join(line for line in ''.join(residue).splitlines(keepends=True)
                                   if line.strip()))]
    return blocks


def mock_blocks(text):
    code = lex(text, MOCK_MACRO)
    # Conditional definitions are not used by this fixture. Fail closed on
    # preprocessor branches or other constructs that can change ownership.
    for directive in DIRECTIVE.finditer(code):
        if directive[1] not in ('include', 'undef'):
            raise Unsupported('unsupported mock-provider directive')
    code = DIRECTIVE.sub(lambda m: blank(m[0]), code)
    closing = pairs(code)
    boundary = re.compile(r'[{};()\[\]]')

    def walk(start, stop, owners):
        pos = start
        while pos < stop:
            mark = boundary.search(code, pos, stop)
            if not mark:
                break
            left = mark.start()
            pos = mark.end()
            if mark[0] in '([':
                pos = closing[left]+1
                continue
            if mark[0] == ';':
                start = pos
                continue
            if mark[0] != '{':
                raise Unsupported('unexpected mock-provider delimiter')
            pos = closing[left]+1
            begin = left - len(code[start:left].lstrip())
            header = code[begin:left].strip()
            raw = text[begin:left].strip()
            if re.fullmatch(r'namespace(?:\s+'+IDENT+r')?', header):
                if len(owners) >= 16:
                    raise Unsupported('mock namespace nesting')
                yield from walk(left+1, pos-1, (*owners, raw))
            elif (owner := re.match(r'(?:class|struct)\s+('+IDENT+r')\b[^()]*\Z', header)):
                end = re.match(r'\s*(?:('+IDENT+r')\s*)?;', code[pos:stop])
                if not end:
                    raise Unsupported('unsupported mock type declarator: '+owner[1])
                pos += end.end()
                # An accompanying instance can have order-dependent static
                # initialization/destruction. Keep the whole item in context.
                if not end[1]:
                    yield 'mock:'+'.'.join((*owners, owner[1])), begin, pos, owners
            elif (fn := re.match(r'(?:template\s*<[^<>]*>\s*)?(?:extern\s+)?'
                                 r'(?:__attribute__\s*\(\(visibility\(\s*\)\)\)\s*)?'
                                 r'[\w:*&<> ,\s]+[\s*&]('+IDENT+r')\s*\(', header)):
                opening = code.index('(', begin+fn.start(1))
                if code[closing[opening]+1:left].strip() not in ('', 'noexcept'):
                    raise Unsupported('unsupported mock function suffix')
                yield 'mock:'+'.'.join((*owners, fn[1])), begin, pos, owners
            # Other top-level data items are retained in the shared residue.
            start = pos

    return collect(text, walk(0, len(text), ()), '@mock-context')


def abi_blocks(text):
    code = lex(text, SPAN_MACRO)
    spans, arms = [], []
    offsets, contexts = [], []
    for directive in DIRECTIVE.finditer(code):
        kind = directive[1]
        raw = text[directive.start():directive.end()].strip()
        if kind in ('if', 'ifdef', 'ifndef'):
            arms.append([raw])
        elif kind in ('else', 'elif') and arms and not re.match(r'#\s*else\b', arms[-1][-1]):
            arms[-1].append(raw)
        elif kind == 'endif' and arms:
            arms.pop()
        elif kind == 'define':
            match = re.fullmatch(r'#\s*define\s+(AMS_MEL_\w+)[ \t]+(?:U?INT\d+_C\([^()]+\)|AMS_MEL_\w+)', raw)
            if match and len(arms) == 1:
                spans.append(('cabi:'+match[1], directive.start(), directive.end(), tuple(arms[0])))
        elif kind not in ('include', 'undef'):
            raise Unsupported('unexpected ABI header directive')
        offsets.append(directive.start())
        contexts.append(tuple(tuple(arm) for arm in arms))
    if arms:
        raise Unsupported('unclosed ABI header guard')
    code = DIRECTIVE.sub(lambda m: blank(m[0]), code)
    # The C++ linkage wrapper crosses preprocessor arms. Leave its exact
    # spelling and all preprocessor setup in the shared context.
    wrapper = re.compile(r'^extern[ \t]+"C"[ \t]*\{[ \t]*$|^\}[ \t]*$', re.M)
    linkage = []
    for match in wrapper.finditer(text):
        if re.fullmatch(r'extern[ \t]+\{|\}', code[match.start():match.end()].strip()):
            linkage.append((match.start(), match.end(), match[0].strip()))
    if len(linkage) != 2 or not linkage[0][2].startswith('extern') or linkage[1][2] != '}':
        raise Unsupported('unrecognized C++ linkage wrapper')
    for start, end, _ in reversed(linkage):
        code = code[:start] + blank(code[start:end]) + code[end:]
    def owner(offset):
        index = bisect_right(offsets, offset)
        return contexts[index-1] if index else ()

    linkage_context = (linkage[0][2], owner(linkage[0][0]), owner(linkage[1][0]))
    closing = pairs(code)
    top = re.compile(r'[{}();\[\]]')
    pos, space = 0, re.compile(r'\s*')
    while (start := space.match(code, pos).end()) < len(code):
        pos = start
        while True:
            mark = top.search(code, pos)
            if not mark or mark[0] in '})]':
                raise Unsupported('incomplete ABI declaration')
            pos = mark.end()
            if mark[0] == ';':
                break
            pos = closing[mark.start()]+1
        declaration = code[start:pos]
        arm = bisect_right(offsets, start)
        if arm != bisect_right(offsets, pos-1):
            raise Unsupported('directive splits ABI declaration')
        context = (owner(start), linkage_context if linkage[0][1] <= start < linkage[1][0] else ())
        tests = (r'AMS_MEL_API\s+ams_mel_status_t\s+('+IDENT+r')\s*\(',
                 r'AMS_MEL_DECLARE_SPAN\s*\(\s*('+IDENT+r')\s*,',
                 r'typedef\b[^;{}]*\(\s*\*\s*('+IDENT+r')\s*\)',
                 r'typedef\b[\s\S]*\b('+r'ams_mel_\w+'+r')\s*;\Z')
        match = next((m for pattern in tests if (m := re.match(pattern, declaration))), None)
        if not match and re.match(r'enum\s*\{', declaration):
            names = re.findall(r'\b(AMS_MEL_\w+)\s*=', declaration)
            if names:
                spans.append(('cabi:enum.'+names[0], start, pos, context))
                continue
        if not match:
            raise Unsupported('unrecognized ABI declaration: '+declaration[:60])
        spans.append(('cabi:'+match[1], start, pos, context))
    return collect(text, spans, '@cabi-context')
