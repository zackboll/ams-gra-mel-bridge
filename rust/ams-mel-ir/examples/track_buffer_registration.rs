//! Register an application-owned host Buffer on Track with the compiled mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{shutdown, BufferFlag, ComponentLocation, Session, TrackConfig, UciId};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider))
}

pub(crate) fn run(provider: &Path) -> Result<(), Box<dyn Error>> {
    let session = Session::open(provider, "registration020-normal", "")?;
    let config = TrackConfig::new(
        UciId::new([1; 16], "mock Track channel")?,
        UciId::new([2; 16], "mock platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock system")?,
    );
    let mut track = session.open_track_channel(&config)?;
    let mut buffer = session.open_host_buffer(16, -20)?;
    let bytes = *b"Track buffer v1!";
    buffer.write_storage(0, &bytes)?;
    buffer.set_flags(&[BufferFlag::Host])?;

    let mut view = track.channel_view()?;
    view.register_buffer(&mut buffer)?;
    track.enable()?;
    view.disable()?;
    view.unregister_buffer(&mut buffer)?;
    // This mock releases its provider reference during successful unregister.
    assert_eq!(buffer.read_storage(0, bytes.len())?, bytes);
    assert_eq!(buffer.flags()?, [BufferFlag::Host]);

    buffer.close()?;
    view.close()?;
    track.close()?;
    session.close()?;
    shutdown(5_000)?;
    println!("Track Buffer unregistered; application bytes verified");
    Ok(())
}
