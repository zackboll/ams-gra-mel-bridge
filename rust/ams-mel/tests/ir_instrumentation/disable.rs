//! Instrumentation standalone Disable through public safe Rust owners.
//! Only the compiled fixture controls and final-owner probes use test FFI.
use super::*;
use ams_mel_sys::{
    AMS_MEL_IR_RETURN_BAD_POINTER, AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
    AMS_MEL_IR_RETURN_NOT_SUPPORTED, AMS_MEL_PROVIDER_EXCEPTION, AMS_MEL_PROVIDER_FAILED,
};
use std::{cell::RefCell, ffi::CStr};

const UNAVAILABLE: &str = "channel is expired, ineligible, or standalone Disable is unsupported";
const REFUSAL: &str = "Instrumentation disable or deferred cleanup failed";
const EXCEPTION: &str = "provider exception during Instrumentation disable";
const STICKY: &str = "Instrumentation disable failed";
const DETACH: &str = "Instrumentation detach failed; provider state retained";
const ENABLE_ID: u32 = LEVEL.command_id;
const DISABLE_ID: u32 = 0xe123_4568;

fn fixture(case: &str) -> (Session, InstrumentationChannel) {
    metadata::setup(&format!("instr-disable035-{case}"))
}

fn report(command_id: u32) -> InstrumentationReport {
    InstrumentationReport {
        command_id,
        size: 0x89ab_cdef,
        timestamp_ns: -8_765_432_109,
        priority: InstrumentationPriority::Debug,
    }
}

fn receive(stream: &mut InstrumentationMetadataStream, id: u32) -> InstrumentationReport {
    let actual = stream.receive(0).unwrap();
    assert_eq!(actual, report(id));
    actual
}

fn empty(stream: &mut InstrumentationMetadataStream, kind: ErrorKind) {
    assert_eq!(stream.receive(0).unwrap_err().kind(), &kind);
}

fn counters(stream: &InstrumentationMetadataStream, received: u64, dropped: u64) {
    assert_eq!(
        stream.counters().unwrap(),
        metadata::counters(received, dropped, 0)
    );
}

fn calls(enables: usize, disables: usize, detached: usize) {
    assert_eq!(count("channel_attached"), 1);
    assert_eq!(count("instrumentation_enabled"), enables);
    assert_eq!(count("instrumentation_disabled"), disables);
    assert_eq!(count("channel_detached"), detached);
}

fn retired() {
    shutdown(5_000).unwrap();
    assert_eq!(count("instrumentation_channel_destroyed"), 1);
    assert_eq!(count("library_unloaded"), 1);
}

fn operation_error(
    actual: ChannelOperationError,
    kind: ErrorKind,
    diagnostic: &str,
    status: Option<i32>,
    returned: Option<u32>,
) {
    error(actual.error, kind, diagnostic);
    assert_eq!(actual.native_status, status);
    assert_eq!(actual.provider_return, returned);
}

fn unavailable(actual: ChannelOperationError) {
    operation_error(
        actual,
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        Some(AMS_MEL_PROVIDER_FAILED),
        None,
    );
}

fn refusal(actual: ChannelOperationError, returned: u32) {
    operation_error(
        actual,
        ErrorKind::ProviderFailed,
        REFUSAL,
        Some(AMS_MEL_PROVIDER_FAILED),
        Some(returned),
    );
}

fn failed(actual: Error, diagnostic: &str) {
    error(actual, ErrorKind::ProviderFailed, diagnostic);
}

fn refused_typed(owner: &mut InstrumentationChannel) {
    failed(
        owner.submit_level(&LEVEL).unwrap_err(),
        "Instrumentation channel is not enabled",
    );
}

fn refused_common(view: &mut ChannelView) {
    assert_eq!(
        view.send_keepalive().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        view.submit_comms_test(IDS).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
}

fn cycles() {
    let (session, mut owner) = fixture("cycles");
    let mut first = owner.channel_view().unwrap();
    let mut second = owner.channel_view().unwrap();
    let mut survivor = owner.channel_view().unwrap();
    let attached = owner.capabilities().unwrap();
    let mut stream = owner.open_metadata(2).unwrap();
    first.disable().unwrap();
    second.disable().unwrap();
    calls(0, 0, 0);
    empty(&mut stream, ErrorKind::Timeout);
    counters(&stream, 0, 0);
    session.close().unwrap();

    owner.enable().unwrap();
    counters(&stream, 1, 0);
    owner.enable().unwrap();
    counters(&stream, 1, 0);
    first.disable().unwrap();
    counters(&stream, 2, 0);
    second.disable().unwrap();
    counters(&stream, 2, 0);
    calls(1, 1, 0);
    assert!(owner.is_open());
    assert_eq!(owner.capabilities().unwrap(), attached);
    assert_eq!(second.capabilities().unwrap(), attached);
    first.close().unwrap();
    assert!(!first.is_open());
    operation_error(
        first.disable().unwrap_err(),
        ErrorKind::ProviderFailed,
        "disable on a closed channel view",
        None,
        None,
    );
    assert!(owner.is_open());

    owner.enable().unwrap(); // Full FIFO: drop the incoming Enable report.
    counters(&stream, 3, 1);
    let saved_enable = receive(&mut stream, ENABLE_ID);
    let saved_disable = receive(&mut stream, DISABLE_ID);
    empty(&mut stream, ErrorKind::Timeout);
    second.disable().unwrap();
    owner.enable().unwrap();
    counters(&stream, 5, 1);
    receive(&mut stream, DISABLE_ID);
    receive(&mut stream, ENABLE_ID);
    survivor.disable().unwrap();
    counters(&stream, 6, 1);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    assert_eq!(count("instrumentation_lifecycle_callback_returned"), 6);
    calls(3, 3, 0);
    owner.close().unwrap(); // No replay of the third standalone Disable.
    assert!(!owner.is_open());
    assert!(second.is_open() && survivor.is_open());
    unavailable(second.disable().unwrap_err()); // The native target expired.
    calls(3, 3, 1);
    retired(); // Weak views and metadata observer are still alive.
    unavailable(survivor.disable().unwrap_err());
    receive(&mut stream, DISABLE_ID);
    empty(&mut stream, ErrorKind::StreamStopped);
    counters(&stream, 6, 1);
    stream.close().unwrap();
    second.close().unwrap();
    survivor.close().unwrap();
    assert_eq!(saved_enable, report(ENABLE_ID));
    assert_eq!(saved_disable, report(DISABLE_ID));
}

fn late_registration() {
    let (session, mut owner) = fixture("metadata-late");
    let mut view = owner.channel_view().unwrap();
    owner.enable().unwrap();
    view.disable().unwrap();
    assert_eq!(count("instrumentation_callback_registered"), 0);
    let mut stream = owner.open_metadata(2).unwrap();
    empty(&mut stream, ErrorKind::Timeout);
    counters(&stream, 0, 0);
    owner.enable().unwrap();
    view.disable().unwrap();
    counters(&stream, 2, 0);
    assert_eq!(
        owner.open_metadata(2).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    assert_eq!(count("instrumentation_callback_registered"), 1);
    calls(2, 2, 0);
    owner.close().unwrap();
    receive(&mut stream, ENABLE_ID);
    receive(&mut stream, DISABLE_ID);
    empty(&mut stream, ErrorKind::StreamStopped);
    counters(&stream, 2, 0);
    stream.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    calls(2, 2, 1);
    retired();
}

fn provider_failure(case: &str, returned: Option<u32>) {
    let (session, mut owner) = fixture(case);
    let mut view = owner.channel_view().unwrap();
    let mut stream = owner.open_metadata(2).unwrap();
    owner.enable().unwrap();
    let result = view.disable().unwrap_err();
    if let Some(returned) = returned {
        refusal(result, returned);
    } else {
        operation_error(
            result,
            ErrorKind::ProviderException,
            EXCEPTION,
            Some(AMS_MEL_PROVIDER_EXCEPTION),
            None,
        );
    }
    unavailable(view.disable().unwrap_err()); // Live target, but sticky Failed.
    failed(
        owner.enable().unwrap_err(),
        "Instrumentation channel is not attachable",
    );
    refused_typed(&mut owner);
    refused_common(&mut view);
    assert_eq!(
        owner.capabilities().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        view.capabilities().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        owner.open_metadata(1).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    assert_eq!(count("instrumentation_callback_registered"), 1);
    assert_eq!(count("instrumentation_level_sent"), 0);
    assert_eq!(count("keepalive_sent"), 0);
    assert_eq!(count("comms_sent"), 0);
    calls(1, 1, 0);
    // Failed lifecycle does not discard already-queued reports or stop reception.
    receive(&mut stream, ENABLE_ID);
    if case == "throw-after" {
        receive(&mut stream, DISABLE_ID);
    }
    empty(&mut stream, ErrorKind::Timeout);
    failed(owner.close().unwrap_err(), STICKY);
    assert!(!owner.is_open());
    empty(&mut stream, ErrorKind::ProviderFailed);
    unavailable(view.disable().unwrap_err());
    drop(owner);
    calls(1, 1, 1);
    session.close().unwrap();
    retired();
    stream.close().unwrap();
    view.close().unwrap();
}

// These probes are cumulative. An unadmitted WorkerInput also notifies on
// destruction, so only drain when every claimed future of this family is ready.
fn notifications(family: u32, expected: u64) {
    let mut observed = 0;
    // SAFETY: native test probe operation 0 drains notifications into a live u64.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(family, 0, 0, &mut observed) },
        1
    );
    assert_eq!(observed, expected, "completion probe family {family}");
}

fn independent_requests() {
    let (session, mut owner) = fixture("requests");
    let mut view = owner.channel_view().unwrap();
    let mut stream = owner.open_metadata(4).unwrap();
    let pin = Pin::loaded();
    owner.enable().unwrap();
    let mut level = owner
        .submit_level(&InstrumentationLevelCommand {
            command_id: DISABLE_ID,
            ..LEVEL
        })
        .unwrap();
    let mut keep = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    view.disable().unwrap();
    receive(&mut stream, ENABLE_ID);
    receive(&mut stream, DISABLE_ID); // Same command ID, but not a future result.
    assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    refused_typed(&mut owner); // Creates one unadmitted LEVEL probe input.
    assert_eq!(count("instrumentation_level_sent"), 1);

    pin.release(MOCK_LEVEL);
    assert_eq!(level.wait(5_000).unwrap(), LEVEL_RESULT);
    assert_eq!(level.wait(0).unwrap(), LEVEL_RESULT);
    level.close().unwrap();
    notifications(PROBE_LEVEL, 2);
    empty(&mut stream, ErrorKind::Timeout);
    counters(&stream, 2, 0);
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(MOCK_KEEPALIVE);
    assert_eq!(keep.wait(5_000).unwrap(), KEEPALIVE);
    assert_eq!(keep.wait(0).unwrap(), KEEPALIVE);
    keep.close().unwrap();
    notifications(PROBE_KEEPALIVE, 1);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(MOCK_COMMS);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    assert_eq!(comms.wait(0).unwrap(), COMMS);
    comms.close().unwrap();
    notifications(PROBE_COMMS, 1);
    assert_eq!(count("instrumentation_level_sent"), 1);
    assert_eq!(count("keepalive_sent"), 1);
    assert_eq!(count("comms_sent"), 1);

    // Attached admits both common sends, but a new typed send requires Enable.
    let mut keep = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    owner.enable().unwrap();
    let mut abandoned = owner.submit_level(&LEVEL).unwrap();
    assert_eq!(abandoned.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    abandoned.close().unwrap();
    owner.close().unwrap();
    assert!(!owner.is_open());
    session.close().unwrap();
    receive(&mut stream, ENABLE_ID);
    empty(&mut stream, ErrorKind::StreamStopped);
    unavailable(view.disable().unwrap_err()); // Closed, still claimed by the workers.
    refused_common(&mut view); // One unadmitted input in each common probe family.
    calls(2, 1, 0);
    pin.release(MOCK_KEEPALIVE);
    assert_eq!(keep.wait(5_000).unwrap(), KEEPALIVE);
    keep.close().unwrap();
    notifications(PROBE_KEEPALIVE, 3);
    pin.release(MOCK_COMMS);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    comms.close().unwrap();
    notifications(PROBE_COMMS, 3);
    calls(2, 1, 0); // Only the observerless level claim is left.
    assert_eq!(count("instrumentation_channel_destroyed"), 0);
    pin.release(MOCK_LEVEL);
    notifications(PROBE_LEVEL, 3);
    drop(pin);
    retired();
    calls(2, 2, 1); // Close owed a Disable for the second cycle only.
    assert_eq!(count("instrumentation_level_sent"), 2);
    assert_eq!(count("keepalive_sent"), 2);
    assert_eq!(count("comms_sent"), 2);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    counters(&stream, 4, 0); // Close-only Disable's callback was not admitted.
    empty(&mut stream, ErrorKind::StreamStopped);
    stream.close().unwrap();
    view.close().unwrap();
}

fn detach_retry(case: &str) {
    let (session, mut owner) = fixture(case);
    let mut view = owner.channel_view().unwrap();
    let mut stream = owner.open_metadata(2).unwrap();
    owner.enable().unwrap();
    match case {
        "detach-fail" => view.disable().unwrap(),
        "sticky-detach" => refusal(view.disable().unwrap_err(), AMS_MEL_IR_RETURN_FAIL),
        "close-retry" => (), // The first Disable occurs inside typed Close.
        _ => unreachable!(),
    }
    failed(owner.close().unwrap_err(), DETACH);
    assert!(owner.is_open());
    assert_eq!(count("channel_detach_failed"), 1);
    assert_eq!(count("instrumentation_channel_destroyed"), 0);
    calls(1, 1, 0);
    unavailable(view.disable().unwrap_err());
    failed(
        owner.enable().unwrap_err(),
        "Instrumentation channel is not attachable",
    );
    receive(&mut stream, ENABLE_ID);
    if case == "detach-fail" {
        receive(&mut stream, DISABLE_ID);
    }
    empty(&mut stream, ErrorKind::ProviderFailed);
    let retry = owner.close();
    if case == "detach-fail" {
        retry.unwrap();
    } else {
        failed(retry.unwrap_err(), STICKY);
    }
    assert!(!owner.is_open());
    empty(&mut stream, ErrorKind::ProviderFailed); // Successful detach cannot erase failure.
    drop(owner);
    calls(1, if case == "close-retry" { 2 } else { 1 }, 1);
    assert_eq!(count("channel_detach_failed"), 1);
    session.close().unwrap();
    retired();
    stream.close().unwrap();
    view.close().unwrap();
}

fn deferred_cleanup(sticky: bool) {
    let (session, mut owner) = fixture(if sticky { "fail" } else { "deferred-detach" });
    let mut view = owner.channel_view().unwrap();
    let mut stream = owner.open_metadata(2).unwrap();
    let pin = Pin::loaded();
    owner.enable().unwrap();
    let mut keep = view.send_keepalive().unwrap();
    if sticky {
        refusal(view.disable().unwrap_err(), AMS_MEL_IR_RETURN_FAIL);
        assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
        failed(owner.close().unwrap_err(), STICKY);
    } else {
        view.disable().unwrap();
        assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
        owner.close().unwrap();
    }
    assert!(!owner.is_open());
    drop(owner);
    session.close().unwrap();
    assert_eq!(count("channel_detach_failed"), 0);
    calls(1, 1, 0);
    pin.release(MOCK_KEEPALIVE);
    for timeout in [5_000, 0] {
        failed(
            keep.wait(timeout).unwrap_err(),
            "deferred Instrumentation cleanup failed",
        );
    }
    keep.close().unwrap();
    notifications(PROBE_KEEPALIVE, 1);
    drop(pin);
    receive(&mut stream, ENABLE_ID);
    if !sticky {
        receive(&mut stream, DISABLE_ID);
    }
    empty(&mut stream, ErrorKind::ProviderFailed);
    assert_eq!(count("keepalive_sent"), 1);
    if sticky {
        calls(1, 1, 1);
        assert_eq!(count("channel_detach_failed"), 0);
        retired();
    } else {
        calls(1, 1, 0);
        assert_eq!(count("channel_detach_failed"), 1);
        assert_eq!(shutdown(0).unwrap_err().kind(), &ErrorKind::Timeout);
        assert_eq!(count("instrumentation_channel_destroyed"), 0);
        assert_eq!(count("library_unloaded"), 0);
    }
    stream.close().unwrap();
    view.close().unwrap();
}

fn buffer_obligation() {
    let (session, mut owner) = metadata::setup("registration020-instrumentation-complete");
    let mut view = owner.channel_view().unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    let original = [0xa5; 16];
    buffer.write_storage(0, &original).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    owner.enable().unwrap();
    view.disable().unwrap();
    assert_eq!(
        buffer.read_storage(0, 16).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        buffer.write_storage(0, &[0]).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    failed(
        owner.close().unwrap_err(),
        "Instrumentation Buffer registrations outstanding",
    );
    assert!(owner.is_open());
    calls(1, 1, 0);
    assert_eq!(count("application_unregister_entered"), 0);
    view.unregister_buffer(&mut buffer).unwrap();
    assert_eq!(buffer.read_storage(0, 16).unwrap(), original);
    assert_eq!(count("application_register_entered"), 1);
    assert_eq!(count("application_unregister_entered"), 1);
    assert_eq!(count("application_identity_verified"), 1);
    buffer.close().unwrap();
    owner.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    calls(1, 1, 1);
    retired();
}

struct ViewReentry {
    view: ChannelView,
    result: Option<Result<(), ChannelOperationError>>,
}

struct OwnerReentry {
    owner: InstrumentationChannel,
    result: Option<Result<(), Error>>,
}

thread_local! {
    static VIEW_REENTRY: RefCell<Option<ViewReentry>> = const { RefCell::new(None) };
    static OWNER_REENTRY: RefCell<Option<OwnerReentry>> = const { RefCell::new(None) };
}

extern "C" fn reenter_view() {
    // The mock calls synchronously on this thread. Assert after returning to Rust.
    VIEW_REENTRY.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.result = Some(probe.view.disable());
        }
    });
}

extern "C" fn reenter_enable() {
    reenter_view();
    OWNER_REENTRY.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.result = Some(probe.owner.enable());
        }
    });
}

extern "C" fn reenter_close() {
    reenter_view();
    OWNER_REENTRY.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.result = Some(probe.owner.close());
        }
    });
}

fn install_hook(pin: &Pin, symbol: &CStr, hook: extern "C" fn()) {
    // SAFETY: both named mock setters have this signature. The caller holds a
    // loader pin through setter and hook invocation; the fixture consumes the hook.
    unsafe {
        let setter = dlsym(pin.0, symbol.as_ptr());
        assert!(!setter.is_null());
        let install: unsafe extern "C" fn(extern "C" fn()) = std::mem::transmute(setter);
        install(hook);
    }
}

fn reentry(close: bool) {
    let (session, mut owner) = fixture("reentry");
    let pin = Pin::loaded();
    let mut outer = owner.channel_view().unwrap();
    VIEW_REENTRY.set(Some(ViewReentry {
        view: owner.channel_view().unwrap(),
        result: None,
    }));
    install_hook(&pin, c"mock_enable_reentry", reenter_view);
    owner.enable().unwrap();
    let ViewReentry { mut view, result } = VIEW_REENTRY.take().unwrap();
    unavailable(
        result
            .expect("synchronous reentry during Enabling")
            .unwrap_err(),
    );
    view.close().unwrap();
    calls(1, 0, 0);

    // The outer call holds only a weak view borrow. TLS owns the distinct typed
    // owner, so its Enable/Close neither aliases the outer borrow nor crosses threads.
    VIEW_REENTRY.set(Some(ViewReentry {
        view: owner.channel_view().unwrap(),
        result: None,
    }));
    OWNER_REENTRY.set(Some(OwnerReentry {
        owner,
        result: None,
    }));
    install_hook(
        &pin,
        c"mock_disable_reentry",
        if close { reenter_close } else { reenter_enable },
    );
    outer.disable().unwrap();
    let ViewReentry { mut view, result } = VIEW_REENTRY.take().unwrap();
    unavailable(
        result
            .expect("synchronous reentry during Disabling")
            .unwrap_err(),
    );
    view.close().unwrap();
    let OwnerReentry { mut owner, result } = OWNER_REENTRY.take().unwrap();
    let result = result.expect("synchronous reentry during Disabling");
    if close {
        result.unwrap();
        assert!(!owner.is_open());
        unavailable(outer.disable().unwrap_err());
        calls(1, 1, 1);
        let trace = fs::read_to_string(env::var_os(LOG).unwrap()).unwrap();
        assert!(
            trace.find("instrumentation_disable_leaving\n").unwrap()
                < trace.find("channel_detached\n").unwrap()
        );
    } else {
        failed(
            result.unwrap_err(),
            "Instrumentation channel is not attachable",
        );
        calls(1, 1, 0);
        assert!(owner.is_open());
        outer.disable().unwrap();
        owner.close().unwrap();
    }
    calls(1, 1, 1);
    session.close().unwrap();
    drop(pin);
    retired();
    outer.close().unwrap();
}

pub(super) fn run(case: &str) {
    match case {
        "cycles" => cycles(),
        "metadata-late" => late_registration(),
        "fail" => provider_failure(case, Some(AMS_MEL_IR_RETURN_FAIL)),
        "refuse" => provider_failure(case, Some(AMS_MEL_IR_RETURN_NOT_SUPPORTED)),
        "not-implemented" => provider_failure(case, Some(AMS_MEL_IR_RETURN_NOT_IMPLEMENTED)),
        "bad-pointer" => provider_failure(case, Some(AMS_MEL_IR_RETURN_BAD_POINTER)),
        "unknown" => provider_failure(case, Some(77)),
        "throw-before" | "throw-after" => provider_failure(case, None),
        "reentry" => reentry(false),
        "reentry-close" => reentry(true),
        "requests" => independent_requests(),
        "detach-fail" | "sticky-detach" | "close-retry" => detach_retry(case),
        "deferred-sticky" => deferred_cleanup(true),
        "deferred-detach" => deferred_cleanup(false),
        "callback-close" => metadata::callback_close(true),
        "buffer" => buffer_obligation(),
        "example" => {
            disable_example::run(&provider()).unwrap();
            calls(2, 2, 1);
            assert_eq!(count("instrumentation_callback_registered"), 1);
            assert_eq!(count("instrumentation_lifecycle_callback_returned"), 4);
            assert_eq!(count("instrumentation_level_sent"), 0);
            assert_eq!(count("instrumentation_channel_destroyed"), 1);
            assert_eq!(count("library_unloaded"), 1);
        }
        _ => unreachable!("unknown standalone Disable scenario {case}"),
    }
}

#[test]
fn disable_cycles_and_weak_views() {
    check_child("disable-cycles");
}

#[test]
fn disable_registration_after_cycle() {
    check_child("disable-metadata-late");
}

#[test]
fn disable_provider_failure_matrix() {
    for case in [
        "fail",
        "refuse",
        "not-implemented",
        "bad-pointer",
        "unknown",
        "throw-before",
        "throw-after",
    ] {
        check_child(&format!("disable-{case}"));
    }
}

#[test]
fn disable_synchronous_reentry() {
    check_child("disable-reentry");
    check_child("disable-reentry-close");
}

#[test]
fn disable_pending_requests_and_retirement() {
    check_child("disable-requests");
    check_child("disable-deferred-sticky");
}

#[test]
fn disable_terminal_retry() {
    for case in [
        "disable-detach-fail",
        "disable-sticky-detach",
        "disable-close-retry",
    ] {
        check_child(case);
    }
}

#[test]
fn disable_intentionally_retained_deferred_detach() {
    check_child("disable-deferred-detach");
}

#[test]
fn disable_callback_handoff_boundary() {
    check_child("disable-callback-close");
}

#[test]
fn disable_preserves_buffer_obligation() {
    check_child("disable-buffer");
}

#[test]
fn disable_public_example() {
    check_child("disable-example");
}
