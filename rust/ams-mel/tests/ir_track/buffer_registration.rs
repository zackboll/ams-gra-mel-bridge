//! Track's inherited Buffer operations through the public Rust owners.
use super::*;
use ams_mel_sys::{
    AMS_MEL_IR_RETURN_BAD_POINTER, AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
    AMS_MEL_IR_RETURN_NOT_SUPPORTED, AMS_MEL_PROVIDER_EXCEPTION, AMS_MEL_PROVIDER_FAILED,
};
use std::cell::RefCell;

#[path = "../../../ams-mel-ir/examples/track_buffer_registration.rs"]
mod example;

const FLAGS: [BufferFlag; 3] = [BufferFlag::Host, BufferFlag::Rdma, BufferFlag::Host];
const UNAVAILABLE: &str = "Buffer registration unavailable or ownership unresolved";
const CLOSE_BLOCKED: &str = "Track Buffer registrations outstanding";
const ENABLE_BLOCKED: &str = "Track Buffer ownership unresolved";
const BUFFER_BLOCKED: &str = "standalone Buffer operation refused";

fn fixture(case: &str) -> (Session, TrackChannel, ChannelView) {
    let session = Session::open(provider(), format!("registration020-{case}"), "").unwrap();
    let owner = open(&session, &config());
    let view: ams_mel_ir::ChannelView = owner.channel_view().unwrap();
    (session, owner, view)
}

fn open_buffer(session: &Session, seed: u8) -> (HostBuffer, BufferInfo, [u8; 16]) {
    let mut buffer: ams_mel_ir::HostBuffer = session.open_host_buffer(16, -20).unwrap();
    let bytes = std::array::from_fn(|i| seed.wrapping_add(i as u8));
    buffer.write_storage(0, &bytes).unwrap();
    buffer.set_flags(&FLAGS).unwrap();
    let info = buffer.info().unwrap();
    assert_eq!((info.storage_size, info.provider_size), (16, 16));
    assert_eq!(
        (info.initialized_context, info.provider_context),
        (-20, -20)
    );
    assert!(info.buffer_address_matches);
    (buffer, info, bytes)
}

fn restored(buffer: &mut HostBuffer, info: BufferInfo, bytes: [u8; 16]) {
    assert_eq!(buffer.read_storage(0, 16).unwrap(), bytes);
    assert_eq!(buffer.info().unwrap(), info);
    assert_eq!(buffer.flags().unwrap(), FLAGS);
    buffer.write_storage(0, &bytes[..1]).unwrap();
    buffer.set_flags(&[]).unwrap();
    buffer.add_flag(BufferFlag::Host).unwrap();
    assert_eq!(buffer.flags().unwrap(), [BufferFlag::Host]);
    buffer.set_flags(&FLAGS).unwrap();
}

fn operation_error(
    result: Result<(), ChannelOperationError>,
    kind: ErrorKind,
    diagnostic: &str,
    status: Option<i32>,
    returned: Option<u32>,
) {
    let failure = result.unwrap_err();
    error(failure.error, kind, diagnostic);
    assert_eq!(failure.native_status, status);
    assert_eq!(failure.provider_return, returned);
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

fn both_refused(view: &mut ChannelView, buffer: &mut HostBuffer) {
    refused(view.register_buffer(buffer));
    refused(view.unregister_buffer(buffer));
}

fn buffer_blocked(buffer: &mut HostBuffer) {
    for failure in [
        buffer.read_storage(0, 16).unwrap_err(),
        buffer.write_storage(0, &[0; 16]).unwrap_err(),
        buffer.info().unwrap_err(),
        buffer.set_flags(&[]).unwrap_err(),
        buffer.add_flag(BufferFlag::Gpu).unwrap_err(),
        buffer.close().unwrap_err(),
    ] {
        error(failure, ErrorKind::ProviderFailed, BUFFER_BLOCKED);
    }
    let failure = buffer.flags().unwrap_err();
    error(failure.error, ErrorKind::ProviderFailed, BUFFER_BLOCKED);
    assert_eq!(failure.native_status, Some(AMS_MEL_PROVIDER_FAILED));
    assert_eq!(failure.provider_return, None);
    assert!(buffer.is_open());
}

fn close_blocked(owner: &mut TrackChannel) {
    error(
        owner.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        CLOSE_BLOCKED,
    );
    assert!(owner.is_open());
}

fn enable_blocked(owner: &mut TrackChannel) {
    error(
        owner.enable().unwrap_err(),
        ErrorKind::ProviderFailed,
        ENABLE_BLOCKED,
    );
}

fn calls(register: usize, unregister: usize) {
    assert_eq!(count("application_register_entered"), register);
    assert_eq!(count("application_register_returning"), register);
    assert_eq!(count("application_unregister_entered"), unregister);
    assert_eq!(count("application_unregister_returning"), unregister);
    // The attachment's mock verifies the originally registered Buffer and address.
    assert_eq!(count("application_identity_verified"), unregister);
    for event in [
        "buffer_registered",
        "buffer_released",
        "internal_registered",
        "application_checkout_delivered",
        "application_checkout_released",
    ] {
        assert_eq!(count(event), 0, "{event}");
    }
    // FoundationBuffer::release aborts if invoked, even without a log event.
}

fn lifecycle(enable: usize, disable: usize, detach: usize) {
    assert_eq!(count("track_enabled"), enable);
    assert_eq!(count("track_disabled"), disable);
    assert_eq!(count("channel_detached"), detach);
}

fn retired(tracks: usize, buffers: usize) {
    shutdown(5_000).unwrap();
    assert_eq!(count("track_channel_destroyed"), tracks);
    assert_eq!(count("buffer_factory_called"), buffers);
    assert_eq!(count("foundation_buffer_initialized"), buffers);
    assert_eq!(count("foundation_buffer_destroyed_with_storage"), buffers);
    assert_eq!(count("library_unloaded"), 1);
}

fn admission() {
    let (session, mut owner, mut view) = fixture("normal");
    let mut peer = owner.channel_view().unwrap();
    let mut other = open(&session, &config());
    let mut wrong = other.channel_view().unwrap();
    let mut health = session
        .open_health_channel(&HealthConfig::new(
            UciId::new([3; 16], "Health").unwrap(),
            UciId::new([4; 16], "platform").unwrap(),
            ComponentLocation::new(0.0, 0.0, 0.0, "mount", "system").unwrap(),
        ))
        .unwrap();
    let mut cross_family = health.channel_view().unwrap();
    let foreign = Session::open(provider(), "registration020-normal", "").unwrap();
    let (mut alien, alien_info, alien_bytes) = open_buffer(&foreign, 0x12);
    let (mut buffer, info, bytes) = open_buffer(&session, 0xa5);
    let (mut spare, spare_info, spare_bytes) = open_buffer(&session, 0x39);
    assert_eq!(count("channel_attached"), 3);
    both_refused(&mut view, &mut alien);
    refused(view.unregister_buffer(&mut buffer));
    restored(&mut alien, alien_info, alien_bytes);
    calls(0, 0);

    view.register_buffer(&mut buffer).unwrap();
    refused(peer.register_buffer(&mut buffer));
    both_refused(&mut wrong, &mut buffer);
    both_refused(&mut cross_family, &mut buffer);
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    lifecycle(0, 0, 0);
    calls(1, 0);
    owner.enable().unwrap();
    refused(view.unregister_buffer(&mut buffer));
    refused(view.register_buffer(&mut spare)); // Eligible Buffer, ineligible lifecycle.
    restored(&mut spare, spare_info, spare_bytes);
    calls(1, 0);
    peer.disable().unwrap();
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    lifecycle(1, 1, 0);
    view.unregister_buffer(&mut buffer).unwrap(); // Original view.
    restored(&mut buffer, info, bytes);
    lifecycle(1, 1, 0);

    session.close().unwrap(); // Neither outstanding child depends on the public slot.
    for n in 2..=3 {
        view.register_buffer(&mut buffer).unwrap(); // After successful standalone Disable.
        lifecycle(n - 1, n - 1, 0);
        owner.enable().unwrap();
        view.disable().unwrap();
        peer.unregister_buffer(&mut buffer).unwrap(); // Same attachment, different view.
        restored(&mut buffer, info, bytes);
        lifecycle(n, n, 0);
        calls(n, n);
    }
    assert_eq!(count("foundation_buffer_initialized"), 3); // No implicit acquisition.
    assert_eq!(count("channel_attached"), 3);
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
    assert!(!owner.is_open());
    assert!(peer.is_open());
    assert_eq!(count("track_channel_destroyed"), 1);
    both_refused(&mut peer, &mut spare); // Still-open wrapper, expired native target.
    spare.close().unwrap();
    other.close().unwrap();
    health.close().unwrap();
    alien.close().unwrap();
    foreign.close().unwrap();
    retired(2, 3); // Live weak views do not keep the attachments or DSO alive.
    calls(3, 3);
    lifecycle(3, 3, 3);
    for view in [&mut peer, &mut wrong, &mut cross_family] {
        view.close().unwrap();
    }
}

fn multiple() {
    let (session, mut owner, mut view) = fixture("multiple");
    let (mut first, first_info, first_bytes) = open_buffer(&session, 0x15);
    let (mut second, second_info, second_bytes) = open_buffer(&session, 0xf7);
    view.register_buffer(&mut first).unwrap();
    view.register_buffer(&mut second).unwrap();
    close_blocked(&mut owner);
    view.unregister_buffer(&mut first).unwrap();
    restored(&mut first, first_info, first_bytes);
    buffer_blocked(&mut second);
    close_blocked(&mut owner);
    calls(2, 1);
    lifecycle(0, 0, 0);
    view.unregister_buffer(&mut second).unwrap();
    restored(&mut second, second_info, second_bytes);
    first.close().unwrap();
    second.close().unwrap();
    view.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired(1, 2);
    calls(2, 2);
    lifecycle(0, 0, 1);
}

fn provider_failure(case: &str) {
    let (session, mut owner, mut view) = fixture(case);
    let mut peer = owner.channel_view().unwrap();
    let mut other = open(&session, &config());
    let mut wrong = other.channel_view().unwrap();
    let (mut buffer, info, bytes) = open_buffer(&session, 0xcc);
    let (mut spare, spare_info, spare_bytes) = open_buffer(&session, 0x22);
    let (operation, outcome) = case.split_once('-').unwrap();
    let removing = operation == "unregister";
    let failure = if removing {
        view.register_buffer(&mut buffer).unwrap();
        view.unregister_buffer(&mut buffer)
    } else {
        view.register_buffer(&mut buffer)
    };
    let returned = match outcome {
        "fail" | "fail-no-retain" | "retained" => Some(AMS_MEL_IR_RETURN_FAIL),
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
    operation_error(failure, kind, UNAVAILABLE, Some(status), returned);
    calls(1, usize::from(removing));
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    enable_blocked(&mut owner);
    refused(peer.register_buffer(&mut buffer));
    refused(view.register_buffer(&mut spare)); // Attachment-wide uncertainty gate.
    both_refused(&mut wrong, &mut buffer);
    restored(&mut spare, spare_info, spare_bytes);
    calls(1, usize::from(removing)); // All subsequent refusals were before dispatch.
    lifecycle(0, 0, 0);

    peer.unregister_buffer(&mut buffer).unwrap(); // Explicit reconciliation only.
    restored(&mut buffer, info, bytes);
    calls(1, 1 + usize::from(removing));
    owner.enable().unwrap();
    view.disable().unwrap();
    buffer.close().unwrap();
    spare.close().unwrap();
    for view in [&mut view, &mut peer, &mut wrong] {
        view.close().unwrap();
    }
    other.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired(2, 2);
    calls(1, 1 + usize::from(removing));
    lifecycle(1, 1, 2);
}

fn logical_removal(close_reconciles: bool) {
    let (session, mut owner, mut view) = fixture("retain-unregistered");
    let (mut buffer, info, bytes) = open_buffer(&session, 0x7c);
    view.register_buffer(&mut buffer).unwrap();
    view.unregister_buffer(&mut buffer).unwrap();
    both_refused(&mut view, &mut buffer);
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    enable_blocked(&mut owner);
    calls(1, 1);
    lifecycle(0, 0, 0);
    session.close().unwrap();
    let pin = Pin::loaded();
    // SAFETY: this mock-only symbol has the stated signature. The pin remains
    // live for the synchronous release of the mock's extra shared reference.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_registration_drop_retained".as_ptr());
        assert!(!symbol.is_null());
        let release: unsafe extern "C" fn() = std::mem::transmute(symbol);
        release();
    }
    drop(pin);
    close_blocked(&mut owner); // Release alone did not reconcile the bridge state.
    enable_blocked(&mut owner);
    both_refused(&mut view, &mut buffer);
    if close_reconciles {
        buffer.close().unwrap(); // No Buffer access before this Close.
        assert!(!buffer.is_open());
    } else {
        restored(&mut buffer, info, bytes);
        assert!(buffer.is_open());
    }
    owner.enable().unwrap();
    view.disable().unwrap();
    owner.close().unwrap(); // Access-only case: Buffer Close was not required.
    buffer.close().unwrap();
    view.close().unwrap();
    retired(1, 1);
    calls(1, 1);
    lifecycle(1, 1, 1);
}

fn permanently_retained(case: &str) {
    let (session, mut owner, mut view) = fixture(case);
    let (mut buffer, _, _) = open_buffer(&session, 0xdd);
    let (mut spare, spare_info, spare_bytes) = open_buffer(&session, 0x35);
    let disabling = case == "disable-failed";
    let logical = case == "retain-unregistered";
    if case == "register-retained" {
        operation_error(
            view.register_buffer(&mut buffer),
            ErrorKind::ProviderFailed,
            UNAVAILABLE,
            Some(AMS_MEL_PROVIDER_FAILED),
            Some(AMS_MEL_IR_RETURN_FAIL),
        );
    } else {
        view.register_buffer(&mut buffer).unwrap();
        match case {
            "retain-unregistered" => view.unregister_buffer(&mut buffer).unwrap(),
            "enable-failed" => error(
                owner.enable().unwrap_err(),
                ErrorKind::ProviderFailed,
                "Track enable failed; provider Return: 2",
            ),
            "disable-failed" => {
                owner.enable().unwrap();
                operation_error(
                    view.disable(),
                    ErrorKind::ProviderFailed,
                    "Track disable failed or channel is ineligible",
                    Some(AMS_MEL_PROVIDER_FAILED),
                    Some(AMS_MEL_IR_RETURN_FAIL),
                );
            }
            _ => unreachable!(),
        }
    }
    refused(view.register_buffer(&mut spare));
    if case == "register-retained" {
        // Explicit unregister could still recover; this caller abandons it.
        refused(view.register_buffer(&mut buffer));
    } else {
        both_refused(&mut view, &mut buffer);
    }
    if logical || case == "register-retained" {
        enable_blocked(&mut owner);
    } else {
        error(
            owner.enable().unwrap_err(),
            ErrorKind::ProviderFailed,
            "Track channel is not attached",
        );
        operation_error(
            view.disable(),
            ErrorKind::ProviderFailed,
            "Track disable failed or channel is ineligible",
            Some(AMS_MEL_PROVIDER_FAILED),
            None,
        );
    }
    buffer_blocked(&mut buffer);
    close_blocked(&mut owner);
    restored(&mut spare, spare_info, spare_bytes);
    spare.close().unwrap();
    session.close().unwrap();
    view.close().unwrap();
    drop(buffer);
    drop(owner);
    assert_eq!(shutdown(0).unwrap_err().kind(), &ErrorKind::Timeout);
    calls(1, usize::from(logical));
    lifecycle(
        usize::from(disabling || case == "enable-failed"),
        usize::from(disabling),
        0,
    );
    assert_eq!(count("foundation_buffer_destroyed_with_storage"), 1); // Only the spare.
    assert_eq!(count("track_channel_destroyed"), 0);
    assert_eq!(count("library_unloaded"), 0);
}

fn pending_requests() {
    let (session, mut owner, mut view) = fixture("unregister-fail");
    let (mut buffer, info, bytes) = open_buffer(&session, 0x38);
    let pin = Pin::loaded();
    let mut keep = view.send_keepalive().unwrap();
    view.register_buffer(&mut buffer).unwrap();
    owner.enable().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    view.disable().unwrap();
    operation_error(
        view.unregister_buffer(&mut buffer),
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        Some(AMS_MEL_PROVIDER_FAILED),
        Some(AMS_MEL_IR_RETURN_FAIL),
    );
    close_blocked(&mut owner);
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    calls(1, 1);
    view.unregister_buffer(&mut buffer).unwrap();
    restored(&mut buffer, info, bytes);
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    buffer.close().unwrap();
    owner.close().unwrap(); // The two claims now defer otherwise-eligible Close.
    assert!(!owner.is_open());
    session.close().unwrap();
    lifecycle(1, 1, 0);
    view.close().unwrap();
    pin.release(1);
    assert_eq!(keep.wait(5_000).unwrap(), KEEPALIVE);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    lifecycle(1, 1, 0);
    keep.close().unwrap();
    pin.release(2);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    comms.close().unwrap();
    drop(pin);
    retired(1, 1);
    calls(1, 2);
    lifecycle(1, 1, 1);
    assert_eq!(count("keepalive_sent"), 1);
    assert_eq!(count("comms_sent"), 1);
}

struct Probe {
    view: ChannelView,
    spare: HostBuffer,
    registered: HostBuffer,
    owner: Option<TrackChannel>,
    observed: Option<ProbeResults>,
}

struct ProbeResults {
    register: Result<(), ChannelOperationError>,
    unregister: Result<(), ChannelOperationError>,
    lifecycle: Option<LifecycleResults>,
}

struct LifecycleResults {
    enable: Result<(), Error>,
    close: Result<(), Error>,
    disable: Result<(), ChannelOperationError>,
}

thread_local! {
    static PROBE: RefCell<Option<Probe>> = const { RefCell::new(None) };
}

extern "C" fn probe() {
    PROBE.with_borrow_mut(|slot| {
        if let Some(probe) = slot {
            probe.observed = Some(ProbeResults {
                register: probe.view.register_buffer(&mut probe.spare),
                unregister: probe.view.unregister_buffer(&mut probe.registered),
                lifecycle: probe.owner.as_mut().map(|owner| LifecycleResults {
                    enable: owner.enable(),
                    close: owner.close(),
                    disable: probe.view.disable(),
                }),
            });
        }
    });
}

fn check_reentry(pin: &Pin, hook: &std::ffi::CStr, during_buffer: bool, action: impl FnOnce()) {
    // SAFETY: these mock hooks share this signature and run synchronously,
    // once, on the caller's thread. The probe owns disjoint safe wrappers.
    let install: unsafe extern "C" fn(Option<extern "C" fn()>) = unsafe {
        let symbol = dlsym(pin.0, hook.as_ptr());
        assert!(!symbol.is_null());
        std::mem::transmute(symbol)
    };
    // SAFETY: the DSO remains pinned and probe has the declared C ABI.
    unsafe { install(Some(probe)) };
    action();
    // SAFETY: clear the hook before releasing the pin, using the same signature.
    unsafe { install(None) };
    let observed = PROBE.with_borrow_mut(|slot| slot.as_mut().unwrap().observed.take().unwrap());
    refused(observed.register);
    refused(observed.unregister);
    assert_eq!(observed.lifecycle.is_some(), during_buffer);
    if let Some(LifecycleResults {
        enable,
        close,
        disable,
    }) = observed.lifecycle
    {
        error(
            enable.unwrap_err(),
            ErrorKind::ProviderFailed,
            ENABLE_BLOCKED,
        );
        error(close.unwrap_err(), ErrorKind::ProviderFailed, CLOSE_BLOCKED);
        operation_error(
            disable,
            ErrorKind::ProviderFailed,
            "Track disable failed or channel is ineligible",
            Some(AMS_MEL_PROVIDER_FAILED),
            None,
        );
        PROBE.with_borrow(|slot| assert!(slot.as_ref().unwrap().owner.as_ref().unwrap().is_open()));
    }
}

fn reentry(transient: bool) {
    let (session, owner, mut view) = fixture("transient");
    let (mut outer, outer_info, outer_bytes) = open_buffer(&session, 0xaa);
    let (spare, spare_info, spare_bytes) = open_buffer(&session, 0x32);
    let (mut registered, registered_info, registered_bytes) = open_buffer(&session, 0xbc);
    view.register_buffer(&mut registered).unwrap();
    let peer = owner.channel_view().unwrap();
    let mut owner = Some(owner);
    PROBE.with_borrow_mut(|slot| {
        *slot = Some(Probe {
            view: peer,
            spare,
            registered,
            // The typed owner is not borrowed by the outer Buffer operations.
            owner: if transient { None } else { owner.take() },
            observed: None,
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
    let mut probe = PROBE.with_borrow_mut(|slot| slot.take().unwrap());
    let mut owner = owner.or(probe.owner.take()).unwrap();
    restored(&mut outer, outer_info, outer_bytes);
    restored(&mut probe.spare, spare_info, spare_bytes);
    buffer_blocked(&mut probe.registered);
    close_blocked(&mut owner);
    probe.view.unregister_buffer(&mut probe.registered).unwrap();
    restored(&mut probe.registered, registered_info, registered_bytes);
    probe.registered.close().unwrap();
    probe.spare.close().unwrap();
    probe.view.close().unwrap();
    outer.close().unwrap();
    view.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired(1, 3);
    calls(2, 2);
    lifecycle(usize::from(transient), usize::from(transient), 1);
}

pub(super) fn run(case: &str) {
    match case {
        "buffer-admission" => admission(),
        "buffer-multiple" => multiple(),
        "buffer-logical-access" => logical_removal(false),
        "buffer-logical-close" => logical_removal(true),
        "buffer-requests" => pending_requests(),
        "buffer-reentry" => reentry(false),
        "buffer-transient" => reentry(true),
        "buffer-example" => {
            example::run(&provider()).unwrap();
            calls(1, 1);
            lifecycle(1, 1, 1);
            assert_eq!(count("library_unloaded"), 1);
        }
        _ if case.starts_with("retained-buffer-") => {
            permanently_retained(case.strip_prefix("retained-buffer-").unwrap())
        }
        _ => provider_failure(case.strip_prefix("buffer-").unwrap()),
    }
}

#[test]
fn attached_lifecycle_and_identity() {
    for case in ["buffer-admission", "buffer-multiple", "buffer-example"] {
        check_child(case);
    }
}

#[test]
fn register_error_fidelity_and_reconciliation() {
    for case in [
        "fail",
        "fail-no-retain",
        "unsupported",
        "unimplemented",
        "bad-pointer",
        "unknown",
        "throw",
    ] {
        check_child(&format!("buffer-register-{case}"));
    }
}

#[test]
fn unregister_error_fidelity_and_retry() {
    for case in [
        "fail",
        "fail-no-retain",
        "unsupported",
        "unimplemented",
        "bad-pointer",
        "unknown",
        "throw",
    ] {
        check_child(&format!("buffer-unregister-{case}"));
    }
}

#[test]
fn logical_removal_and_provider_release() {
    check_child("buffer-logical-access");
    check_child("buffer-logical-close");
}

#[test]
fn request_independence_and_reentry() {
    for case in ["buffer-requests", "buffer-reentry", "buffer-transient"] {
        check_child(case);
    }
}

#[test]
fn intentionally_retained() {
    for case in [
        "enable-failed",
        "disable-failed",
        "retain-unregistered",
        "register-retained",
    ] {
        check_child(&format!("retained-buffer-{case}"));
    }
}
