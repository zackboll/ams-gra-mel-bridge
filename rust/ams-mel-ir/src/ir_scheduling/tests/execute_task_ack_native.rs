//! Real facade handles injected through the private seams. Each case runs in
//! its own child process: the compiled mock keeps one process-wide
//! ExecuteTaskAck callback slot, which in-process tests also use.
use super::*;
use std::{env, ffi::c_void, process::Command};

unsafe extern "C" {
    fn dlopen(path: *const c_char, flags: i32) -> *mut c_void;
    fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void;
    fn dlclose(handle: *mut c_void) -> i32;
}

const CASE: &str = "RUST_EXECUTE_TASK_ACK_PRIVATE_CASE";

thread_local! {
    static OWNER_RELEASES: Cell<usize> = const { Cell::new(0) };
    static EVENT_RELEASES: Cell<usize> = const { Cell::new(0) };
}

/// Counts, then forwards to the real native owner Close.
unsafe extern "C" fn counted_owner_close(
    out: *mut *mut Meta,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    OWNER_RELEASES.with(|count| count.set(count.get() + 1));
    // SAFETY: forwards the caller's exact arguments to the native operation.
    unsafe { sys::ams_mel_ir_scheduling_execute_task_ack_close(out, d, c, r) }
}

/// Counts, then forwards to the real native event Close.
unsafe extern "C" fn counted_event_close(
    out: *mut *mut Event,
    d: *mut c_char,
    c: usize,
    r: *mut usize,
) -> i32 {
    EVENT_RELEASES.with(|count| count.set(count.get() + 1));
    // SAFETY: forwards the caller's exact arguments to the native operation.
    unsafe { sys::ams_mel_ir_scheduling_execute_task_ack_event_close(out, d, c, r) }
}

static COUNTED_OPS: EventOps<Event, Raw> = EventOps {
    view: sys::ams_mel_ir_scheduling_execute_task_ack_event_view,
    release: counted_event_close,
};

fn provider() -> std::path::PathBuf {
    env::var_os("AMS_MEL_TEST_PROVIDER_DIR")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../native/build-tests/test-providers")
        })
        .join("libmock_ir_provider.so")
}

struct Mock(*mut c_void);

impl Mock {
    fn pin() -> Self {
        let path = std::ffi::CString::new(provider().as_os_str().as_encoded_bytes()).unwrap();
        // SAFETY: NUL-terminated path; RTLD_NOW | RTLD_NOLOAD never loads a new DSO.
        let raw = unsafe { dlopen(path.as_ptr(), 2 | 4) };
        assert!(!raw.is_null());
        Self(raw)
    }

    fn deliver(&self, command_id: u32, request_id: u32) -> i32 {
        // SAFETY: exact mock-only hook signature; the DSO is pinned.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_ack_deliver".as_ptr());
            assert!(!symbol.is_null());
            let deliver: unsafe extern "C" fn(u32, u32, u32) -> i32 = mem::transmute(symbol);
            deliver(command_id, request_id, 0)
        }
    }

    fn registrations(&self) -> u32 {
        // SAFETY: exact mock-only counter signature; the DSO is pinned.
        unsafe {
            let symbol = dlsym(self.0, c"mock_scheduling_ack_registrations".as_ptr());
            assert!(!symbol.is_null());
            let count: unsafe extern "C" fn() -> u32 = mem::transmute(symbol);
            count()
        }
    }
}

impl Drop for Mock {
    fn drop(&mut self) {
        // SAFETY: releases this test's single loader reference.
        let _ = unsafe { dlclose(self.0) };
    }
}

#[test]
fn isolated_native_controls() {
    for case in ["unexpected-owner", "unexpected-event"] {
        let output = Command::new("timeout")
            .args(["--kill-after=2s", "45s"])
            .arg(env::current_exe().unwrap())
            .args([
                "--exact",
                "ir_scheduling::execute_task_ack::tests::native::child",
                "--ignored",
                "--nocapture",
            ])
            .env(CASE, case)
            .output()
            .unwrap();
        let stdout = String::from_utf8_lossy(&output.stdout);
        assert!(
            output.status.success() && stdout.contains("ACK_PRIVATE_COMPLETE"),
            "{case}: {}\n{stdout}\n{}",
            output.status,
            String::from_utf8_lossy(&output.stderr)
        );
    }
}

#[test]
#[ignore = "private process-isolated native probe entry"]
fn child() {
    match env::var(CASE).unwrap().as_str() {
        "unexpected-owner" => unexpected_owner(),
        "unexpected-event" => unexpected_event(),
        other => panic!("unknown case {other}"),
    }
    println!("ACK_PRIVATE_COMPLETE");
}

/// Opens a real Scheduling owner and a first real ExecuteTaskAck consumer
/// through the safe API on the synchronous-delivery fixture.
fn config() -> SchedulingConfig {
    SchedulingConfig::new(
        UciId::new([0xa5; 16], "ack channel").unwrap(),
        UciId::new([0x5a; 16], "ack platform").unwrap(),
        ComponentLocation::new(0.0, 0.0, 0.0, "station", "mock").unwrap(),
    )
}

fn open_fixture() -> (Session, SchedulingChannel, Mock) {
    let session = Session::open(provider(), "sched-ack-sync", "").unwrap();
    let channel = session.open_scheduling_channel(&config()).unwrap();
    let mock = Mock::pin();
    (session, channel, mock)
}

/// A real native owner, unexpectedly published by a failed or contradictory
/// Open, receives exactly one counted native release and Open is not replayed.
fn unexpected_owner() {
    let (session, mut channel, mock) = open_fixture();
    let mut real = channel.open_execute_task_ack(8).unwrap();
    assert_eq!(mock.registrations(), 1);
    for (status, registration, bytes, expected) in [
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            sys::AMS_MEL_IR_RETURN_NOT_SUPPORTED,
            b"refused\0".as_slice(),
            ErrorKind::ProviderFailed,
        ),
        (
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            u32::MAX,
            b"threw\0".as_slice(),
            ErrorKind::ProviderException,
        ),
        (
            sys::AMS_MEL_OK,
            77,
            b"\0".as_slice(),
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_OK,
            sys::AMS_MEL_IR_RETURN_FAIL,
            b"\0".as_slice(),
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_OK,
            sys::AMS_MEL_IR_RETURN_SUCCESS,
            b"unexpected\0".as_slice(),
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            sys::AMS_MEL_IR_RETURN_FAIL,
            b"\xff\0".as_slice(),
            ErrorKind::InvalidUtf8,
        ),
    ] {
        let before = OWNER_RELEASES.with(Cell::get);
        let calls = Cell::new(0);
        let error = ExecuteTaskAckStream::open_with(2, counted_owner_close, |out, reg, d, c, r| {
            calls.set(calls.get() + 1);
            // SAFETY: transfer a live real owner into the guarded output
            // slot; the donor is disarmed and never releases it again.
            unsafe {
                assert!((*out).is_null());
                *out = mem::replace(&mut real.owner.raw, ptr::null_mut());
                *reg = registration;
                assert!(bytes.len() <= c);
                ptr::copy_nonoverlapping(bytes.as_ptr(), d.cast(), bytes.len());
                *r = bytes.len();
            }
            status
        })
        .unwrap_err();
        assert_eq!(calls.get(), 1, "no replay");
        assert_eq!(error.error().kind(), &expected);
        assert_eq!(OWNER_RELEASES.with(Cell::get), before + 1);
        // Fresh real owner for the next row: a second registration on the
        // same Scheduling owner is refused, so use a new channel each time.
        channel.close().unwrap();
        channel = session.open_scheduling_channel(&config()).unwrap();
        real = channel.open_execute_task_ack(8).unwrap();
    }
    real.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
    assert_eq!(
        mock.registrations(),
        7,
        "only real Opens reached the provider"
    );
}

/// A real native event published with a Receive error, or with a malformed
/// view, receives exactly one counted native release; the queue keeps order.
fn unexpected_event() {
    let (session, mut channel, mock) = open_fixture();
    let mut stream = channel.open_execute_task_ack(8).unwrap();
    let raw = stream.owner.raw;
    let statuses = [
        sys::AMS_MEL_TIMEOUT,
        sys::AMS_MEL_STREAM_STOPPED,
        sys::AMS_MEL_INTERNAL_ERROR,
    ];
    for status in statuses {
        let before = EVENT_RELEASES.with(Cell::get);
        let error = stream
            .receive_with(&COUNTED_OPS, |out, d, c, r| {
                // SAFETY: real live owner; a real event is published and then
                // the status is replaced with a contradictory failure.
                let actual = unsafe {
                    sys::ams_mel_ir_scheduling_execute_task_ack_receive(raw, 0, out, d, c, r)
                };
                assert_eq!(actual, sys::AMS_MEL_OK);
                // SAFETY: the real call wrote a valid empty diagnostic.
                unsafe { assert!(!(*out).is_null()) };
                status
            })
            .unwrap_err();
        assert_eq!(
            error.kind(),
            crate::error_from_status(status, None, None).kind()
        );
        assert_eq!(EVENT_RELEASES.with(Cell::get), before + 1);
    }
    // The fourth synchronous acknowledgement is still next, in FIFO order.
    assert_eq!(
        stream
            .receive_with(&COUNTED_OPS, |out, d, c, r| {
                // SAFETY: real live owner and guarded output slots.
                unsafe { sys::ams_mel_ir_scheduling_execute_task_ack_receive(raw, 0, out, d, c, r) }
            })
            .unwrap(),
        ExecuteTaskAck {
            command_id: 7,
            request_id: 0xffff_fff0
        }
    );
    assert_eq!(EVENT_RELEASES.with(Cell::get), statuses.len() + 1);
    assert_eq!(mock.deliver(0xdead_beef, 0x00c0_ffee), 1);
    assert_eq!(
        stream.receive(0).unwrap(),
        ExecuteTaskAck {
            command_id: 0xdead_beef,
            request_id: 0x00c0_ffee
        }
    );
    assert_eq!(stream.receive(0).unwrap_err().kind(), &ErrorKind::Timeout);
    stream.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
}
