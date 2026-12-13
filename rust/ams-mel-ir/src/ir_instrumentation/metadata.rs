//! InstrumentationReport callback observer over the native FIFO.
use super::*;
use crate::metadata_owner::{Owned, Release};
use std::fmt;

type Stream = sys::AmsMelIrInstrumentationMetadata;
type Event = sys::AmsMelIrInstrumentationMetadataEvent;
type View = sys::AmsMelIrInstrumentationMetadataEventV1;
type Counters = sys::AmsMelIrC2MetadataCountersV1;

/// A non-resetting snapshot of the native saturating callback counters.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct InstrumentationMetadataCounters {
    /// Callback arrivals, including malformed, dropped and inactive arrivals.
    /// This is not the number of reports returned to Rust.
    pub events_received: u64,
    /// Valid incoming reports dropped at capacity, without evicting earlier reports.
    pub events_dropped_queue_full: u64,
    /// Null reports or reports with unknown priority, neither of which is queued.
    pub malformed_or_unsupported: u64,
}

/// Unique observer of native InstrumentationReport metadata, not a channel owner.
///
/// The native bounded FIFO orders successful enqueues, not timestamps or
/// concurrent callback entry. The observer does not retain the provider graph.
/// Closing the channel stops admission but leaves queued reports drainable.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::InstrumentationMetadataStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::InstrumentationMetadataStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::InstrumentationMetadataStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::InstrumentationMetadataStream>();
/// ```
pub struct InstrumentationMetadataStream {
    owner: Owned<Stream>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for InstrumentationMetadataStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("InstrumentationMetadataStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

impl InstrumentationChannel {
    /// Explicitly registers InstrumentationReport reception while Attached or Enabled.
    /// Synchronous delivery during registration is supported. This does not Enable,
    /// submit a command, or register another metadata family. Registration is never retried.
    ///
    /// # Errors
    /// A closed channel or zero capacity fails locally. Native admission is one-shot:
    /// once reserved, even allocation failure before provider dispatch can consume
    /// the attempt. The ABI has no separate provider Return output: provider refusal
    /// is [`ErrorKind::ProviderFailed`], and provider exceptions remain
    /// [`ErrorKind::ProviderException`].
    pub fn open_metadata(
        &mut self,
        queue_capacity: usize,
    ) -> Result<InstrumentationMetadataStream, Error> {
        let channel = self.live()?;
        open_with(
            queue_capacity,
            sys::ams_mel_ir_instrumentation_metadata_close,
            |capacity, out, d, c, r| {
                // SAFETY: live unique channel; writable owner and diagnostic outputs.
                unsafe {
                    sys::ams_mel_ir_instrumentation_metadata_open(channel, capacity, out, d, c, r)
                }
            },
        )
    }
}

impl InstrumentationMetadataStream {
    /// Reports whether this Rust observer holds a native owner, even after the queue stops.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Returns an owned report after releasing its native event. Zero milliseconds polls.
    ///
    /// # Errors
    /// An empty active queue returns [`ErrorKind::Timeout`]. After draining,
    /// a stopped queue returns [`ErrorKind::StreamStopped`], or
    /// [`ErrorKind::ProviderFailed`] if teardown or callback copying failed.
    /// A closed observer fails locally. Inconsistent native outputs are rejected.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<InstrumentationReport, Error> {
        let raw = self.live()?;
        receive_with(
            sys::ams_mel_ir_instrumentation_metadata_event_close,
            |out, d, c, r| {
                // SAFETY: live unique stream; output is guarded before native entry.
                unsafe {
                    sys::ams_mel_ir_instrumentation_metadata_receive(raw, timeout_ms, out, d, c, r)
                }
            },
            sys::ams_mel_ir_instrumentation_metadata_event_view,
        )
    }

    /// Reads counters without resetting them or consuming any reports.
    /// Callback allocation/copy failure fails the stream; it is not an ordinary drop.
    ///
    /// # Errors
    /// Fails for a closed observer or if the native counter query fails.
    pub fn counters(&self) -> Result<InstrumentationMetadataCounters, Error> {
        let raw = self.live()?;
        counters_with(|out, d, c, r| {
            // SAFETY: live stream and writable outputs.
            unsafe { sys::ams_mel_ir_instrumentation_metadata_get_counters(raw, out, d, c, r) }
        })
    }

    /// Deactivates consumption and relinquishes the native owner once. There is
    /// no upstream unregister, request cancellation, or channel close. This does
    /// not guarantee callback quiescence or immediate FIFO destruction.
    ///
    /// # Errors
    /// Native close errors and inconsistent success are reported. The observer
    /// remains disarmed even on error. Closing it again is a local no-op.
    pub fn close(&mut self) -> Result<(), Error> {
        self.owner.release("Instrumentation metadata")
    }

    fn live(&self) -> Result<*mut Stream, Error> {
        if self.is_open() {
            Ok(self.owner.raw)
        } else {
            Err(Error::new(
                ErrorKind::ProviderFailed,
                "Instrumentation metadata stream is closed",
            ))
        }
    }
}

fn open_with(
    capacity: usize,
    close: Release<Stream>,
    open: impl FnOnce(usize, *mut *mut Stream, *mut c_char, usize, *mut usize) -> i32,
) -> Result<InstrumentationMetadataStream, Error> {
    if capacity == 0 {
        return Err(Error::new(
            ErrorKind::InvalidArgument,
            "Instrumentation metadata capacity must be positive",
        ));
    }
    let mut owner = Owned::empty(close);
    call_with_diagnostic(|d, c, r| open(capacity, &mut owner.raw, d, c, r))?;
    if !owner.is_open() {
        return Err(protocol(
            "Instrumentation metadata Open succeeded without an owner",
        ));
    }
    Ok(InstrumentationMetadataStream {
        owner,
        _not_send_sync: PhantomData,
    })
}

type EventView =
    unsafe extern "C" fn(*const Event, *mut *const View, *mut c_char, usize, *mut usize) -> i32;

fn receive_with(
    close: Release<Event>,
    receive: impl FnOnce(*mut *mut Event, *mut c_char, usize, *mut usize) -> i32,
    event_view: EventView,
) -> Result<InstrumentationReport, Error> {
    let mut event = Owned::empty(close);
    call_with_diagnostic(|d, c, r| receive(&mut event.raw, d, c, r))?;
    if !event.is_open() {
        return Err(protocol(
            "Instrumentation metadata Receive succeeded without an event",
        ));
    }
    let mut view = ptr::null();
    call_with_diagnostic(|d, c, r| {
        // SAFETY: the event guard owns the event; output slots are writable.
        unsafe { event_view(event.raw, &mut view, d, c, r) }
    })?;
    validate_view_address(view as usize)?;
    // SAFETY: structural checks alone cannot establish memory provenance. The
    // native event owns initialized immutable backing for this fixed integer
    // record, and stays live through this copy and conversion.
    let view = unsafe { &*view };
    if view.kind != sys::AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT {
        return Err(protocol("unknown Instrumentation metadata event kind"));
    }
    let report = InstrumentationReport::from_native(view.report)?;
    event.release("Instrumentation metadata event")?;
    Ok(report)
}

fn validate_view_address(address: usize) -> Result<(), Error> {
    let size = mem::size_of::<View>();
    if address == 0
        || !address.is_multiple_of(mem::align_of::<View>())
        || size > isize::MAX as usize
        || address.checked_add(size).is_none()
    {
        return Err(protocol(
            "invalid Instrumentation metadata event view extent or alignment",
        ));
    }
    Ok(())
}

fn counters_with(
    get: impl FnOnce(*mut Counters, *mut c_char, usize, *mut usize) -> i32,
) -> Result<InstrumentationMetadataCounters, Error> {
    let mut counters = Counters::default();
    call_with_diagnostic(|d, c, r| get(&mut counters, d, c, r))?;
    Ok(InstrumentationMetadataCounters {
        events_received: counters.events_received,
        events_dropped_queue_full: counters.events_dropped_queue_full,
        malformed_or_unsupported: counters.malformed_or_unsupported,
    })
}

#[cfg(test)]
mod tests;
