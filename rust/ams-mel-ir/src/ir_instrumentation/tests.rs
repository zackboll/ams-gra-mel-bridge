use super::*;
use std::cell::Cell;

fn config() -> InstrumentationConfig {
    InstrumentationConfig::new(
        UciId::new(std::array::from_fn(|i| i as u8), "instrumentation-α").unwrap(),
        UciId::new(std::array::from_fn(|i| 0xf0 + i as u8), "platform-β").unwrap(),
        ComponentLocation::new(-0.0, -2.5, 3.75, "sensor-γ", "system-δ").unwrap(),
    )
}

fn mock_handle() -> *mut sys::AmsMelIrInstrumentation {
    ptr::dangling_mut()
}

#[test]
fn publication_is_atomic_and_preserves_primary_diagnostic() {
    let count = Cell::new(0);
    let config = config();
    for (status, text, publish, expected, cleanups) in [
        (
            sys::AMS_MEL_OK,
            b"\0".as_slice(),
            false,
            ErrorKind::ProtocolInconsistency,
            0,
        ),
        (
            sys::AMS_MEL_OK,
            b"unexpected\0",
            true,
            ErrorKind::ProtocolInconsistency,
            1,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            b"incompatible Instrumentation channel and detach failed\0",
            true,
            ErrorKind::ProviderFailed,
            2,
        ),
        (
            sys::AMS_MEL_INVALID_ARGUMENT,
            b"invalid config\0",
            false,
            ErrorKind::InvalidArgument,
            2,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            b"\xff\0",
            true,
            ErrorKind::InvalidUtf8,
            3,
        ),
    ] {
        let error = open_with(
            &config,
            |raw, out, d, capacity, required| {
                assert_eq!(raw.channel_id.uuid, std::array::from_fn(|i| i as u8));
                assert_eq!(
                    raw.platform_id.uuid,
                    std::array::from_fn(|i| 0xf0 + i as u8)
                );
                assert_eq!(raw.channel_type, sys::AMS_MEL_IR_CHANNEL_INSTRUMENTATION);
                assert_eq!(
                    raw.sensor_location.offset_x_m.to_bits(),
                    (-0.0f64).to_bits()
                );
                assert_eq!(raw.sensor_location.offset_y_m, -2.5);
                assert_eq!(raw.sensor_location.offset_z_m, 3.75);
                for (view, expected) in [
                    (raw.channel_id.descriptive_label, "instrumentation-α"),
                    (raw.platform_id.descriptive_label, "platform-β"),
                    (raw.sensor_location.key, "sensor-γ"),
                    (raw.sensor_location.system_name, "system-δ"),
                ] {
                    // SAFETY: raw borrows the live configuration for this call.
                    assert_eq!(
                        unsafe { std::slice::from_raw_parts(view.data.cast::<u8>(), view.size) },
                        expected.as_bytes()
                    );
                }
                assert!(text.len() <= capacity);
                // SAFETY: scripted boundary; writable outputs, never dereference the sentinel.
                unsafe {
                    assert!((*out).is_null());
                    if publish {
                        *out = mock_handle();
                    }
                    ptr::copy_nonoverlapping(text.as_ptr(), d.cast(), text.len());
                    *required = text.len();
                }
                status
            },
            |raw| {
                assert_eq!(raw, mock_handle());
                count.set(count.get() + 1);
            },
        )
        .unwrap_err();
        assert_eq!(error.kind(), &expected);
        if matches!(
            expected,
            ErrorKind::ProviderFailed | ErrorKind::InvalidArgument
        ) {
            assert_eq!(
                error.diagnostic().unwrap().as_bytes(),
                &text[..text.len() - 1]
            );
            assert_eq!(error.diagnostic_required(), Some(text.len()));
        }
        assert_eq!(count.get(), cleanups);
    }
}

#[test]
fn close_uses_status_pointer_and_valid_diagnostic_together() {
    let original = mock_handle();
    let replaced = original.wrapping_byte_add(1);
    let null = ptr::null_mut();
    for (status, output, text, required, retained, kind) in [
        (sys::AMS_MEL_OK, null, b"\0".as_slice(), 1, false, None),
        (
            sys::AMS_MEL_OK,
            original,
            b"\0",
            1,
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (
            sys::AMS_MEL_OK,
            replaced,
            b"\0",
            1,
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            original,
            b"detach failed\0",
            14,
            true,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            null,
            b"disable failed\0",
            15,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            replaced,
            b"detach failed\0",
            14,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            original,
            b"\xff\0",
            2,
            false,
            Some(ErrorKind::InvalidUtf8),
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            original,
            b"\0",
            1,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            original,
            b"\0",
            DIAGNOSTIC_CAPACITY + 1,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            sys::AMS_MEL_INTERNAL_ERROR,
            original,
            b"internal\0",
            9,
            false,
            Some(ErrorKind::InternalError),
        ),
    ] {
        let mut raw = original;
        let result = close_with(&mut raw, |out, d, capacity, length| {
            assert!(text.len() <= capacity);
            // SAFETY: valid local slots; pointer identity is only compared or copied.
            unsafe {
                assert_eq!(*out, original);
                *out = output;
                ptr::copy_nonoverlapping(text.as_ptr(), d.cast(), text.len());
                *length = required;
            }
            status
        });
        assert_eq!(result.as_ref().err().map(Error::kind), kind.as_ref());
        if retained {
            assert_eq!(raw, original);
        } else {
            assert!(raw.is_null());
            close_with(&mut raw, |_, _, _, _| panic!("must not replay release")).unwrap();
        }
    }
}
