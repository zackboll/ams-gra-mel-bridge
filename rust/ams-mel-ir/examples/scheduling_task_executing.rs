//! Receives synthetic Scheduling metadata using public safe Rust only.
//! `sched-both-sync` delivers both families during their separate registrations.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, ErrorKind, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock_provider = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock_provider, "sched-both-sync", "")?;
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

    // Neither registration enables the channel or submits a command.
    let mut reports = channel.open_task_executing(8)?;
    let mut acks = channel.open_execute_task_ack(4)?;
    loop {
        // The mock delivers synchronously, so polling suffices here.
        match reports.receive(0) {
            Ok(r) => println!(
                "Command {}: {:?} (activity {}, request {}, track {}, estimated {} ns); previous {:?} (activity {}, request {}): {:?}",
                r.command_id, r.task, r.activity_id, r.request_id, r.track_id,
                r.estimated_duration_ns, r.previous_task, r.previous_activity_id,
                r.previous_request_id, r.previous_task_status,
            ),
            Err(error) if error.kind() == &ErrorKind::Timeout => break,
            Err(error) => return Err(error.into()),
        }
    }
    println!("TaskExecutingRep counters: {:?}", reports.counters()?);
    reports.close()?;

    let ack = acks.receive(0)?;
    println!("Independent ExecuteTaskAck: {ack:?}");
    println!("ExecuteTaskAck counters: {:?}", acks.counters()?);
    println!("These payloads are not independent proof of execution or completion.");
    acks.close()?;
    channel.close()?;
    session.close()?;
    Ok(())
}
