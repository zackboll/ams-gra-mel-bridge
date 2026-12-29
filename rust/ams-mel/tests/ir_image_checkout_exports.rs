use ams_mel::{
    CheckoutReleaseError, Error, ImageCheckoutCounters, ImageCheckoutLease, ImageCheckoutReceiver,
    ImageStream,
};

#[test]
fn compatibility_exports_have_the_same_concrete_types() {
    let _: fn(&mut ImageStream, usize, usize) -> Result<ImageCheckoutReceiver, Error> =
        ams_mel_ir::ImageStream::open_checkout_receiver;
    let _: fn(&mut ImageCheckoutReceiver, u32) -> Result<ImageCheckoutLease, Error> =
        ams_mel_ir::ImageCheckoutReceiver::receive;
    let _: fn(&ImageCheckoutReceiver) -> Result<ImageCheckoutCounters, Error> =
        ams_mel_ir::ImageCheckoutReceiver::counters;
    let _: fn(&mut ImageCheckoutLease) -> Result<(), CheckoutReleaseError> =
        ams_mel_ir::ImageCheckoutLease::close;
}

#[test]
fn release_exports_have_the_same_concrete_types() {
    use ams_mel::{
        ImageReleaseEvent, ImageReleaseObserver, ImageReleasePoll, ImageReleaseReason,
        ReleaseCleanup, ReleaseOutcome, ReleaseResult,
    };
    let _: fn(&mut ImageStream, usize) -> Result<ImageReleaseObserver, Error> =
        ams_mel_ir::ImageStream::observe_automatic_releases;
    let _: fn(&mut ImageReleaseObserver) -> Result<ImageReleasePoll, Error> =
        ams_mel_ir::ImageReleaseObserver::poll;
    let _: fn(&mut ImageCheckoutLease) -> Result<ReleaseResult, Error> =
        ams_mel_ir::ImageCheckoutLease::close_with_result;
    let _: ams_mel_ir::ImageReleaseEvent = ImageReleaseEvent {
        reason: ImageReleaseReason::OwnedCopy,
        attempted: true,
        result: ReleaseResult {
            outcome: ReleaseOutcome::Released,
            image_cleanup: ReleaseCleanup::NotObserved,
        },
    };
}
