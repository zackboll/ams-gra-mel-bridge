#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)

static ams_mel_session *session;
static ams_mel_ir_stream *stream;
static ams_mel_ir_channel *view, *other;
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t signal = PTHREAD_COND_INITIALIZER;
static bool entered, resume;
static char log_path[] = "/tmp/ams-disable-image-XXXXXX";
static ams_mel_ir_detach_observation *detach_ticket;

static unsigned count(const char *event)
{
    FILE *file = fopen(log_path, "r");
    char line[256];
    unsigned n = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file)) if (!strcmp(line, event)) ++n;
    CHECK(!fclose(file));
    return n;
}

static void disable(const ams_mel_ir_channel *target, ams_mel_status_t status, ams_mel_ir_return_t value)
{
    ams_mel_ir_return_t actual = 0;
    CHECK(ams_mel_ir_channel_disable(target, &actual, ARGS) == status);
    CHECK(actual == value);
}

static void reject(void)
{
    disable(other, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
}

static void reenter(void)
{
    reject();
    CHECK(ams_mel_ir_stream_start(stream, ARGS) == AMS_MEL_PROVIDER_FAILED);
    ams_mel_ir_return_request *request = NULL;
    CHECK(ams_mel_ir_channel_send_keepalive(other, &request, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!request);
}

static void close_reentry(void)
{
    reenter();
    CALL(ams_mel_ir_stream_close, &stream);
    CHECK(!stream);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_session_close, &session);
    CHECK(count("channel_detached\n") == 0);
}

static void close_result_reentry(void)
{
    reenter();
    ams_mel_ir_detach_result_v1 result;
    CHECK(ams_mel_ir_stream_close_with_result_v1(&stream, &result, &detach_ticket) == AMS_MEL_OK);
    CHECK(!stream && detach_ticket && result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED);
    CHECK(result.detach_state == AMS_MEL_IR_DETACH_PENDING &&
          result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_session_close, &session);
    CHECK(count("channel_detached\n") == 0);
}

static void stop_result_reentry(void)
{
    reenter();
    ams_mel_ir_detach_result_v1 result;
    CHECK(ams_mel_ir_stream_stop_with_result_v1(stream, &result, &detach_ticket) == AMS_MEL_OK);
    CHECK(stream && detach_ticket && result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_RETAINED);
    CHECK(result.detach_state == AMS_MEL_IR_DETACH_PENDING &&
          result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING);
    CHECK(count("channel_detached\n") == 0);
}

static void barrier(void)
{
    CHECK(!pthread_mutex_lock(&mutex));
    entered = true;
    CHECK(!pthread_cond_broadcast(&signal));
    while (!resume) CHECK(!pthread_cond_wait(&signal, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}

static void *disable_thread(void *unused)
{
    (void)unused;
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    return NULL;
}

static ams_mel_ir_frame_snapshot *receive(unsigned id)
{
    ams_mel_ir_frame_snapshot *frame = NULL;
    const ams_mel_ir_frame_snapshot_v1 *data = NULL;
    CALL(ams_mel_ir_stream_receive_snapshot, stream, 0, &frame);
    CALL(ams_mel_ir_frame_snapshot_view, frame, &data);
    CHECK(data && data->frame_id == id && data->pixels.size == 12);
    CHECK(data->pixels.data[0] == id * 16U);
    return frame;
}

static void empty(ams_mel_status_t status)
{
    ams_mel_ir_frame_snapshot *frame = NULL;
    CHECK(ams_mel_ir_stream_receive_snapshot(stream, 0, &frame, ARGS) == status);
    CHECK(!frame);
}

static void read_report(ams_mel_ir_image_metadata *metadata)
{
    ams_mel_ir_image_metadata_event *event = NULL;
    const ams_mel_ir_image_metadata_event_v1 *data = NULL;
    CALL(ams_mel_ir_image_metadata_receive, metadata, 0, &event);
    CALL(ams_mel_ir_image_metadata_event_view, event, &data);
    CHECK(data && data->kind == AMS_MEL_IR_IMAGE_METADATA_BAD_PIXEL_LIST);
    CALL(ams_mel_ir_image_metadata_event_close, &event);
}

static void cycles(void)
{
    ams_mel_ir_image_metadata *metadata = NULL;
    CALL(ams_mel_ir_image_metadata_open, stream, 8, &metadata);
    reject();
    for (unsigned cycle = 0; cycle < 4U; ++cycle) {
        const unsigned id = 2U * cycle + 1U;
        CALL(ams_mel_ir_stream_start, stream);
        ams_mel_ir_frame_snapshot *frame = cycle == 0 ? receive(id) : NULL;
        disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
        CHECK(count("buffer_released\n") == 2U * cycle + 1U);
        CHECK(count("channel_detached\n") == 0);
        reject();
        read_report(metadata);
        if (!frame) frame = receive(id); // queued frame survives Disable
        const ams_mel_ir_frame_snapshot_v1 *data = NULL;
        CALL(ams_mel_ir_frame_snapshot_view, frame, &data);
        CHECK(data->pixels.data[0] == id * 16U && data->pixels.data[11] == id * 16U + 11U);
        CALL(ams_mel_ir_frame_snapshot_close, &frame);
        empty(AMS_MEL_TIMEOUT); // delivery during provider Disable was returned, not queued
    }
    CHECK(count("channel_attached\n") == 1 && count("buffer_registered\n") == 3);
    CHECK(count("channel_enabled\n") == 4 && count("channel_disabled\n") == 4);
    CHECK(count("bad_pixel_registration_attempted\n") == 1);
    CALL(ams_mel_ir_stream_stop, stream);
    CHECK(ams_mel_ir_stream_start(stream, ARGS) == AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_image_metadata_close, &metadata);
    CALL(ams_mel_ir_stream_close, &stream);
    CHECK(count("channel_disabled\n") == 4);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const char *which = argv[1];
    const bool retained = !strcmp(which, "deferred-detach");
    const int fd = mkstemp(log_path);
    CHECK(fd >= 0 && !close(fd));
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1));
    char scenario[96];
    CHECK(snprintf(scenario, sizeof scenario, "image-disable041-%s", which) > 0);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    ams_mel_ir_stream_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
    config.buffer_count = 3;
    config.buffer_size = 64;
    config.queue_capacity = 4;

    if (!strcmp(which, "wrong-concrete")) {
        CHECK(ams_mel_ir_stream_open(session, &config, &stream, ARGS) == AMS_MEL_INITIALIZATION_FAILED);
        CHECK(!stream);
        CHECK(ams_mel_ir_channel_from_stream(stream, &view, ARGS) == AMS_MEL_INVALID_ARGUMENT);
        CHECK(!view);
        CHECK(count("channel_disabled\n") == 0 && count("channel_detached\n") == 1);
        CALL(ams_mel_session_close, &session);
        CHECK(count("library_unloaded\n") == 1);
        CHECK(!unlink(log_path));
        return 0;
    }

    CALL(ams_mel_ir_stream_open, session, &config, &stream);
    CALL(ams_mel_ir_channel_from_stream, stream, &view);
    CALL(ams_mel_ir_channel_from_stream, stream, &other);
    disable(NULL, AMS_MEL_INVALID_ARGUMENT, UINT32_MAX);
    CHECK(ams_mel_ir_channel_disable(view, NULL, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    reject();

    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL);
    CHECK(pin);
    void (*install)(void (*)(void));
    void (*install_start)(void (*)(void));
    void (*callback_gate)(bool);
    void *symbol = dlsym(pin, "mock_disable_reentry"); CHECK(symbol); memcpy(&install, &symbol, sizeof install);
    symbol = dlsym(pin, "mock_enable_reentry"); CHECK(symbol); memcpy(&install_start, &symbol, sizeof install_start);
    symbol = dlsym(pin, "mock_image_disable_callback_gate"); CHECK(symbol); memcpy(&callback_gate, &symbol, sizeof callback_gate);
    // No test-side DSO pin can obscure unload or retention by the facade.
    CHECK(!dlclose(pin));

    if (!strcmp(which, "cycles")) {
        cycles();
    } else if (!strcmp(which, "start-close")) {
        install_start(close_reentry);
        CHECK(ams_mel_ir_stream_start(stream, ARGS) == AMS_MEL_STREAM_STOPPED);
        CHECK(!stream && count("channel_detached\n") == 1 && count("channel_disabled\n") == 1);
    } else {
        CALL(ams_mel_ir_stream_start, stream);
        if (!strcmp(which, "inflight")) {
            callback_gate(false);
            disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
            CHECK(count("callback_entered\n") == 2 && count("callback_returned\n") == 1);
            CALL(ams_mel_ir_stream_start, stream);
            callback_gate(true);
            CHECK(count("buffer_released\n") == 2);
            ams_mel_ir_frame_snapshot *frame = receive(3);
            CALL(ams_mel_ir_frame_snapshot_close, &frame);
            empty(AMS_MEL_TIMEOUT);
            disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
            CALL(ams_mel_ir_stream_close, &stream);
        } else if (!strncmp(which, "concurrent-", 11) || retained) {
            ams_mel_ir_frame_snapshot *frame = retained ? receive(1) : NULL;
            install(barrier);
            pthread_t worker;
            CHECK(!pthread_create(&worker, NULL, disable_thread, NULL));
            CHECK(!pthread_mutex_lock(&mutex));
            while (!entered) CHECK(!pthread_cond_wait(&signal, &mutex));
            reenter();
            if (!strcmp(which, "concurrent-stop")) {
                CALL(ams_mel_ir_stream_stop, stream);
                CHECK(ams_mel_ir_stream_start(stream, ARGS) != AMS_MEL_OK);
            } else {
                CALL(ams_mel_ir_stream_close, &stream);
                CALL(ams_mel_session_close, &session);
            }
            CHECK(count("channel_detached\n") == 0 && count("library_unloaded\n") == 0);
            resume = true;
            CHECK(!pthread_cond_broadcast(&signal) && !pthread_mutex_unlock(&mutex));
            CHECK(!pthread_join(worker, NULL));
            if (stream) {
                ams_mel_ir_frame_snapshot *queued = receive(1);
                CALL(ams_mel_ir_frame_snapshot_close, &queued);
                empty(AMS_MEL_STREAM_STOPPED);
                CALL(ams_mel_ir_stream_close, &stream);
            }
            if (frame) {
                CHECK(count("channel_detach_failed\n") == 0 && count("buffer_released\n") == 1);
                const ams_mel_ir_frame_snapshot_v1 *data = NULL;
                CALL(ams_mel_ir_frame_snapshot_view, frame, &data);
                CHECK(data->pixels.data[11] == 27U);
                CHECK(ams_mel_ir_frame_snapshot_close(&frame, ARGS) == AMS_MEL_PROVIDER_FAILED);
                CHECK(!frame && count("channel_detach_failed\n") == 1 && count("buffer_released\n") == 2);
            }
            CHECK(count("channel_disabled\n") == 1);
        } else if (!strncmp(which, "reentry", 7)) {
            const bool observed = !strcmp(which, "reentry-close-result");
            const bool stopped = !strcmp(which, "reentry-stop-result");
            install(stopped ? stop_result_reentry : observed ? close_result_reentry :
                    !strcmp(which, "reentry-close") ? close_reentry : reenter);
            disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
            if (stopped) {
                ams_mel_ir_frame_snapshot *first = receive(1);
                CALL(ams_mel_ir_frame_snapshot_close, &first);
                empty(AMS_MEL_STREAM_STOPPED);
            }
            if (observed || stopped) {
                ams_mel_ir_detach_result_v1 result;
                CHECK(ams_mel_ir_detach_observation_read_v1(detach_ticket, 1000, &result) == AMS_MEL_OK);
                CHECK(result.owner_disposition == (stopped ? AMS_MEL_IR_DETACH_OWNER_RETAINED :
                      AMS_MEL_IR_DETACH_OWNER_CONSUMED) &&
                      result.detach_state == AMS_MEL_IR_DETACH_RETURNED && result.provider_return == 0 &&
                      result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED && !result.disable_failed);
                CHECK(ams_mel_ir_detach_observation_close_v1(&detach_ticket) == AMS_MEL_OK && !detach_ticket);
            }
            if (stream) CALL(ams_mel_ir_stream_close, &stream);
            CHECK(count("buffer_released\n") == 2 && count("channel_disabled\n") == 1);
        } else {
            ams_mel_ir_frame_snapshot *frame = receive(1);
            disable(view, !strcmp(which, "throw") ? AMS_MEL_PROVIDER_EXCEPTION : AMS_MEL_PROVIDER_FAILED,
                    !strcmp(which, "throw") ? UINT32_MAX : !strcmp(which, "unknown") ? 77U :
                    !strcmp(which, "refuse") ? AMS_MEL_IR_RETURN_NOT_SUPPORTED : AMS_MEL_IR_RETURN_FAIL);
            reject();
            CHECK(ams_mel_ir_stream_start(stream, ARGS) == AMS_MEL_PROVIDER_FAILED);
            CALL(ams_mel_ir_frame_snapshot_close, &frame);
            empty(AMS_MEL_PROVIDER_FAILED);
            CHECK(count("channel_disabled\n") == 1 && count("channel_detached\n") == 0);
            CHECK(ams_mel_ir_stream_close(&stream, ARGS) == AMS_MEL_PROVIDER_FAILED);
            CHECK(count("channel_disabled\n") == 1);
        }
    }
    CHECK(!stream);
    reject();
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_channel_close, &other);
    CALL(ams_mel_session_close, &session);
    CHECK(count("channel_detached\n") == (retained ? 0U : 1U));
    CHECK(count("channel_destroyed\n") == (retained ? 0U : 1U));
    CHECK(count("library_unloaded\n") == (retained ? 0U : 1U));
    CHECK(!unlink(log_path));
    return 0;
}
