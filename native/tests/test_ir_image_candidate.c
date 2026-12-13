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
#include "check_rich_candidate.h"

static ams_mel_session *session;
static ams_mel_ir_stream *image;
static ams_mel_ir_track_metadata *queue;

static void attach(const char *scenario)
{
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    if (!strcmp(scenario, "candidate43-control")) {
        ams_mel_ir_image_control_config_v1 config = {0};
        config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
        CALL(ams_mel_ir_image_control_open, session, &config, &image);
    } else {
        ams_mel_ir_stream_config_v1 config = {0};
        config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
        config.buffer_count = 1;
        config.buffer_size = 16;
        config.queue_capacity = 2;
        CALL(ams_mel_ir_stream_open, session, &config, &image);
    }
}

static void detach(void)
{
    CALL(ams_mel_ir_stream_close, &image);
    CALL(ams_mel_session_close, &session);
    CHECK(!dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD));
}

static void duplicate(void)
{
    ams_mel_ir_track_metadata *other = NULL;
    CHECK(ams_mel_ir_image_candidate_open(image, 1, &other, NULL, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(!other);
}

static void refuse(const char *scenario, ams_mel_status_t expected, uint32_t code)
{
    uint32_t result = UINT32_MAX;
    char diagnostic[160];
    size_t size = 0;
    attach(scenario);
    CHECK(ams_mel_ir_image_candidate_open(image, 1, &queue, &result, diagnostic,
                                          sizeof diagnostic, &size) == expected);
    CHECK(size > 1 && size == strlen(diagnostic) + 1 && !queue && result == code);
    if (expected == AMS_MEL_PROVIDER_FAILED) {
        char text[40];
        snprintf(text, sizeof text, "Return=%lu", (unsigned long)code);
        CHECK(strstr(diagnostic, text));
    }
    if (expected != AMS_MEL_INITIALIZATION_FAILED) duplicate();
    detach();
}

static void empty(ams_mel_status_t status)
{
    ams_mel_ir_track_metadata_event *event = NULL;
    CHECK(ams_mel_ir_track_metadata_receive(queue, 1, &event, ARGS) == status && !event);
}

static ams_mel_ir_track_metadata_event *receive(unsigned count)
{
    ams_mel_ir_track_metadata_event *event = NULL;
    const ams_mel_ir_track_metadata_event_v2 *view = NULL;
    CALL(ams_mel_ir_track_metadata_receive, queue, 0, &event);
    CALL(ams_mel_ir_track_metadata_event_view_v2, event, &view);
    CHECK(view->base.kind == AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE);
    const ams_mel_ir_candidate_object_message_v1 *m = &view->candidate_object_message;
    CHECK(m->candidate_objects.size == count && m->header.number_of_cos == count);
    if (!count) CHECK(!m->candidate_objects.data && !m->hot_regions.size && !m->hot_regions.data);
    if (count == 900) CHECK(m->candidate_objects.data[899].sensor_index == UINT32_MAX);
    return event;
}

static void success(const char *scenario)
{
    uint32_t result = UINT32_MAX;
    attach(scenario);
    ams_mel_ir_image_metadata *base = NULL;
    ams_mel_ir_image_los_quaternion_metadata *los = NULL;
    ams_mel_ir_image_odm_metadata *odm = NULL;
    ams_mel_ir_camera_response_metadata *camera = NULL;
    ams_mel_ir_nuc_metadata *nuc = NULL;
    CALL(ams_mel_ir_image_metadata_open, image, 1, &base);
    if (!strcmp(scenario, "candidate43-all")) {
        CALL(ams_mel_ir_image_los_quaternion_open, image, 4, &los, NULL);
        CALL(ams_mel_ir_image_odm_open, image, 4, &odm, NULL);
        CALL(ams_mel_ir_image_camera_response_open, image, 4, &camera, NULL);
        CALL(ams_mel_ir_image_nuc_open, image, 4, &nuc, NULL);
    }
    CHECK(ams_mel_ir_image_candidate_open(image, 0, &queue, &result, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    CALL(ams_mel_ir_image_candidate_open, image, 3, &queue, &result);
    CHECK(result == AMS_MEL_IR_RETURN_SUCCESS);
    duplicate();
    ams_mel_ir_metadata_counters_v1 c;
    CALL(ams_mel_ir_track_metadata_get_counters, queue, &c);
    if (!strcmp(scenario, "candidate43-boundaries")) {
        CHECK(c.events_received == 6 && c.events_dropped_queue_full == 1 && c.malformed_or_unsupported == 2);
        CALL(ams_mel_ir_stream_stop, image);
    } else CHECK(c.events_received == 1 && !c.events_dropped_queue_full && !c.malformed_or_unsupported);
    ams_mel_ir_track_metadata_event *saved = receive(3);
    if (c.events_received == 6) {
        ams_mel_ir_track_metadata_event *event = receive(0);
        CALL(ams_mel_ir_track_metadata_event_close, &event);
        event = receive(900);
        CALL(ams_mel_ir_track_metadata_event_close, &event);
        empty(AMS_MEL_STREAM_STOPPED);
    } else empty(AMS_MEL_TIMEOUT);
    CALL(ams_mel_ir_track_metadata_close, &queue);
    duplicate();
    CALL(ams_mel_ir_image_metadata_close, &base);
    if (los) {
        CALL(ams_mel_ir_image_los_quaternion_get_counters, los, &c);
        CHECK(c.events_received == 4);
        CALL(ams_mel_ir_image_los_quaternion_close, &los);
        CALL(ams_mel_ir_image_odm_get_counters, odm, &c);
        CHECK(c.events_received == 4);
        CALL(ams_mel_ir_image_odm_close, &odm);
        CALL(ams_mel_ir_camera_response_get_counters, camera, &c);
        CHECK(c.events_received == 3);
        CALL(ams_mel_ir_camera_response_close, &camera);
        CALL(ams_mel_ir_nuc_get_counters, nuc, &c);
        CHECK(c.events_received > 0);
        CALL(ams_mel_ir_nuc_close, &nuc);
    }
    detach();
    const ams_mel_ir_track_metadata_event_v2 *view = NULL;
    CALL(ams_mel_ir_track_metadata_event_view_v2, saved, &view);
    CHECK(check_rich_candidate(&view->candidate_object_message) == EXIT_SUCCESS);
    CALL(ams_mel_ir_track_metadata_event_close, &saved);
}

static void acquisition(void)
{
    attach("registration020-acquisition-pixel-cycles");
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    uint32_t result;
    CALL(ams_mel_ir_channel_from_stream, image, &view);
    CALL(ams_mel_ir_buffer_open, session, 16, -20, &buffer, &result);
    CALL(ams_mel_ir_channel_register_buffer, view, buffer, &result);
    CALL(ams_mel_ir_image_candidate_open, image, 4, &queue, NULL);
    for (unsigned cycle = 0; cycle < 2; ++cycle) {
        CALL(ams_mel_ir_stream_start, image);
        ams_mel_ir_frame_snapshot *lease = NULL;
        CALL(ams_mel_ir_stream_receive_snapshot, image, 0, &lease);
        CHECK(ams_mel_ir_stream_close(&image, ARGS) == AMS_MEL_PROVIDER_FAILED && image);
        CHECK(ams_mel_ir_stream_stop(image, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CALL(ams_mel_ir_channel_disable, view, &result);
        ams_mel_ir_track_metadata_event *event = receive(3);
        CALL(ams_mel_ir_track_metadata_event_close, &event);
        CALL(ams_mel_ir_frame_snapshot_close, &lease);
        CALL(ams_mel_ir_stream_receive_snapshot, image, 0, &lease);
        CALL(ams_mel_ir_frame_snapshot_close, &lease);
    }
    CALL(ams_mel_ir_channel_unregister_buffer, view, buffer, &result);
    CALL(ams_mel_ir_buffer_close, &buffer);
    CALL(ams_mel_ir_channel_close, &view);
    detach();
    ams_mel_ir_track_metadata_event *event = receive(3);
    CALL(ams_mel_ir_track_metadata_event_close, &event);
    empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_track_metadata_close, &queue);
}

static void close_during_registration(void)
{
    duplicate();
    CALL(ams_mel_ir_stream_close, &image);
    CHECK(!image && !queue);
}

static void reentry(void)
{
    attach("candidate43-reentry");
    void *lib = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(lib);
    void (*install)(void (*)(void));
    void *symbol = dlsym(lib, "mock_registration_reentry");
    CHECK(symbol && sizeof install == sizeof symbol);
    memcpy(&install, &symbol, sizeof install);
    install(close_during_registration);
    CHECK(!dlclose(lib));
    CALL(ams_mel_ir_image_candidate_open, image, 2, &queue, NULL);
    CHECK(!image && queue);
    detach();
    ams_mel_ir_track_metadata_event *event = receive(3);
    CALL(ams_mel_ir_track_metadata_event_close, &event);
    empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_track_metadata_close, &queue);
}

static void (*emit)(void);
static void *deliver(void *arg) { emit(); return arg; }
static void *stop(void *arg) { CALL(ams_mel_ir_stream_stop, image); return arg; }

static void open_emitter(const char *scenario)
{
    attach(scenario);
    CALL(ams_mel_ir_image_candidate_open, image, 1, &queue, NULL);
    void *lib = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(lib);
    void *symbol = dlsym(lib, "mock_emit_image_candidate");
    CHECK(symbol && sizeof emit == sizeof symbol);
    memcpy(&emit, &symbol, sizeof emit);
    CHECK(!dlclose(lib));
}

static int64_t monotonic_ms(void)
{
    struct timespec now;
    CHECK(!clock_gettime(CLOCK_MONOTONIC, &now));
    return (int64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

static void wait_marker(const char *path)
{
    const int64_t limit = monotonic_ms() + 5000;
    while (access(path, F_OK)) {
        CHECK(monotonic_ms() < limit);
        sched_yield();
    }
}

static void release_callback(const char *path)
{
    FILE *file = fopen(path, "w");
    CHECK(file && !fclose(file));
}

static void race(int close_receiver)
{
    char dir[] = "/tmp/ams-candidate-XXXXXX";
    char base[128], entered[144], waiting[144], release[144];
    CHECK(mkdtemp(dir));
    snprintf(base, sizeof base, "%s/copy", dir);
    snprintf(entered, sizeof entered, "%s.entered", base);
    snprintf(waiting, sizeof waiting, "%s.waiting", base);
    snprintf(release, sizeof release, "%s.release", base);
    open_emitter("candidate43-race");
    CHECK(!setenv("AMS_MEL_TEST_TRACK_COPY_BARRIER", base, 1));
    CHECK(!setenv("AMS_MEL_TEST_IMAGE_CANDIDATE_WAIT", waiting, 1));
    pthread_t producer, closer;
    CHECK(!pthread_create(&producer, NULL, deliver, NULL));
    wait_marker(entered);
    if (close_receiver) CALL(ams_mel_ir_track_metadata_close, &queue);
    CHECK(!pthread_create(&closer, NULL, stop, NULL));
    wait_marker(waiting);
    if (queue) empty(AMS_MEL_STREAM_STOPPED);
    release_callback(release);
    CHECK(!pthread_join(producer, NULL) && !pthread_join(closer, NULL));
    CHECK(!unsetenv("AMS_MEL_TEST_TRACK_COPY_BARRIER"));
    CHECK(!unsetenv("AMS_MEL_TEST_IMAGE_CANDIDATE_WAIT"));
    if (queue) empty(AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_track_metadata_close, &queue);
    detach();
    CHECK(!unlink(entered) && !unlink(waiting) && !unlink(release) && !rmdir(dir));
}

struct terminal_job {
    int close_owner;
    atomic_int returned;
    ams_mel_status_t status;
};

static void *terminate_image(void *arg)
{
    struct terminal_job *job = arg;
    job->status = job->close_owner ? ams_mel_ir_stream_close(&image, ARGS)
                                   : ams_mel_ir_stream_stop(image, ARGS);
    atomic_store(&job->returned, 1);
    return NULL;
}

static int recorded(const char *path, const char *event)
{
    FILE *file = fopen(path, "r");
    char line[128];
    int found = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file))
        if (!strcmp(line, event)) found = 1;
    CHECK(!ferror(file) && !fclose(file));
    return found;
}

/* Unlike race(), this barrier is after entry accounting but BEFORE admission.
 * Run each case in its own process because shutdown closes loader admission. */
static void parked_entry(const char *mode)
{
    const int drain = !strcmp(mode, "drain");
    struct terminal_job job = {.close_owner = !strcmp(mode, "close")};
    CHECK(drain || job.close_owner || !strcmp(mode, "stop"));
    char dir[] = "/tmp/ams-entry-XXXXXX";
    char base[128], entered[128], release[128], waiting[128], log[128];
    CHECK(mkdtemp(dir));
    snprintf(base, sizeof base, "%s/barrier", dir);
    snprintf(entered, sizeof entered, "%s/barrier.entered", dir);
    snprintf(release, sizeof release, "%s/barrier.release", dir);
    snprintf(waiting, sizeof waiting, "%s/draining", dir);
    snprintf(log, sizeof log, "%s/log", dir);
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", log, 1));
    open_emitter(drain ? "candidate43-race" : "candidate43-detach-fail");
    emit(); /* Leave one accepted event queued across terminal cleanup. */
    if (!drain) CALL(ams_mel_session_close, &session);
    CHECK(!setenv("AMS_MEL_TEST_TRACK_CALLBACK_BARRIER", base, 1));
    if (drain) CHECK(!setenv("AMS_MEL_TEST_IMAGE_CANDIDATE_DRAIN", waiting, 1));
    pthread_t producer, closer;
    CHECK(!pthread_create(&producer, NULL, deliver, NULL));
    wait_marker(entered);
    ams_mel_ir_metadata_counters_v1 counts;
    CALL(ams_mel_ir_track_metadata_get_counters, queue, &counts);
    CHECK(counts.events_received == 2 && !counts.events_dropped_queue_full);
    CHECK(!pthread_create(&closer, NULL, terminate_image, &job));
    if (drain) {
        wait_marker(waiting);
        CHECK(recorded(log, "channel_destroyed\n") && !atomic_load(&job.returned));
    } else {
        const int64_t limit = monotonic_ms() + 5000;
        while (!atomic_load(&job.returned) && monotonic_ms() < limit) sched_yield();
        if (!atomic_load(&job.returned)) {
            CHECK(recorded(log, "channel_detach_failed\n"));
            release_callback(release);
            CHECK(!pthread_join(producer, NULL) && !pthread_join(closer, NULL));
            fprintf(stderr, "%s: detach refused; terminal call missed deadline while parked; "
                            "returned after callback release (status %d)\n", mode, (int)job.status);
            _Exit(EXIT_FAILURE);
        }
        CHECK(job.status == AMS_MEL_PROVIDER_FAILED && image);
        CHECK(recorded(log, "channel_detach_failed\n") && !recorded(log, "channel_destroyed\n"));
        CHECK(!recorded(log, "control_destroyed\n") && !recorded(log, "library_unloaded\n"));
        CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
    }
    ams_mel_ir_track_metadata_event *event = receive(3);
    CALL(ams_mel_ir_track_metadata_event_close, &event);
    const ams_mel_status_t terminal = drain ? AMS_MEL_STREAM_STOPPED : AMS_MEL_PROVIDER_FAILED;
    empty(terminal);
    release_callback(release);
    CHECK(!pthread_join(producer, NULL) && !pthread_join(closer, NULL));
    CHECK(!unsetenv("AMS_MEL_TEST_TRACK_CALLBACK_BARRIER"));
    empty(terminal);
    if (drain) {
        CHECK(job.status == AMS_MEL_OK);
        CHECK(!unsetenv("AMS_MEL_TEST_IMAGE_CANDIDATE_DRAIN") && !unlink(waiting));
        detach();
    } else {
        CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
        /* Retry detaches the retained channel, but the stream stays failed. */
        CHECK(ams_mel_ir_stream_close(&image, ARGS) == AMS_MEL_PROVIDER_FAILED && !image);
    }
    CALL(ams_mel_shutdown, 10000);
    CHECK(recorded(log, "channel_detached\n") && recorded(log, "channel_destroyed\n"));
    CHECK(recorded(log, "control_destroyed\n") && recorded(log, "library_unloaded\n"));
    empty(terminal);
    CALL(ams_mel_ir_track_metadata_close, &queue);
    CHECK(!unsetenv("AMS_MEL_TEST_LIFETIME_LOG"));
    CHECK(!unlink(entered) && !unlink(release) && !unlink(log) && !rmdir(dir));
}

int main(int argc, char **argv)
{
    if (argc == 2) {
        parked_entry(argv[1]);
        return EXIT_SUCCESS;
    }
    CHECK(argc == 1);
    refuse("candidate43-absent", AMS_MEL_INITIALIZATION_FAILED, UINT32_MAX);
    refuse("candidate43-fail", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_FAIL);
    refuse("candidate43-bad-pointer", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_BAD_POINTER);
    refuse("candidate43-unimplemented", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED);
    refuse("candidate43-unsupported", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_NOT_SUPPORTED);
    refuse("candidate43-unknown", AMS_MEL_PROVIDER_FAILED, 77);
    refuse("candidate43-throw", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX);
    success("candidate43-control");
    success("candidate43-boundaries");
    success("candidate43-all");
    reentry();
    acquisition();
    attach("candidate43-control");
    CHECK(!setenv("AMS_MEL_TEST_CANDIDATE_ALLOCATION", "1", 1));
    CALL(ams_mel_ir_image_candidate_open, image, 1, &queue, NULL);
    CHECK(!unsetenv("AMS_MEL_TEST_CANDIDATE_ALLOCATION"));
    empty(AMS_MEL_PROVIDER_FAILED);
    CALL(ams_mel_ir_track_metadata_close, &queue);
    detach();
    race(0);
    race(1);
    CALL(ams_mel_shutdown, 10000);
    return EXIT_SUCCESS;
}
