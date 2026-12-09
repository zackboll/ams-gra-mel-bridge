//! Safe Scheduling reception against the compiled mock. Hooks only inject
//! deliveries and observe native lifecycle barriers; they never access Rust owners.
use super::*;
use ams_mel_sys::AmsMelIrTaskExecutingRepV1 as Raw;
use std::ffi::c_uint;

const REP: &str = "scheduling_task_executing_registration_attempted";
const ACK: &str = "scheduling_execute_task_ack_registration_attempted";

unsafe extern "C" {
    fn ams_mel_test_scheduling_task_executing_probe(operation: c_uint, value: usize) -> i32;
    fn ams_mel_test_scheduling_execute_task_ack_probe(operation: c_uint, value: usize) -> i32;
}

fn probe(operation: c_uint, value: usize) -> i32 {
    // SAFETY: test-only deterministic probe, no user memory passed.
    unsafe { ams_mel_test_scheduling_task_executing_probe(operation, value) }
}

fn ack_probe(operation: c_uint) {
    // SAFETY: test-only deterministic probe, no user memory passed.
    assert_eq!(
        unsafe { ams_mel_test_scheduling_execute_task_ack_probe(operation, 0) },
        1
    );
}

impl Pin {
    fn report(&self, value: Option<&Raw>) -> bool {
        // SAFETY: exact `mock_scheduling_rep_deliver_fn` from
        // scheduling_rep_mock.h, including the canonical repr(C) sys record.
        // The pinned mock copies the record synchronously; mode 1 sends null.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_rep_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(*const Raw, c_uint) -> i32 =
                std::mem::transmute(symbol);
            deliver(
                value.map_or(std::ptr::null(), std::ptr::from_ref),
                c_uint::from(value.is_none()),
            ) == 1
        }
    }

    fn ack(&self, id: u32, mode: c_uint) -> bool {
        // SAFETY: exact ack hook signature and a live provider pin.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_ack_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(u32, u32, c_uint) -> i32 =
                std::mem::transmute(symbol);
            deliver(id, !id, mode) == 1
        }
    }

    fn registrations(&self, reports: u32, acks: u32) {
        assert_eq!(self.count(c"mock_scheduling_rep_registrations"), reports);
        assert_eq!(self.count(c"mock_scheduling_ack_registrations"), acks);
    }
}

fn open(fixture: &str) -> (Session, SchedulingChannel, Pin) {
    let session = Session::open(provider(), fixture, "").unwrap();
    let channel = session.open_scheduling_channel(&config()).unwrap();
    let pin = Pin::loaded();
    pin.registrations(0, 0);
    (session, channel, pin)
}

fn finish(log: &Log, pin: Pin, acks: u32, retained: bool, commands: &[&str]) {
    pin.registrations(1, acks);
    drop(pin);
    log.check("library_unloaded", usize::from(!retained));
    log.check(REP, 1);
    log.check(ACK, acks as usize);
    for line in log
        .text()
        .lines()
        .filter(|line| line.starts_with("scheduling_"))
    {
        assert!(
            [REP, ACK].contains(&line)
                || commands.contains(&line)
                || !["_exec", "_sent", "_registered", "_registration_attempted"]
                    .iter()
                    .any(|end| line.ends_with(end)),
            "unexpected provider operation: {line}"
        );
    }
}

const ZERO: Raw = Raw {
    command_id: 0,
    activity_id: 0,
    request_id: 0,
    task: 0,
    estimated_duration_ns: 0,
    track_id: 0,
    previous_activity_id: 0,
    previous_request_id: 0,
    previous_task: 0,
    previous_task_status: 0,
};

fn report_counts(stream: &mut TaskExecutingStream, received: u64, dropped: u64, malformed: u64) {
    assert_eq!(
        stream.counters().unwrap(),
        TaskExecutingCounters {
            events_received: received,
            events_dropped_queue_full: dropped,
            malformed_or_unsupported: malformed,
        }
    );
}

fn ack_counts(stream: &mut ExecuteTaskAckStream, received: u64, dropped: u64, malformed: u64) {
    assert_eq!(
        stream.counters().unwrap(),
        ExecuteTaskAckCounters {
            events_received: received,
            events_dropped_queue_full: dropped,
            malformed_or_unsupported: malformed,
        }
    );
}

fn report_error(stream: &mut TaskExecutingStream, kind: ErrorKind) {
    assert_eq!(stream.receive(0).unwrap_err().kind(), &kind);
}

fn one_shot(channel: &mut SchedulingChannel) {
    let err = channel.open_task_executing(1).unwrap_err();
    assert_eq!(err.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(err.registration(), None);
}

fn registration(fixture: &str, kind: ErrorKind, ret: Option<CommandReturn>, log: &Log) {
    let (session, mut channel, pin) = open(fixture);
    let err = channel.open_task_executing(3).unwrap_err();
    assert_eq!(err.error().kind(), &kind);
    assert_eq!(err.registration(), ret);
    assert!(err
        .error()
        .diagnostic()
        .unwrap()
        .contains("TaskExecutingRep"));
    one_shot(&mut channel);
    channel.close().unwrap();
    let err = channel.open_task_executing(3).unwrap_err();
    assert_eq!(err.error().kind(), &ErrorKind::ProviderFailed);
    assert_eq!(err.registration(), None);
    log.check("scheduling_enabled", 0);
    session.close().unwrap();
    finish(log, pin, 0, false, &[]);
}

fn fidelity(log: &Log) {
    use TaskCompletionStatus as C;
    use TaskKind as T;
    let (session, mut channel, pin) = open("sched-rep-basic");
    let err = channel.open_task_executing(0).unwrap_err();
    assert_eq!(err.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(err.registration(), None);
    pin.registrations(0, 0);
    channel.enable().unwrap();
    let mut stream = channel.open_task_executing(18).unwrap();
    assert!(stream.is_open());
    let tasks = [
        T::NoTask,
        T::AbortTask,
        T::IrstCamCal,
        T::CamCal,
        T::IrstBoresight,
        T::Idle,
        T::IrstScan,
        T::IrstPosition,
        T::IrstStt,
        T::IrstMtt,
        T::IrstUpdate,
        T::Reserved1,
        T::Reserved2,
        T::Reserved3,
        T::Reserved4,
        T::Reserved5,
        T::Reserved6,
    ];
    let statuses = [C::NoTask, C::Complete, C::Timeout, C::Abort, C::Skipped];
    let mut expected = Vec::new();
    for (i, &task) in tasks.iter().enumerate() {
        let n = i as u32;
        let value = TaskExecutingRep {
            command_id: u32::MAX - n,
            activity_id: n,
            request_id: 0x8000_0000 + n,
            task,
            estimated_duration_ns: [0, -17, i64::MAX, i64::MIN][i % 4],
            track_id: [i32::MIN, i32::MAX, -23, 0][i % 4],
            previous_activity_id: 0x8100_0000 + n,
            previous_request_id: 0xf000_0020 - n,
            previous_task: tasks[16 - i],
            previous_task_status: statuses[i % 5],
        };
        let raw = Raw {
            command_id: value.command_id,
            activity_id: value.activity_id,
            request_id: value.request_id,
            task: value.task as u32,
            estimated_duration_ns: value.estimated_duration_ns,
            track_id: value.track_id,
            previous_activity_id: value.previous_activity_id,
            previous_request_id: value.previous_request_id,
            previous_task: value.previous_task as u32,
            previous_task_status: value.previous_task_status as u32,
        };
        assert!(pin.report(Some(&raw)));
        expected.push(value);
        if i == 6 {
            // repeated values must not be deduplicated
            assert!(pin.report(Some(&raw)));
            expected.push(value);
        }
    }
    let received: Vec<_> = (0..expected.len())
        .map(|_| stream.receive(0).unwrap())
        .collect();
    assert_eq!(stream.receive(5).unwrap_err().kind(), &ErrorKind::Timeout);
    report_counts(&mut stream, 18, 0, 0);
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    report_error(&mut stream, ErrorKind::ProviderFailed);
    assert_eq!(
        stream.counters().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    one_shot(&mut channel);
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 0, false, &[]);
    assert_eq!(received, expected, "reports survive actual provider unload");
}

fn ack_refusal_does_not_consume_report(log: &Log) {
    let (session, mut channel, pin) = open("sched-rep-sync");
    let err = channel.open_execute_task_ack(4).unwrap_err();
    assert_eq!(err.registration(), Some(CommandReturn::NotSupported));
    pin.registrations(0, 1);
    let mut reports = channel.open_task_executing(4).unwrap();
    report_counts(&mut reports, 4, 0, 0);
    assert_eq!(reports.receive(0).unwrap().command_id, 0);
    assert_eq!(
        channel.open_execute_task_ack(4).unwrap_err().error().kind(),
        &ErrorKind::InvalidArgument
    );
    drop(reports);
    one_shot(&mut channel);
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false, &[]);
}

fn both_order(report_first: bool, log: &Log) {
    let (session, mut channel, pin) = open("sched-both-basic");
    let (mut reports, mut acks) = if report_first {
        let reports = channel.open_task_executing(1).unwrap();
        pin.registrations(1, 0);
        (reports, channel.open_execute_task_ack(2).unwrap())
    } else {
        let acks = channel.open_execute_task_ack(2).unwrap();
        pin.registrations(0, 1);
        (channel.open_task_executing(1).unwrap(), acks)
    };
    one_shot(&mut channel);
    assert_eq!(
        channel.open_execute_task_ack(2).unwrap_err().error().kind(),
        &ErrorKind::InvalidArgument
    );
    log.check("scheduling_enabled", 0);
    assert!(pin.report(Some(&Raw {
        command_id: 11,
        ..ZERO
    })));
    let copies = probe(4, 0);
    assert_eq!(probe(5, 1), 1);
    assert!(pin.report(None));
    for invalid in [
        Raw { task: 17, ..ZERO },
        Raw {
            previous_task: u32::MAX,
            ..ZERO
        },
        Raw {
            previous_task_status: 5,
            ..ZERO
        },
    ] {
        assert!(pin.report(Some(&invalid)));
    }
    assert!(pin.report(Some(&ZERO))); // full, does not allocate
    assert_eq!(probe(4, 0), copies);
    assert_eq!(probe(6, 0), 1);
    ack_counts(&mut acks, 0, 0, 0);
    assert_eq!(reports.receive(0).unwrap().command_id, 11);
    assert!(pin.report(Some(&ZERO))); // consumes allocation failure
    report_error(&mut reports, ErrorKind::Timeout);
    assert_eq!(probe(6, 0), 0);
    assert!(pin.report(Some(&Raw {
        command_id: 12,
        ..ZERO
    })));
    for n in 21..=23 {
        assert!(pin.ack(n, 0));
    }
    assert!(pin.ack(0, 1));
    report_counts(&mut reports, 8, 1, 5);
    ack_counts(&mut acks, 4, 1, 1);
    for n in 21..=22 {
        assert_eq!(
            acks.receive(0).unwrap(),
            ExecuteTaskAck {
                command_id: n,
                request_id: !n
            }
        );
    }
    assert_eq!(reports.receive(0).unwrap().command_id, 12);
    if report_first {
        reports.close().unwrap();
        let copies = probe(4, 0);
        assert!(pin.report(Some(&ZERO))); // no upstream unregister
        assert_eq!(probe(4, 0), copies);
        assert!(pin.ack(24, 0));
        assert_eq!(acks.receive(0).unwrap().command_id, 24);
    } else {
        drop(acks);
        assert!(pin.ack(24, 0));
        assert!(pin.report(Some(&Raw {
            command_id: 13,
            ..ZERO
        })));
        assert_eq!(reports.receive(0).unwrap().command_id, 13);
        reports.close().unwrap();
    }
    one_shot(&mut channel);
    assert_eq!(
        channel.open_execute_task_ack(2).unwrap_err().error().kind(),
        &ErrorKind::InvalidArgument
    );
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false, &[]);
}

fn both_late(log: &Log) {
    let (session, mut channel, pin) = open("sched-both-late");
    let mut reports = channel.open_task_executing(4).unwrap();
    let mut acks = channel.open_execute_task_ack(4).unwrap();
    report_counts(&mut reports, 4, 0, 0);
    ack_counts(&mut acks, 4, 0, 0);
    log.check("scheduling_enabled", 0);
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false, &[]);
    // The destructor called both callbacks after logical stop. The fourth
    // queued item was retained in each FIFO, and the late fifth was not queued.
    report_counts(&mut reports, 5, 0, 0);
    ack_counts(&mut acks, 5, 0, 0);
    let expected = [
        (0, 0, TaskKind::NoTask, TaskCompletionStatus::NoTask),
        (
            u32::MAX,
            i64::MAX,
            TaskKind::Reserved6,
            TaskCompletionStatus::Skipped,
        ),
        (
            0x8000_0001,
            i64::MIN,
            TaskKind::Reserved1,
            TaskCompletionStatus::Complete,
        ),
        (7, -1, TaskKind::IrstCamCal, TaskCompletionStatus::Abort),
    ];
    for (id, duration, previous, status) in expected {
        let r = reports.receive(0).unwrap();
        assert_eq!(
            (
                r.command_id,
                r.estimated_duration_ns,
                r.previous_task,
                r.previous_task_status
            ),
            (id, duration, previous, status)
        );
    }
    report_error(&mut reports, ErrorKind::StreamStopped);
    drop(reports);
    for (command_id, request_id) in [
        (0, 0),
        (u32::MAX, u32::MAX),
        (0x8000_0000, 0x8000_0001),
        (7, 0xffff_fff0),
    ] {
        assert_eq!(
            acks.receive(0).unwrap(),
            ExecuteTaskAck {
                command_id,
                request_id
            }
        );
    }
    assert_eq!(
        acks.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    acks.close().unwrap();
}

fn both_failed_detach(log: &Log) {
    let (session, mut channel, pin) = open("sched-both-detach-fail");
    let mut acks = channel.open_execute_task_ack(2).unwrap();
    let mut reports = channel.open_task_executing(2).unwrap();
    assert!(pin.ack(77, 0));
    assert!(pin.report(Some(&Raw {
        command_id: 88,
        ..ZERO
    })));
    assert_eq!(
        channel.close().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert!(
        channel.is_open(),
        "native retained-detach retry remains available"
    );
    log.check("channel_detach_failed", 1);
    log.check("control_destroyed", 0);
    one_shot(&mut channel); // retained native owner is ineligible
    assert_eq!(acks.receive(0).unwrap().command_id, 77);
    assert_eq!(reports.receive(0).unwrap().command_id, 88);
    assert!(pin.ack(99, 0));
    assert!(pin.report(Some(&ZERO)));
    assert_eq!(
        acks.receive(0).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    report_error(&mut reports, ErrorKind::ProviderFailed);
    ack_counts(&mut acks, 2, 0, 0);
    report_counts(&mut reports, 2, 0, 0);
    session.close().unwrap();
    log.check("scheduling_channel_destroyed", 0);
    channel.close().unwrap();
    drop((acks, reports));
    finish(log, pin, 1, false, &[]);
    log.check_cleanup_order(false);
}

fn both_pending(detach_failure: bool, log: &Log) {
    let fixture = if detach_failure {
        "sched-both-detach-fail"
    } else {
        "sched-both-basic"
    };
    let (session, mut channel, pin) = open(fixture);
    channel.enable().unwrap();
    let mut reports = channel.open_task_executing(2).unwrap();
    let mut acks = channel.open_execute_task_ack(2).unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut request = view.send_keepalive().unwrap();
    assert!(pin.report(Some(&ZERO)));
    assert!(pin.ack(51, 0));
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("scheduling_disabled", 0);
    assert_eq!(reports.receive(0).unwrap().command_id, 0);
    assert_eq!(acks.receive(0).unwrap().command_id, 51);
    // No test pin remains when verifying native retention.
    drop(pin);
    log.check("library_unloaded", 0);
    let pin = Pin::loaded();
    assert!(pin.report(Some(&ZERO)));
    assert!(pin.ack(52, 0));
    report_error(&mut reports, ErrorKind::StreamStopped);
    assert_eq!(
        acks.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(1);
    let outcome = request.wait(15_000);
    request.close().unwrap();
    wait_for_return_cleanup();
    let status = if detach_failure {
        assert_eq!(outcome.unwrap_err().kind(), &ErrorKind::ProviderFailed);
        log.check("channel_detach_failed", 1);
        log.check("control_destroyed", 0);
        ErrorKind::ProviderFailed
    } else {
        assert_eq!(
            outcome.unwrap(),
            ReturnResult::Completed {
                value: CommandReturn::Success
            }
        );
        log.check("scheduling_channel_destroyed", 1);
        ErrorKind::StreamStopped
    };
    report_error(&mut reports, status.clone());
    assert_eq!(acks.receive(0).unwrap_err().kind(), &status);
    report_counts(&mut reports, 2, 0, 0);
    ack_counts(&mut acks, 2, 0, 0);
    drop((reports, acks));
    finish(log, pin, 1, detach_failure, &[]);
}

fn in_flight(log: &Log) {
    assert_eq!(probe(0, 0), 1);
    ack_probe(0);
    let (session, mut channel, pin) = open("sched-both-in-flight");
    let mut reports = channel.open_task_executing(2).unwrap();
    let mut acks = channel.open_execute_task_ack(2).unwrap();
    assert_eq!(probe(1, 0), 1);
    ack_probe(1);
    session.close().unwrap();
    let path = env::var_os("AMS_MEL_TEST_LIFETIME_LOG").unwrap();
    let releaser = std::thread::spawn(move || {
        // Native channel destruction leaves both callbacks in flight. Control
        // is not destroyed at either drain barrier. No Rust owner crosses threads.
        ack_probe(3);
        let ack_wait = fs::read_to_string(&path).unwrap();
        ack_probe(2);
        let report_waiting = probe(3, 0);
        let report_wait = fs::read_to_string(&path).unwrap();
        assert_eq!(probe(2, 0), 1);
        assert_eq!(report_waiting, 1);
        for text in [ack_wait, report_wait] {
            assert!(
                text.lines()
                    .any(|line| line == "scheduling_channel_destroyed"),
                "{text}"
            );
            assert!(
                !text.lines().any(|line| line == "control_destroyed"),
                "{text}"
            );
        }
    });
    channel.close().unwrap();
    releaser.join().unwrap();
    report_error(&mut reports, ErrorKind::StreamStopped);
    assert_eq!(
        acks.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    report_counts(&mut reports, 1, 0, 0);
    ack_counts(&mut acks, 1, 0, 0);
    log.check("control_destroyed", 1);
    drop((reports, acks));
    finish(log, pin, 1, false, &[]);
    let text = log.text();
    let unload = text.find("library_unloaded").unwrap();
    for event in [
        "ack_in_flight_callback_returned",
        "rep_in_flight_callback_returned",
    ] {
        assert!(text.find(event).unwrap() < unload, "{text}");
    }
}

fn independent_requests(log: &Log) {
    // This existing scenario offers both callbacks and holds BOTH task
    // command families at explicit completion barriers on the same channel.
    let (session, mut channel, pin) = open("registration020-scheduling-metadata");
    channel.enable().unwrap();
    let mut reports = channel.open_task_executing(8).unwrap();
    for _ in 0..4 {
        reports.receive(0).unwrap();
    }
    let task = SchedulingTaskInfo {
        system_time_ns: 0,
        request_id: 0xa000_0001,
        action: TaskListAction::Normal,
        precedence_within_priority: 0,
        priority: 0,
    };
    let command = SchedulingPrioritizedTrackListCommand {
        command_id: 0xc000_0002,
        ..Default::default()
    };
    let mut abort = channel.exec_abort(&task).unwrap();
    let mut track_list = channel.send_prioritized_tracks(&command).unwrap();
    let raw = Raw {
        request_id: task.request_id,
        command_id: command.command_id,
        ..ZERO
    };
    assert!(pin.report(Some(&raw)));
    let owned = reports.receive(0).unwrap();
    assert_eq!(
        (owned.request_id, owned.command_id),
        (task.request_id, command.command_id)
    );
    assert_eq!(abort.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(track_list.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(15);
    assert_eq!(
        abort.wait(15_000).unwrap(),
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    assert_eq!(track_list.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    report_error(&mut reports, ErrorKind::Timeout);
    abort.close().unwrap();
    wait_for_return_cleanup();
    reports.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    drop(pin);
    log.check("control_destroyed", 0);
    log.check("library_unloaded", 0);
    let pin = Pin::loaded();
    assert_eq!(track_list.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(19);
    assert_eq!(
        track_list.wait(15_000).unwrap(),
        TrackListResult::Completed {
            response: TrackListResponse::Accepted
        }
    );
    track_list.close().unwrap();
    let mut observed = 0;
    // SAFETY: exact TrackList final-owner completion probe and writable output.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(12, 0, 0, &mut observed) },
        1
    );
    finish(
        log,
        pin,
        0,
        false,
        &[
            "scheduling_abort_task_exec",
            "scheduling_prioritized_track_list_sent",
        ],
    );
    log.check("scheduling_abort_task_exec", 1);
    log.check("scheduling_prioritized_track_list_sent", 1);
}

pub(super) fn run(scenario: &str, log: &Log) {
    match scenario {
        "rep-fidelity" => fidelity(log),
        "rep-after-ack-refused" => ack_refusal_does_not_consume_report(log),
        "rep-report-first" => both_order(true, log),
        "rep-ack-first" => both_order(false, log),
        "rep-both-late" => both_late(log),
        "rep-both-detach-fail" => both_failed_detach(log),
        "rep-both-pending" => both_pending(false, log),
        "rep-both-deferred-detach-fail" => both_pending(true, log),
        "rep-both-in-flight" => in_flight(log),
        "rep-independent-requests" => independent_requests(log),
        "rep-refusal" => registration(
            "sched-rep-register-fail",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::Fail),
            log,
        ),
        "rep-not-supported" => registration(
            "sched-rep-register-not-supported",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotSupported),
            log,
        ),
        "rep-not-implemented" => registration(
            "sched-rep-register-not-implemented",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotImplemented),
            log,
        ),
        "rep-exception" => registration(
            "sched-rep-register-throw",
            ErrorKind::ProviderException,
            None,
            log,
        ),
        "rep-unknown" => registration(
            "sched-rep-register-unknown",
            ErrorKind::ProviderFailed,
            None,
            log,
        ),
        _ => panic!("unexpected scenario: {scenario}"),
    }
}

scenarios! {
    rep_all_fields_fifo_and_owned_after_unload => "rep-fidelity",
    rep_registers_after_ack_refusal => "rep-after-ack-refused",
    rep_registered_before_ack => "rep-report-first",
    rep_registered_after_ack => "rep-ack-first",
    rep_both_sync_drained_after_late_callbacks => "rep-both-late",
    rep_both_retained_detach_retry => "rep-both-detach-fail",
    rep_both_pending_keepalive => "rep-both-pending",
    rep_both_pending_failed_detach => "rep-both-deferred-detach-fail",
    rep_both_in_flight => "rep-both-in-flight",
    rep_independent_of_return_and_track_list => "rep-independent-requests",
    rep_registration_refused => "rep-refusal",
    rep_registration_not_supported => "rep-not-supported",
    rep_registration_not_implemented => "rep-not-implemented",
    rep_registration_exception => "rep-exception",
    rep_registration_unknown => "rep-unknown",
}
