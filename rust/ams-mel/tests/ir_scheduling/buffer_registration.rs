use super::*;
use ams_mel_sys::{
    AMS_MEL_IR_RETURN_BAD_POINTER, AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
    AMS_MEL_IR_RETURN_NOT_SUPPORTED, AMS_MEL_PROVIDER_EXCEPTION, AMS_MEL_PROVIDER_FAILED,
};

const FLAGS: [BufferFlag; 3] = [BufferFlag::Host, BufferFlag::Rdma, BufferFlag::Host];

unsafe extern "C" {
    fn ams_mel_test_unload_quiescence(operation: u32, timeout_ms: u32, values: *mut u64) -> i32;
}

fn open(case: &str) -> (Session, SchedulingChannel, ChannelView) {
    let session = Session::open(provider(), format!("registration020-{case}"), "").unwrap();
    let owner = session.open_scheduling_channel(&config()).unwrap();
    let view = owner.channel_view().unwrap();
    (session, owner, view)
}

fn operation_error(
    result: Result<(), ChannelOperationError>,
    status: Option<i32>,
    raw: Option<u32>,
) {
    let error = result.unwrap_err();
    let kind = if status == Some(AMS_MEL_PROVIDER_EXCEPTION) {
        ErrorKind::ProviderException
    } else {
        ErrorKind::ProviderFailed
    };
    assert_eq!(error.error.kind(), &kind, "{error}");
    assert_eq!(error.native_status, status, "{error}");
    assert_eq!(error.provider_return, raw, "{error}");
}

fn refused(result: Result<(), ChannelOperationError>) {
    operation_error(result, Some(AMS_MEL_PROVIDER_FAILED), None);
}

fn calls(log: &Log, register: usize, unregister: usize) {
    log.check("application_register_entered", register);
    log.check("application_unregister_entered", unregister);
    log.check("application_identity_verified", unregister);
}

fn open_buffer(session: &Session, byte: u8) -> (HostBuffer, BufferInfo) {
    // The existing mock requires size 16 and signed context -20 on each call.
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    buffer.write_storage(0, &[byte; 16]).unwrap();
    buffer.set_flags(&FLAGS).unwrap();
    let info = buffer.info().unwrap();
    assert_eq!(
        (info.initialized_context, info.provider_context),
        (-20, -20)
    );
    assert_eq!((info.storage_size, info.provider_size), (16, 16));
    assert!(info.buffer_address_matches);
    (buffer, info)
}

fn restored(buffer: &HostBuffer, info: BufferInfo, byte: u8) {
    assert_eq!(buffer.info().unwrap(), info);
    assert_eq!(buffer.read_storage(0, 16).unwrap(), [byte; 16]);
    assert_eq!(buffer.flags().unwrap(), FLAGS);
}

fn buffer_blocked(buffer: &mut HostBuffer) {
    for error in [
        buffer.info().unwrap_err(),
        buffer.read_storage(0, 16).unwrap_err(),
        buffer.write_storage(0, &[0xff; 16]).unwrap_err(),
        buffer.set_flags(&[]).unwrap_err(),
        buffer.add_flag(BufferFlag::Host).unwrap_err(),
        buffer.close().unwrap_err(),
    ] {
        assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
    }
    let error = buffer.flags().unwrap_err();
    assert_eq!(error.error.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(error.native_status, Some(AMS_MEL_PROVIDER_FAILED));
    assert_eq!(error.provider_return, None);
    assert!(buffer.is_open());
}

fn close_blocked(owner: &mut SchedulingChannel) {
    check_close_error(owner.close().unwrap_err());
    assert!(owner.is_open());
}

fn check_close_error(error: Error) {
    assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(
        error.diagnostic(),
        Some("Scheduling Close requires explicit Buffer unregister and reconciliation")
    );
}

fn admission(log: &Log) {
    let (session, mut owner, mut first) = open("normal");
    let mut second = owner.channel_view().unwrap();
    let mut other = session.open_scheduling_channel(&config()).unwrap();
    let mut wrong = other.channel_view().unwrap();
    let foreign = Session::open(provider(), "registration020-normal", "").unwrap();
    let (mut alien, alien_info) = open_buffer(&foreign, 0x42);
    let (mut buffer, info) = open_buffer(&session, 0xa5);

    refused(first.register_buffer(&mut alien));
    refused(first.unregister_buffer(&mut alien));
    refused(first.unregister_buffer(&mut buffer));
    restored(&alien, alien_info, 0x42);
    restored(&buffer, info, 0xa5);
    calls(log, 0, 0);
    alien.close().unwrap();
    foreign.close().unwrap();

    first.register_buffer(&mut buffer).unwrap();
    refused(second.register_buffer(&mut buffer));
    refused(wrong.register_buffer(&mut buffer));
    refused(wrong.unregister_buffer(&mut buffer));
    other.close().unwrap(); // Rejections created no obligation there.
    buffer_blocked(&mut buffer);
    first.close().unwrap();
    operation_error(first.register_buffer(&mut buffer), None, None);
    operation_error(first.unregister_buffer(&mut buffer), None, None);
    calls(log, 1, 0);
    second.unregister_buffer(&mut buffer).unwrap(); // Before the first Enable.
    restored(&buffer, info, 0xa5);

    owner.enable().unwrap();
    refused(second.register_buffer(&mut buffer));
    refused(second.unregister_buffer(&mut buffer));
    restored(&buffer, info, 0xa5);
    calls(log, 1, 1);
    second.disable().unwrap();
    second.register_buffer(&mut buffer).unwrap();
    owner.enable().unwrap();
    refused(second.unregister_buffer(&mut buffer));
    close_blocked(&mut owner);
    session.close().unwrap();
    log.check("library_unloaded", 0);
    second.disable().unwrap();
    calls(log, 2, 1);
    buffer_blocked(&mut buffer);
    second.unregister_buffer(&mut buffer).unwrap();
    restored(&buffer, info, 0xa5);
    // The other attachment expired, but the Buffer and its original view live.
    refused(wrong.register_buffer(&mut buffer));
    refused(wrong.unregister_buffer(&mut buffer));
    buffer.close().unwrap();
    operation_error(second.register_buffer(&mut buffer), None, None);
    operation_error(second.unregister_buffer(&mut buffer), None, None);
    owner.close().unwrap();
    second.close().unwrap();
    wrong.close().unwrap();
    calls(log, 2, 2);
    log.check("scheduling_enabled", 2);
    log.check("scheduling_disabled", 2);
    log.check("channel_detached", 2);
    log.finish(false);
}

fn multiple(log: &Log) {
    let (session, mut owner, mut view) = open("multiple");
    let (mut first, first_info) = open_buffer(&session, 0x15);
    let (mut second, second_info) = open_buffer(&session, 0xe7);
    view.register_buffer(&mut first).unwrap();
    view.register_buffer(&mut second).unwrap();
    owner.enable().unwrap();
    close_blocked(&mut owner);
    view.disable().unwrap();
    buffer_blocked(&mut first);
    buffer_blocked(&mut second);
    calls(log, 2, 0);
    view.unregister_buffer(&mut first).unwrap();
    restored(&first, first_info, 0x15);
    buffer_blocked(&mut second);
    close_blocked(&mut owner);
    first.close().unwrap();
    view.unregister_buffer(&mut second).unwrap();
    restored(&second, second_info, 0xe7);
    second.close().unwrap();
    view.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    calls(log, 2, 2);
    log.check("foundation_buffer_destroyed_with_storage", 2);
    log.cleaned_up(true);
}

fn provider_failure(case: &str, log: &Log) {
    let (session, mut owner, mut view) = open(case);
    let mut second = owner.channel_view().unwrap();
    let (mut buffer, info) = open_buffer(&session, 0xcc);
    let (mut spare, spare_info) = open_buffer(&session, 0x22);
    let mut other = session.open_scheduling_channel(&config()).unwrap();
    let mut wrong = other.channel_view().unwrap();
    let (op, outcome) = case.split_once('-').unwrap();
    let removing = op == "unregister";
    let result = if removing {
        view.register_buffer(&mut buffer).unwrap();
        view.unregister_buffer(&mut buffer)
    } else {
        view.register_buffer(&mut buffer)
    };
    let (status, raw) = match outcome {
        "bad-pointer" => (AMS_MEL_PROVIDER_FAILED, Some(AMS_MEL_IR_RETURN_BAD_POINTER)),
        "fail" | "fail-no-retain" => (AMS_MEL_PROVIDER_FAILED, Some(AMS_MEL_IR_RETURN_FAIL)),
        "unsupported" => (
            AMS_MEL_PROVIDER_FAILED,
            Some(AMS_MEL_IR_RETURN_NOT_SUPPORTED),
        ),
        "unimplemented" => (
            AMS_MEL_PROVIDER_FAILED,
            Some(AMS_MEL_IR_RETURN_NOT_IMPLEMENTED),
        ),
        "unknown" => (AMS_MEL_PROVIDER_FAILED, Some(77)),
        "throw" => (AMS_MEL_PROVIDER_EXCEPTION, None),
        _ => unreachable!(),
    };
    operation_error(result, Some(status), raw);
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    assert_eq!(
        owner.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    refused(second.register_buffer(&mut buffer));
    refused(second.register_buffer(&mut spare));
    refused(wrong.register_buffer(&mut buffer));
    refused(wrong.unregister_buffer(&mut buffer));
    restored(&spare, spare_info, 0x22);
    calls(log, 1, usize::from(removing));
    second.unregister_buffer(&mut buffer).unwrap();
    restored(&buffer, info, 0xcc);
    owner.enable().unwrap();
    second.disable().unwrap();
    buffer.close().unwrap();
    spare.close().unwrap();
    other.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    calls(log, 1, 1 + usize::from(removing));
    log.check("scheduling_enabled", 1);
    log.check("scheduling_disabled", 1);
    log.check("channel_detached", 2);
    log.finish(false);
}

fn retained(close_reconciles: bool, log: &Log) {
    let (session, mut owner, mut view) = open("retain-unregistered");
    let (mut buffer, info) = open_buffer(&session, 0x7c);
    view.register_buffer(&mut buffer).unwrap();
    view.unregister_buffer(&mut buffer).unwrap();
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    assert_eq!(
        owner.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    refused(view.unregister_buffer(&mut buffer));
    refused(view.register_buffer(&mut buffer));
    calls(log, 1, 1);
    session.close().unwrap();
    let pin = Pin::loaded();
    // SAFETY: exact test-fixture signature and the mock remains pinned across
    // the call. Only the mock's extra provider reference is released here.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_registration_drop_retained".as_ptr());
        assert!(!symbol.is_null());
        let release: unsafe extern "C" fn() = std::mem::transmute(symbol);
        release();
    }
    drop(pin);
    close_blocked(&mut owner); // Provider release alone has not reconciled it.
    assert_eq!(
        owner.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    refused(view.unregister_buffer(&mut buffer));
    if close_reconciles {
        // No Buffer access before Close: Close alone must clear the obligation.
        buffer.close().unwrap();
        assert!(!buffer.is_open());
        owner.enable().unwrap();
        view.disable().unwrap();
    } else {
        restored(&buffer, info, 0x7c);
        // Access alone must have cleared the channel obligation. Check Enable
        // and Disable before Buffer Close can reconcile anything.
        owner.enable().unwrap();
        assert!(buffer.is_open());
        view.disable().unwrap();
        calls(log, 1, 1);
        buffer.close().unwrap();
    }
    owner.close().unwrap();
    view.close().unwrap();
    calls(log, 1, 1);
    log.cleaned_up(true);
}

fn lifecycle_failure(case: &str, log: &Log) {
    let (session, mut owner, mut view) = open(case);
    let (mut buffer, _) = open_buffer(&session, 0xdd);
    view.register_buffer(&mut buffer).unwrap();
    let failed_disable = case == "disable-failed";
    if failed_disable {
        owner.enable().unwrap();
        operation_error(
            view.disable(),
            Some(AMS_MEL_PROVIDER_FAILED),
            Some(AMS_MEL_IR_RETURN_FAIL),
        );
    } else {
        assert_eq!(
            owner.enable().unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
    }
    assert_eq!(
        owner.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    refused(view.disable());
    refused(view.unregister_buffer(&mut buffer));
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    session.close().unwrap();
    drop(buffer);
    drop(owner);
    view.close().unwrap();
    calls(log, 1, 0);
    log.check("scheduling_enabled", 1);
    log.check("scheduling_disabled", usize::from(failed_disable));
    log.check("channel_detached", 0);
    log.check("scheduling_channel_destroyed", 0);
    log.check("foundation_buffer_destroyed_with_storage", 0);
    log.finish(true); // Intentional native graph retention; no cleanup retry.
}

struct Reentry {
    owner: SchedulingChannel,
    view: ChannelView,
    spare: HostBuffer,
    registered: HostBuffer,
    results: Option<ReentryResults>,
}

struct ReentryResults {
    register: Result<(), ChannelOperationError>,
    unregister: Result<(), ChannelOperationError>,
    disable: Result<(), ChannelOperationError>,
    enable: Result<(), Error>,
    close: Result<(), Error>,
}

thread_local! {
    static REGISTRATION_REENTRY: RefCell<Option<Reentry>> = const { RefCell::new(None) };
}

extern "C" fn reenter_registration() {
    REGISTRATION_REENTRY.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.results = Some(ReentryResults {
                register: probe.view.register_buffer(&mut probe.spare),
                unregister: probe.view.unregister_buffer(&mut probe.registered),
                disable: probe.view.disable(),
                enable: probe.owner.enable(),
                close: probe.owner.close(),
            });
        }
    });
}

fn reentry(log: &Log) {
    let (session, owner, mut view) = open("reentry");
    let (mut buffer, info) = open_buffer(&session, 0xa5);
    let (spare, spare_info) = open_buffer(&session, 0x32);
    let (mut registered, registered_info) = open_buffer(&session, 0x73);
    view.register_buffer(&mut registered).unwrap();
    let mut probe = Reentry {
        view: owner.channel_view().unwrap(),
        owner,
        spare,
        registered,
        results: None,
    };
    let pin = Pin::loaded();
    for removing in [false, true] {
        REGISTRATION_REENTRY.set(Some(probe));
        pin.install_reentry(c"mock_registration_reentry", reenter_registration);
        if removing {
            view.unregister_buffer(&mut buffer).unwrap();
        } else {
            view.register_buffer(&mut buffer).unwrap();
        }
        probe = REGISTRATION_REENTRY.take().unwrap();
        let results = probe
            .results
            .take()
            .expect("provider did not invoke the hook");
        refused(results.register);
        refused(results.unregister);
        refused(results.disable);
        assert_eq!(
            results.enable.unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
        check_close_error(results.close.unwrap_err());
        assert!(probe.owner.is_open());
        restored(&probe.spare, spare_info, 0x32);
        buffer_blocked(&mut probe.registered);
        calls(log, 2, usize::from(removing));
    }
    view.unregister_buffer(&mut probe.registered).unwrap();
    restored(&probe.registered, registered_info, 0x73);
    probe.registered.close().unwrap();
    restored(&buffer, info, 0xa5);
    probe.spare.close().unwrap();
    buffer.close().unwrap();
    probe.view.close().unwrap();
    view.close().unwrap();
    drop(pin);
    probe.owner.close().unwrap();
    session.close().unwrap();
    calls(log, 2, 2);
    log.check("scheduling_enabled", 0);
    log.cleaned_up(false);
}

fn metadata(fail_unregister: bool, log: &Log) {
    let (session, mut owner, mut view) = open(if fail_unregister {
        "unregister-fail-metadata"
    } else {
        "scheduling-metadata"
    });
    let (mut first, first_info) = open_buffer(&session, 0x11);
    let (mut second, second_info) = open_buffer(&session, 0x22);
    view.register_buffer(&mut first).unwrap();
    let mut ack = owner.open_execute_task_ack(2).unwrap();
    let mut executing = owner.open_task_executing(2).unwrap();
    let mut created = owner.open_schedule_created(2).unwrap();
    let mut update = owner.open_update_track_list(2).unwrap();
    let mut events = owner.open_task_events(2).unwrap();
    let mut performance = owner.open_scan_performance(2).unwrap();
    let mut comms = view.open_comms_metadata(1).unwrap();

    macro_rules! check_counters {
        ($extra:expr, $comms_dropped:expr) => {{
            macro_rules! counters {
                ($stream:ident, $initial:expr, $dropped:expr) => {{
                    let c = $stream.counters().unwrap();
                    assert_eq!(
                        (
                            c.events_received,
                            c.events_dropped_queue_full,
                            c.malformed_or_unsupported
                        ),
                        ($initial + $extra, $dropped, 0),
                        "{}",
                        stringify!($stream)
                    );
                }};
            }
            counters!(ack, 4, 2);
            counters!(executing, 4, 2);
            counters!(created, 3, 1);
            counters!(update, 4, 2);
            counters!(events, 8, 6);
            counters!(performance, 2, 0);
            counters!(comms, 0, $comms_dropped);
        }};
    }
    macro_rules! empty {
        ($kind:ident; $($stream:ident),+) => {$(
            assert_eq!($stream.receive(0).unwrap_err().kind(), &ErrorKind::$kind, stringify!($stream));
        )+};
    }
    macro_rules! typed_report {
        ($id:expr, $fixture:expr) => {{
            let id = $id;
            assert_eq!(
                ack.receive(0).unwrap(),
                ExecuteTaskAck {
                    command_id: id,
                    request_id: id + 1
                }
            );
            assert_eq!(executing.receive(0).unwrap().command_id, u32::MAX);
            assert_eq!(update.receive(0).unwrap().command_id, id);
            assert_eq!(events.receive(0).unwrap().scan_bar, id);
            let expected = if $fixture == 1 {
                (0, (0x8000_0027, 0x7fff_ffff))
            } else {
                (0x8000_0002, (103, 8001))
            };
            assert_eq!(created.receive(0).unwrap().scan_id, expected.0);
            let scan = performance.receive(0).unwrap();
            assert_eq!((scan.commanded.scan_id, scan.achieved.scan_id), expected.1);
        }};
    }
    let comms_report = |id| CommsTestReport {
        command_id: id,
        request_id: id + 1,
    };
    check_counters!(0, 0);
    for _ in 0..2 {
        ack.receive(0).unwrap();
        executing.receive(0).unwrap();
        created.receive(0).unwrap();
        update.receive(0).unwrap();
        events.receive(0).unwrap();
        performance.receive(0).unwrap();
    }
    empty!(Timeout; ack, executing, created, update, events, performance, comms);
    view.register_buffer(&mut second).unwrap();
    check_counters!(1, 0);
    typed_report!(81, 2);
    assert_eq!(comms.receive(0).unwrap(), comms_report(81));
    empty!(Timeout; ack, executing, created, update, events, performance, comms);

    owner.enable().unwrap();
    let mut keepalive = view.send_keepalive().unwrap();
    let mut request = view.submit_comms_test(IDS).unwrap();
    macro_rules! requests_pending {
        () => {{
            assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
            assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
        }};
    }
    close_blocked(&mut owner);
    calls(log, 2, 0);
    log.check("scheduling_disabled", 0);
    log.check("channel_detached", 0);
    requests_pending!();
    for returned in [
        owner.open_execute_task_ack(1).unwrap_err().registration(),
        owner.open_task_executing(1).unwrap_err().registration(),
        owner.open_schedule_created(1).unwrap_err().registration(),
        owner.open_update_track_list(1).unwrap_err().registration(),
        owner.open_task_events(1).unwrap_err().registration(),
        owner.open_scan_performance(1).unwrap_err().registration(),
    ] {
        assert_eq!(returned, None);
    }
    assert_eq!(
        view.open_comms_metadata(2).unwrap_err().registration(),
        None
    );
    check_counters!(2, 0);
    typed_report!(71, 1);
    assert_eq!(comms.receive(0).unwrap(), comms_report(71));
    empty!(Timeout; ack, executing, created, update, events, performance, comms);

    view.disable().unwrap();
    if fail_unregister {
        operation_error(
            view.unregister_buffer(&mut first),
            Some(AMS_MEL_PROVIDER_FAILED),
            Some(AMS_MEL_IR_RETURN_FAIL),
        );
        buffer_blocked(&mut first);
        close_blocked(&mut owner);
        requests_pending!();
        calls(log, 2, 1);
        // Only the capacity-one communications queue drops the new callbacks.
        check_counters!(4, 1);
    } else {
        calls(log, 2, 0);
        check_counters!(3, 0);
    }
    log.check("scheduling_disabled", 1);
    log.check("channel_detached", 0);
    typed_report!(72, 2);
    assert_eq!(comms.receive(0).unwrap(), comms_report(72));
    if fail_unregister {
        typed_report!(82, 2);
    }
    empty!(Timeout; ack, executing, created, update, events, performance, comms);

    view.unregister_buffer(&mut first).unwrap();
    restored(&first, first_info, 0x11);
    first.close().unwrap();
    typed_report!(82, 2);
    assert_eq!(comms.receive(0).unwrap(), comms_report(82));
    close_blocked(&mut owner);
    buffer_blocked(&mut second);
    view.unregister_buffer(&mut second).unwrap();
    restored(&second, second_info, 0x22);
    second.close().unwrap();
    requests_pending!();
    let failures = usize::from(fail_unregister);
    calls(log, 2, 2 + failures);
    check_counters!(5 + failures as u64, failures as u64);

    // Leave both requests pending across terminal Close. Only their independent
    // completion claims now hold the attachment; the queues can already drain.
    owner.close().unwrap();
    assert!(!owner.is_open());
    view.close().unwrap();
    session.close().unwrap();
    log.check("channel_detached", 0);
    log.check("library_unloaded", 0);
    typed_report!(82, 2);
    assert_eq!(comms.receive(0).unwrap(), comms_report(82));
    empty!(StreamStopped; ack, executing, created, update, events, performance, comms);
    ack.close().unwrap();
    executing.close().unwrap();
    created.close().unwrap();
    update.close().unwrap();
    events.close().unwrap();
    performance.close().unwrap();
    comms.close().unwrap();

    let pin = Pin::loaded();
    pin.release(2);
    assert_eq!(
        request.wait(5_000).unwrap(),
        CommsTestResult::Completed {
            report: CommsTestReport {
                command_id: IDS.command_id,
                request_id: IDS.request_id
            },
        }
    );
    request.close().unwrap();
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    log.check("channel_detached", 0);
    pin.release(1);
    assert_eq!(
        keepalive.wait(5_000).unwrap(),
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    keepalive.close().unwrap();
    wait_for_completion_owners();
    for family in [1, 2] {
        let mut retired = 0;
        // SAFETY: existing bounded final-owner notification, one request per family.
        assert_eq!(
            unsafe { ams_mel_test_completion_owner_notify(family, 0, 0, &mut retired) },
            1
        );
        assert_eq!(retired, 1);
    }
    drop(pin);
    let mut unload = [0; 5];
    // SAFETY: test-only wait-and-seal writes five counters. Final-owner
    // notification alone need not mean the completion task has retired.
    assert_eq!(
        unsafe { ams_mel_test_unload_quiescence(10, 5_000, unload.as_mut_ptr()) },
        1,
        "completion or unload still active: {unload:?}"
    );
    assert_eq!(unload[0], unload[1]);
    assert_eq!((unload[2], unload[4]), (0, 0));
    log.check_cleanup_order(true);
    for event in [
        "scheduling_execute_task_ack_registration_attempted",
        "scheduling_task_executing_registration_attempted",
        "scheduling_sched_created_registered",
        "scheduling_update_track_list_registered",
        "scheduling_task_events_registered",
        "scheduling_scan_performance_registered",
        "common_comms_registration",
        "keepalive_sent",
        "comms_sent",
        "scheduling_enabled",
    ] {
        log.check(event, 1);
    }
}

scenarios! {
    admission_and_parent_close => "buffer-normal",
    independent_buffers => "buffer-multiple",
    retained_after_logical_unregister_access => "buffer-retained-access",
    retained_after_logical_unregister_close => "buffer-retained-close",
    register_fail => "buffer-register-fail",
    register_no_retained_reference => "buffer-register-fail-no-retain",
    register_not_supported => "buffer-register-unsupported",
    register_not_implemented => "buffer-register-unimplemented",
    register_bad_pointer => "buffer-register-bad-pointer",
    register_unknown_return => "buffer-register-unknown",
    register_exception => "buffer-register-throw",
    unregister_fail => "buffer-unregister-fail",
    unregister_no_retained_reference => "buffer-unregister-fail-no-retain",
    unregister_not_supported => "buffer-unregister-unsupported",
    unregister_not_implemented => "buffer-unregister-unimplemented",
    unregister_bad_pointer => "buffer-unregister-bad-pointer",
    unregister_unknown_return => "buffer-unregister-unknown",
    unregister_exception => "buffer-unregister-throw",
    failed_enable_retains_graph => "buffer-enable-failed",
    failed_disable_retains_graph => "buffer-disable-failed",
    synchronous_reentry => "buffer-reentry",
    seven_streams_with_pending_requests => "buffer-scheduling-metadata",
    seven_streams_survive_failed_unregister => "buffer-unregister-fail-metadata",
}

pub(super) fn run(scenario: &str, log: &Log) {
    match scenario.strip_prefix("buffer-").unwrap() {
        "normal" => admission(log),
        "multiple" => multiple(log),
        "retained-access" => retained(false, log),
        "retained-close" => retained(true, log),
        "reentry" => reentry(log),
        "scheduling-metadata" => metadata(false, log),
        "unregister-fail-metadata" => metadata(true, log),
        case @ ("enable-failed" | "disable-failed") => lifecycle_failure(case, log),
        case => provider_failure(case, log),
    }
}
