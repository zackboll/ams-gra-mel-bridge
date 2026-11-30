use super::*;

const WAIT_MS: u32 = 5_000;
const DISPATCH: &str = "scheduling_track_task_exec";

fn fixture(index: usize) -> SchedulingTrackTask {
    // Cross-crate assignments check type identity, including the array length.
    let targets: [ams_mel_ir::SchedulingTrackTarget; ams_mel_ir::SCHEDULING_TRACK_TARGET_CAPACITY] =
        std::array::from_fn(|i| -> SchedulingTrackTarget {
            SchedulingTrackTarget {
                target_id: match i {
                    0 => i32::MIN,
                    1 | 254 => i32::MAX,
                    _ => -(i as i32),
                },
                location_azimuth_rad: if i == 0 { -0.0 } else { i as f64 + 0.25 },
                location_elevation_rad: f64::from_bits(1 + i as u64),
                rate_azimuth_rad_per_second: if i == 254 {
                    f64::INFINITY
                } else {
                    -(i as f64) - 0.75
                },
                rate_elevation_rad_per_second: f64::from_bits(0x7ff8_0000_0000_0123 + i as u64),
            }
        });
    let parameters: ams_mel_ir::SchedulingTrackParameters = SchedulingTrackParameters {
        duration_ns: [i64::MIN, i64::MAX, -42, 0][index],
        count: [0, 1, 254, 255][index],
        targets,
    };
    let task: ams_mel_ir::SchedulingTrackTask = SchedulingTrackTask {
        command_id: [u32::MAX, 0x8000_0000, 17, 0][index],
        parameters,
        task_info: SchedulingTaskInfo {
            system_time_ns: [i64::MAX, i64::MIN, 0, -17][index],
            request_id: [0xf123_4567, u32::MAX, 0, 19][index],
            action: [
                TaskListAction::Normal,
                TaskListAction::Next,
                TaskListAction::Immediate,
                TaskListAction::Abort,
            ][index],
            precedence_within_priority: [u32::MAX, 0, 37, 0x8000_0002][index],
            priority: [0x8000_0001, u32::MAX, 0, 21][index],
        },
    };
    task
}

fn verify_values(pin: &Pin, task: &SchedulingTrackTask, action: usize) {
    assert_eq!(SCHEDULING_TRACK_TARGET_CAPACITY, 255);
    let mut actual = [0_u64; 8 + 5 * SCHEDULING_TRACK_TARGET_CAPACITY];
    // SAFETY: pinned mock symbol copies exactly 8 + 5*255 words. This isolated
    // subprocess reads after synchronous dispatch, with no other writers.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_scheduling_track_values".as_ptr());
        assert!(!symbol.is_null());
        let read: unsafe extern "C" fn(*mut u64) = std::mem::transmute(symbol);
        read(actual.as_mut_ptr());
    }
    let p = &task.parameters;
    let t = task.task_info;
    assert_eq!(
        actual[..8],
        [
            u64::from(task.command_id),
            p.duration_ns as u64,
            u64::from(p.count),
            t.system_time_ns as u64,
            u64::from(t.request_id),
            action as u64,
            u64::from(t.precedence_within_priority),
            u64::from(t.priority),
        ]
    );
    for (i, target) in p.targets.iter().enumerate() {
        assert_eq!(
            actual[8 + 5 * i..13 + 5 * i],
            [
                target.target_id as u64,
                target.location_azimuth_rad.to_bits(),
                target.location_elevation_rad.to_bits(),
                target.rate_azimuth_rad_per_second.to_bits(),
                target.rate_elevation_rad_per_second.to_bits(),
            ],
            "stored target {i}, active count {}",
            p.count
        );
    }
}

fn check_dispatch(log: &Log, pin: &Pin, count: u32) {
    assert_eq!(pin.count(c"mock_scheduling_track_calls"), count);
    log.check(DISPATCH, count as usize);
    log.check("keepalive_sent", 0);
    log.check("comms_sent", 0);
    log.no_unexpected_scheduling_operations(Some(DISPATCH));
}

fn check_error(error: Error, kind: ErrorKind, diagnostic: &str) {
    assert_eq!(error.kind(), &kind);
    assert_eq!(error.diagnostic(), Some(diagnostic));
}

fn completed(value: CommandReturn) -> ReturnResult {
    ReturnResult::Completed { value }
}

fn terminal(case: &str, submission: Result<ams_mel_ir::ReturnRequest, Error>) {
    if case == "exec-throw" {
        check_error(
            submission.unwrap_err(),
            ErrorKind::ProviderException,
            "mock TrackTask exec exception",
        );
    } else if case == "invalid-future" {
        check_error(
            submission.unwrap_err(),
            ErrorKind::ProviderFailed,
            "provider returned an invalid common request future",
        );
    } else {
        let mut request: ReturnRequest = submission.unwrap();
        let result = request.wait(WAIT_MS);
        assert_eq!(request.wait(0), result);
        match case {
            "success" | "reentry" => assert_eq!(result.unwrap(), completed(CommandReturn::Success)),
            "fail" => assert_eq!(result.unwrap(), completed(CommandReturn::Fail)),
            "not-supported" => assert_eq!(result.unwrap(), completed(CommandReturn::NotSupported)),
            "not-implemented" => {
                assert_eq!(result.unwrap(), completed(CommandReturn::NotImplemented))
            }
            "unsupported" | "invalid-state" => assert_eq!(
                result.unwrap(),
                ReturnResult::Rejected {
                    code: if case == "unsupported" {
                        MelErrorCode::Unsupported
                    } else {
                        MelErrorCode::InvalidState
                    },
                    description: format!("TrackTask rejection: {}", "x".repeat(1024)),
                }
            ),
            "future-throw" => check_error(
                result.unwrap_err(),
                ErrorKind::ProviderException,
                "mock TrackTask future exception",
            ),
            "null" | "malformed" => check_error(
                result.unwrap_err(),
                ErrorKind::ProviderFailed,
                "provider returned null or unowned successful Return result",
            ),
            "invalid-return" => check_error(
                result.unwrap_err(),
                ErrorKind::ProviderFailed,
                "provider returned unknown IR Return value",
            ),
            _ => unreachable!("{case}"),
        }
        request.close().unwrap();
    }
}

fn assert_unavailable(channel: &mut SchedulingChannel, task: &SchedulingTrackTask, closed: bool) {
    check_error(
        channel.exec_track(task).unwrap_err(),
        ErrorKind::ProviderFailed,
        if closed {
            "IR Scheduling channel is closed"
        } else {
            "common channel is not available"
        },
    );
}

fn pending(case: &str, log: &Log, pin: Pin, session: Session, mut channel: SchedulingChannel) {
    let mut view = channel.channel_view().unwrap();
    let task = fixture(2);
    let request = if let Some(stage) = case.strip_prefix("post-") {
        env::set_var("AMS_MEL_TEST_COMMON_POST_SEND_FAILURE", stage);
        check_error(
            channel.exec_track(&task).unwrap_err(),
            ErrorKind::InternalError,
            "injected publication failure; completion worker owns future",
        );
        None
    } else {
        let mut request = channel.exec_track(&task).unwrap();
        for timeout in [0, 5, 0] {
            assert_eq!(
                request.wait(timeout).unwrap_err().kind(),
                &ErrorKind::Timeout
            );
        }
        check_error(
            channel.exec_track(&task).unwrap_err(),
            ErrorKind::ResourceExhausted,
            "async request limit reached",
        );
        match case {
            "observer-close" => {
                request.close().unwrap();
                None
            }
            "observer-drop" => {
                drop(request);
                None
            }
            _ => Some(request),
        }
    };
    // The admission permit outlives observer Close, Drop, or failed publication.
    check_error(
        view.send_keepalive().unwrap_err(),
        ErrorKind::ResourceExhausted,
        "async request limit reached",
    );
    verify_values(&pin, &task, 2);
    check_dispatch(log, &pin, 1);
    if case == "channel-first" {
        channel.close().unwrap();
        session.close().unwrap();
    } else {
        session.close().unwrap();
        channel.close().unwrap();
    }
    assert_unavailable(&mut channel, &task, true);
    assert_eq!(
        view.capabilities().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    view.close().unwrap();
    drop(pin);
    for event in [
        "scheduling_disabled",
        "channel_detached",
        "library_unloaded",
    ] {
        log.check(event, 0);
    }
    let pin = Pin::loaded(); // No test loader pin survived parent closure.
    pin.release(18); // TrackTask mock future family.
    if let Some(mut request) = request {
        let result = request.wait(WAIT_MS);
        assert_eq!(request.wait(0), result);
        if case == "detach-fail" {
            check_error(
                result.unwrap_err(),
                ErrorKind::ProviderFailed,
                "deferred Scheduling cleanup failed",
            );
        } else {
            assert_eq!(result.unwrap(), completed(CommandReturn::Success));
        }
        request.close().unwrap();
    }
    wait_for_return_cleanup();
    check_dispatch(log, &pin, 1);
    log.check("scheduling_enabled", 1);
    drop(pin);
    if case == "detach-fail" {
        log.check("channel_detach_failed", 1);
        log.check("scheduling_disabled", 1);
        log.check("channel_detached", 0);
        log.check("scheduling_channel_destroyed", 0);
        log.check("library_unloaded", 0);
        drop(Pin::loaded());
    } else {
        log.check_cleanup_order(true);
    }
}

pub(super) fn run(scenario: &str, log: &Log) {
    let case = scenario.strip_prefix("track-").unwrap();
    let held = matches!(
        case,
        "channel-first" | "session-first" | "observer-close" | "observer-drop" | "detach-fail"
    ) || case.starts_with("post-");
    let instance = match case {
        "admission-states" => "sched-enable-fail".into(),
        "reentry" | "invalid-count" => "sched-track-success".into(),
        _ if held && case != "detach-fail" => "sched-track-delayed".into(),
        _ => format!("sched-{scenario}"),
    };
    let session = Session::open_with_options(
        provider(),
        &instance,
        "",
        SessionOptions {
            max_async_requests: 1,
        },
    )
    .unwrap();
    let pin = Pin::loaded();
    let mut channel = session.open_scheduling_channel(&config()).unwrap();
    let mut task = fixture(0);
    assert_unavailable(&mut channel, &task, false);
    check_dispatch(log, &pin, 0);
    log.check("scheduling_enabled", 0);
    let calls = if case == "admission-states" {
        assert_eq!(
            channel.enable().unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
        assert_unavailable(&mut channel, &task, false);
        0
    } else {
        channel.enable().unwrap();
        if held {
            pending(case, log, pin, session, channel);
            return;
        }
        if case == "invalid-count" {
            for count in [256, u32::MAX] {
                task.parameters.count = count;
                check_error(
                    channel.exec_track(&task).unwrap_err(),
                    ErrorKind::InvalidArgument,
                    "invalid Scheduling TrackTask",
                );
                check_dispatch(log, &pin, 0);
            }
            // A subsequent valid submission proves validation didn't consume admission.
            task.parameters.count = 0;
            terminal("success", channel.exec_track(&task));
            verify_values(&pin, &task, 0);
            wait_for_return_cleanup();
            1
        } else {
            if case == "reentry" {
                arm_reentry(
                    &pin,
                    c"mock_scheduling_track_reentry",
                    channel.channel_view().unwrap(),
                );
            }
            let count = if case == "success" { 4 } else { 1 };
            for index in 0..count {
                let task = fixture(index);
                terminal(case, channel.exec_track(&task));
                verify_values(&pin, &task, index);
                check_dispatch(log, &pin, index as u32 + 1);
                wait_for_return_cleanup();
            }
            if case == "reentry" {
                finish_reentry();
            }
            count as u32
        }
    };
    channel.close().unwrap();
    assert_unavailable(&mut channel, &task, true);
    session.close().unwrap();
    check_dispatch(log, &pin, calls);
    drop(pin);
    log.check("scheduling_enabled", 1);
    log.check_cleanup_order(true);
}

scenarios! {
    refuses_attached_failed_and_closed => "track-admission-states",
    provider_receives_every_stored_entry => "track-success",
    rejects_out_of_capacity_counts_before_dispatch => "track-invalid-count",
    completed_fail => "track-fail",
    completed_not_supported => "track-not-supported",
    completed_not_implemented => "track-not-implemented",
    rejected_unsupported => "track-unsupported",
    rejected_invalid_state => "track-invalid-state",
    exec_exception => "track-exec-throw",
    future_exception => "track-future-throw",
    invalid_future_before_publication => "track-invalid-future",
    null_result => "track-null",
    malformed_result => "track-malformed",
    unknown_return => "track-invalid-return",
    reentrant_same_channel_capabilities => "track-reentry",
    survives_channel_first_close => "track-channel-first",
    survives_session_first_close => "track-session-first",
    observer_close_does_not_cancel => "track-observer-close",
    observer_drop_does_not_cancel => "track-observer-drop",
    post_send_allocation_failure_is_not_retried => "track-post-allocation",
    post_send_worker_launch_failure_is_not_retried => "track-post-worker-launch",
    deferred_detach_failure_retains_native_graph => "track-detach-fail",
}
