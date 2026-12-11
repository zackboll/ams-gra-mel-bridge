//! Safe UpdateTrackListResponse reception against the existing compiled mock.
//! Native hooks only inject deliveries, arm the snapshot failpoint and await
//! deterministic completion barriers; they never touch Rust owners.
use super::*;
use ams_mel_sys::{
    AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED as ACCEPTED_RAW,
    AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE as NONE_RAW,
};
use TrackListResponse::{Accepted, None as NoReceipt, Rejected, RejectedExpired};

const UPDATE: &str = "scheduling_update_track_list_registered";
const CREATED: &str = "scheduling_sched_created_registered";
const ACK: &str = "scheduling_execute_task_ack_registration_attempted";
const EXECUTING: &str = "scheduling_task_executing_registration_attempted";
const DISPATCH: &str = "scheduling_prioritized_track_list_sent";
/// Mock completion family of held PrioritizedTrackListCmd futures.
const TRACK_LIST_FAMILY: u32 = 19;
/// Native completion-owner probe family of TrackListRequest graphs.
const TRACK_LIST_PROBE: u32 = 12;
const WAIT_MS: u32 = 5_000;

/// The four reports every synchronous fixture delivers during registration:
/// all receipts, zero, maximum and high-bit IDs, a duplicate ID and a
/// numerically out-of-order sequence.
const SYNC: [UpdateTrackListResponse; 4] = [
    report(0, NoReceipt),
    report(u32::MAX, Rejected),
    report(0x8000_0001, RejectedExpired),
    report(u32::MAX, Accepted),
];

unsafe extern "C" {
    fn ams_mel_test_update_track_list_probe(
        stream: *mut ams_mel_sys::AmsMelIrSchedulingUpdateTrackListMetadata,
        operation: u32,
    ) -> i32;
}

const fn report(command_id: u32, response: TrackListResponse) -> UpdateTrackListResponse {
    UpdateTrackListResponse {
        command_id,
        response,
    }
}

impl Pin {
    fn update_raw(&self, id: u32, receipt: u32, null_payload: bool) {
        // SAFETY: exact mock-only symbol/signature, while a live test DSO
        // reference and the provider's registered callback state exist.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_update_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(u32, u32, i32) -> i32 = std::mem::transmute(symbol);
            assert_eq!(deliver(id, receipt, i32::from(null_payload)), 1);
        }
    }

    fn update(&self, id: u32, response: TrackListResponse) {
        let raw = match response {
            NoReceipt => NONE_RAW,
            Rejected => ams_mel_sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED,
            RejectedExpired => ams_mel_sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED,
            Accepted => ACCEPTED_RAW,
        };
        self.update_raw(id, raw, false);
    }

    fn clear_update_reentry(&self) {
        // SAFETY: the mock setter accepts a nullable function pointer; the
        // DSO is pinned and no registration is running.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_update_reentry".as_ptr());
            assert!(!symbol.is_null());
            let set: unsafe extern "C" fn(Option<extern "C" fn()>) = std::mem::transmute(symbol);
            set(None);
        }
    }
}

fn open(fixture: &str, log: &Log) -> (Session, SchedulingChannel) {
    let session = Session::open(provider(), fixture, "").unwrap();
    let channel = session.open_scheduling_channel(&config()).unwrap();
    log.no_unexpected_scheduling_operations(None);
    (session, channel)
}

/// Exactly one UpdateTrackListResponse attempt, `others` attempts for each
/// other implemented family, `dispatches` track-list sends and nothing else.
fn registrations(log: &Log, others: usize, dispatches: usize) {
    log.check(UPDATE, 1);
    for event in [CREATED, ACK, EXECUTING] {
        log.check(event, others);
    }
    log.check(DISPATCH, dispatches);
    for line in log
        .text()
        .lines()
        .filter(|line| line.starts_with("scheduling_"))
    {
        assert!(
            [UPDATE, CREATED, ACK, EXECUTING, DISPATCH].contains(&line)
                || !["_exec", "_sent", "_registered", "_registration_attempted"]
                    .iter()
                    .any(|suffix| line.ends_with(suffix)),
            "unexpected Scheduling operation: {line}"
        );
    }
}

fn counts(stream: &mut UpdateTrackListStream, received: u64, dropped: u64, malformed: u64) {
    assert_eq!(
        stream.counters().unwrap(),
        UpdateTrackListCounters {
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
    let failure = channel.open_update_track_list(capacity).unwrap_err();
    assert_eq!(failure.error().kind(), &kind);
    assert_eq!(failure.registration(), registration);
}

fn one_shot(channel: &mut SchedulingChannel) {
    expect_open_error(channel, 1, ErrorKind::InvalidArgument, None);
}

fn expect(stream: &mut UpdateTrackListStream, kind: ErrorKind) {
    assert_eq!(stream.receive(0).unwrap_err().kind(), &kind);
}

fn timed_out(request: &mut TrackListRequest) {
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
}

fn rejected_receipt() -> TrackListResult {
    TrackListResult::Completed { response: Rejected }
}

fn wait_for_track_list_owners() {
    let mut observed = 0;
    // SAFETY: test-only handshake; drain TrackList final-owner notifications.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(TRACK_LIST_PROBE, 0, 0, &mut observed) },
        1
    );
}

fn fidelity(log: &Log) {
    let (session, mut channel) = open("sched-update-sync", log);
    expect_open_error(&mut channel, 0, ErrorKind::InvalidArgument, None);
    log.check(UPDATE, 0);
    let pin = Pin::loaded();
    // Registration may reenter Scheduling capabilities on the calling thread.
    arm_reentry(
        &pin,
        c"mock_scheduling_update_reentry",
        channel.channel_view().unwrap(),
    );
    let mut stream = channel.open_update_track_list(4).unwrap();
    finish_reentry();
    pin.clear_update_reentry();
    one_shot(&mut channel);
    log.check("scheduling_enabled", 0);
    counts(&mut stream, 4, 0, 0);
    let first = [stream.receive(0).unwrap(), stream.receive(0).unwrap()];
    pin.update(0x8000_0000, Accepted);
    pin.update(u32::MAX, Rejected); // duplicate ID; queue now full
    pin.update(5, Accepted); // dropped, not evicting older reports
    for receipt in [4, u32::MAX] {
        pin.update_raw(0, receipt, false); // unknown receipts
    }
    pin.update_raw(0, NONE_RAW, true); // null payload
    counts(&mut stream, 10, 1, 3);
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    // No external dlopen reference: queued copies outlive the provider DSO.
    log.check_cleanup_order(false);
    assert!(stream.is_open());
    counts(&mut stream, 11, 1, 3); // late destructor delivery is counted only
    let rest: Vec<_> = (0..4).map(|_| stream.receive(0).unwrap()).collect();
    expect(&mut stream, ErrorKind::StreamStopped);
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    expect(&mut stream, ErrorKind::ProviderFailed);
    assert_eq!(
        stream.counters().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    expect_open_error(&mut channel, 1, ErrorKind::ProviderFailed, None);
    assert_eq!(first, [SYNC[0], SYNC[1]]);
    assert_eq!(
        rest,
        [
            SYNC[2],
            SYNC[3],
            report(0x8000_0000, Accepted),
            report(u32::MAX, Rejected)
        ]
    );
    registrations(log, 0, 0);
}

fn saturation(log: &Log) {
    let (session, mut channel) = open("sched-update-saturate", log);
    channel.enable().unwrap();
    let mut stream = channel.open_update_track_list(1).unwrap();
    counts(&mut stream, 0, 0, 0);
    assert_eq!(stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(stream.receive(2).unwrap_err().kind(), &ErrorKind::Timeout);
    let pin = Pin::loaded();
    pin.update(7, Rejected);
    // SAFETY: operation 0 arms the next native snapshot allocation failure;
    // it needs no stream pointer. No other producers run in this fixture.
    assert_eq!(
        unsafe { ams_mel_test_update_track_list_probe(std::ptr::null_mut(), 0) },
        1
    );
    pin.update(8, NoReceipt); // valid but dropped while full
    pin.update_raw(0, 4, false);
    pin.update_raw(0, NONE_RAW, true);
    counts(&mut stream, 4, 1, 2);
    assert_eq!(stream.receive(0).unwrap(), report(7, Rejected));
    // Neither the full queue nor malformed input consumed the failpoint; the
    // admitted copy fails as a whole and no partial report is queued.
    pin.update(9, Accepted);
    counts(&mut stream, 5, 1, 3);
    assert_eq!(stream.receive(1).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.update(9, Accepted); // recovery after native allocation failure
    assert_eq!(stream.receive(0).unwrap(), report(9, Accepted));
    counts(&mut stream, 6, 1, 3);
    stream.close().unwrap();
    pin.update(10, Accepted); // still registered at the provider
    one_shot(&mut channel);
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    registrations(log, 0, 0);
    log.check_cleanup_order(true);
}

fn coexistence(log: &Log) {
    let (session, mut channel) = open("sched-both-sync", log);
    let mut update = channel.open_update_track_list(4).unwrap();
    for event in [CREATED, ACK, EXECUTING] {
        log.check(event, 0);
    }
    let mut created = channel.open_schedule_created(2).unwrap();
    let mut ack = channel.open_execute_task_ack(1).unwrap();
    let mut executing = channel.open_task_executing(3).unwrap();
    let created_counts = ScheduleCreatedCounters {
        events_received: 3,
        events_dropped_queue_full: 1,
        malformed_or_unsupported: 0,
    };
    counts(&mut update, 4, 0, 0);
    assert_eq!(created.counters().unwrap(), created_counts);
    let ack_counts = ExecuteTaskAckCounters {
        events_received: 4,
        events_dropped_queue_full: 3,
        malformed_or_unsupported: 0,
    };
    assert_eq!(ack.counters().unwrap(), ack_counts);
    assert_eq!(
        executing.counters().unwrap(),
        TaskExecutingCounters {
            events_received: 4,
            events_dropped_queue_full: 1,
            malformed_or_unsupported: 0,
        }
    );
    assert_eq!(update.receive(0).unwrap(), SYNC[0]);
    update.close().unwrap(); // discards its three unread reports only
    one_shot(&mut channel);
    let pin = Pin::loaded();
    pin.update(2, Accepted); // still registered; reaches no other family
    drop(pin);
    assert_eq!(created.counters().unwrap(), created_counts);
    assert_eq!(ack.counters().unwrap(), ack_counts);
    assert!(ack.receive(0).is_ok());
    ack.close().unwrap();
    assert!(created.receive(0).is_ok());
    created.close().unwrap();
    assert!(executing.receive(0).is_ok());
    channel.close().unwrap();
    session.close().unwrap();
    assert!(executing.receive(0).is_ok());
    assert!(executing.receive(0).is_ok());
    assert_eq!(
        executing.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    executing.close().unwrap();
    expect(&mut update, ErrorKind::ProviderFailed);
    registrations(log, 1, 0);
    log.check_cleanup_order(false);
}

fn registration(fixture: &str, kind: ErrorKind, value: Option<CommandReturn>, log: &Log) {
    let (session, mut channel) = open(fixture, log);
    expect_open_error(&mut channel, 1, kind, value);
    // The provider retained its callback; nothing is queued for Rust.
    let pin = Pin::loaded();
    pin.update(0, Accepted);
    drop(pin);
    one_shot(&mut channel);
    channel.close().unwrap();
    session.close().unwrap();
    registrations(log, 0, 0);
    log.check_cleanup_order(false);
}

fn detach_retry(log: &Log) {
    let (session, mut channel) = open("sched-update-detach-fail", log);
    let mut stream = channel.open_update_track_list(2).unwrap();
    counts(&mut stream, 4, 2, 0);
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
    let pin = Pin::loaded();
    pin.update(2, Accepted); // counted, never queued after failed cleanup
    drop(pin);
    assert_eq!(stream.receive(0).unwrap(), SYNC[0]);
    assert_eq!(stream.receive(0).unwrap(), SYNC[1]);
    expect(&mut stream, ErrorKind::ProviderFailed);
    channel.close().unwrap();
    counts(&mut stream, 6, 2, 0); // plus the late destructor delivery
    stream.close().unwrap();
    registrations(log, 0, 0);
    log.check_cleanup_order(false);
}

fn pending(fails: bool, log: &Log) {
    let fixture = if fails {
        "sched-update-detach-fail"
    } else {
        "sched-update-sync"
    };
    let (session, mut channel) = open(fixture, log);
    channel.enable().unwrap();
    let mut stream = channel.open_update_track_list(4).unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut request = view.submit_comms_test(IDS).unwrap();
    assert_eq!(stream.receive(0).unwrap(), SYNC[0]);
    assert_eq!(stream.receive(0).unwrap(), SYNC[1]);
    let matching = stream.receive(0).unwrap();
    assert_eq!(matching.command_id, IDS.command_id);
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);

    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("channel_detach_failed", 0);
    log.check("library_unloaded", 0);
    assert_eq!(stream.receive(0).unwrap(), SYNC[3]); // drained after stop
    expect(&mut stream, ErrorKind::StreamStopped);
    let pin = Pin::loaded();
    pin.update(IDS.command_id, Accepted); // counted, never queued after stop
    counts(&mut stream, 5, 0, 0);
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
        counts(&mut stream, 5, 0, 0);
        expect(&mut stream, ErrorKind::ProviderFailed);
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
        counts(&mut stream, 6, 0, 0); // destructor, not request completion
        expect(&mut stream, ErrorKind::StreamStopped);
    }
    drop(stream);
    assert_eq!(matching, SYNC[2]);
    registrations(log, 0, 0);
}

fn send(channel: &mut SchedulingChannel, command_id: u32) -> TrackListRequest {
    channel
        .send_prioritized_tracks(&SchedulingPrioritizedTrackListCommand {
            command_id,
            ..Default::default()
        })
        .unwrap()
}

/// The metadata stream and TrackListRequest share identifiers and the receipt
/// type but neither completes, mutates, enqueues into or cancels the other.
fn independent(log: &Log) {
    let (session, mut channel) = open("sched-prioritized-update-independent", log);
    channel.enable().unwrap();
    let pin = Pin::loaded();
    let mut first = Some(send(&mut channel, 42));
    log.check(UPDATE, 0); // submission registers nothing
    let mut stream = channel.open_update_track_list(2).unwrap();
    log.check(DISPATCH, 1); // registration submits nothing
    counts(&mut stream, 0, 0, 0);
    for round in 0..3 {
        let id = if round == 0 { 99 } else { 42 };
        let mut request = first.take().unwrap_or_else(|| send(&mut channel, 42));
        timed_out(&mut request);
        if round == 2 {
            pin.release(TRACK_LIST_FAMILY);
            assert_eq!(request.wait(WAIT_MS).unwrap(), rejected_receipt());
            // Completion enqueued no metadata.
            assert_eq!(stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
        }
        pin.update(id, Accepted);
        assert_eq!(stream.receive(0).unwrap(), report(id, Accepted));
        if round < 2 {
            timed_out(&mut request); // even a matching ID cannot complete it
            pin.release(TRACK_LIST_FAMILY);
            assert_eq!(request.wait(WAIT_MS).unwrap(), rejected_receipt());
        }
        pin.update(id, RejectedExpired);
        assert_eq!(stream.receive(0).unwrap(), report(id, RejectedExpired));
        // Metadata cannot mutate the cached Rejected receipt.
        assert_eq!(request.wait(0).unwrap(), rejected_receipt());
        assert_eq!(stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
        request.close().unwrap(); // the stream remains usable
    }
    counts(&mut stream, 6, 0, 0);

    let mut request = send(&mut channel, 0);
    pin.update(42, Rejected);
    drop(pin);
    channel.close().unwrap();
    assert_eq!(stream.receive(0).unwrap(), report(42, Rejected));
    expect(&mut stream, ErrorKind::StreamStopped);
    stream.close().unwrap(); // does not cancel the pending request
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("library_unloaded", 0);
    timed_out(&mut request);
    let pin = Pin::loaded(); // the pending request alone retained the provider
    pin.release(TRACK_LIST_FAMILY);
    assert_eq!(request.wait(WAIT_MS).unwrap(), rejected_receipt());
    request.close().unwrap();
    wait_for_track_list_owners();
    log.check("channel_detached", 1);
    drop(pin);
    registrations(log, 0, 4);
    log.check("scheduling_enabled", 1);
    log.check_cleanup_order(true);
}

pub(super) fn run(scenario: &str, log: &Log) {
    let refusal = |fixture, kind, value| registration(fixture, kind, value, log);
    match scenario {
        "update-fidelity" => fidelity(log),
        "update-saturation" => saturation(log),
        "update-coexistence" => coexistence(log),
        "update-detach-retry" => detach_retry(log),
        "update-pending" => pending(false, log),
        "update-pending-failed" => pending(true, log),
        "update-independent" => independent(log),
        "update-fail" => refusal(
            "sched-update-fail",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::Fail),
        ),
        "update-not-supported" => refusal(
            "sched-update-not-supported",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotSupported),
        ),
        "update-not-implemented" => refusal(
            "sched-update-not-implemented",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotImplemented),
        ),
        "update-bad-pointer" => refusal(
            "sched-update-bad-pointer",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::BadPointer),
        ),
        "update-unknown" => refusal("sched-update-unknown", ErrorKind::ProviderFailed, None),
        "update-throw" => refusal("sched-update-throw", ErrorKind::ProviderException, None),
        _ => panic!("unexpected scenario: {scenario}"),
    }
}

scenarios! {
    update_sync_owned_after_unload => "update-fidelity",
    update_fifo_full_malformed_and_allocation => "update-saturation",
    update_four_families => "update-coexistence",
    update_direct_detach_retry => "update-detach-retry",
    update_matching_request_deferred_close => "update-pending",
    update_deferred_detach_failure => "update-pending-failed",
    update_independent_of_track_list_request => "update-independent",
    update_refusal_after_synchronous_delivery => "update-fail",
    update_registration_not_supported => "update-not-supported",
    update_registration_not_implemented => "update-not-implemented",
    update_registration_bad_pointer => "update-bad-pointer",
    update_registration_unknown => "update-unknown",
    update_registration_exception => "update-throw",
}
