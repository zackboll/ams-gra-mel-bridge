//! Receive synthetic Track metadata from the compiled mock without unsafe code.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ComponentLocation, IrstTrackReport, Session, TrackConfig, TrackMetadataEvent, UciId,
};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider))
}

pub(crate) fn run(provider: &Path) -> Result<(), Box<dyn Error>> {
    // The fixture emits report, candidate, request, and PreProc during Open.
    let session = Session::open(provider, "track-preproc-mixed", "")?;
    let config = TrackConfig::new(
        UciId::new([1; 16], "mock Track channel")?,
        UciId::new([2; 16], "mock platform")?,
        ComponentLocation::new(0.0, 0.0, 0.0, "mock sensor", "mock system")?,
    );
    let mut track = session.open_track_channel(&config)?;
    let mut metadata = track.open_metadata(4)?;

    // Pending snapshots drain after Track closes. The receiver isn't a parent owner.
    track.close()?;
    let events = [
        metadata.receive(0)?,
        metadata.receive(0)?,
        metadata.receive(0)?,
        metadata.receive(0)?,
    ];
    metadata.close()?;
    session.close()?;
    shutdown(5_000)?;

    for event in events {
        match event {
            TrackMetadataEvent::IrstTrackReport(report) => print_report(report),
            TrackMetadataEvent::CandidateObjectMessage(message) => println!(
                "frame={} candidates={} hot_regions={}",
                message.header.stack_frame_index,
                message.candidate_objects.len(),
                message.header.hot_regions.len(),
            ),
            TrackMetadataEvent::CandidateObjectPreProcMessage(message) => {
                println!(
                    "frame={} reported_count={} preprocs={} hot_regions={}",
                    message.header.stack_frame_index,
                    message.header.number_of_cos,
                    message.candidate_object_preprocs.len(),
                    message.header.hot_regions.len(),
                );
                if let Some(entry) = message.candidate_object_preprocs.first() {
                    println!(
                        "synthetic patch={:?} edge={}",
                        entry.candidate_object_with_background, entry.edge,
                    );
                }
            }
            TrackMetadataEvent::RequestSystemTrackData(request) => println!(
                "command={} request={} track={} system_time_ns={}",
                request.command_id, request.request_id, request.track_id, request.system_time_ns
            ),
            TrackMetadataEvent::Unsupported(kind) => println!("payload not exposed: {kind:?}"),
            other => println!("another Track metadata event: {other:?}"),
        }
    }
    Ok(())
}

// This value owns its data; printing it needs no live event or provider.
fn print_report(report: IrstTrackReport) {
    println!(
        "activity={} system_time_ns={} measured_ned={:?} filtered_ned={:?} state={:?} mode={:?}",
        report.activity_id,
        report.system_time_ns,
        report.measured_ned,
        report.filtered_ned,
        report.state,
        report.mode,
    );
}
