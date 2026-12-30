//! Isolated compiled-mock profiles; only mock synchronization uses FFI.
use ams_mel::*;
use std::{
    env,
    ffi::{c_char, c_ulong, c_void, CStr, CString},
    fs,
    path::{Path, PathBuf},
    process::{Command, Stdio},
    thread,
    time::{Duration, Instant},
};
use DetachAttempt::{NotAttempted, Pending, ProviderException, Returned};

#[path = "../../ams-mel-ir/examples/image_stacked_detach.rs"]
mod example;

const CASE: &str = "AMS_MEL_RUST_IMAGE_STACKED_DETACH_CASE";
const LOG: &str = "AMS_MEL_TEST_LIFETIME_LOG";
const WAIT: u32 = 10_000;

const fn snapshot(
    disposition: CloseDisposition,
    attempt: DetachAttempt,
    cleanup: DetachCleanup,
    disable_failed: bool,
) -> DetachResult {
    DetachResult {
        disposition,
        attempt,
        cleanup,
        disable_failed,
    }
}

const ABSENT: DetachResult = snapshot(
    CloseDisposition::Absent,
    NotAttempted,
    DetachCleanup::NotObserved,
    false,
);
const REJECTED: DetachResult = snapshot(
    CloseDisposition::Rejected,
    NotAttempted,
    DetachCleanup::NotObserved,
    false,
);
const PENDING: DetachResult = snapshot(
    CloseDisposition::Consumed,
    Pending,
    DetachCleanup::Pending,
    false,
);
const UNAVAILABLE: DetachResult = snapshot(
    CloseDisposition::Unknown,
    DetachAttempt::Unavailable,
    DetachCleanup::NotObserved,
    false,
);
const DETACHED: DetachResult = snapshot(
    CloseDisposition::Consumed,
    Returned(0),
    DetachCleanup::Succeeded,
    false,
);

fn immediate(pair: (DetachResult, DetachObservation), expected: DetachResult) {
    let (result, observer) = pair;
    assert_eq!(result, expected);
    assert!(!observer.is_open());
    assert_eq!(observer.poll().unwrap(), UNAVAILABLE);
}

fn provider() -> PathBuf {
    env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../native/build-tests/test-providers")
        })
        .join("libmock_ir_provider.so")
}

fn ids() -> (UciId, UciId, ComponentLocation) {
    (
        UciId::new([1; 16], "image").unwrap(),
        UciId::new([2; 16], "platform").unwrap(),
        ComponentLocation::new(0.0, 0.0, 0.0, "sensor", "platform").unwrap(),
    )
}

fn image(session: &Session, acquisition: bool) -> ImageStream {
    let (id, platform, sensor) = ids();
    if acquisition {
        session
            .open_image_stream(&ImageConfig::with_limits(id, platform, sensor, 3, 64, 4).unwrap())
            .unwrap()
    } else {
        session
            .open_image_control(&ImageControlConfig::new(id, platform, sensor))
            .unwrap()
    }
}

fn events() -> String {
    fs::read_to_string(env::var_os(LOG).unwrap()).unwrap()
}

fn count(event: &str, expected: usize) {
    let log = events();
    assert_eq!(
        log.lines().filter(|line| *line == event).count(),
        expected,
        "{event}:\n{log}"
    );
}

fn finished(retained: bool) {
    let result = shutdown(if retained { 5 } else { WAIT });
    if retained {
        assert_eq!(result.unwrap_err().kind(), &ErrorKind::Timeout);
    } else {
        result.unwrap();
    }
    count("library_unloaded", usize::from(!retained));
}

unsafe extern "C" {
    fn dlopen(path: *const c_char, flags: i32) -> *mut c_void;
    fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void;
    fn dlclose(handle: *mut c_void) -> i32;
    fn _exit(status: i32) -> !;
}

struct MockPin(*mut c_void);

impl MockPin {
    fn loaded() -> Self {
        let path = CString::new(provider().as_os_str().as_encoded_bytes()).unwrap();
        // SAFETY: terminated path to the mock already loaded by Session; RTLD_NOW | RTLD_NOLOAD.
        let pin = unsafe { dlopen(path.as_ptr(), 2 | 4) };
        assert!(!pin.is_null());
        Self(pin)
    }

    fn release(&self, family: u32) {
        // SAFETY: exact compiled mock signature; self pins it until return.
        unsafe {
            let symbol = dlsym(self.0, c"mock_completion_release_family".as_ptr());
            assert!(!symbol.is_null());
            let release: unsafe extern "C" fn(u32, u32) -> i32 = std::mem::transmute(symbol);
            assert_eq!(release(family, 1), 1);
        }
    }

    fn deliver_checkout(&self) {
        // SAFETY: exact mock signature; called only for the live, serialized checkout profile.
        unsafe {
            let symbol = dlsym(self.0, c"mock_checkout_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(u32, i32) = std::mem::transmute(symbol);
            deliver(1, 0);
        }
    }

    fn image_probe(&self, name: &CStr) -> i32 {
        // SAFETY: callers name only the existing int(void) Image probes.
        unsafe {
            let symbol = dlsym(self.0, name.as_ptr());
            assert!(!symbol.is_null());
            let probe: unsafe extern "C" fn() -> i32 = std::mem::transmute(symbol);
            probe()
        }
    }

    fn image_gate(&self, name: &CStr) {
        // SAFETY: callers name only the existing void(void) Image gates.
        unsafe {
            let symbol = dlsym(self.0, name.as_ptr());
            assert!(!symbol.is_null());
            let gate: unsafe extern "C" fn() = std::mem::transmute(symbol);
            gate();
        }
    }

    fn release_attempts(&self) -> c_ulong {
        // SAFETY: exact existing mock signature and live pin.
        unsafe {
            let symbol = dlsym(self.0, c"ams_mel_mock_failed_release_attempts".as_ptr());
            assert!(!symbol.is_null());
            let probe: unsafe extern "C" fn() -> c_ulong = std::mem::transmute(symbol);
            probe()
        }
    }
}

impl Drop for MockPin {
    fn drop(&mut self) {
        // SAFETY: this pin owns one dlopen reference.
        assert_eq!(unsafe { dlclose(self.0) }, 0);
    }
}

fn stacked(case: &str) -> bool {
    let (profile, attempt) = match case {
        "buffer" => ("registration020-success", Returned(0)),
        "refuse" | "defer-refuse" => ("stacked-deferred-detach-fail", Returned(2)),
        "sticky-retry" => ("common-meta-disable019-failed-detach", Returned(2)),
        "max" => ("stacked-detach056-return-unknown", Returned(u32::MAX)),
        "throw" | "defer-throw" => ("stacked-detach-throw", ProviderException),
        "disable" | "defer-disable" => ("stacked-disable-fail", Returned(0)),
        _ => ("stacked-basic", Returned(0)),
    };
    let session = Session::open(provider(), profile, "").unwrap();
    let (id, platform, sensor) = ids();
    let mut owner = session
        .open_stacked_channel(&StackedConfig::new(id, platform, sensor))
        .unwrap();
    let mut view = owner.channel_view().unwrap();
    if case == "buffer" {
        let mut buffer = session.open_host_buffer(16, -20).unwrap();
        view.register_buffer(&mut buffer).unwrap();
        immediate(owner.close_with_result().unwrap(), REJECTED);
        assert!(owner.is_open());
        count("channel_detached", 0);
        view.unregister_buffer(&mut buffer).unwrap();
        buffer.close().unwrap();
    }
    owner.enable().unwrap();
    let sticky = case == "sticky-retry";
    if sticky {
        assert_eq!(view.disable().unwrap_err().provider_return, Some(2));
    }
    if case.starts_with("defer") {
        let mut request = view.send_keepalive().unwrap();
        let pin = MockPin::loaded();
        session.close().unwrap();
        let (initial, mut observer) = owner.close_with_result().unwrap();
        assert_eq!(initial, PENDING);
        assert_eq!(observer.wait(2).unwrap(), PENDING);
        assert!(!owner.is_open());
        assert!(view.send_keepalive().is_err());
        assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
        immediate(owner.close_with_result().unwrap(), ABSENT);
        if case == "defer-dispose" {
            observer.close().unwrap();
            observer.close().unwrap();
            assert_eq!(observer.poll().unwrap(), UNAVAILABLE);
        }
        pin.release(13);
        drop(pin);
        let retained = attempt != Returned(0);
        let disable_failed = case == "defer-disable";
        if retained || disable_failed {
            assert_eq!(
                request.wait(WAIT).unwrap_err().kind(),
                &ErrorKind::ProviderFailed
            );
        } else {
            request.wait(WAIT).unwrap();
        }
        request.close().unwrap();
        count("stacked_disabled", 1);
        count("channel_detach_failed", usize::from(retained));
        finished(retained);
        if observer.is_open() {
            let cleanup = if retained {
                DetachCleanup::Retained
            } else if disable_failed {
                DetachCleanup::Failed
            } else {
                DetachCleanup::Succeeded
            };
            let terminal = snapshot(CloseDisposition::Consumed, attempt, cleanup, disable_failed);
            assert_eq!(observer.wait(WAIT).unwrap(), terminal);
            assert_eq!(observer.poll().unwrap(), terminal);
        }
        return retained;
    }
    session.close().unwrap();
    match case {
        "legacy" => owner.close().unwrap(),
        "drop" => drop(owner),
        _ => {
            if attempt != Returned(0) {
                immediate(
                    owner.close_with_result().unwrap(),
                    snapshot(
                        CloseDisposition::Retained,
                        attempt,
                        DetachCleanup::Retained,
                        sticky,
                    ),
                );
                assert!(owner.is_open());
                assert!(view.send_keepalive().is_err());
                count("channel_detach_failed", 1);
            }
            let disable = case == "disable" || sticky;
            let expected = if disable {
                snapshot(
                    CloseDisposition::Consumed,
                    Returned(0),
                    DetachCleanup::Failed,
                    true,
                )
            } else {
                DETACHED
            };
            immediate(owner.close_with_result().unwrap(), expected);
            assert!(!owner.is_open());
            immediate(owner.close_with_result().unwrap(), ABSENT);
        }
    }
    count("stacked_disabled", 1);
    count("channel_detached", 1);
    finished(false);
    false
}

fn image_immediate(case: &str) -> bool {
    let profile = match case {
        "retry" | "failed-stop" => "image-detach056g-return-max",
        "throw" => "image-detach056g-return-throw",
        "high-bit" => "image-detach056g-return-high-bit",
        "disabled" | "stopped-disabled" => "disable-fail",
        "queued" => "release053-frame-deferred",
        "uncertain" => "release053-frame-unknown",
        "buffer" => "checkout021-image-first",
        _ => "image-control-zero",
    };
    let acquisition = matches!(
        case,
        "disabled" | "stopped-disabled" | "queued" | "uncertain"
    );
    let session = Session::open(provider(), profile, "").unwrap();
    let mut owner = image(&session, acquisition);
    if acquisition {
        owner.start().unwrap();
    }
    if case.ends_with("disabled") {
        for _ in 0..3 {
            owner.receive(WAIT).unwrap();
        }
    }
    if case == "buffer" {
        let mut receiver = owner.open_checkout_receiver(2, 3).unwrap();
        let mut view = owner.channel_view().unwrap();
        let mut buffer = session.open_host_buffer(16, -20).unwrap();
        view.register_buffer(&mut buffer).unwrap();
        owner.start().unwrap();
        MockPin::loaded().deliver_checkout();
        let mut lease = receiver.receive(0).unwrap();
        immediate(owner.close_with_result().unwrap(), REJECTED);
        assert!(lease.is_open());
        assert!(view.unregister_buffer(&mut buffer).is_err());
        count("checkout_released_1", 0);
        count("channel_detached", 0);
        lease.close().unwrap();
        count("checkout_released_1", 1);
        view.disable().unwrap();
        view.unregister_buffer(&mut buffer).unwrap();
        buffer.close().unwrap();
        receiver.close().unwrap();
    }
    let stopped = matches!(
        case,
        "stopped" | "stopped-disabled" | "failed-stop" | "queued"
    );
    if stopped {
        let outcome = owner.stop();
        if matches!(case, "failed-stop" | "stopped-disabled") {
            assert_eq!(outcome.unwrap_err().kind(), &ErrorKind::ProviderFailed);
        } else {
            outcome.unwrap();
        }
    }
    if case == "queued" {
        count("buffer_released", 0);
    }
    if let Some(attempt) = match case {
        "retry" => Some(Returned(u32::MAX)),
        "high-bit" => Some(Returned(0x8000_0051)),
        "throw" => Some(ProviderException),
        _ => None,
    } {
        immediate(
            owner.close_with_result().unwrap(),
            snapshot(
                CloseDisposition::Retained,
                attempt,
                DetachCleanup::Retained,
                false,
            ),
        );
        count("channel_detach_failed", 1);
    }
    session.close().unwrap();
    let retained = case == "uncertain";
    let expected = match case {
        "retry" | "high-bit" | "throw" | "failed-stop" => snapshot(
            CloseDisposition::Consumed,
            Returned(0),
            DetachCleanup::Failed,
            false,
        ),
        "stopped" => snapshot(
            CloseDisposition::Consumed,
            NotAttempted,
            DetachCleanup::Succeeded,
            false,
        ),
        "disabled" => snapshot(
            CloseDisposition::Consumed,
            Returned(0),
            DetachCleanup::Failed,
            true,
        ),
        "stopped-disabled" => snapshot(
            CloseDisposition::Consumed,
            NotAttempted,
            DetachCleanup::Failed,
            true,
        ),
        "uncertain" => snapshot(
            CloseDisposition::Consumed,
            NotAttempted,
            DetachCleanup::Retained,
            false,
        ),
        _ => DETACHED,
    };
    immediate(owner.close_with_result().unwrap(), expected);
    immediate(owner.close_with_result().unwrap(), ABSENT);
    owner.try_close().unwrap();
    owner.close().unwrap();
    if case == "queued" {
        let log = events();
        let before_detach = log.split("channel_detached\n").next().unwrap();
        assert_eq!(
            before_detach
                .lines()
                .filter(|line| *line == "buffer_released")
                .count(),
            2,
            "{log}"
        );
    }
    count("channel_detached", usize::from(!retained));
    finished(retained);
    retained
}

fn wait_until(message: &str, ready: impl Fn() -> bool) {
    let deadline = Instant::now() + Duration::from_millis(u64::from(WAIT));
    while !ready() {
        assert!(Instant::now() < deadline, "{message}");
        thread::park_timeout(Duration::from_millis(2));
    }
}

fn wait_marker(path: &Path) {
    wait_until(&format!("missing marker {path:?}"), || path.is_file());
}

fn image_retained_after_detach() -> bool {
    let session = Session::open(provider(), "teardown-race-late-uncertain", "").unwrap();
    let pin = MockPin::loaded();
    pin.image_gate(c"ams_mel_mock_arm_blocked_callback");
    let (id, platform, sensor) = ids();
    let config = ImageConfig::with_limits(id, platform, sensor, 2, 64, 4).unwrap();
    let mut owner = session.open_image_stream(&config).unwrap();
    owner.start().unwrap();
    let producer = thread::spawn(|| {
        assert_eq!(
            MockPin::loaded().image_probe(c"ams_mel_mock_pool_produce_once"),
            1
        );
    });
    wait_until("callback did not enter bridge", || {
        pin.image_probe(c"ams_mel_mock_callback_blocked_inside") == 1
    });
    let base = PathBuf::from(env::var_os("AMS_MEL_TEST_IMAGE_CLEANUP_BARRIER").unwrap());
    let reached = base.with_extension("before-detach.reached");
    let release = base.with_extension("before-detach.release");
    fs::write(base.with_extension("before-detach.arm"), "").unwrap();
    let unblock = thread::spawn(move || {
        let pin = MockPin::loaded();
        wait_marker(&reached);
        pin.image_gate(c"ams_mel_mock_release_blocked_callback");
        wait_until("callback did not record its failed release", || {
            pin.image_probe(c"ams_mel_mock_failed_release_recorded") == 1
        });
        fs::write(release, "").unwrap();
    });
    let result = owner.close_with_result();
    unblock.join().unwrap();
    producer.join().unwrap();
    immediate(
        result.unwrap(),
        snapshot(
            CloseDisposition::Consumed,
            Returned(0),
            DetachCleanup::Retained,
            false,
        ),
    );
    immediate(owner.close_with_result().unwrap(), ABSENT);
    assert_eq!(
        pin.image_probe(c"ams_mel_mock_failed_registered_buffer_alive"),
        1
    );
    assert_eq!(pin.release_attempts(), 1);
    drop(pin);
    session.close().unwrap();
    finished(true);
    true
}

fn image_request(case: &str) {
    let session = Session::open(provider(), "completion-scale", "").unwrap();
    let mut owner = image(&session, false);
    let mut view = owner.channel_view().unwrap();
    let mut request = view.send_keepalive().unwrap();
    let second = (case == "requests").then(|| view.send_keepalive().unwrap());
    let pin = MockPin::loaded();
    session.close().unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    owner.stop().unwrap();
    if case == "join" {
        let base = PathBuf::from(env::var_os("AMS_MEL_TEST_IMAGE_CLEANUP_BARRIER").unwrap());
        let reached = base.with_extension("detach-ok.reached");
        let waiting = base.with_extension("close-waiting.reached");
        let release = base.with_extension("detach-ok.release");
        fs::write(base.with_extension("detach-ok.arm"), "").unwrap();
        fs::write(base.with_extension("close-waiting.arm"), "").unwrap();
        pin.release(1);
        wait_marker(&reached);
        // Native worker owns cleanup and has returned from detach, but not
        // finished. Only the test marker helper moves to another Rust thread.
        let unblock = thread::spawn(move || {
            wait_marker(&waiting);
            fs::write(release, "").unwrap();
        });
        let close = owner.close_with_result();
        unblock.join().unwrap();
        immediate(close.unwrap(), DETACHED);
    } else {
        let (first, mut observer) = owner.close_with_result().unwrap();
        assert_eq!(first, PENDING);
        assert_eq!(observer.wait(2).unwrap(), PENDING);
        assert!(view.send_keepalive().is_err());
        count("channel_detached", 0);
        if case == "dispose" {
            observer.close().unwrap();
            assert_eq!(observer.poll().unwrap(), UNAVAILABLE);
        }
        pin.release(1);
        request.wait(WAIT).unwrap();
        if let Some(mut second) = second {
            assert_eq!(observer.poll().unwrap(), PENDING);
            assert_eq!(second.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
            pin.release(1);
            second.wait(WAIT).unwrap();
            second.close().unwrap();
        }
        request.close().unwrap();
        drop(pin);
        finished(false);
        count("channel_detached", 1);
        if observer.is_open() {
            assert_eq!(observer.poll().unwrap(), DETACHED);
        }
        return;
    }
    request.wait(WAIT).unwrap();
    request.close().unwrap();
    drop(pin);
    finished(false);
    count("channel_detached", 1);
}

#[test]
#[ignore = "runs in a process-isolated mock profile"]
fn child() {
    let name = env::var(CASE).unwrap();
    let (family, case) = name.split_once('/').unwrap();
    let retained = match (family, case) {
        (_, "example") => {
            example::run(&provider(), family == "stacked").unwrap();
            false
        }
        ("stacked", _) => stacked(case),
        ("image", "requests" | "join" | "dispose") => {
            image_request(case);
            false
        }
        ("image", "post-drain") => image_retained_after_detach(),
        ("image", _) => image_immediate(case),
        _ => unreachable!(),
    };
    println!("DETACH_DONE {name}");
    if retained {
        use std::io::Write;
        std::io::stdout().flush().unwrap();
        // SAFETY: isolated child verified intentional retention, not reclamation.
        unsafe { _exit(0) }
    }
}

fn check_children(family: &str, cases: &[&str]) {
    for case in cases {
        let dir = env::temp_dir().join(format!(
            "ams-rust-056-{}-{family}-{case}",
            std::process::id()
        ));
        fs::create_dir(&dir).unwrap();
        let log = dir.join("lifetime");
        let stdout = dir.join("stdout");
        let stderr = dir.join("stderr");
        fs::File::create(&log).unwrap();
        let name = format!("{family}/{case}");
        let mut child = Command::new(env::current_exe().unwrap())
            .args(["--ignored", "--exact", "child", "--nocapture"])
            .env(CASE, &name)
            .env(LOG, &log)
            .env("AMS_MEL_TEST_IMAGE_CLEANUP_BARRIER", dir.join("barrier"))
            .stdout(Stdio::from(fs::File::create(&stdout).unwrap()))
            .stderr(Stdio::from(fs::File::create(&stderr).unwrap()))
            .spawn()
            .unwrap();
        let deadline = Instant::now() + Duration::from_secs(60);
        let status = loop {
            if let Some(status) = child.try_wait().unwrap() {
                break Some(status);
            }
            if Instant::now() >= deadline {
                child.kill().unwrap();
                child.wait().unwrap();
                break None;
            }
            thread::park_timeout(Duration::from_millis(10));
        };
        let stdout = fs::read_to_string(stdout).unwrap();
        assert!(
            status.is_some_and(|s| s.success()) && stdout.contains(&format!("DETACH_DONE {name}")),
            "{name}: {status:?}\n{stdout}\n{}\n{}\nlogs: {dir:?}",
            fs::read_to_string(stderr).unwrap(),
            fs::read_to_string(log).unwrap()
        );
        fs::remove_dir_all(dir).unwrap();
    }
}

#[test]
fn typed_detach_stacked_immediate_and_legacy() {
    check_children(
        "stacked",
        &[
            "success",
            "buffer",
            "refuse",
            "max",
            "throw",
            "disable",
            "sticky-retry",
            "legacy",
            "drop",
        ],
    );
}

#[test]
fn typed_detach_stacked_deferred() {
    check_children(
        "stacked",
        &[
            "defer",
            "defer-refuse",
            "defer-throw",
            "defer-disable",
            "defer-dispose",
            "example",
        ],
    );
}

#[test]
fn typed_detach_image_immediate_and_stop_attribution() {
    check_children(
        "image",
        &[
            "success",
            "stopped",
            "retry",
            "failed-stop",
            "throw",
            "high-bit",
            "disabled",
            "stopped-disabled",
            "example",
        ],
    );
}

#[test]
fn typed_detach_image_buffer_and_request_boundaries() {
    check_children(
        "image",
        &[
            "buffer",
            "queued",
            "uncertain",
            "requests",
            "dispose",
            "join",
            "post-drain",
        ],
    );
}
