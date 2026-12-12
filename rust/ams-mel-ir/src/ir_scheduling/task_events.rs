//! Owned reception of the optional upstream `TaskEvents` metadata callback.
//!
//! This family reuses the shared Scheduling metadata ownership protocol and
//! adds only the checked five-field copy and the [`TaskEventType`] mapping.
use super::metadata::{self, EventOps, Owned};
use super::*;

const FAMILY: &str = "Scheduling TaskEvents";

/// Published IR MEL `EventType` carried by [`TaskEvents`].
///
/// All eight alternatives are valid metadata. [`TaskEventType::NotSet`] is
/// the upstream default and still a delivered event. The two reserved
/// alternatives are passed through without operational meaning; their
/// numeric values are 4 and 5, not 11 and 12. This is distinct from
/// [`TaskKind`] and [`TaskCompletionStatus`]. Any other native value rejects
/// the complete report.
///
/// ```
/// use ams_mel_ir::TaskEventType;
/// assert_eq!(TaskEventType::Reserved11 as u32, 4);
/// assert_eq!(TaskEventType::Reserved12 as u32, 5);
/// assert_eq!(TaskEventType::AccelComplete as u32, 7);
/// ```
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u32)]
pub enum TaskEventType {
    /// Upstream `enumNotSet` (0), a valid delivered value.
    NotSet = 0,
    /// Upstream `SLEW_START` (1).
    SlewStart = 1,
    /// Upstream `SCAN_START` (2).
    ScanStart = 2,
    /// Upstream `BREAK_SCAN` (3).
    BreakScan = 3,
    /// Upstream `Reserved11` (4); reserved, uninterpreted.
    Reserved11 = 4,
    /// Upstream `Reserved12` (5); reserved, uninterpreted.
    Reserved12 = 5,
    /// Upstream `ACCEL_START` (6).
    AccelStart = 6,
    /// Upstream `ACCEL_COMPLETE` (7).
    AccelComplete = 7,
}

impl TaskEventType {
    /// Checked mapping of every published native value; no transmutation.
    fn from_raw(value: u32) -> Option<Self> {
        Some(match value {
            sys::AMS_MEL_IR_TASK_EVENT_NOT_SET => Self::NotSet,
            sys::AMS_MEL_IR_TASK_EVENT_SLEW_START => Self::SlewStart,
            sys::AMS_MEL_IR_TASK_EVENT_SCAN_START => Self::ScanStart,
            sys::AMS_MEL_IR_TASK_EVENT_BREAK_SCAN => Self::BreakScan,
            sys::AMS_MEL_IR_TASK_EVENT_RESERVED_11 => Self::Reserved11,
            sys::AMS_MEL_IR_TASK_EVENT_RESERVED_12 => Self::Reserved12,
            sys::AMS_MEL_IR_TASK_EVENT_ACCEL_START => Self::AccelStart,
            sys::AMS_MEL_IR_TASK_EVENT_ACCEL_COMPLETE => Self::AccelComplete,
            _ => return None,
        })
    }
}

/// Owned copy of all five getters of an upstream `TaskEvents`.
///
/// It is independent of native owners and the provider, and is not an FFI
/// record. Every numeric field is copied bit for bit: zero, extrema, negative
/// times, high-bit identifiers, duplicates and non-monotonic sequences are
/// preserved. No epoch, time synchronization, identifier relationship or
/// event ordering is inferred. An event is not proof of task success,
/// physical motion, pointing or correlation with a local command.
///
/// ```
/// use ams_mel_ir::{TaskEventType, TaskEvents};
/// let report = TaskEvents {
///     event_type: TaskEventType::NotSet,
///     scan_bar: u32::MAX,
///     stop_number: 0,
///     system_time_ns: i64::MIN,
///     track_id: 0x8000_0000,
/// };
/// let copy = report; // Copy: no native ownership is involved
/// assert_eq!(copy, report);
/// ```
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TaskEvents {
    /// Upstream `getEventType()`, checked against the eight published values.
    pub event_type: TaskEventType,
    /// Upstream `getScanBar()`, full-width unsigned.
    pub scan_bar: u32,
    /// Upstream `getStopNumber()`, full-width unsigned.
    pub stop_number: u32,
    /// Upstream `getSystemTime()` as an exact signed nanosecond count, with
    /// no epoch or clock conversion.
    pub system_time_ns: i64,
    /// Upstream `getTrackId()`: **unsigned**, unlike the signed track IDs of
    /// other Scheduling records. No track correlation is inferred.
    pub track_id: u32,
}

/// Snapshot of the three saturating native counters; reading does not reset them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TaskEventsCounters {
    /// Native callback invocations, including dropped, malformed and late deliveries.
    pub events_received: u64,
    /// Valid incoming events dropped while full; queued events are not evicted.
    pub events_dropped_queue_full: u64,
    /// Null payloads, unknown EventType values or native snapshot allocation failures.
    pub malformed_or_unsupported: u64,
}

/// Failed [`SchedulingChannel::open_task_events`].
///
/// TaskEvents is an optional upstream callback. A provider that does not
/// offer it reports `Some(CommandReturn::NotSupported)` through
/// [`registration`](Self::registration), distinct from the other refusals,
/// unknown Returns (`None`), exceptions (`None`) and local failures (`None`).
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TaskEventsOpenError {
    error: Error,
    registration: Option<CommandReturn>,
}

impl TaskEventsOpenError {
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

impl From<metadata::OpenFailure> for TaskEventsOpenError {
    fn from(value: metadata::OpenFailure) -> Self {
        Self {
            error: value.error,
            registration: value.registration,
        }
    }
}

impl fmt::Display for TaskEventsOpenError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} (TaskEvents registration: {:?})",
            self.error, self.registration
        )
    }
}

impl std::error::Error for TaskEventsOpenError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.error)
    }
}

/// Unique consumer of one Scheduling owner's native TaskEvents queue.
///
/// It borrows neither the [`SchedulingChannel`] nor the [`Session`], and is
/// independent of every Scheduling request and other metadata stream. Close
/// ends consumption without unregistering, cancelling a request or promising
/// callback quiescence. Drop makes at most one best-effort release attempt.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::TaskEventsStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::TaskEventsStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::TaskEventsStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::TaskEventsStream>();
/// ```
pub struct TaskEventsStream {
    owner: Owned<sys::AmsMelIrSchedulingTaskEventsMetadata>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for TaskEventsStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("TaskEventsStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

type ReportOps = EventOps<sys::AmsMelIrSchedulingTaskEventsEvent, sys::AmsMelIrTaskEventsV1>;

static EVENT_OPS: ReportOps = EventOps {
    view: sys::ams_mel_ir_scheduling_task_events_event_view,
    release: sys::ams_mel_ir_scheduling_task_events_event_close,
};

/// Copies all five fields; an unknown EventType rejects the whole report.
fn report_from_raw(raw: &sys::AmsMelIrTaskEventsV1) -> Result<TaskEvents, Error> {
    let event_type = TaskEventType::from_raw(raw.event_type).ok_or_else(|| {
        protocol(&format!(
            "{FAMILY} view returned unknown EventType value {}",
            raw.event_type
        ))
    })?;
    Ok(TaskEvents {
        event_type,
        scan_bar: raw.scan_bar,
        stop_number: raw.stop_number,
        system_time_ns: raw.system_time_ns,
        track_id: raw.track_id,
    })
}

impl SchedulingChannel {
    /// Registers the optional upstream `TaskEvents` callback on an Attached or
    /// Enabled channel. It does not enable the channel, submit a command or
    /// register other families. Synchronous deliveries are supported.
    ///
    /// The independent FIFO holds at most `queue_capacity` events and drops
    /// valid incoming events when full. Once the provider is called, the one
    /// shot is consumed even on refusal or exception. Closing the stream does
    /// not restore it.
    ///
    /// # Errors
    /// A locally closed channel gives [`ErrorKind::ProviderFailed`]; zero
    /// capacity, native ineligibility and a repeated attempt give
    /// [`ErrorKind::InvalidArgument`]. These publish no provider Return.
    /// Other failures preserve the error and any recognized Return
    /// separately, so a provider's `NotSupported` for this optional callback
    /// remains distinguishable.
    pub fn open_task_events(
        &mut self,
        queue_capacity: usize,
    ) -> Result<TaskEventsStream, TaskEventsOpenError> {
        let raw = self.live().map_err(|error| metadata::OpenFailure {
            error,
            registration: None,
        })?;
        let owner = metadata::open_owned(
            FAMILY,
            queue_capacity,
            sys::ams_mel_ir_scheduling_task_events_close,
            |out, registration, d, c, r| {
                // SAFETY: unique live channel and initialized, writable outputs.
                unsafe {
                    sys::ams_mel_ir_scheduling_task_events_open(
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
        )?;
        Ok(TaskEventsStream {
            owner,
            _not_send_sync: PhantomData,
        })
    }
}

impl TaskEventsStream {
    /// Whether the stream still owns its native consumer, even after delivery stops.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Returns the oldest queued event as a complete owned copy.
    /// A zero timeout polls; a positive timeout bounds only the native wait.
    /// Neither receiving nor timing out completes, correlates or cancels a request.
    ///
    /// # Errors
    /// An active empty queue gives [`ErrorKind::Timeout`]. After Scheduling
    /// Close the queue drains before [`ErrorKind::StreamStopped`] or
    /// [`ErrorKind::ProviderFailed`] (failed cleanup). A locally closed stream
    /// also gives `ProviderFailed`. An invalid view or unknown EventType gives
    /// [`ErrorKind::ProtocolInconsistency`]. No partial report is returned.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<TaskEvents, Error> {
        let raw = self.live()?;
        metadata::receive_owned(
            FAMILY,
            &EVENT_OPS,
            |out, d, c, r| {
                // SAFETY: live stream and a null-initialized event slot owned by the guard.
                unsafe {
                    sys::ams_mel_ir_scheduling_task_events_receive(raw, timeout_ms, out, d, c, r)
                }
            },
            report_from_raw,
        )
    }

    /// Copies the native counters without resetting them. They remain readable
    /// after Scheduling Close until the stream itself closes. Rust conversion
    /// errors do not change these native callback counters.
    pub fn counters(&mut self) -> Result<TaskEventsCounters, Error> {
        let raw = self.live()?;
        let counters = metadata::counters_with(|out, d, c, r| {
            // SAFETY: live stream and writable output storage.
            unsafe { sys::ams_mel_ir_scheduling_task_events_get_counters(raw, out, d, c, r) }
        })?;
        Ok(TaskEventsCounters {
            events_received: counters.events_received,
            events_dropped_queue_full: counters.events_dropped_queue_full,
            malformed_or_unsupported: counters.malformed_or_unsupported,
        })
    }

    /// Ends consumption and discards unread events without unregistering.
    /// Idempotent locally: after a release attempt, neither Close nor Drop
    /// retries even if native consumption is uncertain.
    pub fn close(&mut self) -> Result<(), Error> {
        self.owner.release(FAMILY)
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrSchedulingTaskEventsMetadata, Error> {
        self.is_open()
            .then_some(self.owner.raw)
            .ok_or_else(|| Error::new(ErrorKind::ProviderFailed, "TaskEvents stream is closed"))
    }
}

#[cfg(test)]
#[path = "tests/task_events.rs"]
mod tests;
