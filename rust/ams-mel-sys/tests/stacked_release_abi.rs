use ams_mel_sys::*;
use std::ffi::c_char;
use std::mem::{align_of, offset_of, size_of};
use std::path::Path;
use std::process::Command;

#[test]
fn stacked_release_observer_abi() {
    type O = AmsMelIrStackedReleaseObserver;
    type E = AmsMelIrStackedReleaseEventV1;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStacked,
        usize,
        *mut *mut O,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stacked_release_observer_open_v1;
    let _: unsafe extern "C" fn(*mut O, *mut E, *mut u64) -> AmsMelStatus =
        ams_mel_ir_stacked_release_observer_poll_v1;
    let _: unsafe extern "C" fn(*mut *mut O) -> AmsMelStatus =
        ams_mel_ir_stacked_release_observer_close_v1;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = std::env::temp_dir().join(format!(
        "ams-mel-stacked-release-sys-{}",
        std::process::id()
    ));
    assert!(Command::new("cc")
        .args([
            "-std=c11",
            "-pedantic-errors",
            "-Wall",
            "-Wextra",
            "-Werror"
        ])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/stacked_release_observer_layout_probe.c"))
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
            AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED as usize,
            AMS_MEL_IR_STACKED_RELEASE_HEADER_COPY_REJECTED as usize,
            AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL as usize,
            AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED as usize,
            AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER as usize,
            AMS_MEL_IR_STACKED_RELEASE_DEFERRED as usize,
            AMS_MEL_IR_STACKED_RELEASE_UNSAFE_ADMISSION as usize,
            AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED as usize,
        ]
    );
}
