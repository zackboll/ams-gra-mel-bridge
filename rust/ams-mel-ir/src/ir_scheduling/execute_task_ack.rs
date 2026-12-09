//! Owned reception of the upstream `SchedulingChannel::registerMetadataCallback`
//! overload for `ExecuteTaskAck`.
//!
//! The existing native facade registers the callback once, copies each payload
//! into its bounded FIFO and retains provider code while callbacks can run.
//! Rust adds no callback, worker, queue or executor; it copies complete values
//! out of native events.
use super::metadata::{self, EventOps, Owned};
use super::*;

const FAMILY: &str = "Scheduling ExecuteTaskAck";

/// Owned upstream `ExecuteTaskAck` payload.
///
/// Both identifiers are full-width unsigned 32-bit values, copied from
/// `getCommandID()` and `getReqId()` without masking or validation. Zero,
/// `u32::MAX`, high-bit, duplicate and unequal values are all valid. Rust does
/// not relate either identifier to the other or to any submitted command.
///
/// Receiving a value establishes only that the provider delivered an
/// `ExecuteTaskAck` payload. It does not establish that a task completed or
/// succeeded, or any physical sensor behavior.
///
/// ```
/// use ams_mel_ir::ExecuteTaskAck;
/// let ack = ExecuteTaskAck { command_id: u32::MAX, request_id: 0 };
/// assert_ne!(ack.command_id, ack.request_id); // No relation is implied.
/// ```
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ExecuteTaskAck {
    /// Upstream `getCommandID()`, unchanged.
    pub command_id: u32,
    /// Upstream `getReqId()`, unchanged; not a command ID.
    pub request_id: u32,
}

/// Snapshot of the three saturating native counters; reading does not reset them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ExecuteTaskAckCounters {
    /// Native callback invocations, including null payloads, queue-full drops
    /// and delivery after consumption stopped. It is not a count of
    /// successful Rust [`ExecuteTaskAckStream::receive`] calls.
    pub events_received: u64,
    /// Valid payloads dropped because the queue was full. Queued entries are
    /// never evicted (DROP-INCOMING).
    pub events_dropped_queue_full: u64,
    /// Null payloads and payloads whose native copy could not be allocated.
    pub malformed_or_unsupported: u64,
}

/// Failed [`SchedulingChannel::open_execute_task_ack`].
///
/// The native or safe-layer [`Error`] and the provider registration
/// [`CommandReturn`] are independent: either can be present without the other.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExecuteTaskAckOpenError {
    error: Error,
    registration: Option<CommandReturn>,
}

impl ExecuteTaskAckOpenError {
    fn local(error: Error) -> Self {
        Self {
            error,
            registration: None,
        }
    }

    /// Native or safe-layer error category and diagnostic.
    pub fn error(&self) -> &Error {
        &self.error
    }

    /// Provider registration Return, when native code published a recognized
    /// value. Local failures, ineligible owners, provider exceptions and
    /// unknown Returns produce `None`. Diagnostic text is never parsed.
    pub fn registration(&self) -> Option<CommandReturn> {
        self.registration
    }
}

impl From<metadata::OpenFailure> for ExecuteTaskAckOpenError {
    fn from(value: metadata::OpenFailure) -> Self {
        Self {
            error: value.error,
            registration: value.registration,
        }
    }
}

impl fmt::Display for ExecuteTaskAckOpenError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{} (ExecuteTaskAck registration: {:?})",
            self.error, self.registration
        )
    }
}

impl std::error::Error for ExecuteTaskAckOpenError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.error)
    }
}

/// Unique consumer of the native ExecuteTaskAck queue of one Scheduling owner.
///
/// It borrows neither the [`SchedulingChannel`] nor the [`Session`]. Closing
/// it ends public consumption only. Upstream has no unregister operation, so
/// Close neither unregisters the provider callback, disables or detaches the
/// channel, nor waits for callback quiescence. Native code retains provider
/// code while callbacks can still run. Prefer explicit Close; Drop makes at
/// most one non-panicking, best-effort release attempt.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::ExecuteTaskAckStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::ExecuteTaskAckStream>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::ExecuteTaskAckStream>();
/// ```
pub struct ExecuteTaskAckStream {
    owner: Owned<sys::AmsMelIrSchedulingAckMetadata>,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl fmt::Debug for ExecuteTaskAckStream {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ExecuteTaskAckStream")
            .field("is_open", &self.is_open())
            .finish_non_exhaustive()
    }
}

static EVENT_OPS: EventOps<sys::AmsMelIrSchedulingAckEvent, sys::AmsMelIrExecuteTaskAckV1> =
    EventOps {
        view: sys::ams_mel_ir_scheduling_execute_task_ack_event_view,
        release: sys::ams_mel_ir_scheduling_execute_task_ack_event_close,
    };

fn execute_task_ack_from_raw(raw: &sys::AmsMelIrExecuteTaskAckV1) -> Result<ExecuteTaskAck, Error> {
    Ok(ExecuteTaskAck {
        command_id: raw.command_id,
        request_id: raw.request_id,
    })
}

impl SchedulingChannel {
    /// Registers the upstream `ExecuteTaskAck` callback once and returns an
    /// independent consumer of its bounded native queue.
    ///
    /// Eligible owners are Attached or Enabled. This does not Enable the
    /// channel, submit a command or register any other metadata family. A
    /// provider may deliver acknowledgements synchronously during
    /// registration; they are queued and later received in order.
    ///
    /// Registration is one-shot per Scheduling owner. A zero capacity, a
    /// locally closed owner or a native allocation failure before provider
    /// entry does not consume it. Every attempt that reaches the provider
    /// does, including refusal, an unknown Return and an exception. A later
    /// attempt, including one after the stream is closed, is refused. This
    /// method never retries.
    ///
    /// The native queue holds `queue_capacity` payloads and drops incoming
    /// payloads while full. Already queued payloads are never evicted.
    ///
    /// # Errors
    /// [`ExecuteTaskAckOpenError::error`] preserves the native or safe-layer
    /// error and diagnostic. [`ExecuteTaskAckOpenError::registration`]
    /// separately reports a recognized provider Return, such as
    /// [`CommandReturn::NotSupported`]. A locally closed owner reports
    /// [`ErrorKind::ProviderFailed`]. Native ineligible or already-attempted
    /// owners report [`ErrorKind::InvalidArgument`]. Neither has a Return. A
    /// contradictory successful output is [`ErrorKind::ProtocolInconsistency`].
    /// An owner unexpectedly published with any failure receives exactly one
    /// best-effort release, and the primary error is kept.
    ///
    /// ```no_run
    /// use ams_mel_ir::{ErrorKind, ExecuteTaskAck, SchedulingChannel};
    ///
    /// fn first_ack(
    ///     channel: &mut SchedulingChannel,
    /// ) -> Result<Option<ExecuteTaskAck>, Box<dyn std::error::Error>> {
    ///     let mut acks = channel.open_execute_task_ack(16)?;
    ///     let first = match acks.receive(1_000) {
    ///         Ok(ack) => Some(ack),
    ///         Err(error) if error.kind() == &ErrorKind::Timeout => None,
    ///         Err(error) => return Err(error.into()),
    ///     };
    ///     let counters = acks.counters()?;
    ///     println!("callbacks observed: {}", counters.events_received);
    ///     acks.close()?;
    ///     Ok(first)
    /// }
    /// ```
    pub fn open_execute_task_ack(
        &mut self,
        queue_capacity: usize,
    ) -> Result<ExecuteTaskAckStream, ExecuteTaskAckOpenError> {
        let raw = self.live().map_err(ExecuteTaskAckOpenError::local)?;
        ExecuteTaskAckStream::open_with(
            queue_capacity,
            sys::ams_mel_ir_scheduling_execute_task_ack_close,
            |out, registration, d, c, r| {
                // SAFETY: the unique borrow keeps the live owner; every
                // output slot is initialized and writable for this call.
                unsafe {
                    sys::ams_mel_ir_scheduling_execute_task_ack_open(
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

impl ExecuteTaskAckStream {
    fn open_with(
        queue_capacity: usize,
        release: metadata::Release<sys::AmsMelIrSchedulingAckMetadata>,
        open: impl FnOnce(
            *mut *mut sys::AmsMelIrSchedulingAckMetadata,
            *mut u32,
            *mut c_char,
            usize,
            *mut usize,
        ) -> i32,
    ) -> Result<Self, ExecuteTaskAckOpenError> {
        let owner = metadata::open_owned(FAMILY, queue_capacity, release, open)?;
        Ok(Self {
            owner,
            _not_send_sync: PhantomData,
        })
    }

    /// Whether this stream still owns its native consumer. This is not the
    /// Scheduling channel state or evidence of callback activity.
    pub fn is_open(&self) -> bool {
        self.owner.is_open()
    }

    /// Removes and returns the oldest queued acknowledgement.
    ///
    /// A zero timeout polls. A positive timeout bounds only this wait; it does
    /// not unregister the callback, cancel provider work or close the stream.
    /// The returned value is fully owned and remains valid after the stream,
    /// channel, Session and provider are gone. Receiving does not complete,
    /// cancel or otherwise affect any request.
    ///
    /// # Errors
    /// An active empty queue reports [`ErrorKind::Timeout`]. After Scheduling
    /// Close, queued payloads drain first and then [`ErrorKind::StreamStopped`]
    /// is reported, or [`ErrorKind::ProviderFailed`] after failed native
    /// cleanup. A closed stream reports `ProviderFailed`. Native errors keep
    /// their categories and diagnostics. A malformed native output is an
    /// error, never a partial value; any event it published is still
    /// released exactly once.
    pub fn receive(&mut self, timeout_ms: u32) -> Result<ExecuteTaskAck, Error> {
        let raw = self.live()?;
        self.receive_with(&EVENT_OPS, |out, d, c, r| {
            // SAFETY: the unique borrow keeps the live owner; the event slot
            // starts null and is owned by the receive guard.
            unsafe {
                sys::ams_mel_ir_scheduling_execute_task_ack_receive(raw, timeout_ms, out, d, c, r)
            }
        })
    }

    fn receive_with(
        &mut self,
        ops: &EventOps<sys::AmsMelIrSchedulingAckEvent, sys::AmsMelIrExecuteTaskAckV1>,
        receive: impl FnOnce(
            *mut *mut sys::AmsMelIrSchedulingAckEvent,
            *mut c_char,
            usize,
            *mut usize,
        ) -> i32,
    ) -> Result<ExecuteTaskAck, Error> {
        metadata::receive_owned(FAMILY, ops, receive, execute_task_ack_from_raw)
    }

    /// Copies all three native counters unchanged. Counters remain readable
    /// after the Scheduling channel closes.
    ///
    /// # Errors
    /// A closed stream reports [`ErrorKind::ProviderFailed`]. Native and
    /// diagnostic failures keep their categories; no partial snapshot is
    /// returned.
    pub fn counters(&mut self) -> Result<ExecuteTaskAckCounters, Error> {
        let raw = self.live()?;
        self.counters_with(|out, d, c, r| {
            // SAFETY: live unique owner and an exact writable counter record.
            unsafe { sys::ams_mel_ir_scheduling_execute_task_ack_get_counters(raw, out, d, c, r) }
        })
    }

    fn counters_with(
        &mut self,
        get: impl FnOnce(*mut sys::AmsMelIrC2MetadataCountersV1, *mut c_char, usize, *mut usize) -> i32,
    ) -> Result<ExecuteTaskAckCounters, Error> {
        let raw = metadata::counters_with(get)?;
        Ok(ExecuteTaskAckCounters {
            events_received: raw.events_received,
            events_dropped_queue_full: raw.events_dropped_queue_full,
            malformed_or_unsupported: raw.malformed_or_unsupported,
        })
    }

    /// Ends public consumption and discards payloads still queued.
    ///
    /// This does not unregister the provider callback, disable or detach the
    /// Scheduling channel, or promise callback quiescence. Closing does not
    /// make registration available again. Repeated Close succeeds.
    ///
    /// # Errors
    /// Native and diagnostic failures keep their categories. The release is
    /// attempted once: after any failure the stream is locally closed, and
    /// neither Close nor Drop retries it.
    pub fn close(&mut self) -> Result<(), Error> {
        self.owner.release(FAMILY)
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrSchedulingAckMetadata, Error> {
        if self.is_open() {
            Ok(self.owner.raw)
        } else {
            Err(Error::new(
                ErrorKind::ProviderFailed,
                "Scheduling ExecuteTaskAck stream is closed",
            ))
        }
    }
}

#[cfg(test)]
#[path = "tests/execute_task_ack.rs"]
mod tests;
