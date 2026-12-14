#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)
_Static_assert(sizeof(ams_mel_ir_lf_status_v1) == 32 && _Alignof(ams_mel_ir_lf_status_v1) == 8, "layout");
_Static_assert(offsetof(ams_mel_ir_lf_status_v1, lf_id) == 16, "id");
_Static_assert(offsetof(ams_mel_ir_lf_status_v1, status) == 20, "status");
_Static_assert(offsetof(ams_mel_ir_lf_status_v1, fault) == 24, "fault");

static ams_mel_session *session;
static ams_mel_ir_health *health;
static ams_mel_ir_lf_status_metadata *queue;
static char diagnostic[160];
static uint32_t result;

static void attach(const char *mode)
{
    char scenario[100];
    snprintf(scenario, sizeof scenario, "%slf46-%s", !strcmp(mode, "buffer") ? "registration020-" : "", mode);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    ams_mel_ir_health_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS;
    CALL(ams_mel_ir_health_open, session, &config, &health);
}

static ams_mel_status_t close_channel(void)
{ return ams_mel_ir_health_close(&health, ARGS); }

static ams_mel_status_t open_queue(size_t depth, ams_mel_ir_lf_status_metadata **output)
{
    result = UINT32_MAX;
    return ams_mel_ir_health_lf_status_open(health, depth, output, &result,
                                            diagnostic, sizeof diagnostic, NULL);
}

static void verify(ams_mel_ir_lf_status_event *event, unsigned index)
{
    const ams_mel_ir_lf_status_v1 *v = NULL;
    CALL(ams_mel_ir_lf_status_event_view, event, &v);
    CHECK(v && v->lf_id == (index == 1 ? UINT32_MAX : index));
    CHECK(v->status == index % 3 && v->fault == (index + 2) % 4);
    ams_mel_string_view_v1 id = v->aperture_config_id;
    if (!index) CHECK(id.size == 3 && !memcmp(id.data, "A\0B", 3));
    if (index == 1) CHECK(!id.size && !id.data);
    if (index == 2) {
        CHECK(id.size == 8192);
        for (size_t i = 0; i < id.size; ++i) CHECK(id.data[i] == 'z');
    }
    if (index == 3) CHECK(id.size == 5 && !memcmp(id.data, "scope", 5));
    CALL(ams_mel_ir_lf_status_event_close, &event);
    CALL(ams_mel_ir_lf_status_event_close, &event);
}

static ams_mel_ir_lf_status_event *take(void)
{
    ams_mel_ir_lf_status_event *value = NULL;
    CALL(ams_mel_ir_lf_status_receive, queue, 0, &value);
    CHECK(value);
    return value;
}

static void empty(ams_mel_status_t expected)
{
    ams_mel_ir_lf_status_event *value = NULL;
    CHECK(ams_mel_ir_lf_status_receive(queue, 0, &value, ARGS) == expected && !value);
}

static void refuse(const char *mode, ams_mel_status_t expected, uint32_t code)
{
    attach(mode);
    CHECK(open_queue(2, &queue) == expected && !queue && result == code);
    if (expected == AMS_MEL_PROVIDER_FAILED) {
        char text[40];
        snprintf(text, sizeof text, "Return=%lu", (unsigned long)code);
        CHECK(strstr(diagnostic, text));
    }
    if (expected != AMS_MEL_INITIALIZATION_FAILED)
        CHECK(open_queue(2, &queue) == AMS_MEL_INVALID_ARGUMENT && !queue);
    CHECK(close_channel() == AMS_MEL_OK);
    CALL(ams_mel_session_close, &session);
}

static void contract(void)
{
    refuse("absent", AMS_MEL_INITIALIZATION_FAILED, UINT32_MAX);
    refuse("fail", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_FAIL);
    refuse("unsupported", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_NOT_SUPPORTED);
    refuse("unknown", AMS_MEL_PROVIDER_FAILED, 77);
    refuse("throw", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX);
    attach("rich");
    CHECK(open_queue(0, &queue) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(open_queue(SIZE_MAX, &queue) == AMS_MEL_INTERNAL_ERROR && !queue);
    CHECK(!setenv("AMS_MEL_TEST_LF_ALLOCATION", "1", 1));
    CHECK(open_queue(2, &queue) == AMS_MEL_INTERNAL_ERROR && !queue);
    CHECK(!unsetenv("AMS_MEL_TEST_LF_ALLOCATION"));
    CHECK(!setenv("AMS_MEL_TEST_LF_COPY", "1", 1));
    CHECK(open_queue(2, &queue) == AMS_MEL_OK);
    CHECK(!unsetenv("AMS_MEL_TEST_LF_COPY"));
    empty(AMS_MEL_PROVIDER_FAILED);
    CALL(ams_mel_ir_lf_status_close, &queue);
    CHECK(close_channel() == AMS_MEL_OK);
    CALL(ams_mel_session_close, &session);

    attach("buffer");
    ams_mel_ir_health *second = NULL;
    ams_mel_ir_health_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS;
    CALL(ams_mel_ir_health_open, session, &config, &second);
    ams_mel_ir_lf_status_metadata *other = NULL;
    CALL(ams_mel_ir_health_enable, second);
    CALL(ams_mel_ir_health_lf_status_open, second, 4, &other, NULL);
    CHECK(open_queue(3, &queue) == AMS_MEL_OK && result == 0);
    ams_mel_ir_channel *view = NULL;
    CALL(ams_mel_ir_channel_from_health, health, &view);
    ams_mel_ir_buffer *buffer = NULL;
    CALL(ams_mel_ir_buffer_open, session, 16, -20, &buffer, &result);
    CALL(ams_mel_ir_channel_register_buffer, view, buffer, &result);
    ams_mel_ir_channel_comms_metadata *comms = NULL;
    CALL(ams_mel_ir_channel_comms_metadata_open, view, 1, &comms, &result);
    ams_mel_ir_health_metadata *base = NULL;
    CALL(ams_mel_ir_health_metadata_open, health, 16, &base);
    ams_mel_ir_nuc_metadata *nuc = NULL;
    CALL(ams_mel_ir_health_nuc_open, health, 8, &nuc, &result);
    CHECK(close_channel() == AMS_MEL_PROVIDER_FAILED && health);
    ams_mel_ir_channel_comms_test_report_v1 report;
    CALL(ams_mel_ir_channel_comms_metadata_receive, comms, 0, &report);
    CHECK(report.command_id == 0xabcdef01U);
    ams_mel_ir_health_metadata_event *original = NULL;
    CALL(ams_mel_ir_health_metadata_receive, base, 0, &original);
    CALL(ams_mel_ir_health_metadata_event_close, &original);
    ams_mel_ir_nuc_event *temperature = NULL;
    CALL(ams_mel_ir_nuc_receive, nuc, 0, &temperature);
    CALL(ams_mel_ir_nuc_event_close, &temperature);
    CALL(ams_mel_ir_channel_comms_metadata_close, &comms);
    CALL(ams_mel_ir_health_metadata_close, &base);
    CALL(ams_mel_ir_nuc_close, &nuc);
    ams_mel_ir_metadata_counters_v1 counts;
    CALL(ams_mel_ir_lf_status_get_counters, queue, &counts);
    CHECK(counts.events_received == 7 && counts.events_dropped_queue_full == 1 &&
          counts.malformed_or_unsupported == 3);
    ams_mel_ir_lf_status_event *saved[3];
    for (unsigned i = 0; i < 3; ++i) saved[i] = take();
    empty(AMS_MEL_TIMEOUT);
    for (unsigned i = 1; i <= 2; ++i) {
        CALL(ams_mel_ir_health_enable, health);
        CALL(ams_mel_ir_channel_disable, view, &result);
        verify(take(), i);
    }
    CALL(ams_mel_ir_channel_unregister_buffer, view, buffer, &result);
    CALL(ams_mel_ir_buffer_close, &buffer);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_lf_status_close, &queue);
    CHECK(open_queue(1, &queue) == AMS_MEL_INVALID_ARGUMENT && !queue);
    CHECK(close_channel() == AMS_MEL_OK);
    CALL(ams_mel_ir_health_close, &second);
    CALL(ams_mel_session_close, &session);
    CALL(ams_mel_shutdown, 10000);
    CHECK(!dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD));
    for (unsigned i = 0; i < 3; ++i) verify(saved[i], i);
    queue = other;
    for (unsigned i = 0; i < 4; ++i) verify(take(), i);
    empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_lf_status_close, &queue);
    CALL(ams_mel_ir_lf_status_close, &queue);
}

extern void ams_mel_test_lf_status_probe(void (*hook)(unsigned));
static atomic_int parked, released, waiting, returned;
static unsigned park_at;
static void (*emit)(void);
static ams_mel_status_t status;

static void await(atomic_int *flag)
{
    struct timespec start, now;
    CHECK(!clock_gettime(CLOCK_MONOTONIC, &start));
    while (!atomic_load(flag)) {
        CHECK(!clock_gettime(CLOCK_MONOTONIC, &now) && now.tv_sec - start.tv_sec < 10);
        sched_yield();
    }
}

static void probe(unsigned point)
{
    if (point == park_at && !atomic_exchange(&parked, 1)) {
        await(&released);
    } else if (point == 3 - park_at) atomic_store(&waiting, 1);
}

static void *deliver(void *unused)
{
    (void)unused;
    emit();
    return NULL;
}

static void *terminate(void *unused)
{
    (void)unused;
    status = close_channel();
    atomic_store(&returned, 1);
    return NULL;
}

static void *poll_shutdown(void *unused)
{
    (void)unused;
    CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
    return NULL;
}

static void reenter(void)
{
    ams_mel_ir_lf_status_metadata *other = NULL;
    CHECK(open_queue(1, &other) == AMS_MEL_INVALID_ARGUMENT && !other);
    CHECK(close_channel() == AMS_MEL_OK && !health && !queue);
    CALL(ams_mel_session_close, &session);
    pthread_t observer;
    CHECK(!pthread_create(&observer, NULL, poll_shutdown, NULL));
    CHECK(!pthread_join(observer, NULL));
}

static int logged(const char *path, const char *event)
{
    FILE *log = fopen(path, "r");
    CHECK(log);
    char line[128];
    int found = 0;
    while (fgets(line, sizeof line, log)) if (strstr(line, event)) found = 1;
    CHECK(!fclose(log));
    return found;
}

static void lifecycle(const char *mode)
{
    char log[] = "/tmp/lf_status_XXXXXX";
    int fd = mkstemp(log);
    CHECK(fd >= 0 && !close(fd) && !setenv("AMS_MEL_TEST_LIFETIME_LOG", log, 1));
    attach(mode);
    void *lib = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(lib);
    if (!strcmp(mode, "reentry")) {
        void (*install)(void (*)(void));
        void *symbol = dlsym(lib, "mock_registration_reentry");
        CHECK(symbol && sizeof install == sizeof symbol);
        memcpy(&install, &symbol, sizeof install);
        install(reenter);
        CHECK(!dlclose(lib));
        CHECK(open_queue(2, &queue) == AMS_MEL_OK && queue);
    } else {
        const int refusal = !strcmp(mode, "refusal");
        park_at = !strcmp(mode, "copy") ? 1U : 0U;
        void *symbol = dlsym(lib, "mock_emit_lf");
        CHECK(symbol && sizeof emit == sizeof symbol);
        memcpy(&emit, &symbol, sizeof emit);
        CHECK(!dlclose(lib));
        CALL(ams_mel_ir_health_enable, health);
        CHECK(open_queue(2, &queue) == AMS_MEL_OK);
        if (refusal) CALL(ams_mel_session_close, &session);
        ams_mel_test_lf_status_probe(probe);
        pthread_t producer, closer;
        CHECK(!pthread_create(&producer, NULL, deliver, NULL));
        await(&parked);
        CHECK(!pthread_create(&closer, NULL, terminate, NULL));
        if (refusal) {
            await(&returned);
            CHECK(status == AMS_MEL_PROVIDER_FAILED && health);
            CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
            verify(take(), 0);
            empty(AMS_MEL_PROVIDER_FAILED);
        } else {
            await(&waiting);
            CHECK(!atomic_load(&returned));
            // Admitted payloads fence Disable and detach. A mere entry fences
            // only Session retirement, after successful channel destruction.
            CHECK(logged(log, "health_disabled") == !park_at);
            CHECK(logged(log, "channel_detached") == !park_at);
            CHECK(logged(log, "health_channel_destroyed") == !park_at);
        }
        atomic_store(&released, 1);
        CHECK(!pthread_join(producer, NULL) && !pthread_join(closer, NULL));
        ams_mel_test_lf_status_probe(NULL);
        CHECK(logged(log, "health_disabled"));
        CHECK(logged(log, "channel_detached") == !refusal);
        if (refusal) {
            empty(AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
            CHECK(close_channel() == AMS_MEL_OK);
            CHECK(!health);
            CALL(ams_mel_shutdown, 10000);
            empty(AMS_MEL_PROVIDER_FAILED);
            CALL(ams_mel_ir_lf_status_close, &queue);
            CHECK(!unlink(log));
            return;
        }
        CHECK(status == AMS_MEL_OK);
        CALL(ams_mel_session_close, &session);
    }
    CALL(ams_mel_shutdown, 10000);
    CHECK(!dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD));
    verify(take(), 0);
    if (park_at) {
        ams_mel_ir_lf_status_event *event = take();
        const ams_mel_ir_lf_status_v1 *v = NULL;
        CALL(ams_mel_ir_lf_status_event_view, event, &v);
        CHECK(v->aperture_config_id.size == 8192 && v->aperture_config_id.data[8191] == 'z');
        CALL(ams_mel_ir_lf_status_event_close, &event);
    }
    empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_lf_status_close, &queue);
    CHECK(!unlink(log));
}

static void deferred(void)
{
    attach("deferred");
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_return_request *request = NULL;
    CALL(ams_mel_ir_channel_from_health, health, &view);
    CHECK(open_queue(1, &queue) == AMS_MEL_OK);
    CALL(ams_mel_ir_channel_send_keepalive, view, &request);
    CALL(ams_mel_ir_channel_close, &view);
    CHECK(close_channel() == AMS_MEL_OK && !health);
    CALL(ams_mel_session_close, &session);
    verify(take(), 0);
    empty(AMS_MEL_STREAM_STOPPED);
    ams_mel_ir_return_result_v1 reply;
    CHECK(ams_mel_ir_return_request_wait(request, 0, &reply, ARGS) == AMS_MEL_TIMEOUT);
    CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
    void *lib = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(lib);
    int (*release)(unsigned, unsigned);
    void *symbol = dlsym(lib, "mock_completion_release_family");
    CHECK(symbol && sizeof release == sizeof symbol);
    memcpy(&release, &symbol, sizeof release);
    CHECK(release(1, 1));
    CHECK(!dlclose(lib));
    CALL(ams_mel_ir_return_request_wait, request, 10000, &reply);
    CHECK(reply.value == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_return_request_close, &request);
    CALL(ams_mel_shutdown, 10000);
    CALL(ams_mel_ir_lf_status_close, &queue);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    if (!strcmp(argv[1], "contract")) contract();
    else if (!strcmp(argv[1], "deferred")) deferred();
    else lifecycle(argv[1]);
    return 0;
}
