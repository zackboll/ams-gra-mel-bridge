//! Explicit Track attachment over the native IR owner and common weak view.
use super::*;
use std::marker::PhantomData;

mod metadata;
pub use metadata::{
    CandidateObject, CandidateObjectHeader, CandidateObjectMessage, CandidateObjectPreProc,
    CandidateObjectPreProcMessage, Directional, HotRegion, HotRegionType, SensorInertialState,
    Uncertainty,
};
pub use metadata::{
    IrstTrackMode, IrstTrackReport, IrstTrackState, RequestSystemTrackData, TrackMetadataCounters,
    TrackMetadataEvent, TrackMetadataStream, UnsupportedTrackMetadataKind,
};

/// Owned identifiers and location, reusable across Track attachment attempts.
#[derive(Clone, Debug, PartialEq)]
pub struct TrackConfig {
    channel_id: UciId,
    platform_id: UciId,
    sensor_location: ComponentLocation,
}

impl TrackConfig {
    /// Stores the complete values without contacting a provider.
    pub fn new(channel_id: UciId, platform_id: UciId, sensor_location: ComponentLocation) -> Self {
        Self {
            channel_id,
            platform_id,
            sensor_location,
        }
    }
}

impl Session {
    /// Attaches an IRSTTrack channel without enabling it, sending requests or
    /// registering metadata or Buffers. The native owner retains this Session's
    /// graph independently of the public wrapper and the borrowed configuration.
    ///
    /// # Errors
    /// Native attachment checks the concrete channel and its own capabilities,
    /// not Control discovery. Refusal, validation and rollback errors preserve
    /// their native diagnostics. No partial owner escapes.
    pub fn open_track_channel(&self, config: &TrackConfig) -> Result<TrackChannel, Error> {
        open_with(
            config,
            |config, out, d, c, r| {
                // SAFETY: the Session and all configuration storage live through
                // this call. The output slot is writable and initially null.
                unsafe { sys::ams_mel_ir_track_open(self.raw, config, out, d, c, r) }
            },
            best_effort_close,
        )
    }
}

/// Unique Track attachment. Read [`Self::capabilities`] before or after
/// explicit [`Self::enable`]. Use [`Self::channel_view`] for independent
/// [`ChannelView::send_keepalive`] and [`ChannelView::submit_comms_test`]
/// requests. Closing an observer does not cancel admitted work. After all
/// strong owners close, use [`crate::shutdown`] to fence facade retirement.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::TrackChannel>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::TrackChannel>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::TrackChannel>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::TrackChannel>();
/// ```
#[derive(Debug)]
pub struct TrackChannel {
    raw: *mut sys::AmsMelIrTrack,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl TrackChannel {
    /// Reports local ownership, not operational state. A failed synchronous
    /// detach can leave a Close-only owner.
    pub fn is_open(&self) -> bool {
        !self.raw.is_null()
    }

    /// Enables the attachment explicitly. Idempotent while Enabled.
    ///
    /// # Errors
    /// Provider refusal or exception fails the native lifecycle. Repeating
    /// Enable does not replay that provider operation.
    pub fn enable(&mut self) -> Result<(), Error> {
        let raw = self.live()?;
        call_with_diagnostic(|d, c, r| {
            // SAFETY: the unique owner remains live and exclusively borrowed.
            unsafe { sys::ams_mel_ir_track_enable(raw, d, c, r) }
        })
    }

    /// Copies the complete capability while Attached or Enabled, without
    /// enabling the channel or registering callbacks.
    ///
    /// # Errors
    /// A native or conversion failure returns no partial snapshot.
    pub fn capabilities(&mut self) -> Result<ChannelCapability, Error> {
        let raw = self.live()?;
        capability_snapshot(|out, d, c, r| {
            // SAFETY: live owner; the shared helper owns snapshot cleanup.
            unsafe { sys::ams_mel_ir_track_get_capabilities(raw, out, d, c, r) }
        })
    }

    /// Creates a weak view of this attachment. It does not keep Track alive.
    ///
    /// # Errors
    /// Returns an error for a consumed owner or failed native conversion.
    pub fn channel_view(&self) -> Result<ChannelView, Error> {
        let raw = self.live()?;
        channel_view_from(
            |out, d, c, r| {
                // SAFETY: source lives through conversion; helper owns the output.
                unsafe { sys::ams_mel_ir_channel_from_track(raw, out, d, c, r) }
            },
            "Track",
        )
    }

    /// Closes this owner once. Native cleanup can be deferred until admitted
    /// requests finish. Closing an already consumed owner is a no-op.
    ///
    /// # Errors
    /// Resolve outstanding Buffer registrations before retrying. After a
    /// synchronous detach failure retry only Close. Disable failure with
    /// successful detach consumes the owner. Uncertain outputs disarm it.
    pub fn close(&mut self) -> Result<(), Error> {
        close_with(&mut self.raw, |out, d, c, r| {
            // SAFETY: the writable slot contains the only native owner.
            unsafe { sys::ams_mel_ir_track_close(out, d, c, r) }
        })
    }

    /// Closes Track through the same teardown as [`Self::close`], returning
    /// this attempt's snapshot and an independent observation. The observation
    /// is empty unless cleanup deferred to admitted work. A Buffer guard
    /// rejects Close without changing admission. An immediate detach refusal
    /// or exception leaves a Close-only owner for explicit retry; a consumed
    /// or uncertain owner cannot be retried. Successful detach can consume
    /// the owner even when aggregate cleanup reports a sticky Disable failure.
    ///
    /// # Errors
    /// Provider outcomes and lifecycle rejection are reported in the snapshot,
    /// not as `Err`. Returns an error if native snapshot delivery fails (e.g.
    /// observation reservation failed before admission changed) or outputs
    /// violate the contract. Inconsistent outputs disarm the owner.
    pub fn close_with_result(&mut self) -> Result<(DetachResult, DetachObservation), Error> {
        close_recorded(&mut self.raw, |owner, result, observation| {
            // SAFETY: owner is the unique native slot; result is writable and
            // the writable observation slot is initially null.
            unsafe { sys::ams_mel_ir_track_close_with_result_v1(owner, result, observation) }
        })
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrTrack, Error> {
        if self.is_open() {
            Ok(self.raw)
        } else {
            Err(Error::new(
                ErrorKind::ProviderFailed,
                "IR Track channel is closed",
            ))
        }
    }
}

impl Drop for TrackChannel {
    fn drop(&mut self) {
        best_effort_close(mem::replace(&mut self.raw, ptr::null_mut()));
    }
}

fn best_effort_close(mut raw: *mut sys::AmsMelIrTrack) {
    if !raw.is_null() {
        // SAFETY: unique remaining owner, diagnostics deliberately omitted.
        let _ =
            unsafe { sys::ams_mel_ir_track_close(&mut raw, ptr::null_mut(), 0, ptr::null_mut()) };
    }
}

fn close_with(
    raw: &mut *mut sys::AmsMelIrTrack,
    close: impl FnOnce(*mut *mut sys::AmsMelIrTrack, *mut c_char, usize, *mut usize) -> i32,
) -> Result<(), Error> {
    let original = mem::replace(raw, ptr::null_mut());
    if original.is_null() {
        return Ok(());
    }
    let mut output = original;
    let result = call_with_diagnostic(|d, c, r| close(&mut output, d, c, r));
    // ProviderFailed also covers a consumed owner. Only the two documented
    // retained results with an unchanged slot authorize another native call.
    if output == original
        && result.as_ref().is_err_and(|error| {
            error.kind() == &ErrorKind::ProviderFailed
                && matches!(
                    error.diagnostic(),
                    Some(
                        "Track Buffer registrations outstanding"
                            | "Track detach failed; provider state retained"
                    )
                )
        })
    {
        *raw = original;
    }
    result?;
    if !output.is_null() {
        return Err(protocol(
            "Track close succeeded without releasing the owner",
        ));
    }
    Ok(())
}

fn close_recorded(
    raw: &mut *mut sys::AmsMelIrTrack,
    close: impl FnOnce(
        &mut *mut sys::AmsMelIrTrack,
        &mut sys::AmsMelIrDetachResultV1,
        &mut *mut sys::AmsMelIrDetachObservation,
    ) -> i32,
) -> Result<(DetachResult, DetachObservation), Error> {
    let original = mem::replace(raw, ptr::null_mut());
    let mut output = original;
    let mut snapshot = sys::AmsMelIrDetachResultV1::default();
    let mut observation = DetachObservation::empty();
    let status = close(&mut output, &mut snapshot, &mut observation.raw);
    if status != sys::AMS_MEL_OK {
        if output != original || observation.is_open() {
            return Err(protocol("failed Track Close changed an owner slot"));
        }
        if status == sys::AMS_MEL_INTERNAL_ERROR {
            // Typed Track only propagates INTERNAL_ERROR before admission
            // changes (e.g. failure to reserve the deferred observation).
            *raw = original;
        }
        return Err(error_from_status(status, None, None));
    }
    let result = DetachResult::decode(snapshot)?;
    let valid = match (result.disposition, result.attempt, result.cleanup) {
        (CloseDisposition::Absent, DetachAttempt::NotAttempted, DetachCleanup::NotObserved) => {
            original.is_null() && output.is_null() && !observation.is_open()
        }
        (CloseDisposition::Rejected, DetachAttempt::NotAttempted, DetachCleanup::NotObserved)
        | (
            CloseDisposition::Retained,
            DetachAttempt::Returned(_) | DetachAttempt::ProviderException,
            DetachCleanup::Retained,
        ) => !original.is_null() && output == original && !observation.is_open(),
        (CloseDisposition::Retained, _, DetachCleanup::Uncertain) => {
            !original.is_null() && output == original && !observation.is_open()
        }
        (CloseDisposition::Consumed, DetachAttempt::Pending, DetachCleanup::Pending)
        | (CloseDisposition::Consumed, DetachAttempt::Uncertain, DetachCleanup::Uncertain) => {
            !original.is_null() && output.is_null() && observation.is_open()
        }
        (CloseDisposition::Consumed, DetachAttempt::Returned(0), DetachCleanup::Succeeded)
        | (CloseDisposition::Consumed, DetachAttempt::Returned(0), DetachCleanup::Failed) => {
            !original.is_null()
                && output.is_null()
                && !observation.is_open()
                && (result.cleanup == DetachCleanup::Failed) == result.disable_failed
        }
        _ => false,
    };
    if !valid {
        return Err(protocol(
            "Track Close snapshot disagrees with owner or observation slot",
        ));
    }
    if result.disposition == CloseDisposition::Rejected
        || (result.disposition == CloseDisposition::Retained
            && result.cleanup == DetachCleanup::Retained)
    {
        *raw = original;
    }
    Ok((result, observation))
}

fn open_with(
    config: &TrackConfig,
    open: impl FnOnce(
        &sys::AmsMelIrTrackConfigV1,
        *mut *mut sys::AmsMelIrTrack,
        *mut c_char,
        usize,
        *mut usize,
    ) -> i32,
    close: impl FnOnce(*mut sys::AmsMelIrTrack),
) -> Result<TrackChannel, Error> {
    let location = &config.sensor_location;
    let native = sys::AmsMelIrTrackConfigV1 {
        channel_id: raw_uci_id(&config.channel_id),
        platform_id: raw_uci_id(&config.platform_id),
        channel_type: sys::AMS_MEL_IR_CHANNEL_IRST_TRACK,
        sensor_location: sys::AmsMelComponentLocationV1 {
            offset_x_m: location.offset_x_m(),
            offset_y_m: location.offset_y_m(),
            offset_z_m: location.offset_z_m(),
            key: string_view(location.key()),
            system_name: string_view(location.system_name()),
        },
    };
    let mut raw = ptr::null_mut();
    if let Err(error) = call_with_diagnostic(|d, c, r| open(&native, &mut raw, d, c, r)) {
        if !raw.is_null() {
            close(raw);
        }
        return Err(error);
    }
    if raw.is_null() {
        return Err(protocol("Track open succeeded without a channel owner"));
    }
    Ok(TrackChannel {
        raw,
        _not_send_sync: PhantomData,
    })
}

#[cfg(test)]
mod tests;
