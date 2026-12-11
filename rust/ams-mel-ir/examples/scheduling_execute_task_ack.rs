//! Receives synthetic ExecuteTaskAck metadata from the repository's compiled IR
//! mock only, using public safe Rust APIs. No command is submitted: the mock's
//! `sched-ack-sync` fixture delivers four acknowledgements synchronously while
//! the callback is being registered.
#![forbid(unsafe_code)]

use ams_mel_ir::{ChannelType, ErrorKind, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock_provider = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock_provider, "sched-ack-sync", "")?;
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

    // Explicit, one-shot registration on the Attached channel. It neither
    // enables the channel nor submits a command.
    let mut acks = channel.open_execute_task_ack(8)?;
    loop {
        // Bounded wait; a timeout neither cancels nor closes anything.
        match acks.receive(100) {
            Ok(ack) => println!(
                "ExecuteTaskAck command_id={:#010x} request_id={:#010x}",
                ack.command_id, ack.request_id
            ),
            Err(error) if error.kind() == &ErrorKind::Timeout => break,
            Err(error) => return Err(error.into()),
        }
    }
    let counters = acks.counters()?;
    println!(
        "callbacks={} dropped={} malformed={}",
        counters.events_received,
        counters.events_dropped_queue_full,
        counters.malformed_or_unsupported
    );
    println!("An acknowledgement does not establish task completion or physical behavior.");

    // Orderly shutdown: end consumption, then close the channel and Session.
    acks.close()?;
    channel.close()?;
    session.close()?;
    Ok(())
}
