//! Owned values and observer of `send(InstrumentationLevelCmd)`.
use super::*;

/// The two recording levels defined by the pinned IR MEL interface.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u32)]
pub enum InstrumentationPriority {
    /// Normal recording level.
    Normal = sys::AMS_MEL_IR_PRIORITY_NORMAL,
    /// Debug recording level.
    Debug = sys::AMS_MEL_IR_PRIORITY_DEBUG,
}

/// Owned input to the Instrumentation level overload.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct InstrumentationLevelCommand {
    /// Opaque upstream command identifier. All 32 bits are preserved.
    pub command_id: u32,
    /// Requested recording level.
    pub priority: InstrumentationPriority,
}

/// An owned copy of the four published InstrumentationReport fields.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct InstrumentationReport {
    /// Identifier returned by the provider, independent of the submitted ID.
    pub command_id: u32,
    /// Opaque upstream size value; the pinned interface specifies no units.
    pub size: u32,
    /// Signed nanoseconds from the provider; no epoch is implied.
    pub timestamp_ns: i64,
    /// Recording level returned by the provider.
    pub priority: InstrumentationPriority,
}

impl InstrumentationReport {
    // Also the conversion boundary for a future metadata receiver.
    pub(super) fn from_native(raw: sys::AmsMelIrInstrumentationReportV1) -> Result<Self, Error> {
        let priority = match raw.priority {
            sys::AMS_MEL_IR_PRIORITY_NORMAL => InstrumentationPriority::Normal,
            sys::AMS_MEL_IR_PRIORITY_DEBUG => InstrumentationPriority::Debug,
            _ => {
                return Err(protocol(
                    "native report returned an unknown Instrumentation priority",
                ))
            }
        };
        Ok(Self {
            command_id: raw.command_id,
            size: raw.size,
            timestamp_ns: raw.timestamp_ns,
            priority,
        })
    }
}

/// Cached, owned terminal outcome of an Instrumentation level request.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum InstrumentationResult {
    /// The provider returned a valid report.
    Completed {
        /// All returned fields, independent of the submitted command.
        report: InstrumentationReport,
    },
    /// The provider explicitly rejected the request through MEL ErrorOr.
    Rejected {
        /// Canonical Common MEL rejection code.
        code: MelErrorCode,
        /// Complete UTF-8 description from the adapter. Invalid upstream text
        /// (including embedded NUL) is replaced by a native diagnostic.
        description: String,
    },
}

/// Unique observer of the native Instrumentation level completion.
///
/// It borrows neither the command nor either public parent owner. Timeout,
/// observer Close and Drop do not cancel provider work.
///
/// ```compile_fail,E0277
/// fn require_send<T: Send>() {}
/// require_send::<ams_mel_ir::InstrumentationRequest>();
/// ```
/// ```compile_fail,E0277
/// fn require_sync<T: Sync>() {}
/// require_sync::<ams_mel_ir::InstrumentationRequest>();
/// ```
/// ```compile_fail,E0277
/// fn require_clone<T: Clone>() {}
/// require_clone::<ams_mel_ir::InstrumentationRequest>();
/// ```
/// ```compile_fail,E0277
/// fn require_copy<T: Copy>() {}
/// require_copy::<ams_mel_ir::InstrumentationRequest>();
/// ```
#[derive(Debug)]
pub struct InstrumentationRequest {
    raw: *mut sys::AmsMelIrInstrumentationRequest,
    _not_send_sync: PhantomData<Rc<()>>,
}

impl InstrumentationChannel {
    /// Submits exactly one level command on an explicitly Enabled channel.
    ///
    /// This does not enable the channel, register metadata, or retry the send.
    /// The returned observer owns no borrow of the channel or command.
    ///
    /// # Errors
    /// Native lifecycle and shared per-Session admission checks apply. Provider
    /// exceptions and preparation/worker failures retain their native category.
    /// An error does not guarantee that the provider was never entered.
    pub fn submit_level(
        &mut self,
        command: &InstrumentationLevelCommand,
    ) -> Result<InstrumentationRequest, Error> {
        let raw = self.live()?;
        submit_with(
            command,
            |command, out, d, c, r| {
                // SAFETY: unique live channel, complete command storage for the
                // call, and valid diagnostic and initially null owner slots.
                unsafe { sys::ams_mel_ir_instrumentation_submit_level(raw, command, out, d, c, r) }
            },
            best_effort_close_request,
        )
    }
}

impl InstrumentationRequest {
    /// Waits up to `timeout_ms` milliseconds; zero polls. Terminal outcomes are
    /// cached and repeatable without dispatch. Long terminal diagnostics use
    /// one zero-timeout cached re-read, never another submission.
    ///
    /// # Errors
    /// [`ErrorKind::Timeout`] leaves the observer usable. Native provider,
    /// deferred cleanup and internal errors remain distinct from MEL rejection.
    /// Malformed bridge output or diagnostic text returns an error, not a
    /// partial report.
    pub fn wait(&mut self, timeout_ms: u32) -> Result<InstrumentationResult, Error> {
        let raw = self.raw;
        wait_with(timeout_ms, |timeout, result, d, c, r| {
            // SAFETY: unique live observer; Close cannot race this call. All
            // outputs are writable for the advertised sizes.
            unsafe { sys::ams_mel_ir_instrumentation_request_wait(raw, timeout, result, d, c, r) }
        })
    }

    /// Consumes the observer without cancelling the native request.
    ///
    /// # Errors
    /// A native release error or contradictory output is reported. Release is
    /// attempted at most once and is not replayed by Drop.
    pub fn close(mut self) -> Result<(), Error> {
        self.close_with(|out, d, c, r| {
            // SAFETY: the unique observer was moved into a writable slot. No
            // Wait or Drop can race or re-use the original observer.
            unsafe { sys::ams_mel_ir_instrumentation_request_close(out, d, c, r) }
        })
    }

    fn close_with(
        &mut self,
        close: impl FnOnce(
            *mut *mut sys::AmsMelIrInstrumentationRequest,
            *mut c_char,
            usize,
            *mut usize,
        ) -> i32,
    ) -> Result<(), Error> {
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        call_with_diagnostic(|d, c, r| close(&mut raw, d, c, r))?;
        if !raw.is_null() {
            return Err(protocol(
                "Instrumentation request close succeeded without releasing the observer",
            ));
        }
        Ok(())
    }
}

impl Drop for InstrumentationRequest {
    fn drop(&mut self) {
        best_effort_close_request(mem::replace(&mut self.raw, ptr::null_mut()));
    }
}

fn best_effort_close_request(mut raw: *mut sys::AmsMelIrInstrumentationRequest) {
    if !raw.is_null() {
        // SAFETY: only called for a unique observer disarmed in the Rust owner.
        // Null diagnostic storage is supported. No retry on refusal.
        let _ = unsafe {
            sys::ams_mel_ir_instrumentation_request_close(
                &mut raw,
                ptr::null_mut(),
                0,
                ptr::null_mut(),
            )
        };
    }
}

fn submit_with(
    command: &InstrumentationLevelCommand,
    submit: impl FnOnce(
        &sys::AmsMelIrInstrumentationLevelCommandV1,
        *mut *mut sys::AmsMelIrInstrumentationRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> i32,
    cleanup: impl FnOnce(*mut sys::AmsMelIrInstrumentationRequest),
) -> Result<InstrumentationRequest, Error> {
    let command = sys::AmsMelIrInstrumentationLevelCommandV1 {
        command_id: command.command_id,
        priority: command.priority as u32,
    };
    let mut owner = InstrumentationRequest {
        raw: ptr::null_mut(),
        _not_send_sync: PhantomData,
    };
    if let Err(error) = call_with_diagnostic(|d, c, r| submit(&command, &mut owner.raw, d, c, r)) {
        if !owner.raw.is_null() {
            cleanup(mem::replace(&mut owner.raw, ptr::null_mut()));
        }
        return Err(error);
    }
    if owner.raw.is_null() {
        return Err(protocol(
            "Instrumentation submission succeeded without a request observer",
        ));
    }
    Ok(owner)
}

type NativeResult = sys::AmsMelIrInstrumentationResultV1;

fn wait_with(
    timeout_ms: u32,
    mut wait: impl FnMut(u32, &mut NativeResult, *mut c_char, usize, &mut usize) -> i32,
) -> Result<InstrumentationResult, Error> {
    let mut result = NativeResult::default();
    let mut diagnostic = [u8::MAX; WAIT_DIAGNOSTIC_CAPACITY];
    let mut required = 0;
    let status = wait(
        timeout_ms,
        &mut result,
        diagnostic.as_mut_ptr().cast(),
        diagnostic.len(),
        &mut required,
    );
    if required == 0 || required > isize::MAX as usize {
        return Err(protocol("native wait returned an invalid diagnostic size"));
    }
    if status == sys::AMS_MEL_OK {
        if required != 1 || diagnostic[0] != 0 {
            return Err(protocol("successful native wait returned a diagnostic"));
        }
        if result.error_code != sys::AMS_MEL_ERROR_NONE {
            return Err(protocol("successful native wait returned an error code"));
        }
        return Ok(InstrumentationResult::Completed {
            report: InstrumentationReport::from_native(result.report)?,
        });
    }

    let code = if status == sys::AMS_MEL_COMMAND_REJECTED {
        match mel_error_code(result.error_code) {
            MelErrorCode::Unknown(_) => {
                return Err(protocol(
                    "native wait returned an unknown MEL rejection code",
                ))
            }
            code => Some(code),
        }
    } else {
        None
    };

    let message = if required <= diagnostic.len() {
        let bytes = c_buffer_payload(&diagnostic[..required], "diagnostic")?;
        let mut owned = reserve_owned(bytes.len(), "wait diagnostic")?;
        owned.extend_from_slice(bytes);
        String::from_utf8(owned).map_err(|_| invalid_c_buffer_utf8("diagnostic"))?
    } else if status == sys::AMS_MEL_TIMEOUT {
        // Only terminal output is cached; do not turn a timeout into a retry.
        return Err(error_from_status(status, None, Some(required)));
    } else {
        let mut complete = reserve_owned(required, "complete wait diagnostic")?;
        complete.resize(required, u8::MAX);
        let mut retry = NativeResult::default();
        let mut retry_required = 0;
        let retry_status = wait(
            0,
            &mut retry,
            complete.as_mut_ptr().cast(),
            complete.len(),
            &mut retry_required,
        );
        if retry_status != status
            || retry_required != required
            || result_fields(&retry) != result_fields(&result)
        {
            return Err(protocol(
                "native terminal wait changed during diagnostic retry",
            ));
        }
        let payload_len = c_buffer_payload(&complete, "diagnostic")?.len();
        complete.truncate(payload_len);
        String::from_utf8(complete).map_err(|_| invalid_c_buffer_utf8("diagnostic"))?
    };

    if let Some(code) = code {
        Ok(InstrumentationResult::Rejected {
            code,
            description: message,
        })
    } else {
        Err(error_from_status(status, Some(message), Some(required)))
    }
}

// Compares every logical field, never the C layout's padding.
fn result_fields(result: &NativeResult) -> (u32, u32, i64, u32, u32) {
    let report = &result.report;
    (
        report.command_id,
        report.size,
        report.timestamp_ns,
        report.priority,
        result.error_code,
    )
}

#[cfg(test)]
mod tests;
