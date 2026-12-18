//! Public common communications metadata on Track, one subprocess per scenario.
use super::{check_child, config, count, dlsym, error, open, provider, Pin, COMMS, IDS, KEEPALIVE};
use ams_mel::*;
use std::{
    cell::RefCell,
    ffi::CStr,
    rc::Rc,
    time::{Duration, Instant},
};

#[path = "../../../ams-mel-ir/examples/track_comms_metadata.rs"]
mod example;

const REGISTRATION: &str = "common_comms_registration";
const UNAVAILABLE: &str = "common metadata registration unavailable, closed or already attempted";
const SYNC: CommsTestReport = report(0xabcdef01, 0xfedcba98);
const MATCHING: CommsTestReport = report(IDS.command_id, IDS.request_id);

const fn report(command_id: u32, request_id: u32) -> CommsTestReport {
    CommsTestReport {
        command_id,
        request_id,
    }
}

const fn phase(n: u32) -> CommsTestReport {
    report(u32::MAX - n, 0x8000_0000 + n)
}

fn fixture(scenario: &str) -> (Session, TrackChannel, ChannelView) {
    let session = Session::open(provider(), scenario, "").unwrap();
    let track = open(&session, &config());
    let view = track.channel_view().unwrap();
    (session, track, view)
}

fn retired(detaches: usize) {
    shutdown(5_000).unwrap();
    assert_eq!(count("channel_detached"), detaches);
    assert_eq!(count("track_channel_destroyed"), detaches);
    assert_eq!(count("library_unloaded"), 1);
}

fn open_error(
    actual: CommsMetadataOpenError,
    kind: ErrorKind,
    diagnostic: &str,
    registration: Option<CommandReturn>,
) {
    error(actual.error().clone(), kind, diagnostic);
    assert_eq!(actual.registration(), registration);
}

fn unavailable(view: &mut ChannelView) {
    open_error(
        view.open_comms_metadata(1).unwrap_err(),
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        None,
    );
}

fn counters(stream: &mut CommsMetadataStream, received: u64, dropped: u64, malformed: u64) {
    let expected = CommsMetadataCounters {
        events_received: received,
        events_dropped_queue_full: dropped,
        malformed_or_unsupported: malformed,
    };
    assert_eq!(stream.counters().unwrap(), expected);
    assert_eq!(stream.counters().unwrap(), expected);
}

fn empty(stream: &mut CommsMetadataStream, kind: ErrorKind) {
    let actual = stream.receive(0).unwrap_err();
    assert_eq!(actual.kind(), &kind, "{actual:?}");
    assert_eq!(actual.diagnostic(), None);
}

fn request_counts(keepalive: usize, comms: usize, registers: usize) {
    assert_eq!(count("keepalive_sent"), keepalive);
    assert_eq!(count("comms_sent"), comms);
    assert_eq!(count(REGISTRATION), registers);
}

fn registration(case: &str) {
    let (session, mut track, mut view) = fixture("common-meta-sync");
    let mut other = track.channel_view().unwrap();
    let mut closed = track.channel_view().unwrap();
    closed.close().unwrap();
    let config = config();
    let mut distinct = open(&session, &config);
    let mut distinct_view = distinct.channel_view().unwrap();
    // Public parent Close does not invalidate the two child owners.
    session.close().unwrap();
    if case != "attached" {
        track.enable().unwrap();
        if case == "disabled" {
            other.disable().unwrap();
        }
    }
    open_error(
        closed.open_comms_metadata(1).unwrap_err(),
        ErrorKind::ProviderFailed,
        "open_comms_metadata on a closed channel view",
        None,
    );
    open_error(
        view.open_comms_metadata(0).unwrap_err(),
        ErrorKind::InvalidArgument,
        "Comms metadata capacity must be positive",
        None,
    );
    open_error(
        view.open_comms_metadata(usize::MAX).unwrap_err(),
        ErrorKind::InternalError,
        "ChannelCommsTestRep metadata preparation failed",
        None,
    );
    assert_eq!(count(REGISTRATION), 0);
    let mut stream = view.open_comms_metadata(1).unwrap();
    assert!(stream.is_open());
    counters(&mut stream, 1, 0, 0);
    unavailable(&mut other);
    assert_eq!(count(REGISTRATION), 1);
    view.close().unwrap();
    let saved = stream.receive(0).unwrap();
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    error(
        stream.receive(0).unwrap_err(),
        ErrorKind::ProviderFailed,
        "Comms metadata stream is closed",
    );
    error(
        stream.counters().unwrap_err(),
        ErrorKind::ProviderFailed,
        "Comms metadata stream is closed",
    );
    unavailable(&mut other);
    assert_eq!(count(REGISTRATION), 1);
    assert!(track.is_open());
    assert!(other.capabilities().is_ok());
    assert_eq!(count("track_disabled"), usize::from(case == "disabled"));
    assert_eq!(count("channel_detached"), 0);

    let mut independent = distinct_view.open_comms_metadata(1).unwrap();
    counters(&mut independent, 1, 0, 0);
    let distinct_report = independent.receive(0).unwrap();
    assert_eq!(count(REGISTRATION), 2);
    track.close().unwrap();
    assert!(other.is_open()); // The local wrapper is live, not its weak target.
    unavailable(&mut other);
    other.close().unwrap();
    distinct.close().unwrap();
    retired(2); // Neither this receiver nor its view keeps the provider loaded.
    empty(&mut independent, ErrorKind::StreamStopped);
    independent.close().unwrap();
    distinct_view.close().unwrap();
    assert_eq!((saved, distinct_report), (SYNC, SYNC));
    request_counts(0, 0, 2);
}

fn refusal(case: &str) {
    let (session, mut track, mut view) = fixture(&format!("common-meta-{case}"));
    let mut other = track.channel_view().unwrap();
    use CommandReturn::{BadPointer, Fail, NotImplemented, NotSupported};
    let (kind, diagnostic, returned) = match case {
        "refuse" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration NotSupported",
            Some(NotSupported),
        ),
        "fail" | "partial" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration refused",
            Some(Fail),
        ),
        "not-implemented" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration refused",
            Some(NotImplemented),
        ),
        "bad-pointer" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration refused",
            Some(BadPointer),
        ),
        "unknown" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration refused",
            None,
        ),
        "throw" => (
            ErrorKind::ProviderException,
            "provider exception during ChannelCommsTestRep registration",
            None,
        ),
        _ => unreachable!(),
    };
    open_error(
        view.open_comms_metadata(2).unwrap_err(),
        kind,
        diagnostic,
        returned,
    );
    assert_eq!(count(REGISTRATION), 1);
    unavailable(&mut view);
    unavailable(&mut other);
    assert_eq!(count(REGISTRATION), 1);
    assert_eq!(count("common_comms_partial_callback_at_destruction"), 0);
    track.close().unwrap();
    // These two fixtures call the retained callback with inaccessible storage
    // during destruction. A normal return proves inactive delivery did not read it.
    assert_eq!(
        count("common_comms_partial_callback_at_destruction"),
        usize::from(matches!(case, "partial" | "throw"))
    );
    view.close().unwrap();
    other.close().unwrap();
    session.close().unwrap();
    retired(1);
    request_counts(0, 0, 1);
}

fn send_ready(view: &mut ChannelView, expected: CommsTestReport) {
    let mut request = view
        .submit_comms_test(CommsTestRequest {
            command_id: expected.command_id,
            request_id: expected.request_id,
            channel_id: IDS.channel_id,
        })
        .unwrap();
    assert_eq!(
        request.wait(5_000).unwrap(),
        CommsTestResult::Completed { report: expected }
    );
    request.close().unwrap();
}

fn fifo_one() {
    // The existing saturation fixture sends two nulls before each valid report.
    // This scenario observes exact unsaturated counts through the safe API;
    // the native companion CTest seeds and verifies UINT64_MAX saturation.
    let (session, mut track, mut view) = fixture("common-meta-saturation");
    let mut stream = view.open_comms_metadata(1).unwrap();
    counters(&mut stream, 0, 0, 0);
    empty(&mut stream, ErrorKind::Timeout);
    let start = Instant::now();
    let actual = stream.receive(20).unwrap_err();
    assert_eq!(actual.kind(), &ErrorKind::Timeout);
    assert_eq!(actual.diagnostic(), None);
    assert!((Duration::from_millis(20)..Duration::from_secs(5)).contains(&start.elapsed()));

    send_ready(&mut view, report(0, 0));
    counters(&mut stream, 3, 0, 2);
    send_ready(&mut view, report(u32::MAX, 0x8000_0000)); // including nulls while full
    counters(&mut stream, 6, 1, 4);
    let saved = stream.receive(0).unwrap();
    empty(&mut stream, ErrorKind::Timeout);
    track.close().unwrap();
    empty(&mut stream, ErrorKind::StreamStopped);
    counters(&mut stream, 6, 1, 4);
    stream.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    retired(1);
    assert_eq!(saved, report(0, 0));
    request_counts(0, 2, 1);
}

fn fifo_larger() {
    let (session, mut track, mut view) = fixture("common-meta-overflow");
    let mut stream = view.open_comms_metadata(4).unwrap();
    view.close().unwrap();
    let mut sending = track.channel_view().unwrap();
    counters(&mut stream, 6, 2, 0);
    let mut saved = Vec::new();
    for _ in 0..3 {
        saved.push(stream.receive(0).unwrap());
    }
    let max = report(u32::MAX, u32::MAX);
    for expected in [report(0, 0), max, max] {
        send_ready(&mut sending, expected);
    }
    counters(&mut stream, 9, 2, 0);
    track.close().unwrap();
    session.close().unwrap();
    retired(1);
    for _ in 0..4 {
        saved.push(stream.receive(0).unwrap());
    }
    empty(&mut stream, ErrorKind::StreamStopped);
    counters(&mut stream, 9, 2, 0);
    stream.close().unwrap();
    sending.close().unwrap();
    let mut expected: Vec<_> = (0..4)
        .map(|i| report(0x8000_0000 + i, 0xf000_0000 + i))
        .collect();
    expected.extend([report(0, 0), max, max]);
    assert_eq!(saved, expected);
    request_counts(0, 3, 1);
}

fn lifecycle() {
    let (session, mut track, mut view) = fixture("common-meta-track-requests");
    let mut stream = view.open_comms_metadata(4).unwrap();
    track.enable().unwrap();
    counters(&mut stream, 1, 0, 0);
    view.disable().unwrap();
    counters(&mut stream, 2, 0, 0);
    assert_eq!(stream.receive(0).unwrap(), phase(1));
    assert_eq!(stream.receive(0).unwrap(), phase(2));
    empty(&mut stream, ErrorKind::Timeout);
    unavailable(&mut view);
    track.enable().unwrap();
    counters(&mut stream, 3, 0, 0);
    track.close().unwrap();
    // The Close-only Disable invokes the callback again, but admission stopped
    // before entering the provider. It is observed, not queued or dropped-full.
    counters(&mut stream, 4, 0, 0);
    assert_eq!(stream.receive(0).unwrap(), phase(1));
    empty(&mut stream, ErrorKind::StreamStopped);
    stream.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    retired(1);
    assert_eq!(count("track_enabled"), 2);
    assert_eq!(count("track_disabled"), 2);
    request_counts(0, 0, 1);
}

fn pending(retain: bool) {
    let scenario = if retain {
        "common-meta-track-deferred-detach"
    } else {
        "common-meta-track-requests"
    };
    let (session, mut track, mut view) = fixture(scenario);
    let pin = Pin::loaded();
    track.enable().unwrap();
    let mut stream = view.open_comms_metadata(2).unwrap();
    let mut keepalive = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    assert_eq!(stream.receive(0).unwrap(), MATCHING);
    counters(&mut stream, 1, 0, 0);
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    if !retain {
        stream.close().unwrap(); // Both promises are still held.
        assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
        assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    }
    track.close().unwrap();
    assert!(!track.is_open());
    unavailable(&mut view); // Target still exists, but is terminal.
    session.close().unwrap();
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(count("track_disabled"), 0);
    if retain {
        empty(&mut stream, ErrorKind::StreamStopped);
    }

    pin.release(1);
    assert_eq!(keepalive.wait(5_000).unwrap(), KEEPALIVE);
    assert_eq!(keepalive.wait(0).unwrap(), KEEPALIVE);
    keepalive.close().unwrap();
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(count("channel_detached"), 0);
    pin.release(2);
    if retain {
        let failure = comms.wait(5_000).unwrap_err();
        error(
            failure.clone(),
            ErrorKind::ProviderFailed,
            "deferred Track cleanup failed",
        );
        assert_eq!(comms.wait(0).unwrap_err(), failure);
        counters(&mut stream, 2, 0, 0); // Close-only Disable callback was observed, not admitted.
        empty(&mut stream, ErrorKind::ProviderFailed);
        stream.close().unwrap();
    } else {
        assert_eq!(comms.wait(5_000).unwrap(), COMMS);
        assert_eq!(comms.wait(0).unwrap(), COMMS);
    }
    comms.close().unwrap();
    view.close().unwrap();
    drop(pin);
    assert_eq!(count("track_disabled"), 1);
    request_counts(1, 1, 1);
    if retain {
        assert_eq!(count("channel_detach_failed"), 1);
        assert_eq!(count("channel_detached"), 0);
        assert_eq!(count("track_channel_destroyed"), 0);
        assert_eq!(count("library_unloaded"), 0);
        error(
            shutdown(20).unwrap_err(),
            ErrorKind::Timeout,
            "provider loader references are still outstanding (possibly retained)",
        );
    } else {
        retired(1);
    }
}

fn buffer(reconcile_failure: bool) {
    let scenario = if reconcile_failure {
        "registration020-unregister-fail-track-metadata"
    } else {
        "registration020-track-metadata"
    };
    let (session, mut track, mut view) = fixture(scenario);
    let mut stream = view.open_comms_metadata(4).unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    let original = *b"Track buffer v1!";
    buffer.write_storage(0, &original).unwrap();
    buffer.set_flags(&[BufferFlag::Host]).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    assert_eq!(stream.receive(0).unwrap(), phase(21));
    track.enable().unwrap();
    view.disable().unwrap();
    assert_eq!(stream.receive(0).unwrap(), phase(1));
    assert_eq!(stream.receive(0).unwrap(), phase(2));

    let mut unregister_attempts = 1;
    if reconcile_failure {
        let failed = view.unregister_buffer(&mut buffer).unwrap_err();
        assert_eq!(failed.error.kind(), &ErrorKind::ProviderFailed);
        assert_eq!(failed.provider_return, Some(CommandReturn::Fail as u32));
        assert_eq!(stream.receive(0).unwrap(), phase(22));
        unregister_attempts += 1;
    }
    for failure in [
        buffer.read_storage(0, 16).unwrap_err(),
        buffer.write_storage(0, &[0]).unwrap_err(),
    ] {
        error(
            failure,
            ErrorKind::ProviderFailed,
            "standalone Buffer operation refused",
        );
    }
    error(
        track.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        "Track Buffer registrations outstanding",
    );
    assert!(track.is_open());
    assert_eq!(count("channel_detached"), 0);
    empty(&mut stream, ErrorKind::Timeout); // Rejected Close did not stop admission.
    view.unregister_buffer(&mut buffer).unwrap();
    assert_eq!(stream.receive(0).unwrap(), phase(22));
    assert_eq!(buffer.read_storage(0, 16).unwrap(), original);
    assert_eq!(buffer.flags().unwrap(), [BufferFlag::Host]);
    buffer.write_storage(0, &[0]).unwrap();
    buffer.close().unwrap();
    stream.close().unwrap();
    track.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    retired(1);
    assert_eq!(count("application_register_entered"), 1);
    assert_eq!(count("application_unregister_entered"), unregister_attempts);
    assert_eq!(count("application_identity_verified"), unregister_attempts);
    assert_eq!(count("track_disabled"), 1);
    request_counts(0, 0, 1);
}

fn close_failure(sticky: bool) {
    let scenario = if sticky {
        "common-meta-disable-fail"
    } else {
        "common-meta-detach-fail"
    };
    let (session, mut track, mut view) = fixture(scenario);
    let mut stream = view.open_comms_metadata(2).unwrap();
    track.enable().unwrap();
    send_ready(&mut view, MATCHING);
    if sticky {
        let failed = view.disable().unwrap_err();
        error(
            failed.error,
            ErrorKind::ProviderFailed,
            "Track disable failed or channel is ineligible",
        );
        assert_eq!(failed.provider_return, Some(CommandReturn::Fail as u32));
        unavailable(&mut view);
    }
    error(
        track.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        if sticky {
            "Track disable failed"
        } else {
            "Track detach failed; provider state retained"
        },
    );
    counters(&mut stream, 1, 0, 0);
    assert_eq!(stream.receive(0).unwrap(), MATCHING);
    empty(&mut stream, ErrorKind::ProviderFailed);
    if sticky {
        assert!(!track.is_open());
        assert_eq!(count("track_disabled"), 1);
    } else {
        assert!(track.is_open());
        assert_eq!(count("channel_detach_failed"), 1);
        assert_eq!(count("channel_detached"), 0);
        unavailable(&mut view);
        track.close().unwrap();
        assert_eq!(count("track_disabled"), 2);
        empty(&mut stream, ErrorKind::ProviderFailed); // Failure remains sticky on the observer.
    }
    assert!(!track.is_open());
    track.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    retired(1);
    stream.close().unwrap();
    request_counts(0, 1, 1);
}

type Hook = Box<dyn FnOnce()>;
thread_local! {
    static HOOK: RefCell<Option<Hook>> = const { RefCell::new(None) };
}

extern "C" fn enter_hook() {
    if let Some(hook) = HOOK.take() {
        hook();
    }
}

fn on_provider_entry(pin: &Pin, symbol: &CStr, hook: Hook) {
    assert!(HOOK.replace(Some(hook)).is_none());
    // SAFETY: only the three verified synchronous mock setters are used. The
    // pin lives through the hook; no public wrapper is aliased across calls.
    unsafe {
        let address = dlsym(pin.0, symbol.as_ptr());
        assert!(!address.is_null());
        let install: unsafe extern "C" fn(extern "C" fn()) = std::mem::transmute(address);
        install(enter_hook);
    }
}

fn transitional() {
    let (session, mut track, mut view) = fixture("common-meta-track-requests");
    let pin = Pin::loaded();
    for symbol in [c"mock_enable_reentry", c"mock_disable_reentry"] {
        let mut disjoint = track.channel_view().unwrap();
        let observed = Rc::new(RefCell::new(None));
        let result = Rc::clone(&observed);
        on_provider_entry(
            &pin,
            symbol,
            Box::new(move || {
                result.replace(Some(disjoint.open_comms_metadata(1)));
            }),
        );
        if symbol == c"mock_enable_reentry" {
            track.enable().unwrap();
        } else {
            view.disable().unwrap();
        }
        open_error(
            observed.take().expect("transition hook ran").unwrap_err(),
            ErrorKind::ProviderFailed,
            UNAVAILABLE,
            None,
        );
        assert_eq!(count(REGISTRATION), 0);
    }
    let mut stream = view.open_comms_metadata(1).unwrap();
    counters(&mut stream, 0, 0, 0);
    stream.close().unwrap();
    track.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    drop(pin);
    retired(1);
    request_counts(0, 0, 1);
}

fn failed_lifecycle() {
    let (session, mut track, mut view) = fixture("common-meta-disable-fail");
    track.enable().unwrap();
    let failed = view.disable().unwrap_err();
    error(
        failed.error,
        ErrorKind::ProviderFailed,
        "Track disable failed or channel is ineligible",
    );
    assert_eq!(failed.provider_return, Some(CommandReturn::Fail as u32));
    unavailable(&mut view);
    error(
        track.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        "Track disable failed",
    );
    assert!(!track.is_open());
    view.close().unwrap();
    session.close().unwrap();
    retired(1);
    request_counts(0, 0, 0);
}

fn registration_reentry() {
    let (session, track, mut view) = fixture("common-meta-register-reentry");
    let pin = Pin::loaded();
    let mut disjoint = track.channel_view().unwrap();
    let observed = Rc::new(RefCell::new(None));
    let result = Rc::clone(&observed);
    on_provider_entry(
        &pin,
        c"mock_comms_reentry",
        Box::new(move || {
            let mut track = track;
            let duplicate = disjoint.open_comms_metadata(1);
            let close = track.close();
            result.replace(Some((duplicate, close, track.is_open())));
        }),
    );
    let failed = view.open_comms_metadata(2).unwrap_err();
    open_error(
        failed,
        ErrorKind::ProviderFailed,
        "channel closed during ChannelCommsTestRep registration",
        Some(CommandReturn::Success),
    );
    let (duplicate, close, still_open) = observed.take().expect("registration hook ran");
    open_error(
        duplicate.unwrap_err(),
        ErrorKind::ProviderFailed,
        UNAVAILABLE,
        None,
    );
    close.unwrap();
    assert!(!still_open);
    assert_eq!(count("common_comms_registration_callback_returned"), 1);
    unavailable(&mut view);
    view.close().unwrap();
    session.close().unwrap();
    drop(pin);
    retired(1);
    request_counts(0, 0, 1);
}

pub(super) fn run(case: &str) {
    match case {
        "retained-comms-metadata" => pending(true),
        case => match case.strip_prefix("comms-metadata-").unwrap() {
            case @ ("attached" | "enabled" | "disabled") => registration(case),
            "transient" => transitional(),
            "failed-lifecycle" => failed_lifecycle(),
            "fifo-one" => fifo_one(),
            "fifo-larger" => fifo_larger(),
            "lifecycle" => lifecycle(),
            "pending" => pending(false),
            "buffer" => buffer(false),
            "buffer-reconcile" => buffer(true),
            "retry" => close_failure(false),
            "sticky" => close_failure(true),
            "registration-reentry" => registration_reentry(),
            "example" => {
                example::run(&provider()).unwrap();
                assert_eq!(count("library_unloaded"), 1);
                request_counts(0, 0, 1);
            }
            case => refusal(case),
        },
    }
}

fn check(case: &str) {
    check_child(&format!("comms-metadata-{case}"));
}

#[test]
fn admission_and_one_shot() {
    for case in [
        "attached",
        "enabled",
        "disabled",
        "transient",
        "failed-lifecycle",
    ] {
        check(case);
    }
}

#[test]
fn return_and_partial_installation_matrix() {
    for case in [
        "refuse",
        "fail",
        "not-implemented",
        "bad-pointer",
        "unknown",
        "partial",
        "throw",
    ] {
        check(case);
    }
}

#[test]
fn fifo_and_lifecycle() {
    for case in ["fifo-one", "fifo-larger", "lifecycle"] {
        check(case);
    }
}

#[test]
fn shared_channel_operations_remain_independent() {
    for case in ["pending", "buffer", "buffer-reconcile"] {
        check(case);
    }
}

#[test]
fn cleanup_and_retirement() {
    for case in ["retry", "sticky", "registration-reentry", "example"] {
        check(case);
    }
}

#[test]
fn intentionally_retained_deferred_detach() {
    check_child("retained-comms-metadata");
}
