//! Data-only observations from the existing native Image release queue.

use std::{ptr, ptr::NonNull};

use ams_mel_sys as sys;

use crate::ir_release::decode_release_result;
use crate::{
    error_from_status, protocol, Error, ErrorKind, ImageStream, ReleaseCleanup, ReleaseOutcome,
    ReleaseResult,
};

/// Why the bridge automatically returned (or could not return) a callback Buffer.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ImageReleaseReason {
    /// Owned frame-copy receive returned the native checkout.
    OwnedCopy,
    /// Private snapshot cleanup returned the native checkout.
    SnapshotCleanup,
    /// Callback delivery was rejected.
    CallbackRejected,
    /// Delivery was null or had invalid or unsupported frame data.
    MalformedFrame,
    /// The receive queue or checkout bound rejected an incoming checkout.
    QueueOverflow,
    /// The callback arrived outside the eligible admission window.
    AdmissionStopped,
    /// Closure drained a queued checkout.
    QueueDrain,
    /// An implicit lease finalizer returned the checkout.
    LeaseFinalized,
}

/// Copied observation of a single automatic release obligation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ImageReleaseEvent {
    /// Origin of the release obligation, independent of publication timing.
    pub reason: ImageReleaseReason,
    /// Whether the executor attempted the provider call.
    pub attempted: bool,
    /// Release outcome; Image cleanup is always [`ReleaseCleanup::NotObserved`].
    pub result: ReleaseResult,
}

/// One non-waiting read of a release subscription.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ImageReleasePoll {
    /// The oldest published event, if any. An empty poll is not end of stream.
    pub event: Option<ImageReleaseEvent>,
    /// Cumulative dropped incoming observations, even when `event` is `None`.
    /// Saturates at `u64::MAX` and is not reset by polling.
    pub lost: u64,
}

/// Unique, data-only subscription to automatic ordinary Image Buffer releases.
///
/// Holds no Image, Session, provider, Buffer, lease, or host storage. Buffered
/// values can be polled after Image and Session closure and successful runtime
/// shutdown. Closing or dropping this observer discards its queue without
/// cancelling or retrying release work.
///
/// ```compile_fail
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::ImageReleaseObserver>();
/// ```
/// ```compile_fail
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::ImageReleaseObserver>();
/// ```
/// ```compile_fail
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::ImageReleaseObserver>();
/// ```
#[derive(Debug)]
pub struct ImageReleaseObserver {
    handle: Option<NonNull<sys::AmsMelIrImageReleaseObserver>>,
}

impl ImageStream {
    /// Subscribes to automatic releases on this ordinary Image, including
    /// control-only Image. Capacity must be positive; only one observer may
    /// be live per Image. No callback registration or provider call is made.
    ///
    /// Publication is FIFO and drops incoming observations if the observation
    /// queue is full or a reader holds its lock. A replacement starts empty;
    /// it can see an in-flight release if it is subscribed at publication.
    /// Explicit checkout Close is excluded.
    ///
    /// # Errors
    /// Reports zero capacity, an existing subscription, a closed Image, or
    /// native allocation/protocol failure.
    pub fn observe_automatic_releases(
        &mut self,
        capacity: usize,
    ) -> Result<ImageReleaseObserver, Error> {
        if self.raw.is_null() {
            return Err(Error::new(
                ErrorKind::ProviderFailed,
                "image stream is closed",
            ));
        }
        let mut output = ptr::null_mut();
        // SAFETY: exclusive access to a live Image and a writable null slot.
        // The native owner contains only the queue and does not borrow Image.
        let status = unsafe {
            sys::ams_mel_ir_image_release_observer_open_v1(self.raw, capacity, &mut output)
        };
        let handle = match (status, NonNull::new(output)) {
            (sys::AMS_MEL_OK, Some(handle)) => handle,
            (sys::AMS_MEL_OK, None) | (_, Some(_)) => {
                return Err(protocol("inconsistent Image release observer open output"));
            }
            (_, None) => return Err(error_from_status(status, None, None)),
        };
        Ok(ImageReleaseObserver {
            handle: Some(handle),
        })
    }
}

impl ImageReleaseObserver {
    /// Whether this owns an observation queue, not whether Image remains live.
    pub fn is_open(&self) -> bool {
        self.handle.is_some()
    }

    /// Reads one copied event without waiting for a record. Empty does not
    /// establish completion, callback quiescence, or provider unload.
    ///
    /// # Errors
    /// Reports a closed observer or native/protocol failure.
    pub fn poll(&mut self) -> Result<ImageReleasePoll, Error> {
        let handle = self.handle.ok_or_else(|| {
            Error::new(ErrorKind::StreamStopped, "Image release observer is closed")
        })?;
        let mut event = sys::AmsMelIrImageReleaseEventV1::default();
        let mut lost = 0;
        // SAFETY: the unique observer remains live and both output slots are
        // writable for the call. The event and loss counter contain only data.
        let status = unsafe {
            sys::ams_mel_ir_image_release_observer_poll_v1(handle.as_ptr(), &mut event, &mut lost)
        };
        decode_poll(status, event, lost)
    }

    /// Discards this queue, allowing a new subscription on a still-live Image.
    /// Idempotent; does not affect any release obligation.
    ///
    /// # Errors
    /// Reports inconsistent native closure output.
    pub fn close(&mut self) -> Result<(), Error> {
        if let Some(handle) = self.handle.take() {
            let mut output = handle.as_ptr();
            // SAFETY: the slot holds our unique validated native data queue.
            let status = unsafe { sys::ams_mel_ir_image_release_observer_close_v1(&mut output) };
            if status != sys::AMS_MEL_OK || !output.is_null() {
                return Err(protocol("inconsistent Image release observer close output"));
            }
        }
        Ok(())
    }
}

impl Drop for ImageReleaseObserver {
    fn drop(&mut self) {
        if let Some(handle) = self.handle.take() {
            // SAFETY: unique queue owner. No provider call or retry in disposal.
            unsafe { sys::ams_mel_ir_image_release_observer_close_v1(&mut handle.as_ptr()) };
        }
    }
}

fn decode_poll(
    status: i32,
    raw: sys::AmsMelIrImageReleaseEventV1,
    lost: u64,
) -> Result<ImageReleasePoll, Error> {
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
                return Err(protocol("empty Image release poll modified the event"));
            }
            None
        }
        _ => return Err(error_from_status(status, None, None)),
    };
    Ok(ImageReleasePoll { event, lost })
}

fn decode_event(raw: sys::AmsMelIrImageReleaseEventV1) -> Result<ImageReleaseEvent, Error> {
    let reason = match raw.reason {
        sys::AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY => ImageReleaseReason::OwnedCopy,
        sys::AMS_MEL_IR_IMAGE_RELEASE_SNAPSHOT_CLEANUP => ImageReleaseReason::SnapshotCleanup,
        sys::AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED => ImageReleaseReason::CallbackRejected,
        sys::AMS_MEL_IR_IMAGE_RELEASE_MALFORMED => ImageReleaseReason::MalformedFrame,
        sys::AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW => ImageReleaseReason::QueueOverflow,
        sys::AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED => ImageReleaseReason::AdmissionStopped,
        sys::AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN => ImageReleaseReason::QueueDrain,
        sys::AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED => ImageReleaseReason::LeaseFinalized,
        _ => return Err(protocol("unknown Image release reason")),
    };
    let result = decode_release_result(raw.result)?;
    let attempted = match (raw.attempted, result.outcome) {
        (0, ReleaseOutcome::NoOperation) if reason == ImageReleaseReason::MalformedFrame => false,
        (0, ReleaseOutcome::Uncertain) => false,
        (
            1,
            ReleaseOutcome::Released
            | ReleaseOutcome::ProviderRefused(_)
            | ReleaseOutcome::ProviderException
            | ReleaseOutcome::Uncertain,
        ) => true,
        _ => return Err(protocol("inconsistent Image release attempt")),
    };
    if result.image_cleanup != ReleaseCleanup::NotObserved {
        return Err(protocol("automatic release reported Image cleanup"));
    }
    Ok(ImageReleaseEvent {
        reason,
        attempted,
        result,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn decodes_all_reasons_and_attempt_outcomes() {
        for (reason, expected) in [
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY,
                ImageReleaseReason::OwnedCopy,
            ),
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_SNAPSHOT_CLEANUP,
                ImageReleaseReason::SnapshotCleanup,
            ),
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED,
                ImageReleaseReason::CallbackRejected,
            ),
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_MALFORMED,
                ImageReleaseReason::MalformedFrame,
            ),
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW,
                ImageReleaseReason::QueueOverflow,
            ),
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED,
                ImageReleaseReason::AdmissionStopped,
            ),
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN,
                ImageReleaseReason::QueueDrain,
            ),
            (
                sys::AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED,
                ImageReleaseReason::LeaseFinalized,
            ),
        ] {
            for (release_kind, has_provider_return, provider_return, outcome) in [
                (
                    sys::AMS_MEL_IR_RELEASE_SUCCEEDED,
                    1,
                    0,
                    ReleaseOutcome::Released,
                ),
                (
                    sys::AMS_MEL_IR_RELEASE_REFUSED,
                    1,
                    u32::MAX,
                    ReleaseOutcome::ProviderRefused(u32::MAX),
                ),
                (
                    sys::AMS_MEL_IR_RELEASE_EXCEPTION,
                    0,
                    0,
                    ReleaseOutcome::ProviderException,
                ),
                (
                    sys::AMS_MEL_IR_RELEASE_UNCERTAIN,
                    0,
                    0,
                    ReleaseOutcome::Uncertain,
                ),
                (
                    sys::AMS_MEL_IR_RELEASE_NO_OPERATION,
                    0,
                    0,
                    ReleaseOutcome::NoOperation,
                ),
            ] {
                for attempted in 0..=2 {
                    let raw = sys::AmsMelIrImageReleaseEventV1 {
                        reason,
                        attempted,
                        result: sys::AmsMelIrReleaseResultV1 {
                            release_kind,
                            has_provider_return,
                            provider_return,
                            image_cleanup: 0,
                        },
                    };
                    let valid = match outcome {
                        ReleaseOutcome::NoOperation => {
                            expected == ImageReleaseReason::MalformedFrame && attempted == 0
                        }
                        ReleaseOutcome::Uncertain => attempted <= 1,
                        _ => attempted == 1,
                    };
                    if valid {
                        assert_eq!(
                            decode_event(raw).unwrap(),
                            ImageReleaseEvent {
                                reason: expected,
                                attempted: attempted == 1,
                                result: ReleaseResult {
                                    outcome,
                                    image_cleanup: ReleaseCleanup::NotObserved
                                }
                            }
                        );
                    } else {
                        assert!(decode_event(raw).is_err());
                    }
                }
            }
        }
    }

    #[test]
    fn rejects_invalid_fields_and_checks_empty_poll() {
        let mut raw = sys::AmsMelIrImageReleaseEventV1::default();
        assert_eq!(
            decode_poll(sys::AMS_MEL_TIMEOUT, raw, u64::MAX).unwrap(),
            ImageReleasePoll {
                event: None,
                lost: u64::MAX
            }
        );
        assert!(decode_poll(sys::AMS_MEL_OK, raw, 0).is_err());
        raw.reason = u32::MAX;
        assert!(decode_event(raw).is_err());
        raw.reason = sys::AMS_MEL_IR_IMAGE_RELEASE_MALFORMED;
        assert!(decode_poll(sys::AMS_MEL_TIMEOUT, raw, 0).is_err());
        assert_eq!(
            decode_poll(sys::AMS_MEL_INTERNAL_ERROR, raw, 0)
                .unwrap_err()
                .kind(),
            &ErrorKind::InternalError
        );
        raw.result.release_kind = sys::AMS_MEL_IR_RELEASE_UNCERTAIN;
        for cleanup in 1..=4 {
            raw.result.image_cleanup = cleanup;
            assert!(decode_event(raw).is_err());
        }
        raw.result.image_cleanup = 0;
        raw.result.has_provider_return = 1;
        assert!(decode_event(raw).is_err());
        raw.result.has_provider_return = 0;
        raw.result.release_kind = u32::MAX;
        assert!(decode_event(raw).is_err());
    }
}
