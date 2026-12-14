# MEL remaining work

Grouped by dependency, domain, layer and interface/header family. IDs refer to the [ledger](ledger.json). Resolve uncertain contracts first. Then prioritize binding-only tasks wherever native is complete. Gains are upper bounds per listed layer, not promises. Do not sum overlapping qualification, native and binding tasks, or count exposure/profile gains as unique operations.

For each task: review pinned fields and units, resource closure, malformed data and refusal paths; require compiled C and typed mock tests, then independent review. For notifications exercise late delivery and teardown; for requests exercise timeouts and retained owners. Live interoperability needs separate provider-specific evidence. Qualification tasks must resolve the evidence gap before implementation is assumed.

## 0. Qualification or documentation / COMMON

### ActiveBIT.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::ActiveBIT`

### BIT_Configuration.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::BIT_Configuration`
- `common:type:ams::iface::mel::BIT_ControlInterface`
- `common:type:ams::iface::mel::BIT_Type`

### BIT_Status.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::BIT_Status`

### BaseSecurityEventType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::BaseSecurityEventType`

### CalibrationStatus.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::CalibrationStatus`

### CommonMEL.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::RequestFor`
- `common:type:ams::iface::mel::VersionInfo`

### CompletedBIT.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::BIT_Result`
- `common:type:ams::iface::mel::CompletedBIT`
- `common:type:ams::iface::mel::CompletedBIT_Item`

### Directional.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::ComponentLocation`
- `common:type:ams::iface::mel::Directional`
- `common:type:ams::iface::mel::NorthEastDown`

### DiscreteStatus.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::DiscreteStatus`

### Error.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::Error`
- `common:type:ams::iface::mel::ErrorCode`

### ErrorOr.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::ErrorOr`

### Fault.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::Fault`
- `common:type:ams::iface::mel::FaultAmbiguityGroup`
- `common:type:ams::iface::mel::FaultSeverity`
- `common:type:ams::iface::mel::FaultState`

### MFA_Component.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::ComponentState`
- `common:type:ams::iface::mel::InstallationDetails`
- `common:type:ams::iface::mel::MFA_Component`
- `common:type:ams::iface::mel::MFA_State`
- `common:type:ams::iface::mel::MFA_Status`
- `common:type:ams::iface::mel::StateTransitionStatus`
- `common:type:ams::iface::mel::TemperatureState`
- `common:type:ams::iface::mel::TemperatureStatus`

### MFA_SecurityAuditRecord.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::MFA_SecurityAuditRecord`
- `common:type:ams::iface::mel::MFA_SecurityAuditRecord::OutcomeEnum`
- `common:type:ams::iface::mel::MFA_SecurityAuditRecord::SecurityEventType`
- `common:type:ams::iface::mel::MFA_SecurityAuditRecord::SeverityEnum`

### MFA_StatusDetailed.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::MFA_StatusDetailed`

### NavigationReport.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::AttitudeRate`
- `common:type:ams::iface::mel::NavigationReport`
- `common:type:ams::iface::mel::PositionSolutionState`
- `common:type:ams::iface::mel::PositionVelocityCovariance`

### SecurityArtifact.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SecurityArtifact`

### SecurityAuthenticationType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SecurityAuthenticationType`
- `common:type:ams::iface::mel::SecurityAuthenticationType::SecurityAuthenticationEnum`

### SecurityFileManagementType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SecurityFileManagementType`
- `common:type:ams::iface::mel::SecurityFileManagementType::SecurityFileManagementEnum`

### SecurityIntegrityType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SecurityIntegrityType`
- `common:type:ams::iface::mel::SecurityIntegrityType::SecurityIntegrityEnum`

### SecurityKeyManagementType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SecurityKeyManagementType`
- `common:type:ams::iface::mel::SecurityKeyManagementType::SecurityKeyManagementEnum`

### SecuritySanitizationType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SecuritySanitizationType`
- `common:type:ams::iface::mel::SecuritySanitizationType::SecuritySanitizationEnum`

### SecuritySystemType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SecuritySystemType`
- `common:type:ams::iface::mel::SecuritySystemType::SecuritySystemEnum`

### SubsystemCalibration.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::CalibrationConfiguration`
- `common:type:ams::iface::mel::SubsystemCalibration`
- `common:type:ams::iface::mel::SubsystemCalibrationControlInterfaces`

### SubsystemCompletedCalibration.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SubsystemCompletedCalibration`

### SubsystemCompletedCalibrationItemType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::SubsystemCalibrationResult`
- `common:type:ams::iface::mel::SubsystemCompletedCalibrationItemType`

### UCI_ID.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `common:type:ams::iface::mel::UCI_ID`

### constants — native, ada, rust, python (constants)

Native: unverified; audit; no assumed gain.

- `common:constant:ams::iface::mel::CMN_MEL_API_VERSION`
- `common:constant:ams::iface::mel::UUID_SIZE`

## 0. Qualification or documentation / IR

### AbortTask.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::AbortTask`

### ActivityRecord.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ActivityRecord`

### BIT_Command.h — rust (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::BIT_Command`

### BadPixel.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::BadPixel`

### BadPixelList.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::BadPixelList`

### BandInfo.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::BandInfo`
- `ir:type:ams::iface::irmel::BandType`

### CalibrationConfigurationCmd.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CalibrationConfigurationCmd`

### CalibrationStatusCmd.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CalibrationStatusCmd`

### CameraCommand.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CameraCommand`

### CameraCommandResp.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CameraCommandResp`

### CameraProtectCmd.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CameraProtectCmd`
- `ir:type:ams::iface::irmel::CameraProtectCmdResp`
- `ir:type:ams::iface::irmel::CmdResp`

### CandidateObject.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CandidateObject`

### CandidateObjectHeader.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CandidateObjectHeader`

### CandidateObjectMessage.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CandidateObjectMessage`

### CandidateObjectPreProc.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CandidateObjectPreProc`

### CandidateObjectPreProcMessage.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CandidateObjectPreProcMessage`

### ChannelCapability.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ChannelCapability`
- `ir:type:ams::iface::irmel::ChannelCapability::BandIndex`

### ChannelCommsTestReq.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ChannelCommsTestReq`

### ChannelMetadataCapabilityType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ChannelMetadataCapabilityType`

### ChannelType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ChannelType`

### CommandStatus.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CommandStatus`

### CommonIR_MEL.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::BadPixelReason`
- `ir:type:ams::iface::irmel::BufferFlag`
- `ir:type:ams::iface::irmel::CSCIMode`
- `ir:type:ams::iface::irmel::CannotComply`
- `ir:type:ams::iface::irmel::CommandState`
- `ir:type:ams::iface::irmel::ContributingSensor`
- `ir:type:ams::iface::irmel::CoordFrameRef`
- `ir:type:ams::iface::irmel::DegradationMethod`
- `ir:type:ams::iface::irmel::Failure`
- `ir:type:ams::iface::irmel::ImageFlag`
- `ir:type:ams::iface::irmel::ImageFlip`
- `ir:type:ams::iface::irmel::ImageType`
- `ir:type:ams::iface::irmel::IrstTrackMode`
- `ir:type:ams::iface::irmel::IrstTrackState`
- `ir:type:ams::iface::irmel::MFA_Mode`
- `ir:type:ams::iface::irmel::PixelFormat`
- `ir:type:ams::iface::irmel::Priority`
- `ir:type:ams::iface::irmel::Return`
- `ir:type:ams::iface::irmel::ScanDir`
- `ir:type:ams::iface::irmel::SensorIDType`
- `ir:type:ams::iface::irmel::SensorType`
- `ir:type:ams::iface::irmel::Task`
- `ir:type:ams::iface::irmel::TaskCompStatus`
- `ir:type:ams::iface::irmel::TaskListAction`

### ConfigSetCommand.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ConfigSetCommand`

### EraseCommand.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::EraseCommand`

### EraseCommandType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::EraseCommandType`

### EventType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::EventType`

### HotRegion.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::HotRegion`
- `ir:type:ams::iface::irmel::HotRegionTypeEnum`

### IRSTScanTask.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::IRSTScanTask`

### IRSTStareTask.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::IRSTStareTask`

### IRSTTrackReport.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::IRSTTrackReport`

### IRSTTrackTask.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::IRSTTrackTask`

### IR_Directional.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::IR_Directional`

### InstrumentationChannel — rust (inherited)

Native: complete; audit; no assumed gain.

- `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### InstrumentationLevelCmd.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::InstrumentationLevelCmd`

### InstrumentationReport.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::InstrumentationReport`

### LineOfSightEuler.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::LineOfSightEuler`

### LineOfSightReport.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::LineOfSightReport`

### ModeCmd.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ModeCmd`

### NUC_TempData.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `ir:type:ams::iface::irmel::NUC_TempData`

### NavError.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::NavError`

### NavigationReportResp.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::NavigationReportResp`

### PrioritizedTrackListCmd.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::PrioritizedTrackListCmd`

### RequestSystemTrackData.h — rust (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::RequestSystemTrackData`

### ScanParam.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ScanParam`

### ScanPerformanceReport.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ScanPerformanceReport`

### ScanType.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::ScanType`

### SchedCreatedRep.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::SchedCreatedRep`

### SensorInertialState.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::SensorInertialState`

### SensorNavState.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::CoordinateSystemType`
- `ir:type:ams::iface::irmel::SensorNavState`

### StareTaskParam.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::StareTaskParam`

### SubsystemCSCIInfo.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::SubsystemCSCIInfo`

### SubsystemDepInfo.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::SubsystemDepInfo`

### SubsystemStatusResp.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::SubsystemStatusResp`

### SystemTrackDataResponse.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::SystemTrackDataResponse`

### TaskEvents.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TaskEvents`

### TaskExecutingRep.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TaskExecutingRep`

### TaskInfo.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TaskInfo`

### TempPoint.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TempPoint::PixelValue`
- `ir:type:ams::iface::irmel::TempPointType`

### TrackData.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TrackData`

### TrackDataUpdate.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TrackDataUpdate`

### TrackListResponse.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TrackListResponse`

### TrackStatus.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TrackStatus`

### TrackTaskData.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TrackTaskData`

### TrackTaskParam.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::TrackTaskParam`

### Uncertainty.h — rust (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::Uncertainty`

### UpdateTrackListResponse.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::UpdateTrackListResponse`

### Version.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `ir:type:ams::iface::irmel::Version`

### constants — native, ada, rust, python (constants)

Native: unverified; audit; no assumed gain.

- `ir:constant:ams::iface::irmel::IR_MEL_API_VERSION`
- `ir:constant:ams::iface::irmel::MAX_CANDIDATE_OBJECTS`
- `ir:constant:ams::iface::irmel::MAX_TRACKS`
- `ir:constant:ams::iface::irmel::referenceimplementation::strSensorTypeUnspecified`

## 0. Qualification or documentation / RF

### CancelStatus.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::CancelError`
- `rf:type:ams::iface::rfmel::CancelStatus`

### CommonModulations.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::CommonModulations`
- `rf:type:ams::iface::rfmel::Modulation`
- `rf:type:ams::iface::rfmel::WaveformBuffer`

### CommonModulations.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::CpfskPulse`
- `rf:type:ams::iface::rfmel::CustomWaveform`
- `rf:type:ams::iface::rfmel::EventWaveformProfilePattern`
- `rf:type:ams::iface::rfmel::LinearFrequencyModulation`
- `rf:type:ams::iface::rfmel::OnOffKeying`
- `rf:type:ams::iface::rfmel::PhaseCode`
- `rf:type:ams::iface::rfmel::Tone`
- `rf:type:ams::iface::rfmel::WaveformProfileIterations`
- `rf:type:ams::iface::rfmel::WaveformProfileParams`

### DataPipeConnections.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::DataPipeConnections`

### DirectAccessEndpoint.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::DirectAccessEndpoint::Type`

### ElementGroupCommandList.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::ElementGroupCommandList`

### ElementGroupConnections.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::ElementGroupConnections`

### ElementGroupDescriptorLookupMap.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::ElementGroupDescriptorLookupMap`

### ElementGroupToEndpointConnections.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::ElementGroupToEndpointConnections`

### JobDataFormat.h — python (representation)

Native: complete; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::JobDataFormat`

### JobDataFormat.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::DataPacketExtraLarge`
- `rf:type:ams::iface::rfmel::DataPacketLarge`
- `rf:type:ams::iface::rfmel::DataPacketMedium`
- `rf:type:ams::iface::rfmel::DataPacketSmall`
- `rf:type:ams::iface::rfmel::JobDataPointer`

### JobDataFormat.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::ComplexI16VecPtr`
- `rf:type:ams::iface::rfmel::ComplexI8VecPtr`
- `rf:type:ams::iface::rfmel::JobTransmitVector`

### JobEvent.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::JobEvent`
- `rf:type:ams::iface::rfmel::ReceiveEvent`
- `rf:type:ams::iface::rfmel::TransmitEvent`

### JobEvent.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::JobEvent::Direction`
- `rf:type:ams::iface::rfmel::JobEvent::EventTerminationType`

### JobInterval.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::JobInterval`

### JobInterval.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::Sequence`

### JobIntervalStatus.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::JobEventLogInfo`
- `rf:type:ams::iface::rfmel::JobIntervalStatus`

### JobRequest.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::JobRequest`

### JobRequest.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::RejectedReason`

### LocalFunctionCommand.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::LFAddressValue`
- `rf:type:ams::iface::rfmel::LocalFunctionAddress`
- `rf:type:ams::iface::rfmel::LocalFunctionCommand`
- `rf:type:ams::iface::rfmel::LocalFunctionValue`

### MELComplex.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::MELComplex`

### ModulationExtensionBase.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::ModulationExtensionBase`

### PhysicalData.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::PhysicalData`

### Point3D.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::Point3D`

### Pointing.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::BaselineRelativePointing`
- `rf:type:ams::iface::rfmel::ECEFPointing`
- `rf:type:ams::iface::rfmel::FaceRelativePointing`
- `rf:type:ams::iface::rfmel::LLAPointing`
- `rf:type:ams::iface::rfmel::PlatformRelativePointing`

### Polygon.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::Polygon`

### ProductRxMetadata.h — rust, python (representation)

Native: partial; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::ProductRxMetadata`

### ProductStreamParams.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::EndpointParameters`
- `rf:type:ams::iface::rfmel::ProductStreamParams`

### PulseDetectionSettings.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::PulseDetectionMofN`
- `rf:type:ams::iface::rfmel::PulseDetectionSettings`
- `rf:type:ams::iface::rfmel::PulseDetectionThreshold`
- `rf:type:ams::iface::rfmel::PulseDetectionThresholdReference`
- `rf:type:ams::iface::rfmel::PulseDetectionTimeTagAmplitudeThreshold`

### RFMELStatusEnums.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::CapabilityAvailability`
- `rf:type:ams::iface::rfmel::CapabilityStateCommand`
- `rf:type:ams::iface::rfmel::LineProjection`
- `rf:type:ams::iface::rfmel::MessageState`

### RFMELTypes.h — python (representation)

Native: complete; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::FaceID`
- `rf:type:ams::iface::rfmel::Frequency`
- `rf:type:ams::iface::rfmel::FrequencyRange`

### RFMELTypes.h — rust, python (representation)

Native: complete; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::AnglePair`
- `rf:type:ams::iface::rfmel::LocalFunctionTypeID`
- `rf:type:ams::iface::rfmel::PrecedenceWithinPriority`
- `rf:type:ams::iface::rfmel::Priority`
- `rf:type:ams::iface::rfmel::StreamID`
- `rf:type:ams::iface::rfmel::TxPowerLevel`
- `rf:type:ams::iface::rfmel::TxPowerModeID`
- `rf:type:ams::iface::rfmel::VirtualApertureDefinitionID`
- `rf:type:ams::iface::rfmel::VirtualApertureInstanceID`
- `rf:type:ams::iface::rfmel::WeightType`

### RFMELTypes.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::Angle`
- `rf:type:ams::iface::rfmel::BufferRepeatMode`
- `rf:type:ams::iface::rfmel::Conic`
- `rf:type:ams::iface::rfmel::DataItemFormat`
- `rf:type:ams::iface::rfmel::DataPacketType`
- `rf:type:ams::iface::rfmel::DataPipeLabel`
- `rf:type:ams::iface::rfmel::DataSampleFormat`
- `rf:type:ams::iface::rfmel::DutyFactor`
- `rf:type:ams::iface::rfmel::ElementGroupLabel`
- `rf:type:ams::iface::rfmel::EndpointID`
- `rf:type:ams::iface::rfmel::ExecutionType`
- `rf:type:ams::iface::rfmel::JobEventID`
- `rf:type:ams::iface::rfmel::JobEventLogTriggerType`
- `rf:type:ams::iface::rfmel::JobIntervalCompletionStatus`
- `rf:type:ams::iface::rfmel::JobIntervalStatusEnable`
- `rf:type:ams::iface::rfmel::Mode`
- `rf:type:ams::iface::rfmel::ModulationType`
- `rf:type:ams::iface::rfmel::PointingType`
- `rf:type:ams::iface::rfmel::RemoteAccessType`
- `rf:type:ams::iface::rfmel::StokesVector`
- `rf:type:ams::iface::rfmel::VirtualAddress`

### RfActivity.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::RfActivity::State`

### SupportCapabilityStatusBase.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::SupportCapabilityStatusBase`

### TimedZone.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::TimeSpan`
- `rf:type:ams::iface::rfmel::TimedZone`

### TxPowerModeData.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::TxPowerModeData`

### VirtualAperture.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::JobStatus`

### VirtualApertureInstanceDescriptor.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::vadb::VirtualApertureInstanceDescriptor`

### VirtualApertureInstanceStatusReport.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::VirtualApertureInstanceStatusReport`
- `rf:type:ams::iface::rfmel::VirtualApertureStatus`

### VirtualApertureStatusReport.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::VirtualApertureStatusReport`

### WaveformStream.h — native, ada, rust, python (representation)

Native: unverified; audit; no assumed gain.

- `rf:type:ams::iface::rfmel::WaveformStream`

### constants — native, ada, rust, python (constants)

Native: unverified; audit; no assumed gain.

- `rf:constant:ams::iface::rfmel::AmsVitaDataPacketOverheadBytes`
- `rf:constant:ams::iface::rfmel::AmsVitaDataPacketPayloadBytes`
- `rf:constant:ams::iface::rfmel::DataPipe::DEFAULT`
- `rf:constant:ams::iface::rfmel::ExtraLarge`
- `rf:constant:ams::iface::rfmel::Large`
- `rf:constant:ams::iface::rfmel::Medium`
- `rf:constant:ams::iface::rfmel::Small`
- `rf:constant:ams::iface::rfmel::TransmitEvent::NO_MODULATION`
- `rf:constant:ams::iface::rfmel::polarization::Horizontal`
- `rf:constant:ams::iface::rfmel::polarization::LHC`
- `rf:constant:ams::iface::rfmel::polarization::Minus45`
- `rf:constant:ams::iface::rfmel::polarization::Plus45`
- `rf:constant:ams::iface::rfmel::polarization::RHC`
- `rf:constant:ams::iface::rfmel::polarization::Unpolarized`
- `rf:constant:ams::iface::rfmel::polarization::Vertical`
- `rf:constant:ams::iface::rfmel::vadb::EntryPointName`

### unresolved — native, ada, rust, python (unresolved)

Native: unverified; audit; no assumed gain.

- `rf:forward:ams::iface::rfmel::EndpointFail`
- `rf:forward:ams::iface::rfmel::UCI`
- `rf:forward:ams::iface::rfmel::VirtualApertureFailReason`

## 1. Shared data representation / COMMON

### BIT_Command.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `common:type:ams::iface::mel::BIT_Command`

## 1. Shared data representation / IR

### Config.h — native, ada, rust, python (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::Config`

### LFStatus.h — native, ada, rust, python (representation)

Native: missing; up to +3 representation.

- `ir:type:ams::iface::irmel::FaultEnum`
- `ir:type:ams::iface::irmel::LFStatus`
- `ir:type:ams::iface::irmel::LFStatusEnum`

### NUC_TempData.h — native, ada, rust, python (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::NUC_TempData`

### StackFrameHeader.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `ir:type:ams::iface::irmel::StackFrameHeader`

### TempPoint.h — native, ada, rust, python (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::TempPoint`

## 1. Shared data representation / RF

### AntennaPerformanceProfile.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaPerformanceProfile`

### AntennaResourceInstanceStatus.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaResourceInstanceStatus`

### AntennaStatus.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaStatus`

### BIT_Command.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::BIT_Command`

### CommonModulations.h — native, ada, rust, python (representation)

Native: partial; up to +3 representation.

- `rf:type:ams::iface::rfmel::CommonModulations`
- `rf:type:ams::iface::rfmel::Modulation`
- `rf:type:ams::iface::rfmel::WaveformBuffer`

### ComponentSettings.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettings`

### ComponentSettingsParameter.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettingsParameter`

### Configuration.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::Configuration`

### JobDataFormat.h — native, ada, rust, python (representation)

Native: partial; up to +5 representation.

- `rf:type:ams::iface::rfmel::DataPacketExtraLarge`
- `rf:type:ams::iface::rfmel::DataPacketLarge`
- `rf:type:ams::iface::rfmel::DataPacketMedium`
- `rf:type:ams::iface::rfmel::DataPacketSmall`
- `rf:type:ams::iface::rfmel::JobDataPointer`

### JobEvent.h — native, ada, rust, python (representation)

Native: partial; up to +3 representation.

- `rf:type:ams::iface::rfmel::JobEvent`
- `rf:type:ams::iface::rfmel::ReceiveEvent`
- `rf:type:ams::iface::rfmel::TransmitEvent`

### JobInterval.h — native, ada, rust, python (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::JobInterval`

### JobRequest.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::NextJIBFunction`

### JobRequest.h — native, ada, rust, python (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::JobRequest`

### MELComplex.h — native, ada, rust, python (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::MELComplex`

### ProductRxMetadata.h — native, ada, rust, python (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::ProductRxMetadata`

### RDMAExternalEndpointParams.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAExternalEndpointParams`

### RDMAMemoryRegionParams.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAMemoryRegionParams`

### RFMELStatusEnums.h — native, ada, rust, python (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::ComponentSetting`
- `rf:type:ams::iface::rfmel::SubsystemSetting`

### RFMELTypes.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::InhibitRequestID`

### RF_Operation.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Operation`

### RF_Profile.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Profile`

### RF_ProfileBand.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileBand`

### RF_ProfileZone.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileZone`

### RF_Report.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Report`

### RfActivity.h — native, ada, rust, python (representation)

Native: missing; up to +3 representation.

- `rf:type:ams::iface::rfmel::RfActivity`
- `rf:type:ams::iface::rfmel::RfActivityCallback`
- `rf:type:ams::iface::rfmel::RfActivityCallbackId`

### RfActivityFilter.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RfActivityFilter`

### SubsystemConfiguration.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemConfiguration`

### SubsystemSettings.h — native, ada, rust, python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemSettings`

### Weights.h — native, ada, rust, python (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::TwoDimWeights`
- `rf:type:ams::iface::rfmel::Weights`

## 2. Lifecycle or ownership / IR

### Buffer — native, ada, rust, python (operation)

Native: partial; up to +3 operation.

- `ir:operation:ams::iface::irmel::Buffer::getBufferAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::getImageAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::release()`

### Channel — native, ada, rust, python (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::Channel::enable()`

### Control — native, ada, rust, python (operation)

Native: partial; up to +2 operation.

- `ir:operation:ams::iface::irmel::Control::attachChannel(const Config&)`
- `ir:operation:ams::iface::irmel::Control::detachChannel(std::shared_ptr<Channel>)`

### ImageListener — native, ada, rust, python (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::ImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`

### StackedImageListener — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `ir:operation:ams::iface::irmel::StackedImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`
- `ir:operation:ams::iface::irmel::StackedImageListener::onImageStack(Channel&,const StackFrameHeader&,std::shared_ptr<Buffer>)`

### acquisition — native, ada, rust, python (acquisition)

Native: missing; up to +6 acquisition.

- `ir:profile:Bayer`
- `ir:profile:GPU/RDMA buffers`
- `ir:profile:Higher-bit-depth monochrome`
- `ir:profile:Multiband`
- `ir:profile:Packed pixel formats`
- `ir:profile:RGB`

### acquisition — native, ada, rust, python (acquisition)

Native: partial; up to +2 acquisition.

- `ir:profile:Generic application-managed buffers`
- `ir:profile:StackedImage`

## 2. Lifecycle or ownership / RF

### AdminMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::create(const std::string&)`

### C2MEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::C2MEL::create(const std::string&)`

### COSITEMEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### COSITEMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::COSITEMEL::create(const std::string&)`

### DEAMEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### DEAMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::DEAMEL::create(const std::string&)`

### DataMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::create(const std::string&)`

### MonitorMEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### MonitorMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::MonitorMEL::create(const std::string&)`

### RFCreateFunctions — native, ada, rust, python (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::fnCOSITEMEL::fnCOSITEMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnDEAMEL::fnDEAMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnMonitorMEL::fnMonitorMEL(std::string_view)`

### RFFactory — native, ada, rust, python (operation)

Native: missing; up to +6 operation.

- `rf:operation:ams::iface::rfmel::RFFactory::createAdminMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createC2MEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createCOSITEMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDEAMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDataMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createMonitorMEL(int)`

### RFMEL — native, ada, rust, python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### vadb — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::vadb::Load::Load(const std::filesystem::path&)`

## 2. Shared native infrastructure / IR

### HealthStatusChannel — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `ir:operation:ams::iface::irmel::HealthStatusChannel::registerMetadataCallback(std::function<void(Channel&,const LFStatus*const)>)`

## 2. Shared native infrastructure / RF

### AdminMEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### AdminMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::requestSubsystemConfiguration()`

### AdminMEL — native, ada, rust, python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::getUCIControl()`

### BIT_Base — native, ada, rust, python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Control — native, ada, rust, python (inherited)

Native: missing; up to +4 inherited.

- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Control — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BIT_Control::commandBIT(const ams::iface::rfmel::BIT_Command&)`

### BIT_Monitor — native, ada, rust, python (inherited)

Native: missing; up to +4 inherited.

- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BaseEndpoint — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### BaseVirtualAperture — native, ada, rust, python (operation)

Native: partial; up to +8 operation.

- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### C2MEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `C2MEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### C2MEL — native, ada, rust, python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::C2MEL::createWaveformTxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::C2MEL::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::C2MEL::registerExternalTxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::C2MEL::requestCachedWaveform(Priority,const std::vector<std::complex<double>>&,Frequency)`

### COSITEMEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### COSITEMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::COSITEMEL::requestInhibitVirtualAperture(VirtualApertureDefinitionID,Priority,const std::string&,const std::vector<ams::iface::mel::UCI_ID>&)`

### CachedWaveform — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::CachedWaveform::getNumSamples() const`
- `rf:operation:ams::iface::rfmel::CachedWaveform::getSampleRate() const`

### CalibrationBase — native, ada, rust, python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — native, ada, rust, python (inherited)

Native: missing; up to +4 inherited.

- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::CalibrationControl::commandCalibration()`

### CalibrationMonitor — native, ada, rust, python (inherited)

Native: missing; up to +4 inherited.

- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### DEAMEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### DEAMEL — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DEAMEL::registerExternalDAEndpoint(const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::DEAMEL::requestDirectAccessVirtualAperture(VirtualApertureDefinitionID,Priority,const std::vector<std::string>&,const std::string&)`

### DataMEL — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::registerExternalRxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`

### DataMEL — native, ada, rust, python (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::createProductRxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::DataMEL::getRFMFAInfo() const`

### DataPipe — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&&) const`
- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&) const`

### DirectAccessEndpoint — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `DirectAccessEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### DirectAccessEndpoint — native, ada, rust, python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::getType() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::isDataReadyCallbackEnabled() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::send(unsigned char*,size_t)`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::setDataReadyCallback(std::function<void(EndpointID,unsigned char*,size_t)>&)`

### DirectAccessVirtualAperture — native, ada, rust, python (inherited)

Native: missing; up to +8 inherited.

- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### DirectAccessVirtualAperture — native, ada, rust, python (operation)

Native: missing; up to +6 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getControlEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getDataEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getExpiration() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getStreamID() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getTimeRemaining() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::setExpirationCallback(std::function<void(VirtualApertureDefinitionID&)>&)`

### EMCON_Base — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — native, ada, rust, python (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Control::addRF_Profile(const RF_Profile&)`
- `rf:operation:ams::iface::rfmel::EMCON_Control::removeRF_Profile(const ams::iface::mel::UCI_ID&)`

### EMCON_Monitor — native, ada, rust, python (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### ElementGroupCommand — native, ada, rust, python (operation)

Native: missing; up to +9 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getDesiredDutyFactor() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getElementGroupLabel() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getEndpointIDs() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedCenterFrequencies() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefEndpointIDs()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedCenterFrequencies()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getTxPower() const`

### ElementGroupCommand — native, ada, rust, python (operation)

Native: partial; up to +6 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addEndpointIDs(const std::set<EndpointID>&,DataPipeLabel)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedCenterFrequencies(FrequencyRange)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedPointingAngle(PointingType const&)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getMode() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setDesiredDutyFactor(DutyFactor)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setTxPower(TxPowerLevel)`

### ExternalEndpoint — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getEndpointID() const`

### InhibitVirtualAperture — native, ada, rust, python (inherited)

Native: missing; up to +8 inherited.

- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### InhibitVirtualAperture — native, ada, rust, python (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::activate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::deactivate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::request(ams::iface::rfmel::FrequencyRange,ams::iface::rfmel::Priority)`

### JobDetail — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::getJobIntervalStatusCallback() const`

### JobDetail — native, ada, rust, python (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::addJobIntervals(const std::vector<JobInterval>&)`
- `rf:operation:ams::iface::rfmel::JobDetail::getRxStreamIDs(size_t) const`

### MonitorMEL — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### MonitorMEL — native, ada, rust, python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::MonitorMEL::addRfActivityCallback(RfActivityCallback,std::optional<RfActivityFilter>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::getUCI() const`
- `rf:operation:ams::iface::rfmel::MonitorMEL::removeRfActivityCallback(std::optional<std::set<RfActivityCallbackId>>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::requestSubsystemConfiguration()`

### PNT_Base — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Control — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `PNT_Control|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Monitor — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `PNT_Monitor|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### ProductRxEndpoint — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getRDMAMemoryRegionParams() const`

### ProductRxEndpoint — native, ada, rust, python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::setDataReadyCallback(std::function<void(std::shared_ptr<ProductRxMetadata>,JobDataPointer,size_t)>&)`

### RFFactory — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::RFFactory::loadRegistry(std::string_view)`

### RFMEL — native, ada, rust, python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### SettingsControl — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SettingsControl::commandComponentSettings(const ComponentSettings&)`
- `rf:operation:ams::iface::rfmel::SettingsControl::commandSettings(const SubsystemSettings&)`

### StatusBase — native, ada, rust, python (operation)

Native: missing; up to +12 operation.

- `rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — native, ada, rust, python (inherited)

Native: missing; up to +12 inherited.

- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — native, ada, rust, python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::StatusControl::commandErase()`

### StatusMonitor — native, ada, rust, python (inherited)

Native: missing; up to +12 inherited.

- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### SubsystemConfiguration — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getSubsystemID() const`

### UCI_Control — native, ada, rust, python (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getBITControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getCalibrationControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getEMCONControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getPNTControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getSettingsControl()`

### UCI_Control — native, ada, rust, python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getStatusControl()`

### UCI_Monitor — native, ada, rust, python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::UCI_Monitor::getBITMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getCalibrationMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getEMCONMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getStatusMonitor() const`

### VirtualAperture — native, ada, rust, python (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(std::shared_ptr<ElementGroupDescriptor>)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::createWeights(const std::string&,WeightType)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getStaticWeights(const std::string&) const`

### VirtualAperture — native, ada, rust, python (operation)

Native: partial; up to +5 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(ElementGroupLabel)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroupLabels() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getVAInstanceIDs() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::isSingleGroup() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::requestJob(JobRequest&)`

### VirtualApertureDatabase — native, ada, rust, python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::get(ams::iface::rfmel::VirtualApertureDefinitionID)`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getAvailableVADefinitionIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::loadVirtualApertureDefinitions(std::filesystem::path&)`

### VirtualApertureDefinition — native, ada, rust, python (operation)

Native: missing; up to +23 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuMountingPoint(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuToFaceDcm(size_t,size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getInstanceDescriptor(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getJobIntervalSetupTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getLocalFunctions() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxBeamBandwidthProduct() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousChannelBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousRFBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams(double) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobInterval() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobIntervalVectors() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinJobIntervalVectorTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getNumInstances() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getSupportedPacketTypes() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getVAInstanceIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isSimultaneousTxRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isTxSupported() const`

### WaveformTxEndpoint — native, ada, rust, python (inherited)

Native: missing; up to +1 inherited.

- `WaveformTxEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### WaveformTxEndpoint — native, ada, rust, python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getRDMAMemoryRegionParams() const`

## 3. Reuse native — Python binding / IR

### AbsoluteReferencePoint.h — python (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::AbsoluteReferencePoint`

### BIT_Command.h — python (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::BIT_Command`

### Buffer — python (operation)

Native: complete; up to +6 operation.

- `ir:operation:ams::iface::irmel::Buffer::addFlag(BufferFlag)`
- `ir:operation:ams::iface::irmel::Buffer::getContext() const`
- `ir:operation:ams::iface::irmel::Buffer::getFlags(std::vector<BufferFlag>&) const`
- `ir:operation:ams::iface::irmel::Buffer::getSize() const`
- `ir:operation:ams::iface::irmel::Buffer::init(void*,const size_t,const int64_t)`
- `ir:operation:ams::iface::irmel::Buffer::setFlags(const std::vector<BufferFlag>&)`

### C2Channel — python (inherited)

Native: complete; up to +3 inherited.

- `C2Channel|ir:operation:ams::iface::irmel::Channel::disable()`
- `C2Channel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `C2Channel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### C2Channel — python (operation)

Native: complete; up to +2 operation.

- `ir:operation:ams::iface::irmel::C2Channel::send(BIT_Command)`
- `ir:operation:ams::iface::irmel::C2Channel::send(CameraCommand)`

### Channel — python (operation)

Native: complete; up to +3 operation.

- `ir:operation:ams::iface::irmel::Channel::disable()`
- `ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### FactoryFunctions — python (operation)

Native: complete; up to +1 operation.

- `ir:operation:ams::iface::irmel::getBuffer::getBuffer(std::string_view,std::shared_ptr<::API_Manager>)`

### FrameHeader.h — python (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::FrameHeader`

### HealthStatusChannel — python (inherited)

Native: complete; up to +3 inherited.

- `HealthStatusChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `HealthStatusChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `HealthStatusChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### ImageChannel — python (inherited)

Native: complete; up to +3 inherited.

- `ImageChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `ImageChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `ImageChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### ImageChannel — python (operation)

Native: complete; up to +4 operation.

- `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectMessage*const)>)`
- `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectPreProcMessage*const)>)`
- `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const LOS3D_KinematicsType*const)>const&)`
- `ir:operation:ams::iface::irmel::ImageChannel::send(CameraCommand)`

### InstrumentationChannel — python (inherited)

Native: complete; up to +3 inherited.

- `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `InstrumentationChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### LOS3D_KinematicsType.h — python (representation)

Native: complete; up to +4 representation.

- `ir:type:ams::iface::irmel::AzElAnglePair`
- `ir:type:ams::iface::irmel::AzElUncertainty`
- `ir:type:ams::iface::irmel::LOS3D_KinematicsType`
- `ir:type:ams::iface::irmel::ReferenceFrame`

### LOS3D_OrientationCovariance.h — python (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::LOS3D_OrientationCovariance`

### RelativeSlantRangeLOS3D.h — python (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::RelativeSlantRangeLOS3D`

### SchedulingChannel — python (inherited)

Native: complete; up to +3 inherited.

- `SchedulingChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `SchedulingChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `SchedulingChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### SchedulingChannel — python (operation)

Native: complete; up to +1 operation.

- `ir:operation:ams::iface::irmel::SchedulingChannel::send(PrioritizedTrackListCmd)`

### StackedImageChannel — python (inherited)

Native: complete; up to +3 inherited.

- `StackedImageChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `StackedImageChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `StackedImageChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### StackedImageChannel — python (operation)

Native: complete; up to +1 operation.

- `ir:operation:ams::iface::irmel::StackedImageChannel::registerMetadataCallback(std::function<void(Channel&,const LOS3D_KinematicsType*const)>const&)`

### TrackChannel — python (inherited)

Native: complete; up to +3 inherited.

- `TrackChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

## 3. Reuse native — Python binding / RF

### C2MEL — python (inherited)

Native: complete; up to +1 inherited.

- `C2MEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### C2MEL — python (operation)

Native: complete; up to +1 operation.

- `rf:operation:ams::iface::rfmel::C2MEL::requestVirtualAperture(VirtualApertureDefinitionID,Priority,const std::vector<std::string>&,const std::string&,const std::vector<ams::iface::mel::UCI_ID>&)`

### DataMEL — python (inherited)

Native: complete; up to +2 inherited.

- `DataMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `DataMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### DataPipe — python (operation)

Native: complete; up to +4 operation.

- `rf:operation:ams::iface::rfmel::DataPipe::associateEndpoint(const EndpointID)`
- `rf:operation:ams::iface::rfmel::DataPipe::associateEndpoints(const std::set<EndpointID>&)`
- `rf:operation:ams::iface::rfmel::DataPipe::getAssociatedEndpoints() const`
- `rf:operation:ams::iface::rfmel::DataPipe::getLabel() const`

### ElementGroupDescriptor — python (operation)

Native: complete; up to +7 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getDataPipes() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getElementGroupLabel() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxDataRate() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxDutyFactor() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxRfBandwidth() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxSampleRate() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMode() const`

### JobDetail — python (operation)

Native: complete; up to +13 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::actualStartTime() const`
- `rf:operation:ams::iface::rfmel::JobDetail::cancelJob()`
- `rf:operation:ams::iface::rfmel::JobDetail::cancelRemainingJobIntervals()`
- `rf:operation:ams::iface::rfmel::JobDetail::extendJobEvent(uint32_t,JobEventID,ams::util::math::Femtoseconds)`
- `rf:operation:ams::iface::rfmel::JobDetail::finalize()`
- `rf:operation:ams::iface::rfmel::JobDetail::flush()`
- `rf:operation:ams::iface::rfmel::JobDetail::getJobDetailsID() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getJobRequestId() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getLookAheadTime() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getVADefinitionID() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getVAInstanceID() const`
- `rf:operation:ams::iface::rfmel::JobDetail::registerJobIntervalStatusCallback(const std::function<void(JobIntervalStatus)>&)`
- `rf:operation:ams::iface::rfmel::JobDetail::totalJobDuration() const`

### ProductRxEndpoint — python (operation)

Native: complete; up to +2 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getEndpointID() const`

### RFCreateFunctions — python (operation)

Native: complete; up to +2 operation.

- `rf:operation:ams::iface::rfmel::fnC2MEL::fnC2MEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnDataMEL::fnDataMEL(std::string_view)`

### RFMFAInfo — python (operation)

Native: complete; up to +24 operation.

- `rf:operation:ams::iface::rfmel::RFMFAInfo::containsOpenAdditions() const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getAGCProcessingTime(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getFaceIDs() const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getMaxNumUserDefinedContextBytes() const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getNumFaces() const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getPhysicalData(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getRxFrequencyRanges(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getSampleFrequencyRange(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getSupportedDataFormats() const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxFrequencyRanges(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxPowerModeCharacteristics(TxPowerModeID,ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxPowerModeCharacteristics(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::maxJobRequestLeadTime(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::minJobDetailLeadTime(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::minJobRequestLeadTime(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::quantizeDuration(ams::util::math::Femtoseconds) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::requiresEndpointAssociation(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::rxRxSwitchingTime(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::rxTxSwitchingTime(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::schedulerResolution() const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::supportsReceive(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::supportsTransmit(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::txRxSwitchingTime(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::txTxSwitchingTime(ams::iface::rfmel::FaceID) const`

### VirtualAperture — python (inherited)

Native: complete; up to +8 inherited.

- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### VirtualAperture — python (operation)

Native: complete; up to +10 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::dynamicWeightsSupported() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getDataPipes()`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroups() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getLocalFunctionStatus(VirtualApertureInstanceID,LocalFunctionTypeID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getLocalFunctions() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getMaxTxAttenuation(size_t,TxPowerModeID,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getTxApertureGain(size_t,TxPowerModeID,WeightType,double,ams::iface::rfmel::AnglePair,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getTxPeakRadiatedPower(size_t,TxPowerModeID,double,double,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getTxRadiatedPower(size_t,TxPowerModeID,double,WeightType,double,ams::iface::rfmel::AnglePair,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::isCachedWaveformSupported() const`

## 3. Reuse native — Rust binding / IR

### AbsoluteReferencePoint.h — rust (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::AbsoluteReferencePoint`

### C2Channel — rust (operation)

Native: complete; up to +9 operation.

- `ir:operation:ams::iface::irmel::C2Channel::registerMetadataCallback(std::function<void(Channel&,const CameraProtectCmdResp*const)>)`
- `ir:operation:ams::iface::irmel::C2Channel::registerMetadataCallback(std::function<void(Channel&,const ams::iface::mel::CalibrationConfiguration*const)>)`
- `ir:operation:ams::iface::irmel::C2Channel::registerMetadataCallback(std::function<void(Channel&,const ams::iface::mel::CalibrationStatus*const)>)`
- `ir:operation:ams::iface::irmel::C2Channel::send(CalibrationConfigurationCmd)`
- `ir:operation:ams::iface::irmel::C2Channel::send(CalibrationStatusCmd)`
- `ir:operation:ams::iface::irmel::C2Channel::send(CameraCommand)`
- `ir:operation:ams::iface::irmel::C2Channel::send(CameraProtectCmd)`
- `ir:operation:ams::iface::irmel::C2Channel::send(EraseCommand)`
- `ir:operation:ams::iface::irmel::C2Channel::send(SystemTrackDataResponse)`

### Channel — rust (operation)

Native: complete; up to +7 operation.

- `ir:operation:ams::iface::irmel::Channel::disable()`
- `ir:operation:ams::iface::irmel::Channel::getCapabilities() const`
- `ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `ir:operation:ams::iface::irmel::Channel::registerMetadataCallback(std::function<void(Channel&,const ChannelCommsTestRep*const)>)`
- `ir:operation:ams::iface::irmel::Channel::send(ChannelCommsTestReq)`
- `ir:operation:ams::iface::irmel::Channel::sendKeepAliveRep()`
- `ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### FrameHeader.h — rust (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::FrameHeader`

### ImageChannel — rust (inherited)

Native: complete; up to +3 inherited.

- `ImageChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `ImageChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `ImageChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### ImageChannel — rust (operation)

Native: complete; up to +5 operation.

- `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CameraCommandResp*const)>)`
- `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectMessage*const)>)`
- `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectPreProcMessage*const)>)`
- `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const LOS3D_KinematicsType*const)>const&)`
- `ir:operation:ams::iface::irmel::ImageChannel::send(CameraCommand)`

### LOS3D_KinematicsType.h — rust (representation)

Native: complete; up to +4 representation.

- `ir:type:ams::iface::irmel::AzElAnglePair`
- `ir:type:ams::iface::irmel::AzElUncertainty`
- `ir:type:ams::iface::irmel::LOS3D_KinematicsType`
- `ir:type:ams::iface::irmel::ReferenceFrame`

### LOS3D_OrientationCovariance.h — rust (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::LOS3D_OrientationCovariance`

### RelativeSlantRangeLOS3D.h — rust (representation)

Native: complete; up to +1 representation.

- `ir:type:ams::iface::irmel::RelativeSlantRangeLOS3D`

### StackedImageChannel — rust (operation)

Native: complete; up to +1 operation.

- `ir:operation:ams::iface::irmel::StackedImageChannel::registerMetadataCallback(std::function<void(Channel&,const LOS3D_KinematicsType*const)>const&)`

### TrackChannel — rust (inherited)

Native: complete; up to +8 inherited.

- `TrackChannel|ir:operation:ams::iface::irmel::Channel::disable()`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::enable()`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::getCapabilities() const`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::registerMetadataCallback(std::function<void(Channel&,const ChannelCommsTestRep*const)>)`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::send(ChannelCommsTestReq)`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::sendKeepAliveRep()`
- `TrackChannel|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)`

### TrackChannel — rust (operation)

Native: complete; up to +6 operation.

- `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectMessage*const)>)`
- `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectPreProcMessage*const)>)`
- `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const IRSTTrackReport*const)>)`
- `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const RequestSystemTrackData*const)>)`
- `ir:operation:ams::iface::irmel::TrackChannel::send(SystemTrackDataResponse)`
- `ir:operation:ams::iface::irmel::TrackChannel::send(TrackDataUpdate)`

## 3. Reuse native — Rust binding / RF

### C2MEL — rust (inherited)

Native: complete; up to +1 inherited.

- `C2MEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### C2MEL — rust (operation)

Native: complete; up to +1 operation.

- `rf:operation:ams::iface::rfmel::C2MEL::requestVirtualAperture(VirtualApertureDefinitionID,Priority,const std::vector<std::string>&,const std::string&,const std::vector<ams::iface::mel::UCI_ID>&)`

### DataPipe — rust (operation)

Native: complete; up to +4 operation.

- `rf:operation:ams::iface::rfmel::DataPipe::associateEndpoint(const EndpointID)`
- `rf:operation:ams::iface::rfmel::DataPipe::associateEndpoints(const std::set<EndpointID>&)`
- `rf:operation:ams::iface::rfmel::DataPipe::getAssociatedEndpoints() const`
- `rf:operation:ams::iface::rfmel::DataPipe::getLabel() const`

### ElementGroupDescriptor — rust (operation)

Native: complete; up to +7 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getDataPipes() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getElementGroupLabel() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxDataRate() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxDutyFactor() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxRfBandwidth() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxSampleRate() const`
- `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMode() const`

### JobDetail — rust (operation)

Native: complete; up to +13 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::actualStartTime() const`
- `rf:operation:ams::iface::rfmel::JobDetail::cancelJob()`
- `rf:operation:ams::iface::rfmel::JobDetail::cancelRemainingJobIntervals()`
- `rf:operation:ams::iface::rfmel::JobDetail::extendJobEvent(uint32_t,JobEventID,ams::util::math::Femtoseconds)`
- `rf:operation:ams::iface::rfmel::JobDetail::finalize()`
- `rf:operation:ams::iface::rfmel::JobDetail::flush()`
- `rf:operation:ams::iface::rfmel::JobDetail::getJobDetailsID() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getJobRequestId() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getLookAheadTime() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getVADefinitionID() const`
- `rf:operation:ams::iface::rfmel::JobDetail::getVAInstanceID() const`
- `rf:operation:ams::iface::rfmel::JobDetail::registerJobIntervalStatusCallback(const std::function<void(JobIntervalStatus)>&)`
- `rf:operation:ams::iface::rfmel::JobDetail::totalJobDuration() const`

### ProductRxEndpoint — rust (operation)

Native: complete; up to +2 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getEndpointID() const`

### RFCreateFunctions — rust (operation)

Native: complete; up to +1 operation.

- `rf:operation:ams::iface::rfmel::fnC2MEL::fnC2MEL(std::string_view)`

### RFMFAInfo — rust (operation)

Native: complete; up to +3 operation.

- `rf:operation:ams::iface::rfmel::RFMFAInfo::getPhysicalData(ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxPowerModeCharacteristics(TxPowerModeID,ams::iface::rfmel::FaceID) const`
- `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxPowerModeCharacteristics(ams::iface::rfmel::FaceID) const`

### VirtualAperture — rust (inherited)

Native: complete; up to +8 inherited.

- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `VirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### VirtualAperture — rust (operation)

Native: complete; up to +10 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::dynamicWeightsSupported() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getDataPipes()`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroups() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getLocalFunctionStatus(VirtualApertureInstanceID,LocalFunctionTypeID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getLocalFunctions() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getMaxTxAttenuation(size_t,TxPowerModeID,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getTxApertureGain(size_t,TxPowerModeID,WeightType,double,ams::iface::rfmel::AnglePair,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getTxPeakRadiatedPower(size_t,TxPowerModeID,double,double,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getTxRadiatedPower(size_t,TxPowerModeID,double,WeightType,double,ams::iface::rfmel::AnglePair,VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::isCachedWaveformSupported() const`

## 4. After native — Ada binding / COMMON

### BIT_Command.h — ada (representation)

Native: missing; up to +1 representation.

- `common:type:ams::iface::mel::BIT_Command`

## 4. After native — Ada binding / IR

### Buffer — ada (operation)

Native: partial; up to +3 operation.

- `ir:operation:ams::iface::irmel::Buffer::getBufferAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::getImageAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::release()`

### Channel — ada (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::Channel::enable()`

### Config.h — ada (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::Config`

### Control — ada (operation)

Native: partial; up to +2 operation.

- `ir:operation:ams::iface::irmel::Control::attachChannel(const Config&)`
- `ir:operation:ams::iface::irmel::Control::detachChannel(std::shared_ptr<Channel>)`

### HealthStatusChannel — ada (operation)

Native: missing; up to +1 operation.

- `ir:operation:ams::iface::irmel::HealthStatusChannel::registerMetadataCallback(std::function<void(Channel&,const LFStatus*const)>)`

### ImageListener — ada (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::ImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`

### LFStatus.h — ada (representation)

Native: missing; up to +3 representation.

- `ir:type:ams::iface::irmel::FaultEnum`
- `ir:type:ams::iface::irmel::LFStatus`
- `ir:type:ams::iface::irmel::LFStatusEnum`

### NUC_TempData.h — ada (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::NUC_TempData`

### StackFrameHeader.h — ada (representation)

Native: missing; up to +1 representation.

- `ir:type:ams::iface::irmel::StackFrameHeader`

### StackedImageListener — ada (operation)

Native: missing; up to +2 operation.

- `ir:operation:ams::iface::irmel::StackedImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`
- `ir:operation:ams::iface::irmel::StackedImageListener::onImageStack(Channel&,const StackFrameHeader&,std::shared_ptr<Buffer>)`

### TempPoint.h — ada (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::TempPoint`

### acquisition — ada (acquisition)

Native: missing; up to +6 acquisition.

- `ir:profile:Bayer`
- `ir:profile:GPU/RDMA buffers`
- `ir:profile:Higher-bit-depth monochrome`
- `ir:profile:Multiband`
- `ir:profile:Packed pixel formats`
- `ir:profile:RGB`

### acquisition — ada (acquisition)

Native: partial; up to +2 acquisition.

- `ir:profile:Generic application-managed buffers`
- `ir:profile:StackedImage`

## 4. After native — Ada binding / RF

### AdminMEL — ada (inherited)

Native: missing; up to +1 inherited.

- `AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### AdminMEL — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::AdminMEL::requestSubsystemConfiguration()`

### AdminMEL — ada (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::getUCIControl()`

### AntennaPerformanceProfile.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaPerformanceProfile`

### AntennaResourceInstanceStatus.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaResourceInstanceStatus`

### AntennaStatus.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaStatus`

### BIT_Base — ada (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Command.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::BIT_Command`

### BIT_Control — ada (inherited)

Native: missing; up to +4 inherited.

- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Control — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BIT_Control::commandBIT(const ams::iface::rfmel::BIT_Command&)`

### BIT_Monitor — ada (inherited)

Native: missing; up to +4 inherited.

- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BaseEndpoint — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### BaseVirtualAperture — ada (operation)

Native: partial; up to +8 operation.

- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### C2MEL — ada (inherited)

Native: missing; up to +1 inherited.

- `C2MEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### C2MEL — ada (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::C2MEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::C2MEL::createWaveformTxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::C2MEL::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::C2MEL::registerExternalTxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::C2MEL::requestCachedWaveform(Priority,const std::vector<std::complex<double>>&,Frequency)`

### COSITEMEL — ada (inherited)

Native: missing; up to +2 inherited.

- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### COSITEMEL — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::COSITEMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::COSITEMEL::requestInhibitVirtualAperture(VirtualApertureDefinitionID,Priority,const std::string&,const std::vector<ams::iface::mel::UCI_ID>&)`

### CachedWaveform — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::CachedWaveform::getNumSamples() const`
- `rf:operation:ams::iface::rfmel::CachedWaveform::getSampleRate() const`

### CalibrationBase — ada (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — ada (inherited)

Native: missing; up to +4 inherited.

- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::CalibrationControl::commandCalibration()`

### CalibrationMonitor — ada (inherited)

Native: missing; up to +4 inherited.

- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CommonModulations.h — ada (representation)

Native: partial; up to +3 representation.

- `rf:type:ams::iface::rfmel::CommonModulations`
- `rf:type:ams::iface::rfmel::Modulation`
- `rf:type:ams::iface::rfmel::WaveformBuffer`

### ComponentSettings.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettings`

### ComponentSettingsParameter.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettingsParameter`

### Configuration.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::Configuration`

### DEAMEL — ada (inherited)

Native: missing; up to +2 inherited.

- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### DEAMEL — ada (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::DEAMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::DEAMEL::registerExternalDAEndpoint(const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::DEAMEL::requestDirectAccessVirtualAperture(VirtualApertureDefinitionID,Priority,const std::vector<std::string>&,const std::string&)`

### DataMEL — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::DataMEL::registerExternalRxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`

### DataMEL — ada (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::createProductRxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::DataMEL::getRFMFAInfo() const`

### DataPipe — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&&) const`
- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&) const`

### DirectAccessEndpoint — ada (inherited)

Native: missing; up to +1 inherited.

- `DirectAccessEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### DirectAccessEndpoint — ada (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::getType() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::isDataReadyCallbackEnabled() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::send(unsigned char*,size_t)`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::setDataReadyCallback(std::function<void(EndpointID,unsigned char*,size_t)>&)`

### DirectAccessVirtualAperture — ada (inherited)

Native: missing; up to +8 inherited.

- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### DirectAccessVirtualAperture — ada (operation)

Native: missing; up to +6 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getControlEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getDataEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getExpiration() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getStreamID() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getTimeRemaining() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::setExpirationCallback(std::function<void(VirtualApertureDefinitionID&)>&)`

### EMCON_Base — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — ada (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Control::addRF_Profile(const RF_Profile&)`
- `rf:operation:ams::iface::rfmel::EMCON_Control::removeRF_Profile(const ams::iface::mel::UCI_ID&)`

### EMCON_Monitor — ada (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### ElementGroupCommand — ada (operation)

Native: missing; up to +9 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getDesiredDutyFactor() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getElementGroupLabel() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getEndpointIDs() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedCenterFrequencies() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefEndpointIDs()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedCenterFrequencies()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getTxPower() const`

### ElementGroupCommand — ada (operation)

Native: partial; up to +6 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addEndpointIDs(const std::set<EndpointID>&,DataPipeLabel)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedCenterFrequencies(FrequencyRange)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedPointingAngle(PointingType const&)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getMode() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setDesiredDutyFactor(DutyFactor)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setTxPower(TxPowerLevel)`

### ExternalEndpoint — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getEndpointID() const`

### InhibitVirtualAperture — ada (inherited)

Native: missing; up to +8 inherited.

- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### InhibitVirtualAperture — ada (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::activate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::deactivate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::request(ams::iface::rfmel::FrequencyRange,ams::iface::rfmel::Priority)`

### JobDataFormat.h — ada (representation)

Native: partial; up to +5 representation.

- `rf:type:ams::iface::rfmel::DataPacketExtraLarge`
- `rf:type:ams::iface::rfmel::DataPacketLarge`
- `rf:type:ams::iface::rfmel::DataPacketMedium`
- `rf:type:ams::iface::rfmel::DataPacketSmall`
- `rf:type:ams::iface::rfmel::JobDataPointer`

### JobDetail — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::getJobIntervalStatusCallback() const`

### JobDetail — ada (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::addJobIntervals(const std::vector<JobInterval>&)`
- `rf:operation:ams::iface::rfmel::JobDetail::getRxStreamIDs(size_t) const`

### JobEvent.h — ada (representation)

Native: partial; up to +3 representation.

- `rf:type:ams::iface::rfmel::JobEvent`
- `rf:type:ams::iface::rfmel::ReceiveEvent`
- `rf:type:ams::iface::rfmel::TransmitEvent`

### JobInterval.h — ada (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::JobInterval`

### JobRequest.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::NextJIBFunction`

### JobRequest.h — ada (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::JobRequest`

### MELComplex.h — ada (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::MELComplex`

### MonitorMEL — ada (inherited)

Native: missing; up to +2 inherited.

- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### MonitorMEL — ada (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::MonitorMEL::addRfActivityCallback(RfActivityCallback,std::optional<RfActivityFilter>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::getUCI() const`
- `rf:operation:ams::iface::rfmel::MonitorMEL::removeRfActivityCallback(std::optional<std::set<RfActivityCallbackId>>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::requestSubsystemConfiguration()`

### PNT_Base — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Control — ada (inherited)

Native: missing; up to +1 inherited.

- `PNT_Control|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Monitor — ada (inherited)

Native: missing; up to +1 inherited.

- `PNT_Monitor|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### ProductRxEndpoint — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getRDMAMemoryRegionParams() const`

### ProductRxEndpoint — ada (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::setDataReadyCallback(std::function<void(std::shared_ptr<ProductRxMetadata>,JobDataPointer,size_t)>&)`

### ProductRxMetadata.h — ada (representation)

Native: partial; up to +1 representation.

- `rf:type:ams::iface::rfmel::ProductRxMetadata`

### RDMAExternalEndpointParams.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAExternalEndpointParams`

### RDMAMemoryRegionParams.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAMemoryRegionParams`

### RFCreateFunctions — ada (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::fnCOSITEMEL::fnCOSITEMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnDEAMEL::fnDEAMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnMonitorMEL::fnMonitorMEL(std::string_view)`

### RFFactory — ada (operation)

Native: missing; up to +7 operation.

- `rf:operation:ams::iface::rfmel::RFFactory::createAdminMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createC2MEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createCOSITEMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDEAMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDataMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createMonitorMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::loadRegistry(std::string_view)`

### RFMEL — ada (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### RFMELStatusEnums.h — ada (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::ComponentSetting`
- `rf:type:ams::iface::rfmel::SubsystemSetting`

### RFMELTypes.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::InhibitRequestID`

### RF_Operation.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Operation`

### RF_Profile.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Profile`

### RF_ProfileBand.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileBand`

### RF_ProfileZone.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileZone`

### RF_Report.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Report`

### RfActivity.h — ada (representation)

Native: missing; up to +3 representation.

- `rf:type:ams::iface::rfmel::RfActivity`
- `rf:type:ams::iface::rfmel::RfActivityCallback`
- `rf:type:ams::iface::rfmel::RfActivityCallbackId`

### RfActivityFilter.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RfActivityFilter`

### SettingsControl — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SettingsControl::commandComponentSettings(const ComponentSettings&)`
- `rf:operation:ams::iface::rfmel::SettingsControl::commandSettings(const SubsystemSettings&)`

### StatusBase — ada (operation)

Native: missing; up to +12 operation.

- `rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — ada (inherited)

Native: missing; up to +12 inherited.

- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::StatusControl::commandErase()`

### StatusMonitor — ada (inherited)

Native: missing; up to +12 inherited.

- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### SubsystemConfiguration — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getSubsystemID() const`

### SubsystemConfiguration.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemConfiguration`

### SubsystemSettings.h — ada (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemSettings`

### UCI_Control — ada (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getBITControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getCalibrationControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getEMCONControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getPNTControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getSettingsControl()`

### UCI_Control — ada (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getStatusControl()`

### UCI_Monitor — ada (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::UCI_Monitor::getBITMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getCalibrationMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getEMCONMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getStatusMonitor() const`

### VirtualAperture — ada (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(std::shared_ptr<ElementGroupDescriptor>)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::createWeights(const std::string&,WeightType)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getStaticWeights(const std::string&) const`

### VirtualAperture — ada (operation)

Native: partial; up to +5 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(ElementGroupLabel)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroupLabels() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getVAInstanceIDs() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::isSingleGroup() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::requestJob(JobRequest&)`

### VirtualApertureDatabase — ada (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::get(ams::iface::rfmel::VirtualApertureDefinitionID)`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getAvailableVADefinitionIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::loadVirtualApertureDefinitions(std::filesystem::path&)`

### VirtualApertureDefinition — ada (operation)

Native: missing; up to +23 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuMountingPoint(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuToFaceDcm(size_t,size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getInstanceDescriptor(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getJobIntervalSetupTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getLocalFunctions() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxBeamBandwidthProduct() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousChannelBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousRFBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams(double) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobInterval() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobIntervalVectors() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinJobIntervalVectorTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getNumInstances() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getSupportedPacketTypes() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getVAInstanceIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isSimultaneousTxRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isTxSupported() const`

### WaveformTxEndpoint — ada (inherited)

Native: missing; up to +1 inherited.

- `WaveformTxEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### WaveformTxEndpoint — ada (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getRDMAMemoryRegionParams() const`

### Weights.h — ada (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::TwoDimWeights`
- `rf:type:ams::iface::rfmel::Weights`

### vadb — ada (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::vadb::Load::Load(const std::filesystem::path&)`

## 4. After native — Python binding / COMMON

### BIT_Command.h — python (representation)

Native: missing; up to +1 representation.

- `common:type:ams::iface::mel::BIT_Command`

## 4. After native — Python binding / IR

### Buffer — python (operation)

Native: partial; up to +3 operation.

- `ir:operation:ams::iface::irmel::Buffer::getBufferAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::getImageAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::release()`

### Channel — python (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::Channel::enable()`

### Config.h — python (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::Config`

### Control — python (operation)

Native: partial; up to +2 operation.

- `ir:operation:ams::iface::irmel::Control::attachChannel(const Config&)`
- `ir:operation:ams::iface::irmel::Control::detachChannel(std::shared_ptr<Channel>)`

### HealthStatusChannel — python (operation)

Native: missing; up to +1 operation.

- `ir:operation:ams::iface::irmel::HealthStatusChannel::registerMetadataCallback(std::function<void(Channel&,const LFStatus*const)>)`

### ImageListener — python (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::ImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`

### LFStatus.h — python (representation)

Native: missing; up to +3 representation.

- `ir:type:ams::iface::irmel::FaultEnum`
- `ir:type:ams::iface::irmel::LFStatus`
- `ir:type:ams::iface::irmel::LFStatusEnum`

### StackFrameHeader.h — python (representation)

Native: missing; up to +1 representation.

- `ir:type:ams::iface::irmel::StackFrameHeader`

### StackedImageListener — python (operation)

Native: missing; up to +2 operation.

- `ir:operation:ams::iface::irmel::StackedImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`
- `ir:operation:ams::iface::irmel::StackedImageListener::onImageStack(Channel&,const StackFrameHeader&,std::shared_ptr<Buffer>)`

### TempPoint.h — python (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::TempPoint`

### acquisition — python (acquisition)

Native: missing; up to +6 acquisition.

- `ir:profile:Bayer`
- `ir:profile:GPU/RDMA buffers`
- `ir:profile:Higher-bit-depth monochrome`
- `ir:profile:Multiband`
- `ir:profile:Packed pixel formats`
- `ir:profile:RGB`

### acquisition — python (acquisition)

Native: partial; up to +2 acquisition.

- `ir:profile:Generic application-managed buffers`
- `ir:profile:StackedImage`

## 4. After native — Python binding / RF

### AdminMEL — python (inherited)

Native: missing; up to +1 inherited.

- `AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### AdminMEL — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::AdminMEL::requestSubsystemConfiguration()`

### AdminMEL — python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::getUCIControl()`

### AntennaPerformanceProfile.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaPerformanceProfile`

### AntennaResourceInstanceStatus.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaResourceInstanceStatus`

### AntennaStatus.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaStatus`

### BIT_Base — python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Command.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::BIT_Command`

### BIT_Control — python (inherited)

Native: missing; up to +4 inherited.

- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Control — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BIT_Control::commandBIT(const ams::iface::rfmel::BIT_Command&)`

### BIT_Monitor — python (inherited)

Native: missing; up to +4 inherited.

- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BaseEndpoint — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### BaseVirtualAperture — python (operation)

Native: partial; up to +8 operation.

- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### C2MEL — python (inherited)

Native: missing; up to +1 inherited.

- `C2MEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### C2MEL — python (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::C2MEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::C2MEL::createWaveformTxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::C2MEL::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::C2MEL::registerExternalTxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::C2MEL::requestCachedWaveform(Priority,const std::vector<std::complex<double>>&,Frequency)`

### COSITEMEL — python (inherited)

Native: missing; up to +2 inherited.

- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### COSITEMEL — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::COSITEMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::COSITEMEL::requestInhibitVirtualAperture(VirtualApertureDefinitionID,Priority,const std::string&,const std::vector<ams::iface::mel::UCI_ID>&)`

### CachedWaveform — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::CachedWaveform::getNumSamples() const`
- `rf:operation:ams::iface::rfmel::CachedWaveform::getSampleRate() const`

### CalibrationBase — python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — python (inherited)

Native: missing; up to +4 inherited.

- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::CalibrationControl::commandCalibration()`

### CalibrationMonitor — python (inherited)

Native: missing; up to +4 inherited.

- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### ComponentSettings.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettings`

### ComponentSettingsParameter.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettingsParameter`

### Configuration.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::Configuration`

### DEAMEL — python (inherited)

Native: missing; up to +2 inherited.

- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### DEAMEL — python (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::DEAMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::DEAMEL::registerExternalDAEndpoint(const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::DEAMEL::requestDirectAccessVirtualAperture(VirtualApertureDefinitionID,Priority,const std::vector<std::string>&,const std::string&)`

### DataMEL — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::DataMEL::registerExternalRxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`

### DataMEL — python (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::createProductRxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::DataMEL::getRFMFAInfo() const`

### DataPipe — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&&) const`
- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&) const`

### DirectAccessEndpoint — python (inherited)

Native: missing; up to +1 inherited.

- `DirectAccessEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### DirectAccessEndpoint — python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::getType() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::isDataReadyCallbackEnabled() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::send(unsigned char*,size_t)`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::setDataReadyCallback(std::function<void(EndpointID,unsigned char*,size_t)>&)`

### DirectAccessVirtualAperture — python (inherited)

Native: missing; up to +8 inherited.

- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### DirectAccessVirtualAperture — python (operation)

Native: missing; up to +6 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getControlEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getDataEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getExpiration() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getStreamID() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getTimeRemaining() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::setExpirationCallback(std::function<void(VirtualApertureDefinitionID&)>&)`

### EMCON_Base — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — python (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Control::addRF_Profile(const RF_Profile&)`
- `rf:operation:ams::iface::rfmel::EMCON_Control::removeRF_Profile(const ams::iface::mel::UCI_ID&)`

### EMCON_Monitor — python (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### ElementGroupCommand — python (operation)

Native: missing; up to +9 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getDesiredDutyFactor() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getElementGroupLabel() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getEndpointIDs() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedCenterFrequencies() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefEndpointIDs()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedCenterFrequencies()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getTxPower() const`

### ElementGroupCommand — python (operation)

Native: partial; up to +6 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addEndpointIDs(const std::set<EndpointID>&,DataPipeLabel)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedCenterFrequencies(FrequencyRange)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedPointingAngle(PointingType const&)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getMode() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setDesiredDutyFactor(DutyFactor)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setTxPower(TxPowerLevel)`

### ExternalEndpoint — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getEndpointID() const`

### InhibitVirtualAperture — python (inherited)

Native: missing; up to +8 inherited.

- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### InhibitVirtualAperture — python (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::activate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::deactivate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::request(ams::iface::rfmel::FrequencyRange,ams::iface::rfmel::Priority)`

### JobDetail — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::getJobIntervalStatusCallback() const`

### JobDetail — python (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::addJobIntervals(const std::vector<JobInterval>&)`
- `rf:operation:ams::iface::rfmel::JobDetail::getRxStreamIDs(size_t) const`

### JobRequest.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::NextJIBFunction`

### MonitorMEL — python (inherited)

Native: missing; up to +2 inherited.

- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### MonitorMEL — python (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::MonitorMEL::addRfActivityCallback(RfActivityCallback,std::optional<RfActivityFilter>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::getUCI() const`
- `rf:operation:ams::iface::rfmel::MonitorMEL::removeRfActivityCallback(std::optional<std::set<RfActivityCallbackId>>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::requestSubsystemConfiguration()`

### PNT_Base — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Control — python (inherited)

Native: missing; up to +1 inherited.

- `PNT_Control|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Monitor — python (inherited)

Native: missing; up to +1 inherited.

- `PNT_Monitor|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### ProductRxEndpoint — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getRDMAMemoryRegionParams() const`

### ProductRxEndpoint — python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::setDataReadyCallback(std::function<void(std::shared_ptr<ProductRxMetadata>,JobDataPointer,size_t)>&)`

### RDMAExternalEndpointParams.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAExternalEndpointParams`

### RDMAMemoryRegionParams.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAMemoryRegionParams`

### RFCreateFunctions — python (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::fnCOSITEMEL::fnCOSITEMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnDEAMEL::fnDEAMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnMonitorMEL::fnMonitorMEL(std::string_view)`

### RFFactory — python (operation)

Native: missing; up to +7 operation.

- `rf:operation:ams::iface::rfmel::RFFactory::createAdminMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createC2MEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createCOSITEMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDEAMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDataMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createMonitorMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::loadRegistry(std::string_view)`

### RFMEL — python (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### RFMELStatusEnums.h — python (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::ComponentSetting`
- `rf:type:ams::iface::rfmel::SubsystemSetting`

### RFMELTypes.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::InhibitRequestID`

### RF_Operation.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Operation`

### RF_Profile.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Profile`

### RF_ProfileBand.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileBand`

### RF_ProfileZone.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileZone`

### RF_Report.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Report`

### RfActivity.h — python (representation)

Native: missing; up to +3 representation.

- `rf:type:ams::iface::rfmel::RfActivity`
- `rf:type:ams::iface::rfmel::RfActivityCallback`
- `rf:type:ams::iface::rfmel::RfActivityCallbackId`

### RfActivityFilter.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RfActivityFilter`

### SettingsControl — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SettingsControl::commandComponentSettings(const ComponentSettings&)`
- `rf:operation:ams::iface::rfmel::SettingsControl::commandSettings(const SubsystemSettings&)`

### StatusBase — python (operation)

Native: missing; up to +12 operation.

- `rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — python (inherited)

Native: missing; up to +12 inherited.

- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::StatusControl::commandErase()`

### StatusMonitor — python (inherited)

Native: missing; up to +12 inherited.

- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### SubsystemConfiguration — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getSubsystemID() const`

### SubsystemConfiguration.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemConfiguration`

### SubsystemSettings.h — python (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemSettings`

### UCI_Control — python (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getBITControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getCalibrationControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getEMCONControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getPNTControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getSettingsControl()`

### UCI_Control — python (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getStatusControl()`

### UCI_Monitor — python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::UCI_Monitor::getBITMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getCalibrationMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getEMCONMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getStatusMonitor() const`

### VirtualAperture — python (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(std::shared_ptr<ElementGroupDescriptor>)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::createWeights(const std::string&,WeightType)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getStaticWeights(const std::string&) const`

### VirtualAperture — python (operation)

Native: partial; up to +5 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(ElementGroupLabel)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroupLabels() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getVAInstanceIDs() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::isSingleGroup() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::requestJob(JobRequest&)`

### VirtualApertureDatabase — python (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::get(ams::iface::rfmel::VirtualApertureDefinitionID)`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getAvailableVADefinitionIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::loadVirtualApertureDefinitions(std::filesystem::path&)`

### VirtualApertureDefinition — python (operation)

Native: missing; up to +23 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuMountingPoint(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuToFaceDcm(size_t,size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getInstanceDescriptor(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getJobIntervalSetupTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getLocalFunctions() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxBeamBandwidthProduct() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousChannelBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousRFBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams(double) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobInterval() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobIntervalVectors() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinJobIntervalVectorTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getNumInstances() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getSupportedPacketTypes() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getVAInstanceIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isSimultaneousTxRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isTxSupported() const`

### WaveformTxEndpoint — python (inherited)

Native: missing; up to +1 inherited.

- `WaveformTxEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### WaveformTxEndpoint — python (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getRDMAMemoryRegionParams() const`

### Weights.h — python (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::TwoDimWeights`
- `rf:type:ams::iface::rfmel::Weights`

### vadb — python (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::vadb::Load::Load(const std::filesystem::path&)`

## 4. After native — Rust binding / COMMON

### BIT_Command.h — rust (representation)

Native: missing; up to +1 representation.

- `common:type:ams::iface::mel::BIT_Command`

## 4. After native — Rust binding / IR

### Buffer — rust (operation)

Native: partial; up to +3 operation.

- `ir:operation:ams::iface::irmel::Buffer::getBufferAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::getImageAddress() const`
- `ir:operation:ams::iface::irmel::Buffer::release()`

### Channel — rust (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::Channel::enable()`

### Config.h — rust (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::Config`

### Control — rust (operation)

Native: partial; up to +2 operation.

- `ir:operation:ams::iface::irmel::Control::attachChannel(const Config&)`
- `ir:operation:ams::iface::irmel::Control::detachChannel(std::shared_ptr<Channel>)`

### HealthStatusChannel — rust (operation)

Native: missing; up to +1 operation.

- `ir:operation:ams::iface::irmel::HealthStatusChannel::registerMetadataCallback(std::function<void(Channel&,const LFStatus*const)>)`

### ImageListener — rust (operation)

Native: partial; up to +1 operation.

- `ir:operation:ams::iface::irmel::ImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`

### LFStatus.h — rust (representation)

Native: missing; up to +3 representation.

- `ir:type:ams::iface::irmel::FaultEnum`
- `ir:type:ams::iface::irmel::LFStatus`
- `ir:type:ams::iface::irmel::LFStatusEnum`

### StackFrameHeader.h — rust (representation)

Native: missing; up to +1 representation.

- `ir:type:ams::iface::irmel::StackFrameHeader`

### StackedImageListener — rust (operation)

Native: missing; up to +2 operation.

- `ir:operation:ams::iface::irmel::StackedImageListener::onImage(const Channel&,const FrameHeader&,std::shared_ptr<Buffer>)`
- `ir:operation:ams::iface::irmel::StackedImageListener::onImageStack(Channel&,const StackFrameHeader&,std::shared_ptr<Buffer>)`

### TempPoint.h — rust (representation)

Native: partial; up to +1 representation.

- `ir:type:ams::iface::irmel::TempPoint`

### acquisition — rust (acquisition)

Native: missing; up to +6 acquisition.

- `ir:profile:Bayer`
- `ir:profile:GPU/RDMA buffers`
- `ir:profile:Higher-bit-depth monochrome`
- `ir:profile:Multiband`
- `ir:profile:Packed pixel formats`
- `ir:profile:RGB`

### acquisition — rust (acquisition)

Native: partial; up to +2 acquisition.

- `ir:profile:Generic application-managed buffers`
- `ir:profile:StackedImage`

## 4. After native — Rust binding / RF

### AdminMEL — rust (inherited)

Native: missing; up to +1 inherited.

- `AdminMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### AdminMEL — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::AdminMEL::requestSubsystemConfiguration()`

### AdminMEL — rust (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::AdminMEL::getUCIControl()`

### AntennaPerformanceProfile.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaPerformanceProfile`

### AntennaResourceInstanceStatus.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaResourceInstanceStatus`

### AntennaStatus.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::AntennaStatus`

### BIT_Base — rust (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Command.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::BIT_Command`

### BIT_Control — rust (inherited)

Native: missing; up to +4 inherited.

- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Control|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BIT_Control — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BIT_Control::commandBIT(const ams::iface::rfmel::BIT_Command&)`

### BIT_Monitor — rust (inherited)

Native: missing; up to +4 inherited.

- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getBIT_Status() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::getConfiguration() const`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Configuration&)>)`
- `BIT_Monitor|rf:operation:ams::iface::rfmel::BIT_Base::setCallback(std::function<void(const ams::iface::mel::BIT_Status&)>)`

### BaseEndpoint — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### BaseVirtualAperture — rust (operation)

Native: partial; up to +8 operation.

- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### C2MEL — rust (inherited)

Native: missing; up to +1 inherited.

- `C2MEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`

### C2MEL — rust (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::C2MEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::C2MEL::createWaveformTxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::C2MEL::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::C2MEL::registerExternalTxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::C2MEL::requestCachedWaveform(Priority,const std::vector<std::complex<double>>&,Frequency)`

### COSITEMEL — rust (inherited)

Native: missing; up to +2 inherited.

- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `COSITEMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### COSITEMEL — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::COSITEMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::COSITEMEL::requestInhibitVirtualAperture(VirtualApertureDefinitionID,Priority,const std::string&,const std::vector<ams::iface::mel::UCI_ID>&)`

### CachedWaveform — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::CachedWaveform::getNumSamples() const`
- `rf:operation:ams::iface::rfmel::CachedWaveform::getSampleRate() const`

### CalibrationBase — rust (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — rust (inherited)

Native: missing; up to +4 inherited.

- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationControl|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### CalibrationControl — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::CalibrationControl::commandCalibration()`

### CalibrationMonitor — rust (inherited)

Native: missing; up to +4 inherited.

- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationConfiguration() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::getCalibrationStatus() const`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationConfiguration&)>)`
- `CalibrationMonitor|rf:operation:ams::iface::rfmel::CalibrationBase::setCallback(std::function<void(const CalibrationStatus&)>)`

### ComponentSettings.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettings`

### ComponentSettingsParameter.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::ComponentSettingsParameter`

### Configuration.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::Configuration`

### DEAMEL — rust (inherited)

Native: missing; up to +2 inherited.

- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `DEAMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### DEAMEL — rust (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::DEAMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::DEAMEL::registerExternalDAEndpoint(const RDMAExternalEndpointParams&)`
- `rf:operation:ams::iface::rfmel::DEAMEL::requestDirectAccessVirtualAperture(VirtualApertureDefinitionID,Priority,const std::vector<std::string>&,const std::string&)`

### DataMEL — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::DataMEL::registerExternalRxEndpoint(JobDataFormat,const RDMAExternalEndpointParams&)`

### DataMEL — rust (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataMEL::createProductRxEndpoint(JobDataFormat,size_t,char*)`
- `rf:operation:ams::iface::rfmel::DataMEL::getRFMFAInfo() const`

### DataPipe — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&&) const`
- `rf:operation:ams::iface::rfmel::DataPipe::operator==(const DataPipe&) const`

### DirectAccessEndpoint — rust (inherited)

Native: missing; up to +1 inherited.

- `DirectAccessEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### DirectAccessEndpoint — rust (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::getType() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::isDataReadyCallbackEnabled() const`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::send(unsigned char*,size_t)`
- `rf:operation:ams::iface::rfmel::DirectAccessEndpoint::setDataReadyCallback(std::function<void(EndpointID,unsigned char*,size_t)>&)`

### DirectAccessVirtualAperture — rust (inherited)

Native: missing; up to +8 inherited.

- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `DirectAccessVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### DirectAccessVirtualAperture — rust (operation)

Native: missing; up to +6 operation.

- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getControlEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getDataEndpoints() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getExpiration() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getStreamID() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::getTimeRemaining() const`
- `rf:operation:ams::iface::rfmel::DirectAccessVirtualAperture::setExpirationCallback(std::function<void(VirtualApertureDefinitionID&)>&)`

### EMCON_Base — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — rust (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Control|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### EMCON_Control — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::EMCON_Control::addRF_Profile(const RF_Profile&)`
- `rf:operation:ams::iface::rfmel::EMCON_Control::removeRF_Profile(const ams::iface::mel::UCI_ID&)`

### EMCON_Monitor — rust (inherited)

Native: missing; up to +2 inherited.

- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::getRF_Report() const`
- `EMCON_Monitor|rf:operation:ams::iface::rfmel::EMCON_Base::setCallback(std::function<void(const ams::iface::rfmel::RF_Report&)>)`

### ElementGroupCommand — rust (operation)

Native: missing; up to +9 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getDesiredDutyFactor() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getElementGroupLabel() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getEndpointIDs() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedCenterFrequencies() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefEndpointIDs()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedCenterFrequencies()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getRefExpectedPointingAngles()`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getTxPower() const`

### ElementGroupCommand — rust (operation)

Native: partial; up to +6 operation.

- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addEndpointIDs(const std::set<EndpointID>&,DataPipeLabel)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedCenterFrequencies(FrequencyRange)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedPointingAngle(PointingType const&)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::getMode() const`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setDesiredDutyFactor(DutyFactor)`
- `rf:operation:ams::iface::rfmel::ElementGroupCommand::setTxPower(TxPowerLevel)`

### ExternalEndpoint — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::ExternalEndpoint::getEndpointID() const`

### InhibitVirtualAperture — rust (inherited)

Native: missing; up to +8 inherited.

- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const`
- `InhibitVirtualAperture|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)`

### InhibitVirtualAperture — rust (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::activate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::deactivate(InhibitRequestID)`
- `rf:operation:ams::iface::rfmel::InhibitVirtualAperture::request(ams::iface::rfmel::FrequencyRange,ams::iface::rfmel::Priority)`

### JobDetail — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::getJobIntervalStatusCallback() const`

### JobDetail — rust (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::JobDetail::addJobIntervals(const std::vector<JobInterval>&)`
- `rf:operation:ams::iface::rfmel::JobDetail::getRxStreamIDs(size_t) const`

### JobRequest.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::NextJIBFunction`

### MonitorMEL — rust (inherited)

Native: missing; up to +2 inherited.

- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `MonitorMEL|rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### MonitorMEL — rust (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::MonitorMEL::addRfActivityCallback(RfActivityCallback,std::optional<RfActivityFilter>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::create(const std::string&)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::getUCI() const`
- `rf:operation:ams::iface::rfmel::MonitorMEL::removeRfActivityCallback(std::optional<std::set<RfActivityCallbackId>>)`
- `rf:operation:ams::iface::rfmel::MonitorMEL::requestSubsystemConfiguration()`

### PNT_Base — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Control — rust (inherited)

Native: missing; up to +1 inherited.

- `PNT_Control|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### PNT_Monitor — rust (inherited)

Native: missing; up to +1 inherited.

- `PNT_Monitor|rf:operation:ams::iface::rfmel::PNT_Base::reportDetailedPosition(const ams::iface::mel::NavigationReport&)`

### ProductRxEndpoint — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getRDMAMemoryRegionParams() const`

### ProductRxEndpoint — rust (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::ProductRxEndpoint::setDataReadyCallback(std::function<void(std::shared_ptr<ProductRxMetadata>,JobDataPointer,size_t)>&)`

### RDMAExternalEndpointParams.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAExternalEndpointParams`

### RDMAMemoryRegionParams.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RDMAMemoryRegionParams`

### RFCreateFunctions — rust (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::fnCOSITEMEL::fnCOSITEMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnDEAMEL::fnDEAMEL(std::string_view)`
- `rf:operation:ams::iface::rfmel::fnMonitorMEL::fnMonitorMEL(std::string_view)`

### RFFactory — rust (operation)

Native: missing; up to +7 operation.

- `rf:operation:ams::iface::rfmel::RFFactory::createAdminMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createC2MEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createCOSITEMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDEAMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createDataMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::createMonitorMEL(int)`
- `rf:operation:ams::iface::rfmel::RFFactory::loadRegistry(std::string_view)`

### RFMEL — rust (operation)

Native: partial; up to +2 operation.

- `rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const`
- `rf:operation:ams::iface::rfmel::RFMEL::shutdown()`

### RFMELStatusEnums.h — rust (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::ComponentSetting`
- `rf:type:ams::iface::rfmel::SubsystemSetting`

### RFMELTypes.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::InhibitRequestID`

### RF_Operation.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Operation`

### RF_Profile.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Profile`

### RF_ProfileBand.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileBand`

### RF_ProfileZone.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_ProfileZone`

### RF_Report.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RF_Report`

### RfActivity.h — rust (representation)

Native: missing; up to +3 representation.

- `rf:type:ams::iface::rfmel::RfActivity`
- `rf:type:ams::iface::rfmel::RfActivityCallback`
- `rf:type:ams::iface::rfmel::RfActivityCallbackId`

### RfActivityFilter.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::RfActivityFilter`

### SettingsControl — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SettingsControl::commandComponentSettings(const ComponentSettings&)`
- `rf:operation:ams::iface::rfmel::SettingsControl::commandSettings(const SubsystemSettings&)`

### StatusBase — rust (operation)

Native: missing; up to +12 operation.

- `rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — rust (inherited)

Native: missing; up to +12 inherited.

- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusControl|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### StatusControl — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::StatusControl::commandErase()`

### StatusMonitor — rust (inherited)

Native: missing; up to +12 inherited.

- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getAntennaStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getDiscreteStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSecurityAuditRecord() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatus() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getStatusDetailed() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::getSubsystemConfiguration() const`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const AntennaStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const SubsystemConfiguration&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::DiscreteStatus&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_SecurityAuditRecord&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_Status&)>)`
- `StatusMonitor|rf:operation:ams::iface::rfmel::StatusBase::setCallback(std::function<void(const ams::iface::mel::MFA_StatusDetailed&)>)`

### SubsystemConfiguration — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getConfiguration() const`
- `rf:operation:ams::iface::rfmel::SubsystemConfiguration::getSubsystemID() const`

### SubsystemConfiguration.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemConfiguration`

### SubsystemSettings.h — rust (representation)

Native: missing; up to +1 representation.

- `rf:type:ams::iface::rfmel::SubsystemSettings`

### UCI_Control — rust (operation)

Native: missing; up to +5 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getBITControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getCalibrationControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getEMCONControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getPNTControl()`
- `rf:operation:ams::iface::rfmel::UCI_Control::getSettingsControl()`

### UCI_Control — rust (operation)

Native: partial; up to +1 operation.

- `rf:operation:ams::iface::rfmel::UCI_Control::getStatusControl()`

### UCI_Monitor — rust (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::UCI_Monitor::getBITMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getCalibrationMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getEMCONMonitor() const`
- `rf:operation:ams::iface::rfmel::UCI_Monitor::getStatusMonitor() const`

### VirtualAperture — rust (operation)

Native: missing; up to +3 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(std::shared_ptr<ElementGroupDescriptor>)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::createWeights(const std::string&,WeightType)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getStaticWeights(const std::string&) const`

### VirtualAperture — rust (operation)

Native: partial; up to +5 operation.

- `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(ElementGroupLabel)`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroupLabels() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::getVAInstanceIDs() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::isSingleGroup() const`
- `rf:operation:ams::iface::rfmel::VirtualAperture::requestJob(JobRequest&)`

### VirtualApertureDatabase — rust (operation)

Native: missing; up to +4 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::get(ams::iface::rfmel::VirtualApertureDefinitionID)`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getAvailableVADefinitionIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::getRFMFAInfo() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDatabase::loadVirtualApertureDefinitions(std::filesystem::path&)`

### VirtualApertureDefinition — rust (operation)

Native: missing; up to +23 operation.

- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuMountingPoint(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getImuToFaceDcm(size_t,size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getInstanceDescriptor(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getJobIntervalSetupTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getLocalFunctions() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxBeamBandwidthProduct() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousChannelBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxInstantaneousRFBandwidth(size_t) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumBeams(double) const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobInterval() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxNumJobIntervalVectors() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMaxSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinJobIntervalVectorTime() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinRxEventDuration() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getMinSampleFrequency() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getNumInstances() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getSupportedPacketTypes() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::getVAInstanceIDs()`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isSimultaneousTxRxSupported() const`
- `rf:operation:ams::iface::rfmel::vadb::VirtualApertureDefinition::isTxSupported() const`

### WaveformTxEndpoint — rust (inherited)

Native: missing; up to +1 inherited.

- `WaveformTxEndpoint|rf:operation:ams::iface::rfmel::BaseEndpoint::getEndpointID() const`

### WaveformTxEndpoint — rust (operation)

Native: missing; up to +2 operation.

- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getAssignedDataFormat() const`
- `rf:operation:ams::iface::rfmel::WaveformTxEndpoint::getRDMAMemoryRegionParams() const`

### Weights.h — rust (representation)

Native: missing; up to +2 representation.

- `rf:type:ams::iface::rfmel::TwoDimWeights`
- `rf:type:ams::iface::rfmel::Weights`

### vadb — rust (operation)

Native: missing; up to +1 operation.

- `rf:operation:ams::iface::rfmel::vadb::Load::Load(const std::filesystem::path&)`
