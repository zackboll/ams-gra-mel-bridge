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

unsafe extern "C" fn malformed_report_view<const BAD_STATE: bool>(
    _: *const Event,
    slot: *mut *const View,
    out: *mut c_char,
    capacity: usize,
    required: *mut usize,
) -> i32 {
    thread_local! {
        static BAD_REPORTS: [View; 2] = [4, 0].map(|state| View {
            kind: sys::AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT,
            track_report: sys::AmsMelIrTrackReportV1 {
                state,
                mode: if state == 0 { 3 } else { 0 },
                ..Default::default()
            },
            ..Default::default()
        });
    }
    // SAFETY: slot is writable; immutable thread-local backing outlives conversion.
    BAD_REPORTS.with(|views| unsafe { slot.write(&views[usize::from(!BAD_STATE)]) });
    diagnostic(out, capacity, required, c"");
    sys::AMS_MEL_OK
}

#[test]
fn event_released_on_view_and_conversion_failure() {
    let before = releases();
    let views: [EventView; 4] = [
        unknown_view,
        null_view,
        malformed_report_view::<true>,
        malformed_report_view::<false>,
    ];
    for (index, view) in views.into_iter().enumerate() {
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
    assert_eq!(releases(), before + views.len());
}

#[test]
fn report_zero_and_enum_alternatives() {
    let zero = sys::AmsMelIrTrackReportV1::default();
    let ned = NorthEastDown {
        north: 0.0,
        east: 0.0,
        down: 0.0,
    };
    assert_eq!(
        report::convert_report(&zero).unwrap(),
        IrstTrackReport {
            system_time_ns: 0,
            activity_id: 0,
            measured_ned: ned,
            measured_intensity: 0.0,
            measured_snr: 0.0,
            filtered_ned: ned,
            filtered_intensity: 0.0,
            filtered_snr: 0.0,
            range_m: 0.0,
            range_error_m: 0.0,
            spatial_extent_rad: 0.0,
            track_quality: 0.0,
            clutter: 0.0,
            age_ns: 0,
            state: IrstTrackState::Idle,
            mode: IrstTrackMode::Idle,
        }
    );
    for (state, expected_state) in [
        (0, IrstTrackState::Idle),
        (1, IrstTrackState::Detected),
        (2, IrstTrackState::Coast),
        (3, IrstTrackState::Dropped),
    ] {
        for (mode, expected_mode) in [
            (0, IrstTrackMode::Idle),
            (1, IrstTrackMode::Scan),
            (2, IrstTrackMode::Stare),
        ] {
            let report = report::convert_report(&sys::AmsMelIrTrackReportV1 {
                state,
                mode,
                ..zero
            })
            .unwrap();
            assert_eq!((report.state, report.mode), (expected_state, expected_mode));
        }
    }
}

#[test]
fn report_preserves_integer_extrema_and_abi_float_bits() {
    let nan = f64::from_bits(0x7ff8_0000_0000_0050);
    for (system_time_ns, age_ns) in [(i64::MIN, i64::MAX), (i64::MAX, i64::MIN)] {
        let raw = sys::AmsMelIrTrackReportV1 {
            system_time_ns,
            activity_id: u32::MAX,
            age_ns,
            measured_ned: sys::AmsMelNorthEastDownV1 {
                north: -0.0,
                east: nan,
                down: f64::INFINITY,
            },
            filtered_ned: sys::AmsMelNorthEastDownV1 {
                north: f64::NEG_INFINITY,
                east: f64::from_bits(1),
                down: f64::MAX,
            },
            measured_intensity: f64::MIN,
            measured_snr: -0.0,
            filtered_intensity: nan,
            filtered_snr: f64::INFINITY,
            range_m: f64::MAX,
            range_error_m: f64::from_bits(2),
            spatial_extent_rad: f64::NEG_INFINITY,
            track_quality: 1.5,
            clutter: -f64::MIN_POSITIVE,
            ..Default::default()
        };
        let value = report::convert_report(&raw).unwrap();
        assert_eq!(value.system_time_ns, system_time_ns);
        assert_eq!(value.activity_id, u32::MAX);
        assert_eq!(value.age_ns, age_ns);
        for (actual, original) in [
            (value.measured_ned.north, raw.measured_ned.north),
            (value.measured_ned.east, raw.measured_ned.east),
            (value.measured_ned.down, raw.measured_ned.down),
            (value.filtered_ned.north, raw.filtered_ned.north),
            (value.filtered_ned.east, raw.filtered_ned.east),
            (value.filtered_ned.down, raw.filtered_ned.down),
            (value.measured_intensity, raw.measured_intensity),
            (value.measured_snr, raw.measured_snr),
            (value.filtered_intensity, raw.filtered_intensity),
            (value.filtered_snr, raw.filtered_snr),
            (value.range_m, raw.range_m),
            (value.range_error_m, raw.range_error_m),
            (value.spatial_extent_rad, raw.spatial_extent_rad),
            (value.track_quality, raw.track_quality),
            (value.clutter, raw.clutter),
        ] {
            assert_eq!(actual.to_bits(), original.to_bits());
        }
    }
}
