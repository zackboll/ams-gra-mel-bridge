//! Owned projections of the two Track candidate payloads.
use super::{checked_span, copy_mapped, protocol, sys, Error};
use crate::{Quaternion, RowCol};

/// Provider's XYZ components, without coordinate conversion or normalization.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Directional {
    /// X component.
    pub x: f64,
    /// Y component.
    pub y: f64,
    /// Z component.
    pub z: f64,
}

/// Provider's two independent navigation uncertainty bitfields.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Uncertainty {
    /// Opaque sensor uncertainty bits.
    pub sensor_uncertainties: u32,
    /// Opaque platform uncertainty bits.
    pub platform_uncertainties: u32,
}

/// Sensor inertial state. Values are not normalized or converted.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SensorInertialState {
    /// Signed system-time count in nanoseconds; no epoch is inferred.
    pub system_time_ns: i64,
    /// Sensor to local-level (north/east/down) quaternion, in XYZW order.
    pub q_xyzw: Quaternion,
    /// North/east/down to ECEF quaternion, in XYZW order.
    pub q_ecef_xyzw: Quaternion,
    /// ECEF position in meters.
    pub sensor_position: Directional,
    /// ECEF velocity in meters per second.
    pub sensor_velocity: Directional,
    /// Uninterpreted navigation uncertainty bitfields.
    pub uncertainties: Uncertainty,
}

/// Published hot-region labels.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum HotRegionType {
    /// A published invalid-type marker, not a conversion failure.
    Invalid,
    /// Flare.
    Flare,
    /// Solar source.
    Solar,
    /// Inactive or masked region.
    Mask,
}

/// Provider's reported hot-region geometry, without geometric validation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HotRegion {
    /// Published region type.
    pub kind: HotRegionType,
    /// Number of pixels as reported by the provider.
    pub size: u16,
    /// Zero-based top pixel position.
    pub top: u16,
    /// Zero-based left pixel position.
    pub left: u16,
    /// Zero-based right pixel position.
    pub right: u16,
    /// Zero-based bottom pixel position.
    pub bottom: u16,
}

/// Candidate header with the full, ordered hot-region collection.
#[derive(Clone, Debug, PartialEq)]
pub struct CandidateObjectHeader {
    /// Reported candidate count. Selects the meaningful fixed-array prefix in
    /// [`CandidateObjectMessage`], not the vector size in [`CandidateObjectPreProcMessage`].
    pub number_of_cos: u16,
    /// Zero-based frame index within a stack sequence.
    pub stack_frame_index: u16,
    /// Binary32 average per-pixel false alarm rate (FA/pixel), copied as reported.
    pub cfar: f32,
    /// Opaque validity bits for the frame index and CFAR; neither value is masked.
    pub validity_flag_bitfield: u16,
    /// UTC-named signed time-of-validity count in nanoseconds; no epoch is inferred.
    pub tov_utc_ns: i64,
    /// All hot regions in provider order, independent of the candidate count.
    pub hot_regions: Vec<HotRegion>,
}

/// One candidate entry, copied without interpreting its measurements.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CandidateObject {
    /// Signed time of validity in nanoseconds; no epoch is inferred.
    pub system_time_ns: i64,
    /// Opaque waveband temporal-depth bitfield.
    pub detection_category: u32,
    /// Provider's sensor position index, not an index into this message.
    pub sensor_index: u32,
    /// Subpixel row and column; no pixel origin is inferred.
    pub subpixel: RowCol,
    /// Merged intensity with no inferred units or calibration.
    pub intensity: f64,
    /// Sensor-relative line-of-sight XYZ as supplied; not renormalized.
    pub sensor_relative_unit: Directional,
    /// Signal-to-interference ratio, with no scale conversion.
    pub signal_to_interference_ratio: f64,
    /// Signal-to-noise ratio, with no scale conversion.
    pub signal_to_noise_ratio: f64,
}

/// Owned inbound candidate metadata, independent of every native owner.
#[derive(Clone, Debug, PartialEq)]
pub struct CandidateObjectMessage {
    /// Header and its complete hot-region vector.
    pub header: CandidateObjectHeader,
    /// Message-level inertial state.
    pub inertial_state: SensorInertialState,
    /// Meaningful prefix of the upstream 900-slot array, in provider order.
    /// On receipt its length is exactly `header.number_of_cos`; trailing
    /// storage is not exposed. Entries are not filtered or deduplicated.
    pub candidate_objects: Vec<CandidateObject>,
}

/// One preprocessed candidate entry, copied without interpreting its measurements.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CandidateObjectPreProc {
    /// Signed time of validity in nanoseconds; no epoch is inferred.
    pub system_time_ns: i64,
    /// Opaque waveband temporal-depth bitfield.
    pub detection_category: u32,
    /// Provider's sensor position index, not an index into this message.
    pub sensor_index: u32,
    /// Subpixel row and column; no pixel origin is inferred.
    pub subpixel: RowCol,
    /// Merged intensity with no inferred units or calibration.
    pub intensity: f64,
    /// Sensor-relative line-of-sight XYZ as supplied; not renormalized.
    pub sensor_relative_unit: Directional,
    /// Signal-to-interference ratio, with no scale conversion.
    pub signal_to_interference_ratio: f64,
    /// Signal-to-noise ratio, with no scale conversion.
    pub signal_to_noise_ratio: f64,
    /// Signed 3×3 intensity patch, indexed by row then column.
    pub candidate_object_with_background: [[i16; 3]; 3],
    /// Reported clutter, with no inferred scale or units.
    pub clutter: f64,
    /// Reported quality; upstream describes 0 to 1 but the value is not clamped or rejected.
    pub candidate_object_quality: f64,
    /// Reported signal intensity relative to the threshold, as supplied.
    pub sir_delta: f64,
    /// This entry's own inertial state, independent of the message-level state.
    pub inertial_state: SensorInertialState,
    /// Whether the provider reports a detection near an obscuration.
    pub edge: bool,
    /// Reported azimuth measurement uncertainty, with no inferred units.
    pub az_sigma: f64,
    /// Reported elevation measurement uncertainty, with no inferred units.
    pub el_sigma: f64,
    /// Reported background-noise statistic used for SIR, not recomputed.
    pub background_normalizer: f64,
}

/// Owned inbound PreProc metadata, independent of every native owner.
#[derive(Clone, Debug, PartialEq)]
pub struct CandidateObjectPreProcMessage {
    /// Header and its complete ordered hot-region vector.
    pub header: CandidateObjectHeader,
    /// Message-level inertial state.
    pub inertial_state: SensorInertialState,
    /// Complete vector in provider order, with duplicates preserved.
    /// Its length is independent of the hot-region vector and `header.number_of_cos`.
    pub candidate_object_preprocs: Vec<CandidateObjectPreProc>,
}

fn copy_directional(raw: sys::AmsMelIrDirectionalV1) -> Directional {
    Directional {
        x: raw.x,
        y: raw.y,
        z: raw.z,
    }
}

fn copy_quaternion(raw: sys::AmsMelIrQuaternionV1) -> Quaternion {
    Quaternion {
        x: raw.x,
        y: raw.y,
        z: raw.z,
        w: raw.w,
    }
}

fn copy_inertial_state(raw: sys::AmsMelIrSensorInertialStateV1) -> SensorInertialState {
    SensorInertialState {
        system_time_ns: raw.system_time_ns,
        q_xyzw: copy_quaternion(raw.q_xyzw),
        q_ecef_xyzw: copy_quaternion(raw.q_ecef_xyzw),
        sensor_position: copy_directional(raw.sensor_position),
        sensor_velocity: copy_directional(raw.sensor_velocity),
        uncertainties: Uncertainty {
            sensor_uncertainties: raw.uncertainties.sensor_uncertainties,
            platform_uncertainties: raw.uncertainties.platform_uncertainties,
        },
    }
}

fn copy_hot_region(raw: &sys::AmsMelIrHotRegionV1) -> Result<HotRegion, Error> {
    let kind = match raw.kind {
        sys::AMS_MEL_IR_HOT_REGION_INVALID => HotRegionType::Invalid,
        sys::AMS_MEL_IR_HOT_REGION_FLARE => HotRegionType::Flare,
        sys::AMS_MEL_IR_HOT_REGION_SOLAR => HotRegionType::Solar,
        sys::AMS_MEL_IR_HOT_REGION_MASK => HotRegionType::Mask,
        other => return Err(protocol(&format!("unknown Track hot-region type {other}"))),
    };
    Ok(HotRegion {
        kind,
        size: raw.size,
        top: raw.top,
        left: raw.left,
        right: raw.right,
        bottom: raw.bottom,
    })
}

fn copy_candidate_object(raw: &sys::AmsMelIrCandidateObjectV1) -> CandidateObject {
    CandidateObject {
        system_time_ns: raw.system_time_ns,
        detection_category: raw.detection_category,
        sensor_index: raw.sensor_index,
        subpixel: RowCol {
            row: raw.subpixel.row,
            column: raw.subpixel.column,
        },
        intensity: raw.intensity,
        sensor_relative_unit: copy_directional(raw.sensor_relative_unit),
        signal_to_interference_ratio: raw.signal_to_interference_ratio,
        signal_to_noise_ratio: raw.signal_to_noise_ratio,
    }
}

// SAFETY: structurally valid non-empty spans must refer to initialized
// event-owned backing live throughout this conversion.
pub(super) unsafe fn convert_candidate(
    raw: &sys::AmsMelIrCandidateObjectMessageV1,
) -> Result<CandidateObjectMessage, Error> {
    let count = usize::from(raw.header.number_of_cos);
    if u32::from(raw.header.number_of_cos) > sys::AMS_MEL_IR_MAX_CANDIDATE_OBJECTS
        || count != raw.candidate_objects.size
    {
        return Err(protocol("inconsistent Track candidate-object count"));
    }
    if raw.hot_regions.size > i32::MAX as usize {
        return Err(protocol("native Track hot-region span length is too large"));
    }
    // SAFETY: the caller guarantees backing for both active spans. checked_span
    // validates non-empty pointers, alignment and the Rust byte-length bound.
    let (hot_regions, candidate_objects) = unsafe {
        (
            checked_span(
                raw.hot_regions.data,
                raw.hot_regions.size,
                "Track hot-region",
            )?,
            checked_span(
                raw.candidate_objects.data,
                raw.candidate_objects.size,
                "Track candidate-object",
            )?,
        )
    };
    Ok(CandidateObjectMessage {
        header: CandidateObjectHeader {
            number_of_cos: raw.header.number_of_cos,
            stack_frame_index: raw.header.stack_frame_index,
            cfar: raw.header.cfar,
            validity_flag_bitfield: raw.header.validity_flag_bitfield,
            tov_utc_ns: raw.header.tov_utc_ns,
            hot_regions: copy_mapped(hot_regions, "Track hot regions", copy_hot_region)?,
        },
        inertial_state: copy_inertial_state(raw.inertial_state),
        candidate_objects: copy_mapped(candidate_objects, "Track candidate objects", |raw| {
            Ok(copy_candidate_object(raw))
        })?,
    })
}

fn copy_candidate_preproc(
    raw: &sys::AmsMelIrCandidateObjectPreProcV1,
) -> Result<CandidateObjectPreProc, Error> {
    let edge = match raw.edge {
        0 => false,
        1 => true,
        other => {
            return Err(protocol(&format!(
                "invalid Track PreProc edge flag {other}"
            )))
        }
    };
    let [a, b, c, d, e, f, g, h, i] = raw.candidate_object_with_background.samples;
    Ok(CandidateObjectPreProc {
        system_time_ns: raw.system_time_ns,
        detection_category: raw.detection_category,
        sensor_index: raw.sensor_index,
        subpixel: RowCol {
            row: raw.subpixel.row,
            column: raw.subpixel.column,
        },
        intensity: raw.intensity,
        sensor_relative_unit: copy_directional(raw.sensor_relative_unit),
        signal_to_interference_ratio: raw.signal_to_interference_ratio,
        signal_to_noise_ratio: raw.signal_to_noise_ratio,
        candidate_object_with_background: [[a, b, c], [d, e, f], [g, h, i]],
        clutter: raw.clutter,
        candidate_object_quality: raw.candidate_object_quality,
        sir_delta: raw.sir_delta,
        inertial_state: copy_inertial_state(raw.inertial_state),
        edge,
        az_sigma: raw.az_sigma,
        el_sigma: raw.el_sigma,
        background_normalizer: raw.background_normalizer,
    })
}

// SAFETY: any structurally valid non-empty span must point to initialized
// elements within a single live allocation for the duration of this call.
pub(super) unsafe fn convert_preproc(
    raw: &sys::AmsMelIrCandidateObjectPreProcMessageV1,
) -> Result<CandidateObjectPreProcMessage, Error> {
    if raw.hot_regions.size > i32::MAX as usize {
        return Err(protocol("native Track hot-region span length is too large"));
    }
    if raw.candidate_object_preprocs.size > i32::MAX as usize {
        return Err(protocol("native Track PreProc span length is too large"));
    }
    // SAFETY: the caller keeps the selected event backing live through both
    // copies. checked_span checks pointer shape and the Rust byte-length bound.
    let (hot_regions, candidate_object_preprocs) = unsafe {
        (
            checked_span(
                raw.hot_regions.data,
                raw.hot_regions.size,
                "Track hot-region",
            )?,
            checked_span(
                raw.candidate_object_preprocs.data,
                raw.candidate_object_preprocs.size,
                "Track PreProc",
            )?,
        )
    };
    Ok(CandidateObjectPreProcMessage {
        header: CandidateObjectHeader {
            number_of_cos: raw.header.number_of_cos,
            stack_frame_index: raw.header.stack_frame_index,
            cfar: raw.header.cfar,
            validity_flag_bitfield: raw.header.validity_flag_bitfield,
            tov_utc_ns: raw.header.tov_utc_ns,
            hot_regions: copy_mapped(hot_regions, "Track hot regions", copy_hot_region)?,
        },
        inertial_state: copy_inertial_state(raw.inertial_state),
        candidate_object_preprocs: copy_mapped(
            candidate_object_preprocs,
            "Track PreProc entries",
            copy_candidate_preproc,
        )?,
    })
}
