//! Exercise the two typed owners in fresh processes. Only the mock controls
//! and the intentional-retention exit fence need test-only FFI.
use ams_mel::{
    shutdown, ChannelView, CloseDisposition, CommandReturn, ComponentLocation, DetachAttempt,
    DetachCleanup, DetachObservation, DetachResult, Error, ErrorKind, InstrumentationChannel,
    InstrumentationConfig, ReturnResult, SchedulingChannel, SchedulingConfig, Session, UciId,
};
use std::{
    env,
    ffi::{c_char, c_void, CString},
    fs,
    io::Write,
    path::PathBuf,
    process::{Command, Stdio},
    thread,
    time::{Duration, Instant},
};

#[path = "../../ams-mel-ir/examples/instrumentation_scheduling_detach.rs"]
mod example;

const CASE: &str = "AMS_MEL_RUST_INSTRUMENTATION_SCHEDULING_DETACH_CASE";
const LOG: &str = "AMS_MEL_TEST_LIFETIME_LOG";
const ABSENT: DetachResult = snapshot(
    CloseDisposition::Absent,
    DetachAttempt::NotAttempted,
    DetachCleanup::NotObserved,
    false,
);
const UNAVAILABLE: DetachResult = snapshot(
    CloseDisposition::Unknown,
    DetachAttempt::Unavailable,
    DetachCleanup::NotObserved,
    false,
);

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

fn detached(disable_failed: bool) -> DetachResult {
    snapshot(
        CloseDisposition::Consumed,
        DetachAttempt::Returned(0),
        if disable_failed {
            DetachCleanup::Failed
        } else {
            DetachCleanup::Succeeded
        },
        disable_failed,
    )
}

// Keep shared scenario assertions identical while exercising the actual
// inherent methods re-exported by ams-mel, not a separate adapter.
trait Owner {
    fn view(&self) -> Result<ChannelView, Error>;
    fn is_open(&self) -> bool;
    fn enable(&mut self) -> Result<(), Error>;
    fn close(&mut self) -> Result<(), Error>;
    fn close_with_result(&mut self) -> Result<(DetachResult, DetachObservation), Error>;
}

impl Owner for InstrumentationChannel {
    fn view(&self) -> Result<ChannelView, Error> {
        self.channel_view()
    }
    fn is_open(&self) -> bool {
        InstrumentationChannel::is_open(self)
    }
    fn enable(&mut self) -> Result<(), Error> {
        InstrumentationChannel::enable(self)
    }
    fn close(&mut self) -> Result<(), Error> {
        InstrumentationChannel::close(self)
    }
    fn close_with_result(&mut self) -> Result<(DetachResult, DetachObservation), Error> {
        InstrumentationChannel::close_with_result(self)
    }
}

impl Owner for SchedulingChannel {
    fn view(&self) -> Result<ChannelView, Error> {
        self.channel_view()
    }
    fn is_open(&self) -> bool {
        SchedulingChannel::is_open(self)
    }
    fn enable(&mut self) -> Result<(), Error> {
        SchedulingChannel::enable(self)
    }
    fn close(&mut self) -> Result<(), Error> {
        SchedulingChannel::close(self)
    }
    fn close_with_result(&mut self) -> Result<(DetachResult, DetachObservation), Error> {
        SchedulingChannel::close_with_result(self)
    }
}

#[derive(Clone, Copy)]
enum Family {
    Instrumentation,
    Scheduling,
}

impl Family {
    fn basic(self) -> &'static str {
        match self {
            Self::Instrumentation => "instr-common",
            Self::Scheduling => "sched-basic",
        }
    }

    fn disable_fail(self) -> &'static str {
        match self {
            Self::Instrumentation => "instr-disable035-fail",
            Self::Scheduling => "sched-disable-fail",
        }
    }

    fn profile(self, suffix: &str) -> String {
        let prefix = match self {
            Self::Instrumentation => "instr-detach056d",
            Self::Scheduling => "sched-detach056e",
        };
        format!("{prefix}-{suffix}")
    }

    fn open(self, session: &Session) -> Box<dyn Owner> {
        let id = UciId::new([1; 16], "mock channel").unwrap();
        let platform = UciId::new([2; 16], "mock platform").unwrap();
        let location = ComponentLocation::new(0.0, 0.0, 0.0, "station", "mock").unwrap();
        match self {
            Self::Instrumentation => Box::new(
                session
                    .open_instrumentation_channel(&InstrumentationConfig::new(
                        id, platform, location,
                    ))
                    .unwrap(),
            ),
            Self::Scheduling => Box::new(
                session
                    .open_scheduling_channel(&SchedulingConfig::new(id, platform, location))
                    .unwrap(),
            ),
        }
    }

    fn calls(self, detached: usize, refused: usize, disabled: usize) {
        let (disable, destroy) = match self {
            Self::Instrumentation => (
                "instrumentation_disabled",
                "instrumentation_channel_destroyed",
            ),
            Self::Scheduling => ("scheduling_disabled", "scheduling_channel_destroyed"),
        };
        assert_eq!(count("channel_detached"), detached);
        assert_eq!(count("channel_detach_failed"), refused);
        assert_eq!(count(disable), disabled);
        assert_eq!(count(destroy), detached);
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
    fn _exit(status: i32) -> !;
}

struct Pin(*mut c_void);

impl Pin {
    fn loaded() -> Self {
        let path = CString::new(provider().as_os_str().as_encoded_bytes()).unwrap();
        // SAFETY: NUL-terminated provider path; Linux RTLD_NOW | RTLD_NOLOAD.
        let handle = unsafe { dlopen(path.as_ptr(), 2 | 4) };
        assert!(!handle.is_null());
        Self(handle)
    }

    fn release(&self) {
        // SAFETY: mock-only symbol with known signature, and a live loader pin.
        unsafe {
            let addr = dlsym(self.0, c"mock_completion_release_family".as_ptr());
            assert!(!addr.is_null());
            let release: unsafe extern "C" fn(u32, u32) -> i32 = std::mem::transmute(addr);
            assert_eq!(release(1, 1), 1); // One KeepAlive.
        }
    }

    fn barrier(&self, boundary: u32, op: u32) {
        // SAFETY: mock-only symbol with known signature, and a live loader pin.
        unsafe {
            let addr = dlsym(self.0, c"mock_c2_send_barrier".as_ptr());
            assert!(!addr.is_null());
            let barrier: unsafe extern "C" fn(u32, u32, u32) -> i32 = std::mem::transmute(addr);
            assert_eq!(barrier(boundary, op, 0), 1);
        }
    }
}

impl Drop for Pin {
    fn drop(&mut self) {
        // SAFETY: releases only this test's reference to the loaded mock.
        assert_eq!(unsafe { dlclose(self.0) }, 0);
    }
}

fn immediate(owner: &mut dyn Owner, expected: DetachResult) {
    let (result, mut observation) = owner.close_with_result().unwrap();
    assert_eq!(result, expected);
    assert!(!observation.is_open());
    assert_eq!(observation.poll().unwrap(), UNAVAILABLE);
    observation.close().unwrap();
}

fn immediate_case(family: Family, case: &str) {
    let (profile, refusal) = match case {
        "success" => (family.basic().into(), None),
        "disable" => (family.disable_fail().into(), None),
        "unknown" => (
            family.profile("return-unknown"),
            Some(DetachAttempt::Returned(0x8000_0051)),
        ),
        "max" => (
            family.profile("return-max"),
            Some(DetachAttempt::Returned(u32::MAX)),
        ),
        "throw" => (
            family.profile("throw"),
            Some(DetachAttempt::ProviderException),
        ),
        "disable-retry" => (
            match family {
                Family::Instrumentation => "instr-disable035-close-retry".into(),
                Family::Scheduling => family.profile("return-fail"),
            },
            Some(DetachAttempt::Returned(2)),
        ),
        _ => unreachable!(),
    };
    let session = Session::open(provider(), &profile, "").unwrap();
    let mut owner = family.open(&session);
    let enabled = matches!(case, "disable" | "disable-retry");
    if enabled {
        owner.enable().unwrap();
    }
    if let Some(attempt) = refusal {
        immediate(
            &mut *owner,
            snapshot(
                CloseDisposition::Retained,
                attempt,
                DetachCleanup::Retained,
                enabled,
            ),
        );
        assert!(owner.is_open());
        assert!(owner
            .view()
            .and_then(|mut view| view.send_keepalive())
            .is_err());
        family.calls(0, 1, usize::from(enabled));
    }
    session.close().unwrap(); // Retry also uses the original Control/attachment.
    let repeats_disable = case == "disable-retry" && matches!(family, Family::Instrumentation);
    immediate(&mut *owner, detached(case == "disable" || repeats_disable));
    assert!(!owner.is_open());
    immediate(&mut *owner, ABSENT);
    owner.close().unwrap();
    drop(owner);
    shutdown(5_000).unwrap();
    family.calls(
        1,
        usize::from(refusal.is_some()),
        usize::from(enabled) + usize::from(repeats_disable),
    );
    assert_eq!(count("library_unloaded"), 1);
}

fn buffer_guard(family: Family) {
    let session = Session::open(provider(), "registration020-success", "").unwrap();
    let mut owner = family.open(&session);
    let mut view = owner.view().unwrap();
    let mut buffer = session.open_host_buffer(16, -20).unwrap();
    view.register_buffer(&mut buffer).unwrap();
    immediate(
        &mut *owner,
        DetachResult {
            disposition: CloseDisposition::Rejected,
            ..ABSENT
        },
    );
    assert!(owner.is_open());
    family.calls(0, 0, 0);
    view.unregister_buffer(&mut buffer).unwrap(); // Admission remains open.
    buffer.close().unwrap();
    view.close().unwrap();
    owner.enable().unwrap();
    immediate(&mut *owner, detached(false));
    session.close().unwrap();
    shutdown(5_000).unwrap();
    family.calls(1, 0, 1);
}

fn legacy(family: Family, explicit: bool) {
    let profile = if explicit {
        family.profile("throw")
    } else {
        family.basic().into()
    };
    let session = Session::open(provider(), &profile, "").unwrap();
    let mut owner = family.open(&session);
    session.close().unwrap();
    if explicit {
        let error = owner.close().unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::ProviderFailed);
        assert!(error
            .diagnostic()
            .unwrap()
            .contains("provider state retained"));
        assert!(owner.is_open());
        owner.close().unwrap();
        immediate(&mut *owner, ABSENT);
    }
    drop(owner);
    shutdown(5_000).unwrap();
    family.calls(1, usize::from(explicit), 0);
}

fn deferred(family: Family, case: &str) -> bool {
    use DetachAttempt::{InProgress, Pending, ProviderException, Returned, Uncertain};
    let early = matches!(case, "uncertain-early" | "uncertain-early-sticky");
    let uncertain = early || case == "uncertain-late";
    let sticky = matches!(case, "pending-sticky" | "uncertain-early-sticky");
    let disable_failed = sticky || case == "deferred-disable";
    let boundaries = case == "boundaries";
    let (profile, attempt, cleanup) = match case {
        "boundaries" => (
            family.profile("boundaries"),
            Returned(0),
            DetachCleanup::Succeeded,
        ),
        "refusal" => (
            family.profile("return-max"),
            Returned(u32::MAX),
            DetachCleanup::Retained,
        ),
        "deferred-throw" => (
            family.profile("throw"),
            ProviderException,
            DetachCleanup::Retained,
        ),
        _ if uncertain => (
            (if sticky {
                family.disable_fail()
            } else {
                family.basic()
            })
            .into(),
            Uncertain,
            DetachCleanup::Uncertain,
        ),
        _ if disable_failed => (
            family.disable_fail().into(),
            Returned(0),
            DetachCleanup::Failed,
        ),
        "dispose" | "drop" => (family.basic().into(), Returned(0), DetachCleanup::Succeeded),
        _ => unreachable!(),
    };
    let retained = matches!(cleanup, DetachCleanup::Retained | DetachCleanup::Uncertain);
    let session = Session::open(provider(), &profile, "").unwrap();
    let mut owner = family.open(&session);
    if disable_failed {
        owner.enable().unwrap();
    }
    // Scheduling's failpoint also intercepts Enable's claim retirement.
    // Arm it after Enable and before starting the KeepAlive worker. In the
    // early sticky case it may also intercept the failed Disable's claim.
    if uncertain {
        env::set_var(
            match family {
                Family::Instrumentation => "AMS_MEL_TEST_INSTRUMENTATION_COMMON_FINISH_FAILURE",
                Family::Scheduling => "AMS_MEL_TEST_SCHEDULING_FINISH_FAILURE",
            },
            "exception",
        );
    }
    let mut view = owner.view().unwrap();
    let mut request = view.send_keepalive().unwrap();
    if sticky {
        assert_eq!(view.disable().unwrap_err().provider_return, Some(2));
    }
    let pin = Pin::loaded();
    if boundaries {
        pin.barrier(14, 0); // Detach entry.
        pin.barrier(13, 0); // Destruction after Return.
    }
    session.close().unwrap();
    if early {
        pin.release();
        assert_eq!(
            request.wait(5_000).unwrap_err().kind(),
            &ErrorKind::ProviderFailed
        );
    }
    let terminal = snapshot(CloseDisposition::Consumed, attempt, cleanup, disable_failed);
    let pending = snapshot(
        CloseDisposition::Consumed,
        Pending,
        DetachCleanup::Pending,
        sticky,
    );
    let (first, mut observation) = owner.close_with_result().unwrap();
    assert_eq!(first, if early { terminal } else { pending });
    assert!(observation.is_open());
    assert_eq!(observation.poll().unwrap(), first);
    assert_eq!(observation.wait(2).unwrap(), first); // Bounded read, not cancellation.
    assert!(!owner.is_open());
    assert!(view.send_keepalive().is_err());
    immediate(&mut *owner, ABSENT);
    drop(owner);
    if case == "dispose" {
        observation.close().unwrap();
        observation.close().unwrap();
        assert_eq!(observation.poll().unwrap(), UNAVAILABLE);
    }
    let observation = if matches!(case, "dispose" | "drop") {
        drop(observation);
        None
    } else {
        Some(observation)
    };
    family.calls(0, 0, usize::from(sticky));
    assert_eq!(count("keepalive_sent"), 1);
    if !early {
        assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
        pin.release();
    }
    if boundaries {
        let ticket = observation.as_ref().unwrap();
        pin.barrier(14, 1);
        let in_progress = ticket.poll();
        pin.barrier(14, 2);
        pin.barrier(13, 1);
        let returned = ticket.wait(2);
        pin.barrier(13, 2);
        assert_eq!(
            in_progress.unwrap(),
            DetachResult {
                attempt: InProgress,
                ..pending
            }
        );
        assert_eq!(
            returned.unwrap(),
            DetachResult {
                attempt: Returned(0),
                ..pending
            }
        );
    }
    let reply = request.wait(5_000);
    if cleanup == DetachCleanup::Succeeded {
        assert_eq!(
            reply.unwrap(),
            ReturnResult::Completed {
                value: CommandReturn::Success
            }
        );
    } else {
        assert_eq!(reply.unwrap_err().kind(), &ErrorKind::ProviderFailed);
    }
    request.close().unwrap();
    view.close().unwrap();
    if let Some(ticket) = &observation {
        assert_eq!(ticket.wait(5_000).unwrap(), terminal);
    }
    drop(pin);
    if retained {
        assert_eq!(shutdown(5).unwrap_err().kind(), &ErrorKind::Timeout);
    } else {
        shutdown(5_000).unwrap();
    }
    if let Some(ticket) = &observation {
        assert_eq!(ticket.poll().unwrap(), terminal);
    }
    assert_eq!(first, if early { terminal } else { pending });
    family.calls(
        usize::from(!retained),
        usize::from(retained && !uncertain),
        usize::from(disable_failed),
    );
    assert_eq!(count("library_unloaded"), usize::from(!retained));
    retained
}

#[test]
#[ignore = "subprocess entry"]
fn child() {
    let name = env::var(CASE).unwrap();
    let (family, case) = name.split_once('-').unwrap();
    let family = match family {
        "instr" => Family::Instrumentation,
        "sched" => Family::Scheduling,
        _ => unreachable!(),
    };
    let retained = match case {
        "example" => {
            example::run(&provider(), matches!(family, Family::Scheduling)).unwrap();
            false
        }
        "buffer" => {
            buffer_guard(family);
            false
        }
        "legacy" | "legacy-drop" => {
            legacy(family, case == "legacy");
            false
        }
        "success" | "unknown" | "max" | "throw" | "disable" | "disable-retry" => {
            immediate_case(family, case);
            false
        }
        _ => deferred(family, case),
    };
    println!("DETACH_DONE {name}");
    if retained {
        // These children verified deliberate process-lifetime retention, not
        // reclamation. Keep them distinct from normal leak-checked exits.
        std::io::stdout().flush().unwrap();
        // SAFETY: only the isolated child exits after its assertions.
        unsafe { _exit(0) }
    }
}

fn check_children(cases: &[&str]) {
    for family in ["instr", "sched"] {
        for case in cases {
            let name = format!("{family}-{case}");
            let dir =
                env::temp_dir().join(format!("ams-rust-detach-{}-{name}", std::process::id()));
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
            let deadline = Instant::now() + Duration::from_secs(30);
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
                status.is_some_and(|s| s.success())
                    && stdout.contains(&format!("DETACH_DONE {name}")),
                "{name}: {status:?} (None means watchdog expiry)\n{stdout}\n{}\n{}\nlogs: {dir:?}",
                fs::read_to_string(stderr).unwrap(),
                fs::read_to_string(log).unwrap()
            );
            fs::remove_dir_all(dir).unwrap();
        }
    }
}

#[test]
fn typed_detach_immediate_retry_and_buffer() {
    check_children(&[
        "success",
        "unknown",
        "max",
        "throw",
        "disable",
        "disable-retry",
        "buffer",
        "legacy",
        "legacy-drop",
    ]);
}

#[test]
fn typed_detach_deferred_phases_and_disposal() {
    check_children(&[
        "boundaries",
        "pending-sticky",
        "deferred-disable",
        "drop",
        "dispose",
        "example",
    ]);
}

#[test]
fn typed_detach_deferred_failure_and_uncertainty() {
    check_children(&[
        "refusal",
        "deferred-throw",
        "uncertain-early",
        "uncertain-early-sticky",
        "uncertain-late",
    ]);
}
