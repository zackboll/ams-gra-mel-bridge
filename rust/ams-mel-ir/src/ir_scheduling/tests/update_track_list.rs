//! Exercise receipt conversion through the real shared event guard. Scripted
//! event tokens are Rust boxes and never enter the native facade. Hostile
//! view/release/diagnostic outputs are covered once by the shared-helper
//! tests in `tests/execute_task_ack.rs`.
use super::*;
use std::cell::Cell;

type Raw = sys::AmsMelIrUpdateTrackListResponseV1;
type Event = sys::AmsMelIrSchedulingUpdateTrackListEvent;

const RECEIPTS: [(u32, TrackListResponse); 4] = [
    (
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE,
        TrackListResponse::None,
    ),
    (
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED,
        TrackListResponse::Rejected,
    ),
    (
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED,
        TrackListResponse::RejectedExpired,
    ),
    (
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED,
        TrackListResponse::Accepted,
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

/// One guarded Receive of a scripted event, asserting exactly one release.
fn convert(command_id: u32, response: u32) -> Result<UpdateTrackListResponse, Error> {
    let releases = Rc::new(Cell::new(0));
    let token = Box::new(Token {
        raw: Raw {
            command_id,
            response,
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
        report_from_raw,
    );
    assert_eq!(releases.get(), 1, "event must be freed exactly once");
    result
}

#[test]
fn copies_both_fields_for_every_receipt_and_identifier_pattern() {
    // Zero, maximum, high bit, low bit, and a repeated then out-of-order pair.
    let ids = [0, u32::MAX, 0x8000_0000, 1, 0x8000_0001, 0x8000_0001, 7];
    for (index, command_id) in ids.into_iter().enumerate() {
        for (raw, expected) in RECEIPTS {
            assert_eq!(
                convert(command_id, raw).unwrap(),
                UpdateTrackListResponse {
                    command_id,
                    response: expected,
                },
                "id index {index}, receipt {raw}"
            );
        }
    }
}

#[test]
fn rejection_receipts_are_values_not_errors() {
    for response in [
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED,
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED,
    ] {
        assert!(convert(u32::MAX, response).is_ok());
    }
}

#[test]
fn unknown_discriminators_reject_the_whole_report() {
    for response in [4, 5, 0x8000_0000, u32::MAX] {
        let error = convert(u32::MAX, response).unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
        assert_eq!(
            error.diagnostic(),
            Some(
                format!(
                    "Scheduling UpdateTrackListResponse view returned unknown \
                     TrackListResponse value {response}"
                )
                .as_str()
            )
        );
    }
    // A rejected report does not disturb the next valid conversion.
    assert_eq!(
        convert(0, sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED)
            .unwrap()
            .response,
        TrackListResponse::Accepted
    );
}

#[test]
fn shared_receipt_conversion_names_its_native_source() {
    for (raw, expected) in RECEIPTS {
        assert_eq!(track_list_response(raw, "native wait").unwrap(), expected);
        assert_eq!(track_list_response(raw, VIEW).unwrap(), expected);
    }
    // The typed Wait keeps its prior diagnostic text byte for byte.
    assert_eq!(
        track_list_response(4, "native wait")
            .unwrap_err()
            .diagnostic(),
        Some("native wait returned unknown TrackListResponse value 4")
    );
}

#[test]
fn report_is_independent_of_its_released_event() {
    let report = convert(
        0x8000_0001,
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED,
    )
    .unwrap();
    // The scripted event box has been freed; the report owns plain values.
    let moved = report;
    assert_eq!(moved.command_id, 0x8000_0001);
    assert_eq!(moved.response, TrackListResponse::RejectedExpired);
}
