//! Inspect typed Track Close and deferred cleanup using the existing mock fixture.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, CloseDisposition, ComponentLocation, DetachAttempt, DetachCleanup, DetachObservation,
    DetachResult, Session, TrackConfig, UciId,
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
    let session = Session::open(provider, "track-detach056f-example", "")?;
    let config = TrackConfig::new(
        UciId::new([1; 16], "mock Track")?,
        UciId::new([2; 16], "mock platform")?,
        ComponentLocation::new(0.0, 0.0, 0.0, "station", "mock")?,
    );
    let mut trigger = session.open_track_channel(&config)?;
    let mut track = session.open_track_channel(&config)?;
    let mut view = track.channel_view()?;
    let mut request = view.send_keepalive()?;
    let (first, mut observation): (DetachResult, DetachObservation) = track.close_with_result()?;
    assert_eq!(first.disposition, CloseDisposition::Consumed);
    assert_eq!(first.attempt, DetachAttempt::Pending);
    assert_eq!(observation.poll()?, first);
    drop(track);

    trigger.enable()?; // Only this mock scenario releases the held KeepAlive on Enable.
    let terminal = observation.wait(5_000)?;
    assert_eq!(terminal.attempt, DetachAttempt::Returned(0));
    assert_eq!(terminal.cleanup, DetachCleanup::Succeeded);
    request.wait(5_000)?;
    request.close()?;
    trigger.close()?;
    view.close()?;
    session.close()?;
    shutdown(5_000)?;

    assert_eq!(observation.poll()?, terminal);
    observation.close()?;
    assert_eq!(observation.poll()?.attempt, DetachAttempt::Unavailable);
    Ok(())
}
