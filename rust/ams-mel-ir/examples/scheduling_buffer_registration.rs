//! Registers independent host storage with an attached mock Scheduling channel.
#![forbid(unsafe_code)]

use ams_mel_ir::{BufferFlag, ChannelType, SchedulingConfig, Session};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .ok_or("set AMS_MEL_TEST_PROVIDER_DIR to the compiled mock directory")?;
    let mock = std::path::PathBuf::from(mock_dir).join("libmock_ir_provider.so");
    let session = Session::open(mock, "registration020-normal", "")?;
    let advertised = session
        .capabilities()?
        .into_iter()
        .find(|capability| capability.channel_types.contains(&ChannelType::Scheduling))
        .ok_or("mock does not advertise Scheduling")?;
    let mut scheduling = session.open_scheduling_channel(&SchedulingConfig::new(
        advertised.channel_id,
        advertised.platform_id,
        advertised.sensor_location,
    ))?;
    let mut view = scheduling.channel_view()?;
    let mut buffer = session.open_host_buffer(16, -20)?;
    let bytes = [0, 127, 128, 255];
    buffer.write_storage(0, &bytes)?;
    buffer.set_flags(&[BufferFlag::Host])?;
    let before = buffer.info()?;

    view.register_buffer(&mut buffer)?;
    scheduling.enable()?;
    view.disable()?; // The Buffer is still registered.
    view.unregister_buffer(&mut buffer)?;

    // This fixture releases its last extra reference during unregister.
    assert_eq!(buffer.read_storage(0, bytes.len())?, bytes);
    assert_eq!(buffer.info()?, before);
    assert_eq!(buffer.flags()?, [BufferFlag::Host]);
    buffer.close()?;
    view.close()?;
    scheduling.close()?;
    session.close()?;
    println!("Application bytes, context and flags verified after unregister");
    Ok(())
}
