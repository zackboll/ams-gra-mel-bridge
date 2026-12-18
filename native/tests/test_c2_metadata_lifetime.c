/* NATIVE-QA-005: C2 metadata receiver lifetime regression (compiled as C11).
 *
 * ams_mel_ir_c2_metadata_close used to delete the public receiver while its
 * lock_guard still held MetadataState::mutex. Once C2 teardown has released
 * the channel graph, the receiver is the last MetadataState owner, so the
 * guard then unlocked freed memory. That unlock happens inside glibc, where
 * AddressSanitizer does not check it; only ThreadSanitizer reported it.
 *
 * The private test-facade probe ams_mel_test_c2_metadata_states reports the
 * number of live states and the number of states destroyed while a metadata
 * Close lock scope was still active. The probe never touches the mutex; the
 * second count makes the defect deterministic in ordinary Debug and Release
 * builds as well as under every sanitizer.
 *
 * The MetadataState construction failpoint is read with getenv by the
 * opening thread. This test never calls setenv/unsetenv: CTest supplies
 * AMS_MEL_TEST_C2_METADATA_STATE_FAILURE in the process environment before
 * main runs, so it is immutable for the whole process, and main verifies it
 * matches the selected case (and is absent for every other case). */
#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>

#include "test_thread.h"

#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifndef AMS_MEL_TEST_MOCK_PROVIDER
#error "mock provider path is required"
#endif

extern int ams_mel_test_c2_metadata_states(size_t *live, size_t *destroyed_locked);

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "FAIL at %s:%d: %s\n", __FILE__, __LINE__, #condition); \
        exit(EXIT_FAILURE); \
    } \
} while (0)
#define ARGS NULL, 0, NULL
#define STATE_FAILURE_VARIABLE "AMS_MEL_TEST_C2_METADATA_STATE_FAILURE"
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)

struct graph {
    ams_mel_session *session;
    ams_mel_ir_c2 *c2;
    ams_mel_ir_c2_metadata *metadata;
};

static size_t live_states(void)
{
    size_t live = SIZE_MAX, locked = SIZE_MAX;
    CHECK(ams_mel_test_c2_metadata_states(&live, &locked) == 1);
    /* The corrected contract: no state is ever destroyed while locked. */
    CHECK(locked == 0U);
    return live;
}

/* Completion workers may release the final channel reference shortly after
 * Wait returns, so a release may need to be observed asynchronously. */
static void expect_live(size_t expected)
{
    for (unsigned attempt = 0; attempt < 5000U; ++attempt) {
        if (live_states() == expected) return;
        {
            const struct timespec delay = {0, 1000000L};
            CHECK(nanosleep(&delay, NULL) == 0);
        }
    }
    fprintf(stderr, "live C2 metadata states: %zu, expected %zu\n", live_states(), expected);
    CHECK(live_states() == expected);
}

static void open_graph(struct graph *graph, const char *scenario, int enable)
{
    ams_mel_ir_c2_config_v1 config;
    memset(&config, 0, sizeof config);
    config.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL;
    memset(graph, 0, sizeof *graph);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &graph->session);
    CALL(ams_mel_ir_c2_open, graph->session, &config, &graph->c2);
    if (enable) CALL(ams_mel_ir_c2_enable, graph->c2);
    CALL(ams_mel_ir_c2_metadata_open, graph->c2, 4, &graph->metadata);
}

static void close_metadata(ams_mel_ir_c2_metadata **metadata)
{
    CALL(ams_mel_ir_c2_metadata_close, metadata);
    CHECK(*metadata == NULL);
    /* Close remains idempotent. */
    CALL(ams_mel_ir_c2_metadata_close, metadata);
}

static void close_c2(ams_mel_ir_c2 **c2)
{
    CALL(ams_mel_ir_c2_close, c2);
    CHECK(*c2 == NULL);
}

static void expect_receive(ams_mel_ir_c2_metadata *metadata, ams_mel_status_t expected)
{
    ams_mel_ir_c2_metadata_event *event = NULL;
    CHECK(ams_mel_ir_c2_metadata_receive(metadata, 0, &event, ARGS) == expected);
    CHECK(event == NULL);
}

/* C2 Close first leaves the public receiver as the last state owner. */
static void case_close_after_c2(const char *scenario, int enable, int comms)
{
    struct graph graph;
    ams_mel_ir_c2_metadata_counters_v1 counters;
    open_graph(&graph, scenario, enable);
    if (comms) CALL(ams_mel_ir_c2_metadata_register_comms_test, graph.metadata);
    CHECK(live_states() == 1U);
    expect_receive(graph.metadata, AMS_MEL_TIMEOUT);
    close_c2(&graph.c2);
    CHECK(live_states() == 1U);
    expect_receive(graph.metadata, AMS_MEL_STREAM_STOPPED);
    CALL(ams_mel_ir_c2_metadata_get_counters, graph.metadata, &counters);
    CHECK(counters.events_dropped_queue_full == 0U);
    CALL(ams_mel_session_close, &graph.session);
    CHECK(live_states() == 1U);
    close_metadata(&graph.metadata);
    CHECK(live_states() == 0U);
}

/* Metadata Close first leaves the C2 channel graph as the last owner. */
static void case_close_before_c2(void)
{
    struct graph graph;
    open_graph(&graph, "qa005-c2-metadata", 1);
    close_metadata(&graph.metadata);
    CHECK(live_states() == 1U);
    close_c2(&graph.c2);
    CHECK(live_states() == 0U);
    CALL(ams_mel_session_close, &graph.session);
}

/* Queued events drain after C2 Close and stay valid after the receiver. */
static void case_queued_events(void)
{
    struct graph graph;
    ams_mel_ir_c2_metadata_event *first = NULL, *second = NULL;
    const ams_mel_ir_c2_metadata_event_v1 *view = NULL;
    open_graph(&graph, "metadata-rich", 0);
    close_c2(&graph.c2);
    CALL(ams_mel_session_close, &graph.session);
    CALL(ams_mel_ir_c2_metadata_receive, graph.metadata, 0, &first);
    CALL(ams_mel_ir_c2_metadata_receive, graph.metadata, 0, &second);
    expect_receive(graph.metadata, AMS_MEL_STREAM_STOPPED);
    close_metadata(&graph.metadata);
    CHECK(live_states() == 0U);
    CALL(ams_mel_ir_c2_metadata_event_view, first, &view);
    CHECK(view->kind == AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION);
    CALL(ams_mel_ir_c2_metadata_event_view, second, &view);
    CHECK(view->kind == AMS_MEL_IR_C2_METADATA_BIT_STATUS);
    CALL(ams_mel_ir_c2_metadata_event_close, &first);
    CALL(ams_mel_ir_c2_metadata_event_close, &second);
}

/* A failed registration publishes no receiver; the channel retains state
 * for provider-retained callbacks until physical teardown. */
static void case_registration_failure(void)
{
    ams_mel_session *session = NULL; ams_mel_ir_c2 *c2 = NULL;
    ams_mel_ir_c2_metadata *metadata = NULL;
    ams_mel_ir_c2_config_v1 config;
    memset(&config, 0, sizeof config);
    config.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL;
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, "metadata-register-fail", "", &session);
    CALL(ams_mel_ir_c2_open, session, &config, &c2);
    CHECK(ams_mel_ir_c2_metadata_open(c2, 4, &metadata, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(metadata == NULL);
    CHECK(live_states() == 1U);
    close_c2(&c2);
    CHECK(live_states() == 0U);
    CALL(ams_mel_session_close, &session);
}

/* NATIVE-QA-005-R1: a throwing MetadataState construction keeps the original
 * Open exception mapping (bad_alloc -> INTERNAL_ERROR, other std::exception
 * -> PROVIDER_FAILED with its message), publishes nothing, never counts as a
 * live state, keeps the one-shot attempt and leaves C2 Close unaffected.
 * The failpoint is already armed by the process environment (see top). */
static void case_construction_failure(ams_mel_status_t expected,
                                      const char *expected_diagnostic, int enable)
{
    ams_mel_session *session = NULL; ams_mel_ir_c2 *c2 = NULL;
    ams_mel_ir_c2_metadata *metadata = NULL;
    ams_mel_ir_c2_config_v1 config;
    char text[128];
    size_t required = 0U;
    memset(&config, 0, sizeof config);
    config.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL;
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, "qa005-c2-metadata", "", &session);
    CALL(ams_mel_ir_c2_open, session, &config, &c2);
    if (enable) CALL(ams_mel_ir_c2_enable, c2);
    CHECK(ams_mel_ir_c2_metadata_open(c2, 4, &metadata, text, sizeof text, &required) == expected);
    CHECK(metadata == NULL);
    /* std::system_error::what() appends an implementation-defined category
     * message, so only the adapter-visible prefix is asserted. */
    CHECK(strncmp(text, expected_diagnostic, strlen(expected_diagnostic)) == 0);
    CHECK(required == strlen(text) + 1U || required > sizeof text);
    CHECK(live_states() == 0U);
    /* The attempt is one-shot, exactly as for any other Open failure. */
    CHECK(ams_mel_ir_c2_metadata_open(c2, 4, &metadata, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(metadata == NULL && live_states() == 0U);
    close_c2(&c2);
    CHECK(live_states() == 0U);
    CALL(ams_mel_session_close, &session);
}

/* A failed detach keeps the graph and state; a retry releases both. */
static void case_detach_retry(int metadata_last)
{
    struct graph graph;
    open_graph(&graph, "c2-detach-fail", 1);
    CHECK(ams_mel_ir_c2_close(&graph.c2, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(graph.c2 != NULL);
    expect_receive(graph.metadata, AMS_MEL_PROVIDER_FAILED);
    CHECK(live_states() == 1U);
    if (!metadata_last) close_metadata(&graph.metadata);
    CHECK(live_states() == 1U);
    close_c2(&graph.c2);
    if (metadata_last) {
        CHECK(live_states() == 1U);
        expect_receive(graph.metadata, AMS_MEL_PROVIDER_FAILED);
        close_metadata(&graph.metadata);
    }
    CHECK(live_states() == 0U);
    CALL(ams_mel_session_close, &graph.session);
}

/* Close is deferred while a request is pending. When that request retires,
 * cleanup runs on its completion path, not on the closing thread. */
static void case_pending_request(int metadata_last)
{
    struct graph graph;
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_return_result_v1 result = {0, 0};
    open_graph(&graph, "keepalive-delayed", 0);
    CALL(ams_mel_ir_c2_send_keepalive, graph.c2, &request);
    close_c2(&graph.c2);
    CALL(ams_mel_session_close, &graph.session);
    expect_receive(graph.metadata, AMS_MEL_TIMEOUT);
    if (!metadata_last) close_metadata(&graph.metadata);
    CHECK(live_states() == 1U);
    CALL(ams_mel_ir_return_request_wait, request, 5000, &result);
    CHECK(result.value == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_return_request_close, &request);
    if (metadata_last) {
        unsigned attempt = 0;
        ams_mel_ir_c2_metadata_event *event = NULL;
        ams_mel_status_t status;
        while ((status = ams_mel_ir_c2_metadata_receive(graph.metadata, 0, &event, ARGS)) ==
               AMS_MEL_TIMEOUT && attempt++ < 5000U) {
            const struct timespec delay = {0, 1000000L};
            CHECK(nanosleep(&delay, NULL) == 0);
        }
        CHECK(status == AMS_MEL_STREAM_STOPPED && event == NULL);
        expect_live(1U);
        close_metadata(&graph.metadata);
        CHECK(live_states() == 0U);
    } else {
        expect_live(0U);
    }
}

static void case_repeated(void)
{
    for (unsigned cycle = 0; cycle < 32U; ++cycle) {
        struct graph graph;
        open_graph(&graph, "qa005-c2-metadata", (int)(cycle & 1U));
        if (cycle & 2U) CALL(ams_mel_ir_c2_metadata_register_comms_test, graph.metadata);
        if (cycle & 4U) {
            close_metadata(&graph.metadata);
            close_c2(&graph.c2);
        } else {
            close_c2(&graph.c2);
            close_metadata(&graph.metadata);
        }
        CALL(ams_mel_session_close, &graph.session);
        CHECK(live_states() == 0U);
    }
}

/* Concurrent lifecycle on distinct public handles: C2 Close and metadata
 * Close may race each other (the contract only forbids racing operations
 * on the SAME metadata handle). Either side may release the last owner. */
struct race {
    pthread_barrier_t *barrier;
    struct graph *graph;
};

static int race_close_c2(void *raw)
{
    struct race *race = raw;
    const int wait = pthread_barrier_wait(race->barrier);
    CHECK(wait == 0 || wait == PTHREAD_BARRIER_SERIAL_THREAD);
    close_c2(&race->graph->c2);
    return 0;
}

static int race_close_metadata(void *raw)
{
    struct race *race = raw;
    const int wait = pthread_barrier_wait(race->barrier);
    CHECK(wait == 0 || wait == PTHREAD_BARRIER_SERIAL_THREAD);
    close_metadata(&race->graph->metadata);
    return 0;
}

static void case_concurrent_close(void)
{
    for (unsigned cycle = 0; cycle < 64U; ++cycle) {
        struct graph graph;
        pthread_barrier_t barrier;
        struct race race;
        test_thread first, second;
        int result = -1;
        open_graph(&graph, "qa005-c2-metadata", (int)(cycle & 1U));
        if (cycle & 2U) CALL(ams_mel_ir_c2_metadata_register_comms_test, graph.metadata);
        CHECK(pthread_barrier_init(&barrier, NULL, 2U) == 0);
        race.barrier = &barrier;
        race.graph = &graph;
        CHECK(test_thread_create(&first, race_close_c2, &race) == TEST_THREAD_SUCCESS);
        CHECK(test_thread_create(&second, race_close_metadata, &race) == TEST_THREAD_SUCCESS);
        CHECK(test_thread_join(first, &result) == TEST_THREAD_SUCCESS && result == 0);
        CHECK(test_thread_join(second, &result) == TEST_THREAD_SUCCESS && result == 0);
        CHECK(pthread_barrier_destroy(&barrier) == 0);
        CHECK(graph.c2 == NULL && graph.metadata == NULL);
        CHECK(live_states() == 0U);
        CALL(ams_mel_session_close, &graph.session);
    }
}

/* Independent graphs closed concurrently, alternating Close order. The mock
 * provider's Enable/attachment re-entry hooks are unsynchronized process
 * globals (see mock_provider.cpp: "Tests keep attachment/registration
 * serialized"), so setup is serialized; the teardown under test is not.
 *
 * NATIVE-QA-005 final correction: main holds an anchor Session for the whole
 * case, so every worker Session Close only drops a loader reference and the
 * mock provider DSO is never unloaded or reloaded while workers run. This
 * isolates the C2/metadata lifetime under test from the separate concurrent
 * provider-unload finding (F-R1-1). C2 Close, metadata Close and Session
 * Close still run concurrently on the four workers. */
static pthread_mutex_t setup_mutex = PTHREAD_MUTEX_INITIALIZER;

static int graph_worker(void *raw)
{
    const unsigned id = (unsigned)(uintptr_t)raw;
    for (unsigned cycle = 0; cycle < 16U; ++cycle) {
        struct graph graph;
        CHECK(pthread_mutex_lock(&setup_mutex) == 0);
        open_graph(&graph, "qa005-c2-metadata", (int)((cycle + id) & 1U));
        CHECK(pthread_mutex_unlock(&setup_mutex) == 0);
        if ((cycle + id) & 2U) {
            close_metadata(&graph.metadata);
            close_c2(&graph.c2);
        } else {
            close_c2(&graph.c2);
            close_metadata(&graph.metadata);
        }
        CALL(ams_mel_session_close, &graph.session);
    }
    return 0;
}

static void case_concurrent_graphs(void)
{
    test_thread threads[4];
    ams_mel_session *anchor = NULL;
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, "qa005-c2-metadata", "", &anchor);
    for (unsigned i = 0; i < 4U; ++i)
        CHECK(test_thread_create(&threads[i], graph_worker, (void *)(uintptr_t)i) ==
              TEST_THREAD_SUCCESS);
    for (unsigned i = 0; i < 4U; ++i) {
        int result = -1;
        CHECK(test_thread_join(threads[i], &result) == TEST_THREAD_SUCCESS && result == 0);
    }
    CHECK(live_states() == 0U);
    /* Only now, single-threaded, may the provider library be released. */
    CALL(ams_mel_session_close, &anchor);
    CHECK(anchor == NULL);
}

int main(int argc, char **argv)
{
    const char *which, *failure, *expected_failure = NULL;
    size_t live = SIZE_MAX, locked = SIZE_MAX;
    CHECK(argc == 2);
    which = argv[1];
    if (!strcmp(which, "construction-allocation-failure")) expected_failure = "allocation";
    else if (!strcmp(which, "construction-system-error")) expected_failure = "system-error";
    /* Verified before any library call; never modified afterwards. */
    failure = getenv(STATE_FAILURE_VARIABLE);
    if (expected_failure ? (!failure || strcmp(failure, expected_failure) != 0) : failure != NULL) {
        fprintf(stderr, "%s must be %s%s for case %s\n", STATE_FAILURE_VARIABLE,
                expected_failure ? "set to " : "unset", expected_failure ? expected_failure : "",
                which);
        return EXIT_FAILURE;
    }
    CHECK(ams_mel_test_c2_metadata_states(NULL, &locked) == 0);
    CHECK(ams_mel_test_c2_metadata_states(&live, NULL) == 0);
    CHECK(live_states() == 0U);
    if (!strcmp(which, "close-after-c2")) case_close_after_c2("qa005-c2-metadata", 0, 0);
    else if (!strcmp(which, "close-after-c2-enabled")) case_close_after_c2("qa005-c2-metadata", 1, 0);
    else if (!strcmp(which, "close-after-c2-comms")) case_close_after_c2("qa005-c2-metadata", 1, 1);
    else if (!strcmp(which, "close-before-c2")) case_close_before_c2();
    else if (!strcmp(which, "queued-events")) case_queued_events();
    else if (!strcmp(which, "registration-failure")) case_registration_failure();
    else if (!strcmp(which, "detach-retry")) case_detach_retry(0);
    else if (!strcmp(which, "detach-retry-metadata-last")) case_detach_retry(1);
    else if (!strcmp(which, "pending-request")) case_pending_request(0);
    else if (!strcmp(which, "pending-request-metadata-last")) case_pending_request(1);
    else if (!strcmp(which, "repeated")) case_repeated();
    else if (!strcmp(which, "concurrent-close")) case_concurrent_close();
    else if (!strcmp(which, "concurrent-graphs")) case_concurrent_graphs();
    else if (!strcmp(which, "construction-allocation-failure"))
        case_construction_failure(AMS_MEL_INTERNAL_ERROR, "metadata allocation failed", 0);
    else if (!strcmp(which, "construction-system-error"))
        case_construction_failure(AMS_MEL_PROVIDER_FAILED,
                                  "C2 metadata state construction failed", 1);
    else {
        fprintf(stderr, "unknown case %s\n", which);
        return EXIT_FAILURE;
    }
    CHECK(live_states() == 0U);
    printf("PASS: NATIVE-QA-005 C2 metadata lifetime %s\n", which);
    return EXIT_SUCCESS;
}
