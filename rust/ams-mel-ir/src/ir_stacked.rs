//! StackedImage channel ownership and opt-in header-only reception.
use super::*;
use std::ptr::NonNull;

const CLOSED: &str = "IR Stacked channel is closed";

/// Owned identities and sensor location for StackedImage attachment.
///
/// Construction performs no provider operation. [`UciId::new`] and
/// [`ComponentLocation::new`] reject embedded NUL; empty labels are valid.
/// No dimensions, pixel format, stack geometry or acquisition storage is inferred.
///
/// ```no_run
/// use ams_mel_ir::{ChannelType, Error, Session, StackedConfig};
/// fn attach(session: &Session) -> Result<(), Error> {
///     let capabilities = session.capabilities()?;
///     if let Some(c) = capabilities.iter()
///         .find(|c| c.channel_types.contains(&ChannelType::StackedImage)) {
///         let config = StackedConfig::new(c.channel_id.clone(),
///             c.platform_id.clone(), c.sensor_location.clone());
///         let mut stacked = session.open_stacked_channel(&config)?;
///         let snapshot = stacked.capabilities()?;
///         let mut view = stacked.channel_view()?;
///         stacked.enable()?;
///         view.close()?;
///         stacked.close()?;
///         assert!(snapshot.channel_types.contains(&ChannelType::StackedImage));
///     }
///     Ok(())
/// }
/// ```
#[derive(Clone, Debug, PartialEq)]
pub struct StackedConfig {
    channel_id: UciId,
    platform_id: UciId,
    sensor_location: ComponentLocation,
}

impl StackedConfig {
    /// Owns the complete configuration without discovery, attachment or enablement.
    pub fn new(channel_id: UciId, platform_id: UciId, sensor_location: ComponentLocation) -> Self {
        Self {
            channel_id,
            platform_id,
            sensor_location,
        }
    }
}

impl Session {
    /// Discovers and attaches StackedImage exactly once through the native facade.
    /// Returns Attached, not Enabled. The configuration is borrowed only during
    /// this call; the resulting owner does not borrow this Session.
    ///
    /// # Errors
    /// Missing advertisement is [`ErrorKind::InitializationFailed`] and leaves
    /// the Session usable. Null attachment is [`ErrorKind::FactoryFailed`].
    /// Concrete-type validation, rollback and provider exceptions retain native
    /// status and diagnostics. Malformed output is rejected without retrying Open;
    /// an unexpected published owner receives one best-effort cleanup attempt.
    pub fn open_stacked_channel(&self, config: &StackedConfig) -> Result<StackedChannel, Error> {
        open_with(
            config,
            |config, out, d, c, r| {
                // SAFETY: exact C record, borrowed strings live throughout the call,
                // Session belongs to self, and out is an initially null writable slot.
                unsafe { sys::ams_mel_ir_stacked_open(self.raw, config, out, d, c, r) }
            },
            best_effort_close,
        )
    }

    /// Attaches once with a native StackedImage listener and a FIFO of 1–64
    /// headers. Returns Attached: no Enable, Buffer allocation or registration
    /// is implicit. Use a [`ChannelView`] to register Buffers before Enable.
    ///
    /// # Errors
    /// Rejects an out-of-range capacity before attachment. Discovery, provider
    /// errors and rollback follow [`Self::open_stacked_channel`]; no retry.
    pub fn open_stacked_channel_with_listener(
        &self,
        config: &StackedConfig,
        queue_capacity: usize,
    ) -> Result<StackedChannel, Error> {
        if !(1..=64).contains(&queue_capacity) {
            return Err(Error::new(
                ErrorKind::InvalidArgument,
                "Stacked header queue capacity must be in 1..=64",
            ));
        }
        open_with(
            config,
            |config, out, d, c, r| {
                // SAFETY: Session and borrowed configuration live through the
                // call; out is an initially null writable owner slot.
                unsafe {
                    sys::ams_mel_ir_stacked_open_listener(
                        self.raw,
                        config,
                        queue_capacity,
                        out,
                        d,
                        c,
                        r,
                    )
                }
            },
            best_effort_close,
        )
    }
}

/// Owned copy of all twelve pinned StackFrameHeader getters. This has no
/// Buffer, backing memory or native lifetime, and remains usable after shutdown.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StackFrameHeader {
    /// Complete capability UUID and descriptive label.
    pub capability_id: UciId,
    /// Complete activity UUID and descriptive label.
    pub activity_id: UciId,
    /// Provider's stack identifier.
    pub stack_id: u32,
    /// Reported packed pixel size, not a validated byte extent.
    pub packed_pixels_size: u32,
    /// Reported width, at the getter's width.
    pub width: u32,
    /// Reported height, at the getter's width.
    pub height: u32,
    /// Uninterpreted dead-pixel mask.
    pub dead_pixel_mask: u32,
    /// Numeric platform identifier from the header.
    pub platform_id: u16,
    /// Reported stack depth.
    pub stack_depth: u16,
    /// Reported TXA figure of merit.
    pub txa_fom: u8,
    /// Reported bit depth, not a pixel-layout discriminator.
    pub bit_depth: u8,
    /// Reported pixel depth, independent of bit depth.
    pub pixel_depth: u8,
}

/// Unique StackedImage owner; intentionally neither Send nor Sync.
///
/// Open returns Attached. Explicit Enable transitions to Enabled and is
/// idempotent after success. Refusal/exception makes the native lifecycle Failed;
/// Enable cannot then be retried and capability operations fail.
///
/// Weak [`ChannelView`]s do not retain this owner or the provider library.
/// Admitted KeepAlive/CommsTest requests have independent native completion
/// claims and share Session admission limits, with family-local accounting.
/// Close/Drop never cancel admitted work. The native graph survives parent
/// closure until those claims are safe; uncertain deferred detach can retain it
/// permanently. A cleared public handle proves neither physical teardown nor
/// callback quiescence. The optional native listener copies headers only;
/// neither attachment path allocates or registers acquisition Buffers.
/// After an admitted Close retains the owner, only Close can use it again.
/// A rejection before admission (such as registered Buffers) does not change this.
///
/// ```compile_fail
/// fn send<T: Send>() {}
/// send::<ams_mel_ir::StackedChannel>();
/// ```
/// ```compile_fail
/// fn sync<T: Sync>() {}
/// sync::<ams_mel_ir::StackedChannel>();
/// ```
#[derive(Debug)]
pub struct StackedChannel {
    raw: *mut sys::AmsMelIrStacked,
    detach_only: bool,
    _not_send_sync: Rc<()>,
}

impl StackedChannel {
    /// Whether a native owner remains, not whether it is Enabled or operational.
    /// A logically closed owner retained for detach retry still returns true.
    pub fn is_open(&self) -> bool {
        !self.raw.is_null()
    }

    /// Explicitly enables the attached channel. With the opt-in listener,
    /// header delivery can begin during this call. No Buffers are registered here.
    ///
    /// # Errors
    /// Native refusal/exception marks the owner Failed and preserves its error
    /// category and diagnostic. Failed/closed lifecycle operations are refused.
    pub fn enable(&mut self) -> Result<(), Error> {
        let raw = self.live()?;
        call_with_diagnostic(|d, c, r| {
            // SAFETY: uniquely owned handle, serialized through &mut self.
            unsafe { sys::ams_mel_ir_stacked_enable(raw, d, c, r) }
        })
    }

    /// Copies the complete owned capability while Attached or Enabled.
    /// Zero layout/depth and existing unknown/reserved representations remain
    /// verbatim. The snapshot survives channel/Session closure and provider unload.
    ///
    /// # Errors
    /// Native lifecycle/query errors and shared snapshot conversion/cleanup
    /// errors retain their established categories. No partial snapshot is returned.
    pub fn capabilities(&mut self) -> Result<ChannelCapability, Error> {
        let raw = self.live()?;
        capability_snapshot(|out, d, c, r| {
            // SAFETY: live unique owner; helper owns the output and its cleanup.
            unsafe { sys::ams_mel_ir_stacked_get_capabilities(raw, out, d, c, r) }
        })
    }

    /// Creates an independent weak common Channel view without retaining this
    /// owner or its provider. Closing the view does not close this channel.
    ///
    /// # Errors
    /// A locally closed owner is ProviderFailed. Native allocation errors and
    /// malformed view output use the existing common-view error machinery.
    pub fn channel_view(&self) -> Result<ChannelView, Error> {
        let raw = self.live()?;
        channel_view_from(
            |out, d, c, r| {
                // SAFETY: source is borrowed only during creation, output starts null.
                unsafe { sys::ams_mel_ir_channel_from_stacked(raw, out, d, c, r) }
            },
            "Stacked",
        )
    }

    /// Receives the oldest copied header, without exposing pixels or Buffer
    /// ownership. Native publication follows successful Buffer return. Zero
    /// timeout polls; a positive timeout waits up to that many milliseconds.
    /// Queued headers can still be drained after Disable, but not after an
    /// admitted Close retains the owner for retry.
    ///
    /// # Errors
    /// Listener-free owners return [`ErrorKind::InvalidArgument`]. An empty
    /// queue before Enable or after Disable returns [`ErrorKind::StreamStopped`];
    /// an empty enabled queue returns [`ErrorKind::Timeout`] at the deadline.
    /// A closed or detach-only owner returns [`ErrorKind::ProviderFailed`].
    /// Native faults and malformed snapshots are errors, never partial headers.
    pub fn receive_header(&mut self, timeout_ms: u32) -> Result<StackFrameHeader, Error> {
        let raw = self.live()?;
        receive_header_with(
            |output, d, c, r| {
                // SAFETY: live unique channel, writable outputs, initially null snapshot slot.
                unsafe { sys::ams_mel_ir_stacked_receive_header(raw, timeout_ms, output, d, c, r) }
            },
            |header| {
                // SAFETY: the snapshot remains live for the whole copy.
                unsafe { copy_header(header) }
            },
            |output| {
                // SAFETY: the slot contains the uniquely transferred snapshot.
                unsafe { sys::ams_mel_ir_stack_header_close(output) }
            },
        )
    }

    /// Prevents new operations, then disables (only if Enable was attempted)
    /// and detaches, or defers cleanup until admitted requests release their claims.
    /// Disable is attempted at most once. Repeated completed Close is a no-op.
    ///
    /// # Errors
    /// Disable failure is reported even when detach succeeds and consumes the
    /// handle. Failed detach can retain the handle for an explicit Close retry;
    /// only that retained handle may be offered again. Native output, including
    /// consumption on error, is authoritative. Malformed release results disarm
    /// the Rust handle rather than retrying an owner whose release is uncertain.
    /// Drop makes one non-panicking
    /// best-effort attempt on any remaining handle, never on a consumed one.
    pub fn close(&mut self) -> Result<(), Error> {
        if self.raw.is_null() {
            return Ok(());
        }
        let result = close_with(&mut self.raw, |out, d, c, r| {
            // SAFETY: unique writable owner slot. Native either consumes it or
            // retains the same owner to allow explicit detach retry.
            unsafe { sys::ams_mel_ir_stacked_close(out, d, c, r) }
        });
        // The native legacy Buffer guard leaves the diagnostic empty. If
        // detach failed, the retained slot is only for a Close retry.
        if self.is_open() && result.as_ref().is_err_and(|e| e.diagnostic().is_some()) {
            self.detach_only = true;
        }
        result
    }

    /// Closes this attachment like [`Self::close`], reporting
    /// detach separately from cleanup. An immediate refusal or exception may
    /// permit an explicit Close retry; Disable is not repeated by that retry.
    /// A Buffer guard can reject Close without changing admission. Admitted
    /// requests can defer cleanup behind a live [`DetachObservation`], which
    /// neither retains the provider nor cancels work. Uncertainty disarms the
    /// owner, regardless of whether its native slot was cleared.
    ///
    /// # Errors
    /// Returns an error if result delivery or native output validation fails.
    /// Provider outcomes and Buffer rejection are reported in the snapshot.
    pub fn close_with_result(&mut self) -> Result<(DetachResult, DetachObservation), Error> {
        let (result, observation) = ir_detach::close_recorded_owner(
            &mut self.raw,
            ir_detach::TypedCloseFamily::Stacked,
            |owner, result, observation| {
                // SAFETY: unique writable owner slot; result is writable and
                // the writable observation slot is initially null.
                unsafe { sys::ams_mel_ir_stacked_close_with_result_v1(owner, result, observation) }
            },
        )?;
        if result.disposition == CloseDisposition::Retained {
            self.detach_only = true;
        }
        Ok((result, observation))
    }

    pub(super) fn live(&self) -> Result<*mut sys::AmsMelIrStacked, Error> {
        if self.raw.is_null() || self.detach_only {
            Err(Error::new(ErrorKind::ProviderFailed, CLOSED))
        } else {
            Ok(self.raw)
        }
    }
}

fn receive_header_with(
    receive: impl FnOnce(*mut *mut sys::AmsMelIrStackHeader, *mut c_char, usize, *mut usize) -> i32,
    copy: impl FnOnce(NonNull<sys::AmsMelIrStackHeader>) -> Result<StackFrameHeader, Error>,
    close: impl FnOnce(&mut *mut sys::AmsMelIrStackHeader) -> i32,
) -> Result<StackFrameHeader, Error> {
    // Take the one-shot cleanup before calling it, even on contradictory
    // closure output. Drop is only a fallback if conversion unwinds.
    struct Snapshot<F: FnOnce() -> Result<(), Error>>(Option<F>);
    impl<F: FnOnce() -> Result<(), Error>> Drop for Snapshot<F> {
        fn drop(&mut self) {
            if let Some(close) = self.0.take() {
                let _ = close();
            }
        }
    }

    let mut output = ptr::null_mut();
    let mut status = sys::AMS_MEL_INTERNAL_ERROR;
    let diagnostic = call_with_diagnostic(|d, c, r| {
        status = receive(&mut output, d, c, r);
        status
    });
    let handle = match (status, NonNull::new(output)) {
        (sys::AMS_MEL_OK, Some(handle)) => handle,
        (sys::AMS_MEL_OK, None) | (_, Some(_)) => {
            return Err(protocol("inconsistent Stacked header receive output"));
        }
        (_, None) => {
            diagnostic?;
            return Err(protocol("failed Stacked header receive returned no error"));
        }
    };
    let mut snapshot = Snapshot(Some(|| {
        let mut output = handle.as_ptr();
        if close(&mut output) != sys::AMS_MEL_OK || !output.is_null() {
            return Err(protocol("inconsistent Stacked header close output"));
        }
        Ok(())
    }));
    let header = diagnostic.and_then(|()| copy(handle));
    let closed = snapshot.0.take().expect("snapshot is armed")();
    header.and_then(|header| closed.map(|()| header))
}

/// Safety: `header` is a live native header snapshot throughout this call.
unsafe fn copy_header(
    header: NonNull<sys::AmsMelIrStackHeader>,
) -> Result<StackFrameHeader, Error> {
    // SAFETY: this C record contains only integers and raw pointers, all of
    // which accept zero. Seed invalid spans to reject an unwritten view.
    let mut raw: sys::AmsMelIrStackHeaderV1 = unsafe { mem::zeroed() };
    raw.capability_id.descriptive_label.size = usize::MAX;
    raw.activity_id.descriptive_label.size = usize::MAX;
    // SAFETY: live snapshot, writable view, spans valid until snapshot Close.
    let status = unsafe { sys::ams_mel_ir_stack_header_view(header.as_ptr(), &mut raw) };
    if status != sys::AMS_MEL_OK {
        return Err(error_from_status(status, None, None));
    }
    convert_header(&raw)
}

fn convert_header(raw: &sys::AmsMelIrStackHeaderV1) -> Result<StackFrameHeader, Error> {
    for span in [
        raw.capability_id.descriptive_label,
        raw.activity_id.descriptive_label,
    ] {
        if span.data.addr().checked_add(span.size).is_none() {
            return Err(protocol(
                "Stacked header label span wraps the address space",
            ));
        }
    }
    Ok(StackFrameHeader {
        capability_id: owned_uci_id(&raw.capability_id, "stack header capability_id.label")?,
        activity_id: owned_uci_id(&raw.activity_id, "stack header activity_id.label")?,
        stack_id: raw.stack_id,
        packed_pixels_size: raw.packed_pixels_size,
        width: raw.width,
        height: raw.height,
        dead_pixel_mask: raw.dead_pixel_mask,
        platform_id: raw.platform_id,
        stack_depth: raw.stack_depth,
        txa_fom: raw.txa_fom,
        bit_depth: raw.bit_depth,
        pixel_depth: raw.pixel_depth,
    })
}

impl Drop for StackedChannel {
    fn drop(&mut self) {
        if !self.raw.is_null() {
            best_effort_close(&mut self.raw);
        }
    }
}

fn close_with(
    raw: &mut *mut sys::AmsMelIrStacked,
    close: impl FnOnce(*mut *mut sys::AmsMelIrStacked, *mut c_char, usize, *mut usize) -> i32,
) -> Result<(), Error> {
    let original = mem::replace(raw, ptr::null_mut());
    let mut output = original;
    let mut status = sys::AMS_MEL_INTERNAL_ERROR;
    let result = call_with_diagnostic(|d, c, r| {
        status = close(&mut output, d, c, r);
        status
    });
    // Only the documented native detach-failure result proves that the exact
    // same owner is retained for retry. Every other uncertain result leaves the
    // Rust slot disarmed; it must not reach Drop/native Close a second time.
    if status == sys::AMS_MEL_PROVIDER_FAILED
        && output == original
        && result
            .as_ref()
            .is_err_and(|e| e.kind() == &ErrorKind::ProviderFailed)
    {
        *raw = output;
    }
    result?;
    if !output.is_null() {
        return Err(protocol(
            "Stacked close succeeded without releasing the owner",
        ));
    }
    Ok(())
}

fn best_effort_close(raw: &mut *mut sys::AmsMelIrStacked) {
    // SAFETY: only an owned native handle is passed. Null diagnostics are valid.
    // A retained owner is deliberately left intact, not freed or retried here.
    let _ = unsafe { sys::ams_mel_ir_stacked_close(raw, ptr::null_mut(), 0, ptr::null_mut()) };
}

fn open_with(
    config: &StackedConfig,
    open: impl FnOnce(
        &sys::AmsMelIrStackedConfigV1,
        *mut *mut sys::AmsMelIrStacked,
        *mut c_char,
        usize,
        *mut usize,
    ) -> i32,
    close: impl FnOnce(&mut *mut sys::AmsMelIrStacked),
) -> Result<StackedChannel, Error> {
    let config = sys::AmsMelIrStackedConfigV1 {
        channel_id: raw_uci_id(&config.channel_id),
        channel_type: sys::AMS_MEL_IR_CHANNEL_STACKED_IMAGE,
        platform_id: raw_uci_id(&config.platform_id),
        sensor_location: sys::AmsMelComponentLocationV1 {
            offset_x_m: config.sensor_location.offset_x_m(),
            offset_y_m: config.sensor_location.offset_y_m(),
            offset_z_m: config.sensor_location.offset_z_m(),
            key: string_view(config.sensor_location.key()),
            system_name: string_view(config.sensor_location.system_name()),
        },
    };
    let mut raw = ptr::null_mut();
    let result = call_with_diagnostic(|d, c, r| open(&config, &mut raw, d, c, r));
    if let Err(error) = result {
        if !raw.is_null() {
            close(&mut raw);
        }
        return Err(error);
    }
    if raw.is_null() {
        return Err(protocol("Stacked open succeeded without a channel owner"));
    }
    Ok(StackedChannel {
        raw,
        detach_only: false,
        _not_send_sync: Rc::new(()),
    })
}

#[cfg(test)]
mod tests;
