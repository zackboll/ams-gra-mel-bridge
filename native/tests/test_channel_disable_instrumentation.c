#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)
#define ENABLE_ID UINT32_C(0xe1234567)
#define DISABLE_ID UINT32_C(0xe1234568)
#define REPORT_ID UINT32_C(0xf1234567)

static ams_mel_session *session;
static ams_mel_ir_instrumentation *owner;
static ams_mel_ir_channel *view, *second;
static ams_mel_ir_instrumentation_metadata *metadata;
static ams_mel_ir_channel_comms_metadata *comms_metadata;
static const ams_mel_ir_instrumentation_level_command_v1 command = {ENABLE_ID, AMS_MEL_IR_PRIORITY_DEBUG};
static const ams_mel_ir_channel_comms_test_request_v1 comms_command = {1U, 2U, 3U};
static char log_path[] = "/tmp/ams-instr-disable-XXXXXX";
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready = PTHREAD_COND_INITIALIZER;
static int entered, released;

extern int ams_mel_test_completion_owner(unsigned, uint64_t, uint64_t *);
extern int ams_mel_test_instrumentation_callbacks(const ams_mel_ir_instrumentation_metadata *, size_t *);
extern int ams_mel_test_comms_metadata_probe(ams_mel_ir_channel_comms_metadata *, unsigned, void (*)(void));

static unsigned log_count(const char *event)
{
    FILE *file = fopen(log_path, "r");
    char line[160];
    unsigned n = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file)) if (!strcmp(line, event)) ++n;
    CHECK(!fclose(file));
    return n;
}

static void no_detach(void)
{
    CHECK(!log_count("channel_detached\n"));
    CHECK(!log_count("instrumentation_channel_destroyed\n"));
    CHECK(!log_count("library_unloaded\n"));
}

static void poll_tick(void)
{
    const struct timespec interval = {0, 1000000L};
    CHECK(!nanosleep(&interval, NULL));
}

static void await_event(const char *event)
{
    for (unsigned i = 0; i < 10000U; ++i) {
        if (log_count(event)) return;
        poll_tick();
    }
    fprintf(stderr, "missing event: %s", event);
    exit(1);
}

static void disable(const ams_mel_ir_channel *channel, ams_mel_status_t expected,
                    ams_mel_ir_return_t provider)
{
    ams_mel_ir_return_t result = 123U;
    CHECK(ams_mel_ir_channel_disable(channel, &result, ARGS) == expected);
    CHECK(result == provider);
}

static void refused_requests(void)
{
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_channel_comms_request *comms = NULL;
    CHECK(ams_mel_ir_channel_send_keepalive(second, &keep, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_channel_submit_comms_test(second, &comms_command, &comms, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!keep && !comms);
}

static void refused_typed(void)
{
    ams_mel_ir_instrumentation_request *request = NULL;
    CHECK(ams_mel_ir_instrumentation_submit_level(owner, &command, &request, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!request);
}

static void reenter(void)
{
    ams_mel_ir_channel_capability *cap = NULL;
    ams_mel_ir_instrumentation_metadata *duplicate = NULL;
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    CHECK(ams_mel_ir_instrumentation_enable(owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_channel_get_capabilities(second, &cap, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_instrumentation_get_capabilities(owner, &cap, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_instrumentation_metadata_open(owner, 1U, &duplicate, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(!cap && !duplicate);
    refused_typed();
    refused_requests();
}

static void close_reentry(void)
{
    reenter();
    CALL(ams_mel_ir_instrumentation_close, &owner);
    CALL(ams_mel_session_close, &session);
    CALL(ams_mel_ir_channel_close, &view);
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    no_detach();
}

static void pause_callback(void)
{
    CHECK(!pthread_mutex_lock(&mutex));
    entered = 1;
    CHECK(!pthread_cond_broadcast(&ready));
    while (!released) CHECK(!pthread_cond_wait(&ready, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}

static void barrier(void)
{
    reenter();
    pause_callback();
}

static void *lifecycle_thread(void *enable_owner)
{
    // For Enable the barrier is after admission, and this call no longer reads
    // its public wrapper when the test closes it. This isn't a general safe race.
    if (enable_owner) CALL(ams_mel_ir_instrumentation_enable, enable_owner);
    else disable(second, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    return NULL;
}

static void *close_thread(void *unused)
{
    (void)unused;
    CALL(ams_mel_ir_instrumentation_close, &owner);
    return NULL;
}

static void *provider_pin(void)
{
    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(pin);
    return pin;
}

static void install_hook(int enable, void (*hook)(void))
{
    void *pin = provider_pin();
    void (*install)(void (*)(void));
    void *symbol = dlsym(pin, enable ? "mock_enable_reentry" : "mock_disable_reentry");
    CHECK(symbol && sizeof install == sizeof symbol);
    memcpy(&install, &symbol, sizeof install);
    install(hook);
    CHECK(!dlclose(pin));
}

static void release_request(unsigned family)
{
    // The completing worker could drop the last native graph before the mock
    // function returns. Pin the mock for this invocation, not for unload checks.
    void *pin = provider_pin();
    int (*release)(unsigned, unsigned);
    void *symbol = dlsym(pin, "mock_completion_release_family");
    CHECK(symbol && sizeof release == sizeof symbol);
    memcpy(&release, &symbol, sizeof release);
    CHECK(release(family, 1U));
    CHECK(!dlclose(pin));
}

static void worker_gone(unsigned family, uint64_t total)
{
    uint64_t destroyed = 0U;
    CHECK(ams_mel_test_completion_owner(family, total, &destroyed));
    CHECK(destroyed == total);
}

static void report_is(ams_mel_ir_instrumentation_report_v1 r, uint32_t command_id)
{
    CHECK(r.command_id == command_id && r.size == UINT32_C(0x89abcdef));
    CHECK(r.timestamp_ns == -INT64_C(8765432109) && r.priority == AMS_MEL_IR_PRIORITY_DEBUG);
}

static ams_mel_ir_instrumentation_metadata_event *receive(uint32_t command_id)
{
    ams_mel_ir_instrumentation_metadata_event *event = NULL;
    const ams_mel_ir_instrumentation_metadata_event_v1 *value;
    CALL(ams_mel_ir_instrumentation_metadata_receive, metadata, 0U, &event);
    CALL(ams_mel_ir_instrumentation_metadata_event_view, event, &value);
    CHECK(value->kind == AMS_MEL_IR_INSTRUMENTATION_METADATA_REPORT);
    report_is(value->report, command_id);
    return event;
}

static void drain_one(uint32_t command_id)
{
    ams_mel_ir_instrumentation_metadata_event *event = receive(command_id);
    CALL(ams_mel_ir_instrumentation_metadata_event_close, &event);
}

static void empty(ams_mel_status_t status)
{
    ams_mel_ir_instrumentation_metadata_event *event = NULL;
    CHECK(ams_mel_ir_instrumentation_metadata_receive(metadata, 0U, &event, ARGS) == status);
    CHECK(!event);
}

static void counters(uint64_t received, uint64_t dropped)
{
    ams_mel_ir_metadata_counters_v1 value;
    CALL(ams_mel_ir_instrumentation_metadata_get_counters, metadata, &value);
    CHECK(value.events_received == received && value.events_dropped_queue_full == dropped);
    CHECK(!value.malformed_or_unsupported);
}

static void cycles(void)
{
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 2U, &metadata);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    disable(second, AMS_MEL_OK, UINT32_MAX);
    counters(2U, 0U);
    CALL(ams_mel_ir_instrumentation_enable, owner); // full FIFO: drop the new Enable report
    counters(3U, 1U);
    ams_mel_ir_instrumentation_metadata_event *saved = receive(ENABLE_ID);
    drain_one(DISABLE_ID);
    disable(second, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    counters(5U, 1U);
    CALL(ams_mel_ir_instrumentation_close, &owner); // owes Disable for this last cycle
    CALL(ams_mel_ir_instrumentation_metadata_close, &metadata); // saved event still valid
    CALL(ams_mel_session_close, &session);
    const ams_mel_ir_instrumentation_metadata_event_v1 *value;
    CALL(ams_mel_ir_instrumentation_metadata_event_view, saved, &value);
    report_is(value->report, ENABLE_ID);
    CALL(ams_mel_ir_instrumentation_metadata_event_close, &saved);
    CHECK(log_count("instrumentation_enabled\n") == 3U);
    CHECK(log_count("instrumentation_disabled\n") == 3U);
    CHECK(log_count("instrumentation_callback_registered\n") == 1U);
}

static void independent_requests(void)
{
    ams_mel_ir_instrumentation_request *typed = NULL;
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_channel_comms_request *comms = NULL;
    ams_mel_ir_instrumentation_result_v1 ir;
    ams_mel_ir_return_result_v1 kr;
    ams_mel_ir_channel_comms_test_result_v1 cr;
    const ams_mel_ir_instrumentation_level_command_v1 matching = {DISABLE_ID, AMS_MEL_IR_PRIORITY_DEBUG};
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    CALL(ams_mel_ir_instrumentation_submit_level, owner, &matching, &typed);
    CALL(ams_mel_ir_channel_send_keepalive, view, &keep);
    CALL(ams_mel_ir_channel_submit_comms_test, view, &comms_command, &comms);
    disable(second, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    drain_one(ENABLE_ID);
    drain_one(DISABLE_ID); // delivered synchronously while the matching command was pending
    CHECK(ams_mel_ir_instrumentation_request_wait(typed, 0U, &ir, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_return_request_wait(keep, 0U, &kr, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_channel_comms_request_wait(comms, 0U, &cr, ARGS) == AMS_MEL_TIMEOUT);
    refused_typed();
    release_request(4U);
    CALL(ams_mel_ir_instrumentation_request_wait, typed, 5000U, &ir);
    report_is(ir.report, REPORT_ID);
    CALL(ams_mel_ir_instrumentation_request_close, &typed);
    empty(AMS_MEL_TIMEOUT); // future completion is not metadata
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, keep, 5000U, &kr);
    CHECK(kr.value == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_return_request_close, &keep);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, comms, 5000U, &cr);
    CHECK(cr.command_id == comms_command.command_id && cr.request_id == comms_command.request_id);
    CALL(ams_mel_ir_channel_comms_request_close, &comms);
    // The rejected typed submission allocated a WorkerInput before its
    // lifecycle check; its destruction also contributes to the owner probe.
    worker_gone(4U, 2U); worker_gone(1U, 1U); worker_gone(2U, 1U);

    CALL(ams_mel_ir_channel_send_keepalive, second, &keep); // Attached still admits both
    CALL(ams_mel_ir_channel_submit_comms_test, second, &comms_command, &comms);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    CALL(ams_mel_ir_instrumentation_submit_level, owner, &command, &typed);
    CALL(ams_mel_ir_instrumentation_request_close, &typed); // abandon, don't cancel
    CALL(ams_mel_ir_instrumentation_close, &owner);
    CALL(ams_mel_session_close, &session);
    drain_one(ENABLE_ID);
    empty(AMS_MEL_STREAM_STOPPED);
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX); // closed target still retained
    refused_requests();
    no_detach();
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, keep, 5000U, &kr);
    CALL(ams_mel_ir_return_request_close, &keep);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, comms, 5000U, &cr);
    CALL(ams_mel_ir_channel_comms_request_close, &comms);
    no_detach(); // the observerless Instrumentation future still owns its claim
    release_request(4U);
    // The two refused common submissions create and destroy inputs too.
    worker_gone(4U, 3U); worker_gone(1U, 3U); worker_gone(2U, 3U);
    await_event("library_unloaded\n");
    CHECK(log_count("instrumentation_disabled\n") == 2U);
    CHECK(log_count("instrumentation_level_sent\n") == 2U);
    CHECK(log_count("keepalive_sent\n") == 2U && log_count("comms_sent\n") == 2U);
    counters(4U, 0U); // implicit Close Disable called back but was not admitted
    empty(AMS_MEL_STREAM_STOPPED);
}

static void marker(const char *base, const char *suffix, int create)
{
    char path[180];
    CHECK(snprintf(path, sizeof path, "%s.%s", base, suffix) > 0);
    if (create) {
        FILE *file = fopen(path, "w");
        CHECK(file && !fclose(file));
        return;
    }
    for (unsigned i = 0; i < 10000U; ++i) {
        if (access(path, F_OK) == 0) return;
        poll_tick();
    }
    fprintf(stderr, "missing marker: %s\n", path);
    exit(1);
}

static void close_handoff(void)
{
    char callback[128], closing[128], path[180];
    CHECK(snprintf(callback, sizeof callback, "%s-callback", log_path) > 0);
    CHECK(snprintf(closing, sizeof closing, "%s-close", log_path) > 0);
    CHECK(!setenv("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_BARRIER", callback, 1));
    CHECK(!setenv("AMS_MEL_TEST_INSTRUMENTATION_CLOSE_BARRIER", closing, 1));
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_return_result_v1 result;
    CALL(ams_mel_ir_channel_send_keepalive, view, &keep);
    CALL(ams_mel_session_close, &session);
    marker(callback, "start", 1);
    marker(callback, "entered", 0); // frame counted; payload not admitted
    pthread_t thread;
    CHECK(!pthread_create(&thread, NULL, close_thread, NULL));
    marker(closing, "entered", 0); // lifetime Closed, leaf still Active
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, keep, 5000U, &result);
    worker_gone(1U, 1U);
    no_detach(); // final claim may not clean up before metadata stop publication
    empty(AMS_MEL_TIMEOUT);
    marker(closing, "release", 1);
    await_event("channel_detached\n"); // fixture retires the borrowed payload here
    CHECK(!log_count("library_unloaded\n"));
    size_t outstanding = 0;
    CHECK(ams_mel_test_instrumentation_callbacks(metadata, &outstanding) && outstanding == 1U);
    empty(AMS_MEL_STREAM_STOPPED);
    marker(callback, "release", 1); // must not read the retired report
    CHECK(!pthread_join(thread, NULL));
    CHECK(log_count("instrumentation_callback_returned\n") == 1U);
    counters(1U, 0U);
    empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_return_request_close, &keep);
    const char *suffixes[] = {"start", "entered", "release"};
    for (unsigned i = 0; i < 3U; ++i) {
        CHECK(snprintf(path, sizeof path, "%s.%s", callback, suffixes[i]) > 0 && !unlink(path));
        if (i) CHECK(snprintf(path, sizeof path, "%s.%s", closing, suffixes[i]) > 0 && !unlink(path));
    }
}

static void inflight(const char *which)
{
    const int enabling = strstr(which, "enable") != NULL;
    if (!enabling) CALL(ams_mel_ir_instrumentation_enable, owner);
    if (!strcmp(which, "reentry")) {
        disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
        install_hook(1, reenter);
        CALL(ams_mel_ir_instrumentation_enable, owner);
        install_hook(0, reenter);
        disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
        CHECK(log_count("instrumentation_enabled\n") == 2U);
        CHECK(log_count("instrumentation_disabled\n") == 2U);
        CALL(ams_mel_ir_instrumentation_close, &owner);
        CHECK(log_count("instrumentation_disabled\n") == 2U);
        return;
    }
    if (!strncmp(which, "concurrent-", 11)) {
        pthread_t thread;
        install_hook(enabling, barrier);
        CHECK(!pthread_create(&thread, NULL, lifecycle_thread, enabling ? owner : NULL));
        CHECK(!pthread_mutex_lock(&mutex));
        while (!entered) CHECK(!pthread_cond_wait(&ready, &mutex));
        CALL(ams_mel_ir_instrumentation_close, &owner);
        CALL(ams_mel_session_close, &session);
        disable(view, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
        no_detach();
        released = 1;
        CHECK(!pthread_cond_broadcast(&ready));
        CHECK(!pthread_mutex_unlock(&mutex));
        CHECK(!pthread_join(thread, NULL));
    } else {
        install_hook(enabling, close_reentry);
        if (enabling) CALL(ams_mel_ir_instrumentation_enable, owner);
        else disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    }
    CHECK(!owner && log_count("instrumentation_enabled\n") == 1U);
    CHECK(log_count("instrumentation_disabled\n") == 1U);
    CHECK(log_count("instrumentation_enable_leaving\n") == 1U);
    CHECK(log_count("instrumentation_disable_leaving\n") == 1U);
}

static void failure_cases(const char *which, ams_mel_status_t status, ams_mel_ir_return_t returned)
{
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    const int enable_throws = !strncmp(which, "enable-throw-", 13);
    CHECK(ams_mel_ir_instrumentation_enable(owner, ARGS) ==
          (enable_throws ? AMS_MEL_PROVIDER_EXCEPTION : AMS_MEL_OK));
    if (!enable_throws) disable(view, status, returned);
    reenter(); // Failed rejects new work and never retries provider lifecycle
    no_detach();
    CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) ==
          (enable_throws ? AMS_MEL_OK : AMS_MEL_PROVIDER_FAILED));
    CHECK(!owner);
    CHECK(log_count("instrumentation_disabled\n") == 1U); // also covers failed Enable obligation
    if (strcmp(which, "enable-throw-before")) drain_one(ENABLE_ID);
    if (!strcmp(which, "throw-after")) drain_one(DISABLE_ID);
    empty(enable_throws ? AMS_MEL_STREAM_STOPPED : AMS_MEL_PROVIDER_FAILED);
}

static void detach_cases(const char *which)
{
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    const int sticky = !strcmp(which, "sticky-detach");
    const int retry_disable = !strcmp(which, "close-retry");
    const int deferred = !strcmp(which, "deferred-detach");
    if (!retry_disable) disable(view, sticky ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK,
                                sticky ? AMS_MEL_IR_RETURN_FAIL : AMS_MEL_IR_RETURN_SUCCESS);
    if (deferred) {
        ams_mel_ir_return_request *keep = NULL;
        ams_mel_ir_return_result_v1 result;
        CALL(ams_mel_ir_channel_send_keepalive, view, &keep);
        CALL(ams_mel_ir_instrumentation_close, &owner);
        CALL(ams_mel_session_close, &session);
        CHECK(!owner && !log_count("channel_detach_failed\n"));
        no_detach();
        release_request(1U);
        CHECK(ams_mel_ir_return_request_wait(keep, 5000U, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CALL(ams_mel_ir_return_request_close, &keep);
        worker_gone(1U, 1U);
    } else {
        CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(owner);
    }
    CHECK(log_count("channel_detach_failed\n") == 1U);
    CHECK(log_count("instrumentation_disabled\n") == 1U);
    no_detach();
    drain_one(ENABLE_ID);
    if (!sticky && !retry_disable) drain_one(DISABLE_ID);
    empty(AMS_MEL_PROVIDER_FAILED);
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    if (!deferred) {
        CHECK(ams_mel_ir_instrumentation_enable(owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) ==
              (sticky || retry_disable ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
        CHECK(!owner && log_count("instrumentation_disabled\n") == (retry_disable ? 2U : 1U));
        empty(AMS_MEL_PROVIDER_FAILED); // successful detach cannot clear the failed stream
    }
}

static void deferred_sticky_failure(void)
{
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_return_result_v1 result;
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    CALL(ams_mel_ir_channel_send_keepalive, view, &keep);
    disable(view, AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_FAIL);
    CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!owner);
    CALL(ams_mel_session_close, &session);
    no_detach();
    release_request(1U);
    CHECK(ams_mel_ir_return_request_wait(keep, 5000U, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CALL(ams_mel_ir_return_request_close, &keep);
    worker_gone(1U, 1U);
    drain_one(ENABLE_ID);
    empty(AMS_MEL_PROVIDER_FAILED);
    CHECK(log_count("instrumentation_disabled\n") == 1U);
    CHECK(!log_count("channel_detach_failed\n"));
}

static void comms_open(void)
{
    ams_mel_ir_return_t registration = UINT32_MAX;
    CALL(ams_mel_ir_channel_comms_metadata_open, view, 8U, &comms_metadata, &registration);
    CHECK(registration == AMS_MEL_IR_RETURN_SUCCESS);
}

static void comms_empty(ams_mel_status_t expected)
{
    ams_mel_ir_channel_comms_test_report_v1 report = {UINT32_MAX, UINT32_MAX};
    CHECK(ams_mel_ir_channel_comms_metadata_receive(comms_metadata, 0, &report, ARGS) == expected);
    CHECK(report.command_id == UINT32_MAX && report.request_id == UINT32_MAX);
}

static ams_mel_ir_channel_comms_test_report_v1 comms_receive(uint32_t command_id, uint32_t request_id)
{
    ams_mel_ir_channel_comms_test_report_v1 report;
    CALL(ams_mel_ir_channel_comms_metadata_receive, comms_metadata, 0, &report);
    CHECK(report.command_id == command_id && report.request_id == request_id);
    return report;
}

static void comms_duplicate(void)
{
    ams_mel_ir_channel_comms_metadata *duplicate = NULL;
    ams_mel_ir_return_t registration = UINT32_MAX;
    CHECK(ams_mel_ir_channel_comms_metadata_open(second, 1, &duplicate, &registration, ARGS) ==
          AMS_MEL_PROVIDER_FAILED);
    CHECK(!duplicate && registration == UINT32_MAX);
}

static void combined_streams(const char *which)
{
    const int fail = !strcmp(which, "comms-deferred-detach");
    const int close_comms = !strcmp(which, "comms-close-comms");
    const int close_reports = !strcmp(which, "comms-close-reports");
    ams_mel_ir_instrumentation_request *level = NULL;
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_channel_comms_request *comms = NULL;
    ams_mel_ir_instrumentation_result_v1 level_result;
    ams_mel_ir_return_result_v1 keep_result;
    ams_mel_ir_channel_comms_test_result_v1 comms_result;
    // Match the command ID of the enable callback in both request families.
    const ams_mel_ir_channel_comms_test_request_v1 cmd = {UINT32_MAX, 0U, 0x80000000U};
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    comms_open();
    CALL(ams_mel_ir_instrumentation_enable, owner);
    CALL(ams_mel_ir_instrumentation_submit_level, owner, &command, &level);
    CALL(ams_mel_ir_channel_send_keepalive, view, &keep);
    CALL(ams_mel_ir_channel_submit_comms_test, view, &cmd, &comms);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    disable(second, AMS_MEL_OK, UINT32_MAX);
    ams_mel_ir_instrumentation_request *denied = NULL;
    CHECK(ams_mel_ir_instrumentation_submit_level(owner, &command, &denied, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!denied);
    counters(2U, 0U);
    ams_mel_ir_metadata_counters_v1 counts;
    CALL(ams_mel_ir_channel_comms_metadata_get_counters, comms_metadata, &counts);
    CHECK(counts.events_received == 3U && !counts.events_dropped_queue_full && !counts.malformed_or_unsupported);
    drain_one(ENABLE_ID); drain_one(DISABLE_ID);
    (void)comms_receive(UINT32_MAX, 0x80000000U);
    (void)comms_receive(cmd.command_id, cmd.request_id);
    (void)comms_receive(0U, UINT32_MAX);
    empty(AMS_MEL_TIMEOUT); comms_empty(AMS_MEL_TIMEOUT);
    if (close_comms) CALL(ams_mel_ir_channel_comms_metadata_close, &comms_metadata);
    if (close_reports) CALL(ams_mel_ir_instrumentation_metadata_close, &metadata);
    CHECK(ams_mel_ir_instrumentation_request_wait(level, 0, &level_result, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_return_request_wait(keep, 0, &keep_result, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_channel_comms_request_wait(comms, 0, &comms_result, ARGS) == AMS_MEL_TIMEOUT);
    release_request(3U);
    CALL(ams_mel_ir_instrumentation_request_wait, level, 5000U, &level_result);
    report_is(level_result.report, REPORT_ID);
    CALL(ams_mel_ir_instrumentation_request_close, &level);
    CHECK(ams_mel_ir_return_request_wait(keep, 0, &keep_result, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_channel_comms_request_wait(comms, 0, &comms_result, ARGS) == AMS_MEL_TIMEOUT);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, keep, 5000U, &keep_result);
    CHECK(keep_result.value == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_return_request_close, &keep);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, comms, 5000U, &comms_result);
    CHECK(comms_result.command_id == cmd.command_id && comms_result.request_id == cmd.request_id);
    CALL(ams_mel_ir_channel_comms_request_close, &comms);
    if (metadata) empty(AMS_MEL_TIMEOUT);
    if (comms_metadata) comms_empty(AMS_MEL_TIMEOUT);

    // Common requests can still be admitted while Attached, unlike level requests.
    const ams_mel_ir_channel_comms_test_request_v1 attached = {0U, UINT32_MAX, UINT32_MAX};
    CALL(ams_mel_ir_channel_submit_comms_test, second, &attached, &comms);
    if (comms_metadata) (void)comms_receive(attached.command_id, attached.request_id);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, comms, 5000U, &comms_result);
    CHECK(comms_result.command_id == attached.command_id && comms_result.request_id == attached.request_id);
    CALL(ams_mel_ir_channel_comms_request_close, &comms);
    comms_duplicate();
    CALL(ams_mel_ir_instrumentation_enable, owner);
    CALL(ams_mel_ir_instrumentation_submit_level, owner, &command, &level);
    CALL(ams_mel_ir_instrumentation_close, &owner);
    CALL(ams_mel_session_close, &session);
    no_detach();
    comms_duplicate();
    ams_mel_ir_instrumentation_metadata_event *owned_level = metadata ? receive(ENABLE_ID) : NULL;
    ams_mel_ir_channel_comms_test_report_v1 owned_comms = {0};
    if (comms_metadata) owned_comms = comms_receive(UINT32_MAX, 0x80000000U);
    if (metadata) empty(AMS_MEL_STREAM_STOPPED);
    if (comms_metadata) comms_empty(AMS_MEL_STREAM_STOPPED);
    release_request(3U);
    CHECK(ams_mel_ir_instrumentation_request_wait(level, 5000U, &level_result, ARGS) ==
          (fail ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    CALL(ams_mel_ir_instrumentation_request_close, &level);
    if (metadata) empty(fail ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_STREAM_STOPPED);
    if (comms_metadata) comms_empty(fail ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_STREAM_STOPPED);
    CHECK(log_count("common_comms_registration\n") == 1U);
    CHECK(log_count("instrumentation_callback_registered\n") == 1U);
    if (!fail) {
        await_event("library_unloaded\n");
        if (owned_level) {
            const ams_mel_ir_instrumentation_metadata_event_v1 *owned;
            CALL(ams_mel_ir_instrumentation_metadata_event_view, owned_level, &owned);
            report_is(owned->report, ENABLE_ID);
        }
        if (comms_metadata) CHECK(owned_comms.command_id == UINT32_MAX && owned_comms.request_id == 0x80000000U);
    }
    CALL(ams_mel_ir_instrumentation_metadata_event_close, &owned_level);
}

static void buffer_obligations(int retry)
{
    ams_mel_ir_buffer *first = NULL, *last = NULL;
    ams_mel_ir_return_t result;
    ams_mel_ir_instrumentation_request *level = NULL;
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_channel_comms_request *comms = NULL;
    ams_mel_ir_instrumentation_result_v1 level_result;
    ams_mel_ir_return_result_v1 keep_result;
    ams_mel_ir_channel_comms_test_result_v1 comms_result;
    ams_mel_ir_buffer_info_v1 info;
    ams_mel_ir_instrumentation *const original = owner;

    CALL(ams_mel_ir_buffer_open, session, 16U, -20, &first, &result);
    CALL(ams_mel_ir_buffer_open, session, 16U, -20, &last, &result);
    CALL(ams_mel_ir_channel_register_buffer, view, first, &result);
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    comms_open();
    CALL(ams_mel_ir_channel_register_buffer, second, last, &result);
    CHECK(result == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    CALL(ams_mel_ir_instrumentation_submit_level, owner, &command, &level);
    CALL(ams_mel_ir_channel_send_keepalive, view, &keep);
    CALL(ams_mel_ir_channel_submit_comms_test, view, &comms_command, &comms);

    CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(owner == original && !log_count("instrumentation_disabled\n"));
    no_detach();
    drain_one(21U);
    (void)comms_receive(20U, 1U);
    empty(AMS_MEL_TIMEOUT);
    comms_empty(AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_instrumentation_request_wait(level, 0U, &level_result, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_return_request_wait(keep, 0U, &keep_result, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_channel_comms_request_wait(comms, 0U, &comms_result, ARGS) == AMS_MEL_TIMEOUT);

    release_request(4U);
    CALL(ams_mel_ir_instrumentation_request_wait, level, 5000U, &level_result);
    report_is(level_result.report, REPORT_ID);
    CHECK(ams_mel_ir_return_request_wait(keep, 0U, &keep_result, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_ir_channel_comms_request_wait(comms, 0U, &comms_result, ARGS) == AMS_MEL_TIMEOUT);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, keep, 5000U, &keep_result);
    CHECK(keep_result.value == AMS_MEL_IR_RETURN_SUCCESS);
    CHECK(ams_mel_ir_channel_comms_request_wait(comms, 0U, &comms_result, ARGS) == AMS_MEL_TIMEOUT);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, comms, 5000U, &comms_result);
    CHECK(comms_result.command_id == comms_command.command_id &&
          comms_result.request_id == comms_command.request_id);
    CALL(ams_mel_ir_instrumentation_request_close, &level);
    CALL(ams_mel_ir_return_request_close, &keep);
    CALL(ams_mel_ir_channel_comms_request_close, &comms);
    empty(AMS_MEL_TIMEOUT);
    comms_empty(AMS_MEL_TIMEOUT);

    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    if (retry) {
        CHECK(ams_mel_ir_channel_unregister_buffer(view, first, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(result == AMS_MEL_IR_RETURN_FAIL);
        CHECK(ams_mel_ir_buffer_get_info(first, &info, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED && owner == original);
        drain_one(22U);
        (void)comms_receive(20U, 2U);
        empty(AMS_MEL_TIMEOUT);
        comms_empty(AMS_MEL_TIMEOUT);
    }
    CALL(ams_mel_ir_channel_unregister_buffer, second, first, &result);
    CALL(ams_mel_ir_buffer_get_info, first, &info);
    CHECK(info.storage_size == 16U && info.initialized_context == -20);
    CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED && owner == original);
    CHECK(ams_mel_ir_buffer_get_info(last, &info, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(log_count("instrumentation_disabled\n") == 1U);
    no_detach();
    CALL(ams_mel_ir_channel_unregister_buffer, view, last, &result);
    CALL(ams_mel_ir_buffer_get_info, last, &info);
    CHECK(info.storage_size == 16U && info.initialized_context == -20);
    CHECK(log_count("application_register_entered\n") == 2U);
    CHECK(log_count("application_unregister_entered\n") == 2U + (unsigned)retry);
    CALL(ams_mel_ir_instrumentation_close, &owner);
    CHECK(log_count("instrumentation_disabled\n") == 1U);
    for (unsigned i = 0; i < 2U; ++i) {
        drain_one(22U);
        (void)comms_receive(20U, 2U);
    }
    empty(AMS_MEL_STREAM_STOPPED);
    comms_empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_buffer_close, &first);
    CALL(ams_mel_ir_buffer_close, &last);
}

static void combined_handoff(void)
{
    char callback[128], closing[128], path[180];
    CHECK(snprintf(callback, sizeof callback, "%s-callback", log_path) > 0);
    CHECK(snprintf(closing, sizeof closing, "%s-close", log_path) > 0);
    CHECK(!setenv("AMS_MEL_TEST_INSTRUMENTATION_CALLBACK_BARRIER", callback, 1));
    CHECK(!setenv("AMS_MEL_TEST_COMMS_BARRIER", callback, 1));
    CHECK(!setenv("AMS_MEL_TEST_INSTRUMENTATION_COMMS_STOP_BARRIER", closing, 1));
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    comms_open();
    CHECK(ams_mel_test_comms_metadata_probe(comms_metadata, 1U, pause_callback));
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_return_result_v1 result;
    CALL(ams_mel_ir_channel_send_keepalive, view, &keep);
    CALL(ams_mel_session_close, &session);
    marker(callback, "start", 1);
    marker(callback, "entered", 0);
    CHECK(!pthread_mutex_lock(&mutex));
    while (!entered) CHECK(!pthread_cond_wait(&ready, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
    pthread_t thread;
    CHECK(!pthread_create(&thread, NULL, close_thread, NULL));
    marker(closing, "entered", 0); // report stream stopped, communications not yet stopped
    empty(AMS_MEL_STREAM_STOPPED);
    comms_empty(AMS_MEL_TIMEOUT);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, keep, 5000U, &result);
    no_detach();
    marker(closing, "release", 1);
    await_event("channel_detached\n"); // InstrumentationReport payload retired here
    comms_empty(AMS_MEL_STREAM_STOPPED);
    CHECK(!log_count("library_unloaded\n"));
    CHECK(!log_count("common_comms_callback_returned\n") && !log_count("instrumentation_callback_returned\n"));
    marker(callback, "release", 1);
    CHECK(!pthread_mutex_lock(&mutex));
    released = 1;
    CHECK(!pthread_cond_broadcast(&ready));
    CHECK(!pthread_mutex_unlock(&mutex));
    CHECK(!pthread_join(thread, NULL));
    CHECK(log_count("common_comms_callback_returned\n") == 1U);
    CHECK(log_count("instrumentation_callback_returned\n") == 1U);
    counters(1U, 0U);
    ams_mel_ir_metadata_counters_v1 counts;
    CALL(ams_mel_ir_channel_comms_metadata_get_counters, comms_metadata, &counts);
    CHECK(counts.events_received == 2U && !counts.events_dropped_queue_full && counts.malformed_or_unsupported == 1U);
    empty(AMS_MEL_STREAM_STOPPED); comms_empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_return_request_close, &keep);
    const char *suffixes[] = {"start", "entered", "release"};
    for (unsigned i = 0; i < 3U; ++i) {
        CHECK(snprintf(path, sizeof path, "%s.%s", callback, suffixes[i]) > 0 && !unlink(path));
        if (i) CHECK(snprintf(path, sizeof path, "%s.%s", closing, suffixes[i]) > 0 && !unlink(path));
    }
}

static void comms_transition(void)
{
    install_hook(1, comms_duplicate);
    CALL(ams_mel_ir_instrumentation_enable, owner);
    install_hook(0, comms_duplicate);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    CHECK(!log_count("common_comms_registration\n"));
    comms_open();
    CALL(ams_mel_ir_instrumentation_close, &owner);
    comms_empty(AMS_MEL_STREAM_STOPPED);
}

static void comms_shared_failure(const char *which)
{
    const int sticky = !strcmp(which, "comms-sticky");
    CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
    comms_open();
    CALL(ams_mel_ir_instrumentation_enable, owner);
    if (sticky) {
        disable(view, AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_FAIL);
        comms_duplicate();
    }
    CHECK(ams_mel_ir_instrumentation_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK((owner == NULL) == sticky);
    if (sticky) {
        drain_one(ENABLE_ID);
        (void)comms_receive(UINT32_MAX, 0x80000000U);
        CHECK(log_count("instrumentation_disabled\n") == 1U);
    }
    empty(AMS_MEL_PROVIDER_FAILED); comms_empty(AMS_MEL_PROVIDER_FAILED);
    if (!sticky) {
        CALL(ams_mel_ir_instrumentation_close, &owner);
        empty(AMS_MEL_PROVIDER_FAILED); comms_empty(AMS_MEL_PROVIDER_FAILED);
    }
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const char *which = argv[1];
    const int fd = mkstemp(log_path);
    CHECK(fd >= 0 && !close(fd));
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1));
    char scenario[96];
    if (!strcmp(which, "buffer-obligations"))
        CHECK(snprintf(scenario, sizeof scenario, "registration020-instrumentation-complete") > 0);
    else if (!strcmp(which, "buffer-unregister-retry"))
        CHECK(snprintf(scenario, sizeof scenario, "registration020-unregister-fail-metadata") > 0);
    else if (!strncmp(which, "comms-", 6)) {
        const char *name = which + 6;
        if (!strncmp(name, "close-", 6)) name = "pending";
        if (!strcmp(name, "detach-fail")) CHECK(snprintf(scenario, sizeof scenario, "common-meta-%s", name) > 0);
        else CHECK(snprintf(scenario, sizeof scenario, "common-meta-instrumentation-%s", name) > 0);
    } else CHECK(snprintf(scenario, sizeof scenario, "instr-disable035-%s",
                          !strcmp(which, "deferred-sticky") ? "fail" : which) > 0);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    ams_mel_ir_instrumentation_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_INSTRUMENTATION;
    CALL(ams_mel_ir_instrumentation_open, session, &config, &owner);
    CALL(ams_mel_ir_channel_from_instrumentation, owner, &view);
    CALL(ams_mel_ir_channel_from_instrumentation, owner, &second);
    disable(view, AMS_MEL_OK, UINT32_MAX);
    disable(second, AMS_MEL_OK, UINT32_MAX);
    CHECK(!log_count("instrumentation_enabled\n") && !log_count("instrumentation_disabled\n"));

    const struct { const char *name; ams_mel_status_t status; ams_mel_ir_return_t returned; }
        failures[] = {
            {"fail", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_FAIL},
            {"refuse", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_NOT_SUPPORTED},
            {"not-implemented", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED},
            {"bad-pointer", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_BAD_POINTER},
            {"unknown", AMS_MEL_PROVIDER_FAILED, 77U},
            {"throw-before", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
            {"throw-after", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
            {"enable-throw-before", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
            {"enable-throw-after", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
        };
    if (!strncmp(which, "buffer-", 7)) buffer_obligations(!strcmp(which, "buffer-unregister-retry"));
    else if (!strcmp(which, "comms-handoff")) combined_handoff();
    else if (!strcmp(which, "comms-transient")) comms_transition();
    else if (!strcmp(which, "comms-sticky") || !strcmp(which, "comms-detach-fail")) comms_shared_failure(which);
    else if (!strcmp(which, "comms-report-fail")) {
        CHECK(ams_mel_ir_instrumentation_metadata_open(owner, 4U, &metadata, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(!metadata);
        comms_open();
        CALL(ams_mel_ir_instrumentation_close, &owner);
        comms_empty(AMS_MEL_STREAM_STOPPED);
    } else if (!strncmp(which, "comms-", 6)) combined_streams(which);
    else if (!strcmp(which, "never")) {
        CALL(ams_mel_ir_instrumentation_close, &owner);
        CHECK(!log_count("instrumentation_disabled\n"));
    } else if (!strcmp(which, "cycles")) cycles();
    else if (!strcmp(which, "requests")) independent_requests();
    else if (!strcmp(which, "handoff")) close_handoff();
    else if (!strcmp(which, "deferred-sticky")) deferred_sticky_failure();
    else if (!strcmp(which, "metadata-late")) {
        CALL(ams_mel_ir_instrumentation_enable, owner);
        disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
        CALL(ams_mel_ir_instrumentation_metadata_open, owner, 4U, &metadata);
        empty(AMS_MEL_TIMEOUT);
        CALL(ams_mel_ir_instrumentation_enable, owner);
        disable(second, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
        ams_mel_ir_instrumentation_metadata *duplicate = NULL;
        CHECK(ams_mel_ir_instrumentation_metadata_open(owner, 4U, &duplicate, ARGS) == AMS_MEL_INVALID_ARGUMENT);
        CHECK(!duplicate);
        CALL(ams_mel_ir_instrumentation_close, &owner);
        drain_one(ENABLE_ID); drain_one(DISABLE_ID);
        empty(AMS_MEL_STREAM_STOPPED);
        CHECK(log_count("instrumentation_disabled\n") == 2U);
    } else if (!strcmp(which, "reentry") || strstr(which, "-close") || !strncmp(which, "concurrent-", 11))
        inflight(which);
    else if (strstr(which, "detach") || !strcmp(which, "close-retry")) detach_cases(which);
    else {
        size_t i = 0;
        while (i < sizeof failures / sizeof failures[0] && strcmp(which, failures[i].name)) ++i;
        CHECK(i < sizeof failures / sizeof failures[0]);
        failure_cases(which, failures[i].status, failures[i].returned);
    }
    CHECK(!owner);
    CALL(ams_mel_session_close, &session);
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_channel_close, &second);
    disable(second, AMS_MEL_INVALID_ARGUMENT, UINT32_MAX);
    CALL(ams_mel_ir_instrumentation_metadata_close, &metadata);
    CALL(ams_mel_ir_channel_comms_metadata_close, &comms_metadata);
    if (strcmp(which, "deferred-detach") && strcmp(which, "comms-deferred-detach")) {
        await_event("library_unloaded\n");
        CHECK(log_count("library_unloaded\n") == 1U);
        CHECK(log_count("channel_detached\n") == 1U);
        CHECK(log_count("instrumentation_channel_destroyed\n") == 1U);
    } else no_detach();
    CHECK(!unlink(log_path));
    return 0;
}
