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

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)
_Static_assert(sizeof(ams_mel_ir_los3d_v1) == 152 && _Alignof(ams_mel_ir_los3d_v1) == 8, "layout");
_Static_assert(offsetof(ams_mel_ir_los3d_v1, azimuth) == 88, "pair");
_Static_assert(offsetof(ams_mel_ir_los3d_v1, reference_frame) == 144, "frame");

static int stacked;
static ams_mel_session *session;
static ams_mel_ir_stream *image;
static ams_mel_ir_stacked *stack;
static ams_mel_ir_los3d *queue;
static char diagnostic[160];
static uint32_t result;

static void attach(const char *mode)
{
    char scenario[100];
    snprintf(scenario, sizeof scenario, "%slos45-%s", !strcmp(mode, "buffer") ?
             "registration020-" : stacked ? "stacked-" : "", mode);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    if (stacked) {
        ams_mel_ir_stacked_config_v1 config = {0};
        config.channel_type = AMS_MEL_IR_CHANNEL_STACKED_IMAGE;
        CALL(ams_mel_ir_stacked_open, session, &config, &stack);
    } else {
        ams_mel_ir_image_control_config_v1 config = {0};
        config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
        CALL(ams_mel_ir_image_control_open, session, &config, &image);
    }
}

static ams_mel_status_t close_channel(void)
{
    return stacked ? ams_mel_ir_stacked_close(&stack, ARGS) : ams_mel_ir_stream_close(&image, ARGS);
}

static ams_mel_status_t open_queue(size_t depth, ams_mel_ir_los3d **output)
{
    result = UINT32_MAX;
    return stacked ? ams_mel_ir_stacked_los3d_open(stack, depth, output, &result,
                                                  diagnostic, sizeof diagnostic, NULL) :
                     ams_mel_ir_image_los3d_open(image, depth, output, &result,
                                                diagnostic, sizeof diagnostic, NULL);
}

static void verify(ams_mel_ir_los3d_v1 v, uint32_t frame)
{
    CHECK(v.timestamp_ns == -INT64_C(9007199254740993) && v.reference_frame == frame);
    CHECK(v.slant_range == 1.0000000000000002 && v.slant_range_error == -2.5);
    CHECK(v.slant_range_rate == 3.25 && v.slant_range_rate_error == -4.75);
    CHECK(v.rv_rv == 5 && v.rv_rh == -6 && v.rh_rh == 7);
    CHECK(v.ps_rv == -8 && v.ps_rh == 9 && v.ps_ps == -10);
    CHECK(v.azimuth == 11 && v.elevation == -12);
    CHECK(v.azimuth_uncertainty == 13 && v.elevation_uncertainty == -14);
    CHECK(v.latitude == 15 && v.longitude == -16 && v.altitude == 17.125);
}

static void empty(ams_mel_status_t expected)
{
    ams_mel_ir_los3d_v1 value = {.timestamp_ns = 42};
    CHECK(ams_mel_ir_los3d_receive(queue, 1, &value, ARGS) == expected && value.timestamp_ns == 42);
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
    CHECK(!setenv("AMS_MEL_TEST_LOS3D_ALLOCATION", "1", 1));
    CHECK(open_queue(3, &queue) == AMS_MEL_INTERNAL_ERROR && !queue);
    CHECK(!unsetenv("AMS_MEL_TEST_LOS3D_ALLOCATION"));
    CHECK(!setenv("AMS_MEL_TEST_LOS3D_COPY", "1", 1));
    CHECK(open_queue(3, &queue) == AMS_MEL_OK);
    CHECK(!unsetenv("AMS_MEL_TEST_LOS3D_COPY"));
    empty(AMS_MEL_PROVIDER_FAILED);
    CALL(ams_mel_ir_los3d_close, &queue);
    CHECK(open_queue(3, &queue) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(close_channel() == AMS_MEL_OK);
    CALL(ams_mel_session_close, &session);

    attach("buffer");
    ams_mel_ir_channel *view = NULL;
    if (stacked) CALL(ams_mel_ir_channel_from_stacked, stack, &view);
    else CALL(ams_mel_ir_channel_from_stream, image, &view);
    ams_mel_ir_buffer *buffer = NULL;
    CALL(ams_mel_ir_buffer_open, session, 16, -20, &buffer, &result);
    CALL(ams_mel_ir_channel_register_buffer, view, buffer, &result);
    ams_mel_ir_channel_comms_metadata *comms = NULL;
    CALL(ams_mel_ir_channel_comms_metadata_open, view, 1, &comms, &result);
    CHECK(open_queue(3, &queue) == AMS_MEL_OK && result == 0);
    ams_mel_ir_los3d *other = NULL;
    CHECK(open_queue(1, &other) == AMS_MEL_INVALID_ARGUMENT && !other);
    CHECK(close_channel() == AMS_MEL_PROVIDER_FAILED);
    ams_mel_ir_channel_comms_test_report_v1 report;
    CALL(ams_mel_ir_channel_comms_metadata_receive, comms, 0, &report);
    CHECK(report.command_id == 0xabcdef01U);
    CALL(ams_mel_ir_channel_comms_metadata_close, &comms);
    ams_mel_ir_metadata_counters_v1 counts;
    CALL(ams_mel_ir_los3d_get_counters, queue, &counts);
    CHECK(counts.events_received == 6 && counts.events_dropped_queue_full == 1 &&
          counts.malformed_or_unsupported == 2);
    ams_mel_ir_los3d_v1 saved[3];
    for (unsigned i = 0; i < 3; ++i) CALL(ams_mel_ir_los3d_receive, queue, 0, &saved[i]);
    empty(AMS_MEL_TIMEOUT);
    for (unsigned i = 0; i < 2; ++i) {
        if (stacked) CALL(ams_mel_ir_stacked_enable, stack);
        else CALL(ams_mel_ir_stream_start, image);
        CALL(ams_mel_ir_channel_disable, view, &result);
        ams_mel_ir_los3d_v1 fresh;
        CALL(ams_mel_ir_los3d_receive, queue, 0, &fresh);
        verify(fresh, i + 1);
        empty(AMS_MEL_TIMEOUT);
    }
    CALL(ams_mel_ir_channel_unregister_buffer, view, buffer, &result);
    CALL(ams_mel_ir_buffer_close, &buffer);
    CALL(ams_mel_ir_channel_close, &view);
    CHECK(close_channel() == AMS_MEL_OK);
    CALL(ams_mel_session_close, &session);
    empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_los3d_close, &queue);
    CALL(ams_mel_ir_los3d_close, &queue);
    CHECK(!dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD));
    for (unsigned i = 0; i < 3; ++i) verify(saved[i], i);
}

extern void ams_mel_test_los3d_probe(void (*hook)(unsigned));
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
    ams_mel_ir_los3d *other = NULL;
    CHECK(open_queue(1, &other) == AMS_MEL_INVALID_ARGUMENT && !other);
    CHECK(close_channel() == AMS_MEL_OK && !stack && !image && !queue);
    CALL(ams_mel_session_close, &session);
    pthread_t observer;
    CHECK(!pthread_create(&observer, NULL, poll_shutdown, NULL));
    CHECK(!pthread_join(observer, NULL));
}

static void lifecycle(const char *mode)
{
    attach(mode);
    void *lib = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(lib);
    ams_mel_ir_los3d_v1 value;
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
        void *symbol = dlsym(lib, "mock_emit_los3d");
        CHECK(symbol && sizeof emit == sizeof symbol);
        memcpy(&emit, &symbol, sizeof emit);
        CHECK(!dlclose(lib));
        CHECK(open_queue(2, &queue) == AMS_MEL_OK);
        if (refusal) CALL(ams_mel_session_close, &session);
        ams_mel_test_los3d_probe(probe);
        pthread_t producer, closer;
        CHECK(!pthread_create(&producer, NULL, deliver, NULL));
        await(&parked);
        CHECK(!pthread_create(&closer, NULL, terminate, NULL));
        if (refusal) {
            await(&returned);
            CHECK(status == AMS_MEL_PROVIDER_FAILED && (image || stack));
            CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
            CALL(ams_mel_ir_los3d_receive, queue, 0, &value);
            verify(value, 0);
            empty(AMS_MEL_PROVIDER_FAILED);
        } else {
            await(&waiting);
            CHECK(!atomic_load(&returned));
        }
        atomic_store(&released, 1);
        CHECK(!pthread_join(producer, NULL) && !pthread_join(closer, NULL));
        ams_mel_test_los3d_probe(NULL);
        if (refusal) {
            empty(AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
            CHECK(close_channel() == (stacked ? AMS_MEL_OK : AMS_MEL_PROVIDER_FAILED));
            CHECK(!image && !stack);
            CALL(ams_mel_shutdown, 10000);
            empty(AMS_MEL_PROVIDER_FAILED);
            CALL(ams_mel_ir_los3d_close, &queue);
            return;
        }
        CHECK(status == AMS_MEL_OK);
        CALL(ams_mel_session_close, &session);
    }
    CALL(ams_mel_shutdown, 10000);
    CHECK(!dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD));
    CALL(ams_mel_ir_los3d_receive, queue, 0, &value);
    verify(value, 0);
    if (park_at) {
        CALL(ams_mel_ir_los3d_receive, queue, 0, &value);
        CHECK(value.reference_frame == AMS_MEL_IR_LOS3D_NED);
    }
    empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_los3d_close, &queue);
}

int main(int argc, char **argv)
{
    CHECK(argc == 3);
    stacked = !strcmp(argv[1], "stacked");
    if (!strcmp(argv[2], "contract")) contract();
    else lifecycle(argv[2]);
    CALL(ams_mel_shutdown, 10000);
    return 0;
}
