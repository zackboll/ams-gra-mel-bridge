"""Strict, operation-weighted counts and separate value/exposure ledgers."""
from collections import Counter, defaultdict
import json

from mel_inventory import LANGS, DOMAINS, STATES, require
from mel_facets import facets


def requirement(record):
    tags = record.get('requirements', [])
    if any(t.startswith('RequiredIf') for t in tags):
        return 'conditional'
    if 'Optional' in tags:
        return 'optional'
    return 'required' if 'Required' in tags else 'unspecified'


def counts(values):
    frequency = Counter(values)
    require(set(frequency) <= set(STATES), 'non-applicable status in denominator')
    total = frequency.total()
    complete = frequency['complete']
    return {**{s: frequency[s] for s in STATES}, 'total': total,
            'percent': round(100 * complete / total, 2) if total else None}


def groups(records):
    buckets = defaultdict(list)
    for domain in DOMAINS:
        for metric in ('operation', 'representation', 'inherited'):
            buckets[domain+'/'+metric] = []
    for key, record in records.items():
        if record['reason']:
            continue
        d, metric = record['repository'], record['metric']
        buckets[d+'/'+metric].append(key)
        if metric in ('operation', 'representation', 'inherited'):
            buckets['all/'+metric].append(key)
        if metric == 'operation':
            buckets[d+'/requirement/'+requirement(record)].append(key)
            buckets[d+'/category/'+record['category']].append(key)
        if metric in ('operation', 'inherited'):
            buckets[d+'/'+metric+'/'+record['interface']].append(key)
    return buckets


def summary(records, layers):
    table = {}
    for name, ids in sorted(groups(records).items()):
        table[name] = {lang: counts(layers[lang][key]['status'] for key in ids) for lang in LANGS}
    return table


def aggregates(rows):
    def selected(metric):
        return [v['status'] for v in rows.values() if v['metric'] == metric and not v.get('exclusion')]

    def pooled(items):
        return counts(s[lang] for s in items for lang in LANGS[1:])

    ops = selected('operation')
    parity = sum(all(s[l] == 'complete' for l in LANGS[1:]) for s in ops)
    return {'combined_operations': pooled(ops),
            'operation_parity': dict(complete=parity, total=len(ops),
                                     percent=round(100*parity/len(ops), 2) if ops else None),
            'combined_representations': pooled(selected('representation')),
            'native_complete_operation_gaps': {l: sum(s['native'] == 'complete' and s[l] != 'complete'
                                                     for s in ops) for l in LANGS[1:]}}


def ledger(records, layers):
    rows = {}
    for key, record in sorted(records.items()):
        state = {lang: layers[lang][key]['status'] for lang in LANGS}
        row = dict(domain=record['repository'], metric=record['metric'], interface=record['interface'],
                   category=record['category'], status=state)
        if record['reason']:
            row['exclusion'] = record['reason']
        if record['metric'] in ('operation', 'inherited'):
            row['requirement'] = requirement(record)
            if record['category'] == 'metadata':
                row['delivery'] = record['overload'].partition('std::function<')[2].split('>')[0]
            elif 'delivery' in record:
                row['delivery'] = record['delivery']
        if record['metric'] == 'representation':
            row['members'] = facets(record)
        for field in ('required_types', 'dependencies', 'parent'):
            if field in record:
                row[field] = record[field]
        row['qualification'] = {lang: layers[lang][key].get('qualification', 'not_established')
                                for lang in LANGS}
        limitations = {lang: layers[lang][key]['limit'] for lang in LANGS if 'limit' in layers[lang][key]}
        if limitations:
            row['limits'] = limitations
        rows[key] = row
    return rows


def cell(row):
    return ' / '.join(str(row[s]) for s in STATES) + ' · ' + str(row['total']) + ' · ' + (
        f"{row['percent']:.2f}%" if row['total'] else '—')


def dashboard(table, rows):
    lines = ['# MEL consumer API coverage', '',
             'Generated from pinned Git objects and layer evidence. [Method](methodology.md) · '
             '[JSON](summary.json) · [Declaration ledger](ledger.json) · [Parity](parity.md) · '
             '[Backlog](backlog.md) · [Existing Ada review](../irmel-ada-coverage.md)', '',
             'Each line: **complete / partial / native only / raw only / missing / unverified · applicable · % complete**. '
             'Only complete earns credit. O = unique operations; T = value representations. '
             'An empty target is not 100%.', '', '| MEL API | Ada | Rust | Python |', '|---|---|---|---|']
    for domain in DOMAINS:
        lines.append('| '+domain.upper()+' | '+' | '.join(
            'O '+cell(table[domain+'/operation'][lang])+'<br>T '+cell(table[domain+'/representation'][lang])
            for lang in LANGS[1:])+' |')
    lines += ['', '## Pooled consumer metrics', '']
    for metric, values in aggregates(rows).items():
        if 'total' in values:
            lines.append(f"- {metric.replace('_', ' ')}: {values['complete']}/{values['total']} ({values['percent']}%)")
        else:
            lines.append('- Native complete, language incomplete operations: '+', '.join(
                f'{lang} {n}' for lang, n in values.items()))
    lines += ['', 'See the Bootstrap coverage delta for changes relative to the integration base.',
              '', '## Native and language detail', '',
              'All = pooled counts, never averaged rates. Categories, requirements and interfaces partition '
              'operations independently. Inherited rows and profiles do not increase unique counts.', '',
              '| Scope | Native | Ada | Rust | Python |', '|---|---|---|---|---|']
    for name, values in table.items():
        lines.append('| '+name+' | '+' | '.join(cell(values[lang]) for lang in LANGS)+' |')
    lines += ['', '## Qualification', '',
              'Mock-profile evidence counts complete **and limited** operation paths. No credit here for '
              'live providers, hardware, conformance or certification. Historical integration results remain separate.',
              '', '| Operations | Native | Ada | Rust | Python |', '|---|---|---|---|---|']
    for d in DOMAINS:
        ops = [v for v in rows.values() if v['domain'] == d and v['metric'] == 'operation' and not v.get('exclusion')]
        lines.append('| '+d+' | '+' | '.join(str(sum(x['qualification'][lang]=='mock_profile' for x in ops))
                    +'/'+str(len(ops)) for lang in LANGS)+' |')
    lines += ['', '## Image acquisition profiles', '', '| Profile | Native | Ada | Rust | Python |', '|---|---|---|---|---|']
    for key, row in rows.items():
        if row['metric'] == 'acquisition':
            lines.append('| '+key.split(':')[-1]+' | '+' | '.join(row['status'].values())+' |')
    return '\n'.join(lines)+'\n'


def work(rows):
    parity = ['# Cross-language differences', '',
              'Only differing classifications. [All rows](ledger.json) · [Engineering backlog](backlog.md)', '',
              '| Stable identity | Native | Ada | Rust | Python |', '|---|---|---|---|---|']
    tasks = defaultdict(list)
    for key, row in rows.items():
        if row.get('exclusion') or row['metric'] == 'interface':
            continue
        states = row['status']
        identity = '`'+key.replace('|', r'\|')+'`'
        if len(set(states.values())) > 1:
            parity.append('| '+identity+' | '+' | '.join(states.values())+' |')
        affected = tuple(lang for lang in LANGS[1:] if states[lang] != 'complete')
        if not affected and states['native'] == 'complete':
            continue
        domain, metric = row['domain'], row['metric']
        family = row['interface'] if metric in ('operation','inherited') else row.get('family', metric)
        if 'unverified' in states.values():
            tasks['0. Qualification or documentation', domain, family, metric, states['native'],
                  tuple(l for l in LANGS if states[l] == 'unverified')].append(key)
        if metric in ('constants','unresolved') or states['native'] == 'unverified':
            continue
        if states['native'] != 'complete':
            category = '2. Shared native infrastructure'
            if metric == 'representation':
                category = '1. Shared data representation'
            elif row['category'] in ('factory','lifecycle','buffer_lifecycle','image_delivery') or metric=='acquisition':
                category = '2. Lifecycle or ownership'
            tasks[category,domain,family,metric,states['native'],('native',)+affected].append(key)
        for lang in affected:
            if states[lang] != 'unverified':
                stage = '3. Reuse native' if states['native'] == 'complete' else '4. After native'
                tasks[stage+' — '+lang.title()+' binding',domain,family,metric,states['native'],(lang,)].append(key)
    backlog = ['# MEL remaining work', '',
               'Grouped by dependency, domain, layer and interface/header family. IDs refer to the [ledger](ledger.json). '
               'Resolve uncertain contracts first. Then prioritize binding-only tasks wherever native is complete. '
               'Gains are upper bounds per listed layer, not promises. Do not sum overlapping qualification, '
               'native and binding tasks, or count exposure/profile gains as unique operations.', '',
               'For each task: review pinned fields and units, resource closure, malformed data and refusal paths; '
               'require compiled C and typed mock tests, then independent review. For notifications exercise late delivery '
               'and teardown; for requests exercise timeouts and retained owners. Live interoperability needs separate '
               'provider-specific evidence. Qualification tasks must resolve the evidence gap before implementation is assumed.', '']
    previous = None
    for (category,domain,family,metric,native,languages), keys in sorted(tasks.items()):
        heading = category+' / '+domain.upper()
        if heading != previous:
            backlog += ['## '+heading, '']
            previous = heading
        gain = 'audit; no assumed gain' if category.startswith('0') else f'up to +{len(keys)} {metric}'
        backlog += ['### '+family+' — '+', '.join(languages)+' ('+metric+')', '',
                    'Native: '+native+'; '+gain+'.', '']
        backlog.extend('- `'+key+'`' for key in keys)
        backlog.append('')
    return '\n'.join(parity)+'\n', '\n'.join(backlog)


def render(records, layers):
    rows = ledger(records, layers)
    for key, row in rows.items():
        if row['metric'] == 'representation':
            row['family'] = records[key]['path'].split('/')[-1]
        if row['metric'] in ('constants', 'unresolved'):
            row.update({k: records[key][k] for k in ('path', 'paths', 'signature') if k in records[key]})
    table = summary(records, layers)
    parity, backlog = work(rows)
    return {'summary.json': json.dumps(table, indent=2)+'\n',
            'aggregates.json': json.dumps(aggregates(rows), indent=2)+'\n',
            'ledger.json': json.dumps(rows, indent=2)+'\n',
            'summary.md': dashboard(table, rows), 'parity.md': parity, 'backlog.md': backlog}
