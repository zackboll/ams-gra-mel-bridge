//! Observe deferred C2 and Health Close using the existing synthetic mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, CloseDisposition, ComponentLocation, ControlConfig, DetachAttempt, DetachCleanup,
    DetachObservation, DetachResult, HealthConfig, Session, UciId,
};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider), false)?;
    run(Path::new(&provider), true)
}

pub(crate) fn run(provider: &Path, health: bool) -> Result<(), Box<dyn Error>> {
    let id = UciId::new([1; 16], "mock channel")?;
    let platform = UciId::new([2; 16], "mock platform")?;
    let location = ComponentLocation::new(0.0, 0.0, 0.0, "station", "mock")?;
    let (result, observer) = if health {
        let session = Session::open(provider, "health-detach056c-example", "")?;
        let config = HealthConfig::new(id, platform, location);
        let mut trigger = session.open_health_channel(&config)?;
        let mut channel = session.open_health_channel(&config)?;
        let mut request = channel.channel_view()?.send_keepalive()?;
        let (first, observer) = channel.close_with_result()?;
        pending(first, &observer)?;
        trigger.enable()?; // This mock releases the held KeepAlive on Enable.
        request.wait(5_000)?;
        trigger.close()?;
        session.close()?;
        (observer.wait(5_000)?, observer)
    } else {
        let session = Session::open(provider, "c2-detach056b-example", "")?;
        let config = ControlConfig::new(id, platform, location);
        let mut trigger = session.open_control_channel(&config)?;
        let mut channel = session.open_control_channel(&config)?;
        let mut request = channel.channel_view()?.send_keepalive()?;
        let (first, observer) = channel.close_with_result()?;
        pending(first, &observer)?;
        trigger.enable()?; // This mock releases the held KeepAlive on Enable.
        request.wait(5_000)?;
        trigger.close()?;
        session.close()?;
        (observer.wait(5_000)?, observer)
    };
    assert_eq!(result.attempt, DetachAttempt::Returned(0));
    assert_eq!(result.cleanup, DetachCleanup::Succeeded);
    shutdown(5_000)?;
    assert_eq!(observer.poll()?, result);
    Ok(())
}

fn pending(first: DetachResult, observation: &DetachObservation) -> Result<(), Box<dyn Error>> {
    assert_eq!(first.disposition, CloseDisposition::Consumed);
    assert_eq!(first.attempt, DetachAttempt::Pending);
    assert_eq!(observation.poll()?, first);
    Ok(())
}
