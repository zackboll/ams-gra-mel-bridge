#pragma once

// Test-only, process-independent sink: no DSO-owned stream or static owner.
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <time.h>
#include <unistd.h>

namespace ams_mel_test_timeline {
enum class MissingLifetimeSink { Fail, AllowAtUnload };

static inline bool append(const char *path, const char *line, std::size_t size,
                          int flags = 0,
                          MissingLifetimeSink missing = MissingLifetimeSink::Fail) noexcept
{
    const int fd = open(path, O_WRONLY | O_APPEND | O_CLOEXEC | flags, 0666);
    if (fd < 0) return errno == ENOENT && missing == MissingLifetimeSink::AllowAtUnload;
    // One write per event, including newline. O_APPEND orders distinct writers
    // without sharing a C/C++ stream, lock, or process-exit object across DSOs.
    ssize_t written;
    do { written = write(fd, line, size); } while (written < 0 && errno == EINTR);
    const int closed = close(fd);
    return written >= 0 && static_cast<std::size_t>(written) == size && closed == 0;
}
static inline void lifetime(const char *event, int family = -1,
                            MissingLifetimeSink missing = MissingLifetimeSink::Fail) noexcept
{
    const char *path = std::getenv("AMS_MEL_TEST_LIFETIME_LOG");
    if (!path) return;
    char line[192];
    const int size = family < 0 ? std::snprintf(line, sizeof line, "%s\n", event) :
        std::snprintf(line, sizeof line, "%s_%u\n", event, static_cast<unsigned>(family));
    if (size <= 0 || static_cast<unsigned>(size) >= sizeof line ||
        !append(path, line, static_cast<std::size_t>(size), O_CREAT, missing)) {
        (void)std::fprintf(stderr, "could not append mock lifetime event %s to %s\n", event, path);
        std::abort();
    }
}
static inline std::int64_t now() noexcept
{
    timespec value{};
    if (clock_gettime(CLOCK_MONOTONIC, &value) != 0) return -1;
    return static_cast<std::int64_t>(value.tv_sec) * 1000000000 + value.tv_nsec;
}
static inline void record(const char *event, int family = -1) noexcept
{
    const char *path = std::getenv("AMS_MEL_TEST_TIMELINE");
    if (!path) return;
    const auto timestamp = now();
    if (timestamp < 0) return;
    char line[192];
    const int size = std::snprintf(line, sizeof line, "%lld %s %d\n",
        static_cast<long long>(timestamp), event, family);
    if (size <= 0 || static_cast<unsigned>(size) >= sizeof line) return;
    // Missing/partial evidence is rejected by the reader.
    (void)append(path, line, static_cast<std::size_t>(size));
}
}
