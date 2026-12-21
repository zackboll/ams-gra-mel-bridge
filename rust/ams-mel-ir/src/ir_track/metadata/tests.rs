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
            base: sys::AmsMelIrTrackMetadataEventV2 {
                base: sys::AmsMelIrTrackMetadataEventV1 {
                    kind: sys::AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA,
                    request_system_track_data: sys::AmsMelIrRequestSystemTrackDataV1 {
                        system_time_ns: time,
                        command_id,
                        request_id,
                        track_id,
                    },
                    ..Default::default()
                },
                ..Default::default()
            },
            ..View::default()
        };
        // SAFETY: this tag selects only the inline request, not any spans.
        let event = unsafe { convert_event(&view) }.unwrap();
        assert_eq!(
            event,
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
        static UNKNOWN: View = View {
            base: sys::AmsMelIrTrackMetadataEventV2 {
                base: sys::AmsMelIrTrackMetadataEventV1 { kind: u32::MAX, ..Default::default() },
                ..Default::default()
            },
            ..View::default()
        };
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
        static BAD_REPORTS: [View; 2] = [4, 0].map(|state| {
            let mut view = View::default();
            view.base.base.kind = sys::AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT;
            view.base.base.track_report = sys::AmsMelIrTrackReportV1 {
                state,
                mode: if state == 0 { 3 } else { 0 },
                ..Default::default()
            };
            view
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

fn candidate_view() -> View {
    View {
        base: sys::AmsMelIrTrackMetadataEventV2 {
            base: sys::AmsMelIrTrackMetadataEventV1 {
                kind: sys::AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE,
                ..Default::default()
            },
            ..Default::default()
        },
        ..Default::default()
    }
}

fn preproc_view() -> View {
    let mut view = View::default();
    view.base.base.kind = sys::AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE;
    view
}

#[test]
fn preproc_independent_spans_and_boundaries() {
    let first = sys::AmsMelIrCandidateObjectPreProcV1 {
        system_time_ns: i64::MIN,
        detection_category: u32::MAX,
        candidate_object_quality: f64::from_bits(0x7ff8_0000_0000_0012),
        az_sigma: f64::INFINITY,
        el_sigma: f64::NEG_INFINITY,
        background_normalizer: -0.0,
        candidate_object_with_background: sys::AmsMelIrCandidateBackgroundV1 {
            samples: [i16::MIN, -1, 0, 1, i16::MAX, -2, 2, -3, 3],
        },
        ..Default::default()
    };
    let last = sys::AmsMelIrCandidateObjectPreProcV1 {
        system_time_ns: i64::MAX,
        sensor_index: u32::MAX,
        edge: 1,
        ..first
    };
    let mut entries = [first; 901];
    entries[900] = last;
    let regions = [sys::AmsMelIrHotRegionV1::default(); 2];
    for (entry_count, hot_count) in [(0, 0), (0, 1), (1, 0), (1, 1), (901, 2)] {
        let mut view = preproc_view();
        // Unselected v2 spans must not be read.
        view.base.candidate_object_message.hot_regions.size = usize::MAX;
        let raw = &mut view.candidate_object_preproc_message;
        raw.header.number_of_cos = u16::MAX;
        raw.hot_regions.size = hot_count;
        raw.candidate_object_preprocs.size = entry_count;
        if hot_count != 0 {
            raw.hot_regions.data = regions.as_ptr();
        }
        if entry_count != 0 {
            raw.candidate_object_preprocs.data = entries.as_ptr();
        }
        // SAFETY: both selected spans are empty or point into live backing arrays.
        let TrackMetadataEvent::CandidateObjectPreProcMessage(message) =
            (unsafe { convert_event(&view) }).unwrap()
        else {
            panic!("expected typed PreProc metadata")
        };
        assert_eq!(message.header.number_of_cos, u16::MAX);
        assert_eq!(message.header.hot_regions.len(), hot_count);
        for region in message.header.hot_regions {
            assert_eq!(region.kind, HotRegionType::Invalid);
        }
        assert_eq!(message.candidate_object_preprocs.len(), entry_count);
        for (index, entry) in message.candidate_object_preprocs.iter().enumerate() {
            let is_last = index == 900;
            assert_eq!(
                entry.system_time_ns,
                if is_last { i64::MAX } else { i64::MIN }
            );
            assert_eq!(entry.sensor_index, if is_last { u32::MAX } else { 0 });
            assert_eq!(entry.edge, is_last);
            assert_eq!(entry.detection_category, u32::MAX);
            assert_eq!(
                entry.candidate_object_quality.to_bits(),
                0x7ff8_0000_0000_0012
            );
            assert_eq!(entry.az_sigma, f64::INFINITY);
            assert_eq!(entry.el_sigma, f64::NEG_INFINITY);
            assert_eq!(entry.background_normalizer.to_bits(), (-0.0_f64).to_bits());
            assert_eq!(
                entry.candidate_object_with_background,
                [[i16::MIN, -1, 0], [1, i16::MAX, -2], [2, -3, 3]],
            );
        }
    }
}

#[test]
fn preproc_conversion_releases_the_event() {
    unsafe extern "C" fn view_from_probe(
        event: *const Event,
        slot: *mut *const View,
        out: *mut c_char,
        capacity: usize,
        required: *mut usize,
    ) -> i32 {
        // SAFETY: slot is writable and the probe event points to the live view.
        unsafe { slot.write(event.cast()) };
        diagnostic(out, capacity, required, c"");
        sys::AMS_MEL_OK
    }
    let mut entries = [sys::AmsMelIrCandidateObjectPreProcV1::default(); 2];
    let mut regions = [sys::AmsMelIrHotRegionV1::default(); 2];
    let bad_pointer = ptr::dangling::<u8>();
    let before = releases();
    for (index, expected) in [
        Some("Track PreProc span has a null pointer"),
        Some("Track PreProc span is misaligned"),
        Some("Track PreProc span length is too large"),
        Some("Track hot-region span has a null pointer"),
        Some("Track hot-region span is misaligned"),
        Some("Track hot-region span length is too large"),
        Some("unknown Track hot-region type 4"),
        Some("invalid Track PreProc edge flag 2"),
        None,
    ]
    .into_iter()
    .enumerate()
    {
        let mut view = preproc_view();
        let raw = &mut view.candidate_object_preproc_message;
        regions[1].kind = if index == 6 {
            4
        } else {
            sys::AMS_MEL_IR_HOT_REGION_MASK
        };
        entries[1].edge = if index == 7 { 2 } else { 1 };
        raw.candidate_object_preprocs.size = entries.len();
        raw.candidate_object_preprocs.data = entries.as_ptr();
        raw.hot_regions.size = regions.len();
        raw.hot_regions.data = regions.as_ptr();
        raw.header.number_of_cos = 0;
        match index {
            0 => raw.candidate_object_preprocs.data = ptr::null(),
            1 => raw.candidate_object_preprocs.data = bad_pointer.cast(),
            2 => raw.candidate_object_preprocs.size = i32::MAX as usize + 1,
            3 => raw.hot_regions.data = ptr::null(),
            4 => raw.hot_regions.data = bad_pointer.cast(),
            5 => raw.hot_regions.size = i32::MAX as usize + 1,
            6..=8 => (),
            _ => unreachable!(),
        }
        let result = receive_with(
            consume::<Event>,
            |slot, d, c, r| {
                // SAFETY: the writable output is guarded and the view lives through receive.
                unsafe { slot.write(ptr::from_mut(&mut view).cast()) };
                diagnostic(d, c, r, c"");
                sys::AMS_MEL_OK
            },
            view_from_probe,
        );
        if let Some(expected) = expected {
            let failure = result.unwrap_err();
            assert_eq!(failure.kind(), &ErrorKind::ProtocolInconsistency);
            assert!(
                failure.diagnostic().unwrap().contains(expected),
                "{failure:?}"
            );
        } else {
            let TrackMetadataEvent::CandidateObjectPreProcMessage(message) = result.unwrap() else {
                panic!("expected typed PreProc metadata")
            };
            assert_eq!(message.header.number_of_cos, 0);
            assert_eq!(message.header.hot_regions[1].kind, HotRegionType::Mask);
            assert!(message.candidate_object_preprocs[1].edge);
        }
        assert_eq!(releases(), before + index + 1);
    }
}

#[test]
fn candidate_prefix_and_float_bits() {
    let mut objects = [sys::AmsMelIrCandidateObjectV1::default(); 900];
    let mut regions = [sys::AmsMelIrHotRegionV1::default(); 4];
    for (region, kind) in regions.iter_mut().zip(0..4) {
        region.kind = kind;
        region.top = u16::MAX;
    }
    objects[0].system_time_ns = i64::MIN;
    objects[0].sensor_index = u32::MAX;
    objects[0].detection_category = u32::MAX;
    objects[0].subpixel.row = -0.0;
    objects[0].subpixel.column = f64::from_bits(1);
    objects[0].intensity = f64::from_bits(0x7ff8_0000_0000_0012);
    objects[0].signal_to_noise_ratio = f64::NEG_INFINITY;
    objects[0].signal_to_interference_ratio = f64::MAX;
    objects[899].system_time_ns = i64::MAX;
    for (count, hot_count) in [(0, 0), (0, 1), (1, 0), (1, 1), (900, 4)] {
        let mut view = candidate_view();
        let raw = &mut view.base.candidate_object_message;
        raw.header.number_of_cos = count;
        raw.header.stack_frame_index = u16::MAX;
        raw.header.tov_utc_ns = i64::MIN;
        raw.header.cfar = f32::from_bits(0x7fc0_0012);
        raw.candidate_objects.size = usize::from(count);
        raw.hot_regions.size = hot_count;
        if count != 0 {
            raw.candidate_objects.data = objects.as_ptr();
        }
        if hot_count != 0 {
            raw.hot_regions.data = regions.as_ptr();
        }
        // SAFETY: selected spans borrow initialized stack arrays for this copy.
        let TrackMetadataEvent::CandidateObjectMessage(message) =
            (unsafe { convert_event(&view) }).unwrap()
        else {
            panic!("expected candidate metadata")
        };
        assert_eq!(message.header.number_of_cos, count);
        assert_eq!(message.header.stack_frame_index, u16::MAX);
        assert_eq!(message.header.validity_flag_bitfield, 0);
        assert_eq!(message.header.tov_utc_ns, i64::MIN);
        assert_eq!(message.header.cfar.to_bits(), 0x7fc0_0012);
        assert_eq!(message.header.hot_regions.len(), hot_count);
        assert_eq!(message.candidate_objects.len(), usize::from(count));
        for (region, kind) in message.header.hot_regions.iter().zip([
            HotRegionType::Invalid,
            HotRegionType::Flare,
            HotRegionType::Solar,
            HotRegionType::Mask,
        ]) {
            assert_eq!(region.kind, kind);
            assert_eq!(region.top, u16::MAX);
        }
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
            assert_eq!(
                message.candidate_objects[1..899],
                vec![message.candidate_objects[1]; 898]
            );
        }
    }
}

#[test]
fn candidate_conversion_releases_the_event() {
    unsafe extern "C" fn view_from_probe(
        event: *const Event,
        slot: *mut *const View,
        out: *mut c_char,
        capacity: usize,
        required: *mut usize,
    ) -> i32 {
        // SAFETY: the probe passes a live View as its opaque handle and the
        // wrapper provides a writable output slot.
        unsafe { slot.write(event.cast()) };
        diagnostic(out, capacity, required, c"");
        sys::AMS_MEL_OK
    }

    let regions = [sys::AmsMelIrHotRegionV1 {
        kind: 4,
        ..Default::default()
    }];
    let valid_regions = [sys::AmsMelIrHotRegionV1 {
        kind: sys::AMS_MEL_IR_HOT_REGION_MASK,
        ..Default::default()
    }];
    let objects = [sys::AmsMelIrCandidateObjectV1 {
        sensor_index: 123,
        ..Default::default()
    }];
    let bad_pointer = ptr::dangling::<u8>();
    let before = releases();
    for (index, expected) in [
        Some("inconsistent Track candidate-object count"),
        Some("inconsistent Track candidate-object count"),
        Some("native Track candidate-object span has a null pointer"),
        Some("native Track candidate-object span is misaligned"),
        Some("native Track hot-region span has a null pointer"),
        Some("native Track hot-region span is misaligned"),
        Some("native Track hot-region span length is too large"),
        Some("unknown Track hot-region type 4"),
        None,
        None,
    ]
    .into_iter()
    .enumerate()
    {
        let mut view = candidate_view();
        let raw = &mut view.base.candidate_object_message;
        match index {
            0 => raw.header.number_of_cos = 1,
            1 => {
                raw.header.number_of_cos = 901;
                raw.candidate_objects.size = 901;
            }
            2 | 3 => {
                raw.header.number_of_cos = 1;
                raw.candidate_objects.size = 1;
                if index == 3 {
                    raw.candidate_objects.data = bad_pointer.cast();
                }
            }
            4 => raw.hot_regions.size = 1,
            5 => {
                raw.hot_regions.size = 1;
                raw.hot_regions.data = bad_pointer.cast();
            }
            6 => raw.hot_regions.size = usize::MAX,
            7 => {
                raw.hot_regions.size = 1;
                raw.hot_regions.data = regions.as_ptr();
            }
            8 => {
                // A selected inline variant must not inspect inactive spans.
                raw.hot_regions.size = usize::MAX;
                view.base.base.kind = sys::AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA;
            }
            9 => {
                raw.header.number_of_cos = 1;
                raw.candidate_objects.data = objects.as_ptr();
                raw.candidate_objects.size = 1;
                raw.hot_regions.data = valid_regions.as_ptr();
                raw.hot_regions.size = 1;
            }
            _ => unreachable!(),
        }
        let result = receive_with(
            consume::<Event>,
            |slot, d, c, r| {
                // SAFETY: the guard slot is writable. The probe view is live
                // through conversion; intentionally bad spans are rejected before dereference.
                unsafe { slot.write(ptr::from_mut(&mut view).cast()) };
                diagnostic(d, c, r, c"");
                sys::AMS_MEL_OK
            },
            view_from_probe,
        );
        if let Some(expected) = expected {
            let failure = result.unwrap_err();
            assert_eq!(failure.kind(), &ErrorKind::ProtocolInconsistency);
            assert!(
                failure.diagnostic().unwrap().contains(expected),
                "{failure:?}"
            );
        } else if index == 8 {
            assert!(matches!(
                result.unwrap(),
                TrackMetadataEvent::RequestSystemTrackData(_)
            ));
        } else {
            let TrackMetadataEvent::CandidateObjectMessage(message) = result.unwrap() else {
                panic!("expected candidate metadata")
            };
            assert_eq!(message.candidate_objects[0].sensor_index, 123);
            assert_eq!(message.header.hot_regions[0].kind, HotRegionType::Mask);
        }
        assert_eq!(releases(), before + index + 1);
    }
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
