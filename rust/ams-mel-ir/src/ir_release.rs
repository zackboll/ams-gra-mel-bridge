//! Owned release values shared by IR release paths.

use ams_mel_sys as sys;

use crate::{protocol, Error};

/// Outcome of returning one callback Buffer through the native release executor.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ReleaseOutcome {
    /// The provider returned Success (zero).
    Released,
    /// Exact nonzero provider `Return`, including `u32::MAX`.
    ProviderRefused(u32),
    /// The call threw; no provider `Return` was obtained.
    ProviderException,
    /// No Buffer was owed by this operation; no earlier result was replayed.
    NoOperation,
    /// Hand-back could not be established and no provider result was obtained.
    Uncertain,
}

impl ReleaseOutcome {
    /// Exact unsigned provider `Return`, or `None` if no value was obtained.
    pub fn provider_return(self) -> Option<u32> {
        match self {
            Self::Released => Some(0),
            Self::ProviderRefused(value) => Some(value),
            Self::ProviderException | Self::NoOperation | Self::Uncertain => None,
        }
    }
}

/// Image teardown observation, separate from the Buffer release outcome.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ReleaseCleanup {
    /// No Image cleanup was observed.
    NotObserved,
    /// Cleanup was deferred; this value will not update later.
    Deferred,
    /// The Image cleanup path reported success.
    Succeeded,
    /// The Image cleanup path reported failure.
    Failed,
}

/// Copied result of one release and its independent cleanup observation.
/// A successful release does not establish Image detach, callback quiescence,
/// provider unload, or Session shutdown.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ReleaseResult {
    /// What was observed about this Buffer release.
    pub outcome: ReleaseOutcome,
    /// What was observed about Image teardown, if anything.
    pub image_cleanup: ReleaseCleanup,
}

pub(crate) fn decode_release_result(
    raw: sys::AmsMelIrReleaseResultV1,
) -> Result<ReleaseResult, Error> {
    let outcome = match (
        raw.release_kind,
        raw.has_provider_return,
        raw.provider_return,
    ) {
        (sys::AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 0) => ReleaseOutcome::Released,
        (sys::AMS_MEL_IR_RELEASE_REFUSED, 1, value) if value != 0 => {
            ReleaseOutcome::ProviderRefused(value)
        }
        (sys::AMS_MEL_IR_RELEASE_EXCEPTION, 0, 0) => ReleaseOutcome::ProviderException,
        (sys::AMS_MEL_IR_RELEASE_NO_OPERATION, 0, 0) => ReleaseOutcome::NoOperation,
        (sys::AMS_MEL_IR_RELEASE_UNCERTAIN, 0, 0) => ReleaseOutcome::Uncertain,
        _ => return Err(protocol("invalid Buffer release outcome or Return")),
    };
    let image_cleanup = match raw.image_cleanup {
        sys::AMS_MEL_IR_RELEASE_CLEANUP_NOT_OBSERVED => ReleaseCleanup::NotObserved,
        sys::AMS_MEL_IR_RELEASE_CLEANUP_DEFERRED => ReleaseCleanup::Deferred,
        sys::AMS_MEL_IR_RELEASE_CLEANUP_SUCCEEDED => ReleaseCleanup::Succeeded,
        sys::AMS_MEL_IR_RELEASE_CLEANUP_FAILED => ReleaseCleanup::Failed,
        _ => return Err(protocol("unknown Image release cleanup status")),
    };
    if outcome == ReleaseOutcome::NoOperation && image_cleanup != ReleaseCleanup::NotObserved {
        return Err(protocol("no-op Buffer release reported Image cleanup"));
    }
    Ok(ReleaseResult {
        outcome,
        image_cleanup,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exact_outcomes_and_independent_cleanup() {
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
                sys::AMS_MEL_IR_RELEASE_REFUSED,
                1,
                0x8000_0001,
                ReleaseOutcome::ProviderRefused(0x8000_0001),
            ),
            (
                sys::AMS_MEL_IR_RELEASE_EXCEPTION,
                0,
                0,
                ReleaseOutcome::ProviderException,
            ),
            (
                sys::AMS_MEL_IR_RELEASE_NO_OPERATION,
                0,
                0,
                ReleaseOutcome::NoOperation,
            ),
            (
                sys::AMS_MEL_IR_RELEASE_UNCERTAIN,
                0,
                0,
                ReleaseOutcome::Uncertain,
            ),
        ] {
            let mut raw = sys::AmsMelIrReleaseResultV1 {
                release_kind,
                has_provider_return,
                provider_return,
                image_cleanup: 0,
            };
            assert_eq!(
                outcome.provider_return(),
                (has_provider_return == 1).then_some(provider_return)
            );
            for (image_cleanup, cleanup) in [
                (
                    sys::AMS_MEL_IR_RELEASE_CLEANUP_NOT_OBSERVED,
                    ReleaseCleanup::NotObserved,
                ),
                (
                    sys::AMS_MEL_IR_RELEASE_CLEANUP_DEFERRED,
                    ReleaseCleanup::Deferred,
                ),
                (
                    sys::AMS_MEL_IR_RELEASE_CLEANUP_SUCCEEDED,
                    ReleaseCleanup::Succeeded,
                ),
                (
                    sys::AMS_MEL_IR_RELEASE_CLEANUP_FAILED,
                    ReleaseCleanup::Failed,
                ),
            ] {
                raw.image_cleanup = image_cleanup;
                if outcome == ReleaseOutcome::NoOperation && cleanup != ReleaseCleanup::NotObserved
                {
                    assert!(decode_release_result(raw).is_err());
                } else {
                    assert_eq!(
                        decode_release_result(raw).unwrap(),
                        ReleaseResult {
                            outcome,
                            image_cleanup: cleanup
                        }
                    );
                }
            }
            raw.image_cleanup = u32::MAX;
            assert!(decode_release_result(raw).is_err());
        }
    }

    #[test]
    fn rejects_inconsistent_release_fields() {
        for (release_kind, has_provider_return, provider_return) in [
            (u32::MAX, 0, 0),
            (sys::AMS_MEL_IR_RELEASE_SUCCEEDED, 2, 0),
            (sys::AMS_MEL_IR_RELEASE_SUCCEEDED, 0, 0),
            (sys::AMS_MEL_IR_RELEASE_SUCCEEDED, 1, 1),
            (sys::AMS_MEL_IR_RELEASE_REFUSED, 0, 0),
            (sys::AMS_MEL_IR_RELEASE_REFUSED, 1, 0),
            (sys::AMS_MEL_IR_RELEASE_EXCEPTION, 1, u32::MAX),
            (sys::AMS_MEL_IR_RELEASE_NO_OPERATION, 1, 0),
            (sys::AMS_MEL_IR_RELEASE_UNCERTAIN, 0, 1),
        ] {
            assert!(decode_release_result(sys::AmsMelIrReleaseResultV1 {
                release_kind,
                has_provider_return,
                provider_return,
                image_cleanup: 0,
            })
            .is_err());
        }
    }
}
