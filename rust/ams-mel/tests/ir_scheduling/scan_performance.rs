//! Public safe reception with the compiled mock and existing test-only probes.
use super::*;

const REGISTERED: &str = "scheduling_scan_performance_registered";

extern "C" {
    fn ams_mel_test_scan_performance_probe(
        stream: *mut ams_mel_sys::AmsMelIrSchedulingScanPerformanceMetadata,
        operation: u32,
    ) -> i32;
}

fn probe(operation: u32) -> i32 {
    // SAFETY: operations used here accept NULL, no Rust-owned handle is passed.
    unsafe { ams_mel_test_scan_performance_probe(std::ptr::null_mut(), operation) }
}

fn deliver(pin: &Pin, fixture: u32, malformed: u32) {
    // SAFETY: exact mock signature; the provider and channel are kept live.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_scheduling_performance_deliver".as_ptr());
        assert!(!symbol.is_null());
        let deliver: unsafe extern "C" fn(u32, u32) -> i32 = std::mem::transmute(symbol);
        assert_eq!(deliver(fixture, malformed), 1);
    }
}

/// Independent safe oracle for native/tests/scan_performance_fixture.h.
fn check_report(report: ScanPerformanceReport, fixture: usize) {
    use CoordinateFrameReference::{Aircraft, Inertial};
    use DegradationMethod::{Capacity, Range, Revisit, Volume};
    const FLOATS: [u64; 14] = [
        0,
        0x8000_0000_0000_0000,
        0x3ff1_2345_6789_abcd,
        0xc004_1234_5678_9abc,
        1,
        0x8000_0000_0000_0067,
        0x7ff0_0000_0000_0000,
        0xfff0_0000_0000_0000,
        0x7ff8_0000_0000_1234,
        0xfff8_0000_0005_4321,
        0x7ff0_0000_0000_5678,
        0x4009_0000_0000_0000,
        0x0010_0000_0000_0000,
        0xc032_0000_0000_0000,
    ];
    const WORDS: [u32; 10] = [
        0,
        u32::MAX,
        0x8000_0000,
        17,
        0x8000_0027,
        103,
        0xf000_0003,
        0x7fff_ffff,
        8001,
        123_456_789,
    ];
    for (side, scan) in [report.commanded, report.achieved].into_iter().enumerate() {
        let label = if side == 0 { "commanded" } else { "achieved" };
        let floats = [
            scan.center_az_rad,
            scan.center_el_rad,
            scan.scan_width_rad,
            scan.scan_height_rad,
            scan.scan_rate_rad_per_second,
            scan.preferred_revisit_interval_seconds,
            scan.required_revisit_interval_seconds,
        ];
        let words = [
            scan.scan_type.continuous_scan,
            scan.scan_type.returning,
            scan.scan_type.agile_scan,
            scan.scan_id,
            scan.max_range_of_interest_m,
            scan.min_range_of_interest_m,
            scan.elevation_scan_center_altitude_m,
            scan.elevation_scan_center_range_m,
        ];
        assert_eq!(
            floats.map(f64::to_bits),
            std::array::from_fn(|i| FLOATS[(fixture + side * 7 + i) % 14]),
            "{label} fixture {fixture}"
        );
        assert_eq!(
            words,
            std::array::from_fn(|i| WORDS[(fixture + side * 3 + i) % 10]),
            "{label} fixture {fixture}"
        );
        assert_eq!(
            scan.elevation_defined_with_range_and_altitude,
            (fixture + side) % 2 == 1
        );
        assert_eq!(
            scan.center_frame_ref_el,
            [Inertial, Aircraft][(fixture / 2 + side) % 2]
        );
        assert_eq!(
            scan.center_frame_ref_az,
            [Inertial, Aircraft][(fixture / 4 + side) % 2]
        );
        assert_eq!(
            scan.degradation_method,
            [Capacity, Volume, Range, Revisit][(fixture + 2 * side) % 4]
        );
    }
}

fn open(fixture: &str, log: &Log) -> (Session, SchedulingChannel) {
    let session = Session::open(provider(), fixture, "").unwrap();
    let channel = session.open_scheduling_channel(&config()).unwrap();
    log.check(REGISTERED, 0);
    log.check("scheduling_enabled", 0);
    (session, channel)
}

fn open_error(
    channel: &mut SchedulingChannel,
    capacity: usize,
    kind: ErrorKind,
    returned: Option<CommandReturn>,
) {
    let failure = channel.open_scan_performance(capacity).unwrap_err();
    assert_eq!(failure.error().kind(), &kind);
    assert_eq!(failure.registration(), returned);
}

fn expect(stream: &mut ScanPerformanceStream, kind: ErrorKind) {
    assert_eq!(stream.receive(0).unwrap_err().kind(), &kind);
}

fn counts(stream: &mut ScanPerformanceStream, received: u64, dropped: u64, malformed: u64) {
    assert_eq!(
        stream.counters().unwrap(),
        ScanPerformanceCounters {
            events_received: received,
            events_dropped_queue_full: dropped,
            malformed_or_unsupported: malformed,
        }
    );
}

fn fidelity(log: &Log) {
    let (session, mut channel) = open("sched-performance-sync", log);
    open_error(&mut channel, 0, ErrorKind::InvalidArgument, None);
    log.check(REGISTERED, 0);
    let pin = Pin::loaded();
    arm_reentry(
        &pin,
        c"mock_scheduling_performance_reentry",
        channel.channel_view().unwrap(),
    );
    let mut stream = channel.open_scan_performance(14).unwrap();
    finish_reentry();
    pin.no_task_calls();
    drop(pin);
    assert!(stream.is_open());
    counts(&mut stream, 21, 0, 7);
    open_error(&mut channel, 1, ErrorKind::InvalidArgument, None);

    let first = stream.receive(0).unwrap();
    channel.close().unwrap();
    open_error(&mut channel, 1, ErrorKind::ProviderFailed, None);
    session.close().unwrap();
    assert!(stream.is_open());
    log.check_cleanup_order(false);
    let path = CString::new(provider().as_os_str().as_encoded_bytes()).unwrap();
    // SAFETY: RTLD_NOLOAD does not load the provider; balance an unexpected pin.
    unsafe {
        let handle = dlopen(path.as_ptr(), 2 | 4);
        if !handle.is_null() {
            dlclose(handle);
        }
        assert!(handle.is_null(), "queued reports must not pin the provider");
    }
    let retained = std::iter::once(first)
        .chain((1..14).map(|_| stream.receive(0).unwrap()))
        .collect::<Vec<_>>();
    expect(&mut stream, ErrorKind::StreamStopped);
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    expect(&mut stream, ErrorKind::ProviderFailed);
    assert_eq!(
        stream.counters().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    for (i, report) in retained.into_iter().enumerate() {
        check_report(report, i);
    }
    log.check(REGISTERED, 1);
}

fn saturation(log: &Log) {
    let (session, mut channel) = open("sched-performance-saturate", log);
    channel.enable().unwrap();
    let pin = Pin::loaded();
    let mut stream = channel.open_scan_performance(1).unwrap();
    expect(&mut stream, ErrorKind::Timeout);
    deliver(&pin, 6, 0);
    assert_eq!(probe(0), 1); // fail the next admitted snapshot, not a full-queue drop
    deliver(&pin, 1, 0);
    for malformed in 1..=7 {
        deliver(&pin, 0, malformed);
    }
    counts(&mut stream, 9, 1, 7);
    check_report(stream.receive(0).unwrap(), 6);
    deliver(&pin, 1, 0);
    counts(&mut stream, 10, 1, 8);
    assert_eq!(stream.receive(1).unwrap_err().kind(), &ErrorKind::Timeout);
    deliver(&pin, 1, 0);
    check_report(stream.receive(0).unwrap(), 1);
    counts(&mut stream, 11, 1, 8);
    drop(stream); // Drop also ends consumption without unregistering
    deliver(&pin, 2, 0);
    open_error(&mut channel, 1, ErrorKind::InvalidArgument, None);
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    log.check(REGISTERED, 1);
    log.check_cleanup_order(true);
}

fn corrupt_view(log: &Log) {
    let (session, mut channel) = open("sched-performance-sync", log);
    let mut stream = channel.open_scan_performance(14).unwrap();
    let start = probe(16);
    for operation in 8..16 {
        assert_eq!(probe(operation), 1);
        expect(&mut stream, ErrorKind::ProtocolInconsistency);
        assert_eq!(probe(16), start + operation as i32 - 7);
    }
    check_report(stream.receive(0).unwrap(), 8);
    assert_eq!(probe(16), start + 9);
    counts(&mut stream, 21, 0, 7); // post-queue view rejection is not a callback counter
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check_cleanup_order(false);
}

fn coexistence(log: &Log) {
    let (session, mut channel) = open("sched-both-all-events", log);
    let mut stream = channel.open_scan_performance(1).unwrap();
    let pin = Pin::loaded();
    pin.no_task_calls();
    counts(&mut stream, 2, 1, 0);
    check_report(stream.receive(0).unwrap(), 0);
    let mut ack = channel.open_execute_task_ack(1).unwrap();
    let mut executing = channel.open_task_executing(2).unwrap();
    let mut created = channel.open_schedule_created(3).unwrap();
    let mut update = channel.open_update_track_list(4).unwrap();
    let mut events = channel.open_task_events(5).unwrap();
    assert!(channel.open_execute_task_ack(1).is_err());
    assert!(channel.open_task_executing(1).is_err());
    assert!(channel.open_schedule_created(1).is_err());
    assert!(channel.open_update_track_list(1).is_err());
    assert!(channel.open_task_events(1).is_err());
    counts(&mut stream, 2, 1, 0);
    deliver(&pin, 1, 0); // leave a queued report for Close to discard
    stream.close().unwrap();
    deliver(&pin, 6, 0);
    open_error(&mut channel, 1, ErrorKind::InvalidArgument, None);

    macro_rules! drain {
        ($stream:ident, $received:literal, $dropped:literal, $queued:literal) => {{
            let counters = $stream.counters().unwrap();
            assert_eq!(
                (
                    counters.events_received,
                    counters.events_dropped_queue_full,
                    counters.malformed_or_unsupported
                ),
                ($received, $dropped, 0)
            );
            for _ in 0..$queued {
                $stream.receive(0).unwrap();
            }
            assert_eq!($stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
        }};
    }
    drain!(ack, 4, 3, 1);
    drain!(executing, 4, 2, 2);
    drain!(created, 3, 0, 3);
    drain!(update, 4, 0, 4);
    drain!(events, 8, 3, 5);
    pin.other_families_deliver();
    pin.event_raw(2, 101, 111, -87, u32::MAX, false);
    drain!(ack, 5, 3, 1);
    drain!(executing, 5, 2, 1);
    drain!(created, 4, 0, 1);
    drain!(update, 5, 0, 1);
    drain!(events, 9, 3, 1);
    ack.close().unwrap();
    executing.close().unwrap();
    created.close().unwrap();
    update.close().unwrap();
    events.close().unwrap();
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    log.check(REGISTERED, 1);
    log.check_cleanup_order(false);
}

fn admitted_copy(log: &Log) {
    let (session, mut channel) = open("sched-both-events-drain", log);
    assert_eq!(probe(2), 1);
    let mut stream = channel.open_scan_performance(2).unwrap();
    assert_eq!(probe(3), 1);
    session.close().unwrap();
    let path = log.0.join("events");
    let observer = std::thread::spawn(move || {
        assert_eq!(probe(6), 1); // owner is now waiting for the admitted copy
        let snapshot = fs::read_to_string(path);
        assert_eq!(probe(4), 1);
        snapshot.unwrap()
    });
    channel.close().unwrap();
    let while_parked = observer.join().unwrap();
    for line in [
        "channel_detached",
        "scan_performance_producer_returned",
        "library_unloaded",
    ] {
        assert!(!while_parked.lines().any(|event| event == line));
    }
    log.check("scan_performance_producer_returned", 1);
    log.check_cleanup_order(false);
    counts(&mut stream, 2, 0, 0);
    expect(&mut stream, ErrorKind::StreamStopped);
    stream.close().unwrap();
}

fn detach_retry(log: &Log) {
    let (session, mut channel) = open("sched-performance-detach-fail", log);
    let mut stream = channel.open_scan_performance(2).unwrap();
    assert_eq!(
        channel.close().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert!(channel.is_open());
    session.close().unwrap();
    log.check("library_unloaded", 0);
    let pin = Pin::loaded();
    deliver(&pin, 6, 0);
    drop(pin);
    for i in 0..2 {
        check_report(stream.receive(0).unwrap(), i);
    }
    expect(&mut stream, ErrorKind::ProviderFailed);
    channel.close().unwrap();
    counts(&mut stream, 4, 0, 0);
    stream.close().unwrap();
    log.check("channel_detach_failed", 1);
    log.check_cleanup_order(false);
}

fn deferred(fails: bool, log: &Log) {
    let (session, mut channel) = open(
        if fails {
            "sched-performance-detach-fail"
        } else {
            "sched-performance-sync"
        },
        log,
    );
    channel.enable().unwrap();
    let mut stream = channel.open_scan_performance(14).unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut request = view.submit_comms_test(IDS).unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("library_unloaded", 0);
    // Leave one queued report to verify it drains even after retirement fails.
    let last = if fails { 1 } else { 13 };
    for i in 0..last {
        check_report(stream.receive(0).unwrap(), i);
    }
    let pin = Pin::loaded();
    pin.release(2);
    drop(pin);
    let outcome = request.wait(15_000);
    request.close().unwrap();
    wait_for_completion_owners();
    check_report(stream.receive(0).unwrap(), last);
    if fails {
        assert_eq!(outcome.unwrap_err().kind(), &ErrorKind::ProviderFailed);
        log.check("channel_detach_failed", 1);
        log.check("library_unloaded", 0);
        expect(&mut stream, ErrorKind::ProviderFailed);
    } else {
        assert_eq!(
            outcome.unwrap(),
            CommsTestResult::Completed {
                report: CommsTestReport {
                    command_id: IDS.command_id,
                    request_id: IDS.request_id,
                }
            }
        );
        log.check_cleanup_order(true);
        expect(&mut stream, ErrorKind::StreamStopped);
    }
    stream.close().unwrap();
}

fn refusal(scenario: &str, log: &Log) {
    let (fixture, kind, value) = match scenario {
        "performance-absent" => (
            "sched-update-sync".into(),
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotSupported),
        ),
        other => (
            format!("sched-{other}"),
            ErrorKind::ProviderFailed,
            match other {
                "performance-fail" => Some(CommandReturn::Fail),
                "performance-not-supported" => Some(CommandReturn::NotSupported),
                "performance-not-implemented" => Some(CommandReturn::NotImplemented),
                "performance-bad-pointer" => Some(CommandReturn::BadPointer),
                "performance-throw" | "performance-unknown" => None,
                _ => panic!("unexpected scenario {scenario}"),
            },
        ),
    };
    let kind = if scenario == "performance-throw" {
        ErrorKind::ProviderException
    } else {
        kind
    };
    let (session, mut channel) = open(&fixture, log);
    open_error(&mut channel, 1, kind, value);
    if scenario != "performance-absent" {
        deliver(&Pin::loaded(), 1, 0);
    }
    open_error(&mut channel, 1, ErrorKind::InvalidArgument, None);
    channel.capabilities().unwrap();
    channel.enable().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check(REGISTERED, 1);
    log.check_cleanup_order(true);
}

pub(super) fn run(scenario: &str, log: &Log) {
    match scenario {
        "performance-fidelity" => fidelity(log),
        "performance-saturation" => saturation(log),
        "performance-corrupt-view" => corrupt_view(log),
        "performance-coexistence" => coexistence(log),
        "performance-admitted-copy" => admitted_copy(log),
        "performance-detach-retry" => detach_retry(log),
        "performance-deferred" => deferred(false, log),
        "performance-deferred-failed" => deferred(true, log),
        _ => refusal(scenario, log),
    }
}

scenarios! {
    sync_owned_after_unload => "performance-fidelity",
    fifo_full_malformed_and_allocation => "performance-saturation",
    invalid_views_release_once => "performance-corrupt-view",
    six_families_and_independent_close => "performance-coexistence",
    admitted_copy_drains_before_detach => "performance-admitted-copy",
    direct_detach_failure_then_retry => "performance-detach-retry",
    deferred_cleanup => "performance-deferred",
    deferred_detach_failure => "performance-deferred-failed",
    callback_not_offered => "performance-absent",
    registration_fail => "performance-fail",
    registration_not_supported => "performance-not-supported",
    registration_not_implemented => "performance-not-implemented",
    registration_bad_pointer => "performance-bad-pointer",
    registration_unknown => "performance-unknown",
    registration_exception => "performance-throw",
}
