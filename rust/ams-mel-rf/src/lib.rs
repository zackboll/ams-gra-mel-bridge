//! Safe RF MEL Admin and DataMEL provider bindings.
//!
//! RF Admin and DataMEL own independent native objects; they are distinct from
//! the IR Session. Native command acceptance is not proof of physical execution.
//! RFMFAInfo snapshots are Rust-owned. This crate does not implement RF C2,
//! ProductRx, Virtual Aperture, Job, transmit, waveform or DSP APIs.

#[doc(inline)]
pub use ams_mel_common::RfMfaState;
pub use ams_mel_common::{Error, ErrorKind, ProviderVersion};

mod rf_admin;
mod rf_data;
mod transport;

pub use rf_admin::RfAdmin;
pub use rf_data::{RfData, RfFaceInfo, RfFrequencyRange, RfJobDataFormat, RfMfaInfo};

/// Establish the final shutdown fence for all RF and IR owners of this facade.
///
/// Close provider-backed owners and stop application work before exiting normally.
/// This does not cancel requests or force unload. Zero polls; even on timeout,
/// new provider opens are permanently refused. Timeout is retryable but can
/// persist indefinitely when a provider is retained. Success means the facade's
/// loader releases and completion thread joins are complete. Do not call from
/// a provider callback or `Drop`.
pub fn shutdown(timeout_ms: u32) -> Result<(), Error> {
    call_with_diagnostic(|diagnostic, capacity, required| {
        // SAFETY: This operation needs no handle; the helper owns the diagnostic.
        unsafe { ams_mel_sys::ams_mel_shutdown(timeout_ms, diagnostic, capacity, required) }
    })
}

pub(crate) use transport::{
    c_path, c_string, call_with_diagnostic, checked_bool, checked_span, copy_mapped,
    owned_u32_mapped, protocol, query_provider_version,
};
