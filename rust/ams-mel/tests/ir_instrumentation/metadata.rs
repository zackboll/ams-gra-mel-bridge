use super::*;

const REPORT: InstrumentationReport = InstrumentationReport {
    command_id: 0xf123_4567,
    size: 0x89ab_cdef,
    timestamp_ns: -8_765_432_109,
    priority: InstrumentationPriority::Debug,
};

pub(super) fn counters(
    received: u64,
    dropped: u64,
    malformed: u64,
) -> InstrumentationMetadataCounters {
    let value: ams_mel_ir::InstrumentationMetadataCounters = InstrumentationMetadataCounters {
        events_received: received,
        events_dropped_queue_full: dropped,
        malformed_or_unsupported: malformed,
    };
    value
}

pub(super) fn setup(scenario: &str) -> (Session, InstrumentationChannel) {
    let session = Session::open(provider(), scenario, "").unwrap();
    let channel = open(&session, &config());
    (session, channel)
}

fn mark(path: &Path) {
    fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .unwrap();
}

fn wait_until(mut condition: impl FnMut() -> bool) {
    let deadline = Instant::now() + Duration::from_secs(5);
    while !condition() {
        assert!(Instant::now() < deadline, "mock barrier watchdog expired");
        thread::park_timeout(Duration::from_millis(1));
    }
}

fn fixture(scenario: &str) {
    let (session, mut channel) = setup(scenario);
    assert_eq!(
        channel.open_metadata(0).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    assert_eq!(count("instrumentation_callback_registered"), 0);
    let mut stream: ams_mel_ir::InstrumentationMetadataStream = channel.open_metadata(2).unwrap();
    assert!(stream.is_open());
    assert_eq!(count("instrumentation_enabled"), 0);
    assert_eq!(count("instrumentation_callback_registered"), 1);
    assert_eq!(
        channel.open_metadata(2).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    let (expected, terminal) = match scenario {
        "instr-overflow" => {
            assert_eq!(stream.counters().unwrap(), counters(6, 4, 0));
            for command_id in 0..2 {
                assert_eq!(
                    stream.receive(0).unwrap(),
                    InstrumentationReport {
                        command_id,
                        ..REPORT
                    }
                );
            }
            (counters(6, 4, 0), ErrorKind::Timeout)
        }
        "instr-callback-null" | "instr-callback-invalid-priority" => {
            (counters(1, 0, 1), ErrorKind::Timeout)
        }
        "instr-callback-allocation" => (counters(1, 0, 0), ErrorKind::ProviderFailed),
        _ => unreachable!(),
    };
    assert_eq!(stream.receive(0).unwrap_err().kind(), &terminal);
    assert_eq!(stream.counters().unwrap(), expected);
    assert_eq!(stream.counters().unwrap(), expected);
    channel.close().unwrap();
    let stopped = if terminal == ErrorKind::ProviderFailed {
        terminal
    } else {
        ErrorKind::StreamStopped
    };
    assert_eq!(stream.receive(0).unwrap_err().kind(), &stopped);
    session.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
    stream.close().unwrap();
    assert!(!stream.is_open());
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(
        stream.counters().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    stream.close().unwrap();
    assert_eq!(
        channel.open_metadata(2).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    assert_eq!(count("instrumentation_level_sent"), 0);
}

fn registration_refused() {
    let (session, mut channel) = setup("instr-register-fail");
    channel.enable().unwrap(); // Also exercise registration on an Enabled channel.
    error(
        channel.open_metadata(1).unwrap_err(),
        ErrorKind::ProviderFailed,
        "InstrumentationReport callback registration failed",
    );
    assert_eq!(
        channel.open_metadata(1).unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    assert_eq!(count("instrumentation_callback_registered"), 0);
    let mut request = channel.submit_level(&LEVEL).unwrap();
    assert_eq!(request.wait(5_000).unwrap(), LEVEL_RESULT);
    request.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
    assert_eq!(count("instrumentation_level_sent"), 1);
}

fn rich_survives_unload() {
    let (session, mut channel) = setup("instr-rich");
    let mut stream = channel.open_metadata(2).unwrap();
    let registration = stream.receive(0).unwrap();
    channel.enable().unwrap();
    let mut request = channel.submit_level(&LEVEL).unwrap();
    assert_eq!(request.wait(5_000).unwrap(), LEVEL_RESULT);
    assert_eq!(request.wait(0).unwrap(), LEVEL_RESULT);
    request.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    wait_for_owner_release(PROBE_LEVEL);
    // The stream and its unread report do not keep the provider or worker alive.
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
    assert_eq!(stream.counters().unwrap(), counters(2, 0, 0));
    let send_time = stream.receive(0).unwrap();
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    stream.close().unwrap();
    assert_eq!(registration, REPORT);
    assert_eq!(send_time, REPORT);
    assert_eq!(count("instrumentation_level_sent"), 1);
}

fn held() {
    let directory = PathBuf::from(env::var_os("AMS_MEL_TEST_INSTRUMENTATION_HOLD").unwrap());
    let (session, mut channel) = setup("instr-lifetime-held");
    let mut stream = channel.open_metadata(2).unwrap();
    channel.enable().unwrap();
    let mut request = channel.submit_level(&LEVEL).unwrap();
    wait_until(|| directory.join("entered").exists());
    channel.close().unwrap();
    session.close().unwrap();
    assert_eq!(stream.counters().unwrap(), counters(2, 0, 0));
    let registration = stream.receive(0).unwrap();
    let send_time = stream.receive(0).unwrap();
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    stream.close().unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(count("instrumentation_completed"), 0);
    assert_eq!(count("library_unloaded"), 0);
    mark(&directory.join("closed"));
    mark(&directory.join("release"));
    assert_eq!(request.wait(5_000).unwrap(), LEVEL_RESULT);
    assert_eq!(request.wait(0).unwrap(), LEVEL_RESULT);
    request.close().unwrap();
    wait_for_owner_release(PROBE_LEVEL);
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
    assert_eq!(registration, REPORT);
    assert_eq!(send_time, REPORT);
    assert_eq!(count("instrumentation_level_sent"), 1);
}

pub(super) fn callback_close(standalone_disable: bool) {
    let base = PathBuf::from(env::var_os("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_BARRIER").unwrap());
    let (session, mut channel) = setup(if standalone_disable {
        "instr-disable035-handoff"
    } else {
        "instr-common-metadata"
    });
    let mut stream = channel.open_metadata(2).unwrap();
    channel.enable().unwrap();
    // KeepAlive holds teardown without using inherited communications metadata.
    let mut keepalive = channel.channel_view().unwrap().send_keepalive().unwrap();
    let pin = Pin::loaded();
    if standalone_disable {
        channel.channel_view().unwrap().disable().unwrap();
        assert_eq!(count("instrumentation_disabled"), 1);
    }
    mark(&base.with_extension("start"));
    wait_until(|| base.with_extension("entered").exists());
    assert_eq!(stream.counters().unwrap(), counters(1, 0, 0));
    assert_eq!(count("instrumentation_callback_returned"), 0);
    channel.close().unwrap();
    session.close().unwrap();
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(count("instrumentation_channel_destroyed"), 0);
    mark(&base.with_extension("release"));
    wait_until(|| count("instrumentation_callback_returned") == 1);
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(stream.counters().unwrap(), counters(1, 0, 0));
    pin.release(MOCK_KEEPALIVE);
    assert_eq!(keepalive.wait(5_000).unwrap(), KEEPALIVE);
    keepalive.close().unwrap();
    wait_for_owner_release(PROBE_KEEPALIVE);
    drop(pin);
    shutdown(5_000).unwrap();
    assert_eq!(count("instrumentation_channel_destroyed"), 1);
    assert_eq!(count("library_unloaded"), 1);
    assert!(stream.is_open());
    stream.close().unwrap();
    assert_eq!(count("instrumentation_level_sent"), 0);
    if standalone_disable {
        assert_eq!(count("channel_attached"), 1);
        assert_eq!(count("instrumentation_enabled"), 1);
        assert_eq!(count("instrumentation_disabled"), 1);
        assert_eq!(count("channel_detached"), 1);
        assert_eq!(count("instrumentation_callback_registered"), 1);
    }
}

fn retained_detach() {
    let (session, mut channel) = setup("common-meta-instrumentation-deferred-detach");
    let mut stream = channel.open_metadata(2).unwrap();
    channel.enable().unwrap(); // This fixture emits one lifecycle report during Enable.
    let mut request = channel.submit_level(&LEVEL).unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    channel.close().unwrap();
    assert!(!channel.is_open());
    session.close().unwrap();
    let pin = Pin::loaded();
    pin.release(3); // Fixture promise family 3 is not native LEVEL probe family 4.
    error(
        request.wait(5_000).unwrap_err(),
        ErrorKind::ProviderFailed,
        "deferred Instrumentation cleanup failed",
    );
    request.close().unwrap();
    wait_for_owner_release(PROBE_LEVEL);
    assert_eq!(
        stream.receive(0).unwrap(),
        InstrumentationReport {
            command_id: 0xe123_4567,
            ..REPORT
        }
    );
    assert_eq!(
        stream.receive(0).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    stream.close().unwrap();
    drop(pin);
    assert_eq!(count("channel_detach_failed"), 1);
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(count("library_unloaded"), 0);
    error(
        shutdown(0).unwrap_err(),
        ErrorKind::Timeout,
        "provider loader references are still outstanding (possibly retained)",
    );
}

pub(super) fn run(case: &str) {
    match case {
        "example" => {
            metadata_example::run(&provider()).unwrap();
            assert_eq!(count("instrumentation_registration_callback_returned"), 1);
            assert_eq!(count("instrumentation_send_callback_returned"), 1);
            assert_eq!(count("instrumentation_enabled"), 1);
            assert_eq!(count("instrumentation_level_sent"), 1);
            assert_eq!(count("library_unloaded"), 1);
        }
        "registration-refused" => registration_refused(),
        "rich-unload" => rich_survives_unload(),
        "held" => held(),
        "callback-close" => callback_close(false),
        "retained" => retained_detach(),
        scenario => fixture(scenario),
    }
}
