//! Instrumentation's inherited Buffer operations through safe consumer owners.
//! FFI is used only for existing mock controls and retirement evidence.
use super::*;
use ams_mel_sys::{
    AMS_MEL_IR_RETURN_BAD_POINTER, AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
    AMS_MEL_IR_RETURN_NOT_SUPPORTED, AMS_MEL_PROVIDER_EXCEPTION, AMS_MEL_PROVIDER_FAILED,
};
use std::cell::RefCell;

const FIXTURE: &str = "registration020-";
const FLAGS: [BufferFlag; 3] = [BufferFlag::Host, BufferFlag::Rdma, BufferFlag::Host];
const UNAVAILABLE: &str = "Buffer registration unavailable or ownership unresolved";
const CLOSE_BLOCKED: &str = "Instrumentation Buffer registrations outstanding";
const ENABLE_BLOCKED: &str = "Instrumentation Buffer ownership unresolved";

fn setup(case: &str) -> (Session, InstrumentationChannel, ChannelView) {
    let (session, owner) = metadata::setup(&format!("{FIXTURE}{case}"));
    let view: ams_mel_ir::ChannelView = owner.channel_view().unwrap();
    (session, owner, view)
}

fn open_buffer(session: &Session, pattern: u8) -> (HostBuffer, BufferInfo) {
    // The mock checks both size and signed context on every dispatch.
    let mut buffer: ams_mel_ir::HostBuffer = session.open_host_buffer(16, -20).unwrap();
    buffer.write_storage(0, &[pattern; 16]).unwrap();
    buffer.set_flags(&FLAGS).unwrap();
    let info: ams_mel_ir::BufferInfo = buffer.info().unwrap();
    assert_eq!((info.storage_size, info.provider_size), (16, 16));
    assert_eq!(
        (info.initialized_context, info.provider_context),
        (-20, -20)
    );
    assert!(info.buffer_address_matches);
    (buffer, info)
}

fn restored(buffer: &HostBuffer, info: BufferInfo, pattern: u8) {
    assert_eq!(buffer.read_storage(0, 16).unwrap(), [pattern; 16]);
    assert_eq!(buffer.info().unwrap(), info);
    assert_eq!(buffer.flags().unwrap(), FLAGS);
}

fn operation_error(
    result: Result<(), ChannelOperationError>,
    kind: ErrorKind,
    diagnostic: &str,
    native: Option<i32>,
    raw: Option<u32>,
) {
    let failure = result.unwrap_err();
    assert_eq!(failure.native_status, native, "{failure}");
    assert_eq!(failure.provider_return, raw, "{failure}");
    error(failure.error, kind, diagnostic);
}

fn refused(result: Result<(), ChannelOperationError>) {
    operation_error(
        result,
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        Some(AMS_MEL_PROVIDER_FAILED),
        None,
    );
}

fn buffer_blocked(buffer: &mut HostBuffer) {
    for failure in [
        buffer.info().unwrap_err(),
        buffer.read_storage(0, 16).unwrap_err(),
        buffer.write_storage(0, &[0xff; 16]).unwrap_err(),
        buffer.set_flags(&[]).unwrap_err(),
        buffer.add_flag(BufferFlag::Host).unwrap_err(),
        buffer.close().unwrap_err(),
    ] {
        assert_eq!(failure.kind(), &ErrorKind::ProviderFailed);
    }
    let failure = buffer.flags().unwrap_err();
    assert_eq!(failure.error.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(failure.native_status, Some(AMS_MEL_PROVIDER_FAILED));
    assert_eq!(failure.provider_return, None);
    assert!(buffer.is_open());
}

fn close_blocked(owner: &mut InstrumentationChannel) {
    error(
        owner.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        CLOSE_BLOCKED,
    );
    assert!(owner.is_open());
}

fn enable_blocked(owner: &mut InstrumentationChannel) {
    error(
        owner.enable().unwrap_err(),
        ErrorKind::ProviderFailed,
        ENABLE_BLOCKED,
    );
}

fn calls(register: usize, unregister: usize) {
    assert_eq!(count("application_register_entered"), register);
    assert_eq!(count("application_unregister_entered"), unregister);
    // A per-attachment map checks the exact provider Buffer object (including
    // its original shared owner) and the original backing address on removal.
    assert_eq!(count("application_identity_verified"), unregister);
}

fn lifecycle(enables: usize, disables: usize, detaches: usize) {
    assert_eq!(count("instrumentation_enabled"), enables);
    assert_eq!(count("instrumentation_disabled"), disables);
    assert_eq!(count("channel_detached"), detaches);
}

fn retired(channels: usize, buffers: usize) {
    shutdown(5_000).unwrap();
    assert_eq!(count("instrumentation_channel_destroyed"), channels);
    assert_eq!(count("foundation_buffer_destroyed_with_storage"), buffers);
    assert_eq!(count("library_unloaded"), 1);
}

fn admission() {
    let (session, mut owner, mut view) = setup("normal");
    let mut peer_view = owner.channel_view().unwrap();
    let mut other = open(&session, &config());
    let mut wrong = other.channel_view().unwrap();
    let foreign = Session::open(provider(), format!("{FIXTURE}normal"), "").unwrap();
    let (mut alien, alien_info) = open_buffer(&foreign, 0x42);
    let (mut buffer, info) = open_buffer(&session, 0xa5);
    refused(view.register_buffer(&mut alien));
    refused(view.unregister_buffer(&mut alien));
    refused(view.unregister_buffer(&mut buffer));
    restored(&alien, alien_info, 0x42);
    calls(0, 0);

    view.register_buffer(&mut buffer).unwrap(); // before the first Enable
    refused(peer_view.register_buffer(&mut buffer));
    refused(wrong.unregister_buffer(&mut buffer));
    refused(wrong.register_buffer(&mut buffer));
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    owner.enable().unwrap();
    refused(view.unregister_buffer(&mut buffer));
    // This tests Enabled (not duplicate-registration rejection).
    let (mut spare, spare_info) = open_buffer(&session, 0x39);
    refused(view.register_buffer(&mut spare));
    restored(&spare, spare_info, 0x39);
    calls(1, 0);
    peer_view.disable().unwrap();
    buffer_blocked(&mut buffer);
    peer_view.unregister_buffer(&mut buffer).unwrap();
    restored(&buffer, info, 0xa5);
    view.register_buffer(&mut buffer).unwrap(); // after standalone Disable
    owner.enable().unwrap();
    view.disable().unwrap();
    session.close().unwrap(); // The exact Session graph still belongs to its children.
    peer_view.unregister_buffer(&mut buffer).unwrap();
    restored(&buffer, info, 0xa5);
    buffer.close().unwrap();
    for result in [
        view.register_buffer(&mut buffer),
        view.unregister_buffer(&mut buffer),
    ] {
        operation_error(
            result,
            ErrorKind::ProviderFailed,
            "host Buffer is closed",
            None,
            None,
        );
    }
    view.close().unwrap();
    operation_error(
        view.register_buffer(&mut spare),
        ErrorKind::ProviderFailed,
        "register_buffer on a closed channel view",
        None,
        None,
    );
    operation_error(
        view.unregister_buffer(&mut spare),
        ErrorKind::ProviderFailed,
        "unregister_buffer on a closed channel view",
        None,
        None,
    );
    owner.close().unwrap();
    assert!(peer_view.is_open()); // Live wrapper, expired target, native refusal.
    refused(peer_view.register_buffer(&mut spare));
    refused(peer_view.unregister_buffer(&mut spare));
    spare.close().unwrap();
    peer_view.close().unwrap();
    wrong.close().unwrap();
    other.close().unwrap();
    alien.close().unwrap();
    foreign.close().unwrap();
    retired(2, 3);
    calls(2, 2);
    lifecycle(2, 2, 2);
}

fn multiple() {
    let (session, mut owner, mut view) = setup("multiple");
    let (mut first, first_info) = open_buffer(&session, 0x15);
    let (mut second, second_info) = open_buffer(&session, 0xe7);
    view.register_buffer(&mut first).unwrap();
    view.register_buffer(&mut second).unwrap();
    owner.enable().unwrap();
    view.disable().unwrap();
    buffer_blocked(&mut first);
    buffer_blocked(&mut second);
    close_blocked(&mut owner);
    calls(2, 0);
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
    retired(1, 2);
    calls(2, 2);
    lifecycle(1, 1, 1);
}

fn provider_failure(case: &str) {
    let (session, mut owner, mut view) = setup(case);
    let mut peer_view = owner.channel_view().unwrap();
    let mut other = open(&session, &config());
    let mut wrong = other.channel_view().unwrap();
    let (mut buffer, info) = open_buffer(&session, 0xcc);
    let (mut spare, spare_info) = open_buffer(&session, 0x22);
    let (operation, outcome) = case.split_once('-').unwrap();
    let removing = operation == "unregister";
    let result = if removing {
        view.register_buffer(&mut buffer).unwrap();
        view.unregister_buffer(&mut buffer)
    } else {
        view.register_buffer(&mut buffer)
    };
    let raw = match outcome {
        "fail" | "fail-no-retain" => Some(AMS_MEL_IR_RETURN_FAIL),
        "unsupported" => Some(AMS_MEL_IR_RETURN_NOT_SUPPORTED),
        "unimplemented" => Some(AMS_MEL_IR_RETURN_NOT_IMPLEMENTED),
        "bad-pointer" => Some(AMS_MEL_IR_RETURN_BAD_POINTER),
        "unknown" => Some(77),
        "throw" => None,
        _ => unreachable!(),
    };
    let (kind, status) = if outcome == "throw" {
        (ErrorKind::ProviderException, AMS_MEL_PROVIDER_EXCEPTION)
    } else {
        (ErrorKind::ProviderFailed, AMS_MEL_PROVIDER_FAILED)
    };
    operation_error(result, kind, UNAVAILABLE, Some(status), raw);
    calls(1, usize::from(removing));
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    enable_blocked(&mut owner);
    refused(peer_view.register_buffer(&mut buffer));
    refused(peer_view.register_buffer(&mut spare));
    refused(wrong.register_buffer(&mut buffer));
    refused(wrong.unregister_buffer(&mut buffer));
    restored(&spare, spare_info, 0x22);
    calls(1, usize::from(removing));
    lifecycle(0, 0, 0);

    // Explicit recovery only, including an entered Register that retained no
    // extra provider reference. The bridge must never retry either operation.
    peer_view.unregister_buffer(&mut buffer).unwrap();
    restored(&buffer, info, 0xcc);
    owner.enable().unwrap();
    view.disable().unwrap();
    buffer.close().unwrap();
    spare.close().unwrap();
    for view in [&mut view, &mut peer_view, &mut wrong] {
        view.close().unwrap();
    }
    other.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired(2, 2);
    calls(1, 1 + usize::from(removing));
    lifecycle(1, 1, 2);
}

fn retained_reference(close_reconciles: bool) {
    let (session, mut owner, mut view) = setup("retain-unregistered");
    let (mut buffer, info) = open_buffer(&session, 0x7c);
    view.register_buffer(&mut buffer).unwrap();
    view.unregister_buffer(&mut buffer).unwrap();
    refused(view.unregister_buffer(&mut buffer));
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    enable_blocked(&mut owner);
    calls(1, 1);
    session.close().unwrap();
    let pin = Pin::loaded();
    // SAFETY: known mock symbol under a live DSO pin; releases only the mock's
    // extra provider reference. Neither the facade nor Rust forces release.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_registration_drop_retained".as_ptr());
        assert!(!symbol.is_null());
        let release: unsafe extern "C" fn() = std::mem::transmute(symbol);
        release();
    }
    drop(pin);
    close_blocked(&mut owner); // Provider release has not yet reconciled it.
    enable_blocked(&mut owner);
    refused(view.unregister_buffer(&mut buffer));
    if close_reconciles {
        buffer.close().unwrap(); // No access after release and before Close.
        assert!(!buffer.is_open());
    } else {
        restored(&buffer, info, 0x7c);
        assert!(buffer.is_open());
    }
    owner.enable().unwrap();
    view.disable().unwrap();
    owner.close().unwrap(); // Access-only path: still before Buffer Close.
    buffer.close().unwrap();
    view.close().unwrap();
    retired(1, 1);
    calls(1, 1);
    lifecycle(1, 1, 1);
}

fn failed_lifecycle(case: &str) {
    let (session, mut owner, mut view) = setup(case);
    let (mut buffer, _) = open_buffer(&session, 0xdd);
    view.register_buffer(&mut buffer).unwrap();
    let disabling = case == "disable-failed";
    if disabling {
        owner.enable().unwrap();
        operation_error(
            view.disable(),
            ErrorKind::ProviderFailed,
            "Instrumentation disable or deferred cleanup failed",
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
    operation_error(
        view.disable(),
        ErrorKind::ProviderFailed,
        "channel is expired, ineligible, or standalone Disable is unsupported",
        Some(AMS_MEL_PROVIDER_FAILED),
        None,
    );
    refused(view.unregister_buffer(&mut buffer));
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    session.close().unwrap();
    view.close().unwrap();
    drop(buffer);
    drop(owner);
    // No admitted requests or provider workers in these fixtures. The graph
    // is intentionally retained; Timeout is not successful retirement.
    assert_eq!(shutdown(0).unwrap_err().kind(), &ErrorKind::Timeout);
    calls(1, 0);
    lifecycle(1, usize::from(disabling), 0);
    assert_eq!(count("foundation_buffer_destroyed_with_storage"), 0);
    assert_eq!(count("instrumentation_channel_destroyed"), 0);
    assert_eq!(count("library_unloaded"), 0);
}

struct Reentry {
    view: ChannelView,
    unattached: HostBuffer,
    registered: HostBuffer,
    owner: Option<InstrumentationChannel>,
    results: Option<ReentryResults>,
}

struct ReentryResults {
    register: Result<(), ChannelOperationError>,
    unregister: Result<(), ChannelOperationError>,
    disable: Result<(), ChannelOperationError>,
    typed: Option<[Result<(), Error>; 2]>,
}

thread_local! {
    static REENTRY: RefCell<Option<Reentry>> = const { RefCell::new(None) };
}

extern "C" fn reenter() {
    REENTRY.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.results = Some(ReentryResults {
                register: probe.view.register_buffer(&mut probe.unattached),
                unregister: probe.view.unregister_buffer(&mut probe.registered),
                disable: probe.view.disable(),
                typed: probe
                    .owner
                    .as_mut()
                    .map(|owner| [owner.enable(), owner.close()]),
            });
        }
    });
}

fn check_reentry(pin: &Pin, hook: &std::ffi::CStr, typed: bool, action: impl FnOnce()) {
    // SAFETY: all three mock hooks have the same verified signature, are
    // one-shot and synchronous, and use independent same-thread owners.
    unsafe {
        let symbol = dlsym(pin.0, hook.as_ptr());
        assert!(!symbol.is_null());
        let install: unsafe extern "C" fn(Option<extern "C" fn()>) = std::mem::transmute(symbol);
        install(Some(reenter));
        action();
        install(None);
    }
    let results = REENTRY.with_borrow_mut(|slot| slot.as_mut().unwrap().results.take().unwrap());
    refused(results.register);
    refused(results.unregister);
    operation_error(
        results.disable,
        ErrorKind::ProviderFailed,
        "channel is expired, ineligible, or standalone Disable is unsupported",
        Some(AMS_MEL_PROVIDER_FAILED),
        None,
    );
    assert_eq!(results.typed.is_some(), typed);
    if let Some([enable, close]) = results.typed {
        error(
            enable.unwrap_err(),
            ErrorKind::ProviderFailed,
            ENABLE_BLOCKED,
        );
        error(close.unwrap_err(), ErrorKind::ProviderFailed, CLOSE_BLOCKED);
        REENTRY
            .with_borrow(|slot| assert!(slot.as_ref().unwrap().owner.as_ref().unwrap().is_open()));
    }
}

fn reentry(transient: bool) {
    let (session, owner, mut view) = setup(if transient { "transient" } else { "reentry" });
    let (mut outer, outer_info) = open_buffer(&session, 0xaa);
    let (unattached, unattached_info) = open_buffer(&session, 0x32);
    let (mut registered, registered_info) = open_buffer(&session, 0xbc);
    view.register_buffer(&mut registered).unwrap();
    let second_view = owner.channel_view().unwrap();
    let mut owner = Some(owner);
    REENTRY.with_borrow_mut(|slot| {
        *slot = Some(Reentry {
            view: second_view,
            unattached,
            registered,
            // Register/Unregister borrow only the outer view and Buffer.
            // A lifecycle call instead borrows the typed owner outside the hook.
            owner: if transient { None } else { owner.take() },
            results: None,
        });
    });
    let pin = Pin::loaded();
    if transient {
        check_reentry(&pin, c"mock_enable_reentry", false, || {
            owner.as_mut().unwrap().enable().unwrap()
        });
        check_reentry(&pin, c"mock_disable_reentry", false, || {
            view.disable().unwrap()
        });
        calls(1, 0);
        lifecycle(1, 1, 0);
        view.register_buffer(&mut outer).unwrap();
        view.unregister_buffer(&mut outer).unwrap();
    } else {
        check_reentry(&pin, c"mock_registration_reentry", true, || {
            view.register_buffer(&mut outer).unwrap()
        });
        calls(2, 0);
        check_reentry(&pin, c"mock_registration_reentry", true, || {
            view.unregister_buffer(&mut outer).unwrap()
        });
        calls(2, 1);
        lifecycle(0, 0, 0);
    }
    drop(pin);
    let mut probe = REENTRY.with_borrow_mut(|slot| slot.take().unwrap());
    let mut owner = owner.or(probe.owner.take()).unwrap();
    restored(&outer, outer_info, 0xaa);
    restored(&probe.unattached, unattached_info, 0x32);
    buffer_blocked(&mut probe.registered);
    close_blocked(&mut owner);
    probe.view.unregister_buffer(&mut probe.registered).unwrap();
    restored(&probe.registered, registered_info, 0xbc);
    probe.registered.close().unwrap();
    probe.unattached.close().unwrap();
    probe.view.close().unwrap();
    outer.close().unwrap();
    view.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired(1, 3);
    calls(2, 2);
    lifecycle(usize::from(transient), usize::from(transient), 1);
}

fn comms_report(request_id: u32) -> CommsTestReport {
    CommsTestReport {
        command_id: 20,
        request_id,
    }
}

fn typed_report(command_id: u32) -> InstrumentationReport {
    InstrumentationReport {
        command_id,
        size: 0x89ab_cdef,
        timestamp_ns: -8_765_432_109,
        priority: InstrumentationPriority::Debug,
    }
}

fn stream_counts(
    typed: &InstrumentationMetadataStream,
    common: &mut CommsMetadataStream,
    arrivals: u64,
    typed_drops: u64,
    common_drops: u64,
) {
    assert_eq!(
        typed.counters().unwrap(),
        metadata::counters(arrivals, typed_drops, 0)
    );
    assert_eq!(
        common.counters().unwrap(),
        CommsMetadataCounters {
            events_received: arrivals,
            events_dropped_queue_full: common_drops,
            malformed_or_unsupported: 0,
        }
    );
}

fn unregister_fails(view: &mut ChannelView, buffer: &mut HostBuffer) {
    operation_error(
        view.unregister_buffer(buffer),
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        Some(AMS_MEL_PROVIDER_FAILED),
        Some(AMS_MEL_IR_RETURN_FAIL),
    );
}

fn metadata_fifo() {
    let (session, mut owner, mut view) = setup("unregister-fail-metadata");
    let (mut buffer, info) = open_buffer(&session, 0x53);
    let mut typed = owner.open_metadata(1).unwrap();
    let mut common = view.open_comms_metadata(2).unwrap();
    stream_counts(&typed, &mut common, 0, 0, 0);

    view.register_buffer(&mut buffer).unwrap(); // 21 and (20, 1)
    stream_counts(&typed, &mut common, 1, 0, 0);
    owner.enable().unwrap();
    view.disable().unwrap();
    stream_counts(&typed, &mut common, 1, 0, 0);
    close_blocked(&mut owner);
    unregister_fails(&mut view, &mut buffer); // 22 drops; (20, 2) queues.
    stream_counts(&typed, &mut common, 2, 1, 0);
    let first = typed.receive(0).unwrap();
    assert_eq!(first, typed_report(21));
    assert_eq!(typed.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    calls(1, 1);
    view.unregister_buffer(&mut buffer).unwrap(); // 22 queues; (20, 2) drops.
    restored(&buffer, info, 0x53);
    stream_counts(&typed, &mut common, 3, 1, 1);
    buffer.close().unwrap();
    view.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();

    let saved = [common.receive(0).unwrap(), common.receive(0).unwrap()];
    assert_eq!(saved, [comms_report(1), comms_report(2)]);
    assert_eq!(typed.receive(0).unwrap(), typed_report(22));
    assert_eq!(
        typed.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(
        common.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    stream_counts(&typed, &mut common, 3, 1, 1);
    typed.close().unwrap();
    common.close().unwrap();
    retired(1, 1);
    assert_eq!(first, typed_report(21)); // Owned copies outlive the provider.
    assert_eq!(saved, [comms_report(1), comms_report(2)]);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    assert_eq!(count("common_comms_registration"), 1);
    calls(1, 2);
    lifecycle(1, 1, 1);
}

fn observer_close(close_typed: bool) {
    let (session, mut owner, mut view) = setup("unregister-fail-metadata");
    let (mut buffer, info) = open_buffer(&session, 0x61);
    let mut typed = owner.open_metadata(3).unwrap();
    let mut common = view.open_comms_metadata(3).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    unregister_fails(&mut view, &mut buffer);
    if close_typed {
        typed.close().unwrap();
    } else {
        common.close().unwrap();
    }
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    enable_blocked(&mut owner);
    calls(1, 1);
    view.unregister_buffer(&mut buffer).unwrap();
    restored(&buffer, info, 0x61);
    buffer.close().unwrap();
    view.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    if close_typed {
        assert_eq!(common.counters().unwrap().events_received, 3);
        for id in [1, 2, 2] {
            assert_eq!(common.receive(0).unwrap(), comms_report(id));
        }
        assert_eq!(
            common.receive(0).unwrap_err().kind(),
            &ErrorKind::StreamStopped
        );
        common.close().unwrap();
    } else {
        assert_eq!(typed.counters().unwrap(), metadata::counters(3, 0, 0));
        for id in [21, 22, 22] {
            assert_eq!(typed.receive(0).unwrap(), typed_report(id));
        }
        assert_eq!(
            typed.receive(0).unwrap_err().kind(),
            &ErrorKind::StreamStopped
        );
        typed.close().unwrap();
    }
    retired(1, 1);
    calls(1, 2);
    lifecycle(0, 0, 1);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    assert_eq!(count("common_comms_registration"), 1);
}

fn promise_counts(pin: &Pin, expected_released: u64) {
    let (mut submitted, mut released) = (0, 0);
    // SAFETY: exact mock signature and output slots. Operation 0 is a
    // read-only snapshot; it neither publishes a value nor releases a promise.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_completion_gate".as_ptr());
        assert!(!symbol.is_null());
        let snapshot: unsafe extern "C" fn(u32, u64, *mut u64, *mut u64) -> i32 =
            std::mem::transmute(symbol);
        assert_eq!(snapshot(0, 0, &mut submitted, &mut released), 1);
    }
    assert_eq!((submitted, released), (3, expected_released));
}

fn pending_requests() {
    let (session, mut owner, mut view) = setup("unregister-fail-metadata");
    let (mut buffer, info) = open_buffer(&session, 0x74);
    let mut keep = view.send_keepalive().unwrap(); // Already admitted before Register.
    view.register_buffer(&mut buffer).unwrap();
    owner.enable().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    let mut level = owner.submit_level(&LEVEL).unwrap();
    let pin = Pin::loaded();
    promise_counts(&pin, 0);
    view.disable().unwrap();
    close_blocked(&mut owner);
    unregister_fails(&mut view, &mut buffer);
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    view.unregister_buffer(&mut buffer).unwrap();
    restored(&buffer, info, 0x74);
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);

    promise_counts(&pin, 0);
    buffer.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    owner.close().unwrap();
    assert!(!owner.is_open());
    lifecycle(1, 1, 0);
    pin.release(MOCK_COMMS);
    promise_counts(&pin, 1);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    assert_eq!(comms.wait(0).unwrap(), COMMS);
    comms.close().unwrap();
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(MOCK_KEEPALIVE);
    promise_counts(&pin, 2);
    assert_eq!(keep.wait(5_000).unwrap(), KEEPALIVE);
    keep.close().unwrap();
    assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    lifecycle(1, 1, 0); // The admitted level claim still prevents detach.
    pin.release(MOCK_LEVEL);
    promise_counts(&pin, 3);
    assert_eq!(level.wait(5_000).unwrap(), LEVEL_RESULT);
    assert_eq!(level.wait(0).unwrap(), LEVEL_RESULT);
    level.close().unwrap();
    drop(pin);
    retired(1, 1);
    for family in [PROBE_KEEPALIVE, PROBE_COMMS, PROBE_LEVEL] {
        let mut observed = 0;
        // SAFETY: after successful public shutdown, drain the existing
        // test-only final-owner notification count into a live u64.
        assert_eq!(
            unsafe { ams_mel_test_completion_owner_notify(family, 0, 0, &mut observed) },
            1
        );
        assert_eq!(observed, 1, "final-owner count for family {family}");
    }
    for event in ["keepalive_sent", "comms_sent", "instrumentation_level_sent"] {
        assert_eq!(count(event), 1, "{event}");
    }
    calls(1, 2);
    lifecycle(1, 1, 1);
}

macro_rules! scenarios {
    ($($name:ident => $case:literal),+ $(,)?) => {
        $(#[test]
        fn $name() { check_child(concat!("buffer-", $case)); })+
    };
}

scenarios! {
    exact_identity_and_parent_close => "normal",
    independently_registered_buffers => "multiple",
    retained_until_access_reconciles => "retained-access",
    retained_until_close_reconciles => "retained-close",
    register_fail => "register-fail",
    register_fail_without_provider_reference => "register-fail-no-retain",
    register_not_supported => "register-unsupported",
    register_not_implemented => "register-unimplemented",
    register_bad_pointer => "register-bad-pointer",
    register_unknown_return => "register-unknown",
    register_exception => "register-throw",
    unregister_fail => "unregister-fail",
    unregister_fail_without_provider_reference => "unregister-fail-no-retain",
    unregister_not_supported => "unregister-unsupported",
    unregister_not_implemented => "unregister-unimplemented",
    unregister_bad_pointer => "unregister-bad-pointer",
    unregister_unknown_return => "unregister-unknown",
    unregister_exception => "unregister-throw",
    intentionally_retained_failed_enable => "enable-failed",
    intentionally_retained_failed_disable => "disable-failed",
    synchronous_provider_reentry => "reentry",
    transient_lifecycle_reentry => "transient",
    independent_metadata_fifo => "metadata-fifo",
    typed_observer_close_is_not_reconciliation => "close-typed",
    common_observer_close_is_not_reconciliation => "close-common",
    requests_defer_teardown_after_reconciliation => "requests",
    public_example => "example",
}

pub(super) fn run(case: &str) {
    match case {
        "normal" => admission(),
        "multiple" => multiple(),
        "retained-access" => retained_reference(false),
        "retained-close" => retained_reference(true),
        "reentry" => reentry(false),
        "transient" => reentry(true),
        "metadata-fifo" => metadata_fifo(),
        "close-typed" => observer_close(true),
        "close-common" => observer_close(false),
        "requests" => pending_requests(),
        "example" => {
            buffer_registration_example::run(&provider()).unwrap();
            calls(1, 1);
            lifecycle(1, 1, 1);
            assert_eq!(count("library_unloaded"), 1);
        }
        "enable-failed" | "disable-failed" => {
            failed_lifecycle(case);
            // Do not run DSO exit handlers for an intentionally retained
            // graph. The parent reaps this child before removing the log.
            use std::io::Write;
            let mut out = std::io::stdout().lock();
            writeln!(out, "INSTRUMENTATION_CHILD_COMPLETE buffer-{case}").unwrap();
            out.flush().unwrap();
            unsafe extern "C" {
                fn _Exit(status: i32) -> !;
            }
            // SAFETY: isolated fixture child, with its completion marker flushed.
            unsafe { _Exit(0) }
        }
        _ => provider_failure(case),
    }
}
