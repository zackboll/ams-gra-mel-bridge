//! Safe consumer calls; only lifecycle reentry and promise probes use test FFI.
use super::*;
use std::{cell::RefCell, ffi::CStr};

const REGISTRATION: &str = "common_comms_registration";
const UNAVAILABLE: &str = "common metadata registration unavailable, closed or already attempted";
const MOCK_PENDING_LEVEL: u32 = 3; // The native final-owner probe is still family 4.
const SYNC: CommsTestReport = report(0xabcd_ef01, 0xfedc_ba98);
const ENABLE: CommsTestReport = report(u32::MAX, 0x8000_0000);
const DISABLE: CommsTestReport = report(0, u32::MAX);
const ENABLE_ID: u32 = 0xe123_4567;
const DISABLE_ID: u32 = 0xe123_4568;

const fn report(command_id: u32, request_id: u32) -> CommsTestReport {
    CommsTestReport {
        command_id,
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

fn setup(fixture: &str) -> (Session, InstrumentationChannel, ChannelView) {
    let (session, owner) = metadata::setup(fixture);
    let view: ams_mel_ir::ChannelView = owner.channel_view().unwrap();
    (session, owner, view)
}

fn open_error(
    actual: CommsMetadataOpenError,
    kind: ErrorKind,
    diagnostic: &str,
    registration: Option<CommandReturn>,
) {
    let _: &ams_mel_ir::CommsMetadataOpenError = &actual;
    assert_eq!(actual.error().kind(), &kind, "{actual}");
    assert_eq!(actual.error().diagnostic(), Some(diagnostic));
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
    assert_eq!(
        stream.counters().unwrap(),
        CommsMetadataCounters {
            events_received: received,
            events_dropped_queue_full: dropped,
            malformed_or_unsupported: malformed,
        }
    );
}

fn empty(stream: &mut CommsMetadataStream, kind: ErrorKind) {
    assert_eq!(stream.receive(0).unwrap_err().kind(), &kind);
}

fn typed_empty(stream: &mut InstrumentationMetadataStream, kind: ErrorKind) {
    assert_eq!(stream.receive(0).unwrap_err().kind(), &kind);
}

fn calls(enabled: usize, disabled: usize, detached: usize) {
    assert_eq!(count("channel_attached"), 1);
    assert_eq!(count("instrumentation_enabled"), enabled);
    assert_eq!(count("instrumentation_disabled"), disabled);
    assert_eq!(count("channel_detached"), detached);
}

fn retired() {
    // No test-owned loader pin may remain. The probe alone does not join workers.
    shutdown(5_000).unwrap();
    for event in [
        "instrumentation_channel_destroyed",
        "control_destroyed",
        "manager_destroyed",
        "library_unloaded",
    ] {
        assert_eq!(count(event), 1, "{event}");
    }
}

fn registration(state: &str) {
    let (session, mut owner, mut view) = setup("common-meta-sync");
    let mut second = owner.channel_view().unwrap();
    let mut closed = owner.channel_view().unwrap();
    closed.close().unwrap();
    open_error(
        closed.open_comms_metadata(1).unwrap_err(),
        ErrorKind::ProviderFailed,
        "open_comms_metadata on a closed channel view",
        None,
    );
    for (capacity, kind) in [
        (0, ErrorKind::InvalidArgument),
        (usize::MAX, ErrorKind::InternalError),
    ] {
        let failure = view.open_comms_metadata(capacity).unwrap_err();
        assert_eq!(failure.error().kind(), &kind);
        assert_eq!(failure.registration(), None);
    }
    if state != "attached" {
        owner.enable().unwrap();
    }
    if state == "disabled" {
        second.disable().unwrap();
    }
    assert_eq!(count(REGISTRATION), 0);
    let mut stream: ams_mel_ir::CommsMetadataStream = view.open_comms_metadata(2).unwrap();
    assert!(stream.is_open());
    assert_eq!(count(REGISTRATION), 1);
    assert_eq!(count("comms_sent"), 0);
    counters(&mut stream, 1, 0, 0); // Published before registration returned.
    unavailable(&mut view);
    unavailable(&mut second);
    view.close().unwrap();
    let saved: ams_mel_ir::CommsTestReport = stream.receive(0).unwrap();
    empty(&mut stream, ErrorKind::Timeout);
    owner.close().unwrap();
    session.close().unwrap();
    retired();
    assert!(second.is_open()); // The view wrapper is live; its target is not.
    unavailable(&mut second);
    assert_eq!(
        second.send_keepalive().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(count("keepalive_sent"), 0);
    assert_eq!(count(REGISTRATION), 1);
    calls(
        usize::from(state != "attached"),
        usize::from(state != "attached"),
        1,
    );
    empty(&mut stream, ErrorKind::StreamStopped);
    counters(&mut stream, 1, 0, 0);
    stream.close().unwrap();
    stream.close().unwrap();
    assert!(!stream.is_open());
    empty(&mut stream, ErrorKind::ProviderFailed);
    assert_eq!(
        stream.counters().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    second.close().unwrap();
    assert_eq!(saved, SYNC);
}

fn refusal(case: &str) {
    let (kind, diagnostic, returned) = match case {
        "refuse" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration NotSupported",
            Some(CommandReturn::NotSupported),
        ),
        "fail" | "partial" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration refused",
            Some(CommandReturn::Fail),
        ),
        "not-implemented" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration refused",
            Some(CommandReturn::NotImplemented),
        ),
        "bad-pointer" => (
            ErrorKind::ProviderFailed,
            "ChannelCommsTestRep registration refused",
            Some(CommandReturn::BadPointer),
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
    let (session, mut owner, mut view) = setup(&format!("common-meta-{case}"));
    let mut second = owner.channel_view().unwrap();
    open_error(
        view.open_comms_metadata(2).unwrap_err(),
        kind,
        diagnostic,
        returned,
    );
    unavailable(&mut second);
    // Failed common registration does not consume the typed one-shot.
    let mut typed = owner.open_metadata(1).unwrap();
    typed_empty(&mut typed, ErrorKind::Timeout);
    owner.enable().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired();
    typed_empty(&mut typed, ErrorKind::StreamStopped);
    assert_eq!(count(REGISTRATION), 1);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    assert_eq!(
        count("common_comms_partial_callback_at_destruction"),
        usize::from(matches!(case, "partial" | "throw"))
    );
    typed.close().unwrap();
}

thread_local! {
    static REENTRY: RefCell<Option<(ChannelView, Option<CommsMetadataOpenError>)>> = const { RefCell::new(None) };
}

extern "C" fn try_registration() {
    REENTRY.with_borrow_mut(|slot| {
        if let Some((view, outcome)) = slot {
            *outcome = view.open_comms_metadata(1).err();
        }
    });
}

fn transient() {
    let (session, mut owner, mut view) = setup("common-meta-instrumentation-transient");
    let pin = Pin::loaded();
    for (symbol, enable) in [
        (c"mock_enable_reentry", true),
        (c"mock_disable_reentry", false),
    ] {
        REENTRY.set(Some((owner.channel_view().unwrap(), None)));
        install_hook(&pin, symbol);
        if enable {
            owner.enable().unwrap();
        } else {
            view.disable().unwrap();
        }
        let (_, outcome) = REENTRY.take().unwrap();
        open_error(
            outcome.expect("transient registration rejected"),
            ErrorKind::ProviderFailed,
            UNAVAILABLE,
            None,
        );
        assert_eq!(count(REGISTRATION), 0);
    }
    let mut stream = view.open_comms_metadata(1).unwrap();
    empty(&mut stream, ErrorKind::Timeout);
    owner.close().unwrap();
    session.close().unwrap();
    drop(pin);
    retired();
    assert_eq!(count(REGISTRATION), 1);
    empty(&mut stream, ErrorKind::StreamStopped);
    stream.close().unwrap();
}

fn install_hook(pin: &Pin, symbol: &CStr) {
    // SAFETY: the pinned mock's two named setters have this signature and
    // invoke the hook synchronously on the same thread, using a distinct view.
    unsafe {
        let setter = dlsym(pin.0, symbol.as_ptr());
        assert!(!setter.is_null());
        let install: unsafe extern "C" fn(extern "C" fn()) = std::mem::transmute(setter);
        install(try_registration);
    }
}

fn failed_attachment() {
    let (session, mut owner, mut view) = setup("instr-enable-fail");
    assert_eq!(
        owner.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert!(owner.is_open());
    unavailable(&mut view);
    owner.close().unwrap();
    session.close().unwrap();
    retired();
    assert_eq!(count(REGISTRATION), 0);
}

fn final_owners(family: u32, expected: u64) {
    let mut observed = 0;
    // SAFETY: operation 0 drains the bounded test-only probe into live storage.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(family, 0, 0, &mut observed) },
        1
    );
    assert_eq!(observed, expected, "probe family {family}");
}

fn send(view: &mut ChannelView, value: CommsTestReport) -> CommsRequest {
    view.submit_comms_test(CommsTestRequest {
        command_id: value.command_id,
        request_id: value.request_id,
        ..IDS
    })
    .unwrap()
}

fn wait_comms(request: &mut CommsRequest, value: CommsTestReport) {
    let expected = CommsTestResult::Completed { report: value };
    assert_eq!(request.wait(5_000).unwrap(), expected);
    assert_eq!(request.wait(0).unwrap(), expected);
}

fn bounded_fifo() {
    let (session, mut owner, mut view) = setup("common-meta-saturation");
    let mut stream = view.open_comms_metadata(3).unwrap();
    empty(&mut stream, ErrorKind::Timeout);
    // No producer can deliver here until a public send below. The child watchdog
    // guards an unbounded wait; the monotonic lower bound distinguishes polling.
    let start = Instant::now();
    assert_eq!(stream.receive(10).unwrap_err().kind(), &ErrorKind::Timeout);
    assert!(start.elapsed() >= Duration::from_millis(10));
    counters(&mut stream, 0, 0, 0);
    let input = [
        report(u32::MAX, 0),
        report(0, 0x8000_0000),
        report(u32::MAX, 0),
        report(12, u32::MAX),
    ];
    for value in input {
        let mut request = send(&mut view, value);
        wait_comms(&mut request, value);
        request.close().unwrap();
    }
    // Two nulls precede each valid report, including while at capacity. There
    // is no invalid scalar value: every pair of unsigned IDs is representable.
    counters(&mut stream, 12, 1, 8);
    let owned = stream.receive(0).unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired();
    final_owners(PROBE_COMMS, 4);
    assert_eq!(count("comms_sent"), 4);
    assert_eq!(count(REGISTRATION), 1);
    for value in &input[1..3] {
        assert_eq!(&stream.receive(0).unwrap(), value);
    }
    empty(&mut stream, ErrorKind::StreamStopped);
    counters(&mut stream, 12, 1, 8);
    stream.close().unwrap();
    assert_eq!(owned, input[0]);
}

fn coexistence(close_common: bool) {
    let (session, mut owner, mut view) = setup("common-meta-instrumentation-ada");
    let mut second = owner.channel_view().unwrap();
    let mut common = view.open_comms_metadata(1).unwrap();
    let mut typed = owner.open_metadata(2).unwrap();
    unavailable(&mut second);
    view.close().unwrap();
    let original = second.capabilities().unwrap();
    owner.enable().unwrap();
    second.disable().unwrap();
    counters(&mut common, 2, 1, 0);
    assert_eq!(typed.counters().unwrap(), metadata::counters(2, 0, 0));
    assert_eq!(second.capabilities().unwrap(), original);
    let saved = common.receive(0).unwrap();
    assert_eq!(saved, ENABLE); // The common queue dropped Disable; typed did not.
    owner.enable().unwrap();
    counters(&mut common, 3, 1, 0); // Now only the typed queue is full.
    assert_eq!(typed.counters().unwrap(), metadata::counters(3, 1, 0));
    assert_eq!(common.receive(0).unwrap(), ENABLE);
    assert_eq!(typed.receive(0).unwrap(), typed_report(ENABLE_ID));
    assert_eq!(typed.receive(0).unwrap(), typed_report(DISABLE_ID));
    empty(&mut common, ErrorKind::Timeout);
    typed_empty(&mut typed, ErrorKind::Timeout);
    if close_common {
        common.close().unwrap();
    } else {
        typed.close().unwrap();
    }
    second.disable().unwrap(); // Delivers to the still-open receiver.
    unavailable(&mut second); // Disable and observer Close do not reset the one-shot.
    assert_eq!(
        owner.open_metadata(1).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    owner.close().unwrap();
    session.close().unwrap();
    retired();
    calls(2, 2, 1);
    assert_eq!(count(REGISTRATION), 1);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    if close_common {
        assert_eq!(typed.counters().unwrap(), metadata::counters(4, 1, 0));
        assert_eq!(typed.receive(0).unwrap(), typed_report(DISABLE_ID));
        typed_empty(&mut typed, ErrorKind::StreamStopped);
        typed.close().unwrap();
    } else {
        counters(&mut common, 4, 1, 0);
        assert_eq!(common.receive(0).unwrap(), DISABLE);
        empty(&mut common, ErrorKind::StreamStopped);
        common.close().unwrap();
    }
    unavailable(&mut second);
    assert_eq!(saved, ENABLE);
}

fn pending_requests() {
    let (session, mut owner, mut view) = setup("common-meta-instrumentation-pending");
    let mut common = view.open_comms_metadata(3).unwrap();
    let mut typed = owner.open_metadata(2).unwrap();
    let pin = Pin::loaded();
    owner.enable().unwrap();
    let mut keep = view.send_keepalive().unwrap();
    let direct = report(DISABLE_ID, u32::MAX);
    let mut comms = send(&mut view, direct);
    let mut level = owner
        .submit_level(&InstrumentationLevelCommand {
            command_id: DISABLE_ID,
            ..LEVEL
        })
        .unwrap();
    view.disable().unwrap();
    for value in [ENABLE, direct, DISABLE] {
        assert_eq!(common.receive(0).unwrap(), value);
    }
    for id in [ENABLE_ID, DISABLE_ID] {
        assert_eq!(typed.receive(0).unwrap(), typed_report(id));
    }
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(
        owner.submit_level(&LEVEL).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(count("instrumentation_level_sent"), 1);
    pin.release(MOCK_PENDING_LEVEL);
    assert_eq!(level.wait(5_000).unwrap(), LEVEL_RESULT);
    assert_eq!(level.wait(0).unwrap(), LEVEL_RESULT);
    level.close().unwrap();
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(MOCK_KEEPALIVE);
    assert_eq!(keep.wait(5_000).unwrap(), KEEPALIVE);
    assert_eq!(keep.wait(0).unwrap(), KEEPALIVE);
    keep.close().unwrap();
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(MOCK_COMMS);
    wait_comms(&mut comms, direct);
    comms.close().unwrap();
    empty(&mut common, ErrorKind::Timeout);
    typed_empty(&mut typed, ErrorKind::Timeout);
    counters(&mut common, 3, 0, 0);
    assert_eq!(typed.counters().unwrap(), metadata::counters(2, 0, 0));

    // Common sends still admit while Attached. Level requires re-enable.
    let mut keep = view.send_keepalive().unwrap();
    let mut comms = send(&mut view, direct);
    owner.enable().unwrap();
    let abandoned = owner.submit_level(&LEVEL).unwrap();
    abandoned.close().unwrap();
    owner.close().unwrap();
    assert!(!owner.is_open());
    session.close().unwrap();
    unavailable(&mut view); // Still physically attached, already ineligible.
    calls(2, 1, 0);
    assert_eq!(typed.receive(0).unwrap(), typed_report(ENABLE_ID));
    typed_empty(&mut typed, ErrorKind::StreamStopped);
    typed.close().unwrap();
    assert_eq!(keep.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(MOCK_KEEPALIVE);
    assert_eq!(keep.wait(5_000).unwrap(), KEEPALIVE);
    keep.close().unwrap();
    pin.release(MOCK_COMMS);
    wait_comms(&mut comms, direct);
    comms.close().unwrap();
    calls(2, 1, 0); // The observerless level promise is still held.
    assert_eq!(count("instrumentation_channel_destroyed"), 0);
    pin.release(MOCK_PENDING_LEVEL);
    assert_eq!(promise_counts(&pin), (6, 6));
    drop(pin);
    retired();
    for (family, expected) in [(PROBE_KEEPALIVE, 2), (PROBE_COMMS, 2), (PROBE_LEVEL, 3)] {
        assert_eq!(count(&format!("provider_result_scope_exited_{family}")), 2);
        // Includes one unadmitted level input destroyed on the local rejection.
        final_owners(family, expected);
    }
    calls(2, 2, 1);
    for event in ["keepalive_sent", "comms_sent", "instrumentation_level_sent"] {
        assert_eq!(count(event), 2, "{event}");
    }
    assert_eq!(count(REGISTRATION), 1);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    // Close-only Disable attempted a callback, but the queue was already inactive.
    counters(&mut common, 6, 0, 0);
    assert_eq!(common.receive(0).unwrap(), direct);
    assert_eq!(common.receive(0).unwrap(), ENABLE);
    empty(&mut common, ErrorKind::StreamStopped);
    common.close().unwrap();
    unavailable(&mut view);
}

fn promise_counts(pin: &Pin) -> (u64, u64) {
    let (mut submitted, mut released) = (0, 0);
    // SAFETY: the existing mock control's operation 0 snapshots two live u64s.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_completion_gate".as_ptr());
        assert!(!symbol.is_null());
        let gate: unsafe extern "C" fn(u32, u64, *mut u64, *mut u64) -> i32 =
            std::mem::transmute(symbol);
        assert_eq!(gate(0, 0, &mut submitted, &mut released), 1);
    }
    (submitted, released)
}

fn terminal_failure(sticky: bool) {
    let fixture = if sticky {
        "common-meta-instrumentation-sticky"
    } else {
        "common-meta-detach-fail"
    };
    let (session, mut owner, mut view) = setup(fixture);
    let mut common = view.open_comms_metadata(2).unwrap();
    let mut typed = owner.open_metadata(2).unwrap();
    owner.enable().unwrap();
    let queued = if sticky {
        assert_eq!(view.disable().unwrap_err().provider_return, Some(2));
        unavailable(&mut view);
        ENABLE
    } else {
        let value = report(0, u32::MAX);
        let mut req = send(&mut view, value);
        wait_comms(&mut req, value);
        req.close().unwrap();
        // Establish release of the request's claim before testing synchronous
        // detach/retry. This probe is not the teardown or retirement fence.
        final_owners(PROBE_COMMS, 1);
        value
    };
    let diagnostic = if sticky {
        "Instrumentation disable failed"
    } else {
        "Instrumentation detach failed; provider state retained"
    };
    error(
        owner.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        diagnostic,
    );
    assert_eq!(owner.is_open(), !sticky);
    assert_eq!(count("channel_detach_failed"), usize::from(!sticky));
    unavailable(&mut view);
    if !sticky {
        calls(1, 1, 0);
        assert_eq!(count("instrumentation_channel_destroyed"), 0);
    }
    assert_eq!(common.receive(0).unwrap(), queued);
    if sticky {
        assert_eq!(typed.receive(0).unwrap(), typed_report(ENABLE_ID));
    }
    empty(&mut common, ErrorKind::ProviderFailed);
    typed_empty(&mut typed, ErrorKind::ProviderFailed);
    if !sticky {
        owner.close().unwrap();
    }
    assert!(!owner.is_open());
    session.close().unwrap();
    retired();
    // A failed terminal detach can replay the close-only Disable. Sticky
    // standalone failure instead consumes that obligation before detach.
    calls(1, if sticky { 1 } else { 2 }, 1);
    empty(&mut common, ErrorKind::ProviderFailed);
    typed_empty(&mut typed, ErrorKind::ProviderFailed);
    counters(&mut common, 1, 0, 0);
    common.close().unwrap();
    typed.close().unwrap();
}

fn retained() {
    let (session, mut owner, mut view) = setup("common-meta-instrumentation-deferred-detach");
    let mut common = view.open_comms_metadata(2).unwrap();
    let mut typed = owner.open_metadata(1).unwrap();
    owner.enable().unwrap();
    let value = report(9, 7);
    let mut req = send(&mut view, value);
    assert_eq!(req.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    owner.close().unwrap();
    assert!(!owner.is_open());
    session.close().unwrap();
    calls(1, 0, 0);
    let pin = Pin::loaded();
    pin.release(MOCK_COMMS);
    for timeout in [5_000, 0] {
        error(
            req.wait(timeout).unwrap_err(),
            ErrorKind::ProviderFailed,
            "deferred Instrumentation cleanup failed",
        );
    }
    req.close().unwrap();
    final_owners(PROBE_COMMS, 1);
    assert_eq!(promise_counts(&pin), (1, 1));
    drop(pin);
    assert_eq!(common.receive(0).unwrap(), ENABLE);
    assert_eq!(common.receive(0).unwrap(), value);
    assert_eq!(typed.receive(0).unwrap(), typed_report(ENABLE_ID));
    empty(&mut common, ErrorKind::ProviderFailed);
    typed_empty(&mut typed, ErrorKind::ProviderFailed);
    common.close().unwrap();
    typed.close().unwrap();
    view.close().unwrap();
    error(
        shutdown(0).unwrap_err(),
        ErrorKind::Timeout,
        "provider loader references are still outstanding (possibly retained)",
    );
    assert_eq!(count("channel_detach_failed"), 1);
    assert_eq!(count("instrumentation_channel_destroyed"), 0);
    assert_eq!(count("library_unloaded"), 0);
    calls(1, 1, 0);
}

fn buffer() {
    let (session, mut owner, mut view) = setup("registration020-instrumentation-complete");
    let mut common = view.open_comms_metadata(1).unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    let original = [0xa5; 16];
    buffer.write_storage(0, &original).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    assert_eq!(common.receive(0).unwrap(), report(20, 1));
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
    error(
        owner.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        "Instrumentation Buffer registrations outstanding",
    );
    assert!(owner.is_open());
    empty(&mut common, ErrorKind::Timeout); // Refused Close did not stop admission.
    assert_eq!(count("application_unregister_entered"), 0);
    view.unregister_buffer(&mut buffer).unwrap();
    assert_eq!(common.receive(0).unwrap(), report(20, 2));
    assert_eq!(buffer.read_storage(0, 16).unwrap(), original);
    buffer.close().unwrap();
    owner.close().unwrap();
    session.close().unwrap();
    retired();
    calls(1, 1, 1);
    for event in [
        REGISTRATION,
        "application_register_entered",
        "application_unregister_entered",
        "application_identity_verified",
    ] {
        assert_eq!(count(event), 1, "{event}");
    }
    counters(&mut common, 2, 0, 0);
    empty(&mut common, ErrorKind::StreamStopped);
    common.close().unwrap();
}

pub(super) fn run(case: &str) {
    match case {
        "attached" | "enabled" | "disabled" => registration(case),
        "transient" => transient(),
        "failed-attachment" => failed_attachment(),
        "fifo" => bounded_fifo(),
        "close-common" => coexistence(true),
        "close-typed" => coexistence(false),
        "pending" => pending_requests(),
        "sticky" => terminal_failure(true),
        "retry" => terminal_failure(false),
        "retained" => {
            retained();
            // The graph is intentionally still loaded: do not run DSO exit
            // handlers, and let the parent reap us before removing the log.
            use std::io::Write;
            let mut output = std::io::stdout().lock();
            writeln!(
                output,
                "INSTRUMENTATION_CHILD_COMPLETE comms-metadata-retained"
            )
            .unwrap();
            output.flush().unwrap();
            unsafe extern "C" {
                fn _Exit(status: i32) -> !;
            }
            // SAFETY: this branch runs only in the isolated fixture process.
            unsafe { _Exit(0) }
        }
        "buffer" => buffer(),
        "example" => {
            comms_metadata_example::run(&provider()).unwrap();
            calls(2, 2, 1);
            for event in [
                REGISTRATION,
                "instrumentation_callback_registered",
                "keepalive_sent",
                "comms_sent",
                "instrumentation_level_sent",
                "library_unloaded",
            ] {
                assert_eq!(count(event), 1, "{event}");
            }
        }
        case => refusal(case),
    }
}

fn check(case: &str) {
    check_child(&format!("comms-metadata-{case}"));
}

#[test]
fn registration_eligibility_and_one_shot() {
    for case in [
        "attached",
        "enabled",
        "disabled",
        "transient",
        "failed-attachment",
    ] {
        check(case);
    }
}

#[test]
fn provider_return_and_partial_registration_matrix() {
    for case in [
        "refuse",
        "fail",
        "partial",
        "throw",
        "not-implemented",
        "bad-pointer",
        "unknown",
    ] {
        check(case);
    }
}

#[test]
fn fifo_full_width_duplicates_and_malformed_callbacks() {
    check("fifo");
}

#[test]
fn independent_metadata_observers_across_disable() {
    check("close-common");
    check("close-typed");
}

#[test]
fn pending_requests_and_terminal_drain() {
    check("pending");
}

#[test]
fn terminal_failure_and_explicit_retry() {
    check("sticky");
    check("retry");
}

#[test]
fn intentionally_retained_deferred_detach() {
    check("retained");
}

#[test]
fn preserves_application_buffer_protection() {
    check("buffer");
}

#[test]
fn public_example() {
    check("example");
}
