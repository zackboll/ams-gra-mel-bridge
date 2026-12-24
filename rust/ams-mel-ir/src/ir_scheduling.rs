//! Scheduling ownership, common Channel services and task execution.
use super::*;
use crate::ir_scan_conversion::raw_scan_parameters;
use std::{fmt, marker::PhantomData};

mod execute_task_ack;
mod metadata;
mod prioritized;
mod scan_performance;
mod schedule_created;
mod task_events;
mod task_executing;
mod update_track_list;
pub use execute_task_ack::{
    ExecuteTaskAck, ExecuteTaskAckCounters, ExecuteTaskAckOpenError, ExecuteTaskAckStream,
};
#[cfg(test)]
use prioritized::{
    raw_prioritized_command, raw_tracks, send_prioritized_with, submit_track_list_with,
    wait_for_track_list_with, TRACK_LIST_CLEANUPS,
};
pub use prioritized::{
    RangeAzimuthElevation, SchedulingPrioritizedTrackListCommand, SchedulingTrackData, TaskKind,
    TrackListRequest, TrackListResponse, TrackListResult,
};
pub use scan_performance::{
    ScanPerformanceCounters, ScanPerformanceOpenError, ScanPerformanceReport, ScanPerformanceStream,
};
pub use schedule_created::{
    ActivityRecord, SchedCreatedRep, ScheduleCreatedCounters, ScheduleCreatedOpenError,
    ScheduleCreatedStream,
};
pub use task_events::{
    TaskEventType, TaskEvents, TaskEventsCounters, TaskEventsOpenError, TaskEventsStream,
};
pub use task_executing::{
    TaskCompletionStatus, TaskExecutingCounters, TaskExecutingOpenError, TaskExecutingRep,
    TaskExecutingStream,
};
pub use update_track_list::{
    UpdateTrackListCounters, UpdateTrackListOpenError, UpdateTrackListResponse,
    UpdateTrackListStream,
};

/// Task list action carried unchanged in [`SchedulingTaskInfo`].
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u32)]
pub enum TaskListAction {
    /// Normal action (0).
    Normal = 0,
    /// Next action (1).
    Next = 1,
    /// Immediate action (2).
    Immediate = 2,
    /// Abort action (3), not required by [`SchedulingChannel::exec_abort`].
    Abort = 3,
}

/// Owned `TaskInfo` shared by Scheduling task operations.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SchedulingTaskInfo {
    /// Signed system time in nanoseconds, with no epoch conversion.
    pub system_time_ns: i64,
    /// Full-width request ID; not a command ID.
    pub request_id: u32,
    /// Exact task list action; the operation does not override it.
    pub action: TaskListAction,
    /// Full-width precedence within the selected priority.
    pub precedence_within_priority: u32,
    /// Full-width priority, without normalization.
    pub priority: u32,
}

/// Owned parameters for a Scheduling stare, with independent frame references.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SchedulingStareParameters {
    /// Center azimuth in binary64 radians.
    pub center_azimuth_rad: f64,
    /// Center elevation in binary64 radians.
    pub center_elevation_rad: f64,
    /// Frame of the center elevation.
    pub elevation_frame: CoordinateFrameReference,
    /// Frame of the center azimuth, independent of the elevation frame.
    pub azimuth_frame: CoordinateFrameReference,
    /// Signed duration in nanoseconds, passed unchanged.
    pub duration_ns: i64,
}

/// Owned input to the upstream `SchedulingChannel::exec(IRSTStareTask)` operation.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SchedulingStareTask {
    /// Full-width command ID, independent of the request ID in `task_info`.
    pub command_id: u32,
    /// Pointing and duration values, without unit or frame conversion.
    pub parameters: SchedulingStareParameters,
    /// Task information, including the exact caller-selected action.
    pub task_info: SchedulingTaskInfo,
}

/// Owned input to the upstream `SchedulingChannel::exec(IRSTScanTask)` operation.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SchedulingScanTask {
    /// Full-width command ID, independent of the request ID in `task_info`.
    pub command_id: u32,
    /// The same complete scan parameters used by [`ModeCommand`].
    pub parameters: ScanParameters,
    /// Task information, including the exact caller-selected action.
    pub task_info: SchedulingTaskInfo,
}

/// Number of target entries stored in every Scheduling TrackTask parameter record.
pub const SCHEDULING_TRACK_TARGET_CAPACITY: usize = 255;

/// Owned `TrackTaskData` entry. Values are passed through without interpretation.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct SchedulingTrackTarget {
    /// Signed, full-width target ID. Duplicate IDs are preserved.
    pub target_id: i32,
    /// Location azimuth in binary64 radians.
    pub location_azimuth_rad: f64,
    /// Location elevation in binary64 radians.
    pub location_elevation_rad: f64,
    /// Azimuth rate in binary64 radians per second.
    pub rate_azimuth_rad_per_second: f64,
    /// Elevation rate in binary64 radians per second.
    pub rate_elevation_rad_per_second: f64,
}

/// Owned `TrackTaskParam` with an independent active count and fixed storage.
#[derive(Clone, Debug, PartialEq)]
pub struct SchedulingTrackParameters {
    /// Signed duration in nanoseconds, passed unchanged.
    pub duration_ns: i64,
    /// Active count, which must be at most [`SCHEDULING_TRACK_TARGET_CAPACITY`].
    pub count: u32,
    /// All stored entries in order, including those outside the active count.
    pub targets: [SchedulingTrackTarget; SCHEDULING_TRACK_TARGET_CAPACITY],
}

/// Owned input to the upstream `SchedulingChannel::exec(IRSTTrackTask)` operation.
#[derive(Clone, Debug, PartialEq)]
pub struct SchedulingTrackTask {
    /// Full-width command ID, independent of the request ID in `task_info`.
    pub command_id: u32,
    /// Duration, active count, and complete fixed-capacity target storage.
    pub parameters: SchedulingTrackParameters,
    /// Task information, including the exact caller-selected action.
    pub task_info: SchedulingTaskInfo,
}

/// Owned channel identity, platform identity and sensor location for attachment.
#[derive(Clone, Debug, PartialEq)]
pub struct SchedulingConfig {
    channel_id: UciId,
    platform_id: UciId,
    sensor_location: ComponentLocation,
}

impl SchedulingConfig {
    /// Stores the complete values without contacting the provider.
    pub fn new(channel_id: UciId, platform_id: UciId, sensor_location: ComponentLocation) -> Self {
        Self {
            channel_id,
            platform_id,
            sensor_location,
        }
    }
}

impl Session {
    /// Attaches a Scheduling channel without enabling it. The owner does not
    /// borrow the configuration or the public Session.
    ///
    /// # Errors
    /// Missing Scheduling advertisement is [`ErrorKind::InitializationFailed`]
    /// and leaves the Session usable. Attachment, validation and rollback are
    /// delegated to the native facade; native failures keep their diagnostics.
    pub fn open_scheduling_channel(
        &self,
        config: &SchedulingConfig,
    ) -> Result<SchedulingChannel, Error> {
        open_with(
            config,
            |config, out, d, c, r| {
                // SAFETY: the Session and config (including its borrowed text)
                // are live through the call; the writable owner slot starts null.
                unsafe { sys::ams_mel_ir_scheduling_open(self.raw, config, out, d, c, r) }
            },
            best_effort_close,
        )
    }
}

/// Unique owner of an attached Scheduling channel. Not `Clone`, `Send`, or `Sync`.
///
/// The native owner survives public Session closure. Weak [`ChannelView`]s do
/// not keep it or its provider alive. Admitted requests own independent
/// native completion claims; timeout, request Close and parent closure do not
/// cancel provider work.
///
/// # Complete consumer workflow
///
/// 1. [`Session::open`], discover with [`Session::capabilities`], construct a
///    [`SchedulingConfig`], and [`Session::open_scheduling_channel`] (Attached).
///    Obtain a weak [`Self::channel_view`] and snapshot [`Self::capabilities`]
///    or [`ChannelView::capabilities`]. Initialize a [`HostBuffer`] and
///    [`ChannelView::register_buffer`] while Attached, if needed.
/// 2. Opt in separately using [`Self::open_execute_task_ack`],
///    [`Self::open_task_executing`], [`Self::open_schedule_created`],
///    [`Self::open_update_track_list`], [`Self::open_task_events`],
///    [`Self::open_scan_performance`] and [`ChannelView::open_comms_metadata`].
/// 3. [`Self::enable`], then submit via [`Self::exec_abort`],
///    [`Self::exec_stare`], [`Self::exec_scan`], [`Self::exec_track`],
///    [`Self::send_prioritized_tracks`], [`ChannelView::send_keepalive`] and
///    [`ChannelView::submit_comms_test`]. Observe the independent cached results
///    with [`ReturnRequest::wait`], [`TrackListRequest::wait`] or
///    [`CommsRequest::wait`]; close request observers explicitly.
/// 4. [`ChannelView::disable`], explicitly [`ChannelView::unregister_buffer`]
///    and reconcile any remaining Buffer obligation before terminal
///    [`Self::close`]. Enable again explicitly to start a new cycle. Drain
///    queued reports after terminal Close, close the streams and weak view,
///    and keep any owned reports or capability values you still need.
/// 5. At process shutdown, after all IR and RF owners are released, use
///    [`crate::shutdown`] to wait for facade loader releases and worker joins.
///
/// With the repository's test facade and compiled mock built, run the complete
/// workflow and its negative companion from the checkout root:
///
/// ```sh
/// for example in scheduling_complete scheduling_complete_negative; do
///   AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
///     AMS_MEL_TEST_PROVIDER_DIR="$PWD/native/build-tests/test-providers" \
///     cargo run --locked --manifest-path rust/Cargo.toml -p ams-mel-ir --example "$example"
/// done
/// ```
///
/// The sources are in `rust/ams-mel-ir/examples`; the operation matrix and
/// ownership audit are in `docs/rust-ir-037-scheduling-completeness.md`.
/// The 19-operation inventory applies to the pinned interface and compiled
/// mock, not to physical task execution or universal provider support.
///
/// In addition to the six Scheduling-specific metadata streams, opt in to
/// inherited `ChannelCommsTestRep` reception with
/// [`ChannelView::open_comms_metadata`] while attached or enabled. This is an
/// independent stream of owned reports, not the result of
/// [`ChannelView::submit_comms_test`]. Closing it does not affect the other
/// streams or pending requests.
///
/// Use [`ChannelView::register_buffer`] and [`ChannelView::unregister_buffer`]
/// on a live view of this attachment while attached and disabled, before the
/// first Enable or after standalone Disable. The [`crate::HostBuffer`] must
/// originate from the exact same native Session and remains application-owned.
/// A provider failure leaves an obligation on the original attachment; use
/// explicit unregister to reconcile it. Successful logical unregister does
/// not guarantee that the provider has released its last reference. Until
/// release and reconciliation through Buffer access or Close, the Buffer stays
/// protected and Scheduling Enable and Close remain refused. Do not repeat
/// unregister after logical success. This is bookkeeping, not acquisition or
/// image checkout.
///
/// Use [`ChannelView::disable`] on a view from [`Self::channel_view`] for
/// standalone Disable. Success leaves the same owner attached, with its
/// metadata registrations, queues, pending requests and application Buffer
/// obligations intact. It does not guarantee that provider callbacks have
/// stopped. Call [`Self::enable`] explicitly to start another cycle. An Enable
/// attempt owes one provider Disable for that cycle; a standalone attempt
/// consumes that obligation even if it fails, leaving the lifecycle failed.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::SchedulingChannel>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::SchedulingChannel>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::SchedulingChannel>();
/// ```
pub struct SchedulingChannel {
    raw: *mut sys::AmsMelIrScheduling,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for SchedulingChannel {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("SchedulingChannel")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

impl SchedulingChannel {
    /// Whether a native owner remains, including one retained only for Close retry.
    /// This does not indicate whether the channel is Enabled or operational.
    pub fn is_open(&self) -> bool {
        !self.raw.is_null()
    }

    /// Explicitly enables the attached channel, including after successful
    /// [`ChannelView::disable`]. Idempotent while already enabled.
    ///
    /// # Errors
    /// A provider refusal or exception fails the native lifecycle and preserves
    /// its status and diagnostic. Subsequent calls cannot retry provider Enable.
    pub fn enable(&mut self) -> Result<(), Error> {
        let raw = self.live()?;
        call_with_diagnostic(|d, c, r| {
            // SAFETY: unique live owner, serialized through &mut self.
            unsafe { sys::ams_mel_ir_scheduling_enable(raw, d, c, r) }
        })
    }

    /// Submits the upstream `SchedulingChannel::exec(AbortTask)` once, on an
    /// Enabled channel. Native code copies all five fields during submission.
    /// It does not infer a command ID or require [`TaskListAction::Abort`].
    ///
    /// The independent request survives closure of the channel, Session and
    /// weak views. Polling, timeouts and request Close/Drop do not cancel work.
    /// Inspect the cached [`ReturnResult`] for a provider return or explicit
    /// MEL rejection; neither submission nor completion proves a physical abort.
    /// This operation does not register or consume Scheduling metadata.
    ///
    /// # Errors
    /// Refuses Attached, Failed and Closed channels. Native admission and
    /// provider failures retain their error categories and available diagnostics.
    /// Malformed diagnostics or a missing successful request owner are errors.
    /// A submission error can occur after dispatch and is not proof that the
    /// provider did not execute. This method never retries submission.
    pub fn exec_abort(&mut self, info: &SchedulingTaskInfo) -> Result<ReturnRequest, Error> {
        let raw = self.live()?;
        submit_with("AbortTask", |out, d, c, r| {
            // SAFETY: the unique borrow serializes submission against Close. Native
            // checks Enabled and copies info synchronously. All outputs are writable.
            unsafe {
                sys::ams_mel_ir_scheduling_exec_abort(raw, &raw_task_info(info), out, d, c, r)
            }
        })
    }

    /// Submits one `IRSTStareTask` on an Enabled channel. Native code copies
    /// the values during the call. Rust does not normalize the angles (including
    /// signed zero), change frames or units, or impose scheduling policy.
    ///
    /// Submission and completion are separate. The [`ReturnRequest`] survives
    /// closure of the channel, Session and weak views. A zero-timeout wait polls;
    /// timeout and observer Close/Drop do not cancel admitted work. The cached
    /// [`ReturnResult`] distinguishes a provider Return from an explicit MEL
    /// rejection. Neither establishes physical staring, pointing accuracy, or
    /// image acquisition. This method does not register or consume metadata.
    ///
    /// # Errors
    /// Refuses Attached, Failed and Closed channels. Native validation,
    /// admission and provider failures retain their error categories and
    /// available diagnostics. An error can occur after dispatch, including a
    /// failure to publish the request owner. This method never retries.
    pub fn exec_stare(&mut self, task: &SchedulingStareTask) -> Result<ReturnRequest, Error> {
        let raw = self.live()?;
        submit_with("StareTask", |out, d, c, r| {
            // SAFETY: unique live owner and writable outputs. Native checks
            // Enabled and copies the ABI record synchronously.
            unsafe {
                sys::ams_mel_ir_scheduling_exec_stare(raw, &raw_stare_task(task), out, d, c, r)
            }
        })
    }

    /// Submits one `IRSTScanTask` on an Enabled channel. Native code copies the
    /// values during the call. Rust does not normalize values, change units or
    /// frames, or impose scan feasibility or scheduling policy.
    ///
    /// The independent [`ReturnRequest`] survives channel and Session closure.
    /// A zero-timeout wait polls; timeouts and observer Close/Drop do not cancel
    /// work. The cached [`ReturnResult`] distinguishes a provider Return from
    /// an explicit MEL rejection. Successful provider completion does not
    /// establish physical scanning, image acquisition, or sensor performance.
    /// This operation does not register or consume Scheduling metadata.
    ///
    /// # Errors
    /// Refuses Attached, Failed and Closed channels. Native validation, admission
    /// and provider failures retain their categories and available diagnostics.
    /// An error can occur after dispatch, including failure to publish the request
    /// owner. This method never enables the channel implicitly or retries.
    pub fn exec_scan(&mut self, task: &SchedulingScanTask) -> Result<ReturnRequest, Error> {
        let raw = self.live()?;
        submit_with("ScanTask", |out, d, c, r| {
            // SAFETY: unique live owner and writable outputs. Native checks
            // Enabled and copies the ABI record synchronously.
            unsafe { sys::ams_mel_ir_scheduling_exec_scan(raw, &raw_scan_task(task), out, d, c, r) }
        })
    }

    /// Submits one `IRSTTrackTask` on an explicitly Enabled channel. Native code
    /// copies every stored entry during the call, regardless of the active count.
    /// This method does not register or consume Scheduling metadata.
    ///
    /// The independent [`ReturnRequest`] survives channel and Session closure.
    /// A zero-timeout wait polls; timeout and observer Close/Drop do not cancel
    /// work. The cached [`ReturnResult`] distinguishes a provider Return from
    /// an explicit MEL rejection. Successful provider completion does not
    /// establish physical tracking, sensor performance, or image acquisition.
    ///
    /// # Errors
    /// Refuses Attached, Failed and Closed channels. Native validation rejects
    /// counts above [`SCHEDULING_TRACK_TARGET_CAPACITY`] without dispatching.
    /// Native errors retain their categories and available diagnostics. An error
    /// can occur after dispatch, including failure to publish the request owner.
    /// This method never enables the channel implicitly or retries.
    pub fn exec_track(&mut self, task: &SchedulingTrackTask) -> Result<ReturnRequest, Error> {
        let raw = self.live()?;
        submit_with("TrackTask", |out, d, c, r| {
            // SAFETY: unique live owner and writable outputs. Native checks
            // Enabled and copies the fully populated record synchronously.
            unsafe {
                sys::ams_mel_ir_scheduling_exec_track(raw, &raw_track_task(task), out, d, c, r)
            }
        })
    }

    /// Copies a complete capability snapshot while Attached or Enabled.
    /// It outlives the channel and provider. `task_schedule_depth` is an unmodified
    /// `u32`: zero is a valid application-managed priority mode, not lack of support.
    ///
    /// # Errors
    /// Native errors and shared snapshot conversion errors are reported without
    /// returning a partial snapshot.
    pub fn capabilities(&mut self) -> Result<ChannelCapability, Error> {
        let raw = self.live()?;
        capability_snapshot(|out, d, c, r| {
            // SAFETY: live unique owner; helper manages the snapshot and cleanup.
            unsafe { sys::ams_mel_ir_scheduling_get_capabilities(raw, out, d, c, r) }
        })
    }

    /// Creates a weak common Channel view. Closing it does not close this owner.
    ///
    /// # Errors
    /// A consumed owner is [`ErrorKind::ProviderFailed`]. Other errors follow
    /// the existing common-view output contract.
    pub fn channel_view(&self) -> Result<ChannelView, Error> {
        let raw = self.live()?;
        channel_view_from(
            |out, d, c, r| {
                // SAFETY: the source is live during view creation; output starts null.
                unsafe { sys::ams_mel_ir_channel_from_scheduling(raw, out, d, c, r) }
            },
            "Scheduling",
        )
    }

    /// Stops admission, then delegates disable/detach to native code. Close
    /// calls provider Disable only if this Enable cycle still owes an attempt;
    /// it does not repeat a standalone Disable, even a failed one. Pending
    /// requests can defer physical teardown. Closing a consumed owner is a no-op.
    ///
    /// # Errors
    /// Disable failure is reported even when detach consumes the owner. Only a
    /// documented refusal retaining the same handle permits a retry. Resolve
    /// application Buffer registration obligations before closing; a refusal
    /// for those obligations leaves the owner and its streams usable.
    /// Contradictory release outputs disarm the Rust owner. Drop makes one
    /// diagnostic-free, best-effort attempt on a remaining owner.
    pub fn close(&mut self) -> Result<(), Error> {
        close_with(&mut self.raw, |out, d, c, r| {
            // SAFETY: unique writable slot. Native can consume the owner or
            // retain the same one on detach failure.
            unsafe { sys::ams_mel_ir_scheduling_close(out, d, c, r) }
        })
    }

    /// Closes the original attachment and reports the exact detach outcome.
    /// Outstanding Buffer registrations or operations reject Close without
    /// changing admission. Immediate detach refusal or exception can leave a
    /// Close-only owner for explicit retry, without replaying Close Disable.
    /// Successful detach consumes the owner even if Disable failed. Uncertainty
    /// permanently disarms the owner. Observing deferred cleanup does not own
    /// or cancel the work.
    ///
    /// # Errors
    /// Returns an error if snapshot delivery or validation fails. Inconsistent
    /// outputs disarm the owner; Buffer rejection and provider outcomes are
    /// reported in the snapshot rather than as errors.
    pub fn close_with_result(&mut self) -> Result<(DetachResult, DetachObservation), Error> {
        ir_detach::close_recorded_owner(
            &mut self.raw,
            ir_detach::TypedCloseFamily::Scheduling,
            |owner, result, observation| {
                // SAFETY: unique writable owner, writable result and empty
                // observation slot, as required by the native v1 contract.
                unsafe {
                    sys::ams_mel_ir_scheduling_close_with_result_v1(owner, result, observation)
                }
            },
        )
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrScheduling, Error> {
        if self.is_open() {
            Ok(self.raw)
        } else {
            Err(Error::new(
                ErrorKind::ProviderFailed,
                "IR Scheduling channel is closed",
            ))
        }
    }
}

impl Drop for SchedulingChannel {
    fn drop(&mut self) {
        best_effort_close(mem::replace(&mut self.raw, ptr::null_mut()));
    }
}

fn raw_task_info(info: &SchedulingTaskInfo) -> sys::AmsMelIrTaskInfoV1 {
    sys::AmsMelIrTaskInfoV1 {
        system_time_ns: info.system_time_ns,
        request_id: info.request_id,
        action: info.action as u32,
        precedence_within_priority: info.precedence_within_priority,
        priority: info.priority,
    }
}

fn raw_stare_task(task: &SchedulingStareTask) -> sys::AmsMelIrStareTaskV1 {
    let parameters = task.parameters;
    sys::AmsMelIrStareTaskV1 {
        center_azimuth_rad: parameters.center_azimuth_rad,
        center_elevation_rad: parameters.center_elevation_rad,
        duration_ns: parameters.duration_ns,
        elevation_frame: parameters.elevation_frame as u32,
        azimuth_frame: parameters.azimuth_frame as u32,
        command_id: task.command_id,
        task_info: raw_task_info(&task.task_info),
    }
}

fn raw_scan_task(task: &SchedulingScanTask) -> sys::AmsMelIrScanTaskV1 {
    sys::AmsMelIrScanTaskV1 {
        scan_parameters: raw_scan_parameters(&task.parameters),
        task_info: raw_task_info(&task.task_info),
        command_id: task.command_id,
    }
}

fn raw_track_task(task: &SchedulingTrackTask) -> sys::AmsMelIrTrackTaskV1 {
    let parameters = &task.parameters;
    sys::AmsMelIrTrackTaskV1 {
        track_parameters: sys::AmsMelIrTrackTaskParamV1 {
            duration_ns: parameters.duration_ns,
            count: parameters.count,
            // Iterate over the array, not the caller-supplied count. Even an
            // invalid count reaches native validation with every field initialized.
            targets: std::array::from_fn(|i| {
                let target = &parameters.targets[i];
                sys::AmsMelIrTrackTaskDataV1 {
                    target_id: target.target_id,
                    location_azimuth_rad: target.location_azimuth_rad,
                    location_elevation_rad: target.location_elevation_rad,
                    rate_azimuth_rad_per_second: target.rate_azimuth_rad_per_second,
                    rate_elevation_rad_per_second: target.rate_elevation_rad_per_second,
                }
            }),
        },
        task_info: raw_task_info(&task.task_info),
        command_id: task.command_id,
    }
}

fn submit_with(
    operation: &str,
    submit: impl FnOnce(&mut *mut sys::AmsMelIrReturnRequest, *mut c_char, usize, *mut usize) -> i32,
) -> Result<ReturnRequest, Error> {
    // Guard even an unexpected handle on failure or malformed success. Drop
    // attempts cleanup once, without adopting the output as a usable request.
    let mut owner = ReturnRequest {
        raw: ptr::null_mut(),
        _not_send_sync: Rc::new(()),
    };
    call_with_diagnostic(|d, c, r| submit(&mut owner.raw, d, c, r))?;
    if owner.raw.is_null() {
        return Err(protocol(&format!(
            "Scheduling {operation} succeeded without a request owner"
        )));
    }
    Ok(owner)
}

fn best_effort_close(mut raw: *mut sys::AmsMelIrScheduling) {
    if !raw.is_null() {
        // SAFETY: unique owner and valid null diagnostics. Never reuse the
        // output slot, including when detach fails and leaves the graph intact.
        let _ = unsafe {
            sys::ams_mel_ir_scheduling_close(&mut raw, ptr::null_mut(), 0, ptr::null_mut())
        };
    }
}

fn close_with(
    raw: &mut *mut sys::AmsMelIrScheduling,
    close: impl FnOnce(*mut *mut sys::AmsMelIrScheduling, *mut c_char, usize, *mut usize) -> i32,
) -> Result<(), Error> {
    let original = mem::replace(raw, ptr::null_mut());
    if original.is_null() {
        return Ok(());
    }
    let mut output = original;
    let mut status = sys::AMS_MEL_INTERNAL_ERROR;
    let result = call_with_diagnostic(|d, c, r| {
        status = close(&mut output, d, c, r);
        status
    });
    // As for Stacked, only a well-formed ProviderFailed with the exact same
    // pointer authorizes another Close. A consumed or contradictory output
    // cannot reach Drop, even when the diagnostic itself is malformed.
    if status == sys::AMS_MEL_PROVIDER_FAILED
        && output == original
        && result.as_ref().is_err_and(|error| {
            error.kind() == &ErrorKind::ProviderFailed
                && error
                    .diagnostic_required()
                    .is_some_and(|required| (1..=DIAGNOSTIC_CAPACITY).contains(&required))
        })
    {
        *raw = original;
    }
    result?;
    if !output.is_null() {
        return Err(protocol(
            "Scheduling close succeeded without releasing the owner",
        ));
    }
    Ok(())
}

fn open_with(
    config: &SchedulingConfig,
    open: impl FnOnce(
        &sys::AmsMelIrSchedulingConfigV1,
        *mut *mut sys::AmsMelIrScheduling,
        *mut c_char,
        usize,
        *mut usize,
    ) -> i32,
    close: impl FnOnce(*mut sys::AmsMelIrScheduling),
) -> Result<SchedulingChannel, Error> {
    let config = sys::AmsMelIrSchedulingConfigV1 {
        channel_id: raw_uci_id(&config.channel_id),
        platform_id: raw_uci_id(&config.platform_id),
        channel_type: sys::AMS_MEL_IR_CHANNEL_SCHEDULING,
        sensor_location: sys::AmsMelComponentLocationV1 {
            offset_x_m: config.sensor_location.offset_x_m(),
            offset_y_m: config.sensor_location.offset_y_m(),
            offset_z_m: config.sensor_location.offset_z_m(),
            key: string_view(config.sensor_location.key()),
            system_name: string_view(config.sensor_location.system_name()),
        },
    };
    let mut raw = ptr::null_mut();
    if let Err(error) = call_with_diagnostic(|d, c, r| open(&config, &mut raw, d, c, r)) {
        if !raw.is_null() {
            close(raw);
        }
        return Err(error);
    }
    if raw.is_null() {
        return Err(protocol(
            "Scheduling open succeeded without a channel owner",
        ));
    }
    Ok(SchedulingChannel {
        raw,
        _not_send_sync: PhantomData,
    })
}

#[cfg(test)]
mod tests;
