//! Owned reception of the optional upstream `ScanPerformanceReport` callback.
use super::metadata::{counters_with, open_owned, receive_owned, EventOps, OpenFailure, Owned};
use super::*;
use crate::ir_scan_conversion::scan_parameters_from_raw;

const FAMILY: &str = "Scheduling ScanPerformanceReport";

/// Independent, owned snapshots of the provider's commanded and achieved scans.
///
/// All published fields are copied, even when inactive. Binary64 fields keep
/// their bits, including signed zero and NaN payloads. This value is not an FFI
/// record and does not calculate performance or establish physical behavior.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ScanPerformanceReport {
    /// Parameters the provider reported as commanded, from `getCommanded()`.
    pub commanded: ScanParameters,
    /// Parameters the provider reported as achieved, from `getAchieved()`.
    pub achieved: ScanParameters,
}

/// Snapshot of the three saturating native counters; reading does not reset them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ScanPerformanceCounters {
    /// Native callback invocations, including dropped, malformed and late deliveries.
    pub events_received: u64,
    /// Valid incoming reports dropped while full; queued reports are not evicted.
    pub events_dropped_queue_full: u64,
    /// Null payloads, invalid nested scans or native snapshot allocation failures.
    pub malformed_or_unsupported: u64,
}

/// Failed [`SchedulingChannel::open_scan_performance`].
/// A provider's `NotSupported` for this optional callback remains distinct
/// from other refusals or failures.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ScanPerformanceOpenError {
    error: Error,
    registration: Option<CommandReturn>,
}

impl ScanPerformanceOpenError {
    /// Native or safe-layer error category and diagnostic.
    pub fn error(&self) -> &Error {
        &self.error
    }

    /// Actual provider Return, if the native facade published a recognized one.
    /// Local failures, exceptions and unknown Returns give `None`.
    pub fn registration(&self) -> Option<CommandReturn> {
        self.registration
    }
}

impl From<OpenFailure> for ScanPerformanceOpenError {
    fn from(value: OpenFailure) -> Self {
        Self {
            error: value.error,
            registration: value.registration,
        }
    }
}

impl fmt::Display for ScanPerformanceOpenError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} ({FAMILY} registration: {:?})",
            self.error, self.registration
        )
    }
}

impl std::error::Error for ScanPerformanceOpenError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.error)
    }
}

/// Unique consumer of one Scheduling owner's native ScanPerformanceReport queue.
///
/// This stream borrows neither the [`SchedulingChannel`] nor the [`Session`].
/// Closing it does not unregister the callback, affect other streams or promise
/// callback quiescence. Drop makes at most one best-effort release attempt.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::ScanPerformanceStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::ScanPerformanceStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::ScanPerformanceStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::ScanPerformanceStream>();
/// ```
pub struct ScanPerformanceStream {
    owner: Owned<sys::AmsMelIrSchedulingScanPerformanceMetadata>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for ScanPerformanceStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ScanPerformanceStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

static EVENT_OPS: EventOps<
    sys::AmsMelIrSchedulingScanPerformanceEvent,
    sys::AmsMelIrScanPerformanceReportV1,
> = EventOps {
    view: sys::ams_mel_ir_scheduling_scan_performance_event_view,
    release: sys::ams_mel_ir_scheduling_scan_performance_event_close,
};

fn report_from_raw(
    raw: &sys::AmsMelIrScanPerformanceReportV1,
) -> Result<ScanPerformanceReport, Error> {
    Ok(ScanPerformanceReport {
        commanded: scan_parameters_from_raw(&raw.commanded)?,
        achieved: scan_parameters_from_raw(&raw.achieved)?,
    })
}

impl SchedulingChannel {
    /// Registers the optional ScanPerformanceReport callback while Attached or
    /// Enabled. This does not enable the channel or register any other family.
    /// The provider may deliver synchronously during registration.
    ///
    /// The independent FIFO holds at most `queue_capacity` reports and drops
    /// valid incoming reports when full. Once the provider is called, this
    /// family's one shot is consumed, even on refusal or exception.
    ///
    /// # Errors
    /// Zero capacity and a repeated attempt give [`ErrorKind::InvalidArgument`].
    /// A locally closed channel gives [`ErrorKind::ProviderFailed`]. These publish
    /// no provider Return. Other failures preserve any recognized provider Return
    /// separately, including `NotSupported` for this optional callback.
    pub fn open_scan_performance(
        &mut self,
        queue_capacity: usize,
    ) -> Result<ScanPerformanceStream, ScanPerformanceOpenError> {
        let raw = self.live().map_err(|error| OpenFailure {
            error,
            registration: None,
        })?;
        let owner = open_owned(
            FAMILY,
            queue_capacity,
            sys::ams_mel_ir_scheduling_scan_performance_close,
            |out, registration, d, c, r| {
                // SAFETY: unique live channel and initialized, writable outputs.
                unsafe {
                    sys::ams_mel_ir_scheduling_scan_performance_open(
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
        Ok(ScanPerformanceStream {
            owner,
            _not_send_sync: PhantomData,
        })
    }
}

impl ScanPerformanceStream {
    /// Whether the stream still owns its native consumer, even after delivery stops.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Copies the oldest queued report and releases the native event before returning.
    /// The returned value may outlive the stream, channel, Session and provider.
    /// A zero timeout polls; a positive timeout bounds only the native wait.
    ///
    /// # Errors
    /// An active empty queue gives [`ErrorKind::Timeout`]. After Scheduling
    /// Close the queue drains before [`ErrorKind::StreamStopped`] or
    /// [`ErrorKind::ProviderFailed`] (failed cleanup). An inconsistent native
    /// event view gives [`ErrorKind::ProtocolInconsistency`], with no partial report.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<ScanPerformanceReport, Error> {
        let raw = self.live()?;
        receive_owned(
            FAMILY,
            &EVENT_OPS,
            |out, d, c, r| {
                // SAFETY: live consumer and a writable, initially null event slot.
                unsafe {
                    sys::ams_mel_ir_scheduling_scan_performance_receive(
                        raw, timeout_ms, out, d, c, r,
                    )
                }
            },
            report_from_raw,
        )
    }

    /// Reads the native counters without resetting them.
    pub fn counters(&mut self) -> Result<ScanPerformanceCounters, Error> {
        let raw = self.live()?;
        let counters = counters_with(|out, d, c, r| {
            // SAFETY: live consumer and writable counter and diagnostic outputs.
            unsafe { sys::ams_mel_ir_scheduling_scan_performance_get_counters(raw, out, d, c, r) }
        })?;
        Ok(ScanPerformanceCounters {
            events_received: counters.events_received,
            events_dropped_queue_full: counters.events_dropped_queue_full,
            malformed_or_unsupported: counters.malformed_or_unsupported,
        })
    }

    /// Discards unread reports and ends consumption, without unregistering.
    /// Repeated calls on the released owner are harmless.
    pub fn close(&mut self) -> Result<(), Error> {
        self.owner.release(FAMILY)
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrSchedulingScanPerformanceMetadata, Error> {
        self.is_open().then_some(self.owner.raw).ok_or_else(|| {
            Error::new(
                ErrorKind::ProviderFailed,
                "ScanPerformanceReport stream is closed",
            )
        })
    }
}

#[cfg(test)]
#[path = "tests/scan_performance.rs"]
mod tests;
