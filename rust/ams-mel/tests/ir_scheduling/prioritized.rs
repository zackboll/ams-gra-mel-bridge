//! Compiled-mock `send(PrioritizedTrackListCmd)` scenarios. Each child process
//! owns one mock instance; futures use family 19 and probe family 12.
use super::*;

const WAIT_MS: u32 = 5_000;
const DISPATCH: &str = "scheduling_prioritized_track_list_sent";
const MOCK_FAMILY: u32 = 19;
const PROBE_FAMILY: u32 = 12;
const FIELDS: usize = 19;

fn track(i: usize) -> SchedulingTrackData {
    let tasks = [
        TaskKind::NoTask,
        TaskKind::AbortTask,
        TaskKind::IrstCamCal,
        TaskKind::CamCal,
        TaskKind::IrstBoresight,
        TaskKind::Idle,
        TaskKind::IrstScan,
        TaskKind::IrstPosition,
        TaskKind::IrstStt,
        TaskKind::IrstMtt,
        TaskKind::IrstUpdate,
        TaskKind::Reserved1,
        TaskKind::Reserved2,
        TaskKind::Reserved3,
        TaskKind::Reserved4,
        TaskKind::Reserved5,
        TaskKind::Reserved6,
    ];
    let n = i as u64;
    // Cross-crate annotations check that both crates export the same types.
    let position: ams_mel_ir::RangeAzimuthElevation = RangeAzimuthElevation {
        range_m: if i == 0 { -0.0 } else { i as f64 + 0.5 },
        azimuth_rad: f64::INFINITY,
        elevation_rad: f64::from_bits(0x7ff8_0000_0000_0001 + n),
        range_rate_mps: f64::from_bits(1 + n),
    };
    let task: ams_mel_ir::TaskKind = tasks[i % tasks.len()];
    let data: ams_mel_ir::SchedulingTrackData = SchedulingTrackData {
        timestamp_ns: [i64::MIN, i64::MAX, 0, -1][i % 4],
        track_id: [i32::MIN, i32::MAX, -(i as i32), 7][i % 4],
        irst_priority: u32::MAX - i as u32,
        reserved_priority: 0x8000_0000 + i as u32,
        irst_precedence: i as u32,
        reserved_precedence: u32::MAX ^ i as u32,
        is_skippable: i & 1 == 1,
        maintain_outside_fos: i & 2 == 2,
        irst_track_id: [i32::MAX, i32::MIN, 0, -(i as i32)][i % 4],
        position,
        velocity: RangeAzimuthElevation {
            range_m: f64::NEG_INFINITY,
            azimuth_rad: f64::from_bits(0xfff4_0000_0000_0000 + n),
            elevation_rad: -(i as f64) - 0.25,
            range_rate_mps: f64::from_bits(0x8000_0000_0000_0000 | n),
        },
        task,
        command_id: 0xf000_0000 + i as u32,
    };
    data
}

fn command(length: usize, track_count: u32) -> SchedulingPrioritizedTrackListCommand {
    let command: ams_mel_ir::SchedulingPrioritizedTrackListCommand =
        SchedulingPrioritizedTrackListCommand {
            schedule_time_ns: i64::MIN,
            time_to_live_ns: i64::MAX,
            command_id: u32::MAX,
            track_count,
            tracks: (0..length).map(track).collect(),
        };
    command
}

/// Expected 5 + 19 * length words, exactly as the mock records published getters.
fn expected_words(command: &SchedulingPrioritizedTrackListCommand) -> Vec<u64> {
    let mut words = vec![
        command.schedule_time_ns as u64,
        command.time_to_live_ns as u64,
        u64::from(command.command_id),
        u64::from(command.track_count),
        command.tracks.len() as u64,
    ];
    for t in &command.tracks {
        let (p, v) = (t.position, t.velocity);
        words.extend([
            t.timestamp_ns as u64,
            t.track_id as u64,
            u64::from(t.irst_priority),
            u64::from(t.reserved_priority),
            u64::from(t.irst_precedence),
            u64::from(t.reserved_precedence),
            u64::from(t.is_skippable),
            u64::from(t.maintain_outside_fos),
            t.irst_track_id as u64,
            p.range_m.to_bits(),
            p.azimuth_rad.to_bits(),
            p.elevation_rad.to_bits(),
            p.range_rate_mps.to_bits(),
            v.range_m.to_bits(),
            v.azimuth_rad.to_bits(),
            v.elevation_rad.to_bits(),
            v.range_rate_mps.to_bits(),
            t.task as u64,
            u64::from(t.command_id),
        ]);
    }
    assert_eq!(words.len(), 5 + FIELDS * command.tracks.len());
    words
}

fn verify_values(pin: &Pin, expected: &[u64]) {
    // SAFETY: exact mock-only signature on a pinned DSO; the mock copies under
    // its own mutex only when the capacity is sufficient.
    let actual = unsafe {
        let symbol = dlsym(pin.0, c"mock_prioritized_values".as_ptr());
        assert!(!symbol.is_null());
        let read: unsafe extern "C" fn(*mut u64, usize) -> usize = std::mem::transmute(symbol);
        let mut actual = vec![0_u64; expected.len()];
        assert_eq!(read(actual.as_mut_ptr(), actual.len()), expected.len());
        actual
    };
    for (index, (actual, expected)) in actual.iter().zip(expected).enumerate() {
        assert_eq!(actual, expected, "provider word {index}");
    }
}

fn check_dispatch(log: &Log, pin: &Pin, count: u32) {
    assert_eq!(pin.count(c"mock_prioritized_calls"), count);
    assert_eq!(pin.count(c"mock_scheduling_specific_calls"), 0);
    log.check(DISPATCH, count as usize);
    log.check("keepalive_sent", 0);
    log.check("comms_sent", 0);
    log.check("scheduling_update_track_list_registered", 0);
    log.no_unexpected_scheduling_operations(Some(DISPATCH));
}

fn check_error(error: Error, kind: ErrorKind, diagnostic: &str) {
    assert_eq!(error.kind(), &kind);
    assert_eq!(error.diagnostic(), Some(diagnostic));
}

fn completed(response: TrackListResponse) -> TrackListResult {
    TrackListResult::Completed { response }
}

fn wait_for_track_list_cleanup() {
    let mut observed = 0;
    // SAFETY: test-only handshake; drain TrackList final-owner notifications.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(PROBE_FAMILY, 0, 0, &mut observed) },
        1
    );
}

fn assert_unavailable(channel: &mut SchedulingChannel, closed: bool) {
    check_error(
        channel.send_prioritized_tracks(&command(1, 1)).unwrap_err(),
        ErrorKind::ProviderFailed,
        if closed {
            "IR Scheduling channel is closed"
        } else {
            "common channel is not available"
        },
    );
}

/// Submits, checks provider values and the cached result, then retires the owner.
fn round_trip(
    channel: &mut SchedulingChannel,
    pin: &Pin,
    command: &SchedulingPrioritizedTrackListCommand,
    expected: Result<TrackListResult, (ErrorKind, &str)>,
) {
    let words = expected_words(command);
    let mut request: TrackListRequest = channel.send_prioritized_tracks(command).unwrap();
    verify_values(pin, &words);
    let first = request.wait(WAIT_MS);
    // Repeated observation returns the cached terminal value.
    assert_eq!(request.wait(0), first);
    assert_eq!(request.wait(0), first);
    match expected {
        Ok(result) => assert_eq!(first.unwrap(), result),
        Err((kind, diagnostic)) => check_error(first.unwrap_err(), kind, diagnostic),
    }
    request.close().unwrap();
    wait_for_track_list_cleanup();
}

fn fidelity(channel: &mut SchedulingChannel, pin: &Pin) -> u32 {
    let accepted = || Ok(completed(TrackListResponse::Accepted));
    // Empty, single, beyond 255 entries and deliberately inconsistent counts.
    let shapes = [(0, 0), (0, 999), (1, 0), (3, u32::MAX), (256, 1), (4097, 2)];
    for (length, count) in shapes {
        round_trip(channel, pin, &command(length, count), accepted());
    }
    let mut swapped = command(5, 5);
    swapped.schedule_time_ns = i64::MAX;
    swapped.time_to_live_ns = i64::MIN;
    swapped.command_id = 0;
    round_trip(channel, pin, &swapped, accepted());

    // The request borrows nothing: mutate and drop the command after submission.
    let mut owned = command(4, 4);
    let original = expected_words(&owned);
    let mut request = channel.send_prioritized_tracks(&owned).unwrap();
    owned.tracks[0].track_id = 123;
    owned.tracks.clear();
    owned.track_count = 0;
    drop(owned);
    verify_values(pin, &original);
    assert_eq!(
        request.wait(WAIT_MS).unwrap(),
        completed(TrackListResponse::Accepted)
    );
    drop(request); // Drop releases the completed observer once.
    wait_for_track_list_cleanup();
    shapes.len() as u32 + 2
}

fn mel_error(channel: &mut SchedulingChannel, pin: &Pin) {
    let command = command(17, 3);
    // Native fixture: "err", NUL, 0xff, then 1024 'x' bytes (1029 + terminator).
    let mut description = b"err\0\xff".to_vec();
    description.extend([b'x'; 1024]);
    let mut request = channel.send_prioritized_tracks(&command).unwrap();
    verify_values(pin, &expected_words(&command));
    let result = request.wait(WAIT_MS).unwrap();
    assert_eq!(request.wait(0).unwrap(), result);
    assert_eq!(result.description_bytes(), Some(description.as_slice()));
    assert!(result.description_utf8().unwrap().is_err());
    assert_eq!(
        result,
        TrackListResult::Rejected {
            code: MelErrorCode::InvalidState,
            description,
        }
    );
    request.close().unwrap();
    wait_for_track_list_cleanup();
}

/// Runs one immediately terminal case and returns the provider dispatch count.
fn terminal(case: &str, channel: &mut SchedulingChannel, pin: &Pin) -> u32 {
    use ErrorKind::{InternalError, ProviderException, ProviderFailed, ResourceExhausted};
    let command = command(17, 3);
    let receipt = |value| Ok(completed(value));
    let failed = |kind, diagnostic| Err((kind, diagnostic));
    match case {
        "fidelity" => return fidelity(channel, pin),
        "mel-error" => {
            mel_error(channel, pin);
            return 1;
        }
        "none" => round_trip(channel, pin, &command, receipt(TrackListResponse::None)),
        "rejected" => round_trip(channel, pin, &command, receipt(TrackListResponse::Rejected)),
        "expired" => round_trip(
            channel,
            pin,
            &command,
            receipt(TrackListResponse::RejectedExpired),
        ),
        "accepted" => round_trip(channel, pin, &command, receipt(TrackListResponse::Accepted)),
        "null" | "unowned" => round_trip(
            channel,
            pin,
            &command,
            failed(
                ProviderFailed,
                "provider returned null or unowned successful TrackListResponse",
            ),
        ),
        "bad-enum" => round_trip(
            channel,
            pin,
            &command,
            failed(
                ProviderFailed,
                "provider returned unknown TrackListResponse value",
            ),
        ),
        "future-throw" => round_trip(
            channel,
            pin,
            &command,
            failed(ProviderException, "mock prioritized future exception"),
        ),
        "reentry" => {
            arm_reentry(
                pin,
                c"mock_prioritized_reentry",
                channel.channel_view().unwrap(),
            );
            round_trip(channel, pin, &command, receipt(TrackListResponse::Accepted));
            finish_reentry();
        }
        _ => {
            // Submission errors publish no request; Rust never retries them.
            let (dispatched, kind, diagnostic) = match case {
                "send-throw" => (1, ProviderException, "mock prioritized send exception"),
                "invalid-future" => (
                    1,
                    ProviderFailed,
                    "provider returned an invalid common request future",
                ),
                "native-allocation" => (
                    0,
                    ResourceExhausted,
                    "PrioritizedTrackListCmd allocation failed before send",
                ),
                "pre-allocation" => (
                    0,
                    ResourceExhausted,
                    "allocation failed before provider send",
                ),
                "pre-after-claim" => (
                    0,
                    ResourceExhausted,
                    "common channel preparation failed before provider send",
                ),
                "pre-worker-launch" | "pre-detach" => (
                    0,
                    InternalError,
                    "worker establishment failed before provider send",
                ),
                _ => unreachable!("{case}"),
            };
            check_error(
                channel.send_prioritized_tracks(&command).unwrap_err(),
                kind,
                diagnostic,
            );
            if dispatched == 1 {
                verify_values(pin, &expected_words(&command));
            }
            return dispatched;
        }
    }
    1
}

/// Admission is released only after the completion graph retires.
fn admission_release(
    log: &Log,
    pin: &Pin,
    channel: &mut SchedulingChannel,
    first: TrackListRequest,
) {
    let finish = |mut request: TrackListRequest| {
        pin.release(MOCK_FAMILY);
        let result = request.wait(WAIT_MS).unwrap();
        assert_eq!(result, completed(TrackListResponse::Accepted));
        request.close().unwrap();
        wait_for_track_list_cleanup();
    };
    finish(first);
    check_dispatch(log, pin, 1);
    // The retired graph returned its permit: exactly one more admission.
    let command = command(2, 2);
    let second = channel.send_prioritized_tracks(&command).unwrap();
    verify_values(pin, &expected_words(&command));
    check_error(
        channel.send_prioritized_tracks(&command).unwrap_err(),
        ErrorKind::ResourceExhausted,
        "async request limit reached",
    );
    finish(second);
    check_dispatch(log, pin, 2);
}

fn pending(case: &str, log: &Log, pin: Pin, session: Session, mut channel: SchedulingChannel) {
    let mut view = channel.channel_view().unwrap();
    let command = command(300, 1);
    let words = expected_words(&command);
    let request = if case.starts_with("post-") {
        check_error(
            channel.send_prioritized_tracks(&command).unwrap_err(),
            ErrorKind::InternalError,
            "injected publication failure; completion worker owns future",
        );
        None
    } else {
        let mut request = channel.send_prioritized_tracks(&command).unwrap();
        for timeout in [0, 5, 0] {
            assert_eq!(
                request.wait(timeout).unwrap_err().kind(),
                &ErrorKind::Timeout
            );
        }
        check_error(
            channel.send_prioritized_tracks(&command).unwrap_err(),
            ErrorKind::ResourceExhausted,
            "async request limit reached",
        );
        match case {
            "observer-close" => {
                request.close().unwrap();
                None
            }
            "observer-drop" => {
                drop(request);
                None
            }
            _ => Some(request),
        }
    };
    // The admission permit outlives observer Close, Drop or failed publication.
    check_error(
        view.send_keepalive().unwrap_err(),
        ErrorKind::ResourceExhausted,
        "async request limit reached",
    );
    verify_values(&pin, &words);
    check_dispatch(log, &pin, 1);
    if case == "resource" {
        admission_release(log, &pin, &mut channel, request.unwrap());
        view.close().unwrap();
        channel.close().unwrap();
        session.close().unwrap();
        drop(pin);
        log.check("scheduling_enabled", 1);
        log.check_cleanup_order(true);
        return;
    }
    if case == "channel-first" {
        channel.close().unwrap();
        session.close().unwrap();
    } else {
        session.close().unwrap();
        channel.close().unwrap();
    }
    assert_unavailable(&mut channel, true);
    assert_eq!(
        view.capabilities().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    view.close().unwrap();
    drop(pin);
    for event in [
        "scheduling_disabled",
        "channel_detached",
        "library_unloaded",
    ] {
        log.check(event, 0);
    }
    let pin = Pin::loaded(); // The pending graph alone retained the provider.
    pin.release(MOCK_FAMILY);
    if let Some(mut request) = request {
        let result = request.wait(WAIT_MS);
        assert_eq!(request.wait(0), result);
        if case == "detach-fail" {
            check_error(
                result.unwrap_err(),
                ErrorKind::ProviderFailed,
                "deferred Scheduling cleanup failed",
            );
        } else {
            assert_eq!(result.unwrap(), completed(TrackListResponse::Accepted));
        }
        request.close().unwrap();
    }
    wait_for_track_list_cleanup();
    check_dispatch(log, &pin, 1);
    log.check("scheduling_enabled", 1);
    drop(pin);
    if case == "detach-fail" {
        // Ownership uncertain: native code conservatively retains the graph.
        log.check("channel_detach_failed", 1);
        log.check("scheduling_disabled", 1);
        log.check("channel_detached", 0);
        log.check("scheduling_channel_destroyed", 0);
        log.check("library_unloaded", 0);
        drop(Pin::loaded());
    } else {
        log.check_cleanup_order(true);
    }
}

pub(super) fn run(scenario: &str, log: &Log) {
    let case = scenario.strip_prefix("prioritized-").unwrap();
    // Failpoints are fixed before any native thread exists and never changed
    // while mock threads may read the environment (NATIVE-QA-001-R1).
    let failpoint = match case {
        "native-allocation" => Some(("AMS_MEL_TEST_TRACK_LIST_CONVERSION_FAILURE", "allocation")),
        "post-publication" => Some(("AMS_MEL_TEST_COMMON_POST_SEND_FAILURE", "allocation")),
        _ => case
            .strip_prefix("pre-")
            .map(|stage| ("AMS_MEL_TEST_COMMON_PRE_SEND_FAILURE", stage)),
    };
    if let Some((name, value)) = failpoint {
        env::set_var(name, value);
    }
    let held = matches!(
        case,
        "channel-first"
            | "session-first"
            | "observer-close"
            | "observer-drop"
            | "resource"
            | "detach-fail"
            | "post-publication"
    );
    let instance = match case {
        "admission-states" => "sched-enable-fail".to_owned(),
        "detach-fail" => "sched-prioritized-detach-fail".to_owned(),
        _ if held => "sched-prioritized-delayed".to_owned(),
        _ if failpoint.is_some() => "sched-prioritized-accepted".to_owned(),
        _ => format!("sched-{scenario}"),
    };
    let session = Session::open_with_options(
        provider(),
        &instance,
        "",
        SessionOptions {
            max_async_requests: 1,
        },
    )
    .unwrap();
    let pin = Pin::loaded();
    let mut channel = session.open_scheduling_channel(&config()).unwrap();
    // Attached: no implicit Enable, no dispatch. Preparation failpoints fire
    // before the lifecycle check, so other scenarios cover this refusal.
    if failpoint.is_none() {
        assert_unavailable(&mut channel, false);
    }
    check_dispatch(log, &pin, 0);
    log.check("scheduling_enabled", 0);
    let calls = if case == "admission-states" {
        assert_eq!(
            channel.enable().unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
        assert_unavailable(&mut channel, false); // Failed
        0
    } else {
        channel.enable().unwrap();
        if held {
            pending(case, log, pin, session, channel);
            return;
        }
        terminal(case, &mut channel, &pin)
    };
    wait_for_track_list_cleanup();
    channel.close().unwrap();
    assert_unavailable(&mut channel, true); // Closed
    session.close().unwrap();
    check_dispatch(log, &pin, calls);
    drop(pin);
    log.check("scheduling_enabled", 1);
    log.check_cleanup_order(true);
}

scenarios! {
    refuses_attached_failed_and_closed => "prioritized-admission-states",
    provider_receives_every_field_and_entry => "prioritized-fidelity",
    receipt_none => "prioritized-none",
    receipt_rejected => "prioritized-rejected",
    receipt_rejected_expired => "prioritized-expired",
    receipt_accepted => "prioritized-accepted",
    mel_error_exact_binary_description => "prioritized-mel-error",
    null_receipt => "prioritized-null",
    unowned_receipt => "prioritized-unowned",
    unknown_receipt_value => "prioritized-bad-enum",
    send_exception => "prioritized-send-throw",
    future_exception => "prioritized-future-throw",
    invalid_future_before_publication => "prioritized-invalid-future",
    reentrant_same_channel_capabilities => "prioritized-reentry",
    native_preparation_allocation_failure => "prioritized-native-allocation",
    pre_send_allocation_failure => "prioritized-pre-allocation",
    pre_send_after_claim_failure => "prioritized-pre-after-claim",
    pre_send_worker_launch_failure => "prioritized-pre-worker-launch",
    pre_send_worker_detach_failure => "prioritized-pre-detach",
    survives_channel_first_close => "prioritized-channel-first",
    survives_session_first_close => "prioritized-session-first",
    observer_close_does_not_cancel => "prioritized-observer-close",
    observer_drop_does_not_cancel => "prioritized-observer-drop",
    admission_exhaustion_and_release => "prioritized-resource",
    post_send_publication_failure_is_not_retried => "prioritized-post-publication",
    deferred_detach_failure_retains_native_graph => "prioritized-detach-fail",
}
