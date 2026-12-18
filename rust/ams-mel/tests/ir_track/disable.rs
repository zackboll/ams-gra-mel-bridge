//! Standalone Disable qualification through the public Track and Channel owners.
use super::*;
use ams_mel_sys::{
    AMS_MEL_IR_RETURN_BAD_POINTER, AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
    AMS_MEL_IR_RETURN_NOT_SUPPORTED, AMS_MEL_PROVIDER_EXCEPTION, AMS_MEL_PROVIDER_FAILED,
};
use std::cell::RefCell;

#[path = "../../../ams-mel-ir/examples/track_disable.rs"]
mod example;

const INELIGIBLE: &str = "Track disable failed or channel is ineligible";
const EXPIRED: &str = "channel is expired, ineligible, or standalone Disable is unsupported";
const STICKY: &str = "Track disable failed";
const DETACH: &str = "Track detach failed; provider state retained";
const BUFFER: &str = "Track Buffer registrations outstanding";
const ENABLE_INELIGIBLE: &str = "Track channel is not attached";

fn fixture(suffix: &str) -> (Session, TrackChannel) {
    let session = Session::open(provider(), format!("track-disable038-{suffix}"), "").unwrap();
    let owner = open(&session, &config());
    (session, owner)
}

fn calls(enable: usize, disable: usize, detach: usize) {
    assert_eq!(count("channel_attached"), 1);
    assert_eq!(count("track_enabled"), enable);
    assert_eq!(count("track_disabled"), disable);
    assert_eq!(count("channel_detached"), detach);
    assert_eq!(count("track_channel_destroyed"), detach);
}

fn retired(enable: usize, disable: usize) {
    shutdown(5_000).unwrap();
    calls(enable, disable, 1);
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

fn refused(actual: ChannelOperationError, diagnostic: &str, returned: Option<u32>) {
    operation_error(
        actual,
        ErrorKind::ProviderFailed,
        diagnostic,
        Some(AMS_MEL_PROVIDER_FAILED),
        returned,
    );
}

fn failed(actual: Error, diagnostic: &str) {
    error(actual, ErrorKind::ProviderFailed, diagnostic);
}

fn never_enabled() {
    let (session, mut owner) = fixture("never");
    let mut view = owner.channel_view().unwrap();
    view.disable().unwrap();
    calls(0, 0, 0);
    owner.close().unwrap();
    assert!(!owner.is_open());
    drop(owner);
    refused(view.disable().unwrap_err(), EXPIRED, None);
    view.close().unwrap();
    session.close().unwrap();
    retired(0, 0);
}

fn cycles(close_enabled: bool) {
    let (session, mut owner) = fixture("cycles");
    let mut session = Some(session);
    let mut first = owner.channel_view().unwrap();
    let mut second = owner.channel_view().unwrap();
    let attached = owner.capabilities().unwrap();
    assert_eq!(attached.channel_types, [ChannelType::IrstTrack]);
    assert_eq!(first.capabilities().unwrap(), attached);
    assert_eq!(second.capabilities().unwrap(), attached);
    first.disable().unwrap();
    second.disable().unwrap();
    calls(0, 0, 0);
    for n in 1..=3 {
        owner.enable().unwrap();
        owner.enable().unwrap();
        calls(n, n - 1, 0);
        assert_eq!(owner.capabilities().unwrap(), attached);
        assert_eq!(second.capabilities().unwrap(), attached);
        if n == 1 {
            first.disable().unwrap();
            first.close().unwrap();
            assert!(owner.is_open());
            operation_error(
                first.disable().unwrap_err(),
                ErrorKind::ProviderFailed,
                "disable on a closed channel view",
                None,
                None,
            );
            session.take().unwrap().close().unwrap(); // The next two cycles use only the child.
        }
        second.disable().unwrap(); // No-op in the first cycle; real call thereafter.
        second.disable().unwrap();
        calls(n, n, 0);
        assert_eq!(owner.capabilities().unwrap(), attached);
        assert_eq!(second.capabilities().unwrap(), attached);
        assert_eq!(count("library_unloaded"), 0);
    }
    let n = if close_enabled {
        owner.enable().unwrap();
        calls(4, 3, 0);
        4
    } else {
        3
    };
    owner.close().unwrap();
    assert!(!owner.is_open());
    calls(n, n, 1);
    drop(owner);
    assert!(second.is_open());
    refused(second.disable().unwrap_err(), EXPIRED, None);
    retired(n, n); // Keeping a weak observer open does not pin the DSO.
    second.close().unwrap();
}

fn sticky_lifecycle(owner: &mut TrackChannel, view: &mut ChannelView) {
    assert!(owner.is_open() && view.is_open());
    refused(view.disable().unwrap_err(), INELIGIBLE, None);
    failed(owner.enable().unwrap_err(), ENABLE_INELIGIBLE);
    for result in [owner.capabilities(), view.capabilities()] {
        assert_eq!(result.unwrap_err().kind(), &ErrorKind::ProviderFailed);
    }
    assert_eq!(
        view.send_keepalive().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        view.submit_comms_test(IDS).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(count("keepalive_sent"), 0);
    assert_eq!(count("comms_sent"), 0);
}

fn lifecycle_failure(suffix: &str) {
    let (session, mut owner) = fixture(suffix);
    let mut view = owner.channel_view().unwrap();
    let mut second = owner.channel_view().unwrap();
    let enabling = suffix.starts_with("enable-");
    if enabling {
        let failure = owner.enable().unwrap_err();
        if suffix == "enable-fail" {
            failed(failure, "Track enable failed; provider Return: 2");
        } else {
            error(
                failure,
                ErrorKind::ProviderException,
                "provider exception during Track enable",
            );
        }
    } else {
        owner.enable().unwrap();
        let actual = view.disable().unwrap_err();
        let returned = match suffix {
            "fail" => AMS_MEL_IR_RETURN_FAIL,
            "refuse" => AMS_MEL_IR_RETURN_NOT_SUPPORTED,
            "not-implemented" => AMS_MEL_IR_RETURN_NOT_IMPLEMENTED,
            "bad-pointer" => AMS_MEL_IR_RETURN_BAD_POINTER,
            "unknown" => 77,
            "throw-before" | "throw-after" => u32::MAX,
            _ => unreachable!(),
        };
        if returned == u32::MAX {
            operation_error(
                actual,
                ErrorKind::ProviderException,
                "provider exception during Track disable",
                Some(AMS_MEL_PROVIDER_EXCEPTION),
                None,
            );
        } else {
            refused(actual, INELIGIBLE, Some(returned));
        }
    }
    sticky_lifecycle(&mut owner, &mut second);
    calls(1, usize::from(!enabling), 0);
    let close = owner.close();
    if enabling {
        close.unwrap(); // An attempted Enable still owes a terminal Disable.
    } else {
        failed(close.unwrap_err(), STICKY);
    }
    assert!(!owner.is_open());
    drop(owner);
    assert_eq!(
        count("track_enable_leaving"),
        usize::from(!enabling || suffix == "enable-throw-after")
    );
    assert_eq!(
        count("track_disable_leaving"),
        usize::from(enabling || suffix == "throw-after")
    );
    refused(view.disable().unwrap_err(), EXPIRED, None);
    view.close().unwrap();
    second.close().unwrap();
    session.close().unwrap();
    retired(1, 1);
}

fn detach_retry(suffix: &str) {
    let (session, mut owner) = fixture(suffix);
    let mut view = owner.channel_view().unwrap();
    owner.enable().unwrap();
    match suffix {
        "detach-fail" => view.disable().unwrap(),
        "sticky-detach" => refused(
            view.disable().unwrap_err(),
            INELIGIBLE,
            Some(AMS_MEL_IR_RETURN_FAIL),
        ),
        "close-retry" => (), // No standalone Disable; the first attempt occurs inside Close.
        _ => unreachable!(),
    }
    failed(owner.close().unwrap_err(), DETACH);
    assert!(owner.is_open());
    calls(1, 1, 0);
    assert_eq!(count("channel_detach_failed"), 1);
    assert_eq!(count("library_unloaded"), 0);
    sticky_lifecycle(&mut owner, &mut view);
    calls(1, 1, 0);
    let close = owner.close();
    if suffix == "detach-fail" {
        close.unwrap();
    } else {
        failed(close.unwrap_err(), STICKY);
    }
    assert!(!owner.is_open());
    drop(owner);
    refused(view.disable().unwrap_err(), EXPIRED, None);
    view.close().unwrap();
    session.close().unwrap();
    retired(1, if suffix == "close-retry" { 2 } else { 1 });
    assert_eq!(count("channel_detach_failed"), 1);
}

fn requests() {
    let (session, mut owner) = fixture("requests");
    let mut a = owner.channel_view().unwrap();
    let mut b = owner.channel_view().unwrap();
    let pin = Pin::loaded();
    owner.enable().unwrap();
    let mut keep = a.send_keepalive().unwrap();
    let mut comms = a.submit_comms_test(IDS).unwrap();
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    b.disable().unwrap();
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    let other_ids = CommsTestRequest {
        command_id: 1,
        channel_id: 2,
        request_id: 3,
    };
    let mut other_keep = b.send_keepalive().unwrap();
    let mut other_comms = b.submit_comms_test(other_ids).unwrap();
    pin.release(1);
    assert_eq!(keep.wait(5_000).unwrap(), KEEPALIVE);
    assert_eq!(other_keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(2);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    assert_eq!(other_comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    a.close().unwrap();
    owner.close().unwrap(); // Both remaining claims defer terminal detach.
    assert!(!owner.is_open());
    drop(owner);
    session.close().unwrap();
    refused(b.disable().unwrap_err(), INELIGIBLE, None);
    calls(1, 1, 0);
    assert_eq!(keep.wait(0).unwrap(), KEEPALIVE);
    assert_eq!(comms.wait(0).unwrap(), COMMS);
    keep.close().unwrap();
    comms.close().unwrap();
    pin.release(1);
    assert_eq!(other_keep.wait(5_000).unwrap(), KEEPALIVE);
    assert_eq!(other_keep.wait(0).unwrap(), KEEPALIVE);
    other_keep.close().unwrap();
    assert_eq!(other_comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    calls(1, 1, 0);
    pin.release(2);
    let other_result = CommsTestResult::Completed {
        report: CommsTestReport {
            command_id: other_ids.command_id,
            request_id: other_ids.request_id,
        },
    };
    assert_eq!(other_comms.wait(5_000).unwrap(), other_result);
    assert_eq!(other_comms.wait(0).unwrap(), other_result);
    other_comms.close().unwrap();
    drop(pin);
    retired(1, 1);
    refused(b.disable().unwrap_err(), EXPIRED, None);
    b.close().unwrap();
    assert_eq!(count("keepalive_sent"), 2);
    assert_eq!(count("comms_sent"), 2);
}

fn deferred_cleanup(sticky: bool) {
    let (session, mut owner) = fixture(if sticky {
        "deferred-sticky"
    } else {
        "deferred-detach"
    });
    let mut view = owner.channel_view().unwrap();
    let pin = Pin::loaded();
    owner.enable().unwrap();
    let mut request = view.send_keepalive().unwrap();
    if sticky {
        refused(
            view.disable().unwrap_err(),
            INELIGIBLE,
            Some(AMS_MEL_IR_RETURN_FAIL),
        );
        failed(owner.close().unwrap_err(), STICKY);
    } else {
        view.disable().unwrap();
        owner.close().unwrap();
    }
    assert!(!owner.is_open()); // No retry token after deferred Close, even on sticky failure.
    drop(owner);
    session.close().unwrap();
    refused(view.disable().unwrap_err(), INELIGIBLE, None);
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    calls(1, 1, 0);
    assert_eq!(count("channel_detach_failed"), 0);
    pin.release(1);
    for timeout in [5_000, 0] {
        failed(
            request.wait(timeout).unwrap_err(),
            "deferred Track cleanup failed",
        );
    }
    request.close().unwrap();
    wait_for_owner_release(1);
    drop(pin);
    view.close().unwrap();
    assert_eq!(count("keepalive_sent"), 1);
    assert_eq!(count("channel_detach_failed"), usize::from(!sticky));
    if sticky {
        retired(1, 1);
    } else {
        error(
            shutdown(0).unwrap_err(),
            ErrorKind::Timeout,
            "provider loader references are still outstanding (possibly retained)",
        );
        calls(1, 1, 0);
        assert_eq!(count("library_unloaded"), 0);
    }
}

fn buffer_obligation(retry: bool) {
    let instance = if retry {
        "registration020-unregister-fail-track-metadata"
    } else {
        "registration020-track-metadata"
    };
    let session = Session::open(provider(), instance, "").unwrap();
    let mut owner = open(&session, &config());
    let mut a = owner.channel_view().unwrap();
    let mut b = owner.channel_view().unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    let pattern = [0, 127, 128, 255];
    buffer.write_storage(0, &pattern).unwrap();
    a.register_buffer(&mut buffer).unwrap();
    owner.enable().unwrap();
    a.disable().unwrap();
    assert_eq!(count("application_register_entered"), 1);
    assert_eq!(count("application_unregister_entered"), 0);
    for result in [
        buffer.read_storage(0, 4).map(|_| ()),
        buffer.write_storage(0, &[42]),
    ] {
        assert_eq!(result.unwrap_err().kind(), &ErrorKind::ProviderFailed);
    }
    failed(owner.close().unwrap_err(), BUFFER);
    assert!(owner.is_open());
    calls(1, 1, 0);
    if retry {
        refused(
            b.unregister_buffer(&mut buffer).unwrap_err(),
            "Buffer registration unavailable or ownership unresolved",
            Some(AMS_MEL_IR_RETURN_FAIL),
        );
        assert_eq!(count("application_unregister_entered"), 1);
        failed(owner.close().unwrap_err(), BUFFER);
        assert!(owner.is_open());
        failed(
            owner.enable().unwrap_err(),
            "Track Buffer ownership unresolved",
        );
        calls(1, 1, 0);
    }
    b.unregister_buffer(&mut buffer).unwrap();
    assert_eq!(
        count("application_unregister_entered"),
        1 + usize::from(retry)
    );
    assert_eq!(
        count("application_identity_verified"),
        1 + usize::from(retry)
    );
    assert_eq!(buffer.read_storage(0, 4).unwrap(), pattern);
    a.close().unwrap();
    b.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    assert_eq!(count("library_unloaded"), 0); // Independent Buffer owner still keeps the Session.
    buffer.close().unwrap();
    retired(1, 1);
}

type ReentryResult = Result<(), ChannelOperationError>;
thread_local! {
    static REENTRY: RefCell<Option<(ChannelView, Option<ReentryResult>)>> = const { RefCell::new(None) };
}

extern "C" fn reenter() {
    // Same-thread mock hook uses a different weak wrapper; assert after returning to Rust.
    REENTRY.with_borrow_mut(|slot| {
        if let Some((view, result)) = slot {
            *result = Some(view.disable());
        }
    });
}

fn reentry() {
    let (session, mut owner) = fixture("reentry");
    let mut view = owner.channel_view().unwrap();
    let pin = Pin::loaded();
    for symbol in [c"mock_enable_reentry", c"mock_disable_reentry"] {
        assert!(REENTRY
            .replace(Some((owner.channel_view().unwrap(), None)))
            .is_none());
        // SAFETY: the pinned compiled mock exports these two one-shot synchronous setters
        // with this signature; the callback uses only an independent, thread-local view.
        unsafe {
            let addr = dlsym(pin.0, symbol.as_ptr());
            assert!(!addr.is_null());
            let install: unsafe extern "C" fn(extern "C" fn()) = std::mem::transmute(addr);
            install(reenter);
        }
        if symbol == c"mock_enable_reentry" {
            owner.enable().unwrap();
            calls(1, 0, 0);
        } else {
            view.disable().unwrap();
            calls(1, 1, 0);
        }
        let (mut reentrant, result) = REENTRY.take().unwrap();
        refused(
            result.expect("provider must call the hook").unwrap_err(),
            INELIGIBLE,
            None,
        );
        reentrant.close().unwrap();
    }
    drop(pin);
    view.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired(1, 1);
}

pub(super) fn run(case: &str) {
    if case == "retained-disable-deferred-detach" {
        deferred_cleanup(false);
        return;
    }
    match case.strip_prefix("disable-").unwrap() {
        "never" => never_enabled(),
        "cycles" => cycles(false),
        "close-enabled" => cycles(true),
        "reentry" => reentry(),
        "requests" => requests(),
        "buffer" => buffer_obligation(false),
        "buffer-retry" => buffer_obligation(true),
        "deferred-sticky" => deferred_cleanup(true),
        suffix @ ("detach-fail" | "sticky-detach" | "close-retry") => detach_retry(suffix),
        "example" => {
            example::run(&provider()).unwrap();
            calls(2, 2, 1);
            assert_eq!(count("library_unloaded"), 1);
        }
        suffix => lifecycle_failure(suffix),
    }
}

#[test]
fn standalone_disable_cycles_and_reentry() {
    for case in [
        "disable-never",
        "disable-cycles",
        "disable-close-enabled",
        "disable-reentry",
    ] {
        check_child(case);
    }
}

#[test]
fn standalone_disable_error_matrix() {
    for case in [
        "disable-fail",
        "disable-refuse",
        "disable-not-implemented",
        "disable-bad-pointer",
        "disable-unknown",
        "disable-throw-before",
        "disable-throw-after",
        "disable-enable-fail",
        "disable-enable-throw-before",
        "disable-enable-throw-after",
    ] {
        check_child(case);
    }
}

#[test]
fn standalone_disable_close_retry() {
    for case in [
        "disable-detach-fail",
        "disable-sticky-detach",
        "disable-close-retry",
        "disable-deferred-sticky",
    ] {
        check_child(case);
    }
}

#[test]
fn standalone_disable_intentionally_retained_deferred_detach() {
    check_child("retained-disable-deferred-detach");
}

#[test]
fn standalone_disable_preserves_requests_and_buffers() {
    for case in ["disable-requests", "disable-buffer", "disable-buffer-retry"] {
        check_child(case);
    }
}

#[test]
fn standalone_disable_public_example() {
    check_child("disable-example");
}
