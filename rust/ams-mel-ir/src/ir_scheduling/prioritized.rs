//! Scheduling `send(PrioritizedTrackListCmd)` and its typed `TrackListResponse` request.
//!
//! The upstream overload returns `RequestFor<TrackListResponse>`, not
//! `RequestFor<Return>`, so this module owns a distinct request type. It reuses
//! the shared submission and diagnostic conventions of the Scheduling family.
use super::*;

/// Published IR MEL `Task` discriminator, as carried by [`SchedulingTrackData`]
/// and [`TaskExecutingRep`].
///
/// All seventeen published alternatives are representable, including the six
/// reserved values, which are passed through without operational meaning. The
/// upstream `NumTaskTypes` count sentinel and unknown values are not tasks and
/// cannot be constructed.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
#[repr(u32)]
pub enum TaskKind {
    /// Upstream `NoTask` (0), the published `TrackData` default.
    #[default]
    NoTask = 0,
    /// Upstream `AbortTask` (1).
    AbortTask = 1,
    /// Upstream `IRSTCamCal` (2).
    IrstCamCal = 2,
    /// Upstream `CamCal` (3).
    CamCal = 3,
    /// Upstream `IRSTBoresight` (4).
    IrstBoresight = 4,
    /// Upstream `Idle` (5).
    Idle = 5,
    /// Upstream `IRSTScan` (6).
    IrstScan = 6,
    /// Upstream `IRSTPosition` (7).
    IrstPosition = 7,
    /// Upstream `IRSTSTT` (8).
    IrstStt = 8,
    /// Upstream `IRSTMTT` (9).
    IrstMtt = 9,
    /// Upstream `IRSTUpdate` (10).
    IrstUpdate = 10,
    /// Upstream `Reserved1` (11); preserved, without operational meaning.
    Reserved1 = 11,
    /// Upstream `Reserved2` (12); preserved, without operational meaning.
    Reserved2 = 12,
    /// Upstream `Reserved3` (13); preserved, without operational meaning.
    Reserved3 = 13,
    /// Upstream `Reserved4` (14); preserved, without operational meaning.
    Reserved4 = 14,
    /// Upstream `Reserved5` (15); preserved, without operational meaning.
    Reserved5 = 15,
    /// Upstream `Reserved6` (16); preserved, without operational meaning.
    Reserved6 = 16,
}

impl TaskKind {
    pub(super) fn from_raw(value: u32) -> Option<Self> {
        Some(match value {
            sys::AMS_MEL_IR_TASK_NO_TASK => Self::NoTask,
            sys::AMS_MEL_IR_TASK_ABORT_TASK => Self::AbortTask,
            sys::AMS_MEL_IR_TASK_IRST_CAM_CAL => Self::IrstCamCal,
            sys::AMS_MEL_IR_TASK_CAM_CAL => Self::CamCal,
            sys::AMS_MEL_IR_TASK_IRST_BORESIGHT => Self::IrstBoresight,
            sys::AMS_MEL_IR_TASK_IDLE => Self::Idle,
            sys::AMS_MEL_IR_TASK_IRST_SCAN => Self::IrstScan,
            sys::AMS_MEL_IR_TASK_IRST_POSITION => Self::IrstPosition,
            sys::AMS_MEL_IR_TASK_IRST_STT => Self::IrstStt,
            sys::AMS_MEL_IR_TASK_IRST_MTT => Self::IrstMtt,
            sys::AMS_MEL_IR_TASK_IRST_UPDATE => Self::IrstUpdate,
            sys::AMS_MEL_IR_TASK_RESERVED_1 => Self::Reserved1,
            sys::AMS_MEL_IR_TASK_RESERVED_2 => Self::Reserved2,
            sys::AMS_MEL_IR_TASK_RESERVED_3 => Self::Reserved3,
            sys::AMS_MEL_IR_TASK_RESERVED_4 => Self::Reserved4,
            sys::AMS_MEL_IR_TASK_RESERVED_5 => Self::Reserved5,
            sys::AMS_MEL_IR_TASK_RESERVED_6 => Self::Reserved6,
            _ => return None,
        })
    }
}

/// Owned upstream `RangeAzEl`: four independent binary64 components.
///
/// Values are passed through bit for bit, including signed zero, infinities
/// and NaN payloads. No frame, unit or range normalization is applied.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct RangeAzimuthElevation {
    /// Published range in meters.
    pub range_m: f64,
    /// Published azimuth in radians.
    pub azimuth_rad: f64,
    /// Published elevation in radians.
    pub elevation_rad: f64,
    /// Published range rate in meters per second.
    pub range_rate_mps: f64,
}

/// Owned, complete upstream `TrackData` entry of a prioritized track list.
///
/// This is not [`SchedulingTrackTarget`] (`TrackTaskData`), which belongs to
/// the fixed-capacity TrackTask. All thirteen published fields are carried
/// unchanged: no epoch inference, priority interpretation, association,
/// deduplication or normalization.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct SchedulingTrackData {
    /// Signed track timestamp in nanoseconds; the epoch is not inferred.
    pub timestamp_ns: i64,
    /// Signed track identifier. Duplicate identifiers are preserved.
    pub track_id: i32,
    /// Full-width IRST priority.
    pub irst_priority: u32,
    /// Full-width priority for future subsystems.
    pub reserved_priority: u32,
    /// Full-width IRST precedence within priority.
    pub irst_precedence: u32,
    /// Full-width precedence within priority for future subsystems.
    pub reserved_precedence: u32,
    /// Whether the track may skip the next available scan.
    pub is_skippable: bool,
    /// Whether the track is maintained outside the field of scan.
    pub maintain_outside_fos: bool,
    /// Signed IRST subsystem track identifier, independent of `track_id`.
    pub irst_track_id: i32,
    /// Complete published position.
    pub position: RangeAzimuthElevation,
    /// Complete published velocity.
    pub velocity: RangeAzimuthElevation,
    /// Published task discriminator.
    pub task: TaskKind,
    /// Full-width per-track command identifier.
    pub command_id: u32,
}

/// Owned input to the upstream `SchedulingChannel::send(PrioritizedTrackListCmd)`.
///
/// `track_count` is an independent published scalar: it need not equal
/// `tracks.len()` and neither value limits the other. An empty vector is valid.
/// There is no 255-entry limit. Every entry is passed in order, including
/// duplicates; Rust does not sort, deduplicate, clamp or infer time epochs.
///
/// ```
/// use ams_mel_ir::{SchedulingPrioritizedTrackListCommand, SchedulingTrackData, TaskKind};
/// let command = SchedulingPrioritizedTrackListCommand {
///     schedule_time_ns: -5,
///     time_to_live_ns: 1_000_000_000,
///     command_id: 42,
///     track_count: 7, // independent of the two stored entries
///     tracks: vec![
///         SchedulingTrackData { track_id: 3, task: TaskKind::IrstStt, ..Default::default() },
///         SchedulingTrackData { track_id: 3, task: TaskKind::Reserved6, ..Default::default() },
///     ],
/// };
/// assert_ne!(command.track_count as usize, command.tracks.len());
/// ```
#[derive(Clone, Debug, Default, PartialEq)]
pub struct SchedulingPrioritizedTrackListCommand {
    /// Signed schedule time in nanoseconds; the epoch is not inferred.
    pub schedule_time_ns: i64,
    /// Signed time to live in nanoseconds.
    pub time_to_live_ns: i64,
    /// Full-width command identifier.
    pub command_id: u32,
    /// Published track count, independent of `tracks.len()`.
    pub track_count: u32,
    /// Every ordered entry, regardless of `track_count`.
    pub tracks: Vec<SchedulingTrackData>,
}

/// Published `TrackListResponse` receipt carried by a successful
/// [`TrackListRequest`] and by [`UpdateTrackListResponse`] metadata.
///
/// All four values are provider payloads. [`Self::Rejected`] and
/// [`Self::RejectedExpired`] are receipts, not MEL `ErrorOr` rejections or
/// malformed metadata. Unknown native values are rejected, never mapped. No
/// value establishes physical tracking or schedule execution.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TrackListResponse {
    /// Upstream `None` (0).
    None,
    /// Upstream `Rejected` (1) receipt.
    Rejected,
    /// Upstream `RejectedExpired` (2) receipt.
    RejectedExpired,
    /// Upstream `Accepted` (3) receipt.
    Accepted,
}

/// Cached terminal outcome of a [`TrackListRequest`].
///
/// [`Self::Completed`] carries the provider's typed receipt, which may itself
/// be a published rejection receipt. [`Self::Rejected`] is a MEL `ErrorOr`
/// error with its exact code and the exact upstream description bytes,
/// including embedded NUL and non-UTF-8 bytes.
///
/// ```
/// use ams_mel_ir::{MelErrorCode, TrackListResponse, TrackListResult};
/// let receipt = TrackListResult::Completed { response: TrackListResponse::RejectedExpired };
/// assert_eq!(receipt.description_bytes(), None);
/// let error = TrackListResult::Rejected {
///     code: MelErrorCode::InvalidState,
///     description: b"err\0\xff".to_vec(),
/// };
/// assert_eq!(error.description_bytes(), Some(&b"err\0\xff"[..]));
/// assert!(error.description_utf8().unwrap().is_err());
/// ```
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TrackListResult {
    /// The future completed with a typed receipt.
    Completed {
        /// Provider receipt; not proof of physical tracking.
        response: TrackListResponse,
    },
    /// The provider returned a MEL error rather than a receipt.
    Rejected {
        /// Exact published MEL error code.
        code: MelErrorCode,
        /// Exact description bytes, without the ABI's added terminator.
        description: Vec<u8>,
    },
}

impl TrackListResult {
    /// Borrows the exact MEL rejection description, or `None` for a receipt.
    pub fn description_bytes(&self) -> Option<&[u8]> {
        match self {
            Self::Completed { .. } => None,
            Self::Rejected { description, .. } => Some(description),
        }
    }

    /// Views the description as UTF-8 without altering the stored bytes.
    ///
    /// Returns `None` for a receipt. Embedded NUL is valid UTF-8 and is kept;
    /// invalid UTF-8 is reported rather than replaced.
    pub fn description_utf8(&self) -> Option<Result<&str, std::str::Utf8Error>> {
        self.description_bytes().map(std::str::from_utf8)
    }
}

/// Unique owner of one admitted `send(PrioritizedTrackListCmd)` observation.
///
/// This is not a [`ReturnRequest`]. It owns its admitted native completion
/// graph independently of the [`SchedulingChannel`], Session, command and
/// track vector. Waits are cached; zero polls; timeout is not cancellation.
/// Close and Drop release only the observer and never cancel provider work.
/// The request is neither `Send`, `Sync` nor `Clone`; `&mut self` serializes
/// Wait against Close.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::TrackListRequest>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::TrackListRequest>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::TrackListRequest>();
/// ```
/// ```compile_fail,E0308
/// fn not_a_return_request(
///     channel: &mut ams_mel_ir::SchedulingChannel,
///     command: &ams_mel_ir::SchedulingPrioritizedTrackListCommand,
/// ) -> ams_mel_ir::ReturnRequest {
///     channel.send_prioritized_tracks(command).unwrap()
/// }
/// ```
#[derive(Debug)]
pub struct TrackListRequest {
    pub(super) raw: *mut sys::AmsMelIrTrackListRequest,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl TrackListRequest {
    /// Waits finitely for the cached terminal result. Zero polls.
    ///
    /// `timeout_ms` is milliseconds in `0..=u32::MAX`, with no infinite
    /// sentinel. Repeated terminal waits return the same cached outcome without
    /// another provider call. Every [`TrackListResponse`] and every MEL
    /// rejection is an `Ok` outcome. A rejection description longer than the
    /// initial buffer is retrieved by one zero-timeout cached re-read, never by
    /// resubmission.
    ///
    /// # Errors
    /// [`ErrorKind::Timeout`] leaves the request usable and does not cancel
    /// work. Provider exceptions, null or unowned results, unknown provider
    /// values, deferred cleanup failure and native internal errors keep their
    /// native categories and UTF-8 diagnostics. Contradictory or malformed
    /// native output is [`ErrorKind::ProtocolInconsistency`]. Failure to
    /// allocate description storage is [`ErrorKind::InternalError`].
    pub fn wait(&mut self, timeout_ms: u32) -> Result<TrackListResult, Error> {
        let raw = self.raw;
        wait_for_track_list_with(timeout_ms, |timeout, result, d, c, r| {
            // SAFETY: the live request is exclusively borrowed, so Close cannot
            // race. All output storage is writable for its advertised size.
            unsafe { sys::ams_mel_ir_track_list_request_wait(raw, timeout, result, d, c, r) }
        })
    }

    /// Closes only this observer; pending provider work is not cancelled.
    ///
    /// The native completion worker retains the graph and provider code until
    /// retirement, possibly indefinitely if the provider never completes.
    ///
    /// # Errors
    /// Native close failures are reported. Exactly one close is attempted; no
    /// Rust owner remains for retry, and Drop does not try again.
    pub fn close(mut self) -> Result<(), Error> {
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        call_with_diagnostic(|d, c, r| {
            // SAFETY: the unique observer was moved out of `self`, so neither
            // Wait nor Drop can use it again.
            unsafe { sys::ams_mel_ir_track_list_request_close(&mut raw, d, c, r) }
        })
    }
}

impl Drop for TrackListRequest {
    fn drop(&mut self) {
        if !self.raw.is_null() {
            best_effort_close_track_list(&mut self.raw);
        }
    }
}

impl SchedulingChannel {
    /// Submits one upstream `send(PrioritizedTrackListCmd)` on an explicitly
    /// Enabled channel, returning a distinct typed [`TrackListRequest`].
    ///
    /// Rust first copies every track, in order, into fully initialized,
    /// fallibly allocated native-layout storage that stays stable throughout
    /// the synchronous call. Native code then copies the complete command
    /// before provider entry. The request borrows neither the command, its
    /// vector, this channel nor the Session, and survives their closure.
    /// `track_count` is passed independently of `tracks.len()`.
    ///
    /// This does not register, synthesize or correlate `UpdateTrackListResponse`
    /// metadata; [`SchedulingChannel::open_update_track_list`] registers that
    /// separate callback, whose payloads never complete or alter this future.
    /// Neither submission nor an `Accepted` receipt establishes physical
    /// tracking or schedule execution.
    ///
    /// # Errors
    /// Refuses Attached, Failed and Closed channels. Rust storage exhaustion is
    /// [`ErrorKind::InternalError`] before dispatch; native preparation
    /// exhaustion is [`ErrorKind::ResourceExhausted`]. Native validation,
    /// admission and provider failures keep their categories and diagnostics.
    /// An error can occur after dispatch, including failure to publish the
    /// request owner. This method never enables the channel implicitly or
    /// retries.
    pub fn send_prioritized_tracks(
        &mut self,
        command: &SchedulingPrioritizedTrackListCommand,
    ) -> Result<TrackListRequest, Error> {
        let raw = self.live()?;
        send_prioritized_with(command, |command, out, d, c, r| {
            // SAFETY: unique live owner serialized by `&mut self`. The command
            // and its track storage outlive this synchronous call; native code
            // copies them before returning. All outputs are writable.
            unsafe {
                sys::ams_mel_ir_scheduling_send_prioritized_tracks(raw, command, out, d, c, r)
            }
        })
    }
}

/// Prepares all native storage before dispatch, then submits exactly once.
///
/// `tracks` lives on this frame until `submit` returns, so the borrowed span
/// stays valid and unmodified for the whole synchronous native call.
pub(super) fn send_prioritized_with(
    command: &SchedulingPrioritizedTrackListCommand,
    submit: impl FnOnce(
        &sys::AmsMelIrPrioritizedTrackListCmdV1,
        &mut *mut sys::AmsMelIrTrackListRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> i32,
) -> Result<TrackListRequest, Error> {
    let tracks = raw_tracks(&command.tracks)?;
    let raw = raw_prioritized_command(command, &tracks);
    submit_track_list_with(|out, d, c, r| submit(&raw, out, d, c, r))
}

/// Fallibly allocates exactly one fully initialized native record per entry.
pub(super) fn raw_tracks(
    tracks: &[SchedulingTrackData],
) -> Result<Vec<sys::AmsMelIrTrackDataV1>, Error> {
    copy_mapped(tracks, "prioritized track", |track| Ok(raw_track(track)))
}

fn raw_range(value: &RangeAzimuthElevation) -> sys::AmsMelIrRangeAzElV1 {
    sys::AmsMelIrRangeAzElV1 {
        range_m: value.range_m,
        azimuth_rad: value.azimuth_rad,
        elevation_rad: value.elevation_rad,
        range_rate_mps: value.range_rate_mps,
    }
}

fn raw_track(track: &SchedulingTrackData) -> sys::AmsMelIrTrackDataV1 {
    sys::AmsMelIrTrackDataV1 {
        timestamp_ns: track.timestamp_ns,
        track_id: track.track_id,
        irst_priority: track.irst_priority,
        reserved_priority: track.reserved_priority,
        irst_precedence: track.irst_precedence,
        reserved_precedence: track.reserved_precedence,
        is_skippable: u32::from(track.is_skippable),
        maintain_outside_fos: u32::from(track.maintain_outside_fos),
        irst_track_id: track.irst_track_id,
        position: raw_range(&track.position),
        velocity: raw_range(&track.velocity),
        task: track.task as u32,
        command_id: track.command_id,
    }
}

/// The result borrows `tracks` and must not outlive that storage.
pub(super) fn raw_prioritized_command(
    command: &SchedulingPrioritizedTrackListCommand,
    tracks: &[sys::AmsMelIrTrackDataV1],
) -> sys::AmsMelIrPrioritizedTrackListCmdV1 {
    sys::AmsMelIrPrioritizedTrackListCmdV1 {
        schedule_time_ns: command.schedule_time_ns,
        time_to_live_ns: command.time_to_live_ns,
        command_id: command.command_id,
        track_count: command.track_count,
        tracks: sys::AmsMelIrTrackDataSpanV1 {
            // Native accepts NULL only for an empty span; use it exactly then.
            data: if tracks.is_empty() {
                ptr::null()
            } else {
                tracks.as_ptr()
            },
            size: tracks.len(),
        },
    }
}

/// Publishes a request only for well-formed success with a non-null owner.
pub(super) fn submit_track_list_with(
    submit: impl FnOnce(&mut *mut sys::AmsMelIrTrackListRequest, *mut c_char, usize, *mut usize) -> i32,
) -> Result<TrackListRequest, Error> {
    // Guard even an unexpected owner on failure or malformed success. Drop
    // attempts cleanup once, without adopting it as a usable request.
    let mut owner = TrackListRequest {
        raw: ptr::null_mut(),
        _not_send_sync: PhantomData,
    };
    call_with_diagnostic(|d, c, r| submit(&mut owner.raw, d, c, r))?;
    if owner.raw.is_null() {
        return Err(protocol(
            "Scheduling PrioritizedTrackListCmd succeeded without a request owner",
        ));
    }
    Ok(owner)
}

/// Checked receipt conversion shared by the typed Wait and the
/// UpdateTrackListResponse metadata view. `source` names the native output
/// in the diagnostic; an unknown value never becomes a receipt.
pub(super) fn track_list_response(value: u32, source: &str) -> Result<TrackListResponse, Error> {
    match value {
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_NONE => Ok(TrackListResponse::None),
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED => Ok(TrackListResponse::Rejected),
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_REJECTED_EXPIRED => {
            Ok(TrackListResponse::RejectedExpired)
        }
        sys::AMS_MEL_IR_TRACK_LIST_RESPONSE_ACCEPTED => Ok(TrackListResponse::Accepted),
        unknown => Err(protocol(&format!(
            "{source} returned unknown TrackListResponse value {unknown}"
        ))),
    }
}

/// Native maps only published MEL codes; any other value is contradictory.
fn rejection_code(value: u32) -> Result<MelErrorCode, Error> {
    match mel_error_code(value) {
        MelErrorCode::Unknown(unknown) => Err(protocol(&format!(
            "native wait returned unknown MEL error code {unknown}"
        ))),
        code => Ok(code),
    }
}

type TrackListWait<'a> =
    dyn FnMut(u32, &mut sys::AmsMelIrTrackListResultV1, *mut c_char, usize, &mut usize) -> i32 + 'a;

/// Typed Wait: exact rejection bytes, ordinary UTF-8 for every other status.
///
/// `required` always counts the payload plus one final terminator. A terminal
/// result is cached natively, so an oversized output is retrieved by exactly
/// one zero-timeout re-read that must repeat the same status, result fields
/// and required length.
pub(super) fn wait_for_track_list_with(
    timeout_ms: u32,
    mut wait: impl FnMut(
        u32,
        &mut sys::AmsMelIrTrackListResultV1,
        *mut c_char,
        usize,
        &mut usize,
    ) -> i32,
) -> Result<TrackListResult, Error> {
    let mut result = sys::AmsMelIrTrackListResultV1::default();
    let mut diagnostic = [0_u8; WAIT_DIAGNOSTIC_CAPACITY];
    let mut required = 0_usize;
    let status = wait(
        timeout_ms,
        &mut result,
        diagnostic.as_mut_ptr().cast::<c_char>(),
        diagnostic.len(),
        &mut required,
    );
    if required == 0 || required > isize::MAX as usize {
        return Err(protocol("native wait returned an invalid diagnostic size"));
    }
    let fits = required <= diagnostic.len();
    match status {
        sys::AMS_MEL_TIMEOUT => Err(if fits {
            let message = decode_diagnostic(&diagnostic[..required])?;
            error_from_status(status, Some(message), Some(required))
        } else {
            error_from_status(status, None, Some(required))
        }),
        sys::AMS_MEL_OK => {
            // A receipt has no diagnostic; never re-read to inspect a large one.
            if required != 1 || !decode_diagnostic(&diagnostic[..1])?.is_empty() {
                return Err(protocol("successful native wait returned a diagnostic"));
            }
            if result.error_code != sys::AMS_MEL_ERROR_NONE {
                return Err(protocol("successful native wait returned an error code"));
            }
            Ok(TrackListResult::Completed {
                response: track_list_response(result.value, "native wait")?,
            })
        }
        sys::AMS_MEL_COMMAND_REJECTED => {
            let code = rejection_code(result.error_code)?;
            let mut description = if fits {
                let mut owned = reserve_owned(required, "rejection description")?;
                owned.extend_from_slice(&diagnostic[..required]);
                owned
            } else {
                reread(status, &result, required, &mut wait)?
            };
            // Only the final byte is the ABI terminator; earlier NULs are payload.
            if description.pop() != Some(0) {
                return Err(protocol("native rejection description was not terminated"));
            }
            Ok(TrackListResult::Rejected { code, description })
        }
        _ => {
            let message = if fits {
                decode_diagnostic(&diagnostic[..required])?
            } else {
                decode_diagnostic(&reread(status, &result, required, &mut wait)?)?
            };
            Err(error_from_status(status, Some(message), Some(required)))
        }
    }
}

/// One cached zero-timeout re-read into exact, fallibly allocated storage.
fn reread(
    status: i32,
    result: &sys::AmsMelIrTrackListResultV1,
    required: usize,
    wait: &mut TrackListWait<'_>,
) -> Result<Vec<u8>, Error> {
    let mut complete = zeroed_buffer(required, "complete wait diagnostic")?;
    let mut retry_result = sys::AmsMelIrTrackListResultV1::default();
    let mut retry_required = 0_usize;
    let retry_status = wait(
        0,
        &mut retry_result,
        complete.as_mut_ptr().cast::<c_char>(),
        complete.len(),
        &mut retry_required,
    );
    if retry_status != status
        || retry_result.value != result.value
        || retry_result.error_code != result.error_code
        || retry_required != required
    {
        return Err(protocol(
            "native terminal wait changed during diagnostic retry",
        ));
    }
    Ok(complete)
}

#[cfg(test)]
thread_local! {
    /// Best-effort observer cleanups attempted on this test thread.
    pub(super) static TRACK_LIST_CLEANUPS: std::cell::Cell<usize> =
        const { std::cell::Cell::new(0) };
}

fn best_effort_close_track_list(raw: &mut *mut sys::AmsMelIrTrackListRequest) {
    #[cfg(test)]
    TRACK_LIST_CLEANUPS.with(|count| count.set(count.get() + 1));
    // SAFETY: called only for this wrapper's unique observer. Close is
    // nonblocking, never cancels work and nulls the slot; it is not retried.
    let _ = unsafe {
        sys::ams_mel_ir_track_list_request_close(raw, ptr::null_mut(), 0, ptr::null_mut())
    };
}
