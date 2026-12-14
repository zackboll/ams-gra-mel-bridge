# Cross-language differences

Only differing classifications. [All rows](ledger.json) · [Engineering backlog](backlog.md)

| Stable identity | Native | Ada | Rust | Python |
|---|---|---|---|---|
| `AdminMEL\|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const` | complete | complete | raw_binding_only | raw_binding_only |
| `C2Channel\|ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | complete | raw_binding_only |
| `C2Channel\|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `C2Channel\|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `C2MEL\|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const` | complete | complete | raw_binding_only | raw_binding_only |
| `C2MEL\|rf:operation:ams::iface::rfmel::RFMEL::shutdown()` | complete | complete | raw_binding_only | raw_binding_only |
| `DataMEL\|rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const` | complete | complete | complete | raw_binding_only |
| `DataMEL\|rf:operation:ams::iface::rfmel::RFMEL::shutdown()` | complete | complete | complete | raw_binding_only |
| `HealthStatusChannel\|ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | complete | raw_binding_only |
| `HealthStatusChannel\|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `HealthStatusChannel\|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `ImageChannel\|ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | partial | raw_binding_only |
| `ImageChannel\|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | partial | raw_binding_only |
| `ImageChannel\|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | partial | raw_binding_only |
| `InstrumentationChannel\|ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | complete | raw_binding_only |
| `InstrumentationChannel\|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `InstrumentationChannel\|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `SchedulingChannel\|ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | complete | raw_binding_only |
| `SchedulingChannel\|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `SchedulingChannel\|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `StackedImageChannel\|ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | complete | raw_binding_only |
| `StackedImageChannel\|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `StackedImageChannel\|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | complete | raw_binding_only |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | raw_binding_only | raw_binding_only |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::enable()` | complete | complete | raw_binding_only | complete |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::getCapabilities() const` | complete | complete | raw_binding_only | complete |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | raw_binding_only | raw_binding_only |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::registerMetadataCallback(std::function<void(Channel&,const ChannelCommsTestRep*const)>)` | complete | complete | raw_binding_only | complete |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::send(ChannelCommsTestReq)` | complete | complete | raw_binding_only | complete |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::sendKeepAliveRep()` | complete | complete | raw_binding_only | complete |
| `TrackChannel\|ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const` | complete | complete | raw_binding_only | raw_binding_only |
| `VirtualAperture\|rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)` | complete | complete | raw_binding_only | raw_binding_only |
| `common:type:ams::iface::mel::ActiveBIT` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::AttitudeRate` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::BIT_Configuration` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::BIT_ControlInterface` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::BIT_Result` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::BIT_Status` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::BIT_Type` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::BaseSecurityEventType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::CalibrationConfiguration` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::CalibrationStatus` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::CompletedBIT` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::CompletedBIT_Item` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::ComponentLocation` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::ComponentState` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::Directional` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::DiscreteStatus` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::Error` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::ErrorCode` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::ErrorOr` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::Fault` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::FaultAmbiguityGroup` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::FaultSeverity` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::FaultState` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::InstallationDetails` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_Component` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_SecurityAuditRecord` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_SecurityAuditRecord::OutcomeEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_SecurityAuditRecord::SecurityEventType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_SecurityAuditRecord::SeverityEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_State` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_Status` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::MFA_StatusDetailed` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::NavigationReport` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::NorthEastDown` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::PositionSolutionState` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::PositionVelocityCovariance` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::RequestFor` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityArtifact` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityAuthenticationType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityAuthenticationType::SecurityAuthenticationEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityFileManagementType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityFileManagementType::SecurityFileManagementEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityIntegrityType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityIntegrityType::SecurityIntegrityEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityKeyManagementType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecurityKeyManagementType::SecurityKeyManagementEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecuritySanitizationType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecuritySanitizationType::SecuritySanitizationEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecuritySystemType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SecuritySystemType::SecuritySystemEnum` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::StateTransitionStatus` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SubsystemCalibration` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SubsystemCalibrationControlInterfaces` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SubsystemCalibrationResult` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SubsystemCompletedCalibration` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::SubsystemCompletedCalibrationItemType` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::TemperatureState` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::TemperatureStatus` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::UCI_ID` | complete | complete | unverified | unverified |
| `common:type:ams::iface::mel::VersionInfo` | complete | complete | unverified | unverified |
| `ir:operation:ams::iface::irmel::Buffer::addFlag(BufferFlag)` | complete | complete | complete | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::getBufferAddress() const` | partial | partial | partial | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::getContext() const` | complete | complete | complete | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::getFlags(std::vector<BufferFlag>&) const` | complete | complete | complete | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::getImageAddress() const` | partial | partial | partial | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::getSize() const` | complete | complete | complete | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::init(void*,const size_t,const int64_t)` | complete | complete | complete | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::release()` | partial | partial | partial | raw_binding_only |
| `ir:operation:ams::iface::irmel::Buffer::setFlags(const std::vector<BufferFlag>&)` | complete | complete | complete | raw_binding_only |
| `ir:operation:ams::iface::irmel::C2Channel::registerMetadataCallback(std::function<void(Channel&,const CameraProtectCmdResp*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::C2Channel::registerMetadataCallback(std::function<void(Channel&,const ams::iface::mel::CalibrationConfiguration*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::C2Channel::registerMetadataCallback(std::function<void(Channel&,const ams::iface::mel::CalibrationStatus*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::C2Channel::send(BIT_Command)` | complete | complete | complete | partial |
| `ir:operation:ams::iface::irmel::C2Channel::send(CalibrationConfigurationCmd)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::C2Channel::send(CalibrationStatusCmd)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::C2Channel::send(CameraCommand)` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:operation:ams::iface::irmel::C2Channel::send(CameraProtectCmd)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::C2Channel::send(EraseCommand)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::C2Channel::send(SystemTrackDataResponse)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::Channel::disable()` | complete | complete | partial | raw_binding_only |
| `ir:operation:ams::iface::irmel::Channel::getCapabilities() const` | complete | complete | partial | complete |
| `ir:operation:ams::iface::irmel::Channel::registerBuffer(std::shared_ptr<Buffer>)` | complete | complete | partial | raw_binding_only |
| `ir:operation:ams::iface::irmel::Channel::registerMetadataCallback(std::function<void(Channel&,const ChannelCommsTestRep*const)>)` | complete | complete | partial | complete |
| `ir:operation:ams::iface::irmel::Channel::send(ChannelCommsTestReq)` | complete | complete | partial | complete |
| `ir:operation:ams::iface::irmel::Channel::sendKeepAliveRep()` | complete | complete | partial | complete |
| `ir:operation:ams::iface::irmel::Channel::unregisterBuffer(std::shared_ptr<Buffer>)` | complete | complete | partial | raw_binding_only |
| `ir:operation:ams::iface::irmel::HealthStatusChannel::registerMetadataCallback(std::function<void(Channel&,const LFStatus*const)>)` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CameraCommandResp*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectMessage*const)>)` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectPreProcMessage*const)>)` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:operation:ams::iface::irmel::ImageChannel::registerMetadataCallback(std::function<void(Channel&,const LOS3D_KinematicsType*const)>const&)` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:operation:ams::iface::irmel::ImageChannel::send(CameraCommand)` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:operation:ams::iface::irmel::StackedImageChannel::registerMetadataCallback(std::function<void(Channel&,const LOS3D_KinematicsType*const)>const&)` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectMessage*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const CandidateObjectPreProcMessage*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const IRSTTrackReport*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::TrackChannel::registerMetadataCallback(std::function<void(Channel&,const RequestSystemTrackData*const)>)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::TrackChannel::send(SystemTrackDataResponse)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::TrackChannel::send(TrackDataUpdate)` | complete | complete | raw_binding_only | complete |
| `ir:operation:ams::iface::irmel::getBuffer::getBuffer(std::string_view,std::shared_ptr<::API_Manager>)` | complete | complete | complete | raw_binding_only |
| `ir:profile:Generic application-managed buffers` | partial | partial | partial | raw_binding_only |
| `ir:type:ams::iface::irmel::AbortTask` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::AbsoluteReferencePoint` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::ActivityRecord` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::AzElAnglePair` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::AzElUncertainty` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::BIT_Command` | complete | complete | unverified | partial |
| `ir:type:ams::iface::irmel::BadPixel` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::BadPixelList` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::BadPixelReason` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::BandInfo` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::BandType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::BufferFlag` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CSCIMode` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CalibrationConfigurationCmd` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CalibrationStatusCmd` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CameraCommand` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CameraCommandResp` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CameraProtectCmd` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CameraProtectCmdResp` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CandidateObject` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CandidateObjectHeader` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CandidateObjectMessage` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CandidateObjectPreProc` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CandidateObjectPreProcMessage` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CannotComply` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ChannelCapability` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ChannelCapability::BandIndex` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ChannelCommsTestReq` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ChannelMetadataCapabilityType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ChannelType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CmdResp` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CommandState` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CommandStatus` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ConfigSetCommand` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ContributingSensor` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CoordFrameRef` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::CoordinateSystemType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::DegradationMethod` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::EraseCommand` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::EraseCommandType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::EventType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::Failure` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::FaultEnum` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::FrameHeader` | complete | complete | partial | partial |
| `ir:type:ams::iface::irmel::HotRegion` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::HotRegionTypeEnum` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::IRSTScanTask` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::IRSTStareTask` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::IRSTTrackReport` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::IRSTTrackTask` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::IR_Directional` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ImageFlag` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ImageFlip` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ImageType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::InstrumentationLevelCmd` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::InstrumentationReport` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::IrstTrackMode` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::IrstTrackState` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::LFStatus` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::LFStatusEnum` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::LOS3D_KinematicsType` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::LOS3D_OrientationCovariance` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::LineOfSightEuler` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::LineOfSightReport` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::MFA_Mode` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ModeCmd` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::NUC_TempData` | partial | partial | unverified | unverified |
| `ir:type:ams::iface::irmel::NavError` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::NavigationReportResp` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::PixelFormat` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::PrioritizedTrackListCmd` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::Priority` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ReferenceFrame` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::RelativeSlantRangeLOS3D` | complete | complete | raw_binding_only | raw_binding_only |
| `ir:type:ams::iface::irmel::RequestSystemTrackData` | complete | complete | unverified | complete |
| `ir:type:ams::iface::irmel::Return` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ScanDir` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ScanParam` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ScanPerformanceReport` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::ScanType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SchedCreatedRep` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SensorIDType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SensorInertialState` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SensorNavState` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SensorType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::StareTaskParam` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SubsystemCSCIInfo` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SubsystemDepInfo` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SubsystemStatusResp` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::SystemTrackDataResponse` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::Task` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TaskCompStatus` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TaskEvents` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TaskExecutingRep` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TaskInfo` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TaskListAction` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TempPoint::PixelValue` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TempPointType` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TrackData` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TrackDataUpdate` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TrackListResponse` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TrackStatus` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TrackTaskData` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::TrackTaskParam` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::Uncertainty` | complete | complete | unverified | complete |
| `ir:type:ams::iface::irmel::UpdateTrackListResponse` | complete | complete | unverified | unverified |
| `ir:type:ams::iface::irmel::Version` | complete | complete | unverified | unverified |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::addStatusCallback(const std::function<void(BaseVirtualAperture&)>&)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getAllInstances() const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getID() const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatus(VirtualApertureInstanceID) const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstanceStatusReport(VirtualApertureInstanceID) const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getInstances(FaceID) const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::getStatus() const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::BaseVirtualAperture::removeStatusCallback(size_t)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::C2MEL::requestVirtualAperture(VirtualApertureDefinitionID,Priority,const std::vector<std::string>&,const std::string&,const std::vector<ams::iface::mel::UCI_ID>&)` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::DataMEL::createProductRxEndpoint(JobDataFormat,size_t,char*)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::DataMEL::getRFMFAInfo() const` | partial | partial | partial | raw_binding_only |
| `rf:operation:ams::iface::rfmel::DataPipe::associateEndpoint(const EndpointID)` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::DataPipe::associateEndpoints(const std::set<EndpointID>&)` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::DataPipe::getAssociatedEndpoints() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::DataPipe::getLabel() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupCommand::addEndpointIDs(const std::set<EndpointID>&,DataPipeLabel)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedCenterFrequencies(FrequencyRange)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupCommand::addExpectedPointingAngle(PointingType const&)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupCommand::getMode() const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupCommand::setDesiredDutyFactor(DutyFactor)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupCommand::setTxPower(TxPowerLevel)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getDataPipes() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getElementGroupLabel() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxDataRate() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxDutyFactor() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxRfBandwidth() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMaxSampleRate() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ElementGroupDescriptor::getMode() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::actualStartTime() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::addJobIntervals(const std::vector<JobInterval>&)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::cancelJob()` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::cancelRemainingJobIntervals()` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::extendJobEvent(uint32_t,JobEventID,ams::util::math::Femtoseconds)` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::finalize()` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::flush()` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::getJobDetailsID() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::getJobRequestId() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::getLookAheadTime() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::getRxStreamIDs(size_t) const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::getVADefinitionID() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::getVAInstanceID() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::registerJobIntervalStatusCallback(const std::function<void(JobIntervalStatus)>&)` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::JobDetail::totalJobDuration() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getAssignedDataFormat() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ProductRxEndpoint::getEndpointID() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::ProductRxEndpoint::setDataReadyCallback(std::function<void(std::shared_ptr<ProductRxMetadata>,JobDataPointer,size_t)>&)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMEL::getVersionInfo() const` | partial | partial | partial | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::containsOpenAdditions() const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getAGCProcessingTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getFaceIDs() const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getMaxNumUserDefinedContextBytes() const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getNumFaces() const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getPhysicalData(ams::iface::rfmel::FaceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getRxFrequencyRanges(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getSampleFrequencyRange(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getSupportedDataFormats() const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxFrequencyRanges(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxPowerModeCharacteristics(TxPowerModeID,ams::iface::rfmel::FaceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::getTxPowerModeCharacteristics(ams::iface::rfmel::FaceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::maxJobRequestLeadTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::minJobDetailLeadTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::minJobRequestLeadTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::quantizeDuration(ams::util::math::Femtoseconds) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::requiresEndpointAssociation(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::rxRxSwitchingTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::rxTxSwitchingTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::schedulerResolution() const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::supportsReceive(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::supportsTransmit(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::txRxSwitchingTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::RFMFAInfo::txTxSwitchingTime(ams::iface::rfmel::FaceID) const` | complete | complete | complete | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::createElementGroupCommand(ElementGroupLabel)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::dynamicWeightsSupported() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getDataPipes()` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroupLabels() const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getElementGroups() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getLocalFunctionStatus(VirtualApertureInstanceID,LocalFunctionTypeID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getLocalFunctions() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getMaxTxAttenuation(size_t,TxPowerModeID,VirtualApertureInstanceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getTxApertureGain(size_t,TxPowerModeID,WeightType,double,ams::iface::rfmel::AnglePair,VirtualApertureInstanceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getTxPeakRadiatedPower(size_t,TxPowerModeID,double,double,VirtualApertureInstanceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getTxRadiatedPower(size_t,TxPowerModeID,double,WeightType,double,ams::iface::rfmel::AnglePair,VirtualApertureInstanceID) const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::getVAInstanceIDs() const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::isCachedWaveformSupported() const` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::isSingleGroup() const` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::VirtualAperture::requestJob(JobRequest&)` | partial | partial | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::fnC2MEL::fnC2MEL(std::string_view)` | complete | complete | raw_binding_only | raw_binding_only |
| `rf:operation:ams::iface::rfmel::fnDataMEL::fnDataMEL(std::string_view)` | complete | complete | complete | raw_binding_only |
| `rf:type:ams::iface::rfmel::AnglePair` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::CommonModulations` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::DataPacketExtraLarge` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::DataPacketLarge` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::DataPacketMedium` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::DataPacketSmall` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::FaceID` | complete | complete | complete | unverified |
| `rf:type:ams::iface::rfmel::Frequency` | complete | complete | complete | unverified |
| `rf:type:ams::iface::rfmel::FrequencyRange` | complete | complete | complete | unverified |
| `rf:type:ams::iface::rfmel::JobDataFormat` | complete | complete | complete | unverified |
| `rf:type:ams::iface::rfmel::JobDataPointer` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::JobEvent` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::JobInterval` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::JobRequest` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::LocalFunctionTypeID` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::MELComplex` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::Modulation` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::PrecedenceWithinPriority` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::Priority` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::ProductRxMetadata` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::ReceiveEvent` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::StreamID` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::TransmitEvent` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::TxPowerLevel` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::TxPowerModeID` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::VirtualApertureDefinitionID` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::VirtualApertureInstanceID` | complete | complete | unverified | unverified |
| `rf:type:ams::iface::rfmel::WaveformBuffer` | partial | partial | unverified | unverified |
| `rf:type:ams::iface::rfmel::WeightType` | complete | complete | unverified | unverified |
