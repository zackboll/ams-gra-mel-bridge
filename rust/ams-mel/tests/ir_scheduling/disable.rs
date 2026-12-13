//! Standalone Disable through safe public Rust. Mock hooks only control or
//! observe the provider; no raw facade handles or cross-thread owners are used.
use super::*;
use ams_mel_sys::{
    AMS_MEL_IR_RETURN_BAD_POINTER, AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
    AMS_MEL_IR_RETURN_NOT_SUPPORTED, AMS_MEL_PROVIDER_EXCEPTION, AMS_MEL_PROVIDER_FAILED,
};

const UNAVAILABLE: &str = "Scheduling Disable failed or unavailable";
const SUCCESS: ReturnResult = ReturnResult::Completed {
    value: CommandReturn::Success,
};

fn open(case: &str) -> (Session, SchedulingChannel, Pin) {
    let session = Session::open(provider(), format!("sched-disable031-{case}"), "").unwrap();
    let owner = session.open_scheduling_channel(&config()).unwrap();
    (session, owner, Pin::loaded())
}

fn counts(log: &Log, enables: usize, disables: usize, detached: usize) {
    log.check("scheduling_attach_requested", 1);
    log.check("scheduling_enabled", enables);
    log.check("scheduling_disabled", disables);
    log.check("scheduling_disable_leaving", disables);
    log.check("channel_detached", detached);
}

fn operation_error(
    result: Result<(), ChannelOperationError>,
    kind: ErrorKind,
    diagnostic: &str,
    status: Option<i32>,
    returned: Option<u32>,
) {
    let err = result.unwrap_err();
    assert_eq!(err.error.kind(), &kind);
    assert_eq!(err.error.diagnostic(), Some(diagnostic));
    assert_eq!(err.native_status, status);
    assert_eq!(err.provider_return, returned);
}

fn unavailable(result: Result<(), ChannelOperationError>) {
    operation_error(
        result,
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        Some(AMS_MEL_PROVIDER_FAILED),
        None,
    );
}

fn never_enabled(log: &Log) {
    let (session, mut owner, pin) = open("never");
    let mut view = owner.channel_view().unwrap();
    let attached = owner.capabilities().unwrap();
    view.disable().unwrap();
    view.disable().unwrap();
    assert_eq!(view.capabilities().unwrap(), attached);
    counts(log, 0, 0, 0);
    owner.close().unwrap();
    counts(log, 0, 0, 1);
    view.close().unwrap();
    session.close().unwrap();
    drop(pin);
    log.finish(false);
}

fn cycles(log: &Log) {
    let (session, mut owner, pin) = open("cycles");
    let mut first = owner.channel_view().unwrap();
    let mut second = owner.channel_view().unwrap();
    let attached = owner.capabilities().unwrap();
    session.close().unwrap();
    drop(pin); // Neither view may keep the DSO resident after typed Close.

    first.close().unwrap();
    operation_error(
        first.disable(),
        ErrorKind::ProviderFailed,
        "disable on a closed channel view",
        None,
        None,
    );
    counts(log, 0, 0, 0);
    for cycle in 1..=2 {
        owner.enable().unwrap();
        owner.enable().unwrap(); // Idempotent within this cycle.
        assert_eq!(second.capabilities().unwrap(), attached);
        counts(log, cycle, cycle - 1, 0);
        second.disable().unwrap();
        second.disable().unwrap();
        assert_eq!(second.capabilities().unwrap(), attached);
        assert_eq!(owner.capabilities().unwrap(), attached);
        counts(log, cycle, cycle, 0);
    }

    owner.enable().unwrap();
    counts(log, 3, 2, 0);
    owner.close().unwrap(); // Owes the third Disable, and detaches exactly once.
    owner.close().unwrap();
    counts(log, 3, 3, 1);
    assert!(second.is_open(), "weak wrapper outlives its target");
    log.finish(false);
    operation_error(
        second.disable(),
        ErrorKind::ProviderFailed,
        "channel is expired, ineligible, or standalone Disable is unsupported",
        Some(AMS_MEL_PROVIDER_FAILED),
        None,
    );
    second.close().unwrap();
}

fn provider_failure(case: &str, log: &Log) {
    let (kind, status, returned) = match case {
        "throw" => (
            ErrorKind::ProviderException,
            AMS_MEL_PROVIDER_EXCEPTION,
            None,
        ),
        _ => (
            ErrorKind::ProviderFailed,
            AMS_MEL_PROVIDER_FAILED,
            Some(match case {
                "fail" | "failed-detach" => AMS_MEL_IR_RETURN_FAIL,
                "refuse" => AMS_MEL_IR_RETURN_NOT_SUPPORTED,
                "not-implemented" => AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
                "bad-pointer" => AMS_MEL_IR_RETURN_BAD_POINTER,
                "unknown" => 77,
                _ => unreachable!("{case}"),
            }),
        ),
    };
    let (session, mut owner, pin) = open(case);
    let mut first = owner.channel_view().unwrap();
    let mut second = owner.channel_view().unwrap();
    owner.enable().unwrap();
    operation_error(first.disable(), kind, UNAVAILABLE, Some(status), returned);
    unavailable(second.disable());
    assert_eq!(
        owner.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        first.capabilities().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    counts(log, 1, 1, 0);

    if case == "failed-detach" {
        assert_retained_close(&mut owner, &mut second, log);
    }
    let err = owner.close().unwrap_err();
    assert_eq!(err.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(err.diagnostic(), Some("Scheduling disable failed"));
    assert!(!owner.is_open());
    owner.close().unwrap();
    counts(log, 1, 1, 1);
    log.check(
        "channel_detach_failed",
        usize::from(case == "failed-detach"),
    );
    first.close().unwrap();
    second.close().unwrap();
    session.close().unwrap();
    drop(pin);
    log.finish(false);
}

fn assert_retained_close(owner: &mut SchedulingChannel, view: &mut ChannelView, log: &Log) {
    let err = owner.close().unwrap_err();
    assert_eq!(err.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(
        err.diagnostic(),
        Some("Scheduling detach failed; provider state retained")
    );
    assert!(owner.is_open());
    unavailable(view.disable());
    counts(log, 1, 1, 0);
    log.check("channel_detach_failed", 1);
    log.check("scheduling_channel_destroyed", 0);
}

fn successful_disable_then_detach_retry(log: &Log) {
    let (session, mut owner, pin) = open("detach-fail");
    let mut view = owner.channel_view().unwrap();
    owner.enable().unwrap();
    view.disable().unwrap();
    assert_retained_close(&mut owner, &mut view, log);
    owner.close().unwrap();
    assert!(!owner.is_open());
    counts(log, 1, 1, 1);
    log.check("channel_detach_failed", 1);
    view.close().unwrap();
    session.close().unwrap();
    drop(pin);
    log.finish(false);
}

struct Reentry {
    view: ChannelView,
    result: Option<Result<(), ChannelOperationError>>,
}

struct CloseReentry {
    owner: SchedulingChannel,
    result: Option<Result<(), Error>>,
}

thread_local! {
    static DISABLE_REENTRY: RefCell<Option<Reentry>> = const { RefCell::new(None) };
    static CLOSE_REENTRY: RefCell<Option<CloseReentry>> = const { RefCell::new(None) };
}

extern "C" fn reenter_disable() {
    // Synchronous on this thread. Record the result; assert outside the C frame.
    DISABLE_REENTRY.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.result = Some(probe.view.disable());
        }
    });
}

fn reentry(log: &Log) {
    let (session, mut owner, pin) = open("reentry");
    let mut outer = owner.channel_view().unwrap();
    for hook in [c"mock_enable_reentry", c"mock_disable_reentry"] {
        DISABLE_REENTRY.set(Some(Reentry {
            view: owner.channel_view().unwrap(),
            result: None,
        }));
        pin.install_reentry(hook, reenter_disable);
        if hook == c"mock_enable_reentry" {
            owner.enable().unwrap();
            counts(log, 1, 0, 0);
        } else {
            outer.disable().unwrap();
            counts(log, 1, 1, 0);
        }
        let Reentry { mut view, result } = DISABLE_REENTRY.take().unwrap();
        unavailable(result.expect("provider invoked reentry synchronously"));
        view.close().unwrap();
    }
    outer.disable().unwrap();
    outer.close().unwrap();
    owner.close().unwrap();
    counts(log, 1, 1, 1);
    session.close().unwrap();
    drop(pin);
    log.finish(false);
}

extern "C" fn reenter_close() {
    CLOSE_REENTRY.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.result = Some(probe.owner.close());
        }
    });
}

fn close_during_disable(log: &Log) {
    let (session, mut owner, pin) = open("close");
    let mut view = owner.channel_view().unwrap();
    owner.enable().unwrap();
    // The weak view and typed owner are independent; no aliased owner borrow.
    CLOSE_REENTRY.set(Some(CloseReentry {
        owner,
        result: None,
    }));
    pin.install_reentry(c"mock_disable_reentry", reenter_close);
    view.disable().unwrap();
    let CloseReentry { owner, result } = CLOSE_REENTRY.take().unwrap();
    result
        .expect("provider invoked Close synchronously")
        .unwrap();
    assert!(!owner.is_open());
    counts(log, 1, 1, 1);
    let trace = log.text();
    assert!(
        trace.find("scheduling_disable_leaving").unwrap() < trace.find("channel_detached").unwrap()
    );
    assert!(
        view.disable().is_err(),
        "Disable cannot reopen a closed owner"
    );
    view.close().unwrap();
    session.close().unwrap();
    drop(pin);
    log.finish(false);
}

fn pending(log: &Log) {
    let (session, mut owner, pin) = open("metadata"); // Holds both genuine futures.
    let mut view = owner.channel_view().unwrap();
    owner.enable().unwrap();
    let task = SchedulingTaskInfo {
        system_time_ns: 0,
        request_id: 17,
        action: TaskListAction::Normal,
        precedence_within_priority: 0,
        priority: 0,
    };
    let mut keepalive = view.send_keepalive().unwrap();
    let mut abort = owner.exec_abort(&task).unwrap();
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(abort.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    view.disable().unwrap();
    counts(log, 1, 1, 0);
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(abort.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(
        owner.exec_abort(&task).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    log.check("scheduling_abort_task_exec", 1);

    // Close one observer while its future is held; that does not relinquish
    // the native claim. Release the still-observed request first so the
    // abandoned request alone has to retain the graph.
    keepalive.close().unwrap();
    view.close().unwrap();
    owner.close().unwrap();
    assert!(!owner.is_open());
    session.close().unwrap();
    counts(log, 1, 1, 0);
    log.check("control_destroyed", 0);
    assert_eq!(abort.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(15);
    assert_eq!(abort.wait(15_000).unwrap(), SUCCESS);
    assert_eq!(abort.wait(0).unwrap(), SUCCESS);
    abort.close().unwrap();
    counts(log, 1, 1, 0);
    pin.release(1);
    wait_for_return_cleanup();
    counts(log, 1, 1, 1);
    log.check("scheduling_channel_destroyed", 1);
    log.check("keepalive_sent", 1);
    drop(pin);
    log.check("library_unloaded", 1);
    log.no_unexpected_scheduling_operations(Some("scheduling_abort_task_exec"));
}

fn pending_failed_detach(log: &Log) {
    let (session, mut owner, pin) = open("pending-failed-detach");
    let mut view = owner.channel_view().unwrap();
    owner.enable().unwrap();
    let mut request = view.send_keepalive().unwrap();
    operation_error(
        view.disable(),
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        Some(AMS_MEL_PROVIDER_FAILED),
        Some(AMS_MEL_IR_RETURN_FAIL),
    );
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(
        owner.close().unwrap_err().diagnostic(),
        Some("Scheduling disable failed")
    );
    assert!(
        !owner.is_open(),
        "deferred cleanup has no public retry owner"
    );
    session.close().unwrap();
    counts(log, 1, 1, 0);
    log.check("channel_detach_failed", 0);
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(1);
    let err = request.wait(15_000).unwrap_err();
    assert_eq!(err.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(err.diagnostic(), Some("deferred Scheduling cleanup failed"));
    request.close().unwrap();
    wait_for_return_cleanup();
    counts(log, 1, 1, 0);
    log.check("channel_detach_failed", 1);
    log.check("scheduling_channel_destroyed", 0);
    view.close().unwrap();
    drop(pin);
    log.finish(true);
}

fn metadata(log: &Log) {
    const REGISTRATIONS: [&str; 6] = [
        "scheduling_execute_task_ack_registration_attempted",
        "scheduling_task_executing_registration_attempted",
        "scheduling_sched_created_registered",
        "scheduling_update_track_list_registered",
        "scheduling_task_events_registered",
        "scheduling_scan_performance_registered",
    ];
    let (session, mut owner, pin) = open("metadata");
    let mut view = owner.channel_view().unwrap();
    let mut ack = owner.open_execute_task_ack(2).unwrap();
    let mut executing = owner.open_task_executing(2).unwrap();
    let mut created = owner.open_schedule_created(2).unwrap();
    let mut update = owner.open_update_track_list(2).unwrap();
    let mut events = owner.open_task_events(2).unwrap();
    let mut performance = owner.open_scan_performance(2).unwrap();

    // These independent types all expose the native counter snapshot.
    macro_rules! check_counters {
        ($($stream:ident: $received:expr, $dropped:expr);+ $(;)?) => {$(
            let c = $stream.counters().unwrap();
            assert_eq!((c.events_received, c.events_dropped_queue_full, c.malformed_or_unsupported),
                       ($received, $dropped, 0), stringify!($stream));
        )+};
    }
    macro_rules! check_empty {
        ($kind:ident; $($stream:ident),+) => {$(
            assert_eq!($stream.receive(0).unwrap_err().kind(), &ErrorKind::$kind, stringify!($stream));
        )+};
    }
    macro_rules! duplicates_refused {
        ($($open:ident),+) => {$(
            let err = owner.$open(2).unwrap_err();
            assert_eq!(err.error().kind(), &ErrorKind::InvalidArgument, stringify!($open));
            assert_eq!(err.registration(), None);
        )+};
    }
    let scan_ids = |rep: ScanPerformanceReport| (rep.commanded.scan_id, rep.achieved.scan_id);
    check_counters!(ack: 4, 2; executing: 4, 2; created: 3, 1; update: 4, 2;
                    events: 8, 6; performance: 2, 0);
    view.disable().unwrap(); // No provider call or new callback while Attached.
    check_counters!(ack: 4, 2; executing: 4, 2; created: 3, 1; update: 4, 2;
                    events: 8, 6; performance: 2, 0);
    assert_eq!(scan_ids(performance.receive(0).unwrap()), (17, 0xf000_0003));

    owner.enable().unwrap();
    // Leave four full queues untouched. Make room for actual provider Disable
    // callbacks in the other two; their lifecycle reports have distinct tags.
    assert_eq!(events.receive(0).unwrap().scan_bar, 0);
    assert_eq!(events.receive(0).unwrap().scan_bar, u32::MAX);
    assert_eq!(
        scan_ids(performance.receive(0).unwrap()),
        (0x8000_0027, 0x7fff_ffff)
    );
    view.disable().unwrap();
    view.disable().unwrap();
    counts(log, 1, 1, 0);
    check_counters!(ack: 6, 4; executing: 6, 4; created: 5, 3; update: 6, 4;
                    events: 10, 7; performance: 4, 0);
    duplicates_refused!(
        open_execute_task_ack,
        open_task_executing,
        open_schedule_created,
        open_update_track_list,
        open_task_events,
        open_scan_performance
    );

    // Registration payloads survive in FIFO order even when lifecycle callbacks
    // hit full queues. Disable's delivery is not synthesized by the Rust wrapper.
    for id in [0, u32::MAX] {
        assert_eq!(
            ack.receive(0).unwrap(),
            ExecuteTaskAck {
                command_id: id,
                request_id: id
            }
        );
        assert_eq!(executing.receive(0).unwrap().command_id, id);
        assert_eq!(update.receive(0).unwrap().command_id, id);
    }
    assert_eq!(created.receive(0).unwrap().command_id, 0);
    assert_eq!(created.receive(0).unwrap().command_id, 0x8000_0001);
    assert_eq!(events.receive(0).unwrap().scan_bar, 72);
    assert_eq!(
        scan_ids(performance.receive(0).unwrap()),
        (0x8000_0027, 0x7fff_ffff)
    );
    assert_eq!(scan_ids(performance.receive(0).unwrap()), (103, 8001));
    check_empty!(Timeout; ack, executing, created, update, events, performance);

    owner.enable().unwrap(); // Fresh provider delivery without registering again.
    duplicates_refused!(
        open_execute_task_ack,
        open_task_executing,
        open_schedule_created,
        open_update_track_list,
        open_task_events,
        open_scan_performance
    );
    assert_eq!(
        ack.receive(0).unwrap(),
        ExecuteTaskAck {
            command_id: 71,
            request_id: 72
        }
    );
    ack.close().unwrap(); // Close only one stream; the other five still receive.
    view.disable().unwrap();
    owner.enable().unwrap(); // All five capacity-two queues drop the incoming report.
    check_counters!(executing: 9, 5; created: 8, 4; update: 9, 5;
                    events: 13, 8; performance: 7, 1);
    for (phase, id) in [(1, 71), (2, 72)] {
        // This fixture republishes the same TaskExecuting report each time.
        assert_eq!(executing.receive(0).unwrap().command_id, u32::MAX);
        assert_eq!(
            created.receive(0).unwrap().scan_id,
            if phase == 1 { 0 } else { 0x8000_0002 }
        );
        assert_eq!(update.receive(0).unwrap().command_id, id);
        assert_eq!(events.receive(0).unwrap().scan_bar, id);
        assert_eq!(
            scan_ids(performance.receive(0).unwrap()),
            if phase == 1 {
                (0x8000_0027, 0x7fff_ffff)
            } else {
                (103, 8001)
            }
        );
    }
    check_empty!(Timeout; executing, created, update, events, performance);
    view.close().unwrap();
    owner.close().unwrap();
    counts(log, 3, 3, 1);
    check_empty!(StreamStopped; executing, created, update, events, performance);
    executing.close().unwrap();
    created.close().unwrap();
    update.close().unwrap();
    events.close().unwrap();
    performance.close().unwrap();
    session.close().unwrap();
    drop(pin);
    for event in REGISTRATIONS {
        log.check(event, 1);
    }
    log.check("library_unloaded", 1);
}

pub(super) fn run(scenario: &str, log: &Log) {
    match scenario.strip_prefix("disable-").unwrap() {
        "never" => never_enabled(log),
        "cycles" => cycles(log),
        "detach-fail" => successful_disable_then_detach_retry(log),
        "reentry" => reentry(log),
        "close" => close_during_disable(log),
        "pending" => pending(log),
        "pending-failed-detach" => pending_failed_detach(log),
        "metadata" => metadata(log),
        case => provider_failure(case, log),
    }
}

scenarios! {
    never_enabled_is_a_noop => "disable-never",
    cycles_and_weak_view_closure => "disable-cycles",
    provider_fail => "disable-fail",
    provider_not_supported => "disable-refuse",
    provider_not_implemented => "disable-not-implemented",
    provider_bad_pointer => "disable-bad-pointer",
    provider_unknown => "disable-unknown",
    provider_exception => "disable-throw",
    sticky_failure_survives_detach_retry => "disable-failed-detach",
    successful_disable_then_retained_detach_retry => "disable-detach-fail",
    rejects_synchronous_reentry_during_enable_and_disable => "disable-reentry",
    terminal_close_wins_reentry_during_disable => "disable-close",
    held_requests_defer_cleanup_without_replaying_disable => "disable-pending",
    pending_failed_disable_and_detach_retains_graph => "disable-pending-failed-detach",
    all_six_metadata_streams_survive_disable => "disable-metadata",
}
