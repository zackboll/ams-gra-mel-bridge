#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)
#define CONFIG AMS_MEL_IR_C2_SELECT_BIT_CONFIGURATION
#define COMMAND AMS_MEL_IR_C2_SELECT_COMMAND_STATUS
#define STATUS AMS_MEL_IR_C2_SELECT_BIT_STATUS
#define ALL (CONFIG | COMMAND | STATUS)

extern size_t ams_mel_test_c2_metadata_conversions(void);
extern int ams_mel_test_c2_metadata_states(size_t *, size_t *);

struct graph { ams_mel_session *session; ams_mel_ir_c2 *c2; };
static char log_path[] = "/tmp/ams-c2-selection-XXXXXX";

static void open_graph(struct graph *g, const char *scenario)
{
    const ams_mel_ir_c2_config_v1 config = {.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL};
    FILE *log = fopen(log_path, "w");
    CHECK(log && fclose(log) == 0);
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &g->session);
    CALL(ams_mel_ir_c2_open, g->session, &config, &g->c2);
}

static void close_graph(struct graph *g)
{
    CALL(ams_mel_ir_c2_close, &g->c2);
    CALL(ams_mel_session_close, &g->session);
    CHECK(!g->c2 && !g->session);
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
    CHECK(log);
    uint32_t next = CONFIG;
    while (fgets(line, sizeof line, log)) {
        if (strncmp(line, prefix, length) != 0) continue;
        while (next <= STATUS && !(expected & next)) next <<= 1U;
        CHECK(next <= STATUS && line[length] == (char)('0' + next) && strcmp(line + length + 1U, "\n") == 0);
        expected &= ~next;
        next <<= 1U;
    }
    CHECK(!expected && !ferror(log) && fclose(log) == 0);
}

static void live_states(size_t expected)
{
    size_t live = SIZE_MAX, locked = SIZE_MAX;
    CHECK(ams_mel_test_c2_metadata_states(&live, &locked) == 1 && live == expected && locked == 0U);
}

static void same_text(ams_mel_string_view_v1 value, const char *expected)
{
    CHECK(value.size == strlen(expected) && value.data && memcmp(value.data, expected, value.size) == 0);
}

static void check_value(const ams_mel_ir_c2_metadata_event_v1 *view, uint32_t family, uint32_t id)
{
    if (family == CONFIG) {
        CHECK(view->kind == AMS_MEL_IR_C2_METADATA_BIT_CONFIGURATION);
        CHECK(view->bit_configuration.bit_types.size == 2U);
        const ams_mel_bit_type_v1 *bit = view->bit_configuration.bit_types.data;
        CHECK(bit[0].bit_id.uuid[0] == 0x80U && bit[0].expected_duration_ns == 123456789);
        CHECK(bit[0].bit_item_names.size == 2U && bit[0].subsystem_component_ids.size == 2U);
        same_text(bit[0].bit_id.descriptive_label, "BIT-\xCE\xB1");
        same_text(bit[0].bit_item_names.data[1], "optical-\xE2\x82\xAC");
    } else if (family == COMMAND) {
        CHECK(view->kind == AMS_MEL_IR_C2_METADATA_COMMAND_STATUS);
        CHECK(view->command_status.command_id == id && view->command_status.state == AMS_MEL_IR_COMMAND_ACCEPTED);
        CHECK(view->command_status.reason_id == AMS_MEL_IR_CANNOT_COMPLY_NOT_SET);
        same_text(view->command_status.reason_description, "selected command status");
    } else {
        CHECK(family == STATUS && view->kind == AMS_MEL_IR_C2_METADATA_BIT_STATUS);
        CHECK(view->bit_status.active_bits.size == 3U && view->bit_status.completed_bits.size == 2U &&
              view->bit_status.faults.size == 1U);
        CHECK(view->bit_status.active_bits.data[0].estimated_completion_time_ns == -5);
        same_text(view->bit_status.completed_bits.data[0].bit_items.data[1].fail_reason, "item reason");
        same_text(view->bit_status.faults.data[0].fault_code, "F-42");
    }
}

static void counters(ams_mel_ir_c2_metadata *metadata, uint64_t received, uint64_t dropped, uint64_t malformed)
{
    ams_mel_ir_c2_metadata_counters_v1 c;
    CALL(ams_mel_ir_c2_metadata_get_counters, metadata, &c);
    CHECK(c.events_received == received && c.events_dropped_queue_full == dropped &&
          c.malformed_or_unsupported == malformed);
}

static void independence(struct graph *g, ams_mel_ir_c2_metadata *metadata)
{
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_channel_comms_metadata *common = NULL;
    ams_mel_ir_camera_protect_metadata *protect = NULL;
    ams_mel_ir_calibration_configuration_metadata *configuration = NULL;
    ams_mel_ir_calibration_status_metadata *status = NULL;
    ams_mel_ir_c2_metadata_event *event = NULL;
    const ams_mel_ir_c2_metadata_event_v1 *payload = NULL;
    ams_mel_ir_return_t registration = UINT32_MAX;
    char diagnostic[96];
    CALL(ams_mel_ir_channel_from_c2, g->c2, &view);
    /* C2 has no independent generic communications receiver; its opt-in uses
     * the C2 queue. A generic Open must not install or consume that callback. */
    CHECK(ams_mel_ir_channel_comms_metadata_open(view, 4, &common, &registration, diagnostic,
                                                sizeof diagnostic, NULL) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!common && registration == UINT32_MAX &&
          strcmp(diagnostic, "common metadata registration unavailable, closed or already attempted") == 0);
    CALL(ams_mel_ir_channel_close, &view);
    CHECK(count("c2_select_comms\n") == 0U && count("c2_select_protect\n") == 0U &&
          count("c2_select_calibration_configuration\n") == 0U && count("c2_select_calibration_status\n") == 0U);
    CALL(ams_mel_ir_c2_metadata_register_comms_test, metadata);
    CALL(ams_mel_ir_c2_camera_protect_open, g->c2, 4, &protect, NULL);
    CALL(ams_mel_ir_c2_calibration_configuration_open, g->c2, 4, &configuration, NULL);
    CALL(ams_mel_ir_c2_calibration_status_open, g->c2, 4, &status, NULL);
    CHECK(count("c2_select_comms\n") == 1U && count("c2_select_protect\n") == 1U &&
          count("c2_select_calibration_configuration\n") == 1U && count("c2_select_calibration_status\n") == 1U);
    CALL(ams_mel_ir_c2_metadata_receive, metadata, 0, &event);
    CALL(ams_mel_ir_c2_metadata_event_view, event, &payload);
    CHECK(payload->kind == AMS_MEL_IR_C2_METADATA_CHANNEL_COMMS_TEST &&
          payload->channel_comms_test.command_id == 91U && payload->channel_comms_test.request_id == 92U);
    CALL(ams_mel_ir_c2_metadata_event_close, &event);
    CALL(ams_mel_ir_camera_protect_close, &protect);
    CALL(ams_mel_ir_calibration_configuration_close, &configuration);
    CALL(ams_mel_ir_calibration_status_close, &status);
}

static void mask_case(uint32_t mask, int legacy)
{
    struct graph g = {0};
    ams_mel_ir_c2_metadata *owner = NULL, *other = NULL;
    ams_mel_ir_c2_metadata_event *events[3] = {0}, *empty = NULL;
    const ams_mel_ir_c2_metadata_event_v1 *views[3] = {0};
    size_t seen = 0;
    open_graph(&g, "c2-metadata-select");
    if (legacy) {
        CALL(ams_mel_ir_c2_metadata_open, g.c2, 16, &owner);
        CHECK(ams_mel_ir_c2_metadata_open_v2(g.c2, 16, CONFIG, &other, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    } else {
        const uint32_t invalid[] = {0U, 8U, CONFIG | (UINT32_C(1) << 31U)};
        for (size_t i = 0; i < sizeof invalid / sizeof *invalid; ++i) {
            char diagnostic[64];
            CHECK(ams_mel_ir_c2_metadata_open_v2(g.c2, 16, invalid[i], &owner, diagnostic,
                                                sizeof diagnostic, NULL) == AMS_MEL_INVALID_ARGUMENT);
            CHECK(!owner && strcmp(diagnostic, "invalid C2 metadata selection") == 0);
        }
        check_trace("c2_select_register_", 0U);
        CALL(ams_mel_ir_c2_metadata_open_v2, g.c2, 16, mask, &owner);
        CHECK(ams_mel_ir_c2_metadata_open(g.c2, 16, &other, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    }
    CHECK(!other);
    check_trace("c2_select_register_", mask);
    for (uint32_t family = CONFIG; family <= STATUS; family <<= 1U) {
        if (!(mask & family)) continue;
        CALL(ams_mel_ir_c2_metadata_receive, owner, 0, &events[seen]);
        CALL(ams_mel_ir_c2_metadata_event_view, events[seen], &views[seen]);
        check_value(views[seen++], family, 71U);
    }
    counters(owner, seen, 0, 0);
    CHECK(ams_mel_ir_c2_metadata_receive(owner, 0, &empty, ARGS) == AMS_MEL_TIMEOUT && !empty);
    if (!legacy && mask == CONFIG) independence(&g, owner);
    if (!legacy && mask == ALL) {
        /* Same provider late-emission path and conversion probe as the failures. */
        size_t before = ams_mel_test_c2_metadata_conversions();
        CALL(ams_mel_ir_c2_enable, g.c2);
        CHECK(ams_mel_test_c2_metadata_conversions() == before + 3U);
        check_trace("c2_select_late_", ALL);
        counters(owner, 6, 0, 0);
        for (unsigned i = 0; i < 3; ++i) {
            CALL(ams_mel_ir_c2_metadata_receive, owner, 0, &empty);
            CALL(ams_mel_ir_c2_metadata_event_close, &empty);
        }
    }
    close_graph(&g);
    CHECK(ams_mel_ir_c2_metadata_receive(owner, 0, &empty, ARGS) == AMS_MEL_STREAM_STOPPED && !empty);
    CALL(ams_mel_ir_c2_metadata_close, &owner);
    seen = 0;
    for (uint32_t family = CONFIG; family <= STATUS; family <<= 1U) {
        if (!(mask & family)) continue;
        check_value(views[seen], family, 71U);
        CALL(ams_mel_ir_c2_metadata_event_close, &events[seen++]);
    }
    live_states(0);
}

static void overflow(void)
{
    struct graph g = {0};
    ams_mel_ir_c2_metadata *owner = NULL;
    ams_mel_ir_c2_metadata_event *event = NULL;
    const ams_mel_ir_c2_metadata_event_v1 *view = NULL;
    open_graph(&g, "c2-metadata-select-overflow");
    CALL(ams_mel_ir_c2_metadata_open_v2, g.c2, 3, ALL, &owner);
    counters(owner, 5, 1, 1);
    CALL(ams_mel_ir_c2_metadata_receive, owner, 0, &event);
    CALL(ams_mel_ir_c2_metadata_event_view, event, &view);
    check_value(view, CONFIG, 0);
    CALL(ams_mel_ir_c2_metadata_event_close, &event);
    for (uint32_t id = 71U; id <= 72U; ++id) {
        CALL(ams_mel_ir_c2_metadata_receive, owner, 0, &event);
        CALL(ams_mel_ir_c2_metadata_event_view, event, &view);
        check_value(view, COMMAND, id);
        CALL(ams_mel_ir_c2_metadata_event_close, &event);
    }
    CHECK(ams_mel_ir_c2_metadata_receive(owner, 0, &event, ARGS) == AMS_MEL_TIMEOUT && !event);
    close_graph(&g);
    counters(owner, 8, 1, 1); /* retained callbacks count, but cannot copy/enqueue */
    CALL(ams_mel_ir_c2_metadata_close, &owner);
    live_states(0);
}

static void failure(const char *scenario, uint32_t requested, uint32_t attempted,
                    ams_mel_status_t expected, const char *message, int legacy)
{
    struct graph g = {0};
    ams_mel_ir_c2_metadata *owner = NULL;
    char diagnostic[128];
    open_graph(&g, scenario);
    const ams_mel_status_t result = legacy ?
        ams_mel_ir_c2_metadata_open(g.c2, 16, &owner, diagnostic, sizeof diagnostic, NULL) :
        ams_mel_ir_c2_metadata_open_v2(g.c2, 16, requested, &owner, diagnostic, sizeof diagnostic, NULL);
    CHECK(result == expected && !owner && strcmp(diagnostic, message) == 0);
    CHECK(ams_mel_ir_c2_metadata_open(g.c2, 16, &owner, ARGS) == AMS_MEL_INVALID_ARGUMENT && !owner);
    CHECK(ams_mel_ir_c2_metadata_open_v2(g.c2, 16, requested, &owner, ARGS) == AMS_MEL_INVALID_ARGUMENT && !owner);
    check_trace("c2_select_register_", attempted);
    live_states(1);
    const size_t before = ams_mel_test_c2_metadata_conversions();
    CALL(ams_mel_ir_c2_enable, g.c2);
    check_trace("c2_select_late_", attempted);
    CHECK(ams_mel_test_c2_metadata_conversions() == before);
    close_graph(&g);
    CHECK(ams_mel_test_c2_metadata_conversions() == before);
    live_states(0);
}

static void failures(void)
{
    const char *messages[] = {"BIT_Configuration callback registration failed",
                              "CommandStatus callback registration failed", "BIT_Status callback registration failed"};
    for (uint32_t family = CONFIG, index = 0; family <= STATUS; family <<= 1U, ++index) {
        const uint32_t attempted = (family << 1U) - 1U;
        char scenario[96];
        CHECK(snprintf(scenario, sizeof scenario, "c2-metadata-select-fail-%u", (unsigned)family) > 0);
        failure(scenario, ALL, attempted, AMS_MEL_PROVIDER_FAILED, messages[index], 0);
        CHECK(snprintf(scenario, sizeof scenario, "c2-metadata-select-throw-%u", (unsigned)family) > 0);
        failure(scenario, ALL, attempted, AMS_MEL_PROVIDER_FAILED, "C2 selected registration exception", 0);
        CHECK(snprintf(scenario, sizeof scenario, "c2-metadata-select-unknown-%u", (unsigned)family) > 0);
        failure(scenario, ALL, attempted, AMS_MEL_PROVIDER_EXCEPTION, "metadata registration failed", 0);
        CHECK(snprintf(scenario, sizeof scenario, "c2-metadata-select-allocation-%u", (unsigned)family) > 0);
        failure(scenario, ALL, attempted, AMS_MEL_INTERNAL_ERROR, "metadata allocation failed", 0);
    }
    failure("c2-metadata-select-fail-4", CONFIG | STATUS, CONFIG | STATUS, AMS_MEL_PROVIDER_FAILED, messages[2], 0);
    failure("c2-metadata-select-fail-2", ALL, CONFIG | COMMAND, AMS_MEL_PROVIDER_FAILED, messages[1], 1);
}

static void install_hook(void (*hook)(unsigned))
{
    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_LOCAL);
    CHECK(pin);
    void *symbol = dlsym(pin, "mock_c2_metadata_hook");
    void (*configure)(void (*)(unsigned));
    CHECK(symbol && sizeof symbol == sizeof configure);
    memcpy(&configure, &symbol, sizeof configure);
    configure(hook);
    CHECK(dlclose(pin) == 0); /* no test pin may mask premature unload */
}

static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready = PTHREAD_COND_INITIALIZER;
static int entered, released;

static void block_registration(unsigned family)
{
    CHECK(family == COMMAND && pthread_mutex_lock(&mutex) == 0);
    entered = 1;
    CHECK(pthread_cond_broadcast(&ready) == 0);
    while (!released) CHECK(pthread_cond_wait(&ready, &mutex) == 0);
    CHECK(pthread_mutex_unlock(&mutex) == 0);
}

static void *open_on_thread(void *argument)
{
    const struct graph *g = argument;
    ams_mel_ir_c2_metadata *owner = NULL;
    CALL(ams_mel_ir_c2_metadata_open_v2, g->c2, 4, COMMAND, &owner);
    counters(owner, 1, 0, 0);
    CALL(ams_mel_ir_c2_metadata_close, &owner);
    return NULL;
}

static void competing(void)
{
    struct graph g = {0};
    pthread_t thread;
    ams_mel_ir_c2_metadata *loser = NULL;
    open_graph(&g, "c2-metadata-select");
    install_hook(block_registration);
    CHECK(pthread_create(&thread, NULL, open_on_thread, &g) == 0);
    CHECK(pthread_mutex_lock(&mutex) == 0);
    while (!entered) CHECK(pthread_cond_wait(&ready, &mutex) == 0);
    CHECK(ams_mel_ir_c2_metadata_open(g.c2, 4, &loser, ARGS) == AMS_MEL_INVALID_ARGUMENT && !loser);
    released = 1;
    CHECK(pthread_cond_broadcast(&ready) == 0 && pthread_mutex_unlock(&mutex) == 0);
    CHECK(pthread_join(thread, NULL) == 0);
    check_trace("c2_select_register_", COMMAND);
    close_graph(&g);
    live_states(0);
}

static struct graph reentrant;
static ams_mel_ir_detach_observation *observation;

static void reenter_close(unsigned family)
{
    ams_mel_ir_detach_result_v1 value;
    CHECK(family == CONFIG);
    CHECK(ams_mel_ir_c2_close_with_result_v1(&reentrant.c2, &value, &observation) == AMS_MEL_OK);
    CHECK(!reentrant.c2 && observation && value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED &&
          value.detach_state == AMS_MEL_IR_DETACH_PENDING && value.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING);
    CALL(ams_mel_session_close, &reentrant.session);
    CHECK(!reentrant.session && count("channel_detached\n") == 0U && count("channel_detach_failed\n") == 0U &&
          count("c2_channel_destroyed\n") == 0U && count("c2_disabled\n") == 0U && count("library_unloaded\n") == 0U);
}

static void close_during_registration(int detach_fail)
{
    ams_mel_ir_c2_metadata *owner = NULL;
    ams_mel_ir_detach_result_v1 value;
    char message[96];
    open_graph(&reentrant, detach_fail ? "c2-metadata-select-close-detach-fail" : "c2-metadata-select");
    CALL(ams_mel_ir_c2_enable, reentrant.c2);
    const size_t before = ams_mel_test_c2_metadata_conversions();
    install_hook(reenter_close);
    CHECK(ams_mel_ir_c2_metadata_open_v2(reentrant.c2, 4, ALL, &owner, message, sizeof message, NULL) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!owner && strcmp(message, "C2 closed during metadata registration") == 0);
    check_trace("c2_select_register_", CONFIG);
    check_trace("c2_select_return_", CONFIG);
    CHECK(ams_mel_ir_detach_observation_read_v1(observation, 0, &value) == AMS_MEL_OK);
    CHECK(value.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED && value.detach_state == AMS_MEL_IR_DETACH_RETURNED &&
          value.provider_return == (detach_fail ? AMS_MEL_IR_RETURN_FAIL : AMS_MEL_IR_RETURN_SUCCESS) &&
          value.cleanup_state == (detach_fail ? AMS_MEL_IR_DETACH_CLEANUP_RETAINED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED) &&
          value.disable_failed == 0U);
    CHECK(ams_mel_ir_detach_observation_close_v1(&observation) == AMS_MEL_OK);
    CHECK(count("c2_disabled\n") == 1U && count("channel_detached\n") == (detach_fail ? 0U : 1U) &&
          count("channel_detach_failed\n") == (detach_fail ? 1U : 0U) && count("library_unloaded\n") == (detach_fail ? 0U : 1U));
    CHECK(count("c2_channel_destroyed\n") == (detach_fail ? 0U : 1U));
    check_trace("c2_select_late_", detach_fail ? 0U : CONFIG);
    CHECK(ams_mel_test_c2_metadata_conversions() == before + 1U);
    live_states(detach_fail ? 1U : 0U);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const int fd = mkstemp(log_path);
    CHECK(fd >= 0 && close(fd) == 0 && setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1) == 0);
    const char *mode = argv[1];
    const int allocation = strcmp(mode, "allocation") == 0;
    CHECK((getenv("AMS_MEL_TEST_C2_METADATA_OWNER_ALLOCATION_FAILURE") != NULL) == allocation);
    if (strcmp(mode, "masks") == 0) {
        for (uint32_t mask = 1U; mask <= ALL; ++mask) mask_case(mask, 0);
        mask_case(ALL, 1);
    } else if (strcmp(mode, "overflow") == 0) overflow();
    else if (strcmp(mode, "failures") == 0) failures();
    else if (allocation) failure("c2-metadata-select", CONFIG | STATUS, CONFIG | STATUS,
                                 AMS_MEL_INTERNAL_ERROR, "metadata allocation failed", 0);
    else if (strcmp(mode, "competing") == 0) competing();
    else if (strcmp(mode, "reentry") == 0) close_during_registration(0);
    else if (strcmp(mode, "reentry-detach-fail") == 0) close_during_registration(1);
    else CHECK(0);
    CHECK(unlink(log_path) == 0);
    return EXIT_SUCCESS;
}
