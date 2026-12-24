//! Observe deferred Instrumentation and Scheduling Close with the synthetic mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, CloseDisposition, ComponentLocation, DetachAttempt, DetachCleanup,
    InstrumentationConfig, SchedulingConfig, Session, UciId,
};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args_os().skip(1);
    let provider = args.next().ok_or("expected mock provider path")?;
    // `shutdown` permanently closes provider admission in this process.
    let scheduling = match args.next().as_deref().and_then(std::ffi::OsStr::to_str) {
        Some("instrumentation") => false,
        Some("scheduling") => true,
        _ => return Err("expected instrumentation or scheduling (one profile per process)".into()),
    };
    run(Path::new(&provider), scheduling)
}

pub(crate) fn run(provider: &Path, scheduling: bool) -> Result<(), Box<dyn Error>> {
    let id = UciId::new([1; 16], "mock channel")?;
    let platform = UciId::new([2; 16], "mock platform")?;
    let location = ComponentLocation::new(0.0, 0.0, 0.0, "station", "mock")?;
    let (first, observation) = if scheduling {
        let session = Session::open(provider, "sched-detach056e-example", "")?;
        let config = SchedulingConfig::new(id, platform, location);
        let mut trigger = session.open_scheduling_channel(&config)?;
        let mut channel = session.open_scheduling_channel(&config)?;
        let mut request = channel.channel_view()?.send_keepalive()?;
        let (first, observation) = channel.close_with_result()?;
        trigger.enable()?; // The synthetic profile releases the held request.
        request.wait(5_000)?;
        trigger.close()?;
        session.close()?;
        (first, observation)
    } else {
        let session = Session::open(provider, "instr-detach056d-example", "")?;
        let config = InstrumentationConfig::new(id, platform, location);
        let mut trigger = session.open_instrumentation_channel(&config)?;
        let mut channel = session.open_instrumentation_channel(&config)?;
        let mut request = channel.channel_view()?.send_keepalive()?;
        let (first, observation) = channel.close_with_result()?;
        trigger.enable()?;
        request.wait(5_000)?;
        trigger.close()?;
        session.close()?;
        (first, observation)
    };
    assert_eq!(first.disposition, CloseDisposition::Consumed);
    assert_eq!(first.attempt, DetachAttempt::Pending);
    let terminal = observation.wait(5_000)?;
    assert_eq!(terminal.attempt, DetachAttempt::Returned(0));
    assert_eq!(terminal.cleanup, DetachCleanup::Succeeded);
    shutdown(5_000)?;
    assert_eq!(observation.poll()?, terminal);
    Ok(())
}
