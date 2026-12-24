use ams_mel_sys::*;
use std::mem::{align_of, offset_of, size_of};
use std::path::Path;
use std::process::Command;

#[test]
fn frame_storage_bounds_abi() {
    type Bounds = AmsMelIrFrameStorageBoundsV1;
    let _: unsafe extern "C" fn(*const AmsMelIrFrameSnapshot, *mut Bounds) -> AmsMelStatus =
        ams_mel_ir_frame_snapshot_storage_bounds_v1;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        std::env::temp_dir().join(format!("ams-mel-bounds-layout-{}", std::process::id()));
    assert!(Command::new("cc")
        .args([
            "-std=c11",
            "-pedantic-errors",
            "-Wall",
            "-Wextra",
            "-Werror"
        ])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/frame_storage_bounds_layout_probe.c"))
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
            size_of::<Bounds>(),
            align_of::<Bounds>(),
            offset_of!(Bounds, allocation_bytes),
            offset_of!(Bounds, buffer_capacity_bytes),
            offset_of!(Bounds, buffer_offset_bytes),
            offset_of!(Bounds, image_offset_bytes),
            offset_of!(Bounds, image_bytes),
        ]
    );
}
