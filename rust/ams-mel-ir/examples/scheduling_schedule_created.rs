//! Receives synthetic SchedCreatedRep metadata using only public safe Rust.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock_provider = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock_provider, "sched-created-sync", "")?;
    let advertised = session
        .capabilities()?
        .into_iter()
        .find(|capability| capability.channel_types.contains(&ChannelType::Scheduling))
        .ok_or("mock does not advertise Scheduling")?;
    let mut channel = session.open_scheduling_channel(&SchedulingConfig::new(
        advertised.channel_id,
        advertised.platform_id,
        advertised.sensor_location,
    ))?;

    // The attached fixture delivers three reports synchronously at registration.
    let mut stream = channel.open_schedule_created(3)?;
    let _empty = stream.receive(0)?;
    let _single = stream.receive(0)?;
    let report = stream.receive(0)?;
    println!("SchedCreatedRep counters: {:?}", stream.counters()?);
    stream.close()?;
    channel.close()?;
    session.close()?;

    println!(
        "Retained command {}: provider count {}, copied vector length {}",
        report.command_id,
        report.activity_count,
        report.activities.len(),
    );
    println!("A report is not proof of schedule execution.");
    Ok(())
}
