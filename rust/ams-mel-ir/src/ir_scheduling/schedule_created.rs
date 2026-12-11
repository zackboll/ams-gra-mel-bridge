//! Owned reception of the upstream `SchedCreatedRep` metadata callback.
use super::metadata::{self, EventOps, Owned};
use super::*;

const FAMILY: &str = "Scheduling SchedCreatedRep";

/// Owned copy of every getter of an upstream `ActivityRecord`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ActivityRecord {
    /// Full-width activity identifier.
    pub activity_id: u32,
    /// Task kind; reserved alternatives carry no operational meaning.
    pub task_id: TaskKind,
    /// Signed track identifier.
    pub track_id: i32,
    /// All four position components, copied without changing their bits.
    pub position: RangeAzimuthElevation,
    /// Exact signed duration in nanoseconds.
    pub duration_ns: i64,
}

/// Owned copy of an upstream `SchedCreatedRep`, independent of native owners
/// and the provider. This is not an FFI record or proof of schedule execution.
#[derive(Clone, Debug, PartialEq)]
pub struct SchedCreatedRep {
    /// Full-width command identifier; no request correlation is inferred.
    pub command_id: u32,
    /// Full-width scan identifier, independent of the command identifier.
    pub scan_id: u32,
    /// Exact signed estimated duration in nanoseconds.
    pub estimated_duration_ns: i64,
    /// Provider's scalar activity count, independent of `activities.len()`.
    pub activity_count: u32,
    /// Complete upstream vector in original order, including duplicates.
    pub activities: Vec<ActivityRecord>,
}

/// Snapshot of the three saturating native counters; reading does not reset them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ScheduleCreatedCounters {
    /// Native callback invocations, including dropped, malformed and late deliveries.
    pub events_received: u64,
    /// Valid incoming reports dropped while full; queued reports are not evicted.
    pub events_dropped_queue_full: u64,
    /// Null payloads, invalid task discriminators or native snapshot allocation failures.
    pub malformed_or_unsupported: u64,
}

/// Failed [`SchedulingChannel::open_schedule_created`].
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScheduleCreatedOpenError {
    error: Error,
    registration: Option<CommandReturn>,
}

impl ScheduleCreatedOpenError {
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

impl From<metadata::OpenFailure> for ScheduleCreatedOpenError {
    fn from(value: metadata::OpenFailure) -> Self {
        Self {
            error: value.error,
            registration: value.registration,
        }
    }
}

impl fmt::Display for ScheduleCreatedOpenError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} (SchedCreatedRep registration: {:?})",
            self.error, self.registration
        )
    }
}

impl std::error::Error for ScheduleCreatedOpenError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.error)
    }
}

/// Unique consumer of one Scheduling owner's native SchedCreatedRep queue.
///
/// It borrows neither the [`SchedulingChannel`] nor the [`Session`]. Close
/// ends consumption without unregistering or promising callback quiescence.
/// Drop makes at most one best-effort release attempt.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::ScheduleCreatedStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::ScheduleCreatedStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::ScheduleCreatedStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::ScheduleCreatedStream>();
/// ```
pub struct ScheduleCreatedStream {
    owner: Owned<sys::AmsMelIrSchedulingCreatedMetadata>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for ScheduleCreatedStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ScheduleCreatedStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

type ReportOps = EventOps<sys::AmsMelIrSchedulingCreatedEvent, sys::AmsMelIrSchedCreatedRepV1>;

static EVENT_OPS: ReportOps = EventOps {
    view: sys::ams_mel_ir_scheduling_schedule_created_event_view,
    release: sys::ams_mel_ir_scheduling_schedule_created_event_close,
};

/// # Safety
/// A structurally valid nonempty span must refer to initialized, immutable
/// activity records that remain live for the copy. The event owns that storage.
unsafe fn report_from_raw(raw: &sys::AmsMelIrSchedCreatedRepV1) -> Result<SchedCreatedRep, Error> {
    // SAFETY: the caller guarantees storage for a structurally valid span.
    // Validate its pointer and byte length before forming any slice.
    let activities = unsafe {
        checked_span(
            raw.activities.data,
            raw.activities.size,
            "SchedCreatedRep activities",
        )?
    };
    let activities = copy_mapped(activities, "SchedCreatedRep activities", |activity| {
        let task_id = TaskKind::from_raw(activity.task_id).ok_or_else(|| {
            protocol(&format!(
                "{FAMILY} view returned unknown activity task_id {}",
                activity.task_id
            ))
        })?;
        Ok(ActivityRecord {
            activity_id: activity.activity_id,
            task_id,
            track_id: activity.track_id,
            position: RangeAzimuthElevation {
                range_m: activity.position.range_m,
                azimuth_rad: activity.position.azimuth_rad,
                elevation_rad: activity.position.elevation_rad,
                range_rate_mps: activity.position.range_rate_mps,
            },
            duration_ns: activity.duration_ns,
        })
    })?;
    Ok(SchedCreatedRep {
        command_id: raw.command_id,
        scan_id: raw.scan_id,
        estimated_duration_ns: raw.estimated_duration_ns,
        activity_count: raw.activity_count,
        activities,
    })
}

impl SchedulingChannel {
    /// Registers the upstream `SchedCreatedRep` callback on an Attached or
    /// Enabled channel. It does not enable the channel, submit a command or
    /// register other families. Synchronous deliveries are supported.
    ///
    /// Capacity limits the number of reports, **not** the total activity-vector
    /// bytes. The independent FIFO drops valid incoming reports when full.
    /// Once the provider is called, the one shot is consumed even on refusal
    /// or exception. Closing the stream does not restore it.
    ///
    /// # Errors
    /// A locally closed channel gives [`ErrorKind::ProviderFailed`]; zero
    /// capacity, native ineligibility and a repeated attempt give
    /// [`ErrorKind::InvalidArgument`]. These publish no provider Return.
    /// Other failures preserve the error and any recognized Return separately.
    pub fn open_schedule_created(
        &mut self,
        queue_capacity: usize,
    ) -> Result<ScheduleCreatedStream, ScheduleCreatedOpenError> {
        let raw = self.live().map_err(|error| metadata::OpenFailure {
            error,
            registration: None,
        })?;
        let owner = metadata::open_owned(
            FAMILY,
            queue_capacity,
            sys::ams_mel_ir_scheduling_schedule_created_close,
            |out, registration, d, c, r| {
                // SAFETY: unique live channel and initialized, writable outputs.
                unsafe {
                    sys::ams_mel_ir_scheduling_schedule_created_open(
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
        Ok(ScheduleCreatedStream {
            owner,
            _not_send_sync: PhantomData,
        })
    }
}

impl ScheduleCreatedStream {
    /// Whether the stream still owns its native consumer, even after delivery stops.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Returns the oldest queued report, copying the entire activity vector.
    /// A zero timeout polls; a positive timeout bounds only the native wait.
    /// Neither receiving nor timing out completes or cancels a request.
    ///
    /// # Errors
    /// An active empty queue gives [`ErrorKind::Timeout`]. After Scheduling
    /// Close the queue drains before [`ErrorKind::StreamStopped`] or
    /// [`ErrorKind::ProviderFailed`] (failed cleanup). A locally closed stream
    /// also gives `ProviderFailed`. An invalid span or discriminator gives
    /// [`ErrorKind::ProtocolInconsistency`], and failed allocation gives
    /// [`ErrorKind::InternalError`]. No partial report is returned.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<SchedCreatedRep, Error> {
        let raw = self.live()?;
        metadata::receive_owned(
            FAMILY,
            &EVENT_OPS,
            |out, d, c, r| {
                // SAFETY: live stream and a null-initialized event slot owned by the guard.
                unsafe {
                    sys::ams_mel_ir_scheduling_schedule_created_receive(
                        raw, timeout_ms, out, d, c, r,
                    )
                }
            },
            // SAFETY: EVENT_OPS supplies event-owned storage, kept alive by the guard.
            |view| unsafe { report_from_raw(view) },
        )
    }

    /// Copies the native counters without resetting them. They remain readable
    /// after Scheduling Close until the stream itself closes. Rust copy errors
    /// do not change these native callback counters.
    pub fn counters(&mut self) -> Result<ScheduleCreatedCounters, Error> {
        let raw = self.live()?;
        let counters = metadata::counters_with(|out, d, c, r| {
            // SAFETY: live stream and writable output storage.
            unsafe { sys::ams_mel_ir_scheduling_schedule_created_get_counters(raw, out, d, c, r) }
        })?;
        Ok(ScheduleCreatedCounters {
            events_received: counters.events_received,
            events_dropped_queue_full: counters.events_dropped_queue_full,
            malformed_or_unsupported: counters.malformed_or_unsupported,
        })
    }

    /// Ends consumption and discards unread reports without unregistering.
    /// Idempotent locally: after a release attempt, neither Close nor Drop
    /// retries even if native consumption is uncertain.
    pub fn close(&mut self) -> Result<(), Error> {
        self.owner.release(FAMILY)
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrSchedulingCreatedMetadata, Error> {
        self.is_open().then_some(self.owner.raw).ok_or_else(|| {
            Error::new(
                ErrorKind::ProviderFailed,
                "SchedCreatedRep stream is closed",
            )
        })
    }
}

#[cfg(test)]
#[path = "tests/schedule_created.rs"]
mod tests;
