//! Owned reception of the upstream `TaskExecutingRep` metadata callback.
use super::metadata::{self, EventOps, Owned};
use super::*;

const FAMILY: &str = "Scheduling TaskExecutingRep";

/// Published IR MEL `TaskCompStatus`, describing only the previous task.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u32)]
pub enum TaskCompletionStatus {
    /// Upstream `NoTask` (0).
    NoTask = 0,
    /// Upstream `Complete` (1).
    Complete = 1,
    /// Upstream `Timeout` (2); not the timeout of a receive call.
    Timeout = 2,
    /// Upstream `Abort` (3).
    Abort = 3,
    /// Upstream `Skipped` (4).
    Skipped = 4,
}

impl TaskCompletionStatus {
    fn from_raw(value: u32) -> Option<Self> {
        Some(match value {
            sys::AMS_MEL_IR_TASK_COMP_STATUS_NO_TASK => Self::NoTask,
            sys::AMS_MEL_IR_TASK_COMP_STATUS_COMPLETE => Self::Complete,
            sys::AMS_MEL_IR_TASK_COMP_STATUS_TIMEOUT => Self::Timeout,
            sys::AMS_MEL_IR_TASK_COMP_STATUS_ABORT => Self::Abort,
            sys::AMS_MEL_IR_TASK_COMP_STATUS_SKIPPED => Self::Skipped,
            _ => return None,
        })
    }
}

/// Owned copy of all ten fields of an upstream `TaskExecutingRep`.
///
/// Identifiers and task kinds are independent. Signed values are preserved,
/// including negatives and extrema. This is not an FFI record. It reports
/// what the provider says is executing, not independent proof of execution,
/// completion, success or physical sensor behavior.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TaskExecutingRep {
    /// Upstream `getCommandID()`, unchanged.
    pub command_id: u32,
    /// Upstream `getActivityId()`, unchanged.
    pub activity_id: u32,
    /// Upstream `getReqId()`, unchanged.
    pub request_id: u32,
    /// Current task from `getTask()`; reserved values carry no operational meaning.
    pub task: TaskKind,
    /// Exact signed nanosecond count from `getEstimatedDuration()`.
    pub estimated_duration_ns: i64,
    /// Signed track identifier from `getTrackId()`.
    pub track_id: i32,
    /// Upstream `getPrevActivityId()`, unchanged.
    pub previous_activity_id: u32,
    /// Upstream `getPrevReqId()`, unchanged.
    pub previous_request_id: u32,
    /// Previous task from `getPrevTask()`, independent of the current task.
    pub previous_task: TaskKind,
    /// Upstream `getPrevTaskStatus()`; never the current task's status.
    pub previous_task_status: TaskCompletionStatus,
}

/// Snapshot of the three saturating native counters; reading does not reset them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TaskExecutingCounters {
    /// Native callback invocations, including dropped, malformed and late deliveries.
    pub events_received: u64,
    /// Valid incoming reports dropped while full; queued reports are not evicted.
    pub events_dropped_queue_full: u64,
    /// Null payloads, invalid enums or native allocation failures.
    pub malformed_or_unsupported: u64,
}

/// Failed [`SchedulingChannel::open_task_executing`].
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TaskExecutingOpenError {
    error: Error,
    registration: Option<CommandReturn>,
}

impl TaskExecutingOpenError {
    /// Native or safe-layer error category and diagnostic.
    pub fn error(&self) -> &Error {
        &self.error
    }

    /// Actual provider Return, if native code published a recognized value.
    /// Local failures, exceptions and unknown Returns give `None`.
    pub fn registration(&self) -> Option<CommandReturn> {
        self.registration
    }
}

impl From<metadata::OpenFailure> for TaskExecutingOpenError {
    fn from(value: metadata::OpenFailure) -> Self {
        Self {
            error: value.error,
            registration: value.registration,
        }
    }
}

impl fmt::Display for TaskExecutingOpenError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} (TaskExecutingRep registration: {:?})",
            self.error, self.registration
        )
    }
}

impl std::error::Error for TaskExecutingOpenError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.error)
    }
}

/// Unique consumer of the native TaskExecutingRep queue of one Scheduling owner.
///
/// It borrows neither the [`SchedulingChannel`] nor the [`Session`]. Closing
/// it ends consumption without unregistering or waiting for callback
/// quiescence. Native code retains provider code while callbacks can still
/// run. Drop makes at most one best-effort release attempt.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::TaskExecutingStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::TaskExecutingStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::TaskExecutingStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::TaskExecutingStream>();
/// ```
pub struct TaskExecutingStream {
    owner: Owned<sys::AmsMelIrSchedulingRepMetadata>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for TaskExecutingStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("TaskExecutingStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

type ReportOps = EventOps<sys::AmsMelIrSchedulingRepEvent, sys::AmsMelIrTaskExecutingRepV1>;

static EVENT_OPS: ReportOps = EventOps {
    view: sys::ams_mel_ir_scheduling_task_executing_event_view,
    release: sys::ams_mel_ir_scheduling_task_executing_event_close,
};

fn report_from_raw(raw: &sys::AmsMelIrTaskExecutingRepV1) -> Result<TaskExecutingRep, Error> {
    fn invalid(field: &str, value: u32) -> Error {
        protocol(&format!(
            "{FAMILY} view returned unknown {field} value {value}"
        ))
    }

    Ok(TaskExecutingRep {
        command_id: raw.command_id,
        activity_id: raw.activity_id,
        request_id: raw.request_id,
        task: TaskKind::from_raw(raw.task).ok_or_else(|| invalid("task", raw.task))?,
        estimated_duration_ns: raw.estimated_duration_ns,
        track_id: raw.track_id,
        previous_activity_id: raw.previous_activity_id,
        previous_request_id: raw.previous_request_id,
        previous_task: TaskKind::from_raw(raw.previous_task)
            .ok_or_else(|| invalid("previous task", raw.previous_task))?,
        previous_task_status: TaskCompletionStatus::from_raw(raw.previous_task_status)
            .ok_or_else(|| invalid("previous task status", raw.previous_task_status))?,
    })
}

impl SchedulingChannel {
    /// Explicitly registers the upstream `TaskExecutingRep` callback and
    /// returns a consumer of its independent bounded native FIFO.
    ///
    /// Attached and Enabled owners can register, including when an
    /// [`ExecuteTaskAckStream`] is open. This does not enable the channel or
    /// register another family. Synchronous deliveries are queued during
    /// registration. Once the provider is called, the one shot is consumed,
    /// even on refusal or exception. Closing the stream does not restore it.
    ///
    /// # Errors
    /// A locally closed channel gives [`ErrorKind::ProviderFailed`]; zero
    /// capacity, native ineligibility and a repeated attempt give
    /// [`ErrorKind::InvalidArgument`]. These publish no provider Return.
    /// Other failures preserve the error and any recognized provider Return
    /// separately. An unexpected owner is released once, keeping the primary error.
    pub fn open_task_executing(
        &mut self,
        queue_capacity: usize,
    ) -> Result<TaskExecutingStream, TaskExecutingOpenError> {
        let raw = self.live().map_err(|error| TaskExecutingOpenError {
            error,
            registration: None,
        })?;
        TaskExecutingStream::open_with(
            queue_capacity,
            sys::ams_mel_ir_scheduling_task_executing_close,
            |out, registration, d, c, r| {
                // SAFETY: unique live channel; the helper supplies initialized,
                // writable slots for this synchronous call.
                unsafe {
                    sys::ams_mel_ir_scheduling_task_executing_open(
                        raw,
                        queue_capacity,
                        out,
                        registration,
                        d,
                        c,
                        r,
                    )
                }
            },
        )
    }
}

impl TaskExecutingStream {
    fn open_with(
        queue_capacity: usize,
        release: metadata::Release<sys::AmsMelIrSchedulingRepMetadata>,
        open: impl FnOnce(
            *mut *mut sys::AmsMelIrSchedulingRepMetadata,
            *mut u32,
            *mut c_char,
            usize,
            *mut usize,
        ) -> i32,
    ) -> Result<Self, TaskExecutingOpenError> {
        let owner = metadata::open_owned(FAMILY, queue_capacity, release, open)?;
        Ok(Self {
            owner,
            _not_send_sync: PhantomData,
        })
    }

    /// Whether this stream still owns its native consumer, even if the
    /// Scheduling channel has stopped delivery.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Returns the oldest queued report as an owned value. A zero timeout
    /// polls; a positive timeout bounds only this wait. Receiving does not
    /// complete, cancel or consume any request, even if identifiers match.
    ///
    /// # Errors
    /// An active empty queue gives [`ErrorKind::Timeout`]. After Scheduling
    /// Close the queue drains, then reports [`ErrorKind::StreamStopped`] or
    /// [`ErrorKind::ProviderFailed`] if cleanup failed. A locally closed stream
    /// gives `ProviderFailed`. An invalid discriminator in a native view is
    /// [`ErrorKind::ProtocolInconsistency`]: the whole report is rejected and
    /// its event is still released once.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<TaskExecutingRep, Error> {
        self.receive_with(
            timeout_ms,
            &EVENT_OPS,
            sys::ams_mel_ir_scheduling_task_executing_receive,
        )
    }

    fn receive_with(
        &mut self,
        timeout_ms: u32,
        ops: &ReportOps,
        receive: unsafe extern "C" fn(
            *mut sys::AmsMelIrSchedulingRepMetadata,
            u32,
            *mut *mut sys::AmsMelIrSchedulingRepEvent,
            *mut c_char,
            usize,
            *mut usize,
        ) -> i32,
    ) -> Result<TaskExecutingRep, Error> {
        let raw = self.live()?;
        metadata::receive_owned(
            FAMILY,
            ops,
            |out, d, c, r| {
                // SAFETY: the unique borrow keeps the stream alive; the event slot
                // starts null and belongs to the receive guard.
                unsafe { receive(raw, timeout_ms, out, d, c, r) }
            },
            report_from_raw,
        )
    }

    /// Copies the three native counters without resetting them. Counters remain
    /// readable after Scheduling Close, while the stream is still owned.
    ///
    /// # Errors
    /// A locally closed stream gives [`ErrorKind::ProviderFailed`]. Native or
    /// diagnostic failure returns no snapshot.
    pub fn counters(&mut self) -> Result<TaskExecutingCounters, Error> {
        let raw = self.live()?;
        let counters = metadata::counters_with(|out, d, c, r| {
            // SAFETY: native owner is live and output storage is writable.
            unsafe { sys::ams_mel_ir_scheduling_task_executing_get_counters(raw, out, d, c, r) }
        })?;
        Ok(TaskExecutingCounters {
            events_received: counters.events_received,
            events_dropped_queue_full: counters.events_dropped_queue_full,
            malformed_or_unsupported: counters.malformed_or_unsupported,
        })
    }

    /// Ends consumption of this family only. Upstream has no unregister;
    /// closing does not disable or detach the channel or allow registration again.
    /// Repeated Close is a no-op.
    ///
    /// # Errors
    /// Release failure is reported, but does not restore ownership: neither
    /// Close nor Drop retries an uncertain release.
    pub fn close(&mut self) -> Result<(), Error> {
        self.owner.release(FAMILY)
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrSchedulingRepMetadata, Error> {
        if self.is_open() {
            Ok(self.owner.raw)
        } else {
            Err(Error::new(
                ErrorKind::ProviderFailed,
                "Scheduling TaskExecutingRep stream is closed",
            ))
        }
    }
}

#[cfg(test)]
#[path = "tests/task_executing.rs"]
mod tests;
