//! Exercise TaskEvents conversion through the real shared event guard.
//! Scripted event tokens are Rust boxes and never enter the native facade.
//! Hostile view/release/diagnostic outputs are covered once by the
//! shared-helper tests in `tests/execute_task_ack.rs`.
use super::*;
use std::cell::Cell;

type Raw = sys::AmsMelIrTaskEventsV1;
type Event = sys::AmsMelIrSchedulingTaskEventsEvent;

const TYPES: [(u32, TaskEventType); 8] = [
    (sys::AMS_MEL_IR_TASK_EVENT_NOT_SET, TaskEventType::NotSet),
    (
        sys::AMS_MEL_IR_TASK_EVENT_SLEW_START,
        TaskEventType::SlewStart,
    ),
    (
        sys::AMS_MEL_IR_TASK_EVENT_SCAN_START,
        TaskEventType::ScanStart,
    ),
    (
        sys::AMS_MEL_IR_TASK_EVENT_BREAK_SCAN,
        TaskEventType::BreakScan,
    ),
    (
        sys::AMS_MEL_IR_TASK_EVENT_RESERVED_11,
        TaskEventType::Reserved11,
    ),
    (
        sys::AMS_MEL_IR_TASK_EVENT_RESERVED_12,
        TaskEventType::Reserved12,
    ),
    (
        sys::AMS_MEL_IR_TASK_EVENT_ACCEL_START,
        TaskEventType::AccelStart,
    ),
    (
        sys::AMS_MEL_IR_TASK_EVENT_ACCEL_COMPLETE,
        TaskEventType::AccelComplete,
    ),
];

struct Token {
    raw: Raw,
    releases: Rc<Cell<u32>>,
}

unsafe fn diagnostic(d: *mut c_char, c: usize, r: *mut usize) {
    // SAFETY: the shared helper supplies writable diagnostic slots or null.
    unsafe {
        if c != 0 {
            *d = 0;
        }
        if !r.is_null() {
            *r = 1;
        }
    }
}

unsafe extern "C" fn view(
    event: *const Event,
    out: *mut *const Raw,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: receive publishes a live Token; the helper supplies the outputs.
    unsafe {
        diagnostic(d, c, r);
        *out = &(*event.cast::<Token>()).raw;
    }
    sys::AMS_MEL_OK
}

unsafe extern "C" fn release(
    slot: *mut *mut Event,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: the event was transferred from Box exactly once; the slot is writable.
    unsafe {
        diagnostic(d, c, r);
        let token = Box::from_raw((*slot).cast::<Token>());
        *slot = ptr::null_mut();
        token.releases.set(token.releases.get() + 1);
    }
    sys::AMS_MEL_OK
}

fn raw(event_type: u32, scan_bar: u32, stop_number: u32, time: i64, track_id: u32) -> Raw {
    Raw {
        event_type,
        scan_bar,
        stop_number,
        system_time_ns: time,
        track_id,
    }
}

/// One guarded Receive of a scripted event, asserting exactly one release.
fn convert(value: Raw) -> Result<TaskEvents, Error> {
    let releases = Rc::new(Cell::new(0));
    let token = Box::new(Token {
        raw: value,
        releases: releases.clone(),
    });
    let result = metadata::receive_owned(
        FAMILY,
        &ReportOps { view, release },
        |out, d, c, r| {
            // SAFETY: receive supplies a writable event slot and diagnostics.
            unsafe {
                diagnostic(d, c, r);
                *out = Box::into_raw(token).cast();
            }
            sys::AMS_MEL_OK
        },
        report_from_raw,
    );
    assert_eq!(releases.get(), 1, "event must be freed exactly once");
    result
}

#[test]
fn every_published_event_type_maps_by_value() {
    for (index, (value, expected)) in TYPES.into_iter().enumerate() {
        assert_eq!(value, index as u32, "contiguous published numbering");
        assert_eq!(expected as u32, value, "Rust discriminant matches native");
        assert_eq!(TaskEventType::from_raw(value), Some(expected));
        let report = convert(raw(value, 1, 2, 3, 4)).unwrap();
        assert_eq!(report.event_type, expected);
    }
    // Reserved alternatives are 4 and 5, not their upstream name suffixes.
    assert_eq!(TaskEventType::from_raw(11), None);
    assert_eq!(TaskEventType::from_raw(12), None);
}

#[test]
fn copies_all_five_fields_with_full_width_and_signed_extrema() {
    let words = [0, 1, 0x8000_0000, 0x8000_0001, u32::MAX - 1, u32::MAX];
    let times = [i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    for (index, (value, kind)) in TYPES.into_iter().enumerate() {
        for (step, time) in times.into_iter().enumerate() {
            let scan_bar = words[(index + step) % words.len()];
            let stop_number = words[(index + 2 * step + 1) % words.len()];
            let track_id = words[(3 * index + step + 2) % words.len()];
            assert_eq!(
                convert(raw(value, scan_bar, stop_number, time, track_id)).unwrap(),
                TaskEvents {
                    event_type: kind,
                    scan_bar,
                    stop_number,
                    system_time_ns: time,
                    track_id,
                },
                "type {value}, time {time}"
            );
        }
    }
}

#[test]
fn duplicates_and_non_monotonic_sequences_are_preserved() {
    // Time goes backwards, values repeat, and NotSet follows AccelComplete.
    let sequence = [
        raw(7, 5, 5, 100, u32::MAX),
        raw(7, 5, 5, 100, u32::MAX),
        raw(0, 4, 9, -100, 0),
        raw(1, u32::MAX, 0, i64::MIN, 0x8000_0000),
        raw(4, 0, u32::MAX, i64::MAX, 0x8000_0000),
        raw(5, 0, u32::MAX, -1, 1),
    ];
    let received: Vec<_> = sequence.iter().map(|v| convert(*v).unwrap()).collect();
    for (report, value) in received.iter().zip(sequence) {
        assert_eq!(report.event_type as u32, value.event_type);
        assert_eq!(
            [report.scan_bar, report.stop_number, report.track_id],
            [value.scan_bar, value.stop_number, value.track_id]
        );
        assert_eq!(report.system_time_ns, value.system_time_ns);
    }
    assert_eq!(received[0], received[1]);
}

#[test]
fn unknown_event_types_reject_the_whole_report_after_one_release() {
    for event_type in [8, 11, 12, 0x8000_0000, u32::MAX] {
        let error = convert(raw(event_type, u32::MAX, u32::MAX, i64::MIN, u32::MAX)).unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
        assert_eq!(
            error.diagnostic(),
            Some(
                format!("Scheduling TaskEvents view returned unknown EventType value {event_type}")
                    .as_str()
            )
        );
    }
    // A rejected report does not disturb the next valid conversion.
    assert_eq!(
        convert(raw(0, 0, 0, 0, 0)).unwrap().event_type,
        TaskEventType::NotSet
    );
}

#[test]
fn event_type_is_distinct_from_task_kind_and_completion_status() {
    use std::any::TypeId;
    // Overlapping numeric values, unrelated enumerations; no conversion exists.
    assert_ne!(TypeId::of::<TaskEventType>(), TypeId::of::<TaskKind>());
    assert_ne!(
        TypeId::of::<TaskEventType>(),
        TypeId::of::<TaskCompletionStatus>()
    );
    assert_eq!(std::mem::size_of::<TaskEventType>(), 4);
}

#[test]
fn report_is_independent_of_its_released_event() {
    let report = convert(raw(5, 0x8000_0001, 7, -42, u32::MAX)).unwrap();
    // The scripted event box has been freed; the report owns plain values.
    let moved = report;
    assert_eq!(moved.event_type, TaskEventType::Reserved12);
    assert_eq!(moved.scan_bar, 0x8000_0001);
    assert_eq!(moved.system_time_ns, -42);
    assert_eq!(moved.track_id, u32::MAX);
}
