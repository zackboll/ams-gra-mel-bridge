"""Offline source checkpoints. Split only recognizable declarations, seal the residue."""
import ast
from collections import defaultdict
import json
from pathlib import Path
import re

from mel_inventory import DOC, LANGS, ROOT, load, require, sha


def python_units(text):
    tree = ast.parse(text)
    for node in tree.body:
        owner = ''
        members = [node]
        if isinstance(node, ast.ClassDef):
            owner = node.name + '.'
            members = node.body
        for fn in members:
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield owner + fn.name, min(d.lineno for d in [fn, *fn.decorator_list]), fn.end_lineno


def ada_units(text):
    end = 0
    starts = list(re.finditer(r'^( *)(?:overriding )?(?:function|procedure) (\w+)\b', text, re.M | re.I))
    for i, match in enumerate(starts):
        if match.start() < end:
            continue
        # A forward declaration has no named end. Never swallow its siblings
        # while looking for the corresponding body (RF C2 Raw_Pointing).
        stop = next((m.start() for m in starts[i+1:] if len(m[1]) <= len(match[1])), len(text))
        close = re.compile('^'+match[1]+r'end '+match[2]+r';[ \t]*$', re.M | re.I).search(text, match.end(), stop)
        if close:
            end = close.end()
            yield match[2].lower(), 1+text.count('\n', 0, match.start()), 1+text.count('\n', 0, end)


def brace_units(text, rust):
    # Keep complex signatures, macros and unbalanced constructs in the file guard.
    token = r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\\n])\''
    code = re.sub(token, lambda m: re.sub('[^\n]', ' ', m[0]), text)
    prefix = (r'^[ \t]*(?:pub(?:\(\w+\))? +)?(?:unsafe +)?(?:async +)?fn +'
              if rust else r'^(?!return\b)[\w:*&<> ,\t]+[ *&]')
    end = 0
    for match in re.finditer(prefix+r'(\w+)\s*\([^;{}]*\)[^;{}]*\{', code, re.M):
        if match.start() < end or match[1] in ('if', 'while', 'for', 'switch', 'catch'):
            continue
        depth = 1
        for brace in re.compile('[{}]').finditer(code, match.end()):
            depth += 1 if brace[0] == '{' else -1
            if not depth:
                end = brace.end()
                if not code[end:].partition('\n')[0].strip():
                    start = 1+text.count('\n', 0, match.start())
                    if rust:
                        # Attributes such as #[test] and #[cfg] belong to the item.
                        for line in reversed(text[:match.start()].splitlines()):
                            if not line.strip().startswith('#['):
                                break
                            start -= 1
                    yield match[1], start, 1+text.count('\n', 0, end)
                break


def fragments(path, text):
    suffix = Path(path).suffix
    if suffix == '.py':
        spans = python_units(text)
    elif suffix == '.adb':
        spans = ada_units(text)
    elif suffix in ('.cpp', '.c', '.rs', '.hpp'):
        spans = brace_units(text, suffix == '.rs')
    else:
        return {'file': text}
    lines = text.splitlines(keepends=True)
    blocks = defaultdict(list)
    for name, start, end in spans:
        blocks[name].extend(lines[start-1:end])
        lines[start-1:end] = [''] * (end-start+1)
    blocks['@context'] = [line for line in lines if line.strip()]
    return {name: ''.join(body) for name, body in blocks.items()}


def units(path, text):
    return {name: sha(body.encode()) for name, body in fragments(path, text).items()}


def freeze(root):
    result = {}
    for lang in LANGS:
        for path, digest in load(root / DOC / lang / 'review.json')['sources'].items():
            require(sha((root / path).read_bytes()) == digest, 'not the frozen source: '+path)
            result[path] = units(path, (root / path).read_text())
    return result


def validate(sources, expected, replacements):
    for (path, name), digest in replacements.items():
        expected.setdefault(path, {})[name] = digest
    stale = []
    for path, checks in expected.items():
        actual = units(path, sources.read(path))
        for name, digest in checks.items():
            if actual.get(name) != digest:
                stale.append(f'{path}#{name}: {actual.get(name, "absent")}')
    require(not stale, 'source requires review:\n'+'\n'.join(stale))


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--freeze']:
        print(json.dumps(freeze(ROOT), indent=2, sort_keys=True))
    else:
        for path in sys.argv[1:]:
            for name, digest in sorted(units(path, (ROOT / path).read_text()).items()):
                print(f'{path}#{name}: {digest}')
