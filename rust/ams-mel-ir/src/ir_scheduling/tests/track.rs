use super::*;

fn fixture() -> SchedulingTrackTask {
    SchedulingTrackTask {
        command_id: u32::MAX,
        parameters: SchedulingTrackParameters {
            duration_ns: i64::MIN,
            count: 0,
            targets: std::array::from_fn(|i| SchedulingTrackTarget {
                target_id: i32::MIN + i as i32,
                location_azimuth_rad: -0.0,
                location_elevation_rad: f64::from_bits(1 + i as u64),
                rate_azimuth_rad_per_second: f64::NEG_INFINITY,
                rate_elevation_rad_per_second: f64::from_bits(0x7ff8_0000_0000_0123 + i as u64),
            }),
        },
        task_info: TASK,
    }
}

// The mock records the last TrackTask in one process-wide slot.
static TRACK_FIXTURE: std::sync::Mutex<()> = std::sync::Mutex::new(());

#[test]
fn complete_conversion_for_every_count_and_invalid_bounds() {
    let mut task = fixture();
    for count in (0..=255).chain([256, u32::MAX]) {
        task.parameters.count = count;
        let raw = raw_track_task(&task);
        let p = &raw.track_parameters;
        assert_eq!(raw.command_id, u32::MAX);
        assert_eq!(p.duration_ns, i64::MIN);
        assert_eq!(p.count, count);
        assert_eq!(p.targets.len(), 255);
        for (i, target) in p.targets.iter().enumerate() {
            assert_eq!(target.target_id, i32::MIN + i as i32);
            assert_eq!(target.location_azimuth_rad.to_bits(), (-0.0_f64).to_bits());
            assert_eq!(target.location_elevation_rad.to_bits(), 1 + i as u64);
            assert_eq!(
                target.rate_azimuth_rad_per_second.to_bits(),
                0xfff0_0000_0000_0000
            );
            assert_eq!(
                target.rate_elevation_rad_per_second.to_bits(),
                0x7ff8_0000_0000_0123 + i as u64
            );
        }
        assert_eq!(raw.task_info.system_time_ns, i64::MIN);
        assert_eq!(raw.task_info.request_id, 0xf123_4567);
        assert_eq!(raw.task_info.action, 0);
        assert_eq!(raw.task_info.precedence_within_priority, u32::MAX);
        assert_eq!(raw.task_info.priority, 0x8000_0001);
    }
}

#[test]
fn native_rejects_invalid_task_info_action() {
    let _fixture = TRACK_FIXTURE.lock().unwrap();
    let session = Session::open(mock_provider(), "sched-track-success", "").unwrap();
    let mut channel = session.open_scheduling_channel(&config()).unwrap();
    channel.enable().unwrap();
    let mut raw = raw_track_task(&fixture());
    // A safe caller cannot construct this discriminator.
    raw.task_info.action = 4;
    let error = submit_with("TrackTask", |out, d, c, r| {
        assert!(out.is_null());
        // SAFETY: unique live channel, initialized record and writable outputs.
        unsafe { sys::ams_mel_ir_scheduling_exec_track(channel.raw, &raw, out, d, c, r) }
    })
    .unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::InvalidArgument);
    assert_eq!(error.diagnostic(), Some("invalid Scheduling TrackTask"));
    channel.close().unwrap();
    session.close().unwrap();
}

#[test]
fn null_success_is_not_a_request() {
    let mut calls = 0;
    let error = submit_with("TrackTask", |out, d, _, r| {
        calls += 1;
        assert!(out.is_null());
        // SAFETY: writable diagnostic buffer and length slot.
        unsafe {
            *d = 0;
            *r = 1;
        }
        sys::AMS_MEL_OK
    })
    .unwrap_err();
    assert_eq!(calls, 1);
    assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
    assert_eq!(
        error.diagnostic(),
        Some("Scheduling TrackTask succeeded without a request owner")
    );
}

#[test]
fn contradictory_outputs_and_malformed_diagnostics() {
    let _fixture = TRACK_FIXTURE.lock().unwrap();
    let task = fixture();
    contradictory_owner_and_diagnostics("TrackTask", "sched-track-success", |channel| {
        channel.exec_track(&task)
    });
}

#[test]
fn independent_of_actual_matching_ack_delivery() {
    let _fixture = TRACK_FIXTURE.lock().unwrap();
    let task = fixture();
    independent_ack(
        "sched-track-delayed",
        task.command_id,
        task.task_info.request_id,
        18,
        |channel| channel.exec_track(&task),
    );
}
