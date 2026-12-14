use super::*;
use std::cell::Cell;

// The opaque test owners are aliases of this live, stack-backed script. Only
// the scripted functions inspect them; no native operation sees these handles.
struct Script {
    record: View,
    view: ViewMode,
    close: CloseMode,
    releases: Cell<u32>,
    views: Cell<u32>,
}

#[derive(Default)]
enum ViewMode {
    #[default]
    Valid,
    Null,
    Misaligned,
    Failed,
}

#[derive(Default)]
enum CloseMode {
    #[default]
    Cleared,
    Failed,
    RetainedOnSuccess,
}

impl Default for Script {
    fn default() -> Self {
        Self {
            record: View {
                kind: sys::AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT,
                report: sys::AmsMelIrInstrumentationReportV1 {
                    command_id: u32::MAX,
                    size: u32::MAX - 1,
                    timestamp_ns: i64::MIN,
                    priority: sys::AMS_MEL_IR_PRIORITY_NORMAL,
                },
            },
            view: ViewMode::default(),
            close: CloseMode::default(),
            releases: Cell::new(0),
            views: Cell::new(0),
        }
    }
}

fn token<T>(script: &Script) -> *mut T {
    ptr::from_ref(script).cast_mut().cast()
}

fn diagnostic(d: *mut c_char, c: usize, r: *mut usize, text: &[u8]) {
    if !r.is_null() {
        // SAFETY: helper is used only with the wrapper's live diagnostic slots.
        unsafe { *r = text.len() + 1 };
    }
    if !d.is_null() {
        assert!(c > text.len());
        // SAFETY: writable buffer of capacity c, distinct from text.
        unsafe {
            ptr::copy_nonoverlapping(text.as_ptr(), d.cast(), text.len());
            d.add(text.len()).write(0);
        }
    }
}

unsafe extern "C" fn release<T>(out: *mut *mut T, d: *mut c_char, c: usize, r: *mut usize) -> i32 {
    // SAFETY: all test owners are stack-backed Scripts that outlive this call.
    let script = unsafe { &*(*out).cast::<Script>() };
    script.releases.set(script.releases.get() + 1);
    match script.close {
        CloseMode::Failed => {
            diagnostic(d, c, r, b"scripted cleanup failure");
            sys::AMS_MEL_INTERNAL_ERROR
        }
        CloseMode::Cleared | CloseMode::RetainedOnSuccess => {
            if matches!(script.close, CloseMode::Cleared) {
                // SAFETY: out is the unique writable release slot.
                unsafe { *out = ptr::null_mut() };
            }
            diagnostic(d, c, r, b"");
            sys::AMS_MEL_OK
        }
    }
}

unsafe extern "C" fn view(
    event: *const Event,
    out: *mut *const View,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    // SAFETY: all scripted events are live Scripts; `out` is writable.
    let script = unsafe { &*event.cast::<Script>() };
    script.views.set(script.views.get() + 1);
    let record = ptr::from_ref(&script.record);
    let result = match script.view {
        ViewMode::Valid => record,
        ViewMode::Null => ptr::null(),
        ViewMode::Misaligned => record.cast::<u8>().wrapping_add(1).cast(),
        ViewMode::Failed => {
            diagnostic(d, c, r, b"no view");
            return sys::AMS_MEL_PROVIDER_EXCEPTION;
        }
    };
    unsafe { *out = result };
    diagnostic(d, c, r, b"");
    sys::AMS_MEL_OK
}

fn open_script(
    capacity: usize,
    script: Option<&Script>,
    status: i32,
    text: &[u8],
) -> Result<InstrumentationMetadataStream, Error> {
    open_with(capacity, release, |passed, out, d, c, r| {
        assert_eq!(passed, capacity);
        // SAFETY: Open supplies a writable and initially null slot.
        unsafe {
            assert!((*out).is_null());
            if let Some(script) = script {
                *out = token(script);
            }
        }
        diagnostic(d, c, r, text);
        status
    })
}

fn recv(script: Option<&Script>, status: i32, text: &[u8]) -> Result<InstrumentationReport, Error> {
    receive_with(
        release,
        |out, d, c, r| {
            // SAFETY: Receive supplies a writable and initially null slot.
            unsafe {
                assert!((*out).is_null());
                if let Some(script) = script {
                    *out = token(script);
                }
            }
            diagnostic(d, c, r, text);
            status
        },
        view,
    )
}

fn expect(error: Error, kind: ErrorKind, text: &str) {
    assert_eq!(error.kind(), &kind);
    assert_eq!(error.diagnostic(), Some(text));
}

#[test]
fn registration_capacity_and_atomic_publication() {
    let result = open_with(0, release, |_, _, _, _, _| panic!("zero reached native"));
    assert_eq!(result.unwrap_err().kind(), &ErrorKind::InvalidArgument);
    let script = Script::default();
    let stream = open_script(usize::MAX, Some(&script), sys::AMS_MEL_OK, b"").unwrap();
    assert!(stream.is_open());
    assert_eq!(script.releases.get(), 0);
    drop(stream);
    assert_eq!(script.releases.get(), 1);
    let missing = open_script(1, None, sys::AMS_MEL_OK, b"").unwrap_err();
    assert_eq!(missing.kind(), &ErrorKind::ProtocolInconsistency);
}

#[test]
fn registration_errors_preserve_primary_error_and_release_once() {
    for (status, kind) in [
        (sys::AMS_MEL_PROVIDER_FAILED, ErrorKind::ProviderFailed),
        (
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            ErrorKind::ProviderException,
        ),
    ] {
        let script = Script {
            close: CloseMode::Failed,
            ..Script::default()
        };
        expect(
            open_script(1, Some(&script), status, b"registration failed").unwrap_err(),
            kind,
            "registration failed",
        );
        assert_eq!(script.releases.get(), 1);
    }
    let script = Script::default();
    let error = open_script(1, Some(&script), sys::AMS_MEL_OK, b"unexpected").unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
    assert_eq!(script.releases.get(), 1);
}

#[test]
fn all_report_fields_are_owned_and_released_before_publication() {
    for (native, priority, timestamp_ns) in [
        (
            sys::AMS_MEL_IR_PRIORITY_NORMAL,
            InstrumentationPriority::Normal,
            i64::MIN,
        ),
        (
            sys::AMS_MEL_IR_PRIORITY_DEBUG,
            InstrumentationPriority::Debug,
            i64::MAX,
        ),
    ] {
        let mut script = Script::default();
        script.record.report.timestamp_ns = timestamp_ns;
        script.record.report.priority = native;
        let report = recv(Some(&script), sys::AMS_MEL_OK, b"").unwrap();
        assert_eq!(script.releases.get(), 1);
        assert_eq!(script.views.get(), 1);
        script.record = View::default();
        assert_eq!(
            report,
            InstrumentationReport {
                command_id: u32::MAX,
                size: u32::MAX - 1,
                timestamp_ns,
                priority
            }
        );
    }
}

#[test]
fn invalid_views_and_records_release_once() {
    for mode in [ViewMode::Null, ViewMode::Misaligned, ViewMode::Failed] {
        let failed = matches!(mode, ViewMode::Failed);
        let script = Script {
            view: mode,
            close: CloseMode::Failed,
            ..Script::default()
        };
        let error = recv(Some(&script), sys::AMS_MEL_OK, b"").unwrap_err();
        if failed {
            expect(error, ErrorKind::ProviderException, "no view");
        } else {
            assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
        }
        assert_eq!(script.releases.get(), 1);
    }
    // Exercise the numeric check only: never construct or read a forged view.
    let last_aligned = usize::MAX & !(mem::align_of::<View>() - 1);
    assert_eq!(
        validate_view_address(last_aligned).unwrap_err().kind(),
        &ErrorKind::ProtocolInconsistency
    );

    for (kind, fragment) in [(0, "event kind"), (1, "priority"), (u32::MAX, "event kind")] {
        let mut script = Script {
            close: CloseMode::Failed,
            ..Script::default()
        };
        script.record.kind = kind;
        script.record.report.priority = u32::MAX;
        let error = recv(Some(&script), sys::AMS_MEL_OK, b"").unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
        assert!(error.diagnostic().unwrap().contains(fragment));
        assert_eq!(script.releases.get(), 1);
    }
}

#[test]
fn receive_errors_do_not_view_or_publish_unexpected_events() {
    assert_eq!(
        recv(None, sys::AMS_MEL_OK, b"").unwrap_err().kind(),
        &ErrorKind::ProtocolInconsistency
    );
    for (status, kind) in [
        (sys::AMS_MEL_TIMEOUT, ErrorKind::Timeout),
        (sys::AMS_MEL_STREAM_STOPPED, ErrorKind::StreamStopped),
        (sys::AMS_MEL_PROVIDER_FAILED, ErrorKind::ProviderFailed),
    ] {
        let script = Script {
            close: CloseMode::Failed,
            ..Script::default()
        };
        expect(
            recv(Some(&script), status, b"receive error").unwrap_err(),
            kind,
            "receive error",
        );
        assert_eq!(script.views.get(), 0);
        assert_eq!(script.releases.get(), 1);
    }
    let script = Script::default();
    let invalid = recv(Some(&script), sys::AMS_MEL_PROVIDER_FAILED, &[0xff]).unwrap_err();
    assert_eq!(invalid.kind(), &ErrorKind::InvalidUtf8);
    assert_eq!(script.views.get(), 0);
    assert_eq!(script.releases.get(), 1);
}

#[test]
fn receive_failure_preserves_the_next_queued_report() {
    let mut corrupt = Script::default();
    corrupt.record.report.priority = u32::MAX;
    let good = Script::default();
    let mut queued = [&corrupt, &good].into_iter();
    let mut receive = |fail_allocation| {
        receive_with(
            release,
            |out, d, c, r| {
                if fail_allocation {
                    // Native allocates the event owner before removing the FIFO head.
                    diagnostic(d, c, r, b"Instrumentation metadata receive failed");
                    return sys::AMS_MEL_INTERNAL_ERROR;
                }
                if let Some(next) = queued.next() {
                    // SAFETY: Receive supplies a writable, initially null slot.
                    unsafe { *out = token(next) };
                    diagnostic(d, c, r, b"");
                    sys::AMS_MEL_OK
                } else {
                    diagnostic(d, c, r, b"");
                    sys::AMS_MEL_STREAM_STOPPED
                }
            },
            view,
        )
    };
    assert_eq!(receive(true).unwrap_err().kind(), &ErrorKind::InternalError);
    assert_eq!(corrupt.views.get(), 0);
    assert_eq!(corrupt.releases.get(), 0);
    assert_eq!(
        receive(false).unwrap_err().kind(),
        &ErrorKind::ProtocolInconsistency
    );
    assert_eq!(corrupt.releases.get(), 1);
    assert_eq!(good.releases.get(), 0);
    assert_eq!(
        receive(false).unwrap().command_id,
        good.record.report.command_id
    );
    assert_eq!(good.releases.get(), 1);
    assert_eq!(
        receive(false).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
}

#[test]
fn explicit_release_errors_do_not_replay_or_publish_a_report() {
    for (close, kind) in [
        (CloseMode::Failed, ErrorKind::InternalError),
        (
            CloseMode::RetainedOnSuccess,
            ErrorKind::ProtocolInconsistency,
        ),
    ] {
        let script = Script {
            close,
            ..Script::default()
        };
        assert_eq!(
            recv(Some(&script), sys::AMS_MEL_OK, b"")
                .unwrap_err()
                .kind(),
            &kind
        );
        assert_eq!(script.releases.get(), 1);

        let mut stream = open_script(1, Some(&script), sys::AMS_MEL_OK, b"").unwrap();
        assert_eq!(stream.close().unwrap_err().kind(), &kind);
        assert!(!stream.is_open());
        stream.close().unwrap();
        drop(stream);
        assert_eq!(script.releases.get(), 2);
    }
}

#[test]
fn counters_preserve_extrema_and_propagate_errors() {
    for (first, second, third) in [(u64::MAX, 0, 1 << 63), (0, u64::MAX, u64::MAX)] {
        let counters = counters_with(|out, d, c, r| {
            // SAFETY: Counter query provides one writable output record.
            unsafe {
                *out = Counters {
                    events_received: first,
                    events_dropped_queue_full: second,
                    malformed_or_unsupported: third,
                }
            };
            diagnostic(d, c, r, b"");
            sys::AMS_MEL_OK
        })
        .unwrap();
        assert_eq!(
            counters,
            InstrumentationMetadataCounters {
                events_received: first,
                events_dropped_queue_full: second,
                malformed_or_unsupported: third
            }
        );
    }
    let error = counters_with(|_, d, c, r| {
        diagnostic(d, c, r, b"counter failure");
        sys::AMS_MEL_INTERNAL_ERROR
    })
    .unwrap_err();
    expect(error, ErrorKind::InternalError, "counter failure");
    let missing_diagnostic = counters_with(|_, _, _, _| sys::AMS_MEL_OK).unwrap_err();
    assert_eq!(missing_diagnostic.kind(), &ErrorKind::ProtocolInconsistency);
}
