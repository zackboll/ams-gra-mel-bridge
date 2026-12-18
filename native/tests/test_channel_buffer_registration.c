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
typedef ams_mel_status_t (*operation)(const ams_mel_ir_channel *, ams_mel_ir_buffer *,
    ams_mel_ir_return_t *, char *, size_t, size_t *);
static operation const signatures[] = {
    ams_mel_ir_channel_register_buffer, ams_mel_ir_channel_unregister_buffer};
static ams_mel_ir_c2 *c2;
static ams_mel_ir_health *health;
static ams_mel_ir_stacked *stacked;
static ams_mel_ir_scheduling *scheduling;
static ams_mel_ir_instrumentation *instrumentation;
static ams_mel_ir_track *track;
static ams_mel_ir_stream *image;
static int acquisition;
static int unpacked;
static const ams_mel_ir_acquisition_v1 mono12 = {
    AMS_MEL_IR_TIGHT_U16, 12, AMS_MEL_IR_ORDER_LITTLE, AMS_MEL_IR_ALIGN_LSB};
static ams_mel_ir_channel *view, *second, *wrong;
static ams_mel_ir_buffer *buffer;
static ams_mel_ir_buffer *spare;
static ams_mel_session *session;
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready = PTHREAD_COND_INITIALIZER;
static int entered, released, removing;
static unsigned detach_before_operation;
static unsigned transient_checks;
static char log_path[] = "/tmp/ams-registration020-XXXXXX";

static unsigned count(const char *event)
{
    FILE *f = fopen(log_path, "r"); char line[256]; unsigned n = 0;
    CHECK(f);
    while (fgets(line, sizeof line, f)) if (!strcmp(line, event)) ++n;
    CHECK(!fclose(f)); return n;
}
static unsigned position(const char *event)
{
    FILE *f = fopen(log_path, "r"); char line[256]; unsigned n = 0;
    CHECK(f);
    while (fgets(line, sizeof line, f)) {
        ++n;
        if (!strcmp(line, event)) { CHECK(!fclose(f)); return n; }
    }
    CHECK(!fclose(f)); return 0;
}
static unsigned last_position(const char *event)
{
    FILE *f = fopen(log_path, "r"); char line[256]; unsigned n = 0, last = 0;
    CHECK(f);
    while (fgets(line, sizeof line, f)) { ++n; if (!strcmp(line, event)) last = n; }
    CHECK(!fclose(f)); return last;
}
static ams_mel_status_t enable(void)
{
    if (c2) return ams_mel_ir_c2_enable(c2, ARGS);
    if (health) return ams_mel_ir_health_enable(health, ARGS);
    if (stacked) return ams_mel_ir_stacked_enable(stacked, ARGS);
    if (scheduling) return ams_mel_ir_scheduling_enable(scheduling, ARGS);
    if (instrumentation) return ams_mel_ir_instrumentation_enable(instrumentation, ARGS);
    if (track) return ams_mel_ir_track_enable(track, ARGS);
    return ams_mel_ir_stream_start(image, ARGS);
}
static ams_mel_status_t close_typed(void)
{
    if (c2) return ams_mel_ir_c2_close(&c2, ARGS);
    if (health) return ams_mel_ir_health_close(&health, ARGS);
    if (stacked) return ams_mel_ir_stacked_close(&stacked, ARGS);
    if (scheduling) return ams_mel_ir_scheduling_close(&scheduling, ARGS);
    if (instrumentation) return ams_mel_ir_instrumentation_close(&instrumentation, ARGS);
    if (track) return ams_mel_ir_track_close(&track, ARGS);
    return ams_mel_ir_stream_close(&image, ARGS);
}
static void inaccessible(void)
{
    uint8_t bytes[16] = {0}; uint32_t flags = 0, result;
    size_t n;
    ams_mel_ir_buffer_info_v1 info;
    const ams_mel_ir_buffer_addresses_v1 untouched = {97, 98, 99, 100};
    ams_mel_ir_buffer_addresses_v1 addresses = untouched;
    CHECK(ams_mel_ir_buffer_read_storage(buffer, 0, bytes, sizeof bytes, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_buffer_write_storage(buffer, 0, bytes, sizeof bytes, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_buffer_set_flags(buffer, &flags, 1, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_buffer_add_flag(buffer, flags, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_buffer_get_flags(buffer, &flags, 1, &n, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    CHECK(ams_mel_ir_buffer_get_info(buffer, &info, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_buffer_observe_addresses_v1(buffer, &addresses, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(memcmp(&addresses, &untouched, sizeof addresses) == 0);
    CHECK(ams_mel_ir_buffer_close(&buffer, ARGS) == AMS_MEL_PROVIDER_FAILED && buffer);
    CHECK(close_typed() == AMS_MEL_PROVIDER_FAILED);
    CHECK(c2 || health || stacked || scheduling || instrumentation || track || image);
}
static void refused_buffer_operations(void)
{
    for (unsigned op = 0; op < 2; ++op) {
        uint32_t result = 0;
        CHECK(signatures[op](view, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(result == UINT32_MAX);
    }
}
static void reenter(void)
{
    uint32_t result = 0;
    inaccessible();
    CHECK(enable() == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_channel_disable(second, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    if (acquisition) {
        CHECK(ams_mel_ir_channel_register_buffer(second, spare, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(result == UINT32_MAX);
    }
    if (scheduling || instrumentation || track) {
        ams_mel_ir_channel_capability *capability = NULL;
        CHECK(ams_mel_ir_channel_register_buffer(view, spare, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(result == UINT32_MAX);
        CALL(ams_mel_ir_channel_get_capabilities, view, &capability);
        CALL(ams_mel_ir_channel_capability_close, &capability);
    }
    CHECK(ams_mel_ir_channel_register_buffer(second, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    CHECK(ams_mel_ir_channel_unregister_buffer(second, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    if (image) CHECK(ams_mel_ir_stream_stop(image, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(count("channel_detached\n") == detach_before_operation);

}
static void transient_reentry(void)
{
    refused_buffer_operations();
    uint32_t result = 0;
    CHECK(ams_mel_ir_channel_register_buffer(second, spare, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    ++transient_checks;
}
static void check_return(const char *mode, ams_mel_status_t status, uint32_t result)
{
    CHECK(status == (!strcmp(mode, "throw") ? AMS_MEL_PROVIDER_EXCEPTION : AMS_MEL_PROVIDER_FAILED));
    CHECK(result == (!strcmp(mode, "throw") ? UINT32_MAX :
                     !strcmp(mode, "bad-pointer") ? AMS_MEL_IR_RETURN_BAD_POINTER :
                     !strcmp(mode, "unsupported") ? AMS_MEL_IR_RETURN_NOT_SUPPORTED :
                     !strcmp(mode, "unimplemented") ? AMS_MEL_IR_RETURN_NOT_IMPLEMENTED :
                     !strcmp(mode, "unknown") ? 77U : AMS_MEL_IR_RETURN_FAIL));
}
static void barrier(void)
{
    CHECK(!pthread_mutex_lock(&mutex)); entered = 1;
    CHECK(!pthread_cond_broadcast(&ready));
    while (!released) CHECK(!pthread_cond_wait(&ready, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}
static void *operation_thread(void *unused)
{
    uint32_t result;
    (void)unused;
    CHECK(signatures[removing](second, buffer, &result, ARGS) == AMS_MEL_OK);
    CHECK(result == AMS_MEL_IR_RETURN_SUCCESS);
    return NULL;
}
static void concurrent(void (*install)(void (*)(void)), int remove)
{
    pthread_t thread;
    entered = released = 0; removing = remove;
    install(barrier);
    CHECK(!pthread_create(&thread, NULL, operation_thread, NULL));
    CHECK(!pthread_mutex_lock(&mutex));
    while (!entered) CHECK(!pthread_cond_wait(&ready, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
    reenter();
    CHECK(!pthread_mutex_lock(&mutex)); released = 1;
    CHECK(!pthread_cond_broadcast(&ready)); CHECK(!pthread_mutex_unlock(&mutex));
    CHECK(!pthread_join(thread, NULL));
}
static ams_mel_status_t receive_pixel(ams_mel_ir_frame_snapshot **frame)
{
    if (!unpacked) return ams_mel_ir_stream_receive_snapshot(image, 0, frame, ARGS);
    ams_mel_ir_representation_v1 description;
    const ams_mel_status_t status = ams_mel_ir_stream_receive_snapshot_v2(
        image, 0, frame, &description, ARGS);
    if (status == AMS_MEL_OK) {
        CHECK(description.row_pitch_bytes == 6 && description.admitted.bit_depth == 12);
    }
    return status;
}

static ams_mel_ir_frame_snapshot *lease(unsigned id)
{
    ams_mel_ir_frame_snapshot *frame = NULL;
    const ams_mel_ir_frame_snapshot_v1 *data = NULL;
    CHECK(receive_pixel(&frame) == AMS_MEL_OK);
    CALL(ams_mel_ir_frame_snapshot_view, frame, &data);
    CHECK(data && data->frame_id == id && data->pixels.size == 12);
    CHECK(data->bits_per_pixel == (unpacked ? 16U : 8U));
    for (unsigned i = 0; i < 12; ++i) CHECK(data->pixels.data[i] == id + i);
    return frame;
}

static void consume(unsigned id)
{
    ams_mel_ir_frame_snapshot *frame = lease(id);
    CALL(ams_mel_ir_frame_snapshot_close, &frame);
}

static void frozen(void)
{
    uint32_t result;
    refused_buffer_operations();
    CHECK(ams_mel_ir_channel_register_buffer(view, spare, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    CHECK(ams_mel_ir_stream_stop(image, ARGS) == AMS_MEL_PROVIDER_FAILED);
    inaccessible();
}

static void pixels(const char *which, void *pin)
{
    uint32_t result;
    ams_mel_ir_buffer *extra[15] = {0};
    ams_mel_ir_image_metadata *metadata = NULL;
    const int cycles = !strcmp(which, "pixel-cycles");
    const int full = !strcmp(which, "pixel-full");
    const int detach = !strcmp(which, "pixel-detach");
    if (full) {
        for (unsigned i = 0; i < 15; ++i) {
            CALL(ams_mel_ir_buffer_open, session, 16, -20, &extra[i], &result);
            CALL(ams_mel_ir_channel_register_buffer, view, extra[i], &result);
        }
        CHECK(ams_mel_ir_channel_register_buffer(view, spare, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(result == UINT32_MAX && count("application_register_entered\n") == 16);
    }
    if (cycles) CALL(ams_mel_ir_image_metadata_open, image, 4, &metadata);
    CALL(ams_mel_session_close, &session);
    CALL(ams_mel_ir_stream_start, image);
    void (*gate)(bool) = NULL;
    if (!strcmp(which, "pixel-inflight")) {
        void *symbol = dlsym(pin, "mock_image_disable_callback_gate");
        CHECK(symbol); memcpy(&gate, &symbol, sizeof gate);
        gate(false);
    }
    frozen();
    CALL(ams_mel_ir_channel_disable, view, &result);
    frozen(); // queued frames or an in-flight callback alone freeze membership
    if (gate) {
        gate(true);
        CHECK(count("pixel_released\n") == 1);
    } else if (cycles) {
        ams_mel_ir_image_metadata_event *event = NULL;
        CALL(ams_mel_ir_image_metadata_receive, metadata, 0, &event);
        CALL(ams_mel_ir_image_metadata_event_close, &event);
        ams_mel_ir_frame_snapshot *held = lease(33);
        consume(32);
        frozen(); // only a lease
        CALL(ams_mel_ir_stream_start, image);
        CALL(ams_mel_ir_channel_disable, view, &result);
        CHECK(count("application_register_entered\n") == 1);
        consume(64); // application slot still held, only internal available
        void (*install)(void (*)(void));
        void *symbol = dlsym(pin, "mock_checkout_release_hook");
        CHECK(symbol); memcpy(&install, &symbol, sizeof install);
        install(frozen); // reentry from active release, no queue
        CALL(ams_mel_ir_frame_snapshot_close, &held);
        CALL(ams_mel_ir_channel_unregister_buffer, second, buffer, &result);
        uint8_t bytes[16];
        CALL(ams_mel_ir_buffer_read_storage, buffer, 0, bytes, sizeof bytes);
        for (unsigned i = 0; i < 16; ++i) CHECK(bytes[i] == (i < 4 ? 0xa5U : 33U + i - 4U));
        CALL(ams_mel_ir_stream_start, image);
        CALL(ams_mel_ir_channel_disable, view, &result);
        consume(96);
        CALL(ams_mel_ir_channel_register_buffer, view, buffer, &result);
        CALL(ams_mel_ir_stream_start, image);
        CALL(ams_mel_ir_channel_disable, view, &result);
        consume(129); consume(128);
        CHECK(count("pixel_released\n") == 6 && count("internal_registered\n") == 1);
        CALL(ams_mel_ir_image_metadata_close, &metadata);
    } else if (full) {
        for (unsigned id = 33; id <= 48; ++id) consume(id);
        consume(32);
        for (unsigned i = 0; i < 15; ++i) {
            CALL(ams_mel_ir_channel_unregister_buffer, view, extra[i], &result);
            CALL(ams_mel_ir_buffer_close, &extra[i]);
        }
    } else if (!strncmp(which, "pixel-release-", 14)) {
        ams_mel_ir_frame_snapshot *frame = lease(33);
        consume(32);
        CHECK(ams_mel_ir_frame_snapshot_close(&frame, ARGS) == AMS_MEL_PROVIDER_FAILED && !frame);
        frozen();
        CHECK(enable() == AMS_MEL_PROVIDER_FAILED && count("pixel_released\n") == 2);
        CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
        return; // deliberate retention, no speculative release retry
    } else if (!strcmp(which, "pixel-stale")) {
        consume(33); consume(32);
        CALL(ams_mel_ir_channel_unregister_buffer, view, buffer, &result);
        CALL(ams_mel_ir_stream_start, image); // only internal registered, stale descriptor
        ams_mel_ir_stream_counters_v1 counters;
        CALL(ams_mel_ir_stream_get_counters, image, &counters);
        CHECK(counters.malformed_or_unsupported_frames == 1 && count("pixel_released\n") == 3);
        ams_mel_ir_frame_snapshot *empty = NULL;
        CHECK(receive_pixel(&empty) == AMS_MEL_TIMEOUT && !empty);
        CALL(ams_mel_ir_channel_disable, view, &result);
        CALL(ams_mel_ir_channel_register_buffer, view, buffer, &result);
    } else if (!strcmp(which, "pixel-drop")) {
        ams_mel_ir_stream_counters_v1 counters;
        CALL(ams_mel_ir_stream_get_counters, image, &counters);
        CHECK(counters.frames_dropped_queue_full == 1 && count("pixel_released\n") == 1);
        consume(33);
    } else if (detach) {
        consume(33); consume(32);
    } else {
        ams_mel_ir_stream_counters_v1 counters;
        CALL(ams_mel_ir_stream_get_counters, image, &counters);
        CHECK(counters.malformed_or_unsupported_frames == 1 && count("pixel_released\n") == 1);
        consume(32); // malformed application checkout was never queued
    }
    CALL(ams_mel_ir_channel_unregister_buffer, view, buffer, &result);
    CALL(ams_mel_ir_buffer_close, &buffer);
    CALL(ams_mel_ir_buffer_close, &spare);
    if (detach) {
        CHECK(ams_mel_ir_stream_stop(image, ARGS) == AMS_MEL_PROVIDER_FAILED && image);
        CHECK(count("channel_detach_failed\n") == 1 && count("channel_destroyed\n") == 1);
        CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
    }
    const ams_mel_status_t closed = close_typed();
    CHECK(closed == (detach ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK) && !image);
    CHECK(count("pixel_released\n") == count("pixel_delivered\n"));
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_channel_close, &second);
    CALL(ams_mel_shutdown, 10000U);
}

int main(int argc, char **argv)
{
    ams_mel_ir_c2_config_v1 cc = {0};
    ams_mel_ir_health_config_v1 hc = {0};
    ams_mel_ir_stacked_config_v1 sc = {0};
    ams_mel_ir_image_control_config_v1 ic = {0};
    ams_mel_ir_stream *other_image = NULL;
    ams_mel_ir_scheduling_config_v1 qc = {0};
    ams_mel_ir_instrumentation_config_v1 tc = {0};
    ams_mel_ir_track_config_v1 trc = {0};
    ams_mel_ir_c2 *other = NULL;
    ams_mel_ir_scheduling *other_scheduling = NULL;
    ams_mel_ir_instrumentation *other_instrumentation = NULL;
    ams_mel_ir_track *other_track = NULL;
    ams_mel_session *foreign = NULL;
    ams_mel_ir_buffer *foreign_buffer = NULL;
    uint32_t result, flags[] = {AMS_MEL_IR_BUFFER_HOST};
    uint8_t pattern[16], bytes[16];
    char scenario[100]; const char *which;
    int fd;
    void *pin, *symbol;
    void (*install)(void (*)(void));
    void (*install_enable)(void (*)(void));
    void (*install_disable)(void (*)(void));
    void (*drop)(void);
    CHECK(argc == 3 && signatures[0] && signatures[1]); which = argv[2];
    unpacked = !strcmp(argv[1], "unpacked");
    acquisition = unpacked || !strcmp(argv[1], "acquisition");
    CHECK(snprintf(scenario, sizeof scenario, "registration020-%s%s",
                   unpacked ? "acquisition-u12-" : acquisition ? "acquisition-" : "", which) > 0);
    fd = mkstemp(log_path); CHECK(fd >= 0); CHECK(!close(fd));
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1));
    pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL); CHECK(pin);
    symbol = dlsym(pin, "mock_registration_reentry"); CHECK(symbol); memcpy(&install, &symbol, sizeof install);
    symbol = dlsym(pin, "mock_registration_drop_retained"); CHECK(symbol); memcpy(&drop, &symbol, sizeof drop);
    symbol = dlsym(pin, "mock_enable_reentry"); CHECK(symbol); memcpy(&install_enable, &symbol, sizeof install_enable);
    symbol = dlsym(pin, "mock_disable_reentry"); CHECK(symbol); memcpy(&install_disable, &symbol, sizeof install_disable);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    cc.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL;
    hc.channel_type = AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS;
    sc.channel_type = AMS_MEL_IR_CHANNEL_STACKED_IMAGE;
    ic.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
    qc.channel_type = AMS_MEL_IR_CHANNEL_SCHEDULING;
    tc.channel_type = AMS_MEL_IR_CHANNEL_INSTRUMENTATION;
    trc.channel_type = AMS_MEL_IR_CHANNEL_IRST_TRACK;
    if (!strcmp(argv[1], "c2")) {
        CALL(ams_mel_ir_c2_open, session, &cc, &c2);
        CALL(ams_mel_ir_channel_from_c2, c2, &view);
        CALL(ams_mel_ir_channel_from_c2, c2, &second);
    } else if (!strcmp(argv[1], "health")) {
        CALL(ams_mel_ir_health_open, session, &hc, &health);
        CALL(ams_mel_ir_channel_from_health, health, &view);
        CALL(ams_mel_ir_channel_from_health, health, &second);
    } else if (!strcmp(argv[1], "stacked")) {
        CALL(ams_mel_ir_stacked_open, session, &sc, &stacked);
        CALL(ams_mel_ir_channel_from_stacked, stacked, &view);
        CALL(ams_mel_ir_channel_from_stacked, stacked, &second);
    } else if (!strcmp(argv[1], "scheduling")) {
        CALL(ams_mel_ir_scheduling_open, session, &qc, &scheduling);
        CALL(ams_mel_ir_scheduling_open, session, &qc, &other_scheduling);
        CALL(ams_mel_ir_channel_from_scheduling, scheduling, &view);
        CALL(ams_mel_ir_channel_from_scheduling, scheduling, &second);
        CALL(ams_mel_ir_channel_from_scheduling, other_scheduling, &wrong);
        CALL(ams_mel_ir_buffer_open, session, 16, -20, &spare, &result);
    } else if (!strcmp(argv[1], "instrumentation")) {
        CALL(ams_mel_ir_instrumentation_open, session, &tc, &instrumentation);
        CALL(ams_mel_ir_instrumentation_open, session, &tc, &other_instrumentation);
        CALL(ams_mel_ir_channel_from_instrumentation, instrumentation, &view);
        CALL(ams_mel_ir_channel_from_instrumentation, instrumentation, &second);
        CALL(ams_mel_ir_channel_from_instrumentation, other_instrumentation, &wrong);
        CALL(ams_mel_ir_buffer_open, session, 16, -20, &spare, &result);
    } else if (!strcmp(argv[1], "track")) {
        CALL(ams_mel_ir_track_open, session, &trc, &track);
        CALL(ams_mel_ir_track_open, session, &trc, &other_track);
        CALL(ams_mel_ir_channel_from_track, track, &view);
        CALL(ams_mel_ir_channel_from_track, track, &second);
        CALL(ams_mel_ir_channel_from_track, other_track, &wrong);
        CALL(ams_mel_ir_buffer_open, session, 16, -20, &spare, &result);
    } else if (acquisition) {
        ams_mel_ir_stream_config_v1 config = {0};
        config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
        config.buffer_count = 1;
        config.buffer_size = 16;
        config.queue_capacity = !strcmp(which, "pixel-drop") ? 1 : 17;
        if (unpacked) {
            CALL(ams_mel_ir_stream_open_v2, session, &config, &mono12, &image);
            CALL(ams_mel_ir_stream_open_v2, session, &config, &mono12, &other_image);
        } else {
            CALL(ams_mel_ir_stream_open, session, &config, &image);
            CALL(ams_mel_ir_stream_open, session, &config, &other_image);
        }
        CALL(ams_mel_ir_channel_from_stream, image, &view);
        CALL(ams_mel_ir_channel_from_stream, image, &second);
        CALL(ams_mel_ir_channel_from_stream, other_image, &wrong);
        CALL(ams_mel_ir_buffer_open, session, 16, -20, &spare, &result);
    } else {
        CHECK(!strcmp(argv[1], "image"));
        CALL(ams_mel_ir_image_control_open, session, &ic, &image);
        CALL(ams_mel_ir_channel_from_stream, image, &view);
        CALL(ams_mel_ir_channel_from_stream, image, &second);
    }
    if (!scheduling && !instrumentation && !track && !acquisition) {
        CALL(ams_mel_ir_c2_open, session, &cc, &other);
        CALL(ams_mel_ir_channel_from_c2, other, &wrong);
    }
    CALL(ams_mel_ir_buffer_open, session, 16, -20, &buffer, &result);
    CHECK(result == AMS_MEL_IR_RETURN_SUCCESS);
    memset(pattern, 0xa5, sizeof pattern);
    CALL(ams_mel_ir_buffer_write_storage, buffer, 0, pattern, sizeof pattern);
    CALL(ams_mel_ir_buffer_set_flags, buffer, flags, 1);
    /* Identical instance/path/manager class is not native Session identity. */
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &foreign);
    CALL(ams_mel_ir_buffer_open, foreign, 16, -20, &foreign_buffer, &result);
    CHECK(ams_mel_ir_channel_register_buffer(view, foreign_buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX && count("application_register_entered\n") == 0);
    CALL(ams_mel_ir_buffer_close, &foreign_buffer);
    CALL(ams_mel_session_close, &foreign);
    for (unsigned op = 0; op != 2; ++op) {
        CHECK(signatures[op](NULL, buffer, &result, ARGS) == AMS_MEL_INVALID_ARGUMENT);
        CHECK(result == UINT32_MAX);
        CHECK(signatures[op](view, NULL, &result, ARGS) == AMS_MEL_INVALID_ARGUMENT);
        CHECK(signatures[op](view, buffer, NULL, ARGS) == AMS_MEL_INVALID_ARGUMENT);
        CHECK(signatures[op](view, buffer, &result, NULL, 1, NULL) == AMS_MEL_INVALID_ARGUMENT);
    }
    CHECK(ams_mel_ir_channel_unregister_buffer(view, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    if (!strcmp(which, "concurrent")) concurrent(install, 0);
    else {
        ams_mel_status_t status;
        if (!strcmp(which, "reentry")) install(reenter);
        status = ams_mel_ir_channel_register_buffer(view, buffer, &result, ARGS);
        if (!strncmp(which, "register-", 9)) {
            check_return(which + 9, status, result);
            CHECK(enable() == AMS_MEL_PROVIDER_FAILED);
        } else CHECK(status == AMS_MEL_OK && result == AMS_MEL_IR_RETURN_SUCCESS);
    }
    inaccessible();
    CHECK(ams_mel_ir_channel_register_buffer(view, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_channel_register_buffer(second, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_channel_register_buffer(wrong, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    CHECK(count("application_register_entered\n") == 1);
    CHECK(ams_mel_ir_channel_unregister_buffer(wrong, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    CHECK(count("application_unregister_entered\n") == 0);
    if (scheduling) CALL(ams_mel_ir_scheduling_close, &other_scheduling);
    else if (instrumentation) CALL(ams_mel_ir_instrumentation_close, &other_instrumentation);
    else if (track) CALL(ams_mel_ir_track_close, &other_track);
    else if (acquisition) CALL(ams_mel_ir_stream_close, &other_image);
    else CALL(ams_mel_ir_c2_close, &other);
    detach_before_operation = count("channel_detached\n");
    CALL(ams_mel_ir_channel_close, &wrong);
    if (acquisition && !strncmp(which, "pixel-", 6)) {
        pixels(which, pin);
        CHECK(!dlclose(pin));
        CHECK(!unlink(log_path));
        return 0;
    }
    if (acquisition && !strcmp(which, "callback")) CHECK(count("application_checkout_released\n") == 1);
    if (!strcmp(which, "callback-fail")) {
        CHECK(count("application_checkout_released\n") == 1);
        CHECK(enable() == AMS_MEL_PROVIDER_FAILED);
        CHECK(ams_mel_ir_channel_unregister_buffer(view, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(result == UINT32_MAX);
        inaccessible();
        CALL(ams_mel_session_close, &session);
        CALL(ams_mel_ir_channel_close, &view);
        CALL(ams_mel_ir_channel_close, &second);
        CHECK(!dlclose(pin));
        CHECK(count("library_unloaded\n") == 0);
        CHECK(count("foundation_buffer_destroyed_with_storage\n") == 1); /* foreign only */
        CHECK(!unlink(log_path));
        return 0;
    }
    if (strncmp(which, "register-", 9)) {
        if ((scheduling || instrumentation || track || acquisition) && !strcmp(which, "multiple")) {
            CALL(ams_mel_ir_channel_register_buffer, second, spare, &result);
            CALL(ams_mel_ir_channel_unregister_buffer, view, spare, &result);
            inaccessible(); // the first association still blocks typed Close
            CALL(ams_mel_ir_channel_register_buffer, view, spare, &result);
        }
        unsigned cycles = 0;
        for (; cycles != 3; ++cycles) {
            if (!strcmp(which, "transient")) install_enable(transient_reentry);
            if (!strcmp(which, "reentry") && !instrumentation && !track)
                install_enable(scheduling ? refused_buffer_operations : reenter);
            const ams_mel_status_t enabled = enable();
            if (!strcmp(which, "enable-failed")) {
                CHECK(enabled == AMS_MEL_PROVIDER_FAILED);
                break;
            }
            CHECK(enabled == AMS_MEL_OK && enable() == AMS_MEL_OK);
            CHECK(ams_mel_ir_channel_register_buffer(view, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_ir_channel_unregister_buffer(view, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
            CHECK(result == UINT32_MAX);
            if ((scheduling || acquisition) && !strcmp(which, "reentry"))
                install_disable(refused_buffer_operations);
            if (!strcmp(which, "transient")) install_disable(transient_reentry);
            const ams_mel_status_t disabled = ams_mel_ir_channel_disable(view, &result, ARGS);
            if (!strcmp(which, "disable-failed")) {
                CHECK(disabled == AMS_MEL_PROVIDER_FAILED && result == AMS_MEL_IR_RETURN_FAIL);
                break;
            }
            CHECK(disabled == AMS_MEL_OK);
            CHECK(result == AMS_MEL_IR_RETURN_SUCCESS);
            CHECK(ams_mel_ir_channel_disable(second, &result, ARGS) ==
                  (acquisition ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
            CHECK(result == UINT32_MAX);
        }
        if (cycles != 3) {
            // Failed lifecycle cannot be speculatively restored to Attached.
            inaccessible();
            refused_buffer_operations();
            CHECK(enable() == AMS_MEL_PROVIDER_FAILED);
            CHECK(ams_mel_ir_channel_disable(view, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
            CHECK(result == UINT32_MAX);
            CHECK(count(acquisition ? "channel_enabled\n" : track ? "track_enabled\n" : instrumentation ? "instrumentation_enabled\n" : "scheduling_enabled\n") == 1);
            CHECK(count(acquisition ? "channel_disabled\n" : track ? "track_disabled\n" : instrumentation ? "instrumentation_disabled\n" : "scheduling_disabled\n") ==
                  (unsigned)!strcmp(which, "disable-failed"));
            CHECK(count("channel_detached\n") == detach_before_operation);
            CHECK(count("application_unregister_entered\n") == 0);
            CALL(ams_mel_session_close, &session);
            CALL(ams_mel_ir_buffer_close, &spare);
            CALL(ams_mel_ir_channel_close, &view);
            CALL(ams_mel_ir_channel_close, &second);
            CHECK(!dlclose(pin) && count("library_unloaded\n") == 0);
            CHECK(!unlink(log_path));
            return 0;
        }
        if (scheduling) {
            CHECK(count("scheduling_enabled\n") == 3);
            CHECK(count("scheduling_disabled\n") == 3);
        }
        if (instrumentation) {
            CHECK(count("instrumentation_enabled\n") == 3);
            CHECK(count("instrumentation_disabled\n") == 3);
            if (!strcmp(which, "transient")) CHECK(transient_checks == 6);
        }
        if (track) {
            CHECK(count("track_enabled\n") == 3);
            CHECK(count("track_disabled\n") == 3);
            if (!strcmp(which, "transient")) CHECK(transient_checks == 6);
        }
    }
    CALL(ams_mel_session_close, &session);
    if (!strcmp(which, "concurrent")) concurrent(install, 1);
    else {
        ams_mel_status_t status;
        if (!strcmp(which, "reentry")) install(reenter);
        status = ams_mel_ir_channel_unregister_buffer(second, buffer, &result, ARGS);
        if (!strncmp(which, "unregister-", 11) && strcmp(which, "unregister-callback")) {
            check_return(which + 11, status, result);
            inaccessible();
            CHECK(enable() == AMS_MEL_PROVIDER_FAILED);
            CALL(ams_mel_ir_channel_unregister_buffer, view, buffer, &result);
        } else CHECK(status == AMS_MEL_OK);
        CHECK(result == AMS_MEL_IR_RETURN_SUCCESS);
    }
    unsigned unregisters = 1U + (unsigned)(!strncmp(which, "unregister-", 11) && strcmp(which, "unregister-callback"));
    if (!strcmp(which, "retain-unregistered")) {
        inaccessible();
        CHECK(enable() == AMS_MEL_PROVIDER_FAILED);
        refused_buffer_operations();
        drop();
        CHECK(close_typed() == AMS_MEL_PROVIDER_FAILED); // still requires Buffer reconciliation
    }
    {
        ams_mel_ir_buffer_addresses_v1 addresses;
        CALL(ams_mel_ir_buffer_observe_addresses_v1, buffer, &addresses);
        CHECK(addresses.buffer_location == AMS_MEL_IR_BUFFER_ADDRESS_IN_STORAGE &&
              addresses.buffer_offset == 0);
    }
    CALL(ams_mel_ir_buffer_read_storage, buffer, 0, bytes, sizeof bytes);
    CHECK(!memcmp(bytes, pattern, sizeof pattern));
    CHECK(ams_mel_ir_channel_unregister_buffer(view, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    unsigned registers = 1;
    if ((scheduling || instrumentation || track || acquisition) && !strcmp(which, "multiple")) {
        ams_mel_ir_buffer_info_v1 info;
        CHECK(close_typed() == AMS_MEL_PROVIDER_FAILED); // spare still registered
        CALL(ams_mel_ir_channel_register_buffer, view, buffer, &result);
        CALL(ams_mel_ir_channel_unregister_buffer, second, spare, &result);
        CHECK(close_typed() == AMS_MEL_PROVIDER_FAILED); // now the original is registered again
        CALL(ams_mel_ir_channel_unregister_buffer, second, buffer, &result);
        CALL(ams_mel_ir_buffer_get_info, spare, &info);
        CHECK(info.storage_size == 16 && info.initialized_context == -20);
        registers += 3;
        unregisters += 3;
    }
    CHECK(count("application_register_entered\n") == registers);
    CHECK(count("application_unregister_entered\n") == unregisters);
    const int is_track = track != NULL;
    CHECK(close_typed() == AMS_MEL_OK);
    if (is_track) CHECK(count("track_channel_destroyed\n") == 2);
    CHECK(ams_mel_ir_channel_register_buffer(second, buffer, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(result == UINT32_MAX);
    CALL(ams_mel_ir_buffer_close, &buffer);
    CALL(ams_mel_ir_buffer_close, &spare);
    CHECK(ams_mel_ir_channel_register_buffer(second, buffer, &result, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_channel_close, &second);
    CHECK(count("application_identity_verified\n") >= 1);
    CHECK(count("foundation_release_forbidden\n") == 0);
    CHECK(count("buffer_registered\n") == 0 && count("buffer_released\n") == 0);
    CHECK(count("frame_produced\n") == 0);
    CHECK(position("foundation_buffer_destroyed_with_storage\n") != 0);
    unsigned buffers = 2;
    if (acquisition) {
        const unsigned internal = strncmp(which, "register-", 9) != 0;
        CHECK(count("internal_registered\n") == internal);
        buffers += 1U + internal;
    }
    if (is_track || !strcmp(argv[1], "scheduling") || !strcmp(argv[1], "instrumentation")) {
        const char *destroyed = is_track ? "track_channel_destroyed\n" : !strcmp(argv[1], "instrumentation") ?
            "instrumentation_channel_destroyed\n" : "scheduling_channel_destroyed\n";
        ++buffers;
        CHECK(last_position(destroyed) > last_position("application_unregister_returning\n"));
        CHECK(last_position("foundation_buffer_destroyed_with_storage\n") > last_position(destroyed));
        CHECK(count("foundation_buffer_initialized\n") == buffers);
    }
    CHECK(!dlclose(pin));
    CHECK(count("foundation_buffer_destroyed_with_storage\n") == buffers);
    CHECK(last_position("control_destroyed\n") > last_position("foundation_buffer_destroyed_with_storage\n"));
    CHECK(last_position("manager_destroyed\n") > last_position("control_destroyed\n"));
    CHECK(position("library_unloaded\n") > last_position("manager_destroyed\n"));
    CHECK(!unlink(log_path));
    return 0;
}
