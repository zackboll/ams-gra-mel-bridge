//! Mock-only Instrumentation level command and typed completion.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ComponentLocation, InstrumentationConfig, InstrumentationLevelCommand,
    InstrumentationPriority, InstrumentationReport, InstrumentationResult, Session, UciId,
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
    channel.enable()?;
    let mut request = channel.submit_level(&InstrumentationLevelCommand {
        command_id: 0xe123_4567,
        priority: InstrumentationPriority::Debug,
    })?;
    channel.close()?;
    session.close()?;

    let completed = request.wait(5_000)?;
    assert_eq!(request.wait(0)?, completed);
    let InstrumentationResult::Completed { report } = completed else {
        return Err("rich mock did not return a report".into());
    };
    request.close()?;
    assert_eq!(
        report,
        InstrumentationReport {
            command_id: 0xf123_4567,
            size: 0x89ab_cdef,
            timestamp_ns: -8_765_432_109,
            priority: InstrumentationPriority::Debug,
        }
    );
    println!("{report:?}");
    shutdown(5_000)?;
    Ok(())
}
