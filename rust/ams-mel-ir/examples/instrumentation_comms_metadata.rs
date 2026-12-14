//! Receive independent communications and Instrumentation reports from the mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, CommandReturn, CommsTestReport, CommsTestRequest, CommsTestResult, ComponentLocation,
    ErrorKind, InstrumentationConfig, InstrumentationLevelCommand, InstrumentationPriority,
    InstrumentationResult, ReturnResult, Session, UciId,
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
    let result = consume(provider);
    // Wait and Close alone are not a fence for deferred teardown.
    shutdown(5_000)?;
    result
}

fn consume(provider: &Path) -> Result<(), Box<dyn Error>> {
    let session = Session::open(provider, "common-meta-instrumentation-ada", "")?;
    let config = InstrumentationConfig::new(
        UciId::new([1; 16], "IR instrumentation channel")?,
        UciId::new([2; 16], "example platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock-aircraft")?,
    );
    let mut channel = session.open_instrumentation_channel(&config)?;
    let mut view = channel.channel_view()?;
    let mut comms = view.open_comms_metadata(16)?;
    let mut reports = channel.open_metadata(4)?;

    channel.enable()?;
    let first = comms.receive(1_000)?;
    assert_eq!(first.command_id, u32::MAX);
    assert_eq!(first.request_id, 0x8000_0000);
    assert_eq!(reports.receive(1_000)?.command_id, 0xe123_4567);

    let command = CommsTestRequest {
        command_id: 17,
        channel_id: 5, // Mock selector, not a universal routing identity.
        request_id: u32::MAX,
    };
    let mut keep = view.send_keepalive()?;
    let mut test = view.submit_comms_test(command)?;
    let mut level = channel.submit_level(&InstrumentationLevelCommand {
        command_id: 23,
        priority: InstrumentationPriority::Debug,
    })?;
    let publication = comms.receive(1_000)?;
    assert_eq!(
        publication,
        CommsTestReport {
            command_id: command.command_id,
            request_id: command.request_id,
        }
    );
    // The mock publishes a separate callback. A Wait result is not a report
    // from either receiver, even when its identifiers match.
    view.disable()?;
    assert_eq!(
        keep.wait(1_000)?,
        ReturnResult::Completed {
            value: CommandReturn::Success,
        }
    );
    assert_eq!(
        test.wait(1_000)?,
        CommsTestResult::Completed {
            report: publication
        }
    );
    assert!(matches!(
        level.wait(1_000)?,
        InstrumentationResult::Completed { .. }
    ));
    keep.close()?;
    test.close()?;
    level.close()?;

    channel.enable()?; // Explicitly re-enable the same attachment.
    view.close()?; // Neither receiver depends on the weak view.
    channel.close()?;
    session.close()?;

    let disabled = comms.receive(1_000)?;
    assert_eq!(disabled.command_id, 0);
    assert_eq!(disabled.request_id, u32::MAX);
    assert_eq!(comms.receive(1_000)?, first);
    assert_eq!(reports.receive(1_000)?.command_id, 0xe123_4568);
    assert_eq!(reports.receive(1_000)?.command_id, 0xe123_4567);
    assert_eq!(
        comms.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(
        reports.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    comms.close()?;
    reports.close()?;
    println!("communications: {publication:?}; drained Disable: {disabled:?}");
    Ok(())
}
