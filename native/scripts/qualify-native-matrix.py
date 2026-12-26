#!/usr/bin/env python3
"""Run the QA-012 full native matrix serially, retaining resumable evidence."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time


PROFILES = (
    ('debug', 'Debug', '', '-g'),
    ('release', 'Release', '', '-g'),
    ('asan', 'Debug', 'address', '-O0 -g1'),
    ('ubsan', 'Debug', 'undefined', '-O0 -g1'),
    ('asan-ubsan', 'Debug', 'address,undefined', '-O0 -g1'),
    ('tsan', 'Debug', 'thread', '-O0 -g1'),
    ('tsan-o1', 'Debug', 'thread', '-O1 -g1'),
)
COMPILERS = {'gcc': ('/usr/bin/gcc-14', '/usr/bin/g++-14'),
             'clang': ('/usr/bin/clang-19', '/usr/bin/clang++-19')}
SAN_ENV = ('ASAN_OPTIONS=detect_leaks=1:halt_on_error=1',
           'UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1',
           'TSAN_OPTIONS=halt_on_error=1')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_json(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def inventory(path, build, source):
    """Compare commands and properties, not only the registration names."""
    tests = json.loads(path.read_text(encoding='utf-8'))['tests']
    roots = sorted(((str(build), '$BUILD'), (str(source), '$SOURCE')), reverse=True)

    def normalize(value):
        if isinstance(value, str):
            prefix = ''
            if '=' in value:
                key, _, rest = value.partition('=')
                if rest.startswith('/'):
                    prefix, value = key + '=', rest
            for root, token in roots:
                if value == root or value.startswith(root + '/'):
                    return prefix + token + value[len(root):]
            return prefix + value
        if isinstance(value, list):
            return [normalize(item) for item in value]
        if isinstance(value, dict):
            return {key: normalize(item) for key, item in value.items()}
        return value

    registrations = {}
    for entry in tests:
        name = entry['name']
        require(name and name not in registrations, f'invalid or duplicate test: {name}')
        require(entry.get('command'), f'CTest has no runnable command for {name}')
        properties = sorted(entry.get('properties', []), key=lambda prop: prop['name'])
        registrations[name] = normalize([entry['command'], properties])
    require(registrations, 'empty CTest inventory')
    return registrations


def sanity(dir_path, family, sanitizer, flags):
    if not sanitizer:
        return
    commands = json.loads((dir_path / 'compile_commands.json').read_text(encoding='utf-8'))
    require(commands, 'empty compile database')
    for command in commands:
        args = shlex.split(command['command'])
        required = {f'-fsanitize={sanitizer}', '-fno-omit-frame-pointer',
                    '-fno-sanitize-recover=all', *shlex.split(flags)}
        require(required.issubset(args), f'missing {family} instrumentation in {command["file"]}')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class Matrix:
    def __init__(self, args):
        self.source = args.source.resolve(strict=True)
        self.out = args.output.resolve()
        require(not any(char in str(self.out) for char in (',', '\n')), 'invalid build output path')
        self.out.mkdir(parents=True, exist_ok=True)
        self.jobs = str(args.jobs)
        self.test_jobs = str(args.test_jobs)
        self.env = dict(os.environ, LC_ALL='C', PYTHONDONTWRITEBYTECODE='1')
        for var in ('CC', 'CXX', 'LD_LIBRARY_PATH', 'LD_RUN_PATH', 'LD_PRELOAD', 'CFLAGS', 'CXXFLAGS',
                    'LDFLAGS', 'ASAN_OPTIONS', 'LSAN_OPTIONS', 'UBSAN_OPTIONS', 'TSAN_OPTIONS',
                    'CTEST_PARALLEL_LEVEL', 'CMAKE_BUILD_PARALLEL_LEVEL', 'CMAKE_GENERATOR'):
            self.env.pop(var, None)
        validator = Path(__file__).with_name('validate-sanitizer-results.py').resolve(strict=True)
        self.validator = validator
        self.commit = args.commit
        self.verify_source()
        self.cg = Path('/sys/fs/cgroup' + Path('/proc/self/cgroup').read_text().strip().split('::', 1)[1])
        self.identity = {
            'commit': self.commit, 'tree': self.git('rev-parse', 'HEAD^{tree}'),
            'paths': dict(line.split('\t')[::-1] for line in
                          self.git('ls-tree', 'HEAD', 'native/CMakeLists.txt', 'Makefile').splitlines()),
            'native': {path: self.git('rev-parse', 'HEAD:native' + path)
                       for path in ('', '/src', '/include', '/tests', '/vendor')},
            'kernel': platform.uname()._asdict(), 'jobs': self.jobs, 'test_jobs': self.test_jobs,
            'runner_sha256': digest(Path(__file__)), 'validator_sha256': digest(validator),
            'sanitizer_env': list(SAN_ENV),
        }
        tools = [tool for pair in COMPILERS.values() for tool in pair]
        tools += ['cmake', 'ctest', 'ninja', 'ld', 'ldd', 'setarch', 'readelf']
        self.identity['tools'] = {}
        for tool in tools:
            path = Path(shutil.which(tool, path=self.env['PATH'])).resolve(strict=True)
            self.identity['tools'][tool] = {'path': str(path), 'sha256': digest(path),
                                           'version': self.capture([tool, '--version'])}
        runtimes = [Path(self.capture([COMPILERS['gcc'][1], f'-print-file-name={name}'])).resolve(strict=True)
                    for name in ('libstdc++.so', 'libc.so.6', 'libasan.so', 'libubsan.so', 'liblsan.so', 'libtsan.so')]
        clang_rt = Path(self.capture([COMPILERS['clang'][1], '-print-resource-dir'])) / 'lib/linux'
        for name in ('asan', 'lsan', 'ubsan', 'tsan'):
            matches = sorted(clang_rt.glob(f'libclang_rt.*{name}*x86_64*'))
            require(matches, f'no Clang {name} runtime in {clang_rt}')
            runtimes.extend(matches)
        self.identity['runtime_sha256'] = {str(lib): digest(lib) for lib in runtimes}
        identity = self.out / 'identity.json'
        if identity.exists():
            require(json.loads(identity.read_text(encoding='utf-8')) == self.identity,
                    'campaign inputs changed; preserve this evidence and use a new output directory')
        else:
            write_json(identity, self.identity)

    def capture(self, argv):
        return subprocess.check_output(argv, cwd=self.source, env=self.env, text=True).strip()

    def git(self, *args):
        return self.capture(['git', *args])

    def verify_source(self):
        require(self.git('rev-parse', 'HEAD') == self.commit and not self.git('status', '--porcelain'),
                'frozen source no longer matches the expected clean commit')

    def run(self, stem, argv):
        # Each attempt has a new log. An interrupted command leaves no completion
        # status, and the next attempt can reuse its incomplete Ninja tree.
        with stem.with_suffix('.log').open('x', encoding='utf-8') as log:
            log.write(shlex.join(map(str, argv)) + '\n')
            log.flush()
            rc = subprocess.run(argv, cwd=self.source, env=self.env, stdout=log,
                                stderr=subprocess.STDOUT, check=False).returncode
        write_json(stem.with_suffix('.status'), rc)
        print(f'{stem.parent.parent.name}/{stem.name} rc={rc}', flush=True)
        return rc

    def lane(self, family, profile):
        variant, kind, san, flags = profile
        lane = self.out / f'{family}-{variant}'
        lane.mkdir(exist_ok=True)
        done = lane / 'result.json'
        if done.exists():
            result = json.loads(done.read_text(encoding='utf-8'))
            for relative, sha in result['evidence'].items():
                require(digest(lane / relative) == sha, f'completed evidence changed: {lane / relative}')
            print(f'{lane.name}: retained completed result ({result["state"]})', flush=True)
            return result['state']
        attempts = sorted(lane.glob('attempt-*'))
        for previous in reversed(attempts):
            raw_status = previous / 'ctest.status'
            if raw_status.is_file():
                # CTest finished before the supervisor was interrupted. Never
                # replace this original result with a second execution.
                result = {'state': 'BLOCKED', 'ctest_rc': json.loads(raw_status.read_text()),
                          'attempt': previous.name, 'metrics': None,
                          'error': 'supervisor interrupted after CTest; validate retained evidence manually',
                          'evidence': {str(p.relative_to(lane)): digest(p) for p in sorted(previous.iterdir())}}
                write_json(done, result)
                return result['state']
        attempt = lane / f'attempt-{len(attempts) + 1:02}'
        attempt.mkdir()
        build = lane / 'build'
        start = time.monotonic()
        rc = None
        state = 'BLOCKED'
        error = None
        with (self.cg / 'memory.peak').open('r+') as peak:
            peak.write('0\n')
            peak.flush()
            events = (self.cg / 'memory.events').read_text()
            try:
                self.verify_source()
                cc, cxx = COMPILERS[family]
                options = [f'-DCMAKE_C_COMPILER={cc}', f'-DCMAKE_CXX_COMPILER={cxx}',
                           f'-DCMAKE_BUILD_TYPE={kind}', '-DAMS_MEL_BUILD_TESTS=ON',
                           f'-DAMS_MEL_TEST_SANITIZER={san}', f'-DCMAKE_C_FLAGS_DEBUG={flags}',
                           f'-DCMAKE_CXX_FLAGS_DEBUG={flags}', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON']
                for name, command in (
                        ('configure', ['cmake', '-S', self.source / 'native', '-B', build, '-G', 'Ninja', *options]),
                        ('build', ['cmake', '--build', build, '-j', self.jobs]),
                        ('link-commands', ['ninja', '-C', build, '-t', 'commands']),
                ):
                    require(self.run(attempt / name, command) == 0, f'{name} failed')
                for name in ('CMakeCache.txt', 'compile_commands.json'):
                    shutil.copyfile(build / name, attempt / name)
                sanity(build, family, san, flags)
                registrations = attempt / 'ctest-inventory.json'
                registrations.write_text(self.capture(['ctest', '--test-dir', build, '--show-only=json-v1']) + '\n',
                                         encoding='utf-8')
                tests = inventory(registrations, build, self.source)
                targets = sorted(re.findall(r'^([^:\n]+): (?:C|CXX)_EXECUTABLE_LINKER[^\n]*',
                                            self.capture(['ninja', '-C', build, '-t', 'targets', 'all']), re.M))
                require(targets and len(targets) == len(set(targets)), 'missing or duplicate executable targets')
                require(all((build / name).is_file() and os.access(build / name, os.X_OK) for name in targets),
                        'missing or non-executable built target')
                write_json(attempt / 'executables.json', targets)
                reference = self.out / 'expected-inventory.json'
                ident = {'executables': targets, 'registrations': tests}
                if not reference.exists():
                    require(lane.name == 'gcc-debug', 'reference inventory unavailable; build GCC Debug first')
                    write_json(reference, ident)
                require(json.loads(reference.read_text(encoding='utf-8')) == ident, 'lane inventory differs from GCC Debug')
                providers = sorted((build / 'test-providers').glob('*.so'))
                require(providers, 'missing mock providers')
                files = [build / 'lib/libams_mel_c.so.0', *providers, *(build / name for name in targets)]
                write_json(attempt / 'artifacts.json', {str(path.relative_to(build)): digest(path) for path in files})
                launcher = ['setarch', platform.machine(), '-R'] if san == 'thread' or 'address' in san else []
                if san:
                    launcher += ['env', *SAN_ENV]
                junit = attempt / 'ctest.xml'
                rc = self.run(attempt / 'ctest', [*launcher, 'ctest', '--test-dir', build, '--no-tests=error',
                                                 '--output-on-failure', '-j', self.test_jobs, '--output-junit', junit])
                last = build / 'Testing/Temporary/LastTest.log'
                if last.is_file():
                    shutil.copyfile(last, attempt / 'LastTest.log')
                mode = 'full-evidence' if san else 'required'
                require(self.run(attempt / 'validation', [sys.executable, '-I', self.validator, registrations,
                                                          '.*', junit, str(rc), mode]) == 0,
                        'CTest evidence failed validation')
                self.verify_source()
                state = 'PASS' if rc == 0 else 'FAILED_REVIEW_REQUIRED'
            except (ValueError, OSError, subprocess.CalledProcessError, KeyError) as exc:
                error = str(exc)
                print(f'{lane.name}: {error}', flush=True)
            peak.seek(0)
            metrics = {'elapsed_seconds': round(time.monotonic() - start, 3),
                       'cgroup_peak_bytes': int(peak.read()), 'memory_events_before': events,
                       'memory_events_after': (self.cg / 'memory.events').read_text()}
        result = {'state': state, 'ctest_rc': rc, 'attempt': attempt.name, 'metrics': metrics,
                  'error': error, 'evidence': {str(p.relative_to(lane)): digest(p) for p in sorted(attempt.iterdir())}}
        write_json(done, result)
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('commit', help='full SHA of the frozen source commit')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--test-jobs', type=int, default=3)
    args = parser.parse_args()
    require(1 <= args.jobs <= 6 and 1 <= args.test_jobs <= 6, 'job counts must be between one and six')
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        matrix = Matrix(args)
        results = {f'{family}-{profile[0]}': matrix.lane(family, profile)
                   for family in COMPILERS for profile in PROFILES}
        matrix.verify_source()
        write_json(matrix.out / 'matrix-result.json', results)
    return 1 if 'BLOCKED' in results.values() else 8 if 'FAILED_REVIEW_REQUIRED' in results.values() else 0


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    status = 1
    try:
        status = main()
    except SystemExit as exc:
        status = exc.code
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
    finally:
        print(f'NATIVE-QA-012-MATRIX-COMPLETE rc={status}', flush=True)
    sys.exit(status)
