use std::{env, fs, path::PathBuf, process::Command};

use ams_mel::{
    shutdown, CloseDisposition, ComponentLocation, DetachAttempt, DetachCleanup, ErrorKind,
    ReleaseCleanup, ReleaseOutcome, ReleaseResult, Session, StackFrameHeader, StackedConfig,
    StackedReleaseEvent, StackedReleaseObserver, StackedReleasePoll, StackedReleaseReason, UciId,
};
use ReleaseOutcome::*;
use StackedReleaseReason::*;

const LOG: &str = "AMS_MEL_TEST_LIFETIME_LOG";
const CHILD: &str = "AMS_MEL_RUST058_CHILD";

fn session(instance: &str) -> Session {
    let path = env::var_os("AMS_MEL_TEST_PROVIDER_DIR").map_or_else(
        || {
            PathBuf::from(env!("CARGO_MANIFEST_DIR"))
                .join("../../native/build-tests/test-providers")
        },
        PathBuf::from,
    );
    Session::open(path.join("libmock_ir_provider.so"), instance, "").unwrap()
}

fn config() -> StackedConfig {
    StackedConfig::new(
        UciId::new([1; 16], "stack").unwrap(),
        UciId::new([2; 16], "platform").unwrap(),
        ComponentLocation::new(0., 0., 0., "sensor", "platform").unwrap(),
    )
}

fn event_count(event: &str) -> usize {
    fs::read_to_string(env::var_os(LOG).unwrap())
        .unwrap()
        .lines()
        .filter(|line| *line == event)
        .count()
}

fn run(case: &str, retained: bool) {
    let log = env::temp_dir().join(format!("rust058-{}-{case}.log", std::process::id()));
    fs::write(&log, "").unwrap();
    let mut command = Command::new(env::current_exe().unwrap());
    command
        .args(["--exact", "stacked_header_observation_child", "--nocapture"])
        .env(CHILD, case)
        .env(LOG, &log);
    if retained {
        // Native deliberately retains a poisoned graph, not a leak-clean profile.
        let options = env::var("ASAN_OPTIONS").unwrap_or_default();
        command.env("ASAN_OPTIONS", format!("{options}:detect_leaks=0"));
    }
    let output = command.output().unwrap();
    assert!(
        output.status.success(),
        "{case}: {}\n{}\n{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr),
        fs::read_to_string(&log).unwrap()
    );
    fs::remove_file(log).unwrap();
}

#[test]
fn stacked_header_attachment_and_rollback() {
    run("attachment", false);
}

#[test]
fn stacked_header_all_fields_and_independent_metadata() {
    run("rich", false);
}

#[test]
fn stacked_header_fifo_disable_and_independent_listeners() {
    run("fifo", false);
    run("interop", false);
}

#[test]
fn stacked_release_lifetimes_and_saturation() {
    for case in [
        "overflow",
        "saturated",
        "inactive",
        "malformed",
        "mismatched",
        "wrap",
    ] {
        run(case, false);
    }
}

#[test]
fn stacked_release_retained_ownership_and_deferred_attribution() {
    for case in ["max", "refusal", "throw", "deferred", "unsafe"] {
        run(case, true);
    }
}

#[test]
fn stacked_header_observation_child() {
    let Ok(case) = env::var(CHILD) else { return };
    match case.as_str() {
        "attachment" => attachment(),
        "rich" => rich_headers(),
        "fifo" => fifo(),
        "interop" => interop(),
        "typed-retry" => detach_retry(true),
        "legacy-retry" => detach_retry(false),
        "typed-buffer-guard" => buffer_guard(true),
        "legacy-buffer-guard" => buffer_guard(false),
        case => observe(case),
    }
}

fn attachment() {
    let session1 = session("lifecycle051:stacked-listener:success");
    let cfg = StackedConfig::new(
        UciId::new(core::array::from_fn(|i| 0xa0 + i as u8), "consumer channel").unwrap(),
        UciId::new(
            core::array::from_fn(|i| 0xf0 + i as u8),
            "consumer platform",
        )
        .unwrap(),
        ComponentLocation::new(1.25, -2.5, 3.75, "station", "platform").unwrap(),
    );
    for capacity in [0, 65, usize::MAX] {
        assert_eq!(
            session1
                .open_stacked_channel_with_listener(&cfg, capacity)
                .unwrap_err()
                .kind(),
            &ErrorKind::InvalidArgument
        );
    }
    assert_eq!(event_count("stacked_attach_requested"), 0);
    for capacity in [1, 64] {
        let mut channel = session1
            .open_stacked_channel_with_listener(&cfg, capacity)
            .unwrap();
        assert_eq!(
            channel.receive_header(1_000).unwrap_err().kind(),
            &ErrorKind::StreamStopped
        );
        let result = channel.close_with_result().unwrap().0;
        assert_eq!(result.disposition, CloseDisposition::Consumed);
        assert_eq!(result.attempt, DetachAttempt::Returned(0));
    }
    assert_eq!(event_count("lifecycle_config_verified"), 2);
    assert_eq!(event_count("stacked_enabled"), 0);
    assert_eq!(event_count("stacked_disabled"), 0);
    drop(session1);

    let session1 = session("stacked-basic");
    let mut channel = session1.open_stacked_channel(&config()).unwrap();
    assert_eq!(
        channel.receive_header(0).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    let error = channel.observe_automatic_releases(1).unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::InvalidArgument);
    assert_eq!(
        error.diagnostic(),
        Some("Stacked release observation requires a stack listener")
    );
    channel.close().unwrap();
    assert_eq!(
        channel.observe_automatic_releases(1).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    drop(session1);

    for (instance, kind, attached, detached) in [
        (
            "stacked-not-advertised",
            ErrorKind::InitializationFailed,
            0,
            0,
        ),
        ("stacked-attach-null", ErrorKind::FactoryFailed, 1, 0),
        ("stack-listener-refused", ErrorKind::FactoryFailed, 1, 0),
        (
            "stacked-wrong-concrete",
            ErrorKind::InitializationFailed,
            1,
            1,
        ),
    ] {
        let before_attach = event_count("stacked_attach_requested");
        let before_detach = event_count("channel_detached");
        let session = session(instance);
        assert_eq!(
            *session
                .open_stacked_channel_with_listener(&config(), 1)
                .unwrap_err()
                .kind(),
            kind
        );
        assert_eq!(
            event_count("stacked_attach_requested") - before_attach,
            attached
        );
        assert_eq!(event_count("channel_detached") - before_detach, detached);
        session.capabilities().unwrap();
    }
    shutdown(1_000).unwrap();
}

fn id(a: u8, b: u8, label: &str) -> UciId {
    let mut uuid = [0; 16];
    uuid[..2].copy_from_slice(&[a, b]);
    UciId::new(uuid, label).unwrap()
}

fn rich_headers() {
    let session = session("stack-listener:rich");
    let mut channel = session
        .open_stacked_channel_with_listener(&config(), 2)
        .unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut reports = view.open_comms_metadata(1).unwrap();
    let mut buffers = [
        session.open_host_buffer(16, i64::from(u32::MAX)).unwrap(),
        session.open_host_buffer(16, 0).unwrap(),
    ];
    for buffer in &mut buffers {
        view.register_buffer(buffer).unwrap();
    }
    let rejected = channel.close_with_result().unwrap().0;
    assert_eq!(rejected.disposition, CloseDisposition::Rejected);
    assert_eq!(rejected.attempt, DetachAttempt::NotAttempted);
    assert!(channel.is_open());
    let mut observer = channel.observe_automatic_releases(8).unwrap();
    channel.enable().unwrap();
    assert_eq!(event_count("buffer_released"), 2);
    let first = channel.receive_header(u32::MAX).unwrap();
    let report = reports.receive(0).unwrap();
    view.disable().unwrap();
    let second = channel.receive_header(0).unwrap();
    assert_eq!(
        channel.receive_header(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    for buffer in &mut buffers {
        view.unregister_buffer(buffer).unwrap();
        buffer.close().unwrap();
    }
    reports.close().unwrap();
    view.close().unwrap();
    let detach = channel.close_with_result().unwrap().0;
    assert_eq!(detach.disposition, CloseDisposition::Consumed);
    assert_eq!(detach.attempt, DetachAttempt::Returned(0));
    assert_eq!(detach.cleanup, DetachCleanup::Succeeded);
    channel.close().unwrap();
    session.close().unwrap();
    shutdown(1_000).unwrap();
    assert_eq!(event_count("stacked_disabled"), 1);
    assert_eq!(event_count("library_unloaded"), 1);
    for _ in 0..2 {
        expect_event(&mut observer, NullBuffer, false, NoOperation, 0);
        expect_event(&mut observer, HeaderAccepted, true, Released, 0);
    }
    expect_empty(&mut observer, 0);
    assert_eq!(
        (report.command_id, report.request_id),
        (0xabcd_ef01, 0xfedc_ba98)
    );
    assert_eq!(
        first,
        StackFrameHeader {
            capability_id: id(0x80, 0x7f, "cap-μ"),
            activity_id: id(0, 0xff, "activity-雪-🌍"),
            stack_id: u32::MAX,
            packed_pixels_size: u32::MAX,
            width: 0xffff,
            height: 0x8000,
            dead_pixel_mask: u32::MAX,
            platform_id: u16::MAX,
            stack_depth: u16::MAX,
            txa_fom: u8::MAX,
            bit_depth: u8::MAX,
            pixel_depth: 0,
        }
    );
    assert_eq!(
        second,
        StackFrameHeader {
            capability_id: id(0x81, 0x7e, "cap-β"),
            activity_id: id(1, 0xfe, "activity-é"),
            stack_id: 0,
            packed_pixels_size: 0,
            width: 0,
            height: 0xffff,
            dead_pixel_mask: 0,
            platform_id: 0,
            stack_depth: 0,
            txa_fom: 0,
            bit_depth: 0,
            pixel_depth: u8::MAX,
        }
    );
}

fn fifo() {
    let session = session("stack-listener-thread:fifo");
    let mut a = session
        .open_stacked_channel_with_listener(&config(), 2)
        .unwrap();
    let mut b = session
        .open_stacked_channel_with_listener(&config(), 1)
        .unwrap();
    let mut a_view = a.channel_view().unwrap();
    let mut b_view = b.channel_view().unwrap();
    let mut a_buffers = [40, 7, 90].map(|n| session.open_host_buffer(16, n).unwrap());
    let mut b_buffer = session.open_host_buffer(16, 100).unwrap();
    for buffer in &mut a_buffers {
        a_view.register_buffer(buffer).unwrap();
    }
    b_view.register_buffer(&mut b_buffer).unwrap();
    a.enable().unwrap();
    assert_eq!(event_count("buffer_released"), 3);
    assert_eq!(
        b.receive_header(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    b.enable().unwrap();
    let b_header = b.receive_header(0).unwrap();
    assert_eq!(b_header.stack_id, 100);
    assert_eq!(b_header.activity_id, id(0, 0xff, ""));
    assert_eq!(b.receive_header(3).unwrap_err().kind(), &ErrorKind::Timeout);
    a_view.disable().unwrap();
    b_view.disable().unwrap();
    assert_eq!(a.receive_header(0).unwrap().stack_id, 40);
    assert_eq!(a.receive_header(0).unwrap().stack_id, 7);
    assert_eq!(
        a.receive_header(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    for buffer in &mut a_buffers {
        a_view.unregister_buffer(buffer).unwrap();
        buffer.close().unwrap();
    }
    b_view.unregister_buffer(&mut b_buffer).unwrap();
    b_buffer.close().unwrap();
    a_view.close().unwrap();
    b_view.close().unwrap();
    a.close().unwrap();
    b.close().unwrap();
    session.close().unwrap();
    shutdown(1_000).unwrap();
    assert_eq!(event_count("buffer_released"), 4);
}

#[test]
fn stacked_listener_detach_only_typed() {
    run("typed-retry", false);
}

#[test]
fn stacked_listener_detach_only_legacy() {
    run("legacy-retry", false);
}

#[test]
fn stacked_listener_buffer_guard_preserves_admission() {
    run("typed-buffer-guard", false);
    run("legacy-buffer-guard", false);
}

fn buffer_guard(typed: bool) {
    let session = session("stacked-basic");
    let mut channel = session
        .open_stacked_channel_with_listener(&config(), 1)
        .unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut buffer = session.open_host_buffer(16, 16).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    if typed {
        let rejected = channel.close_with_result().unwrap().0;
        assert_eq!(rejected.disposition, CloseDisposition::Rejected);
        assert_eq!(rejected.attempt, DetachAttempt::NotAttempted);
        assert_eq!(rejected.cleanup, DetachCleanup::NotObserved);
    } else {
        let error = channel.close().unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
        assert_eq!(error.diagnostic(), None);
    }
    assert!(channel.is_open());
    assert_eq!(event_count("stacked_disabled"), 0);
    assert_eq!(event_count("channel_detached"), 0);

    let mut observer = channel.observe_automatic_releases(2).unwrap();
    channel.enable().unwrap();
    assert_eq!(channel.receive_header(0).unwrap().stack_id, 16);
    expect_event(&mut observer, NullBuffer, false, NoOperation, 0);
    expect_event(&mut observer, HeaderAccepted, true, Released, 0);
    observer.close().unwrap();
    view.disable().unwrap();
    view.unregister_buffer(&mut buffer).unwrap();
    buffer.close().unwrap();
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    shutdown(1_000).unwrap();
    assert_eq!(event_count("stacked_disabled"), 1);
    assert_eq!(event_count("channel_detached"), 1);
}

fn detach_retry(typed: bool) {
    let session = session("stacked-detach-fail");
    let mut channel = session
        .open_stacked_channel_with_listener(&config(), 2)
        .unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut buffers = [16, 7].map(|id| session.open_host_buffer(16, id).unwrap());
    for buffer in &mut buffers {
        view.register_buffer(buffer).unwrap();
    }
    let mut observer = channel.observe_automatic_releases(4).unwrap();
    channel.enable().unwrap();
    let first = channel.receive_header(0).unwrap();
    assert_eq!(first.stack_id, 16);
    let copied = first.clone();
    view.disable().unwrap();
    for buffer in &mut buffers {
        view.unregister_buffer(buffer).unwrap();
        buffer.close().unwrap();
    }
    // Both headers were accepted, but only the first was consumed. Leave the
    // second queued across the failed Close to distinguish rejection from drain.
    assert_eq!(event_count("buffer_released"), 2);
    expect_event(&mut observer, NullBuffer, false, NoOperation, 0);
    expect_event(&mut observer, HeaderAccepted, true, Released, 0);
    expect_event(&mut observer, NullBuffer, false, NoOperation, 0);
    if typed {
        let result = channel.close_with_result().unwrap().0;
        assert_eq!(result.disposition, CloseDisposition::Retained);
        assert_eq!(result.cleanup, DetachCleanup::Retained);
        assert_eq!(result.attempt, DetachAttempt::Returned(2));
        assert!(!result.disable_failed);
    } else {
        assert_eq!(
            channel.close().unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
    }
    assert!(channel.is_open());
    assert_eq!(event_count("channel_detach_failed"), 1);
    assert_eq!(event_count("channel_detached"), 0);
    // Keep this as the first admission assertion: the reviewed code delivers
    // the queued second header instead of rejecting the retained owner.
    let received = channel.receive_header(0);
    assert!(
        matches!(&received, Err(error) if error.kind() == &ErrorKind::ProviderFailed),
        "detach-only owner must reject queued header reception, got {received:?}"
    );
    assert_eq!(
        channel.observe_automatic_releases(1).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        channel.enable().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        channel.capabilities().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        channel.channel_view().err().unwrap().kind(),
        &ErrorKind::ProviderFailed
    );
    assert!(observer.is_open());
    assert_eq!(first, copied);
    if typed {
        expect_event(&mut observer, HeaderAccepted, true, Released, 0);
        observer.close().unwrap();
        let result = channel.close_with_result().unwrap().0;
        assert_eq!(result.disposition, CloseDisposition::Consumed);
        assert_eq!(result.attempt, DetachAttempt::Returned(0));
        assert_eq!(result.cleanup, DetachCleanup::Succeeded);
        assert!(!result.disable_failed);
    } else {
        channel.close().unwrap();
    }
    assert!(!channel.is_open());
    view.close().unwrap();
    session.close().unwrap();
    shutdown(1_000).unwrap();
    if !typed {
        expect_event(&mut observer, HeaderAccepted, true, Released, 0);
        expect_empty(&mut observer, 0);
        observer.close().unwrap();
    }
    assert!(!observer.is_open());
    assert_eq!(first, copied);
    assert_eq!(event_count("stacked_disabled"), 1);
    assert_eq!(event_count("channel_detach_failed"), 1);
    assert_eq!(event_count("channel_detached"), 1);
}

fn interop() {
    let session = session("stack-listener:interop");
    let mut channel = session
        .open_stacked_channel_with_listener(&config(), 2)
        .unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut buffers = [1, 2].map(|id| session.open_host_buffer(16, id).unwrap());
    for buffer in &mut buffers {
        view.register_buffer(buffer).unwrap();
    }
    let mut observer = channel.observe_automatic_releases(5).unwrap();
    channel.enable().unwrap();
    let mut keepalive = view.send_keepalive().unwrap();
    keepalive.wait(1_000).unwrap();
    keepalive.close().unwrap();
    expect_event(&mut observer, HeaderAccepted, true, Released, 0);
    expect_event(&mut observer, HeaderAccepted, true, Released, 0);
    expect_event(&mut observer, HeaderQueueFull, true, Released, 0);
    expect_event(&mut observer, HeaderQueueFull, true, Released, 0);
    expect_empty(&mut observer, 0);
    view.disable().unwrap();
    assert_eq!(channel.receive_header(0).unwrap().stack_id, 1);
    assert_eq!(channel.receive_header(0).unwrap().stack_id, 2);
    assert_eq!(
        channel.receive_header(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    for buffer in &mut buffers {
        view.unregister_buffer(buffer).unwrap();
        buffer.close().unwrap();
    }
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    shutdown(1_000).unwrap();
    expect_event(&mut observer, InactiveOrMismatched, true, Released, 0);
    expect_empty(&mut observer, 0);
    assert_eq!(event_count("stack_interop_release_attempt"), 5);
}

fn expect_event(
    observer: &mut StackedReleaseObserver,
    reason: StackedReleaseReason,
    attempted: bool,
    outcome: ReleaseOutcome,
    lost: u64,
) {
    let poll = observer.poll().unwrap();
    assert_eq!(
        poll,
        StackedReleasePoll {
            event: Some(StackedReleaseEvent {
                reason,
                attempted,
                result: ReleaseResult {
                    outcome,
                    image_cleanup: ReleaseCleanup::NotObserved
                },
            }),
            lost
        }
    );
    assert_eq!(
        poll.event.unwrap().result.outcome.provider_return(),
        match outcome {
            Released => Some(0),
            ProviderRefused(code) => Some(code),
            _ => None,
        }
    );
}

fn expect_empty(observer: &mut StackedReleaseObserver, lost: u64) {
    assert_eq!(
        observer.poll().unwrap(),
        StackedReleasePoll { event: None, lost }
    );
}

fn observe(case: &str) {
    let retain = matches!(case, "max" | "refusal" | "throw" | "deferred" | "unsafe");
    let session = session(&format!("stack-listener:observe-{case}"));
    let mut channel = session
        .open_stacked_channel_with_listener(&config(), 1)
        .unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut buffer = session.open_host_buffer(16, i64::from(u32::MAX)).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    assert_eq!(
        channel.observe_automatic_releases(0).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    let mut observer = channel
        .observe_automatic_releases(match case {
            "saturated" => 1,
            "wrap" => 72,
            _ => 8,
        })
        .unwrap();
    assert_eq!(
        channel.observe_automatic_releases(1).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    expect_empty(&mut observer, 0);
    if retain && case != "unsafe" {
        assert_eq!(
            channel.enable().unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
        assert_eq!(
            channel.receive_header(0).unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
    } else {
        channel.enable().unwrap();
        if matches!(case, "unsafe" | "malformed" | "mismatched") {
            assert_eq!(
                channel.receive_header(0).unwrap_err().kind(),
                &ErrorKind::Timeout
            );
        } else {
            assert_eq!(
                channel.receive_header(0).unwrap().stack_id,
                if case == "wrap" { u32::MAX } else { 57 }
            );
            assert_eq!(
                channel.receive_header(0).unwrap_err().kind(),
                &ErrorKind::Timeout
            );
        }
        view.disable().unwrap();
        view.unregister_buffer(&mut buffer).unwrap();
    }
    view.close().unwrap();
    if case != "unsafe" {
        expect_event(
            &mut observer,
            NullBuffer,
            false,
            NoOperation,
            if case == "saturated" { 2 } else { 0 },
        );
    }
    match case {
        "saturated" => expect_empty(&mut observer, 2),
        "unsafe" => expect_event(&mut observer, UnsafeAdmission, false, Uncertain, 0),
        "deferred" => {
            expect_event(
                &mut observer,
                DeferredReturn,
                true,
                ProviderRefused(u32::MAX),
                0,
            );
            expect_event(&mut observer, HeaderNotPublished, true, Released, 0);
            expect_event(&mut observer, DeferredReturn, false, Uncertain, 0);
        }
        "max" => expect_event(
            &mut observer,
            HeaderNotPublished,
            true,
            ProviderRefused(u32::MAX),
            0,
        ),
        "refusal" => expect_event(
            &mut observer,
            HeaderNotPublished,
            true,
            ProviderRefused(0x8000_0002),
            0,
        ),
        "throw" => expect_event(
            &mut observer,
            HeaderNotPublished,
            true,
            ProviderException,
            0,
        ),
        "malformed" => expect_event(&mut observer, HeaderCopyRejected, true, Released, 0),
        "mismatched" => expect_event(&mut observer, InactiveOrMismatched, true, Released, 0),
        _ => {
            if case == "wrap" {
                for _ in 0..70 {
                    expect_event(&mut observer, DeferredReturn, true, Released, 0);
                }
            }
            expect_event(&mut observer, HeaderAccepted, true, Released, 0);
            if case == "overflow" {
                expect_event(&mut observer, HeaderQueueFull, true, Released, 0);
            }
            if case == "inactive" {
                expect_event(&mut observer, InactiveOrMismatched, true, Released, 0);
            }
        }
    }
    expect_empty(&mut observer, if case == "saturated" { 2 } else { 0 });
    let first = event_count("stack_observed_first_release");
    let second = event_count("stack_observed_second_release");
    assert_eq!(
        first,
        match case {
            "unsafe" | "wrap" => 0,
            "inactive" => 2,
            _ => 1,
        }
    );
    assert_eq!(
        second,
        usize::from(matches!(case, "deferred" | "overflow" | "saturated"))
    );
    observer.close().unwrap();
    observer.close().unwrap();
    assert!(!observer.is_open());
    assert_eq!(
        observer.poll().unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    if !retain {
        let mut replacement = channel.observe_automatic_releases(1).unwrap();
        expect_empty(&mut replacement, 0);
        drop(replacement);
        expect_empty(&mut channel.observe_automatic_releases(1).unwrap(), 0);
    }
    assert_eq!(event_count("stack_observed_first_release"), first);
    assert_eq!(event_count("stack_observed_second_release"), second);
    let result = channel.close_with_result().unwrap().0;
    if retain {
        assert_eq!(result.disposition, CloseDisposition::Rejected);
        assert_eq!(result.attempt, DetachAttempt::NotAttempted);
        assert_eq!(event_count("channel_detached"), 0);
        // Preserve the application's access to the retained graph until exit.
        std::mem::forget(channel);
        std::mem::forget(buffer);
        session.close().unwrap();
        assert_eq!(shutdown(0).unwrap_err().kind(), &ErrorKind::Timeout);
    } else {
        assert_eq!(result.disposition, CloseDisposition::Consumed);
        buffer.close().unwrap();
        session.close().unwrap();
        shutdown(1_000).unwrap();
    }
    assert_eq!(event_count("stack_observed_first_release"), first);
    assert_eq!(event_count("stack_observed_second_release"), second);
}
