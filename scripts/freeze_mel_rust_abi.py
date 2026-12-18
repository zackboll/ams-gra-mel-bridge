"""Reproduce the MEL-PARALLEL-001 review artifact on the exact historical Git objects.

Writes a candidate to stdout only. Does not approve, overwrite or refresh evidence.
"""
import json
import subprocess

from mel_abi_migration import checkpoint, record_hash
from mel_inventory import ROOT, require, sha
from mel_rust_abi import PATH, PREFIX, Inventory, check_exports

BASE = '1d1a34d8815a4b21c59ce50851cc10ab8b49f385'
IR = '691c9fed7c5b0e5509395e6ac68c8f7a8e6be3f1'
RF = '517eff08f93248728842c2b0f324245a3e0edcd8'
PROFILE = 'ir:profile:Higher-bit-depth monochrome'
RF_ID = '|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const'
ACQUISITION = ('ams_mel_ir_stream_open_v2', 'ams_mel_ir_stream_receive_snapshot_v2',
               'AMS_MEL_IR_TIGHT_U8', 'AMS_MEL_IR_TIGHT_U16', 'AMS_MEL_IR_ORDER_LITTLE',
               'AMS_MEL_IR_ORDER_BIG', 'AMS_MEL_IR_ALIGN_FULL', 'AMS_MEL_IR_ALIGN_LSB', 'AMS_MEL_IR_ALIGN_MSB')


def blob(commit, path):
    return subprocess.check_output(['git', '-C', ROOT, 'show', f'{commit}:{path}'])


def snapshot(commit):
    raw = blob(commit, PATH)
    index = Inventory(raw.decode())
    check_exports(index, blob(commit, 'native/src/exports.map').decode())
    return index, dict(commit=commit, file_sha256=sha(raw), declarations=index.local)


def reproduce():
    live, baseline = snapshot(BASE)
    retired, snapshots, seen = {}, {}, {}
    reviewed = [
        (IR, 'ada/ir/irmel-ada-048', {PROFILE: ACQUISITION}),
        (RF, 'ada/rf/rfmel-ada-001-provider-version',
         {PROFILE: ACQUISITION, 'AdminMEL'+RF_ID: ['ams_mel_rf_admin_get_provider_version'],
          'C2MEL'+RF_ID: ['ams_mel_rf_c2_get_provider_version']}),
    ]
    for revision, path, roots in reviewed:
        index, historic = snapshot(revision)
        raw_hash = historic['file_sha256']
        snapshots[raw_hash] = dict(commit=revision, declared=len(index.local),
                                   absent_from_snapshot=sorted(set(live.local)-set(index.local)))
        task = json.loads(blob(revision, 'docs/coverage/changes/'+path+'.json'))
        name = task['task']
        require(not (set(index.local) - set(live.local)) and
                all(live.local[n] == h for n, h in index.local.items()), 'not an additive Rust ABI migration')
        source, = [s for s in task['sources'] if s['path'] == PATH]
        require(source['sha256'] == raw_hash and source['unit'] == 'file' and set(source['affected']) == roots.keys(),
                'historical checkpoint differs from review inputs')
        affected, replacements, predecessors = {}, {}, {}
        for key, declarations in sorted(roots.items()):
            affected[key] = [PREFIX+n for n in sorted(declarations)]
            for declaration in sorted(declarations):
                unit = PREFIX+declaration
                replacements[unit] = checkpoint(index, declaration)
                require(replacements[unit] == checkpoint(live, declaration), 'changed reviewed ABI dependencies')
                if unit in seen and seen[unit] != name:
                    require(seen[unit] in source['predecessors'], 'historical predecessor not projected')
                    predecessors[unit] = [seen[unit]]
        seen.update({unit: name for unit in replacements})
        retired[name] = dict(record_sha256=record_hash(task), checkpoint=source, roots=roots,
                             affected=affected, replacements=replacements, predecessors=predecessors)
    return dict(schema=1, path=PATH, baseline=baseline, snapshots=snapshots, retired=retired)


if __name__ == '__main__':
    print(json.dumps(reproduce(), sort_keys=True, indent=2))
