//! Shared ScanParameters value conversion for C2 and Scheduling.

use crate::{
    protocol, sys, CoordinateFrameReference, DegradationMethod, Error, ScanParameters, ScanType,
};

pub(super) fn raw_scan_parameters(s: &ScanParameters) -> sys::AmsMelIrScanParamV1 {
    sys::AmsMelIrScanParamV1 {
        elevation_defined_with_range_and_altitude: u32::from(
            s.elevation_defined_with_range_and_altitude,
        ),
        center_az_rad: s.center_az_rad,
        center_el_rad: s.center_el_rad,
        center_frame_ref_el: s.center_frame_ref_el as u32,
        center_frame_ref_az: s.center_frame_ref_az as u32,
        scan_width_rad: s.scan_width_rad,
        scan_height_rad: s.scan_height_rad,
        scan_type: sys::AmsMelIrScanTypeV1 {
            continuous_scan: s.scan_type.continuous_scan,
            returning: s.scan_type.returning,
            agile_scan: s.scan_type.agile_scan,
        },
        scan_id: s.scan_id,
        scan_rate_rad_per_second: s.scan_rate_rad_per_second,
        preferred_revisit_interval_seconds: s.preferred_revisit_interval_seconds,
        required_revisit_interval_seconds: s.required_revisit_interval_seconds,
        max_range_of_interest_m: s.max_range_of_interest_m,
        min_range_of_interest_m: s.min_range_of_interest_m,
        elevation_scan_center_altitude_m: s.elevation_scan_center_altitude_m,
        elevation_scan_center_range_m: s.elevation_scan_center_range_m,
        degradation_method: s.degradation_method as u32,
    }
}

pub(super) fn scan_parameters_from_raw(
    raw: &sys::AmsMelIrScanParamV1,
) -> Result<ScanParameters, Error> {
    fn invalid(field: &str, value: u32) -> Error {
        protocol(&format!(
            "ScanParameters view returned invalid {field}: {value}"
        ))
    }

    fn frame(field: &str, value: u32) -> Result<CoordinateFrameReference, Error> {
        match value {
            sys::AMS_MEL_IR_COORD_FRAME_INERTIAL => Ok(CoordinateFrameReference::Inertial),
            sys::AMS_MEL_IR_COORD_FRAME_AIRCRAFT => Ok(CoordinateFrameReference::Aircraft),
            _ => Err(invalid(field, value)),
        }
    }

    // Copy binary64 values directly, without arithmetic or classification.
    // The elevation selector does not change which published values we copy.
    Ok(ScanParameters {
        elevation_defined_with_range_and_altitude: match raw
            .elevation_defined_with_range_and_altitude
        {
            0 => false,
            1 => true,
            value => return Err(invalid("elevation_defined_with_range_and_altitude", value)),
        },
        center_az_rad: raw.center_az_rad,
        center_el_rad: raw.center_el_rad,
        center_frame_ref_el: frame("center_frame_ref_el", raw.center_frame_ref_el)?,
        center_frame_ref_az: frame("center_frame_ref_az", raw.center_frame_ref_az)?,
        scan_width_rad: raw.scan_width_rad,
        scan_height_rad: raw.scan_height_rad,
        scan_type: ScanType {
            continuous_scan: raw.scan_type.continuous_scan,
            returning: raw.scan_type.returning,
            agile_scan: raw.scan_type.agile_scan,
        },
        scan_id: raw.scan_id,
        scan_rate_rad_per_second: raw.scan_rate_rad_per_second,
        preferred_revisit_interval_seconds: raw.preferred_revisit_interval_seconds,
        required_revisit_interval_seconds: raw.required_revisit_interval_seconds,
        max_range_of_interest_m: raw.max_range_of_interest_m,
        min_range_of_interest_m: raw.min_range_of_interest_m,
        elevation_scan_center_altitude_m: raw.elevation_scan_center_altitude_m,
        elevation_scan_center_range_m: raw.elevation_scan_center_range_m,
        degradation_method: match raw.degradation_method {
            sys::AMS_MEL_IR_DEGRADATION_CAPACITY => DegradationMethod::Capacity,
            sys::AMS_MEL_IR_DEGRADATION_VOLUME => DegradationMethod::Volume,
            sys::AMS_MEL_IR_DEGRADATION_RANGE => DegradationMethod::Range,
            sys::AMS_MEL_IR_DEGRADATION_REVISIT => DegradationMethod::Revisit,
            value => return Err(invalid("degradation_method", value)),
        },
    })
}
