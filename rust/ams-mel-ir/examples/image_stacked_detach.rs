//! Typed Close on the existing synthetic Image and listener-free Stacked profiles.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, CloseDisposition, ComponentLocation, DetachAttempt, DetachCleanup,
    ImageControlConfig, Session, StackedConfig, UciId,
};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args_os().skip(1);
    let provider = args.next().ok_or("expected mock provider path")?;
    let stacked = match args.next().as_deref().and_then(std::ffi::OsStr::to_str) {
        Some("image") => false,
        Some("stacked") => true,
        _ => return Err("expected image or stacked (one profile per process)".into()),
    };
    run(Path::new(&provider), stacked)
}

pub(crate) fn run(provider: &Path, stacked: bool) -> Result<(), Box<dyn Error>> {
    let id = UciId::new([1; 16], "channel")?;
    let platform = UciId::new([2; 16], "platform")?;
    let sensor = ComponentLocation::new(0.0, 0.0, 0.0, "sensor", "mock")?;
    if stacked {
        let session = Session::open(provider, "stacked-detach056-example", "")?;
        let config = StackedConfig::new(id, platform, sensor);
        let mut trigger = session.open_stacked_channel(&config)?;
        let mut channel = session.open_stacked_channel(&config)?;
        let mut request = channel.channel_view()?.send_keepalive()?;
        let (initial, observation) = channel.close_with_result()?;
        assert_eq!(initial.disposition, CloseDisposition::Consumed);
        assert_eq!(initial.attempt, DetachAttempt::Pending);
        trigger.enable()?; // The compiled fixture releases the held KeepAlive.
        request.wait(5_000)?;
        trigger.close()?;
        session.close()?;
        shutdown(5_000)?;
        let result = observation.poll()?;
        assert_eq!(result.attempt, DetachAttempt::Returned(0));
        assert_eq!(result.cleanup, DetachCleanup::Succeeded);
    } else {
        let session = Session::open(provider, "image-control-zero", "")?;
        let mut image =
            session.open_image_control(&ImageControlConfig::new(id, platform, sensor))?;
        image.stop()?;
        let (result, observation) = image.close_with_result()?;
        assert_eq!(result.disposition, CloseDisposition::Consumed);
        assert_eq!(result.attempt, DetachAttempt::NotAttempted); // No replay of Stop's Return.
        assert_eq!(result.cleanup, DetachCleanup::Succeeded);
        assert!(!observation.is_open());
        session.close()?;
        shutdown(5_000)?;
    }
    Ok(())
}
