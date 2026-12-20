#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>

#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); exit(1); } } while (0)
#define NONE NULL, 0, NULL
#define OK(call) CHECK((call) == AMS_MEL_OK)

typedef ams_mel_ir_detach_result_v1 Result;
typedef ams_mel_ir_detach_observation Ticket;

static char log_path[] = "/tmp/ams-track-detach-XXXXXX";
static ams_mel_session *session;
static ams_mel_ir_track *owner;
static ams_mel_ir_channel *view;
static void *pin;
static int (*release_family)(unsigned, unsigned);
static int (*barrier)(unsigned, unsigned, unsigned);
static void (*registration_hook)(void (*)(void));
static void (*enable_hook)(void (*)(void));
static void (*disable_hook)(void (*)(void));
static unsigned reentries;

static unsigned count(const char *event)
{
    unsigned matches = 0;
    char line[160];
    FILE *file = fopen(log_path, "r");
    CHECK(file);
    while (fgets(line, sizeof line, file)) {
        line[strcspn(line, "\n")] = '\0';
        if (!strcmp(line, event)) ++matches;
    }
    CHECK(fclose(file) == 0);
    return matches;
}

static void calls(unsigned detached, unsigned refused, unsigned disabled, unsigned destroyed)
{
    CHECK(count("channel_detached") == detached);
    CHECK(count("channel_detach_failed") == refused);
    CHECK(count("track_disabled") == disabled);
    CHECK(count("track_channel_destroyed") == destroyed);
}

static void attach(const char *scenario)
{
    const int fd = mkstemp(log_path);
    CHECK(fd >= 0 && close(fd) == 0);
    CHECK(setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1) == 0);
    OK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session, NONE));
    pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(pin);
#define HOOK(variable, symbol) do { \
    void *address = dlsym(pin, symbol); \
    _Static_assert(sizeof(variable) == sizeof(address), "POSIX function pointer size"); \
    memcpy(&variable, &address, sizeof variable); \
    CHECK(variable); \
} while (0)
    HOOK(release_family, "mock_completion_release_family");
    HOOK(barrier, "mock_c2_send_barrier");
    HOOK(registration_hook, "mock_registration_reentry");
    HOOK(enable_hook, "mock_enable_reentry");
    HOOK(disable_hook, "mock_disable_reentry");
#undef HOOK
    const ams_mel_ir_track_config_v1 config = {.channel_type = AMS_MEL_IR_CHANNEL_IRST_TRACK};
    OK(ams_mel_ir_track_open(session, &config, &owner, NONE));
    OK(ams_mel_ir_channel_from_track(owner, &view, NONE));
}

static void retire(int retained)
{
    CHECK(!owner);
    OK(ams_mel_ir_channel_close(&view, NONE));
    OK(ams_mel_session_close(&session, NONE));
    CHECK(dlclose(pin) == 0);
    CHECK(ams_mel_shutdown(retained ? 5U : 10000U, NONE) ==
          (retained ? AMS_MEL_TIMEOUT : AMS_MEL_OK));
    CHECK(count("library_unloaded") == (retained ? 0U : 1U));
}

static void snapshot(Result r, uint32_t disposition, uint32_t attempt, uint32_t code,
                     uint32_t cleanup, uint32_t disable_failed)
{
    CHECK(r.owner_disposition == disposition && r.detach_state == attempt);
    CHECK(r.provider_return == code && r.cleanup_state == cleanup);
    CHECK(r.disable_failed == disable_failed);
}

static Result read_ticket(Ticket *ticket, uint32_t ms)
{
    Result result;
    OK(ams_mel_ir_detach_observation_read_v1(ticket, ms, &result));
    return result;
}

static Result close_typed(Ticket **ticket)
{
    Result result;
    OK(ams_mel_ir_track_close_with_result_v1(&owner, &result, ticket));
    return result;
}

static void pending(Result result)
{
    snapshot(result, AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING,
             0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
}

enum Disable { NOT_OWED, CLOSE_DISABLE, STANDALONE_DISABLE };

static void immediate(const char *scenario, uint32_t code, int threw, enum Disable disable,
                      int disable_failed)
{
    attach(scenario);
    if (disable != NOT_OWED) OK(ams_mel_ir_track_enable(owner, NONE));
    if (disable == STANDALONE_DISABLE) {
        uint32_t returned;
        CHECK(ams_mel_ir_channel_disable(view, &returned, NONE) == AMS_MEL_PROVIDER_FAILED);
        CHECK(returned == AMS_MEL_IR_RETURN_FAIL);
    }
    OK(ams_mel_session_close(&session, NONE));
    Ticket *ticket = NULL;
    ams_mel_ir_track *saved = owner;
    const Result first = close_typed(&ticket);
    const unsigned refused = (code != 0U || threw);
    unsigned disables = disable != NOT_OWED;
    if (refused) {
        CHECK(owner == saved && !ticket);
        calls(0, 1, disables, 0);
        if (disable == CLOSE_DISABLE) ++disables;
        snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_RETURNED, 0, disable_failed ?
                 AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED,
                 (uint32_t)disable_failed);
    }
    CHECK(!owner && !ticket);
    snapshot(first, refused ? AMS_MEL_IR_DETACH_OWNER_RETAINED : AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED, code,
             refused ? AMS_MEL_IR_DETACH_CLEANUP_RETAINED : disable_failed ?
             AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED,
             (uint32_t)disable_failed);
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_ABSENT, AMS_MEL_IR_DETACH_NO_ATTEMPT,
             0, AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    retire(0);
    calls(1, refused, disables, 1);
}

static void assert_guard(void)
{
    ams_mel_ir_track *saved = owner;
    Ticket *ticket = NULL;
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_REJECTED, AMS_MEL_IR_DETACH_NO_ATTEMPT,
             0, AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    CHECK(owner == saved && !ticket);
    calls(0, 0, 0, 0);
}

static void close_during_registration(void)
{
    ++reentries;
    assert_guard();
}

static void guard(void)
{
    attach("registration020-reentry");
    ams_mel_ir_buffer *buffer = NULL;
    uint32_t code;
    OK(ams_mel_ir_buffer_open(session, 16, -20, &buffer, &code, NONE));
    Result sentinel = {9, 8, 7, 6, 5};
    Ticket *ticket = NULL;
    ams_mel_ir_track *saved = owner;
    CHECK(ams_mel_ir_track_close_with_result_v1(NULL, &sentinel, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_track_close_with_result_v1(&owner, NULL, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_track_close_with_result_v1(&owner, &sentinel, NULL) == AMS_MEL_INVALID_ARGUMENT);
    snapshot(sentinel, 9, 8, 7, 6, 5);
    CHECK(owner == saved && !ticket);
    registration_hook(close_during_registration);
    OK(ams_mel_ir_channel_register_buffer(view, buffer, &code, NONE));
    CHECK(reentries == 1);
    assert_guard();
    OK(ams_mel_ir_channel_unregister_buffer(view, buffer, &code, NONE));
    OK(ams_mel_ir_buffer_close(&buffer, NONE));
    OK(ams_mel_ir_track_close(&owner, NONE));
    retire(0);
    calls(1, 0, 0, 1);
}

/* Each outbound family is the final claim once; otherwise another pending
 * claim could mask an incorrectly missing claim in the shared counter. */
static void deferred_typed(int response)
{
    attach("track-disable038-requests");
    ams_mel_ir_track_metadata *metadata = NULL;
    OK(ams_mel_ir_track_metadata_open(owner, 8, &metadata, NONE));
    OK(ams_mel_ir_track_enable(owner, NONE));
    ams_mel_ir_track_update_request *update_request = NULL;
    ams_mel_ir_track_system_response_request *response_request = NULL;
    if (response) {
        const ams_mel_ir_system_track_data_response_v1 input = {0};
        OK(ams_mel_ir_track_submit_system_track_data_response(owner, &input, &response_request, NONE));
    } else {
        const ams_mel_ir_track_data_update_v1 input = {0};
        OK(ams_mel_ir_track_submit_update(owner, &input, &update_request, NONE));
    }
    Ticket *ticket = NULL;
    const Result first = close_typed(&ticket);
    CHECK(!owner && ticket);
    pending(first);
    pending(read_ticket(ticket, 1));
    // Queued metadata drains without completing the request or detaching.
    ams_mel_ir_track_metadata_event *event = NULL;
    for (unsigned i = 0; i < 8; ++i) {
        OK(ams_mel_ir_track_metadata_receive(metadata, 0, &event, NONE));
        OK(ams_mel_ir_track_metadata_event_close(&event, NONE));
    }
    CHECK(ams_mel_ir_track_metadata_receive(metadata, 0, &event, NONE) == AMS_MEL_STREAM_STOPPED);
    OK(ams_mel_ir_track_metadata_close(&metadata, NONE));
    calls(0, 0, 0, 0);
    if (response) {
        // Disposal while pending cannot cancel the future or take over Close.
        OK(ams_mel_ir_detach_observation_close_v1(&ticket));
        snapshot(read_ticket(ticket, 0), AMS_MEL_IR_DETACH_OWNER_UNKNOWN, AMS_MEL_IR_DETACH_UNAVAILABLE,
                 0, AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
        CHECK(release_family(19, 1) == 1);
        ams_mel_ir_track_system_response_result_v1 result;
        OK(ams_mel_ir_track_system_response_request_wait(response_request, 10000, &result, NONE));
        OK(ams_mel_ir_track_system_response_request_close(&response_request, NONE));
    } else {
        CHECK(release_family(5, 1) == 1);
        ams_mel_ir_track_update_result_v1 result;
        OK(ams_mel_ir_track_update_request_wait(update_request, 10000, &result, NONE));
        OK(ams_mel_ir_track_update_request_close(&update_request, NONE));
    }
    retire(0);
    if (ticket) snapshot(read_ticket(ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                         AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
    OK(ams_mel_ir_detach_observation_close_v1(&ticket));
    pending(first);
    calls(1, 0, 1, 1);
}

static void deferred_common(const char *mode)
{
    const int refused = !strcmp(mode, "deferred-refusal");
    const int threw = !strcmp(mode, "deferred-throw");
    const int uncertain = !strcmp(mode, "uncertain");
    const int early = !strcmp(mode, "uncertain-early");
    CHECK(refused || threw || uncertain || early);
    attach(refused ? "track-detach056f-return-max" : threw ? "track-detach056f-throw" :
           early ? "track-disable038-requests" : "track-basic");
    if (uncertain)
        CHECK(setenv("AMS_MEL_TEST_TRACK_COMMON_FINISH_FAILURE", "exception", 1) == 0);
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_return_result_v1 value;
    if (early) {
        const ams_mel_ir_track_data_update_v1 input = {0};
        ams_mel_ir_track_update_request *lost = NULL;
        OK(ams_mel_ir_track_enable(owner, NONE));
        CHECK(setenv("AMS_MEL_TEST_TRACK_UPDATE_POST_SEND_FAILURE", "allocation", 1) == 0);
        CHECK(ams_mel_ir_track_submit_update(owner, &input, &lost, NONE) == AMS_MEL_INTERNAL_ERROR);
        CHECK(!lost && release_family(5, 1) == 1);
    } else {
        OK(ams_mel_ir_channel_send_keepalive(view, &request, NONE));
    }
    Ticket *ticket = NULL;
    const Result first = close_typed(&ticket);
    CHECK(!owner && ticket);
    const uint32_t attempt = (uncertain || early) ? AMS_MEL_IR_DETACH_UNCERTAIN :
        threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED;
    const uint32_t cleanup = (uncertain || early) ? AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN :
        AMS_MEL_IR_DETACH_CLEANUP_RETAINED;
    if (early) snapshot(first, AMS_MEL_IR_DETACH_OWNER_CONSUMED, attempt, 0, cleanup, 0);
    else {
        pending(first);
        // An occupied observation must not be overwritten, even with no owner.
        Ticket *saved = ticket;
        Result sentinel = {9, 8, 7, 6, 5};
        CHECK(ams_mel_ir_track_close_with_result_v1(&owner, &sentinel, &ticket) == AMS_MEL_INVALID_ARGUMENT);
        snapshot(sentinel, 9, 8, 7, 6, 5);
        CHECK(ticket == saved);
        calls(0, 0, 0, 0);
        if (refused) CHECK(barrier(14, 0, 0));
        CHECK(release_family(1, 1) == 1);
        if (refused) {
            CHECK(barrier(14, 1, 0));
            snapshot(read_ticket(ticket, 1), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                     AMS_MEL_IR_DETACH_IN_PROGRESS, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
            calls(0, 0, 0, 0);
            CHECK(barrier(14, 2, 0));
        }
        CHECK(ams_mel_ir_return_request_wait(request, 10000, &value, NONE) == AMS_MEL_PROVIDER_FAILED);
        OK(ams_mel_ir_return_request_close(&request, NONE));
    }
    snapshot(read_ticket(ticket, 10000), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             attempt, refused ? UINT32_MAX : 0, cleanup, 0);
    OK(ams_mel_ir_detach_observation_close_v1(&ticket));
    retire(1);
    calls(0, refused || threw, 0, 0);
}

static Ticket *lifecycle_ticket;

static void close_during_lifecycle(void)
{
    ++reentries;
    pending(close_typed(&lifecycle_ticket));
    CHECK(!owner && lifecycle_ticket);
    pending(read_ticket(lifecycle_ticket, 0));
    CHECK(!count("channel_detached") && !count("track_channel_destroyed"));
}

static void lifecycle_reentry(int disable)
{
    attach("track-disable038-reentry");
    if (disable) {
        uint32_t code;
        OK(ams_mel_ir_track_enable(owner, NONE));
        disable_hook(close_during_lifecycle);
        OK(ams_mel_ir_channel_disable(view, &code, NONE));
        CHECK(code == AMS_MEL_IR_RETURN_SUCCESS);
    } else {
        enable_hook(close_during_lifecycle);
        OK(ams_mel_ir_track_enable(owner, NONE));
    }
    CHECK(reentries == 1);
    retire(0);
    snapshot(read_ticket(lifecycle_ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
    OK(ams_mel_ir_detach_observation_close_v1(&lifecycle_ticket));
    calls(1, 0, 1, 1);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const char *mode = argv[1];
    if (!strcmp(mode, "success")) immediate("track-basic", 0, 0, NOT_OWED, 0);
    else if (!strcmp(mode, "bad-pointer")) immediate("track-detach056f-return-bad-pointer", 1, 0, NOT_OWED, 0);
    else if (!strcmp(mode, "not-supported")) immediate("track-detach056f-return-not-supported", 3, 0, NOT_OWED, 0);
    else if (!strcmp(mode, "not-implemented")) immediate("track-detach056f-return-not-implemented", 4, 0, NOT_OWED, 0);
    else if (!strcmp(mode, "unknown")) immediate("track-detach056f-return-unknown", 0x80000051U, 0, NOT_OWED, 0);
    else if (!strcmp(mode, "max")) immediate("track-detach056f-return-max", UINT32_MAX, 0, CLOSE_DISABLE, 0);
    else if (!strcmp(mode, "throw")) immediate("track-detach056f-throw", 0, 1, NOT_OWED, 0);
    else if (!strcmp(mode, "disable-fail")) immediate("track-disable038-fail", 0, 0, CLOSE_DISABLE, 1);
    else if (!strcmp(mode, "standalone-disable")) immediate("track-disable038-sticky-detach", 2, 0, STANDALONE_DISABLE, 1);
    else if (!strcmp(mode, "disable-retry")) immediate("track-disable038-close-retry", 2, 0, CLOSE_DISABLE, 1);
    else if (!strcmp(mode, "guard")) guard();
    else if (!strcmp(mode, "update") || !strcmp(mode, "response-discard")) deferred_typed(!strcmp(mode, "response-discard"));
    else if (!strcmp(mode, "enable-reentry") || !strcmp(mode, "disable-reentry")) lifecycle_reentry(!strcmp(mode, "disable-reentry"));
    else deferred_common(mode);
    CHECK(unlink(log_path) == 0);
    return 0;
}
