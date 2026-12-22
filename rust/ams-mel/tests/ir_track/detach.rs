//! Safe typed Track Close over the existing native detach fixtures.
use super::*;

#[path = "../../../ams-mel-ir/examples/track_detach.rs"]
mod example;

const ABSENT: DetachResult = snapshot(
    CloseDisposition::Absent,
    DetachAttempt::NotAttempted,
    DetachCleanup::NotObserved,
    false,
);
const PENDING: DetachResult = snapshot(
    CloseDisposition::Consumed,
    DetachAttempt::Pending,
    DetachCleanup::Pending,
    false,
);
const UNAVAILABLE: DetachResult = snapshot(
    CloseDisposition::Unknown,
    DetachAttempt::Unavailable,
    DetachCleanup::NotObserved,
    false,
);

const fn snapshot(
    disposition: CloseDisposition,
    attempt: DetachAttempt,
    cleanup: DetachCleanup,
    disable_failed: bool,
) -> DetachResult {
    DetachResult {
        disposition,
        attempt,
        cleanup,
        disable_failed,
    }
}

fn completed(disable_failed: bool) -> DetachResult {
    snapshot(
        CloseDisposition::Consumed,
        DetachAttempt::Returned(0),
        if disable_failed {
            DetachCleanup::Failed
        } else {
            DetachCleanup::Succeeded
        },
        disable_failed,
    )
}

fn immediate(owner: &mut TrackChannel, expected: DetachResult) {
    // These annotations verify that the umbrella and direct exports are identical types.
    let (result, mut observation): (ams_mel_ir::DetachResult, ams_mel_ir::DetachObservation) =
        owner.close_with_result().unwrap();
    let observation: &mut DetachObservation = &mut observation;
    let _: (
        ams_mel_ir::CloseDisposition,
        ams_mel_ir::DetachAttempt,
        ams_mel_ir::DetachCleanup,
    ) = (expected.disposition, expected.attempt, expected.cleanup);
    assert_eq!(result, expected);
    assert!(!observation.is_open());
    assert_eq!(observation.poll().unwrap(), UNAVAILABLE);
    observation.close().unwrap();
}

fn calls(detached: usize, refused: usize, disabled: usize) {
    assert_eq!(count("channel_detached"), detached);
    assert_eq!(count("channel_detach_failed"), refused);
    assert_eq!(count("track_disabled"), disabled);
    assert_eq!(count("track_channel_destroyed"), detached);
}

fn immediate_case(case: &str) {
    let (scenario, refusal, initial_disables, final_disables, sticky) = match case {
        "success" => ("track-basic", None, 0, 0, false),
        "high" => (
            "track-detach056f-return-unknown",
            Some(DetachAttempt::Returned(0x8000_0051)),
            0,
            0,
            false,
        ),
        "max" => (
            "track-detach056f-return-max",
            Some(DetachAttempt::Returned(u32::MAX)),
            1,
            2,
            false,
        ),
        "exception" => (
            "track-detach056f-throw",
            Some(DetachAttempt::ProviderException),
            0,
            0,
            false,
        ),
        "disable-failed" => ("track-disable038-fail", None, 1, 1, true),
        "disable-retry" => (
            "track-disable038-close-retry",
            Some(DetachAttempt::Returned(2)),
            1,
            2,
            true,
        ),
        "standalone-failed" => (
            "track-disable038-sticky-detach",
            Some(DetachAttempt::Returned(2)),
            1,
            1,
            true,
        ),
        _ => unreachable!(),
    };
    let session = Session::open(provider(), scenario, "").unwrap();
    let mut owner = open(&session, &config());
    if initial_disables != 0 {
        owner.enable().unwrap();
    }
    if case == "standalone-failed" {
        let mut view = owner.channel_view().unwrap();
        assert_eq!(view.disable().unwrap_err().provider_return, Some(2));
        view.close().unwrap();
    }
    session.close().unwrap(); // Parent-first must still use the original pair.
    if let Some(attempt) = refusal {
        immediate(
            &mut owner,
            snapshot(
                CloseDisposition::Retained,
                attempt,
                DetachCleanup::Retained,
                sticky,
            ),
        );
        assert!(owner.is_open());
        assert!(owner.enable().is_err());
        calls(0, 1, initial_disables);
    }
    immediate(&mut owner, completed(sticky));
    assert!(!owner.is_open());
    immediate(&mut owner, ABSENT);
    owner.close().unwrap(); // Legacy Close after consumption is still a no-op.
    drop(owner);
    shutdown(5_000).unwrap();
    calls(1, usize::from(refusal.is_some()), final_disables);
    assert_eq!(count("library_unloaded"), 1);
}

fn buffer_guard() {
    let session = Session::open(provider(), "registration020-normal", "").unwrap();
    let mut owner = open(&session, &config());
    let mut view = owner.channel_view().unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    immediate(
        &mut owner,
        DetachResult {
            disposition: CloseDisposition::Rejected,
            ..ABSENT
        },
    );
    assert!(owner.is_open());
    calls(0, 0, 0);
    error(
        owner.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        "Track Buffer registrations outstanding",
    );
    assert!(owner.capabilities().is_ok());
    view.unregister_buffer(&mut buffer).unwrap();
    owner.enable().unwrap(); // Admission was unaffected by either rejection.
    buffer.close().unwrap();
    view.close().unwrap();
    session.close().unwrap();
    drop(owner); // Existing Drop still performs the ordinary Close.
    shutdown(5_000).unwrap();
    calls(1, 0, 1);
}

fn deferred_metadata() {
    let session = Session::open(provider(), "comms-high-held", "").unwrap();
    let mut owner = open(&session, &config());
    let mut metadata = owner.open_metadata(4).unwrap();
    let mut view = owner.channel_view().unwrap();
    let mut keepalive = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    session.close().unwrap();
    let (first, observation) = owner.close_with_result().unwrap();
    assert_eq!(first, PENDING);
    assert!(!owner.is_open());
    drop(owner);
    assert!(matches!(
        metadata.receive(0).unwrap(),
        TrackMetadataEvent::IrstTrackReport(_)
    ));
    assert_eq!(
        metadata.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    metadata.close().unwrap();
    view.close().unwrap();
    let pin = Pin::loaded();
    pin.release(1);
    assert_eq!(keepalive.wait(5_000).unwrap(), KEEPALIVE);
    keepalive.close().unwrap();
    wait_for_owner_release(1);
    assert_eq!(observation.wait(1).unwrap(), PENDING);
    calls(0, 0, 0);
    pin.release(2);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    comms.close().unwrap();
    drop(pin);
    let terminal = observation.wait(5_000).unwrap();
    assert_eq!(terminal, completed(false));
    shutdown(5_000).unwrap();
    calls(1, 0, 0);
    assert_eq!(count("library_unloaded"), 1);
    assert_eq!(observation.poll().unwrap(), terminal);
    assert_eq!(first, PENDING);
}

fn dispose_pending(drop_only: bool) {
    let session = Session::open(provider(), "comms-high-held", "").unwrap();
    let mut owner = open(&session, &config());
    let mut view = owner.channel_view().unwrap();
    let mut request = view.send_keepalive().unwrap();
    let (first, mut observation) = owner.close_with_result().unwrap();
    assert_eq!(first, PENDING);
    assert!(observation.is_open());
    if !drop_only {
        observation.close().unwrap();
        observation.close().unwrap();
        assert_eq!(observation.poll().unwrap(), UNAVAILABLE);
    }
    drop(observation);
    assert!(!owner.is_open());
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    calls(0, 0, 0);
    let pin = Pin::loaded();
    pin.release(1);
    assert_eq!(request.wait(5_000).unwrap(), KEEPALIVE);
    request.close().unwrap();
    drop(pin);
    view.close().unwrap();
    session.close().unwrap();
    shutdown(5_000).unwrap();
    calls(1, 0, 0);
}

fn detach_barrier(pin: &Pin, op: u32) {
    // SAFETY: live test-only loader reference and the existing mock signature.
    unsafe {
        let symbol = dlsym(pin.0, c"mock_c2_send_barrier".as_ptr());
        assert!(!symbol.is_null());
        let barrier: unsafe extern "C" fn(u32, u32, u32) -> i32 = std::mem::transmute(symbol);
        assert_eq!(barrier(14, op, 0), 1);
    }
}

fn deferred_failure(case: &str) {
    let (scenario, attempt, cleanup) = match case {
        "refusal" => (
            "track-detach056f-return-max",
            DetachAttempt::Returned(u32::MAX),
            DetachCleanup::Retained,
        ),
        "throw" => (
            "track-detach056f-throw",
            DetachAttempt::ProviderException,
            DetachCleanup::Retained,
        ),
        "uncertain" => (
            "track-basic",
            DetachAttempt::Uncertain,
            DetachCleanup::Uncertain,
        ),
        _ => unreachable!(),
    };
    if case == "uncertain" {
        env::set_var("AMS_MEL_TEST_TRACK_COMMON_FINISH_FAILURE", "exception");
    }
    let session = Session::open(provider(), scenario, "").unwrap();
    let mut owner = open(&session, &config());
    let mut view = owner.channel_view().unwrap();
    let mut request = view.send_keepalive().unwrap();
    let (first, mut observation) = owner.close_with_result().unwrap();
    assert_eq!(first, PENDING);
    assert_eq!(observation.wait(1).unwrap(), first);
    immediate(&mut owner, ABSENT); // A second Close never changes the first observation.
    drop(owner);
    let pin = Pin::loaded();
    if case == "refusal" {
        detach_barrier(&pin, 0);
    }
    pin.release(1);
    if case == "refusal" {
        detach_barrier(&pin, 1);
        let in_progress = observation.poll();
        detach_barrier(&pin, 2);
        assert_eq!(
            in_progress.unwrap(),
            DetachResult {
                attempt: DetachAttempt::InProgress,
                ..PENDING
            }
        );
    }
    assert_eq!(
        request.wait(5_000).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    request.close().unwrap();
    let terminal = snapshot(CloseDisposition::Consumed, attempt, cleanup, false);
    assert_eq!(observation.wait(5_000).unwrap(), terminal);
    view.close().unwrap();
    session.close().unwrap();
    drop(pin);
    assert_eq!(shutdown(5).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(observation.poll().unwrap(), terminal);
    observation.close().unwrap();
    assert_eq!(observation.poll().unwrap(), UNAVAILABLE);
    calls(0, usize::from(case != "uncertain"), 0);
    assert_eq!(count("library_unloaded"), 0);
}

pub(super) fn run(case: &str) {
    match case {
        "typed-detach-example" => example::run(&provider()).unwrap(),
        "typed-detach-buffer" => buffer_guard(),
        "typed-detach-metadata" => deferred_metadata(),
        "typed-detach-dispose" => dispose_pending(false),
        "typed-detach-drop" => dispose_pending(true),
        _ if case.starts_with("retained-typed-detach-") => {
            deferred_failure(case.strip_prefix("retained-typed-detach-").unwrap())
        }
        _ => immediate_case(case.strip_prefix("typed-detach-").unwrap()),
    }
}

#[test]
fn typed_detach_immediate_and_retry() {
    for case in [
        "typed-detach-success",
        "typed-detach-high",
        "typed-detach-max",
        "typed-detach-exception",
        "typed-detach-disable-failed",
        "typed-detach-disable-retry",
        "typed-detach-standalone-failed",
        "typed-detach-buffer",
    ] {
        check_child(case);
    }
}

#[test]
fn typed_detach_deferred_observation() {
    for case in [
        "typed-detach-example",
        "typed-detach-metadata",
        "typed-detach-dispose",
        "typed-detach-drop",
    ] {
        check_child(case);
    }
}

#[test]
fn typed_detach_deferred_failure_and_uncertainty() {
    for case in [
        "retained-typed-detach-refusal",
        "retained-typed-detach-throw",
        "retained-typed-detach-uncertain",
    ] {
        check_child(case);
    }
}
