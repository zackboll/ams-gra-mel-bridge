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
MOCK_PATH = 'native/tests/mock_provider.cpp'
HEALTH_FRAGMENT = 'native/tests/mock_ir/health_status.inc'
HEALTH_INCLUDE = '#include "mock_ir/health_status.inc"\n'
HEALTH_DECLARATIONS = ('rich_mfa_status', 'rich_subsystem_status', 'security_record',
                       'mock_emit_lf', 'MockHealthStatusChannel')
MOCK_HEADER = re.compile(r'#include (?:<[\w./-]+>|"[\w-]+\.h(?:pp)?")(?:[ \t]*//[^\n]*)?[ \t]*\n')
MOCK_UNDEFS = {'#undef UNSUPPORTED_CALLBACK\n', '#undef C2_UNSUPPORTED_CALLBACK\n'}
SOURCE_CONTEXT = re.compile(
    r'\b(?:__(?:BASE_FILE|FILE(?:_NAME)?|LINE|COLUMN|INCLUDE_LEVEL|COUNTER|DATE|TIME|TIMESTAMP)__'
    r'|__builtin_(?:FILE(?:_NAME)?|LINE|COLUMN|source_location)|source_location'
    r'|_Pragma|__pragma|__has_include(?:_next)?)\b')


def blank(text):
    return re.sub(r'[^\n]', ' ', text)


def lex(text, multiline):
    """Mask comments/strings and the two audited multiline macro forms."""
    def macro(match):
        return blank(match[0]) if multiline.fullmatch(match[0]) else match[0]

    probe = (re.sub(r'^#[^\n]*\\\n(?:[^\n]*\\\n)*[^\n]*', macro, text, flags=re.M)
             if multiline is not None else text)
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


def mock_blocks(text, *, read=None):
    code = lex(text, MOCK_MACRO)
    directive_list = list(DIRECTIVE.finditer(code))
    includes = []
    prologue_end = re.search(r'\bnamespace\s*\{', code)
    # Conditional definitions are not used by this fixture. Fail closed on
    # preprocessor branches or other constructs that can change ownership.
    for directive in directive_list:
        start, end = directive.span()
        raw = text[start:end]
        if raw == HEALTH_INCLUDE:
            includes.append((start, end))
        elif directive[1] == 'include':
            if (not MOCK_HEADER.fullmatch(raw) or '.inc' in raw.partition('//')[0]
                    or (prologue_end and start > prologue_end.start())):
                raise Unsupported('unsupported mock-provider include')
        elif raw not in MOCK_UNDEFS:
            raise Unsupported('unsupported mock-provider directive')
    code = DIRECTIVE.sub(lambda m: blank(m[0]), code)
    if '#' in code:
        raise Unsupported('unrecognized mock-provider directive')
    if includes:
        if len(includes) != 1:
            raise Unsupported('duplicate HealthStatus fragment include')
        start, end = includes[0]
        if not any(text[d.start():d.end()] == '#undef C2_UNSUPPORTED_CALLBACK\n'
                   and d.end() <= start and not text[d.end():start].strip()
                   for d in directive_list):
            raise Unsupported('misplaced HealthStatus fragment include')
        if SOURCE_CONTEXT.search(code):
            raise Unsupported('source-location construct in split mock provider')
        if read is None:
            raise Unsupported('HealthStatus fragment requires repository source')
        try:
            fragment = read(HEALTH_FRAGMENT)
        except (FileNotFoundError, KeyError) as error:
            raise Unsupported('missing HealthStatus fragment') from error
        fragment_code = lex(fragment, None)
        if (not fragment.endswith('\n') or '#' in fragment_code
                or SOURCE_CONTEXT.search(fragment_code)):
            raise Unsupported('unsupported directive or source context in HealthStatus fragment')
        check_health_fragment(fragment, fragment_code)
        # Preserve the literal include as shared evidence, but parse declarations
        # in their original namespace and at their original position. Never
        # resolve another path or process directives from the fragment.
        text = text[:end]+fragment+text[end:]
        code = code[:end]+fragment_code+code[end:]
    spans = list(mock_spans(text, code))
    blocks = collect(text, spans, '@mock-context')
    if includes:
        first = bisect_right([s[1] for s in spans], end-1)
        last = first+len(HEALTH_DECLARATIONS)
        anchor = ('MockC2Channel', *HEALTH_DECLARATIONS, 'rich_instrumentation_report')
        # Check actual surrounding declarations, not just matching text that
        # could appear in comments or inside a different lexical owner.
        if (first == 0 or tuple(name for name, _, _, _ in spans[first-1:last+1])
                != tuple('mock:namespace.'+name for name in anchor)
                or not code[spans[first-1][2]:end].isspace()
                or not code[spans[last-1][2]:spans[last][1]].isspace()
                or not spans[last-1][2] <= end+len(fragment) <= spans[last][1]):
            raise Unsupported('misplaced HealthStatus fragment include')
    return blocks


def check_health_fragment(text, code):
    """Require complete declarations; the existing LF route is the only global."""
    spans = list(mock_spans(text, code))
    names = tuple(name for name, _, _, _ in spans)
    if len(names) != len(set(names)):
        raise Unsupported('duplicate HealthStatus fragment declaration')
    expected = tuple('mock:'+name for name in HEALTH_DECLARATIONS)
    if not set(expected) <= set(names):
        raise Unsupported('missing HealthStatus implementation in fragment')
    # Scope digests deliberately omit sibling positions. Do not silently admit
    # or reorder top-level declarations here: classes can have static members.
    if names != expected:
        raise Unsupported('unexpected or reordered HealthStatus fragment declarations')
    last = 0
    for name, start, end, owners in spans:
        expected = r'\s*std::function<void\(\)> emit_lf;\s*' if name == 'mock:mock_emit_lf' else r'\s*'
        if owners or not re.fullmatch(expected, code[last:start]):
            raise Unsupported('unexpected namespace or shared state in HealthStatus fragment')
        last = end
    if code[last:].strip():
        raise Unsupported('unexpected trailing context in HealthStatus fragment')


def mock_spans(text, code):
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

    return walk(0, len(text), ())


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
