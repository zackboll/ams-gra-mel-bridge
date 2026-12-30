#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); _Exit(99); } } while (0)

static ams_mel_session *owner;
static const char *scenario;
static unsigned calls;
static unsigned retained_calls;
static int fenced;
static const char outstanding[] = "provider loader references are still outstanding (possibly retained)";

extern ams_mel_status_t __real_ams_mel_shutdown(uint32_t, char *, size_t, size_t *);
extern ams_mel_status_t __real_ams_mel_test_shutdown_retained(uint32_t, char *, size_t, size_t *);

ams_mel_status_t __wrap_ams_mel_test_shutdown_retained(uint32_t timeout, char *diagnostic,
                                                      size_t capacity, size_t *required)
{
    CHECK(calls == 1U && ++retained_calls == 1U && timeout == 30000U);
    if (!strcmp(scenario, "unfinished")) {
        const char pending[] = "completion workers have not retired";
        CHECK(capacity >= sizeof pending);
        memcpy(diagnostic, pending, sizeof pending);
        return AMS_MEL_TIMEOUT;
    }
    CHECK(__real_ams_mel_test_shutdown_retained(timeout, diagnostic, capacity, required) == AMS_MEL_TIMEOUT);
    CHECK(!strcmp(diagnostic, outstanding));
    return AMS_MEL_TIMEOUT;
}

static void *close_owner(void *unused)
{
    (void)unused;
    CHECK(ams_mel_session_close(&owner, NULL, 0U, NULL) == AMS_MEL_OK);
    return NULL;
}

/* Use the real facade. Release a real Session on another thread only once
 * the wrapper attempts the bounded retry. Shorten the wait for the deliberately
 * stuck negative control after verifying the wrapper requested its full budget. */
ams_mel_status_t __wrap_ams_mel_shutdown(uint32_t timeout, char *diagnostic,
                                        size_t capacity, size_t *required)
{
    pthread_t closer;
    const int drain = !strcmp(scenario, "drain");
    ++calls;
    if (calls == 1U) {
        CHECK(timeout == 0U);
        if (!strcmp(scenario, "error") || !strcmp(scenario, "error-status")) {
            /* Even the expected-loader text must not override a hard error. */
            CHECK(capacity > sizeof outstanding);
            memcpy(diagnostic, outstanding, sizeof outstanding);
            return AMS_MEL_INTERNAL_ERROR;
        }
        if (!strcmp(scenario, "missing-retention"))
            return __real_ams_mel_shutdown(timeout, diagnostic, capacity, required);
        CHECK(__real_ams_mel_shutdown(timeout, diagnostic, capacity, required) == AMS_MEL_TIMEOUT);
        CHECK(!strcmp(diagnostic, outstanding));
        return AMS_MEL_TIMEOUT;
    }
    CHECK(calls == 2U && timeout == 30000U);
    if (drain) CHECK(pthread_create(&closer, NULL, close_owner, NULL) == 0);
    const ams_mel_status_t status = __real_ams_mel_shutdown(drain ? timeout : 20U,
                                                           diagnostic, capacity, required);
    if (drain) CHECK(pthread_join(closer, NULL) == 0 && !owner && status == AMS_MEL_OK);
    else CHECK(status == AMS_MEL_TIMEOUT && !strcmp(diagnostic, outstanding));
    fenced = status == AMS_MEL_OK;
    fprintf(stderr, "fixture bounded fence: %s\n", fenced ? "established" : "timed out");
    return status;
}

static void observe_exit(void)
{
    if (!strcmp(scenario, "drain")) CHECK(fenced && calls == 2U);
    else CHECK(!fenced && calls == 1U && retained_calls == 1U);
    fputs("fixture normal exit\n", stderr);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    scenario = argv[1];
    CHECK(atexit(observe_exit) == 0);
    if (strcmp(scenario, "error") && strcmp(scenario, "error-status") &&
        strcmp(scenario, "missing-retention"))
        CHECK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, "", "", &owner,
                                   NULL, 0U, NULL) == AMS_MEL_OK);
    return !strcmp(scenario, "expected-status") || !strcmp(scenario, "error-status") ? 23 : 0;
}
