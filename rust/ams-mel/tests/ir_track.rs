//! Public Track contracts against the compiled mock. Each case gets
//! its own loader/worker state and may independently fence process shutdown.
use ams_mel::*;
use std::{
    env,
    ffi::{c_char, c_void, CString},
    fs,
    path::{Path, PathBuf},
    process::{Command, Stdio},
    thread,
    time::{Duration, Instant},
};

#[path = "ir_track/buffer_registration.rs"]
mod buffer_registration;
#[path = "ir_track/comms_metadata.rs"]
mod comms_metadata;
#[path = "ir_track/detach.rs"]
mod detach;
#[path = "ir_track/disable.rs"]
mod disable;
#[path = "../../ams-mel-ir/examples/track_foundation.rs"]
mod example;
#[path = "ir_track/metadata.rs"]
mod metadata;

const CASE: &str = "AMS_MEL_RUST_TRACK_CASE";
const LOG: &str = "AMS_MEL_TEST_LIFETIME_LOG";
const IDS: CommsTestRequest = CommsTestRequest {
    command_id: 0x8000_0001,
    channel_id: 0xf000_0002,
    request_id: 0xe000_0003,
};
const KEEPALIVE: ReturnResult = ReturnResult::Completed {
    value: CommandReturn::Success,
};
const COMMS: CommsTestResult = CommsTestResult::Completed {
    report: CommsTestReport {
        command_id: IDS.command_id,
        request_id: IDS.request_id,
    },
};

fn provider() -> PathBuf {
    env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../native/build-tests/test-providers")
        })
        .join("libmock_ir_provider.so")
}

fn config() -> TrackConfig {
    let direct: ams_mel_ir::TrackConfig = TrackConfig::new(
        UciId::new(std::array::from_fn(|i| i as u8), "IR track channel").unwrap(),
        UciId::new(std::array::from_fn(|i| 0xf0 + i as u8), "test platform").unwrap(),
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock-aircraft").unwrap(),
    );
    direct
}

fn open(session: &Session, config: &TrackConfig) -> TrackChannel {
    let owner: ams_mel_ir::TrackChannel = session.open_track_channel(config).unwrap();
    owner
}

fn count(event: &str) -> usize {
    fs::read_to_string(env::var_os(LOG).unwrap())
        .unwrap()
        .lines()
        .filter(|line| *line == event)
        .count()
}

fn error(actual: Error, kind: ErrorKind, diagnostic: &str) {
    assert_eq!(actual.kind(), &kind, "{actual:?}");
    assert_eq!(actual.diagnostic(), Some(diagnostic));
}

fn assert_snapshot(cap: ChannelCapability) {
    let expected_id =
        |seed: u8, label| UciId::new(std::array::from_fn(|i| seed + 7 * i as u8), label).unwrap();
    let band = |kind, min_wavelength_m, max_wavelength_m| BandInfo {
        kind,
        min_wavelength_m,
        max_wavelength_m,
    };
    assert_eq!(
        cap,
        ChannelCapability {
            channel_id: expected_id(0x11, "channel-α"),
            platform_id: expected_id(0x31, "platform-€"),
            sensor_location: ComponentLocation::new(1.25, -2.5, 3.75, "sensor-key", "system-β")
                .unwrap(),
            height: 1080,
            width: 1920,
            bit_depth: 12,
            row_pitch: 4096,
            buffer_size: 8_388_608,
            image_size: 4_147_200,
            number_of_bands: 3,
            pixel_format: PixelFormat::Rgb,
            sensor_types: vec![SensorType::GimbalHorizontal, SensorType::StepStare],
            channel_types: vec![ChannelType::IrstTrack],
            task_schedule_depth: 17,
            odc_available: true,
            nuc_available: true,
            metadata_capabilities: vec![
                MetadataCapability::IrstTrackReport,
                MetadataCapability::ChannelCommsTestRep,
            ],
            image_bands: vec![
                ImageBand {
                    band_index: 2,
                    bands: vec![
                        band(BandType::IrLongwave, 8.0e-6, 12.0e-6),
                        band(BandType::IrMidwave, 3.0e-6, 5.0e-6)
                    ]
                },
                ImageBand {
                    band_index: 9,
                    bands: vec![band(BandType::VisibleRed, 620.0e-9, 750.0e-9)]
                },
            ],
            nav_frames: vec![CoordinateSystem::NedSensor, CoordinateSystem::Ecef],
        }
    );
}

fn foundation() {
    let config = config().clone();
    assert_eq!(count("channel_attached"), 0);
    let session = Session::open(provider(), "track-config", "").unwrap();
    let mut channel = open(&session, &config);
    let attached = channel.capabilities().unwrap();
    let mut closed = channel.channel_view().unwrap();
    let mut weak = channel.channel_view().unwrap();
    assert_eq!(closed.capabilities().unwrap(), attached);
    assert_eq!(weak.capabilities().unwrap(), attached);
    assert_eq!(count("channel_attached"), 1);
    for event in [
        "track_enabled",
        "application_register_entered",
        "keepalive_sent",
        "comms_sent",
    ] {
        assert_eq!(count(event), 0, "{event}");
    }
    closed.close().unwrap();
    assert!(!closed.is_open());
    assert!(closed
        .capabilities()
        .unwrap_err()
        .diagnostic()
        .unwrap()
        .contains("closed channel view"));
    assert!(channel.is_open());
    channel.close().unwrap();
    assert!(!channel.is_open());
    assert_eq!(count("track_disabled"), 0);
    channel.close().unwrap();
    error(
        channel.enable().unwrap_err(),
        ErrorKind::ProviderFailed,
        "IR Track channel is closed",
    );
    assert!(weak.is_open());
    assert!(weak.send_keepalive().is_err());
    assert!(weak.submit_comms_test(IDS).is_err());
    assert_eq!(count("keepalive_sent"), 0);
    assert_eq!(count("comms_sent"), 0);
    error(
        weak.capabilities().unwrap_err(),
        ErrorKind::ProviderFailed,
        "common channel is no longer available",
    );

    let mut channel = open(&session, &config);
    let mut enabled_view = channel.channel_view().unwrap();
    session.close().unwrap();
    channel.enable().unwrap();
    channel.enable().unwrap();
    assert_eq!(count("track_enabled"), 1);
    let enabled = channel.capabilities().unwrap();
    assert_eq!(enabled_view.capabilities().unwrap(), enabled);
    assert_eq!(enabled, attached);
    channel.close().unwrap();
    assert_eq!(count("track_disabled"), 1);
    assert_eq!(count("channel_detached"), 2);
    shutdown(5_000).unwrap(); // weak views do not hold loader obligations
    assert_eq!(count("library_unloaded"), 1);
    weak.close().unwrap();
    enabled_view.close().unwrap();
    assert_snapshot(attached);
    assert_snapshot(enabled);
}

unsafe extern "C" {
    fn _exit(status: i32) -> !;
    fn dlopen(path: *const c_char, flags: i32) -> *mut c_void;
    fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void;
    fn dlclose(handle: *mut c_void) -> i32;
    fn ams_mel_test_completion_owner_notify(
        family: u32,
        operation: u32,
        target: u64,
        out: *mut u64,
    ) -> i32;
}

struct Pin(*mut c_void);
impl Pin {
    fn loaded() -> Self {
        let path = CString::new(provider().as_os_str().as_encoded_bytes()).unwrap();
        // SAFETY: NUL-terminated path; Linux RTLD_NOW | RTLD_NOLOAD cannot load a new DSO.
        let handle = unsafe { dlopen(path.as_ptr(), 2 | 4) };
        assert!(!handle.is_null(), "provider must still be loaded");
        Self(handle)
    }

    fn release(&self, family: u32) {
        // SAFETY: live test-only loader reference and verified mock-only signature.
        unsafe {
            let symbol = dlsym(self.0, c"mock_completion_release_family".as_ptr());
            assert!(!symbol.is_null());
            let release: unsafe extern "C" fn(u32, u32) -> i32 = std::mem::transmute(symbol);
            assert_eq!(release(family, 1), 1);
        }
    }

    fn configure_completions(&self, operation: u32, amount: u64) {
        // SAFETY: live test-only loader reference and verified mock-only signature.
        unsafe {
            let symbol = dlsym(self.0, c"mock_completion_gate".as_ptr());
            assert!(!symbol.is_null());
            let gate: unsafe extern "C" fn(u32, u64, *mut u64, *mut u64) -> i32 =
                std::mem::transmute(symbol);
            assert_eq!(
                gate(
                    operation,
                    amount,
                    std::ptr::null_mut(),
                    std::ptr::null_mut()
                ),
                1
            );
        }
    }
}
impl Drop for Pin {
    fn drop(&mut self) {
        // SAFETY: balances only the test's own loader reference.
        assert_eq!(unsafe { dlclose(self.0) }, 0);
    }
}

fn wait_for_owner_release(family: u32) {
    let mut observed = 0;
    // SAFETY: operation 0 drains all final-owner notifications for this family,
    // including those already published before this wait started.
    assert_eq!(
        unsafe { ams_mel_test_completion_owner_notify(family, 0, 0, &mut observed) },
        1
    );
    assert!(observed >= 1);
}

fn held(observer_first: bool) {
    let session = Session::open(provider(), "comms-high-held", "").unwrap();
    assert!(!session
        .capabilities()
        .unwrap()
        .iter()
        .any(|c| c.channel_types.contains(&ChannelType::IrstTrack)));
    // No redundant Control-advertisement gate. First send is Attached.
    let mut channel = open(&session, &config());
    let mut a = channel.channel_view().unwrap();
    let mut b = channel.channel_view().unwrap();
    let mut keepalive = a.send_keepalive().unwrap();
    channel.enable().unwrap();
    let mut comms = b.submit_comms_test(IDS).unwrap();
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    let keepalive = if observer_first {
        keepalive.close().unwrap();
        None
    } else {
        Some(keepalive)
    };
    a.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(count("library_unloaded"), 0);
    assert_eq!(
        b.send_keepalive().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    // Acquire the non-loading pin only after all strong public parents close.
    let pin = Pin::loaded();
    pin.release(2);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    assert_eq!(comms.wait(0).unwrap(), COMMS);
    comms.close().unwrap();
    wait_for_owner_release(2);
    assert_eq!(count("channel_detached"), 0); // KeepAlive is independently held
    pin.release(1);
    if let Some(mut keepalive) = keepalive {
        assert_eq!(keepalive.wait(5_000).unwrap(), KEEPALIVE);
        assert_eq!(keepalive.wait(0).unwrap(), KEEPALIVE);
        keepalive.close().unwrap();
    }
    wait_for_owner_release(1);
    assert_eq!(count("channel_detached"), 1);
    assert_eq!(count("track_channel_destroyed"), 1);
    assert_eq!(count("library_unloaded"), 0); // test pin still owns one loader reference
    drop(pin);
    // The final-owner notification above is not a worker join.
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
    error(
        b.capabilities().unwrap_err(),
        ErrorKind::ProviderFailed,
        "common channel is no longer available",
    );
    b.close().unwrap();
    assert_eq!(count("keepalive_sent"), 1);
    assert_eq!(count("comms_sent"), 1);
}

fn future_failure_and_admission() {
    let session = Session::open_with_options(
        provider(),
        "comms-high-held",
        "",
        SessionOptions {
            max_async_requests: 1,
        },
    )
    .unwrap();
    let mut channel = open(&session, &config());
    let mut view = channel.channel_view().unwrap();
    let pin = Pin::loaded();
    pin.configure_completions(3, 0); // both futures will deliver provider exceptions
    let mut other = open(&session, &config());
    let mut other_view = other.channel_view().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap(); // Attached
    error(
        other_view.send_keepalive().unwrap_err(),
        ErrorKind::ResourceExhausted,
        "async request limit reached",
    );
    assert_eq!(count("keepalive_sent"), 0);
    pin.release(2);
    let first = comms.wait(5_000).unwrap_err();
    assert_eq!(first.kind(), &ErrorKind::ProviderException);
    assert_eq!(comms.wait(0).unwrap_err(), first);
    comms.close().unwrap();
    wait_for_owner_release(2);
    other.enable().unwrap();
    let mut keepalive = other_view.send_keepalive().unwrap(); // Enabled
    assert_eq!(
        view.submit_comms_test(IDS).unwrap_err().kind(),
        &ErrorKind::ResourceExhausted
    );
    assert_eq!(count("comms_sent"), 1);
    pin.release(1);
    let first = keepalive.wait(5_000).unwrap_err();
    assert_eq!(first.kind(), &ErrorKind::ProviderException);
    assert_eq!(keepalive.wait(0).unwrap_err(), first);
    keepalive.close().unwrap();
    wait_for_owner_release(1);
    drop(pin);
    other_view.close().unwrap();
    other.close().unwrap();
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
}

fn retained_deferred_detach() {
    let session = Session::open(provider(), "track-disable038-deferred-detach", "").unwrap();
    let mut channel = open(&session, &config());
    let mut view = channel.channel_view().unwrap();
    let mut request = view.send_keepalive().unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    channel.close().unwrap();
    session.close().unwrap();
    view.close().unwrap();
    let pin = Pin::loaded();
    pin.release(1);
    assert_eq!(
        request.wait(5_000).unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    request.close().unwrap();
    wait_for_owner_release(1);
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

fn provider_rejections() {
    let session = Session::open(provider(), "comms-high-held", "").unwrap();
    let mut channel = open(&session, &config());
    let mut view = channel.channel_view().unwrap();
    let pin = Pin::loaded();
    pin.configure_completions(4, (1 << 1) | (1 << 2));
    let mut keepalive = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(1);
    let keepalive_result = ReturnResult::Rejected {
        code: MelErrorCode::InsufficientResources,
        description: "provider resource rejection".into(),
    };
    assert_eq!(keepalive.wait(5_000).unwrap(), keepalive_result);
    assert_eq!(keepalive.wait(0).unwrap(), keepalive_result);
    keepalive.close().unwrap();
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    pin.release(2);
    let comms_result = CommsTestResult::Rejected {
        code: MelErrorCode::InsufficientResources,
        description: "provider resource rejection".into(),
    };
    assert_eq!(comms.wait(5_000).unwrap(), comms_result);
    assert_eq!(comms.wait(0).unwrap(), comms_result);
    comms.close().unwrap();
    drop(pin);
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
}

fn retained_attach_rollback() {
    let session = Session::open(provider(), "track-open-detach-fail", "").unwrap();
    error(
        session.open_track_channel(&config()).unwrap_err(),
        ErrorKind::ProviderFailed,
        "incompatible Track channel and detach failed",
    );
    session.close().unwrap();
    assert_eq!(count("channel_attached"), 1);
    assert_eq!(count("track_enabled"), 0);
    assert_eq!(count("channel_detach_failed"), 1);
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(count("library_unloaded"), 0);
    error(
        shutdown(0).unwrap_err(),
        ErrorKind::Timeout,
        "provider loader references are still outstanding (possibly retained)",
    );
}

fn attachment_failure(case: &str) {
    let session = Session::open(provider(), case, "").unwrap();
    let (kind, message, detached) = match case {
        "track-attach-null" => (ErrorKind::FactoryFailed, "attachChannel returned null", 0),
        "attach-throw" => (
            ErrorKind::ProviderException,
            "provider exception during Track open",
            0,
        ),
        "track-wrong-concrete" => (
            ErrorKind::InitializationFailed,
            "attached channel is not a TrackChannel",
            1,
        ),
        "track-capability-wrong" => (
            ErrorKind::InitializationFailed,
            "Track capability omits IRSTTrack",
            1,
        ),
        "track-capability-throw" => (
            ErrorKind::InitializationFailed,
            "provider exception during Track open",
            1,
        ),
        _ => unreachable!(),
    };
    let config = config();
    for n in 1..=2 {
        error(
            session.open_track_channel(&config).unwrap_err(),
            kind.clone(),
            message,
        );
        assert_eq!(count("channel_attached"), n);
        assert_eq!(count("channel_detached"), n * detached);
        assert_eq!(count("track_enabled"), 0);
    }
    session.close().unwrap();
    shutdown(10_000).unwrap();
}

fn lifecycle_failure(case: &str) {
    let session = Session::open(provider(), case, "").unwrap();
    let mut channel = open(&session, &config());
    let mut view = channel.channel_view().unwrap();
    match case {
        "track-enable-fail" | "track-enable-throw" => {
            let (kind, diagnostic) = if case == "track-enable-fail" {
                (
                    ErrorKind::ProviderFailed,
                    "Track enable failed; provider Return: 2",
                )
            } else {
                (
                    ErrorKind::ProviderException,
                    "provider exception during Track enable",
                )
            };
            error(channel.enable().unwrap_err(), kind, diagnostic);
            error(
                channel.enable().unwrap_err(),
                ErrorKind::ProviderFailed,
                "Track channel is not attached",
            );
            assert_eq!(count("track_enabled"), 1);
            assert!(channel.capabilities().is_err());
            assert!(view.capabilities().is_err());
            assert!(view.send_keepalive().is_err());
            drop(channel);
            assert_eq!(count("track_disabled"), 1);
        }
        "track-disable-fail" | "track-detach-fail" | "track-disable038-close-retry" => {
            channel.enable().unwrap();
            if case != "track-disable-fail" {
                error(
                    channel.close().unwrap_err(),
                    ErrorKind::ProviderFailed,
                    "Track detach failed; provider state retained",
                );
                assert!(channel.is_open());
                assert_eq!(count("channel_detach_failed"), 1);
                assert_eq!(count("channel_detached"), 0);
                assert!(channel.enable().is_err());
                assert!(channel.capabilities().is_err());
                assert!(view.submit_comms_test(IDS).is_err());
            }
            if case == "track-detach-fail" {
                channel.close().unwrap();
            } else {
                error(
                    channel.close().unwrap_err(),
                    ErrorKind::ProviderFailed,
                    "Track disable failed",
                );
            }
            assert!(!channel.is_open());
            channel.close().unwrap();
        }
        "registration020-normal" => {
            let mut buffer = session.open_host_buffer(16, -20).unwrap();
            view.register_buffer(&mut buffer).unwrap();
            error(
                channel.close().unwrap_err(),
                ErrorKind::ProviderFailed,
                "Track Buffer registrations outstanding",
            );
            assert!(channel.is_open());
            assert_eq!(
                view.capabilities().unwrap(),
                channel.capabilities().unwrap()
            );
            assert_eq!(count("channel_detached"), 0);
            view.unregister_buffer(&mut buffer).unwrap();
            buffer.close().unwrap();
            channel.close().unwrap();
        }
        "keepalive-send-throw" => {
            error(
                view.send_keepalive().unwrap_err(),
                ErrorKind::ProviderException,
                "mock keepalive send exception",
            );
            channel.close().unwrap();
        }
        "comms-send-throw" => {
            error(
                view.submit_comms_test(IDS).unwrap_err(),
                ErrorKind::ProviderException,
                "mock comms send exception",
            );
            channel.close().unwrap();
        }
        _ => unreachable!(),
    }
    view.close().unwrap();
    session.close().unwrap();
    shutdown(10_000).unwrap();
    assert_eq!(count("channel_detached"), 1);
    assert_eq!(count("library_unloaded"), 1);
}

#[test]
#[ignore = "subprocess entry; each parent checks the completion marker"]
fn child() {
    let case = env::var(CASE).unwrap();
    match case.as_str() {
        "foundation" => foundation(),
        "example" => example::run(&provider()).unwrap(),
        "held-parent-first" => held(false),
        "held-observer-first" => held(true),
        "admission" => future_failure_and_admission(),
        "rejections" => provider_rejections(),
        "retained-rollback" => retained_attach_rollback(),
        "retained-deferred" => retained_deferred_detach(),
        _ if case.starts_with("typed-detach-") || case.starts_with("retained-typed-detach-") => {
            detach::run(&case)
        }
        _ if case.starts_with("track-metadata-") => metadata::run(&case),
        _ if case.starts_with("comms-metadata-") || case == "retained-comms-metadata" => {
            comms_metadata::run(&case)
        }
        _ if case.starts_with("buffer-") || case.starts_with("retained-buffer-") => {
            buffer_registration::run(&case)
        }
        _ if case.starts_with("disable-") || case.starts_with("retained-disable-") => {
            disable::run(&case)
        }
        "track-attach-null"
        | "attach-throw"
        | "track-wrong-concrete"
        | "track-capability-wrong"
        | "track-capability-throw" => attachment_failure(&case),
        _ => lifecycle_failure(&case),
    }
    for event in [
        "track_system_track_data_response_sent",
        "track_data_update_sent",
    ] {
        assert_eq!(count(event), 0, "{event}");
    }
    if !case.starts_with("track-metadata-") && case != "typed-detach-metadata" {
        for event in metadata::REGISTRATIONS {
            assert_eq!(count(event), 0, "{event}");
        }
    }
    if !case.starts_with("comms-metadata-")
        && case != "retained-comms-metadata"
        && case != "track-metadata-independent"
    {
        assert_eq!(count("common_comms_registration"), 0);
    }
    println!("TRACK_CHILD_COMPLETE {case}");
    if case.starts_with("retained-") {
        // No retirement fence: do not run process finalizers against a retained graph.
        std::io::Write::flush(&mut std::io::stdout()).unwrap();
        // SAFETY: only this isolated child exits; the parent owns the fixture.
        unsafe { _exit(0) }
    }
}

fn check_child(case: &str) {
    let directory = env::temp_dir().join(format!("ams-rust-track-{}-{case}", std::process::id()));
    fs::create_dir(&directory).unwrap();
    let log = directory.join("lifetime.log");
    let stdout = directory.join("stdout");
    let stderr = directory.join("stderr");
    fs::File::create(&log).unwrap();
    let mut child = Command::new(env::current_exe().unwrap())
        .args(["--ignored", "--exact", "child", "--nocapture"])
        .env(CASE, case)
        .env(LOG, &log)
        .stdout(Stdio::from(fs::File::create(&stdout).unwrap()))
        .stderr(Stdio::from(fs::File::create(&stderr).unwrap()))
        .spawn()
        .unwrap();
    let deadline = Instant::now() + Duration::from_secs(25);
    let status = loop {
        if let Some(status) = child.try_wait().unwrap() {
            break Some(status);
        }
        if Instant::now() >= deadline {
            let _ = child.kill();
            child.wait().unwrap();
            break None;
        }
        thread::park_timeout(Duration::from_millis(10));
    };
    let stdout = fs::read_to_string(stdout).unwrap();
    assert!(
        status.is_some_and(|status| status.success())
            && stdout.contains(&format!("TRACK_CHILD_COMPLETE {case}")),
        "{case}: {status:?} (None means watchdog expiry)\n{stdout}\n{}\n{}\nlogs: {directory:?}",
        fs::read_to_string(stderr).unwrap(),
        fs::read_to_string(&log).unwrap()
    );
    fs::remove_dir_all(directory).unwrap();
}

#[test]
fn configuration_and_owner_lifecycle() {
    check_child("foundation");
}

#[test]
fn attachment_and_close_failures() {
    for case in [
        "track-attach-null",
        "attach-throw",
        "track-wrong-concrete",
        "track-capability-wrong",
        "track-capability-throw",
        "track-enable-fail",
        "track-enable-throw",
        "track-disable-fail",
        "track-detach-fail",
        "track-disable038-close-retry",
        "registration020-normal",
    ] {
        check_child(case);
    }
}

#[test]
fn common_requests_and_deferred_teardown() {
    for case in [
        "held-parent-first",
        "held-observer-first",
        "admission",
        "rejections",
        "keepalive-send-throw",
        "comms-send-throw",
    ] {
        check_child(case);
    }
}

#[test]
fn public_example() {
    check_child("example");
}

#[test]
fn intentionally_retained_graph_prevents_shutdown() {
    check_child("retained-rollback");
    check_child("retained-deferred");
}
