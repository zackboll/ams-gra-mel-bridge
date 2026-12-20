use super::{protocol, sys, Error, NorthEastDown};

/// Published state of an IRST report. This is not the TrackDataUpdate status.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum IrstTrackState {
    /// Idle.
    Idle,
    /// Detected.
    Detected,
    /// Coast.
    Coast,
    /// Dropped.
    Dropped,
}

/// Published mode of an IRST report.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum IrstTrackMode {
    /// Idle.
    Idle,
    /// Scan.
    Scan,
    /// Stare.
    Stare,
}

/// Owned snapshot of the pinned IR MEL `IRSTTrackReport` callback payload.
///
/// The measured and filtered values are independent. This value does not
/// retain the native event, channel, Session or provider. Floating-point values
/// are copied without normalization or physical validation.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct IrstTrackReport {
    /// Provider's signed system time in nanoseconds, with no inferred epoch.
    pub system_time_ns: i64,
    /// Provider's activity identifier.
    pub activity_id: u32,
    /// Measured North/East/Down components, in the provider's units.
    pub measured_ned: NorthEastDown,
    /// Measured intensity.
    pub measured_intensity: f64,
    /// Measured signal-to-noise ratio.
    pub measured_snr: f64,
    /// Filtered North/East/Down components, in the provider's units.
    pub filtered_ned: NorthEastDown,
    /// Filtered intensity.
    pub filtered_intensity: f64,
    /// Filtered signal-to-noise ratio.
    pub filtered_snr: f64,
    /// Range in meters.
    pub range_m: f64,
    /// Range error in meters.
    pub range_error_m: f64,
    /// Angular extent in radians.
    pub spatial_extent_rad: f64,
    /// Track quality, documented upstream as 0 to 1; not clamped.
    pub track_quality: f64,
    /// Clutter value.
    pub clutter: f64,
    /// Signed nanosecond age since first detection.
    pub age_ns: i64,
    /// Report state.
    pub state: IrstTrackState,
    /// Report mode.
    pub mode: IrstTrackMode,
}

fn copy_ned(raw: sys::AmsMelNorthEastDownV1) -> NorthEastDown {
    NorthEastDown {
        north: raw.north,
        east: raw.east,
        down: raw.down,
    }
}

pub(super) fn convert_report(raw: &sys::AmsMelIrTrackReportV1) -> Result<IrstTrackReport, Error> {
    let state = match raw.state {
        sys::AMS_MEL_IR_TRACK_STATE_IDLE => IrstTrackState::Idle,
        sys::AMS_MEL_IR_TRACK_STATE_DETECTED => IrstTrackState::Detected,
        sys::AMS_MEL_IR_TRACK_STATE_COAST => IrstTrackState::Coast,
        sys::AMS_MEL_IR_TRACK_STATE_DROPPED => IrstTrackState::Dropped,
        other => return Err(protocol(&format!("unknown IRST track state {other}"))),
    };
    let mode = match raw.mode {
        sys::AMS_MEL_IR_TRACK_MODE_IDLE => IrstTrackMode::Idle,
        sys::AMS_MEL_IR_TRACK_MODE_SCAN => IrstTrackMode::Scan,
        sys::AMS_MEL_IR_TRACK_MODE_STARE => IrstTrackMode::Stare,
        other => return Err(protocol(&format!("unknown IRST track mode {other}"))),
    };
    Ok(IrstTrackReport {
        system_time_ns: raw.system_time_ns,
        activity_id: raw.activity_id,
        measured_ned: copy_ned(raw.measured_ned),
        measured_intensity: raw.measured_intensity,
        measured_snr: raw.measured_snr,
        filtered_ned: copy_ned(raw.filtered_ned),
        filtered_intensity: raw.filtered_intensity,
        filtered_snr: raw.filtered_snr,
        range_m: raw.range_m,
        range_error_m: raw.range_error_m,
        spatial_extent_rad: raw.spatial_extent_rad,
        track_quality: raw.track_quality,
        clutter: raw.clutter,
        age_ns: raw.age_ns,
        state,
        mode,
    })
}
