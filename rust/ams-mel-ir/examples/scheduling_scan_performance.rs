//! Receives synthetic ScanPerformanceReport metadata using only safe public Rust.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, ScanPerformanceReport, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock, "sched-performance-sync", "")?;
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

    // Explicit registration while Attached. This fixture queues 14 reports
    // synchronously; no Enable or task submission is needed.
    let mut stream = channel.open_scan_performance(14)?;
    let ScanPerformanceReport {
        commanded,
        achieved,
    } = stream.receive(0)?;
    println!("ScanPerformanceReport counters: {:?}", stream.counters()?);
    stream.close()?;
    channel.close()?;
    session.close()?;

    println!(
        "Retained commanded scan {} and achieved scan {}",
        commanded.scan_id, achieved.scan_id
    );
    Ok(())
}
