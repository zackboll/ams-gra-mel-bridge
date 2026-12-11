//! Receives synthetic UpdateTrackListResponse metadata using only public safe Rust.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock_provider = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock_provider, "sched-update-sync", "")?;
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

    // Explicit opt-in while Attached. The fixture delivers four reports
    // synchronously during registration, one for each receipt value.
    let mut stream = channel.open_update_track_list(4)?;
    let reports = (0..4)
        .map(|_| stream.receive(0))
        .collect::<Result<Vec<_>, _>>()?;
    println!("UpdateTrackListResponse counters: {:?}", stream.counters()?);
    stream.close()?;
    channel.close()?;
    session.close()?;

    // The owned reports remain valid after every native owner has closed.
    for report in &reports {
        println!(
            "Retained command {}: receipt {:?}",
            report.command_id, report.response
        );
    }
    println!("A receipt is not proof of task execution or sensor behavior.");
    Ok(())
}
