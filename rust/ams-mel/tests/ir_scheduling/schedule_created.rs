//! Safe Scheduling reception against the existing compiled mock. Only fixture
//! delivery/failpoints and deterministic completion barriers use native hooks.
use super::*;

const CREATED: &str = "scheduling_sched_created_registered";
const ACK: &str = "scheduling_execute_task_ack_registration_attempted";
const EXECUTING: &str = "scheduling_task_executing_registration_attempted";

unsafe extern "C" {
    fn ams_mel_test_schedule_created_probe(
        stream: *mut ams_mel_sys::AmsMelIrSchedulingCreatedMetadata,
        operation: u32,
    ) -> i32;
}

impl Pin {
    fn deliver_created(&self, fixture: u32) {
        // SAFETY: exact mock-only symbol/signature, while a live test DSO
        // reference and the provider's registered callback state exist.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_created_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(u32) -> i32 = std::mem::transmute(symbol);
            assert_eq!(deliver(fixture), 1);
        }
    }
}

fn open(fixture: &str, log: &Log) -> (Session, SchedulingChannel) {
    let session = Session::open(provider(), fixture, "").unwrap();
    let channel = session.open_scheduling_channel(&config()).unwrap();
    log.no_unexpected_scheduling_operations(None);
    (session, channel)
}

fn registrations(log: &Log, other_families: usize) {
    log.check(CREATED, 1);
    log.check(ACK, other_families);
    log.check(EXECUTING, other_families);
    for line in log
        .text()
        .lines()
        .filter(|line| line.starts_with("scheduling_"))
    {
        assert!(
            [CREATED, ACK, EXECUTING].contains(&line)
                || !["_exec", "_sent", "_registered", "_registration_attempted"]
                    .iter()
                    .any(|suffix| line.ends_with(suffix)),
            "unexpected Scheduling operation: {line}"
        );
    }
}

fn counts(stream: &mut ScheduleCreatedStream, received: u64, dropped: u64, malformed: u64) {
    assert_eq!(
        stream.counters().unwrap(),
        ScheduleCreatedCounters {
            events_received: received,
            events_dropped_queue_full: dropped,
            malformed_or_unsupported: malformed,
        }
    );
}

fn expect_open_error(
    channel: &mut SchedulingChannel,
    capacity: usize,
    kind: ErrorKind,
    registration: Option<CommandReturn>,
) {
    let failure = channel.open_schedule_created(capacity).unwrap_err();
    assert_eq!(failure.error().kind(), &kind);
    assert_eq!(failure.registration(), registration);
}

fn one_shot(channel: &mut SchedulingChannel) {
    expect_open_error(channel, 1, ErrorKind::InvalidArgument, None);
}

const TASKS: [TaskKind; 17] = [
    TaskKind::NoTask,
    TaskKind::AbortTask,
    TaskKind::IrstCamCal,
    TaskKind::CamCal,
    TaskKind::IrstBoresight,
    TaskKind::Idle,
    TaskKind::IrstScan,
    TaskKind::IrstPosition,
    TaskKind::IrstStt,
    TaskKind::IrstMtt,
    TaskKind::IrstUpdate,
    TaskKind::Reserved1,
    TaskKind::Reserved2,
    TaskKind::Reserved3,
    TaskKind::Reserved4,
    TaskKind::Reserved5,
    TaskKind::Reserved6,
];

fn check_fixture(report: &SchedCreatedRep, fixture: usize) {
    let (command, scan, duration, count, length) = [
        (0, u32::MAX, i64::MAX, u32::MAX, 0),
        (0x8000_0001, 0, -1, 7, 1),
        (u32::MAX, 0x8000_0002, i64::MIN, 0, 300),
    ][fixture];
    assert_eq!(
        (
            report.command_id,
            report.scan_id,
            report.estimated_duration_ns,
            report.activity_count,
            report.activities.len()
        ),
        (command, scan, duration, count, length)
    );
    const BITS: [u64; 8] = [
        0x8000_0000_0000_0000,
        0x7ff0_0000_0000_0000,
        0xfff0_0000_0000_0000,
        0x7ff8_0000_0000_0abc,
        0x7ff0_0000_0000_0def,
        1,
        0x3ff0_0000_0000_0001,
        0,
    ];
    for (i, a) in report.activities.iter().enumerate() {
        assert_eq!(
            a.activity_id,
            [u32::MAX, 0, 0x8000_0004][i % 3],
            "entry {i}"
        );
        assert_eq!(a.task_id, TASKS[i % TASKS.len()], "entry {i}");
        assert_eq!(a.track_id, [i32::MIN, i32::MAX][i % 2], "entry {i}");
        assert_eq!(a.duration_ns, [i64::MIN, i64::MAX][i % 2], "entry {i}");
        let p = a.position;
        assert_eq!(
            [p.range_m, p.azimuth_rad, p.elevation_rad, p.range_rate_mps].map(f64::to_bits),
            std::array::from_fn(|component| BITS[(i + component) % BITS.len()]),
            "entry {i}"
        );
    }
}

fn fidelity(log: &Log) {
    let (session, mut channel) = open("sched-created-sync", log);
    expect_open_error(&mut channel, 0, ErrorKind::InvalidArgument, None);
    log.check(CREATED, 0);
    let mut stream = channel.open_schedule_created(3).unwrap();
    one_shot(&mut channel);
    counts(&mut stream, 3, 0, 0);
    log.check("scheduling_enabled", 0);
    let empty = stream.receive(0).unwrap();
    let single = stream.receive(0).unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    // No external dlopen reference: the report and queued copies outlive the DSO.
    log.check_cleanup_order(false);
    assert!(stream.is_open());
    let many = stream.receive(0).unwrap();
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    counts(&mut stream, 4, 0, 0); // late destructor delivery is counted only
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        stream.counters().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    expect_open_error(&mut channel, 1, ErrorKind::ProviderFailed, None);
    for (i, report) in [empty, single, many.clone()].iter().enumerate() {
        check_fixture(report, i);
    }
    check_fixture(&many, 2);
    registrations(log, 0);
}

fn saturation(log: &Log) {
    let (session, mut channel) = open("sched-created-saturate", log);
    channel.enable().unwrap();
    let mut stream = channel.open_schedule_created(2).unwrap();
    let pin = Pin::loaded();
    pin.deliver_created(1);
    pin.deliver_created(2);
    // SAFETY: operation 0 arms the next native snapshot allocation failure;
    // it needs no stream pointer. No other producers run in this fixture.
    assert_eq!(
        unsafe { ams_mel_test_schedule_created_probe(std::ptr::null_mut(), 0) },
        1
    );
    for fixture in [0, 3, 4, 5] {
        pin.deliver_created(fixture); // valid drop, two invalid nested tasks, null
    }
    counts(&mut stream, 6, 1, 3);
    check_fixture(&stream.receive(0).unwrap(), 1);
    // A full queue did not consume the failpoint. The admitted copy fails as
    // a whole, leaving the earlier 300-entry report and no partial report.
    pin.deliver_created(2);
    counts(&mut stream, 7, 1, 4);
    check_fixture(&stream.receive(0).unwrap(), 2);
    assert_eq!(stream.receive(1).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.deliver_created(0);
    check_fixture(&stream.receive(0).unwrap(), 0);
    counts(&mut stream, 8, 1, 4);
    stream.close().unwrap();
    pin.deliver_created(2); // still registered at the provider
    one_shot(&mut channel);
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    registrations(log, 0);
    log.check_cleanup_order(true);
}

fn coexistence(log: &Log) {
    let (session, mut channel) = open("sched-both-sync", log);
    let mut created = channel.open_schedule_created(2).unwrap();
    log.check(ACK, 0);
    log.check(EXECUTING, 0);
    let mut ack = channel.open_execute_task_ack(1).unwrap();
    log.check(EXECUTING, 0);
    let mut executing = channel.open_task_executing(3).unwrap();
    counts(&mut created, 3, 1, 0);
    assert_eq!(
        ack.counters().unwrap(),
        ExecuteTaskAckCounters {
            events_received: 4,
            events_dropped_queue_full: 3,
            malformed_or_unsupported: 0,
        }
    );
    assert_eq!(
        executing.counters().unwrap(),
        TaskExecutingCounters {
            events_received: 4,
            events_dropped_queue_full: 1,
            malformed_or_unsupported: 0,
        }
    );
    check_fixture(&created.receive(0).unwrap(), 0);
    created.close().unwrap(); // discards its unread entry only
    one_shot(&mut channel);
    assert!(ack.receive(0).is_ok());
    assert!(executing.receive(0).is_ok());
    ack.close().unwrap();
    assert!(executing.receive(0).is_ok());
    channel.close().unwrap();
    session.close().unwrap();
    assert!(executing.receive(0).is_ok());
    assert_eq!(
        executing.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    executing.close().unwrap();
    registrations(log, 1);
    log.check_cleanup_order(false);
}

fn registration(fixture: &str, kind: ErrorKind, value: Option<CommandReturn>, log: &Log) {
    let (session, mut channel) = open(fixture, log);
    expect_open_error(&mut channel, 1, kind, value);
    one_shot(&mut channel);
    channel.close().unwrap();
    session.close().unwrap();
    registrations(log, 0);
    log.check_cleanup_order(false);
}

fn detach_retry(log: &Log) {
    let (session, mut channel) = open("sched-created-detach-fail", log);
    let mut stream = channel.open_schedule_created(2).unwrap();
    assert_eq!(
        channel.close().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert!(
        channel.is_open(),
        "typed channel retains ownership for retry"
    );
    log.check("channel_detach_failed", 1);
    session.close().unwrap();
    log.check("library_unloaded", 0);
    for i in 0..2 {
        check_fixture(&stream.receive(0).unwrap(), i);
    }
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    channel.close().unwrap();
    counts(&mut stream, 4, 1, 0);
    stream.close().unwrap();
    registrations(log, 0);
    log.check_cleanup_order(false);
}

fn pending(fails: bool, log: &Log) {
    let fixture = if fails {
        "sched-created-detach-fail"
    } else {
        "sched-created-sync"
    };
    let (session, mut channel) = open(fixture, log);
    channel.enable().unwrap();
    let mut stream = channel.open_schedule_created(3).unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut request = view.submit_comms_test(IDS).unwrap();
    check_fixture(&stream.receive(0).unwrap(), 0);
    let matching = stream.receive(0).unwrap();
    assert_eq!(matching.command_id, IDS.command_id);
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);

    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("channel_detach_failed", 0);
    log.check("library_unloaded", 0);
    let kept = stream.receive(0).unwrap();
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    let pin = Pin::loaded();
    pin.deliver_created(2);
    counts(&mut stream, 4, 0, 0);
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(2); // CommsTest mock completion; not a metadata operation
    drop(pin);
    let outcome = request.wait(15_000);
    request.close().unwrap();
    wait_for_completion_owners();
    if fails {
        assert_eq!(outcome.unwrap_err().kind(), &ErrorKind::ProviderFailed);
        log.check("channel_detach_failed", 1);
        log.check("library_unloaded", 0);
        counts(&mut stream, 4, 0, 0);
        assert_eq!(
            stream.receive(0).unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
    } else {
        assert_eq!(
            outcome.unwrap(),
            CommsTestResult::Completed {
                report: CommsTestReport {
                    command_id: IDS.command_id,
                    request_id: IDS.request_id,
                },
            }
        );
        log.check_cleanup_order(true);
        counts(&mut stream, 5, 0, 0); // destructor, not request completion
        assert_eq!(
            stream.receive(0).unwrap_err().kind(),
            &ErrorKind::StreamStopped
        );
    }
    drop(stream);
    check_fixture(&matching, 1);
    check_fixture(&kept, 2);
    registrations(log, 0);
}

pub(super) fn run(scenario: &str, log: &Log) {
    match scenario {
        "created-fidelity" => fidelity(log),
        "created-saturation" => saturation(log),
        "created-coexistence" => coexistence(log),
        "created-detach-retry" => detach_retry(log),
        "created-pending" => pending(false, log),
        "created-pending-failed" => pending(true, log),
        "created-fail" => registration(
            "sched-created-fail",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::Fail),
            log,
        ),
        "created-not-supported" => registration(
            "sched-created-not-supported",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotSupported),
            log,
        ),
        "created-not-implemented" => registration(
            "sched-created-not-implemented",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotImplemented),
            log,
        ),
        "created-bad-pointer" => registration(
            "sched-created-bad-pointer",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::BadPointer),
            log,
        ),
        "created-unknown" => registration(
            "sched-created-unknown",
            ErrorKind::ProviderFailed,
            None,
            log,
        ),
        "created-throw" => registration(
            "sched-created-throw",
            ErrorKind::ProviderException,
            None,
            log,
        ),
        _ => panic!("unexpected scenario: {scenario}"),
    }
}

scenarios! {
    created_sync_owned_after_unload => "created-fidelity",
    created_fifo_full_and_malformed => "created-saturation",
    created_three_families => "created-coexistence",
    created_direct_detach_retry => "created-detach-retry",
    created_matching_request_deferred_close => "created-pending",
    created_deferred_detach_failure => "created-pending-failed",
    created_refusal_after_synchronous_delivery => "created-fail",
    created_registration_not_supported => "created-not-supported",
    created_registration_not_implemented => "created-not-implemented",
    created_registration_bad_pointer => "created-bad-pointer",
    created_registration_unknown => "created-unknown",
    created_registration_exception => "created-throw",
}
