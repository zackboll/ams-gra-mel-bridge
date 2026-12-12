//! Compile-time identity: the compatibility façade re-exports IR's original types.
use ams_mel as legacy;
use ams_mel_ir as ir;

#[test]
fn ir_types_are_identical_not_wrapped() {
    let _session: fn(ir::Session) -> legacy::Session = |value| value;
    let _image: fn(ir::ImageStream) -> legacy::ImageStream = |value| value;
    let _control: fn(ir::ControlChannel) -> legacy::ControlChannel = |value| value;
    let _view: fn(ir::ChannelView) -> legacy::ChannelView = |value| value;
    let _stacked: fn(ir::StackedChannel) -> legacy::StackedChannel = |value| value;
    let _health: fn(ir::HealthStatusChannel) -> legacy::HealthStatusChannel = |value| value;
    let _comms: fn(ir::CommsMetadataStream) -> legacy::CommsMetadataStream = |value| value;
    let _navigation: fn(ir::NavigationReport) -> legacy::NavigationReport = |value| value;
    let _error: fn(ir::Error) -> legacy::Error = |value| value;
    let _version: fn(ir::ProviderVersion) -> legacy::ProviderVersion = |value| value;
    let _uci: fn(ir::UciId) -> legacy::UciId = |value| value;
    let _track_list: fn(ir::TrackListRequest) -> legacy::TrackListRequest = |value| value;
    let _track_list_result: fn(ir::TrackListResult) -> legacy::TrackListResult = |value| value;
    let _receipt: fn(ir::TrackListResponse) -> legacy::TrackListResponse = |value| value;
    let _command: fn(
        ir::SchedulingPrioritizedTrackListCommand,
    ) -> legacy::SchedulingPrioritizedTrackListCommand = |value| value;
    let _track: fn(ir::SchedulingTrackData) -> legacy::SchedulingTrackData = |value| value;
    let _range: fn(ir::RangeAzimuthElevation) -> legacy::RangeAzimuthElevation = |value| value;
    let _task: fn(ir::TaskKind) -> legacy::TaskKind = |value| value;
    let _ack: fn(ir::ExecuteTaskAck) -> legacy::ExecuteTaskAck = |value| value;
    let _ack_counters: fn(ir::ExecuteTaskAckCounters) -> legacy::ExecuteTaskAckCounters =
        |value| value;
    let _ack_open: fn(ir::ExecuteTaskAckOpenError) -> legacy::ExecuteTaskAckOpenError =
        |value| value;
    let _ack_stream: fn(ir::ExecuteTaskAckStream) -> legacy::ExecuteTaskAckStream = |value| value;
    let _report: fn(ir::TaskExecutingRep) -> legacy::TaskExecutingRep = |value| value;
    let _status: fn(ir::TaskCompletionStatus) -> legacy::TaskCompletionStatus = |value| value;
    let _counters: fn(ir::TaskExecutingCounters) -> legacy::TaskExecutingCounters = |value| value;
    let _open_error: fn(ir::TaskExecutingOpenError) -> legacy::TaskExecutingOpenError =
        |value| value;
    let _stream: fn(ir::TaskExecutingStream) -> legacy::TaskExecutingStream = |value| value;
    let _open: fn(
        &mut legacy::SchedulingChannel,
        usize,
    ) -> Result<ir::TaskExecutingStream, ir::TaskExecutingOpenError> =
        legacy::SchedulingChannel::open_task_executing;
}

#[test]
fn direct_and_facade_module_paths_are_compatible() {
    let left: ir::ir_nuc::NucPixelValue = ir::NucPixelValue::U8(3);
    let right: legacy::ir_nuc::NucPixelValue = left;
    assert_eq!(right, legacy::NucPixelValue::U8(3));
}

#[test]
fn schedule_created_types_are_identical_not_wrapped() {
    let _activity: fn(ir::ActivityRecord) -> legacy::ActivityRecord = |value| value;
    let _report: fn(ir::SchedCreatedRep) -> legacy::SchedCreatedRep = |value| value;
    let _counters: fn(ir::ScheduleCreatedCounters) -> legacy::ScheduleCreatedCounters =
        |value| value;
    let _open_error: fn(ir::ScheduleCreatedOpenError) -> legacy::ScheduleCreatedOpenError =
        |value| value;
    let _stream: fn(ir::ScheduleCreatedStream) -> legacy::ScheduleCreatedStream = |value| value;
    let _open: fn(
        &mut legacy::SchedulingChannel,
        usize,
    ) -> Result<ir::ScheduleCreatedStream, ir::ScheduleCreatedOpenError> =
        legacy::SchedulingChannel::open_schedule_created;
}

#[test]
fn update_track_list_types_are_identical_not_wrapped() {
    let _report: fn(ir::UpdateTrackListResponse) -> legacy::UpdateTrackListResponse = |value| value;
    let _counters: fn(ir::UpdateTrackListCounters) -> legacy::UpdateTrackListCounters =
        |value| value;
    let _open_error: fn(ir::UpdateTrackListOpenError) -> legacy::UpdateTrackListOpenError =
        |value| value;
    let _stream: fn(ir::UpdateTrackListStream) -> legacy::UpdateTrackListStream = |value| value;
    // The report reuses the one existing receipt enumeration.
    let _receipt: fn(legacy::UpdateTrackListResponse) -> ir::TrackListResponse =
        |value| value.response;
    let _open: fn(
        &mut legacy::SchedulingChannel,
        usize,
    ) -> Result<ir::UpdateTrackListStream, ir::UpdateTrackListOpenError> =
        legacy::SchedulingChannel::open_update_track_list;
}

#[test]
fn task_events_types_are_identical_not_wrapped() {
    let _report: fn(ir::TaskEvents) -> legacy::TaskEvents = |value| value;
    let _kind: fn(ir::TaskEventType) -> legacy::TaskEventType = |value| value;
    let _counters: fn(ir::TaskEventsCounters) -> legacy::TaskEventsCounters = |value| value;
    let _open_error: fn(ir::TaskEventsOpenError) -> legacy::TaskEventsOpenError = |value| value;
    let _stream: fn(ir::TaskEventsStream) -> legacy::TaskEventsStream = |value| value;
    let _event_type: fn(legacy::TaskEvents) -> ir::TaskEventType = |value| value.event_type;
    let _open: fn(
        &mut legacy::SchedulingChannel,
        usize,
    ) -> Result<ir::TaskEventsStream, ir::TaskEventsOpenError> =
        legacy::SchedulingChannel::open_task_events;
}

#[test]
fn scan_performance_types_are_identical_not_wrapped() {
    let _report: fn(ir::ScanPerformanceReport) -> legacy::ScanPerformanceReport = |value| value;
    let _counters: fn(ir::ScanPerformanceCounters) -> legacy::ScanPerformanceCounters =
        |value| value;
    let _error: fn(ir::ScanPerformanceOpenError) -> legacy::ScanPerformanceOpenError =
        |value| value;
    let _stream: fn(ir::ScanPerformanceStream) -> legacy::ScanPerformanceStream = |value| value;
    let _scans: fn(legacy::ScanPerformanceReport) -> (ir::ScanParameters, ir::ScanParameters) =
        |value| (value.commanded, value.achieved);
    let _open: fn(
        &mut legacy::SchedulingChannel,
        usize,
    ) -> Result<ir::ScanPerformanceStream, ir::ScanPerformanceOpenError> =
        legacy::SchedulingChannel::open_scan_performance;
}
