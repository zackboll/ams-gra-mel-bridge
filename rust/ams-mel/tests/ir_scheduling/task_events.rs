//! Safe TaskEvents reception against the existing compiled mock. Native hooks
//! only inject deliveries, arm the snapshot failpoint, park admitted payload
//! copies and await deterministic barriers; they never touch Rust owners.
use super::*;

const EVENTS: &str = "scheduling_task_events_registered";
const CREATED: &str = "scheduling_sched_created_registered";
const UPDATE: &str = "scheduling_update_track_list_registered";
const ACK: &str = "scheduling_execute_task_ack_registration_attempted";
const EXECUTING: &str = "scheduling_task_executing_registration_attempted";
const PERFORMANCE: &str = "scheduling_scan_performance_registered";
const ABORT: &str = "scheduling_abort_task_exec";
const TRACK_LIST: &str = "scheduling_prioritized_track_list_sent";
/// Mock completion families of held AbortTask and PrioritizedTrackListCmd futures.
const ABORT_FAMILY: u32 = 15;
const TRACK_LIST_FAMILY: u32 = 19;
/// Native completion-owner probe family of TrackListRequest graphs.
const TRACK_LIST_PROBE: u32 = 12;
const WAIT_MS: u32 = 5_000;

const fn event(
    event_type: TaskEventType,
    scan_bar: u32,
    stop_number: u32,
    system_time_ns: i64,
    track_id: u32,
) -> TaskEvents {
    TaskEvents {
        event_type,
        scan_bar,
        stop_number,
        system_time_ns,
        track_id,
    }
}

/// The eight valid events every synchronous fixture delivers during
/// registration, one per EventType in published order: NotSet first, both
/// reserved values, unsigned extrema, signed time extrema, and times that
/// decrease after `i64::MAX`.
const SYNC: [TaskEvents; 8] = [
    event(TaskEventType::NotSet, 0, 0, i64::MIN, 0),
    event(TaskEventType::SlewStart, u32::MAX, 7, i64::MAX, u32::MAX),
    event(TaskEventType::ScanStart, 38, u32::MAX, -6, 0),
    event(TaskEventType::BreakScan, 57, 21, -9, u32::MAX),
    event(TaskEventType::Reserved11, 76, 28, -12, 0),
    event(TaskEventType::Reserved12, 95, 35, -15, u32::MAX),
    event(TaskEventType::AccelStart, 114, 42, -18, 0),
    event(TaskEventType::AccelComplete, 133, 49, -21, u32::MAX),
];
/// Injected after registration: a duplicate EventType with a time and
/// track ID that are out of order relative to SYNC.
const SECOND: TaskEvents = event(TaskEventType::Reserved11, 91, 8, -96, 2);

unsafe extern "C" {
    fn ams_mel_test_task_events_probe(
        stream: *mut ams_mel_sys::AmsMelIrSchedulingTaskEventsMetadata,
        operation: u32,
    ) -> i32;
    fn ams_mel_test_schedule_created_probe(
        stream: *mut ams_mel_sys::AmsMelIrSchedulingCreatedMetadata,
        operation: u32,
    ) -> i32;
}

/// Stream-independent probe operations only: 0 arms the next snapshot
/// allocation failure; 2/3/4 park, await and release an admitted payload
/// copy; 6 awaits physical cleanup waiting for that copy.
fn events_probe(operation: u32) {
    // SAFETY: test-facade-only hook; these operations ignore the stream pointer.
    assert_eq!(
        unsafe { ams_mel_test_task_events_probe(std::ptr::null_mut(), operation) },
        1
    );
}

fn created_probe(operation: u32) {
    // SAFETY: as above, for the independent SchedCreatedRep family.
    assert_eq!(
        unsafe { ams_mel_test_schedule_created_probe(std::ptr::null_mut(), operation) },
        1
    );
}

impl Pin {
    pub(super) fn event_raw(
        &self,
        kind: u32,
        bar: u32,
        stop: u32,
        time: i64,
        track: u32,
        null: bool,
    ) {
        // SAFETY: exact mock-only symbol/signature, while a live test DSO
        // reference and the provider's registered callback state exist.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_events_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(u32, u32, u32, i64, u32, i32) -> i32 =
                std::mem::transmute(symbol);
            assert_eq!(deliver(kind, bar, stop, time, track, i32::from(null)), 1);
        }
    }

    fn event(&self, value: TaskEvents) {
        self.event_raw(
            value.event_type as u32,
            value.scan_bar,
            value.stop_number,
            value.system_time_ns,
            value.track_id,
            false,
        );
    }

    fn clear_events_reentry(&self) {
        // SAFETY: the mock setter accepts a nullable function pointer; the
        // DSO is pinned and no registration is running.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_events_reentry".as_ptr());
            assert!(!symbol.is_null());
            let set: unsafe extern "C" fn(Option<extern "C" fn()>) = std::mem::transmute(symbol);
            set(None);
        }
    }

    /// Fresh deliveries to the four other implemented families, via their
    /// existing mock hooks. Each returns whether a callback was invoked.
    pub(super) fn other_families_deliver(&self) {
        // SAFETY: exact mock-only symbols/signatures; the DSO is pinned.
        unsafe {
            let ack = dlsym(self.0, c"mock_scheduling_ack_deliver".as_ptr());
            let rep = dlsym(self.0, c"mock_scheduling_events_republish_rep".as_ptr());
            let created = dlsym(self.0, c"mock_scheduling_created_deliver".as_ptr());
            let update = dlsym(self.0, c"mock_scheduling_update_deliver".as_ptr());
            assert!(!ack.is_null() && !rep.is_null() && !created.is_null() && !update.is_null());
            let ack: unsafe extern "C" fn(u32, u32, u32) -> i32 = std::mem::transmute(ack);
            let rep: unsafe extern "C" fn() -> i32 = std::mem::transmute(rep);
            let created: unsafe extern "C" fn(u32) -> i32 = std::mem::transmute(created);
            let update: unsafe extern "C" fn(u32, u32, i32) -> i32 = std::mem::transmute(update);
            assert_eq!(
                [ack(17, 18, 0), rep(), created(1), update(21, 2, 0)],
                [1; 4]
            );
        }
    }
}

fn open(fixture: &str, log: &Log) -> (Session, SchedulingChannel) {
    let session = Session::open(provider(), fixture, "").unwrap();
    let channel = session.open_scheduling_channel(&config()).unwrap();
    log.no_unexpected_scheduling_operations(None);
    (session, channel)
}

/// Exactly one TaskEvents attempt, the listed counts for other metadata
/// families and Scheduling commands (zero when omitted) and nothing else.
fn registrations(log: &Log, expected: &[(&str, usize)]) {
    let known = [
        EVENTS,
        CREATED,
        UPDATE,
        ACK,
        EXECUTING,
        PERFORMANCE,
        ABORT,
        TRACK_LIST,
    ];
    for name in known {
        let default = usize::from(name == EVENTS);
        let count = expected
            .iter()
            .find(|(event, _)| *event == name)
            .map_or(default, |(_, count)| *count);
        log.check(name, count);
    }
    for line in log
        .text()
        .lines()
        .filter(|line| line.starts_with("scheduling_"))
    {
        assert!(
            known.contains(&line)
                || !["_exec", "_sent", "_registered", "_registration_attempted"]
                    .iter()
                    .any(|suffix| line.ends_with(suffix)),
            "unexpected Scheduling operation: {line}"
        );
    }
}

/// The four other implemented families, each attempted once.
const OTHER_FAMILIES: [(&str, usize); 4] = [(CREATED, 1), (UPDATE, 1), (ACK, 1), (EXECUTING, 1)];

fn counts(stream: &mut TaskEventsStream, received: u64, dropped: u64, malformed: u64) {
    // Cross-crate annotation: both crates export the same concrete type.
    let expected: ams_mel_ir::TaskEventsCounters = TaskEventsCounters {
        events_received: received,
        events_dropped_queue_full: dropped,
        malformed_or_unsupported: malformed,
    };
    assert_eq!(stream.counters().unwrap(), expected);
}

fn expect_open_error(
    channel: &mut SchedulingChannel,
    capacity: usize,
    kind: ErrorKind,
    registration: Option<CommandReturn>,
) -> TaskEventsOpenError {
    let failure = channel.open_task_events(capacity).unwrap_err();
    assert_eq!(failure.error().kind(), &kind);
    assert_eq!(failure.registration(), registration);
    failure
}

fn one_shot(channel: &mut SchedulingChannel) {
    expect_open_error(channel, 1, ErrorKind::InvalidArgument, None);
}

fn expect(stream: &mut TaskEventsStream, kind: ErrorKind) {
    assert_eq!(stream.receive(0).unwrap_err().kind(), &kind);
}

fn fidelity(log: &Log) {
    let (session, mut channel) = open("sched-events-sync", log);
    expect_open_error(&mut channel, 0, ErrorKind::InvalidArgument, None);
    log.check(EVENTS, 0); // a local failure does not consume the one shot
    let pin = Pin::loaded();
    // Registration may reenter Scheduling capabilities on the calling thread.
    arm_reentry(
        &pin,
        c"mock_scheduling_events_reentry",
        channel.channel_view().unwrap(),
    );
    let mut stream: ams_mel_ir::TaskEventsStream = channel.open_task_events(8).unwrap();
    finish_reentry();
    pin.clear_events_reentry();
    one_shot(&mut channel);
    log.check("scheduling_enabled", 0); // Attached; no implicit Enable
                                        // Eight valid, then EventType 8, EventType u32::MAX and a null payload,
                                        // all synchronously during registration. Malformed input is counted even
                                        // though the eight valid events already filled the queue.
    counts(&mut stream, 11, 0, 3);
    events_probe(0); // arm one native snapshot allocation failure
    pin.event(SECOND); // full: dropped without allocating or evicting
    counts(&mut stream, 12, 1, 3);
    let first = stream.receive(0).unwrap();
    pin.event(SECOND); // admitted; the still-armed allocation fails
    counts(&mut stream, 13, 1, 4);
    pin.event(SECOND); // recovery: duplicate type, non-monotonic time and ID
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    // No external dlopen reference: queued copies outlive the provider DSO.
    log.check_cleanup_order(false);
    assert!(stream.is_open());
    counts(&mut stream, 15, 1, 4); // late destructor delivery is counted only
    let rest: Vec<_> = (0..8).map(|_| stream.receive(0).unwrap()).collect();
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
    // Every report is a complete owned copy, valid after provider unload.
    let first: ams_mel_ir::TaskEvents = first;
    assert_eq!(first, SYNC[0]);
    assert_eq!(rest[..7], SYNC[1..]);
    assert_eq!(rest[7], SECOND);
    registrations(log, &[]);
}

fn saturation(log: &Log) {
    let (session, mut channel) = open("sched-events-saturate", log);
    channel.enable().unwrap();
    let mut stream = channel.open_task_events(1).unwrap();
    counts(&mut stream, 0, 0, 0);
    expect(&mut stream, ErrorKind::Timeout);
    assert_eq!(stream.receive(2).unwrap_err().kind(), &ErrorKind::Timeout);
    let pin = Pin::loaded();
    pin.event(SECOND);
    events_probe(0);
    pin.event(SYNC[3]); // valid but dropped while full
    pin.event_raw(8, 0, 0, 0, 0, false); // unknown EventType
    pin.event_raw(0, 0, 0, 0, 0, true); // null payload
    counts(&mut stream, 4, 1, 2);
    assert_eq!(stream.receive(0).unwrap(), SECOND);
    // Neither the full queue nor malformed input consumed the failpoint; the
    // admitted copy fails as a whole and no partial event is queued.
    pin.event(SYNC[1]);
    counts(&mut stream, 5, 1, 3);
    assert_eq!(stream.receive(1).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.event(SYNC[1]); // recovery after native allocation failure
    assert_eq!(stream.receive(0).unwrap(), SYNC[1]);
    counts(&mut stream, 6, 1, 3);
    stream.close().unwrap();
    pin.event(SYNC[2]); // still registered at the provider; nothing to observe
    one_shot(&mut channel);
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    registrations(log, &[]);
    log.check_cleanup_order(true);
}

/// All five implemented Scheduling metadata families on one owner, with
/// independent attempts, capacities, counters and closure.
fn coexistence(log: &Log) {
    let (session, mut channel) = open("sched-both-all-events", log);
    let mut events = channel.open_task_events(1).unwrap();
    for other in [CREATED, UPDATE, ACK, EXECUTING, PERFORMANCE] {
        log.check(other, 0); // TaskEvents registration attempts nothing else
    }
    counts(&mut events, 8, 7, 0);
    let mut ack = channel.open_execute_task_ack(1).unwrap();
    let mut executing = channel.open_task_executing(2).unwrap();
    let mut created = channel.open_schedule_created(3).unwrap();
    let mut update = channel.open_update_track_list(4).unwrap();
    counts(&mut events, 8, 7, 0); // other registrations synthesize no TaskEvents
    let ack_counts = |received| ExecuteTaskAckCounters {
        events_received: received,
        events_dropped_queue_full: 3,
        malformed_or_unsupported: 0,
    };
    let executing_counts = |received| TaskExecutingCounters {
        events_received: received,
        events_dropped_queue_full: 2,
        malformed_or_unsupported: 0,
    };
    let created_counts = |received| ScheduleCreatedCounters {
        events_received: received,
        events_dropped_queue_full: 0,
        malformed_or_unsupported: 0,
    };
    let update_counts = |received| UpdateTrackListCounters {
        events_received: received,
        events_dropped_queue_full: 0,
        malformed_or_unsupported: 0,
    };
    let others = |ack: &mut ExecuteTaskAckStream,
                  executing: &mut TaskExecutingStream,
                  created: &mut ScheduleCreatedStream,
                  update: &mut UpdateTrackListStream,
                  fresh: u64| {
        assert_eq!(ack.counters().unwrap(), ack_counts(4 + fresh));
        assert_eq!(executing.counters().unwrap(), executing_counts(4 + fresh));
        assert_eq!(created.counters().unwrap(), created_counts(3 + fresh));
        assert_eq!(update.counters().unwrap(), update_counts(4 + fresh));
    };
    others(&mut ack, &mut executing, &mut created, &mut update, 0);
    assert_eq!(events.receive(0).unwrap(), SYNC[0]);
    let pin = Pin::loaded();
    pin.event(SECOND);
    counts(&mut events, 9, 7, 0);
    events.close().unwrap(); // discards its one unread event only
    pin.event(SYNC[7]); // still registered; reaches no other family
    one_shot(&mut channel);
    others(&mut ack, &mut executing, &mut created, &mut update, 0);
    assert!(ack.receive(0).is_ok());
    for _ in 0..2 {
        assert!(executing.receive(0).is_ok());
    }
    for _ in 0..3 {
        assert!(created.receive(0).is_ok());
    }
    for _ in 0..4 {
        assert!(update.receive(0).is_ok());
    }
    // Fresh data still reaches the four other families after TaskEvents closed.
    pin.other_families_deliver();
    others(&mut ack, &mut executing, &mut created, &mut update, 1);
    ack.close().unwrap();
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    assert!(executing.receive(0).is_ok());
    assert!(created.receive(0).is_ok());
    assert!(update.receive(0).is_ok());
    for kind in [
        executing.receive(0).unwrap_err().kind().clone(),
        created.receive(0).unwrap_err().kind().clone(),
        update.receive(0).unwrap_err().kind().clone(),
    ] {
        assert_eq!(kind, ErrorKind::StreamStopped);
    }
    executing.close().unwrap();
    created.close().unwrap();
    update.close().unwrap();
    expect(&mut events, ErrorKind::ProviderFailed); // closed locally
    registrations(log, &OTHER_FAMILIES);
    log.check_cleanup_order(false);
}

/// Parent-first Scheduling Close with admitted SchedCreatedRep and TaskEvents
/// payload copies parked inside provider-owned threads. The typed channel is
/// not `Send`, so this thread closes it while an observer drives the native
/// barriers; the observer touches no Rust owner and no environment.
fn drain(log: &Log) {
    let (session, mut channel) = open("sched-both-events-drain", log);
    let mut ack = channel.open_execute_task_ack(1).unwrap();
    let mut executing = channel.open_task_executing(1).unwrap();
    let mut update = channel.open_update_track_list(1).unwrap();
    created_probe(2);
    let mut created = channel.open_schedule_created(1).unwrap();
    created_probe(3); // its provider producer is parked inside an admitted copy
    events_probe(2);
    let mut events = channel.open_task_events(1).unwrap();
    events_probe(3);
    session.close().unwrap(); // no Pin: only the channel retains the provider
    let path = log.0.join("events");
    let observer = std::thread::spawn(move || {
        let count = |event: &str| {
            fs::read_to_string(&path)
                .unwrap_or_default()
                .lines()
                .filter(|line| *line == event)
                .count()
        };
        created_probe(6); // cleanup is waiting for the SchedCreatedRep copy
        let while_created = count("channel_detached");
        created_probe(4);
        events_probe(6); // then for the TaskEvents copy, still before detach
        let while_events = (
            count("channel_detached"),
            count("task_events_producer_returned"),
        );
        events_probe(4);
        (while_created, while_events)
    });
    channel.close().unwrap();
    assert_eq!(observer.join().unwrap(), (0, (0, 0)));
    log.check("created_producer_returned", 1);
    log.check("task_events_producer_returned", 1);
    log.check_cleanup_order(false);
    // The admitted copy finished after stop and was never queued; the late
    // destructor delivery is counted only.
    counts(&mut events, 2, 0, 0);
    expect(&mut events, ErrorKind::StreamStopped);
    for kind in [
        ack.receive(0).unwrap_err().kind().clone(),
        executing.receive(0).unwrap_err().kind().clone(),
        created.receive(0).unwrap_err().kind().clone(),
        update.receive(0).unwrap_err().kind().clone(),
    ] {
        assert_eq!(kind, ErrorKind::StreamStopped);
    }
    for result in [
        ack.close(),
        executing.close(),
        created.close(),
        update.close(),
        events.close(),
    ] {
        result.unwrap();
    }
    registrations(log, &OTHER_FAMILIES);
}

fn registration(fixture: &str, kind: ErrorKind, value: Option<CommandReturn>, log: &Log) {
    let (session, mut channel) = open(fixture, log);
    let failure = expect_open_error(&mut channel, 1, kind, value);
    // The optional-callback refusal stays distinguishable from the others.
    assert_eq!(
        failure.registration() == Some(CommandReturn::NotSupported),
        fixture == "sched-events-not-supported"
    );
    assert!(failure.to_string().contains("TaskEvents registration"));
    // The provider retained its callback; nothing is queued for Rust.
    let pin = Pin::loaded();
    pin.event(SECOND);
    drop(pin);
    one_shot(&mut channel);
    // A refused registration leaves the owner usable.
    channel.capabilities().unwrap();
    channel.enable().unwrap();
    if value == Some(CommandReturn::NotSupported) {
        let mut view = channel.channel_view().unwrap();
        let mut keepalive = view.send_keepalive().unwrap();
        assert_eq!(
            keepalive.wait(WAIT_MS).unwrap(),
            ReturnResult::Completed {
                value: CommandReturn::Success
            }
        );
        keepalive.close().unwrap();
        // A terminal result can precede retirement of the native worker's
        // final owner. Wait before closing the parents and exiting the child.
        wait_for_return_cleanup();
        view.close().unwrap();
    }
    channel.close().unwrap();
    session.close().unwrap();
    registrations(log, &[]);
    log.check_cleanup_order(true);
}

/// A provider without the optional callback at all (another family's
/// fixture) refuses with its own NotSupported, exactly once.
fn absent(log: &Log) {
    let (session, mut channel) = open("sched-update-sync", log);
    expect_open_error(
        &mut channel,
        1,
        ErrorKind::ProviderFailed,
        Some(CommandReturn::NotSupported),
    );
    one_shot(&mut channel);
    channel.close().unwrap();
    session.close().unwrap();
    registrations(log, &[]);
    log.check_cleanup_order(false);
}

fn detach_retry(log: &Log) {
    let (session, mut channel) = open("sched-events-detach-fail", log);
    let mut stream = channel.open_task_events(2).unwrap();
    counts(&mut stream, 8, 6, 0);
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
    pin.event(SECOND); // counted, never queued after failed cleanup
    drop(pin);
    assert_eq!(stream.receive(0).unwrap(), SYNC[0]);
    assert_eq!(stream.receive(0).unwrap(), SYNC[1]);
    expect(&mut stream, ErrorKind::ProviderFailed);
    channel.close().unwrap();
    counts(&mut stream, 10, 6, 0); // plus the late destructor delivery
    stream.close().unwrap();
    registrations(log, &[]);
    log.check_cleanup_order(false);
}

/// Deferred physical cleanup behind a pending CommsTest request, including
/// a failed detach. Matching identifiers correlate nothing.
fn pending(fails: bool, log: &Log) {
    let fixture = if fails {
        "sched-events-detach-fail"
    } else {
        "sched-events-sync"
    };
    let (session, mut channel) = open(fixture, log);
    channel.enable().unwrap();
    let mut stream = channel.open_task_events(8).unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut request = view.submit_comms_test(IDS).unwrap();
    assert_eq!(stream.receive(0).unwrap(), SYNC[0]);
    let pin = Pin::loaded();
    let matching = event(TaskEventType::ScanStart, 1, 2, -3, IDS.command_id);
    pin.event(matching);
    drop(pin);
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);

    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("channel_detach_failed", 0);
    log.check("library_unloaded", 0);
    let drained: Vec<_> = (1..8).map(|_| stream.receive(0).unwrap()).collect();
    assert_eq!(drained, SYNC[1..]);
    assert_eq!(stream.receive(0).unwrap(), matching); // drained after stop
    expect(&mut stream, ErrorKind::StreamStopped);
    let pin = Pin::loaded();
    pin.event(SECOND); // counted, never queued after stop
                       // sched-events-sync adds two unknown EventTypes and a null payload.
    let (received, malformed) = if fails { (10, 0) } else { (13, 3) };
    counts(&mut stream, received, 0, malformed);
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
        counts(&mut stream, received, 0, malformed);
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
        counts(&mut stream, received + 1, 0, malformed); // destructor only
        expect(&mut stream, ErrorKind::StreamStopped);
    }
    drop(stream);
    registrations(log, &[]);
}

fn wait_for_track_list_owners() {
    let mut observed = 0;
    // SAFETY: test-only handshake; drain TrackList final-owner notifications.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(TRACK_LIST_PROBE, 0, 0, &mut observed) },
        1
    );
}

/// TaskEvents registration and delivery neither submit, complete, nor cancel
/// Scheduling requests, and request completion enqueues no TaskEvents.
fn commands(log: &Log) {
    let (session, mut channel) = open("sched-events-commands", log);
    channel.enable().unwrap();
    let pin = Pin::loaded();
    let info = SchedulingTaskInfo {
        system_time_ns: -1,
        request_id: 42,
        action: TaskListAction::Normal,
        precedence_within_priority: 0,
        priority: 0,
    };
    let mut abort = channel.exec_abort(&info).unwrap();
    let list = SchedulingPrioritizedTrackListCommand {
        command_id: 42,
        ..Default::default()
    };
    let mut tracks = channel.send_prioritized_tracks(&list).unwrap();
    log.check(EVENTS, 0); // submission registers nothing
    let mut stream = channel.open_task_events(2).unwrap();
    log.check(ABORT, 1); // registration submits nothing
    log.check(TRACK_LIST, 1);
    counts(&mut stream, 0, 0, 0);
    let matching = event(TaskEventType::AccelComplete, 19, 20, -88, 42);
    pin.event(matching);
    assert_eq!(stream.receive(0).unwrap(), matching);
    // A matching track ID completes nothing.
    assert_eq!(abort.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(tracks.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(ABORT_FAMILY);
    assert_eq!(
        abort.wait(WAIT_MS).unwrap(),
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    abort.close().unwrap();
    pin.release(TRACK_LIST_FAMILY);
    assert_eq!(
        tracks.wait(WAIT_MS).unwrap(),
        TrackListResult::Completed {
            response: TrackListResponse::Accepted
        }
    );
    tracks.close().unwrap();
    expect(&mut stream, ErrorKind::Timeout); // completion enqueued nothing
    counts(&mut stream, 1, 0, 0);

    // An independently pending request retains the provider after both closes.
    let mut pending = channel.send_prioritized_tracks(&list).unwrap();
    stream.close().unwrap(); // does not cancel the pending request
    assert_eq!(pending.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    drop(pin);
    channel.close().unwrap();
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("library_unloaded", 0);
    let pin = Pin::loaded(); // the pending request alone retained the provider
    pin.release(TRACK_LIST_FAMILY);
    assert_eq!(
        pending.wait(WAIT_MS).unwrap(),
        TrackListResult::Completed {
            response: TrackListResponse::Accepted
        }
    );
    pending.close().unwrap();
    wait_for_track_list_owners();
    log.check("channel_detached", 1);
    drop(pin);
    registrations(log, &[(ABORT, 1), (TRACK_LIST, 2)]);
    log.check_cleanup_order(true);
}

pub(super) fn run(scenario: &str, log: &Log) {
    let refusal = |fixture, kind, value| registration(fixture, kind, value, log);
    match scenario {
        "events-fidelity" => fidelity(log),
        "events-saturation" => saturation(log),
        "events-coexistence" => coexistence(log),
        "events-drain" => drain(log),
        "events-detach-retry" => detach_retry(log),
        "events-pending" => pending(false, log),
        "events-pending-failed" => pending(true, log),
        "events-commands" => commands(log),
        "events-absent" => absent(log),
        "events-fail" => refusal(
            "sched-events-fail",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::Fail),
        ),
        "events-not-supported" => refusal(
            "sched-events-not-supported",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotSupported),
        ),
        "events-not-implemented" => refusal(
            "sched-events-not-implemented",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotImplemented),
        ),
        "events-bad-pointer" => refusal(
            "sched-events-bad-pointer",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::BadPointer),
        ),
        "events-unknown" => refusal("sched-events-unknown", ErrorKind::ProviderFailed, None),
        "events-throw" => refusal("sched-events-throw", ErrorKind::ProviderException, None),
        _ => panic!("unexpected scenario: {scenario}"),
    }
}

scenarios! {
    events_sync_owned_after_unload => "events-fidelity",
    events_fifo_full_malformed_and_allocation => "events-saturation",
    events_five_families => "events-coexistence",
    events_parent_first_close_drains_admitted_copies => "events-drain",
    events_direct_detach_retry => "events-detach-retry",
    events_matching_request_deferred_close => "events-pending",
    events_deferred_detach_failure => "events-pending-failed",
    events_independent_of_scheduling_requests => "events-commands",
    events_callback_not_offered => "events-absent",
    events_refusal_after_synchronous_delivery => "events-fail",
    events_registration_not_supported => "events-not-supported",
    events_registration_not_implemented => "events-not-implemented",
    events_registration_bad_pointer => "events-bad-pointer",
    events_registration_unknown => "events-unknown",
    events_registration_exception => "events-throw",
}
