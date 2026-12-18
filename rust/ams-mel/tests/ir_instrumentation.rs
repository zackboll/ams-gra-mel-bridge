//! Public Instrumentation contracts against the compiled mock. Each case gets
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

#[path = "ir_instrumentation/buffer_registration.rs"]
mod buffer_registration;
#[path = "../../ams-mel-ir/examples/instrumentation_buffer_registration.rs"]
mod buffer_registration_example;
#[path = "ir_instrumentation/comms_metadata.rs"]
mod comms_metadata;
#[path = "../../ams-mel-ir/examples/instrumentation_comms_metadata.rs"]
mod comms_metadata_example;
#[path = "../../ams-mel-ir/examples/instrumentation_complete.rs"]
mod complete_example;
#[path = "../../ams-mel-ir/examples/instrumentation_complete_negative.rs"]
mod complete_negative_example;
#[path = "ir_instrumentation/disable.rs"]
mod disable;
#[path = "../../ams-mel-ir/examples/instrumentation_disable.rs"]
mod disable_example;
#[path = "../../ams-mel-ir/examples/instrumentation_foundation.rs"]
mod example;
#[path = "../../ams-mel-ir/examples/instrumentation_level.rs"]
mod level_example;
#[path = "ir_instrumentation/metadata.rs"]
mod metadata;
#[path = "../../ams-mel-ir/examples/instrumentation_metadata.rs"]
mod metadata_example;

const CASE: &str = "AMS_MEL_RUST_INSTRUMENTATION_CASE";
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
const LEVEL: InstrumentationLevelCommand = InstrumentationLevelCommand {
    command_id: 0xe123_4567,
    priority: InstrumentationPriority::Debug,
};
const LEVEL_RESULT: InstrumentationResult = InstrumentationResult::Completed {
    report: InstrumentationReport {
        command_id: 0xf123_4567,
        size: 0x89ab_cdef,
        timestamp_ns: -8_765_432_109,
        priority: InstrumentationPriority::Debug,
    },
};
// These two numbering domains are independent. They happen to agree for
// these completion-scale / instr-disable035-requests mock promise queues.
const MOCK_KEEPALIVE: u32 = 1;
const MOCK_COMMS: u32 = 2;
const MOCK_LEVEL: u32 = 4;
const PROBE_KEEPALIVE: u32 = 1;
const PROBE_COMMS: u32 = 2;
const PROBE_LEVEL: u32 = 4;

fn provider() -> PathBuf {
    env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../native/build-tests/test-providers")
        })
        .join("libmock_ir_provider.so")
}

fn config() -> InstrumentationConfig {
    let direct: ams_mel_ir::InstrumentationConfig = InstrumentationConfig::new(
        UciId::new(
            std::array::from_fn(|i| i as u8),
            "IR instrumentation channel",
        )
        .unwrap(),
        UciId::new(std::array::from_fn(|i| 0xf0 + i as u8), "test platform").unwrap(),
        ComponentLocation::new(1.25, -2.5, 3.75, "station-1", "mock-aircraft").unwrap(),
    );
    direct
}

fn open(session: &Session, config: &InstrumentationConfig) -> InstrumentationChannel {
    let owner: ams_mel_ir::InstrumentationChannel =
        session.open_instrumentation_channel(config).unwrap();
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
            channel_types: vec![ChannelType::Instrumentation],
            task_schedule_depth: 17,
            odc_available: true,
            nuc_available: true,
            metadata_capabilities: vec![
                MetadataCapability::ChannelCommsTestRep,
                MetadataCapability::InstrumentationReport,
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
    let session = Session::open(provider(), "instr-config", "").unwrap();
    let mut channel = open(&session, &config);
    let attached = channel.capabilities().unwrap();
    let mut closed = channel.channel_view().unwrap();
    let mut weak = channel.channel_view().unwrap();
    assert_eq!(closed.capabilities().unwrap(), attached);
    assert_eq!(weak.capabilities().unwrap(), attached);
    assert_eq!(count("channel_attached"), 1);
    for event in [
        "instrumentation_enabled",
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
    assert_eq!(count("instrumentation_disabled"), 0);
    channel.close().unwrap();
    error(
        channel.enable().unwrap_err(),
        ErrorKind::ProviderFailed,
        "IR Instrumentation channel is closed",
    );
    assert!(weak.is_open());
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
    assert_eq!(count("instrumentation_enabled"), 1);
    let enabled = channel.capabilities().unwrap();
    assert_eq!(enabled_view.capabilities().unwrap(), enabled);
    assert_eq!(enabled, attached);
    channel.close().unwrap();
    assert_eq!(count("instrumentation_disabled"), 1);
    assert_eq!(count("channel_detached"), 2);
    shutdown(5_000).unwrap(); // weak views do not hold loader obligations
    assert_eq!(count("library_unloaded"), 1);
    weak.close().unwrap();
    enabled_view.close().unwrap();
    assert_snapshot(attached);
    assert_snapshot(enabled);
}

unsafe extern "C" {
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
        .any(|c| c.channel_types.contains(&ChannelType::Instrumentation)));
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
    assert_eq!(count("instrumentation_channel_destroyed"), 1);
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
    let mut comms = view.submit_comms_test(IDS).unwrap(); // Attached
    error(
        view.send_keepalive().unwrap_err(),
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
    channel.enable().unwrap();
    let mut keepalive = view.send_keepalive().unwrap(); // Enabled
    pin.release(1);
    let first = keepalive.wait(5_000).unwrap_err();
    assert_eq!(first.kind(), &ErrorKind::ProviderException);
    assert_eq!(keepalive.wait(0).unwrap_err(), first);
    keepalive.close().unwrap();
    wait_for_owner_release(1);
    drop(pin);
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
}

fn retained_deferred_detach() {
    let session = Session::open(provider(), "instr-disable035-deferred-detach", "").unwrap();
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
    let session = Session::open(provider(), "instr-open-detach-fail", "").unwrap();
    error(
        session.open_instrumentation_channel(&config()).unwrap_err(),
        ErrorKind::ProviderFailed,
        "incompatible Instrumentation channel and detach failed",
    );
    session.close().unwrap();
    assert_eq!(count("channel_attached"), 1);
    assert_eq!(count("instrumentation_enabled"), 0);
    assert_eq!(count("channel_detach_failed"), 1);
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(count("library_unloaded"), 0);
    error(
        shutdown(0).unwrap_err(),
        ErrorKind::Timeout,
        "provider loader references are still outstanding (possibly retained)",
    );
}

fn native_failure(scenario: &str) {
    let session = Session::open(provider(), scenario, "").unwrap();
    match scenario {
        "instr-attach-null" | "instr-wrong-type" | "instr-capability-wrong" | "attach-throw" => {
            let (kind, diagnostic, detached) = match scenario {
                "instr-attach-null" => (ErrorKind::FactoryFailed, "attachChannel returned null", 0),
                "attach-throw" => (
                    ErrorKind::ProviderException,
                    "provider exception during Instrumentation open",
                    0,
                ),
                _ => (
                    ErrorKind::InitializationFailed,
                    "attached channel is not compatible Instrumentation",
                    1,
                ),
            };
            error(
                session.open_instrumentation_channel(&config()).unwrap_err(),
                kind,
                diagnostic,
            );
            assert_eq!(count("channel_detached"), detached);
            assert_eq!(count("instrumentation_enabled"), 0);
        }
        _ => {
            let mut channel = open(&session, &config());
            let mut view = channel.channel_view().unwrap();
            match scenario {
                "instr-enable-fail" | "instr-enable-throw" => {
                    let (kind, diagnostic) = if scenario == "instr-enable-fail" {
                        (
                            ErrorKind::ProviderFailed,
                            "Instrumentation enable failed; provider Return: 2",
                        )
                    } else {
                        (
                            ErrorKind::ProviderException,
                            "provider exception during Instrumentation enable",
                        )
                    };
                    error(channel.enable().unwrap_err(), kind, diagnostic);
                    error(
                        channel.enable().unwrap_err(),
                        ErrorKind::ProviderFailed,
                        "Instrumentation channel is not attachable",
                    );
                    assert_eq!(count("instrumentation_enabled"), 1);
                    assert!(channel.capabilities().is_err());
                    assert!(view.send_keepalive().is_err());
                    drop(channel);
                    assert_eq!(count("channel_detached"), 1);
                }
                "instr-disable035-close-retry" => {
                    channel.enable().unwrap();
                    error(
                        channel.close().unwrap_err(),
                        ErrorKind::ProviderFailed,
                        "Instrumentation detach failed; provider state retained",
                    );
                    assert!(channel.is_open());
                    assert_eq!(count("channel_detach_failed"), 1);
                    assert!(channel.enable().is_err());
                    error(
                        channel.close().unwrap_err(),
                        ErrorKind::ProviderFailed,
                        "Instrumentation disable failed",
                    );
                    assert!(!channel.is_open());
                    channel.close().unwrap();
                    drop(channel);
                    assert_eq!(count("channel_detached"), 1);
                    assert_eq!(count("channel_detach_failed"), 1);
                }
                "instr-disable035-fail" => {
                    channel.enable().unwrap();
                    // Disable fails during Drop, but detach still consumes the
                    // native owner. Finalization neither panics nor retries.
                    drop(channel);
                    assert_eq!(count("instrumentation_disabled"), 1);
                    assert_eq!(count("channel_detached"), 1);
                }
                "registration020-instrumentation-complete" => {
                    let mut buffer = session.open_host_buffer(16, -20).unwrap();
                    view.register_buffer(&mut buffer).unwrap();
                    error(
                        channel.close().unwrap_err(),
                        ErrorKind::ProviderFailed,
                        "Instrumentation Buffer registrations outstanding",
                    );
                    assert!(channel.is_open());
                    assert!(view.capabilities().is_ok());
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
                _ => unreachable!("unknown scenario {scenario}"),
            }
            view.close().unwrap();
        }
    }
    session.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
}

fn level_fixture(scenario: &str) -> usize {
    let session = Session::open(provider(), scenario, "").unwrap();
    let mut channel = open(&session, &config());
    let not_enabled = |channel: &mut InstrumentationChannel| {
        error(
            channel.submit_level(&LEVEL).unwrap_err(),
            ErrorKind::ProviderFailed,
            "Instrumentation channel is not enabled",
        );
        assert_eq!(count("instrumentation_level_sent"), 0);
    };
    not_enabled(&mut channel);
    assert_eq!(count("instrumentation_enabled"), 0);
    let sent = match scenario {
        "instr-enable-fail" | "instr-enable-throw" => {
            let expected = if scenario == "instr-enable-fail" {
                ErrorKind::ProviderFailed
            } else {
                ErrorKind::ProviderException
            };
            assert_eq!(channel.enable().unwrap_err().kind(), &expected);
            not_enabled(&mut channel);
            0
        }
        "instr-send-throw" => {
            channel.enable().unwrap();
            error(
                channel.submit_level(&LEVEL).unwrap_err(),
                ErrorKind::ProviderException,
                "mock Instrumentation send exception",
            );
            1
        }
        _ => {
            channel.enable().unwrap();
            let command: ams_mel_ir::InstrumentationLevelCommand =
                if scenario == "instr-normal-priority" {
                    InstrumentationLevelCommand {
                        command_id: 7,
                        priority: InstrumentationPriority::Normal,
                    }
                } else {
                    LEVEL
                };
            let mut request: ams_mel_ir::InstrumentationRequest =
                channel.submit_level(&command).unwrap();
            let first: Result<ams_mel_ir::InstrumentationResult, _> = request.wait(5_000);
            assert_eq!(request.wait(0), first);
            match scenario {
                "instr-rich" | "instr-normal-priority" => assert_eq!(first.unwrap(), LEVEL_RESULT),
                "instr-reject" => {
                    let description = format!("{}€{}", "x".repeat(510), "y".repeat(100));
                    assert_eq!(description.len(), 613);
                    assert_eq!(
                        first.unwrap(),
                        InstrumentationResult::Rejected {
                            code: MelErrorCode::InvalidState,
                            description
                        }
                    );
                }
                "instr-unknown-error" => error(
                    first.unwrap_err(),
                    ErrorKind::ProviderFailed,
                    "provider returned unknown MEL error code",
                ),
                "instr-null" => error(
                    first.unwrap_err(),
                    ErrorKind::ProviderFailed,
                    "provider returned null successful InstrumentationReport",
                ),
                "instr-invalid-priority" => error(
                    first.unwrap_err(),
                    ErrorKind::ProviderFailed,
                    "provider returned unknown Instrumentation Priority",
                ),
                "instr-future-throw" => error(
                    first.unwrap_err(),
                    ErrorKind::ProviderException,
                    "mock Instrumentation future exception",
                ),
                _ => panic!("unknown Instrumentation fixture: {scenario}"),
            }
            request.close().unwrap();
            1
        }
    };
    channel.close().unwrap();
    error(
        channel.submit_level(&LEVEL).unwrap_err(),
        ErrorKind::ProviderFailed,
        "IR Instrumentation channel is closed",
    );
    session.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
    sent
}

fn level_lifetime(observer_first: bool) {
    let session = Session::open(provider(), "completion-scale", "").unwrap();
    let mut channel = open(&session, &config());
    channel.enable().unwrap();
    let mut view = channel.channel_view().unwrap();
    let mut level = {
        let command = LEVEL;
        channel.submit_level(&command).unwrap()
    };
    let mut keepalive = view.send_keepalive().unwrap();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(comms.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    let mut level = if observer_first {
        drop(level);
        None
    } else {
        Some(level)
    };
    channel.close().unwrap();
    session.close().unwrap();
    view.close().unwrap();
    assert_eq!(count("channel_detached"), 0);
    assert_eq!(count("library_unloaded"), 0);
    let pin = Pin::loaded();
    pin.release(MOCK_COMMS);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    comms.close().unwrap();
    wait_for_owner_release(PROBE_COMMS);
    assert_eq!(keepalive.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    if let Some(level) = level.as_mut() {
        assert_eq!(level.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    }
    pin.release(MOCK_KEEPALIVE);
    assert_eq!(keepalive.wait(5_000).unwrap(), KEEPALIVE);
    keepalive.close().unwrap();
    wait_for_owner_release(PROBE_KEEPALIVE);
    // No public parent or other request can keep this attachment alive now.
    assert_eq!(count("channel_detached"), 0);
    drop(pin);
    let pin = Pin::loaded();
    pin.release(MOCK_LEVEL);
    if let Some(mut level) = level {
        assert_eq!(level.wait(5_000).unwrap(), LEVEL_RESULT);
        assert_eq!(level.wait(0).unwrap(), LEVEL_RESULT);
        level.close().unwrap();
    }
    wait_for_owner_release(PROBE_LEVEL);
    assert_eq!(count("channel_detached"), 1);
    drop(pin);
    // Final-owner notification alone is not evidence of worker retirement.
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
    assert_eq!(count("keepalive_sent"), 1);
    assert_eq!(count("comms_sent"), 1);
}

fn level_shared_admission() {
    let session = Session::open_with_options(
        provider(),
        "completion-scale",
        "",
        SessionOptions {
            max_async_requests: 1,
        },
    )
    .unwrap();
    let mut channel = open(&session, &config());
    channel.enable().unwrap();
    let mut view = channel.channel_view().unwrap();
    let pin = Pin::loaded();
    let mut comms = view.submit_comms_test(IDS).unwrap();
    error(
        channel.submit_level(&LEVEL).unwrap_err(),
        ErrorKind::ResourceExhausted,
        "async request limit reached",
    );
    assert_eq!(count("instrumentation_level_sent"), 0);
    pin.release(MOCK_COMMS);
    assert_eq!(comms.wait(5_000).unwrap(), COMMS);
    wait_for_owner_release(PROBE_COMMS);
    // The completed observer itself does not consume an admission permit.
    let request = channel.submit_level(&LEVEL).unwrap();
    request.close().unwrap(); // Closing a pending observer does not free the permit.
    error(
        view.send_keepalive().unwrap_err(),
        ErrorKind::ResourceExhausted,
        "async request limit reached",
    );
    assert_eq!(count("keepalive_sent"), 0);
    pin.release(MOCK_LEVEL);
    wait_for_owner_release(PROBE_LEVEL);
    let mut keepalive = view.send_keepalive().unwrap();
    pin.release(MOCK_KEEPALIVE);
    assert_eq!(keepalive.wait(5_000).unwrap(), KEEPALIVE);
    keepalive.close().unwrap();
    comms.close().unwrap();
    view.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    drop(pin);
    shutdown(5_000).unwrap();
    assert_eq!(count("library_unloaded"), 1);
}

fn level_retained_detach() {
    let session = Session::open(
        provider(),
        "common-meta-instrumentation-deferred-detach",
        "",
    )
    .unwrap();
    let mut channel = open(&session, &config());
    channel.enable().unwrap();
    let mut request = channel.submit_level(&LEVEL).unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    channel.close().unwrap();
    session.close().unwrap();
    let pin = Pin::loaded();
    pin.release(3); // This fixture's promise queue is 3; native probe is still 4.
    error(
        request.wait(5_000).unwrap_err(),
        ErrorKind::ProviderFailed,
        "deferred Instrumentation cleanup failed",
    );
    request.close().unwrap();
    wait_for_owner_release(PROBE_LEVEL);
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

#[test]
#[ignore = "subprocess entry; exercised by the public qualification tests"]
fn child() {
    let case = env::var(CASE).unwrap();
    if case == "complete-positive" || case == "complete-negative" {
        if case == "complete-positive" {
            complete_example::run(&provider()).unwrap();
        } else {
            complete_negative_example::run(&provider()).unwrap();
            // Neither duplicate attempts nor observer Close replay registration.
            // The second typed registration belongs to the unaffected family
            // on the separate refusal fixture.
            assert_eq!(count("instrumentation_callback_registered"), 2);
            assert_eq!(count("common_comms_registration"), 2);
            assert_eq!(count("application_register_entered"), 1);
            assert_eq!(count("application_unregister_entered"), 1);
        }
        println!("INSTRUMENTATION_CHILD_COMPLETE {case}");
        return;
    }
    if let Some(scenario) = case.strip_prefix("buffer-") {
        buffer_registration::run(scenario);
        println!("INSTRUMENTATION_CHILD_COMPLETE {case}");
        return;
    }
    if let Some(scenario) = case.strip_prefix("comms-metadata-") {
        comms_metadata::run(scenario);
        println!("INSTRUMENTATION_CHILD_COMPLETE {case}");
        return;
    }
    if let Some(disable_case) = case.strip_prefix("disable-") {
        disable::run(disable_case);
        assert_eq!(count("common_comms_registration"), 0);
        println!("INSTRUMENTATION_CHILD_COMPLETE {case}");
        return;
    }
    if let Some(case) = case.strip_prefix("metadata-") {
        metadata::run(case);
        assert_eq!(count("common_comms_registration"), 0);
        println!("INSTRUMENTATION_CHILD_COMPLETE metadata-{case}");
        return;
    }
    let sent = match case.as_str() {
        "level-example" => {
            level_example::run(&provider()).unwrap();
            1
        }
        "level-held-parent-first" => {
            level_lifetime(false);
            1
        }
        "level-held-observer-first" => {
            level_lifetime(true);
            1
        }
        "level-admission" => {
            level_shared_admission();
            1
        }
        "level-retained" => {
            level_retained_detach();
            1
        }
        scenario if scenario.starts_with("level:") => level_fixture(&scenario[6..]),
        _ => {
            match case.as_str() {
                "foundation" => foundation(),
                "held-parent-first" => held(false),
                "held-observer-first" => held(true),
                "future-failure-and-admission" => future_failure_and_admission(),
                "provider-rejections" => provider_rejections(),
                "retained-deferred-detach" => retained_deferred_detach(),
                "retained-attach-rollback" => retained_attach_rollback(),
                "example" => example::run(&provider()).unwrap(),
                scenario => native_failure(scenario),
            }
            0
        }
    };
    assert_eq!(count("instrumentation_level_sent"), sent);
    for event in [
        "instrumentation_callback_registered",
        "common_comms_registration",
    ] {
        assert_eq!(count(event), 0, "{event}");
    }
    println!("INSTRUMENTATION_CHILD_COMPLETE {case}");
}

fn check_child(case: &str) {
    let directory = env::temp_dir().join(format!(
        "ams-rust-instrumentation-{}-{case}",
        std::process::id()
    ));
    fs::create_dir(&directory).unwrap();
    let log = directory.join("lifetime.log");
    let stdout = directory.join("stdout");
    let stderr = directory.join("stderr");
    fs::File::create(&log).unwrap();
    let mut child = Command::new(env::current_exe().unwrap())
        .args(["--ignored", "--exact", "child", "--nocapture"])
        .env(CASE, case)
        .env(LOG, &log)
        .env("AMS_MEL_TEST_INSTRUMENTATION_HOLD", &directory)
        .env_remove("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_BARRIER")
        .envs(
            (matches!(case, "metadata-callback-close" | "disable-callback-close")).then(|| {
                (
                    "AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_BARRIER",
                    directory.join("callback"),
                )
            }),
        )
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
            && stdout.contains(&format!("INSTRUMENTATION_CHILD_COMPLETE {case}")),
        "{case}: {status:?} (None means watchdog expiry)\n{stdout}\n{}\n{}\nlogs: {directory:?}",
        fs::read_to_string(stderr).unwrap(),
        fs::read_to_string(&log).unwrap()
    );
    fs::remove_dir_all(directory).unwrap();
}

#[test]
fn configuration_and_owner_lifecycle() {
    assert_eq!(
        UciId::new([0; 16], "bad\0label").unwrap_err().kind(),
        &ErrorKind::InvalidArgument
    );
    assert_eq!(
        ComponentLocation::new(0.0, 0.0, 0.0, "key", "bad\0system")
            .unwrap_err()
            .kind(),
        &ErrorKind::InvalidArgument
    );
    check_child("foundation");
}

#[test]
fn complete_public_workflow() {
    check_child("complete-positive");
}

#[test]
fn complete_public_failure_boundaries() {
    check_child("complete-negative");
}

#[test]
fn attachment_and_close_failures() {
    for case in [
        "instr-attach-null",
        "instr-wrong-type",
        "instr-capability-wrong",
        "attach-throw",
        "instr-enable-fail",
        "instr-enable-throw",
        "instr-disable035-close-retry",
        "instr-disable035-fail",
        "registration020-instrumentation-complete",
    ] {
        check_child(case);
    }
}

#[test]
fn common_requests_and_deferred_teardown() {
    for case in [
        "held-parent-first",
        "held-observer-first",
        "future-failure-and-admission",
        "provider-rejections",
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
    check_child("retained-deferred-detach");
    check_child("retained-attach-rollback");
}

#[test]
fn level_payload_admission_and_provider_errors() {
    for fixture in [
        "instr-rich",
        "instr-normal-priority",
        "instr-reject",
        "instr-unknown-error",
        "instr-null",
        "instr-invalid-priority",
        "instr-send-throw",
        "instr-future-throw",
        "instr-enable-fail",
        "instr-enable-throw",
    ] {
        check_child(&format!("level:{fixture}"));
    }
}

#[test]
fn level_observer_lifetime_and_shared_admission() {
    for case in [
        "level-held-parent-first",
        "level-held-observer-first",
        "level-admission",
    ] {
        check_child(case);
    }
}

#[test]
fn level_public_example() {
    check_child("level-example");
}

#[test]
fn level_intentionally_retained_graph_prevents_shutdown() {
    check_child("level-retained");
}

#[test]
fn metadata_fifo_and_registration() {
    for case in [
        "metadata-instr-overflow",
        "metadata-instr-callback-null",
        "metadata-instr-callback-invalid-priority",
        "metadata-instr-callback-allocation",
        "metadata-registration-refused",
    ] {
        check_child(case);
    }
}

#[test]
fn metadata_request_and_callback_lifetime() {
    check_child("metadata-held");
    check_child("metadata-callback-close");
    check_child("metadata-rich-unload");
}

#[test]
fn metadata_public_example() {
    check_child("metadata-example");
}

#[test]
fn metadata_retained_detach_prevents_shutdown() {
    check_child("metadata-retained");
}
