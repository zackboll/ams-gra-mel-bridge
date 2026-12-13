use super::*;
use crate::test_allocator::FAIL_SIZE;
use std::cell::Cell;

const RICH: NativeResult = NativeResult {
    report: sys::AmsMelIrInstrumentationReportV1 {
        command_id: 0xf123_4567,
        size: 0x89ab_cdef,
        timestamp_ns: -8_765_432_109,
        priority: sys::AMS_MEL_IR_PRIORITY_DEBUG,
    },
    error_code: sys::AMS_MEL_ERROR_NONE,
};

fn publish(out: *mut c_char, capacity: usize, bytes: &[u8]) {
    let written = capacity.min(bytes.len());
    // SAFETY: all scripts get a writable output of the stated capacity.
    unsafe { ptr::copy_nonoverlapping(bytes.as_ptr(), out.cast(), written) };
}

fn once(
    status: i32,
    result: NativeResult,
    bytes: &[u8],
    required: usize,
) -> Result<InstrumentationResult, Error> {
    let mut calls = 0;
    let outcome = wait_with(u32::MAX, |timeout, out, d, capacity, count| {
        calls += 1;
        assert_eq!(timeout, u32::MAX);
        assert_eq!(capacity, WAIT_DIAGNOSTIC_CAPACITY);
        *out = result;
        *count = required;
        publish(d, capacity, bytes);
        status
    });
    assert_eq!(calls, 1);
    outcome
}

#[test]
fn report_extrema_and_priorities() {
    for priority in [
        InstrumentationPriority::Normal,
        InstrumentationPriority::Debug,
    ] {
        for (id, size, timestamp_ns) in [(0, u32::MAX, i64::MIN), (u32::MAX, 0, i64::MAX)] {
            let report = InstrumentationReport {
                command_id: id,
                size,
                timestamp_ns,
                priority,
            };
            let raw = NativeResult {
                report: sys::AmsMelIrInstrumentationReportV1 {
                    command_id: id,
                    size,
                    timestamp_ns,
                    priority: priority as u32,
                },
                ..RICH
            };
            assert_eq!(
                once(sys::AMS_MEL_OK, raw, b"\0", 1).unwrap(),
                InstrumentationResult::Completed { report }
            );
        }
    }
}

#[test]
fn malformed_success_is_not_a_report_or_retried() {
    let mut bad_priority = RICH;
    bad_priority.report.priority = 2;
    let mut bad_code = RICH;
    bad_code.error_code = sys::AMS_MEL_ERROR_INVALID_ID;
    for (raw, text, required) in [
        (bad_priority, b"\0".as_slice(), 1),
        (bad_code, b"\0", 1),
        (RICH, b"x\0", 2),
        (RICH, b"x", 1),
        (RICH, b"", 1),
        (RICH, b"\0", 0),
        (RICH, b"\0", usize::MAX),
        (RICH, b"\0", WAIT_DIAGNOSTIC_CAPACITY + 1),
    ] {
        assert_eq!(
            once(sys::AMS_MEL_OK, raw, text, required)
                .unwrap_err()
                .kind(),
            &ErrorKind::ProtocolInconsistency
        );
    }
}

#[test]
fn rejection_codes_and_diagnostic_controls() {
    for (raw, code) in [
        (sys::AMS_MEL_ERROR_NONE, MelErrorCode::None),
        (sys::AMS_MEL_ERROR_INVALID_ID, MelErrorCode::InvalidId),
        (sys::AMS_MEL_ERROR_INVALID_STATE, MelErrorCode::InvalidState),
        (
            sys::AMS_MEL_ERROR_INVALID_PARAMETERS,
            MelErrorCode::InvalidParameters,
        ),
        (
            sys::AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS,
            MelErrorCode::InsufficientPermissions,
        ),
        (
            sys::AMS_MEL_ERROR_INSUFFICIENT_RESOURCES,
            MelErrorCode::InsufficientResources,
        ),
        (
            sys::AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES,
            MelErrorCode::InsufficientLocalResources,
        ),
        (
            sys::AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES,
            MelErrorCode::InsufficientRemoteResources,
        ),
        (sys::AMS_MEL_ERROR_UNSUPPORTED, MelErrorCode::Unsupported),
    ] {
        let result = NativeResult {
            error_code: raw,
            ..RICH
        };
        assert_eq!(
            once(sys::AMS_MEL_COMMAND_REJECTED, result, b"rejected\0", 9).unwrap(),
            InstrumentationResult::Rejected {
                code,
                description: "rejected".into()
            }
        );
    }
    let unknown = NativeResult {
        error_code: u32::MAX,
        ..RICH
    };
    for (result, text, required, kind) in [
        (
            unknown,
            b"\0".as_slice(),
            1,
            ErrorKind::ProtocolInconsistency,
        ),
        (RICH, b"abc", 4, ErrorKind::ProtocolInconsistency),
        (RICH, b"a\0b\0", 4, ErrorKind::ProtocolInconsistency),
        (RICH, b"\xff\0", 2, ErrorKind::InvalidUtf8),
        (RICH, b"\0", usize::MAX, ErrorKind::ProtocolInconsistency),
    ] {
        assert_eq!(
            once(sys::AMS_MEL_COMMAND_REJECTED, result, text, required)
                .unwrap_err()
                .kind(),
            &kind
        );
    }
    for (status, kind) in [
        (sys::AMS_MEL_TIMEOUT, ErrorKind::Timeout),
        (
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            ErrorKind::ProviderException,
        ),
        (sys::AMS_MEL_PROVIDER_FAILED, ErrorKind::ProviderFailed),
        (sys::AMS_MEL_INTERNAL_ERROR, ErrorKind::InternalError),
    ] {
        let error = once(status, RICH, b"native\0", 7).unwrap_err();
        assert_eq!(error.kind(), &kind);
        assert_eq!(error.diagnostic(), Some("native"));
    }
    assert_eq!(
        once(sys::AMS_MEL_TIMEOUT, RICH, b"", 614)
            .unwrap_err()
            .kind(),
        &ErrorKind::Timeout
    );
}

#[test]
fn cached_recovery_reads_once_and_checks_each_field() {
    let description = format!("{}€{}", "x".repeat(510), "y".repeat(100));
    let mut diagnostic = description.as_bytes().to_vec();
    diagnostic.push(0);
    assert_eq!(diagnostic.len(), 614);
    let result = NativeResult {
        error_code: sys::AMS_MEL_ERROR_INVALID_STATE,
        ..RICH
    };
    for change in 0..=7 {
        let mut calls = 0;
        let outcome = wait_with(123, |timeout, out, d, capacity, required| {
            calls += 1;
            *out = result;
            *required = diagnostic.len();
            publish(d, capacity, &diagnostic);
            if calls == 1 {
                assert_eq!(timeout, 123);
                assert_eq!(capacity, 512);
            } else {
                assert_eq!(calls, 2);
                assert_eq!(timeout, 0);
                assert_eq!(capacity, 614);
                match change {
                    0 => (),
                    1 => return sys::AMS_MEL_PROVIDER_FAILED,
                    2 => out.report.command_id ^= 1,
                    3 => out.report.size ^= 1,
                    4 => out.report.timestamp_ns ^= 1,
                    5 => out.report.priority = sys::AMS_MEL_IR_PRIORITY_NORMAL,
                    6 => out.error_code = sys::AMS_MEL_ERROR_INVALID_ID,
                    7 => *required += 1,
                    _ => unreachable!(),
                }
            }
            sys::AMS_MEL_COMMAND_REJECTED
        });
        assert_eq!(calls, 2);
        if change == 0 {
            assert_eq!(
                outcome.unwrap(),
                InstrumentationResult::Rejected {
                    code: MelErrorCode::InvalidState,
                    description: description.clone()
                }
            );
        } else {
            assert_eq!(
                outcome.unwrap_err().kind(),
                &ErrorKind::ProtocolInconsistency
            );
        }
    }
}

#[test]
fn failed_recovery_allocation_does_not_reread() {
    FAIL_SIZE.with(|size| size.set(614));
    let outcome = once(sys::AMS_MEL_COMMAND_REJECTED, RICH, b"", 614);
    assert_eq!(FAIL_SIZE.with(|size| size.replace(0)), 0);
    assert_eq!(outcome.unwrap_err().kind(), &ErrorKind::InternalError);
}

fn fake() -> *mut sys::AmsMelIrInstrumentationRequest {
    ptr::NonNull::<u8>::dangling().as_ptr().cast()
}

#[test]
fn publication_is_guarded_and_primary_error_survives_cleanup() {
    for (status, text, published, expected, diagnostic) in [
        (
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            b"primary\0".as_slice(),
            true,
            ErrorKind::ProviderException,
            Some("primary"),
        ),
        (
            sys::AMS_MEL_OK,
            b"not empty\0",
            true,
            ErrorKind::ProtocolInconsistency,
            Some("successful native call returned a diagnostic"),
        ),
        (
            sys::AMS_MEL_OK,
            b"\0",
            false,
            ErrorKind::ProtocolInconsistency,
            Some("Instrumentation submission succeeded without a request observer"),
        ),
    ] {
        let cleaned = Cell::new(0);
        let error = submit_with(
            &InstrumentationLevelCommand {
                command_id: u32::MAX,
                priority: InstrumentationPriority::Debug,
            },
            |input, out, d, capacity, required| {
                assert_eq!(input.command_id, u32::MAX);
                assert_eq!(input.priority, sys::AMS_MEL_IR_PRIORITY_DEBUG);
                // SAFETY: writable output slots supplied by submit_with.
                unsafe {
                    assert!((*out).is_null());
                    if published {
                        *out = fake();
                    }
                    *required = text.len();
                }
                publish(d, capacity, text);
                status
            },
            |out| {
                assert_eq!(out, fake());
                cleaned.set(cleaned.get() + 1); // Fake cleanup leaves the native slot unreleased.
            },
        )
        .unwrap_err();
        assert_eq!(error.kind(), &expected);
        assert_eq!(error.diagnostic(), diagnostic);
        assert_eq!(cleaned.get(), usize::from(published));
    }
}

#[test]
fn contradictory_and_failed_release_never_republish() {
    for (status, bytes, kind, diagnostic) in [
        (
            sys::AMS_MEL_OK,
            b"\0".as_slice(),
            ErrorKind::ProtocolInconsistency,
            Some("Instrumentation request close succeeded without releasing the observer"),
        ),
        (
            sys::AMS_MEL_INTERNAL_ERROR,
            b"release failed\0",
            ErrorKind::InternalError,
            Some("release failed"),
        ),
    ] {
        let mut request = InstrumentationRequest {
            raw: fake(),
            _not_send_sync: PhantomData,
        };
        let error = request
            .close_with(|out, d, capacity, required| {
                // SAFETY: writable slots; fake observer deliberately not consumed.
                unsafe {
                    assert_eq!(*out, fake());
                    *required = bytes.len();
                }
                publish(d, capacity, bytes);
                status
            })
            .unwrap_err();
        assert_eq!(error.kind(), &kind);
        assert_eq!(error.diagnostic(), diagnostic);
        assert!(request.raw.is_null());
        drop(request); // A second native attempt on the fake would be invalid.
    }
}
