//! Backward-compatible safe Rust MEL façade.
//!
//! Existing `ams_mel::...` imports retain the same concrete owner and value
//! types. Domain-specific applications can use `ams-mel-ir` or `ams-mel-rf`
//! directly; shared identities and errors remain in `ams-mel-common`.
//! This façade does not load providers or implement an additional native ABI.
//! Provider acceptance and API coverage do not prove physical execution.
//! The Instrumentation channel, [typed level request](InstrumentationRequest) and
//! [metadata stream](InstrumentationMetadataStream) use the same types as `ams-mel-ir`;
//! use [`ChannelView`] for inherited requests.

pub use ams_mel_ir::shutdown;

#[doc(inline)]
pub use ams_mel_ir::{
    abi_version, ir_nuc, AbiVersion, About, ActiveBit, ActivityRecord, AttitudeRate,
    AzimuthElevation, BadPixel, BadPixelList, BadPixelReason, BandInfo, BandType, BitAction,
    BitCommand, BitConfiguration, BitControlInterface, BitResult, BitStatus, BitTypeDefinition,
    BufferFlag, BufferFlagsError, BufferInfo, BufferOpenError, C2MetadataCounters, C2MetadataEvent,
    C2MetadataStream, CannotComply, ChannelCapability, ChannelOperationError, ChannelType,
    ChannelView, CheckoutReleaseError, CommandReturn, CommandState, CommandStatus,
    CommsMetadataCounters, CommsMetadataOpenError, CommsMetadataStream, CommsRequest,
    CommsTestReport, CommsTestRequest, CommsTestResult, CompletedBit, CompletedBitItem,
    ComponentLocation, ComponentState, ConfigSetCommand, ControlChannel, ControlConfig,
    CoordinateFrameReference, CoordinateSystem, CsciInfo, CsciMode, CsciVersion, DegradationMethod,
    Error, ErrorKind, Euler, ExecuteTaskAck, ExecuteTaskAckCounters, ExecuteTaskAckOpenError,
    ExecuteTaskAckStream, FailureLevel, Fault, FaultAmbiguityGroup, FaultData, FaultSeverity,
    FaultState, ForeignKey, ForwardRightDown, Frame, HealthConfig, HealthMetadataCounters,
    HealthMetadataEvent, HealthMetadataKind, HealthMetadataStream, HealthStatusChannel, HostBuffer,
    ImageBand, ImageCheckoutCounters, ImageCheckoutLease, ImageCheckoutReceiver, ImageConfig,
    ImageControlConfig, ImageFlip, ImageLocation, ImageMetadataCounters, ImageMetadataEvent,
    ImageMetadataStream, ImageStream, ImageType, InstallationDetails, InstrumentationChannel,
    InstrumentationConfig, InstrumentationLevelCommand, InstrumentationMetadataCounters,
    InstrumentationMetadataStream, InstrumentationPriority, InstrumentationReport,
    InstrumentationRequest, InstrumentationResult, LineOfSightEuler, LineOfSightQuaternion,
    LineOfSightQuaternionOpenError, LineOfSightQuaternionStream, LineOfSightReport, MelErrorCode,
    MetadataCapability, MfaComponent, MfaMode, MfaState, MfaStatus, ModeCommand, ModeRequest,
    ModeResult, NameValuePair, NavigationReport, NavigationRequest, NavigationResponse,
    NavigationResult, NorthEastDown, NucCounters, NucOpenError, NucPixelValue, NucPointType,
    NucStream, NucTempData, NucTempPoint, OpticalDistortionMap, OpticalDistortionMapOpenError,
    OpticalDistortionMapStream, PixelFormat, PositionSolutionState, PositionVelocityCovariance,
    ProviderVersion, Quaternion, RangeAzimuthElevation, RequestSystemTrackData, ReturnRequest,
    ReturnResult, RowCol, ScanParameters, ScanPerformanceCounters, ScanPerformanceOpenError,
    ScanPerformanceReport, ScanPerformanceStream, ScanType, SchedCreatedRep,
    ScheduleCreatedCounters, ScheduleCreatedOpenError, ScheduleCreatedStream, SchedulingChannel,
    SchedulingConfig, SchedulingPrioritizedTrackListCommand, SchedulingScanTask,
    SchedulingStareParameters, SchedulingStareTask, SchedulingTaskInfo, SchedulingTrackData,
    SchedulingTrackParameters, SchedulingTrackTarget, SchedulingTrackTask, SecurityArtifact,
    SecurityAuditRecord, SecurityAuthenticationCategory, SecurityEvent, SecurityEventKind,
    SecurityFileManagementCategory, SecurityIntegrityCategory, SecurityKeyManagementCategory,
    SecurityOutcome, SecuritySanitizationCategory, SecuritySeverity, SecuritySystemCategory,
    SensorType, Session, SessionOptions, StackFrameHeader, StackedChannel, StackedConfig,
    StackedReleaseEvent, StackedReleaseObserver, StackedReleasePoll, StackedReleaseReason,
    StateTransitionStatus, StreamCounters, SubsystemDependency, SubsystemStatus,
    TaskCompletionStatus, TaskEventType, TaskEvents, TaskEventsCounters, TaskEventsOpenError,
    TaskEventsStream, TaskExecutingCounters, TaskExecutingOpenError, TaskExecutingRep,
    TaskExecutingStream, TaskKind, TaskListAction, TemperatureState, TemperatureStatus,
    TrackChannel, TrackConfig, TrackListRequest, TrackListResponse, TrackListResult,
    TrackMetadataCounters, TrackMetadataEvent, TrackMetadataStream, UciId,
    UnsupportedTrackMetadataKind, UpdateTrackListCounters, UpdateTrackListOpenError,
    UpdateTrackListResponse, UpdateTrackListStream, SCHEDULING_TRACK_TARGET_CAPACITY,
};

pub use ams_mel_ir::{
    CandidateObject, CandidateObjectHeader, CandidateObjectMessage, CandidateObjectPreProc,
    CandidateObjectPreProcMessage, Directional, HotRegion, HotRegionType, SensorInertialState,
    Uncertainty,
};
#[doc(inline)]
pub use ams_mel_ir::{
    CloseDisposition, DetachAttempt, DetachCleanup, DetachObservation, DetachResult,
};
#[doc(inline)]
pub use ams_mel_ir::{
    ImageReleaseEvent, ImageReleaseObserver, ImageReleasePoll, ImageReleaseReason, ReleaseCleanup,
    ReleaseOutcome, ReleaseResult,
};
#[doc(inline)]
pub use ams_mel_ir::{IrstTrackMode, IrstTrackReport, IrstTrackState};

#[doc(inline)]
pub use ams_mel_rf::{
    RfAdmin, RfData, RfFaceInfo, RfFrequencyRange, RfJobDataFormat, RfMfaInfo, RfMfaState,
};
