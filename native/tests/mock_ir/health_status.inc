mel::MFA_Status rich_mfa_status()
{
    mel::MFA_Status value;
    value.setMFAState(mel::MFA_State::Maintenance);
    value.setMFAStateDescription("healthy-\xCE\xB1");
    value.setMFAModeDescription("mode-\xE2\x82\xAC");
    value.setStateTransitionStatus(mel::StateTransitionStatus::Transitioning);
    value.setAbout(mel::About{"model", "serial", "software", "boot", "hardware"});
    mel::ForeignKey location_id{"rack-\xCE\xB2", "aircraft"};
    mel::ForeignKey physical_id{"bay", "platform-\xE2\x82\xAC"};
    mel::ComponentLocation location{1.5, -2.5, 3.5, physical_id};
    mel::Euler orientation; orientation.SetAllAxis(0.1, 0.2, 0.3);
    mel::Euler boresight; boresight.SetAllAxis(-0.4, 0.5, -0.6);
    value.setMFAComponents({
        mel::MFA_Component{metadata_id(0x91U, "component-\xCE\xB3"),
            mel::ComponentState::Operational,
            mel::TemperatureStatus{42.25, mel::TemperatureState::Normal},
            location_id, mel::InstallationDetails{location, orientation, boresight}},
        mel::MFA_Component{metadata_id(0xa1U, "component two"),
            mel::ComponentState::Degraded,
            mel::TemperatureStatus{-12.5, mel::TemperatureState::UnderTemp},
            location_id, mel::InstallationDetails{location, boresight, orientation}}});
    return value;
}

irmel::SubsystemStatusResp rich_subsystem_status()
{
    irmel::SubsystemStatusResp value;
    value.setSubsystemId(0x80000001U); value.setCriticality(7U);
    value.setStatusSeqNum(0xf0000002U); value.setFailureLevel(irmel::Failure::Major);
    value.setSubsystemCount(99U);
    irmel::SubsystemDepInfo one; one.setSubsystemId(0x80000003U);
    one.setCriticality(8U); one.setFailureLevel(irmel::Failure::Critical);
    irmel::SubsystemDepInfo two; two.setSubsystemId(4U);
    two.setCriticality(9U); two.setFailureLevel(irmel::Failure::Available);
    value.setSubsystems({one, two}); value.setCsciCount(88U);
    irmel::SubsystemCSCIInfo first; first.setCsci("flight-\xCE\xB4");
    first.setMode(irmel::CSCIMode::Operational); first.setVersion({1U,2U,3U,4U});
    first.setCriticality(10U); first.setFailureLevel(irmel::Failure::Parametric);
    first.setBIT_report(0x80000005U); first.setConnectionEstablished(true);
    irmel::SubsystemCSCIInfo second; second.setCsci("maintenance");
    second.setMode(irmel::CSCIMode::Maintenance); second.setVersion({5U,6U,7U,8U});
    second.setCriticality(11U); second.setFailureLevel(irmel::Failure::Informational);
    second.setBIT_report(6U); second.setConnectionEstablished(false);
    value.setCSCI({first, second}); return value;
}

mel::MFA_SecurityAuditRecord security_record(unsigned alternative)
{
    mel::MFA_SecurityAuditRecord value;
    value.setSecurityEventID(metadata_id(0xd1U, "event-\xCE\xB5"));
    value.setEventTimestamp(std::chrono::nanoseconds{-987654321});
    value.setSubsystemID(metadata_id(0xe1U, "security subsystem"));
    value.setSecurityArtifacts({
        {metadata_id(0xf1U, "artifact one"), metadata_id(0x81U, "associated one")},
        {metadata_id(0x82U, "artifact two"), metadata_id(0x83U, "associated two")}});
    value.setOutcome(mel::MFA_SecurityAuditRecord::OutcomeEnum::Failure);
    value.setSeverity(mel::MFA_SecurityAuditRecord::SeverityEnum::Warning);
    switch (alternative) {
    case 0: value.setEventType(std::monostate{}); break;
    case 1: { mel::SecurityAuthenticationType event;
        event.setCategory(mel::SecurityAuthenticationType::SecurityAuthenticationEnum::MDF_Authentication);
        event.setDetails("auth-\xCE\xB6"); event.setSubsystemID(metadata_id(1U,"auth subsystem"));
        event.setServiceID(metadata_id(2U,"auth service")); event.setMDF_ID(metadata_id(3U,"auth mdf"));
        value.setEventType(event); break; }
    case 2: value.setEventType(mel::SecurityIntegrityType{
        mel::SecurityIntegrityType::SecurityIntegrityEnum::OtherIntegrityCheck,
        metadata_id(4U,"integrity mdf"), "integrity-\xCE\xB7"}); break;
    case 3: value.setEventType(mel::SecurityFileManagementType{"file-\xCE\xB8",
        mel::SecurityFileManagementType::SecurityFileManagementEnum::OtherFileUpdate,
        metadata_id(5U,"file mdf")}); break;
    case 4: value.setEventType(mel::SecurityKeyManagementType{"key-\xCE\xB9",
        mel::SecurityKeyManagementType::SecurityKeyManagementEnum::CertificateDeletion}); break;
    case 5: value.setEventType(mel::SecuritySystemType{"system-\xCE\xBA",
        mel::SecuritySystemType::SecuritySystemEnum::Fault}); break;
    default: value.setEventType(mel::SecuritySanitizationType{"sanitize-\xCE\xBB",
        mel::SecuritySanitizationType::SecuritySanitizationEnum::ClassifiedDataErase}); break;
    }
    return value;
}

std::function<void()> emit_lf;
extern "C" __attribute__((visibility("default"))) void mock_emit_lf()
{
    auto deliver = emit_lf;
    deliver();
}

class MockHealthStatusChannel final : public irmel::HealthStatusChannel, public MockRouteOwner {
ApplicationRegistration application_registration_;
public:
    explicit MockHealthStatusChannel(std::string scenario) : scenario_{std::move(scenario)} {}
    ~MockHealthStatusChannel() override
    {
        if (scenario_ == "health-detach056c-boundaries") c2_send_boundary(13U);
        if (lf_routed_) emit_lf = {};
        if (lf_) lf_(*this, nullptr); // retained even after refusal or throw
        nuc_.finish(*this, scenario_);
        if (scenario_ == "health-register-partial" && mfa_callback_) {
            auto value=rich_mfa_status(); record("retained_health_callback_invoked");
            mfa_callback_(*this,&value);
        }
        if (scenario_ == "health-metadata-nonquiescing-disable") {
            const char* base=std::getenv("AMS_MEL_TEST_HEALTH_CALLBACK_BARRIER");
            if(!base)std::abort();
            create_file(std::string{base}+".release");
        }
        if(producer_.joinable())producer_.join();
        record("health_channel_destroyed");
    }
    mel::RequestFor<Return> sendKeepAliveRep() override
    {
        c2_send_boundary(1);
        record("keepalive_sent");
        if (scenario_ == "health-keepalive-throw") throw std::runtime_error("Health KeepAlive send failed");
        if (scenario_ == "health-ada-common") return ready_request(std::make_shared<Return>(Return::Success));
        return held_request(std::make_shared<Return>(Return::Success), 1);
    }
    mel::RequestFor<irmel::ChannelCommsTestRep> send(irmel::ChannelCommsTestReq request) override
    {
        if (common_metadata_scenario(scenario_)) return common_comms_.send(scenario_, *this, request);
        c2_send_boundary(2);
        record("comms_sent");
        if (scenario_ == "health-comms-throw") throw std::runtime_error("Health Comms send failed");
        if (request.getCommandID() != 0x80000001U || request.getChannelID() != 0xf0000002U ||
            request.getRequestID() != 0xe0000003U)
            throw std::runtime_error("Health Comms IDs changed");
        if (scenario_ == "health-ada-common")
            return ready_request(std::make_shared<irmel::ChannelCommsTestRep>(
                request.getCommandID(), request.getRequestID()));
        return held_request(std::make_shared<irmel::ChannelCommsTestRep>(
            request.getCommandID(), request.getRequestID()), 2);
    }
    Return registerBuffer(std::shared_ptr<irmel::Buffer> buffer) override {
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, false, routes.get());
        return Return::NotSupported; }
    Return unregisterBuffer(std::shared_ptr<irmel::Buffer> buffer) override {
        if (application_registration(scenario_)) return application_registration_.call(scenario_, buffer, true, routes.get());
        return Return::NotSupported; }
    Return enable() override { enabled_=true;record("health_enabled");if(channel_lifecycle_fixture(scenario_))return lifecycle_enable(scenario_);standalone_enable_hook();if(lf_)publish_lf(++lf_enables_);if(scenario_=="health-detach056c-example") (void)mock_completion_release_family(1U, 1U);if (scenario_.starts_with("health-selective-")) deliver_retained_metadata();return scenario_=="health-enable-fail"?Return::Fail:Return::Success; }
    Return disable() override { enabled_=false;record("health_disabled");if(standalone_disable_scenario(scenario_))return standalone_disable(scenario_,4U,*routes);if(scenario_=="health-metadata-nonquiescing-disable"){const char* base=std::getenv("AMS_MEL_TEST_HEALTH_CALLBACK_BARRIER");if(!base)std::abort();wait_for_file(std::string{base}+".entered");record("disable_returned_with_health_callback_active");}return scenario_ == "common-meta-disable-fail" ? Return::Fail : Return::Success; }
    irmel::ChannelCapability getCapabilities() const override
    {
        auto value = rich_channel_capability();
        value.setChannelTypes({irmel::ChannelType::HealthAndStatus});
        using Type = irmel::ChannelMetadataCapabilityType;
        std::set<Type> types{Type::MFAStatus, Type::BITStatus, Type::SubsystemStatusResp, Type::MFAStatusDetailed};
        if (scenario_.find("lf46-") != std::string::npos && scenario_ != "lf46-absent")
            types.insert(Type::LFStatus);
        value.setChannelMetadataCapabilities(types);
        return value;
    }
    Return registerMetadataCallback(CommonCommsCallback callback) override { return common_comms_.install(scenario_, *this, std::move(callback)); }
    using LFCallback = std::function<void(irmel::Channel&, const irmel::LFStatus*)>;
    LFCallback lf_;
    bool lf_routed_{};
    unsigned lf_enables_{};
    void publish_lf(unsigned index)
    {
        irmel::LFStatus value;
        value.setApertureConfigID(index == 0 ? std::string{"A\0B", 3} :
                                  index == 1 ? "" : index == 2 ? std::string(8192, 'z') : "scope");
        value.setLFID(index == 1 ? UINT32_MAX : index);
        value.setLFStatus(static_cast<irmel::LFStatusEnum>(index == 4 ? 3 : index % 3));
        value.setFault(static_cast<irmel::FaultEnum>(index == 5 ? UINT32_MAX : (index + 2) % 4));
        lf_(*this, &value);
        value.setApertureConfigID("changed");
    }
    Return registerMetadataCallback(LFCallback callback) override
    {
        if (lf_ || scenario_ == "lf46-absent") std::abort();
        if (scenario_.find("lf46-") == std::string::npos) return Return::NotSupported;
        lf_ = std::move(callback);
        publish_lf(0);
        if (scenario_ == "lf46-unsupported") return Return::NotSupported;
        if (scenario_ == "lf46-fail") return Return::Fail;
        if (scenario_ == "lf46-unknown") return static_cast<Return>(77U);
        if (scenario_ == "lf46-throw") throw std::runtime_error("LFStatus registration");
        if (scenario_ == "lf46-reentry") {
            auto hook = registration_reentry.exchange(nullptr);
            if (!hook) std::abort();
            hook();
            publish_lf(1);
        } else if (scenario_ == "lf46-copy" || scenario_ == "lf46-drain" || scenario_ == "lf46-refusal") {
            lf_routed_ = true;
            emit_lf = [this, deliver = lf_] {
                irmel::LFStatus message;
                message.setApertureConfigID(std::string(8192, 'z'));
                deliver(*this, &message);
            };
        } else {
            for (unsigned i = 1; i <= 5; ++i) publish_lf(i);
            lf_(*this, nullptr);
        }
        return Return::Success;
    }
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::MFA_Status*const)> cb) override{mfa_callback_=std::move(cb);if(rich()){auto value=rich_mfa_status();mfa_callback_(*this,&value);}if(scenario_=="health-allocation"){auto value=rich_mfa_status();mfa_callback_(*this,&value);}if(scenario_=="health-malformed"){auto bad=rich_mfa_status();bad.setMFAStateDescription(std::string{"bad\xC3\x28",5});mfa_callback_(*this,&bad);auto good=rich_mfa_status();mfa_callback_(*this,&good);}return selective_registration(1);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::BIT_Status*const)> cb) override{bit_callback_=std::move(cb);if(rich()){auto value=rich_bit_status();bit_callback_(*this,&value);}if(scenario_=="health-allocation"){(void)setenv("AMS_MEL_TEST_HEALTH_CALLBACK_FAILURE","allocation",1);auto value=rich_bit_status();bit_callback_(*this,&value);(void)unsetenv("AMS_MEL_TEST_HEALTH_CALLBACK_FAILURE");}return selective_registration(2);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const irmel::SubsystemStatusResp*const)> cb) override{subsystem_callback_=std::move(cb);if(scenario_=="health-register-partial")return Return::Fail;if(rich()){auto value=rich_subsystem_status();subsystem_callback_(*this,&value);}return selective_registration(3);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::DiscreteStatus*const)> cb) override{discrete_callback_=std::move(cb);if(rich()){std::vector<mel::NameValuePair> pairs{{"duplicate","one"},{"duplicate",""},{"utf8","\xE2\x82\xAC"}};mel::DiscreteStatus value{pairs};discrete_callback_(*this,&value);}return selective_registration(4);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::MFA_SecurityAuditRecord*const)> cb) override{security_callback_=std::move(cb);if(rich())for(unsigned i=0;i<7U;++i){auto value=security_record(i);security_callback_(*this,&value);}return selective_registration(5);}
    Return registerMetadataCallback(std::function<void(irmel::Channel&,const mel::MFA_StatusDetailed*const)> cb) override{detailed_callback_=std::move(cb);if(rich()){std::vector<mel::NameValuePair> pairs{{"load","23"},{"load",""},{"label","\xCE\xBC"}};mel::MFA_StatusDetailed value{pairs};detailed_callback_(*this,&value);}if(scenario_=="health-metadata-nonquiescing-disable")producer_=std::thread{[this]{const char* base=std::getenv("AMS_MEL_TEST_HEALTH_CALLBACK_BARRIER");if(!base)std::abort();wait_for_file(std::string{base}+".start");auto value=rich_mfa_status();mfa_callback_(*this,&value);record("health_callback_returned");}};return selective_registration(6);}
    Return registerMetadataCallback(NucCallback cb) override{return nuc_.register_callback(scenario_ == "registration020-lf46-buffer" || scenario_ == "health-selective-independent" ? "nuc-rich" : scenario_,*this,std::move(cb));}
private:
    MockCommonComms common_comms_{4U};
    bool rich()const{return scenario_=="registration020-lf46-buffer"||scenario_=="health-rich"||scenario_=="health-overflow"||scenario_.starts_with("health-selective-");}
    Return selective_registration(unsigned family)
    {
        if (!scenario_.starts_with("health-selective-")) return Return::Success;
        const auto suffix = std::to_string(family);
        record(("health_register_" + suffix).c_str());
        if (family == 1U && scenario_ == "health-selective-concurrent") {
            const char *base = std::getenv("AMS_MEL_TEST_LIFETIME_LOG");
            if (!base) std::abort();
            create_file(std::string{base} + ".entered");
            wait_for_file(std::string{base} + ".release");
        }
        if (scenario_ == "health-selective-refuse-" + suffix) return Return::NotSupported;
        if (scenario_ == "health-selective-throw-" + suffix) throw std::runtime_error("Health registration");
        if (scenario_ == "health-selective-alloc-" + suffix) throw std::bad_alloc{};
        return Return::Success;
    }
    void deliver_retained_metadata()
    {
        const auto deliver = [this](const auto& cb, unsigned family) {
            if (!cb) return;
            record(("health_late_" + std::to_string(family)).c_str());
            cb(*this, nullptr);
        };
        deliver(mfa_callback_, 1);
        deliver(bit_callback_, 2);
        deliver(subsystem_callback_, 3);
        deliver(discrete_callback_, 4);
        deliver(security_callback_, 5);
        deliver(detailed_callback_, 6);
    }
    std::string scenario_;bool enabled_{};std::thread producer_;MockNuc nuc_;
    std::function<void(irmel::Channel&,const mel::MFA_Status*const)> mfa_callback_;
    std::function<void(irmel::Channel&,const mel::BIT_Status*const)> bit_callback_;
    std::function<void(irmel::Channel&,const irmel::SubsystemStatusResp*const)> subsystem_callback_;
    std::function<void(irmel::Channel&,const mel::DiscreteStatus*const)> discrete_callback_;
    std::function<void(irmel::Channel&,const mel::MFA_SecurityAuditRecord*const)> security_callback_;
    std::function<void(irmel::Channel&,const mel::MFA_StatusDetailed*const)> detailed_callback_;
};
