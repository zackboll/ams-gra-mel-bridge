use super::*;

const REGISTRATION: &str = "common_comms_registration";
const SYNC: CommsTestReport = report(0xabcd_ef01, 0xfedc_ba98);
const DIRECT: CommsTestRequest = CommsTestRequest {
    command_id: u32::MAX,
    channel_id: IDS.channel_id,
    request_id: 0,
};

const fn report(command_id: u32, request_id: u32) -> CommsTestReport {
    CommsTestReport {
        command_id,
        request_id,
    }
}

fn open(fixture: &str) -> (Session, SchedulingChannel, ChannelView) {
    let session = Session::open(provider(), fixture, "").unwrap();
    let owner: ams_mel_ir::SchedulingChannel = session.open_scheduling_channel(&config()).unwrap();
    let view = owner.channel_view().unwrap();
    (session, owner, view)
}

fn check_open_error(
    result: Result<CommsMetadataStream, CommsMetadataOpenError>,
    kind: ErrorKind,
    returned: Option<CommandReturn>,
) {
    let error: ams_mel_ir::CommsMetadataOpenError = result.unwrap_err();
    assert_eq!(error.error().kind(), &kind, "{error}");
    let registration: Option<ams_mel_ir::CommandReturn> = error.registration();
    assert_eq!(registration, returned);
}

fn check_counters(stream: &mut CommsMetadataStream, received: u64, dropped: u64, malformed: u64) {
    let counters: ams_mel_ir::CommsMetadataCounters = stream.counters().unwrap();
    assert_eq!(
        counters,
        CommsMetadataCounters {
            events_received: received,
            events_dropped_queue_full: dropped,
            malformed_or_unsupported: malformed,
        }
    );
}

fn await_comms_retirement(expected: u64) {
    let mut retired = 0;
    // SAFETY: existing test-only notification for the Comms request family;
    // mode 0 waits for all owner retirements with a bounded native wait.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(2, 0, 0, &mut retired) },
        1
    );
    assert_eq!(retired, expected);
}

fn wait_report(request: &mut CommsRequest, timeout_ms: u32, expected: CommsTestReport) {
    assert_eq!(
        request.wait(timeout_ms).unwrap(),
        CommsTestResult::Completed { report: expected }
    );
}

fn registration(log: &Log) {
    let (session, mut owner, mut view) = open("common-meta-register-reentry");
    let mut second = owner.channel_view().unwrap();
    check_open_error(
        view.open_comms_metadata(0),
        ErrorKind::InvalidArgument,
        None,
    );
    check_open_error(
        view.open_comms_metadata(usize::MAX),
        ErrorKind::InternalError,
        None,
    );
    log.check(REGISTRATION, 0);

    let pin = Pin::loaded();
    arm_reentry(&pin, c"mock_comms_reentry", owner.channel_view().unwrap());
    let mut stream: ams_mel_ir::CommsMetadataStream = view.open_comms_metadata(2).unwrap();
    assert!(stream.is_open());
    finish_reentry();
    log.check("common_comms_registration_callback_returned", 1);
    check_open_error(view.open_comms_metadata(2), ErrorKind::ProviderFailed, None);
    check_open_error(
        second.open_comms_metadata(2),
        ErrorKind::ProviderFailed,
        None,
    );
    log.check(REGISTRATION, 1);
    log.check("comms_sent", 0);
    view.close().unwrap();
    check_open_error(view.open_comms_metadata(2), ErrorKind::ProviderFailed, None);
    check_counters(&mut stream, 1, 0, 0);
    drop(pin);
    owner.close().unwrap();
    session.close().unwrap();
    log.cleaned_up(false); // Neither the receiver nor the other weak view pins the mock.
    check_open_error(
        second.open_comms_metadata(2),
        ErrorKind::ProviderFailed,
        None,
    );
    log.check(REGISTRATION, 1);
    let owned: ams_mel_ir::CommsTestReport = stream.receive(0).unwrap();
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    second.close().unwrap();
    assert_eq!(owned, SYNC);
}

fn refusal(case: &str, log: &Log) {
    let (kind, returned) = match case {
        "refuse" => (ErrorKind::ProviderFailed, Some(CommandReturn::NotSupported)),
        "not-implemented" => (
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotImplemented),
        ),
        "bad-pointer" => (ErrorKind::ProviderFailed, Some(CommandReturn::BadPointer)),
        "fail" | "partial" => (ErrorKind::ProviderFailed, Some(CommandReturn::Fail)),
        "unknown" => (ErrorKind::ProviderFailed, None),
        "throw" => (ErrorKind::ProviderException, None),
        _ => unreachable!(),
    };
    let (session, mut owner, mut view) = open(&format!("common-meta-{case}"));
    check_open_error(view.open_comms_metadata(2), kind, returned);
    let mut second = owner.channel_view().unwrap();
    check_open_error(
        second.open_comms_metadata(2),
        ErrorKind::ProviderFailed,
        None,
    );
    assert!(second.capabilities().is_ok());
    owner.enable().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    log.check(REGISTRATION, 1);
    log.check(
        "common_comms_partial_callback_at_destruction",
        usize::from(matches!(case, "partial" | "throw")),
    );
    log.cleaned_up(true);
}

fn bounded_queue(log: &Log) {
    let (session, mut owner, mut view) = open("common-meta-saturation");
    owner.enable().unwrap();
    let mut stream = view.open_comms_metadata(3).unwrap();
    for timeout in [0, 2] {
        assert_eq!(
            stream.receive(timeout).unwrap_err().kind(),
            &ErrorKind::Timeout
        );
    }
    log.check("comms_sent", 0);
    let input = [
        report(u32::MAX, 0),
        report(0, 0x8000_0000),
        report(u32::MAX, 0),
        report(12, u32::MAX),
    ];
    for value in input {
        let mut request = view
            .submit_comms_test(CommsTestRequest {
                command_id: value.command_id,
                request_id: value.request_id,
                ..DIRECT
            })
            .unwrap();
        wait_report(&mut request, 5_000, value);
        request.close().unwrap();
    }
    // The fixture sends two nulls before each valid report, also when full.
    check_counters(&mut stream, 12, 1, 8);
    for value in &input[..3] {
        assert_eq!(&stream.receive(0).unwrap(), value);
    }
    assert_eq!(stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    await_comms_retirement(4);
    stream.close().unwrap();
    assert!(owner.is_open());
    log.check("scheduling_disabled", 0);
    log.check("channel_detached", 0);
    check_open_error(view.open_comms_metadata(3), ErrorKind::ProviderFailed, None);
    owner.close().unwrap();
    session.close().unwrap();
    log.check(REGISTRATION, 1);
    log.cleaned_up(true);
}

fn future_only(log: &Log) {
    let (session, mut owner, mut view) = open("common-meta-future-only");
    owner.enable().unwrap();
    let mut before = view.submit_comms_test(DIRECT).unwrap();
    wait_report(&mut before, 5_000, report(u32::MAX, 0));
    before.close().unwrap();
    log.check(REGISTRATION, 0);
    let mut stream = view.open_comms_metadata(2).unwrap();
    log.check("comms_sent", 1);
    let mut after = view.submit_comms_test(IDS).unwrap();
    wait_report(&mut after, 5_000, report(IDS.command_id, IDS.request_id));
    after.close().unwrap();
    check_counters(&mut stream, 0, 0, 0);
    assert_eq!(stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    await_comms_retirement(2);
    owner.close().unwrap();
    session.close().unwrap();
    stream.close().unwrap();
    log.cleaned_up(true);
}

fn independence(log: &Log) {
    let (session, mut owner, mut view) = open("common-meta-scheduling-pending");
    let mut stream = view.open_comms_metadata(2).unwrap();
    log.check("comms_sent", 0);
    owner.enable().unwrap();
    assert_eq!(stream.receive(0).unwrap(), report(u32::MAX, 0x8000_0000));
    let direct = report(u32::MAX, 0);
    let mut first = view.submit_comms_test(DIRECT).unwrap();
    assert_eq!(stream.receive(0).unwrap(), direct);
    view.disable().unwrap();
    assert_eq!(stream.receive(0).unwrap(), report(0, u32::MAX));
    assert_eq!(first.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    let pin = Pin::loaded();
    pin.release(2);
    wait_report(&mut first, 5_000, direct);
    assert_eq!(stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);

    // C2's mock sends a different report to the registered Scheduling destination.
    let mut c2 = session
        .open_control_channel(&ControlConfig::new(
            UciId::new([0; 16], "").unwrap(),
            UciId::new([0; 16], "").unwrap(),
            ComponentLocation::new(0., 0., 0., "", "").unwrap(),
        ))
        .unwrap();
    let mut routed = c2
        .channel_view()
        .unwrap()
        .submit_comms_test(CommsTestRequest {
            command_id: 0,
            channel_id: 3,
            request_id: 0x8000_0000,
        })
        .unwrap();
    wait_report(&mut first, 0, direct); // Already cached, despite a later callback.
    first.close().unwrap();
    assert_eq!(stream.receive(0).unwrap(), report(0, 0x8000_0000));
    check_counters(&mut stream, 4, 0, 0);
    stream.close().unwrap();
    assert_eq!(routed.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(2);
    wait_report(&mut routed, 5_000, report(0, 0x8000_0000));
    routed.close().unwrap();
    await_comms_retirement(2);
    drop(pin);
    c2.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    log.check(REGISTRATION, 1);
    log.check("comms_sent", 2);
    log.check("channel_detached", 2);
    log.check("scheduling_disabled", 1);
    log.finish(false);
}

fn deferred(failed: bool, log: &Log) {
    let fixture = if failed {
        "common-meta-scheduling-deferred-detach"
    } else {
        "common-meta-scheduling-pending"
    };
    let (session, mut owner, mut view) = open(fixture);
    let mut stream = view.open_comms_metadata(2).unwrap();
    let mut request = view.submit_comms_test(DIRECT).unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    let observer = if failed {
        Some(request)
    } else {
        // Abandoning the pending observer neither cancels the native claim nor
        // consumes the independently queued report.
        request.close().unwrap();
        None
    };
    owner.close().unwrap();
    session.close().unwrap();
    assert!(!owner.is_open());
    log.check("channel_detached", 0);
    log.check("library_unloaded", 0);
    let pin = Pin::loaded(); // Only the admitted request could have kept the graph alive.
    pin.release(2);
    if let Some(mut request) = observer {
        assert_eq!(
            request.wait(5_000).unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
        request.close().unwrap();
    }
    await_comms_retirement(1);
    drop(pin);
    if failed {
        log.check("channel_detach_failed", 1);
        log.check("scheduling_channel_destroyed", 0);
        log.finish(true);
    } else {
        log.cleaned_up(false);
    }
    assert_eq!(stream.receive(0).unwrap(), report(u32::MAX, 0));
    let terminal = if failed {
        ErrorKind::ProviderFailed
    } else {
        ErrorKind::StreamStopped
    };
    assert_eq!(stream.receive(0).unwrap_err().kind(), &terminal);
    stream.close().unwrap();
}

fn close_errors(sticky: bool, log: &Log) {
    let fixture = if sticky {
        "common-meta-scheduling-sticky-disable"
    } else {
        "common-meta-detach-fail"
    };
    let (session, mut owner, mut view) = open(fixture);
    let mut stream = view.open_comms_metadata(2).unwrap();
    owner.enable().unwrap();
    let mut request = view.submit_comms_test(DIRECT).unwrap();
    wait_report(&mut request, 5_000, report(u32::MAX, 0));
    request.close().unwrap();
    await_comms_retirement(1);
    if sticky {
        let error = view.disable().unwrap_err();
        assert_eq!(error.error.kind(), &ErrorKind::ProviderFailed);
        assert_eq!(error.provider_return, Some(2));
    }
    assert_eq!(
        owner.close().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(owner.is_open(), !sticky);
    if !sticky {
        log.check("channel_detach_failed", 1);
        log.check("scheduling_channel_destroyed", 0);
    }
    assert_eq!(stream.receive(0).unwrap(), report(u32::MAX, 0));
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    owner.close().unwrap(); // Only the retained synchronous detach can retry.
    session.close().unwrap();
    stream.close().unwrap();
    log.cleaned_up(true); // No Disable replay on either path.
}

fn seven(close_common: bool, log: &Log) {
    let fixture = if close_common {
        "common-meta-scheduling-seven-close-common"
    } else {
        "common-meta-scheduling-seven"
    };
    let (session, mut owner, mut view) = open(fixture);
    let mut ack = owner.open_execute_task_ack(2).unwrap();
    let mut executing = owner.open_task_executing(2).unwrap();
    let mut created = owner.open_schedule_created(2).unwrap();
    let mut update = owner.open_update_track_list(2).unwrap();
    let mut events = owner.open_task_events(2).unwrap();
    let mut performance = owner.open_scan_performance(3).unwrap();
    let mut comms = view.open_comms_metadata(1).unwrap();
    let mut second = owner.channel_view().unwrap();
    check_open_error(
        second.open_comms_metadata(1),
        ErrorKind::ProviderFailed,
        None,
    );
    for error in [
        owner.open_execute_task_ack(1).unwrap_err().registration(),
        owner.open_task_executing(1).unwrap_err().registration(),
        owner.open_schedule_created(1).unwrap_err().registration(),
        owner.open_update_track_list(1).unwrap_err().registration(),
        owner.open_task_events(1).unwrap_err().registration(),
        owner.open_scan_performance(1).unwrap_err().registration(),
    ] {
        assert_eq!(error, None);
    }
    view.close().unwrap();

    macro_rules! counters {
        ($stream:ident, $received:expr, $dropped:expr) => {{
            let counts = $stream.counters().unwrap();
            assert_eq!(
                (
                    counts.events_received,
                    counts.events_dropped_queue_full,
                    counts.malformed_or_unsupported
                ),
                ($received, $dropped, 0),
                stringify!($stream)
            );
        }};
    }
    macro_rules! specific_queues {
        ($extra:expr; $($stream:ident: $initial:literal),+) => {$(
            counters!($stream, $initial + $extra, $initial - 2);
        )+};
    }

    specific_queues!(0; ack: 4, executing: 4, created: 3, update: 4, events: 8);
    counters!(performance, 2, 0);
    for _ in 0..2 {
        ack.receive(0).unwrap();
        executing.receive(0).unwrap();
        created.receive(0).unwrap();
        update.receive(0).unwrap();
        events.receive(0).unwrap();
        performance.receive(0).unwrap();
    }
    check_counters(&mut comms, 0, 0, 0);
    owner.enable().unwrap();
    if close_common {
        assert_eq!(comms.receive(0).unwrap(), report(71, 72));
        comms.close().unwrap();
    } else {
        performance.close().unwrap();
    }
    second.disable().unwrap();
    assert_eq!(ack.receive(0).unwrap().command_id, 71);
    assert_eq!(ack.receive(0).unwrap().command_id, 72);
    for _ in 0..2 {
        executing.receive(0).unwrap();
        created.receive(0).unwrap();
        update.receive(0).unwrap();
        events.receive(0).unwrap();
        if close_common {
            performance.receive(0).unwrap();
        }
    }
    if !close_common {
        // Disable's callback hit the full common queue; the older report survives.
        check_counters(&mut comms, 2, 1, 0);
        assert_eq!(comms.receive(0).unwrap(), report(71, 72));
        assert_eq!(comms.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    }
    owner.enable().unwrap();
    check_open_error(
        second.open_comms_metadata(1),
        ErrorKind::ProviderFailed,
        None,
    );
    specific_queues!(3; ack: 4, executing: 4, created: 3, update: 4, events: 8);
    if close_common {
        counters!(performance, 5, 0);
    } else {
        check_counters(&mut comms, 3, 1, 0);
    }
    owner.close().unwrap();
    session.close().unwrap();
    log.check("library_unloaded", 1);
    log.check("scheduling_enabled", 2);
    log.check("scheduling_disabled", 2);
    log.check("channel_detached", 1);
    log.check(REGISTRATION, 1);
    for event in [
        "scheduling_execute_task_ack_registration_attempted",
        "scheduling_task_executing_registration_attempted",
        "scheduling_sched_created_registered",
        "scheduling_update_track_list_registered",
        "scheduling_task_events_registered",
        "scheduling_scan_performance_registered",
    ] {
        log.check(event, 1);
    }
    // Terminal Close stops all queues before calling provider Disable. Drain
    // only the re-enable batch; the provider's last callbacks cannot enqueue.
    assert_eq!(ack.receive(0).unwrap().command_id, 71);
    executing.receive(0).unwrap();
    created.receive(0).unwrap();
    update.receive(0).unwrap();
    events.receive(0).unwrap();
    macro_rules! stopped {
        ($($stream:ident),+) => {$(
            assert_eq!($stream.receive(0).unwrap_err().kind(), &ErrorKind::StreamStopped, stringify!($stream));
            $stream.close().unwrap();
        )+};
    }
    stopped!(ack, executing, created, update, events);
    if close_common {
        performance.receive(0).unwrap();
        stopped!(performance);
    } else {
        check_counters(&mut comms, 4, 1, 0); // Inactive callback still counted.
        assert_eq!(comms.receive(0).unwrap(), report(71, 72));
        stopped!(comms);
    }
}

pub(super) fn run(scenario: &str, log: &Log) {
    match scenario.strip_prefix("comms-").unwrap() {
        "registration" => registration(log),
        "bounded" => bounded_queue(log),
        "future-only" => future_only(log),
        "independence" => independence(log),
        "deferred" => deferred(false, log),
        "deferred-fail" => deferred(true, log),
        "sticky-disable" => close_errors(true, log),
        "detach-retry" => close_errors(false, log),
        "seven" => seven(false, log),
        "seven-close-common" => seven(true, log),
        case => refusal(case, log),
    }
}

scenarios! {
    one_shot_preparation_reentry_and_weak_view => "comms-registration",
    not_supported_return => "comms-refuse",
    not_implemented_return => "comms-not-implemented",
    bad_pointer_return => "comms-bad-pointer",
    fail_return => "comms-fail",
    unknown_return => "comms-unknown",
    partial_installation => "comms-partial",
    exception_after_partial_installation => "comms-throw",
    bounded_fifo_and_null_admission => "comms-bounded",
    completion_without_metadata => "comms-future-only",
    direct_and_routed_request_independence => "comms-independence",
    drain_after_deferred_detach_and_unload => "comms-deferred",
    drain_before_deferred_detach_error => "comms-deferred-fail",
    sticky_disable_error => "comms-sticky-disable",
    synchronous_detach_retry => "comms-detach-retry",
    seven_families_close_scan_performance => "comms-seven",
    seven_families_close_comms => "comms-seven-close-common",
}
