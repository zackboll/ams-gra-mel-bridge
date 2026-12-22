#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, NULL, 0, NULL) == AMS_MEL_OK)
extern int ams_mel_test_comms_metadata_probe(ams_mel_ir_channel_comms_metadata *, unsigned, void (*)(void));
typedef int (*release_fn)(unsigned, unsigned);

/* Strict C11 signature checks for every new export; the existing records are
 * reused without adding any event allocation or changing layouts. */
static ams_mel_status_t (*const open_signature)(const ams_mel_ir_channel *, size_t,
    ams_mel_ir_channel_comms_metadata **, ams_mel_ir_return_t *, char *, size_t, size_t *) =
    ams_mel_ir_channel_comms_metadata_open;
static ams_mel_status_t (*const receive_signature)(const ams_mel_ir_channel_comms_metadata *, uint32_t,
    ams_mel_ir_channel_comms_test_report_v1 *, char *, size_t, size_t *) =
    ams_mel_ir_channel_comms_metadata_receive;
static ams_mel_status_t (*const counters_signature)(const ams_mel_ir_channel_comms_metadata *,
    ams_mel_ir_metadata_counters_v1 *, char *, size_t, size_t *) =
    ams_mel_ir_channel_comms_metadata_get_counters;
static ams_mel_status_t (*const close_signature)(ams_mel_ir_channel_comms_metadata **,
    char *, size_t, size_t *) = ams_mel_ir_channel_comms_metadata_close;
_Static_assert(sizeof(ams_mel_ir_channel_comms_test_report_v1) == 8, "two uint32 fields");
_Static_assert(sizeof(ams_mel_ir_metadata_counters_v1) == 24, "three uint64 counters");

static ams_mel_ir_health *health;
static ams_mel_ir_stream *image;
static ams_mel_ir_stacked *stacked;
static ams_mel_ir_scheduling *scheduling;
static ams_mel_ir_instrumentation *instrumentation;
static ams_mel_ir_track *track;
static ams_mel_ir_channel *view;
static ams_mel_ir_channel_comms_metadata *metadata;
static const char *lifetime_log;
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready = PTHREAD_COND_INITIALIZER;
static int entered, released;
static unsigned count(const char *, const char *);

static void independent_graphs(void)
{
    ams_mel_session *sessions[2] = {NULL};
    ams_mel_ir_c2 *senders[2] = {NULL};
    ams_mel_ir_health *channels[2] = {NULL};
    ams_mel_ir_channel *views[2] = {NULL};
    ams_mel_ir_channel_comms_metadata *streams[2] = {NULL};
    ams_mel_ir_c2_config_v1 c2 = {0};
    ams_mel_ir_health_config_v1 health_config = {0};
    c2.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL;
    health_config.channel_type = AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS;
    for (unsigned i = 0; i < 2; ++i) {
        ams_mel_ir_return_t returned = UINT32_MAX;
        CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, "common-meta-parity", "", &sessions[i]);
        CALL(ams_mel_ir_c2_open, sessions[i], &c2, &senders[i]);
        CALL(ams_mel_ir_health_open, sessions[i], &health_config, &channels[i]);
        CALL(ams_mel_ir_channel_from_health, channels[i], &views[i]);
        CALL(ams_mel_ir_channel_comms_metadata_open, views[i], 4, &streams[i], &returned);
        CHECK(returned == AMS_MEL_IR_RETURN_SUCCESS);
    }
    for (unsigned i = 0; i < 2; ++i) {
        const ams_mel_ir_channel_comms_test_request_v1 input = {100U + i, 4, 200U + i};
        ams_mel_ir_channel_comms_request *request = NULL;
        ams_mel_ir_channel_comms_test_result_v1 result;
        ams_mel_ir_channel_comms_test_report_v1 report;
        CALL(ams_mel_ir_c2_submit_comms_test, senders[i], &input, &request);
        CALL(ams_mel_ir_channel_comms_metadata_receive, streams[i], 0, &report);
        CHECK(report.command_id == input.command_id && report.request_id == input.request_id);
        if (i == 0) CHECK(ams_mel_ir_channel_comms_metadata_receive(streams[1], 0, &report,
            NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        CALL(ams_mel_ir_channel_comms_request_wait, request, 5000, &result);
        CALL(ams_mel_ir_channel_comms_request_close, &request);
        CALL(ams_mel_ir_channel_comms_metadata_close, &streams[i]);
        CALL(ams_mel_ir_channel_close, &views[i]);
        CALL(ams_mel_ir_health_close, &channels[i]);
        CALL(ams_mel_ir_c2_close, &senders[i]);
        CALL(ams_mel_session_close, &sessions[i]);
    }
}

static void barrier(void)
{
    CHECK(!pthread_mutex_lock(&mutex));
    entered = 1;
    CHECK(!pthread_cond_broadcast(&ready));
    while (!released) CHECK(!pthread_cond_wait(&ready, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}
static void reenter(void)
{
    ams_mel_ir_metadata_counters_v1 counters;
    CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
    CALL(ams_mel_ir_channel_close, &view);
}
static void close_typed(void)
{
    CALL(ams_mel_ir_health_close, &health);
    CALL(ams_mel_ir_stream_close, &image);
    CALL(ams_mel_ir_stacked_close, &stacked);
    CALL(ams_mel_ir_scheduling_close, &scheduling);
    CALL(ams_mel_ir_instrumentation_close, &instrumentation);
    CALL(ams_mel_ir_track_close, &track);
}
static void close_reentry(void)
{
    ams_mel_ir_channel_capability *capability = NULL;
    ams_mel_ir_channel_comms_metadata *duplicate = NULL;
    ams_mel_ir_return_t registration = UINT32_MAX;
    CALL(ams_mel_ir_channel_get_capabilities, view, &capability);
    CALL(ams_mel_ir_channel_capability_close, &capability);
    CHECK(ams_mel_ir_channel_comms_metadata_open(view, 1, &duplicate, &registration,
          NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!duplicate && registration == UINT32_MAX);
    CALL(ams_mel_ir_channel_close, &view);
    close_typed();
    CHECK(count(lifetime_log, "channel_detached\n") == 0);
}
static void *close_thread(void *unused)
{
    (void)unused;
    close_typed();
    return NULL;
}
static unsigned count(const char *path, const char *event)
{
    FILE *file = fopen(path, "r"); char line[256]; unsigned n = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file)) if (!strcmp(line, event)) ++n;
    CHECK(!fclose(file)); return n;
}
static void touch(const char *base, const char *suffix)
{
    char path[256]; FILE *file;
    CHECK(snprintf(path, sizeof path, "%s%s", base, suffix) > 0);
    file = fopen(path, "w"); CHECK(file); CHECK(!fclose(file));
}
static void check_report(uint32_t command, uint32_t request)
{
    ams_mel_ir_channel_comms_test_report_v1 report;
    CALL(ams_mel_ir_channel_comms_metadata_receive, metadata, 0, &report);
    CHECK(report.command_id == command && report.request_id == request);
}
static void pending_scheduling(const char *log, const char *which, ams_mel_session **session,
    const ams_mel_ir_c2_config_v1 *config)
{
    const int orphan = !strcmp(which, "scheduling-deferred-detach");
    const ams_mel_ir_channel_comms_test_request_v1 direct = {UINT32_MAX, 0xf0000002U, 0};
    const ams_mel_ir_channel_comms_test_request_v1 routed = {0, 3, 0x80000000U};
    ams_mel_ir_channel_comms_request *request = NULL, *route = NULL;
    ams_mel_ir_channel_comms_test_result_v1 result;
    ams_mel_ir_channel_comms_test_report_v1 saved;
    ams_mel_ir_metadata_counters_v1 counters;
    ams_mel_ir_c2 *c2 = NULL;
    ams_mel_ir_return_t returned = UINT32_MAX;
    release_fn release;
    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL);
    CHECK(pin);
    void *symbol = dlsym(pin, "mock_completion_release_family");
    CHECK(symbol); memcpy(&release, &symbol, sizeof release);

    CALL(ams_mel_ir_channel_submit_comms_test, view, &direct, &request);
    CALL(ams_mel_ir_channel_comms_metadata_receive, metadata, 0, &saved);
    CHECK(saved.command_id == UINT32_MAX && saved.request_id == 0);
    CHECK(ams_mel_ir_channel_comms_request_wait(request, 0, &result, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
    if (!orphan) {
        CALL(ams_mel_ir_scheduling_enable, scheduling);
        CALL(ams_mel_ir_channel_disable, view, &returned);
        CHECK(returned == AMS_MEL_IR_RETURN_SUCCESS);
        CHECK(ams_mel_ir_channel_comms_request_wait(request, 0, &result, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        check_report(UINT32_MAX, 0x80000000U);
        check_report(0, UINT32_MAX);
        CHECK(release(2, 1));
        CALL(ams_mel_ir_channel_comms_request_wait, request, 5000, &result);
        CHECK(result.command_id == direct.command_id && result.request_id == direct.request_id);
        CALL(ams_mel_ir_c2_open, *session, config, &c2);
        CALL(ams_mel_ir_c2_submit_comms_test, c2, &routed, &route);
        check_report(routed.command_id, routed.request_id);
        CHECK(ams_mel_ir_channel_comms_request_wait(route, 0, &result, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        CALL(ams_mel_ir_channel_comms_request_wait, request, 0, &result);
        CHECK(result.command_id == direct.command_id && result.request_id == direct.request_id);
        CALL(ams_mel_ir_channel_comms_request_close, &request);
        CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
        CHECK(counters.events_received == 4 && !counters.events_dropped_queue_full);
        CALL(ams_mel_ir_channel_comms_metadata_close, &metadata);
        CHECK(ams_mel_ir_channel_comms_request_wait(route, 0, &result, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        CALL(ams_mel_ir_channel_submit_comms_test, view, &direct, &request);
    }
    close_typed();
    CALL(ams_mel_ir_c2_close, &c2);
    CALL(ams_mel_session_close, session);
    CHECK(!dlclose(pin));
    CHECK(count(log, "channel_detached\n") == 0 && count(log, "library_unloaded\n") == 0);
    if (orphan) {
        ams_mel_ir_channel_comms_test_report_v1 unused;
        CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &unused, NULL, 0, NULL) == AMS_MEL_STREAM_STOPPED);
    }
    pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(pin && release(2, orphan ? 1U : 2U));
    if (route) {
        CALL(ams_mel_ir_channel_comms_request_wait, route, 5000, &result);
        CHECK(result.command_id == routed.command_id && result.request_id == routed.request_id);
        CALL(ams_mel_ir_channel_comms_request_close, &route);
    }
    CHECK(ams_mel_ir_channel_comms_request_wait(request, 5000, &result, NULL, 0, NULL) ==
          (orphan ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    CALL(ams_mel_ir_channel_comms_request_close, &request);
    CHECK(!dlclose(pin));
    if (orphan) {
        CHECK(count(log, "channel_detach_failed\n") == 1);
        CHECK(count(log, "scheduling_channel_destroyed\n") == 0 && count(log, "library_unloaded\n") == 0);
        CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &saved, NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
    } else CHECK(count(log, "channel_detached\n") == 2 && count(log, "library_unloaded\n") == 1);
    CHECK(saved.command_id == UINT32_MAX && saved.request_id == 0);
}
static void *concurrent_submit(void *argument)
{
    const unsigned i = *(const unsigned *)argument;
    ams_mel_ir_channel_comms_test_request_v1 input = {UINT32_MAX - i, 0, 0x80000000U + i};
    ams_mel_ir_channel_comms_request *request = NULL;
    ams_mel_ir_channel_comms_test_result_v1 result;
    CALL(ams_mel_ir_channel_submit_comms_test, view, &input, &request);
    CALL(ams_mel_ir_channel_comms_request_wait, request, 1000, &result);
    CHECK(result.command_id == input.command_id && result.request_id == input.request_id);
    CALL(ams_mel_ir_channel_comms_request_close, &request);
    return NULL;
}
int main(int argc, char **argv)
{
    ams_mel_session *session = NULL;
    ams_mel_ir_c2 *c2 = NULL;
    ams_mel_ir_c2_metadata *c2_metadata = NULL;
    ams_mel_ir_channel *second = NULL, *c2_view = NULL;
    ams_mel_ir_channel_comms_metadata *duplicate = NULL;
    ams_mel_ir_channel_comms_test_report_v1 report;
    ams_mel_ir_metadata_counters_v1 counters;
    ams_mel_ir_return_t registration = UINT32_MAX;
    ams_mel_ir_health_config_v1 hc = {0};
    ams_mel_ir_stacked_config_v1 sc = {0};
    ams_mel_ir_image_control_config_v1 ic = {0};
    ams_mel_ir_stream_config_v1 ac = {0};
    ams_mel_ir_c2_config_v1 cc = {0};
    ams_mel_ir_scheduling_config_v1 sched = {0};
    ams_mel_ir_instrumentation_config_v1 instr = {0};
    ams_mel_ir_track_config_v1 tc = {0};
    char scenario[80], log[] = "/tmp/ams-comms-log-XXXXXX", base[] = "/tmp/ams-comms-gate-XXXXXX";
    const char *which; unsigned family, i; int fd; void *pin = NULL;
    if (argc == 2 && !strcmp(argv[1], "independent-graphs")) {
        independent_graphs();
        return EXIT_SUCCESS;
    }
    CHECK(argc == 3); which = argv[2];
    CHECK(open_signature && receive_signature && counters_signature && close_signature);
    CHECK(snprintf(scenario, sizeof scenario, "common-meta-%s", which) > 0);
    if (!strcmp(which, "reentry")) strcpy(scenario, "common-meta-parity");
    if (!strcmp(which, "async")) strcpy(scenario, "common-meta-guarded");
    if (!strcmp(which, "async-typed")) strcpy(scenario, "common-meta-guarded-typed");
    fd = mkstemp(log); CHECK(fd >= 0); CHECK(!close(fd));
    fd = mkstemp(base); CHECK(fd >= 0); CHECK(!close(fd)); CHECK(!unlink(base));
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", log, 1));
    lifetime_log = log;
    CHECK(!setenv("AMS_MEL_TEST_COMMS_BARRIER", base, 1));
    if (!strcmp(which, "register-reentry")) {
        void (*install)(void (*)(void)); void *symbol;
        pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL); CHECK(pin);
        symbol = dlsym(pin, "mock_comms_reentry"); CHECK(symbol); memcpy(&install, &symbol, sizeof install);
        install(close_reentry);
    }
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    CHECK(ams_mel_ir_channel_comms_metadata_open(NULL, 1, &metadata, &registration, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_channel_comms_metadata_receive(NULL, 0, &report, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_channel_comms_metadata_get_counters(NULL, &counters, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_channel_comms_metadata_close(NULL, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    hc.channel_type = AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS;
    sc.channel_type = AMS_MEL_IR_CHANNEL_STACKED_IMAGE;
    ic.channel_type = ac.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
    cc.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL;
    sched.channel_type = AMS_MEL_IR_CHANNEL_SCHEDULING;
    instr.channel_type = AMS_MEL_IR_CHANNEL_INSTRUMENTATION;
    tc.channel_type = AMS_MEL_IR_CHANNEL_IRST_TRACK;
    const int instrumented = !strcmp(argv[1], "instrumentation");
    const int tracked = !strcmp(argv[1], "track");
    if (tracked) {
        family = AMS_MEL_IR_CHANNEL_IRST_TRACK; /* pinned ordinal in mock's routing table only */
        CALL(ams_mel_ir_track_open, session, &tc, &track);
        CALL(ams_mel_ir_channel_from_track, track, &view);
        CALL(ams_mel_ir_channel_from_track, track, &second);
    } else if (instrumented) {
        family = AMS_MEL_IR_CHANNEL_INSTRUMENTATION; /* mock routing selector */
        CALL(ams_mel_ir_instrumentation_open, session, &instr, &instrumentation);
        CALL(ams_mel_ir_channel_from_instrumentation, instrumentation, &view);
        CALL(ams_mel_ir_channel_from_instrumentation, instrumentation, &second);
    } else if (!strcmp(argv[1], "scheduling")) {
        family = 3; CALL(ams_mel_ir_scheduling_open, session, &sched, &scheduling);
        CALL(ams_mel_ir_channel_from_scheduling, scheduling, &view);
        CALL(ams_mel_ir_channel_from_scheduling, scheduling, &second);
    } else if (!strcmp(argv[1], "health")) {
        family = 4; CALL(ams_mel_ir_health_open, session, &hc, &health);
        CALL(ams_mel_ir_channel_from_health, health, &view);
        CALL(ams_mel_ir_channel_from_health, health, &second);
    } else if (!strcmp(argv[1], "stacked")) {
        family = 6; CALL(ams_mel_ir_stacked_open, session, &sc, &stacked);
        CALL(ams_mel_ir_channel_from_stacked, stacked, &view);
        CALL(ams_mel_ir_channel_from_stacked, stacked, &second);
    } else {
        family = 1;
        if (!strcmp(argv[1], "acquisition")) {
            ac.buffer_count = 3; ac.buffer_size = 1024; ac.queue_capacity = 4;
            CALL(ams_mel_ir_stream_open, session, &ac, &image);
        } else CALL(ams_mel_ir_image_control_open, session, &ic, &image);
        CALL(ams_mel_ir_channel_from_stream, image, &view);
        CALL(ams_mel_ir_channel_from_stream, image, &second);
    }
    if (!strcmp(which, "disable-fail") || !strcmp(which, "enabled") || !strcmp(which, "scheduling-sticky-disable")) {
        if (health) CALL(ams_mel_ir_health_enable, health);
        if (stacked) CALL(ams_mel_ir_stacked_enable, stacked);
        if (image) CALL(ams_mel_ir_stream_start, image);
        if (scheduling) CALL(ams_mel_ir_scheduling_enable, scheduling);
        if (instrumentation) CALL(ams_mel_ir_instrumentation_enable, instrumentation);
        if (track) CALL(ams_mel_ir_track_enable, track);
    }
    CHECK(ams_mel_ir_channel_comms_metadata_open(view, 0, &metadata, &registration, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_channel_comms_metadata_open(view, 2, NULL, &registration, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_channel_comms_metadata_open(view, 2, &metadata, NULL, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_channel_comms_metadata_open(view, 2, &metadata, &registration, NULL, 1, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_channel_comms_metadata_open(view, SIZE_MAX, &metadata, &registration, NULL, 0, NULL) == AMS_MEL_INTERNAL_ERROR);
    CHECK(!metadata && count(log, "common_comms_registration\n") == 0);
    if (!strcmp(which, "expired")) {
        close_typed();
        CHECK(ams_mel_ir_channel_comms_metadata_open(view, 2, &metadata, &registration, NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
        CHECK(!metadata && count(log, "common_comms_registration\n") == 0);
        goto done;
    }
    if (!strcmp(which, "zero")) {
        ams_mel_ir_channel_capability *capability = NULL;
        const ams_mel_ir_channel_capability_v1 *cap = NULL;
        CALL(ams_mel_ir_channel_get_capabilities, view, &capability);
        CALL(ams_mel_ir_channel_capability_view, capability, &cap);
        CHECK(!cap->height && !cap->width && !cap->bit_depth && !cap->row_pitch &&
              !cap->buffer_size && !cap->image_size && !cap->number_of_bands);
        CALL(ams_mel_ir_channel_capability_close, &capability);
    }
    {
        ams_mel_status_t status = ams_mel_ir_channel_comms_metadata_open(view, 2, &metadata, &registration, NULL, 0, NULL);
        ams_mel_ir_return_t expected = AMS_MEL_IR_RETURN_SUCCESS;
        if (!strcmp(which, "refuse")) expected = AMS_MEL_IR_RETURN_NOT_SUPPORTED;
        if (!strcmp(which, "fail") || !strcmp(which, "partial")) expected = AMS_MEL_IR_RETURN_FAIL;
        if (!strcmp(which, "not-implemented")) expected = AMS_MEL_IR_RETURN_NOT_IMPLEMENTED;
        if (!strcmp(which, "bad-pointer")) expected = AMS_MEL_IR_RETURN_BAD_POINTER;
        if (!strcmp(which, "unknown") || !strcmp(which, "throw")) expected = UINT32_MAX;
        const int failed = expected != AMS_MEL_IR_RETURN_SUCCESS;
        const int closed_in_registration = (instrumented || tracked) && !strcmp(which, "register-reentry");
        CHECK(status == (!strcmp(which, "throw") ? AMS_MEL_PROVIDER_EXCEPTION :
                        failed || closed_in_registration ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
        CHECK((metadata != NULL) == !(failed || closed_in_registration));
        CHECK(registration == expected);
        CHECK(ams_mel_ir_channel_comms_metadata_open(second, 2, &duplicate, &registration, NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
        CHECK(!duplicate); CHECK(count(log, "common_comms_registration\n") == 1);
        if (failed) {
            if (scheduling) {
                ams_mel_ir_channel_capability *capability = NULL;
                CALL(ams_mel_ir_channel_get_capabilities, second, &capability);
                CALL(ams_mel_ir_channel_capability_close, &capability);
                CALL(ams_mel_ir_scheduling_enable, scheduling);
            }
            if (instrumentation) {
                ams_mel_ir_instrumentation_metadata *reports = NULL;
                CALL(ams_mel_ir_instrumentation_metadata_open, instrumentation, 2, &reports);
                CALL(ams_mel_ir_instrumentation_enable, instrumentation);
                CALL(ams_mel_ir_instrumentation_metadata_close, &reports);
                CHECK(count(log, "instrumentation_callback_registered\n") == 1);
            }
            if (track) {
                ams_mel_ir_track_metadata *reports = NULL;
                ams_mel_ir_track_metadata_event *event = NULL;
                CALL(ams_mel_ir_track_metadata_open, track, 2, &reports);
                CALL(ams_mel_ir_track_metadata_receive, reports, 1000, &event);
                CALL(ams_mel_ir_track_metadata_event_close, &event);
                CALL(ams_mel_ir_track_enable, track);
                CALL(ams_mel_ir_track_metadata_close, &reports);
                CHECK(count(log, "track_report_registered\n") == 1);
            }
            goto done;
        }
    }
    if (metadata) {
        CHECK(registration == AMS_MEL_IR_RETURN_SUCCESS);
        CHECK(ams_mel_ir_channel_comms_metadata_open(view, 2, &metadata, &registration, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
        CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, NULL, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
        CHECK(ams_mel_ir_channel_comms_metadata_get_counters(metadata, NULL, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    }
    if (!strcmp(which, "register-reentry")) {
        CHECK(!health && !image && !stacked && !scheduling && !instrumentation && !track && !view);
        CHECK(count(log, "common_comms_registration_callback_returned\n") == 1);
        CHECK(count(log, "channel_detached\n") == 1);
        if (instrumented || tracked) CHECK(!metadata);
        else {
            CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &report, NULL, 0, NULL) == AMS_MEL_STREAM_STOPPED);
            CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
            CHECK(counters.events_received == 1 && !counters.events_dropped_queue_full && !counters.malformed_or_unsupported);
        }
    } else if (!strcmp(which, "scheduling-pending") || !strcmp(which, "scheduling-deferred-detach")) {
        pending_scheduling(log, which, &session, &cc);
    } else if (!strcmp(which, "disable-fail") || !strcmp(which, "detach-fail") ||
               !strcmp(which, "scheduling-sticky-disable")) {
        ams_mel_status_t status;
        if (!strcmp(which, "scheduling-sticky-disable")) {
            CHECK(ams_mel_ir_channel_disable(view, &registration, NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
            CHECK(registration == AMS_MEL_IR_RETURN_FAIL);
            CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &report, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        }
        if (health) status = ams_mel_ir_health_close(&health, NULL, 0, NULL);
        else if (stacked) status = ams_mel_ir_stacked_close(&stacked, NULL, 0, NULL);
        else if (scheduling) status = ams_mel_ir_scheduling_close(&scheduling, NULL, 0, NULL);
        else if (instrumentation) status = ams_mel_ir_instrumentation_close(&instrumentation, NULL, 0, NULL);
        else if (track) status = ams_mel_ir_track_close(&track, NULL, 0, NULL);
        else status = ams_mel_ir_stream_close(&image, NULL, 0, NULL);
        CHECK(status == AMS_MEL_PROVIDER_FAILED);
        CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &report, NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
        CHECK(count(log, "library_unloaded\n") == 0);
        if (!strcmp(which, "detach-fail")) CHECK(health || stacked || image || scheduling || instrumentation || track);
        if (!strcmp(which, "scheduling-sticky-disable")) CHECK(count(log, "scheduling_disabled\n") == 1);
        if (image) {
            /* Image preserves the poisoned cleanup result even after a retry
             * succeeds physically. Do not weaken that established contract. */
            CHECK(ams_mel_ir_stream_close(&image, NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
            CHECK(!image);
        } else close_typed();
    } else if (!strcmp(which, "sync")) {
        close_typed();
        if (tracked) {
            CALL(ams_mel_session_close, &session);
            CHECK(count(log, "library_unloaded\n") == 1);
        }
        check_report(0xabcdef01U, 0xfedcba98U);
        CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &report, NULL, 0, NULL) == AMS_MEL_STREAM_STOPPED);
    } else if (!strcmp(which, "null")) {
        CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
        CHECK(counters.events_received == 1 && counters.malformed_or_unsupported == 1);
    } else if (!strcmp(which, "overflow")) {
        check_report(0x80000000U, 0xf0000000U); check_report(0x80000001U, 0xf0000001U);
        CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
        CHECK(counters.events_received == 6 && counters.events_dropped_queue_full == 4);
    } else if (!strcmp(which, "concurrent")) {
        pthread_t threads[8]; unsigned indices[8];
        for (i = 0; i < 8; ++i) { indices[i] = i; CHECK(!pthread_create(&threads[i], NULL, concurrent_submit, &indices[i])); }
        for (i = 0; i < 8; ++i) CHECK(!pthread_join(threads[i], NULL));
        CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
        CHECK(counters.events_received == 8 && counters.events_dropped_queue_full == 6);
        for (i = 0; i < 2; ++i) {
            CALL(ams_mel_ir_channel_comms_metadata_receive, metadata, 0, &report);
            CHECK(report.command_id >= UINT32_MAX - 7);
            CHECK(report.request_id == 0x80000000U + (UINT32_MAX - report.command_id));
        }
    } else if (!strcmp(which, "async") || !strcmp(which, "async-typed")) {
        pthread_t closer;
        int typed = !strcmp(which, "async-typed");
        CHECK(ams_mel_test_comms_metadata_probe(metadata, 1, barrier));
        touch(base, ".start");
        CHECK(!pthread_mutex_lock(&mutex));
        while (!entered) CHECK(!pthread_cond_wait(&ready, &mutex));
        CHECK(!pthread_mutex_unlock(&mutex));
        if (typed) {
            CHECK(!pthread_create(&closer, NULL, close_thread, NULL));
            CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 5000, &report, NULL, 0, NULL) == AMS_MEL_STREAM_STOPPED);
            while (!count(log, "channel_detached\n")) sched_yield();
            CHECK(count(log, "library_unloaded\n") == 0);
        } else CALL(ams_mel_ir_channel_comms_metadata_close, &metadata);
        CHECK(!pthread_mutex_lock(&mutex)); released = 1; CHECK(!pthread_cond_broadcast(&ready)); CHECK(!pthread_mutex_unlock(&mutex));
        if (typed) CHECK(!pthread_join(closer, NULL));
        close_typed(); CHECK(count(log, "common_comms_callback_returned\n") == 1);
        if (typed) {
            CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
            CHECK(counters.events_received == 2 && !counters.events_dropped_queue_full &&
                  counters.malformed_or_unsupported == 1);
        }
    } else {
        CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &report, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 1, &report, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        if (!strcmp(which, "held")) { pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL); CHECK(pin); }
        if (!strcmp(which, "saturation")) CHECK(ams_mel_test_comms_metadata_probe(metadata, 0, NULL));
        if (!strcmp(which, "reentry")) CHECK(ams_mel_test_comms_metadata_probe(metadata, 1, reenter));
        CALL(ams_mel_ir_c2_open, session, &cc, &c2);
        CALL(ams_mel_ir_channel_from_c2, c2, &c2_view);
        CHECK(ams_mel_ir_channel_comms_metadata_open(c2_view, 2, &duplicate, &registration, NULL, 0, NULL) == AMS_MEL_PROVIDER_FAILED);
        CALL(ams_mel_ir_c2_metadata_open, c2, 2, &c2_metadata);
        CALL(ams_mel_ir_c2_metadata_register_comms_test, c2_metadata);
        for (i = 0; i < (!strcmp(which, "saturation") ? 4U : 2U); ++i) {
            ams_mel_ir_channel_comms_test_request_v1 request = {0x80000001U + i, family, 0xf0000003U + i};
            ams_mel_ir_channel_comms_request *pending = NULL;
            ams_mel_ir_channel_comms_test_result_v1 result;
            if (i == 0) CALL(ams_mel_ir_channel_submit_comms_test, second, &request, &pending);
            else CALL(ams_mel_ir_c2_submit_comms_test, c2, &request, &pending);
            if (strcmp(which, "future-only") && strcmp(which, "saturation")) check_report(request.command_id, request.request_id);
            if (!strcmp(which, "held") && i == 0) {
                release_fn release; void *symbol;
                CHECK(ams_mel_ir_channel_comms_request_wait(pending, 0, &result, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
                close_typed(); CALL(ams_mel_session_close, &session);
                symbol = dlsym(pin, "mock_completion_release_family"); CHECK(symbol); memcpy(&release, &symbol, sizeof release);
                CHECK(release(family == 6 ? 14 : 2, 1));
            }
            CALL(ams_mel_ir_channel_comms_request_wait, pending, 1000, &result);
            CHECK(result.command_id == request.command_id && result.request_id == request.request_id);
            CALL(ams_mel_ir_channel_comms_request_close, &pending);
            if (!strcmp(which, "held")) break;
        }
        if (!strcmp(which, "saturation")) {
            CALL(ams_mel_ir_channel_comms_metadata_get_counters, metadata, &counters);
            CHECK(counters.events_received == UINT64_MAX && counters.events_dropped_queue_full == UINT64_MAX &&
                  counters.malformed_or_unsupported == UINT64_MAX);
            check_report(0x80000001U, 0xf0000003U); check_report(0x80000002U, 0xf0000004U);
        } else if (strcmp(which, "held")) {
            CHECK(ams_mel_ir_channel_comms_metadata_receive(metadata, 0, &report, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
        }
        if ((family == 3 || instrumented || tracked) && !strcmp(which, "parity")) {
            // Keep duplicate and descending IDs in FIFO, without routing by the direct selector.
            const ams_mel_ir_channel_comms_test_request_v1 requests[] = {
                {UINT32_MAX, UINT32_MAX, 0}, {UINT32_MAX, UINT32_MAX, 0}, {0, UINT32_MAX, UINT32_MAX}};
            for (i = 0; i < 3; ++i) {
                ams_mel_ir_channel_comms_request *request = NULL;
                ams_mel_ir_channel_comms_test_result_v1 result;
                CALL(ams_mel_ir_channel_submit_comms_test, second, &requests[i], &request);
                if (i == 1) check_report(UINT32_MAX, 0);
                CALL(ams_mel_ir_channel_comms_request_wait, request, 5000, &result);
                CHECK(result.command_id == requests[i].command_id && result.request_id == requests[i].request_id);
                CALL(ams_mel_ir_channel_comms_request_close, &request);
            }
            check_report(UINT32_MAX, 0); check_report(0, UINT32_MAX);
        }
        {
            ams_mel_ir_c2_metadata_event *wrong_channel = NULL;
            CHECK(ams_mel_ir_c2_metadata_receive(c2_metadata, 0, &wrong_channel, NULL, 0, NULL) == AMS_MEL_TIMEOUT);
            CHECK(!wrong_channel);
        }
        CALL(ams_mel_ir_c2_metadata_close, &c2_metadata); CALL(ams_mel_ir_channel_close, &c2_view); CALL(ams_mel_ir_c2_close, &c2);
    }
done:
    if (!strcmp(which, "owner-first")) CALL(ams_mel_ir_channel_comms_metadata_close, &metadata);
    CALL(ams_mel_ir_channel_close, &view); CALL(ams_mel_ir_channel_close, &second);
    close_typed(); CALL(ams_mel_session_close, &session);
    CALL(ams_mel_ir_channel_comms_metadata_close, &metadata); CALL(ams_mel_ir_channel_comms_metadata_close, &metadata);
    if (pin) CHECK(!dlclose(pin));
    if (!strcmp(which, "partial") || !strcmp(which, "throw"))
        CHECK(count(log, "common_comms_partial_callback_at_destruction\n") == 1);
    CHECK(count(log, "library_unloaded\n") == (unsigned)!!strcmp(which, "scheduling-deferred-detach"));
    CHECK(!unlink(log));
    { char path[256]; snprintf(path, sizeof path, "%s.start", base); (void)unlink(path); }
    return 0;
}
