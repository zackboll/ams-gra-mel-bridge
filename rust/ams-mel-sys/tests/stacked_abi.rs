use ams_mel_sys::*;
use std::mem::{align_of, offset_of, size_of};
use std::path::Path;
use std::process::Command;

#[test]
fn detach_result_abi() {
    type R = AmsMelIrDetachResultV1;
    type O = AmsMelIrDetachObservation;
    let _: unsafe extern "C" fn(*mut *mut AmsMelIrStacked, *mut R, *mut *mut O) -> AmsMelStatus =
        ams_mel_ir_stacked_close_with_result_v1;
    let _: unsafe extern "C" fn(*const O, u32, *mut R) -> AmsMelStatus =
        ams_mel_ir_detach_observation_read_v1;
    let _: unsafe extern "C" fn(*mut *mut O) -> AmsMelStatus =
        ams_mel_ir_detach_observation_close_v1;
    let _: unsafe extern "C" fn(*mut *mut AmsMelIrC2, *mut R, *mut *mut O) -> AmsMelStatus =
        ams_mel_ir_c2_close_with_result_v1;
    let _: unsafe extern "C" fn(*mut *mut AmsMelIrHealth, *mut R, *mut *mut O) -> AmsMelStatus =
        ams_mel_ir_health_close_with_result_v1;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrInstrumentation,
        *mut R,
        *mut *mut O,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_close_with_result_v1;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrScheduling,
        *mut AmsMelIrDetachResultV1,
        *mut *mut AmsMelIrDetachObservation,
    ) -> AmsMelStatus = ams_mel_ir_scheduling_close_with_result_v1;
    let _: unsafe extern "C" fn(*mut *mut AmsMelIrTrack, *mut R, *mut *mut O) -> AmsMelStatus =
        ams_mel_ir_track_close_with_result_v1;
    let _: unsafe extern "C" fn(*mut *mut AmsMelIrStream, *mut R, *mut *mut O) -> AmsMelStatus =
        ams_mel_ir_stream_close_with_result_v1;
    let _: unsafe extern "C" fn(*mut AmsMelIrStream, *mut R, *mut *mut O) -> AmsMelStatus =
        ams_mel_ir_stream_stop_with_result_v1;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let exe = std::env::temp_dir().join(format!("ams-mel-detach-layout-{}", std::process::id()));
    assert!(
        Command::new(std::env::var("CC").unwrap_or_else(|_| "cc".into()))
            .args([
                "-std=c11",
                "-pedantic-errors",
                "-Wall",
                "-Wextra",
                "-Werror"
            ])
            .arg(format!("-I{}", root.join("native/include").display()))
            .arg(root.join("native/tests/detach_result_layout_probe.c"))
            .arg("-o")
            .arg(&exe)
            .status()
            .unwrap()
            .success()
    );
    let output = Command::new(&exe).output().unwrap();
    std::fs::remove_file(exe).unwrap();
    assert!(output.status.success());
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|n| n.parse().unwrap())
        .collect();
    assert_eq!(
        actual,
        [
            size_of::<R>(),
            align_of::<R>(),
            offset_of!(R, owner_disposition),
            offset_of!(R, detach_state),
            offset_of!(R, provider_return),
            offset_of!(R, cleanup_state),
            offset_of!(R, disable_failed)
        ]
    );
}

#[test]
fn stack_listener_abi() {
    type H = AmsMelIrStackHeader;
    type S = AmsMelIrStackHeaderV1;
    type Text = *mut std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *const AmsMelIrStackedConfigV1,
        usize,
        *mut *mut AmsMelIrStacked,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stacked_open_listener;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStacked,
        u32,
        *mut *mut H,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stacked_receive_header;
    let _: unsafe extern "C" fn(*const H, *mut S) -> AmsMelStatus = ams_mel_ir_stack_header_view;
    let _: unsafe extern "C" fn(*mut *mut H) -> AmsMelStatus = ams_mel_ir_stack_header_close;

    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        std::env::temp_dir().join(format!("ams-mel-stack-layout-{}", std::process::id()));
    assert!(
        Command::new(std::env::var("CC").unwrap_or_else(|_| "cc".into()))
            .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
            .arg(format!("-I{}", root.join("native/include").display()))
            .arg(root.join("native/tests/stack_listener_layout_probe.c"))
            .arg("-o")
            .arg(&executable)
            .status()
            .unwrap()
            .success()
    );
    let output = Command::new(&executable).output().unwrap();
    std::fs::remove_file(executable).unwrap();
    assert!(output.status.success());
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|n| n.parse().unwrap())
        .collect();
    assert_eq!(
        actual,
        [
            size_of::<S>(),
            align_of::<S>(),
            offset_of!(S, capability_id),
            offset_of!(S, activity_id),
            offset_of!(S, stack_id),
            offset_of!(S, packed_pixels_size),
            offset_of!(S, width),
            offset_of!(S, height),
            offset_of!(S, dead_pixel_mask),
            offset_of!(S, platform_id),
            offset_of!(S, stack_depth),
            offset_of!(S, txa_fom),
            offset_of!(S, bit_depth),
            offset_of!(S, pixel_depth),
        ]
    );
}

/// IRMEL-ADA-016: private raw StackedChannel foundation mirror only; exact
/// signatures and every layout value compared with the compiled C11 probe.
#[test]
fn stacked_abi() {
    type Text = *mut std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *const AmsMelIrStackedConfigV1,
        *mut *mut AmsMelIrStacked,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stacked_open;
    let _: unsafe extern "C" fn(*mut AmsMelIrStacked, Text, usize, *mut usize) -> AmsMelStatus =
        ams_mel_ir_stacked_enable;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStacked,
        *mut *mut AmsMelIrChannelCapability,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stacked_get_capabilities;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrStacked,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stacked_close;
    let _: unsafe extern "C" fn(
        *const AmsMelIrStacked,
        *mut *mut AmsMelIrChannel,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_from_stacked;
    assert_eq!(AMS_MEL_IR_CHANNEL_STACKED_IMAGE, 6);

    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        std::env::temp_dir().join(format!("ams-mel-stacked-sys-{}", std::process::id()));
    assert!(
        Command::new(std::env::var("CC").unwrap_or_else(|_| "cc".into()))
            .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
            .arg(format!("-I{}", root.join("native/include").display()))
            .arg(root.join("native/tests/stacked_layout_probe.c"))
            .arg("-o")
            .arg(&executable)
            .status()
            .unwrap()
            .success()
    );
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    type S = AmsMelIrStackedConfigV1;
    assert_eq!(
        actual,
        vec![
            size_of::<S>(),
            align_of::<S>(),
            offset_of!(S, channel_id),
            offset_of!(S, channel_type),
            offset_of!(S, platform_id),
            offset_of!(S, sensor_location),
            size_of::<*mut AmsMelIrStacked>(),
            AMS_MEL_IR_CHANNEL_STACKED_IMAGE as usize,
        ]
    );
    // Same convention as the Track configuration it mirrors.
    assert_eq!(size_of::<S>(), size_of::<AmsMelIrTrackConfigV1>());
}
