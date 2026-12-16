"""Replay the MEL-PARALLEL-001 R1 independent-review controls in disposable worktrees.

Each control is one ordinary commit on a detached worktree of a committed
candidate. The worktree's own standalone coverage validator and history-aware
delta checker run unmodified against ``--base``. Writes ``controls.json`` and
per-validator logs to a fresh output directory. Exits nonzero unless every
negative control is rejected for its intended reason by *both* validators and
the positive control is accepted by both.
"""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from mel_abi_migration import checkpoint
from mel_inventory import ROOT, require
from mel_rust_abi import PATH, PREFIX, Inventory
from mel_scopes import fragments, units

NOTE = 'docs/mel-parallel-001-abi-declaration-evidence.md'
TASK = 'docs/coverage/changes/rust/ir/mel-parallel-001-r1-control.json'
MODE, MODE_TEST = 'rust/ams-mel-ir/src/ir_mode.rs', 'rust/ams-mel/tests/ir_mode.rs'
MODE_UNIT = 'every_published_state_and_mode_including_standby_unused'
MODE_KEY = 'ir:operation:ams::iface::irmel::C2Channel::send(ModeCmd)'
PRIMARY, CONSTANT = 'ams_mel_ir_c2_submit_mode', 'AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED'
ADMIN, C2 = 'ams_mel_rf_admin_get_provider_version', 'ams_mel_rf_c2_get_provider_version'
VERSION = 'rfmel-ada-001-provider-version'
VERSION_IDS = {ADMIN: 'AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const',
               C2: 'C2MEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const'}


def run(root, *args, env=None):
    return subprocess.run(args, cwd=root, env=env, text=True, capture_output=True, check=False)


def git(root, *args):
    result = run(root, 'git', '-c', 'commit.gpgsign=false', '-c', 'advice.detachedHead=false',
                 '-c', 'user.name=MEL R1 control', '-c', 'user.email=mel-r1@example.invalid', *args)
    require(result.returncode == 0, 'git '+' '.join(args)+' failed: '+result.stderr)
    return result.stdout.strip()


def edit(root, path, before, after):
    text = (root / path).read_text()
    require(text.count(before) == 1, 'control anchor changed: '+path)
    (root / path).write_text(text.replace(before, after))


def save(root, name, changes, sources):
    (root / TASK).parent.mkdir(parents=True, exist_ok=True)
    (root / TASK).write_text(json.dumps(dict(
        task=Path(TASK).stem, evidence=NOTE, changes=changes, sources=sources,
        reason='Disposable independent-review control '+name+'; never merged.',
        qualification='Offline validator replay only; no coverage credit or runtime claim.'), indent=2)+'\n')


def declaration(index, name, affected, predecessors=('baseline',)):
    return dict(path=PATH, unit=PREFIX+name, affected=sorted(affected), predecessors=list(predecessors),
                **checkpoint(index, name))


def append_block(block):
    def apply(root, name):
        with open(root / PATH, 'a') as stream:
            stream.write('\n'+block+'\n')
    return apply


def swap(root, name):
    edit(root, PATH, '    pub fn '+ADMIN+'(\n', '    #[link_name = "'+C2+'"]\n    pub fn '+ADMIN+'(\n')
    edit(root, PATH, '    pub fn '+C2+'(\n', '    #[link_name = "'+ADMIN+'"]\n    pub fn '+C2+'(\n')
    index = Inventory((root / PATH).read_text())
    require(index.exports == Inventory(git(root, 'show', 'HEAD:'+PATH)).exports,
            'the exchange must preserve the export set')
    # Correct live predecessor and every previously affected ID.
    save(root, name, [], [declaration(index, n, [VERSION_IDS[n]], [VERSION]) for n in (ADMIN, C2)])


def mode(kind):
    """Direct constant inside submit_mode; refresh the whole-file checkpoint."""
    def apply(root, name):
        anchor = '        let command = command.to_raw()?;\n'
        edit(root, MODE, anchor, anchor+'        let _ = sys::'+CONSTANT+';\n')
        text = (root / MODE).read_text()
        require(set(fragments(MODE, text)) == {'file'}, 'control requires the whole-file fallback')
        row = json.loads((root / 'docs/coverage/rust/ir.json').read_text())[MODE_KEY]
        sources = [dict(path=MODE, unit='file', sha256=units(MODE, text)['file'], affected=[MODE_KEY],
                        predecessors=['baseline']),
                   dict(path=MODE_TEST, unit=MODE_UNIT, affected=[MODE_KEY], predecessors=['baseline'],
                        sha256=units(MODE_TEST, (root / MODE_TEST).read_text())[MODE_UNIT])]
        # Independent of the checker: every `sys::NAME` spelled in the file.
        code = re.sub(r'//[^\n]*|"(?:\\.|[^"\\])*"', ' ', text)
        every = set(re.findall(r'\bsys::([A-Za-z_]\w*)', code)) | {PRIMARY}
        roots = {'primary-only': {PRIMARY}, 'missing-dependency': every - {CONSTANT}}.get(kind, every)
        index = Inventory((root / PATH).read_text())
        stale = Inventory(re.sub(r'(pub const '+CONSTANT+r': u32 = )(\d+);',
                                 lambda m: m[1]+str(int(m[2])+100)+';', (root / PATH).read_text()))
        for item in sorted(roots):
            review = declaration(stale if kind == 'stale-dependency' and item == CONSTANT else index,
                                 item, [MODE_KEY])
            sources.append(review)
        save(root, name, [dict(id=MODE_KEY, layer='rust', predecessors=['baseline'], proposed=row)], sources)
    return apply


# name: (finding, mutation, expected rejection, or None when both must accept)
CONTROLS = {
    'p1-empty-link': ('P1', append_block('#[link(name = "m")]\nextern "C" {}'),
                      r'unsupported empty foreign block'),
    'p1-cfg-attr-unsafe-empty-link': ('P1', append_block('#[cfg_attr(unix, link(name = "m"))]\nunsafe extern "C" {}'),
                                      r'unsupported empty foreign block'),
    'p2-primary-only': ('P2', mode('primary-only'), r'missing Rust ABI declaration scopes: .*\b'+CONSTANT+r'\b'),
    'p2-missing-dependency': ('P2', mode('missing-dependency'), r'missing Rust ABI declaration scopes: '+CONSTANT+'$'),
    'p2-stale-dependency': ('P2', mode('stale-dependency'),
                            r'Rust ABI declaration or dependencies require review: abi:'+CONSTANT+'$'),
    'p2-complete-whole-file': ('P2 positive', mode('complete'), None),
    'p3-link-name-swap': ('P3', swap, rf'Rust ABI import mismatch: {ADMIN} -> {C2}, {C2} -> {ADMIN}$'),
}


def validate(root, base):
    env = {k: v for k, v in os.environ.items()
           if k not in ('MEL_HEAD', 'MEL_BUILD', 'MEL_PR', 'GITHUB_EVENT_NAME', 'GITHUB_STEP_SUMMARY')}
    env['MEL_BASE'] = base
    yield 'coverage', run(root, 'python3', 'scripts/check_mel_api_coverage.py', env=env)
    yield 'delta', run(root, 'python3', 'scripts/mel_delta.py', env=env)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=lambda p: Path(p).resolve(), help='fresh output directory')
    parser.add_argument('--candidate', default='HEAD')
    parser.add_argument('--base', default='origin/main')
    parser.add_argument('--only', action='append', choices=sorted(CONTROLS))
    args = parser.parse_args()
    args.output.mkdir()
    candidate = git(ROOT, 'rev-parse', args.candidate+'^{commit}')
    base = git(ROOT, 'rev-parse', args.base+'^{commit}')
    results, unexpected = {}, []
    for name in args.only or CONTROLS:
        finding, mutate, expected = CONTROLS[name]
        root = args.output / name
        git(ROOT, 'worktree', 'add', '--detach', str(root), candidate)
        try:
            mutate(root, name)
            git(root, 'add', '-A')
            git(root, 'commit', '-qm', 'Independent-review control: '+name)
            outcome = dict(finding=finding, commit=git(root, 'rev-parse', 'HEAD'))
            for validator, result in validate(root, base):
                text = (result.stdout+result.stderr).rstrip()
                (args.output / f'{name}.{validator}.log').write_text(text+'\n')
                failure = re.findall(r'^MEL (?:coverage validation|transition check) failed: (.*)$', text, re.M)
                accepted = result.returncode == 0
                ok = accepted if expected is None else (
                    not accepted and bool(failure) and re.search(expected, failure[-1]) is not None)
                outcome[validator] = dict(accepted=accepted, reason=failure[-1] if failure else '', expected=ok)
                if not ok:
                    unexpected.append(name+'/'+validator)
            results[name] = outcome
            print(name, json.dumps({k: outcome[k] for k in ('coverage', 'delta')}), flush=True)
        finally:
            git(ROOT, 'worktree', 'remove', '--force', str(root))
    (args.output / 'controls.json').write_text(json.dumps(
        dict(candidate=candidate, base=base, controls=results, unexpected=unexpected), indent=2, sort_keys=True)+'\n')
    if unexpected:
        sys.exit('unexpected control outcomes: '+', '.join(unexpected))


if __name__ == '__main__':
    main()
