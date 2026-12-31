#pragma once

/* IRMEL-ADA-056B private sharing of the IRMEL-ADA-056 deferred detach result
 * cell. The cell and its public observation remain defined in ir_stacked.cpp;
 * other typed channel families reach them only through these type-erased
 * helpers. A cell holds result values and synchronization only: it never owns
 * or refers to a provider, channel, Session, request or callback. */
#include <ams_mel/abi.h>

#include <memory>

namespace ams_mel::internal {
/* Snapshot of a Close whose provider work was deferred to the last claim. */
inline constexpr ams_mel_ir_detach_result_v1 detach_pending{
    AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING, 0U,
    AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0U};

/* Allocates one public observation and its pending cell; throws on allocation
 * failure before anything is published. `cell` shares the same result cell. */
ams_mel_ir_detach_observation *reserve_detach_observation(std::shared_ptr<void>& cell);
/* A second public ticket for the same result and owner disposition. */
ams_mel_ir_detach_observation *share_detach_observation(const std::shared_ptr<void>& cell);
/* Destroys an observation that was never handed to the caller. */
void discard_detach_observation(ams_mel_ir_detach_observation *observation) noexcept;
/* Replaces the cell value and wakes bounded readers. Runs no provider code. */
void publish_detach(const std::shared_ptr<void>& cell, const ams_mel_ir_detach_result_v1& value);

struct DetachObservationDeleter {
    void operator()(ams_mel_ir_detach_observation *observation) const noexcept
    { discard_detach_observation(observation); }
};
using DetachObservationOwner =
    std::unique_ptr<ams_mel_ir_detach_observation, DetachObservationDeleter>;
} // namespace ams_mel::internal
