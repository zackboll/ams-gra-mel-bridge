#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define CALL(fn, ...) do { CHECK(fn(__VA_ARGS__, NULL, 0, NULL) == AMS_MEL_OK); } while (0)

enum selection_bit {
    REPORT = AMS_MEL_IR_TRACK_SELECT_IRST_TRACK_REPORT,
    CANDIDATE = AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_MESSAGE,
    REQUEST = AMS_MEL_IR_TRACK_SELECT_REQUEST_SYSTEM_TRACK_DATA,
    PREPROC = AMS_MEL_IR_TRACK_SELECT_CANDIDATE_OBJECT_PREPROC_MESSAGE,
    ALL = REPORT | CANDIDATE | REQUEST | PREPROC
};

extern size_t ams_mel_test_track_metadata_copies(void);

struct graph { ams_mel_session *session; ams_mel_ir_track *track; };
static char log_path[] = "/tmp/ams-track-selection-XXXXXX";

static void open_graph(struct graph *g, const char *scenario)
{
    const ams_mel_ir_track_config_v1 config = {.channel_type = AMS_MEL_IR_CHANNEL_IRST_TRACK};
    FILE *log = fopen(log_path, "w");
    CHECK(log && fclose(log) == 0);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &g->session);
    CALL(ams_mel_ir_track_open, g->session, &config, &g->track);
}

static void close_graph(struct graph *g)
{
    CALL(ams_mel_ir_track_close, &g->track);
    CALL(ams_mel_session_close, &g->session);
    CHECK(!g->track && !g->session);
}

static unsigned count(const char *event)
{
    FILE *log = fopen(log_path, "r");
    unsigned seen = 0;
    char line[256];
    CHECK(log);
    while (fgets(line, sizeof line, log)) if (strcmp(line, event) == 0) ++seen;
    CHECK(!ferror(log) && fclose(log) == 0);
    return seen;
}

static void check_trace(const char *prefix, uint32_t expected)
{
    FILE *log = fopen(log_path, "r");
    const size_t length = strlen(prefix);
    char line[256];
    uint32_t next = REPORT;
    CHECK(log);
    while (fgets(line, sizeof line, log)) {
        if (strncmp(line, prefix, length) != 0) continue;
        while (next <= PREPROC && !(expected & next)) next <<= 1U;
        CHECK(next <= PREPROC && line[length] == '0' + (int)next && strcmp(line + length + 1U, "\n") == 0);
        expected &= ~next;
        next <<= 1U;
    }
    CHECK(!expected && !ferror(log) && fclose(log) == 0);
}

static void check_value(ams_mel_ir_track_metadata_event *event, uint32_t bit)
{
    const ams_mel_ir_track_metadata_event_v3 *view = NULL;
    CALL(ams_mel_ir_track_metadata_event_view_v3, event, &view);
    CHECK(view);
    switch (bit) {
    case REPORT:
        CHECK(view->base.base.kind == AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT);
        CHECK(view->base.base.track_report.activity_id == UINT32_C(0xF1234567));
        break;
    case CANDIDATE:
        CHECK(view->base.base.kind == AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE);
        CHECK(view->base.candidate_object_message.candidate_objects.size == 3U);
        CHECK(view->base.candidate_object_message.candidate_objects.data);
        break;
    case REQUEST:
        CHECK(view->base.base.kind == AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA);
        CHECK(view->base.base.request_system_track_data.track_id == UINT32_C(0xE3456789));
        break;
    case PREPROC:
        CHECK(view->base.base.kind == AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE);
        CHECK(view->candidate_object_preproc_message.candidate_object_preprocs.size == 2U);
        CHECK(view->candidate_object_preproc_message.candidate_object_preprocs.data);
        break;
    default: CHECK(0);
    }
}

static void counters(ams_mel_ir_track_metadata *owner, uint64_t received, uint64_t dropped)
{
    ams_mel_ir_metadata_counters_v1 value;
    CALL(ams_mel_ir_track_metadata_get_counters, owner, &value);
    CHECK(value.events_received == received && value.events_dropped_queue_full == dropped &&
          value.malformed_or_unsupported == 0);
}

static void mask_case(uint32_t mask, const char *scenario, int legacy, uint32_t capacity)
{
    struct graph g = {0};
    ams_mel_ir_track_metadata *owner = NULL, *duplicate = NULL;
    ams_mel_ir_track_metadata_event *events[4] = {0}, *empty = NULL;
    unsigned queued = 0, received = 0;
    char diagnostic[128];
    open_graph(&g, scenario);
    if (legacy) {
        CALL(ams_mel_ir_track_metadata_open, g.track, capacity, &owner);
        CHECK(ams_mel_ir_track_metadata_open_v2(g.track, capacity, REPORT, &duplicate, NULL, 0, NULL) ==
              AMS_MEL_INVALID_ARGUMENT);
    } else {
        const uint32_t invalid[] = {0, ALL | (UINT32_C(1) << 31U)};
        for (size_t i = 0; i < sizeof invalid / sizeof *invalid; ++i) {
            CHECK(ams_mel_ir_track_metadata_open_v2(g.track, capacity, invalid[i], &owner,
                                                   diagnostic, sizeof diagnostic, NULL) == AMS_MEL_INVALID_ARGUMENT);
            CHECK(!owner && strcmp(diagnostic, "invalid Track metadata selection") == 0);
        }
        if (strstr(scenario, "-unadvertised")) {
            CHECK(ams_mel_ir_track_metadata_open_v2(g.track, capacity, ALL, &owner,
                                                   diagnostic, sizeof diagnostic, NULL) == AMS_MEL_INVALID_ARGUMENT);
            CHECK(!owner && strcmp(diagnostic, "CandidateObjectMessage is not advertised by the Track channel") == 0);
        }
        check_trace("track_select_register_", 0);
        CALL(ams_mel_ir_track_metadata_open_v2, g.track, capacity, mask, &owner);
        CHECK(ams_mel_ir_track_metadata_open(g.track, capacity, &duplicate, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    }
    CHECK(!duplicate);
    check_trace("track_select_register_", mask);
    CHECK(!count("common_comms_registration\n") && !count("track_data_update_sent\n") &&
          !count("track_system_track_data_response_sent\n"));
    for (uint32_t bit = REPORT; bit <= PREPROC; bit <<= 1U) {
        if (!(mask & bit)) continue;
        ++received;
        if (queued == capacity) continue;
        CALL(ams_mel_ir_track_metadata_receive, owner, 0, &events[queued]);
        check_value(events[queued++], bit);
    }
    counters(owner, received, received - queued);
    CHECK(ams_mel_ir_track_metadata_receive(owner, 0, &empty, NULL, 0, NULL) == AMS_MEL_TIMEOUT && !empty);
    close_graph(&g);
    CHECK(ams_mel_ir_track_metadata_receive(owner, 0, &empty, NULL, 0, NULL) == AMS_MEL_STREAM_STOPPED && !empty);
    CALL(ams_mel_ir_track_metadata_close, &owner);
    queued = 0;
    for (uint32_t bit = REPORT; bit <= PREPROC; bit <<= 1U) {
        if (!(mask & bit) || !events[queued]) continue;
        check_value(events[queued], bit);
        CALL(ams_mel_ir_track_metadata_event_close, &events[queued]);
        if (++queued == capacity) break;
    }
}

static void refusal_case(uint32_t bit, const char *mode, const char *message, int legacy,
                         ams_mel_status_t status)
{
    struct graph g = {0};
    ams_mel_ir_track_metadata *owner = NULL;
    char scenario[96], diagnostic[128];
    CHECK(snprintf(scenario, sizeof scenario, "track-metadata-select-%s-%u", mode, bit) > 0);
    open_graph(&g, scenario);
    CALL(ams_mel_ir_track_enable, g.track);
    const size_t before = ams_mel_test_track_metadata_copies();
    const ams_mel_status_t result = legacy
        ? ams_mel_ir_track_metadata_open(g.track, 8, &owner, diagnostic, sizeof diagnostic, NULL)
        : ams_mel_ir_track_metadata_open_v2(g.track, 8, ALL, &owner, diagnostic, sizeof diagnostic, NULL);
    const uint32_t attempted = status == AMS_MEL_OK ? ALL : (bit | (bit - 1U));
    const uint32_t copied = attempted & (strcmp(mode, "unsupported") == 0 ? ~bit : UINT32_MAX);
    CHECK(result == status && strcmp(diagnostic, message) == 0 && ((status == AMS_MEL_OK) == (owner != NULL)));
    check_trace("track_select_register_", attempted);
    CHECK(ams_mel_test_track_metadata_copies() > before);
    if (owner) CALL(ams_mel_ir_track_metadata_close, &owner);
    CHECK(ams_mel_ir_track_metadata_open(g.track, 8, &owner, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT && !owner);
    CHECK(ams_mel_ir_track_metadata_open_v2(g.track, 8, REPORT, &owner, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT && !owner);
    const size_t after = ams_mel_test_track_metadata_copies();
    close_graph(&g);
    check_trace("track_select_late_", copied);
    CHECK(ams_mel_test_track_metadata_copies() == after);
}

static void allocation_case(void)
{
    struct graph g = {0};
    ams_mel_ir_track_metadata *owner = NULL;
    char diagnostic[96];
    open_graph(&g, "track-metadata-select");
    CALL(ams_mel_ir_track_enable, g.track);
    CHECK(setenv("AMS_MEL_TEST_TRACK_METADATA_OWNER_ALLOCATION_FAILURE", "1", 1) == 0);
    const size_t before = ams_mel_test_track_metadata_copies();
    CHECK(ams_mel_ir_track_metadata_open_v2(g.track, 8, ALL, &owner, diagnostic, sizeof diagnostic, NULL) ==
          AMS_MEL_INTERNAL_ERROR);
    CHECK(unsetenv("AMS_MEL_TEST_TRACK_METADATA_OWNER_ALLOCATION_FAILURE") == 0);
    CHECK(!owner && strcmp(diagnostic, "Track metadata allocation failed") == 0);
    CHECK(ams_mel_ir_track_metadata_open(g.track, 8, &owner, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT && !owner);
    check_trace("track_select_register_", ALL);
    close_graph(&g);
    check_trace("track_select_late_", ALL);
    CHECK(ams_mel_test_track_metadata_copies() == before + 4U);
}

static void active_case(void)
{
    struct graph g = {0};
    ams_mel_ir_track_metadata *owner = NULL;
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_track_metadata_event *event = NULL;
    open_graph(&g, "track-metadata-select");
    CALL(ams_mel_ir_track_enable, g.track);
    const size_t before = ams_mel_test_track_metadata_copies();
    CALL(ams_mel_ir_track_metadata_open_v2, g.track, 2, PREPROC, &owner);
    CALL(ams_mel_ir_channel_from_track, g.track, &view);
    ams_mel_ir_return_t provider_return = UINT32_MAX;
    CALL(ams_mel_ir_channel_disable, view, &provider_return);
    CHECK(provider_return == AMS_MEL_IR_RETURN_SUCCESS);
    CHECK(ams_mel_test_track_metadata_copies() == before + 2U);
    CALL(ams_mel_ir_track_enable, g.track);
    counters(owner, 2, 0);
    check_trace("track_select_register_", PREPROC);
    check_trace("track_select_late_", PREPROC);
    for (unsigned i = 0; i < 2; ++i) {
        CALL(ams_mel_ir_track_metadata_receive, owner, 0, &event);
        check_value(event, PREPROC);
        CALL(ams_mel_ir_track_metadata_event_close, &event);
    }
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_track_metadata_close, &owner);
    close_graph(&g);
    CHECK(count("track_select_late_8\n") == 2 && ams_mel_test_track_metadata_copies() == before + 2U);
}

static void independent_case(void)
{
    struct graph g = {0};
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_channel_comms_metadata *comms = NULL;
    ams_mel_ir_channel_comms_test_report_v1 report;
    ams_mel_ir_stream *image = NULL;
    ams_mel_ir_track_metadata *track_queue = NULL, *candidate = NULL, *preproc = NULL;
    ams_mel_ir_track_metadata_event *event = NULL;
    const ams_mel_ir_stream_config_v1 config = {.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE,
        .buffer_count = 1, .buffer_size = 16, .queue_capacity = 2};
    open_graph(&g, "track-metadata-select-independent");
    CALL(ams_mel_ir_stream_open, g.session, &config, &image);
    CALL(ams_mel_ir_track_metadata_open_v2, g.track, 4, REQUEST, &track_queue);
    CHECK(!count("common_comms_registration\n"));
    CALL(ams_mel_ir_image_candidate_open, image, 4, &candidate, NULL);
    CALL(ams_mel_ir_image_candidate_preproc_open, image, 4, &preproc, NULL);
    CALL(ams_mel_ir_channel_from_track, g.track, &view);
    ams_mel_ir_return_t registration = UINT32_MAX;
    CALL(ams_mel_ir_channel_comms_metadata_open, view, 4, &comms, &registration);
    CHECK(registration == AMS_MEL_IR_RETURN_SUCCESS && count("common_comms_registration\n") == 1);
    check_trace("track_select_register_", REQUEST);
    CALL(ams_mel_ir_track_metadata_close, &track_queue);
    CALL(ams_mel_ir_channel_comms_metadata_receive, comms, 0, &report);
    CHECK(report.command_id == UINT32_C(0xabcdef01) && report.request_id == UINT32_C(0xfedcba98));
    CALL(ams_mel_ir_track_metadata_receive, candidate, 0, &event);
    check_value(event, CANDIDATE);
    CALL(ams_mel_ir_track_metadata_event_close, &event);
    CALL(ams_mel_ir_track_metadata_receive, preproc, 0, &event);
    check_value(event, PREPROC);
    CALL(ams_mel_ir_track_metadata_event_close, &event);
    CALL(ams_mel_ir_track_metadata_close, &candidate);
    CALL(ams_mel_ir_track_metadata_close, &preproc);
    CALL(ams_mel_ir_channel_comms_metadata_close, &comms);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_stream_close, &image);
    close_graph(&g);
}

static void install_hook(void (*hook)(unsigned))
{
    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL);
    CHECK(pin);
    void *symbol = dlsym(pin, "mock_track_metadata_hook");
    void (*configure)(void (*)(unsigned));
    CHECK(symbol && sizeof symbol == sizeof configure);
    memcpy(&configure, &symbol, sizeof configure);
    configure(hook);
    CHECK(dlclose(pin) == 0); /* No test DSO reference may mask early unload. */
}

static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready = PTHREAD_COND_INITIALIZER;
static int entered, released;

static void block_registration(unsigned bit)
{
    CHECK(bit == REQUEST && pthread_mutex_lock(&mutex) == 0);
    entered = 1;
    CHECK(pthread_cond_broadcast(&ready) == 0);
    while (!released) CHECK(pthread_cond_wait(&ready, &mutex) == 0);
    CHECK(pthread_mutex_unlock(&mutex) == 0);
}

static void *open_on_thread(void *argument)
{
    const struct graph *g = argument;
    ams_mel_ir_track_metadata *owner = NULL;
    CALL(ams_mel_ir_track_metadata_open_v2, g->track, 4, REQUEST, &owner);
    counters(owner, 1, 0);
    CALL(ams_mel_ir_track_metadata_close, &owner);
    return NULL;
}

static void competing_case(void)
{
    struct graph g = {0};
    pthread_t thread;
    ams_mel_ir_track_metadata *loser = NULL;
    open_graph(&g, "track-metadata-select");
    install_hook(block_registration);
    CHECK(pthread_create(&thread, NULL, open_on_thread, &g) == 0);
    CHECK(pthread_mutex_lock(&mutex) == 0);
    while (!entered) CHECK(pthread_cond_wait(&ready, &mutex) == 0);
    CHECK(ams_mel_ir_track_metadata_open(g.track, 4, &loser, NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT && !loser);
    CHECK(ams_mel_ir_track_metadata_open_v2(g.track, 4, CANDIDATE, &loser, NULL, 0, NULL) ==
          AMS_MEL_INVALID_ARGUMENT && !loser);
    released = 1;
    CHECK(pthread_cond_broadcast(&ready) == 0 && pthread_mutex_unlock(&mutex) == 0);
    CHECK(pthread_join(thread, NULL) == 0);
    check_trace("track_select_register_", REQUEST);
    close_graph(&g);
}

static struct graph reentrant;
static ams_mel_ir_detach_observation *observation;

static void reenter_close(unsigned bit)
{
    ams_mel_ir_detach_result_v1 value;
    CHECK(bit == REPORT);
    CHECK(ams_mel_ir_track_close_with_result_v1(&reentrant.track, &value, &observation) == AMS_MEL_OK);
    CHECK(!reentrant.track && observation && value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED &&
          value.detach_state == AMS_MEL_IR_DETACH_PENDING && value.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING);
    CALL(ams_mel_session_close, &reentrant.session);
    CHECK(!reentrant.session && !count("channel_detached\n") && !count("channel_detach_failed\n") &&
          !count("track_channel_destroyed\n") && !count("track_disabled\n") && !count("library_unloaded\n"));
}

static void check_exception_before_detach(void)
{
    FILE *log = fopen(log_path, "r");
    char line[256];
    int destroyed = 0, detached = 0;
    CHECK(log);
    while (fgets(line, sizeof line, log)) {
        if (strcmp(line, "track_select_exception_destroyed\n") == 0) {
            CHECK(!destroyed && !detached);
            destroyed = 1;
        } else if (strcmp(line, "channel_detached\n") == 0) {
            CHECK(destroyed && !detached);
            detached = 1;
        }
    }
    CHECK(destroyed && detached && !ferror(log) && fclose(log) == 0);
}

static void reentrant_case(int legacy, int refuse_detach, const char *registration_failure)
{
    ams_mel_ir_track_metadata *owner = NULL;
    ams_mel_ir_detach_result_v1 value;
    char diagnostic[96];
    open_graph(&reentrant, refuse_detach ? "track-metadata-select-close-detach-fail" :
                           registration_failure ? registration_failure : "track-metadata-select");
    CALL(ams_mel_ir_track_enable, reentrant.track);
    const size_t before = ams_mel_test_track_metadata_copies();
    install_hook(reenter_close);
    const ams_mel_status_t status = legacy
        ? ams_mel_ir_track_metadata_open(reentrant.track, 4, &owner, diagnostic, sizeof diagnostic, NULL)
        : ams_mel_ir_track_metadata_open_v2(reentrant.track, 4, ALL, &owner, diagnostic, sizeof diagnostic, NULL);
    const int threw = registration_failure && strstr(registration_failure, "-throw-");
    CHECK(status == (threw ? AMS_MEL_PROVIDER_EXCEPTION : AMS_MEL_PROVIDER_FAILED) &&
          !owner && !reentrant.track && !reentrant.session);
    CHECK(strcmp(diagnostic, threw ? "provider exception during Track metadata registration" :
                             registration_failure ? "IRSTTrackReport callback registration failed" :
                             "Track closed during metadata registration") == 0);
    check_trace("track_select_register_", REPORT);
    check_trace("track_select_return_", REPORT);
    CHECK(ams_mel_ir_detach_observation_read_v1(observation, 0, &value) == AMS_MEL_OK);
    CHECK(value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED && value.detach_state == AMS_MEL_IR_DETACH_RETURNED &&
          value.provider_return == (refuse_detach ? AMS_MEL_IR_RETURN_FAIL : AMS_MEL_IR_RETURN_SUCCESS) &&
          value.cleanup_state == (refuse_detach ? AMS_MEL_IR_DETACH_CLEANUP_RETAINED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED) &&
          !value.disable_failed);
    CHECK(ams_mel_ir_detach_observation_close_v1(&observation) == AMS_MEL_OK);
    CHECK(count("track_disabled\n") == 1 && count("channel_detached\n") == (refuse_detach ? 0U : 1U) &&
          count("channel_detach_failed\n") == (refuse_detach ? 1U : 0U) &&
          count("track_channel_destroyed\n") == (refuse_detach ? 0U : 1U) &&
          count("library_unloaded\n") == (refuse_detach ? 0U : 1U));
    check_trace("track_select_late_", REPORT);
    CHECK(ams_mel_test_track_metadata_copies() == before + 1U);
    if (threw) check_exception_before_detach();
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const int fd = mkstemp(log_path);
    CHECK(fd >= 0 && close(fd) == 0 && setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1) == 0);
    const char *mode = argv[1];
    if (strcmp(mode, "masks") == 0) {
        for (uint32_t mask = 1; mask <= ALL; ++mask) {
            mask_case(mask, "track-metadata-select", 0, 4);
            if (!(mask & CANDIDATE)) mask_case(mask, "track-metadata-select-unadvertised", 0, 4);
        }
        mask_case(ALL, "track-metadata-select", 1, 4);
        mask_case(ALL ^ CANDIDATE, "track-metadata-select-unadvertised", 1, 4);
        mask_case(ALL, "track-metadata-select", 0, 2);
    } else if (strcmp(mode, "refusal") == 0) {
        const char *const failures[] = {
            "IRSTTrackReport callback registration failed", "CandidateObjectMessage callback registration failed",
            "RequestSystemTrackData callback registration failed", "CandidateObjectPreProcMessage callback registration failed"
        };
        size_t i = 0;
        for (uint32_t bit = REPORT; bit <= PREPROC; bit <<= 1U, ++i) {
            refusal_case(bit, "fail", failures[i], 0, AMS_MEL_PROVIDER_FAILED);
            refusal_case(bit, "throw", "provider exception during Track metadata registration", 0, AMS_MEL_PROVIDER_EXCEPTION);
        }
        refusal_case(CANDIDATE, "unsupported", failures[1], 1, AMS_MEL_PROVIDER_FAILED);
        refusal_case(CANDIDATE, "unsupported", failures[1], 0, AMS_MEL_PROVIDER_FAILED);
        refusal_case(REQUEST, "unsupported", "RequestSystemTrackData callback registration returned NotSupported", 0, AMS_MEL_PROVIDER_FAILED);
        refusal_case(PREPROC, "unsupported", "CandidateObjectPreProcMessage callback registration returned NotSupported", 0, AMS_MEL_PROVIDER_FAILED);
        refusal_case(REQUEST, "unsupported", "", 1, AMS_MEL_OK);
        refusal_case(PREPROC, "unsupported", "", 1, AMS_MEL_OK);
    } else if (strcmp(mode, "allocation") == 0) allocation_case();
    else if (strcmp(mode, "active") == 0) active_case();
    else if (strcmp(mode, "independence") == 0) independent_case();
    else if (strcmp(mode, "competing") == 0) competing_case();
    else if (strcmp(mode, "reentrant") == 0) reentrant_case(0, 0, 0);
    else if (strcmp(mode, "legacy-reentrant") == 0) reentrant_case(1, 0, 0);
    else if (strcmp(mode, "reentrant-refusal") == 0) reentrant_case(0, 1, 0);
    else if (strcmp(mode, "reentrant-registration-failure") == 0)
        reentrant_case(0, 0, "track-metadata-select-fail-1");
    else if (strcmp(mode, "reentrant-exception") == 0)
        reentrant_case(0, 0, "track-metadata-select-throw-1");
    else CHECK(0);
    CHECK(unlink(log_path) == 0);
    return 0;
}
