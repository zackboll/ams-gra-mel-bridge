"""Lexical test registration evidence; never configure or execute CMake."""
from collections import defaultdict
from dataclasses import dataclass, field
import re


class Unsupported(ValueError):
    """Not a recognized command stream or registration form."""


ATOM = re.compile(r'"(?:\\[\s\S]|[^"\\])*"|\\[\s\S]|[^\s()#"\\]+')
COMMAND = re.compile(r'([A-Za-z_]\w*)\s*\(')
BRACKET = re.compile(r'\[=*\[')
SKIP = re.compile(r'(?:\s+|#[^\n]*)*')
TARGET = re.compile(r'(?:test|mock)_[A-Za-z0-9_]+\Z')
TEST = re.compile(r'(?:[A-Za-z0-9_.:+-]|\$\{[A-Za-z_]\w*\})+\Z')
TARGET_COMMANDS = frozenset({
    'add_executable', 'add_library', 'add_dependencies', 'ams_mel_warnings',
    'set_target_properties', 'target_compile_definitions', 'target_compile_features',
    'target_compile_options', 'target_include_directories', 'target_link_libraries',
    'target_link_options',
})
OPEN = {'if': 'endif', 'foreach': 'endforeach', 'function': 'endfunction',
        'while': 'endwhile', 'macro': 'endmacro', 'block': 'endblock'}
PATH = 'native/CMakeLists.txt'
REGISTRATION_INCLUDES = ('tests/cmake/rf.cmake', 'tests/cmake/ir.cmake')
REGISTRATION_PATHS = tuple('native/'+path for path in REGISTRATION_INCLUDES)


@dataclass
class Frame:
    kind: str
    arms: list[str]
    occurrence: int
    headers: list[int] = field(default_factory=list)
    shared: bool = False
    scoped: bool = False


def commands(text):
    """Yield complete commands and argument tokens with their source spans."""
    # The checked dialect does not use bracket arguments/comments or line
    # continuation outside strings. Do not mistake their contents for commands.
    if BRACKET.search(text) or re.search(r'\\\n', text):
        raise Unsupported('bracket syntax or CMake line continuation')
    pos = 0
    while (start := SKIP.match(text, pos).end()) < len(text):
        command = COMMAND.match(text, start)
        if not command:
            raise Unsupported('unrecognized CMake command')
        args, depth, pos = [], 1, command.end()
        while depth:
            pos = SKIP.match(text, pos).end()
            token = text[pos:pos+1]
            if token in ('(', ')'):
                depth += 1 if token == '(' else -1
                pos += 1
                if depth:
                    args.append(token)
            else:
                atom = ATOM.match(text, pos)
                if not atom:
                    raise Unsupported('unterminated CMake argument list')
                args.append(atom[0])
                pos = atom.end()
        yield command[1].lower(), args, start, pos


def registration_source(text, read):
    """Reconstitute the reviewed command stream at the two literal include sites.

    Keep the include commands themselves in the shared checkpoint. Never
    follow arbitrary paths or evaluate CMake expressions here.
    """
    seen, pieces, previous = [], [], 0
    for command, args, _, end in commands(text):
        if command != 'include' or not args or args[0] not in REGISTRATION_INCLUDES:
            continue
        if len(args) != 1 or args[0] in seen:
            raise Unsupported('invalid or duplicate registration include: '+args[0])
        if read is None:
            raise Unsupported('registration includes require repository source')
        seen.append(args[0])
        fragment = read('native/'+args[0])
        # Includes introduce CMake list-file context, but not directory scope.
        # Only registration commands/control groups may move, and their
        # arguments must not use list-file context to resolve differently.
        if (blocks(fragment)['@cmake-context'] != [((), '')]
                or re.search(r'CMAKE_(?:CURRENT_(?:FUNCTION_)?LIST|PARENT_LIST)_', fragment)):
            raise Unsupported('non-registration context in '+args[0])
        pieces.extend((text[previous:end], '\n'+fragment+'\n'))
        previous = end
    if seen and tuple(seen) != REGISTRATION_INCLUDES:
        raise Unsupported('missing or reordered registration includes')
    return ''.join((*pieces, text[previous:]))


def blocks(text):
    groups, residue, stack = defaultdict(list), [], []
    counts, targets, tests = defaultdict(int), set(), defaultdict(list)
    # Invocation order across shared commands is reviewed separately. The
    # local units carry their control arms, including the identity of repeated
    # blocks. Loop bodies also keep the exact case list in the active header.
    census = []
    for command, args, start, end in commands(text):
        raw = text[start:end]
        context = tuple((frame.kind, tuple(frame.arms), frame.occurrence) for frame in stack)
        owner = None
        if command in OPEN:
            key = context, raw
            counts[key] += 1
            stack.append(Frame(command, [raw], counts[key], [len(residue)]))
            residue.append(raw)
            continue
        elif command in OPEN.values():
            if not stack or OPEN[stack[-1].kind] != command or args:
                raise Unsupported('mismatched CMake block end')
            frame = stack.pop()
            if not frame.shared and frame.scoped:
                for index in frame.headers:
                    residue[index] = ''
                continue
        elif command in ('else', 'elseif'):
            if (not stack or stack[-1].kind != 'if' or
                    any(re.match(r'else\s*\(', a, re.I) for a in stack[-1].arms)):
                raise Unsupported('mismatched CMake conditional arm')
            stack[-1].arms.append(raw)
            stack[-1].headers.append(len(residue))
            residue.append(raw)
            continue
        elif command in TARGET_COMMANDS and args and TARGET.fullmatch(args[0]):
            if command in ('add_executable', 'add_library'):
                if args[0] in targets:
                    raise Unsupported('duplicate test target '+args[0])
                targets.add(args[0])
            if command != 'set_target_properties' or args[1:2] == ['PROPERTIES']:
                owner = 'target.'+args[0]
        elif command == 'add_test' and len(args) >= 4 and args[0] == 'NAME' and args[2] == 'COMMAND' and TEST.fullmatch(args[1]):
            # The same template may be used by separate loops with distinct
            # case lists; all such registrations form one ordered evidence unit.
            key = tuple((kind, arms) for kind, arms, _ in context)
            if key in tests[args[1]]:
                raise Unsupported('duplicate CMake test registration '+args[1])
            tests[args[1]].append(key)
            owner = 'test.'+args[1]
        elif command == 'set_tests_properties' and args[1:2] == ['PROPERTIES'] and TEST.fullmatch(args[0]):
            owner = 'test.'+args[0]
        # Keep user functions (and their registrations) in the shared scope:
        # the effects depend on call sites, not just the function definition.
        if owner and not any(frame.kind in ('function', 'macro') for frame in stack):
            groups['cmake.'+owner].append(((context, tuple(census)), raw))
            for frame in stack:
                frame.scoped = True
        else:
            residue.append(raw)
            for frame in stack:
                frame.shared = True
            if command == 'get_property' and 'BUILDSYSTEM_TARGETS' in args:
                census.append(raw)
    if stack:
        raise Unsupported('unclosed CMake block')
    groups['@cmake-context'] = [((), raw) for raw in residue if raw] or [((), '')]
    return groups
