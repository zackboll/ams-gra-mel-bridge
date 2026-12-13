//! Mock-only Instrumentation report reception and independent command completion.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ComponentLocation, ErrorKind, InstrumentationConfig, InstrumentationLevelCommand,
    InstrumentationMetadataCounters, InstrumentationPriority, InstrumentationReport,
    InstrumentationResult, Session, UciId,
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
    let session = Session::open(provider, "instr-rich", "")?;
    let config = InstrumentationConfig::new(
        UciId::new([1; 16], "IR instrumentation channel")?,
        UciId::new([2; 16], "example platform")?,
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock-aircraft")?,
    );
    let mut channel = session.open_instrumentation_channel(&config)?;
    let mut metadata = channel.open_metadata(2)?;
    let expected = InstrumentationReport {
        command_id: 0xf123_4567,
        size: 0x89ab_cdef,
        timestamp_ns: -8_765_432_109,
        priority: InstrumentationPriority::Debug,
    };
    let registration = metadata.receive(0)?;
    assert_eq!(registration, expected);
    assert_eq!(metadata.counters()?.events_received, 1);

    channel.enable()?;
    let mut request = channel.submit_level(&InstrumentationLevelCommand {
        command_id: 0xe123_4567,
        priority: InstrumentationPriority::Debug,
    })?;
    let completed = request.wait(5_000)?;
    assert_eq!(
        completed,
        InstrumentationResult::Completed { report: expected }
    );
    assert_eq!(request.wait(0)?, completed);
    // The mock also emits during send. Matching fields do not imply correlation.
    let counters = InstrumentationMetadataCounters {
        events_received: 2,
        events_dropped_queue_full: 0,
        malformed_or_unsupported: 0,
    };
    assert_eq!(metadata.counters()?, counters);
    request.close()?;
    let send_time = metadata.receive(0)?;
    assert_eq!(send_time, expected);
    channel.close()?;
    session.close()?;
    // The fixture delivers exactly two reports, so the closed queue is now empty.
    assert_eq!(
        metadata.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(metadata.counters()?, counters);
    metadata.close()?;
    assert_eq!(registration, expected);
    assert_eq!(send_time, expected);
    println!("registration={registration:?}; send_time={send_time:?}; {counters:?}");
    shutdown(5_000)?;
    Ok(())
}
