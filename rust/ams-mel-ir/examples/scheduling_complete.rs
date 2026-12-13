//! Exercises all 19 Scheduling consumer operations with inert compiled-mock inputs.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    BufferFlag, ChannelType, CommandReturn, CommsTestReport, CommsTestRequest, CommsTestResult,
    CoordinateFrameReference, ErrorKind, ReturnResult, ScanParameters, SchedCreatedRep,
    SchedulingConfig, SchedulingPrioritizedTrackListCommand, SchedulingScanTask,
    SchedulingStareParameters, SchedulingStareTask, SchedulingTaskInfo, SchedulingTrackParameters,
    SchedulingTrackTarget, SchedulingTrackTask, Session, TaskCompletionStatus, TaskEventType,
    TaskKind, TaskListAction, TrackListResponse, TrackListResult, SCHEDULING_TRACK_TARGET_CAPACITY,
};
use std::{
    error::Error,
    path::{Path, PathBuf},
};

fn main() -> Result<(), Box<dyn Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../native/build-tests/test-providers")
        });
    run(&mock_dir.join("libmock_ir_provider.so"))?;
    // Process-wide fence: run only after all provider-backed owners close.
    ams_mel_ir::shutdown(5_000)?;
    println!("All nineteen Scheduling consumer operations exercised against the compiled mock");
    Ok(())
}

#[test]
fn compiled_mock_complete() {
    main().unwrap();
}

fn check_created(schedule: &SchedCreatedRep, step: u32) {
    assert_eq!(schedule.command_id, step);
    assert_eq!(schedule.activity_count, 7); // Not a substitute for the vector length.
    assert_eq!(schedule.activities.len(), 1);
    let activity = &schedule.activities[0];
    assert_eq!(activity.activity_id, u32::MAX);
    assert_eq!(activity.track_id, i32::MIN);
    assert_eq!(activity.task_id, TaskKind::NoTask);
    assert_eq!(activity.duration_ns, i64::MIN);
}

fn run(mock: &Path) -> Result<(), Box<dyn Error>> {
    const WAIT_MS: u32 = 5_000;
    let session = Session::open(mock, "registration020-scheduling-complete", "")?;
    let advertised = session
        .capabilities()?
        .into_iter()
        .find(|caps| caps.channel_types.contains(&ChannelType::Scheduling))
        .ok_or("mock does not advertise Scheduling")?;
    let config = SchedulingConfig::new(
        advertised.channel_id,
        advertised.platform_id,
        advertised.sensor_location,
    );
    let mut scheduling = session.open_scheduling_channel(&config)?;
    let mut view = scheduling.channel_view()?;
    let typed_caps = scheduling.capabilities()?;
    let common_caps = view.capabilities()?;
    assert_eq!(typed_caps, common_caps);
    assert_eq!(
        typed_caps.channel_types,
        [ChannelType::Scheduling, ChannelType::Reserved1]
    );
    assert_eq!(typed_caps.task_schedule_depth, 23);

    let mut buffer = session.open_host_buffer(16, -20)?;
    let bytes = [0xa5; 16];
    buffer.write_storage(0, &bytes)?;
    buffer.set_flags(&[BufferFlag::Host])?;
    let descriptor = buffer.info()?;
    view.register_buffer(&mut buffer)?;

    let mut ack = scheduling.open_execute_task_ack(1)?;
    let mut executing = scheduling.open_task_executing(2)?;
    let mut created = scheduling.open_schedule_created(2)?;
    let mut update = scheduling.open_update_track_list(2)?;
    let mut events = scheduling.open_task_events(2)?;
    let mut performance = scheduling.open_scan_performance(2)?;
    let mut comms = view.open_comms_metadata(2)?;

    // The stream types intentionally differ. These local helpers check the
    // same contract without erasing the typed public reports or their owners.
    macro_rules! counts {
        ($received:expr, $ack_drops:expr) => {{
            macro_rules! check {
                ($stream:ident, $drops:expr) => {{
                    let counters = $stream.counters()?;
                    assert_eq!(counters.events_received, $received, stringify!($stream));
                    assert_eq!(
                        counters.events_dropped_queue_full, $drops,
                        stringify!($stream)
                    );
                    assert_eq!(counters.malformed_or_unsupported, 0, stringify!($stream));
                }};
            }
            check!(ack, $ack_drops);
            check!(executing, 0);
            check!(created, 0);
            check!(update, 0);
            check!(events, 0);
            check!(performance, 0);
            check!(comms, 0);
        }};
    }
    macro_rules! receive_errors {
        ($kind:expr; $($stream:ident),+ $(,)?) => {
            $(assert_eq!(
                $stream.receive(0).unwrap_err().kind(), &$kind, stringify!($stream)
            );)+
        };
    }
    counts!(0, 0);
    receive_errors!(ErrorKind::Timeout; ack, executing, created, update, events, performance, comms);

    scheduling.enable()?;
    counts!(1, 0);
    let info = SchedulingTaskInfo {
        system_time_ns: 0,
        request_id: 11,
        action: TaskListAction::Normal,
        precedence_within_priority: 0,
        priority: 0,
    };
    let comms_ids = CommsTestRequest {
        channel_id: 0xf000_0002,
        command_id: 0x8000_0001,
        request_id: 0xe000_0003,
    };
    let mut keepalive = view.send_keepalive()?;
    let mut echo = view.submit_comms_test(comms_ids)?;
    let mut abort = scheduling.exec_abort(&info)?;
    let mut stare = scheduling.exec_stare(&SchedulingStareTask {
        command_id: 12,
        parameters: SchedulingStareParameters {
            center_azimuth_rad: 0.0,
            center_elevation_rad: 0.0,
            elevation_frame: CoordinateFrameReference::Inertial,
            azimuth_frame: CoordinateFrameReference::Inertial,
            duration_ns: 0,
        },
        task_info: info,
    })?;
    let mut scan = scheduling.exec_scan(&SchedulingScanTask {
        command_id: 13,
        parameters: ScanParameters::default(),
        task_info: info,
    })?;
    let mut track = scheduling.exec_track(&SchedulingTrackTask {
        command_id: 14,
        parameters: SchedulingTrackParameters {
            duration_ns: 0,
            count: 0,
            targets: [SchedulingTrackTarget::default(); SCHEDULING_TRACK_TARGET_CAPACITY],
        },
        task_info: info,
    })?;
    let mut prioritized =
        scheduling.send_prioritized_tracks(&SchedulingPrioritizedTrackListCommand {
            schedule_time_ns: 0,
            time_to_live_ns: 0,
            command_id: 15,
            track_count: 0,
            tracks: Vec::new(),
        })?;

    // Each result comes from its own future, never from the callback queues.
    macro_rules! complete {
        ($request:ident, $expected:expr) => {{
            let result = $request.wait(WAIT_MS)?;
            assert_eq!(result, $expected, stringify!($request));
            assert_eq!($request.wait(0)?, result, stringify!($request));
            $request.close()?;
        }};
    }
    let success = ReturnResult::Completed {
        value: CommandReturn::Success,
    };
    complete!(keepalive, success);
    complete!(
        echo,
        CommsTestResult::Completed {
            report: CommsTestReport {
                command_id: comms_ids.command_id,
                request_id: comms_ids.request_id,
            }
        }
    );
    complete!(abort, success);
    complete!(stare, success);
    complete!(scan, success);
    complete!(track, success);
    complete!(
        prioritized,
        TrackListResult::Completed {
            response: TrackListResponse::Accepted
        }
    );
    counts!(1, 0); // No report synthesized by any command or inherited request.

    macro_rules! read_reports {
        ($step:expr, $read_ack:expr) => {{
            let step: u32 = $step;
            if $read_ack {
                let report = ack.receive(0)?;
                assert_eq!((report.command_id, report.request_id), (step, 100 + step));
            }
            let report = executing.receive(0)?;
            assert_eq!(
                (report.command_id, report.activity_id, report.request_id),
                (step, 0x8000_0000, 0x7fff_ffff)
            );
            assert_eq!(
                (report.previous_activity_id, report.previous_request_id),
                (0xffff_fffe, 0x8000_0001)
            );
            assert_eq!(
                (
                    report.task,
                    report.previous_task,
                    report.previous_task_status
                ),
                (
                    TaskKind::IrstUpdate,
                    TaskKind::Reserved6,
                    TaskCompletionStatus::Skipped
                )
            );

            let schedule = created.receive(0)?;
            check_created(&schedule, step);
            let receipt = update.receive(0)?;
            assert_eq!(
                (receipt.command_id, receipt.response),
                (step, TrackListResponse::RejectedExpired)
            );
            let event = events.receive(0)?;
            assert_eq!(
                (
                    event.event_type,
                    event.scan_bar,
                    event.stop_number,
                    event.track_id,
                    event.system_time_ns
                ),
                (TaskEventType::Reserved11, step, 200 + step, 8, -17)
            );

            let scan = performance.receive(0)?;
            let index = (step - 1) as usize;
            assert_eq!(
                scan.commanded.scan_id,
                [17, 0x8000_0027, 103, 0xf000_0003][index]
            );
            assert_eq!(
                scan.achieved.scan_id,
                [0xf000_0003, 0x7fff_ffff, 8001, 123456789][index]
            );
            assert_eq!(
                comms.receive(0)?,
                CommsTestReport {
                    command_id: step,
                    request_id: 300 + step
                }
            );
            schedule
        }};
    }

    view.disable()?;
    counts!(2, 1);
    // Two reports were generated per stream. Only Ack dropped the incoming
    // second marker; the older Ack and both markers in every other queue survive.
    read_reports!(1, true);
    read_reports!(2, false);

    view.unregister_buffer(&mut buffer)?;
    assert_eq!(buffer.read_storage(0, bytes.len())?, bytes);
    assert_eq!(buffer.info()?, descriptor);
    assert_eq!(buffer.flags()?, [BufferFlag::Host]);

    scheduling.enable()?;
    counts!(3, 1);
    read_reports!(3, true);
    buffer.close()?;
    view.disable()?;
    counts!(4, 1);
    scheduling.close()?;
    session.close()?;
    // A provider may still invoke a stopped callback during teardown. The
    // lifecycle counts above are checked before Close; no extra report may queue.
    let saved = read_reports!(4, true);
    receive_errors!(ErrorKind::StreamStopped; ack, executing, created, update, events, performance, comms);

    comms.close()?;
    performance.close()?;
    events.close()?;
    update.close()?;
    created.close()?;
    executing.close()?;
    ack.close()?;
    view.close()?;
    check_created(&saved, 4);
    assert_eq!(typed_caps.task_schedule_depth, 23);
    assert_eq!(common_caps, typed_caps);
    Ok(())
}
