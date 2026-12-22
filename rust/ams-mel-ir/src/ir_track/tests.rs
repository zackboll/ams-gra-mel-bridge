use super::*;

#[test]
fn typed_close_rejects_inconsistent_outputs_and_disarms_uncertain_owner() {
    let original = ptr::dangling_mut::<sys::AmsMelIrTrack>();
    let other = original.wrapping_byte_add(1);
    let null = ptr::null_mut();
    for (status, output, flags, retained, expected) in [
        (
            sys::AMS_MEL_INTERNAL_ERROR,
            original,
            [0; 5],
            true,
            Some(ErrorKind::InternalError),
        ),
        (
            sys::AMS_MEL_INTERNAL_ERROR,
            null,
            [0; 5],
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (
            sys::AMS_MEL_OK,
            original,
            [0; 5],
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (sys::AMS_MEL_OK, original, [1, 0, 0, 0, 0], true, None),
        (
            sys::AMS_MEL_OK,
            other,
            [1, 0, 0, 0, 0],
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (sys::AMS_MEL_OK, original, [2, 3, 8, 4, 0], true, None),
        (sys::AMS_MEL_OK, original, [2, 5, 0, 5, 0], false, None),
        (sys::AMS_MEL_OK, original, [2, 3, 0, 5, 0], false, None),
        (
            sys::AMS_MEL_OK,
            null,
            [2, 4, 0, 4, 0],
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (
            sys::AMS_MEL_OK,
            null,
            [3, 1, 0, 1, 0],
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (
            sys::AMS_MEL_OK,
            null,
            [3, 3, 0, 3, 0],
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (sys::AMS_MEL_OK, null, [3, 3, 0, 3, 1], false, None),
    ] {
        let mut owner = original; // Sentinels are never passed to native code.
        let result = close_recorded(&mut owner, |slot, result, ticket| {
            assert_eq!(*slot, original);
            assert!(ticket.is_null());
            *slot = output;
            *result = sys::AmsMelIrDetachResultV1 {
                owner_disposition: flags[0],
                detach_state: flags[1],
                provider_return: flags[2],
                cleanup_state: flags[3],
                disable_failed: flags[4],
            };
            status
        });
        assert_eq!(
            result.err().as_ref().map(Error::kind),
            expected.as_ref(),
            "{flags:?}"
        );
        assert_eq!(owner, if retained { original } else { null }, "{flags:?}");
    }
}

#[test]
fn configuration_and_atomic_publication() {
    let config = TrackConfig::new(
        UciId::new([0x81; 16], "channel-α").unwrap(),
        UciId::new([0xff; 16], "platform-β").unwrap(),
        ComponentLocation::new(-0.0, f64::INFINITY, -3.75, "key-γ", "system-δ").unwrap(),
    );
    for (status, message, publish, kind) in [
        (
            sys::AMS_MEL_OK,
            b"\0".as_slice(),
            false,
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_OK,
            b"unexpected\0",
            true,
            ErrorKind::ProtocolInconsistency,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            b"rollback\0",
            true,
            ErrorKind::ProviderFailed,
        ),
        (
            sys::AMS_MEL_INVALID_ARGUMENT,
            b"invalid\0",
            false,
            ErrorKind::InvalidArgument,
        ),
        (
            sys::AMS_MEL_PROVIDER_FAILED,
            b"\xff\0",
            true,
            ErrorKind::InvalidUtf8,
        ),
    ] {
        let mut cleaned = false;
        let error = open_with(
            &config,
            |raw, out, d, c, r| {
                assert_eq!(raw.channel_type, sys::AMS_MEL_IR_CHANNEL_IRST_TRACK);
                assert_eq!(raw.channel_id.uuid, [0x81; 16]);
                assert_eq!(raw.platform_id.uuid, [0xff; 16]);
                let location = &raw.sensor_location;
                assert_eq!(location.offset_x_m.to_bits(), (-0.0f64).to_bits());
                assert_eq!(location.offset_y_m, f64::INFINITY);
                assert_eq!(location.offset_z_m, -3.75);
                for (view, value) in [
                    (raw.channel_id.descriptive_label, "channel-α"),
                    (raw.platform_id.descriptive_label, "platform-β"),
                    (location.key, "key-γ"),
                    (location.system_name, "system-δ"),
                ] {
                    // SAFETY: views borrow the live config during this call.
                    let bytes =
                        unsafe { std::slice::from_raw_parts(view.data.cast::<u8>(), view.size) };
                    assert_eq!(bytes, value.as_bytes());
                }
                assert!(message.len() <= c);
                // SAFETY: local output slots; sentinel is never dereferenced or sent to C.
                unsafe {
                    assert!((*out).is_null());
                    if publish {
                        *out = ptr::dangling_mut();
                    }
                    ptr::copy_nonoverlapping(message.as_ptr(), d.cast(), message.len());
                    *r = message.len();
                }
                status
            },
            |raw| {
                assert_eq!(raw, ptr::dangling_mut());
                cleaned = true;
            },
        )
        .unwrap_err();
        assert_eq!(error.kind(), &kind);
        assert_eq!(cleaned, publish);
        if status == sys::AMS_MEL_PROVIDER_FAILED && kind == ErrorKind::ProviderFailed {
            assert_eq!(error.diagnostic(), Some("rollback"));
        }
    }
}

#[test]
fn retry_requires_an_unchanged_slot_and_documented_failure() {
    let original = ptr::dangling_mut::<sys::AmsMelIrTrack>();
    let other = original.wrapping_byte_add(1);
    let null = ptr::null_mut();
    let failed = sys::AMS_MEL_PROVIDER_FAILED;
    let detach = b"Track detach failed; provider state retained\0".as_slice();
    let buffers = b"Track Buffer registrations outstanding\0".as_slice();
    for (status, slot, message, length, retry, kind) in [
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
            other,
            b"\0",
            1,
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (
            failed,
            original,
            detach,
            detach.len(),
            true,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            failed,
            original,
            buffers,
            buffers.len(),
            true,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            failed,
            other,
            detach,
            detach.len(),
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            failed,
            null,
            detach,
            detach.len(),
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            failed,
            original,
            b"Track disable failed\0",
            21,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            failed,
            original,
            b"unknown\0",
            8,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            failed,
            original,
            b"\xff\0",
            2,
            false,
            Some(ErrorKind::InvalidUtf8),
        ),
        (
            failed,
            original,
            b"\0",
            1,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            failed,
            original,
            detach,
            0,
            false,
            Some(ErrorKind::ProtocolInconsistency),
        ),
        (
            failed,
            original,
            detach,
            DIAGNOSTIC_CAPACITY + 1,
            false,
            Some(ErrorKind::ProviderFailed),
        ),
        (
            sys::AMS_MEL_INTERNAL_ERROR,
            original,
            detach,
            detach.len(),
            false,
            Some(ErrorKind::InternalError),
        ),
    ] {
        let mut raw = original;
        let result = close_with(&mut raw, |out, d, c, r| {
            assert!(message.len() <= c);
            // SAFETY: writable local slots; compare but never dereference handles.
            unsafe {
                assert_eq!(*out, original);
                *out = slot;
                ptr::copy_nonoverlapping(message.as_ptr(), d.cast(), message.len());
                *r = length;
            }
            status
        });
        assert_eq!(result.as_ref().err().map(Error::kind), kind.as_ref());
        assert_eq!(raw, if retry { original } else { null });
        if !retry {
            close_with(&mut raw, |_, _, _, _| panic!("must not replay Close")).unwrap();
        }
    }
}
