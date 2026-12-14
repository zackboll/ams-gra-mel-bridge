"""Independent checks on the frozen RF dialect. Optional Clang pass, never a build input."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import tempfile

from mel_inventory import ROOT, DOC, ir, rf, load, require, inventory, upstream

DLL = {'include/rfmel/vadb/'+name+'.h' for name in ('Load', 'VirtualApertureDatabase')}


def sources(root):
    return {p: b for _, p, _, b in ir.frozen_sources(load(root / DOC / 'upstream' / rf.EVIDENCE), rf.PINS)}


def audit(records, sources):
    types = [v for v in records.values() if v['repository'] == 'rf' and ':type:' in v['id']]
    ops = [v for v in records.values() if v['repository'] == 'rf' and v['metric'] == 'operation']
    require((len(sources), len(types), len(ops)) == (105, 195, 282), 'RF scope drift')
    for path, source in sources.items():
        text = ir.uncomment(source.decode())
        names = re.findall(r'\b(?:class|struct|enum)\s+(?:class\s+)?(?:alignas\(.*?\)\s+)?(\w+)\s*(?::[^{;]*)?\s*\{', text)
        names += re.findall(r'\busing\s+(\w+)\s*=', text)
        require(Counter(names) == Counter(t['interface'] for t in types if t['path'] == path),
                'RF definition mismatch: '+path)
        signatures = [o['signature'] for o in ops if o['path'] == path]
        require(all(s in ir.normalized(text) for s in signatures), 'RF signature mismatch: '+path)
    excluded = {'RFRegistry', 'RegistryEntry', 'InvalidTxPowerModeException', 'RFFactoryException',
                'ResourceUseAfterExpiredException', 'UnauthorizedUCICommandException'}
    factories = {o['overload'] for o in ops if o['category'] == 'factory'}
    for name in ('Admin', 'C2', 'COSITE', 'Data', 'DEA', 'Monitor'):
        owner = name+'MEL'
        require('fn'+owner+'(std::string_view)' in factories and 'create'+owner+'(int)' in factories and
                any(o['interface'] == owner and o['overload'] == 'create(const std::string&)' for o in ops),
                'missing RF factory alternative: '+name)
    require('Load(const std::filesystem::path&)' in factories, 'missing VADB Load')
    require({o['overload'] for o in ops if o['interface'] == 'VirtualApertureDatabase'} == {
        'get(ams::iface::rfmel::VirtualApertureDefinitionID)', 'getAvailableVADefinitionIDs()',
        'getRFMFAInfo() const', 'loadVirtualApertureDefinitions(std::filesystem::path&)',
        '~VirtualApertureDatabase()'}, 'VADB declarations')
    for o in ops:
        require(bool(o['reason']) == (o['interface'] in excluded or o['overload'].startswith('~')),
                'RF exclusion: '+o['id'])
        if o['category'] == 'callback':
            delivery = o['delivery'].split('::')[-1] if o['delivery'].endswith('RfActivityCallback') else o['delivery']
            require(re.sub(r'\s+', '', delivery) in re.sub(r'\s+', '', o['signature']), 'callback type')
    require(sum(o['category']=='callback' for o in ops) == 17, 'RF callback inventory')
    # Independently expand from each derived class, not from each operation.
    bases = {t['interface']: t['base_declaration'].split()[-1] for t in types
             if t['base_declaration'].startswith(': public ')}
    expected = set()
    for child in bases:
        owner, seen, hidden = child, set(), set()
        while owner in bases:
            require(owner not in seen, 'inheritance cycle')
            seen.add(owner)
            hidden.update(o['overload'] for o in ops if o['interface'] == owner)
            owner = bases[owner]
            expected.update(child+'|'+o['id'] for o in ops if o['interface'] == owner and
                            not o['reason'] and o['category'] != 'factory' and o['overload'] not in hidden)
    require(len(expected) == 84 and expected == {k for k in records if '|rf:operation:' in k}, 'RF inheritance')


def ast_nodes(text):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        node, pos = decoder.raw_decode(text, pos)
        yield node
        while pos < len(text) and text[pos].isspace():
            pos += 1


def compact(text):
    return re.sub(r'\s+|ams::iface::rfmel::', '', text).replace('PointingTypeconst&', 'constPointingType&')


def compare_ast(text, records):
    types, methods, fields = set(), set(), set()

    def visit(node, scope):
        kind = node['kind']
        name = node.get('name', '')
        symbol = scope+'::'+name
        children = node.get('inner', [])
        if kind == 'ClassTemplateDecl':
            for child in children:
                visit(child, scope)
            return
        if kind == 'TypeAliasDecl' or kind == 'EnumDecl' and any(x['kind']=='EnumConstantDecl' for x in children):
            types.add(symbol)
        if kind == 'NamespaceDecl':
            for child in children:
                visit(child, symbol)
        if kind != 'CXXRecordDecl' or not node.get('completeDefinition'):
            return
        types.add(symbol)
        access = 'private' if node.get('tagUsed') == 'class' else 'public'
        for child in children:
            visit(child, symbol)
            if child['kind'] == 'AccessSpecDecl':
                access = child['access']
            if child['kind'] == 'FieldDecl' and access == 'public':
                fields.add((name, child['name']))
            if child['kind'] not in ('CXXMethodDecl', 'CXXDestructorDecl') or child.get('isImplicit'):
                continue
            args = child.get('inner', [])
            if not (child.get('virtual') or any(a['kind']=='OverrideAttr' for a in args) or
                    child['name'].startswith('create') or child['name']=='loadRegistry' or
                    name in ('RegistryEntry', 'RFRegistry') and child['kind']=='CXXMethodDecl' and child['name']!='operator='):
                continue
            params = ','.join(a['type']['qualType'] for a in args if a['kind']=='ParmVarDecl')
            const = ' const' if ') const' in child['type']['qualType'] else ''
            methods.add((symbol, compact(child['name']+'('+params+')'+const)))

    for obj in ast_nodes(text):
        visit(obj, 'ams::iface')
    selected = [v for v in records.values() if v['repository']=='rf' and v.get('path') not in DLL]
    expected = {v['symbol'] for v in selected if ':type:' in v['id']}
    require(types == expected, f'Clang RF types: {sorted(types ^ expected)}')
    expected = {(v['symbol'].rsplit('::', 1)[0], compact(v['overload'])) for v in selected
                if v['metric']=='operation' and v['interface'] != 'RFCreateFunctions'}
    require(methods == expected, f'Clang RF methods: {sorted(methods ^ expected)}')
    require(fields == {('WaveformStream', x) for x in ('endpointID','startAddr','numBytes','sampleFormat',
                                                      'itemFormat','repeatMode')}, f'Clang public fields: {fields}')
    print(f'Clang: {len(types)} types/aliases, {len(methods)} method signatures, {len(fields)} public fields')


def main():
    records, _ = inventory(*upstream(ROOT))
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for pins, path in [(ir.PINS, ROOT / ir.EVIDENCE), (rf.PINS, ROOT / DOC / 'upstream' / rf.EVIDENCE)]:
            for repo, name, _, data in ir.frozen_sources(load(path), pins):
                if repo == 'ir':
                    continue
                file = Path(tmp) / name
                file.parent.mkdir(exist_ok=True, parents=True)
                file.write_bytes(data)
                if repo == 'rf' and name not in DLL:
                    files.append('#include <'+name.removeprefix('include/')+'>')
        print(f'{len(files)} headers; lexical only: {sorted(DLL)}')
        cmd = ['clang++', '-std=c++20', '-fsyntax-only', '-I'+tmp+'/include']
        for dep in ('ams-math/include', 'ams-vita/include', 'boost-1.83.0'):
            cmd += ['-isystem', str(ROOT / 'native/vendor' / dep)]
        cmd += ['-Xclang', '-ast-dump=json', '-Xclang', '-ast-dump-filter=ams::iface::rfmel', '-x', 'c++', '-']
        compare_ast(subprocess.check_output(cmd, input='\n'.join(sorted(files))+'\n', text=True), records)


if __name__ == '__main__':
    main()
