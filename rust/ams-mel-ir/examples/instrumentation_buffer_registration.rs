//! Register application-owned host storage on an Instrumentation attachment.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, BufferFlag, BufferInfo, ChannelView, CommsTestReport, ComponentLocation, ErrorKind,
    HostBuffer, InstrumentationConfig, Session, UciId,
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
    // A successful fence, not a request result or owner Close, proves retirement.
    shutdown(5_000)?;
    result
}

fn consume(provider: &Path) -> Result<(), Box<dyn Error>> {
    let session = Session::open(provider, "registration020-instrumentation-complete", "")?;
    let config = InstrumentationConfig::new(
        UciId::new([1; 16], "IR instrumentation channel")?,
        UciId::new([2; 16], "example platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock-aircraft")?,
    );
    let mut channel = session.open_instrumentation_channel(&config)?;
    let mut view: ChannelView = channel.channel_view()?;
    let mut typed = channel.open_metadata(2)?;
    let mut comms = view.open_comms_metadata(2)?;
    let mut buffer: HostBuffer = session.open_host_buffer(16, -20)?;
    let original = [0xa5; 16];
    buffer.write_storage(0, &original)?;
    buffer.set_flags(&[BufferFlag::Host])?;
    let descriptor: BufferInfo = buffer.info()?;
    assert_eq!(buffer.read_storage(0, original.len())?, original);

    view.register_buffer(&mut buffer)?;
    assert_eq!(
        buffer.read_storage(0, original.len()).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    channel.enable()?;
    view.disable()?;
    assert_eq!(typed.receive(1_000)?.command_id, 21);
    assert_eq!(
        comms.receive(1_000)?,
        CommsTestReport {
            command_id: 20,
            request_id: 1
        }
    );

    view.unregister_buffer(&mut buffer)?;
    // This mock releases its reference on Unregister. With a retaining provider,
    // ordinary Buffer access can reconcile only once the provider has released it.
    assert_eq!(buffer.read_storage(0, original.len())?, original);
    assert_eq!(buffer.info()?, descriptor);
    assert_eq!(buffer.flags()?, [BufferFlag::Host]);
    buffer.close()?;
    view.close()?;
    channel.close()?;
    session.close()?;

    assert_eq!(typed.receive(1_000)?.command_id, 22);
    assert_eq!(
        comms.receive(1_000)?,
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
    println!("Instrumentation Buffer unregistered; original storage verified");
    Ok(())
}
