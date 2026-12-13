//! Private one-attempt release guard for native metadata and event owners.

use crate::{call_with_diagnostic, protocol, Error};
use std::{ffi::c_char, mem, ptr};

pub(crate) type Release<T> =
    unsafe extern "C" fn(*mut *mut T, *mut c_char, usize, *mut usize) -> i32;

pub(crate) struct Owned<T> {
    pub(crate) raw: *mut T,
    pub(crate) release: Release<T>,
}

impl<T> Owned<T> {
    pub(crate) fn empty(release: Release<T>) -> Self {
        Self {
            raw: ptr::null_mut(),
            release,
        }
    }

    pub(crate) fn is_open(&self) -> bool {
        !self.raw.is_null()
    }

    /// Disarm before native entry; never replay an uncertain release.
    pub(crate) fn release(&mut self, family: &str) -> Result<(), Error> {
        let mut raw = mem::replace(&mut self.raw, ptr::null_mut());
        if raw.is_null() {
            return Ok(());
        }
        call_with_diagnostic(|d, c, r| {
            // SAFETY: this guard uniquely owned `raw`; it is never offered again.
            unsafe { (self.release)(&mut raw, d, c, r) }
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
            // SAFETY: unique handle; releases accept null diagnostic outputs.
            // Best effort without allocation or replay.
            let _ = unsafe { (self.release)(&mut raw, ptr::null_mut(), 0, ptr::null_mut()) };
        }
    }
}
