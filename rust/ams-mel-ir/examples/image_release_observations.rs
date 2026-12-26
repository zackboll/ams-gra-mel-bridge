#![forbid(unsafe_code)]

use ams_mel_ir::{
    shutdown, ComponentLocation, ImageControlConfig, ImageReleaseReason, ReleaseCleanup,
    ReleaseOutcome, Session, UciId,
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let provider = std::env::args_os()
        .nth(1)
        .ok_or("pass libmock_ir_provider.so")?;
    let session = Session::open(provider, "checkout021-observer-example", "")?;
    let mut image = session.open_image_control(&ImageControlConfig::new(
        UciId::new([1; 16], "image")?,
        UciId::new([2; 16], "platform")?,
        ComponentLocation::new(0.0, 0.0, 0.0, "sensor", "platform")?,
    ))?;
    let mut observation = image.observe_automatic_releases(2)?;
    let mut receiver = image.open_checkout_receiver(1, 1)?;
    let mut channel = image.channel_view()?;
    let mut buffer = session.open_host_buffer(16, -20)?;
    channel.register_buffer(&mut buffer)?;
    image.start()?;

    // This synthetic provider delivers an image during KeepAlive; real cameras
    // need not deliver anything in response to that request.
    let mut trigger = channel.send_keepalive()?;
    trigger.wait(1_000)?;
    trigger.close()?;
    let mut lease = receiver.receive(1_000)?;
    let explicit = lease.close_with_result()?;
    assert_eq!(explicit.outcome, ReleaseOutcome::Released);
    assert_eq!(explicit.image_cleanup, ReleaseCleanup::NotObserved);
    assert!(observation.poll()?.event.is_none());

    let mut trigger = channel.send_keepalive()?;
    trigger.wait(1_000)?;
    trigger.close()?;
    drop(receiver.receive(1_000)?);
    receiver.close()?;
    channel.disable()?;
    channel.unregister_buffer(&mut buffer)?;
    buffer.close()?;
    image.close()?;
    session.close()?;
    shutdown(1_000)?;

    let poll = observation.poll()?;
    assert_eq!(poll.lost, 0);
    let event = poll.event.ok_or("missing automatic release observation")?;
    assert_eq!(event.reason, ImageReleaseReason::LeaseFinalized);
    assert!(event.attempted);
    assert_eq!(event.result, explicit);
    println!("Explicit: {explicit:?}; automatic after shutdown: {event:?}");
    Ok(())
}
