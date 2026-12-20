"""Source units for the flat, formatted private Ada C API specification."""
import re

from mel_native_scopes import Unsupported, collect, pairs, blank


PATH = 'ada/src/ams-mel_c_api.ads'
WORD = r'[A-Za-z][A-Za-z_0-9]*'
LEXEME = re.compile(r'--[^\n]*|"(?:""|[^"\n])*"|\'(?:[^\n])\'|"')


def blocks(text):
    def mask(match):
        if match[0] == '"':
            raise Unsupported('unterminated Ada string')
        return blank(match[0])

    code = LEXEME.sub(mask, text)
    header = re.match(r'(?:\s*with\s+[\w.]+;)*\s*(private\s+package\s+AMS\.MEL_C_API\s+is)\b', code, re.I)
    tail = re.search(r'\bend\s+AMS\.MEL_C_API\s*;\s*\Z', code, re.I)
    if not header or not tail:
        raise Unsupported('not the flat private Ada binding package')
    closing = pairs(code, '()')
    mark = re.compile(r'[();]|\b(?:end\s+record|record)\b', re.I)
    space = re.compile(r'\s*')
    pos, spans = header.end(), []
    while (start := space.match(code, pos).end()) < tail.start():
        pos, in_record = start, False
        while True:
            hit = mark.search(code, pos, tail.start())
            if not hit or hit[0] == ')':
                raise Unsupported('incomplete Ada declaration')
            pos = hit.end()
            token = hit[0].lower()
            if token == '(':
                pos = closing[hit.start()]+1
            elif token == ';' and not in_record:
                break
            elif token.startswith('end') and in_record:
                in_record = False
            elif token == 'record' and not in_record:
                in_record = True
            elif token != ';':
                raise Unsupported('unexpected Ada record boundary')
        declaration = code[start:pos]
        if re.match(r'pragma\s', declaration, re.I):
            continue                         # Shared package configuration.
        match = re.match(r'(?:type|subtype|function|procedure)\s+('+WORD+r')\b|('+WORD+r')\s*:\s*constant\b',
                         declaration, re.I)
        if not match:
            raise Unsupported('unrecognized Ada declaration: '+declaration[:60])
        spans.append(('ada-decl:'+(match[1] or match[2]).lower(), start, pos, header[1].lower()))
    return collect(text, spans, '@ada-decl-context', docs=LEXEME, comments=re.compile(r'--[^\n]*'))
