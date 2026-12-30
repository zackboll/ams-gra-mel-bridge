use super::*;
use ReleaseOutcome::*;
use StackedReleaseReason::*;

#[test]
fn stacked_release_checks_every_reason_outcome_and_attempt() {
    // Rows and bits are in pinned numeric reason/outcome order. Each bit
    // describes an actual executor path, not a choice of fallback behavior.
    let reasons = [
        (HeaderAccepted, 0b00001, 0),
        (HeaderCopyRejected, 0b00111, 0),
        (HeaderQueueFull, 0b00111, 0),
        (InactiveOrMismatched, 0b00111, 0),
        (NullBuffer, 0, 0b01000),
        (DeferredReturn, 0b00111, 0b10000),
        (UnsafeAdmission, 0, 0b10000),
        (HeaderNotPublished, 0b00111, 0),
    ];
    let outcomes = [
        (sys::AMS_MEL_IR_RELEASE_SUCCEEDED, Released, 1, 0),
        (
            sys::AMS_MEL_IR_RELEASE_REFUSED,
            ProviderRefused(u32::MAX),
            1,
            u32::MAX,
        ),
        (sys::AMS_MEL_IR_RELEASE_EXCEPTION, ProviderException, 0, 0),
        (sys::AMS_MEL_IR_RELEASE_NO_OPERATION, NoOperation, 0, 0),
        (sys::AMS_MEL_IR_RELEASE_UNCERTAIN, Uncertain, 0, 0),
    ];
    for (reason, (expected, called, not_called)) in (1..).zip(reasons) {
        for (index, (release_kind, outcome, has_provider_return, provider_return)) in
            outcomes.iter().copied().enumerate()
        {
            for (attempted, allowed) in [(0, not_called), (1, called), (2, 0)] {
                let raw = sys::AmsMelIrStackedReleaseEventV1 {
                    reason,
                    attempted,
                    result: sys::AmsMelIrReleaseResultV1 {
                        release_kind,
                        has_provider_return,
                        provider_return,
                        image_cleanup: 0,
                    },
                };
                if allowed & (1 << index) != 0 {
                    assert_eq!(
                        decode_event(raw).unwrap(),
                        StackedReleaseEvent {
                            reason: expected,
                            attempted: attempted == 1,
                            result: ReleaseResult {
                                outcome,
                                image_cleanup: ReleaseCleanup::NotObserved
                            },
                        }
                    );
                } else {
                    assert_eq!(
                        decode_event(raw).unwrap_err().kind(),
                        &ErrorKind::ProtocolInconsistency
                    );
                }
            }
        }
    }
}

#[test]
fn stacked_release_rejects_bad_records_and_retains_empty_loss() {
    let mut raw = sys::AmsMelIrStackedReleaseEventV1::default();
    assert_eq!(
        decode_poll(sys::AMS_MEL_TIMEOUT, raw, u64::MAX).unwrap(),
        StackedReleasePoll {
            event: None,
            lost: u64::MAX
        }
    );
    assert!(decode_poll(sys::AMS_MEL_OK, raw, 0).is_err());
    assert_eq!(
        decode_poll(sys::AMS_MEL_INTERNAL_ERROR, raw, 0)
            .unwrap_err()
            .kind(),
        &ErrorKind::InternalError
    );
    raw.reason = sys::AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED;
    raw.attempted = 1;
    raw.result.release_kind = sys::AMS_MEL_IR_RELEASE_SUCCEEDED;
    raw.result.has_provider_return = 1;
    assert!(decode_event(raw).is_ok());
    assert!(decode_poll(sys::AMS_MEL_TIMEOUT, raw, 0).is_err());
    let mut invalid = raw;
    invalid.reason = u32::MAX;
    assert!(decode_event(invalid).is_err());
    for cleanup in [1, 2, 3, u32::MAX] {
        invalid = raw;
        invalid.result.image_cleanup = cleanup;
        assert!(decode_event(invalid).is_err());
    }
    invalid = raw;
    invalid.result.release_kind = u32::MAX;
    assert!(decode_event(invalid).is_err());
    for (has_provider_return, provider_return) in [(2, 0), (0, 0), (1, u32::MAX)] {
        invalid = raw;
        invalid.result.has_provider_return = has_provider_return;
        invalid.result.provider_return = provider_return;
        assert!(decode_event(invalid).is_err());
    }
}
