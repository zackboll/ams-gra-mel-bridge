"""Deterministic unittest sharding and fail-closed Bootstrap policy aggregation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
PATTERN = 'test_mel_*.py'
TIMINGS = Path(__file__).with_name('mel_policy_weights.json')
JOBS = {'policy-current', 'policy-ir', 'policy-mel', 'policy-controls'}
PASS = {'success', 'expected_failure'}
MAX_SHARDS = 8
MAX_LOCAL_WORKERS = 2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON member')
    return result


def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_object)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write('\n')


def git(root, *args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', str(root), *args])


def identity():
    require(git(ROOT, 'rev-parse', '--is-shallow-repository').strip() == b'false',
            'MEL policy qualification requires a full Git history')
    commit = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
    require(not os.environ.get('GITHUB_SHA') or os.environ['GITHUB_SHA'] == commit,
            'policy checkout differs from the workflow integration SHA')
    return dict(commit=commit, run=os.environ.get('GITHUB_RUN_ID', ''),
                attempt=os.environ.get('GITHUB_RUN_ATTEMPT', ''))


def leaves(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from leaves(item)
        else:
            yield item


def discover():
    loader = unittest.TestLoader()
    cases = list(leaves(loader.discover(str(ROOT / 'scripts'), pattern=PATTERN)))
    require(not loader.errors, '\n'.join(loader.errors))
    names = [case.id() for case in cases]
    require(names and len(set(names)) == len(names), 'empty or duplicate unittest inventory')
    return cases


def seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def plan(names, count, timings):
    require(names and len(names) == len(set(names)), 'empty or duplicate test inventory')
    require(1 <= count <= min(len(names), MAX_SHARDS), 'invalid shard count (would create empty shards)')
    require(isinstance(timings, dict) and all(seconds(value) and value > 0 for value in timings.values()),
            'invalid timing weights')
    known = [timings[name] for name in names if name in timings]
    fallback = max(1.0, statistics.median(known)) if known else 1.0
    weights = {name: timings.get(name, fallback) for name in names}
    bins = [[] for _ in range(count)]
    loads = [0.0] * count
    for name in sorted(names, key=lambda name: (-weights[name], name)):
        index = min(range(count), key=lambda i: (loads[i], len(bins[i]), i))
        bins[index].append(name)
        loads[index] += weights[name]
    validate_plan(names, bins, count)
    return bins, loads


def validate_plan(names, bins, count):
    require(len(bins) == count and all(bins), 'missing or empty shard assignment')
    assigned = [name for shard in bins for name in shard]
    require(len(assigned) == len(set(assigned)), 'duplicate shard assignment')
    require(set(assigned) == set(names), 'shard assignment does not match discovery')


class TimedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started = 0.0
        self.status = None
        self.rows = []

    def startTest(self, test):
        super().startTest(test)
        self.started = time.perf_counter()
        self.status = None

    def addSuccess(self, test):
        super().addSuccess(test)
        self.status = 'success'

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.status = 'expected_failure'

    def stopTest(self, test):
        self.rows.append(dict(id=test.id(), seconds=time.perf_counter()-self.started,
                              status=self.status or 'not_passed'))
        super().stopTest(test)


def rss_tree(pid):
    """Sample summed Linux RSS (includes shared pages per process)."""
    pending, seen, total = [pid], set(), 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        proc = Path('/proc') / str(pid)
        try:
            total += int((proc / 'statm').read_text().split()[1]) * os.sysconf('SC_PAGE_SIZE')
            for children in proc.glob('task/*/children'):
                try:
                    pending.extend(map(int, children.read_text().split()))
                except (FileNotFoundError, ProcessLookupError):
                    pass
        except (FileNotFoundError, ProcessLookupError):
            pass
    return total


def cpu_time():
    usage = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return sum(stat.ru_utime + stat.ru_stime for stat in usage)


def measured(action):
    done = threading.Event()
    samples = []

    def sample():
        peak = 0
        while not done.is_set():
            peak = max(peak, rss_tree(os.getpid()))
            done.wait(0.1)
        samples.append(peak)

    monitor = threading.Thread(target=sample) if sys.platform.startswith('linux') else None
    wall, cpu = time.perf_counter(), cpu_time()
    if monitor:
        monitor.start()
    try:
        result = action()
    finally:
        done.set()
        if monitor:
            monitor.join()
    wall, cpu = time.perf_counter()-wall, cpu_time()-cpu
    return result, dict(wall_seconds=wall, cpu_seconds=cpu, cpu_percent=100*cpu/wall,
                        peak_tree_rss_bytes=samples[0] if samples else None)


def expected(cases, count):
    names = [case.id() for case in cases]
    bins, loads = plan(names, count, read_json(TIMINGS))
    chosen = [set(shard) for shard in bins]
    # Keep discovery order within each shard so unittest's module/class
    # fixtures retain their normal lifetimes and run at most once per shard.
    return [[name for name in names if name in shard] for shard in chosen], loads


def run_shard(cases, bins, index, output):
    require(0 <= index < len(bins), 'invalid zero-based shard index')
    revision = identity()
    by_id = {case.id(): case for case in cases}
    selected = bins[index]
    suite = unittest.TestSuite(by_id[name] for name in selected)
    runner = unittest.TextTestRunner(verbosity=2, warnings='error', resultclass=TimedResult)
    result, metrics = measured(lambda: runner.run(suite))
    report = dict(schema=1, identity=revision, count=len(bins), index=index, assigned=selected,
                  rows=result.rows, unittest_ok=result.wasSuccessful(), tests_run=result.testsRun,
                  skipped=len(result.skipped), metrics=metrics)
    write_json(output, report)
    check_report(report, selected, len(bins), index, revision)


def check_report(report, selected, count, index, revision):
    prefix = f'shard {index}/{count}: '
    require(report['schema'] == 1 and report['identity'] == revision and
            type(report['count']) is int and report['count'] == count and
            type(report['index']) is int and report['index'] == index,
            prefix + 'inconsistent report identity')
    require(selected and report['assigned'] == selected, prefix + 'inconsistent assignment')
    require([row['id'] for row in report['rows']] == selected and
            report['tests_run'] == len(selected), prefix + 'incomplete or duplicate execution inventory')
    require(report['unittest_ok'] is True and report['skipped'] == 0 and
            all(row['status'] in PASS and seconds(row['seconds']) for row in report['rows']),
            prefix + 'failed, skipped, or invalid test execution')


def check_jobs(jobs):
    require(set(jobs) == JOBS, 'missing or unexpected policy job dependencies')
    for name in sorted(JOBS):
        require(jobs[name]['result'] == 'success', f'{name}: {jobs[name]["result"]}')


def aggregate(directory, bins, revision):
    count = len(bins)
    names = {f'mel-policy-{revision["attempt"]}-{index}' for index in range(count)}
    require({path.name for path in directory.iterdir()} == names, 'missing or unexpected shard artifacts')
    for index, selected in enumerate(bins):
        folder = directory / f'mel-policy-{revision["attempt"]}-{index}'
        require({path.name for path in folder.iterdir()} == {'report.json'}, 'unexpected shard artifact layout')
        check_report(read_json(folder / 'report.json'), selected, count, index, revision)
    print(f'Policy inventory verified: {sum(map(len, bins))} tests in {count} shards.')


def local_revision():
    revision = identity()
    guidance = ('commit or stash changes (including untracked inputs), or run '
                'make test-policy MEL_POLICY_WORKERS=1')
    status = git(ROOT, 'status', '--porcelain=v1', '--untracked-files=all', '--ignore-submodules=none')
    require(not status, f'local parallel MEL policy requires a clean committed checkout; {guidance}')
    # Git status can hide edits to skip-worktree or assume-unchanged paths.
    entries = git(ROOT, 'ls-files', '-v', '-z').split(b'\0')
    require(not any(entry[:1] == b'S' or entry[:1].islower() for entry in entries),
            'local parallel MEL policy requires a full checkout without skip-worktree or '
            'assume-unchanged paths; use a fresh full checkout or run make test-policy MEL_POLICY_WORKERS=1')
    return revision


def checkout(source, target, commit):
    """Check out the pinned commit with private index and object writes."""
    subprocess.run(['git', 'clone', '--quiet', '--shared', '--no-checkout', str(source), str(target)], check=True)
    git(target, 'checkout', '--quiet', '--detach', commit)


def local(workers, output):
    require(1 <= workers <= MAX_LOCAL_WORKERS, 'local MEL workers must be 1 or 2')
    revision = local_revision() if workers > 1 else identity()
    cases = discover()
    if workers == 1:
        run_shard(cases, expected(cases, 1)[0], 0, output)
        return
    bins, _ = expected(cases, workers)
    with tempfile.TemporaryDirectory(prefix='mel-policy-') as temporary:
        top = Path(temporary)

        def worker(index):
            repo, temp = top / f'repo-{index}', top / f'tmp-{index}'
            report = top / f'shard-{index}.json'
            checkout(ROOT, repo, revision['commit'])
            temp.mkdir()
            return subprocess.run([sys.executable, '-W', 'error', 'scripts/mel_policy.py', 'run',
                                   '--count', str(workers), '--index', str(index), '--output', str(report)],
                                  cwd=repo, env={**os.environ, 'TMPDIR': str(temp)}).returncode

        with ThreadPoolExecutor(max_workers=workers) as pool:
            codes = list(pool.map(worker, range(workers)))
        require(codes == [0] * workers, f'local MEL shard exit codes: {codes}')
        reports = [read_json(top / f'shard-{index}.json') for index in range(workers)]
        for index, report in enumerate(reports):
            check_report(report, bins[index], workers, index, revision)
        write_json(output, dict(schema=1, identity=revision, reports=reports))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'run', 'aggregate'):
        cmd = commands.add_parser(name)
        cmd.add_argument('--count', type=int, required=True)
        if name == 'run':
            cmd.add_argument('--index', type=int, required=True)
            cmd.add_argument('--output', type=Path, required=True)
        if name == 'aggregate':
            cmd.add_argument('--directory', type=Path, required=True)
    commands.add_parser('check-jobs')
    commands.add_parser('local-preflight')
    cmd = commands.add_parser('local')
    cmd.add_argument('--workers', type=int, required=True)
    cmd.add_argument('--output', type=Path, required=True)
    cmd = commands.add_parser('measure')
    cmd.add_argument('--output', type=Path, required=True)
    cmd.add_argument('argv', nargs='+')
    args = parser.parse_args()
    try:
        if args.command == 'check-jobs':
            check_jobs(json.loads(os.environ['POLICY_NEEDS'], object_pairs_hook=unique_object))
        elif args.command == 'local-preflight':
            local_revision()
        elif args.command == 'local':
            local(args.workers, args.output)
        elif args.command == 'measure':
            code, metrics = measured(lambda: subprocess.call(args.argv))
            write_json(args.output, dict(exit_code=code, **metrics))
            return code if code >= 0 else 128-code
        else:
            revision = identity()
            cases = discover()
            bins, loads = expected(cases, args.count)
            if args.command == 'plan':
                print(json.dumps(dict(shards=bins, weights=loads), indent=2))
            elif args.command == 'run':
                run_shard(cases, bins, args.index, args.output)
            else:
                aggregate(args.directory, bins, revision)
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f'MEL policy: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
