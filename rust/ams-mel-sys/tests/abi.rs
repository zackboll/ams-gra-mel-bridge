use std::env;
use std::mem::{align_of, offset_of, size_of};
use std::path::{Path, PathBuf};
use std::process::Command;

use ams_mel_sys::*;

#[test]
fn acquisition_signatures_and_layout() {
    use std::ffi::c_char;
    assert_eq!(size_of::<AmsMelIrAcquisitionV1>(), 16);
    assert_eq!(offset_of!(AmsMelIrAcquisitionV1, alignment), 12);
    assert_eq!(offset_of!(AmsMelIrRepresentationV1, row_pitch_bytes), 16);
    assert_eq!(
        size_of::<AmsMelIrRepresentationV1>(),
        16 + size_of::<usize>()
    );
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *const AmsMelIrStreamConfigV1,
        *const AmsMelIrAcquisitionV1,
        *mut *mut AmsMelIrStream,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stream_open_v2;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        u32,
        *mut *mut AmsMelIrFrameSnapshot,
        *mut AmsMelIrRepresentationV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stream_receive_snapshot_v2;
}

#[test]
fn lf_status_signatures_and_layout() {
    use std::ffi::c_char;
    assert_eq!(size_of::<AmsMelIrLfStatusV1>(), 32);
    assert_eq!(align_of::<AmsMelIrLfStatusV1>(), 8);
    assert_eq!(offset_of!(AmsMelIrLfStatusV1, lf_id), 16);
    assert_eq!(offset_of!(AmsMelIrLfStatusV1, status), 20);
    assert_eq!(offset_of!(AmsMelIrLfStatusV1, fault), 24);
    let _: unsafe extern "C" fn(
        *mut AmsMelIrHealth,
        usize,
        *mut *mut AmsMelIrLfStatusMetadata,
        *mut AmsMelIrReturn,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_health_lf_status_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrLfStatusMetadata,
        u32,
        *mut *mut AmsMelIrLfStatusEvent,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_lf_status_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrLfStatusMetadata,
        *mut AmsMelIrC2MetadataCountersV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_lf_status_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrLfStatusMetadata,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_lf_status_close;
    let _: unsafe extern "C" fn(
        *const AmsMelIrLfStatusEvent,
        *mut *const AmsMelIrLfStatusV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_lf_status_event_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrLfStatusEvent,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_lf_status_event_close;
}

#[test]
fn los3d_signatures_and_layout() {
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        usize,
        *mut *mut AmsMelIrLos3d,
        *mut AmsMelIrReturn,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_los3d_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStacked,
        usize,
        *mut *mut AmsMelIrLos3d,
        *mut AmsMelIrReturn,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stacked_los3d_open;
    let _: unsafe extern "C" fn(
        *const AmsMelIrLos3d,
        u32,
        *mut AmsMelIrLos3dV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_los3d_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrLos3d,
        *mut AmsMelIrC2MetadataCountersV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_los3d_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrLos3d,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_los3d_close;
    assert_eq!(size_of::<AmsMelIrLos3dV1>(), 152);
    assert_eq!(offset_of!(AmsMelIrLos3dV1, reference_frame), 144);
    assert_eq!(offset_of!(AmsMelIrLos3dV1, azimuth), 88);
}

#[test]
fn common_comms_metadata_signatures() {
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannel,
        usize,
        *mut *mut AmsMelIrChannelCommsMetadata,
        *mut AmsMelIrReturn,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_comms_metadata_open;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannelCommsMetadata,
        u32,
        *mut AmsMelIrChannelCommsTestReportV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_comms_metadata_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannelCommsMetadata,
        *mut AmsMelIrC2MetadataCountersV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_comms_metadata_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrChannelCommsMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_comms_metadata_close;
}

// The identity-only record is exactly the acquisition configuration prefix,
// without any acquisition sizing fields. These checks run during compilation.
const _: () = {
    assert!(
        size_of::<AmsMelIrImageControlConfigV1>()
            == offset_of!(AmsMelIrStreamConfigV1, buffer_count)
    );
    assert!(align_of::<AmsMelIrImageControlConfigV1>() == align_of::<AmsMelIrStreamConfigV1>());
    assert!(offset_of!(AmsMelIrImageControlConfigV1, channel_type) == 0);
    assert!(
        offset_of!(AmsMelIrImageControlConfigV1, channel_id)
            == offset_of!(AmsMelIrStreamConfigV1, channel_id)
    );
    assert!(
        offset_of!(AmsMelIrImageControlConfigV1, platform_id)
            == offset_of!(AmsMelIrStreamConfigV1, platform_id)
    );
    assert!(
        offset_of!(AmsMelIrImageControlConfigV1, sensor_location)
            == offset_of!(AmsMelIrStreamConfigV1, sensor_location)
    );
};

#[test]
fn image_control_abi() {
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *const AmsMelIrImageControlConfigV1,
        *mut *mut AmsMelIrStream,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_control_open;
    // Type-check each field independently, not merely its size/offset.
    let _: fn(AmsMelIrImageControlConfigV1) -> u32 = |v| v.channel_type;
    let _: fn(AmsMelIrImageControlConfigV1) -> AmsMelUciIdV1 = |v| v.channel_id;
    let _: fn(AmsMelIrImageControlConfigV1) -> AmsMelUciIdV1 = |v| v.platform_id;
    let _: fn(AmsMelIrImageControlConfigV1) -> AmsMelComponentLocationV1 = |v| v.sensor_location;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-image-control-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args([
            "-std=c11",
            "-pedantic-errors",
            "-Wall",
            "-Wextra",
            "-Werror"
        ])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/image_control_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    assert_eq!(
        actual,
        vec![
            size_of::<AmsMelIrImageControlConfigV1>(),
            align_of::<AmsMelIrImageControlConfigV1>(),
            offset_of!(AmsMelIrImageControlConfigV1, channel_type),
            offset_of!(AmsMelIrImageControlConfigV1, channel_id),
            offset_of!(AmsMelIrImageControlConfigV1, platform_id),
            offset_of!(AmsMelIrImageControlConfigV1, sensor_location),
        ]
    );
}

#[test]
fn product_rx_v5_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v5;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV5,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v5;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v5-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v5_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfVitaMediumPacketV1>(),
        align_of::<AmsMelRfVitaMediumPacketV1>(),
        offset_of!(AmsMelRfVitaMediumPacketV1, serialized_bytes),
        size_of::<AmsMelRfVitaMediumPacketSpanV1>(),
        align_of::<AmsMelRfVitaMediumPacketSpanV1>(),
        offset_of!(AmsMelRfVitaMediumPacketSpanV1, data),
        offset_of!(AmsMelRfVitaMediumPacketSpanV1, size),
        size_of::<AmsMelRfProductRxEventV5>(),
        align_of::<AmsMelRfProductRxEventV5>(),
        offset_of!(AmsMelRfProductRxEventV5, event),
        offset_of!(AmsMelRfProductRxEventV5, vita_medium_packets),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn product_rx_v6_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v6;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV6,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v6;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v6-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v6_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfVitaLargePacketV1>(),
        align_of::<AmsMelRfVitaLargePacketV1>(),
        offset_of!(AmsMelRfVitaLargePacketV1, serialized_bytes),
        size_of::<AmsMelRfVitaLargePacketSpanV1>(),
        align_of::<AmsMelRfVitaLargePacketSpanV1>(),
        offset_of!(AmsMelRfVitaLargePacketSpanV1, data),
        offset_of!(AmsMelRfVitaLargePacketSpanV1, size),
        size_of::<AmsMelRfProductRxEventV6>(),
        align_of::<AmsMelRfProductRxEventV6>(),
        offset_of!(AmsMelRfProductRxEventV6, event),
        offset_of!(AmsMelRfProductRxEventV6, vita_large_packets),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn product_rx_v7_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v7;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV7,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v7;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v7-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v7_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfVitaExtraLargePacketV1>(),
        align_of::<AmsMelRfVitaExtraLargePacketV1>(),
        offset_of!(AmsMelRfVitaExtraLargePacketV1, serialized_bytes),
        size_of::<AmsMelRfVitaExtraLargePacketSpanV1>(),
        align_of::<AmsMelRfVitaExtraLargePacketSpanV1>(),
        offset_of!(AmsMelRfVitaExtraLargePacketSpanV1, data),
        offset_of!(AmsMelRfVitaExtraLargePacketSpanV1, size),
        size_of::<AmsMelRfProductRxEventV7>(),
        align_of::<AmsMelRfProductRxEventV7>(),
        offset_of!(AmsMelRfProductRxEventV7, event),
        offset_of!(AmsMelRfProductRxEventV7, vita_extra_large_packets),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn product_rx_v8_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v8;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV8,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v8;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v8-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v8_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfReceiveEventAssociationsV1>(),
        align_of::<AmsMelRfReceiveEventAssociationsV1>(),
        offset_of!(AmsMelRfReceiveEventAssociationsV1, present),
        offset_of!(AmsMelRfReceiveEventAssociationsV1, event_ids),
        size_of::<AmsMelU32SpanV1>(),
        align_of::<AmsMelU32SpanV1>(),
        offset_of!(AmsMelU32SpanV1, data),
        offset_of!(AmsMelU32SpanV1, size),
        size_of::<AmsMelRfProductRxEventV8>(),
        align_of::<AmsMelRfProductRxEventV8>(),
        offset_of!(AmsMelRfProductRxEventV8, event),
        offset_of!(AmsMelRfProductRxEventV8, receive_event_associations),
        size_of::<u32>(),
        align_of::<u32>(),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn product_rx_v9_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v9;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV9,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v9;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v9-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v9_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfProductRxEventV9>(),
        align_of::<AmsMelRfProductRxEventV9>(),
        offset_of!(AmsMelRfProductRxEventV9, event),
        offset_of!(AmsMelRfProductRxEventV9, stabilization_points),
        size_of::<AmsMelRfPointingSpanV1>(),
        align_of::<AmsMelRfPointingSpanV1>(),
        offset_of!(AmsMelRfPointingSpanV1, data),
        offset_of!(AmsMelRfPointingSpanV1, size),
        size_of::<AmsMelRfPointingV1>(),
        align_of::<AmsMelRfPointingV1>(),
        offset_of!(AmsMelRfPointingV1, kind),
        offset_of!(AmsMelRfPointingV1, ecef),
        offset_of!(AmsMelRfPointingV1, lla),
        offset_of!(AmsMelRfPointingV1, platform_relative),
        offset_of!(AmsMelRfPointingV1, face_relative),
        offset_of!(AmsMelRfPointingV1, baseline_relative_conic_rad),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn product_rx_v4_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v4;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV4,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v4;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v4-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v4_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfVitaSmallPacketV1>(),
        align_of::<AmsMelRfVitaSmallPacketV1>(),
        offset_of!(AmsMelRfVitaSmallPacketV1, serialized_bytes),
        size_of::<AmsMelRfVitaSmallPacketSpanV1>(),
        align_of::<AmsMelRfVitaSmallPacketSpanV1>(),
        offset_of!(AmsMelRfVitaSmallPacketSpanV1, data),
        offset_of!(AmsMelRfVitaSmallPacketSpanV1, size),
        size_of::<AmsMelRfProductRxEventV4>(),
        align_of::<AmsMelRfProductRxEventV4>(),
        offset_of!(AmsMelRfProductRxEventV4, event),
        offset_of!(AmsMelRfProductRxEventV4, vita_small_packets),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn product_rx_v3_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v3;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV3,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v3;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v3-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v3_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfProductRxEventV3>(),
        align_of::<AmsMelRfProductRxEventV3>(),
        offset_of!(AmsMelRfProductRxEventV3, endpoint_id),
        offset_of!(AmsMelRfProductRxEventV3, data_format),
        offset_of!(AmsMelRfProductRxEventV3, direct_samples_i8),
        offset_of!(AmsMelRfProductRxEventV3, direct_samples_i16),
        offset_of!(AmsMelRfProductRxEventV3, complex_samples_i8),
        offset_of!(AmsMelRfProductRxEventV3, complex_samples_i16),
        offset_of!(AmsMelRfProductRxEventV3, metadata),
        size_of::<AmsMelRfDirectI8SpanV1>(),
        align_of::<AmsMelRfDirectI8SpanV1>(),
        offset_of!(AmsMelRfDirectI8SpanV1, data),
        offset_of!(AmsMelRfDirectI8SpanV1, size),
        size_of::<AmsMelRfDirectI16SpanV1>(),
        align_of::<AmsMelRfDirectI16SpanV1>(),
        offset_of!(AmsMelRfDirectI16SpanV1, data),
        offset_of!(AmsMelRfDirectI16SpanV1, size),
        size_of::<AmsMelRfProductRxMetadataV1>(),
        align_of::<AmsMelRfProductRxMetadataV1>(),
        offset_of!(AmsMelRfProductRxMetadataV1, mel_protocol_version_id),
        offset_of!(AmsMelRfProductRxMetadataV1, va_definition_id),
        offset_of!(AmsMelRfProductRxMetadataV1, va_instance_id),
        offset_of!(AmsMelRfProductRxMetadataV1, job_details_id),
        offset_of!(AmsMelRfProductRxMetadataV1, job_interval_id),
        offset_of!(AmsMelRfProductRxMetadataV1, lf_type_id),
        offset_of!(AmsMelRfProductRxMetadataV1, lf_instance_id),
        offset_of!(AmsMelRfProductRxMetadataV1, phase_coherence_with_prior),
        offset_of!(AmsMelRfProductRxMetadataV1, first_rx_event_start_s),
        offset_of!(AmsMelRfProductRxMetadataV1, first_rx_event_start_fs),
        offset_of!(AmsMelRfProductRxMetadataV1, rx_stream_ids),
        size_of::<AmsMelRfComplexI8V1>(),
        align_of::<AmsMelRfComplexI8V1>(),
        offset_of!(AmsMelRfComplexI8V1, real),
        offset_of!(AmsMelRfComplexI8V1, imag),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn product_rx_v2_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx_v2;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV2,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view_v2;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-product-rx-v2-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_rx_v2_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfProductRxEventV2>(),
        align_of::<AmsMelRfProductRxEventV2>(),
        offset_of!(AmsMelRfProductRxEventV2, endpoint_id),
        offset_of!(AmsMelRfProductRxEventV2, data_format),
        offset_of!(AmsMelRfProductRxEventV2, samples_i8),
        offset_of!(AmsMelRfProductRxEventV2, samples_i16),
        offset_of!(AmsMelRfProductRxEventV2, metadata),
        size_of::<AmsMelRfComplexI8SpanV1>(),
        align_of::<AmsMelRfComplexI8SpanV1>(),
        offset_of!(AmsMelRfComplexI8SpanV1, data),
        offset_of!(AmsMelRfComplexI8SpanV1, size),
        size_of::<AmsMelRfComplexI16SpanV1>(),
        align_of::<AmsMelRfComplexI16SpanV1>(),
        offset_of!(AmsMelRfComplexI16SpanV1, data),
        offset_of!(AmsMelRfComplexI16SpanV1, size),
        size_of::<AmsMelRfProductRxMetadataV1>(),
        align_of::<AmsMelRfProductRxMetadataV1>(),
        offset_of!(AmsMelRfProductRxMetadataV1, mel_protocol_version_id),
        offset_of!(AmsMelRfProductRxMetadataV1, va_definition_id),
        offset_of!(AmsMelRfProductRxMetadataV1, va_instance_id),
        offset_of!(AmsMelRfProductRxMetadataV1, job_details_id),
        offset_of!(AmsMelRfProductRxMetadataV1, job_interval_id),
        offset_of!(AmsMelRfProductRxMetadataV1, lf_type_id),
        offset_of!(AmsMelRfProductRxMetadataV1, lf_instance_id),
        offset_of!(AmsMelRfProductRxMetadataV1, phase_coherence_with_prior),
        offset_of!(AmsMelRfProductRxMetadataV1, first_rx_event_start_s),
        offset_of!(AmsMelRfProductRxMetadataV1, first_rx_event_start_fs),
        offset_of!(AmsMelRfProductRxMetadataV1, rx_stream_ids),
        size_of::<AmsMelRfComplexI8V1>(),
        align_of::<AmsMelRfComplexI8V1>(),
        offset_of!(AmsMelRfComplexI8V1, real),
        offset_of!(AmsMelRfComplexI8V1, imag),
    ];
    assert_eq!(actual, expected);
}
#[test]
fn interval_spatial_signature() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV3,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals_v3;
}
#[test]
fn transmit_power_signatures_match_c() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u64,
        u32,
        f64,
        u64,
        f64,
        f64,
        f64,
        u32,
        *mut f64,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_tx_radiated_power;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u64,
        u32,
        f64,
        f64,
        u32,
        *mut f64,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_tx_peak_radiated_power;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u64,
        u32,
        u64,
        f64,
        f64,
        f64,
        u32,
        *mut f64,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_tx_aperture_gain;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u64,
        u32,
        u32,
        *mut f64,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_max_tx_attenuation;
}
#[test]
fn va_data_pipe_signatures_match_c() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        *mut *mut AmsMelRfVaDataPipeConnectionsSnapshot,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_data_pipes;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVaDataPipeConnectionsSnapshot,
        *mut *const AmsMelRfVaDataPipeConnectionsSnapshotV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_data_pipe_connections_snapshot_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVaDataPipeConnectionsSnapshot,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_data_pipe_connections_snapshot_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        AmsMelStringViewV1,
        AmsMelStringViewV1,
        u64,
        *mut u32,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_associate_data_pipe_endpoint;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        AmsMelStringViewV1,
        AmsMelStringViewV1,
        AmsMelU64SpanV1,
        *mut u32,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_associate_data_pipe_endpoints;
}
#[test]
fn element_group_signatures_match_c() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        *const AmsMelRfElementGroupSnapshotOptionsV1,
        *mut *mut AmsMelRfElementGroupSnapshot,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_element_groups;
    let _: unsafe extern "C" fn(
        *const AmsMelRfElementGroupSnapshot,
        *mut *const AmsMelRfElementGroupSnapshotV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_element_group_snapshot_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfElementGroupSnapshot,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_element_group_snapshot_close;
}
#[test]
fn rf_va_notification_signatures_match_c() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        *mut *mut AmsMelRfVaStatusSubscription,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_status_subscription_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVaStatusSubscription,
        u32,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_status_subscription_wait;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVaStatusSubscription,
        *mut AmsMelRfVaStatusSubscriptionStatisticsV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_status_subscription_get_statistics;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        *mut AmsMelRfVaStatusSubscription,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_status_subscription_unsubscribe;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVaStatusSubscription,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_status_subscription_close;
}
#[test]
fn rf_va_query_signatures_match_the_c_header() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        *mut u32,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_id;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        *mut AmsMelRfVirtualApertureStatus,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_status;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u32,
        *mut AmsMelRfVirtualApertureStatus,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_instance_status;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        *mut *mut AmsMelRfVaInstanceList,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_all_instances;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u32,
        *mut *mut AmsMelRfVaInstanceList,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_instances;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVaInstanceList,
        *mut AmsMelU32SpanV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_instance_list_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVaInstanceList,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_instance_list_close;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u32,
        *mut *mut AmsMelRfVaInstanceStatusReport,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_instance_status_report;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVaInstanceStatusReport,
        *mut *const AmsMelRfVaInstanceStatusReportV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_instance_status_report_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVaInstanceStatusReport,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_instance_status_report_close;
    assert_eq!(
        [
            AMS_MEL_RF_VA_STATUS_NONE,
            AMS_MEL_RF_VA_STATUS_OPERATIONAL,
            AMS_MEL_RF_VA_STATUS_DEGRADED,
            AMS_MEL_RF_VA_STATUS_FAILED
        ],
        [0, 1, 2, 3]
    );
}

macro_rules! layout {
    ($values:expr, $type:ty, $($field:ident),+ $(,)?) => {{
        $values.push(size_of::<$type>());
        $values.push(align_of::<$type>());
        $($values.push(offset_of!($type, $field));)+
    }};
}

#[test]
fn session_input_function_signatures_match_the_c_header() {
    let _: unsafe extern "C" fn(
        *const std::ffi::c_char,
        *const std::ffi::c_char,
        *const std::ffi::c_char,
        *const AmsMelSessionOptionsV1,
        *mut *mut AmsMelSession,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_session_open_with_options;
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *mut AmsMelProviderVersionV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_session_get_provider_version;
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *const AmsMelIrHealthConfigV1,
        *mut *mut AmsMelIrHealth,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_health_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        u32,
        *mut *mut AmsMelIrFrameSnapshot,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stream_receive_snapshot;
    let _: unsafe extern "C" fn(
        *const AmsMelIrFrameSnapshot,
        *mut *const AmsMelIrFrameSnapshotV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_frame_snapshot_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrFrameSnapshot,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_frame_snapshot_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        *mut *mut AmsMelIrChannelCapability,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stream_get_capabilities;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        usize,
        *mut *mut AmsMelIrImageMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_metadata_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        usize,
        u32,
        *mut *mut AmsMelIrImageMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_metadata_open_v2;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrHealth,
        usize,
        u32,
        *mut *mut AmsMelIrHealthMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_health_metadata_open_v2;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrC2,
        usize,
        u32,
        *mut *mut AmsMelIrC2Metadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_c2_metadata_open_v2;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrImageMetadata,
        u32,
        *mut *mut AmsMelIrImageMetadataEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_metadata_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrImageMetadata,
        *mut AmsMelIrC2MetadataCountersV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_metadata_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrImageMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_metadata_close;
    let _: unsafe extern "C" fn(
        *const AmsMelIrImageMetadataEvent,
        *mut *const AmsMelIrImageMetadataEventV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_metadata_event_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrImageMetadataEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_image_metadata_event_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrStream,
        *const AmsMelNavigationReportV1,
        *mut *mut AmsMelIrNavigationRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_stream_submit_navigation_report;
    let _: unsafe extern "C" fn(
        *const AmsMelIrNavigationRequest,
        u32,
        *mut AmsMelIrNavigationResultV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_navigation_request_wait;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrNavigationRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_navigation_request_close;
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *const AmsMelIrInstrumentationConfigV1,
        *mut *mut AmsMelIrInstrumentation,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrInstrumentation,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_enable;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrInstrumentation,
        *mut *mut AmsMelIrChannelCapability,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_get_capabilities;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrInstrumentation,
        *const AmsMelIrInstrumentationLevelCommandV1,
        *mut *mut AmsMelIrInstrumentationRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_submit_level;
    let _: unsafe extern "C" fn(
        *const AmsMelIrInstrumentationRequest,
        u32,
        *mut AmsMelIrInstrumentationResultV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_request_wait;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrInstrumentationRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_request_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrInstrumentation,
        usize,
        *mut *mut AmsMelIrInstrumentationMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_metadata_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrInstrumentationMetadata,
        u32,
        *mut *mut AmsMelIrInstrumentationMetadataEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_metadata_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrInstrumentationMetadata,
        *mut AmsMelIrC2MetadataCountersV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_metadata_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrInstrumentationMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_metadata_close;
    let _: unsafe extern "C" fn(
        *const AmsMelIrInstrumentationMetadataEvent,
        *mut *const AmsMelIrInstrumentationMetadataEventV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_metadata_event_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrInstrumentationMetadataEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_metadata_event_close;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrInstrumentation,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_instrumentation_close;
    let _: unsafe extern "C" fn(
        *const AmsMelSession,
        *const AmsMelIrTrackConfigV1,
        *mut *mut AmsMelIrTrack,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrTrack,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_enable;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrTrack,
        *mut *mut AmsMelIrChannelCapability,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_get_capabilities;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrTrack,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrTrack,
        usize,
        *mut *mut AmsMelIrTrackMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrTrack,
        usize,
        u32,
        *mut *mut AmsMelIrTrackMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_open_v2;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrTrackMetadata,
        u32,
        *mut *mut AmsMelIrTrackMetadataEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrTrackMetadata,
        *mut AmsMelIrC2MetadataCountersV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrTrackMetadata,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_close;
    let _: unsafe extern "C" fn(
        *const AmsMelIrTrackMetadataEvent,
        *mut *const AmsMelIrTrackMetadataEventV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_event_view;
    let _: unsafe extern "C" fn(
        *const AmsMelIrTrackMetadataEvent,
        *mut *const AmsMelIrTrackMetadataEventV2,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_event_view_v2;
    let _: unsafe extern "C" fn(
        *const AmsMelIrTrackMetadataEvent,
        *mut *const AmsMelIrTrackMetadataEventV3,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_event_view_v3;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrTrackMetadataEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_metadata_event_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrTrack,
        *const AmsMelIrTrackDataUpdateV1,
        *mut *mut AmsMelIrTrackUpdateRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_submit_update;
    let _: unsafe extern "C" fn(
        *const AmsMelIrTrackUpdateRequest,
        u32,
        *mut AmsMelIrTrackUpdateResultV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_update_request_wait;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrTrackUpdateRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_update_request_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelIrTrack,
        *const AmsMelIrSystemTrackDataResponseV1,
        *mut *mut AmsMelIrTrackSystemResponseRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_submit_system_track_data_response;
    let _: unsafe extern "C" fn(
        *const AmsMelIrTrackSystemResponseRequest,
        u32,
        *mut AmsMelIrTrackSystemResponseResultV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_system_response_request_wait;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrTrackSystemResponseRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_track_system_response_request_close;
}

/// Task 032B1: exact raw shapes of the nine public common Channel functions.
/// Coercion to an explicit `extern "C"` pointer type fails to compile on any
/// constness, pointee, or arity mismatch; no layout of the opaque handle is
/// assumed.
#[test]
fn common_channel_signatures_match_the_c_header() {
    let _: unsafe extern "C" fn(
        *const AmsMelIrC2,
        *mut *mut AmsMelIrChannel,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_from_c2;
    let _: unsafe extern "C" fn(
        *const AmsMelIrStream,
        *mut *mut AmsMelIrChannel,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_from_stream;
    let _: unsafe extern "C" fn(
        *const AmsMelIrHealth,
        *mut *mut AmsMelIrChannel,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_from_health;
    let _: unsafe extern "C" fn(
        *const AmsMelIrInstrumentation,
        *mut *mut AmsMelIrChannel,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_from_instrumentation;
    let _: unsafe extern "C" fn(
        *const AmsMelIrTrack,
        *mut *mut AmsMelIrChannel,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_from_track;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannel,
        *mut *mut AmsMelIrReturnRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_send_keepalive;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannel,
        *const AmsMelIrChannelCommsTestRequestV1,
        *mut *mut AmsMelIrChannelCommsRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_submit_comms_test;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannel,
        *mut *mut AmsMelIrChannelCapability,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_get_capabilities;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannel,
        *mut AmsMelIrBuffer,
        *mut AmsMelIrReturn,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_register_buffer;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannel,
        *mut AmsMelIrBuffer,
        *mut AmsMelIrReturn,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_unregister_buffer;
    let _: unsafe extern "C" fn(
        *const AmsMelIrChannel,
        *mut AmsMelIrReturn,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_disable;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrChannel,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_channel_close;

    // The opaque handle is only ever used behind a pointer.
    assert_eq!(
        size_of::<*mut AmsMelIrChannel>(),
        size_of::<*mut std::ffi::c_void>()
    );
    let mut channel: *mut AmsMelIrChannel = std::ptr::null_mut();
    // SAFETY: NULL source is a documented INVALID_ARGUMENT precondition, and
    // closing a NULL handle through a valid pointer-to-handle is idempotent.
    unsafe {
        assert_eq!(
            ams_mel_ir_channel_from_c2(
                std::ptr::null(),
                &mut channel,
                std::ptr::null_mut(),
                0,
                std::ptr::null_mut()
            ),
            AMS_MEL_INVALID_ARGUMENT
        );
        assert!(channel.is_null());
        assert_eq!(
            ams_mel_ir_channel_close(&mut channel, std::ptr::null_mut(), 0, std::ptr::null_mut()),
            AMS_MEL_OK
        );
    }
    assert!(channel.is_null());
}

/// Task 033D: exact raw shapes of the nine RF ProductRx functions, plus the
/// NULL preconditions that need no provider.
#[test]
fn rf_product_rx_signatures_match_the_c_header() {
    type Text = *mut std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfData,
        *const AmsMelRfProductRxConfigV1,
        *mut *mut AmsMelRfProductRxRequest,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_submit_product_rx;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxRequest,
        u32,
        *mut AmsMelRfProductRxRequestResultV1,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_request_wait;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfProductRxRequest,
        *mut *mut AmsMelRfProductRxEndpoint,
        *mut AmsMelRfProductRxInfoV1,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_request_claim;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfProductRxRequest,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_request_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfProductRxEndpoint,
        u32,
        *mut *mut AmsMelRfProductRxEvent,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEndpoint,
        *mut AmsMelRfProductRxCountersV1,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfProductRxEndpoint,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_close;
    let _: unsafe extern "C" fn(
        *const AmsMelRfProductRxEvent,
        *mut *const AmsMelRfProductRxEventV1,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfProductRxEvent,
        Text,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_product_rx_event_close;

    let config = AmsMelRfProductRxConfigV1 {
        data_format: AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16,
        region_size_bytes: 4096,
        queue_capacity: 4,
        max_samples_per_event: 64,
    };
    let mut request: *mut AmsMelRfProductRxRequest = std::ptr::null_mut();
    let mut endpoint: *mut AmsMelRfProductRxEndpoint = std::ptr::null_mut();
    let mut event: *mut AmsMelRfProductRxEvent = std::ptr::null_mut();
    let text = std::ptr::null_mut::<std::ffi::c_char>;
    let none = std::ptr::null_mut::<usize>;
    unsafe {
        assert_eq!(
            ams_mel_rf_data_submit_product_rx(
                std::ptr::null_mut(),
                &config,
                &mut request,
                text(),
                0,
                none()
            ),
            AMS_MEL_INVALID_ARGUMENT
        );
        assert!(request.is_null());
        assert_eq!(
            ams_mel_rf_product_rx_receive(std::ptr::null_mut(), 0, &mut event, text(), 0, none()),
            AMS_MEL_INVALID_ARGUMENT
        );
        assert!(event.is_null());
        assert_eq!(
            ams_mel_rf_product_rx_request_close(&mut request, text(), 0, none()),
            AMS_MEL_OK
        );
        assert_eq!(
            ams_mel_rf_product_rx_close(&mut endpoint, text(), 0, none()),
            AMS_MEL_OK
        );
        assert_eq!(
            ams_mel_rf_product_rx_event_close(&mut event, text(), 0, none()),
            AMS_MEL_OK
        );
    }
}

/// Task 034B1B1: exact raw RF C2 lifecycle signatures without a provider.
#[test]
fn rf_c2_signatures_match_the_c_header() {
    let _: unsafe extern "C" fn(
        *const std::ffi::c_char,
        *const std::ffi::c_char,
        *mut *mut AmsMelRfC2,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_c2_open;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfC2,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_c2_close;
    unsafe {
        let mut c2 = std::ptr::null_mut();
        assert_eq!(
            ams_mel_rf_c2_close(&mut c2, std::ptr::null_mut(), 0, std::ptr::null_mut()),
            AMS_MEL_OK
        );
    }
}

#[test]
fn rf_va_signatures_match_the_c_header() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfC2,
        *const AmsMelRfVaConfigV1,
        *mut *mut AmsMelRfVaRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_c2_submit_virtual_aperture;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVaRequest,
        u32,
        *mut AmsMelRfVaResultV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_request_wait;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVaRequest,
        *mut *mut AmsMelRfVa,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_request_claim;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVaRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_request_close;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        *mut *const AmsMelRfVaInfoV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVa,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_close;
}

#[test]
fn rf_job_signatures_match_the_c_header() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        *const AmsMelRfJobRequestConfigV2,
        *mut *mut AmsMelRfJobRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_submit_job_v2;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        *const AmsMelRfJobRequestConfigV3,
        *mut *mut AmsMelRfJobRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_submit_job_v3;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        *const AmsMelRfJobRequestConfigV4,
        *mut *mut AmsMelRfJobRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_submit_job_v4;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfVa,
        *const AmsMelRfJobRequestConfigV1,
        *mut *mut AmsMelRfJobRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_submit_job;
    let _: unsafe extern "C" fn(
        *const AmsMelRfJobRequest,
        u32,
        *mut AmsMelRfJobResultV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_request_wait;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJobRequest,
        *mut *mut AmsMelRfJob,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_request_claim;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfJobRequest,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_request_close;
    let _: unsafe extern "C" fn(
        *const AmsMelRfJob,
        *mut *const AmsMelRfJobInfoV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_view;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_finalize;
    let _: unsafe extern "C" fn(
        *const AmsMelRfJob,
        u32,
        *mut AmsMelRfJobStatus,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_wait_status;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        *mut AmsMelRfJobCancelResultV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_cancel;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfJob,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_close;
}

/// Task 034B1A: exact raw RF Admin signatures without a provider.
#[test]
fn rf_admin_signatures_match_the_c_header() {
    let _: unsafe extern "C" fn(
        *const std::ffi::c_char,
        *const std::ffi::c_char,
        *mut *mut AmsMelRfAdmin,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_admin_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfAdmin,
        AmsMelRfMfaState,
        *mut u32,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_admin_command_state;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfAdmin,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_admin_close;
}

/// Task 033B: exact raw shapes of the six RF DataMEL functions, plus the NULL
/// preconditions that need no provider.
#[test]
fn rf_data_signatures_match_the_c_header() {
    let _: unsafe extern "C" fn(
        *const std::ffi::c_char,
        *const std::ffi::c_char,
        *mut *mut AmsMelRfData,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_open;
    let _: unsafe extern "C" fn(
        *const AmsMelRfAdmin,
        *mut AmsMelProviderVersionV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_admin_get_provider_version;
    let _: unsafe extern "C" fn(
        *const AmsMelRfC2,
        *mut AmsMelProviderVersionV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_c2_get_provider_version;
    let _: unsafe extern "C" fn(
        *const AmsMelRfData,
        *mut AmsMelProviderVersionV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_get_provider_version;
    let _: unsafe extern "C" fn(
        *const AmsMelRfData,
        *mut *mut AmsMelRfMfaInfo,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_get_mfa_info;
    let _: unsafe extern "C" fn(
        *const AmsMelRfData,
        i64,
        *mut i64,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_quantize_duration;
    let _: unsafe extern "C" fn(
        *const AmsMelRfMfaInfo,
        *mut *const AmsMelRfMfaInfoV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_mfa_info_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfMfaInfo,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_mfa_info_close;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfData,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_close;

    let mut data: *mut AmsMelRfData = std::ptr::null_mut();
    let mut info: *mut AmsMelRfMfaInfo = std::ptr::null_mut();
    let text = std::ptr::null_mut::<std::ffi::c_char>;
    let size = std::ptr::null_mut::<usize>;
    // SAFETY: every call uses documented NULL/INVALID_ARGUMENT preconditions or
    // closes a NULL owner through a valid pointer-to-owner (idempotent).
    unsafe {
        assert_eq!(
            ams_mel_rf_data_open(std::ptr::null(), c"".as_ptr(), &mut data, text(), 0, size()),
            AMS_MEL_INVALID_ARGUMENT
        );
        assert!(data.is_null());
        assert_eq!(
            ams_mel_rf_data_get_mfa_info(std::ptr::null(), &mut info, text(), 0, size()),
            AMS_MEL_INVALID_ARGUMENT
        );
        assert!(info.is_null());
        assert_eq!(
            ams_mel_rf_mfa_info_close(&mut info, text(), 0, size()),
            AMS_MEL_OK
        );
        assert_eq!(
            ams_mel_rf_data_close(&mut data, text(), 0, size()),
            AMS_MEL_OK
        );
    }
    assert!(data.is_null() && info.is_null());
}

/// IRMEL-ADA-014-R1: preserve discovery pointer constness, depth and size_t widths.
#[test]
fn capability_list_signatures_match_the_c_header() {
    let _: unsafe extern "C" fn(
        *mut AmsMelSession,
        *mut *mut AmsMelIrCapabilityList,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_capability_list_create;
    let _: unsafe extern "C" fn(
        *const AmsMelIrCapabilityList,
        *mut usize,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_capability_list_count;
    let _: unsafe extern "C" fn(
        *const AmsMelIrCapabilityList,
        usize,
        *mut *mut AmsMelIrChannelCapability,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_capability_list_get;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelIrCapabilityList,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_capability_list_close;
}

/// The raw declaration inventory equals the production export map exactly.
#[test]
fn raw_inventory_matches_production_exports() {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let source = std::fs::read_to_string(manifest.join("src/lib.rs")).expect("sys source");
    let exports = std::fs::read_to_string(manifest.join("../../native/src/exports.map"))
        .expect("production export map");
    let mut declared: Vec<&str> = source
        .lines()
        .filter_map(|line| line.trim().strip_prefix("pub fn "))
        .filter_map(|rest| rest.split('(').next())
        .filter(|name| name.starts_with("ams_mel_"))
        .collect();
    let mut exported: Vec<&str> = exports
        .lines()
        .map(str::trim)
        .filter(|line| line.starts_with("ams_mel_"))
        .map(|line| line.trim_end_matches(';'))
        .collect();
    declared.sort_unstable();
    exported.sort_unstable();
    assert_eq!(declared.len(), 409);
    assert_eq!(exported.len(), 409);
    assert!(declared.windows(2).all(|pair| pair[0] != pair[1]));
    assert!(exported.windows(2).all(|pair| pair[0] != pair[1]));
    assert_eq!(declared, exported);
    for name in [
        "ams_mel_shutdown",
        "ams_mel_rf_data_open",
        "ams_mel_rf_admin_get_provider_version",
        "ams_mel_rf_c2_get_provider_version",
        "ams_mel_rf_data_get_provider_version",
        "ams_mel_rf_data_get_mfa_info",
        "ams_mel_rf_data_quantize_duration",
        "ams_mel_rf_mfa_info_view",
        "ams_mel_rf_mfa_info_close",
        "ams_mel_rf_data_close",
        "ams_mel_rf_data_submit_product_rx",
        "ams_mel_rf_product_rx_request_wait",
        "ams_mel_rf_product_rx_request_claim",
        "ams_mel_rf_product_rx_request_close",
        "ams_mel_rf_product_rx_receive",
        "ams_mel_rf_product_rx_get_counters",
        "ams_mel_rf_product_rx_close",
        "ams_mel_rf_product_rx_event_view",
        "ams_mel_rf_product_rx_event_close",
    ] {
        assert!(declared.binary_search(&name).is_ok(), "{name}");
    }
    for name in [
        "ams_mel_ir_channel_from_c2",
        "ams_mel_ir_channel_from_stream",
        "ams_mel_ir_channel_from_health",
        "ams_mel_ir_channel_from_instrumentation",
        "ams_mel_ir_channel_from_track",
        "ams_mel_ir_channel_from_scheduling",
        "ams_mel_ir_channel_send_keepalive",
        "ams_mel_ir_channel_submit_comms_test",
        "ams_mel_ir_channel_get_capabilities",
        "ams_mel_ir_channel_disable",
        "ams_mel_ir_channel_register_buffer",
        "ams_mel_ir_channel_unregister_buffer",
        "ams_mel_ir_channel_close",
    ] {
        assert!(declared.binary_search(&name).is_ok(), "{name}");
    }
}

#[test]
fn declarations_match_the_c_header() {
    assert_eq!(AMS_MEL_RESOURCE_EXHAUSTED, 13);
    assert_eq!(std::mem::size_of::<AmsMelSessionOptionsV1>(), 4);
    assert_eq!(
        std::mem::align_of::<AmsMelSessionOptionsV1>(),
        std::mem::align_of::<u32>()
    );
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let repository = manifest.join("../..");
    let output = env::temp_dir().join(format!("ams-mel-abi-probe-{}", std::process::id()));
    let library_dir = env::var_os("AMS_MEL_NATIVE_LIB_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| repository.join("native/build-tests/lib"));
    let library_dir = absolute(&library_dir);
    let compile = Command::new(env::var_os("CC").unwrap_or_else(|| "cc".into()))
        .arg("-std=c11")
        .arg("-Wall")
        .arg("-Wextra")
        .arg("-Wpedantic")
        .arg("-Werror")
        .arg(format!("-I{}", repository.join("native/include").display()))
        .arg(manifest.join("tests/abi_probe.c"))
        .arg(format!("-L{}", library_dir.display()))
        .arg("-lams_mel_c")
        .arg(format!("-Wl,-rpath,{}", library_dir.display()))
        .arg("-o")
        .arg(&output)
        .output()
        .expect("C compiler must run");
    assert!(
        compile.status.success(),
        "{}",
        String::from_utf8_lossy(&compile.stderr)
    );
    let probe = Command::new(&output)
        .output()
        .expect("C ABI probe must run");
    let _ = std::fs::remove_file(&output);
    assert!(
        probe.status.success(),
        "{}",
        String::from_utf8_lossy(&probe.stderr)
    );
    let actual: Vec<usize> = String::from_utf8(probe.stdout)
        .expect("probe output is UTF-8")
        .split_whitespace()
        .map(|value| value.parse().expect("numeric probe value"))
        .collect();

    let mut expected = vec![
        AMS_MEL_OK as usize,
        AMS_MEL_INVALID_ARGUMENT as usize,
        AMS_MEL_LIBRARY_LOAD_FAILED as usize,
        AMS_MEL_SYMBOL_NOT_FOUND as usize,
        AMS_MEL_FACTORY_FAILED as usize,
        AMS_MEL_INITIALIZATION_FAILED as usize,
        AMS_MEL_PROVIDER_EXCEPTION as usize,
        AMS_MEL_BUFFER_TOO_SMALL as usize,
        AMS_MEL_INTERNAL_ERROR as usize,
        AMS_MEL_TIMEOUT as usize,
        AMS_MEL_STREAM_STOPPED as usize,
        AMS_MEL_PROVIDER_FAILED as usize,
        AMS_MEL_COMMAND_REJECTED as usize,
        AMS_MEL_RESOURCE_EXHAUSTED as usize,
        AMS_MEL_IR_CHANNEL_IRST_IMAGE as usize,
        AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL as usize,
        AMS_MEL_IR_MFA_MODE_UNUSED as usize,
        AMS_MEL_IR_MFA_MODE_TASK_SCHED as usize,
        AMS_MEL_IR_MFA_MODE_SCAN_VOLUME_SCHED as usize,
        AMS_MEL_IR_MFA_MODE_SCAN_BAR_SCHED as usize,
        AMS_MEL_IR_MFA_STATE_NOT_SET as usize,
        AMS_MEL_IR_MFA_STATE_UNKNOWN as usize,
        AMS_MEL_IR_MFA_STATE_NOT_INSTALLED as usize,
        AMS_MEL_IR_MFA_STATE_OFF as usize,
        AMS_MEL_IR_MFA_STATE_PRE_INITIALIZATION as usize,
        AMS_MEL_IR_MFA_STATE_INITIALIZATION as usize,
        AMS_MEL_IR_MFA_STATE_STANDBY as usize,
        AMS_MEL_IR_MFA_STATE_OPERATE as usize,
        AMS_MEL_IR_MFA_STATE_OPERATE_RX_ONLY as usize,
        AMS_MEL_IR_MFA_STATE_OPERATE_TX_ONLY as usize,
        AMS_MEL_IR_MFA_STATE_MAINTENANCE as usize,
        AMS_MEL_IR_MFA_STATE_CALIBRATION as usize,
        AMS_MEL_IR_MFA_STATE_INITIATED_BIT as usize,
        AMS_MEL_IR_MFA_STATE_SHUTDOWN as usize,
        AMS_MEL_IR_MFA_STATE_DEGRADED as usize,
        AMS_MEL_IR_MFA_STATE_MAX_EXCLUSIVE as usize,
        AMS_MEL_IR_COORD_FRAME_INERTIAL as usize,
        AMS_MEL_IR_COORD_FRAME_AIRCRAFT as usize,
        AMS_MEL_IR_DEGRADATION_CAPACITY as usize,
        AMS_MEL_IR_DEGRADATION_VOLUME as usize,
        AMS_MEL_IR_DEGRADATION_RANGE as usize,
        AMS_MEL_IR_DEGRADATION_REVISIT as usize,
        AMS_MEL_IR_RETURN_SUCCESS as usize,
        AMS_MEL_IR_RETURN_BAD_POINTER as usize,
        AMS_MEL_IR_RETURN_FAIL as usize,
        AMS_MEL_IR_RETURN_NOT_SUPPORTED as usize,
        AMS_MEL_IR_RETURN_NOT_IMPLEMENTED as usize,
        AMS_MEL_ERROR_NONE as usize,
        AMS_MEL_ERROR_INVALID_ID as usize,
        AMS_MEL_ERROR_INVALID_STATE as usize,
        AMS_MEL_ERROR_INVALID_PARAMETERS as usize,
        AMS_MEL_ERROR_INSUFFICIENT_PERMISSIONS as usize,
        AMS_MEL_ERROR_INSUFFICIENT_RESOURCES as usize,
        AMS_MEL_ERROR_INSUFFICIENT_LOCAL_RESOURCES as usize,
        AMS_MEL_ERROR_INSUFFICIENT_REMOTE_RESOURCES as usize,
        AMS_MEL_ERROR_UNSUPPORTED as usize,
        AMS_MEL_IR_PIXEL_MONO as usize,
        AMS_MEL_IR_IMAGE_STARING as usize,
        AMS_MEL_IR_IMAGE_SCANNING as usize,
        AMS_MEL_IR_FLIP_NONE as usize,
        AMS_MEL_IR_FLIP_VERTICAL as usize,
        AMS_MEL_IR_FLIP_HORIZONTAL as usize,
        AMS_MEL_IR_FLIP_BOTH as usize,
    ];
    layout!(expected, AmsMelAbiVersionV1, major, minor);
    layout!(expected, AmsMelSessionOptionsV1, max_async_requests);
    layout!(
        expected,
        AmsMelProviderVersionV1,
        api_version,
        library_version,
        vendor,
        vendor_capacity,
        vendor_required,
        description,
        description_capacity,
        description_required
    );
    layout!(expected, AmsMelStringViewV1, data, size);
    layout!(expected, AmsMelU32SpanV1, data, size);
    layout!(expected, AmsMelStringViewSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrScanTypeV1,
        continuous_scan,
        returning,
        agile_scan
    );
    layout!(
        expected,
        AmsMelIrScanParamV1,
        elevation_defined_with_range_and_altitude,
        center_az_rad,
        center_el_rad,
        center_frame_ref_el,
        center_frame_ref_az,
        scan_width_rad,
        scan_height_rad,
        scan_type,
        scan_id,
        scan_rate_rad_per_second,
        preferred_revisit_interval_seconds,
        required_revisit_interval_seconds,
        max_range_of_interest_m,
        min_range_of_interest_m,
        elevation_scan_center_altitude_m,
        elevation_scan_center_range_m,
        degradation_method
    );
    layout!(
        expected,
        AmsMelIrModeCommandV1,
        command_id,
        state,
        mode,
        scan_parameters
    );
    layout!(
        expected,
        AmsMelIrBitCommandV1,
        command_id,
        initiate_bit_ids,
        cancel_bit_ids,
        clear_fault_codes
    );
    layout!(
        expected,
        AmsMelIrConfigSetCommandV1,
        command_id,
        system_time_ns,
        config
    );
    layout!(expected, AmsMelUciIdV1, uuid, descriptive_label);
    layout!(
        expected,
        AmsMelComponentLocationV1,
        offset_x_m,
        offset_y_m,
        offset_z_m,
        key,
        system_name
    );
    layout!(
        expected,
        AmsMelIrStreamConfigV1,
        channel_type,
        channel_id,
        platform_id,
        sensor_location,
        buffer_count,
        buffer_size,
        queue_capacity
    );
    layout!(
        expected,
        AmsMelIrC2ConfigV1,
        channel_type,
        channel_id,
        platform_id,
        sensor_location
    );
    layout!(expected, AmsMelIrModeResultV1, mode, error_code);
    layout!(expected, AmsMelIrReturnResultV1, value, error_code);
    layout!(
        expected,
        AmsMelIrFrameV1,
        system_time_ns,
        integration_time_ns,
        width,
        height,
        bits_per_pixel,
        number_of_bands,
        horizontal_fov_rad,
        vertical_fov_rad,
        pixel_format,
        frame_id,
        subframe_id,
        subframe_total,
        image_type,
        image_flip,
        image_flags,
        dither_row,
        dither_column,
        row_offset,
        column_offset,
        band_index,
        reserved,
        pixels,
        pixel_capacity,
        pixel_required
    );
    layout!(
        expected,
        AmsMelIrStreamCountersV1,
        frames_received,
        frames_dropped_queue_full,
        malformed_or_unsupported_frames
    );
    expected.extend([
        AMS_MEL_IR_C2_METADATA_COMMAND_STATUS as usize,
        AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION as usize,
        AMS_MEL_IR_C2_METADATA_BIT_STATUS as usize,
        AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION as usize,
        AMS_MEL_IR_C2_SELECT_COMMAND_STATUS as usize,
        AMS_MEL_IR_C2_SELECT_BIT_STATUS as usize,
        AMS_MEL_IR_TRACK_SELECT_IRST_TRACK_REPORT as usize,
        AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_MESSAGE as usize,
        AMS_MEL_IR_TRACK_SELECT_REQUEST_SYSTEM_TRACK_DATA as usize,
        AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_PREPROC_MESSAGE as usize,
        AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST as usize,
        AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_REPORT as usize,
        AMS_MEL_IR_IMAGE_METADATA_LINE_OF_SIGHT_EULER as usize,
        AMS_MEL_IR_IMAGE_METADATA_NAVIGATION_RESPONSE as usize,
        AMS_MEL_IR_BAD_PIXEL_REASON_UNKNOWN as usize,
        AMS_MEL_IR_IMAGE_SELECT_BAD_PIXEL_LIST as usize,
        AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_REPORT as usize,
        AMS_MEL_IR_IMAGE_SELECT_LINE_OF_SIGHT_EULER as usize,
        AMS_MEL_IR_IMAGE_SELECT_NAVIGATION_RESPONSE as usize,
        AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS as usize,
        AMS_MEL_IR_HEALTH_SELECT_BIT_STATUS as usize,
        AMS_MEL_IR_HEALTH_SELECT_SUBSYSTEM_STATUS as usize,
        AMS_MEL_IR_HEALTH_SELECT_DISCRETE_STATUS as usize,
        AMS_MEL_IR_HEALTH_SELECT_SECURITY_AUDIT as usize,
        AMS_MEL_IR_HEALTH_SELECT_MFA_STATUS_DETAILED as usize,
        AMS_MEL_IR_COMMAND_NOT_SET as usize,
        AMS_MEL_IR_COMMAND_RECEIVED as usize,
        AMS_MEL_IR_COMMAND_ACCEPTED as usize,
        AMS_MEL_IR_COMMAND_REJECTED as usize,
        AMS_MEL_IR_COMMAND_CANCELLED as usize,
        AMS_MEL_IR_CANNOT_COMPLY_NOT_SET as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ATTEMPTS as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ENDURANCE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_CLASSIFICATION as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_FOR_FOV_LIMIT as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_GATING as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_MANEUVER_LIMIT as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OP as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_OCCLUSION as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_RANGE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PERFORMANCE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_RF as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_ROUTE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SAFETY as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TARGET_ANGLE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_TIME as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CONSTRAINT_SYSTEM as usize,
        AMS_MEL_IR_CANNOT_COMPLY_INFEASIBLE_ROUTE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_MISSION_EVENT as usize,
        AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS as usize,
        AMS_MEL_IR_CANNOT_COMPLY_STATE_OR_SETTINGS_CHANGE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_UNAVAILABLE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_FAULT as usize,
        AMS_MEL_IR_CANNOT_COMPLY_SYSTEM_CONFLICT as usize,
        AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_UNAVAILABLE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_SUBSYSTEM_FAULT as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_FAULT as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_PRECEDENCE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CAPABILITY_UNAVAILABLE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_INSUFFICIENT_RESOURCES as usize,
        AMS_MEL_IR_CANNOT_COMPLY_RANKING as usize,
        AMS_MEL_IR_CANNOT_COMPLY_WEATHER as usize,
        AMS_MEL_IR_CANNOT_COMPLY_INELIGIBLE_CONTROL_SOURCE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_PREDECESSOR as usize,
        AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_ALL_OR_NOTHING as usize,
        AMS_MEL_IR_CANNOT_COMPLY_DEPENDENCY_EITHER_OR as usize,
        AMS_MEL_IR_CANNOT_COMPLY_INIT_CRITERIA_NOT_MET as usize,
        AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN_ID as usize,
        AMS_MEL_IR_CANNOT_COMPLY_INVALID_INPUT_PARAMETER as usize,
        AMS_MEL_IR_CANNOT_COMPLY_INPUT_OTHER as usize,
        AMS_MEL_IR_CANNOT_COMPLY_MDF_ACTIVATION_ERROR as usize,
        AMS_MEL_IR_CANNOT_COMPLY_MULTIPLE as usize,
        AMS_MEL_IR_CANNOT_COMPLY_CANCELLED as usize,
        AMS_MEL_IR_CANNOT_COMPLY_OTHER as usize,
        AMS_MEL_IR_CANNOT_COMPLY_UNKNOWN as usize,
        AMS_MEL_IR_CANNOT_COMPLY_ABORTED as usize,
        AMS_MEL_IR_CANNOT_COMPLY_ALIGNMENT_MANEUVER as usize,
        AMS_MEL_BIT_CONTROL_NOT_SET as usize,
        AMS_MEL_BIT_CONTROL_SUBSYSTEM_BIT_COMMAND as usize,
        AMS_MEL_BIT_CONTROL_SUBSYSTEM_STATE_COMMAND as usize,
        AMS_MEL_BIT_CONTROL_SUBSYSTEM_INITIATED as usize,
        AMS_MEL_BIT_RESULT_NOT_SET as usize,
        AMS_MEL_BIT_RESULT_PASS as usize,
        AMS_MEL_BIT_RESULT_FAIL as usize,
        AMS_MEL_BIT_RESULT_INTERRUPTED as usize,
        AMS_MEL_BIT_RESULT_NOT_TESTED as usize,
        AMS_MEL_FAULT_SEVERITY_NOT_SET as usize,
        AMS_MEL_FAULT_SEVERITY_NOMINAL as usize,
        AMS_MEL_FAULT_SEVERITY_CAUTION as usize,
        AMS_MEL_FAULT_SEVERITY_WARNING as usize,
        AMS_MEL_FAULT_SEVERITY_FAILED as usize,
        AMS_MEL_FAULT_STATE_NOT_SET as usize,
        AMS_MEL_FAULT_STATE_SET as usize,
        AMS_MEL_FAULT_STATE_CLEARED as usize,
        AMS_MEL_FAULT_STATE_UNKNOWN as usize,
    ]);
    layout!(expected, AmsMelUciIdSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrCommandStatusV1,
        command_id,
        state,
        reason_id,
        reason_description
    );
    layout!(
        expected,
        AmsMelBitTypeV1,
        bit_id,
        accepted_interface,
        bit_item_names,
        subsystem_component_ids,
        expected_duration_ns
    );
    layout!(expected, AmsMelBitTypeSpanV1, data, size);
    layout!(expected, AmsMelBitConfigurationV1, bit_types);
    layout!(
        expected,
        AmsMelActiveBitV1,
        bit_id,
        estimated_completion_time_ns,
        estimated_percent_complete
    );
    layout!(expected, AmsMelActiveBitSpanV1, data, size);
    layout!(
        expected,
        AmsMelCompletedBitItemV1,
        bit_item_name,
        result,
        fail_reason
    );
    layout!(expected, AmsMelCompletedBitItemSpanV1, data, size);
    layout!(
        expected,
        AmsMelCompletedBitV1,
        bit_id,
        time_tag_ns,
        result,
        fail_reason,
        bit_items
    );
    layout!(expected, AmsMelCompletedBitSpanV1, data, size);
    layout!(expected, AmsMelFaultDataV1, key, value, format, units);
    layout!(expected, AmsMelFaultDataSpanV1, data, size);
    layout!(
        expected,
        AmsMelFaultAmbiguityGroupV1,
        diagnostic_test_ids,
        component_ids
    );
    layout!(expected, AmsMelFaultAmbiguityGroupSpanV1, data, size);
    layout!(
        expected,
        AmsMelFaultV1,
        fault_id,
        severity,
        state,
        fault_data,
        detection_time_ns,
        fault_code,
        fault_description,
        component_ids,
        ambiguity_groups
    );
    layout!(expected, AmsMelFaultSpanV1, data, size);
    layout!(
        expected,
        AmsMelBitStatusV1,
        active_bits,
        completed_bits,
        faults
    );
    layout!(
        expected,
        AmsMelIrC2MetadataEventV1,
        kind,
        command_status,
        bit_configuration,
        bit_status,
        channel_comms_test
    );
    layout!(
        expected,
        AmsMelIrC2MetadataCountersV1,
        events_received,
        events_dropped_queue_full,
        malformed_or_unsupported
    );
    layout!(expected, AmsMelIrBadPixelV1, row, column, reason);
    layout!(expected, AmsMelIrBadPixelSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrBadPixelListV1,
        reported_size,
        reported_count,
        pixels
    );
    layout!(expected, AmsMelIrAzElV1, azimuth_rad, elevation_rad);
    layout!(
        expected,
        AmsMelIrLineOfSightReportV1,
        system_time_ns,
        pointing_angle,
        pointing_angle_rates,
        at_speed,
        in_tolerance,
        platform_attitude,
        validity_flag_bitfield,
        image_rotation_rad
    );
    layout!(
        expected,
        AmsMelIrLineOfSightEulerV1,
        system_time_ns,
        attitude,
        attitude_rates
    );
    layout!(
        expected,
        AmsMelIrNavigationResponseV1,
        system_time_ns,
        command_id,
        request_id
    );
    layout!(
        expected,
        AmsMelIrImageMetadataEventV1,
        kind,
        bad_pixel_list,
        line_of_sight_report,
        line_of_sight_euler,
        navigation_response
    );
    layout!(
        expected,
        AmsMelIrChannelCommsTestReportV1,
        command_id,
        request_id
    );
    layout!(
        expected,
        AmsMelIrChannelCommsTestRequestV1,
        command_id,
        channel_id,
        request_id
    );
    layout!(
        expected,
        AmsMelIrChannelCommsTestResultV1,
        command_id,
        request_id,
        error_code
    );
    layout!(
        expected,
        AmsMelIrBandInfoV1,
        kind,
        min_wavelength_m,
        max_wavelength_m
    );
    layout!(expected, AmsMelIrBandInfoSpanV1, data, size);
    layout!(expected, AmsMelIrImageBandV1, band_index, bands);
    layout!(expected, AmsMelIrImageBandSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrChannelCapabilityV1,
        channel_id,
        height,
        width,
        bit_depth,
        row_pitch,
        buffer_size,
        image_size,
        number_of_bands,
        pixel_format,
        sensor_types,
        platform_id,
        sensor_location,
        channel_types,
        task_schedule_depth,
        odc_available,
        nuc_available,
        metadata_capabilities,
        image_bands,
        nav_frames
    );
    layout!(
        expected,
        AmsMelIrHealthConfigV1,
        channel_id,
        channel_type,
        platform_id,
        sensor_location
    );
    layout!(expected, AmsMelEulerV1, roll, pitch, yaw);
    layout!(expected, AmsMelForeignKeyV1, key, system_name);
    layout!(
        expected,
        AmsMelInstallationDetailsV1,
        location,
        orientation,
        boresight
    );
    layout!(expected, AmsMelTemperatureStatusV1, temperature_c, state);
    layout!(
        expected,
        AmsMelMfaComponentV1,
        component_id,
        state,
        temperature,
        installation_location_id,
        installation_details
    );
    layout!(expected, AmsMelMfaComponentSpanV1, data, size);
    layout!(
        expected,
        AmsMelAboutV1,
        model,
        serial_number,
        software_version,
        bootloader_software_version,
        hardware_version
    );
    layout!(
        expected,
        AmsMelMfaStatusV1,
        state,
        state_description,
        mode_description,
        transition_status,
        about,
        components
    );
    layout!(
        expected,
        AmsMelIrSubsystemDepInfoV1,
        subsystem_id,
        criticality,
        failure
    );
    layout!(expected, AmsMelIrSubsystemDepInfoSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrVersionV1,
        source,
        major_revision,
        minor_revision,
        engineering_revision
    );
    layout!(
        expected,
        AmsMelIrSubsystemCsciInfoV1,
        csci,
        mode,
        version,
        criticality,
        failure,
        bit_report,
        connection_established
    );
    layout!(expected, AmsMelIrSubsystemCsciInfoSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrSubsystemStatusV1,
        subsystem_id,
        criticality,
        status_sequence_number,
        failure,
        subsystem_count,
        subsystems,
        csci_count,
        csci
    );
    layout!(expected, AmsMelNameValuePairV1, name, value);
    layout!(expected, AmsMelNameValuePairSpanV1, data, size);
    layout!(
        expected,
        AmsMelSecurityArtifactV1,
        component_id,
        associated_id
    );
    layout!(expected, AmsMelSecurityArtifactSpanV1, data, size);
    layout!(
        expected,
        AmsMelSecurityEventV1,
        kind,
        category,
        details,
        subsystem_id,
        service_id,
        mdf_id
    );
    layout!(
        expected,
        AmsMelSecurityAuditRecordV1,
        security_event_id,
        event_timestamp_ns,
        subsystem_id,
        artifacts,
        event,
        outcome,
        severity
    );
    layout!(
        expected,
        AmsMelIrHealthMetadataEventV1,
        kind,
        mfa_status,
        bit_status,
        subsystem_status,
        discrete_status,
        security_audit,
        mfa_status_detailed
    );
    expected.extend([
        size_of::<*mut AmsMelIrC2Metadata>(),
        align_of::<*mut AmsMelIrC2Metadata>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrC2MetadataEvent>(),
        align_of::<*mut AmsMelIrC2MetadataEvent>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrImageMetadata>(),
        align_of::<*mut AmsMelIrImageMetadata>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrImageMetadataEvent>(),
        align_of::<*mut AmsMelIrImageMetadataEvent>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrChannelCommsRequest>(),
        align_of::<*mut AmsMelIrChannelCommsRequest>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrChannelCapability>(),
        align_of::<*mut AmsMelIrChannelCapability>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrHealth>(),
        align_of::<*mut AmsMelIrHealth>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrHealthMetadata>(),
        align_of::<*mut AmsMelIrHealthMetadata>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrHealthMetadataEvent>(),
        align_of::<*mut AmsMelIrHealthMetadataEvent>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrNavigationRequest>(),
        align_of::<*mut AmsMelIrNavigationRequest>(),
    ]);
    expected.extend([
        AMS_MEL_POSITION_SOLUTION_NOT_SET as usize,
        AMS_MEL_POSITION_SOLUTION_ALIGNING as usize,
        AMS_MEL_POSITION_SOLUTION_FREE_INERTIAL as usize,
        AMS_MEL_POSITION_SOLUTION_GPS as usize,
        AMS_MEL_POSITION_SOLUTION_BLENDED as usize,
        AMS_MEL_POSITION_SOLUTION_MAX_EXCLUSIVE as usize,
    ]);
    layout!(expected, AmsMelNorthEastDownV1, north, east, down);
    layout!(
        expected,
        AmsMelAttitudeRateV1,
        attitude_rate,
        attitude_rate_time_ns
    );
    layout!(
        expected,
        AmsMelPositionVelocityCovarianceV1,
        position_position_pn_pn,
        position_position_pn_pe,
        position_position_pn_pd,
        position_position_pe_pe,
        position_position_pe_pd,
        position_position_pd_pd,
        position_velocity_pn_vn,
        position_velocity_pn_ve,
        position_velocity_pn_vd,
        position_velocity_pe_ve,
        position_velocity_pe_vd,
        position_velocity_pd_vd,
        velocity_velocity_vn_vn,
        velocity_velocity_vn_ve,
        velocity_velocity_vn_vd,
        velocity_velocity_ve_ve,
        velocity_velocity_ve_vd,
        velocity_velocity_vd_vd
    );
    layout!(
        expected,
        AmsMelNavigationReportV1,
        system_time_ns,
        state,
        latitude_rad,
        longitude_rad,
        altitude_m,
        attitude,
        attitude_rate,
        speed,
        acceleration,
        wander_angle_rad,
        magnetic_heading,
        altitude_msl,
        position_velocity_covariance_uncertainty
    );
    layout!(expected, AmsMelIrNavigationResultV1, response, error_code);
    expected.extend([
        size_of::<*mut AmsMelIrInstrumentation>(),
        align_of::<*mut AmsMelIrInstrumentation>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrInstrumentationRequest>(),
        align_of::<*mut AmsMelIrInstrumentationRequest>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrInstrumentationMetadata>(),
        align_of::<*mut AmsMelIrInstrumentationMetadata>(),
    ]);
    expected.extend([
        size_of::<*mut AmsMelIrInstrumentationMetadataEvent>(),
        align_of::<*mut AmsMelIrInstrumentationMetadataEvent>(),
    ]);
    expected.extend([
        AMS_MEL_IR_PRIORITY_NORMAL as usize,
        AMS_MEL_IR_PRIORITY_DEBUG as usize,
        AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT as usize,
        AMS_MEL_IR_CHANNEL_INSTRUMENTATION as usize,
    ]);
    layout!(
        expected,
        AmsMelIrInstrumentationConfigV1,
        channel_id,
        channel_type,
        platform_id,
        sensor_location
    );
    layout!(
        expected,
        AmsMelIrInstrumentationLevelCommandV1,
        command_id,
        priority
    );
    layout!(
        expected,
        AmsMelIrInstrumentationReportV1,
        command_id,
        size,
        timestamp_ns,
        priority
    );
    layout!(
        expected,
        AmsMelIrInstrumentationResultV1,
        report,
        error_code
    );
    layout!(
        expected,
        AmsMelIrInstrumentationMetadataEventV1,
        kind,
        report
    );
    expected.extend([
        size_of::<*mut AmsMelIrTrack>(),
        align_of::<*mut AmsMelIrTrack>(),
    ]);
    expected.extend([AMS_MEL_IR_CHANNEL_IRST_TRACK as usize]);
    layout!(
        expected,
        AmsMelIrTrackConfigV1,
        channel_id,
        channel_type,
        platform_id,
        sensor_location
    );
    expected.extend([
        size_of::<*mut AmsMelIrTrackMetadata>(),
        align_of::<*mut AmsMelIrTrackMetadata>(),
        size_of::<*mut AmsMelIrTrackMetadataEvent>(),
        align_of::<*mut AmsMelIrTrackMetadataEvent>(),
        AMS_MEL_IR_TRACK_STATE_IDLE as usize,
        AMS_MEL_IR_TRACK_STATE_DETECTED as usize,
        AMS_MEL_IR_TRACK_STATE_COAST as usize,
        AMS_MEL_IR_TRACK_STATE_DROPPED as usize,
        AMS_MEL_IR_TRACK_MODE_IDLE as usize,
        AMS_MEL_IR_TRACK_MODE_SCAN as usize,
        AMS_MEL_IR_TRACK_MODE_STARE as usize,
        AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT as usize,
        AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA as usize,
        AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE as usize,
        AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE as usize,
        AMS_MEL_IR_MAX_CANDIDATE_OBJECTS as usize,
        AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE as usize,
        AMS_MEL_IR_CANDIDATE_BACKGROUND_SAMPLES as usize,
        AMS_MEL_IR_HOT_REGION_INVALID as usize,
        AMS_MEL_IR_HOT_REGION_FLARE as usize,
        AMS_MEL_IR_HOT_REGION_SOLAR as usize,
        AMS_MEL_IR_HOT_REGION_MASK as usize,
    ]);
    layout!(expected, AmsMelIrRowColV1, row, column);
    layout!(
        expected,
        AmsMelIrHotRegionV1,
        kind,
        size,
        top,
        left,
        right,
        bottom
    );
    layout!(expected, AmsMelIrHotRegionSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrCandidateObjectHeaderV1,
        number_of_cos,
        stack_frame_index,
        cfar,
        validity_flag_bitfield,
        tov_utc_ns
    );
    layout!(
        expected,
        AmsMelIrCandidateObjectV1,
        system_time_ns,
        detection_category,
        sensor_index,
        subpixel,
        intensity,
        sensor_relative_unit,
        signal_to_interference_ratio,
        signal_to_noise_ratio
    );
    layout!(expected, AmsMelIrCandidateObjectSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrCandidateObjectMessageV1,
        header,
        inertial_state,
        hot_regions,
        candidate_objects
    );
    layout!(
        expected,
        AmsMelIrTrackReportV1,
        system_time_ns,
        activity_id,
        measured_ned,
        measured_intensity,
        measured_snr,
        filtered_ned,
        filtered_intensity,
        filtered_snr,
        range_m,
        range_error_m,
        spatial_extent_rad,
        track_quality,
        clutter,
        age_ns,
        state,
        mode
    );
    layout!(
        expected,
        AmsMelIrRequestSystemTrackDataV1,
        system_time_ns,
        command_id,
        request_id,
        track_id
    );
    /* The frozen v1 record has exactly these three members. An appended field
     * would change the probed size and shift nothing else's offsets here, so
     * this comparison against the authoritative C probe is what detects a
     * future accidental v1 growth. */
    layout!(
        expected,
        AmsMelIrTrackMetadataEventV1,
        kind,
        track_report,
        request_system_track_data
    );
    /* The frozen v2 record has exactly these two members. An appended field
     * would change the probed size, so this comparison against the
     * authoritative C probe is what detects a future accidental v2 growth. */
    layout!(
        expected,
        AmsMelIrTrackMetadataEventV2,
        base,
        candidate_object_message
    );
    layout!(expected, AmsMelIrCandidateBackgroundV1, samples);
    layout!(
        expected,
        AmsMelIrCandidateObjectPreProcV1,
        system_time_ns,
        detection_category,
        sensor_index,
        subpixel,
        intensity,
        sensor_relative_unit,
        signal_to_interference_ratio,
        signal_to_noise_ratio,
        candidate_object_with_background,
        clutter,
        candidate_object_quality,
        sir_delta,
        inertial_state,
        edge,
        az_sigma,
        el_sigma,
        background_normalizer
    );
    layout!(expected, AmsMelIrCandidateObjectPreProcSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrCandidateObjectPreProcMessageV1,
        header,
        inertial_state,
        hot_regions,
        candidate_object_preprocs
    );
    layout!(
        expected,
        AmsMelIrTrackMetadataEventV3,
        base,
        candidate_object_preproc_message
    );
    expected.extend([
        size_of::<*mut AmsMelIrTrackUpdateRequest>(),
        align_of::<*mut AmsMelIrTrackUpdateRequest>(),
        AMS_MEL_IR_TRACK_STATUS_CREATE as usize,
        AMS_MEL_IR_TRACK_STATUS_UPDATE as usize,
        AMS_MEL_IR_TRACK_STATUS_PREDICT as usize,
        AMS_MEL_IR_TRACK_STATUS_DELETE as usize,
    ]);
    layout!(
        expected,
        AmsMelIrTrackCovarianceV1,
        xx,
        xy,
        xz,
        x_vx,
        x_vy,
        x_vz,
        yy,
        yz,
        y_vx,
        y_vy,
        y_vz,
        zz,
        z_vx,
        z_vy,
        z_vz,
        vx_vx,
        vx_vy,
        vx_vz,
        vy_vy,
        vy_vz,
        vz_vz
    );
    layout!(
        expected,
        AmsMelIrTrackDataUpdateV1,
        platform_id,
        capability_uuid,
        activity_uuid,
        track_id,
        entity_uuid,
        track_status,
        time_of_validity_seconds,
        time_of_last_update_seconds,
        track_position_ecef,
        track_velocity_ecef,
        covariance,
        maneuver_probability,
        track_quality
    );
    layout!(expected, AmsMelIrTrackUpdateResultV1, status, error_code);
    expected.extend([
        size_of::<*mut AmsMelIrTrackSystemResponseRequest>(),
        align_of::<*mut AmsMelIrTrackSystemResponseRequest>(),
    ]);
    layout!(
        expected,
        AmsMelIrSystemTrackDataResponseV1,
        system_time_ns,
        command_id,
        request_id,
        track_id,
        range_m,
        range_rate_mps,
        range_error_m,
        range_rate_error_mps,
        az_el_valid,
        range_valid,
        inertial_az_el,
        az_el_error
    );
    layout!(
        expected,
        AmsMelIrTrackSystemResponseResultV1,
        status,
        error_code
    );
    // Task 033B RF DataMEL.
    expected.extend([
        size_of::<*mut AmsMelRfAdmin>(),
        align_of::<*mut AmsMelRfAdmin>(),
        size_of::<*mut AmsMelRfC2>(),
        align_of::<*mut AmsMelRfC2>(),
        size_of::<*mut AmsMelRfVaRequest>(),
        align_of::<*mut AmsMelRfVaRequest>(),
        size_of::<*mut AmsMelRfVa>(),
        align_of::<*mut AmsMelRfVa>(),
    ]);
    layout!(
        expected,
        AmsMelRfVaConfigV1,
        va_definition_id,
        priority,
        local_function_info,
        va_definition_file_info,
        capability_ids
    );
    layout!(expected, AmsMelRfVaResultV1, error_code);
    layout!(
        expected,
        AmsMelRfVaInfoV1,
        va_instance_ids,
        element_group_labels,
        is_single_group
    );
    expected.extend([
        size_of::<AmsMelRfVirtualApertureStatus>(),
        align_of::<AmsMelRfVirtualApertureStatus>(),
        size_of::<*mut AmsMelRfVaInstanceList>(),
        align_of::<*mut AmsMelRfVaInstanceList>(),
        size_of::<*mut AmsMelRfVaInstanceStatusReport>(),
        align_of::<*mut AmsMelRfVaInstanceStatusReport>(),
    ]);
    layout!(
        expected,
        AmsMelRfVaLocalFunctionStatusV1,
        local_function_type_id,
        statuses
    );
    layout!(expected, AmsMelRfVaLocalFunctionStatusSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfVaInstanceStatusReportV1,
        va_instance_id,
        status,
        local_functions
    );
    expected.extend([
        size_of::<*mut AmsMelRfJobRequest>(),
        align_of::<*mut AmsMelRfJobRequest>(),
        size_of::<*mut AmsMelRfJob>(),
        align_of::<*mut AmsMelRfJob>(),
    ]);
    layout!(expected, AmsMelU64SpanV1, data, size);
    layout!(
        expected,
        AmsMelRfRxElementGroupConfigV1,
        label,
        desired_duty_factor,
        expected_center_frequencies,
        endpoint_ids,
        data_pipe_label
    );
    layout!(
        expected,
        AmsMelRfJobRequestConfigV1,
        request_id,
        priority,
        precedence_within_priority,
        is_interruptable,
        instance_selection,
        rx_group
    );
    layout!(
        expected,
        AmsMelRfUtcTimeV1,
        seconds,
        fractional_femtoseconds
    );
    layout!(
        expected,
        AmsMelRfRxDataPipeEndpointConfigV1,
        data_pipe_label,
        endpoint_ids
    );
    layout!(expected, AmsMelRfRxDataPipeEndpointConfigSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfRxElementGroupConfigV2,
        label,
        desired_duty_factor,
        expected_center_frequencies,
        data_pipe_endpoint_configs
    );
    layout!(expected, AmsMelRfRxElementGroupConfigSpanV2, data, size);
    layout!(
        expected,
        AmsMelRfJobRequestConfigV2,
        request_id,
        priority,
        precedence_within_priority,
        is_interruptable,
        instance_selection,
        rx_groups,
        min_start_time,
        max_complete_time,
        duration_femtoseconds,
        capability_id,
        activity_id,
        tx_power_mode_ids,
        lookahead_femtoseconds
    );
    expected.extend([
        size_of::<AmsMelRfPointingKind>(),
        align_of::<AmsMelRfPointingKind>(),
        AMS_MEL_RF_POINTING_ECEF as usize,
        AMS_MEL_RF_POINTING_LLA as usize,
        AMS_MEL_RF_POINTING_PLATFORM_RELATIVE as usize,
        AMS_MEL_RF_POINTING_FACE_RELATIVE as usize,
        AMS_MEL_RF_POINTING_BASELINE_RELATIVE as usize,
    ]);
    layout!(expected, AmsMelRfVector3V1, x, y, z);
    layout!(expected, AmsMelRfAzElV1, azimuth_rad, elevation_rad);
    layout!(
        expected,
        AmsMelRfEcefPointingV1,
        location_m,
        velocity_mps,
        time_of_validity
    );
    layout!(
        expected,
        AmsMelRfLlaPointingV1,
        latitude_rad,
        longitude_rad,
        altitude_m,
        velocity_north_mps,
        velocity_east_mps,
        velocity_down_mps,
        time_of_validity
    );
    layout!(
        expected,
        AmsMelRfPointingV1,
        kind,
        ecef,
        lla,
        platform_relative,
        face_relative,
        baseline_relative_conic_rad
    );
    layout!(expected, AmsMelRfPointingSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfRxElementGroupConfigV3,
        group,
        expected_pointing_angles
    );
    layout!(expected, AmsMelRfRxElementGroupConfigSpanV3, data, size);
    layout!(
        expected,
        AmsMelRfJobRequestConfigV3,
        request_id,
        priority,
        precedence_within_priority,
        is_interruptable,
        instance_selection,
        rx_groups,
        min_start_time,
        max_complete_time,
        duration_femtoseconds,
        capability_id,
        activity_id,
        tx_power_mode_ids,
        lookahead_femtoseconds,
        has_estimated_stab_point,
        estimated_stab_point
    );
    layout!(
        expected,
        AmsMelRfTxElementGroupConfigV1,
        label,
        tx_power_level,
        desired_duty_factor,
        expected_center_frequencies
    );
    layout!(expected, AmsMelRfJobElementGroupConfigV4, mode, rx, tx);
    layout!(expected, AmsMelRfJobElementGroupConfigSpanV4, data, size);
    layout!(
        expected,
        AmsMelRfJobRequestConfigV4,
        request_id,
        priority,
        precedence_within_priority,
        is_interruptable,
        instance_selection,
        element_groups,
        min_start_time,
        max_complete_time,
        duration_femtoseconds,
        capability_id,
        activity_id,
        tx_power_mode_ids,
        lookahead_femtoseconds,
        has_estimated_stab_point,
        estimated_stab_point
    );
    layout!(expected, AmsMelRfJobResultV1, error_code);
    layout!(
        expected,
        AmsMelRfJobInfoV1,
        actual_start_seconds,
        actual_start_femtoseconds,
        total_job_duration_femtoseconds,
        va_instance_id,
        va_definition_id,
        job_details_id,
        job_request_id,
        lookahead_femtoseconds,
        rx_stream_ids
    );
    expected.extend([
        size_of::<AmsMelRfJobStatus>(),
        align_of::<AmsMelRfJobStatus>(),
        size_of::<AmsMelRfCancelError>(),
        align_of::<AmsMelRfCancelError>(),
        AMS_MEL_RF_JOB_STATUS_NONE as usize,
        AMS_MEL_RF_JOB_STATUS_IN_PROGRESS as usize,
        AMS_MEL_RF_JOB_STATUS_COMPLETE as usize,
        AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_ID as usize,
        AMS_MEL_RF_JOB_STATUS_FAILED_INTERRUPTED as usize,
        AMS_MEL_RF_JOB_STATUS_FAILED_INVALID_STATE as usize,
        AMS_MEL_RF_CANCEL_ERROR_NONE as usize,
    ]);
    expected.push(AMS_MEL_RF_JOB_INTERVAL_CONTINUE_FROM_PREVIOUS_FS as usize);
    layout!(
        expected,
        AmsMelRfReceiveEventConfigV1,
        event_id,
        element_group_label,
        start_femtoseconds,
        duration_femtoseconds,
        center_frequency_hz,
        sample_frequency_hz,
        agc_processing_iterations,
        ignored_post_agc_iterations,
        max_extension_femtoseconds
    );
    layout!(expected, AmsMelRfReceiveEventConfigSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfJobIntervalConfigV1,
        interval_start_femtoseconds,
        interval_id,
        interval_starting_gap_femtoseconds,
        sequence_duration_femtoseconds,
        sequence_repeat_count,
        calibration_duration_femtoseconds,
        interval_ending_gap_femtoseconds,
        phase_coherence_with_prior,
        iterations_per_signal,
        max_data_rate_bps,
        max_sample_rate_hz,
        job_details_id,
        receive_events
    );
    layout!(expected, AmsMelRfJobIntervalConfigSpanV1, data, size);
    layout!(expected, AmsMelRfJobCancelResultV1, cancelled, error_code);
    expected.extend([
        size_of::<AmsMelRfMfaState>(),
        align_of::<AmsMelRfMfaState>(),
        size_of::<*mut AmsMelRfData>(),
        align_of::<*mut AmsMelRfData>(),
        size_of::<*mut AmsMelRfMfaInfo>(),
        align_of::<*mut AmsMelRfMfaInfo>(),
        size_of::<AmsMelRfJobDataFormat>(),
        align_of::<AmsMelRfJobDataFormat>(),
    ]);
    expected.extend(
        [
            AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT8,
            AMS_MEL_RF_JOB_DATA_FORMAT_DIRECT_INT16,
            AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT8,
            AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16,
            AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_SMALL,
            AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_MEDIUM,
            AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_LARGE,
            AMS_MEL_RF_JOB_DATA_FORMAT_AMS_VITA_EXTRA_LARGE,
            AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE1,
            AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE2,
            AMS_MEL_RF_JOB_DATA_FORMAT_PDW_TYPE3,
            AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE1,
            AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE2,
            AMS_MEL_RF_JOB_DATA_FORMAT_LF_TYPE3,
        ]
        .map(|value| value as usize),
    );
    layout!(expected, AmsMelRfFrequencyRangeV1, min_hz, max_hz);
    layout!(expected, AmsMelRfFrequencyRangeSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfFaceInfoV1,
        face_id,
        supports_receive,
        supports_transmit,
        requires_endpoint_association,
        agc_processing_time_fs,
        min_job_request_lead_time_fs,
        max_job_request_lead_time_fs,
        min_job_detail_lead_time_fs,
        tx_rx_switching_time_fs,
        rx_tx_switching_time_fs,
        tx_tx_switching_time_fs,
        rx_rx_switching_time_fs,
        rx_frequency_ranges,
        tx_frequency_ranges,
        sample_frequency_ranges
    );
    layout!(expected, AmsMelRfFaceInfoSpanV1, data, size);
    layout!(expected, AmsMelRfEulerV1, roll_rad, pitch_rad, yaw_rad);
    layout!(
        expected,
        AmsMelRfComponentLocationV1,
        offset_x_m,
        offset_y_m,
        offset_z_m,
        key,
        system_name
    );
    layout!(
        expected,
        AmsMelRfPhysicalDataV1,
        antenna_height_m,
        antenna_width_m,
        lattice_angle_rad,
        location,
        orientation,
        boresight
    );
    layout!(
        expected,
        AmsMelRfTxPowerModeV1,
        tx_power_mode_id,
        is_linear_operation,
        tx_power_level,
        tx_frequency_ranges,
        max_tx_duty_factor,
        max_tx_pulse_width_ns,
        max_tx_atten,
        tx_atten_step_size
    );
    layout!(expected, AmsMelRfTxPowerModeSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfMfaInfoV1,
        reported_num_faces,
        contains_open_additions,
        scheduler_resolution_fs,
        max_user_defined_context_bytes,
        supported_data_formats,
        faces
    );
    // Task 033D RF ProductRxEndpoint ComplexINT16 receive.
    expected.extend([
        size_of::<*mut AmsMelRfProductRxRequest>(),
        align_of::<*mut AmsMelRfProductRxRequest>(),
        size_of::<*mut AmsMelRfProductRxEndpoint>(),
        align_of::<*mut AmsMelRfProductRxEndpoint>(),
        size_of::<*mut AmsMelRfProductRxEvent>(),
        align_of::<*mut AmsMelRfProductRxEvent>(),
    ]);
    layout!(
        expected,
        AmsMelRfProductRxConfigV1,
        data_format,
        region_size_bytes,
        queue_capacity,
        max_samples_per_event
    );
    layout!(expected, AmsMelRfComplexI16V1, real, imag);
    layout!(expected, AmsMelRfComplexI16SpanV1, data, size);
    layout!(
        expected,
        AmsMelRfProductRxMetadataV1,
        mel_protocol_version_id,
        va_definition_id,
        va_instance_id,
        job_details_id,
        job_interval_id,
        lf_type_id,
        lf_instance_id,
        phase_coherence_with_prior,
        first_rx_event_start_s,
        first_rx_event_start_fs,
        rx_stream_ids
    );
    layout!(
        expected,
        AmsMelRfProductRxEventV1,
        endpoint_id,
        data_format,
        samples,
        metadata
    );
    layout!(
        expected,
        AmsMelRfProductRxInfoV1,
        endpoint_id,
        assigned_data_format
    );
    layout!(expected, AmsMelRfProductRxRequestResultV1, error_code);
    layout!(
        expected,
        AmsMelRfProductRxCountersV1,
        callbacks_received,
        products_queued,
        products_dropped_queue_full,
        malformed_or_unsupported,
        allocation_failures,
        callbacks_after_close
    );
    layout!(
        expected,
        AmsMelRfJobIntervalConfigV2,
        interval,
        status_enable
    );
    layout!(expected, AmsMelRfJobIntervalConfigSpanV2, data, size);
    layout!(
        expected,
        AmsMelRfReceiveEventConfigV2,
        event,
        stab_point_index,
        applicable_rx_element_groups
    );
    layout!(expected, AmsMelRfReceiveEventConfigSpanV2, data, size);
    layout!(
        expected,
        AmsMelRfJobIntervalConfigV3,
        interval_start_femtoseconds,
        interval_id,
        interval_starting_gap_femtoseconds,
        sequence_duration_femtoseconds,
        sequence_repeat_count,
        calibration_duration_femtoseconds,
        interval_ending_gap_femtoseconds,
        phase_coherence_with_prior,
        iterations_per_signal,
        max_data_rate_bps,
        max_sample_rate_hz,
        job_details_id,
        status_enable,
        stab_points,
        receive_events
    );
    layout!(expected, AmsMelRfJobIntervalConfigSpanV3, data, size);
    layout!(expected, AmsMelRfStokesVectorV1, s0, s1, s2, s3);
    layout!(expected, AmsMelRfStokesVectorSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfReceiveEventConfigV3,
        event,
        polarization,
        polarization_beam_steer_correction,
        phase_offset_rad,
        execution_type,
        termination_type,
        allow_delay_start,
        iteration_hold_count,
        iteration_termination_count,
        channelization_enabled
    );
    layout!(expected, AmsMelRfReceiveEventConfigSpanV3, data, size);
    layout!(
        expected,
        AmsMelRfJobIntervalConfigV4,
        interval_start_femtoseconds,
        interval_id,
        interval_starting_gap_femtoseconds,
        sequence_duration_femtoseconds,
        sequence_repeat_count,
        calibration_duration_femtoseconds,
        interval_ending_gap_femtoseconds,
        phase_coherence_with_prior,
        iterations_per_signal,
        max_data_rate_bps,
        max_sample_rate_hz,
        job_details_id,
        status_enable,
        stab_points,
        receive_events,
        tx_power_mode_id,
        activity_id,
        execution_type
    );
    layout!(expected, AmsMelRfJobIntervalConfigSpanV4, data, size);
    layout!(expected, AmsMelRfPulseMOfNV1, m, n);
    layout!(
        expected,
        AmsMelRfPulseThresholdV1,
        leading_edge_db,
        trailing_edge_db
    );
    layout!(expected, AmsMelRfPulseThresholdSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfPulseDetectionSettingsV1,
        reference,
        leading_edge_m_of_n,
        trailing_edge_m_of_n,
        min_pulse_width_femtoseconds,
        timetag_amplitude_threshold,
        thresholds
    );
    layout!(
        expected,
        AmsMelRfReceiveEventConfigV4,
        event,
        has_pulse_detection_settings,
        pulse_detection_settings
    );
    layout!(expected, AmsMelRfReceiveEventConfigSpanV4, data, size);
    layout!(
        expected,
        AmsMelRfJobIntervalConfigV5,
        interval_start_femtoseconds,
        interval_id,
        interval_starting_gap_femtoseconds,
        sequence_duration_femtoseconds,
        sequence_repeat_count,
        calibration_duration_femtoseconds,
        interval_ending_gap_femtoseconds,
        phase_coherence_with_prior,
        iterations_per_signal,
        max_data_rate_bps,
        max_sample_rate_hz,
        job_details_id,
        status_enable,
        stab_points,
        receive_events,
        tx_power_mode_id,
        activity_id,
        execution_type
    );
    layout!(expected, AmsMelRfJobIntervalConfigSpanV5, data, size);

    layout!(
        expected,
        AmsMelRfJobEventLogEntryV1,
        event_id,
        trigger,
        time_seconds,
        time_fractional_femtoseconds
    );
    layout!(expected, AmsMelRfJobEventLogSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfJobIntervalStatusV1,
        interval_id,
        completion_status,
        event_log,
        activity_id
    );
    layout!(
        expected,
        AmsMelRfJobIntervalStatusOptionsV1,
        queue_capacity,
        max_event_log_entries,
        max_activity_id_bytes
    );
    layout!(
        expected,
        AmsMelRfJobIntervalStatusCountersV1,
        callback_entries,
        events_queued,
        events_delivered,
        queue_full_drops,
        malformed_drops,
        oversize_drops,
        allocation_failures,
        callbacks_after_close
    );
    expected.push(AMS_MEL_RF_INTERVAL_STATUS_NEVER as usize);
    expected.push(AMS_MEL_RF_INTERVAL_STATUS_ALWAYS as usize);
    expected.push(AMS_MEL_RF_INTERVAL_STATUS_ON_EXCEPTION as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_NONE as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_READY_FOR_NEXT_JOB_INTERVAL as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INTERRUPTED as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SPATIAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_SIGNAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_TEMPORAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_TX_EVENT_IDENTIFIER_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SPATIAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_SIGNAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_TEMPORAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_RX_EVENT_IDENTIFIER_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_SEQUENCE_TEMPORAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_SPATIAL_DATA as usize);
    expected.push(
        AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_SIGNAL_DATA as usize,
    );
    expected.push(
        AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_TEMPORAL_DATA as usize,
    );
    expected.push(
        AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_INTERVAL_EVENT_IDENTIFIER_DATA as usize,
    );
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_TEMPORAL_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_FAILED_INVALID_JOB_IDENTIFIER_DATA as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_COMPLETED as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_CANCELLED as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_LATE_CONTROLS as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_INVALID_CONTROLS as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_ANTENNA_FOV_ERROR as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_TRANSMIT_RF_INHIBITED as usize);
    expected.push(AMS_MEL_RF_INTERVAL_COMPLETION_STARTED as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_NONE as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_EVENT_EXTENDED as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_EVENT_TRIGGERED as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_EVENT_RESUMED as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_EVENT_CANCELLED as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_EVENT_INHIBITED as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_EVENT_DELAYED_START as usize);
    expected.push(AMS_MEL_RF_LOG_TRIGGER_EVENT_TYPE_NOT_SUPPORTED as usize);
    expected.push(AMS_MEL_OK as usize);
    expected.extend([
        size_of::<*mut AmsMelRfVaStatusSubscription>(),
        align_of::<*mut AmsMelRfVaStatusSubscription>(),
    ]);
    layout!(
        expected,
        AmsMelRfVaStatusSubscriptionStatisticsV1,
        callback_entries,
        callbacks_coalesced,
        notifications_delivered,
        callbacks_after_stop,
        pending,
        stopped
    );
    expected.extend([
        size_of::<*mut AmsMelRfElementGroupSnapshot>(),
        align_of::<*mut AmsMelRfElementGroupSnapshot>(),
        size_of::<AmsMelRfElementGroupMode>(),
        align_of::<AmsMelRfElementGroupMode>(),
        AMS_MEL_RF_ELEMENT_GROUP_MODE_RX as usize,
        AMS_MEL_RF_ELEMENT_GROUP_MODE_TX as usize,
    ]);
    layout!(
        expected,
        AmsMelRfElementGroupSnapshotOptionsV1,
        include_data_pipes
    );
    layout!(
        expected,
        AmsMelRfDataPipeInfoV1,
        lookup_label,
        label,
        associated_endpoint_ids
    );
    layout!(expected, AmsMelRfDataPipeInfoSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfElementGroupDescriptorV1,
        lookup_label,
        label,
        mode,
        max_rf_bandwidth_hz,
        max_sample_rate_samples_per_second,
        max_data_rate_bits_per_second,
        max_duty_factor,
        data_pipes
    );
    layout!(expected, AmsMelRfElementGroupDescriptorSpanV1, data, size);
    layout!(
        expected,
        AmsMelRfElementGroupSnapshotV1,
        data_pipes_included,
        descriptors
    );
    expected.extend([
        size_of::<*mut AmsMelRfVaLocalFunctionList>(),
        align_of::<*mut AmsMelRfVaLocalFunctionList>(),
        size_of::<*mut AmsMelRfVaLocalFunctionStatus>(),
        align_of::<*mut AmsMelRfVaLocalFunctionStatus>(),
    ]);
    layout!(
        expected,
        AmsMelRfVaLocalFunctionInfoV1,
        local_function_type_id,
        instance_count
    );
    layout!(expected, AmsMelRfVaLocalFunctionInfoSpanV1, data, size);
    expected.extend([
        size_of::<*mut AmsMelRfVaDataPipeConnectionsSnapshot>(),
        align_of::<*mut AmsMelRfVaDataPipeConnectionsSnapshot>(),
    ]);
    layout!(
        expected,
        AmsMelRfVaDataPipeGroupV1,
        element_group_lookup_label,
        data_pipes
    );
    layout!(expected, AmsMelRfVaDataPipeGroupSpanV1, data, size);
    layout!(expected, AmsMelRfVaDataPipeConnectionsSnapshotV1, groups);
    layout!(
        expected,
        AmsMelIrCameraCommandV1,
        command_id,
        system_time_ns,
        image_type,
        width,
        height,
        frame_rate_hz,
        integration_time_ns,
        row_offset,
        column_offset,
        direction,
        number_of_stages
    );
    layout!(
        expected,
        AmsMelIrCameraCommandResponseV1,
        command_id,
        size,
        timestamp_ns,
        command_success
    );
    layout!(
        expected,
        AmsMelIrCameraCommandResultV1,
        response,
        error_code
    );
    expected.extend([
        AMS_MEL_IR_SCAN_DIR_NEG_TO_POS_AZ as usize,
        AMS_MEL_IR_SCAN_DIR_POS_TO_NEG_AZ as usize,
    ]);
    layout!(
        expected,
        AmsMelIrCameraProtectCommandV1,
        command_id,
        response_time_ns,
        protect_flag
    );
    layout!(
        expected,
        AmsMelIrCameraProtectResponseV1,
        command_id,
        response_time_ns,
        command_response
    );
    layout!(
        expected,
        AmsMelIrCameraProtectResultV1,
        response,
        error_code
    );
    expected.extend([
        AMS_MEL_IR_CAMERA_PROTECT_OK as usize,
        AMS_MEL_IR_CAMERA_PROTECT_UNAVAILABLE as usize,
        AMS_MEL_IR_CAMERA_PROTECT_UNSUPPORTED as usize,
    ]);
    expected.extend([
        AMS_MEL_ABI_VERSION_MAJOR as usize,
        AMS_MEL_ABI_VERSION_MINOR as usize,
    ]);
    assert_eq!(actual, expected);
}

fn absolute(path: &Path) -> PathBuf {
    if path.is_absolute() {
        path.to_owned()
    } else {
        env::current_dir().expect("current directory").join(path)
    }
}

#[test]
fn physical_data_signatures() {
    let _: unsafe extern "C" fn(
        *const AmsMelRfData,
        u32,
        *mut *mut AmsMelRfPhysicalData,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_get_physical_data;
    let _: unsafe extern "C" fn(
        *const AmsMelRfPhysicalData,
        *mut *const AmsMelRfPhysicalDataV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_physical_data_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfPhysicalData,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_physical_data_close;
}

#[test]
fn local_function_signatures() {
    type BooleanQuery = unsafe extern "C" fn(
        *const AmsMelRfVa,
        *mut u32,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus;
    let _: BooleanQuery = ams_mel_rf_virtual_aperture_is_cached_waveform_supported;
    let _: BooleanQuery = ams_mel_rf_virtual_aperture_dynamic_weights_supported;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        *mut *mut AmsMelRfVaLocalFunctionList,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_local_functions;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVaLocalFunctionList,
        *mut AmsMelRfVaLocalFunctionInfoSpanV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_local_function_list_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVaLocalFunctionList,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_local_function_list_close;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVa,
        u32,
        u32,
        *mut *mut AmsMelRfVaLocalFunctionStatus,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_virtual_aperture_get_local_function_status;
    let _: unsafe extern "C" fn(
        *const AmsMelRfVaLocalFunctionStatus,
        *mut AmsMelU32SpanV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_local_function_status_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfVaLocalFunctionStatus,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_va_local_function_status_close;
}

#[test]
fn tx_power_mode_signatures() {
    use std::ffi::c_char;
    let _: unsafe extern "C" fn(
        *const AmsMelRfData,
        u32,
        *mut *mut AmsMelRfTxPowerModeSnapshot,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_get_tx_power_modes;
    let _: unsafe extern "C" fn(
        *const AmsMelRfData,
        u32,
        u32,
        *mut *mut AmsMelRfTxPowerModeSnapshot,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_data_get_tx_power_mode;
    let _: unsafe extern "C" fn(
        *const AmsMelRfTxPowerModeSnapshot,
        *mut AmsMelRfTxPowerModeSpanV1,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_tx_power_mode_snapshot_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfTxPowerModeSnapshot,
        *mut c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_tx_power_mode_snapshot_close;
}

#[test]
fn rx_interval_command_signatures() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        u32,
        u32,
        i64,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_extend_event;
    assert_eq!(AMS_MEL_RF_JOB_INTERVAL_CONTINUE_FROM_PREVIOUS_FS, 0);
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_flush;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_cancel_remaining_intervals;
}

#[test]
fn interval_status_signatures() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        *const AmsMelRfJobIntervalStatusOptionsV1,
        *mut *mut AmsMelRfJobIntervalStatus,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_interval_status_open;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJobIntervalStatus,
        u32,
        *mut *mut AmsMelRfJobIntervalStatusEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_interval_status_receive;
    let _: unsafe extern "C" fn(
        *const AmsMelRfJobIntervalStatus,
        *mut AmsMelRfJobIntervalStatusCountersV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_interval_status_get_counters;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfJobIntervalStatus,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_interval_status_close;
    let _: unsafe extern "C" fn(
        *const AmsMelRfJobIntervalStatusEvent,
        *mut *const AmsMelRfJobIntervalStatusV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_interval_status_event_view;
    let _: unsafe extern "C" fn(
        *mut *mut AmsMelRfJobIntervalStatusEvent,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_interval_status_event_close;
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV2,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals_v2;
}

#[test]
fn event_controls_signature() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV4,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals_v4;
    assert_eq!(
        [
            AMS_MEL_RF_EXECUTION_NORMAL,
            AMS_MEL_RF_EXECUTION_CONDITIONAL,
            AMS_MEL_RF_EVENT_TERMINATION_INHIBIT,
            AMS_MEL_RF_EVENT_TERMINATION_CANCEL
        ],
        [0, 1, 0, 1]
    );
}

#[test]
fn pulse_detection_signature() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV5,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals_v5;
    assert_eq!(
        [
            AMS_MEL_RF_PD_REFERENCE_DBQ,
            AMS_MEL_RF_PD_REFERENCE_DB_ABOVE_NOISE,
            AMS_MEL_RF_PD_REFERENCE_DB_BELOW_SATURATION,
            AMS_MEL_RF_PD_TIMETAG_50_PERCENT,
            AMS_MEL_RF_PD_TIMETAG_90_PERCENT
        ],
        [0, 1, 2, 0, 1]
    );
}

#[test]
fn lf_commands_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV6,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals_v6;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!("ams-mel-lf-layout-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/lf_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfLfAddressValueV1>(),
        align_of::<AmsMelRfLfAddressValueV1>(),
        offset_of!(AmsMelRfLfAddressValueV1, address),
        offset_of!(AmsMelRfLfAddressValueV1, value),
        size_of::<AmsMelRfLfAddressValueSpanV1>(),
        align_of::<AmsMelRfLfAddressValueSpanV1>(),
        offset_of!(AmsMelRfLfAddressValueSpanV1, data),
        offset_of!(AmsMelRfLfAddressValueSpanV1, size),
        size_of::<AmsMelRfLfCommandV1>(),
        align_of::<AmsMelRfLfCommandV1>(),
        offset_of!(AmsMelRfLfCommandV1, local_function_type_id),
        offset_of!(AmsMelRfLfCommandV1, local_function_instance),
        offset_of!(AmsMelRfLfCommandV1, address_values),
        size_of::<AmsMelRfLfCommandSpanV1>(),
        align_of::<AmsMelRfLfCommandSpanV1>(),
        offset_of!(AmsMelRfLfCommandSpanV1, data),
        offset_of!(AmsMelRfLfCommandSpanV1, size),
        size_of::<AmsMelRfJobIntervalConfigV6>(),
        align_of::<AmsMelRfJobIntervalConfigV6>(),
        offset_of!(AmsMelRfJobIntervalConfigV6, interval),
        offset_of!(AmsMelRfJobIntervalConfigV6, local_function_commands),
        size_of::<AmsMelRfJobIntervalConfigSpanV6>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV6>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV6, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV6, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn product_stream_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV7,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals_v7;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!(
        "ams-mel-product-stream-layout-{}",
        std::process::id()
    ));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/product_stream_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfProductStreamEndpointV1>(),
        align_of::<AmsMelRfProductStreamEndpointV1>(),
        offset_of!(AmsMelRfProductStreamEndpointV1, endpoint_id),
        offset_of!(AmsMelRfProductStreamEndpointV1, start_address),
        offset_of!(AmsMelRfProductStreamEndpointV1, max_bytes),
        size_of::<AmsMelRfProductStreamEndpointSpanV1>(),
        align_of::<AmsMelRfProductStreamEndpointSpanV1>(),
        offset_of!(AmsMelRfProductStreamEndpointSpanV1, data),
        offset_of!(AmsMelRfProductStreamEndpointSpanV1, size),
        size_of::<AmsMelRfProductStreamParamsV1>(),
        align_of::<AmsMelRfProductStreamParamsV1>(),
        offset_of!(AmsMelRfProductStreamParamsV1, applicable_rx_element_groups),
        offset_of!(AmsMelRfProductStreamParamsV1, endpoints),
        size_of::<AmsMelRfJobIntervalConfigV7>(),
        align_of::<AmsMelRfJobIntervalConfigV7>(),
        offset_of!(AmsMelRfJobIntervalConfigV7, interval),
        offset_of!(AmsMelRfJobIntervalConfigV7, has_product_stream_params),
        offset_of!(AmsMelRfJobIntervalConfigV7, product_stream_params),
        size_of::<AmsMelRfJobIntervalConfigSpanV7>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV7>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV7, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV7, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn endpoint_map_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV8,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_rx_intervals_v8;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!(
        "ams-mel-endpoint-map-layout-{}",
        std::process::id()
    ));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/endpoint_map_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfIntervalEndpointConnectionV1>(),
        align_of::<AmsMelRfIntervalEndpointConnectionV1>(),
        offset_of!(AmsMelRfIntervalEndpointConnectionV1, element_group_label),
        offset_of!(AmsMelRfIntervalEndpointConnectionV1, data_pipe_label),
        offset_of!(AmsMelRfIntervalEndpointConnectionV1, endpoint_id),
        size_of::<AmsMelRfIntervalEndpointConnectionSpanV1>(),
        align_of::<AmsMelRfIntervalEndpointConnectionSpanV1>(),
        offset_of!(AmsMelRfIntervalEndpointConnectionSpanV1, data),
        offset_of!(AmsMelRfIntervalEndpointConnectionSpanV1, size),
        size_of::<AmsMelRfJobIntervalConfigV8>(),
        align_of::<AmsMelRfJobIntervalConfigV8>(),
        offset_of!(AmsMelRfJobIntervalConfigV8, interval),
        offset_of!(AmsMelRfJobIntervalConfigV8, has_endpoint_connections),
        offset_of!(AmsMelRfJobIntervalConfigV8, endpoint_connections),
        size_of::<AmsMelRfJobIntervalConfigSpanV8>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV8>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV8, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV8, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn tx_events_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV9,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v9;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        env::temp_dir().join(format!("ams-mel-tx-events-layout-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/tx_events_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfTxEventConfigV1>(),
        align_of::<AmsMelRfTxEventConfigV1>(),
        offset_of!(AmsMelRfTxEventConfigV1, event_id),
        offset_of!(AmsMelRfTxEventConfigV1, element_group_label),
        offset_of!(AmsMelRfTxEventConfigV1, start_femtoseconds),
        offset_of!(AmsMelRfTxEventConfigV1, duration_femtoseconds),
        offset_of!(AmsMelRfTxEventConfigV1, center_frequency_hz),
        offset_of!(AmsMelRfTxEventConfigV1, stab_point_index),
        offset_of!(AmsMelRfTxEventConfigV1, applicable_tx_element_groups),
        offset_of!(AmsMelRfTxEventConfigV1, tx_attenuation_db),
        offset_of!(AmsMelRfTxEventConfigV1, rise_duration_femtoseconds),
        offset_of!(AmsMelRfTxEventConfigV1, fall_duration_femtoseconds),
        size_of::<AmsMelRfTxEventConfigSpanV1>(),
        align_of::<AmsMelRfTxEventConfigSpanV1>(),
        offset_of!(AmsMelRfTxEventConfigSpanV1, data),
        offset_of!(AmsMelRfTxEventConfigSpanV1, size),
        size_of::<AmsMelRfJobIntervalConfigV9>(),
        align_of::<AmsMelRfJobIntervalConfigV9>(),
        offset_of!(AmsMelRfJobIntervalConfigV9, interval),
        offset_of!(AmsMelRfJobIntervalConfigV9, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV9, transmit_events),
        size_of::<AmsMelRfJobIntervalConfigSpanV9>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV9>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV9, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV9, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn tx_controls_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV10,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v10;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        env::temp_dir().join(format!("ams-mel-tx-controls-layout-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/tx_controls_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfTxEventConfigV2>(),
        align_of::<AmsMelRfTxEventConfigV2>(),
        offset_of!(AmsMelRfTxEventConfigV2, event),
        offset_of!(AmsMelRfTxEventConfigV2, polarization),
        offset_of!(AmsMelRfTxEventConfigV2, polarization_beam_steer_correction),
        offset_of!(AmsMelRfTxEventConfigV2, phase_offset_rad),
        offset_of!(AmsMelRfTxEventConfigV2, execution_type),
        offset_of!(AmsMelRfTxEventConfigV2, termination_type),
        offset_of!(AmsMelRfTxEventConfigV2, allow_delay_start),
        offset_of!(AmsMelRfTxEventConfigV2, iteration_hold_count),
        offset_of!(AmsMelRfTxEventConfigV2, iteration_termination_count),
        offset_of!(AmsMelRfTxEventConfigV2, channelization_enabled),
        size_of::<AmsMelRfTxEventConfigSpanV2>(),
        align_of::<AmsMelRfTxEventConfigSpanV2>(),
        offset_of!(AmsMelRfTxEventConfigSpanV2, data),
        offset_of!(AmsMelRfTxEventConfigSpanV2, size),
        size_of::<AmsMelRfJobIntervalConfigV10>(),
        align_of::<AmsMelRfJobIntervalConfigV10>(),
        offset_of!(AmsMelRfJobIntervalConfigV10, interval),
        offset_of!(AmsMelRfJobIntervalConfigV10, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV10, transmit_events),
        size_of::<AmsMelRfJobIntervalConfigSpanV10>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV10>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV10, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV10, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn modulations_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV11,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v11;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable =
        env::temp_dir().join(format!("ams-mel-modulations-layout-{}", std::process::id()));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/modulations_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelDoubleSpanV1>(),
        align_of::<AmsMelDoubleSpanV1>(),
        offset_of!(AmsMelDoubleSpanV1, data),
        offset_of!(AmsMelDoubleSpanV1, size),
        size_of::<AmsMelI32SpanV1>(),
        align_of::<AmsMelI32SpanV1>(),
        offset_of!(AmsMelI32SpanV1, data),
        offset_of!(AmsMelI32SpanV1, size),
        size_of::<AmsMelRfModulationConfigV1>(),
        align_of::<AmsMelRfModulationConfigV1>(),
        offset_of!(AmsMelRfModulationConfigV1, kind),
        offset_of!(AmsMelRfModulationConfigV1, chip_duration_femtoseconds),
        offset_of!(AmsMelRfModulationConfigV1, phase_chips_rad),
        offset_of!(AmsMelRfModulationConfigV1, frequency_extent_hz),
        size_of::<AmsMelRfModulationConfigSpanV1>(),
        align_of::<AmsMelRfModulationConfigSpanV1>(),
        offset_of!(AmsMelRfModulationConfigSpanV1, data),
        offset_of!(AmsMelRfModulationConfigSpanV1, size),
        size_of::<AmsMelRfTxEventConfigV3>(),
        align_of::<AmsMelRfTxEventConfigV3>(),
        offset_of!(AmsMelRfTxEventConfigV3, event),
        offset_of!(AmsMelRfTxEventConfigV3, has_modulation_indices),
        offset_of!(AmsMelRfTxEventConfigV3, modulation_indices),
        size_of::<AmsMelRfTxEventConfigSpanV3>(),
        align_of::<AmsMelRfTxEventConfigSpanV3>(),
        offset_of!(AmsMelRfTxEventConfigSpanV3, data),
        offset_of!(AmsMelRfTxEventConfigSpanV3, size),
        size_of::<AmsMelRfJobIntervalConfigV11>(),
        align_of::<AmsMelRfJobIntervalConfigV11>(),
        offset_of!(AmsMelRfJobIntervalConfigV11, interval),
        offset_of!(AmsMelRfJobIntervalConfigV11, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV11, transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV11, has_modulations),
        offset_of!(AmsMelRfJobIntervalConfigV11, modulations),
        size_of::<AmsMelRfJobIntervalConfigSpanV11>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV11>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV11, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV11, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn binary_modulations_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV12,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v12;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!(
        "ams-mel-binary-modulations-layout-{}",
        std::process::id()
    ));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/binary_modulations_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfModulationConfigV2>(),
        align_of::<AmsMelRfModulationConfigV2>(),
        offset_of!(AmsMelRfModulationConfigV2, modulation),
        offset_of!(AmsMelRfModulationConfigV2, binary_data),
        offset_of!(AmsMelRfModulationConfigV2, pulse_duration_femtoseconds),
        offset_of!(AmsMelRfModulationConfigV2, frequency_offset_hz),
        size_of::<AmsMelRfModulationConfigSpanV2>(),
        align_of::<AmsMelRfModulationConfigSpanV2>(),
        offset_of!(AmsMelRfModulationConfigSpanV2, data),
        offset_of!(AmsMelRfModulationConfigSpanV2, size),
        size_of::<AmsMelRfJobIntervalConfigV12>(),
        align_of::<AmsMelRfJobIntervalConfigV12>(),
        offset_of!(AmsMelRfJobIntervalConfigV12, interval),
        offset_of!(AmsMelRfJobIntervalConfigV12, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV12, transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV12, has_modulations),
        offset_of!(AmsMelRfJobIntervalConfigV12, modulations),
        size_of::<AmsMelRfJobIntervalConfigSpanV12>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV12>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV12, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV12, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn custom_waveform_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV13,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v13;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!(
        "ams-mel-custom-waveform-layout-{}",
        std::process::id()
    ));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/custom_waveform_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfWaveformProfileParamsV1>(),
        align_of::<AmsMelRfWaveformProfileParamsV1>(),
        offset_of!(AmsMelRfWaveformProfileParamsV1, chip_duration_femtoseconds),
        offset_of!(AmsMelRfWaveformProfileParamsV1, update_phase),
        offset_of!(AmsMelRfWaveformProfileParamsV1, update_delta_phase),
        offset_of!(AmsMelRfWaveformProfileParamsV1, update_frequency_offset),
        offset_of!(AmsMelRfWaveformProfileParamsV1, update_delta_frequency),
        offset_of!(AmsMelRfWaveformProfileParamsV1, update_frequency_slope),
        offset_of!(AmsMelRfWaveformProfileParamsV1, update_amplitude_factor),
        offset_of!(AmsMelRfWaveformProfileParamsV1, phase_deg),
        offset_of!(AmsMelRfWaveformProfileParamsV1, delta_phase_deg),
        offset_of!(AmsMelRfWaveformProfileParamsV1, frequency_offset_hz),
        offset_of!(AmsMelRfWaveformProfileParamsV1, delta_frequency_hz),
        offset_of!(AmsMelRfWaveformProfileParamsV1, frequency_slope_hz_sec),
        offset_of!(AmsMelRfWaveformProfileParamsV1, amplitude_factor),
        size_of::<AmsMelRfWaveformProfileParamsSpanV1>(),
        align_of::<AmsMelRfWaveformProfileParamsSpanV1>(),
        offset_of!(AmsMelRfWaveformProfileParamsSpanV1, data),
        offset_of!(AmsMelRfWaveformProfileParamsSpanV1, size),
        size_of::<AmsMelRfWaveformProfileIterationsV1>(),
        align_of::<AmsMelRfWaveformProfileIterationsV1>(),
        offset_of!(AmsMelRfWaveformProfileIterationsV1, num_chip_iterations),
        offset_of!(AmsMelRfWaveformProfileIterationsV1, waveform_profile_index),
        size_of::<AmsMelRfWaveformProfileIterationsSpanV1>(),
        align_of::<AmsMelRfWaveformProfileIterationsSpanV1>(),
        offset_of!(AmsMelRfWaveformProfileIterationsSpanV1, data),
        offset_of!(AmsMelRfWaveformProfileIterationsSpanV1, size),
        size_of::<AmsMelRfEventWaveformProfilePatternV1>(),
        align_of::<AmsMelRfEventWaveformProfilePatternV1>(),
        offset_of!(AmsMelRfEventWaveformProfilePatternV1, steps),
        size_of::<AmsMelRfEventWaveformProfilePatternSpanV1>(),
        align_of::<AmsMelRfEventWaveformProfilePatternSpanV1>(),
        offset_of!(AmsMelRfEventWaveformProfilePatternSpanV1, data),
        offset_of!(AmsMelRfEventWaveformProfilePatternSpanV1, size),
        size_of::<AmsMelRfCustomWaveformConfigV1>(),
        align_of::<AmsMelRfCustomWaveformConfigV1>(),
        offset_of!(AmsMelRfCustomWaveformConfigV1, profiles),
        offset_of!(AmsMelRfCustomWaveformConfigV1, patterns),
        size_of::<AmsMelRfModulationConfigV3>(),
        align_of::<AmsMelRfModulationConfigV3>(),
        offset_of!(AmsMelRfModulationConfigV3, modulation),
        offset_of!(AmsMelRfModulationConfigV3, custom_waveform),
        size_of::<AmsMelRfModulationConfigSpanV3>(),
        align_of::<AmsMelRfModulationConfigSpanV3>(),
        offset_of!(AmsMelRfModulationConfigSpanV3, data),
        offset_of!(AmsMelRfModulationConfigSpanV3, size),
        size_of::<AmsMelRfJobIntervalConfigV13>(),
        align_of::<AmsMelRfJobIntervalConfigV13>(),
        offset_of!(AmsMelRfJobIntervalConfigV13, interval),
        offset_of!(AmsMelRfJobIntervalConfigV13, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV13, transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV13, has_modulations),
        offset_of!(AmsMelRfJobIntervalConfigV13, modulations),
        size_of::<AmsMelRfJobIntervalConfigSpanV13>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV13>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV13, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV13, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn waveform_buffer_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV14,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v14;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!(
        "ams-mel-waveform-buffer-layout-{}",
        std::process::id()
    ));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/waveform_buffer_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfComplexI8V1>(),
        align_of::<AmsMelRfComplexI8V1>(),
        offset_of!(AmsMelRfComplexI8V1, real),
        offset_of!(AmsMelRfComplexI8V1, imag),
        size_of::<AmsMelRfComplexI8SpanV1>(),
        align_of::<AmsMelRfComplexI8SpanV1>(),
        offset_of!(AmsMelRfComplexI8SpanV1, data),
        offset_of!(AmsMelRfComplexI8SpanV1, size),
        size_of::<AmsMelRfWaveformBufferConfigV1>(),
        align_of::<AmsMelRfWaveformBufferConfigV1>(),
        offset_of!(AmsMelRfWaveformBufferConfigV1, data_format),
        offset_of!(AmsMelRfWaveformBufferConfigV1, samples_i8),
        offset_of!(AmsMelRfWaveformBufferConfigV1, samples_i16),
        size_of::<AmsMelRfModulationConfigV4>(),
        align_of::<AmsMelRfModulationConfigV4>(),
        offset_of!(AmsMelRfModulationConfigV4, modulation),
        offset_of!(AmsMelRfModulationConfigV4, waveform_buffer),
        size_of::<AmsMelRfModulationConfigSpanV4>(),
        align_of::<AmsMelRfModulationConfigSpanV4>(),
        offset_of!(AmsMelRfModulationConfigSpanV4, data),
        offset_of!(AmsMelRfModulationConfigSpanV4, size),
        size_of::<AmsMelRfJobIntervalConfigV14>(),
        align_of::<AmsMelRfJobIntervalConfigV14>(),
        offset_of!(AmsMelRfJobIntervalConfigV14, interval),
        offset_of!(AmsMelRfJobIntervalConfigV14, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV14, transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV14, has_modulations),
        offset_of!(AmsMelRfJobIntervalConfigV14, modulations),
        size_of::<AmsMelRfJobIntervalConfigSpanV14>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV14>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV14, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV14, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn waveform_stream_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV15,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v15;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!(
        "ams-mel-waveform-stream-layout-{}",
        std::process::id()
    ));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/waveform_stream_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfWaveformStreamConfigV1>(),
        align_of::<AmsMelRfWaveformStreamConfigV1>(),
        offset_of!(AmsMelRfWaveformStreamConfigV1, endpoint_id),
        offset_of!(AmsMelRfWaveformStreamConfigV1, start_address),
        offset_of!(AmsMelRfWaveformStreamConfigV1, num_bytes),
        offset_of!(AmsMelRfWaveformStreamConfigV1, sample_format),
        offset_of!(AmsMelRfWaveformStreamConfigV1, item_format),
        offset_of!(AmsMelRfWaveformStreamConfigV1, repeat_mode),
        size_of::<AmsMelRfModulationConfigV5>(),
        align_of::<AmsMelRfModulationConfigV5>(),
        offset_of!(AmsMelRfModulationConfigV5, modulation),
        offset_of!(AmsMelRfModulationConfigV5, waveform_stream),
        size_of::<AmsMelRfModulationConfigSpanV5>(),
        align_of::<AmsMelRfModulationConfigSpanV5>(),
        offset_of!(AmsMelRfModulationConfigSpanV5, data),
        offset_of!(AmsMelRfModulationConfigSpanV5, size),
        size_of::<AmsMelRfJobIntervalConfigV15>(),
        align_of::<AmsMelRfJobIntervalConfigV15>(),
        offset_of!(AmsMelRfJobIntervalConfigV15, interval),
        offset_of!(AmsMelRfJobIntervalConfigV15, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV15, transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV15, has_modulations),
        offset_of!(AmsMelRfJobIntervalConfigV15, modulations),
        size_of::<AmsMelRfJobIntervalConfigSpanV15>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV15>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV15, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV15, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn user_context_abi() {
    let _: unsafe extern "C" fn(
        *mut AmsMelRfJob,
        AmsMelRfJobIntervalConfigSpanV16,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_rf_job_add_intervals_v16;
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let executable = env::temp_dir().join(format!(
        "ams-mel-user-context-layout-{}",
        std::process::id()
    ));
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/user_context_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    std::fs::remove_file(executable).unwrap();
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|v| v.parse().unwrap())
        .collect();
    let expected = vec![
        size_of::<AmsMelRfJobIntervalConfigV16>(),
        align_of::<AmsMelRfJobIntervalConfigV16>(),
        offset_of!(AmsMelRfJobIntervalConfigV16, interval),
        offset_of!(AmsMelRfJobIntervalConfigV16, has_transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV16, transmit_events),
        offset_of!(AmsMelRfJobIntervalConfigV16, has_modulations),
        offset_of!(AmsMelRfJobIntervalConfigV16, modulations),
        offset_of!(AmsMelRfJobIntervalConfigV16, has_user_context),
        offset_of!(AmsMelRfJobIntervalConfigV16, user_context),
        size_of::<AmsMelRfJobIntervalConfigSpanV16>(),
        align_of::<AmsMelRfJobIntervalConfigSpanV16>(),
        offset_of!(AmsMelRfJobIntervalConfigSpanV16, data),
        offset_of!(AmsMelRfJobIntervalConfigSpanV16, size),
    ];
    assert_eq!(actual, expected);
}

#[test]
fn calibration_configuration_abi() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let temp = env::temp_dir().join(format!("ams-calibration-layout-{}", std::process::id()));
    std::fs::create_dir_all(&temp).unwrap();
    let executable = temp.join("layout");
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/calibration_configuration_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|value| value.parse().unwrap())
        .collect();
    let mut expected = Vec::new();
    layout!(
        expected,
        AmsMelIrCalibrationConfigurationCommandV1,
        command_id,
        request_id
    );
    layout!(
        expected,
        AmsMelIrSubsystemCalibrationV1,
        calibration_id,
        accepted_interface,
        calibration_item_names,
        subsystem_component_ids,
        capability_ids
    );
    layout!(expected, AmsMelIrCalibrationConfigurationV1, data, size);
    layout!(
        expected,
        AmsMelIrCalibrationConfigurationResultV1,
        configuration,
        error_code
    );
    expected.extend([
        AMS_MEL_IR_CALIBRATION_NOT_SET as usize,
        AMS_MEL_IR_CALIBRATION_COMMAND as usize,
        AMS_MEL_IR_CALIBRATION_STATE_COMMAND as usize,
    ]);
    assert_eq!(actual, expected);
    std::fs::remove_dir_all(temp).unwrap();
}

#[test]
fn calibration_status_abi() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let temp = env::temp_dir().join(format!(
        "ams-calibration-status-layout-{}",
        std::process::id()
    ));
    std::fs::create_dir_all(&temp).unwrap();
    let executable = temp.join("layout");
    assert!(Command::new(env::var("CC").unwrap_or_else(|_| "cc".into()))
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror"])
        .arg(format!("-I{}", root.join("native/include").display()))
        .arg(root.join("native/tests/calibration_status_layout_probe.c"))
        .arg("-o")
        .arg(&executable)
        .status()
        .unwrap()
        .success());
    let output = Command::new(&executable).output().unwrap();
    assert!(output.status.success());
    let actual: Vec<usize> = String::from_utf8(output.stdout)
        .unwrap()
        .split_whitespace()
        .map(|value| value.parse().unwrap())
        .collect();
    let mut expected = Vec::new();
    layout!(
        expected,
        AmsMelIrCalibrationStatusCommandV1,
        command_id,
        request_id
    );
    layout!(
        expected,
        AmsMelIrCompletedCalibrationItemV1,
        item_name,
        result,
        fail_reason
    );
    layout!(expected, AmsMelIrCompletedCalibrationItemSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrCompletedCalibrationV1,
        calibration_id,
        time_tag_ns,
        result,
        fail_reason,
        calibration_items
    );
    layout!(expected, AmsMelIrCompletedCalibrationSpanV1, data, size);
    layout!(
        expected,
        AmsMelIrCalibrationStatusV1,
        active_calibration_ids,
        completed_calibrations
    );
    layout!(
        expected,
        AmsMelIrCalibrationStatusResultV1,
        status,
        error_code
    );
    expected.extend([
        AMS_MEL_IR_CALIBRATION_RESULT_NOT_SET as usize,
        AMS_MEL_IR_CALIBRATION_RESULT_COMPLETED as usize,
        AMS_MEL_IR_CALIBRATION_RESULT_FAILED as usize,
        AMS_MEL_IR_CALIBRATION_RESULT_INTERRUPTED as usize,
        AMS_MEL_IR_CALIBRATION_RESULT_NOT_CALIBRATED as usize,
    ]);
    assert_eq!(actual, expected);
    let _: unsafe extern "C" fn(
        *mut AmsMelIrC2,
        *const AmsMelIrCalibrationStatusCommandV1,
        *mut *mut AmsMelIrCalibrationStatusRequest,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_c2_submit_calibration_status;
    let _: unsafe extern "C" fn(
        *const AmsMelIrCalibrationStatusEvent,
        *mut *const AmsMelIrCalibrationStatusV1,
        *mut std::ffi::c_char,
        usize,
        *mut usize,
    ) -> AmsMelStatus = ams_mel_ir_calibration_status_event_view;
    std::fs::remove_dir_all(temp).unwrap();
}
