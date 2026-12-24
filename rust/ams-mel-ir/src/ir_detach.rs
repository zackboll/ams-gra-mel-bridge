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
            // C2 can fail before provider detach, either during immediate Close
            // (retained) or after deferred cleanup has taken the cell (consumed).
            | (
                CloseDisposition::Consumed | CloseDisposition::Retained,
                DetachAttempt::NotAttempted
                | DetachAttempt::Uncertain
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
            ) => code != 0 || disposition == CloseDisposition::Consumed,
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

    fn decode_observation(raw: sys::AmsMelIrDetachResultV1, is_open: bool) -> Result<Self, Error> {
        let result = Self::decode(raw)?;
        let expected = if is_open {
            CloseDisposition::Consumed
        } else {
            CloseDisposition::Unknown
        };
        if result.disposition != expected {
            return Err(protocol("detach snapshot disagrees with observation slot"));
        }
        Ok(result)
    }
}

#[derive(Clone, Copy)]
pub(super) enum TypedCloseFamily {
    Track,
    C2,
    Health,
    Instrumentation,
    Scheduling,
    Image,
    Stacked,
}

/// Moves the original owner out before dispatch. Only an unchanged slot and
/// a documented rejection or retryable outcome can re-arm it.
pub(super) fn close_recorded_owner<T>(
    raw: &mut *mut T,
    family: TypedCloseFamily,
    close: impl FnOnce(
        &mut *mut T,
        &mut sys::AmsMelIrDetachResultV1,
        &mut *mut sys::AmsMelIrDetachObservation,
    ) -> i32,
) -> Result<(DetachResult, DetachObservation), Error> {
    let original = mem::replace(raw, ptr::null_mut());
    let mut output = original;
    let mut snapshot = sys::AmsMelIrDetachResultV1::default();
    let mut ticket = ptr::null_mut();
    let status = close(&mut output, &mut snapshot, &mut ticket);
    if status != sys::AMS_MEL_OK {
        if output != original
            || !ticket.is_null()
            || snapshot.owner_disposition != 0
            || snapshot.detach_state != 0
            || snapshot.provider_return != 0
            || snapshot.cleanup_state != 0
            || snapshot.disable_failed != 0
        {
            return Err(protocol("failed typed Close changed an output"));
        }
        if status == sys::AMS_MEL_INTERNAL_ERROR && !matches!(family, TypedCloseFamily::Image) {
            // Other exports only propagate pre-admission INTERNAL_ERROR.
            // Image also propagates errors after admission can have changed,
            // without delivering the local snapshot that might distinguish them.
            *raw = original;
        }
        return Err(error_from_status(status, None, None));
    }

    let result = DetachResult::decode(snapshot)?;
    if typed_close_retry(family, result, original, output, !ticket.is_null())? {
        *raw = original;
    }
    // Never arm independent Drop on a ticket from an inconsistent delivery.
    let mut observation = DetachObservation::empty();
    observation.raw = ticket;
    Ok((result, observation))
}

// A live observation is not authority to restore a public owner. Check the
// initial snapshot against both output slots separately from observation reads.
fn typed_close_retry<T>(
    family: TypedCloseFamily,
    result: DetachResult,
    original: *mut T,
    output: *mut T,
    ticket: bool,
) -> Result<bool, Error> {
    use CloseDisposition::{Absent, Consumed, Rejected, Retained};
    use DetachAttempt::{NotAttempted, ProviderException, Returned};
    use TypedCloseFamily::{Health, Image, Instrumentation, Scheduling, Stacked, Track, C2};

    let unchanged = !original.is_null() && output == original && !ticket;
    let consumed = !original.is_null() && output.is_null();
    Ok(match (result.disposition, result.attempt, result.cleanup) {
        (Absent, NotAttempted, DetachCleanup::NotObserved)
            if original.is_null() && output.is_null() && !ticket =>
        {
            false
        }
        (Rejected, NotAttempted, DetachCleanup::NotObserved)
        | (Retained, Returned(_) | ProviderException, DetachCleanup::Retained)
            if unchanged =>
        {
            true
        }
        (Retained, attempt, DetachCleanup::Uncertain)
            if unchanged && (attempt != NotAttempted || matches!(family, C2 | Stacked)) =>
        {
            false
        }
        (Retained, NotAttempted, DetachCleanup::Retained)
            if unchanged && matches!(family, Image) =>
        {
            // No detach refusal/exception to establish a safe retry boundary.
            false
        }
        (Consumed, DetachAttempt::Pending, DetachCleanup::Pending)
            if consumed
                && ticket
                && (!result.disable_failed
                    || matches!(family, Health | Image | Instrumentation | Scheduling)) =>
        {
            false
        }
        (Consumed, DetachAttempt::Uncertain, DetachCleanup::Uncertain)
            if consumed
                && match family {
                    // Claim bookkeeping may have failed *before* Close hands
                    // off the cell. The initial result is already terminal.
                    Track | Instrumentation | Scheduling => ticket,
                    C2 | Stacked => false,
                    Health | Image => !ticket,
                } =>
        {
            false
        }
        (Consumed, Returned(0), DetachCleanup::Succeeded | DetachCleanup::Failed)
            if consumed
                && !ticket
                && (matches!(family, Image)
                    || (result.cleanup == DetachCleanup::Failed) == result.disable_failed) =>
        {
            false
        }
        // An Image child can progress or retire after the native handoff but
        // before Close reads its initial snapshot. Only pending cleanup gets
        // a ticket, even with a provider Return already known.
        (
            Consumed,
            DetachAttempt::InProgress | Returned(_) | ProviderException,
            DetachCleanup::Pending,
        ) if matches!(family, Image) && consumed && ticket => false,
        (
            Consumed,
            NotAttempted,
            DetachCleanup::Succeeded | DetachCleanup::Failed | DetachCleanup::Retained,
        )
        | (
            Consumed,
            Returned(_) | ProviderException,
            DetachCleanup::Retained | DetachCleanup::Uncertain,
        ) if matches!(family, Image) && consumed && !ticket => false,
        _ => {
            return Err(protocol(
                "typed Close snapshot disagrees with owner or observation slot",
            ))
        }
    })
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
        DetachResult::decode_observation(raw, self.is_open())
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
    fn image_and_stacked_initial_snapshots_are_family_specific() {
        use TypedCloseFamily::{Image, Stacked};
        let original = ptr::dangling_mut::<u8>();
        let foreign = ptr::dangling_mut::<u16>().cast::<u8>();
        // Raw fields: disposition, attempt, Return, cleanup, Disable failure.
        // The owner slot has been cleared precisely for the Consumed rows.
        for (fields, ticket, image, stacked) in [
            ([3, 0, 0, 2, 0], false, Some(false), None),
            ([3, 0, 0, 3, 0], false, Some(false), None),
            ([3, 0, 0, 3, 1], false, Some(false), None),
            ([3, 0, 0, 4, 0], false, Some(false), None),
            ([3, 3, 0, 4, 0], false, Some(false), None),
            ([3, 3, 0, 3, 0], false, Some(false), None),
            ([3, 3, 0, 3, 1], false, Some(false), Some(false)),
            ([3, 3, u32::MAX, 4, 0], false, Some(false), None),
            ([3, 4, 0, 4, 0], false, Some(false), None),
            ([3, 5, 0, 5, 0], false, Some(false), None),
            ([3, 3, 0, 5, 1], false, Some(false), None),
            ([3, 4, 0, 5, 0], false, Some(false), None),
            ([3, 0, 0, 5, 0], false, None, None),
            ([3, 1, 0, 1, 0], true, Some(false), Some(false)),
            ([3, 1, 0, 1, 1], true, Some(false), None),
            ([3, 2, 0, 1, 0], true, Some(false), None),
            ([3, 3, u32::MAX, 1, 0], true, Some(false), None),
            ([3, 4, 0, 1, 0], true, Some(false), None),
            ([2, 0, 0, 4, 0], false, Some(false), None),
            ([2, 0, 0, 5, 1], false, None, Some(false)),
            ([2, 3, u32::MAX, 4, 1], false, Some(true), Some(true)),
            ([2, 4, 0, 4, 0], false, Some(true), Some(true)),
            ([2, 3, 0, 5, 0], false, Some(false), Some(false)),
        ] {
            let [owner_disposition, detach_state, provider_return, cleanup_state, disable_failed] =
                fields;
            let raw = sys::AmsMelIrDetachResultV1 {
                owner_disposition,
                detach_state,
                provider_return,
                cleanup_state,
                disable_failed,
            };
            let result = DetachResult::decode(raw).unwrap();
            let output = if owner_disposition == 3 {
                assert_eq!(DetachResult::decode_observation(raw, true).unwrap(), result);
                assert!(DetachResult::decode_observation(raw, false).is_err());
                ptr::null_mut()
            } else {
                assert!(DetachResult::decode_observation(raw, true).is_err());
                original
            };
            for (family, expected) in [(Image, image), (Stacked, stacked)] {
                assert_eq!(
                    typed_close_retry(family, result, original, output, ticket).ok(),
                    expected,
                    "{fields:?}"
                );
                for (input, output, live) in [
                    (original, output, !ticket),
                    (original, foreign, ticket),
                    (ptr::null_mut(), output, ticket),
                ] {
                    assert!(typed_close_retry(family, result, input, output, live).is_err());
                }
                if !ticket {
                    let mut owner = original;
                    let delivery = close_recorded_owner(&mut owner, family, |slot, snapshot, _| {
                        *slot = output;
                        *snapshot = raw;
                        sys::AMS_MEL_OK
                    });
                    assert_eq!(
                        delivery.ok().map(|(result, _)| result),
                        expected.map(|_| result)
                    );
                    assert_eq!(
                        owner,
                        if expected == Some(true) {
                            original
                        } else {
                            ptr::null_mut()
                        }
                    );
                }
            }
        }
    }

    #[test]
    fn image_internal_error_without_outputs_disarms_but_stacked_can_restore() {
        let original = ptr::dangling_mut::<u8>();
        for (family, restore) in [
            (TypedCloseFamily::Image, false),
            (TypedCloseFamily::Stacked, true),
        ] {
            for changed in [false, true] {
                let mut owner = original;
                let error = close_recorded_owner(&mut owner, family, |slot, _, ticket| {
                    assert_eq!(*slot, original);
                    if changed {
                        *ticket = ptr::dangling_mut(); // Must not reach native Drop.
                    }
                    sys::AMS_MEL_INTERNAL_ERROR
                })
                .unwrap_err();
                assert_eq!(
                    error.kind(),
                    if changed {
                        &ErrorKind::ProtocolInconsistency
                    } else {
                        &ErrorKind::InternalError
                    }
                );
                assert_eq!(
                    owner,
                    if restore && !changed {
                        original
                    } else {
                        ptr::null_mut()
                    }
                );
            }
        }
    }

    #[test]
    fn typed_close_instrumentation_scheduling_validate_initial_ticket() {
        let original = ptr::dangling_mut::<u8>();
        let unexpected = ptr::dangling_mut::<u16>().cast::<u8>();
        for family in [
            TypedCloseFamily::Instrumentation,
            TypedCloseFamily::Scheduling,
        ] {
            for disable_failed in [0, 1] {
                for (detach_state, cleanup_state, attempt, cleanup) in [
                    (1, 1, DetachAttempt::Pending, DetachCleanup::Pending),
                    (5, 5, DetachAttempt::Uncertain, DetachCleanup::Uncertain),
                ] {
                    let raw = sys::AmsMelIrDetachResultV1 {
                        owner_disposition: 3,
                        detach_state,
                        cleanup_state,
                        disable_failed,
                        ..Default::default()
                    };
                    let result = DetachResult::decode_observation(raw, true).unwrap();
                    assert_eq!(result.attempt, attempt);
                    assert_eq!(result.cleanup, cleanup);
                    assert_eq!(result.disable_failed, disable_failed == 1);
                    assert!(
                        !typed_close_retry(family, result, original, ptr::null_mut(), true)
                            .unwrap()
                    );
                    // Neither an unexpected slot nor the original slot can be
                    // re-armed by a consumed result. A ticket is required.
                    for (input, output, ticket) in [
                        (original, ptr::null_mut(), false),
                        (original, original, true),
                        (original, unexpected, true),
                        (ptr::null_mut(), ptr::null_mut(), true),
                    ] {
                        assert_eq!(
                            typed_close_retry(family, result, input, output, ticket)
                                .unwrap_err()
                                .kind(),
                            &ErrorKind::ProtocolInconsistency
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn typed_close_instrumentation_scheduling_disarm_inconsistent_outputs() {
        let original = ptr::dangling_mut::<u8>();
        let unexpected = ptr::dangling_mut::<u16>().cast::<u8>();
        for family in [
            TypedCloseFamily::Instrumentation,
            TypedCloseFamily::Scheduling,
        ] {
            for (status, output, fields, expected_error) in [
                (sys::AMS_MEL_OK, unexpected, [1, 0, 0, 0, 0], true),
                (sys::AMS_MEL_OK, unexpected, [2, 3, 2, 4, 0], true),
                (sys::AMS_MEL_OK, original, [2, 3, 0, 4, 0], true),
                (sys::AMS_MEL_OK, original, [2, 7, 0, 4, 0], true),
                (sys::AMS_MEL_OK, original, [2, 4, 0, 4, 2], true),
                (sys::AMS_MEL_OK, original, [2, 5, 0, 5, 0], false),
                (sys::AMS_MEL_OK, original, [2, 3, 0, 5, 1], false),
                (sys::AMS_MEL_OK, original, [2, 4, 0, 5, 1], false),
                (sys::AMS_MEL_INTERNAL_ERROR, original, [2, 5, 0, 5, 0], true),
                (sys::AMS_MEL_INTERNAL_ERROR, unexpected, [0; 5], true),
            ] {
                let mut raw = original;
                let first = close_recorded_owner(&mut raw, family, |slot, snapshot, ticket| {
                    assert_eq!(*slot, original);
                    assert!(ticket.is_null());
                    *slot = output;
                    let [owner_disposition, detach_state, provider_return, cleanup_state, disable_failed] =
                        fields;
                    *snapshot = sys::AmsMelIrDetachResultV1 {
                        owner_disposition,
                        detach_state,
                        provider_return,
                        cleanup_state,
                        disable_failed,
                    };
                    status
                });
                if expected_error {
                    assert_eq!(first.unwrap_err().kind(), &ErrorKind::ProtocolInconsistency);
                } else {
                    let (result, ticket) = first.unwrap();
                    assert_eq!(result.disposition, CloseDisposition::Retained);
                    assert_eq!(result.cleanup, DetachCleanup::Uncertain);
                    assert!(!ticket.is_open());
                }
                assert!(raw.is_null());
                let (again, _) = close_recorded_owner(&mut raw, family, |slot, _, _| {
                    assert!(slot.is_null(), "no owner may reach Close again");
                    sys::AMS_MEL_OK
                })
                .unwrap();
                assert_eq!(again.disposition, CloseDisposition::Absent);
            }
        }
    }

    #[test]
    fn detach_observation_decodes_pre_attempt_c2_uncertainty() {
        for disable_failed in [false, true] {
            let mut raw = sys::AmsMelIrDetachResultV1 {
                owner_disposition: 3,
                detach_state: 0,
                cleanup_state: 5,
                provider_return: 0,
                disable_failed: u32::from(disable_failed),
            };
            let expected = DetachResult {
                disposition: CloseDisposition::Consumed,
                attempt: DetachAttempt::NotAttempted,
                cleanup: DetachCleanup::Uncertain,
                disable_failed,
            };
            assert_eq!(DetachResult::decode(raw).unwrap(), expected);
            assert_eq!(
                DetachResult::decode_observation(raw, true).unwrap(),
                expected
            );
            assert_eq!(
                DetachResult::decode_observation(raw, false)
                    .unwrap_err()
                    .kind(),
                &ErrorKind::ProtocolInconsistency
            );
            raw.owner_disposition = 2;
            assert_eq!(
                DetachResult::decode_observation(raw, true)
                    .unwrap_err()
                    .kind(),
                &ErrorKind::ProtocolInconsistency
            );
        }
    }

    #[test]
    fn typed_close_rejects_deferred_only_pre_attempt_uncertainty() {
        let original = ptr::dangling_mut::<u8>();
        for family in [
            TypedCloseFamily::C2,
            TypedCloseFamily::Track,
            TypedCloseFamily::Health,
            TypedCloseFamily::Instrumentation,
            TypedCloseFamily::Scheduling,
        ] {
            for disable_failed in [0, 1] {
                for output in [ptr::null_mut(), original] {
                    let mut owner = original;
                    let result =
                        close_recorded_owner(&mut owner, family, |slot, result, ticket| {
                            assert_eq!(*slot, original);
                            assert!(ticket.is_null());
                            *slot = output;
                            *result = sys::AmsMelIrDetachResultV1 {
                                owner_disposition: 3,
                                detach_state: 0,
                                cleanup_state: 5,
                                provider_return: 0,
                                disable_failed,
                            };
                            sys::AMS_MEL_OK
                        });
                    assert_eq!(
                        result.unwrap_err().kind(),
                        &ErrorKind::ProtocolInconsistency
                    );
                    assert!(owner.is_null());
                }
            }
        }
    }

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
            [3, 0, 0, 5, 2],
            [3, 3, 0, 2, 1],
        ] {
            assert_eq!(
                decode(fields).unwrap_err().kind(),
                &ErrorKind::ProtocolInconsistency,
                "{fields:?}"
            );
        }
        for (fields, attempt) in [
            ([2, 0, u32::MAX, 5, 0], DetachAttempt::NotAttempted),
            ([3, 4, u32::MAX, 4, 0], DetachAttempt::ProviderException),
            ([3, 3, u32::MAX, 1, 0], DetachAttempt::Returned(u32::MAX)),
            ([3, 3, 0, 5, 1], DetachAttempt::Returned(0)),
            ([3, 4, 0, 5, 0], DetachAttempt::ProviderException),
            ([3, 3, 0, 4, 0], DetachAttempt::Returned(0)),
            ([3, 0, 0, 5, 0], DetachAttempt::NotAttempted),
        ] {
            assert_eq!(decode(fields).unwrap().attempt, attempt);
        }
    }

    #[test]
    fn typed_close_family_validation_disarms_without_replaying() {
        let original = ptr::dangling_mut::<u8>();
        for (family, disposition, attempt, accepted) in [
            (TypedCloseFamily::C2, 2, 0, true),
            (TypedCloseFamily::C2, 2, 5, true),
            (TypedCloseFamily::Health, 2, 5, true),
            (TypedCloseFamily::Health, 2, 0, false),
            (TypedCloseFamily::Track, 2, 0, false),
            (TypedCloseFamily::Health, 3, 5, true),
            (TypedCloseFamily::C2, 3, 5, false),
            (TypedCloseFamily::Track, 3, 5, false),
            (TypedCloseFamily::C2, 2, 1, false),
        ] {
            let mut owner = original;
            let result = close_recorded_owner(&mut owner, family, |slot, result, ticket| {
                assert_eq!(*slot, original);
                assert!(ticket.is_null());
                if disposition == 3 {
                    *slot = ptr::null_mut();
                }
                result.owner_disposition = disposition;
                result.detach_state = attempt;
                result.cleanup_state = 5;
                sys::AMS_MEL_OK
            });
            assert!(owner.is_null());
            match result {
                Ok((result, observation)) => {
                    assert!(accepted);
                    assert_eq!(result.cleanup, DetachCleanup::Uncertain);
                    assert!(!observation.is_open());
                }
                Err(error) => {
                    assert!(!accepted);
                    assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
                }
            }
        }
    }
}
