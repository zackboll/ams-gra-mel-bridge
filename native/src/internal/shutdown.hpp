#pragma once

#include <memory>
#include <utility>

namespace ams_mel::internal {

/* Count a loader obligation before dlopen, through the last dlclose (or
 * indefinitely if existing ownership rules deliberately retain the library). */
struct LoadAdmissionClosed {};

class LibraryObligation {
public:
    LibraryObligation();
    ~LibraryObligation();
    LibraryObligation(const LibraryObligation&) = delete;
    LibraryObligation& operator=(const LibraryObligation&) = delete;
};

/* Cover synchronous provider reentry for the entire ABI call, including
 * loader constructors/destructors and implicit releases on scope exit. */
class ProviderCallScope {
public:
    ProviderCallScope() noexcept;
    ~ProviderCallScope();
    ProviderCallScope(const ProviderCallScope&) = delete;
    ProviderCallScope& operator=(const ProviderCallScope&) = delete;
};

void record_unload_failure() noexcept;

struct CompletionTask {
    virtual ~CompletionTask() = default;
    virtual void run() noexcept = 0;
#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
    /* The RF never-ready mock has no settlement path. This does not change
     * production shutdown or remove its record from the worker registry. */
    bool intentionally_pending{};
#endif
};

void launch_completion(std::unique_ptr<CompletionTask> task);

template<class Function>
void start_completion_worker(Function function)
{
    struct Task final : CompletionTask {
        explicit Task(Function&& value) : function{std::move(value)} {}
        void run() noexcept override { function(); }
        Function function;
    };
    launch_completion(std::make_unique<Task>(std::move(function)));
}

#ifdef AMS_MEL_ENABLE_TEST_FAILPOINTS
template<class Function>
void start_pending_test_worker(Function function)
{
    struct Task final : CompletionTask {
        explicit Task(Function&& value) : function{std::move(value)}
        {
            intentionally_pending = true;
        }
        void run() noexcept override { function(); }
        Function function;
    };
    launch_completion(std::make_unique<Task>(std::move(function)));
}
#endif

} // namespace ams_mel::internal
