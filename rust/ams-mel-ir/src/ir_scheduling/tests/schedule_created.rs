//! Exercise nested conversion through the real shared event guard. Scripted
//! event tokens are Rust boxes and never enter the native facade.
use super::*;
use crate::test_allocator::FAIL_SIZE;
use std::cell::Cell;

type Raw = sys::AmsMelIrSchedCreatedRepV1;
type Activity = sys::AmsMelIrActivityRecordV1;
type Event = sys::AmsMelIrSchedulingCreatedEvent;

const ACTIVITY: Activity = Activity {
    activity_id: 0x8000_0004,
    task_id: sys::AMS_MEL_IR_TASK_RESERVED_6,
    track_id: i32::MIN,
    position: sys::AmsMelIrRangeAzElV1 {
        range_m: -0.0,
        azimuth_rad: f64::from_bits(1),
        elevation_rad: f64::NEG_INFINITY,
        range_rate_mps: f64::from_bits(0x7ff8_0000_0000_0abc),
    },
    duration_ns: i64::MAX,
};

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

/// # Safety
/// If structurally valid and nonempty, `span` must refer to live, immutable
/// activity records for the duration of this call.
unsafe fn convert(
    span: sys::AmsMelIrActivitySpanV1,
    scalar_count: u32,
) -> Result<SchedCreatedRep, Error> {
    let releases = Rc::new(Cell::new(0));
    let token = Box::new(Token {
        raw: Raw {
            command_id: u32::MAX,
            scan_id: 0x8000_0002,
            estimated_duration_ns: i64::MIN,
            activity_count: scalar_count,
            activities: span,
        },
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
        // SAFETY: the caller maintains the span throughout this guarded copy.
        |raw| unsafe { report_from_raw(raw) },
    );
    assert_eq!(releases.get(), 1, "event must be freed before returning");
    result
}

fn from_slice(activities: &[Activity], scalar_count: u32) -> Result<SchedCreatedRep, Error> {
    // SAFETY: the slice keeps all initialized elements live through conversion.
    unsafe {
        convert(
            sys::AmsMelIrActivitySpanV1 {
                data: activities.as_ptr(),
                size: activities.len(),
            },
            scalar_count,
        )
    }
}

#[test]
fn copies_before_event_release_with_independent_count() {
    let report = from_slice(&[ACTIVITY], u32::MAX).unwrap();
    assert_eq!(report.command_id, u32::MAX);
    assert_eq!(report.scan_id, 0x8000_0002);
    assert_eq!(report.estimated_duration_ns, i64::MIN);
    assert_eq!(report.activity_count, u32::MAX);
    let [activity] = report.activities.as_slice() else {
        panic!("expected one activity");
    };
    assert_eq!(activity.activity_id, ACTIVITY.activity_id);
    assert_eq!(activity.task_id, TaskKind::Reserved6);
    assert_eq!(activity.track_id, i32::MIN);
    assert_eq!(activity.duration_ns, i64::MAX);
    let p = activity.position;
    assert_eq!(
        [p.range_m, p.azimuth_rad, p.elevation_rad, p.range_rate_mps].map(f64::to_bits),
        [
            0x8000_0000_0000_0000,
            1,
            0xfff0_0000_0000_0000,
            0x7ff8_0000_0000_0abc
        ]
    );
}

#[test]
fn rejects_invalid_tasks_atomically_at_every_sampled_position() {
    for index in [0, 150, 299] {
        for task_id in [17, u32::MAX] {
            let mut activities = vec![ACTIVITY; 300];
            activities[index].task_id = task_id;
            let error = from_slice(&activities, 0).unwrap_err();
            assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
        }
    }
}

#[test]
fn validates_span_before_any_read() {
    let aligned = &ACTIVITY as *const Activity;
    let misaligned = aligned.cast::<u8>().wrapping_add(1).cast();
    for (data, size) in [
        (ptr::null(), 1),
        (misaligned, 1),
        (
            aligned,
            isize::MAX as usize / mem::size_of::<Activity>() + 1,
        ),
        (aligned, usize::MAX),
    ] {
        // SAFETY: every nonempty span is structurally invalid and rejected before access.
        let error = unsafe { convert(sys::AmsMelIrActivitySpanV1 { data, size }, 0) }.unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
    }
    // SAFETY: the native NULL/0 representation requires no backing storage.
    let empty = unsafe {
        convert(
            sys::AmsMelIrActivitySpanV1 {
                data: ptr::null(),
                size: 0,
            },
            u32::MAX,
        )
    }
    .unwrap();
    assert_eq!(empty.activity_count, u32::MAX);
    assert!(empty.activities.is_empty());
}

#[test]
fn rust_allocation_failure_releases_event_and_next_copy_recovers() {
    let activities = vec![ACTIVITY; 300];
    FAIL_SIZE.set(activities.len() * mem::size_of::<ActivityRecord>());
    let result = from_slice(&activities, 0);
    assert_eq!(FAIL_SIZE.replace(0), 0, "reservation did not hit failpoint");
    assert_eq!(result.unwrap_err().kind(), &ErrorKind::InternalError);
    assert_eq!(from_slice(&activities, 0).unwrap().activities.len(), 300);
}
