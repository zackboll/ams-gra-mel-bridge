/* IRMEL-ADA-056B: compiled C11 typed C2 detach-result contract. Each scenario
 * is process-isolated; refused deferred graphs are deliberately retained.
 * Held provider completions and mock barriers establish ordering without
 * sleeps. Provider call counts come from the mock lifetime log. */
#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>

#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#ifndef AMS_MEL_TEST_MOCK_PROVIDER
#error "mock provider path is required"
#endif

extern int ams_mel_test_completion_owner(unsigned, uint64_t, uint64_t *);
extern int ams_mel_test_c2_requests(const ams_mel_ir_c2 *, size_t *);
typedef int (*release_fn)(unsigned, unsigned);
typedef int (*barrier_fn)(unsigned, unsigned, unsigned);

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #x); exit(1); } } while (0)
#define NO_DIAG NULL, 0, NULL

enum { MODE_FAMILY = 0U, RETURN_FAMILY = 1U };

static char log_path[64];
static void *pin;
static release_fn release_family;

static ams_mel_string_view_v1 text(const char *value)
{ ams_mel_string_view_v1 result = {value, strlen(value)}; return result; }

static unsigned count(const char *event)
{
    FILE *file = fopen(log_path, "r");
    char line[160];
    unsigned result = 0;
    if (!file) return 0;
    while (fgets(line, sizeof line, file)) {
        line[strcspn(line, "\n")] = '\0';
        if (!strcmp(line, event)) ++result;
    }
    CHECK(fclose(file) == 0);
    return result;
}

static int same(const ams_mel_ir_detach_result_v1 *a, const ams_mel_ir_detach_result_v1 *b)
{
    return a->owner_disposition == b->owner_disposition && a->detach_state == b->detach_state &&
           a->provider_return == b->provider_return && a->cleanup_state == b->cleanup_state &&
           a->disable_failed == b->disable_failed;
}

/* Every provider-side lifecycle call this slice could influence. */
struct Calls { unsigned detached, refused, disabled, destroyed; };
static struct Calls calls(void)
{
    struct Calls value = {count("channel_detached"), count("channel_detach_failed"),
                          count("c2_disabled"), count("c2_channel_destroyed")};
    return value;
}
static int same_calls(struct Calls a, struct Calls b)
{
    return a.detached == b.detached && a.refused == b.refused && a.disabled == b.disabled &&
           a.destroyed == b.destroyed;
}

static ams_mel_session *open_session(const char *scenario)
{
    ams_mel_session *session = NULL;
    int fd;
    strcpy(log_path, "/tmp/ams-c2-detach-XXXXXX");
    fd = mkstemp(log_path);
    CHECK(fd >= 0 && close(fd) == 0);
    CHECK(setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1) == 0);
    CHECK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session, NO_DIAG) ==
          AMS_MEL_OK);
    pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(pin != NULL);
    *(void **)(&release_family) = dlsym(pin, "mock_completion_release_family");
    CHECK(release_family != NULL);
    return session;
}

static ams_mel_ir_c2 *open_c2(const ams_mel_session *session)
{
    ams_mel_ir_c2_config_v1 config;
    ams_mel_ir_c2 *c2 = NULL;
    memset(&config, 0, sizeof config);
    config.channel_type = AMS_MEL_IR_CHANNEL_COMMAND_AND_CONTROL;
    config.channel_id.descriptive_label = text("IR C2 detach");
    config.platform_id.descriptive_label = text("test platform");
    config.sensor_location.key = text("station-1");
    config.sensor_location.system_name = text("mock-aircraft");
    CHECK(ams_mel_ir_c2_open(session, &config, &c2, NO_DIAG) == AMS_MEL_OK && c2);
    return c2;
}

/* Drops the test pin last; afterwards provider code may unload. */
static void finish(int expect_unload)
{
    CHECK(dlclose(pin) == 0);
    pin = NULL;
    CHECK(count("library_unloaded") == (expect_unload ? 1U : 0U));
    CHECK(unlink(log_path) == 0);
}

/* An already-closed owner never replays an earlier result or calls a provider. */
static void expect_absent(ams_mel_ir_c2 **owner)
{
    ams_mel_ir_detach_observation *ticket = NULL;
    ams_mel_ir_detach_result_v1 result = {99U, 99U, 99U, 99U, 99U};
    const struct Calls before = calls();
    CHECK(ams_mel_ir_c2_close_with_result_v1(owner, &result, &ticket) == AMS_MEL_OK);
    CHECK(!*owner && !ticket && result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_ABSENT);
    CHECK(result.detach_state == AMS_MEL_IR_DETACH_NO_ATTEMPT && result.provider_return == 0U &&
          result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED && !result.disable_failed);
    CHECK(same_calls(before, calls()));
}

/* Immediate outcome after parent-first Session Close. `expected` is the exact
 * first provider Return; `threw` selects a throwing provider detach. */
static void scenario_immediate(const char *provider, uint32_t expected, int threw, int disable_failed)
{
    ams_mel_session *session = open_session(provider);
    ams_mel_ir_c2 *owner = open_c2(session);
    ams_mel_ir_detach_observation *ticket = NULL;
    ams_mel_ir_detach_observation *occupied = (ams_mel_ir_detach_observation *)&ticket;
    const ams_mel_ir_detach_result_v1 untouched = {99U, 99U, 99U, 99U, 99U};
    ams_mel_ir_detach_result_v1 result = untouched;
    CHECK(ams_mel_ir_c2_close_with_result_v1(NULL, &result, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, NULL, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, &occupied) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(owner && same(&result, &untouched) && occupied == (ams_mel_ir_detach_observation *)&ticket);
    CHECK(count("channel_detached") == 0U && count("channel_detach_failed") == 0U);
    if (disable_failed) CHECK(ams_mel_ir_c2_enable(owner, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_session_close(&session, NO_DIAG) == AMS_MEL_OK); // parent first
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, &ticket) == AMS_MEL_OK);
    CHECK(!ticket && result.disable_failed == (uint32_t)disable_failed);
    CHECK(result.detach_state == (threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED));
    CHECK(result.provider_return == (threw ? 0U : expected));
    if (expected || threw) {
        const ams_mel_ir_detach_result_v1 first = result;
        CHECK(owner && result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_RETAINED);
        CHECK(result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_RETAINED);
        CHECK(count("c2_channel_destroyed") == 0U && count("channel_detach_failed") == 1U);
        CHECK(count("channel_detached") == 0U);
        /* Explicit retry is a new attempt with a new value; the first is kept. */
        CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, &ticket) == AMS_MEL_OK);
        CHECK(!owner && !ticket && result.detach_state == AMS_MEL_IR_DETACH_RETURNED);
        CHECK(result.provider_return == 0U && result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED);
        CHECK(first.provider_return == (threw ? 0U : expected) &&
              first.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_RETAINED &&
              first.owner_disposition == AMS_MEL_IR_DETACH_OWNER_RETAINED);
        CHECK(count("channel_detach_failed") == 1U);
    } else {
        CHECK(result.cleanup_state == (disable_failed ? AMS_MEL_IR_DETACH_CLEANUP_FAILED :
               AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED));
    }
    CHECK(!owner && result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED);
    CHECK(count("channel_detached") == 1U && count("c2_disabled") == (unsigned)disable_failed);
    CHECK(count("c2_channel_destroyed") == 1U);
    expect_absent(&owner);
    CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 0U, &result) == AMS_MEL_OK);
    CHECK(result.detach_state == AMS_MEL_IR_DETACH_UNAVAILABLE &&
          result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_UNKNOWN);
    finish(1);
}

/* A registered application Buffer rejects Close before admission changes. */
static void scenario_guard(void)
{
    ams_mel_session *session = open_session("registration020-normal");
    ams_mel_ir_c2 *owner = open_c2(session);
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_return_result_v1 code = {99U, 99U};
    ams_mel_ir_detach_observation *ticket = NULL;
    ams_mel_ir_detach_result_v1 result;
    ams_mel_ir_return_t provider = 0U;
    size_t requests = 99U;
    CHECK(ams_mel_ir_channel_from_c2(owner, &view, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_buffer_open(session, 16U, -20, &buffer, &provider, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_channel_register_buffer(view, buffer, &provider, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, &ticket) == AMS_MEL_OK);
    CHECK(owner && !ticket && result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_REJECTED);
    CHECK(result.detach_state == AMS_MEL_IR_DETACH_NO_ATTEMPT && result.provider_return == 0U &&
          result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED && !result.disable_failed);
    CHECK(count("channel_detached") == 0U && count("c2_disabled") == 0U);
    /* Admission did not change: an inherited request is still accepted. */
    CHECK(ams_mel_ir_c2_send_keepalive(owner, &request, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_return_request_wait(request, 10000U, &code, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_return_request_close(&request, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_test_c2_requests(owner, &requests) && requests == 0U);
    CHECK(ams_mel_ir_channel_unregister_buffer(view, buffer, &provider, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_buffer_close(&buffer, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_channel_close(&view, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, &ticket) == AMS_MEL_OK);
    CHECK(!owner && !ticket && result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED);
    CHECK(result.detach_state == AMS_MEL_IR_DETACH_RETURNED && result.provider_return == 0U &&
          result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED);
    CHECK(count("channel_detached") == 1U);
    CHECK(ams_mel_session_close(&session, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_shutdown(10000U, NO_DIAG) == AMS_MEL_OK);
    finish(1);
}

enum Ticket { SUCCESS, REFUSE, DISCARD, BOUNDARIES, MODE, DISABLE_FAIL, METADATA };

static const char *ticket_provider(enum Ticket kind)
{
    switch (kind) {
    case REFUSE: return "c2-detach056b-held-fail";
    case BOUNDARIES: return "c2-detach056b-boundaries";
    case MODE: return "c2-detach056b-held-mode";
    case DISABLE_FAIL: return "c2-detach056b-held-disable-fail";
    default: return "c2-detach056b-held";
    }
}

/* Deferred Close with one admitted request (inherited KeepAlive or the
 * C2-specific Mode request), followed by parent-first Session Close. */
static void scenario_ticket(enum Ticket kind)
{
    const int refuse = kind == REFUSE, discard = kind == DISCARD, mode = kind == MODE;
    const int disable_failed = kind == DISABLE_FAIL;
    const ams_mel_ir_detach_result_v1 pending = {AMS_MEL_IR_DETACH_OWNER_CONSUMED,
        AMS_MEL_IR_DETACH_PENDING, 0U, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0U};
    ams_mel_session *session = open_session(ticket_provider(kind));
    ams_mel_ir_c2 *owner = open_c2(session);
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_mode_request *mode_request = NULL;
    ams_mel_ir_c2_metadata *metadata = NULL;
    ams_mel_ir_c2_metadata_event *event = NULL;
    ams_mel_ir_detach_observation *ticket = NULL;
    ams_mel_ir_detach_result_v1 result, first;
    ams_mel_ir_return_result_v1 code = {99U, 99U};
    ams_mel_ir_mode_result_v1 mode_result;
    uint64_t observed = 0;
    barrier_fn barrier = NULL;
    struct Calls before;
    if (mode || disable_failed) CHECK(ams_mel_ir_c2_enable(owner, NO_DIAG) == AMS_MEL_OK);
    if (kind == METADATA) CHECK(ams_mel_ir_c2_metadata_open(owner, 4U, &metadata, NO_DIAG) == AMS_MEL_OK);
    if (mode) CHECK(ams_mel_ir_c2_submit_operate(owner, 7U, &mode_request, NO_DIAG) == AMS_MEL_OK);
    else CHECK(ams_mel_ir_c2_send_keepalive(owner, &request, NO_DIAG) == AMS_MEL_OK);
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, &ticket) == AMS_MEL_OK);
    CHECK(!owner && ticket && same(&result, &pending));
    first = result;
    /* Poll, bounded wait and a rejected reuse of the slot change nothing. */
    before = calls();
    CHECK(before.detached == 0U && before.refused == 0U && before.disabled == 0U);
    CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 0U, &result) == AMS_MEL_OK && same(&result, &pending));
    CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 2U, &result) == AMS_MEL_OK && same(&result, &pending));
    CHECK(ams_mel_ir_c2_close_with_result_v1(&owner, &result, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(same(&result, &pending) && same_calls(before, calls()));
    if (metadata) /* Deferral leaves the existing receiver Active. */
        CHECK(ams_mel_ir_c2_metadata_receive(metadata, 0U, &event, NO_DIAG) == AMS_MEL_TIMEOUT);
    if (discard) {
        CHECK(ams_mel_ir_detach_observation_close_v1(&ticket) == AMS_MEL_OK && !ticket);
        CHECK(ams_mel_ir_detach_observation_close_v1(&ticket) == AMS_MEL_OK && !ticket);
        CHECK(same_calls(before, calls()));
    }
    CHECK(ams_mel_session_close(&session, NO_DIAG) == AMS_MEL_OK);
    if (kind == BOUNDARIES) {
        *(void **)(&barrier) = dlsym(pin, "mock_c2_send_barrier");
        CHECK(barrier && barrier(13U, 0U, 0U) && barrier(14U, 0U, 0U));
    }
    CHECK(release_family(mode ? MODE_FAMILY : RETURN_FAMILY, 1U) == 1);
    if (kind == BOUNDARIES) {
        CHECK(barrier(14U, 1U, 0U)); /* inside Control::detachChannel */
        CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 0U, &result) == AMS_MEL_OK);
        CHECK(result.detach_state == AMS_MEL_IR_DETACH_IN_PROGRESS &&
              result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING);
        CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 2U, &result) == AMS_MEL_OK);
        CHECK(result.detach_state == AMS_MEL_IR_DETACH_IN_PROGRESS); /* bounded wait expired */
        CHECK(barrier(14U, 2U, 0U) && barrier(13U, 1U, 0U)); /* C2 channel destructor */
        CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 2U, &result) == AMS_MEL_OK);
        CHECK(result.detach_state == AMS_MEL_IR_DETACH_RETURNED && result.provider_return == 0U &&
              result.cleanup_state == AMS_MEL_IR_DETACH_CLEANUP_PENDING);
        CHECK(barrier(13U, 2U, 0U));
    }
    if (!discard) {
        CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 10000U, &result) == AMS_MEL_OK);
        CHECK(result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_CONSUMED);
        CHECK(result.detach_state == AMS_MEL_IR_DETACH_RETURNED &&
              result.provider_return == (refuse ? 2U : 0U));
        CHECK(result.cleanup_state == (refuse ? AMS_MEL_IR_DETACH_CLEANUP_RETAINED :
               disable_failed ? AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED));
        CHECK(result.disable_failed == (uint32_t)disable_failed);
        CHECK(same(&first, &pending)); /* The owned Close snapshot never changes. */
        CHECK(ams_mel_ir_c2_close(&owner, NO_DIAG) == AMS_MEL_OK); /* legacy: absent owner */
    }
    if (mode) {
        CHECK(ams_mel_ir_mode_request_wait(mode_request, 10000U, &mode_result, NO_DIAG) == AMS_MEL_OK);
        CHECK(ams_mel_ir_mode_request_close(&mode_request, NO_DIAG) == AMS_MEL_OK);
        CHECK(ams_mel_test_completion_owner(MODE_FAMILY, 1U, &observed));
    } else {
        CHECK(ams_mel_ir_return_request_wait(request, 10000U, &code, NO_DIAG) ==
              (refuse || disable_failed ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
        CHECK(ams_mel_ir_return_request_close(&request, NO_DIAG) == AMS_MEL_OK);
        CHECK(ams_mel_test_completion_owner(RETURN_FAMILY, 1U, &observed));
    }
    if (metadata) {
        CHECK(ams_mel_ir_c2_metadata_receive(metadata, 10000U, &event, NO_DIAG) == AMS_MEL_STREAM_STOPPED);
        CHECK(ams_mel_ir_c2_metadata_close(&metadata, NO_DIAG) == AMS_MEL_OK);
    }
    /* Exactly the provider calls legacy deferred cleanup makes; no retry. */
    CHECK(count("channel_detached") == (refuse ? 0U : 1U));
    CHECK(count("channel_detach_failed") == (refuse ? 1U : 0U));
    CHECK(count("c2_disabled") == (mode || disable_failed ? 1U : 0U));
    CHECK(count("c2_channel_destroyed") == (refuse ? 0U : 1U));
    if (!refuse) CHECK(ams_mel_shutdown(10000U, NO_DIAG) == AMS_MEL_OK);
    finish(!refuse); /* A live observation must not retain the provider library. */
    if (!discard) {
        const ams_mel_ir_detach_result_v1 saved = result;
        CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 0U, &result) == AMS_MEL_OK && same(&result, &saved));
        CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 5U, &result) == AMS_MEL_OK && same(&result, &saved));
    }
    CHECK(ams_mel_ir_detach_observation_close_v1(&ticket) == AMS_MEL_OK && !ticket);
    CHECK(ams_mel_ir_detach_observation_read_v1(ticket, 0U, &result) == AMS_MEL_OK);
    CHECK(result.detach_state == AMS_MEL_IR_DETACH_UNAVAILABLE &&
          result.owner_disposition == AMS_MEL_IR_DETACH_OWNER_UNKNOWN);
}

int main(int argc, char **argv)
{
    const char *name;
    CHECK(argc == 2);
    name = argv[1];
    if (!strcmp(name, "result-success")) scenario_immediate("c2-detach056b-basic", 0U, 0, 0);
    else if (!strcmp(name, "result-disable-fail")) scenario_immediate("c2-disable-fail", 0U, 0, 1);
    else if (!strcmp(name, "result-throw")) scenario_immediate("c2-detach056b-throw", 0U, 1, 0);
    else if (!strcmp(name, "result-fail")) scenario_immediate("c2-detach-fail", 2U, 0, 0);
    else if (!strcmp(name, "result-bad-pointer"))
        scenario_immediate("c2-detach056b-return-bad-pointer", 1U, 0, 0);
    else if (!strcmp(name, "result-not-supported"))
        scenario_immediate("c2-detach056b-return-not-supported", 3U, 0, 0);
    else if (!strcmp(name, "result-not-implemented"))
        scenario_immediate("c2-detach056b-return-not-implemented", 4U, 0, 0);
    else if (!strcmp(name, "result-unknown"))
        scenario_immediate("c2-detach056b-return-unknown", UINT32_MAX, 0, 0);
    else if (!strcmp(name, "guard")) scenario_guard();
    else if (!strcmp(name, "ticket-success")) scenario_ticket(SUCCESS);
    else if (!strcmp(name, "ticket-fail")) scenario_ticket(REFUSE);
    else if (!strcmp(name, "ticket-discard")) scenario_ticket(DISCARD);
    else if (!strcmp(name, "ticket-boundaries")) scenario_ticket(BOUNDARIES);
    else if (!strcmp(name, "ticket-mode")) scenario_ticket(MODE);
    else if (!strcmp(name, "ticket-disable-fail")) scenario_ticket(DISABLE_FAIL);
    else if (!strcmp(name, "ticket-metadata")) scenario_ticket(METADATA);
    else CHECK(!"unknown scenario");
    printf("%s passed\n", name);
    return 0;
}
