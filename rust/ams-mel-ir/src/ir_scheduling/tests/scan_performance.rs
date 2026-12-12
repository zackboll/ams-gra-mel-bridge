use super::*;
use crate::ir_scan_conversion::raw_scan_parameters;

const BITS: [u64; 14] = [
    0,
    0x8000_0000_0000_0000,
    1,
    0x8000_0000_0000_0067,
    0x3ff1_2345_6789_abcd,
    0xc004_1234_5678_9abc,
    0x7ff0_0000_0000_0000,
    0xfff0_0000_0000_0000,
    0x7ff8_0000_0000_1234,
    0xfff8_0000_0005_4321,
    0x7ff0_0000_0000_5678,
    0xfff0_0000_0000_2345,
    0x0010_0000_0000_0000,
    0x4009_0000_0000_0000,
];

fn parameters(n: usize) -> ScanParameters {
    let float = |offset| f64::from_bits(BITS[(n + offset) % BITS.len()]);
    let word = |offset| {
        [
            0,
            u32::MAX,
            0x8000_0000,
            29,
            0xf000_0001,
            119,
            61,
            0xdead_beef,
        ][(n + offset) % 8]
    };
    let elevation_defined_with_range_and_altitude = n & 1 != 0;
    let (el, az) = if !elevation_defined_with_range_and_altitude {
        (
            CoordinateFrameReference::Aircraft,
            CoordinateFrameReference::Inertial,
        )
    } else {
        (
            CoordinateFrameReference::Inertial,
            CoordinateFrameReference::Aircraft,
        )
    };
    ScanParameters {
        elevation_defined_with_range_and_altitude,
        center_az_rad: float(0),
        center_el_rad: float(1),
        center_frame_ref_el: el,
        center_frame_ref_az: az,
        scan_width_rad: float(2),
        scan_height_rad: float(3),
        scan_type: ScanType {
            continuous_scan: word(0),
            returning: word(1),
            agile_scan: word(2),
        },
        scan_id: word(3),
        scan_rate_rad_per_second: float(4),
        preferred_revisit_interval_seconds: float(5),
        required_revisit_interval_seconds: float(6),
        max_range_of_interest_m: word(4),
        min_range_of_interest_m: word(5),
        elevation_scan_center_altitude_m: word(6),
        elevation_scan_center_range_m: word(7),
        degradation_method: [
            DegradationMethod::Capacity,
            DegradationMethod::Volume,
            DegradationMethod::Range,
            DegradationMethod::Revisit,
        ][n % 4],
    }
}

fn assert_same(mut actual: ScanParameters, mut expected: ScanParameters) {
    macro_rules! compare_bits {
        ($($field:ident),+) => {$(
            assert_eq!(actual.$field.to_bits(), expected.$field.to_bits(), stringify!($field));
            actual.$field = 0.0;
            expected.$field = 0.0;
        )+};
    }
    compare_bits!(
        center_az_rad,
        center_el_rad,
        scan_width_rad,
        scan_height_rad,
        scan_rate_rad_per_second,
        preferred_revisit_interval_seconds,
        required_revisit_interval_seconds
    );
    assert_eq!(actual, expected);
}

#[test]
fn outbound_inbound_round_trip_preserves_every_leaf_on_each_side() {
    for n in 0..BITS.len() {
        let commanded = parameters(n);
        let achieved = parameters(n + 7);
        let report = report_from_raw(&sys::AmsMelIrScanPerformanceReportV1 {
            commanded: raw_scan_parameters(&commanded),
            achieved: raw_scan_parameters(&achieved),
        })
        .unwrap();
        assert_same(report.commanded, commanded);
        assert_same(report.achieved, achieved);
    }
}

#[test]
fn rejects_each_bad_discriminator_on_either_side() {
    let good = sys::AmsMelIrScanPerformanceReportV1 {
        commanded: raw_scan_parameters(&parameters(0)),
        achieved: raw_scan_parameters(&parameters(7)),
    };
    for achieved in [false, true] {
        for (field, invalid) in [
            ("elevation_defined_with_range_and_altitude", 2),
            ("center_frame_ref_el", 2),
            ("center_frame_ref_az", 2),
            ("degradation_method", 4),
        ] {
            for value in [invalid, 0x8000_0000, u32::MAX] {
                let mut raw = good;
                let scan = if achieved {
                    &mut raw.achieved
                } else {
                    &mut raw.commanded
                };
                match field {
                    "elevation_defined_with_range_and_altitude" => {
                        scan.elevation_defined_with_range_and_altitude = value
                    }
                    "center_frame_ref_el" => scan.center_frame_ref_el = value,
                    "center_frame_ref_az" => scan.center_frame_ref_az = value,
                    "degradation_method" => scan.degradation_method = value,
                    _ => unreachable!(),
                }
                let error = report_from_raw(&raw).unwrap_err();
                assert_eq!(error.kind(), &ErrorKind::ProtocolInconsistency);
                assert!(error.to_string().contains(field), "{error}");
            }
        }
    }
}
