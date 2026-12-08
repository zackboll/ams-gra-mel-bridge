//! Submits a synthetic prioritized track list to the repository's compiled IR
//! mock only, using public safe Rust APIs.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    ChannelType, ErrorKind, RangeAzimuthElevation, SchedulingConfig,
    SchedulingPrioritizedTrackListCommand, SchedulingTrackData, Session, TaskKind, TrackListResult,
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock_provider = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock_provider, "sched-prioritized-accepted", "")?;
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
    // Opening only attaches; submission requires an explicit Enable.
    channel.enable()?;

    let track = SchedulingTrackData {
        timestamp_ns: 1_000,
        track_id: 17,
        irst_priority: 1,
        irst_precedence: 2,
        is_skippable: true,
        irst_track_id: -17,
        position: RangeAzimuthElevation {
            range_m: 12_000.0,
            azimuth_rad: 0.25,
            elevation_rad: -0.05,
            range_rate_mps: -30.0,
        },
        task: TaskKind::IrstStt,
        command_id: 93,
        ..SchedulingTrackData::default()
    };
    // `track_count` is an independent published value, deliberately different
    // from the number of stored entries; Rust passes both unchanged.
    let command = SchedulingPrioritizedTrackListCommand {
        schedule_time_ns: 0,
        time_to_live_ns: 2_000_000_000,
        command_id: 93,
        track_count: 3,
        tracks: vec![
            track,
            SchedulingTrackData {
                track_id: 18,
                ..track
            },
        ],
    };
    println!(
        "Submitting track_count={} with {} stored entries",
        command.track_count,
        command.tracks.len()
    );
    let mut request = channel.send_prioritized_tracks(&command)?;
    drop(command); // The request borrows neither the command nor its vector.
    channel.close()?;
    session.close()?;

    match request.wait(5_000) {
        Ok(TrackListResult::Completed { response }) => {
            println!("Mock provider receipt: {response:?}");
            println!("A receipt does not establish physical tracking or schedule execution.");
        }
        Ok(TrackListResult::Rejected { code, description }) => {
            println!(
                "MEL error {code:?}: {}",
                String::from_utf8_lossy(&description)
            );
        }
        Err(error) if error.kind() == &ErrorKind::Timeout => {
            println!("Still pending; closing the observer does not cancel the command");
        }
        Err(error) => return Err(error.into()),
    }
    request.close()?;
    Ok(())
}
