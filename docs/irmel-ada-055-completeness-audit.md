# IRMEL-ADA-055 — Ada IR MEL completeness audit

## Result at refreshed main

PR [#353](https://github.com/zackboll/ams-gra-mel-bridge/pull/353) is merged into
main at `47acb6a789db4d1fbb329744880527d1a64fedb9`. This audit was based on
`0b90cc0f24cb48fd41ff0d89b03cec36b1b3e983` (tree
`18b9d5933ffe79abac3a966238ed16a7b2c2f904`), which includes #353 and the later
Python Image merge #352. The full integrated ledger SHA-256 is
`72c93e6f27774991849d919e125e3d5093fcd3c6d9d09fbb02175cb09137d37c`.

| Ada IR metric | Complete | Partial | Missing | Total | Complete % |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unique operations | 76 | 7 | 1 | 84 | 90.48% |
| Inherited channel exposures | 56 | 0 | 0 | 56 | 100% |
| Representations | 114 | 3 | 0 | 117 | 97.44% |
| Acquisition profiles (separate metric) | 2 | 3 | 5 | 10 | 20% |

No other statuses occur in those Ada IR groups. 83 of 84 operations have
`mock_profile` evidence (including the seven partial operations); the missing
one does not. All 56 exposures have `mock_profile` evidence. This audit makes
**no change** to any classification, limitation, exclusion, denominator or
qualification. The [source-only record](coverage/changes/ada/ir/irmel-ada-055.json)
points to unchanged test units and names their live predecessors. No native or
binding implementation, mock, test fixture, policy, or CI workflow changed.

**Recommendation:** prioritize an exact, owner-mediated detach result. Most
other gaps cannot be closed by adding Ada declarations: they need upstream
semantics, a storage agreement, or a reviewed safety boundary. In particular,
100% is not attainable on this pin simply by implementing the backlog. One
counted override does nothing, and upstream does not expose the NUC error.

## Inventory and reconciliation

Authority: the [integrated methodology](coverage/methodology.md), the
[declaration catalog](reference/irmel-upstream-api.json), and its independently
verified [Git objects](reference/irmel-upstream-git-evidence.json). IR is pinned
at `8d9224519f12b44e0b28815755c56a32a28d24a0` (tree
`bfc72a6a2e1929db9a90c0af78328085fb0ae3ec`); Common MEL at
`f6908437d8fd2f7fb69896f9eb9cfd272d10c439` (tree
`f1f146d79f03a2ca0a59412aaf3d2c6d7dfba40f`). `docs/coverage.md` is historical.

- Catalog reconciliation: 140 IR operation identities = 84 applicable + 56
  provider-only (14 destructors and 42 infrastructure declarations). The 84
  comprise 38 metadata registrations, 21 outgoing calls, 11 buffer-lifecycle
  calls, 8 lifecycle calls, 3 factories, and 3 image deliveries. No additional
  `not_applicable` exclusions; optional and conditional calls remain in scope.
- Eight applicable `Channel` declarations are counted **once**. Each appears
  as `family|declaring-ID` on seven families, never as 56 more operations. The
  ordinary Stacked `onImage` is a distinct override, not an inherited second
  Image exposure. C2/Track `SystemTrackDataResponse`, C2/Image `CameraCommand`,
  and each metadata overload retain their separate identities.
- The 117 IR values exclude 16 provider-only representation types. Interface
  owner rows, acquisition profiles, constants, and value methods aren't extra
  commands. Common MEL has no applicable operations (8 provider-only); 65 of
  66 applicable Common representations are used by IR and are complete. The
  Common `BIT_Command` is missing in the Common ledger, but not required by
  these IR declarations; it is not the IR C2 or RF BIT command. It is not a
  fourth IR representation gap. Four IR `unverified` constants are tracked
  in their own auxiliary metric, not silently discarded from a denominator.

The [remaining-gap JSON](irmel-ada-055-remaining-gaps.json) is the task-owned
interpretation keyed by stable upstream ID. The complete operation inventory
is defined by the executable join below: it writes both a machine-readable
inventory and a human-readable table under `build/coverage/`, not checked-in
copies of generated reports. Rows include exact signatures, source path/blob,
safe Ada declarations and native implementation anchors, qualification and
test references, limits and required action. An anchor can be representative
of a shared engine (for example, Stacked `Enable` for the common declaration);
the supplemental qualification notes give the all-family routes. Historical
source anchors supplement current evidence only where explicitly selected;
historical statuses are not used. `No additional ledger limit` means no
operation-specific limit is recorded, not universal interoperability.

### Reproduce the complete inventory and check consistency

From the audit checkout root, run `make generate-mel-api-coverage`, then copy
and run this Python block with `PYTHONPATH=scripts python3 -W error -` (or
extract the single `python` fence and pipe it to that command). On a newer main
use this audit's recorded integration tree to reproduce the snapshot; a changed
ledger must be investigated, not accepted by refreshing a hash.

```python
from collections import Counter
import json
import re

import check_mel_api_coverage as coverage
from mel_inventory import ROOT, load, require, sha

folder = ROOT / 'build/coverage'
note = ROOT / 'docs/irmel-ada-055-completeness-audit.md'
audit = load(ROOT / 'docs/irmel-ada-055-remaining-gaps.json')
base = audit['baseline']
records, legacy, layers, tasks = coverage.validate()
coverage.compare(folder, coverage.outputs(ROOT, records, layers, tasks))
require(sha((folder / 'ledger.json').read_bytes()) == base['integrated_ledger_sha256'],
        'refreshed integrated ledger differs from audit snapshot')
ledger = load(folder / 'ledger.json')
summary = load(folder / 'summary.json')
catalog = load(ROOT / 'docs/reference/irmel-upstream-api.json')
declarations = {row['id']: row for row in catalog['operations'] if row['repository'] == 'ir'}
exclusions = {key: value['exclusion'] for key, value in ledger.items()
              if key in declarations and 'exclusion' in value}
require(len(exclusions) == 56 and all(layers['ada'][key]['status'] == 'provider_only'
                                     for key in exclusions), 'IR operation exclusions changed')

def select(metric):
    return {key: row for key, row in ledger.items()
            if row['domain'] == 'ir' and row['metric'] == metric and not row.get('exclusion')}

def crosscheck(rows, metric, baseline_key):
    counts = Counter(row['status']['ada'] for row in rows.values())
    require({**{state: counts[state] for state in ('complete', 'partial', 'missing')},
             'total': counts.total()} == base[baseline_key], f'{metric} audit totals changed')
    report = summary[f'ir/{metric}']['ada']
    require(report['total'] == counts.total() and all(report[s] == n for s, n in counts.items()),
            f'{metric} report mismatch')

ops, inherited, values = (select(metric) for metric in ('operation', 'inherited', 'representation'))
require(ops.keys() == declarations.keys() - exclusions.keys(), 'missing or extra IR identity')
for rows, metric, key in ((ops, 'operation', 'operations'), (inherited, 'inherited', 'inherited'),
                          (values, 'representation', 'representations')):
    crosscheck(rows, metric, key)
for gaps, rows in ((audit['operations'], ops), (audit['representations'], values)):
    require({key: row['status'] for key, row in gaps.items()} ==
            {key: row['status']['ada'] for key, row in rows.items()
             if row['status']['ada'] != 'complete'}, 'gap IDs or statuses differ')
for key, row in inherited.items():
    require(key == row['interface'] + '|' + row['parent'] and
            row['parent'] in ops and ops[row['parent']]['interface'] == 'Channel',
            'inherited exposure is not a unique Channel declaration reference')
require(len({row['interface'] for row in inherited.values()}) == 7 and
        all(n == 7 for n in Counter(row['parent'] for row in inherited.values()).values()),
        'wrong inherited family fan-out')
require(Counter(row['qualification']['ada'] for row in ops.values()) ==
        {'mock_profile': 83, 'not_established': 1}, 'operation qualification changed')
require(all(row['qualification']['ada'] == 'mock_profile' for row in inherited.values()),
        'inherited qualification changed')
facets = load(ROOT / 'docs/coverage/ada/facets.json')
for gap in audit['representations'].values():
    for token in gap['inaccessible_upstream']:
        type_id, facet_id = token.split('#')
        require(facet_id in values[type_id]['members'] and
                facets[type_id]['facets'][facet_id]['state'] == 'inaccessible_upstream',
                f'inaccessible facet differs: {token}')

def ratio(keys):
    return (f"{sum(ledger[k]['status']['ada'] == 'complete' for k in keys)}/{len(keys)}"
            if keys else '—')

interfaces = sorted({row['interface'] for row in ops.values()})
memo = note.read_text()
matrix = {}
for interface in interfaces:
    unique = [key for key, row in ops.items() if row['interface'] == interface]
    exposures = [key for key, row in inherited.items() if row['interface'] == interface]
    pending = [dep for key in unique for dep in records[key]['required_types']]
    linked = set()
    while pending:
        key = pending.pop()
        row = ledger[key]
        if key not in linked and row['metric'] == 'representation' and not row.get('exclusion'):
            linked.add(key)
            pending.extend(row.get('dependencies', []))
    cells = [ratio(unique), ratio(exposures), ' · '.join(
        ratio([k for k in linked if ledger[k]['domain'] == d]) for d in ('ir', 'common'))]
    name = {'FactoryFunctions': 'Factories', 'Channel': 'Channel'}.get(
        interface, interface.removesuffix('Channel'))
    expected = re.compile(r'^\| ' + re.escape(' | '.join([name, *cells])) + r' \|', re.M)
    require(expected.search(memo), f'interface matrix differs: {interface}')
    matrix[interface] = dict(zip(('unique', 'inherited', 'linked_ir_and_common'), cells))

decisions, _ = coverage.changes.resolve(tasks, records, ROOT)

def evidence(layer, key):
    item = layers[layer][key]
    decision = decisions.get((layer, key))
    if 'legacy' in item:
        row = legacy[item['legacy']]
        tests = [t for t in row['tests'] if t['path'].startswith(layer + '/')]
        return {'anchors': row[layer], 'tests': tests, 'legacy_id': item['legacy']}
    if 'public' not in item:
        return {'anchors': [], 'tests': []}
    paths = [item, *item.get('additional_abis', [])]
    return {'anchors': [{k: p[k] for k in ('public', 'dispatch', 'symbol', 'abi')} for p in paths],
            'tests': sorted({p['test'] for p in paths}),
            'task': decision[0], 'qualification_note': tasks[decision[0]]['evidence']}

extras = {
    'Channel::enable': ['docs/irmel-ada-051-channel-lifecycle.md'],
    'Control::attachChannel': ['docs/irmel-ada-054-control-contract.md'],
    'Control::detachChannel': ['docs/irmel-ada-054-control-contract.md'],
    'ImageListener::onImage': ['docs/irmel-ada-021-checkout-release.md',
                              'docs/irmel-ada-049-float32.md'],
}

inventory = {}
for key, row in ops.items():
    decl = declarations[key]
    require(all(decl[field] == records[key][field] for field in ('path', 'blob', 'signature', 'overload')),
            f'declaration drift: {key}')
    gap = audit['operations'].get(key, {})
    sources = {lang: evidence(lang, key) for lang in ('ada', 'native')}
    limitations = list(dict.fromkeys(filter(None, [row.get('limits', {}).get('ada'),
                                                  gap.get('finding')])))
    note_paths = extras.get('::'.join(decl['symbol'].split('::')[-2:]), [])
    if decl['interface'] == 'ImageListener':
        old = legacy[key]  # Ordinary-only, existing copy and opaque checkout routes.
        for lang in ('ada', 'native'):
            sources[lang]['additional_supported_routes'] = old[lang]
            sources[lang]['additional_supported_tests'] = [
                t for t in old['tests'] if t['path'].startswith(lang + '/')]
    if decl['symbol'].endswith('Buffer::release'):
        sources['ada']['additional_supported_routes'] = [{
            'path': 'ada/src/ams-mel-ir-image-checkouts.ads', 'symbol': 'Close_With_Result'}]
    inventory[key] = {
        'declaration': {f: decl[f] for f in ('signature', 'path', 'blob', 'interface', 'requirements')},
        'status': row['status']['ada'], 'native_status': row['status']['native'],
        'qualification': row['qualification']['ada'], 'evidence': sources,
        'qualification_notes': list(dict.fromkeys([*note_paths, *gap.get('prior_notes', [])])),
        'limitations': limitations, 'required_action': gap.get('required_action'),
        'inherited_exposures': [ref for ref, entry in inherited.items() if entry['parent'] == key],
    }
    require(row['status']['ada'] == 'missing' or all(
        item['anchors'] and item['tests'] for item in sources.values()), f'missing evidence: {key}')
    for item in sources.values():
        for ref in (item['anchors'] + item['tests'] + item.get('additional_supported_routes', [])
                    + item.get('additional_supported_tests', [])):
            path = ref.get('path', ref.get('public')) if isinstance(ref, dict) else ref
            require((ROOT / path).is_file(), f'missing evidence path: {path}')
    require(all((ROOT / path).is_file() for path in inventory[key]['qualification_notes']),
            f'missing qualification note: {key}')

(folder / 'irmel-ada-055-operations.json').write_text(json.dumps({
    'baseline': base, 'upstream': catalog['repositories'], 'operations': inventory,
    'inherited_exposures': inherited, 'interface_matrix': matrix,
    'excluded_provider_operations': exclusions,
}, indent=2) + '\n')

def refs(items):
    return '; '.join((x.get('path', x.get('public', '')) + '#' + x['symbol'])
                     if isinstance(x, dict) else x for x in items) or '—'

def cell(text):
    return text.replace('|', r'\|')

def all_refs(item, key):
    extra = 'additional_supported_' + ('tests' if key == 'tests' else 'routes')
    return refs(item[key] + item.get(extra, []))

lines = ['# Ada IR — 84 unique operations', '',
         '| Stable ID and pinned signature | Ada | Native | Test evidence | Status / qualification | Limit / required action |',
         '| --- | --- | --- | --- | --- | --- |']
for key, row in inventory.items():
    ada, native = (row['evidence'][lang] for lang in ('ada', 'native'))
    tests = '; '.join(dict.fromkeys([all_refs(ada, 'tests'), all_refs(native, 'tests'),
                                    *(item['qualification_note'] for item in (ada, native)
                                      if 'qualification_note' in item), *row['qualification_notes']]))
    limits = '; '.join(row['limitations']) or 'No additional ledger limit'
    lines.append('| ' + ' | '.join(map(cell, (
        f"`{key}` / `{row['declaration']['signature']}`", all_refs(ada, 'anchors'),
        all_refs(native, 'anchors'), tests, row['status'] + ' / ' + row['qualification'],
        limits + ' / ' + (row['required_action'] or 'No open operation gap')))) + ' |')
(folder / 'irmel-ada-055-operations.md').write_text('\n'.join(lines) + '\n')
print(f'PASS: {len(ops)} operations, {len(inherited)} exposures, {len(values)} IR values; '
      f'{len(exclusions)} provider-only operation IDs, 8 operation and 3 representation gaps')
```

## Consolidated interface matrix

`Complete/applicable` below counts declarations on that row's owner, not the
historical interface roll-up. The representation column counts complete and
applicable *lexically linked* IR and Common value types: start from the unique
operations' catalog `required_types` for that row, recurse through representation
`dependencies` only, skipping excluded and interface types. Do not traverse
inherited operations again (their values are on `Channel`). This is a local view
of the authoritative classifications, not a second coverage metric. Rows can
share types; do not sum this column. Listener rows account for delivery and
header values separately from the channels; profile selection is not a new call.

| Interface | Unique | Inherited | IR / Common linked values | Supported profile, mock qualification and principal limits |
| --- | ---: | ---: | --- | --- |
| C2 | 15/15 | 8/8 | 24/24 · 26/26 | Typed owner; nine submits and six metadata registrations. Optional/conditional capability and provider refusal still apply; future completion is not physical execution. See [camera](irmel-ada-003-camera-command.md), [calibration configuration](irmel-ada-005-calibration-configuration.md), [calibration status](irmel-ada-006-calibration-status.md), [C2 Track response](irmel-ada-008-c2-system-track-response.md). |
| HealthStatus | 8/8 | 8/8 | 14/16 · 46/46 | Typed status/audit subscriptions including opt-in NUC and LF; receipt is not health certification. Both partial representations trace to the same NUC element state. See [NUC](irmel-ada-002-nuc-temperature-metadata.md) and [LF](irmel-ada-046-health-lf-status-metadata.md). |
| Image | 13/13 | 8/8 | 37/39 · 10/10 | Typed control-only and explicit host acquisition. Two sends and eleven metadata registrations; navigation/LOS, camera response and candidate metadata do not establish image layout. Same two limited NUC values as Health. See [control-only](irmel-ada-015-image-control-only.md), [application registration](irmel-ada-042-image-buffer-registration.md), [candidates](irmel-ada-043-image-candidate-object-metadata.md) and [LOS3D](irmel-ada-045-los3d-metadata.md). |
| Instrumentation | 2/2 | 8/8 | 4/4 · 4/4 | Typed instrumentation command/future and bounded report queue on eligible providers; report not proof of measurements or physical execution. See [foundation and expected-negative Squall](task-028-instrumentation-validation.md) and [host Buffer registration](irmel-ada-037-instrumentation-buffer-registration.md). |
| Scheduling | 11/11 | 8/8 | 27/27 · 4/4 | Eligible tasking provider, four `exec`, one prioritized-list `send`, six independent metadata kinds; no proof of scheduling feasibility, acquisition, or execution. See [completeness campaign](irmel-ada-034-scheduling-completeness.md). |
| StackedImage | 1/1 | 8/8 | 8/8 · — | Typed owner with no listener, or opt-in header listener using registered host Buffers; optional LOS3D. No stack payload. See [foundation](irmel-ada-016-stacked-channel-foundation.md), [listener](irmel-ada-050-stacked-image-listener.md) and [R1 FIFO checks](irmel-ada-050-r1-qualification-closure.md). |
| Track | 6/6 | 8/8 | 23/23 · 7/7 | Typed update/response futures and four metadata registrations; admission/advertisements apply. No positive pinned Squall Track support. See [Track report](task-029b2-track-report-validation.md), [candidate preprocessing](task-029g-candidate-object-preproc-message-validation.md), [registration](irmel-ada-040-track-buffer-registration.md). |
| Channel | 8/8 | — | 72/72 · 9/9 | Typed Enable/Start, standalone Disable, capabilities, KeepAlive, CommsTest request and registration, register and unregister. Common access uses non-owning views; registration is disabled-only. Disable/registration success does not promise callback quiescence or cancellation. See [common comms](irmel-ada-017-common-comms-metadata.md), [Buffer registration](irmel-ada-020-buffer-registration.md) and [all-family lifecycle](irmel-ada-051-channel-lifecycle.md). |
| Control | 3/5 | — | 71/72 · 6/6 | Session initialization, version and capability discovery complete; typed attachment/detachment partial. Provider-advertised capabilities are not behavior or safe storage guarantees. See [discovery](irmel-ada-014-control-capability-discovery.md) and [contract audit](irmel-ada-054-control-contract.md). |
| Factories | 3/3 | — | — · — | API Manager, Control and Buffer acquired indirectly through managed Session/Open paths; no public C++ owner or registry mechanics. See [provider foundation](tasks/001-provider-foundation.md) and [Buffer](irmel-ada-018-buffer-foundation.md). |
| Buffer | 6/9 | — | 2/2 · — | Owned standalone host allocation, size, signed context and flags; start observations and lease release are limited. No arbitrary provider address or release of a registration descriptor. See [addresses](irmel-ada-052-buffer-address-observation.md) and [release](irmel-ada-053-buffer-release-outcomes.md). |
| ImageListener | 0/1 | — | 14/14 · 3/3 | Owned image copies, checked `Frame_Lease`, or opaque control-only `Checkout_Lease`. No generic raster or memory domain. See [layout](irmel-ada-047-pixel-representation-foundation.md), [higher depth](irmel-ada-048-higher-depth-monochrome.md), and [Float32](irmel-ada-049-float32.md). |
| StackedImageListener | 0/2 | — | 16/16 · 4/4 | Bounded owned headers and checkout return only; ordinary callback is a no-op. `StackFrameHeader` is complete independently of payload delivery. See [050](irmel-ada-050-stacked-image-listener.md). |

**Qualification layers.** The matrix counts synthetic-mock regression evidence
on the supported paths, not any form of certification. Earlier opt-in
[pinned Squall](../integration/squall/README.md) Ada interoperability is
hardware-free: C2 subset and simulated 320×200 Mono8 with frame checkout/copy;
rich fields and high-depth/Float32 remain bounded by their own evidence.
[Track](task-029b3-track-squall-validation.md) and
[Instrumentation](task-028-instrumentation-validation.md) have expected-negative
Squall attachment evidence, not operational support. The
[pinned Minimal reference consumer](irmel-ada-minimal-001-reference-consumer.md)
separately exercises C2, Health, control-only Image and Stacked **without**
a listener: four attachment/lifecycle paths, 17 registrations, eight actual
futures and eight correlated callbacks; no imaging or physical execution.
No corresponding positive physical-provider qualification was found for the
profiles in this assessment. A documented GigE Float32 format contract is not
a measured Ada camera run. No real-provider experiment was executed here.

| Acquisition profile(s) in the ledger | Ada status | Meaning |
| --- | --- | --- |
| Control-only Image attachment | Complete | No layout or internal pool. The optional opaque checkout receiver owns the exact delivered wrapper when admitted; it does not read image data. |
| Mono8 single-band | Complete | Tight ordinary host frames; owned and borrowed forms, registered bounds. |
| Higher-bit-depth monochrome | Partial | Explicit tight unpacked Mono10/12/14/16 and separately agreed IEEE binary32; caller/provider must agree encoding and order. |
| Generic application-managed buffers | Partial | Disabled-only host registration across all seven families. Only specified Image profiles have pixel/opaque leases; Stacked returns Buffers internally. No arbitrary delivered Buffer ownership. |
| StackedImage | Partial | Plain attachment, optional header listener and LOS3D; no stack pixels. |
| Packed pixel formats; RGB; Bayer; Multiband; GPU/RDMA buffers | Missing (five distinct rows) | No supported acquisition path, even if an enum or other metadata can be represented. |

### Lifecycle route crosswalk

For `Control::attachChannel`, `Control::detachChannel`, and `Channel::enable`,
the integrated direct decisions cite representative Stacked symbols. The
all-family C11 [lifecycle matrix](../native/tests/test_ir_channel_lifecycle.c),
[Ada example](../ada/tests/src/ams_mel_ir_channel_lifecycle_example.adb), and
[per-family failure/deferral audit](irmel-ada-054-control-contract.md) provide
the rest of the routes. Ada names below are under `AMS.MEL.IR`; C ABI names
omit `ams_mel_ir_`.

| Family/profile | Ada Open / Enable or Start / Close | Native Open / Enable / Close |
| --- | --- | --- |
| C2 | `C2.Open` / `Enable` / `Close` | `ir_c2.cpp`: `c2_open` / `c2_enable` / `c2_close` |
| Health | `Health_Status.Open` / `Enable` / `Close` | `ir_health.cpp`: `health_open` / `health_enable` / `health_close` |
| Image | `Open_Image_Stream`, `Image.Open`, or `Open_Image_Control` / `Start` / `Close` | `ir_stream.cpp`: `stream_open`, `stream_open_v2`, or `image_control_open` / `stream_start` / `stream_close` |
| Instrumentation | `Instrumentation.Open` / `Enable` / `Close` | `ir_instrumentation.cpp`: `instrumentation_open` / `instrumentation_enable` / `instrumentation_close` |
| Scheduling | `Scheduling.Open` / `Enable` / `Close` | `ir_scheduling.cpp`: `scheduling_open` / `scheduling_enable` / `scheduling_close` |
| StackedImage | `Stacked_Image.Open` or `Open_With_Listener` / `Enable` / `Close` | `ir_stacked.cpp`: `stacked_open` or `stacked_open_listener` / `stacked_enable` / `stacked_close` |
| Track | `Track.Open` / `Enable` / `Close` | `ir_track.cpp`: `track_open` / `track_enable` / `track_close` |

## Remaining operation gaps

All partial rows retain `mock_profile`; the missing row is `not_established`
for functional delivery. Classifications below are audit findings, not new
ledger statuses. No raw pointer or C++ object is a proposed public Ada type.

| Declaration | Ledger | Classification | Action and acceptance boundary |
| --- | --- | --- | --- |
| `Buffer::getBufferAddress() const` | Partial | Deliberately restricted by safe ownership | Keep null/outside/exact byte offset on an idle standalone host owner. A start is neither a storage capability nor a proof of address provenance. Consider a scoped checkout-relative observation only if a consumer needs it and can prove the original allocation and lease lifetime; never export outside pointer identity. |
| `Buffer::getImageAddress() const` | Partial | Dependent on external storage/representation agreement | The image start is independently classified against the original allocation. A provider capacity or inside offset is not an image span. Byte access requires a scoped checked extent and a supported layout agreement; do not infer length or addressability. |
| `Buffer::release()` | Partial | Deliberately restricted by safe ownership; further qualification for automatic results | Actual callback checkouts, not standalone host descriptors, owe release. Exact return/absence is available on `Frame_Lease` and `Checkout_Lease` `Close_With_Result`; not on copies, rejected/drained events or stack header returns. Preserve one attempt, exact wrapper and conservative retention. Assess bounded automatic observations separately from ownership. |
| `Control::attachChannel(const Config&)` | Partial | Awaiting upstream clarification; ownership-restricted | Seven typed families are real paths. Need legal listener/category combinations, two independent flag obligations and listener/identity lifecycle rules. No arbitrary callbacks, reserved types or true flag pass-through. |
| `Control::detachChannel(std::shared_ptr<Channel>)` | Partial | Safely implementable under the pin for typed owners; further qualification required | Capture each attempt's exact Return before aggregation. Distinguish throw, no attempt, pending and uncertain outcomes plus owner disposition and Disable/cleanup. Preserve existing identity, retry, deferral and retention; do not infer quiescence or physical detach from a result beyond the provider's returned value. |
| `ImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)` | Partial | Dependent on external storage/representation agreement | Safe byte copies and limited leases: tight single-band host Mono8, agreed unsigned Mono10/12/14-in-16 and Mono16, agreed IEEE binary32. Control-only opaque leases reveal no header or bytes. No packed, multiband, RGB/Bayer, undisclosed pitch, or GPU/RDMA acquisition. Do not turn capability data into an encoding or bounds oracle. |
| `StackedImageListener::onImageStack(Channel&,const StackFrameHeader&,std::shared_ptr<Buffer>)` | Partial | Dependent on external storage/representation agreement | Pinned default is `NotSupported`; bridge overrides this path and queues owned headers after return of the exact checkout. Frame boundaries, units of extent, ordering, encoding/stride, offsets and reuse need a separate contract. Do not infer them from stack depth, bit depth, packed size or the mask. |
| `StackedImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)` | Missing | Intrinsically nonfunctional in the pinned implementation | The body just `return`s; it is `void`, despite the nearby `NotSupported` comment. It does not publish a frame, invoke `onImageStack`, or call `Buffer::release`. Keep the distinct declaration in the denominator and the no-delivery regression. No implementation task unless the upstream contract changes. |

The `Buffer` read agrees with the [pinned header via the 052 audit](irmel-ada-052-buffer-address-observation.md),
the ownership contrast is grounded in [021](irmel-ada-021-checkout-release.md)
and [053](irmel-ada-053-buffer-release-outcomes.md), and the listener distinction
is visible in the [vendored, pinned override](../native/vendor/ir-mel/include/irmel/library/stacked-image/StackedImageListener.h)
and [separate Stacked implementation](../native/src/ir_stacked.cpp). The
[ordinary dispatcher](../native/src/ir_stream.cpp) actually invokes both Buffer
getters in checked host acquisition; that internal use is not an extra public
address API. Preserve explicit UTF-8/no-NUL limits, read/copy validity while
owned, and non-raising cleanup fallback; timeout does not cancel admitted work.

## Remaining representations

| Ledger identity | What is unrepresented | Accessible vs. missing in bridge | Feasibility and prerequisite |
| --- | --- | --- | --- |
| `ir:type:ams::iface::irmel::Config` | Bridge-selected rather than independent `imgLstnr`: null in non-image/Stacked plain Open, ordinary bridge listener on both Image modes, stack listener for Stacked opt-in. Both track advertisement booleans fixed `false`; three true-containing combinations unrepresented. Seven meaningful types are covered by typed constructors; there is no generic type setter or attachment of `Reserved1`/`Reserved2`. | No inaccessible field. IDs (both UUID and label) and all location/key data are already owned within the supported text/value domain. Missing input choices are intentionally unbound despite public getters/setters. Reserved values may be represented in capability data without being valid attachment targets. | Owned discriminated choices for **supported** profiles can be added after authoritative flag obligations, permitted listener/category pairings, identity/default rules and listener lifetime are established. Not an owned copy of an arbitrary listener/deleter. See [054](irmel-ada-054-control-contract.md). |
| `ir:type:ams::iface::irmel::TempPoint` | Only optional constructor-set `tempError` (`std::optional<double>`, one-sigma temperature error). Timestamp, BandInfo, tagged uint8/16/32 pixels, Kelvin temperature, and point type are represented. | Inaccessible upstream on receive; the pinned [TempPoint](../native/vendor/ir-mel/include/irmel/library/irmel-types/TempPoint.h) has neither a getter nor a setter for the error. The verified facet is `35928be673973476161c` (`inaccessible_upstream`). Unknown cannot be emitted as absent, zero or NaN. | Owned optional scalar is feasible after an approved accessor and a pinned contract for units, presence, and valid values. Without that change (or a separately reviewed upstream/policy decision about the field) no bridge implementation closes it. |
| `ir:type:ams::iface::irmel::NUC_TempData` | Same optional error on each nested TempPoint; no independently missing container field or alternative. The ordered `getTempPoints()` vector is represented, including empty and duplicate entries. | Inaccessible only transitively. Current receive conversion copies all accessible point fields on both Image and Health; a setter or layout read is not a substitute for an upstream receive accessor. | An owned vector of the revised point is feasible. Qualify independent presence per point, exact order, no silent narrowing, and post-close ownership on both paths. The [conservative parent correction](coverage/ada/corrections.json) remains authoritative until the nested evidence is complete. |

## Discrepancies and separate corrective work

No mismatch in the 84/56/117 identity sets or status recount. There is a
reporting defect **outside those denominators**. At this baseline the generated
Ada `ir/interface` roll-up says 3/12 complete. `mel_evidence.classifications`
loads the frozen Ada interface status first; its derived roll-up is used only
for rows not already populated. The five owners `Channel`, C2, HealthStatus,
Image, and StackedImage therefore show `partial` although every applicable
declared and inherited operation row on each owner is `complete`.
`StackedImageListener` is inherited from the historical **mapping** as
`missing`, despite the partial `onImageStack` path. In particular the
StackedImage owner row still claims no listener/header conversion; its linked
`StackFrameHeader` is complete. These observations do not promote Stacked
delivery or change a value count.

The frozen profile notes also predate the Stacked header listener, control-only
opaque checkout and agreed high-depth/Float32 profiles. The live higher-depth
decision has the new limit, but some profile rows have no live Ada limit
describing those distinctions. The historical no-op note correctly records
missing delivery but incorrectly says there is no Stacked listener at all.
Do not rewrite historical maps, change report behavior here, or interpret the
profile and interface prose as current operation evidence. See the scoped
corrective task in the backlog.

## Ordered backlog

The only open PR at intake was [#351](https://github.com/zackboll/ams-gra-mel-bridge/pull/351)
(NATIVE-QA-006). It shares the mock provider, native CMake test registration
and Track/Image test territory, not this audit's files. #341 (C2 metadata
lifetime) and #352 (Python higher depth) are already incorporated. Recheck
the active file set before implementing each task; shared sources require
explicit predecessor reconciliation and technical review.

1. **IRMEL-ADA-056 — Typed detach result, including deferred attempts.**
   Address the missing exact `Control::detachChannel` result first. The pinned
   `Return : uint32_t` and existing exact owner handoff are sufficient to
   design the observation without guessing what non-success does physically.
   Establish linearization for immediate Close, final-child cleanup and Image
   Stop first. Use a low-complexity typed family (e.g. plain Stacked) for the
   first independently reviewed slice; keep the credit partial until all
   seven families and Image/Stacked variants are covered. Any family slices
   share ABI, common lifecycle, private Ada imports and result semantics;
   sequence those edits. Coordinate Track/Image test fixtures and CMake with
   #351 if still open and preserve #341's C2 lifetime fixes and #353's contract.
   Acceptance: compiled C11 and public Ada against deterministic mocks with all
   known returns and `UINT32_MAX`, throw, no-attempt and pending paths, guard
   rejection, failed Disable with successful detach, parent-first Close,
   Image Stop, deferred handoff, bounded Wait/drop, retry and retention. Exercise
   races and legacy ABI with focused shutdown and sanitizer tests; no new
   retry, cancellation, unload or physical-state promise. **Expected:** 0 on
   an initial family slice; at most **+1 operation (77/84)** after complete
   profile coverage and independent review. No representation gain assumed.
2. **IRMEL-ADA-057 — Automatic Buffer return evidence and bounded observation.**
   Target `Buffer::release` on owned-copy, reject/drain and stack-header paths.
   Map which attempts have an independently identifiable result and safe
   observer before designing an API. Scope does not include public `Release`
   on a descriptor, a retry policy, or access to unsupported storage. Serialize
   shared edits with 056 in `ir_stream.cpp`, `ir_stacked.cpp`, and lifecycle
   fixtures; #351 overlaps shared mock/CMake only. Require C11 and Ada mock
   oracles for exact checkout identity, release-before-header-publication,
   reentry, queue overflow, no admission, throw/refusal and unknown Return;
   use focused sanitizer and intentional-retention cases. Accept only evidence
   of one shot and bounded, nonintrusive observation with explicit loss/absence.
   **Expected:** 0 committed; reconsider **at most +1 operation** only if the
   full safe consumer release contract is demonstrated across delivery paths.
3. **IRMEL-ADA-058 — Correct derived Ada roll-up and stale live profile limits.**
   Separate evidence-policy task. Require independent review of the historical
   freeze boundary and define the current interface roll-up based on operation
   and inherited rows without modifying the frozen ledger or legacy maps.
   Correct live profile limitations only through the approved successor rules.
   Expected **0 operations, 0 representations gained**; only derived owner
   labels and live limit prose. Scope to integrated evidence/report paths;
   coordinate any transition logic with the parallel language coverage work,
   not #351's runtime changes. Accept equal operation/value/exposure sets,
   statuses, and qualification, reproducible frozen ledger hash, and negative
   controls showing that neither a listener nor a profile can gain operation
   credit from an owner roll-up. No runtime requalification needed for this
   isolated policy/evidence change unless its implementation touches those inputs.
4. **IRMEL-ADA-059 — Upstream NUC error contract (implementation gated).**
   Target `TempPoint` and its nested `NUC_TempData` gap, with an upstream issue
   first. No bridge source changes until a reviewed, pinned accessor exists.
   Then coordinate a versioned native conversion and an owned Ada value with
   both Image/Health paths and NUC mocks; shared ABI and mock/CMake can overlap
   parallel work, but no dependency on Track enum validation. Accept C11/Ada
   mock round-trip of absent vs. present (including zero), exact scalar policy,
   mixed vector elements, both routes, allocation failure and post-close
   ownership. **Expected:** 0 until the pin and review; up to **+2 representations**
   once qualified, with no gain for the already-complete registrations.
5. **IRMEL-ADA-060 — Attachment contract clarification.** Open upstream
   questions for `Control::attachChannel` and `Config`, not a generic Config
   implementation. Require a published per-family profile/flag obligation and
   lifetime matrix with real implementer confirmation before scheduling even
   one new typed choice. No code overlap for contract work; future typed paths
   share 056 lifecycle/ABI inputs and need C11/Ada refusal, identity, listener
   retention/reentry, and advertised-service qualification. Accept a documented
   safe matrix or a concrete blocked disposition. **Expected:** 0 now; at most
   **+1 operation and +1 representation** after supported alternatives are
   implemented and independently verified. Foreign ownership and undocumented
   configurations remain out of scope.
6. **IRMEL-ADA-061 — Image/Stacked storage agreement intake.** Address the
   address/delivery limits of both Buffer getters and both functional listener
   calls by collecting one identified, versioned provider contract, not by
   scheduling support for any undocumented format or memory domain. Require
   readable host ownership, negotiated extent/order/stride, encoding and reuse,
   plus stack boundaries where applicable. Never promise arbitrary provider
   pointer access. No source overlap at intake; any future narrow slice must
   coordinate ordinary/stack receive, snapshot ABI, release engine and #351's
   shared mocks. Accept independent contract review plus a testable C11/Ada
   fixture design for bounds, wrong layout/ownership, queue and release races;
   before implementation credit require mock qualification and separate
   provider-specific interoperability evidence. **Expected:** 0; no promotion
   budget for a mere external agreement or scoped subset of an operation.

No numbered implementation task for the ordinary Stacked no-op. Reopen that
decision only with changed upstream semantics or separately reviewed policy on
what constitutes a consumer declaration. Until then retain the original
denominator and distinguish coverage of safe paths from catalog completeness.

## Local qualification and delivery

| Command or check | Measured result |
| --- | --- |
| `make generate-mel-api-coverage` on refreshed main and the audit | Passed; byte-identical integrated ledger, with the audited counts above. Only the proposal list gains `irmel-ada-055`. |
| `make test-policy` (includes `make check-mel-api-coverage`) | Passed; 103 historical IR controls, 88 integrated MEL controls, plus retained source, workflow and documentation policy tests. |
| `MEL_BASE=origin/main make check-mel-api-coverage-delta` | Passed; no changed declarations, regressions, exclusions, denominator changes, promotions, qualification changes or limitation changes. |
| Inventory reproduction block (`PYTHONPATH=scripts python3 -W error -`) | Passed; 84 unique rows, 56 exposures, 117 IR values, 56 provider-only operation exclusions, exact gap IDs, matrix and inaccessible facet. The first draft assumed every factory symbol had a namespace separator; corrected the join and reran. |
| `python3 scripts/check_doc_source_integrity.py` and local Markdown link check | Passed; 827 vendor files, eight workflows and 53 local links checked. |
| `make check-ada-format`; `cargo fmt --manifest-path rust/Cargo.toml --all -- --check`; `python3 scripts/check_final_newlines.py`; `git diff --check` | Passed. GNATformat reported the existing imported C project's no-C-sources warning; the initial missing terminal newlines on the three audit files were fixed before the final check. |

This task did not rerun compiled native/Ada, provider or sanitizer campaigns:
their sources and qualification inputs are unchanged. Prior test outcomes,
including baseline failures and the narrower scope of focused sanitizer runs,
are retained in the linked task records; they are not fresh results here.
No hosted check is removed or waived. The PR records the delivered commit/tree,
incorporated main, GitHub's synthetic merge identity and hosted status at
delivery. Independent technical review is requested; no automated review,
approval, merge, auto-merge or repository protection change.
