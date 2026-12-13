"""RF extension of the pinned MEL Git-object audit. No checkout needed by CI."""
import argparse
import json
import re
from pathlib import Path

import check_ir_api_coverage as ir
from freeze_ir_api_evidence import freeze

PINS = {'rf': ('https://github.com/open-arsenal/ams-gra-hello-world-sk-interfaces-rf-mel',
               '762ce84c5555dd0f3ea66f36b321fecf8839b89f',
               'f5b9d4a8601cae5639785bad7d3d2f1f8b3d9ae8')}
EVIDENCE = 'rf-git-evidence.json'
CATALOG = 'rf-api.json'


def catalog(objects, upstream):
    common = [t for t in upstream['types'] if t['repository'] == 'common']
    data = ir.catalog(objects, PINS, common)
    sources = {p: b.decode() for _, p, _, b in ir.frozen_sources(objects, PINS)}
    for item in data['operations']:
        name = item['symbol'].split('::')[-1]
        if name == 'create' or name.startswith('create') and item['interface'] == 'RFFactory':
            item['category'] = 'factory'
        elif name.endswith('Callback') and name.startswith(('set', 'register', 'add')):
            item['category'] = 'callback'
            item['delivery'] = ('ams::iface::rfmel::RfActivityCallback' if name == 'addRfActivityCallback'
                                else re.search(r'std::function<(void\(.*?\))>', item['signature'])[1])
        elif item['category'] == 'lifecycle' and name != 'shutdown':
            item['category'] = 'method'
    # The exported function-pointer ABI is distinct from static create(string)
    # and the registry-based RFFactory::create...(int). Also retain VADB Load.
    for t in data['types']:
        if '/RFCreateFunctions.h' in t['path']:
            name = t['symbol'].split('::')[-1]
            interface, signature = 'RFCreateFunctions', t['base_declaration']
            overload = name + '(std::string_view)'
        elif t['symbol'].endswith('::VirtualApertureDatabase'):
            path = 'include/rfmel/vadb/Load.h'
            header = next(h for h in data['headers'] if h['path'] == path)
            signature = ir.normalized(re.search(r'inline [^{]+', ir.uncomment(sources[path]))[0])
            t = dict(header, symbol='ams::iface::rfmel::vadb::Load', dependencies=[t['id']])
            interface, overload = 'vadb', 'Load(const std::filesystem::path&)'
        else:
            continue
        data['operations'].append(dict(id='rf:operation:' + t['symbol'] + '::' + overload,
            repository='rf', path=t['path'], blob=t['blob'], interface=interface,
            symbol=t['symbol'], category='factory', overload=overload, signature=signature,
            requirements=['Required' if interface == 'vadb' else 'unspecified'],
            required_types=t['dependencies']))
    data['operations'].sort(key=lambda x: x['id'])
    data['constants'] = []
    unresolved = {}
    defined = {t['symbol'].split('::')[-1] for t in data['types']}
    for path, text in sorted(sources.items()):
        clean = ir.uncomment(text)
        # Independent control against silently omitting a virtual or override.
        signatures = ' '.join(o['signature'] for o in data['operations'] if o['path'] == path)
        for marker in (r'\bvirtual\b', r'\boverride\b'):
            ir.require(len(re.findall(marker, clean)) == len(re.findall(marker, signatures)), path)
        for m in re.finditer(r'\b(?:enum class|class|struct)\s+(\w+)\s*;', clean):
            if m[1] not in defined:
                item = unresolved.setdefault(m[1], dict(id='rf:forward:ams::iface::rfmel::' + m[1],
                    paths=[], signature=ir.normalized(m[0])))
                item['paths'].append(path)
        for m in re.finditer(r'constexpr (?:const char\*|\w+) (\w+)\s*[={][^;]+;', ir.uncomment(text)):
            ns = {'DEFAULT': 'DataPipe::', 'NO_MODULATION': 'TransmitEvent::',
                  'EntryPointName': 'vadb::'}.get(m[1], '')
            if 'PolarizationConstants' in path:
                ns = 'polarization::'
            data['constants'].append(dict(id='rf:constant:ams::iface::rfmel::' + ns + m[1],
                path=path, signature=ir.normalized(m[0])))
    data['unresolved'] = list(unresolved.values())
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    objects = freeze({'rf': args.checkout}, PINS)
    result = catalog(objects, ir.load(ir.ROOT / ir.REFERENCE))
    for name, value in [(EVIDENCE, objects), (CATALOG, result)]:
        (args.output / name).write_text(json.dumps(value, indent=2) + '\n')
