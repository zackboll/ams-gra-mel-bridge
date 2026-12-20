/* C11; one process and lifetime log per fixture. */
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

static char log_path[] = "/tmp/ams-scheduling-detach-XXXXXX";
static ams_mel_session *session;
static ams_mel_ir_scheduling *owner;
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
    CHECK(count("scheduling_disabled") == disabled);
    CHECK(count("scheduling_channel_destroyed") == destroyed);
}

static void attach(const char *scenario)
{
    int fd = mkstemp(log_path);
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
    const ams_mel_ir_scheduling_config_v1 config = {.channel_type = AMS_MEL_IR_CHANNEL_SCHEDULING};
    OK(ams_mel_ir_scheduling_open(session, &config, &owner, NONE));
}

static void retire(int retained)
{
    CHECK(!owner);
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
    OK(ams_mel_ir_scheduling_close_with_result_v1(&owner, &result, ticket));
    return result;
}

static void immediate(const char *scenario, uint32_t code, int threw, int disable)
{
    attach(scenario);
    if (disable) OK(ams_mel_ir_scheduling_enable(owner, NONE));
    if (disable == 2) {
        ams_mel_ir_channel *view = NULL;
        uint32_t returned;
        OK(ams_mel_ir_channel_from_scheduling(owner, &view, NONE));
        CHECK(ams_mel_ir_channel_disable(view, &returned, NONE) == AMS_MEL_PROVIDER_FAILED);
        CHECK(returned == AMS_MEL_IR_RETURN_FAIL);
        OK(ams_mel_ir_channel_close(&view, NONE));
    }
    OK(ams_mel_session_close(&session, NONE));
    Ticket *ticket = NULL;
    ams_mel_ir_scheduling *saved = owner;
    const Result first = close_typed(&ticket);
    CHECK(!ticket);
    if (code || threw) {
        CHECK(owner == saved);
        calls(0, 1, disable != 0, 0);
        snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
        snapshot(first, AMS_MEL_IR_DETACH_OWNER_RETAINED,
                 threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED,
                 code, AMS_MEL_IR_DETACH_CLEANUP_RETAINED, disable != 0);
    } else {
        snapshot(first, AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED, 0,
                 disable ? AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED,
                 disable != 0);
    }
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_ABSENT, AMS_MEL_IR_DETACH_NO_ATTEMPT,
             0, AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    CHECK(!ticket);
    snapshot(read_ticket(ticket, 2), AMS_MEL_IR_DETACH_OWNER_UNKNOWN,
             AMS_MEL_IR_DETACH_UNAVAILABLE, 0, AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    retire(0);
    calls(1, code != 0 || threw, disable != 0, 1);
}

static void assert_guard(void)
{
    ams_mel_ir_scheduling *saved = owner;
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

static void guard(int reentrant)
{
    attach(reentrant ? "registration020-reentry" : "registration020-success");
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    uint32_t code;
    OK(ams_mel_ir_channel_from_scheduling(owner, &view, NONE));
    OK(ams_mel_ir_buffer_open(session, 16, -20, &buffer, &code, NONE));
    Result sentinel = {9, 8, 7, 6, 5};
    Ticket *ticket = NULL;
    ams_mel_ir_scheduling *saved = owner;
    CHECK(ams_mel_ir_scheduling_close_with_result_v1(NULL, &sentinel, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_scheduling_close_with_result_v1(&owner, NULL, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_scheduling_close_with_result_v1(&owner, &sentinel, NULL) == AMS_MEL_INVALID_ARGUMENT);
    snapshot(sentinel, 9, 8, 7, 6, 5);
    CHECK(owner == saved && !ticket);
    if (reentrant) registration_hook(close_during_registration);
    OK(ams_mel_ir_channel_register_buffer(view, buffer, &code, NONE));
    CHECK(reentries == (unsigned)reentrant);
    assert_guard();
    CHECK(ams_mel_ir_scheduling_close(&owner, NONE) == AMS_MEL_PROVIDER_FAILED && owner == saved);
    OK(ams_mel_ir_channel_unregister_buffer(view, buffer, &code, NONE));
    OK(ams_mel_ir_buffer_close(&buffer, NONE));
    OK(ams_mel_ir_channel_close(&view, NONE));
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED,
             0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
    retire(0);
    calls(1, 0, 0, 1);
}

static void legacy(void)
{
    attach("sched-detach056e-return-fail");
    OK(ams_mel_ir_scheduling_enable(owner, NONE));
    char diagnostic[128];
    ams_mel_ir_scheduling *saved = owner;
    CHECK(ams_mel_ir_scheduling_close(&owner, diagnostic, sizeof diagnostic, NULL) ==
          AMS_MEL_PROVIDER_FAILED);
    CHECK(owner == saved && strstr(diagnostic, "provider state retained"));
    calls(0, 1, 1, 0);
    OK(ams_mel_ir_scheduling_close(&owner, NONE));
    OK(ams_mel_ir_scheduling_close(&owner, NONE));
    retire(0);
    calls(1, 1, 1, 1);
}

static void deferred(const char *mode)
{
    const int boundaries = !strcmp(mode, "boundaries");
    const int discard = !strcmp(mode, "discard");
    const int refused = !strcmp(mode, "refusal");
    const int threw = !strcmp(mode, "deferred-throw");
    const int disable = !strcmp(mode, "deferred-disable");
    const int uncertain_early = !strcmp(mode, "uncertain-early");
    const int uncertain = uncertain_early || !strcmp(mode, "uncertain");
    CHECK(boundaries || discard || refused || threw || disable || uncertain || !strcmp(mode, "pending"));
    const int retained = refused || threw || uncertain;
    attach(boundaries ? "sched-detach056e-boundaries" : refused ? "sched-detach056e-return-max" :
           threw ? "sched-detach056e-throw" : disable ? "sched-disable-fail" : "sched-basic");
    if (uncertain)
        CHECK(setenv("AMS_MEL_TEST_SCHEDULING_FINISH_FAILURE", "exception", 1) == 0);
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_return_request *request = NULL;
    OK(ams_mel_ir_channel_from_scheduling(owner, &view, NONE));
    if (disable) OK(ams_mel_ir_scheduling_enable(owner, NONE));
    OK(ams_mel_ir_channel_send_keepalive(view, &request, NONE));
    OK(ams_mel_ir_channel_close(&view, NONE));
    OK(ams_mel_session_close(&session, NONE));
    if (boundaries) CHECK(barrier(14, 0, 0) && barrier(13, 0, 0));
    ams_mel_ir_return_result_v1 reply;
    if (uncertain_early) {
        CHECK(release_family(1, 1));
        CHECK(ams_mel_ir_return_request_wait(request, 10000, &reply, NONE) == AMS_MEL_PROVIDER_FAILED);
    }
    Ticket *ticket = NULL;
    const Result first = close_typed(&ticket);
    CHECK(!owner && ticket);
    Result sentinel = {9, 8, 7, 6, 5};
    Ticket *occupied = ticket;
    CHECK(ams_mel_ir_scheduling_close_with_result_v1(&owner, &sentinel, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ticket == occupied && !owner);
    snapshot(sentinel, 9, 8, 7, 6, 5);
    const uint32_t first_attempt = uncertain_early ? AMS_MEL_IR_DETACH_UNCERTAIN : AMS_MEL_IR_DETACH_PENDING;
    const uint32_t first_cleanup = uncertain_early ? AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN :
        AMS_MEL_IR_DETACH_CLEANUP_PENDING;
    snapshot(read_ticket(ticket, 2), AMS_MEL_IR_DETACH_OWNER_CONSUMED, first_attempt, 0, first_cleanup, 0);
    if (discard) OK(ams_mel_ir_detach_observation_close_v1(&ticket));
    calls(0, 0, 0, 0);
    CHECK(count("keepalive_sent") == 1);
    if (!uncertain_early) CHECK(release_family(1, 1));
    if (boundaries) {
        CHECK(barrier(14, 1, 0));
        snapshot(read_ticket(ticket, 2), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_IN_PROGRESS, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
        calls(0, 0, 0, 0);
        CHECK(barrier(14, 2, 0) && barrier(13, 1, 0));
        snapshot(read_ticket(ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
        calls(1, 0, 0, 0);
        CHECK(barrier(13, 2, 0));
    }
    CHECK(ams_mel_ir_return_request_wait(request, 10000, &reply, NONE) ==
          (retained || disable ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    OK(ams_mel_ir_return_request_close(&request, NONE));
    const uint32_t attempt = uncertain ? AMS_MEL_IR_DETACH_UNCERTAIN :
        threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED;
    const uint32_t cleanup = uncertain ? AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN :
        retained ? AMS_MEL_IR_DETACH_CLEANUP_RETAINED :
        disable ? AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED;
    const uint32_t code = refused ? UINT32_MAX : 0;
    if (ticket) snapshot(read_ticket(ticket, 10000), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                         attempt, code, cleanup, disable != 0);
    calls(!retained, refused || threw, disable, !retained);
    retire(retained);
    if (ticket) snapshot(read_ticket(ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                         attempt, code, cleanup, disable != 0);
    OK(ams_mel_ir_detach_observation_close_v1(&ticket));
    snapshot(first, AMS_MEL_IR_DETACH_OWNER_CONSUMED, first_attempt, 0, first_cleanup, 0);
    calls(!retained, refused || threw, disable, !retained);
}

static Ticket *lifecycle_ticket;

static void close_during_lifecycle(void)
{
    ++reentries;
    snapshot(close_typed(&lifecycle_ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             AMS_MEL_IR_DETACH_PENDING, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    CHECK(!owner && lifecycle_ticket);
    snapshot(read_ticket(lifecycle_ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             AMS_MEL_IR_DETACH_PENDING, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    CHECK(!count("channel_detached") && !count("scheduling_channel_destroyed"));
}

static void lifecycle_reentry(int disable)
{
    attach("registration020-reentry");
    if (disable) {
        ams_mel_ir_channel *view = NULL;
        uint32_t code;
        OK(ams_mel_ir_scheduling_enable(owner, NONE));
        OK(ams_mel_ir_channel_from_scheduling(owner, &view, NONE));
        disable_hook(close_during_lifecycle);
        OK(ams_mel_ir_channel_disable(view, &code, NONE));
        CHECK(code == AMS_MEL_IR_RETURN_SUCCESS);
        OK(ams_mel_ir_channel_close(&view, NONE));
    } else {
        enable_hook(close_during_lifecycle);
        OK(ams_mel_ir_scheduling_enable(owner, NONE));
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
    if (!strcmp(mode, "success")) immediate("sched-basic", 0, 0, 0);
    else if (!strcmp(mode, "bad-pointer")) immediate("sched-detach056e-return-bad-pointer", 1, 0, 0);
    else if (!strcmp(mode, "fail")) immediate("sched-detach056e-return-fail", 2, 0, 0);
    else if (!strcmp(mode, "not-supported")) immediate("sched-detach056e-return-not-supported", 3, 0, 0);
    else if (!strcmp(mode, "not-implemented")) immediate("sched-detach056e-return-not-implemented", 4, 0, 0);
    else if (!strcmp(mode, "unknown")) immediate("sched-detach056e-return-unknown", 0x80000051U, 0, 0);
    else if (!strcmp(mode, "max")) immediate("sched-detach056e-return-max", UINT32_MAX, 0, 0);
    else if (!strcmp(mode, "throw")) immediate("sched-detach056e-throw", 0, 1, 0);
    else if (!strcmp(mode, "disable-fail")) immediate("sched-disable-fail", 0, 0, 1);
    else if (!strcmp(mode, "standalone-disable")) immediate("sched-disable-fail", 0, 0, 2);
    else if (!strcmp(mode, "disable-retry")) immediate("sched-detach056e-return-fail", 2, 0, 1);
    else if (!strcmp(mode, "guard")) guard(0);
    else if (!strcmp(mode, "reentrant-guard")) guard(1);
    else if (!strcmp(mode, "legacy")) legacy();
    else if (!strcmp(mode, "enable-reentry")) lifecycle_reentry(0);
    else if (!strcmp(mode, "disable-reentry")) lifecycle_reentry(1);
    else deferred(mode);
    CHECK(unlink(log_path) == 0);
    return 0;
}
