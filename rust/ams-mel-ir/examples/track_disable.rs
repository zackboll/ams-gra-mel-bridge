//! Mock-only standalone Disable through the weak view of a Track attachment.
#![forbid(unsafe_code)]

use ams_mel_ir::{shutdown, ChannelType, ComponentLocation, Session, TrackConfig, UciId};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider))
}

pub(crate) fn run(provider: &Path) -> Result<(), Box<dyn Error>> {
    let session = Session::open(provider, "track-disable038-cycles", "")?;
    let config = TrackConfig::new(
        UciId::new([1; 16], "mock Track channel")?,
        UciId::new([2; 16], "mock platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock system")?,
    );
    let mut channel = session.open_track_channel(&config)?;
    let mut view = channel.channel_view()?;
    let attached = channel.capabilities()?;
    assert_eq!(attached.channel_types, [ChannelType::IrstTrack]);
    for _ in 0..2 {
        channel.enable()?;
        assert_eq!(view.capabilities()?, attached);
        view.disable()?;
        assert_eq!(view.capabilities()?, attached);
    }
    view.close()?;
    channel.close()?;
    session.close()?;
    shutdown(5_000)?;
    println!(
        "{}: two Enable/Disable cycles",
        attached.channel_id.descriptive_label()
    );
    Ok(())
}
