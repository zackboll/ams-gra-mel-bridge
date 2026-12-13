#pragma once

/* The single private dynamic-loader wrapper shared by every provider family
 * (IR Session, RF DataMEL, RF AdminMEL). Destroying it is the only place a
 * provider DSO is unloaded; owners must destroy provider objects first. */

#include <dlfcn.h>

#include <cstring>
#include <stdexcept>

#include "unload_probe.hpp"
#include "shutdown.hpp"

class SharedLibrary {
public:
    explicit SharedLibrary(const char *path)
    {
        const ams_mel::internal::ProviderCallScope scope;
        handle_ = dlopen(path, RTLD_NOW | RTLD_LOCAL);
        if (handle_ == nullptr) {
            const char *message = dlerror();
            throw std::runtime_error(message == nullptr ? "dlopen failed" : message);
        }
    }

    ~SharedLibrary()
    {
        if (handle_ != nullptr) {
            const ams_mel::internal::ProviderCallScope scope;
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
            ams_mel_test_unload::begin();
#endif
            if (dlclose(handle_) != 0) ams_mel::internal::record_unload_failure();
#if defined(AMS_MEL_ENABLE_TEST_FAILPOINTS)
            ams_mel_test_unload::end();
#endif
        }
    }

    SharedLibrary(const SharedLibrary&) = delete;
    SharedLibrary& operator=(const SharedLibrary&) = delete;

    template<typename Function>
    Function symbol(const char *name) const
    {
        dlerror();
        void *address = dlsym(handle_, name);
        const char *error = dlerror();
        if (error != nullptr || address == nullptr) {
            throw std::runtime_error(error == nullptr ? "symbol not found" : error);
        }
        Function function{};
        static_assert(sizeof(function) == sizeof(address));
        std::memcpy(&function, &address, sizeof(function));
        return function;
    }

private:
    ams_mel::internal::LibraryObligation obligation_;
    void *handle_{};
};
