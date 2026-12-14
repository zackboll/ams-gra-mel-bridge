//! Mock-only Instrumentation lifecycle cycling on one attachment and report stream.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ComponentLocation, ErrorKind, InstrumentationConfig, InstrumentationPriority,
    InstrumentationReport, Session, UciId,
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
    let session = Session::open(provider, "instr-disable035-cycles", "")?;
    let config = InstrumentationConfig::new(
        UciId::new([1; 16], "IR instrumentation channel")?,
        UciId::new([2; 16], "example platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock-aircraft")?,
    );
    let mut channel = session.open_instrumentation_channel(&config)?;
    let mut view = channel.channel_view()?;
    let mut metadata = channel.open_metadata(2)?;
    let expected_enable = InstrumentationReport {
        command_id: 0xe123_4567,
        size: 0x89ab_cdef,
        timestamp_ns: -8_765_432_109,
        priority: InstrumentationPriority::Debug,
    };
    let expected_disable = InstrumentationReport {
        command_id: 0xe123_4568,
        ..expected_enable
    };

    let attached = channel.capabilities()?;
    channel.enable()?;
    let first_enable = metadata.receive(0)?;
    assert_eq!(first_enable, expected_enable);
    view.disable()?;
    let first_disable = metadata.receive(0)?;
    assert_eq!(first_disable, expected_disable);
    assert_eq!(view.capabilities()?, attached);

    channel.enable()?;
    assert_eq!(metadata.receive(0)?, expected_enable); // Original registration.
    view.disable()?;
    channel.close()?;
    session.close()?;
    assert_eq!(metadata.receive(0)?, expected_disable);
    assert_eq!(
        metadata.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    metadata.close()?;
    view.close()?;
    assert_eq!(first_enable, expected_enable);
    assert_eq!(first_disable, expected_disable);
    println!("enable={first_enable:?}; disable={first_disable:?}");
    shutdown(5_000)?;
    Ok(())
}
