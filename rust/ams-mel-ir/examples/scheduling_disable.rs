//! Cycles an attached Scheduling channel using only safe public Rust and a mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock, "sched-disable031-success", "")?;
    let advertised = session
        .capabilities()?
        .into_iter()
        .find(|capability| capability.channel_types.contains(&ChannelType::Scheduling))
        .ok_or("mock does not advertise Scheduling")?;
    let mut scheduling = session.open_scheduling_channel(&SchedulingConfig::new(
        advertised.channel_id,
        advertised.platform_id,
        advertised.sensor_location,
    ))?;
    let mut view = scheduling.channel_view()?;

    scheduling.enable()?;
    view.disable()?; // Still attached; no detach or callback quiescence is implied.
    scheduling.enable()?; // A new cycle on the same attachment.
    view.close()?; // Releases only this weak view.
    scheduling.close()?; // Terminal: disables the second cycle and detaches.
    session.close()?;
    println!("Disabled, re-enabled, and closed the same Scheduling attachment");
    Ok(())
}
