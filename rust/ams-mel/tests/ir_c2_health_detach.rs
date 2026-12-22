//! Typed Close over the compiled C2 and Health mock fixtures. Each scenario
//! runs in a fresh process to isolate completion gates and retained graphs.

use ams_mel::{
    shutdown, C2MetadataEvent, ChannelView, CloseDisposition, CommandReturn, ComponentLocation,
    ControlChannel, ControlConfig, DetachAttempt, DetachCleanup, DetachObservation, DetachResult,
    Error, ErrorKind, HealthConfig, HealthStatusChannel, MfaMode, ModeResult, ReturnResult,
    Session, UciId,
};
use std::ffi::{c_char, c_void, CString};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};
use std::{env, fs, path::PathBuf, ptr, thread};

#[path = "../../ams-mel-ir/examples/c2_health_detach.rs"]
mod example;

const CASE: &str = "AMS_MEL_RUST_C2_HEALTH_DETACH_CASE";
const LOG: &str = "AMS_MEL_TEST_LIFETIME_LOG";
const ABSENT: DetachResult = DetachResult {
    disposition: CloseDisposition::Absent,
    attempt: DetachAttempt::NotAttempted,
    cleanup: DetachCleanup::NotObserved,
    disable_failed: false,
};
const PENDING: DetachResult = DetachResult {
    disposition: CloseDisposition::Consumed,
    attempt: DetachAttempt::Pending,
    cleanup: DetachCleanup::Pending,
    disable_failed: false,
};

fn completed(disable_failed: bool) -> DetachResult {
    DetachResult {
        attempt: DetachAttempt::Returned(0),
        cleanup: if disable_failed {
            DetachCleanup::Failed
        } else {
            DetachCleanup::Succeeded
        },
        disable_failed,
        ..PENDING
    }
}

#[derive(Clone, Copy)]
enum Family {
    C2,
    Health,
}

impl Family {
    fn open(self, session: &Session) -> Owner {
        let id = UciId::new([1; 16], "mock channel").unwrap();
        let platform = UciId::new([2; 16], "mock platform").unwrap();
        let location = ComponentLocation::new(0.0, 0.0, 0.0, "station", "mock").unwrap();
        match self {
            Self::C2 => Owner::C2(
                session
                    .open_control_channel(&ControlConfig::new(id, platform, location))
                    .unwrap(),
            ),
            Self::Health => Owner::Health(
                session
                    .open_health_channel(&HealthConfig::new(id, platform, location))
                    .unwrap(),
            ),
        }
    }

    fn calls(self, detached: usize, refused: usize, disabled: usize) {
        let (disable, destroy) = match self {
            Self::C2 => ("c2_disabled", "c2_channel_destroyed"),
            Self::Health => ("health_disabled", "health_channel_destroyed"),
        };
        assert_eq!(count("channel_detached"), detached);
        assert_eq!(count("channel_detach_failed"), refused);
        assert_eq!(count(disable), disabled);
        assert_eq!(count(destroy), detached);
    }
}

enum Owner {
    C2(ControlChannel),
    Health(HealthStatusChannel),
}

impl Owner {
    fn view(&self) -> Result<ChannelView, Error> {
        match self {
            Self::C2(owner) => owner.channel_view(),
            Self::Health(owner) => owner.channel_view(),
        }
    }

    fn is_open(&self) -> bool {
        match self {
            Self::C2(owner) => owner.is_open(),
            Self::Health(owner) => owner.is_open(),
        }
    }

    fn enable(&mut self) -> Result<(), Error> {
        match self {
            Self::C2(owner) => owner.enable(),
            Self::Health(owner) => owner.enable(),
        }
    }

    fn close(&mut self) -> Result<(), Error> {
        match self {
            Self::C2(owner) => owner.close(),
            Self::Health(owner) => owner.close(),
        }
    }

    fn close_with_result(&mut self) -> (DetachResult, DetachObservation) {
        match self {
            Self::C2(owner) => owner.close_with_result().unwrap(),
            Self::Health(owner) => owner.close_with_result().unwrap(),
        }
    }
}

fn provider() -> PathBuf {
    env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            PathBuf::from(env!("CARGO_MANIFEST_DIR"))
                .join("../../native/build-tests/test-providers")
        })
        .join("libmock_ir_provider.so")
}

fn count(event: &str) -> usize {
    fs::read_to_string(env::var_os(LOG).unwrap())
        .unwrap()
        .lines()
        .filter(|&line| line == event)
        .count()
}

extern "C" {
    fn dlopen(path: *const c_char, flags: i32) -> *mut c_void;
    fn dlsym(handle: *mut c_void, symbol: *const c_char) -> *mut c_void;
    fn dlclose(handle: *mut c_void) -> i32;
    fn ams_mel_test_completion_boundary(
        family: u32,
        operation: u32,
        target: u64,
        counts: *mut u64,
    ) -> i32;
    fn _exit(status: i32) -> !;
}

struct Pin(*mut c_void);

impl Pin {
    fn loaded() -> Self {
        let path = CString::new(provider().as_os_str().as_encoded_bytes()).unwrap();
        // SAFETY: NUL-terminated path; Linux RTLD_NOW | RTLD_NOLOAD.
        let handle = unsafe { dlopen(path.as_ptr(), 2 | 4) };
        assert!(!handle.is_null());
        Self(handle)
    }

    fn release(&self, family: u32) {
        // SAFETY: known mock-only symbol and signature, with a live test pin.
        unsafe {
            let addr = dlsym(self.0, c"mock_completion_release_family".as_ptr());
            assert!(!addr.is_null());
            let release: unsafe extern "C" fn(u32, u32) -> i32 = std::mem::transmute(addr);
            assert_eq!(release(family, 1), 1);
        }
    }

    fn barrier(&self, family: u32, op: u32) {
        // SAFETY: known mock-only symbol and signature, with a live test pin.
        unsafe {
            let addr = dlsym(self.0, c"mock_c2_send_barrier".as_ptr());
            assert!(!addr.is_null());
            let barrier: unsafe extern "C" fn(u32, u32, u32) -> i32 = std::mem::transmute(addr);
            assert_eq!(barrier(family, op, 0), 1);
        }
    }
}

impl Drop for Pin {
    fn drop(&mut self) {
        // SAFETY: releases only the test's loader reference.
        assert_eq!(unsafe { dlclose(self.0) }, 0);
    }
}

fn completion_boundary(op: u32, target: u64) {
    // SAFETY: existing facade test probe, common Return family, optional output.
    assert_eq!(
        unsafe { ams_mel_test_completion_boundary(1, op, target, ptr::null_mut()) },
        1
    );
}

fn immediate(owner: &mut Owner, expected: DetachResult) {
    let (result, mut observation) = owner.close_with_result();
    assert_eq!(result, expected);
    assert!(!observation.is_open());
    assert_eq!(
        observation.poll().unwrap().attempt,
        DetachAttempt::Unavailable
    );
    observation.close().unwrap();
}

fn immediate_case(family: Family, case: &str) {
    use DetachAttempt::{ProviderException, Returned};
    let (scenario, attempt) = match (family, case) {
        (Family::C2, "success") => ("c2-detach056b-basic", None),
        (Family::Health, "success") => ("health-common", None),
        (Family::C2, "max") => ("c2-detach056b-return-unknown", Some(Returned(u32::MAX))),
        (Family::Health, "max") => ("health-detach056c-return-max", Some(Returned(u32::MAX))),
        (Family::Health, "high") => (
            "health-detach056c-return-unknown",
            Some(Returned(0x8000_0051)),
        ),
        (Family::C2, "throw") => ("c2-detach056b-throw", Some(ProviderException)),
        (Family::Health, "throw") => ("health-detach056c-throw", Some(ProviderException)),
        (Family::C2, "disable") => ("c2-disable-fail", None),
        (Family::Health, "disable") => ("common-meta-disable-fail", None),
        (_, "sticky") => ("common-meta-disable019-failed-detach", Some(Returned(2))),
        _ => unreachable!(),
    };
    let session = Session::open(provider(), scenario, "").unwrap();
    let mut owner = family.open(&session);
    let sticky = matches!(case, "disable" | "sticky");
    let enabled = sticky || case == "max";
    if enabled {
        owner.enable().unwrap();
    }
    if case == "sticky" {
        assert_eq!(
            owner.view().unwrap().disable().unwrap_err().provider_return,
            Some(2)
        );
    }
    session.close().unwrap();
    if let Some(attempt) = attempt {
        immediate(
            &mut owner,
            DetachResult {
                disposition: CloseDisposition::Retained,
                attempt,
                cleanup: DetachCleanup::Retained,
                disable_failed: sticky,
            },
        );
        assert!(owner.is_open());
        assert!(owner.enable().is_err());
        family.calls(0, 1, usize::from(enabled));
    }
    immediate(&mut owner, completed(sticky));
    assert!(!owner.is_open());
    immediate(&mut owner, ABSENT);
    owner.close().unwrap();
    drop(owner);
    shutdown(5_000).unwrap();
    family.calls(
        1,
        usize::from(attempt.is_some()),
        if case == "max" {
            2
        } else {
            usize::from(enabled)
        },
    );
    assert_eq!(count("library_unloaded"), 1);
}

fn buffer_guard(family: Family) {
    let session = Session::open(provider(), "registration020-normal", "").unwrap();
    let mut owner = family.open(&session);
    let mut view = owner.view().unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    immediate(
        &mut owner,
        DetachResult {
            disposition: CloseDisposition::Rejected,
            ..ABSENT
        },
    );
    assert!(owner.is_open());
    assert_eq!(
        owner.close().unwrap_err().kind(),
        &ErrorKind::ProviderFailed
    );
    family.calls(0, 0, 0);
    view.unregister_buffer(&mut buffer).unwrap(); // Still admitted while Attached.
    buffer.close().unwrap();
    view.close().unwrap();
    owner.enable().unwrap();
    session.close().unwrap();
    drop(owner); // Legacy Drop, not typed Close, makes the sole detach call.
    shutdown(5_000).unwrap();
    family.calls(1, 0, 1);
}

fn legacy_retry(family: Family) {
    let (scenario, diagnostic) = match family {
        Family::C2 => (
            "c2-detach056b-throw",
            "C2 detach failed; provider state retained",
        ),
        Family::Health => (
            "health-detach056c-throw",
            "Health detach failed; provider state retained",
        ),
    };
    let session = Session::open(provider(), scenario, "").unwrap();
    let mut owner = family.open(&session);
    session.close().unwrap();
    let error = owner.close().unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
    assert_eq!(error.diagnostic(), Some(diagnostic));
    assert!(owner.is_open());
    family.calls(0, 1, 0);
    immediate(&mut owner, completed(false)); // Retry can opt into the typed API.
    drop(owner);
    shutdown(5_000).unwrap();
    family.calls(1, 1, 0);
}

fn deferred(family: Family, case: &str) {
    use DetachAttempt::{ProviderException, Returned, Uncertain};
    let (scenario, attempt, cleanup) = match (family, case) {
        (Family::C2, "refusal") => (
            "c2-detach056b-held-fail",
            Returned(2),
            DetachCleanup::Retained,
        ),
        (Family::Health, "refusal") => (
            "health-detach056c-return-max",
            Returned(u32::MAX),
            DetachCleanup::Retained,
        ),
        (Family::C2, "deferred-throw") => (
            "c2-detach056b-throw",
            ProviderException,
            DetachCleanup::Retained,
        ),
        (Family::Health, "deferred-throw") => (
            "health-detach056c-throw",
            ProviderException,
            DetachCleanup::Retained,
        ),
        (Family::C2, "uncertain") => ("c2-detach056b-held", Uncertain, DetachCleanup::Uncertain),
        (Family::Health, "uncertain") => ("health-common", Uncertain, DetachCleanup::Uncertain),
        (Family::C2, "boundaries") => (
            "c2-detach056b-boundaries",
            Returned(0),
            DetachCleanup::Succeeded,
        ),
        (Family::Health, "boundaries") => (
            "health-detach056c-boundaries",
            Returned(0),
            DetachCleanup::Succeeded,
        ),
        (Family::C2, "deferred-disable") => (
            "c2-detach056b-held-disable-fail",
            Returned(0),
            DetachCleanup::Failed,
        ),
        (Family::Health, "deferred-disable") => (
            "common-meta-disable-fail",
            Returned(0),
            DetachCleanup::Failed,
        ),
        (_, "pending-sticky") => (
            "common-meta-disable019-fail",
            Returned(0),
            DetachCleanup::Failed,
        ),
        (Family::C2, _) => ("c2-detach056b-held", Returned(0), DetachCleanup::Succeeded),
        (Family::Health, _) => ("health-common", Returned(0), DetachCleanup::Succeeded),
    };
    let failed = cleanup != DetachCleanup::Succeeded;
    let retained = matches!(cleanup, DetachCleanup::Retained | DetachCleanup::Uncertain);
    let sticky = case == "pending-sticky";
    let disable_failed = sticky || case == "deferred-disable";
    if case == "uncertain" {
        env::set_var(
            match family {
                Family::C2 => "AMS_MEL_TEST_C2_FINISH_FAILURE",
                Family::Health => "AMS_MEL_TEST_HEALTH_FINISH_FAILURE",
            },
            "exception",
        );
    }
    let session = Session::open(provider(), scenario, "").unwrap();
    let mut owner = family.open(&session);
    if disable_failed {
        owner.enable().unwrap();
    }
    let mut view = owner.view().unwrap();
    // These C2 fixtures complete KeepAlive immediately. Park the facade's
    // existing claim boundary instead of changing the mock fixture.
    let parked = matches!(family, Family::C2) && (case == "deferred-throw" || sticky);
    if parked {
        completion_boundary(0, 0);
    }
    let mut request = view.send_keepalive().unwrap();
    if parked {
        completion_boundary(1, 1);
    }
    if sticky {
        assert_eq!(view.disable().unwrap_err().provider_return, Some(2));
    }
    let pin = Pin::loaded();
    if case == "boundaries" {
        pin.barrier(14, 0); // Provider detach entry.
        pin.barrier(13, 0); // Channel destruction after Return.
    }
    session.close().unwrap();
    let (first, mut observer) = owner.close_with_result();
    let expected_first = DetachResult {
        disable_failed: sticky && matches!(family, Family::Health),
        ..PENDING
    };
    assert_eq!(first, expected_first);
    assert!(observer.is_open());
    assert_eq!(observer.wait(1).unwrap(), first);
    assert!(view.send_keepalive().is_err());
    immediate(&mut owner, ABSENT);
    drop(owner);
    if case == "dispose" {
        observer.close().unwrap();
        observer.close().unwrap();
        assert_eq!(observer.poll().unwrap().attempt, DetachAttempt::Unavailable);
    }
    let observer = match case {
        "drop" | "dispose" => {
            drop(observer);
            None
        }
        _ => Some(observer),
    };
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    family.calls(0, 0, usize::from(sticky));
    if parked {
        completion_boundary(2, 0);
    } else {
        pin.release(1);
    }
    if case == "boundaries" {
        let observer = observer.as_ref().unwrap();
        pin.barrier(14, 1);
        let in_progress = observer.poll();
        pin.barrier(14, 2);
        pin.barrier(13, 1);
        let returned = observer.wait(1);
        pin.barrier(13, 2);
        assert_eq!(
            in_progress.unwrap(),
            DetachResult {
                attempt: DetachAttempt::InProgress,
                ..PENDING
            }
        );
        assert_eq!(
            returned.unwrap(),
            DetachResult {
                attempt: Returned(0),
                ..PENDING
            }
        );
    }
    let reply = request.wait(5_000);
    if failed {
        assert_eq!(reply.unwrap_err().kind(), &ErrorKind::ProviderFailed);
    } else {
        assert_eq!(
            reply.unwrap(),
            ReturnResult::Completed {
                value: CommandReturn::Success
            }
        );
    }
    request.close().unwrap();
    view.close().unwrap();
    let terminal = DetachResult {
        attempt,
        cleanup,
        disable_failed,
        ..PENDING
    };
    if let Some(observer) = &observer {
        assert_eq!(observer.wait(5_000).unwrap(), terminal);
    }
    drop(pin);
    if retained {
        assert_eq!(shutdown(5).unwrap_err().kind(), &ErrorKind::Timeout);
    } else {
        shutdown(5_000).unwrap();
    }
    if let Some(observer) = &observer {
        assert_eq!(observer.poll().unwrap(), terminal);
    }
    assert_eq!(first, expected_first);
    family.calls(
        usize::from(!retained),
        usize::from(retained && attempt != Uncertain),
        usize::from(disable_failed),
    );
    assert_eq!(count("keepalive_sent"), 1);
    assert_eq!(count("library_unloaded"), usize::from(!retained));
}

fn c2_mode_and_receiver() {
    let session = Session::open(provider(), "metadata-rich", "").unwrap();
    let Owner::C2(mut owner) = Family::C2.open(&session) else {
        unreachable!()
    };
    owner.enable().unwrap();
    let mut receiver = owner.open_metadata(8).unwrap();
    // Park the existing Mode completion at the facade boundary until Close.
    // SAFETY: exact facade test probe; Mode family is zero.
    assert_eq!(
        unsafe { ams_mel_test_completion_boundary(0, 0, 0, ptr::null_mut()) },
        1
    );
    let mut request = owner.submit_operate(7).unwrap();
    let (first, observer) = owner.close_with_result().unwrap();
    assert_eq!(first, PENDING);
    assert!(owner.submit_operate(8).is_err());
    session.close().unwrap();
    // SAFETY: release only the Mode boundary armed above.
    assert_eq!(
        unsafe { ams_mel_test_completion_boundary(0, 2, 0, ptr::null_mut()) },
        1
    );
    assert_eq!(
        request.wait(5_000).unwrap(),
        ModeResult::Success {
            mode: MfaMode::TaskSched
        }
    );
    assert_eq!(observer.wait(5_000).unwrap(), completed(false));
    assert!(matches!(
        receiver.receive(0).unwrap(),
        C2MetadataEvent::BitConfiguration(_)
    ));
    while receiver.receive(0).is_ok() {}
    assert_eq!(
        receiver.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    request.close().unwrap();
    receiver.close().unwrap();
    shutdown(5_000).unwrap();
    assert_eq!(observer.poll().unwrap(), completed(false));
    Family::C2.calls(1, 0, 1);
}

fn health_receivers() {
    let session = Session::open(provider(), "registration020-lf46-buffer", "").unwrap();
    let Owner::Health(mut owner) = Family::Health.open(&session) else {
        unreachable!()
    };
    let mut receiver = owner.open_metadata(16).unwrap();
    let mut nuc = owner.open_nuc(16).unwrap();
    let mut view = owner.channel_view().unwrap();
    let mut comms = view.open_comms_metadata(4).unwrap();
    let mut request = view.send_keepalive().unwrap();
    let pin = Pin::loaded();
    session.close().unwrap();
    let (first, observer) = owner.close_with_result().unwrap();
    assert_eq!(first, PENDING);
    pin.release(1);
    request.wait(5_000).unwrap();
    assert_eq!(observer.wait(5_000).unwrap(), completed(false));
    receiver.receive(0).unwrap();
    nuc.receive(0).unwrap();
    comms.receive(0).unwrap();
    while receiver.receive(0).is_ok() {}
    while nuc.receive(0).is_ok() {}
    while comms.receive(0).is_ok() {}
    assert_eq!(
        receiver.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(
        nuc.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    assert_eq!(
        comms.receive(0).unwrap_err().kind(),
        &ErrorKind::StreamStopped
    );
    request.close().unwrap();
    view.close().unwrap();
    receiver.close().unwrap();
    nuc.close().unwrap();
    comms.close().unwrap();
    drop(pin);
    shutdown(5_000).unwrap();
    assert_eq!(observer.poll().unwrap(), completed(false));
    Family::Health.calls(1, 0, 0);
}

#[test]
#[ignore = "subprocess entry"]
fn child() {
    let name = env::var(CASE).unwrap();
    let (family, case) = name.split_once('-').unwrap();
    let family = match family {
        "c2" => Family::C2,
        "health" => Family::Health,
        _ => unreachable!(),
    };
    match case {
        "example" => example::run(&provider(), matches!(family, Family::Health)).unwrap(),
        "buffer" => buffer_guard(family),
        "legacy" => legacy_retry(family),
        "mode-receiver" => c2_mode_and_receiver(),
        "receivers" => health_receivers(),
        "success" | "max" | "high" | "throw" | "disable" | "sticky" => immediate_case(family, case),
        _ => deferred(family, case),
    }
    println!("C2_HEALTH_DETACH_DONE {name}");
    if matches!(case, "refusal" | "deferred-throw" | "uncertain") {
        // The deliberate, measured retention has no provider retirement fence.
        std::io::Write::flush(&mut std::io::stdout()).unwrap();
        // SAFETY: only the isolated child exits, after all assertions.
        unsafe { _exit(0) }
    }
}

fn check_child(family: &str, case: &str) {
    let name = format!("{family}-{case}");
    let dir = env::temp_dir().join(format!("ams-rust-detach-{}-{name}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let log = dir.join("lifetime.log");
    let stdout = dir.join("stdout");
    let stderr = dir.join("stderr");
    fs::File::create(&log).unwrap();
    let mut child = Command::new(env::current_exe().unwrap())
        .args(["--ignored", "--exact", "child", "--nocapture"])
        .env(CASE, &name)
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
            child.kill().unwrap();
            child.wait().unwrap();
            break None;
        }
        thread::park_timeout(Duration::from_millis(10));
    };
    let stdout = fs::read_to_string(stdout).unwrap();
    assert!(
        status.is_some_and(|status| status.success())
            && stdout.contains(&format!("C2_HEALTH_DETACH_DONE {name}")),
        "{name}: {status:?} (None means watchdog expiry)\n{stdout}\n{}\n{}\nlogs: {dir:?}",
        fs::read_to_string(stderr).unwrap(),
        fs::read_to_string(log).unwrap()
    );
    fs::remove_dir_all(dir).unwrap();
}

#[test]
fn typed_detach_immediate_and_buffer() {
    for family in ["c2", "health"] {
        for case in [
            "success", "max", "throw", "disable", "sticky", "buffer", "legacy",
        ] {
            check_child(family, case);
        }
    }
    check_child("health", "high");
}

#[test]
fn typed_detach_admitted_work_and_disposal() {
    for family in ["c2", "health"] {
        for case in [
            "boundaries",
            "dispose",
            "drop",
            "example",
            "deferred-disable",
            "pending-sticky",
        ] {
            check_child(family, case);
        }
    }
    check_child("c2", "mode-receiver");
    check_child("health", "receivers");
}

#[test]
fn typed_detach_deferred_failure_and_uncertainty() {
    for family in ["c2", "health"] {
        for case in ["refusal", "deferred-throw", "uncertain"] {
            check_child(family, case);
        }
    }
}
