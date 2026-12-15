//! Mock-only Track attachment and independent inherited request observers.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ChannelType, CommandReturn, CommsTestReport, CommsTestRequest, CommsTestResult,
    ComponentLocation, ReturnResult, Session, TrackConfig, UciId,
};
use std::{error::Error, path::Path};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider))
}

pub(crate) fn run(provider: &Path) -> Result<(), Box<dyn Error>> {
    // The compiled mock checks all three outbound IDs and returns ready futures.
    let session = Session::open(provider, "track-ada-common", "")?;
    let config = TrackConfig::new(
        UciId::new([1; 16], "mock channel")?,
        UciId::new([2; 16], "mock platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock system")?,
    );
    let mut channel = session.open_track_channel(&config)?;
    let mut view = channel.channel_view()?;
    let attached = channel.capabilities()?;
    let weak = view.capabilities()?;
    channel.enable()?;

    let mut keepalive = view.send_keepalive()?;
    let mut comms = view.submit_comms_test(CommsTestRequest {
        command_id: 0x8000_0001,
        channel_id: 0xf000_0002,
        request_id: 0xe000_0003,
    })?;
    assert_eq!(
        keepalive.wait(5_000)?,
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    assert_eq!(
        comms.wait(5_000)?,
        CommsTestResult::Completed {
            report: CommsTestReport {
                command_id: 0x8000_0001,
                request_id: 0xe000_0003
            },
        }
    );
    keepalive.close()?;
    comms.close()?;
    view.close()?;
    channel.close()?;
    session.close()?;
    shutdown(10_000)?;

    assert_eq!(attached, weak);
    assert_eq!(attached.channel_types, [ChannelType::IrstTrack]);
    println!(
        "{}: {} band entries",
        attached.channel_id.descriptive_label(),
        weak.image_bands.len()
    );
    Ok(())
}
