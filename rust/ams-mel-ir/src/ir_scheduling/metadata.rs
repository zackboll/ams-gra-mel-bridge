//! Private ownership pattern shared by Scheduling-specific metadata streams.
//!
//! Each upstream `SchedulingChannel::registerMetadataCallback` overload has a
//! native owner, an event owner and an immutable event view. This module keeps
//! the unsafe protocol in one place so each family only supplies its raw
//! operations and a complete copy into owned Rust values:
//!
//! - [`open_owned`] calls a side-effecting native Open exactly once with a
//!   null owner slot and an out-of-domain registration sentinel. It publishes
//!   an owner only when the status, Return and owner agree on success.
//! - [`receive_owned`] guards any returned event immediately, validates its
//!   view, copies it, then releases the event exactly once.
//! - [`Owned`] forgets its handle before release, so an uncertain release is
//!   never repeated by a later Close or Drop.
//!
//! Native code owns callbacks, the bounded FIFO, counters and provider
//! retention. No Rust callback, worker, queue or executor exists here.
use super::*;

/// Native release operation for a uniquely owned handle.
pub(super) type Release<T> =
    unsafe extern "C" fn(*mut *mut T, *mut c_char, usize, *mut usize) -> i32;

/// Native view operation for an event owner.
pub(super) type View<E, V> =
    unsafe extern "C" fn(*const E, *mut *const V, *mut c_char, usize, *mut usize) -> i32;

/// Registration output value written before native Open. Every published
/// `ams_mel_ir_return_t` is below it, so an unchanged slot means "no Return".
pub(super) const REGISTRATION_UNPUBLISHED: u32 = u32::MAX;

/// Unique guard for one native handle.
pub(super) struct Owned<T> {
    pub(super) raw: *mut T,
    pub(super) release: Release<T>,
}

impl<T> Owned<T> {
    pub(super) fn empty(release: Release<T>) -> Self {
        Self {
            raw: ptr::null_mut(),
            release,
        }
    }

    pub(super) fn is_open(&self) -> bool {
        !self.raw.is_null()
    }

    /// One explicit release attempt. The handle is cleared *before* native
    /// entry, so no failure, malformed diagnostic or uncleared output can
    /// cause a second release by Close or Drop. Succeeds without native entry
    /// when already released.
    pub(super) fn release(&mut self, family: &str) -> Result<(), Error> {
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        if raw.is_null() {
            return Ok(());
        }
        let release = self.release;
        call_with_diagnostic(|d, c, r| {
            // SAFETY: this guard uniquely owned `raw`; it is never offered again.
            unsafe { release(&mut raw, d, c, r) }
        })?;
        if !raw.is_null() {
            return Err(protocol(&format!(
                "{family} release succeeded without clearing its handle"
            )));
        }
        Ok(())
    }
}

impl<T> Drop for Owned<T> {
    fn drop(&mut self) {
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        if !raw.is_null() {
            // SAFETY: unique handle; null diagnostics are supported by every
            // release operation. Allocation-free, non-panicking, never retried.
            let _ = unsafe { (self.release)(&mut raw, ptr::null_mut(), 0, ptr::null_mut()) };
        }
    }
}

/// Raw event operations for one metadata family.
pub(super) struct EventOps<E, V> {
    pub(super) view: View<E, V>,
    pub(super) release: Release<E>,
}

/// Failed Open: the native/safe-layer error and the provider Return are kept
/// separately. Each family wraps this in its own public error type.
pub(super) struct OpenFailure {
    pub(super) error: Error,
    pub(super) registration: Option<CommandReturn>,
}

/// Recognized published Return, or `None` for an unchanged or unknown slot.
/// Diagnostic text is never consulted.
pub(super) fn published_registration(value: u32) -> Option<CommandReturn> {
    if value == REGISTRATION_UNPUBLISHED {
        None
    } else {
        command_return(value).ok()
    }
}

/// Validates the capacity locally, then calls native Open exactly once.
pub(super) fn open_owned<T>(
    family: &str,
    queue_capacity: usize,
    release: Release<T>,
    open: impl FnOnce(*mut *mut T, *mut u32, *mut c_char, usize, *mut usize) -> i32,
) -> Result<Owned<T>, OpenFailure> {
    if queue_capacity == 0 {
        return Err(OpenFailure {
            error: Error::new(
                ErrorKind::InvalidArgument,
                format!("{family} queue capacity must be positive"),
            ),
            registration: None,
        });
    }
    // Guards even an owner unexpectedly published with a failure: Drop makes
    // one best-effort release, after which the primary error is returned.
    let mut owner = Owned::empty(release);
    let mut registration = REGISTRATION_UNPUBLISHED;
    let result = call_with_diagnostic(|d, c, r| open(&mut owner.raw, &mut registration, d, c, r));
    let registration = published_registration(registration);
    if let Err(error) = result {
        return Err(OpenFailure {
            error,
            registration,
        });
    }
    if registration != Some(CommandReturn::Success) || owner.raw.is_null() {
        return Err(OpenFailure {
            error: protocol(&format!(
                "{family} Open succeeded with an inconsistent owner or registration"
            )),
            registration,
        });
    }
    Ok(owner)
}

/// One native Receive, then view validation, a complete copy, and exactly one
/// event release before any value is returned.
pub(super) fn receive_owned<E, V, R>(
    family: &str,
    ops: &EventOps<E, V>,
    receive: impl FnOnce(*mut *mut E, *mut c_char, usize, *mut usize) -> i32,
    copy: impl FnOnce(&V) -> Result<R, Error>,
) -> Result<R, Error> {
    // The guard owns the output slot from the start, so any event published
    // with an error, contradictory status or malformed diagnostic gets one
    // cleanup while the primary error is preserved.
    let mut event = Owned::empty(ops.release);
    call_with_diagnostic(|d, c, r| receive(&mut event.raw, d, c, r))?;
    if event.raw.is_null() {
        return Err(protocol(&format!(
            "{family} Receive succeeded without an event"
        )));
    }
    let raw = event.raw;
    let mut view = ptr::null();
    call_with_diagnostic(|d, c, r| {
        // SAFETY: the guard keeps the event alive; the view slot is writable.
        unsafe { (ops.view)(raw, &mut view, d, c, r) }
    })?;
    // SAFETY: facade provenance; null and misaligned views are rejected first.
    // The record is read only while the event guard still owns its storage.
    let record = unsafe { checked_span(view, 1, &format!("{family} event view"))? };
    let value = copy(&record[0])?;
    event.release(family)?;
    Ok(value)
}

/// One native counter snapshot. A failed call publishes nothing.
pub(super) fn counters_with(
    get: impl FnOnce(*mut sys::AmsMelIrC2MetadataCountersV1, *mut c_char, usize, *mut usize) -> i32,
) -> Result<sys::AmsMelIrC2MetadataCountersV1, Error> {
    let mut counters = sys::AmsMelIrC2MetadataCountersV1::default();
    call_with_diagnostic(|d, c, r| get(&mut counters, d, c, r))?;
    Ok(counters)
}
