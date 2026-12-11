//! Family-specific conversion and ownership seams. Boxed test tokens never
//! enter the native facade; the shared helper matrix lives in ExecuteTaskAck.
use super::*;
use std::cell::Cell;

type Raw = sys::AmsMelIrTaskExecutingRepV1;
type Meta = sys::AmsMelIrSchedulingRepMetadata;
type Event = sys::AmsMelIrSchedulingRepEvent;

const RAW: Raw = Raw {
    command_id: u32::MAX,
    activity_id: 0x8000_0000,
    request_id: 0x8000_0001,
    task: sys::AMS_MEL_IR_TASK_RESERVED_6,
    estimated_duration_ns: i64::MIN,
    track_id: i32::MAX,
    previous_activity_id: 0,
    previous_request_id: 0xffff_fffe,
    previous_task: sys::AMS_MEL_IR_TASK_IRST_MTT,
    previous_task_status: sys::AMS_MEL_IR_TASK_COMP_STATUS_TIMEOUT,
};

#[test]
fn all_fields_and_signed_extrema() {
    let expected = TaskExecutingRep {
        command_id: u32::MAX,
        activity_id: 0x8000_0000,
        request_id: 0x8000_0001,
        task: TaskKind::Reserved6,
        estimated_duration_ns: i64::MIN,
        track_id: i32::MAX,
        previous_activity_id: 0,
        previous_request_id: 0xffff_fffe,
        previous_task: TaskKind::IrstMtt,
        previous_task_status: TaskCompletionStatus::Timeout,
    };
    assert_eq!(report_from_raw(&RAW).unwrap(), expected);
    for (duration, track) in [(i64::MAX, i32::MIN), (-987_654_321, -2), (0, 0)] {
        assert_eq!(
            report_from_raw(&Raw {
                estimated_duration_ns: duration,
                track_id: track,
                ..RAW
            })
            .unwrap(),
            TaskExecutingRep {
                estimated_duration_ns: duration,
                track_id: track,
                ..expected
            },
        );
    }
}

#[test]
fn both_enum_domains_match_native_constants() {
    use TaskCompletionStatus as C;
    use TaskKind as T;
    let tasks = [
        T::NoTask,
        T::AbortTask,
        T::IrstCamCal,
        T::CamCal,
        T::IrstBoresight,
        T::Idle,
        T::IrstScan,
        T::IrstPosition,
        T::IrstStt,
        T::IrstMtt,
        T::IrstUpdate,
        T::Reserved1,
        T::Reserved2,
        T::Reserved3,
        T::Reserved4,
        T::Reserved5,
        T::Reserved6,
    ];
    let statuses = [
        (C::NoTask, sys::AMS_MEL_IR_TASK_COMP_STATUS_NO_TASK),
        (C::Complete, sys::AMS_MEL_IR_TASK_COMP_STATUS_COMPLETE),
        (C::Timeout, sys::AMS_MEL_IR_TASK_COMP_STATUS_TIMEOUT),
        (C::Abort, sys::AMS_MEL_IR_TASK_COMP_STATUS_ABORT),
        (C::Skipped, sys::AMS_MEL_IR_TASK_COMP_STATUS_SKIPPED),
    ];
    // TaskKind discriminants are already individually bound to the ABI by
    // prioritized::tests. Here every value goes through both inbound slots.
    for (i, &task) in tasks.iter().enumerate() {
        let previous = tasks[tasks.len() - 1 - i];
        for (status, raw_status) in statuses {
            assert_eq!(status as u32, raw_status);
            let copied = report_from_raw(&Raw {
                task: task as u32,
                previous_task: previous as u32,
                previous_task_status: raw_status,
                ..RAW
            })
            .unwrap();
            assert_eq!(
                (
                    copied.task,
                    copied.previous_task,
                    copied.previous_task_status
                ),
                (task, previous, status)
            );
        }
    }
}

type Releases = Rc<Cell<usize>>;

struct Token<T> {
    releases: Releases,
    data: T,
}

unsafe fn diagnostic(d: *mut c_char, c: usize, r: *mut usize) {
    // SAFETY: seams receive diagnostic storage from the shared helpers.
    unsafe {
        if c != 0 {
            *d = 0;
        }
        if !r.is_null() {
            *r = 1;
        }
    }
}

unsafe extern "C" fn release<H, T>(
    slot: *mut *mut H,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: only used with a live, uniquely owned Box<Token<T>>. Simulate
    // consumption with failure and an uncleared output; retry would double-free.
    unsafe {
        diagnostic(d, c, r);
        let token = Box::from_raw((*slot).cast::<Token<T>>());
        token.releases.set(token.releases.get() + 1);
    }
    sys::AMS_MEL_INTERNAL_ERROR
}

type Read = (Raw, i32, i32);

unsafe extern "C" fn view(
    event: *const Event,
    out: *mut *const Raw,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: receive publishes the boxed event and the helper guards it.
    unsafe {
        diagnostic(d, c, r);
        let token = &*event.cast::<Token<Read>>();
        *out = &token.data.0;
        token.data.2
    }
}

unsafe extern "C" fn receive(
    owner: *mut Meta,
    _timeout: u32,
    out: *mut *mut Event,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: scripted Open publishes this box; output starts null and is writable.
    unsafe {
        diagnostic(d, c, r);
        let read = &(*owner.cast::<Token<(Read, Releases)>>()).data;
        *out = Box::into_raw(Box::new(Token {
            releases: read.1.clone(),
            data: read.0,
        }))
        .cast();
        read.0 .1
    }
}

fn open(
    read: Read,
    events: &Releases,
    owners: &Releases,
    status: i32,
    registration: Option<u32>,
) -> Result<TaskExecutingStream, TaskExecutingOpenError> {
    TaskExecutingStream::open_with(1, release::<Meta, (Read, Releases)>, |out, ret, d, c, r| {
        // SAFETY: the helper supplies initialized, writable output slots.
        unsafe {
            diagnostic(d, c, r);
            assert!((*out).is_null());
            assert_eq!(*ret, metadata::REGISTRATION_UNPUBLISHED);
            if let Some(registration) = registration {
                *ret = registration;
            }
            *out = Box::into_raw(Box::new(Token {
                releases: owners.clone(),
                data: (read, events.clone()),
            }))
            .cast();
        }
        status
    })
}

#[test]
fn conversion_failure_releases_one_event_and_keeps_primary_error() {
    let ops = ReportOps {
        view,
        release: release::<Event, Read>,
    };
    let invalid_tasks = [17, 18, 0x8000_0000, u32::MAX];
    let cases = invalid_tasks
        .into_iter()
        .flat_map(|bad| {
            [
                (Raw { task: bad, ..RAW }, "unknown task"),
                (
                    Raw {
                        previous_task: bad,
                        ..RAW
                    },
                    "unknown previous task",
                ),
            ]
        })
        .chain([5, 99, 0x8000_0000, u32::MAX].map(|bad| {
            (
                Raw {
                    previous_task_status: bad,
                    ..RAW
                },
                "unknown previous task status",
            )
        }));
    for (raw, field) in cases {
        let events = Releases::default();
        let owners = Releases::default();
        let mut stream = open(
            (raw, sys::AMS_MEL_OK, sys::AMS_MEL_OK),
            &events,
            &owners,
            sys::AMS_MEL_OK,
            Some(sys::AMS_MEL_IR_RETURN_SUCCESS),
        )
        .unwrap();
        let error = stream.receive_with(0, &ops, receive).unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
        assert!(error
            .diagnostic()
            .unwrap()
            .contains(&format!("{field} value")));
        assert_eq!(events.get(), 1);
        drop(stream);
        assert_eq!((events.get(), owners.get()), (1, 1));
    }
}

#[test]
fn failed_receive_or_view_and_explicit_close_release_once() {
    let ops = ReportOps {
        view,
        release: release::<Event, Read>,
    };
    for (receive_status, view_status, expected) in [
        (sys::AMS_MEL_TIMEOUT, sys::AMS_MEL_OK, ErrorKind::Timeout),
        (
            sys::AMS_MEL_OK,
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            ErrorKind::ProviderException,
        ),
    ] {
        let events = Releases::default();
        let owners = Releases::default();
        let mut stream = open(
            (RAW, receive_status, view_status),
            &events,
            &owners,
            sys::AMS_MEL_OK,
            Some(sys::AMS_MEL_IR_RETURN_SUCCESS),
        )
        .unwrap();
        assert_eq!(
            stream.receive_with(5, &ops, receive).unwrap_err().kind(),
            &expected
        );
        assert_eq!(events.get(), 1);
        assert_eq!(
            stream.close().unwrap_err().kind(),
            &ErrorKind::InternalError
        );
        assert!(!stream.is_open());
        stream.close().unwrap();
        drop(stream);
        assert_eq!((events.get(), owners.get()), (1, 1));
    }
}

#[test]
fn unexpected_owner_keeps_registration_and_primary_error() {
    for (status, raw, kind, registration) in [
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            Some(sys::AMS_MEL_IR_RETURN_FAIL),
            ErrorKind::ProviderFailed,
            Some(CommandReturn::Fail),
        ),
        (
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            None,
            ErrorKind::ProviderException,
            None,
        ),
        (
            sys::AMS_MEL_OK,
            Some(u32::MAX - 1),
            ErrorKind::ProtocolInconsistency,
            None,
        ),
    ] {
        let owners = Releases::default();
        let error = open(
            (RAW, sys::AMS_MEL_OK, sys::AMS_MEL_OK),
            &Releases::default(),
            &owners,
            status,
            raw,
        )
        .unwrap_err();
        assert_eq!(error.error().kind(), &kind);
        assert_eq!(error.registration(), registration);
        assert_eq!(owners.get(), 1);
    }
}
