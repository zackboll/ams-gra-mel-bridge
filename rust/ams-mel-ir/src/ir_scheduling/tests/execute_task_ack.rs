//! Private ExecuteTaskAck seam tests. Hostile owners and events are live boxed
//! tokens released only by the fake operations below; they never reach native
//! code. The `native` module uses real facade handles in isolated children.
use super::*;
use std::{
    cell::Cell,
    panic::{catch_unwind, AssertUnwindSafe},
};

type Meta = sys::AmsMelIrSchedulingAckMetadata;
type Event = sys::AmsMelIrSchedulingAckEvent;
type Raw = sys::AmsMelIrExecuteTaskAckV1;

/// Identifier pairs: zero, extrema, high bits, unequal, swapped and duplicate.
const IDS: [(u32, u32); 12] = [
    (0, 0),
    (u32::MAX, u32::MAX),
    (0x8000_0000, 0x0000_0001),
    (0x0000_0001, 0x8000_0000),
    (0x8000_0000, 0x8000_0000),
    (0x0001_0000, 0x0000_ffff),
    (0x1234_5678, 0x9abc_def0),
    (0x9abc_def0, 0x1234_5678),
    (0x1234_5678, 0x9abc_def0),
    (0, u32::MAX),
    (u32::MAX, 0),
    (7, 7),
];

#[derive(Clone, Copy, Debug, PartialEq)]
enum Mode {
    Clean,
    /// Release frees the token but leaves the (now stale) handle in the slot.
    Uncleared,
    /// Release frees the token, clears the slot and reports failure.
    Failed,
    /// Release frees the token, reports failure and leaves the stale handle.
    FailedUncleared,
    /// Release frees the token and clears the slot with a malformed diagnostic.
    BadDiagnostic,
    NullView,
    MisalignedView,
    ViewFailed,
    ViewBadDiagnostic,
}

struct Token {
    releases: Rc<Cell<usize>>,
    mode: Mode,
    value: Raw,
}

unsafe fn ok_diagnostic(d: *mut c_char, c: usize, r: *mut usize) {
    // SAFETY: callers pass the writable slots supplied by call_with_diagnostic.
    unsafe {
        if c > 0 && !d.is_null() {
            *d = 0;
        }
        if !r.is_null() {
            *r = 1;
        }
    }
}

unsafe extern "C" fn fake_release<T>(
    out: *mut *mut T,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: every test publishes a unique live Token with this release seam.
    // The token is freed on every path, so a retry would be a use after free.
    unsafe {
        ok_diagnostic(d, c, r);
        let token = Box::from_raw((*out).cast::<Token>());
        token.releases.set(token.releases.get() + 1);
        let mode = token.mode;
        drop(token);
        if !matches!(mode, Mode::Uncleared | Mode::FailedUncleared) {
            *out = ptr::null_mut();
        }
        if mode == Mode::BadDiagnostic && !r.is_null() {
            *r = 0;
        }
        match mode {
            Mode::Failed => sys::AMS_MEL_INTERNAL_ERROR,
            Mode::FailedUncleared => sys::AMS_MEL_PROVIDER_FAILED,
            _ => sys::AMS_MEL_OK,
        }
    }
}

unsafe extern "C" fn fake_view(
    event: *const Event,
    out: *mut *const Raw,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: the receive guard still owns this live boxed Token.
    unsafe {
        ok_diagnostic(d, c, r);
        let token = &*event.cast::<Token>();
        *out = match token.mode {
            Mode::NullView => ptr::null(),
            Mode::MisalignedView => ptr::without_provenance(2),
            _ => &token.value,
        };
        if token.mode == Mode::ViewBadDiagnostic {
            *r = 2;
            *d = 0xff_u8 as c_char;
            *d.add(1) = 0;
        }
        if token.mode == Mode::ViewFailed {
            sys::AMS_MEL_PROVIDER_EXCEPTION
        } else {
            sys::AMS_MEL_OK
        }
    }
}

static FAKE_OPS: EventOps<Event, Raw> = EventOps {
    view: fake_view,
    release: fake_release::<Event>,
};

fn token<T>(
    releases: &Rc<Cell<usize>>,
    mode: Mode,
    (command_id, request_id): (u32, u32),
) -> *mut T {
    Box::into_raw(Box::new(Token {
        releases: releases.clone(),
        mode,
        value: Raw {
            command_id,
            request_id,
        },
    }))
    .cast()
}

fn fake_stream(mode: Mode) -> (ExecuteTaskAckStream, Rc<Cell<usize>>) {
    let releases = Rc::new(Cell::new(0));
    let stream = ExecuteTaskAckStream {
        owner: Owned {
            raw: token(&releases, mode, (0, 0)),
            release: fake_release::<Meta>,
        },
        _not_send_sync: PhantomData,
    };
    (stream, releases)
}

fn kind<T: fmt::Debug>(result: Result<T, Error>) -> ErrorKind {
    result.unwrap_err().kind().clone()
}

#[test]
fn raw_record_layout_and_full_width_conversion() {
    assert_eq!(mem::size_of::<Raw>(), 8);
    assert_eq!(mem::align_of::<Raw>(), 4);
    assert_eq!(mem::offset_of!(Raw, command_id), 0);
    assert_eq!(mem::offset_of!(Raw, request_id), 4);
    for (command_id, request_id) in IDS {
        let value = execute_task_ack_from_raw(&Raw {
            command_id,
            request_id,
        })
        .unwrap();
        assert_eq!(
            value,
            ExecuteTaskAck {
                command_id,
                request_id
            }
        );
    }
}

#[test]
fn received_values_are_complete_owned_copies_released_once() {
    let (mut stream, _) = fake_stream(Mode::Clean);
    let mut received = Vec::new();
    for ids in IDS {
        let releases = Rc::new(Cell::new(0));
        let calls = Cell::new(0);
        let value = stream
            .receive_with(&FAKE_OPS, |out, d, c, r| {
                calls.set(calls.get() + 1);
                // SAFETY: the guarded output slot starts null and is writable.
                unsafe {
                    assert!((*out).is_null());
                    *out = token(&releases, Mode::Clean, ids);
                    ok_diagnostic(d, c, r);
                }
                sys::AMS_MEL_OK
            })
            .unwrap();
        assert_eq!(calls.get(), 1);
        // The event (and its storage) was freed before the value was returned.
        assert_eq!(releases.get(), 1);
        received.push(value);
    }
    let expected: Vec<_> = IDS
        .iter()
        .map(|&(command_id, request_id)| ExecuteTaskAck {
            command_id,
            request_id,
        })
        .collect();
    assert_eq!(received, expected);
}

#[test]
fn malformed_event_view_and_release_fail_safely_with_one_release() {
    for (mode, expected) in [
        (Mode::NullView, ErrorKind::ProtocolInconsistency),
        (Mode::MisalignedView, ErrorKind::ProtocolInconsistency),
        (Mode::ViewFailed, ErrorKind::ProviderException),
        (Mode::ViewBadDiagnostic, ErrorKind::InvalidUtf8),
        (Mode::Uncleared, ErrorKind::ProtocolInconsistency),
        (Mode::Failed, ErrorKind::InternalError),
        (Mode::FailedUncleared, ErrorKind::ProviderFailed),
        (Mode::BadDiagnostic, ErrorKind::ProtocolInconsistency),
    ] {
        let (mut stream, _) = fake_stream(Mode::Clean);
        let releases = Rc::new(Cell::new(0));
        let result = stream.receive_with(&FAKE_OPS, |out, d, c, r| {
            // SAFETY: writable guarded output slot.
            unsafe {
                *out = token(&releases, mode, (1, 2));
                ok_diagnostic(d, c, r);
            }
            sys::AMS_MEL_OK
        });
        assert_eq!(kind(result), expected, "{mode:?}");
        assert_eq!(releases.get(), 1, "{mode:?}: exactly one event release");
        assert!(stream.is_open(), "event failures never close the stream");
    }
}

#[test]
fn conversion_unwind_still_releases_the_event_once() {
    let releases = Rc::new(Cell::new(0));
    let result = catch_unwind(AssertUnwindSafe(|| {
        metadata::receive_owned::<Event, Raw, ExecuteTaskAck>(
            FAMILY,
            &FAKE_OPS,
            |out, d, c, r| {
                // SAFETY: writable guarded output slot.
                unsafe {
                    *out = token(&releases, Mode::Clean, (8, 9));
                    ok_diagnostic(d, c, r);
                }
                sys::AMS_MEL_OK
            },
            |_| panic!("conversion unwind"),
        )
    }));
    assert!(result.is_err());
    assert_eq!(releases.get(), 1);
}

#[test]
fn receive_error_with_unexpected_event_preserves_error_and_releases_once() {
    let (mut stream, _) = fake_stream(Mode::Clean);
    for (status, expected) in [
        (sys::AMS_MEL_TIMEOUT, ErrorKind::Timeout),
        (sys::AMS_MEL_STREAM_STOPPED, ErrorKind::StreamStopped),
        (sys::AMS_MEL_PROVIDER_FAILED, ErrorKind::ProviderFailed),
        (sys::AMS_MEL_INTERNAL_ERROR, ErrorKind::InternalError),
        (-41, ErrorKind::Unknown(-41)),
    ] {
        // The unexpected event's own release may also fail; the primary
        // Receive error is still the one reported.
        for event_mode in [Mode::Clean, Mode::Failed, Mode::FailedUncleared] {
            let releases = Rc::new(Cell::new(0));
            let calls = Cell::new(0);
            let error = stream
                .receive_with(&FAKE_OPS, |out, d, c, r| {
                    calls.set(calls.get() + 1);
                    // SAFETY: writable guarded output and diagnostic slots.
                    unsafe {
                        *out = token(&releases, event_mode, (3, 4));
                        ok_diagnostic(d, c, r);
                        *r = 2;
                        *d = b'x' as c_char;
                        *d.add(1) = 0;
                    }
                    status
                })
                .unwrap_err();
            assert_eq!(error.kind(), &expected);
            assert_eq!(error.diagnostic(), Some("x"));
            assert_eq!((calls.get(), releases.get()), (1, 1));
        }
    }
    // Malformed diagnostics, with success or failure, release the event once.
    for diagnostic in 0..4 {
        for status in [sys::AMS_MEL_OK, sys::AMS_MEL_TIMEOUT] {
            let releases = Rc::new(Cell::new(0));
            let result = stream.receive_with(&FAKE_OPS, |out, d, c, r| {
                // SAFETY: writable slots; deliberately malformed diagnostics.
                unsafe {
                    *out = token(&releases, Mode::Clean, (5, 6));
                    ok_diagnostic(d, c, r);
                    match diagnostic {
                        0 => *r = 0,
                        1 => {
                            *r = 2;
                            *d = b'x' as c_char;
                            *d.add(1) = b'y' as c_char;
                        }
                        2 => {
                            *r = 3;
                            *d = b'x' as c_char;
                            *d.add(1) = 0;
                            *d.add(2) = 0;
                        }
                        _ => *r = c + 1,
                    }
                }
                status
            });
            assert!(result.is_err());
            assert_eq!(releases.get(), 1);
        }
    }
    // A successful status without an event is a protocol error.
    assert_eq!(
        kind(stream.receive_with(&FAKE_OPS, |_, d, c, r| {
            // SAFETY: writable diagnostic slots; deliberately no event.
            unsafe { ok_diagnostic(d, c, r) };
            sys::AMS_MEL_OK
        })),
        ErrorKind::ProtocolInconsistency
    );
}

#[test]
fn zero_capacity_and_closed_owner_never_enter_native() {
    let error = ExecuteTaskAckStream::open_with(0, fake_release::<Meta>, |_, _, _, _, _| {
        panic!("zero capacity reached native Open")
    })
    .unwrap_err();
    assert_eq!(error.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(error.registration(), None);
    let mut closed = SchedulingChannel {
        raw: ptr::null_mut(),
        _not_send_sync: PhantomData,
    };
    for capacity in [0, 1] {
        let error = closed.open_execute_task_ack(capacity).unwrap_err();
        assert_eq!(error.error().kind(), &ErrorKind::ProviderFailed);
        assert_eq!(error.registration(), None);
    }
}

#[test]
fn open_output_matrix_publishes_only_consistent_success() {
    for status in [
        sys::AMS_MEL_OK,
        sys::AMS_MEL_INVALID_ARGUMENT,
        sys::AMS_MEL_PROVIDER_FAILED,
        sys::AMS_MEL_PROVIDER_EXCEPTION,
        sys::AMS_MEL_INTERNAL_ERROR,
        -77,
    ] {
        // Every published Return, unknown values and the unchanged sentinel.
        for registration in [0, 1, 2, 3, 4, 5, 77, u32::MAX - 1, u32::MAX] {
            for publish in [false, true] {
                for bad_diagnostic in [false, true] {
                    let calls = Cell::new(0);
                    let releases = Rc::new(Cell::new(0));
                    let result = ExecuteTaskAckStream::open_with(
                        3,
                        fake_release::<Meta>,
                        |out, reg, d, c, r| {
                            calls.set(calls.get() + 1);
                            // SAFETY: exact initialized writable output slots.
                            unsafe {
                                assert!((*out).is_null());
                                assert_eq!(*reg, metadata::REGISTRATION_UNPUBLISHED);
                                *reg = registration;
                                if publish {
                                    *out = token(&releases, Mode::FailedUncleared, (0, 0));
                                }
                                ok_diagnostic(d, c, r);
                                if bad_diagnostic {
                                    *r = 0;
                                }
                            }
                            status
                        },
                    );
                    assert_eq!(calls.get(), 1, "never retried");
                    let published = if registration <= 4 {
                        command_return(registration).ok()
                    } else {
                        None
                    };
                    if status == sys::AMS_MEL_OK && registration == 0 && publish && !bad_diagnostic
                    {
                        let mut stream = result.unwrap();
                        assert!(stream.is_open());
                        assert_eq!(releases.get(), 0);
                        // The single explicit release fails; Drop must not retry.
                        assert_eq!(
                            stream.close().unwrap_err().kind(),
                            &ErrorKind::ProviderFailed
                        );
                        assert!(!stream.is_open());
                        drop(stream);
                    } else {
                        let error = result.unwrap_err();
                        assert_eq!(error.registration(), published);
                        let expected = if bad_diagnostic || status == sys::AMS_MEL_OK {
                            ErrorKind::ProtocolInconsistency
                        } else {
                            crate::error_from_status(status, None, None).kind().clone()
                        };
                        assert_eq!(error.error().kind(), &expected);
                        assert!(std::error::Error::source(&error).is_some());
                        assert!(error.to_string().contains("ExecuteTaskAck registration"));
                    }
                    // One cleanup for an unexpected owner, even when it fails.
                    assert_eq!(releases.get(), usize::from(publish));
                }
            }
        }
    }
}

#[test]
fn registration_is_never_inferred_from_diagnostic_text() {
    let error = ExecuteTaskAckStream::open_with(1, fake_release::<Meta>, |_, _, d, c, r| {
        let text = b"provider does not support ExecuteTaskAck callback\0";
        assert!(text.len() <= c);
        // SAFETY: the diagnostic fits the writable buffer.
        unsafe {
            ptr::copy_nonoverlapping(text.as_ptr(), d.cast(), text.len());
            *r = text.len();
        }
        sys::AMS_MEL_PROVIDER_FAILED
    })
    .unwrap_err();
    assert_eq!(error.registration(), None);
    assert_eq!(
        error.error().diagnostic(),
        Some("provider does not support ExecuteTaskAck callback")
    );
}

#[test]
fn close_and_drop_release_at_most_once() {
    for (mode, ok) in [
        (Mode::Clean, true),
        (Mode::Uncleared, false),
        (Mode::Failed, false),
        (Mode::FailedUncleared, false),
        (Mode::BadDiagnostic, false),
    ] {
        let (mut stream, releases) = fake_stream(mode);
        assert!(stream.is_open());
        assert_eq!(stream.close().is_ok(), ok, "{mode:?}");
        assert!(!stream.is_open());
        stream.close().unwrap();
        assert_eq!(kind(stream.receive(0)), ErrorKind::ProviderFailed);
        assert_eq!(kind(stream.counters()), ErrorKind::ProviderFailed);
        drop(stream);
        assert_eq!(releases.get(), 1, "{mode:?}");
        let (stream, releases) = fake_stream(mode);
        drop(stream);
        assert_eq!(releases.get(), 1, "{mode:?}: Drop releases once");
    }
}

#[test]
fn counters_copy_full_width_and_reject_failed_snapshots() {
    let (mut stream, _) = fake_stream(Mode::Clean);
    for (status, malformed) in [
        (sys::AMS_MEL_OK, false),
        (sys::AMS_MEL_OK, true),
        (sys::AMS_MEL_INTERNAL_ERROR, false),
        (sys::AMS_MEL_PROVIDER_FAILED, true),
    ] {
        let calls = Cell::new(0);
        let result = stream.counters_with(|out, d, c, r| {
            calls.set(calls.get() + 1);
            // SAFETY: exact writable record and diagnostic slots.
            unsafe {
                *out = sys::AmsMelIrC2MetadataCountersV1 {
                    events_received: u64::MAX,
                    events_dropped_queue_full: 1 << 63,
                    malformed_or_unsupported: u64::MAX - 1,
                };
                ok_diagnostic(d, c, r);
                if malformed {
                    *r = 0;
                }
            }
            status
        });
        assert_eq!(calls.get(), 1);
        if status == sys::AMS_MEL_OK && !malformed {
            assert_eq!(
                result.unwrap(),
                ExecuteTaskAckCounters {
                    events_received: u64::MAX,
                    events_dropped_queue_full: 1 << 63,
                    malformed_or_unsupported: u64::MAX - 1,
                }
            );
        } else {
            assert!(result.is_err());
        }
    }
}

#[test]
fn debug_reports_only_local_state() {
    let (mut stream, _) = fake_stream(Mode::Clean);
    let debug = format!("{stream:?}");
    assert!(debug.contains("is_open: true"), "{debug}");
    assert!(!debug.contains("0x") && !debug.contains("raw"), "{debug}");
    stream.close().unwrap();
    assert!(format!("{stream:?}").contains("is_open: false"));
}

#[path = "execute_task_ack_native.rs"]
mod native;
