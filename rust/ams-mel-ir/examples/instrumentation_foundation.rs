//! Mock-only Instrumentation attachment and inherited request workflow.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ChannelType, CommandReturn, CommsTestReport, CommsTestRequest, CommsTestResult,
    InstrumentationConfig, ReturnResult, Session,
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
    // This existing fixture advertises Instrumentation, checks all three
    // outbound IDs, and returns ready independent common futures.
    let session = Session::open(provider, "instr-ada-common", "")?;
    let advertised = session
        .capabilities()?
        .into_iter()
        .find(|cap| cap.channel_types.contains(&ChannelType::Instrumentation))
        .ok_or("mock did not advertise Instrumentation")?;
    let config = InstrumentationConfig::new(
        advertised.channel_id,
        advertised.platform_id,
        advertised.sensor_location,
    );
    let mut channel = session.open_instrumentation_channel(&config)?;
    let mut view = channel.channel_view()?;
    let attached = channel.capabilities()?;
    let weak = view.capabilities()?;
    assert_eq!(attached, weak);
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
        },
    );
    assert_eq!(
        comms.wait(5_000)?,
        CommsTestResult::Completed {
            report: CommsTestReport {
                command_id: 0x8000_0001,
                request_id: 0xe000_0003
            },
        },
    );

    keepalive.close()?;
    comms.close()?;
    view.close()?;
    channel.close()?;
    session.close()?;
    println!(
        "{}: {} x {}, {} band entries",
        attached.channel_id.descriptive_label(),
        weak.width,
        weak.height,
        weak.image_bands.len()
    );
    shutdown(5_000)?;
    Ok(())
}
