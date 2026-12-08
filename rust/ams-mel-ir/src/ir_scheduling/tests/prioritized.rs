use super::*;
use crate::test_allocator::FAIL_SIZE;
use std::sync::Mutex;

// Tests that dispatch through the compiled mock share its process-wide counter.
static PRIORITIZED_MOCK: Mutex<()> = Mutex::new(());

const TASKS: [TaskKind; 17] = [
    TaskKind::NoTask,
    TaskKind::AbortTask,
    TaskKind::IrstCamCal,
    TaskKind::CamCal,
    TaskKind::IrstBoresight,
    TaskKind::Idle,
    TaskKind::IrstScan,
    TaskKind::IrstPosition,
    TaskKind::IrstStt,
    TaskKind::IrstMtt,
    TaskKind::IrstUpdate,
    TaskKind::Reserved1,
    TaskKind::Reserved2,
    TaskKind::Reserved3,
    TaskKind::Reserved4,
    TaskKind::Reserved5,
    TaskKind::Reserved6,
];

fn track(i: usize) -> SchedulingTrackData {
    let n = i as u64;
    SchedulingTrackData {
        timestamp_ns: [i64::MIN, i64::MAX, 0, -1][i % 4],
        // Every fourth entry repeats ID 7; duplicates must survive unchanged.
        track_id: [i32::MIN, i32::MAX, -(i as i32), 7][i % 4],
        irst_priority: u32::MAX - i as u32,
        reserved_priority: 0x8000_0000 + i as u32,
        irst_precedence: i as u32,
        reserved_precedence: u32::MAX ^ i as u32,
        is_skippable: i & 1 == 1,
        maintain_outside_fos: i & 2 == 2,
        irst_track_id: [i32::MAX, i32::MIN, 0, -(i as i32)][i % 4],
        position: RangeAzimuthElevation {
            range_m: if i == 0 { -0.0 } else { i as f64 + 0.5 },
            azimuth_rad: f64::INFINITY,
            elevation_rad: f64::from_bits(0x7ff8_0000_0000_0001 + n),
            range_rate_mps: f64::from_bits(1 + n),
        },
        velocity: RangeAzimuthElevation {
            range_m: f64::NEG_INFINITY,
            azimuth_rad: f64::from_bits(0xfff4_0000_0000_0000 + n),
            elevation_rad: -(i as f64) - 0.25,
            range_rate_mps: f64::from_bits(0x8000_0000_0000_0000 | n),
        },
        task: TASKS[i % TASKS.len()],
        command_id: 0xf000_0000 + i as u32,
    }
}

fn command(length: usize, track_count: u32) -> SchedulingPrioritizedTrackListCommand {
    SchedulingPrioritizedTrackListCommand {
        schedule_time_ns: i64::MIN,
        time_to_live_ns: i64::MAX,
        command_id: u32::MAX,
        track_count,
        tracks: (0..length).map(track).collect(),
    }
}

fn range_bits(value: &sys::AmsMelIrRangeAzElV1) -> [u64; 4] {
    [
        value.range_m.to_bits(),
        value.azimuth_rad.to_bits(),
        value.elevation_rad.to_bits(),
        value.range_rate_mps.to_bits(),
    ]
}

fn expected_range_bits(value: &RangeAzimuthElevation) -> [u64; 4] {
    [
        value.range_m.to_bits(),
        value.azimuth_rad.to_bits(),
        value.elevation_rad.to_bits(),
        value.range_rate_mps.to_bits(),
    ]
}

fn assert_raw_track(raw: &sys::AmsMelIrTrackDataV1, expected: &SchedulingTrackData, i: usize) {
    assert_eq!(raw.timestamp_ns, expected.timestamp_ns, "{i}");
    assert_eq!(raw.track_id, expected.track_id, "{i}");
    assert_eq!(raw.irst_priority, expected.irst_priority, "{i}");
    assert_eq!(raw.reserved_priority, expected.reserved_priority, "{i}");
    assert_eq!(raw.irst_precedence, expected.irst_precedence, "{i}");
    assert_eq!(raw.reserved_precedence, expected.reserved_precedence, "{i}");
    assert_eq!(raw.is_skippable, u32::from(expected.is_skippable), "{i}");
    assert_eq!(
        raw.maintain_outside_fos,
        u32::from(expected.maintain_outside_fos),
        "{i}"
    );
    assert_eq!(raw.irst_track_id, expected.irst_track_id, "{i}");
    assert_eq!(
        range_bits(&raw.position),
        expected_range_bits(&expected.position),
        "{i}"
    );
    assert_eq!(
        range_bits(&raw.velocity),
        expected_range_bits(&expected.velocity),
        "{i}"
    );
    assert_eq!(raw.task, expected.task as u32, "{i}");
    assert_eq!(raw.command_id, expected.command_id, "{i}");
}

#[test]
fn every_published_task_value_and_upstream_defaults() {
    let published = [
        sys::AMS_MEL_IR_TASK_NO_TASK,
        sys::AMS_MEL_IR_TASK_ABORT_TASK,
        sys::AMS_MEL_IR_TASK_IRST_CAM_CAL,
        sys::AMS_MEL_IR_TASK_CAM_CAL,
        sys::AMS_MEL_IR_TASK_IRST_BORESIGHT,
        sys::AMS_MEL_IR_TASK_IDLE,
        sys::AMS_MEL_IR_TASK_IRST_SCAN,
        sys::AMS_MEL_IR_TASK_IRST_POSITION,
        sys::AMS_MEL_IR_TASK_IRST_STT,
        sys::AMS_MEL_IR_TASK_IRST_MTT,
        sys::AMS_MEL_IR_TASK_IRST_UPDATE,
        sys::AMS_MEL_IR_TASK_RESERVED_1,
        sys::AMS_MEL_IR_TASK_RESERVED_2,
        sys::AMS_MEL_IR_TASK_RESERVED_3,
        sys::AMS_MEL_IR_TASK_RESERVED_4,
        sys::AMS_MEL_IR_TASK_RESERVED_5,
        sys::AMS_MEL_IR_TASK_RESERVED_6,
    ];
    // Seventeen distinct alternatives, 0..=16; NumTaskTypes (17) is absent.
    assert_eq!(TASKS.map(|task| task as u32), published);
    assert_eq!(published, std::array::from_fn(|i| i as u32));
    for task in TASKS {
        let raw = raw_tracks(&[SchedulingTrackData {
            task,
            ..Default::default()
        }])
        .unwrap();
        assert_eq!(raw[0].task, task as u32);
    }
    // Rust defaults equal the upstream TrackData and command defaults.
    let default = raw_tracks(&[SchedulingTrackData::default()]).unwrap()[0];
    assert_eq!(default.task, sys::AMS_MEL_IR_TASK_NO_TASK);
    assert_eq!(
        (
            default.timestamp_ns,
            default.track_id,
            default.irst_track_id
        ),
        (0, 0, 0)
    );
    assert_eq!((default.is_skippable, default.maintain_outside_fos), (0, 0));
    assert_eq!(range_bits(&default.position), [0; 4]);
    assert_eq!(range_bits(&default.velocity), [0; 4]);
    let empty = SchedulingPrioritizedTrackListCommand::default();
    assert_eq!((empty.track_count, empty.tracks.len()), (0, 0));
}

#[test]
fn complete_conversion_with_independent_count_and_length() {
    // Empty, nonempty, beyond 255, and deliberately inconsistent counts.
    for (length, track_count) in [
        (0, 0),
        (0, u32::MAX),
        (1, 0),
        (3, 999),
        (255, 255),
        (256, 1),
        (4097, 2),
    ] {
        let command = command(length, track_count);
        let tracks = raw_tracks(&command.tracks).unwrap();
        assert_eq!(tracks.len(), length);
        assert_eq!(tracks.capacity(), length, "exact fallible reservation");
        let raw = raw_prioritized_command(&command, &tracks);
        assert_eq!(raw.schedule_time_ns, i64::MIN);
        assert_eq!(raw.time_to_live_ns, i64::MAX);
        assert_eq!(raw.command_id, u32::MAX);
        assert_eq!(raw.track_count, track_count);
        assert_eq!(raw.tracks.size, length);
        if length == 0 {
            assert!(raw.tracks.data.is_null(), "NULL only for an empty span");
        } else {
            assert_eq!(raw.tracks.data, tracks.as_ptr());
        }
        for (i, (raw, expected)) in tracks.iter().zip(&command.tracks).enumerate() {
            assert_raw_track(raw, expected, i);
        }
    }
    // Order and duplicate IDs are preserved without sorting or deduplication.
    let reversed: Vec<_> = (0..8).rev().map(track).collect();
    let raw = raw_tracks(&reversed).unwrap();
    assert_eq!(
        raw.iter().map(|t| t.command_id).collect::<Vec<_>>(),
        (0..8).rev().map(|i| 0xf000_0000 + i).collect::<Vec<_>>()
    );
    assert_eq!(raw.iter().filter(|t| t.track_id == 7).count(), 2);
}

#[test]
fn track_storage_allocation_failure_is_reported_before_dispatch() {
    let command = command(5, 5);
    FAIL_SIZE.with(|size| size.set(5 * mem::size_of::<sys::AmsMelIrTrackDataV1>()));
    let error = send_prioritized_with(&command, |_, _, _, _, _| {
        panic!("dispatch must not follow failed preparation")
    })
    .unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::InternalError);
    assert_eq!(
        error.diagnostic(),
        Some("unable to allocate owned prioritized track storage")
    );
    // Preparation failure did not alter the caller's command (NaN-safe bits).
    let after = raw_tracks(&command.tracks).unwrap();
    for (i, (raw, expected)) in after.iter().zip(&self::command(5, 5).tracks).enumerate() {
        assert_raw_track(raw, expected, i);
    }
}

#[test]
fn submission_receives_stable_complete_storage_exactly_once() {
    let command = command(300, 7);
    let mut calls = 0;
    let error = send_prioritized_with(&command, |raw, out, d, _, r| {
        calls += 1;
        assert!(out.is_null(), "output slot starts null");
        assert_eq!(raw.track_count, 7);
        assert_eq!(raw.tracks.size, 300);
        // SAFETY: the span is the helper's live, initialized storage.
        let tracks = unsafe { slice::from_raw_parts(raw.tracks.data, raw.tracks.size) };
        for (i, (raw, expected)) in tracks.iter().zip(&command.tracks).enumerate() {
            assert_raw_track(raw, expected, i);
        }
        // SAFETY: writable diagnostic buffer and length slot.
        unsafe {
            *d = 0;
            *r = 1;
        }
        sys::AMS_MEL_OK
    })
    .unwrap_err();
    assert_eq!(calls, 1);
    assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
    assert_eq!(
        error.diagnostic(),
        Some("Scheduling PrioritizedTrackListCmd succeeded without a request owner")
    );
}

#[test]
fn unexpected_owner_gets_one_cleanup_and_no_replay() {
    let _fixture = PRIORITIZED_MOCK.lock().unwrap();
    let session = Session::open(mock_provider(), "sched-prioritized-accepted", "").unwrap();
    let mut channel = session.open_scheduling_channel(&config()).unwrap();
    channel.enable().unwrap();
    for (status, bytes, size, kind) in [
        (
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            b"send threw\0".as_slice(),
            11,
            ErrorKind::ProviderException,
        ),
        (
            sys::AMS_MEL_INTERNAL_ERROR,
            b"publication failed\0".as_slice(),
            19,
            ErrorKind::InternalError,
        ),
        (
            sys::AMS_MEL_OK,
            b"unexpected\0".as_slice(),
            11,
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_OK,
            b"".as_slice(),
            0,
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_OK,
            b"".as_slice(),
            DIAGNOSTIC_CAPACITY + 1,
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            b"unterminated".as_slice(),
            12,
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            b"a\0b\0".as_slice(),
            4,
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            b"\xff\0".as_slice(),
            2,
            ErrorKind::InvalidUtf8,
        ),
    ] {
        // A real admitted request supplies the unexpected owner, so cleanup
        // exercises native Close rather than an invented pointer.
        let mut real = channel.send_prioritized_tracks(&command(2, 9)).unwrap();
        assert_eq!(
            real.wait(5_000).unwrap(),
            TrackListResult::Completed {
                response: TrackListResponse::Accepted
            }
        );
        let before = TRACK_LIST_CLEANUPS.with(|count| count.get());
        let mut calls = 0;
        let error = submit_track_list_with(|out, d, c, r| {
            calls += 1;
            assert!(out.is_null());
            *out = mem::replace(&mut real.raw, ptr::null_mut());
            assert!(bytes.len() <= c);
            // SAFETY: writable diagnostic storage for this call.
            unsafe {
                ptr::copy_nonoverlapping(bytes.as_ptr(), d.cast(), bytes.len());
                *r = size;
            }
            status
        })
        .unwrap_err();
        assert_eq!(calls, 1, "no replay for a larger diagnostic");
        assert_eq!(error.kind(), &kind);
        assert_eq!(TRACK_LIST_CLEANUPS.with(|count| count.get()), before + 1);
        drop(real); // Already disarmed: no second cleanup.
        assert_eq!(TRACK_LIST_CLEANUPS.with(|count| count.get()), before + 1);
        if kind == ErrorKind::ProviderException {
            assert_eq!(error.diagnostic(), Some("send threw"));
        }
    }
    channel.close().unwrap();
    session.close().unwrap();
}

#[test]
fn native_rejects_unrepresentable_raw_values_before_dispatch() {
    let _fixture = PRIORITIZED_MOCK.lock().unwrap();
    let session = Session::open(mock_provider(), "sched-prioritized-accepted", "").unwrap();
    let mut channel = session.open_scheduling_channel(&config()).unwrap();
    channel.enable().unwrap();
    let command = command(3, 3);
    // Safe Rust cannot construct these values; inject them into ABI records.
    for (task, skippable, maintain) in [(17, 0, 0), (u32::MAX, 0, 0), (0, 2, 0), (0, 0, u32::MAX)] {
        let mut tracks = raw_tracks(&command.tracks).unwrap();
        tracks[2].task = task;
        tracks[2].is_skippable = skippable;
        tracks[2].maintain_outside_fos = maintain;
        let raw = raw_prioritized_command(&command, &tracks);
        let error = submit_track_list_with(|out, d, c, r| {
            // SAFETY: live channel, initialized records and writable outputs.
            unsafe {
                sys::ams_mel_ir_scheduling_send_prioritized_tracks(channel.raw, &raw, out, d, c, r)
            }
        })
        .unwrap_err();
        assert_eq!(error.kind(), &ErrorKind::InvalidArgument);
        assert_eq!(
            error.diagnostic(),
            Some("invalid or unrepresentable PrioritizedTrackListCmd")
        );
    }
    // A subsequent valid submission proves validation consumed no admission.
    let mut request = channel.send_prioritized_tracks(&command).unwrap();
    assert!(request.wait(5_000).is_ok());
    request.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
}

#[test]
fn receipt_is_independent_of_update_track_list_metadata() {
    use std::ffi::{c_void, CString};
    unsafe extern "C" {
        fn dlopen(path: *const c_char, flags: i32) -> *mut c_void;
        fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void;
        fn dlclose(handle: *mut c_void) -> i32;
    }
    struct Pin(*mut c_void);
    impl Drop for Pin {
        fn drop(&mut self) {
            // SAFETY: releases one test-only loader reference.
            unsafe { dlclose(self.0) };
        }
    }
    let _fixture = PRIORITIZED_MOCK.lock().unwrap();
    let provider = mock_provider();
    let session = Session::open(&provider, "sched-prioritized-update-independent", "").unwrap();
    let mut channel = session.open_scheduling_channel(&config()).unwrap();
    channel.enable().unwrap();
    let mut command = command(2, 42);
    command.command_id = 42;
    let mut request = channel.send_prioritized_tracks(&command).unwrap();
    assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
    let path = CString::new(provider.as_os_str().as_encoded_bytes()).unwrap();
    let (d, r) = (ptr::null_mut(), ptr::null_mut());
    // SAFETY: serial raw calls on live owners; the pin retains the mock while
    // its delivery and release hooks execute.
    unsafe {
        let pin = Pin(dlopen(path.as_ptr(), 2 | 4)); // RTLD_NOW | RTLD_NOLOAD
        assert!(!pin.0.is_null());
        let deliver = dlsym(pin.0, c"mock_scheduling_update_deliver".as_ptr());
        let release = dlsym(pin.0, c"mock_completion_release_family".as_ptr());
        assert!(!deliver.is_null() && !release.is_null());
        let deliver: unsafe extern "C" fn(u32, u32, i32) -> i32 = mem::transmute(deliver);
        let release: unsafe extern "C" fn(u32, u32) -> i32 = mem::transmute(release);
        assert_eq!(deliver(42, 3, 0), 0, "submission registered no callback");
        let mut stream = ptr::null_mut();
        assert_eq!(
            sys::ams_mel_ir_scheduling_update_track_list_open(
                channel.raw,
                2,
                &mut stream,
                ptr::null_mut(),
                d,
                0,
                r
            ),
            sys::AMS_MEL_OK
        );
        // An Accepted metadata payload with a matching ID cannot complete,
        // or change, the future's own receipt.
        assert_eq!(
            deliver(42, sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED, 0),
            1
        );
        assert_eq!(request.wait(0).unwrap_err().kind(), &ErrorKind::Timeout);
        let mut event = ptr::null_mut();
        assert_eq!(
            sys::ams_mel_ir_scheduling_update_track_list_receive(stream, 0, &mut event, d, 0, r),
            sys::AMS_MEL_OK
        );
        let mut view = ptr::null();
        assert_eq!(
            sys::ams_mel_ir_scheduling_update_track_list_event_view(event, &mut view, d, 0, r),
            sys::AMS_MEL_OK
        );
        let view = view.as_ref().unwrap();
        assert_eq!((view.command_id, view.response), (42, 3));
        assert_eq!(
            sys::ams_mel_ir_scheduling_update_track_list_event_close(&mut event, d, 0, r),
            sys::AMS_MEL_OK
        );
        assert_eq!(release(19, 1), 1);
        let rejected = TrackListResult::Completed {
            response: TrackListResponse::Rejected,
        };
        assert_eq!(request.wait(5_000).unwrap(), rejected);
        // Later metadata cannot mutate the cached receipt; completion queued none.
        assert_eq!(
            sys::ams_mel_ir_scheduling_update_track_list_receive(stream, 0, &mut event, d, 0, r),
            sys::AMS_MEL_TIMEOUT
        );
        assert_eq!(
            deliver(42, sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED, 0),
            1
        );
        assert_eq!(request.wait(0).unwrap(), rejected);
        assert_eq!(
            sys::ams_mel_ir_scheduling_update_track_list_close(&mut stream, d, 0, r),
            sys::AMS_MEL_OK
        );
    }
    request.close().unwrap();
    channel.close().unwrap();
    session.close().unwrap();
}

/// Scripted native Wait output: status, result fields and exact bytes written.
#[derive(Clone)]
struct Reply {
    status: i32,
    value: u32,
    code: u32,
    payload: Vec<u8>,
    required: usize,
}

impl Reply {
    fn new(status: i32, value: u32, code: u32, description: &[u8]) -> Self {
        let mut payload = description.to_vec();
        payload.push(0);
        Self {
            status,
            value,
            code,
            required: payload.len(),
            payload,
        }
    }
}

/// Runs the typed Wait against replies, returning the result and call timeouts.
fn scripted(replies: &[Reply]) -> (Result<TrackListResult, Error>, Vec<u32>) {
    let calls = std::cell::RefCell::new(Vec::new());
    let result = wait_for_track_list_with(250, |timeout, result, d, capacity, required| {
        let index = calls.borrow().len();
        calls.borrow_mut().push(timeout);
        let reply = &replies[index.min(replies.len() - 1)];
        *result = sys::AmsMelIrTrackListResultV1 {
            value: reply.value,
            error_code: reply.code,
        };
        *required = reply.required;
        // Truncate like native code: payload prefix plus a terminator.
        let copied = reply.payload.len().min(capacity);
        // SAFETY: at most `capacity` bytes into helper-owned storage.
        unsafe {
            ptr::copy_nonoverlapping(reply.payload.as_ptr(), d.cast(), copied);
            if copied < reply.payload.len() && copied > 0 {
                *d.add(copied - 1) = 0;
            }
        }
        reply.status
    });
    (result, calls.into_inner())
}

#[test]
fn every_receipt_is_a_completed_payload() {
    for (raw, response) in [
        (
            sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE,
            TrackListResponse::None,
        ),
        (
            sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED,
            TrackListResponse::Rejected,
        ),
        (
            sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED,
            TrackListResponse::RejectedExpired,
        ),
        (
            sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED,
            TrackListResponse::Accepted,
        ),
    ] {
        let (result, calls) = scripted(&[Reply::new(sys::AMS_MEL_OK, raw, 0, b"")]);
        let result = result.unwrap();
        assert_eq!(result, TrackListResult::Completed { response });
        assert_eq!(result.description_bytes(), None);
        assert_eq!(calls, [250]);
    }
}

#[test]
fn mel_rejection_preserves_exact_description_bytes() {
    let long_binary: Vec<u8> = (0..=255_u8)
        .cycle()
        .take(3 * WAIT_DIAGNOSTIC_CAPACITY)
        .collect();
    let mut native_fixture = b"err\0\xff".to_vec();
    native_fixture.extend(std::iter::repeat_n(b'x', 1024));
    let exact_fit = vec![b'q'; WAIT_DIAGNOSTIC_CAPACITY - 1];
    let one_over = vec![b'r'; WAIT_DIAGNOSTIC_CAPACITY];
    for (code, raw_code, description) in [
        (MelErrorCode::None, sys::AMS_MEL_ERROR_NONE, b"".to_vec()),
        (
            MelErrorCode::InvalidId,
            sys::AMS_MEL_ERROR_INVALID_ID,
            b"\0".to_vec(),
        ),
        (
            MelErrorCode::InvalidState,
            sys::AMS_MEL_ERROR_INVALID_STATE,
            native_fixture,
        ),
        (
            MelErrorCode::InvalidParameters,
            sys::AMS_MEL_ERROR_INVALID_PARAMETERS,
            b"\xc3\x28 bad utf-8 \0\0 tail".to_vec(),
        ),
        (
            MelErrorCode::InsufficientPermissions,
            sys::AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS,
            "é🛰 valid".as_bytes().to_vec(),
        ),
        (
            MelErrorCode::InsufficientResources,
            sys::AMS_MEL_ERROR_INSUFFICIENT_RESOURCES,
            exact_fit,
        ),
        (
            MelErrorCode::InsufficientLocalResources,
            sys::AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES,
            one_over,
        ),
        (
            MelErrorCode::InsufficientRemoteResources,
            sys::AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES,
            long_binary,
        ),
        (
            MelErrorCode::Unsupported,
            sys::AMS_MEL_ERROR_UNSUPPORTED,
            b"unsupported".to_vec(),
        ),
    ] {
        let reply = Reply::new(
            sys::AMS_MEL_COMMAND_REJECTED,
            u32::MAX,
            raw_code,
            &description,
        );
        let (result, calls) = scripted(&[reply.clone(), reply]);
        let result = result.unwrap();
        let oversized = description.len() + 1 > WAIT_DIAGNOSTIC_CAPACITY;
        assert_eq!(calls, if oversized { vec![250, 0] } else { vec![250] });
        assert_eq!(result.description_bytes(), Some(description.as_slice()));
        assert_eq!(
            result.description_utf8().unwrap().ok(),
            std::str::from_utf8(&description).ok()
        );
        assert_eq!(result, TrackListResult::Rejected { code, description });
    }
}

#[test]
fn non_rejection_statuses_keep_ordinary_utf8_diagnostics() {
    let long = "deferred Scheduling cleanup failed ".repeat(30);
    for (status, message, kind) in [
        (
            sys::AMS_MEL_PROVIDER_EXCEPTION,
            "mock prioritized future exception".to_owned(),
            ErrorKind::ProviderException,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            "provider returned null or unowned successful TrackListResponse".to_owned(),
            ErrorKind::ProviderFailed,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            long.clone(),
            ErrorKind::ProviderFailed,
        ),
        (
            sys::AMS_MEL_INTERNAL_ERROR,
            String::new(),
            ErrorKind::InternalError,
        ),
    ] {
        let reply = Reply::new(status, u32::MAX, u32::MAX, message.as_bytes());
        let (result, calls) = scripted(&[reply.clone(), reply]);
        let error = result.unwrap_err();
        assert_eq!(error.kind(), &kind);
        // The shared Error stores an empty diagnostic as absent.
        assert_eq!(
            error.diagnostic(),
            Some(message.as_str()).filter(|m| !m.is_empty())
        );
        assert_eq!(error.diagnostic_required(), Some(message.len() + 1));
        assert_eq!(calls.len(), if message == long { 2 } else { 1 });
    }
    // Ordinary statuses still reject embedded NUL and invalid UTF-8.
    for (bytes, kind) in [
        (b"a\0b".as_slice(), ErrorKind::ProtocolInconsistency),
        (b"\xff".as_slice(), ErrorKind::InvalidUtf8),
    ] {
        let reply = Reply::new(sys::AMS_MEL_PROVIDER_FAILED, 0, 0, bytes);
        assert_eq!(scripted(&[reply]).0.unwrap_err().kind(), &kind);
    }
}

#[test]
fn timeout_is_retryable_and_never_rereads() {
    let short = Reply::new(sys::AMS_MEL_TIMEOUT, u32::MAX, u32::MAX, b"");
    let (result, calls) = scripted(&[short]);
    assert_eq!(result.unwrap_err().kind(), &ErrorKind::Timeout);
    assert_eq!(calls, [250]);
    let long = Reply::new(
        sys::AMS_MEL_TIMEOUT,
        0,
        0,
        &[b't'; 2 * WAIT_DIAGNOSTIC_CAPACITY],
    );
    let (result, calls) = scripted(&[long]);
    let error = result.unwrap_err();
    assert_eq!(error.kind(), &ErrorKind::Timeout);
    assert_eq!(
        error.diagnostic_required(),
        Some(2 * WAIT_DIAGNOSTIC_CAPACITY + 1)
    );
    assert_eq!(calls, [250]);
}

#[test]
fn malformed_and_contradictory_outputs_are_errors() {
    use ErrorKind::{InternalError, ProtocolInconsistency as Protocol};
    let ok = |value| Reply::new(sys::AMS_MEL_OK, value, 0, b"");
    let rejected = |code, text: &[u8]| Reply::new(sys::AMS_MEL_COMMAND_REJECTED, 0, code, text);
    let long = vec![b'L'; WAIT_DIAGNOSTIC_CAPACITY + 7];
    let invalid_state = sys::AMS_MEL_ERROR_INVALID_STATE;
    let with = |mut reply: Reply, edit: &dyn Fn(&mut Reply)| {
        edit(&mut reply);
        reply
    };
    let cases: Vec<(Vec<Reply>, ErrorKind, usize)> = vec![
        // Zero and absurd required lengths.
        (vec![with(ok(3), &|r| r.required = 0)], Protocol, 1),
        (vec![with(ok(3), &|r| r.required = usize::MAX)], Protocol, 1),
        (
            vec![with(rejected(1, b"x"), &|r| r.required = 0)],
            Protocol,
            1,
        ),
        // Unknown receipt and MEL codes; a success with an error code.
        (vec![ok(4)], Protocol, 1),
        (vec![ok(u32::MAX)], Protocol, 1),
        (vec![with(ok(3), &|r| r.code = invalid_state)], Protocol, 1),
        (vec![rejected(9, b"x")], Protocol, 1),
        (vec![rejected(u32::MAX, b"x")], Protocol, 1),
        // A success carrying a diagnostic, short or oversized: no re-read.
        (
            vec![Reply::new(sys::AMS_MEL_OK, 3, 0, b"text")],
            Protocol,
            1,
        ),
        (vec![with(ok(3), &|r| r.required = 600)], Protocol, 1),
        // Missing final terminator (short and after a re-read).
        (
            vec![with(rejected(1, b"ab"), &|r| r.payload[2] = b'!')],
            Protocol,
            1,
        ),
        (
            vec![
                rejected(1, &long),
                with(rejected(1, &long), &|r| {
                    *r.payload.last_mut().unwrap() = b'!'
                }),
            ],
            Protocol,
            2,
        ),
        // Disagreement during the diagnostic-buffer re-read.
        (
            vec![
                rejected(1, &long),
                with(rejected(1, &long), &|r| r.status = sys::AMS_MEL_OK),
            ],
            Protocol,
            2,
        ),
        (
            vec![
                rejected(1, &long),
                with(rejected(1, &long), &|r| r.code = 2),
            ],
            Protocol,
            2,
        ),
        (
            vec![
                rejected(1, &long),
                with(rejected(1, &long), &|r| r.value = 7),
            ],
            Protocol,
            2,
        ),
        (
            vec![
                rejected(1, &long),
                with(rejected(1, &long), &|r| r.required += 1),
            ],
            Protocol,
            2,
        ),
        (
            vec![
                Reply::new(sys::AMS_MEL_PROVIDER_FAILED, 0, 0, &long),
                with(
                    Reply::new(sys::AMS_MEL_PROVIDER_FAILED, 0, 0, &long),
                    &|r| r.status = sys::AMS_MEL_PROVIDER_EXCEPTION,
                ),
            ],
            Protocol,
            2,
        ),
    ];
    for (index, (replies, kind, calls)) in cases.into_iter().enumerate() {
        let (result, observed) = scripted(&replies);
        assert_eq!(result.unwrap_err().kind(), &kind, "case {index}");
        assert_eq!(observed.len(), calls, "case {index}");
        assert!(observed[1..].iter().all(|&timeout| timeout == 0));
    }
    // Large-description storage exhaustion fails without a re-read.
    let reply = rejected(1, &long);
    FAIL_SIZE.with(|size| size.set(long.len() + 1));
    let (result, observed) = scripted(&[reply]);
    let error = result.unwrap_err();
    assert_eq!(error.kind(), &InternalError);
    assert_eq!(observed, [250]);
}
