//! Receives inherited communications metadata using safe public Rust and a mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, CommsTestReport, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock, "common-meta-sync", "")?;
    let capability = session
        .capabilities()?
        .into_iter()
        .find(|capability| capability.channel_types.contains(&ChannelType::Scheduling))
        .ok_or("mock does not advertise Scheduling")?;
    let mut scheduling = session.open_scheduling_channel(&SchedulingConfig::new(
        capability.channel_id,
        capability.platform_id,
        capability.sensor_location,
    ))?;
    let mut view = scheduling.channel_view()?;
    let mut stream = view.open_comms_metadata(16)?;
    view.close()?; // The receiver is independent of the weak view.
    let report: CommsTestReport = stream.receive(1_000)?;
    let counters = stream.counters()?;

    stream.close()?;
    scheduling.close()?;
    session.close()?;
    println!(
        "Owned report after Close: command={:#010x}, request={:#010x}; callbacks={}",
        report.command_id, report.request_id, counters.events_received
    );
    Ok(())
}
