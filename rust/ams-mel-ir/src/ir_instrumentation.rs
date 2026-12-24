//! Typed Instrumentation attachment, level requests, and report reception.
use super::*;
use std::marker::PhantomData;

mod level;
mod metadata;
pub use level::{
    InstrumentationLevelCommand, InstrumentationPriority, InstrumentationReport,
    InstrumentationRequest, InstrumentationResult,
};
pub use metadata::{InstrumentationMetadataCounters, InstrumentationMetadataStream};

/// Owned Instrumentation attachment configuration. Reusable across opens.
#[derive(Clone, Debug, PartialEq)]
pub struct InstrumentationConfig {
    channel_id: UciId,
    platform_id: UciId,
    sensor_location: ComponentLocation,
}

impl InstrumentationConfig {
    /// Stores the complete identifiers and location without contacting a provider.
    pub fn new(channel_id: UciId, platform_id: UciId, sensor_location: ComponentLocation) -> Self {
        Self {
            channel_id,
            platform_id,
            sensor_location,
        }
    }
}

impl Session {
    /// Attaches an Instrumentation channel without enabling it, submitting work,
    /// or registering metadata or Buffers. The owner borrows neither the
    /// configuration nor the public Session.
    ///
    /// # Errors
    /// Native attachment validates the concrete interface and its advertised
    /// Instrumentation capability. Control discovery is not an attachment gate.
    /// Validation, provider and rollback failures retain their native diagnostics.
    pub fn open_instrumentation_channel(
        &self,
        config: &InstrumentationConfig,
    ) -> Result<InstrumentationChannel, Error> {
        open_with(
            config,
            |config, out, d, c, r| {
                // SAFETY: live Session for a valid call, borrowed configuration
                // storage through the call, and a writable initially null output.
                unsafe { sys::ams_mel_ir_instrumentation_open(self.raw, config, out, d, c, r) }
            },
            best_effort_close,
        )
    }
}

/// Unique owner of one attached Instrumentation channel.
///
/// # Complete consumer workflow
///
/// 1. Discover [`ChannelCapability`] values with [`Session::capabilities`], then
///    build an [`InstrumentationConfig`] and attach with
///    [`Session::open_instrumentation_channel`]. Read [`Self::capabilities`] or
///    [`ChannelView::capabilities`] via the weak [`Self::channel_view`].
/// 2. Open independent [`InstrumentationMetadataStream`] and
///    [`CommsMetadataStream`] observers with [`Self::open_metadata`] and
///    [`ChannelView::open_comms_metadata`]. While Attached, optionally allocate
///    a [`HostBuffer`] and call [`ChannelView::register_buffer`].
/// 3. Call [`Self::enable`] explicitly. Use [`Self::submit_level`],
///    [`ChannelView::send_keepalive`] and [`ChannelView::submit_comms_test`]
///    and observe each result independently with [`InstrumentationRequest::wait`],
///    [`ReturnRequest::wait`] or [`CommsRequest::wait`]. Metadata reception is
///    independent of these results; matching fields do not imply correlation.
/// 4. Call [`ChannelView::disable`], then [`ChannelView::unregister_buffer`]
///    and reconcile any remaining Buffer ownership. Enable explicitly to
///    start a new cycle. Close owners, drain and close observers, and use
///    [`crate::shutdown`] after releasing all provider-backed owners.
///
/// See the public-only `instrumentation_complete` and
/// `instrumentation_complete_negative` examples in `rust/ams-mel-ir/examples`
/// and the operation matrix and ownership audit in
/// `docs/rust-ir-044-instrumentation-completeness.md`. With the compiled mock
/// and test facade, run either example:
///
/// ```sh
/// for example in instrumentation_complete instrumentation_complete_negative; do
///   AMS_MEL_NATIVE_LIB_DIR="$PWD/native/build-tests/lib" \
///     cargo +1.98.1 run --locked --offline --manifest-path rust/Cargo.toml -p ams-mel-ir \
///       --example "$example" -- "$PWD/native/build-tests/test-providers/libmock_ir_provider.so"
/// done
/// ```
///
/// The ten-operation workflow is qualified against the compiled mock, not
/// physical hardware or every provider.
///
/// # Lifecycle and ownership
///
/// A view does not own the attachment; admitted requests retain independent
/// native completion claims.
///
/// Successful standalone Disable leaves the same owner attached. Capabilities,
/// common requests and an existing report stream remain available. Call
/// [`Self::enable`] explicitly before submitting more level commands. Disable
/// does not cancel admitted requests, release application Buffers, or guarantee
/// callback quiescence. Refusal or exception leaves the lifecycle failed and
/// consumes that cycle's Disable attempt. [`Self::close`] can report the sticky
/// failure even if it successfully detaches and consumes the owner; it does not
/// replay the standalone attempt.
///
/// Use [`Self::submit_level`] for a result from a typed request future and
/// [`Self::open_metadata`] for independent callback reports. Neither requires
/// the other, and callback reports do not establish request correlation.
///
/// This owner is neither `Send`, `Sync`, `Clone`, nor `Copy`:
///
/// ```compile_fail,E0277
/// use ams_mel_ir::InstrumentationChannel;
/// fn require_send<T: Send>() {}
/// require_send::<InstrumentationChannel>();
/// ```
/// ```compile_fail,E0277
/// use ams_mel_ir::InstrumentationChannel;
/// fn require_sync<T: Sync>() {}
/// require_sync::<InstrumentationChannel>();
/// ```
/// ```compile_fail,E0277
/// use ams_mel_ir::InstrumentationChannel;
/// fn require_clone<T: Clone>() {}
/// require_clone::<InstrumentationChannel>();
/// ```
/// ```compile_fail,E0277
/// use ams_mel_ir::InstrumentationChannel;
/// fn require_copy<T: Copy>() {}
/// require_copy::<InstrumentationChannel>();
/// ```
#[derive(Debug)]
pub struct InstrumentationChannel {
    raw: *mut sys::AmsMelIrInstrumentation,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl InstrumentationChannel {
    /// Tests whether this still holds a native owner, not whether it is Enabled
    /// or operational. A synchronous detach failure can leave a Close-only owner.
    pub fn is_open(&self) -> bool {
        !self.raw.is_null()
    }

    /// Explicitly enables the attached channel. Idempotent while Enabled.
    ///
    /// # Errors
    /// A provider refusal or exception fails the native lifecycle. Subsequent
    /// calls cannot retry the failed provider Enable.
    pub fn enable(&mut self) -> Result<(), Error> {
        let raw = self.live()?;
        call_with_diagnostic(|d, c, r| {
            // SAFETY: unique live owner, serialized through &mut self.
            unsafe { sys::ams_mel_ir_instrumentation_enable(raw, d, c, r) }
        })
    }

    /// Returns a complete owned snapshot while Attached or Enabled. Querying
    /// capabilities does not enable the channel or register callbacks.
    ///
    /// # Errors
    /// Native or snapshot conversion failures do not return a partial snapshot.
    pub fn capabilities(&mut self) -> Result<ChannelCapability, Error> {
        let raw = self.live()?;
        capability_snapshot(|out, d, c, r| {
            // SAFETY: unique live owner; the helper owns the snapshot and cleanup.
            unsafe { sys::ams_mel_ir_instrumentation_get_capabilities(raw, out, d, c, r) }
        })
    }

    /// Creates a weak view of this attachment. Either owner can be closed first.
    ///
    /// # Errors
    /// A consumed owner returns [`ErrorKind::ProviderFailed`]. Other errors
    /// follow the common-view output contract.
    pub fn channel_view(&self) -> Result<ChannelView, Error> {
        let raw = self.live()?;
        channel_view_from(
            |out, d, c, r| {
                // SAFETY: live source during conversion; output slot starts null.
                unsafe { sys::ams_mel_ir_channel_from_instrumentation(raw, out, d, c, r) }
            },
            "Instrumentation",
        )
    }

    /// Closes this owner, delegating Disable and detach to native code. An
    /// admitted request can defer teardown; Close does not cancel work. Closing
    /// a consumed owner is a no-op.
    ///
    /// # Errors
    /// Resolve any application Buffer obligations before closing. Native Close
    /// can refuse before changing the lifecycle, or retain a Close-only owner
    /// after synchronous detach failure. Only a well-formed failure returning
    /// the same owner permits retry. A failure can also consume the owner,
    /// for example after failed Disable and successful detach. Contradictory
    /// outputs disarm the Rust owner rather than risking a second release.
    pub fn close(&mut self) -> Result<(), Error> {
        close_with(&mut self.raw, |out, d, c, r| {
            // SAFETY: the slot is writable and contains the unique native owner.
            unsafe { sys::ams_mel_ir_instrumentation_close(out, d, c, r) }
        })
    }

    /// Closes the original attachment and reports the exact detach outcome.
    /// An outstanding Buffer registration or operation rejects Close without
    /// changing admission. Immediate detach refusal or exception can leave a
    /// Close-only owner for explicit retry, which repeats an owed Close Disable.
    /// Disable failure is sticky; uncertainty permanently disarms the owner.
    /// A live observation of deferred cleanup does not own or cancel the work.
    ///
    /// # Errors
    /// Returns an error if snapshot delivery or validation fails. Inconsistent
    /// outputs disarm the owner; Buffer rejection and provider outcomes are
    /// reported in the snapshot rather than as errors.
    pub fn close_with_result(&mut self) -> Result<(DetachResult, DetachObservation), Error> {
        ir_detach::close_recorded_owner(
            &mut self.raw,
            ir_detach::TypedCloseFamily::Instrumentation,
            |owner, result, observation| {
                // SAFETY: unique writable owner, writable result and empty
                // observation slot, as required by the native v1 contract.
                unsafe {
                    sys::ams_mel_ir_instrumentation_close_with_result_v1(owner, result, observation)
                }
            },
        )
    }

    fn live(&self) -> Result<*mut sys::AmsMelIrInstrumentation, Error> {
        if self.is_open() {
            Ok(self.raw)
        } else {
            Err(Error::new(
                ErrorKind::ProviderFailed,
                "IR Instrumentation channel is closed",
            ))
        }
    }
}

impl Drop for InstrumentationChannel {
    fn drop(&mut self) {
        best_effort_close(mem::replace(&mut self.raw, ptr::null_mut()));
    }
}

fn best_effort_close(mut raw: *mut sys::AmsMelIrInstrumentation) {
    if !raw.is_null() {
        // SAFETY: this is the unique owner, with valid null diagnostics. Never
        // replay a release or reclaim resources if native code refuses Close.
        let _ = unsafe {
            sys::ams_mel_ir_instrumentation_close(&mut raw, ptr::null_mut(), 0, ptr::null_mut())
        };
    }
}

fn close_with(
    raw: &mut *mut sys::AmsMelIrInstrumentation,
    close: impl FnOnce(*mut *mut sys::AmsMelIrInstrumentation, *mut c_char, usize, *mut usize) -> i32,
) -> Result<(), Error> {
    let original = mem::replace(raw, ptr::null_mut());
    if original.is_null() {
        return Ok(());
    }
    let mut output = original;
    let mut status = sys::AMS_MEL_INTERNAL_ERROR;
    let result = call_with_diagnostic(|d, c, r| {
        status = close(&mut output, d, c, r);
        status
    });
    // The native contract allows ProviderFailed with the same owner for
    // outstanding Buffers or failed synchronous detach. ProviderFailed can
    // also consume the owner, so neither the status nor the diagnostic alone
    // authorizes retaining it. Unknown/malformed outputs never reach Drop.
    if status == sys::AMS_MEL_PROVIDER_FAILED
        && output == original
        && result.as_ref().is_err_and(|error| {
            error.kind() == &ErrorKind::ProviderFailed
                && error.diagnostic().is_some_and(|text| !text.is_empty())
        })
    {
        *raw = original;
    }
    result?;
    if !output.is_null() {
        return Err(protocol(
            "Instrumentation close succeeded without releasing the owner",
        ));
    }
    Ok(())
}

fn open_with(
    config: &InstrumentationConfig,
    open: impl FnOnce(
        &sys::AmsMelIrInstrumentationConfigV1,
        *mut *mut sys::AmsMelIrInstrumentation,
        *mut c_char,
        usize,
        *mut usize,
    ) -> i32,
    close: impl FnOnce(*mut sys::AmsMelIrInstrumentation),
) -> Result<InstrumentationChannel, Error> {
    let config = sys::AmsMelIrInstrumentationConfigV1 {
        channel_id: raw_uci_id(&config.channel_id),
        platform_id: raw_uci_id(&config.platform_id),
        channel_type: sys::AMS_MEL_IR_CHANNEL_INSTRUMENTATION,
        sensor_location: sys::AmsMelComponentLocationV1 {
            offset_x_m: config.sensor_location.offset_x_m(),
            offset_y_m: config.sensor_location.offset_y_m(),
            offset_z_m: config.sensor_location.offset_z_m(),
            key: string_view(config.sensor_location.key()),
            system_name: string_view(config.sensor_location.system_name()),
        },
    };
    let mut raw = ptr::null_mut();
    if let Err(error) = call_with_diagnostic(|d, c, r| open(&config, &mut raw, d, c, r)) {
        if !raw.is_null() {
            close(raw);
        }
        return Err(error);
    }
    if raw.is_null() {
        return Err(protocol(
            "Instrumentation open succeeded without a channel owner",
        ));
    }
    Ok(InstrumentationChannel {
        raw,
        _not_send_sync: PhantomData,
    })
}

#[cfg(test)]
mod tests;
