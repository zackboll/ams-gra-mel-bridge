//! Public Track-specific metadata contracts against the compiled mock.
use super::{
    check_child, config, count, error, open, provider, wait_for_owner_release, Pin, COMMS, IDS,
    KEEPALIVE,
};
use ams_mel::*;
use std::time::{Duration, Instant};

#[path = "../../../ams-mel-ir/examples/track_metadata.rs"]
mod example;

pub(super) const REGISTRATIONS: [&str; 4] = [
    "track_report_registered",
    "track_candidate_object_registered",
    "track_request_system_track_data_registered",
    "track_candidate_object_preproc_registered",
];

const RICH: RequestSystemTrackData = RequestSystemTrackData {
    system_time_ns: -8_765_432_109_876,
    command_id: 0xc123_4567,
    request_id: 0xd234_5678,
    track_id: 0xe345_6789,
};
const REPORT: TrackMetadataEvent =
    TrackMetadataEvent::Unsupported(UnsupportedTrackMetadataKind::IrstTrackReport);

fn fixture(scenario: &str) -> (Session, TrackChannel) {
    let session = Session::open(provider(), scenario, "").unwrap();
    let track = open(&session, &config());
    assert_registrations([0; 4]);
    (session, track)
}

fn assert_registrations(expected: [usize; 4]) {
    assert_eq!(REGISTRATIONS.map(count), expected);
}

fn counters(stream: &TrackMetadataStream, received: u64, dropped: u64, malformed: u64) {
    let expected: ams_mel_ir::TrackMetadataCounters = TrackMetadataCounters {
        events_received: received,
        events_dropped_queue_full: dropped,
        malformed_or_unsupported: malformed,
    };
    assert_eq!(stream.counters().unwrap(), expected);
}

fn expect_status(result: Result<TrackMetadataEvent, Error>, kind: ErrorKind) {
    let actual = result.unwrap_err();
    assert_eq!(actual.kind(), &kind, "{actual:?}");
    assert_eq!(actual.diagnostic(), None);
}

fn expect_duplicate(track: &mut TrackChannel) {
    let duplicate = track.open_metadata(2).unwrap_err();
    assert_eq!(duplicate.kind(), &ErrorKind::InvalidArgument);
    assert_eq!(duplicate.diagnostic(), None);
}

fn retired() {
    shutdown(5_000).unwrap();
    assert_eq!(count("channel_detached"), 1);
    assert_eq!(count("track_channel_destroyed"), 1);
    assert_eq!(count("library_unloaded"), 1);
}

fn fifo() {
    let (session, mut track) = fixture("track-request-overflow");
    assert_eq!(
        track.open_metadata(0).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    assert_registrations([0; 4]);
    track.enable().unwrap();
    let mut stream: ams_mel_ir::TrackMetadataStream = track.open_metadata(2).unwrap();
    expect_duplicate(&mut track);
    counters(&stream, 6, 4, 0);
    for request_id in [0, 1] {
        assert_eq!(
            stream.receive(0).unwrap(),
            TrackMetadataEvent::RequestSystemTrackData(RequestSystemTrackData {
                request_id,
                ..RICH
            })
        );
    }
    expect_status(stream.receive(0), ErrorKind::Timeout);
    let start = Instant::now();
    expect_status(stream.receive(25), ErrorKind::Timeout);
    assert!(start.elapsed() >= Duration::from_millis(25));
    counters(&stream, 6, 4, 0);
    stream.close().unwrap();
    assert!(!stream.is_open());
    error(
        stream.receive(0).unwrap_err(),
        ErrorKind::ProviderFailed,
        "Track metadata stream is closed",
    );
    error(
        stream.counters().unwrap_err(),
        ErrorKind::ProviderFailed,
        "Track metadata stream is closed",
    );
    stream.close().unwrap();
    expect_duplicate(&mut track);
    assert_registrations([1, 0, 1, 1]);
    track.close().unwrap();
    error(
        track.open_metadata(1).unwrap_err(),
        ErrorKind::ProviderFailed,
        "IR Track channel is closed",
    );
    session.close().unwrap();
    retired();
}

fn zero_and_null(case: &str) {
    let zero = case == "track-metadata-zero";
    let (session, mut track) = fixture(if zero {
        "track-request-zero"
    } else {
        "track-request-null"
    });
    let mut stream = track.open_metadata(1).unwrap();
    if zero {
        assert_eq!(
            stream.receive(0).unwrap(),
            TrackMetadataEvent::RequestSystemTrackData(RequestSystemTrackData {
                system_time_ns: 0,
                command_id: 0,
                request_id: 0,
                track_id: 0
            })
        );
    }
    counters(&stream, 1, 0, u64::from(!zero));
    expect_status(stream.receive(0), ErrorKind::Timeout);
    // Drop (not Close) consumes only the receiver; the native one-shot remains.
    drop(stream);
    expect_duplicate(&mut track);
    assert_registrations([1, 0, 1, 1]);
    drop(track);
    session.close().unwrap();
    retired();
}

fn registration(case: &str) {
    let scenario = match case {
        "track-metadata-refused" => "track-request-register-not-supported",
        "track-metadata-conflict" => "track-request-register-fail",
        "track-metadata-throw" => "track-request-register-throw",
        "track-metadata-report-fail" => "track-report-register-fail",
        "track-metadata-late-fail" => "track-preproc-register-fail",
        _ => unreachable!(),
    };
    let (session, mut track) = fixture(scenario);
    let expected = match case {
        "track-metadata-refused" => {
            let mut stream = track.open_metadata(2).unwrap();
            assert_eq!(stream.receive(0).unwrap(), REPORT);
            expect_status(stream.receive(0), ErrorKind::Timeout);
            counters(&stream, 1, 0, 0);
            stream.close().unwrap();
            [1, 0, 1, 1]
        }
        "track-metadata-conflict" => {
            error(
                track.open_metadata(2).unwrap_err(),
                ErrorKind::ProviderFailed,
                "RequestSystemTrackData callback registration failed",
            );
            [1, 0, 1, 0]
        }
        "track-metadata-throw" => {
            error(
                track.open_metadata(2).unwrap_err(),
                ErrorKind::ProviderException,
                "provider exception during Track metadata registration",
            );
            [1, 0, 1, 0]
        }
        "track-metadata-report-fail" => {
            error(
                track.open_metadata(2).unwrap_err(),
                ErrorKind::ProviderFailed,
                "IRSTTrackReport callback registration failed",
            );
            [1, 0, 0, 0]
        }
        "track-metadata-late-fail" => {
            error(
                track.open_metadata(2).unwrap_err(),
                ErrorKind::ProviderFailed,
                "CandidateObjectPreProcMessage callback registration failed",
            );
            [1, 0, 1, 1]
        }
        _ => unreachable!(),
    };
    expect_duplicate(&mut track);
    assert_registrations(expected);
    track.close().unwrap();
    session.close().unwrap();
    retired();
}

fn mixed_after_parents() {
    let (session, mut track) = fixture("track-preproc-mixed");
    let mut stream = track.open_metadata(4).unwrap();
    assert_registrations([1; 4]);
    session.close().unwrap();
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(stream.receive(0).unwrap(), REPORT);
    track.close().unwrap();
    retired(); // neither live receiver nor its queued values keep the provider loaded
    assert!(stream.is_open());
    assert_eq!(
        stream.receive(0).unwrap(),
        TrackMetadataEvent::Unsupported(UnsupportedTrackMetadataKind::CandidateObjectMessage)
    );
    let snapshot: ams_mel_ir::TrackMetadataEvent = stream.receive(0).unwrap();
    assert_eq!(
        stream.receive(0).unwrap(),
        TrackMetadataEvent::Unsupported(
            UnsupportedTrackMetadataKind::CandidateObjectPreProcMessage
        )
    );
    expect_status(stream.receive(0), ErrorKind::StreamStopped);
    counters(&stream, 4, 0, 0);
    stream.close().unwrap();
    assert_eq!(snapshot, TrackMetadataEvent::RequestSystemTrackData(RICH));
}

fn independence() {
    let (session, mut track) = fixture("registration020-track-metadata");
    let mut view = track.channel_view().unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    let mut metadata = track.open_metadata(8).unwrap();
    let mut comms = view.open_comms_metadata(8).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    error(
        track.close().unwrap_err(),
        ErrorKind::ProviderFailed,
        "Track Buffer registrations outstanding",
    );
    counters(&metadata, 8, 0, 0);
    assert_eq!(metadata.receive(0).unwrap(), REPORT);
    assert_eq!(
        comms.receive(0).unwrap(),
        CommsTestReport {
            command_id: u32::MAX - 21,
            request_id: 0x8000_0000 + 21,
        }
    );
    assert_eq!(comms.counters().unwrap().events_received, 1);
    metadata.close().unwrap();
    assert!(track.is_open());
    assert!(comms.is_open());
    view.unregister_buffer(&mut buffer).unwrap();
    assert_eq!(
        comms.receive(0).unwrap(),
        CommsTestReport {
            command_id: u32::MAX - 22,
            request_id: 0x8000_0000 + 22,
        }
    );
    buffer.close().unwrap();
    comms.close().unwrap();
    view.close().unwrap();
    track.close().unwrap();
    session.close().unwrap();
    assert_registrations([1; 4]);
    assert_eq!(count("common_comms_registration"), 1);
    retired();
}

fn outstanding_requests() {
    let (session, mut track) = fixture("comms-high-held");
    let mut metadata = track.open_metadata(4).unwrap();
    let mut view = track.channel_view().unwrap();
    let mut keepalive = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    track.close().unwrap();
    session.close().unwrap();
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(metadata.receive(0).unwrap(), REPORT);
    expect_status(metadata.receive(0), ErrorKind::StreamStopped);
    drop(metadata);
    view.close().unwrap();
    assert_eq!(shutdown(0).unwrap_err().kind(), &ErrorKind::Timeout);
    let pin = Pin::loaded();
    pin.release(1);
    assert_eq!(keepalive.wait(5_000).unwrap(), KEEPALIVE);
    keepalive.close().unwrap();
    wait_for_owner_release(1);
    assert_eq!(count("channel_detached"), 0);
    pin.release(2);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    comms.close().unwrap();
    wait_for_owner_release(2);
    drop(pin);
    assert_registrations([1, 0, 1, 1]);
    retired();
}

pub(super) fn run(case: &str) {
    match case {
        "track-metadata-fifo" => fifo(),
        "track-metadata-zero" | "track-metadata-null" => zero_and_null(case),
        "track-metadata-mixed" => mixed_after_parents(),
        "track-metadata-independent" => independence(),
        "track-metadata-requests" => outstanding_requests(),
        "track-metadata-example" => {
            example::run(&provider()).unwrap();
            assert_registrations([1, 0, 1, 1]);
            assert_eq!(count("library_unloaded"), 1);
        }
        _ => registration(case),
    }
}

#[test]
fn track_metadata_fifo_and_timeouts() {
    for case in [
        "track-metadata-fifo",
        "track-metadata-zero",
        "track-metadata-null",
    ] {
        check_child(case);
    }
}

#[test]
fn track_metadata_registration_results() {
    for case in [
        "track-metadata-refused",
        "track-metadata-conflict",
        "track-metadata-throw",
        "track-metadata-report-fail",
        "track-metadata-late-fail",
    ] {
        check_child(case);
    }
}

#[test]
fn track_metadata_mixed_after_parents() {
    check_child("track-metadata-mixed");
    check_child("track-metadata-example");
}

#[test]
fn track_metadata_independent_obligations() {
    check_child("track-metadata-independent");
    check_child("track-metadata-requests");
}
