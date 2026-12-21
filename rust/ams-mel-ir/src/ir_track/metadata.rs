//! Consumer of the existing shared Track metadata FIFO.
use super::*;
use crate::ir_navigation::NorthEastDown;
use crate::metadata_owner::{Owned, Release};
use std::fmt;

mod candidate;
mod report;
pub use candidate::{
    CandidateObject, CandidateObjectHeader, CandidateObjectMessage, CandidateObjectPreProc,
    CandidateObjectPreProcMessage, Directional, HotRegion, HotRegionType, SensorInertialState,
    Uncertainty,
};
pub use report::{IrstTrackMode, IrstTrackReport, IrstTrackState};

type Stream = sys::AmsMelIrTrackMetadata;
type Event = sys::AmsMelIrTrackMetadataEvent;
type View = sys::AmsMelIrTrackMetadataEventV3;
type EventView =
    unsafe extern "C" fn(*const Event, *mut *const View, *mut c_char, usize, *mut usize) -> i32;

/// Owned inbound `RequestSystemTrackData` metadata, not an outbound request.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RequestSystemTrackData {
    /// Provider's signed nanosecond count, with no inferred epoch.
    pub system_time_ns: i64,
    /// Command identifier supplied by the provider.
    pub command_id: u32,
    /// Request identifier supplied by the provider.
    pub request_id: u32,
    /// Track identifier supplied by the provider.
    pub track_id: u32,
}

/// Known Track metadata kind used by [`TrackMetadataEvent::Unsupported`].
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum UnsupportedTrackMetadataKind {
    /// Legacy marker for `IRSTTrackReport`. Current receivers return
    /// [`TrackMetadataEvent::IrstTrackReport`] instead.
    IrstTrackReport,
    /// Legacy marker for `CandidateObjectMessage`. Current receivers return
    /// [`TrackMetadataEvent::CandidateObjectMessage`] instead.
    CandidateObjectMessage,
    /// Legacy marker for `CandidateObjectPreProcMessage`. Current receivers
    /// return [`TrackMetadataEvent::CandidateObjectPreProcMessage`] instead.
    CandidateObjectPreProcMessage,
}

/// One owned result from the shared Track FIFO, in successful enqueue order.
/// Floating-point fields use IEEE equality, so this type is `PartialEq` but
/// not `Eq`. Candidate collections own their storage, so this type is `Clone`
/// but no longer `Copy`.
#[derive(Clone, Debug, PartialEq)]
#[non_exhaustive]
pub enum TrackMetadataEvent {
    /// The complete, independently owned IRST report snapshot.
    IrstTrackReport(IrstTrackReport),
    /// The complete four-field request snapshot; no request correlation is inferred.
    RequestSystemTrackData(RequestSystemTrackData),
    /// The independently owned candidate message, with all hot regions and
    /// the meaningful candidate prefix.
    CandidateObjectMessage(CandidateObjectMessage),
    /// The independently owned PreProc message, with all hot regions and
    /// the complete PreProc vector.
    CandidateObjectPreProcMessage(CandidateObjectPreProcMessage),
    /// Legacy kind-only projection; current receivers return typed events.
    Unsupported(UnsupportedTrackMetadataKind),
}

/// Non-resetting counters across all families in the native Track FIFO.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TrackMetadataCounters {
    /// Native callback arrivals, including malformed, dropped and inactive arrivals.
    pub events_received: u64,
    /// Valid incoming events dropped at capacity without evicting older events.
    pub events_dropped_queue_full: u64,
    /// Callbacks rejected by native payload validation, not Rust conversion errors.
    pub malformed_or_unsupported: u64,
}

/// Unique consumer of the native Track metadata queue, not a channel owner.
///
/// Does not retain the channel or provider graph. Closing the Track channel
/// stops admission but leaves queued events drainable. Closing the public
/// Session alone does not stop a still-open Track channel. Drop attempts the
/// same native release as [`Self::close`], without reporting errors.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::TrackMetadataStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::TrackMetadataStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::TrackMetadataStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::TrackMetadataStream>();
/// ```
pub struct TrackMetadataStream {
    owner: Owned<Stream>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for TrackMetadataStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("TrackMetadataStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

impl TrackChannel {
    /// Opens the shared, bounded drop-incoming FIFO while Attached or Enabled.
    ///
    /// This is not a selective subscription. In order, native Open registers
    /// Track reports, candidate objects if advertised, system-track-data
    /// requests, and candidate PreProc messages. The last two may individually
    /// return `NotSupported` without failing Open; Rust cannot observe those
    /// registration results separately. Successful Open does not guarantee
    /// request or PreProc delivery. Synchronous callbacks may already have queued events
    /// on return. Inherited communications metadata is a separate receiver.
    ///
    /// # Errors
    /// Zero capacity fails locally with [`ErrorKind::InvalidArgument`]. A
    /// closed owner, native lifecycle rejection, mandatory registration refusal,
    /// other registration failures or provider exceptions return an error.
    /// Native admission is one-shot even after registration failure or receiver
    /// Close; no retries or unregister calls are made.
    pub fn open_metadata(&mut self, queue_capacity: usize) -> Result<TrackMetadataStream, Error> {
        let track = self.live()?;
        if queue_capacity == 0 {
            return Err(Error::new(
                ErrorKind::InvalidArgument,
                "Track metadata capacity must be positive",
            ));
        }
        open_with(sys::ams_mel_ir_track_metadata_close, |out, d, c, r| {
            // SAFETY: live unique channel; writable diagnostic and guarded owner outputs.
            unsafe { sys::ams_mel_ir_track_metadata_open(track, queue_capacity, out, d, c, r) }
        })
    }
}

impl TrackMetadataStream {
    /// Whether this receiver holds a native handle, even if its queue has stopped.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Dequeues one event and releases the native event before returning.
    /// Zero milliseconds polls; a positive value waits up to that many milliseconds
    /// on an empty active queue. Timeout does not cancel anything. All four
    /// known kinds return owned typed values.
    ///
    /// # Errors
    /// Empty active queues return [`ErrorKind::Timeout`]. Queued events drain
    /// before native stopped or failed status is reported. Unknown tags and
    /// inconsistent event outputs are protocol errors; an event already dequeued
    /// is released, not retried. A closed receiver fails locally.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<TrackMetadataEvent, Error> {
        let raw = self.live()?;
        receive_with(
            sys::ams_mel_ir_track_metadata_event_close,
            |out, d, c, r| {
                // SAFETY: live receiver; output is guarded before native entry.
                unsafe { sys::ams_mel_ir_track_metadata_receive(raw, timeout_ms, out, d, c, r) }
            },
            sys::ams_mel_ir_track_metadata_event_view_v3,
        )
    }

    /// Reads the shared native counters without resetting or consuming anything.
    ///
    /// # Errors
    /// Fails if the receiver is closed or the native query fails.
    pub fn counters(&self) -> Result<TrackMetadataCounters, Error> {
        let raw = self.live()?;
        let mut counts = sys::AmsMelIrC2MetadataCountersV1::default();
        call_with_diagnostic(|d, c, r| {
            // SAFETY: live receiver and writable counter/diagnostic outputs.
            unsafe { sys::ams_mel_ir_track_metadata_get_counters(raw, &mut counts, d, c, r) }
        })?;
        Ok(TrackMetadataCounters {
            events_received: counts.events_received,
            events_dropped_queue_full: counts.events_dropped_queue_full,
            malformed_or_unsupported: counts.malformed_or_unsupported,
        })
    }

    /// Ends consumption without unregistering callbacks, closing the Track
    /// channel, cancelling requests, or promising callback quiescence.
    ///
    /// # Errors
    /// Reports native release failures and inconsistent output. The receiver
    /// stays disarmed even on failure; subsequent Close calls are local no-ops.
    pub fn close(&mut self) -> Result<(), Error> {
        self.owner.release("Track metadata")
    }

    fn live(&self) -> Result<*mut Stream, Error> {
        if self.is_open() {
            Ok(self.owner.raw)
        } else {
            Err(Error::new(
                ErrorKind::ProviderFailed,
                "Track metadata stream is closed",
            ))
        }
    }
}

fn open_with(
    close: Release<Stream>,
    open: impl FnOnce(*mut *mut Stream, *mut c_char, usize, *mut usize) -> i32,
) -> Result<TrackMetadataStream, Error> {
    let mut owner = Owned::empty(close);
    call_with_diagnostic(|d, c, r| open(&mut owner.raw, d, c, r))?;
    if !owner.is_open() {
        return Err(protocol("Track metadata Open succeeded without an owner"));
    }
    Ok(TrackMetadataStream {
        owner,
        _not_send_sync: PhantomData,
    })
}

fn receive_with(
    close: Release<Event>,
    receive: impl FnOnce(*mut *mut Event, *mut c_char, usize, *mut usize) -> i32,
    event_view: EventView,
) -> Result<TrackMetadataEvent, Error> {
    let mut event = Owned::empty(close);
    call_with_diagnostic(|d, c, r| receive(&mut event.raw, d, c, r))?;
    if !event.is_open() {
        return Err(protocol(
            "Track metadata Receive succeeded without an event",
        ));
    }
    let mut view = ptr::null();
    call_with_diagnostic(|d, c, r| {
        // SAFETY: the event guard owns a live event and output slots are writable.
        unsafe { event_view(event.raw, &mut view, d, c, r) }
    })?;
    // SAFETY: on success the facade supplies event-owned, initialized v3
    // backing which remains live through conversion. checked_span rejects null
    // or misaligned views before we read them.
    let view = unsafe { checked_span(view, 1, "Track metadata event view") }?;
    // SAFETY: the event guard keeps all selected, initialized span backing live
    // until conversion finishes. No references escape the conversion.
    let snapshot = unsafe { convert_event(&view[0]) }?;
    event.release("Track metadata event")?;
    Ok(snapshot)
}

// SAFETY: any structurally valid non-empty active span must point to initialized
// elements within a single allocation that stays live through this call.
unsafe fn convert_event(view: &View) -> Result<TrackMetadataEvent, Error> {
    match view.base.base.kind {
        sys::AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA => {
            let request = view.base.base.request_system_track_data;
            Ok(TrackMetadataEvent::RequestSystemTrackData(
                RequestSystemTrackData {
                    system_time_ns: request.system_time_ns,
                    command_id: request.command_id,
                    request_id: request.request_id,
                    track_id: request.track_id,
                },
            ))
        }
        sys::AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT => {
            Ok(TrackMetadataEvent::IrstTrackReport(report::convert_report(
                &view.base.base.track_report,
            )?))
        }
        sys::AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE => {
            // SAFETY: only this tag selects these spans; backing is guaranteed
            // by the caller until both owned copies are complete.
            let message =
                unsafe { candidate::convert_candidate(&view.base.candidate_object_message) }?;
            Ok(TrackMetadataEvent::CandidateObjectMessage(message))
        }
        sys::AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE => {
            // SAFETY: only this tag selects these spans; the caller keeps
            // both live until conversion finishes.
            let message =
                unsafe { candidate::convert_preproc(&view.candidate_object_preproc_message) }?;
            Ok(TrackMetadataEvent::CandidateObjectPreProcMessage(message))
        }
        other => Err(protocol(&format!(
            "unknown Track metadata event kind {other}"
        ))),
    }
}

#[cfg(test)]
mod tests;
