// Linked to the pinned, unmodified SDK-free provider. Only source facts and
// deterministic camera input come from the recording fixture.
#include <gige_mel/provider.hpp>
#include <irmel/library/irmel-types/BadPixelList.h>
#include "recording_multistream_backend.hpp"

namespace {
namespace rm = recording_multistream;
namespace b = gige_mel::backend;
using State = b::StaticDefectListState;

std::shared_ptr<rm::Recording> recording;
constexpr std::array<b::StaticDefectPixel, 2> first{{{4, 7}, {0, 1}}};
constexpr std::array<b::StaticDefectPixel, 1> second{{{2, 0}}};
static_assert(sizeof(ams::iface::irmel::BadPixel) == 12);

// The companion recording fixture normally chooses one of these two
// interfaces. Combine them so the real provider's static defects and its
// fixed-product navigation refusal are exercised on the same attachment.
class NavigationSinkDevice : public rm::Device, public b::INavigationSink {
public:
    using rm::Device::Device;
    b::Status submit_navigation(b::NavigationReport) override {
        return b::Error{b::ErrorCode::unsupported, "recording fixture has no device navigation"};
    }
};

class DefectBackend final : public b::ICameraBackend {
public:
    std::string_view id() const noexcept override { return "static-defect-recording"; }
    b::Result<std::vector<b::DeviceInfo>> enumerate() override { return std::vector<b::DeviceInfo>{}; }
    b::Result<std::shared_ptr<b::ICameraDevice>> open(std::string_view) override {
        ++recording->opens;
        return std::shared_ptr<b::ICameraDevice>{
            std::make_shared<rm::StaticDefectDevice<NavigationSinkDevice>>(recording)};
    }
};
}

extern "C" std::shared_ptr<API_Manager> getAPI_Manager(const std::string& instance)
{
    if (recording || (instance != "defects-empty" && instance != "defects-absent")) return {};
    recording = std::make_shared<rm::Recording>();
    for (auto& product : recording->declaration.products) {
        product.configuration.offset_x = 0;
        product.configuration.offset_y = 0;
    }
    recording->static_defects = [known_empty = instance == "defects-empty"](b::ImageProductId id) {
        const auto& products = recording->declaration.products;
        const auto p = std::ranges::find(products, id, &b::ImageProductDescriptor::id);
        if (p == products.end()) return b::StaticDefectList{};
        const auto value = [&](State state, std::span<const b::StaticDefectPixel> pixels = {}) {
            return b::StaticDefectList{id, p->configuration, p->representation, state, pixels};
        };
        if (id.value == 100) return value(State::populated, first);
        if (id.value == 300) return value(State::populated, second);
        return value(known_empty ? State::known_empty : State::unknown);
    };
    return gige_mel::make_api_manager({.instance = instance, .device_id = "recording"},
                                     std::make_shared<DefectBackend>());
}

extern "C" int ams_mel_image_defects_deliver(unsigned frame) noexcept
{
    try {
        rm::deliver(recording, {100}, frame);
        return 1;
    } catch (...) {
        return 0;
    }
}
