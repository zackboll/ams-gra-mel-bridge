//! Exercise all ten Instrumentation consumer operations with the compiled mock.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, BufferFlag, ChannelCapability, ChannelType, CommandReturn, CommsTestReport,
    CommsTestRequest, CommsTestResult, ErrorKind, InstrumentationChannel, InstrumentationConfig,
    InstrumentationLevelCommand, InstrumentationPriority, InstrumentationReport,
    InstrumentationResult, ReturnResult, Session,
};
use std::{error::Error, path::Path};

const WAIT_MS: u32 = 5_000;
const LEVEL_REPORT: InstrumentationReport = InstrumentationReport {
    command_id: 0xf123_4567,
    size: 0x89ab_cdef,
    timestamp_ns: -8_765_432_109,
    priority: InstrumentationPriority::Debug,
};

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider))
}

fn discover(provider: &Path) -> Result<InstrumentationConfig, Box<dyn Error>> {
    // Only this mock profile advertises Instrumentation in Control discovery.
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
    session.close()?;
    Ok(config)
}

fn buffer_cycle(
    provider: &Path,
    config: &InstrumentationConfig,
) -> Result<(ChannelCapability, InstrumentationReport, CommsTestReport), Box<dyn Error>> {
    let session = Session::open(provider, "registration020-instrumentation-complete", "")?;
    let mut channel: InstrumentationChannel = session.open_instrumentation_channel(config)?;
    let mut view = channel.channel_view()?;
    let snapshot = channel.capabilities()?;
    assert_eq!(view.capabilities()?, snapshot);
    assert_eq!(snapshot.channel_types, [ChannelType::Instrumentation]);

    let original = [0xa5; 16];
    let mut buffer = session.open_host_buffer(16, -20)?;
    buffer.write_storage(0, &original)?;
    buffer.set_flags(&[BufferFlag::Host])?;
    let descriptor = buffer.info()?;
    assert_eq!(descriptor.storage_size, 16);
    assert_eq!(descriptor.provider_context, -20);
    assert!(descriptor.buffer_address_matches);
    let mut typed = channel.open_metadata(2)?;
    let mut comms = view.open_comms_metadata(2)?;
    view.register_buffer(&mut buffer)?;

    channel.enable()?;
    view.disable()?;
    // Disable does not clear registrations or make registered storage accessible.
    assert_eq!(
        buffer.read_storage(0, 16).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        typed.receive(0)?,
        InstrumentationReport {
            command_id: 21,
            ..LEVEL_REPORT
        }
    );
    assert_eq!(
        comms.receive(0)?,
        CommsTestReport {
            command_id: 20,
            request_id: 1
        }
    );
    assert_eq!(view.capabilities()?, snapshot);

    view.unregister_buffer(&mut buffer)?;
    // This mock releases its reference on Unregister; access reconciles the obligation.
    assert_eq!(buffer.read_storage(0, 16)?, original);
    assert_eq!(buffer.info()?, descriptor);
    assert_eq!(buffer.flags()?, [BufferFlag::Host]);
    channel.enable()?;
    assert!(buffer.is_open());
    view.disable()?;

    buffer.close()?;
    view.close()?;
    channel.close()?;
    session.close()?;

    let report = typed.receive(WAIT_MS)?;
    let publication = comms.receive(WAIT_MS)?;
    assert_eq!(
        report,
        InstrumentationReport {
            command_id: 22,
            ..LEVEL_REPORT
        }
    );
    assert_eq!(
        publication,
        CommsTestReport {
            command_id: 20,
            request_id: 2
        }
    );
    assert_eq!(
        typed.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(
        comms.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    typed.close()?;
    comms.close()?;
    Ok((snapshot, report, publication))
}

fn request_cycle(provider: &Path, config: &InstrumentationConfig) -> Result<(), Box<dyn Error>> {
    let session = Session::open(provider, "common-meta-instrumentation-ada", "")?;
    let mut channel = session.open_instrumentation_channel(config)?;
    let mut view = channel.channel_view()?;
    let mut comms = view.open_comms_metadata(3)?;
    let mut typed = channel.open_metadata(2)?;
    channel.enable()?;

    let command = CommsTestRequest {
        command_id: 17,
        channel_id: 5,
        request_id: u32::MAX,
    };
    let mut keep = view.send_keepalive()?;
    let mut test = view.submit_comms_test(command)?;
    let mut level = channel.submit_level(&InstrumentationLevelCommand {
        command_id: 23,
        priority: InstrumentationPriority::Debug,
    })?;
    let reply = CommsTestReport {
        command_id: 17,
        request_id: u32::MAX,
    };
    assert_eq!(
        keep.wait(WAIT_MS)?,
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    assert_eq!(
        test.wait(WAIT_MS)?,
        CommsTestResult::Completed { report: reply }
    );
    assert_eq!(
        level.wait(WAIT_MS)?,
        InstrumentationResult::Completed {
            report: LEVEL_REPORT
        }
    );
    assert_eq!(
        typed.receive(0)?,
        InstrumentationReport {
            command_id: 0xe123_4567,
            ..LEVEL_REPORT
        }
    );
    assert_eq!(
        comms.receive(0)?,
        CommsTestReport {
            command_id: u32::MAX,
            request_id: 0x8000_0000
        }
    );
    // A separate provider callback delivered these same IDs, not the Wait above.
    assert_eq!(comms.receive(0)?, reply);
    view.disable()?;

    keep.close()?;
    test.close()?;
    level.close()?;
    view.close()?;
    channel.close()?;
    session.close()?;
    assert_eq!(
        typed.receive(WAIT_MS)?,
        InstrumentationReport {
            command_id: 0xe123_4568,
            ..LEVEL_REPORT
        }
    );
    assert_eq!(
        comms.receive(WAIT_MS)?,
        CommsTestReport {
            command_id: 0,
            request_id: u32::MAX
        }
    );
    assert_eq!(
        typed.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(
        comms.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    typed.close()?;
    comms.close()?;
    Ok(())
}

pub(crate) fn run(provider: &Path) -> Result<(), Box<dyn Error>> {
    // The Buffer fixture holds requests for a test controller. The second
    // fixture needs no controller and independently exercises all three requests.
    let config = discover(provider)?;
    let (snapshot, report, publication) = buffer_cycle(provider, &config)?;
    request_cycle(provider, &config)?;
    shutdown(WAIT_MS)?; // Wait and owner Close are not worker retirement fences.
    assert_eq!(snapshot.channel_types, [ChannelType::Instrumentation]);
    assert_eq!(report.command_id, 22);
    assert_eq!(publication.request_id, 2);
    println!("Verified Instrumentation requests, reports, lifecycle and Buffer ownership");
    Ok(())
}
