"""Bounded Rust evidence profile for the Track candidate hot-region span.

These are checks of active Rust syntax, not a Rust interpreter. The accepted
shape connects the raw span, fallible element map, selected event arm, guarded
receiver, and executable regression assertions. Unsupported refactors require
review rather than falling back to name or substring searches.
"""
import re

from mel_inventory import require
from mel_rust_abi import PATH as SYS, PREFIX, consumer_tokens
from mel_rust_enums import DECIMAL, declarations, export_chain, flatten, groups, items, scope

LIB = 'rust/ams-mel-ir/src/lib.rs'
META = 'rust/ams-mel-ir/src/ir_track/metadata.rs'
CANDIDATE = META[:-3]+'/candidate.rs'
TESTS = META[:-3]+'/tests.rs'
OWNER = 'rust/ams-mel-ir/src/metadata_owner.rs'
CONSTANT_PREFIX = 'AMS_MEL_IR_HOT_REGION_'
PROFILE = 'track_candidate_span'
ALTERNATIVES = 'candidate_prefix_and_float_bits'
FAILURE = 'candidate_conversion_releases_the_event'
RECEIVE = 'impl TrackMetadataStream.receive'


def check_profile(spec, prefix):
    config = spec['enum']
    require(prefix is not None and spec['public'] == CANDIDATE and spec['symbol'] == 'HotRegionType' and
            config == dict(upstream_prefix=prefix, regression=PROFILE, field='kind', converter='copy_hot_region',
                           test=TESTS, alternatives=ALTERNATIVES, unknown=FAILURE, unknown_fixture='candidate_view'),
            'unsupported Rust collection-element enum evidence')


def tokens(code):
    return tuple(groups(consumer_tokens(code, keep_literals=True)))


def statements(parts):
    return tuple(items(parts))


def exactly(actual, expected, diagnostic):
    require(actual == tokens(expected), diagnostic)


def body(sources, path, unit, signature):
    code = tokens(scope(sources, path, unit))
    require(code and isinstance(code[-1], tuple) and code[-1][0] == '{', 'missing Rust evidence body: '+unit)
    exactly(code[:-1], signature, 'unexpected Rust evidence signature: '+unit)
    return code[-1][1:-1]


def arms(block):
    """Split match arms at their top level; block arms can omit the comma."""
    require(isinstance(block, tuple) and block[0] == '{', 'missing Rust evidence match block')
    left = []
    result = {}
    for part in block[1:-1]:
        # A block ends an arm only when it is the expression immediately after
        # =>. Groups in e.g. a function application are opaque siblings.
        if part == ',' or isinstance(part, tuple) and part[0] == '{' and left[-2:] == ['=', '>']:
            if left:
                pending = tuple(left) + ((part,) if part != ',' else ())
                match = next((i for i in range(len(pending)-1) if pending[i:i+2] == ('=', '>')), -1)
                require(match > 0 and pending[:match] not in result, 'invalid or duplicate Rust evidence arm')
                result[pending[:match]] = pending[match+2:]
                left = []
        else:
            left.append(part)
    require(not left, 'unterminated Rust evidence arm')
    return result


def context_has(sources, path, *expected):
    # Ordinary imports/modules must occur as unconditional top-level items.
    available = declarations(sources.read(path))
    for statement in expected:
        require(available.count(tokens(statement)) == 1, 'missing Rust collection context: '+path+'#'+statement)


def view_version(sources):
    available = declarations(sources.read(META))
    versions = [version for version in (2, 3) if available.count(
        tokens(f'type View = sys::AmsMelIrTrackMetadataEventV{version};')) == 1]
    require(len(versions) == 1, 'missing or ambiguous Rust Track view version')
    return versions[0]


def conversion(sources, version):
    context_has(sources, CANDIDATE, 'use super::{checked_span, copy_mapped, protocol, sys, Error};')
    context_has(sources, META, 'use super::*;', 'use crate::metadata_owner::{Owned, Release};',
                'type Event = sys::AmsMelIrTrackMetadataEvent;')
    context_has(sources, 'rust/ams-mel-ir/src/ir_track.rs', 'use super::*;')
    context_has(sources, LIB, 'use ams_mel_sys as sys;', 'mod metadata_owner;')
    event = statements(body(sources, META, 'convert_event',
                            'unsafe fn convert_event(view: &View) -> Result<TrackMetadataEvent, Error>'))
    if version == 2:
        match = tokens('let kind = match view.base.kind')
        require(len(event) == 3 and event[0] == tokens('use UnsupportedTrackMetadataKind as Unsupported;') and
                len(event[1]) >= 2 and event[1][:-2] == match and event[1][-1] == ';' and
                event[2] == tokens('Ok(TrackMetadataEvent::Unsupported(kind))'), 'missing active Rust event dispatch')
        event_arms = arms(event[1][-2])
    else:
        require(len(event) == 1 and event[0][:-1] == tokens('match view.base.base.kind'),
                'missing active Rust v3 event dispatch')
        event_arms = arms(event[0][-1])
    tag_prefix = 'sys::AMS_MEL_IR_TRACK_METADATA_'
    require(tuple(event_arms) == tuple(tokens(tag_prefix+suffix) for suffix in (
        'REQUEST_SYSTEM_TRACK_DATA', 'IRST_TRACK_REPORT', 'CANDIDATE_OBJECT_MESSAGE',
        'CANDIDATE_OBJECT_PREPROC_MESSAGE')) + (('other',),), 'ambiguous active Rust candidate event dispatch')
    selected = event_arms[tokens(tag_prefix+'CANDIDATE_OBJECT_MESSAGE')]
    exactly(selected, '''{
        let message = unsafe { candidate::convert_candidate(&view.candidate_object_message) }?;
        return Ok(TrackMetadataEvent::CandidateObjectMessage(message));
    }''' if version == 2 else '''{
        let message = unsafe { candidate::convert_candidate(&view.base.candidate_object_message) }?;
        Ok(TrackMetadataEvent::CandidateObjectMessage(message))
    }''', 'missing fallible candidate event dispatch')
    if version == 3:
        for tag, expected in (
            ('REQUEST_SYSTEM_TRACK_DATA', '''{
                let request = view.base.base.request_system_track_data;
                Ok(TrackMetadataEvent::RequestSystemTrackData(RequestSystemTrackData {
                    system_time_ns: request.system_time_ns, command_id: request.command_id,
                    request_id: request.request_id, track_id: request.track_id,
                },))
            }'''),
            ('IRST_TRACK_REPORT', '''{
                Ok(TrackMetadataEvent::IrstTrackReport(report::convert_report(&view.base.base.track_report,)?))
            }'''),
            ('CANDIDATE_OBJECT_PREPROC_MESSAGE', '''{
                let message = unsafe { candidate::convert_preproc(&view.candidate_object_preproc_message) }?;
                Ok(TrackMetadataEvent::CandidateObjectPreProcMessage(message))
            }'''),
        ):
            exactly(event_arms[tokens(tag_prefix+tag)], expected, 'incorrect Rust v3 projection: '+tag)
        exactly(event_arms[('other',)], 'Err(protocol(&format!("unknown Track metadata event kind {other}")))',
                'missing Rust v3 unknown tag rejection')

    message = body(sources, CANDIDATE, 'convert_candidate',
                   'pub(super) unsafe fn convert_candidate(raw: &sys::AmsMelIrCandidateObjectMessageV1,) '
                   '-> Result<CandidateObjectMessage, Error>')
    exactly(message, '''
        let count = usize::from(raw.header.number_of_cos);
        if u32::from(raw.header.number_of_cos) > sys::AMS_MEL_IR_MAX_CANDIDATE_OBJECTS
            || count != raw.candidate_objects.size {
            return Err(protocol("inconsistent Track candidate-object count"));
        }
        if raw.hot_regions.size > i32::MAX as usize {
            return Err(protocol("native Track hot-region span length is too large"));
        }
        let (hot_regions, candidate_objects) = unsafe {
            (checked_span(raw.hot_regions.data, raw.hot_regions.size, "Track hot-region",)?,
             checked_span(raw.candidate_objects.data, raw.candidate_objects.size, "Track candidate-object",)?,)
        };
        Ok(CandidateObjectMessage {
            header: CandidateObjectHeader {
                number_of_cos: raw.header.number_of_cos,
                stack_frame_index: raw.header.stack_frame_index,
                cfar: raw.header.cfar,
                validity_flag_bitfield: raw.header.validity_flag_bitfield,
                tov_utc_ns: raw.header.tov_utc_ns,
                hot_regions: copy_mapped(hot_regions, "Track hot regions", copy_hot_region)?,
            },
            inertial_state: copy_inertial_state(raw.inertial_state),
            candidate_objects: copy_mapped(candidate_objects, "Track candidate objects", |raw| {
                Ok(copy_candidate_object(raw))
            })?,
        })''', 'missing owned, fallible collection-element conversion')
    element = statements(body(sources, CANDIDATE, 'copy_hot_region',
                              'fn copy_hot_region(raw: &sys::AmsMelIrHotRegionV1) -> Result<HotRegion, Error>'))
    require(len(element) == 2 and len(element[0]) >= 2 and element[0][:-2] == tokens('let kind = match raw.kind'),
            'missing HotRegion enum projection')
    unknown = arms(element[0][-2]).get(('other',))
    exactly(unknown, 'return Err(protocol(&format!("unknown Track hot-region type {other}")))',
            'missing unknown Rust discriminant rejection or diagnostic')
    exactly(element[1], '''Ok(HotRegion {
        kind, size: raw.size, top: raw.top, left: raw.left, right: raw.right, bottom: raw.bottom,
    })''', 'missing HotRegion geometry projection')
    exactly(body(sources, LIB, 'copy_mapped',
                 'fn copy_mapped<T, U>(values: &[T], field: &str, mut map: impl FnMut(&T) -> Result<U, Error>,) '
                 '-> Result<Vec<U>, Error>'), '''
        let mut owned = reserve_owned(values.len(), field)?;
        for value in values { owned.push(map(value)?); }
        Ok(owned)''', 'Rust element errors must prevent publishing the owned collection')
    exactly(body(sources, LIB, 'checked_span',
                 "unsafe fn checked_span<'a, T>(data: *const T, size: usize, field: &str) -> Result<&'a [T], Error>"), '''
        if size == 0 { return Ok(&[]); }
        if data.is_null() {
            return Err(protocol(&format!("native {field} span has a null pointer with nonzero size")));
        }
        if !(data as usize).is_multiple_of(mem::align_of::<T>()) {
            return Err(protocol(&format!("native {field} span is misaligned")));
        }
        if size > isize::MAX as usize / mem::size_of::<T>().max(1) {
            return Err(protocol(&format!("native {field} span length is too large")));
        }
        Ok(unsafe { slice::from_raw_parts(data, size) })''', 'Rust converter must map the checked active span')


def ownership(sources, version):
    exactly(body(sources, META, RECEIVE, 'pub fn receive(&mut self, timeout_ms: u32) -> Result<TrackMetadataEvent, Error>'), '''
        let raw = self.live()?;
        receive_with(sys::ams_mel_ir_track_metadata_event_close, |out, d, c, r| {
            unsafe { sys::ams_mel_ir_track_metadata_receive(raw, timeout_ms, out, d, c, r) }
        }, sys::ams_mel_ir_track_metadata_event_view_v2,)'''.replace('_view_v2', f'_view_v{version}'),
            'public Rust receiver bypasses audited owner path')
    exactly(body(sources, META, 'receive_with', '''fn receive_with(
        close: Release<Event>, receive: impl FnOnce(*mut *mut Event, *mut c_char, usize, *mut usize) -> i32,
        event_view: EventView,) -> Result<TrackMetadataEvent, Error>'''), '''
        let mut event = Owned::empty(close);
        call_with_diagnostic(|d, c, r| receive(&mut event.raw, d, c, r))?;
        if !event.is_open() {
            return Err(protocol("Track metadata Receive succeeded without an event",));
        }
        let mut view = ptr::null();
        call_with_diagnostic(|d, c, r| { unsafe { event_view(event.raw, &mut view, d, c, r) } })?;
        let view = unsafe { checked_span(view, 1, "Track metadata event view") }?;
        let snapshot = unsafe { convert_event(&view[0]) }?;
        event.release("Track metadata event")?;
        Ok(snapshot)''', 'Rust receiver must guard conversion and release before success')
    exactly(body(sources, OWNER, 'impl<T> Owned<T>.empty', 'pub(crate) fn empty(release: Release<T>) -> Self'),
            'Self { raw: ptr::null_mut(), release, }', 'Rust event guard must use the passed release')
    exactly(body(sources, OWNER, 'impl<T> Owned<T>.release',
                 'pub(crate) fn release(&mut self, family: &str) -> Result<(), Error>'), '''
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        if raw.is_null() { return Ok(()); }
        call_with_diagnostic(|d, c, r| { unsafe { (self.release)(&mut raw, d, c, r) } })?;
        if !raw.is_null() {
            return Err(protocol(&format!("{family} release succeeded without clearing its handle")));
        }
        Ok(())''', 'Rust success path must release the native event exactly once')
    exactly(body(sources, OWNER, 'impl<T> Drop for Owned<T>.drop', 'fn drop(&mut self)'), '''
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        if !raw.is_null() {
            let _ = unsafe { (self.release)(&mut raw, ptr::null_mut(), 0, ptr::null_mut()) };
        }''', 'Rust error path must release the native event')


def regression_body(sources, name):
    return statements(body(sources, TESTS, name, '#[test] fn '+name+'()'))


def loop(statement, head, diagnostic):
    require(statement and isinstance(statement[-1], tuple) and statement[-1][0] == '{', diagnostic)
    exactly(statement[:-1], head, diagnostic)
    return statements(statement[-1][1:-1])


def alternatives(sources, mapping, version):
    test = regression_body(sources, ALTERNATIVES)
    require(len(test) >= 4, 'missing Rust collection alternatives regression')
    ordered = sorted(mapping, key=mapping.get)
    require([mapping[v] for v in ordered] == list(range(len(ordered))),
            'Rust collection fixture does not exercise the pinned discriminant range')
    count = len(ordered)
    exactly(test[0], 'let mut objects = [sys::AmsMelIrCandidateObjectV1::default(); 900];',
            'missing Rust candidate backing array')
    exactly(test[1], f'let mut regions = [sys::AmsMelIrHotRegionV1::default(); {count}];',
            'missing Rust hot-region backing array')
    initialize = loop(test[2], f'for (region, kind) in regions.iter_mut().zip(0..{count})',
                      'missing initialization of all Rust raw alternatives')
    require(initialize == statements(tokens('region.kind = kind; region.top = u16::MAX;')),
            'Rust hot-region fixture does not set the active discriminant')
    # Unrelated object extremum assignments can coexist, but must not alter
    # the region backing, selection, or reachability of the conversion loop.
    scalar = r'(?:- ?)?[0-9][\w]*(?: \. [0-9][\w]*)?|[iuf](?:32|64) :: \w+(?: \( [0-9]\w* \))?'
    require(all(re.fullmatch(r'objects \[ [0-9]+ \](?: \. \w+)+ = (?:'+scalar+r') ;', flatten(s))
                for s in test[3:-1]), 'unrelated statements before Rust collection regression')
    cases = loop(test[-1], f'for (count, hot_count) in [(0,0),(0,1),(1,0),(1,1),(900,{count})]',
                 'Rust collection regression must pass the complete backing span')
    setup = statements(tokens('''
        let mut view = candidate_view();
        let raw = &mut view.candidate_object_message;
        raw.header.number_of_cos = count;
        raw.header.stack_frame_index = u16::MAX;
        raw.header.tov_utc_ns = i64::MIN;
        raw.header.cfar = f32::from_bits(0x7fc0_0012);
        raw.candidate_objects.size = usize::from(count);
        raw.hot_regions.size = hot_count;
        if count != 0 { raw.candidate_objects.data = objects.as_ptr(); }
        if hot_count != 0 { raw.hot_regions.data = regions.as_ptr(); }
        let TrackMetadataEvent::CandidateObjectMessage(message) = (unsafe { convert_event(&view) }).unwrap()
            else { panic!("expected candidate metadata") };
        assert_eq!(message.header.number_of_cos, count);
        assert_eq!(message.header.stack_frame_index, u16::MAX);
        assert_eq!(message.header.validity_flag_bitfield, 0);
        assert_eq!(message.header.tov_utc_ns, i64::MIN);
        assert_eq!(message.header.cfar.to_bits(), 0x7fc0_0012);
        assert_eq!(message.header.hot_regions.len(), hot_count);
        assert_eq!(message.candidate_objects.len(), usize::from(count));'''.replace(
            'view.candidate_object_message', candidate_path(version))))
    require(cases[:len(setup)] == setup and len(cases) > len(setup),
            'Rust alternatives regression does not convert and assert the active candidate span')
    variants = ', '.join('HotRegionType::'+v for v in ordered)
    comparison = loop(cases[len(setup)], f'for (region, kind) in message.header.hot_regions.iter().zip([{variants},])',
                      'missing or incorrect Rust collection variant comparison')
    require(comparison == statements(tokens('assert_eq!(region.kind, kind); assert_eq!(region.top, u16::MAX);')),
            'Rust collection assertion does not compare the converted enum')
    # The early empty-span iterations must not bypass later full-span cases.
    exactly(tuple(part for s in cases[len(setup)+1:] for part in s), '''
        if let Some(object) = message.candidate_objects.first() {
            assert_eq!(object.system_time_ns, i64::MIN);
            assert_eq!(object.sensor_index, u32::MAX);
            assert_eq!(object.detection_category, u32::MAX);
            assert_eq!(object.subpixel.row.to_bits(), (-0.0_f64).to_bits());
            assert_eq!(object.subpixel.column.to_bits(), 1);
            assert_eq!(object.intensity.to_bits(), objects[0].intensity.to_bits());
            assert_eq!(object.signal_to_noise_ratio, f64::NEG_INFINITY);
            assert_eq!(object.signal_to_interference_ratio, f64::MAX);
        }
        if count == 900 {
            assert_eq!(message.candidate_objects[899].system_time_ns, i64::MAX);
            assert_eq!(message.candidate_objects[1..899], vec![message.candidate_objects[1]; 898]);
        }''', 'Rust alternatives regression can bypass a full-span case')


def candidate_path(version):
    return 'view.candidate_object_message' if version == 2 else 'view.base.candidate_object_message'


def rejection(sources, mapping, version):
    test = regression_body(sources, FAILURE)
    require(len(test) == 7, 'missing Rust collection error/ownership regression')
    exactly(test[0], '''unsafe extern "C" fn view_from_probe(
        event: *const Event, slot: *mut *const View, out: *mut c_char, capacity: usize, required: *mut usize,
    ) -> i32 {
        unsafe { slot.write(event.cast()) };
        diagnostic(out, capacity, required, c"");
        sys::AMS_MEL_OK
    }''', 'Rust regression must view the received event')
    array = re.fullmatch(r'let regions = \[ sys :: AmsMelIrHotRegionV1 \{ kind : ('+DECIMAL+
                         r') , \. \. Default :: default \( \) \} \] ;', flatten(test[1]))
    require(array and int(array[1]) < 2**32 and int(array[1]) not in mapping.values(),
            'Rust collection regression does not inject an unknown discriminant')
    invalid = array[1]
    expected = statements(tokens('''
        let valid_regions = [sys::AmsMelIrHotRegionV1 { kind: sys::AMS_MEL_IR_HOT_REGION_MASK, ..Default::default() }];
        let objects = [sys::AmsMelIrCandidateObjectV1 { sensor_index: 123, ..Default::default() }];
        let bad_pointer = ptr::dangling::<u8>();
        let before = releases();'''))
    require(test[2:6] == expected, 'missing success backing or release baseline in Rust collection regression')
    cases = loop(test[6], f'''for (index, expected) in [
        Some("inconsistent Track candidate-object count"), Some("inconsistent Track candidate-object count"),
        Some("native Track candidate-object span has a null pointer"), Some("native Track candidate-object span is misaligned"),
        Some("native Track hot-region span has a null pointer"), Some("native Track hot-region span is misaligned"),
        Some("native Track hot-region span length is too large"), Some("unknown Track hot-region type {invalid}"),
        None, None,].into_iter().enumerate()''', 'missing specific Rust unknown-discriminant failure case')
    # Keep block groups intact (the flat statement splitter ends at a closing
    # `if` block, not its `else`). Compare the setup and postconditions as one
    # sequence around the indexed input selection.
    case_tokens = tuple(part for statement in cases for part in statement)
    start = tokens(f'let mut view = candidate_view(); let raw = &mut {candidate_path(version)}; match index')
    require(case_tokens[:len(start)] == start and len(case_tokens) > len(start),
            'Rust rejection regression does not set up the active candidate event')
    selections = arms(case_tokens[len(start)])
    setup = tokens('''{
        0 => raw.header.number_of_cos = 1,
        1 => { raw.header.number_of_cos = 901; raw.candidate_objects.size = 901; }
        2 | 3 => {
            raw.header.number_of_cos = 1;
            raw.candidate_objects.size = 1;
            if index == 3 { raw.candidate_objects.data = bad_pointer.cast(); }
        }
        4 => raw.hot_regions.size = 1,
        5 => { raw.hot_regions.size = 1; raw.hot_regions.data = bad_pointer.cast(); }
        6 => raw.hot_regions.size = usize::MAX,
        8 => { raw.hot_regions.size = usize::MAX;
               view.base.kind = sys::AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA; }
        _ => unreachable!(),
    }'''.replace('view.base.kind', 'view.base.base.kind' if version == 3 else 'view.base.kind'))[0]
    require({k: v for k, v in selections.items() if k not in (('7',), ('9',))} == arms(setup),
            'Rust ownership regression can bypass its success or rejection case')
    exactly(selections.get(('7',)), '{ raw.hot_regions.size = 1; raw.hot_regions.data = regions.as_ptr(); }',
            'Rust unknown discriminant is not in the converted span')
    exactly(selections.get(('9',)), '''{
        raw.header.number_of_cos = 1;
        raw.candidate_objects.data = objects.as_ptr();
        raw.candidate_objects.size = 1;
        raw.hot_regions.data = valid_regions.as_ptr();
        raw.hot_regions.size = 1;
    }''', 'Rust release regression does not exercise the successful collection path')
    require(tuple(selections) == tuple(tokens(p) for p in ('0', '1', '2 | 3', '4', '5', '6', '7', '8', '9', '_')),
            'unexpected branches in Rust collection ownership regression')
    exactly(case_tokens[len(start)+1:], '''
        let result = receive_with(consume::<Event>, |slot, d, c, r| {
            unsafe { slot.write(ptr::from_mut(&mut view).cast()) };
            diagnostic(d, c, r, c"");
            sys::AMS_MEL_OK
        }, view_from_probe,);
        if let Some(expected) = expected {
            let failure = result.unwrap_err();
            assert_eq!(failure.kind(), &ErrorKind::ProtocolInconsistency);
            assert!(failure.diagnostic().unwrap().contains(expected), "{failure:?}");
        } else if index == 8 {
            assert!(matches!(result.unwrap(), TrackMetadataEvent::RequestSystemTrackData(_)));
        } else {
            let TrackMetadataEvent::CandidateObjectMessage(message) = result.unwrap() else {
                panic!("expected candidate metadata")
            };
            assert_eq!(message.candidate_objects[0].sensor_index, 123);
            assert_eq!(message.header.hot_regions[0].kind, HotRegionType::Mask);
        }
        assert_eq!(releases(), before + index + 1);''', 'Rust regression must assert the actual result and release count')


def validate(sources, mapping, checkpoints):
    version = view_version(sources)
    conversion(sources, version)
    ownership(sources, version)
    context_has(sources, TESTS, 'use super::*;', 'use std::cell::Cell;', 'use std::ffi::CStr;',
                'thread_local! { static RELEASES: Cell<usize> = const { Cell::new(0) }; }')
    fixture = '''View {
        base: sys::AmsMelIrTrackMetadataEventV1 {
            kind: sys::AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE, ..Default::default()
        }, ..Default::default()
    }'''
    if version == 3:
        fixture = '''View { base: sys::AmsMelIrTrackMetadataEventV2 {
            base: sys::AmsMelIrTrackMetadataEventV1 {
                kind: sys::AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE, ..Default::default()
            }, ..Default::default()
        }, ..Default::default() }'''
    exactly(body(sources, TESTS, 'candidate_view', 'fn candidate_view() -> View'), fixture,
            'Rust collection fixture does not select the active candidate event')
    exactly(body(sources, TESTS, 'consume', '''unsafe extern "C" fn consume<T>(
        slot: *mut *mut T, out: *mut c_char, capacity: usize, required: *mut usize,
    ) -> i32'''), '''
        unsafe { slot.write(ptr::null_mut()) };
        RELEASES.with(|n| n.set(n.get() + 1));
        diagnostic(out, capacity, required, c"");
        sys::AMS_MEL_OK''', 'Rust release probe must count ownership consumption')
    exactly(body(sources, TESTS, 'releases', 'fn releases() -> usize'), 'RELEASES.with(Cell::get)',
            'Rust assertion must measure actual probe releases')
    exactly(body(sources, TESTS, 'diagnostic',
                 'fn diagnostic(out: *mut c_char, capacity: usize, required: *mut usize, text: &CStr)'), '''
        let bytes = text.to_bytes_with_nul();
        unsafe {
            if !required.is_null() { required.write(bytes.len()); }
            if !out.is_null() {
                assert!(capacity >= bytes.len());
                ptr::copy_nonoverlapping(bytes.as_ptr().cast(), out, bytes.len());
            }
        }''', 'Rust regression requires a successful view/receive diagnostic')
    alternatives(sources, mapping, version)
    rejection(sources, mapping, version)
    for type_name in ('HotRegion', 'CandidateObjectHeader', 'CandidateObjectMessage'):
        export_chain(sources, CANDIDATE, type_name)
    if checkpoints is not None:
        required = evidence_units()
        require(required <= checkpoints, 'missing Rust collection-element source scope: '+
                ', '.join(path+'#'+unit for path, unit in sorted(required - checkpoints)))
        require(abi_units(sources) <= checkpoints,
                'missing Rust collection-element ABI declaration scope')


def abi_units(sources):
    abi = sources.rust_abi()
    # Explicit View/Event aliases have been checked above. Do not treat
    # unrelated references elsewhere in crate-root residue as span inputs.
    roots = {f'AmsMelIrTrackMetadataEventV{view_version(sources)}', 'AmsMelIrTrackMetadataEvent'}
    for path, unit in evidence_units():
        if unit != '@context':
            roots |= abi.references(scope(sources, path, unit))
    return {(SYS, PREFIX+name) for name in roots}


def evidence_units():
    return {(path, unit) for path, units in (
        (CANDIDATE, ('@context', 'copy_hot_region', 'convert_candidate', 'copy_inertial_state', 'copy_candidate_object')),
        (META, ('@context', 'receive_with', 'convert_event', RECEIVE, 'impl TrackMetadataStream.live')),
        (LIB, ('@context', 'protocol', 'copy_mapped', 'checked_span', 'reserve_owned', 'call_with_diagnostic')),
        (OWNER, ('@context', 'impl<T> Owned<T>.empty', 'impl<T> Owned<T>.is_open',
                 'impl<T> Owned<T>.release', 'impl<T> Drop for Owned<T>.drop')),
        (TESTS, ('@context', 'candidate_view', 'consume', 'releases', 'diagnostic', ALTERNATIVES, FAILURE)),
    ) for unit in units}
