//! Check admission and ownership failures without private provider controls.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ChannelOperationError, CommandReturn, CommsMetadataOpenError, ComponentLocation,
    Error, ErrorKind, InstrumentationConfig, InstrumentationLevelCommand, InstrumentationPriority,
    InstrumentationResult, Session, UciId,
};
use std::{error::Error as StdError, path::Path};

const WAIT_MS: u32 = 5_000;
const LEVEL: InstrumentationLevelCommand = InstrumentationLevelCommand {
    command_id: 0xe123_4567,
    priority: InstrumentationPriority::Debug,
};
// Published C ABI status carried by the safe ChannelOperationError, not a Return.
const NATIVE_PROVIDER_FAILED: i32 = 11;

#[cfg(not(test))]
fn main() -> Result<(), Box<dyn StdError>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("expected mock provider path")?;
    run(Path::new(&provider))
}

fn failed(error: Error, kind: ErrorKind) {
    assert_eq!(error.kind(), &kind, "{error}");
}

fn operation_refused(result: Result<(), ChannelOperationError>, native_status: Option<i32>) {
    let error = result.unwrap_err();
    assert_eq!(error.native_status, native_status);
    assert_eq!(error.provider_return, None);
    failed(error.error, ErrorKind::ProviderFailed);
}

fn registration_refused(error: CommsMetadataOpenError, returned: Option<CommandReturn>) {
    assert_eq!(error.error().kind(), &ErrorKind::ProviderFailed);
    assert_eq!(error.registration(), returned);
}

fn lifecycle_and_metadata(
    provider: &Path,
    config: &InstrumentationConfig,
) -> Result<(), Box<dyn StdError>> {
    let session = Session::open(provider, "common-meta-instrumentation-ada", "")?;
    let mut channel = session.open_instrumentation_channel(config)?;
    let mut view = channel.channel_view()?;
    let mut peer = channel.channel_view()?;
    failed(
        channel.submit_level(&LEVEL).unwrap_err(),
        ErrorKind::ProviderFailed,
    );
    failed(
        channel.open_metadata(0).unwrap_err(),
        ErrorKind::InvalidArgument,
    );
    let invalid = view.open_comms_metadata(0).unwrap_err();
    assert_eq!(invalid.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(invalid.registration(), None);
    let mut typed = channel.open_metadata(2)?;
    let mut comms = view.open_comms_metadata(2)?;
    failed(
        channel.open_metadata(2).unwrap_err(),
        ErrorKind::InvalidArgument,
    );
    registration_refused(view.open_comms_metadata(2).unwrap_err(), None);
    registration_refused(peer.open_comms_metadata(2).unwrap_err(), None);

    view.disable()?; // Already Attached; no implicit Enable.
    channel.enable()?;
    channel.enable()?;
    typed.close()?;
    failed(typed.receive(0).unwrap_err(), ErrorKind::ProviderFailed);
    failed(
        channel.open_metadata(2).unwrap_err(),
        ErrorKind::InvalidArgument,
    );
    // Keeping communications open while closing InstrumentationReport does not affect it.
    assert_eq!(comms.receive(0)?.command_id, u32::MAX);
    comms.close()?;
    registration_refused(peer.open_comms_metadata(2).unwrap_err(), None);

    view.disable()?;
    view.disable()?;
    failed(
        channel.submit_level(&LEVEL).unwrap_err(),
        ErrorKind::ProviderFailed,
    );
    channel.enable()?;
    let mut request = channel.submit_level(&LEVEL)?;
    let cached = request.wait(WAIT_MS)?;
    assert!(matches!(cached, InstrumentationResult::Completed { .. }));
    assert_eq!(request.wait(0)?, cached);
    request.close()?;
    view.disable()?;

    channel.close()?;
    assert!(peer.is_open()); // Live wrapper, but its attachment has expired.
    operation_refused(peer.disable(), Some(NATIVE_PROVIDER_FAILED));
    view.close()?;
    operation_refused(view.disable(), None); // Rejected locally.
    failed(channel.enable().unwrap_err(), ErrorKind::ProviderFailed);
    peer.close()?;
    session.close()?;

    let session = Session::open(provider, "common-meta-refuse", "")?;
    let mut channel = session.open_instrumentation_channel(config)?;
    let mut view = channel.channel_view()?;
    registration_refused(
        view.open_comms_metadata(1).unwrap_err(),
        Some(CommandReturn::NotSupported),
    );
    let mut typed = channel.open_metadata(1)?;
    failed(typed.receive(0).unwrap_err(), ErrorKind::Timeout);
    channel.close()?;
    session.close()?;
    failed(
        typed.receive(WAIT_MS).unwrap_err(),
        ErrorKind::StreamStopped,
    );
    typed.close()?;
    view.close()?;
    Ok(())
}

fn buffer_admission(
    provider: &Path,
    config: &InstrumentationConfig,
) -> Result<(), Box<dyn StdError>> {
    let session = Session::open(provider, "registration020-normal", "")?;
    let foreign = Session::open(provider, "registration020-normal", "")?;
    let mut channel = session.open_instrumentation_channel(config)?;
    let mut other = session.open_instrumentation_channel(config)?;
    let mut view = channel.channel_view()?;
    let mut wrong = other.channel_view()?;
    let mut alien = foreign.open_host_buffer(16, -20)?;
    let mut spare = session.open_host_buffer(16, -20)?;
    let mut buffer = session.open_host_buffer(16, -20)?;
    let original = [0x5a; 16];
    buffer.write_storage(0, &original)?;
    let descriptor = buffer.info()?;
    let refused = |result| operation_refused(result, Some(NATIVE_PROVIDER_FAILED));

    refused(view.register_buffer(&mut alien));
    view.register_buffer(&mut buffer)?;
    refused(view.register_buffer(&mut buffer));
    refused(wrong.unregister_buffer(&mut buffer)); // Same Session and config, different attachment.
    failed(channel.close().unwrap_err(), ErrorKind::ProviderFailed);
    assert!(channel.is_open());
    channel.enable()?;
    refused(view.register_buffer(&mut spare)); // A fresh Buffer, not a duplicate.
    refused(view.unregister_buffer(&mut buffer));
    view.disable()?;
    failed(
        buffer.read_storage(0, 16).unwrap_err(),
        ErrorKind::ProviderFailed,
    );
    failed(buffer.close().unwrap_err(), ErrorKind::ProviderFailed);
    assert!(buffer.is_open());

    view.unregister_buffer(&mut buffer)?;
    assert_eq!(buffer.read_storage(0, 16)?, original);
    assert_eq!(buffer.info()?, descriptor);
    channel.enable()?;
    view.disable()?;
    assert!(buffer.is_open());
    buffer.close()?;
    operation_refused(view.register_buffer(&mut buffer), None);

    spare.close()?;
    alien.close()?;
    view.close()?;
    wrong.close()?;
    channel.close()?;
    other.close()?;
    session.close()?;
    foreign.close()?;
    Ok(())
}

fn abandon_observer(
    provider: &Path,
    config: &InstrumentationConfig,
) -> Result<(), Box<dyn StdError>> {
    let session = Session::open(provider, "instr-delayed", "")?;
    let mut channel = session.open_instrumentation_channel(config)?;
    channel.enable()?;
    let mut request = channel.submit_level(&LEVEL)?;
    // The time-driven fixture can already be ready if this process was descheduled.
    // The isolated gated regressions require Timeout before releasing the provider.
    match request.wait(0) {
        Ok(result) => assert!(matches!(result, InstrumentationResult::Completed { .. })),
        Err(error) => failed(error, ErrorKind::Timeout),
    }
    request.close()?; // Abandon observation, not the native completion claim.
    channel.close()?;
    session.close()?;
    Ok(())
}

pub(crate) fn run(provider: &Path) -> Result<(), Box<dyn StdError>> {
    let config = InstrumentationConfig::new(
        UciId::new([1; 16], "IR instrumentation channel")?,
        UciId::new([2; 16], "example platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock-aircraft")?,
    );
    lifecycle_and_metadata(provider, &config)?;
    buffer_admission(provider, &config)?;
    abandon_observer(provider, &config)?;
    shutdown(WAIT_MS)?;
    println!("Verified Instrumentation admission failures and successful shutdown");
    Ok(())
}
