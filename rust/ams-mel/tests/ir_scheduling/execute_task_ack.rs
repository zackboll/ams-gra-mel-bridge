//! Compiled-mock `ExecuteTaskAck` reception through public safe Rust. Each
//! scenario runs in its own child process. The only environment change is the
//! lifetime log, set before any native thread exists (NATIVE-QA-001-R1).
use super::*;

const REGISTERED: &str = "scheduling_execute_task_ack_registration_attempted";
const INELIGIBLE: &str = "Scheduling owner is not eligible or ExecuteTaskAck was already attempted";
/// Upstream defaults, both extrema, high bits, then unequal values, in the
/// order the synchronous fixtures deliver them during registration.
const SYNC: [(u32, u32); 4] = [
    (0, 0),
    (u32::MAX, u32::MAX),
    (0x8000_0000, 0x8000_0001),
    (7, 0xffff_fff0),
];

unsafe extern "C" {
    fn ams_mel_test_scheduling_execute_task_ack_probe(operation: u32, value: usize) -> i32;
}

fn probe(operation: u32, value: usize) -> i32 {
    // SAFETY: test-facade-only probe with an exact scalar signature.
    unsafe { ams_mel_test_scheduling_execute_task_ack_probe(operation, value) }
}

fn ack(command_id: u32, request_id: u32) -> ExecuteTaskAck {
    // Cross-crate annotation: both crates export the same concrete type.
    let value: ams_mel_ir::ExecuteTaskAck = ExecuteTaskAck {
        command_id,
        request_id,
    };
    value
}

fn counters(received: u64, dropped: u64, malformed: u64) -> ExecuteTaskAckCounters {
    ExecuteTaskAckCounters {
        events_received: received,
        events_dropped_queue_full: dropped,
        malformed_or_unsupported: malformed,
    }
}

impl Pin {
    /// Invokes the provider's registered callback on this thread. Mode 1
    /// delivers a null payload. Returns false when nothing is registered.
    fn deliver(&self, command_id: u32, request_id: u32, mode: u32) -> bool {
        // SAFETY: exact mock-only hook signature; the DSO is pinned.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_ack_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(u32, u32, u32) -> i32 = std::mem::transmute(symbol);
            deliver(command_id, request_id, mode) == 1
        }
    }

    fn ack_registrations(&self) -> u32 {
        self.count(c"mock_scheduling_ack_registrations")
    }

    /// Neither another metadata family nor any task operation was reached.
    fn only_ack_registered(&self, attempts: u32) {
        assert_eq!(self.ack_registrations(), attempts);
        for name in [
            c"mock_scheduling_specific_calls",
            c"mock_scheduling_rep_registrations",
            c"mock_scheduling_abort_calls",
            c"mock_scheduling_scan_calls",
            c"mock_scheduling_stare_calls",
            c"mock_scheduling_track_calls",
            c"mock_prioritized_calls",
        ] {
            assert_eq!(self.count(name), 0, "{name:?}");
        }
    }
}

fn open(scenario: &str, limit: u32) -> (Session, SchedulingChannel, Pin) {
    let session = Session::open_with_options(
        provider(),
        scenario,
        "",
        SessionOptions {
            max_async_requests: limit,
        },
    )
    .unwrap();
    let channel = session.open_scheduling_channel(&config()).unwrap();
    (session, channel, Pin::loaded())
}

fn open_stream(channel: &mut SchedulingChannel, capacity: usize) -> ExecuteTaskAckStream {
    let stream: Result<ams_mel_ir::ExecuteTaskAckStream, ams_mel_ir::ExecuteTaskAckOpenError> =
        channel.open_execute_task_ack(capacity);
    stream.unwrap()
}

fn next(stream: &mut ExecuteTaskAckStream, expected: (u32, u32)) {
    assert_eq!(stream.receive(0).unwrap(), ack(expected.0, expected.1));
}

fn status(stream: &mut ExecuteTaskAckStream, timeout_ms: u32, kind: ErrorKind) {
    assert_eq!(stream.receive(timeout_ms).unwrap_err().kind(), &kind);
}

fn refused(channel: &mut SchedulingChannel) {
    let error = channel.open_execute_task_ack(4).unwrap_err();
    assert_eq!(error.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(error.error().diagnostic(), Some(INELIGIBLE));
    assert_eq!(error.registration(), None);
}

/// Releases the pin, then checks that only ExecuteTaskAck registration (and
/// no task operation) appears, and the expected unload outcome.
fn finish(log: &Log, pin: Pin, attempts: u32, retained: bool) {
    pin.only_ack_registered(attempts);
    drop(pin);
    log.check(REGISTERED, attempts as usize);
    log.no_unexpected_scheduling_operations(Some(REGISTERED));
    log.check("library_unloaded", usize::from(!retained));
}

/// Every value class survives the provider overwriting and destroying its
/// payload, and every owned value outlives stream, channel, Session and unload.
fn fidelity(log: &Log) {
    const VALUES: [(u32, u32); 10] = [
        (0, 0),
        (u32::MAX, u32::MAX),
        (0x8000_0000, 1),
        (1, 0x8000_0000),
        (0x0001_0000, 0x0000_ffff),
        (0x1234_5678, 0x9abc_def0),
        (0x1234_5678, 0x9abc_def0),
        (0x9abc_def0, 0x1234_5678),
        (0, u32::MAX),
        (7, 7),
    ];
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    let mut stream = open_stream(&mut channel, VALUES.len());
    log.check("scheduling_enabled", 0);
    assert_eq!(stream.counters().unwrap(), counters(0, 0, 0));
    status(&mut stream, 0, ErrorKind::Timeout);
    for (command_id, request_id) in VALUES {
        assert!(pin.deliver(command_id, request_id, 0));
    }
    let received: Vec<ExecuteTaskAck> = VALUES.iter().map(|_| stream.receive(0).unwrap()).collect();
    status(&mut stream, 0, ErrorKind::Timeout);
    assert_eq!(stream.counters().unwrap(), counters(10, 0, 0));
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
    let expected: Vec<_> = VALUES.iter().map(|&(c, r)| ack(c, r)).collect();
    assert_eq!(received, expected, "owned after provider unload");
}

/// Attached registration does not Enable; synchronous delivery during
/// registration is queued in order; the one-shot survives Enable.
fn attached_sync(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-sync", 4);
    let mut stream = open_stream(&mut channel, 8);
    log.check("scheduling_execute_task_ack_sync_delivered", 1);
    log.check("scheduling_enabled", 0);
    assert_eq!(stream.counters().unwrap(), counters(4, 0, 0));
    refused(&mut channel);
    channel.enable().unwrap();
    refused(&mut channel);
    for ids in SYNC {
        next(&mut stream, ids);
    }
    assert!(pin.deliver(0xdead_beef, 0x00c0_ffee, 0));
    next(&mut stream, (0xdead_beef, 0x00c0_ffee));
    // Snapshots never reset the counters.
    assert_eq!(stream.counters().unwrap(), counters(5, 0, 0));
    assert_eq!(stream.counters().unwrap(), counters(5, 0, 0));
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    log.check("scheduling_disabled", 1);
    finish(log, pin, 1, false);
}

fn enabled(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    channel.enable().unwrap();
    let mut stream = open_stream(&mut channel, 2);
    assert!(pin.deliver(1, u32::MAX, 0));
    next(&mut stream, (1, u32::MAX));
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
}

/// Failed and Closed owners are refused before the provider is reached, and a
/// zero capacity fails locally without consuming the one-shot.
fn eligibility(log: &Log) {
    let (session, mut channel, pin) = open("sched-enable-fail", 4);
    let error = channel.open_execute_task_ack(0).unwrap_err();
    assert_eq!(error.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(error.registration(), None);
    assert_eq!(
        channel.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    refused(&mut channel);
    channel.close().unwrap();
    let error = channel.open_execute_task_ack(4).unwrap_err();
    assert_eq!(error.error().kind(), &ErrorKind::ProviderFailed);
    assert_eq!(
        error.error().diagnostic(),
        Some("IR Scheduling channel is closed")
    );
    assert_eq!(error.registration(), None);
    session.close().unwrap();
    finish(log, pin, 0, false);
}

/// Zero capacity consumes nothing; the first real attempt still succeeds.
/// Closing the stream does not restore eligibility or disable the channel.
fn one_shot(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    for _ in 0..3 {
        let error = channel.open_execute_task_ack(0).unwrap_err();
        assert_eq!(error.error().kind(), &ErrorKind::InvalidArgument);
    }
    assert_eq!(pin.ack_registrations(), 0);
    let mut stream = open_stream(&mut channel, 1);
    channel.enable().unwrap();
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    status(&mut stream, 0, ErrorKind::ProviderFailed);
    refused(&mut channel);
    log.check("scheduling_disabled", 0);
    channel.capabilities().unwrap();
    drop(stream);
    channel.close().unwrap();
    session.close().unwrap();
    log.check("scheduling_disabled", 1);
    finish(log, pin, 1, false);
}

/// Each provider outcome consumes the one-shot, publishes no stream, keeps the
/// actual Return separately from the error, and leaves the owner usable.
fn registration(case: &str, log: &Log) {
    let (scenario, kind, returned, diagnostic) = match case {
        "not-supported" => (
            "sched-basic",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotSupported),
            "provider does not support ExecuteTaskAck callback",
        ),
        "not-supported-explicit" => (
            "sched-ack-register-not-supported",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotSupported),
            "provider does not support ExecuteTaskAck callback",
        ),
        "fail" => (
            "sched-ack-register-fail",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::Fail),
            "ExecuteTaskAck callback registration failed",
        ),
        "not-implemented" => (
            "sched-ack-register-not-implemented",
            ErrorKind::ProviderFailed,
            Some(CommandReturn::NotImplemented),
            "ExecuteTaskAck callback registration failed",
        ),
        "unknown" => (
            "sched-ack-register-unknown",
            ErrorKind::ProviderFailed,
            None,
            "provider returned an unknown ExecuteTaskAck registration result",
        ),
        "throw" => (
            "sched-ack-register-throw",
            ErrorKind::ProviderException,
            None,
            "provider exception during ExecuteTaskAck registration",
        ),
        _ => unreachable!("{case}"),
    };
    let (session, mut channel, pin) = open(scenario, 4);
    let error: ams_mel_ir::ExecuteTaskAckOpenError = channel.open_execute_task_ack(4).unwrap_err();
    assert_eq!(error.error().kind(), &kind);
    assert_eq!(error.error().diagnostic(), Some(diagnostic));
    assert_eq!(error.registration(), returned);
    assert!(std::error::Error::source(&error).is_some());
    assert_eq!(pin.ack_registrations(), 1);
    refused(&mut channel);
    // A provider still holding the callback never makes anything consumable.
    let _ = pin.deliver(5, 6, 0);
    channel.enable().unwrap();
    channel.capabilities().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
}

/// Capacity one: DROP-INCOMING keeps the queued entry, null payloads count as
/// malformed even while full, a full queue allocates no snapshot, and one
/// snapshot allocation failure rejects a whole event before recovery.
fn capacity_one(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    let mut stream = open_stream(&mut channel, 1);
    assert!(pin.deliver(0x1000_0001, 0x2000_0002, 0));
    let copies = probe(4, 0);
    assert_eq!(probe(5, 1), 1); // arm one snapshot allocation failure
    assert!(pin.deliver(0x3000_0003, 0x4000_0004, 0)); // full: dropped
    assert!(pin.deliver(0, 0, 1)); // null while full: malformed
    assert!(pin.deliver(u32::MAX, u32::MAX, 0)); // full: dropped
    assert_eq!(stream.counters().unwrap(), counters(4, 2, 1));
    assert_eq!(
        (probe(6, 0), probe(4, 0)),
        (1, copies),
        "no full-queue copy"
    );
    next(&mut stream, (0x1000_0001, 0x2000_0002));
    assert!(pin.deliver(0, 0, 1)); // null while empty
    assert!(pin.deliver(0x5000_0005, 0x6000_0006, 0)); // allocation fails
    assert_eq!((probe(6, 0), probe(4, 0)), (0, copies + 1));
    assert_eq!(stream.counters().unwrap(), counters(6, 2, 3));
    status(&mut stream, 0, ErrorKind::Timeout);
    assert!(pin.deliver(0x5000_0005, 0x6000_0006, 0)); // recovered
    next(&mut stream, (0x5000_0005, 0x6000_0006));
    // A finite timeout is not cancellation: the stream stays usable.
    status(&mut stream, 20, ErrorKind::Timeout);
    assert!(stream.is_open());
    assert!(pin.deliver(9, 10, 0));
    next(&mut stream, (9, 10));
    assert_eq!(stream.counters().unwrap(), counters(8, 2, 3));
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
}

/// A multi-entry queue preserves FIFO order and drops only the excess.
fn fifo(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    let mut stream = open_stream(&mut channel, 3);
    for tag in 40..45 {
        assert!(pin.deliver(tag, 0x8000_0000 | tag, 0));
    }
    assert_eq!(stream.counters().unwrap(), counters(5, 2, 0));
    for tag in 40..43 {
        next(&mut stream, (tag, 0x8000_0000 | tag));
    }
    status(&mut stream, 0, ErrorKind::Timeout);
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
}

/// Scheduling Close stops admission: queued payloads drain after channel and
/// Session closure, then StreamStopped; counters stay readable.
fn drain_after_close(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-sync", 4);
    let mut stream = open_stream(&mut channel, 8);
    channel.enable().unwrap();
    channel.close().unwrap();
    log.check("scheduling_channel_destroyed", 1);
    session.close().unwrap();
    log.check("control_destroyed", 1);
    assert!(!pin.deliver(1, 2, 0), "the provider callback is gone");
    assert_eq!(stream.counters().unwrap(), counters(4, 0, 0));
    for ids in SYNC {
        next(&mut stream, ids);
    }
    status(&mut stream, 0, ErrorKind::StreamStopped);
    status(&mut stream, 10, ErrorKind::StreamStopped);
    assert_eq!(stream.counters().unwrap(), counters(4, 0, 0));
    stream.close().unwrap();
    finish(log, pin, 1, false);
}

/// Stream Close first: consumption ends only. The Scheduling owner stays
/// usable and Enabled, the retained callback never enqueues, and the
/// provider's late callback during destruction returns before unload.
fn stream_first(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-late-closed", 4);
    let mut stream = open_stream(&mut channel, 8);
    channel.enable().unwrap();
    let first = stream.receive(0).unwrap();
    stream.close().unwrap();
    assert!(
        pin.deliver(9, 10, 0),
        "still registered: no unregister exists"
    );
    log.check("scheduling_disabled", 0);
    log.check("channel_detached", 0);
    channel.capabilities().unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut keepalive = view.send_keepalive().unwrap();
    pin.release(1);
    assert_eq!(
        keepalive.wait(15_000).unwrap(),
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    keepalive.close().unwrap();
    wait_for_return_cleanup();
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
    log.check("late_ack_callback_returned", 1);
    let text = log.text();
    let position = |event: &str| {
        text.find(event)
            .unwrap_or_else(|| panic!("{event}\n{text}"))
    };
    assert!(position("late_ack_callback_returned") < position("scheduling_channel_destroyed"));
    assert!(position("scheduling_channel_destroyed") < position("library_unloaded"));
    assert_eq!(first, ack(0, 0), "owned after unload");
}

/// Session Close alone leaves the Scheduling owner and reception usable; the
/// later Scheduling Close destroys the channel before the Control.
fn session_first(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    let mut stream = open_stream(&mut channel, 4);
    session.close().unwrap();
    log.check("control_destroyed", 0);
    assert!(pin.deliver(0xcafe_f00d, 0xbeef, 0));
    next(&mut stream, (0xcafe_f00d, 0xbeef));
    channel.enable().unwrap();
    channel.close().unwrap();
    status(&mut stream, 0, ErrorKind::StreamStopped);
    assert_eq!(stream.counters().unwrap(), counters(1, 0, 0));
    drop(stream); // Drop releases the stream after its parent is gone.
    finish(log, pin, 1, false);
    log.check_cleanup_order(true);
}

/// Late callback with the stream still open: counted while consumption is
/// stopped, never queued; earlier payloads still drain.
fn late(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-late", 4);
    let mut stream = open_stream(&mut channel, 8);
    channel.close().unwrap();
    log.check("late_ack_callback_returned", 1);
    assert_eq!(stream.counters().unwrap(), counters(5, 0, 0));
    for ids in SYNC {
        next(&mut stream, ids);
    }
    status(&mut stream, 0, ErrorKind::StreamStopped);
    session.close().unwrap();
    stream.close().unwrap();
    finish(log, pin, 1, false);
}

/// Failed detach: the owner is retained for retry, queued payloads drain,
/// then ProviderFailed; the retried Close completes teardown and unload.
fn detach_failure(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-detach-fail", 4);
    let mut stream = open_stream(&mut channel, 4);
    let error = channel.close().unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
    assert!(channel.is_open());
    log.check("scheduling_channel_destroyed", 0);
    next(&mut stream, (0x1111_1111, 0x2222_2222));
    next(&mut stream, (0x3333_3333, 0x4444_4444));
    let error = stream.receive(10).unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(
        error.diagnostic(),
        Some("Scheduling channel cleanup failed; ExecuteTaskAck owner failed")
    );
    assert!(pin.deliver(5, 6, 0));
    assert_eq!(stream.counters().unwrap(), counters(3, 0, 0));
    session.close().unwrap();
    log.check("control_destroyed", 0);
    log.check("library_unloaded", 0);
    channel.close().unwrap();
    log.check("scheduling_channel_destroyed", 1);
    status(&mut stream, 0, ErrorKind::ProviderFailed);
    stream.close().unwrap();
    finish(log, pin, 1, false);
}

/// An admitted common request defers physical teardown. Scheduling Close
/// still stops consumption at once; a held callback is counted, never queued.
/// After deferred detach failure the whole graph (and DSO) stays retained.
fn pending(detach_fails: bool, log: &Log) {
    let scenario = if detach_fails {
        "sched-ack-deferred-detach-fail"
    } else {
        "sched-ack-basic"
    };
    let (session, mut channel, pin) = open(scenario, 1);
    channel.enable().unwrap();
    let mut stream = open_stream(&mut channel, 4);
    let mut view = channel.channel_view().unwrap();
    let mut keepalive = view.send_keepalive().unwrap();
    assert!(pin.deliver(0xabc, 0xdef, 0));
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    for event in [
        "scheduling_disabled",
        "channel_detached",
        "control_destroyed",
    ] {
        log.check(event, 0);
    }
    next(&mut stream, (0xabc, 0xdef));
    status(&mut stream, 0, ErrorKind::StreamStopped);
    assert!(
        pin.deliver(0x123, 0x456, 0),
        "provider still holds the callback"
    );
    assert_eq!(stream.counters().unwrap(), counters(2, 0, 0));
    status(&mut stream, 0, ErrorKind::StreamStopped);
    // Neither metadata reception nor timeout completes or cancels the request.
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(1);
    let outcome = keepalive.wait(15_000);
    keepalive.close().unwrap();
    wait_for_return_cleanup();
    if detach_fails {
        assert_eq!(outcome.unwrap_err().kind(), &ErrorKind::ProviderFailed);
        log.check("channel_detach_failed", 1);
        log.check("scheduling_channel_destroyed", 0);
        assert!(pin.deliver(7, 8, 0), "retained graph keeps the callback");
        assert_eq!(stream.counters().unwrap(), counters(3, 0, 0));
        status(&mut stream, 0, ErrorKind::ProviderFailed);
        stream.close().unwrap();
        finish(log, pin, 1, true);
        return;
    }
    assert_eq!(
        outcome.unwrap(),
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    log.check("scheduling_channel_destroyed", 1);
    assert!(!pin.deliver(1, 1, 0));
    assert_eq!(stream.counters().unwrap(), counters(2, 0, 0));
    status(&mut stream, 0, ErrorKind::StreamStopped);
    stream.close().unwrap();
    finish(log, pin, 1, false);
}

/// Opening reception submits nothing; an acknowledgement carrying the same
/// identifiers as a pending CommsTest is only data and completes nothing.
fn independent_requests(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    let mut view = channel.channel_view().unwrap();
    channel.enable().unwrap();
    let mut stream = open_stream(&mut channel, 4);
    log.check("keepalive_sent", 0);
    log.check("comms_sent", 0);
    let mut keepalive = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    assert!(pin.deliver(IDS.command_id, IDS.request_id, 0));
    next(&mut stream, (IDS.command_id, IDS.request_id));
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(1);
    pin.release(2);
    assert_eq!(
        comms.wait(15_000).unwrap(),
        CommsTestResult::Completed {
            report: CommsTestReport {
                command_id: IDS.command_id,
                request_id: IDS.request_id,
            }
        }
    );
    keepalive.wait(15_000).unwrap();
    // Completion queued no acknowledgement.
    status(&mut stream, 0, ErrorKind::Timeout);
    assert_eq!(stream.counters().unwrap(), counters(1, 0, 0));
    keepalive.close().unwrap();
    comms.close().unwrap();
    wait_for_completion_owners();
    view.close().unwrap();
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
}

/// Native standalone Disable (introduced after IRMEL-ADA-012) is reached only
/// through the existing common view. It neither closes nor stops the stream;
/// lifecycle deliveries queue, and stream Close leaves Enable/Disable intact.
fn standalone_disable(log: &Log) {
    let (session, mut channel, pin) = open("sched-disable031-success", 4);
    let mut view = channel.channel_view().unwrap();
    let mut stream = open_stream(&mut channel, 8);
    // This fixture also delivers synchronously during registration.
    for ids in SYNC {
        next(&mut stream, ids);
    }
    channel.enable().unwrap();
    next(&mut stream, (71, 72));
    view.disable().unwrap();
    log.check("channel_detached", 0);
    next(&mut stream, (72, 73));
    // Attached again after Disable: the one-shot stays consumed.
    refused(&mut channel);
    channel.enable().unwrap();
    next(&mut stream, (71, 72));
    stream.close().unwrap();
    view.disable().unwrap();
    channel.enable().unwrap();
    log.check("scheduling_enabled", 3);
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    finish(log, pin, 1, false);
}

/// A provider callback is parked inside the bridge (counted in flight) while
/// the stream and Session close. Scheduling Close then waits in the native
/// drain until the callback is released, and only afterwards releases the
/// graph. The helper thread uses only native probes and the log file; no
/// Rust owner crosses threads.
fn in_flight(log: &Log) {
    assert_eq!(probe(0, 0), 1); // park the next bridge callback
    let (session, mut channel, pin) = open("sched-ack-in-flight", 4);
    let mut stream = open_stream(&mut channel, 2);
    assert_eq!(probe(1, 0), 1); // the provider thread is inside the bridge
    stream.close().unwrap();
    session.close().unwrap();
    log.check("control_destroyed", 0);
    let path = env::var_os("AMS_MEL_TEST_LIFETIME_LOG").unwrap();
    let releaser = std::thread::spawn(move || {
        // Wait until teardown drains, record it, then release the callback.
        assert_eq!(probe(3, 0), 1);
        let text = fs::read_to_string(&path).unwrap_or_default();
        assert!(!text.contains("control_destroyed"), "{text}");
        let mut file = fs::OpenOptions::new().append(true).open(&path).unwrap();
        std::io::Write::write_all(&mut file, b"ack_teardown_waiting_for_callback\n").unwrap();
        assert_eq!(probe(2, 0), 1);
    });
    channel.close().unwrap();
    releaser.join().unwrap();
    log.check("control_destroyed", 1);
    finish(log, pin, 1, false);
    let text = log.text();
    let mut lines = text.lines();
    for event in [
        "ack_in_flight_callback_entered",
        "scheduling_channel_destroyed",
        "ack_teardown_waiting_for_callback",
        "control_destroyed",
        "library_unloaded",
    ] {
        assert!(
            lines.any(|line| line == event),
            "{event} out of order\n{text}"
        );
    }
    let returned = text.find("ack_in_flight_callback_returned").unwrap();
    assert!(returned < text.find("library_unloaded").unwrap(), "{text}");
}

/// Close refused for an outstanding application Buffer leaves the owner and
/// the stream fully usable (native IRMEL-ADA-033 behavior); after explicit
/// unregister, Close succeeds. No Buffer API is added by this task.
fn buffer_refusal(log: &Log) {
    // This fixture offers every Scheduling metadata family and delivers
    // lifecycle metadata from the provider's register/unregister calls.
    let (session, mut channel, pin) = open("registration020-scheduling-metadata", 4);
    let mut view = channel.channel_view().unwrap();
    let mut stream = open_stream(&mut channel, 8);
    for ids in SYNC {
        next(&mut stream, ids);
    }
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    next(&mut stream, (81, 82));
    channel.enable().unwrap();
    next(&mut stream, (71, 72));
    view.disable().unwrap();
    next(&mut stream, (72, 73));
    log.check("application_unregister_entered", 0);
    log.check("scheduling_disabled", 1);
    let error = channel.close().unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
    assert!(channel.is_open());
    // Refusal did not stop consumption: the queue stays active.
    status(&mut stream, 0, ErrorKind::Timeout);
    assert!(pin.deliver(1, 2, 0));
    next(&mut stream, (1, 2));
    view.unregister_buffer(&mut buffer).unwrap();
    next(&mut stream, (82, 83));
    buffer.close().unwrap();
    channel.close().unwrap();
    log.check("scheduling_disabled", 1);
    status(&mut stream, 0, ErrorKind::StreamStopped);
    assert_eq!(stream.counters().unwrap(), counters(9, 0, 0));
    stream.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    assert_eq!(pin.ack_registrations(), 1);
    assert_eq!(pin.count(c"mock_scheduling_rep_registrations"), 0);
    drop(pin);
    log.check(REGISTERED, 1);
    log.check("library_unloaded", 1);
}

/// A TrackListRequest is neither completed nor altered by acknowledgements
/// carrying its command ID, before or after its own completion.
fn independent_track_list(log: &Log) {
    let (session, mut channel, pin) = open("sched-ack-basic", 4);
    channel.enable().unwrap();
    let mut stream = open_stream(&mut channel, 4);
    let command = SchedulingPrioritizedTrackListCommand {
        schedule_time_ns: 0,
        time_to_live_ns: 1,
        command_id: 0x8000_0001,
        track_count: 0,
        tracks: Vec::new(),
    };
    let mut request = channel.send_prioritized_tracks(&command).unwrap();
    assert!(pin.deliver(command.command_id, 0, 0));
    next(&mut stream, (command.command_id, 0));
    let outcome = request.wait(15_000);
    assert_eq!(request.wait(0), outcome);
    assert!(pin.deliver(command.command_id, 1, 0));
    assert_eq!(
        request.wait(0),
        outcome,
        "metadata cannot change the result"
    );
    next(&mut stream, (command.command_id, 1));
    request.close().unwrap();
    // Terminal Wait can precede retirement of the completion worker; wait
    // for the TrackList final-owner notification (probe family 12).
    let mut observed = 0;
    // SAFETY: test-only handshake with an exact writable output slot.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(12, 0, 0, &mut observed) },
        1
    );
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    assert_eq!(pin.ack_registrations(), 1);
    drop(pin);
    log.check(REGISTERED, 1);
}

pub(super) fn run(scenario: &str, log: &Log) {
    match scenario.strip_prefix("ack-").unwrap() {
        "fidelity" => fidelity(log),
        "attached-sync" => attached_sync(log),
        "enabled" => enabled(log),
        "eligibility" => eligibility(log),
        "one-shot" => one_shot(log),
        "capacity-one" => capacity_one(log),
        "fifo" => fifo(log),
        "drain-after-close" => drain_after_close(log),
        "stream-first" => stream_first(log),
        "session-first" => session_first(log),
        "late" => late(log),
        "detach-fail" => detach_failure(log),
        "pending" => pending(false, log),
        "pending-detach-fail" => pending(true, log),
        "independent-requests" => independent_requests(log),
        "independent-track-list" => independent_track_list(log),
        "standalone-disable" => standalone_disable(log),
        "buffer-refusal" => buffer_refusal(log),
        "in-flight" => in_flight(log),
        case => registration(case.strip_prefix("register-").unwrap(), log),
    }
}

scenarios! {
    ack_full_width_fidelity_outlives_unload => "ack-fidelity",
    ack_attached_registration_with_sync_delivery => "ack-attached-sync",
    ack_enabled_registration => "ack-enabled",
    ack_failed_and_closed_owners_refused => "ack-eligibility",
    ack_one_shot_survives_stream_close => "ack-one-shot",
    ack_capacity_one_drop_incoming_and_allocation => "ack-capacity-one",
    ack_fifo_multi_entry => "ack-fifo",
    ack_drains_after_scheduling_and_session_close => "ack-drain-after-close",
    ack_stream_close_first_keeps_owner_usable => "ack-stream-first",
    ack_session_close_first_keeps_reception => "ack-session-first",
    ack_late_callback_never_queued => "ack-late",
    ack_detach_failure_then_retry => "ack-detach-fail",
    ack_pending_request_defers_teardown => "ack-pending",
    ack_deferred_detach_failure_retains_graph => "ack-pending-detach-fail",
    ack_independent_of_common_requests => "ack-independent-requests",
    ack_independent_of_track_list_request => "ack-independent-track-list",
    ack_survives_standalone_disable => "ack-standalone-disable",
    ack_buffer_close_refusal_keeps_stream => "ack-buffer-refusal",
    ack_in_flight_callback_drains_before_release => "ack-in-flight",
    ack_registration_not_supported => "ack-register-not-supported",
    ack_registration_explicit_not_supported => "ack-register-not-supported-explicit",
    ack_registration_fail => "ack-register-fail",
    ack_registration_not_implemented => "ack-register-not-implemented",
    ack_registration_unknown_return => "ack-register-unknown",
    ack_registration_exception => "ack-register-throw",
}
