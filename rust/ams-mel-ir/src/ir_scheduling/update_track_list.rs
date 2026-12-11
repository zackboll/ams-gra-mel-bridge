//! Owned reception of the upstream `UpdateTrackListResponse` metadata callback.
//!
//! This callback is separate from the typed `send(PrioritizedTrackListCmd)`
//! future. It reuses the shared Scheduling metadata ownership protocol and the
//! existing [`TrackListResponse`] receipt and its checked conversion.
use super::metadata::{self, EventOps, Owned};
use super::prioritized::track_list_response;
use super::*;

const FAMILY: &str = "Scheduling UpdateTrackListResponse";
/// Diagnostic source for an unknown receipt in an event view.
const VIEW: &str = "Scheduling UpdateTrackListResponse view";

/// Owned copy of both getters of an upstream `UpdateTrackListResponse`.
///
/// It is independent of native owners and the provider, and is not an FFI
/// record. Every [`TrackListResponse`], including both rejection receipts, is
/// valid metadata. A receipt is not proof of task execution, schedule
/// feasibility or physical sensor behavior.
///
/// ```
/// use ams_mel_ir::{TrackListResponse, UpdateTrackListResponse};
/// let report = UpdateTrackListResponse {
///     command_id: u32::MAX,
///     response: TrackListResponse::RejectedExpired,
/// };
/// let copy = report; // Copy: no native ownership is involved
/// assert_eq!(copy, report);
/// ```
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct UpdateTrackListResponse {
    /// Full-width command identifier; no request correlation is inferred.
    pub command_id: u32,
    /// Published receipt, shared with [`TrackListResult::Completed`].
    pub response: TrackListResponse,
}

/// Snapshot of the three saturating native counters; reading does not reset them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct UpdateTrackListCounters {
    /// Native callback invocations, including dropped, malformed and late deliveries.
    pub events_received: u64,
    /// Valid incoming reports dropped while full; queued reports are not evicted.
    pub events_dropped_queue_full: u64,
    /// Null payloads, unknown receipts or native snapshot allocation failures.
    pub malformed_or_unsupported: u64,
}

/// Failed [`SchedulingChannel::open_update_track_list`].
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct UpdateTrackListOpenError {
    error: Error,
    registration: Option<CommandReturn>,
}

impl UpdateTrackListOpenError {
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

impl From<metadata::OpenFailure> for UpdateTrackListOpenError {
    fn from(value: metadata::OpenFailure) -> Self {
        Self {
            error: value.error,
            registration: value.registration,
        }
    }
}

impl fmt::Display for UpdateTrackListOpenError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} (UpdateTrackListResponse registration: {:?})",
            self.error, self.registration
        )
    }
}

impl std::error::Error for UpdateTrackListOpenError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.error)
    }
}

/// Unique consumer of one Scheduling owner's native UpdateTrackListResponse queue.
///
/// It borrows neither the [`SchedulingChannel`] nor the [`Session`], and is
/// independent of every [`TrackListRequest`]. Close ends consumption without
/// unregistering, cancelling a request or promising callback quiescence.
/// Drop makes at most one best-effort release attempt.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::UpdateTrackListStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::UpdateTrackListStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::UpdateTrackListStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::UpdateTrackListStream>();
/// ```
pub struct UpdateTrackListStream {
    owner: Owned<sys::AmsMelIrSchedulingUpdateTrackListMetadata>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for UpdateTrackListStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("UpdateTrackListStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

type ReportOps =
    EventOps<sys::AmsMelIrSchedulingUpdateTrackListEvent, sys::AmsMelIrUpdateTrackListResponseV1>;

static EVENT_OPS: ReportOps = EventOps {
    view: sys::ams_mel_ir_scheduling_update_track_list_event_view,
    release: sys::ams_mel_ir_scheduling_update_track_list_event_close,
};

/// Copies both fields; an unknown receipt rejects the whole report.
fn report_from_raw(
    raw: &sys::AmsMelIrUpdateTrackListResponseV1,
) -> Result<UpdateTrackListResponse, Error> {
    Ok(UpdateTrackListResponse {
        command_id: raw.command_id,
        response: track_list_response(raw.response, VIEW)?,
    })
}

impl SchedulingChannel {
    /// Registers the upstream `UpdateTrackListResponse` callback on an
    /// Attached or Enabled channel. It does not enable the channel, submit a
    /// command, register other families or observe any [`TrackListRequest`].
    /// Synchronous deliveries are supported.
    ///
    /// The independent FIFO holds at most `queue_capacity` reports and drops
    /// valid incoming reports when full. Once the provider is called, the one
    /// shot is consumed even on refusal or exception. Closing the stream does
    /// not restore it.
    ///
    /// # Errors
    /// A locally closed channel gives [`ErrorKind::ProviderFailed`]; zero
    /// capacity, native ineligibility and a repeated attempt give
    /// [`ErrorKind::InvalidArgument`]. These publish no provider Return.
    /// Other failures preserve the error and any recognized Return separately.
    pub fn open_update_track_list(
        &mut self,
        queue_capacity: usize,
    ) -> Result<UpdateTrackListStream, UpdateTrackListOpenError> {
        let raw = self.live().map_err(|error| metadata::OpenFailure {
            error,
            registration: None,
        })?;
        let owner = metadata::open_owned(
            FAMILY,
            queue_capacity,
            sys::ams_mel_ir_scheduling_update_track_list_close,
            |out, registration, d, c, r| {
                // SAFETY: unique live channel and initialized, writable outputs.
                unsafe {
                    sys::ams_mel_ir_scheduling_update_track_list_open(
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
        Ok(UpdateTrackListStream {
            owner,
            _not_send_sync: PhantomData,
        })
    }
}

impl UpdateTrackListStream {
    /// Whether the stream still owns its native consumer, even after delivery stops.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Returns the oldest queued report as a complete owned copy.
    /// A zero timeout polls; a positive timeout bounds only the native wait.
    /// Neither receiving nor timing out completes, correlates or cancels a request.
    ///
    /// # Errors
    /// An active empty queue gives [`ErrorKind::Timeout`]. After Scheduling
    /// Close the queue drains before [`ErrorKind::StreamStopped`] or
    /// [`ErrorKind::ProviderFailed`] (failed cleanup). A locally closed stream
    /// also gives `ProviderFailed`. An invalid view or unknown receipt gives
    /// [`ErrorKind::ProtocolInconsistency`]. No partial report is returned.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<UpdateTrackListResponse, Error> {
        let raw = self.live()?;
        metadata::receive_owned(
            FAMILY,
            &EVENT_OPS,
            |out, d, c, r| {
                // SAFETY: live stream and a null-initialized event slot owned by the guard.
                unsafe {
                    sys::ams_mel_ir_scheduling_update_track_list_receive(
                        raw, timeout_ms, out, d, c, r,
                    )
                }
            },
            report_from_raw,
        )
    }

    /// Copies the native counters without resetting them. They remain readable
    /// after Scheduling Close until the stream itself closes. Rust conversion
    /// errors do not change these native callback counters.
    pub fn counters(&mut self) -> Result<UpdateTrackListCounters, Error> {
        let raw = self.live()?;
        let counters = metadata::counters_with(|out, d, c, r| {
            // SAFETY: live stream and writable output storage.
            unsafe { sys::ams_mel_ir_scheduling_update_track_list_get_counters(raw, out, d, c, r) }
        })?;
        Ok(UpdateTrackListCounters {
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

    fn live(&self) -> Result<*mut sys::AmsMelIrSchedulingUpdateTrackListMetadata, Error> {
        self.is_open().then_some(self.owner.raw).ok_or_else(|| {
            Error::new(
                ErrorKind::ProviderFailed,
                "UpdateTrackListResponse stream is closed",
            )
        })
    }
}

#[cfg(test)]
#[path = "tests/update_track_list.rs"]
mod tests;
