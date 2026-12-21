use ams_mel_sys::*;
use std::ffi::c_char;
use std::mem::{align_of, offset_of, size_of};
use std::path::Path;
use std::process::Command;

#[test]
fn automatic_release_observer_abi() {
    type O = AmsMelIrImageReleaseObserver;
    type E = AmsMelIrImageReleaseEventV1;
    let _: unsafe extern "C" fn(*mut AmsMelIrStream, usize, *mut *mut O) -> AmsMelStatus =
        ams_mel_ir_image_release_observer_open_v1;
    let _: unsafe extern "C" fn(*mut O, *mut E, *mut u64) -> AmsMelStatus =
        ams_mel_ir_image_release_observer_poll_v1;
    let _: unsafe extern "C" fn(*mut *mut O) -> AmsMelStatus =
        ams_mel_ir_image_release_observer_close_v1;
    let _: unsafe extern "C" fn(*mut *mut AmsMelIrFrameSnapshot, u32) -> AmsMelStatus =
        ams_mel_ir_frame_snapshot_return_v1;
    let _: unsafe extern "C" fn(*mut *mut AmsMelIrImageCheckoutLease) -> AmsMelStatus =
        ams_mel_ir_image_checkout_lease_finalize_v1;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        std::env::temp_dir().join(format!("ams-mel-image-release-sys-{}", std::process::id()));
    assert!(Command::new("cc")
        .args([
            "-std=c11",
            "-pedantic-errors",
            "-Wall",
            "-Wextra",
            "-Werror"
        ])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/image_release_observer_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    std::fs::remove_file(executable).unwrap();
    assert!(output.status.success());
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    assert_eq!(
        actual,
        [
            size_of::<E>(),
            align_of::<E>(),
            offset_of!(E, reason),
            offset_of!(E, attempted),
            offset_of!(E, result),
            AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY as usize,
            AMS_MEL_IR_IMAGE_RELEASE_SNAPSHOT_CLEANUP as usize,
            AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED as usize,
            AMS_MEL_IR_IMAGE_RELEASE_MALFORMED as usize,
            AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW as usize,
            AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED as usize,
            AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN as usize,
            AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED as usize
        ]
    );
}

#[test]
fn checkout_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        usize,
        usize,
        *mut *mut AmsMelIrImageCheckout,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_checkout_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrImageCheckout,
        u32,
        *mut *mut AmsMelIrImageCheckoutLease,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_checkout_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrImageCheckout,
        *mut AmsMelIrImageCheckoutCountersV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_checkout_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrImageCheckout,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_checkout_close;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrImageCheckoutLease,
        *mut u32,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_checkout_lease_close;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        std::env::temp_dir().join(format!("ams-mel-checkout-sys-{}", std::process::id()));
    assert!(Command::new("cc")
        .args([
            "-std=c11",
            "-pedantic-errors",
            "-Wall",
            "-Wextra",
            "-Werror"
        ])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/checkout_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    std::fs::remove_file(executable).unwrap();
    assert!(output.status.success());
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    type S = AmsMelIrImageCheckoutCountersV1;
    assert_eq!(
        actual,
        vec![
            size_of::<S>(),
            align_of::<S>(),
            offset_of!(S, callbacks_received),
            offset_of!(S, checkouts_accepted),
            offset_of!(S, queue_overflow),
            offset_of!(S, callbacks_rejected),
            offset_of!(S, releases_succeeded),
            offset_of!(S, releases_uncertain)
        ]
    );
}

#[test]
fn release_result_abi() {
    type R = AmsMelIrReleaseResultV1;
    type Close<T> =
        unsafe extern "C" fn(*mut *mut T, *mut R, *mut c_char, usize, *mut usize) -> AmsMelStatus;
    let _: Close<AmsMelIrImageCheckoutLease> = ams_mel_ir_image_checkout_lease_close_v1;
    let _: Close<AmsMelIrFrameSnapshot> = ams_mel_ir_frame_snapshot_close_v1;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        std::env::temp_dir().join(format!("ams-mel-release-result-sys-{}", std::process::id()));
    assert!(Command::new("cc")
        .args([
            "-std=c11",
            "-pedantic-errors",
            "-Wall",
            "-Wextra",
            "-Werror"
        ])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/release_result_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    std::fs::remove_file(executable).unwrap();
    assert!(output.status.success());
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    assert_eq!(
        actual,
        [
            size_of::<R>(),
            align_of::<R>(),
            offset_of!(R, release_kind),
            offset_of!(R, has_provider_return),
            offset_of!(R, provider_return),
            offset_of!(R, image_cleanup),
            AMS_MEL_IR_RELEASE_NO_OPERATION as usize,
            AMS_MEL_IR_RELEASE_SUCCEEDED as usize,
            AMS_MEL_IR_RELEASE_REFUSED as usize,
            AMS_MEL_IR_RELEASE_EXCEPTION as usize,
            AMS_MEL_IR_RELEASE_UNCERTAIN as usize,
            AMS_MEL_IR_RELEASE_CLEANUP_NOT_OBSERVED as usize,
            AMS_MEL_IR_RELEASE_CLEANUP_DEFERRED as usize,
            AMS_MEL_IR_RELEASE_CLEANUP_SUCCEEDED as usize,
            AMS_MEL_IR_RELEASE_CLEANUP_FAILED as usize,
        ]
    );
}
