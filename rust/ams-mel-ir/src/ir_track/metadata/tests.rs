use super::*;
use std::cell::Cell;
use std::ffi::CStr;

thread_local! {
    static RELEASES: Cell<usize> = const { Cell::new(0) };
}

fn releases() -> usize {
    RELEASES.with(Cell::get)
}

fn diagnostic(out: *mut c_char, capacity: usize, required: *mut usize, text: &CStr) {
    let bytes = text.to_bytes_with_nul();
    // SAFETY: test wrappers provide writable outputs or omit the diagnostic.
    unsafe {
        if !required.is_null() {
            required.write(bytes.len());
        }
        if !out.is_null() {
            assert!(capacity >= bytes.len());
            ptr::copy_nonoverlapping(bytes.as_ptr().cast(), out, bytes.len());
        }
    }
}

unsafe extern "C" fn consume<T>(
    slot: *mut *mut T,
    out: *mut c_char,
    capacity: usize,
    required: *mut usize,
) -> i32 {
    // SAFETY: the guard provides a writable slot; this probe doesn't dereference the handle.
    unsafe { slot.write(ptr::null_mut()) };
    RELEASES.with(|n| n.set(n.get() + 1));
    diagnostic(out, capacity, required, c"");
    sys::AMS_MEL_OK
}

unsafe extern "C" fn fail_release(
    _: *mut *mut Stream,
    out: *mut c_char,
    capacity: usize,
    required: *mut usize,
) -> i32 {
    RELEASES.with(|n| n.set(n.get() + 1));
    diagnostic(out, capacity, required, c"release failed");
    sys::AMS_MEL_PROVIDER_FAILED
}

#[test]
fn exact_integer_extrema() {
    for (time, ids) in [
        (i64::MIN, [u32::MAX, 0, 0x8000_0000]),
        (i64::MAX, [0, 0x8000_0000, u32::MAX]),
        (0, [0x8000_0000, u32::MAX, 0]),
    ] {
        let [command_id, request_id, track_id] = ids;
        let view = View {
            kind: sys::AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA,
            request_system_track_data: sys::AmsMelIrRequestSystemTrackDataV1 {
                system_time_ns: time,
                command_id,
                request_id,
                track_id,
            },
            ..View::default()
        };
        assert_eq!(
            convert_event(&view).unwrap(),
            TrackMetadataEvent::RequestSystemTrackData(RequestSystemTrackData {
                system_time_ns: time,
                command_id,
                request_id,
                track_id,
            })
        );
    }
}

#[test]
fn open_rollback_and_release_disarm() {
    let before = releases();
    let failure = open_with(consume::<Stream>, |slot, d, c, r| {
        // SAFETY: open_with supplies a writable guarded slot.
        unsafe { slot.write(ptr::dangling_mut()) };
        diagnostic(d, c, r, c"registration failed");
        sys::AMS_MEL_PROVIDER_EXCEPTION
    })
    .unwrap_err();
    assert_eq!(failure.kind(), &ErrorKind::ProviderException);
    assert_eq!(failure.diagnostic(), Some("registration failed"));
    assert_eq!(releases(), before + 1);

    let missing = open_with(consume::<Stream>, |_, d, c, r| {
        diagnostic(d, c, r, c"");
        sys::AMS_MEL_OK
    })
    .unwrap_err();
    assert_eq!(missing.kind(), &ErrorKind::ProtocolInconsistency);
    assert_eq!(releases(), before + 1);

    let mut stream = open_with(fail_release, |slot, d, c, r| {
        // SAFETY: open_with supplies a writable guarded slot.
        unsafe { slot.write(ptr::dangling_mut()) };
        diagnostic(d, c, r, c"");
        sys::AMS_MEL_OK
    })
    .unwrap();
    let failure = stream.close().unwrap_err();
    assert_eq!(failure.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(failure.diagnostic(), Some("release failed"));
    assert!(!stream.is_open());
    stream.close().unwrap();
    drop(stream);
    assert_eq!(releases(), before + 2);
}

unsafe extern "C" fn unknown_view(
    _: *const Event,
    slot: *mut *const View,
    out: *mut c_char,
    capacity: usize,
    required: *mut usize,
) -> i32 {
    thread_local! {
        static UNKNOWN: View = View { kind: u32::MAX, ..View::default() };
    }
    // SAFETY: slot is writable; immutable thread-local backing outlives this synchronous use.
    UNKNOWN.with(|view| unsafe { slot.write(view) });
    diagnostic(out, capacity, required, c"");
    sys::AMS_MEL_OK
}

unsafe extern "C" fn null_view(
    _: *const Event,
    _: *mut *const View,
    out: *mut c_char,
    capacity: usize,
    required: *mut usize,
) -> i32 {
    diagnostic(out, capacity, required, c"");
    sys::AMS_MEL_OK
}

#[test]
fn event_released_on_view_and_conversion_failure() {
    let before = releases();
    for (index, view) in [unknown_view as EventView, null_view]
        .into_iter()
        .enumerate()
    {
        let failure = receive_with(
            consume::<Event>,
            |slot, d, c, r| {
                // SAFETY: receive_with supplies a writable guarded output slot.
                unsafe { slot.write(ptr::dangling_mut()) };
                diagnostic(d, c, r, c"");
                sys::AMS_MEL_OK
            },
            view,
        )
        .unwrap_err();
        assert_eq!(failure.kind(), &ErrorKind::ProtocolInconsistency);
        assert_eq!(releases(), before + index + 1);
    }
    let failure = receive_with(
        consume::<Event>,
        |_, d, c, r| {
            diagnostic(d, c, r, c"");
            sys::AMS_MEL_OK
        },
        unknown_view,
    )
    .unwrap_err();
    assert_eq!(failure.kind(), &ErrorKind::ProtocolInconsistency);
    assert_eq!(releases(), before + 2);
}
