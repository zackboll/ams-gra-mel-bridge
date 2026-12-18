//! Receive an owned common communications-test report on Track with the compiled mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{shutdown, ComponentLocation, Session, TrackConfig, UciId};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider))
}

pub(crate) fn run(provider: &Path) -> Result<(), Box<dyn Error>> {
    // This mock fixture publishes synchronously during registration. A real
    // provider need not emit a report at registration or within this timeout.
    let session = Session::open(provider, "common-meta-sync", "")?;
    let config = TrackConfig::new(
        UciId::new([1; 16], "mock Track channel")?,
        UciId::new([2; 16], "mock platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock system")?,
    );
    let mut track = session.open_track_channel(&config)?;
    let mut view = track.channel_view()?;
    let mut stream = view.open_comms_metadata(4)?;
    let report = stream.receive(1_000)?;
    let counters = stream.counters()?;

    stream.close()?;
    view.close()?;
    track.close()?;
    session.close()?;
    shutdown(5_000)?;

    println!(
        "command={:#010x} request={:#010x}; observed={} dropped={} malformed={}",
        report.command_id,
        report.request_id,
        counters.events_received,
        counters.events_dropped_queue_full,
        counters.malformed_or_unsupported,
    );
    Ok(())
}
