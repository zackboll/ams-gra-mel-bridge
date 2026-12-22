//! Owned detach snapshots and the independent deferred result observer.
use super::*;
use std::marker::PhantomData;

/// What the native Close did with the public channel owner, not the provider graph.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CloseDisposition {
    /// There was no owner at entry.
    Absent,
    /// Close was rejected before changing admission.
    Rejected,
    /// The native slot remained occupied after admission closed. This alone
    /// does not authorize a retry when cleanup is uncertain.
    Retained,
    /// The public owner was consumed; physical cleanup may still be pending.
    Consumed,
    /// No observation is available to report the disposition.
    Unknown,
}

/// Progress or outcome of the provider detach call for this Close attempt.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DetachAttempt {
    /// No provider detach was attempted.
    NotAttempted,
    /// Admitted work or pre-detach cleanup is still outstanding.
    Pending,
    /// Cleanup has reached the provider detach call boundary.
    InProgress,
    /// Exact provider `Return`, including unknown values. Zero is Success;
    /// every nonzero value is a refusal, not an exception.
    Returned(u32),
    /// The provider detach call threw instead of returning a value.
    ProviderException,
    /// The provider detach outcome cannot be reliably determined.
    Uncertain,
    /// There is no observation to read.
    Unavailable,
}

/// Aggregate bridge cleanup for this Close attempt, independent of detach.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DetachCleanup {
    /// No cleanup was observed.
    NotObserved,
    /// Cleanup is incomplete, even if a provider result is already available.
    Pending,
    /// This bridge cleanup path succeeded.
    Succeeded,
    /// This bridge cleanup path failed, possibly despite successful detach.
    Failed,
    /// The native graph was retained. This need not include a public owner.
    Retained,
    /// Bridge cleanup could not be established.
    Uncertain,
}

/// A copied snapshot of one Close attempt. Neither a successful provider
/// Return nor successful cleanup certifies provider destruction, provider
/// callback quiescence, library unload, or Session shutdown.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DetachResult {
    /// Disposition of the public owner in the Close attempt.
    pub disposition: CloseDisposition,
    /// Provider call progress or exact outcome.
    pub attempt: DetachAttempt,
    /// Aggregate bridge cleanup.
    pub cleanup: DetachCleanup,
    /// A Disable failure was observed, possibly sticky from an earlier cycle.
    /// False does not say whether Disable ran or succeeded.
    pub disable_failed: bool,
}

impl DetachResult {
    pub(super) fn decode(raw: sys::AmsMelIrDetachResultV1) -> Result<Self, Error> {
        // These discriminants are from the frozen C v1 contract (not upstream
        // Return values). The sys mirror holds the fields as integers.
        let disposition = match raw.owner_disposition {
            0 => CloseDisposition::Absent,
            1 => CloseDisposition::Rejected,
            2 => CloseDisposition::Retained,
            3 => CloseDisposition::Consumed,
            4 => CloseDisposition::Unknown,
            _ => return Err(protocol("unknown detach owner disposition")),
        };
        let attempt = match raw.detach_state {
            0 => DetachAttempt::NotAttempted,
            1 => DetachAttempt::Pending,
            2 => DetachAttempt::InProgress,
            3 => DetachAttempt::Returned(raw.provider_return),
            4 => DetachAttempt::ProviderException,
            5 => DetachAttempt::Uncertain,
            6 => DetachAttempt::Unavailable,
            _ => return Err(protocol("unknown detach attempt")),
        };
        let cleanup = match raw.cleanup_state {
            0 => DetachCleanup::NotObserved,
            1 => DetachCleanup::Pending,
            2 => DetachCleanup::Succeeded,
            3 => DetachCleanup::Failed,
            4 => DetachCleanup::Retained,
            5 => DetachCleanup::Uncertain,
            _ => return Err(protocol("unknown detach cleanup state")),
        };
        let disable_failed = match raw.disable_failed {
            0 => false,
            1 => true,
            _ => return Err(protocol("invalid detach Disable failure flag")),
        };
        // provider_return is inactive outside Returned. Validate the active
        // fields, allowing other families to report cleanup without detach,
        // or later cleanup uncertainty after a known Return or exception.
        let consistent = match (disposition, attempt, cleanup) {
            (
                CloseDisposition::Absent | CloseDisposition::Rejected,
                DetachAttempt::NotAttempted,
                DetachCleanup::NotObserved,
            )
            | (CloseDisposition::Unknown, DetachAttempt::Unavailable, DetachCleanup::NotObserved) => {
                !disable_failed
            }
            (
                CloseDisposition::Consumed,
                DetachAttempt::Pending
                | DetachAttempt::InProgress
                | DetachAttempt::Returned(_)
                | DetachAttempt::ProviderException,
                DetachCleanup::Pending,
            )
            | (
                CloseDisposition::Consumed | CloseDisposition::Retained,
                DetachAttempt::Uncertain
                | DetachAttempt::Returned(_)
                | DetachAttempt::ProviderException,
                DetachCleanup::Uncertain,
            ) => true,
            (
                CloseDisposition::Consumed,
                DetachAttempt::NotAttempted | DetachAttempt::Returned(0),
                DetachCleanup::Succeeded,
            ) => !disable_failed,
            (
                CloseDisposition::Consumed,
                DetachAttempt::NotAttempted | DetachAttempt::Returned(0),
                DetachCleanup::Failed,
            ) => true,
            (
                CloseDisposition::Consumed | CloseDisposition::Retained,
                DetachAttempt::NotAttempted | DetachAttempt::ProviderException,
                DetachCleanup::Retained,
            ) => true,
            (
                CloseDisposition::Consumed | CloseDisposition::Retained,
                DetachAttempt::Returned(code),
                DetachCleanup::Retained,
            ) => code != 0,
            _ => false,
        };
        if !consistent {
            return Err(protocol("inconsistent native detach snapshot"));
        }
        Ok(Self {
            disposition,
            attempt,
            cleanup,
            disable_failed,
        })
    }
}

/// Unique observer of deferred Close. It owns only result data and
/// synchronization, not a provider, Session, channel, or Buffer. An empty or
/// closed observer reports [`DetachAttempt::Unavailable`]. Closing or dropping
/// it cannot cancel or retry work. A live observation can remain pending
/// indefinitely; terminal snapshots can be read after Session shutdown.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::DetachObservation>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::DetachObservation>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::DetachObservation>();
/// ```
#[derive(Debug)]
pub struct DetachObservation {
    pub(super) raw: *mut sys::AmsMelIrDetachObservation,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl DetachObservation {
    pub(super) fn empty() -> Self {
        Self {
            raw: ptr::null_mut(),
            _not_send_sync: PhantomData,
        }
    }

    /// Whether this observer has a native result cell, not whether it is terminal.
    pub fn is_open(&self) -> bool {
        !self.raw.is_null()
    }

    /// Reads the latest snapshot without waiting for provider work.
    ///
    /// # Errors
    /// Returns an error if the native read or snapshot validation fails.
    pub fn poll(&self) -> Result<DetachResult, Error> {
        self.wait(0)
    }

    /// Reads a snapshot, waiting up to `timeout_ms` for terminal cleanup.
    /// Expiry returns the latest snapshot, which may still be pending. Do not
    /// wait from a provider reentry that must return for cleanup to progress.
    ///
    /// # Errors
    /// Returns an error if the native read or snapshot validation fails, not
    /// merely because cleanup is still pending.
    pub fn wait(&self, timeout_ms: u32) -> Result<DetachResult, Error> {
        let mut raw = sys::AmsMelIrDetachResultV1::default();
        // SAFETY: this observer uniquely owns the ticket (or is empty), and
        // this borrow prevents concurrent Close. The result slot is writable.
        let status =
            unsafe { sys::ams_mel_ir_detach_observation_read_v1(self.raw, timeout_ms, &mut raw) };
        if status != sys::AMS_MEL_OK {
            return Err(error_from_status(status, None, None));
        }
        let result = DetachResult::decode(raw)?;
        let expected = if self.is_open() {
            CloseDisposition::Consumed
        } else {
            CloseDisposition::Unknown
        };
        if result.disposition != expected {
            return Err(protocol("detach snapshot disagrees with observation slot"));
        }
        Ok(result)
    }

    /// Releases only the observation. Repeated Close is a no-op.
    ///
    /// # Errors
    /// Reports a native or protocol failure releasing the observation.
    pub fn close(&mut self) -> Result<(), Error> {
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        if raw.is_null() {
            return Ok(());
        }
        // SAFETY: the writable slot contains the unique observation owner.
        let status = unsafe { sys::ams_mel_ir_detach_observation_close_v1(&mut raw) };
        if status != sys::AMS_MEL_OK {
            return Err(error_from_status(status, None, None));
        }
        if !raw.is_null() {
            return Err(protocol("detach observation Close did not clear the slot"));
        }
        Ok(())
    }
}

impl Drop for DetachObservation {
    fn drop(&mut self) {
        let _ = self.close();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detach_snapshot_decodes_only_consistent_active_fields() {
        let decode =
            |[owner_disposition, detach_state, provider_return, cleanup_state, disable_failed]: [u32; 5]| {
                DetachResult::decode(sys::AmsMelIrDetachResultV1 {
                    owner_disposition,
                    detach_state,
                    provider_return,
                    cleanup_state,
                    disable_failed,
                })
            };
        for fields in [
            [5, 0, 0, 0, 0],
            [3, 7, 0, 0, 0],
            [3, 3, 0, 6, 0],
            [3, 3, 0, 2, 2],
            [4, 0, 0, 0, 0],
            [1, 0, 0, 0, 1],
            [1, 3, 0, 2, 0],
            [3, 2, 0, 2, 0],
            [2, 1, 0, 1, 0],
            [3, 4, 0, 2, 0],
            [3, 3, 1, 2, 0],
            [2, 3, 0, 4, 0],
            [3, 5, 0, 1, 0],
            [3, 3, 0, 2, 1],
        ] {
            assert_eq!(
                decode(fields).unwrap_err().kind(),
                &ErrorKind::ProtocolInconsistency,
                "{fields:?}"
            );
        }
        for (fields, attempt) in [
            ([3, 4, u32::MAX, 4, 0], DetachAttempt::ProviderException),
            ([3, 3, u32::MAX, 1, 0], DetachAttempt::Returned(u32::MAX)),
            ([3, 3, 0, 5, 1], DetachAttempt::Returned(0)),
            ([3, 4, 0, 5, 0], DetachAttempt::ProviderException),
        ] {
            assert_eq!(decode(fields).unwrap().attempt, attempt);
        }
    }
}
