#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ComponentLocation, ErrorKind, ReleaseOutcome, Session, StackedConfig,
    StackedReleaseReason, UciId,
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("pass libmock_ir_provider.so")?;
    let session = Session::open(provider, "stack-listener:rich", "")?;
    let config = StackedConfig::new(
        UciId::new([1; 16], "stack")?,
        UciId::new([2; 16], "platform")?,
        ComponentLocation::new(0., 0., 0., "sensor", "platform")?,
    );
    let mut channel = session.open_stacked_channel_with_listener(&config, 2)?;
    let mut observer = channel.observe_automatic_releases(4)?;
    let mut view = channel.channel_view()?;
    let mut first = session.open_host_buffer(16, 41)?;
    let mut second = session.open_host_buffer(16, 42)?;
    view.register_buffer(&mut first)?;
    view.register_buffer(&mut second)?;

    // This synthetic mock delivers two headers during Enable; real providers
    // need not have that delivery timing. No buffer contents are read.
    channel.enable()?;
    let header = channel.receive_header(1_000)?;
    view.disable()?;
    let drained = channel.receive_header(0)?;
    assert_eq!(
        channel.receive_header(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    view.unregister_buffer(&mut first)?;
    view.unregister_buffer(&mut second)?;
    first.close()?;
    second.close()?;
    view.close()?;
    channel.close()?;
    session.close()?;
    shutdown(1_000)?;

    let mut accepted = 0;
    loop {
        let poll = observer.poll()?;
        assert_eq!(poll.lost, 0);
        let Some(event) = poll.event else { break };
        if event.reason == StackedReleaseReason::HeaderAccepted {
            assert_eq!(event.result.outcome, ReleaseOutcome::Released);
            accepted += 1;
        }
    }
    assert_eq!(accepted, 2);
    observer.close()?;
    println!(
        "Read owned stack headers {} and {}",
        header.stack_id, drained.stack_id
    );
    Ok(())
}
