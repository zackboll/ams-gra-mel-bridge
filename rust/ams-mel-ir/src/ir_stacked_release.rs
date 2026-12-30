//! Data-only observations of native StackedImage checkout returns.

use std::{ptr, ptr::NonNull};

use ams_mel_sys as sys;

use crate::ir_release::decode_release_result;
use crate::{
    call_with_diagnostic, error_from_status, protocol, Error, ErrorKind, ReleaseCleanup,
    ReleaseOutcome, ReleaseResult, StackedChannel,
};

/// Why the native Stacked listener returned (or could not return) a callback Buffer.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StackedReleaseReason {
    /// The copied header was accepted after successful Buffer return.
    HeaderAccepted,
    /// Header copying failed; the checkout still had to be returned.
    HeaderCopyRejected,
    /// The header queue dropped the incoming header, independently of release success.
    HeaderQueueFull,
    /// The delivery window was inactive or the callback source did not match.
    InactiveOrMismatched,
    /// No Buffer was delivered and none was released.
    NullBuffer,
    /// The slot was handed to the active executor or definitively retained;
    /// this event is an observed outcome, not a pending release.
    DeferredReturn,
    /// It was unsafe to admit a provider release call.
    UnsafeAdmission,
    /// A copied header was withheld after this or a separate deferred release failed.
    HeaderNotPublished,
}

/// Copied observation of one automatic Stacked Buffer release obligation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct StackedReleaseEvent {
    /// Attribution, independent of the provider's numeric Return.
    pub reason: StackedReleaseReason,
    /// Whether the executor called the provider.
    pub attempted: bool,
    /// Release outcome; cleanup is always [`ReleaseCleanup::NotObserved`].
    pub result: ReleaseResult,
}

/// One non-waiting read of a Stacked release subscription.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct StackedReleasePoll {
    /// The oldest published event, if any; empty is not end of stream.
    pub event: Option<StackedReleaseEvent>,
    /// Cumulative dropped incoming observations, even on empty polls.
    /// Saturates at `u64::MAX` and is not reset by polling.
    pub lost: u64,
}

/// Unique, data-only subscription to automatic Stacked Buffer releases.
///
/// Holds no channel, Session, provider or Buffer ownership. Buffered events
/// remain readable after channel and Session closure and successful shutdown.
/// Closing or dropping the observer discards observations without cancelling
/// or retrying any provider work.
///
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::StackedReleaseObserver>();
/// ```
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::StackedReleaseObserver>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::StackedReleaseObserver>();
/// ```
#[derive(Debug)]
pub struct StackedReleaseObserver {
    handle: Option<NonNull<sys::AmsMelIrStackedReleaseObserver>>,
}

impl StackedChannel {
    /// Subscribes to automatic releases on a listener-equipped attachment.
    /// Capacity is positive and independent of header capacity. There is one
    /// live observer per listener; subscribing makes no provider call.
    ///
    /// The native queue preserves publication order and drops incoming events
    /// on full or reader contention. A replacement starts empty, with no replay,
    /// but can see an in-flight release if subscribed when it is published.
    ///
    /// # Errors
    /// Reports a closed or detach-only channel, a listener-free attachment,
    /// zero capacity, an existing subscription, or native allocation/protocol
    /// failure.
    pub fn observe_automatic_releases(
        &mut self,
        capacity: usize,
    ) -> Result<StackedReleaseObserver, Error> {
        let raw = self.live()?;
        let mut output = ptr::null_mut();
        let mut status = sys::AMS_MEL_INTERNAL_ERROR;
        let diagnostic = call_with_diagnostic(|d, c, r| {
            // SAFETY: serialized access to a live channel and writable outputs;
            // the observer slot starts null and the queue does not borrow the channel.
            status = unsafe {
                sys::ams_mel_ir_stacked_release_observer_open_v1(
                    raw,
                    capacity,
                    &mut output,
                    d,
                    c,
                    r,
                )
            };
            status
        });
        let handle = match (status, NonNull::new(output)) {
            (sys::AMS_MEL_OK, Some(handle)) => handle,
            (sys::AMS_MEL_OK, None) | (_, Some(_)) => {
                return Err(protocol(
                    "inconsistent Stacked release observer open output",
                ));
            }
            (_, None) => {
                diagnostic?;
                return Err(protocol(
                    "failed Stacked release observer open returned no error",
                ));
            }
        };
        let observer = StackedReleaseObserver {
            handle: Some(handle),
        };
        diagnostic?;
        Ok(observer)
    }
}

impl StackedReleaseObserver {
    /// Whether this owns a queue, not whether the channel remains live.
    pub fn is_open(&self) -> bool {
        self.handle.is_some()
    }

    /// Reads at most one event without waiting for a release. An empty poll
    /// does not establish completion or callback quiescence.
    ///
    /// # Errors
    /// Reports a closed observer or native/protocol failure.
    pub fn poll(&mut self) -> Result<StackedReleasePoll, Error> {
        let handle = self.handle.ok_or_else(|| {
            Error::new(
                ErrorKind::StreamStopped,
                "Stacked release observer is closed",
            )
        })?;
        let mut event = sys::AmsMelIrStackedReleaseEventV1::default();
        let mut lost = 0;
        // SAFETY: unique live observer and writable outputs containing data only.
        let status = unsafe {
            sys::ams_mel_ir_stacked_release_observer_poll_v1(handle.as_ptr(), &mut event, &mut lost)
        };
        decode_poll(status, event, lost)
    }

    /// Discards this subscription. Idempotent and independent of provider work.
    ///
    /// # Errors
    /// Reports inconsistent native closure output, without retrying closure.
    pub fn close(&mut self) -> Result<(), Error> {
        if let Some(handle) = self.handle.take() {
            let mut output = handle.as_ptr();
            // SAFETY: the slot contains our unique data-only observation owner.
            let status = unsafe { sys::ams_mel_ir_stacked_release_observer_close_v1(&mut output) };
            if status != sys::AMS_MEL_OK || !output.is_null() {
                return Err(protocol(
                    "inconsistent Stacked release observer close output",
                ));
            }
        }
        Ok(())
    }
}

impl Drop for StackedReleaseObserver {
    fn drop(&mut self) {
        let _ = self.close();
    }
}

fn decode_poll(
    status: i32,
    raw: sys::AmsMelIrStackedReleaseEventV1,
    lost: u64,
) -> Result<StackedReleasePoll, Error> {
    let event = match status {
        sys::AMS_MEL_OK => Some(decode_event(raw)?),
        sys::AMS_MEL_TIMEOUT => {
            if raw.reason != 0
                || raw.attempted != 0
                || raw.result.release_kind != 0
                || raw.result.has_provider_return != 0
                || raw.result.provider_return != 0
                || raw.result.image_cleanup != 0
            {
                return Err(protocol("empty Stacked release poll modified the event"));
            }
            None
        }
        _ => return Err(error_from_status(status, None, None)),
    };
    Ok(StackedReleasePoll { event, lost })
}

fn decode_event(raw: sys::AmsMelIrStackedReleaseEventV1) -> Result<StackedReleaseEvent, Error> {
    use StackedReleaseReason::{
        DeferredReturn, HeaderAccepted, HeaderCopyRejected, HeaderNotPublished, HeaderQueueFull,
        InactiveOrMismatched, NullBuffer, UnsafeAdmission,
    };
    let reason = match raw.reason {
        sys::AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED => HeaderAccepted,
        sys::AMS_MEL_IR_STACKED_RELEASE_HEADER_COPY_REJECTED => HeaderCopyRejected,
        sys::AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL => HeaderQueueFull,
        sys::AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED => InactiveOrMismatched,
        sys::AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER => NullBuffer,
        sys::AMS_MEL_IR_STACKED_RELEASE_DEFERRED => DeferredReturn,
        sys::AMS_MEL_IR_STACKED_RELEASE_UNSAFE_ADMISSION => UnsafeAdmission,
        sys::AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED => HeaderNotPublished,
        _ => return Err(protocol("unknown Stacked release reason")),
    };
    let result = decode_release_result(raw.result)?;
    if result.image_cleanup != ReleaseCleanup::NotObserved {
        return Err(protocol("Stacked release reported Image cleanup"));
    }
    let attempted = match (reason, raw.attempted, result.outcome) {
        (NullBuffer, 0, ReleaseOutcome::NoOperation)
        | (UnsafeAdmission | DeferredReturn, 0, ReleaseOutcome::Uncertain) => false,
        (HeaderAccepted, 1, ReleaseOutcome::Released)
        | (
            HeaderCopyRejected | HeaderQueueFull | InactiveOrMismatched | DeferredReturn
            | HeaderNotPublished,
            1,
            ReleaseOutcome::Released
            | ReleaseOutcome::ProviderRefused(_)
            | ReleaseOutcome::ProviderException,
        ) => true,
        _ => {
            return Err(protocol(
                "inconsistent Stacked release reason, attempt or outcome",
            ))
        }
    };
    Ok(StackedReleaseEvent {
        reason,
        attempted,
        result,
    })
}

#[cfg(test)]
mod tests;
