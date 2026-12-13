//! Checks Scheduling admission, recovery, and optional refusal using only safe public APIs.
#![forbid(unsafe_code)]

use ams_mel_ir::{
    ChannelOperationError, ChannelType, CommandReturn, ErrorKind, ReturnResult, SchedulingConfig,
    SchedulingTaskInfo, Session, TaskListAction,
};
use std::{
    error::Error,
    path::{Path, PathBuf},
};

fn main() -> Result<(), Box<dyn Error>> {
    let mock_dir = std::env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../native/build-tests/test-providers")
        });
    let mock = mock_dir.join("libmock_ir_provider.so");
    lifecycle(&mock)?;
    optional_refusal(&mock)?;
    // Sealing admission before the optional scenario would prevent its Session.
    ams_mel_ir::shutdown(5_000)?;
    println!("Scheduling admission, recovery and optional provider refusal verified");
    Ok(())
}

#[test]
fn compiled_mock_negative() {
    main().unwrap();
}

fn config(session: &Session) -> Result<SchedulingConfig, Box<dyn Error>> {
    let advertised = session
        .capabilities()?
        .into_iter()
        .find(|caps| caps.channel_types.contains(&ChannelType::Scheduling))
        .ok_or("mock does not advertise Scheduling")?;
    Ok(SchedulingConfig::new(
        advertised.channel_id,
        advertised.platform_id,
        advertised.sensor_location,
    ))
}

fn bridge_rejection(result: Result<(), ChannelOperationError>) {
    let error = result.unwrap_err();
    assert_eq!(error.error.kind(), &ErrorKind::ProviderFailed);
    assert!(error.native_status.is_some());
    assert_eq!(error.provider_return, None);
}

fn lifecycle(mock: &Path) -> Result<(), Box<dyn Error>> {
    let session = Session::open(mock, "registration020-scheduling-complete", "")?;
    let mut scheduling = session.open_scheduling_channel(&config(&session)?)?;
    let mut view = scheduling.channel_view()?;
    let mut closed_view = scheduling.channel_view()?;
    let mut buffer = session.open_host_buffer(16, -20)?;
    let mut spare = session.open_host_buffer(16, -20)?;
    let caps = view.capabilities()?;
    let info = SchedulingTaskInfo {
        system_time_ns: 0,
        request_id: 11,
        action: TaskListAction::Normal,
        precedence_within_priority: 0,
        priority: 0,
    };
    let success = ReturnResult::Completed {
        value: CommandReturn::Success,
    };

    // ErrorKind is the public admission result; it does not encode a provider Return.
    assert_eq!(
        scheduling.exec_abort(&info).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    let mut ack = scheduling.open_execute_task_ack(4)?;
    let duplicate = scheduling.open_execute_task_ack(4).unwrap_err();
    assert_eq!(duplicate.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(duplicate.registration(), None);
    let bytes = [0x5a; 16];
    buffer.write_storage(0, &bytes)?;
    view.register_buffer(&mut buffer)?;
    assert_eq!(
        buffer.read_storage(0, 16).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        buffer.write_storage(0, &[0]).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );

    scheduling.enable()?;
    bridge_rejection(view.register_buffer(&mut spare));
    bridge_rejection(view.unregister_buffer(&mut buffer));
    assert_eq!(
        scheduling.close().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert!(scheduling.is_open());
    // Refused Close preserves the Enabled owner, stream and its queued report.
    let mut admitted = scheduling.exec_abort(&info)?;
    assert_eq!(admitted.wait(5_000)?, success);
    admitted.close()?;
    assert_eq!(ack.counters()?.events_received, 1);

    view.disable()?;
    assert_eq!(ack.counters()?.events_received, 2);
    view.disable()?;
    assert_eq!(ack.counters()?.events_received, 2);
    for step in 1..=2 {
        let report = ack.receive(0)?;
        assert_eq!((report.command_id, report.request_id), (step, 100 + step));
    }
    assert_eq!(ack.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(
        scheduling.exec_abort(&info).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    view.unregister_buffer(&mut buffer)?;
    assert_eq!(buffer.read_storage(0, 16)?, bytes);
    buffer.close()?;
    spare.close()?;

    scheduling.enable()?;
    let mut admitted = scheduling.exec_abort(&info)?;
    assert_eq!(admitted.wait(5_000)?, success);
    admitted.close()?;

    // A closed wrapper fails even while the underlying owner remains enabled.
    closed_view.close()?;
    let closed = closed_view.disable().unwrap_err();
    assert_eq!(closed.error.kind(), &ErrorKind::ProviderFailed);
    assert_eq!((closed.native_status, closed.provider_return), (None, None));
    view.disable()?;
    scheduling.close()?;
    session.close()?;
    // An expired weak view reaches the bridge, but does not reach the provider.
    bridge_rejection(view.disable());
    assert_eq!(
        view.capabilities().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    view.close()?;
    assert_eq!(ack.receive(0)?.command_id, 3);
    let saved = ack.receive(0)?;
    assert_eq!(
        ack.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    ack.close()?;
    assert_eq!((saved.command_id, saved.request_id), (4, 104));
    assert_eq!(caps.task_schedule_depth, 23);
    Ok(())
}

fn optional_refusal(mock: &Path) -> Result<(), Box<dyn Error>> {
    let session = Session::open(mock, "sched-performance-not-supported", "")?;
    let mut scheduling = session.open_scheduling_channel(&config(&session)?)?;
    let mut view = scheduling.channel_view()?;
    let refused = scheduling.open_scan_performance(2).unwrap_err();
    assert_eq!(refused.error().kind(), &ErrorKind::ProviderFailed);
    assert_eq!(refused.registration(), Some(CommandReturn::NotSupported));
    let repeated = scheduling.open_scan_performance(2).unwrap_err();
    assert_eq!(repeated.error().kind(), &ErrorKind::InvalidArgument);
    assert_eq!(repeated.registration(), None); // One-shot consumed; no second Return.

    let mut events = scheduling.open_task_events(2)?;
    scheduling.enable()?;
    let mut keepalive = view.send_keepalive()?;
    assert_eq!(
        keepalive.wait(5_000)?,
        ReturnResult::Completed {
            value: CommandReturn::Success
        }
    );
    keepalive.close()?;
    // This fixture accepts TaskEvents but does not publish any payload for it.
    assert_eq!(events.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    view.disable()?;
    scheduling.close()?;
    session.close()?;
    assert_eq!(
        events.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    events.close()?;
    view.close()?;
    Ok(())
}
