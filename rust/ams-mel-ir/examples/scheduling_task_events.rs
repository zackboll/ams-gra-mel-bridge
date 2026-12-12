//! Receives synthetic TaskEvents metadata using only public safe Rust.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock_provider = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock_provider, "sched-events-sync", "")?;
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

    // Explicit opt-in while Attached; TaskEvents is an optional callback, so
    // a provider NotSupported would be reported in the open error. This
    // fixture synchronously delivers one valid event per EventType, then two
    // unknown EventType values and a null payload, which native code counts
    // as malformed and never queues.
    let mut stream = channel.open_task_events(8)?;
    let events = (0..8)
        .map(|_| stream.receive(0))
        .collect::<Result<Vec<_>, _>>()?;
    println!("TaskEvents counters: {:?}", stream.counters()?);
    stream.close()?;
    channel.close()?;
    session.close()?;

    // The owned events remain valid after every native owner has closed.
    for event in &events {
        println!(
            "Retained {:?}: scan bar {}, stop {}, system time {} ns, track {}",
            event.event_type,
            event.scan_bar,
            event.stop_number,
            event.system_time_ns,
            event.track_id
        );
    }
    println!("An event is not proof of task success, motion or time synchronization.");
    Ok(())
}
