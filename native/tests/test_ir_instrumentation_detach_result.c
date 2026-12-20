/* C11, with a fresh mock provider process for each profile. */
#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>

#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); exit(1); } } while (0)
#define NO_DIAG NULL, 0, NULL
#define OK(call) CHECK((call) == AMS_MEL_OK)

typedef ams_mel_ir_detach_result_v1 Result;
typedef ams_mel_ir_detach_observation Ticket;

static char log_path[] = "/tmp/ams-instrumentation-detach-XXXXXX";
static ams_mel_session *session;
static ams_mel_ir_instrumentation *owner;
static void *pin;
static int (*release_family)(unsigned, unsigned);
static int (*barrier)(unsigned, unsigned, unsigned);
static void (*registration_hook)(void (*)(void));
static void (*enable_hook)(void (*)(void));
static unsigned registration_reentries;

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
    CHECK(count("instrumentation_disabled") == disabled);
    CHECK(count("instrumentation_channel_destroyed") == destroyed);
}

static void attach(const char *scenario)
{
    int fd = mkstemp(log_path);
    CHECK(fd >= 0 && close(fd) == 0);
    CHECK(setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1) == 0);
    OK(ams_mel_session_open(AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session, NO_DIAG));
    pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(pin);
    *(void **)(&release_family) = dlsym(pin, "mock_completion_release_family");
    *(void **)(&barrier) = dlsym(pin, "mock_c2_send_barrier");
    *(void **)(&registration_hook) = dlsym(pin, "mock_registration_reentry");
    *(void **)(&enable_hook) = dlsym(pin, "mock_enable_reentry");
    CHECK(release_family && barrier && registration_hook && enable_hook);
    ams_mel_ir_instrumentation_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_INSTRUMENTATION;
    OK(ams_mel_ir_instrumentation_open(session, &config, &owner, NO_DIAG));
}

static void retire(int retained)
{
    CHECK(!owner);
    OK(ams_mel_session_close(&session, NO_DIAG));
    CHECK(ams_mel_shutdown(retained ? 5U : 10000U, NO_DIAG) ==
          (retained ? AMS_MEL_TIMEOUT : AMS_MEL_OK));
    CHECK(dlclose(pin) == 0);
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
    OK(ams_mel_ir_instrumentation_close_with_result_v1(&owner, &result, ticket));
    return result;
}

static void immediate(const char *scenario, uint32_t code, int threw, int disable)
{
    attach(scenario);
    if (disable) OK(ams_mel_ir_instrumentation_enable(owner, NO_DIAG));
    if (disable == 2) {
        ams_mel_ir_channel *view = NULL;
        uint32_t returned;
        OK(ams_mel_ir_channel_from_instrumentation(owner, &view, NO_DIAG));
        CHECK(ams_mel_ir_channel_disable(view, &returned, NO_DIAG) == AMS_MEL_PROVIDER_FAILED);
        CHECK(returned == AMS_MEL_IR_RETURN_FAIL);
        OK(ams_mel_ir_channel_close(&view, NO_DIAG));
    }
    OK(ams_mel_session_close(&session, NO_DIAG));
    Ticket *ticket = NULL;
    ams_mel_ir_instrumentation *saved = owner;
    const Result first = close_typed(&ticket);
    CHECK(!ticket);
    if (code || threw) {
        CHECK(owner == saved);
        calls(0, 1, 0, 0);
        snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
        snapshot(first, AMS_MEL_IR_DETACH_OWNER_RETAINED,
                 threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED,
                 code, AMS_MEL_IR_DETACH_CLEANUP_RETAINED, 0);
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

static void sticky_disable(void)
{
    attach("instr-disable035-close-retry");
    OK(ams_mel_ir_instrumentation_enable(owner, NO_DIAG));
    Ticket *ticket = NULL;
    const Result first = close_typed(&ticket);
    CHECK(owner && !ticket);
    calls(0, 1, 1, 0);
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_FAILED, 1);
    snapshot(first, AMS_MEL_IR_DETACH_OWNER_RETAINED, AMS_MEL_IR_DETACH_RETURNED,
             AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_DETACH_CLEANUP_RETAINED, 1);
    retire(0);
    calls(1, 1, 2, 1);
}

static void assert_guard(void)
{
    ams_mel_ir_instrumentation *saved = owner;
    Ticket *ticket = NULL;
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_REJECTED, AMS_MEL_IR_DETACH_NO_ATTEMPT,
             0, AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    CHECK(owner == saved && !ticket);
    calls(0, 0, 0, 0);
}

static void close_during_registration(void)
{
    ++registration_reentries;
    assert_guard();
}

static void guard(int reentrant)
{
    attach(reentrant ? "registration020-reentry" : "registration020-success");
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    uint32_t code;
    OK(ams_mel_ir_channel_from_instrumentation(owner, &view, NO_DIAG));
    OK(ams_mel_ir_buffer_open(session, 16, -20, &buffer, &code, NO_DIAG));
    Result sentinel = {9, 8, 7, 6, 5};
    Ticket *ticket = NULL;
    ams_mel_ir_instrumentation *saved = owner;
    CHECK(ams_mel_ir_instrumentation_close_with_result_v1(NULL, &sentinel, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_instrumentation_close_with_result_v1(&owner, NULL, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_instrumentation_close_with_result_v1(&owner, &sentinel, NULL) == AMS_MEL_INVALID_ARGUMENT);
    snapshot(sentinel, 9, 8, 7, 6, 5);
    CHECK(owner == saved && !ticket);
    if (reentrant) registration_hook(close_during_registration);
    OK(ams_mel_ir_channel_register_buffer(view, buffer, &code, NO_DIAG));
    CHECK(registration_reentries == (unsigned)reentrant);
    assert_guard();
    CHECK(ams_mel_ir_instrumentation_close(&owner, NO_DIAG) == AMS_MEL_PROVIDER_FAILED && owner == saved);
    OK(ams_mel_ir_channel_unregister_buffer(view, buffer, &code, NO_DIAG));
    OK(ams_mel_ir_buffer_close(&buffer, NO_DIAG));
    OK(ams_mel_ir_channel_close(&view, NO_DIAG));
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED,
             0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
    retire(0);
    calls(1, 0, 0, 1);
}

static void legacy(void)
{
    attach("instr-detach056d-return-max");
    char diagnostic[128];
    ams_mel_ir_instrumentation *saved = owner;
    CHECK(ams_mel_ir_instrumentation_close(&owner, diagnostic, sizeof diagnostic, NULL) ==
          AMS_MEL_PROVIDER_FAILED);
    CHECK(owner == saved && strstr(diagnostic, "provider state retained"));
    calls(0, 1, 0, 0);
    OK(ams_mel_ir_instrumentation_close(&owner, NO_DIAG));
    OK(ams_mel_ir_instrumentation_close(&owner, NO_DIAG));
    retire(0);
    calls(1, 1, 0, 1);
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
    const int receivers = !strcmp(mode, "receivers");
    CHECK(boundaries || discard || refused || threw || disable || uncertain || receivers ||
          !strcmp(mode, "pending"));
    const int retained = refused || threw || uncertain;
    attach(boundaries ? "instr-detach056d-boundaries" : refused ? "instr-detach056d-return-max" :
           threw ? "instr-detach056d-throw" : disable ? "instr-disable035-fail" :
           receivers ? "common-meta-instrumentation-pending" : "instr-common");
    if (uncertain)
        CHECK(setenv("AMS_MEL_TEST_INSTRUMENTATION_COMMON_FINISH_FAILURE", "exception", 1) == 0);
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_instrumentation_request *level = NULL;
    ams_mel_ir_instrumentation_metadata *report_stream = NULL;
    ams_mel_ir_channel_comms_metadata *comms = NULL;
    OK(ams_mel_ir_channel_from_instrumentation(owner, &view, NO_DIAG));
    if (receivers) {
        uint32_t code;
        OK(ams_mel_ir_instrumentation_metadata_open(owner, 4, &report_stream, NO_DIAG));
        OK(ams_mel_ir_channel_comms_metadata_open(view, 4, &comms, &code, NO_DIAG));
    }
    if (disable || receivers) OK(ams_mel_ir_instrumentation_enable(owner, NO_DIAG));
    if (receivers) {
        const ams_mel_ir_instrumentation_level_command_v1 cmd = {7, AMS_MEL_IR_PRIORITY_NORMAL};
        OK(ams_mel_ir_instrumentation_submit_level(owner, &cmd, &level, NO_DIAG));
    }
    OK(ams_mel_ir_channel_send_keepalive(view, &request, NO_DIAG));
    OK(ams_mel_ir_channel_close(&view, NO_DIAG));
    OK(ams_mel_session_close(&session, NO_DIAG));
    if (boundaries) CHECK(barrier(14, 0, 0) && barrier(13, 0, 0));
    ams_mel_ir_return_result_v1 reply;
    if (uncertain_early) {
        CHECK(release_family(1, 1));
        CHECK(ams_mel_ir_return_request_wait(request, 10000, &reply, NO_DIAG) == AMS_MEL_PROVIDER_FAILED);
    }
    Ticket *ticket = NULL;
    const Result first = close_typed(&ticket);
    CHECK(!owner && ticket);
    Result pending = read_ticket(ticket, 2);
    Ticket *occupied = ticket;
    CHECK(ams_mel_ir_instrumentation_close_with_result_v1(&owner, &pending, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ticket == occupied && !owner);
    const uint32_t first_attempt = uncertain_early ? AMS_MEL_IR_DETACH_UNCERTAIN : AMS_MEL_IR_DETACH_PENDING;
    const uint32_t first_cleanup = uncertain_early ? AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN :
        AMS_MEL_IR_DETACH_CLEANUP_PENDING;
    snapshot(pending, AMS_MEL_IR_DETACH_OWNER_CONSUMED, first_attempt, 0, first_cleanup, 0);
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
    CHECK(ams_mel_ir_return_request_wait(request, 10000, &reply, NO_DIAG) ==
          (retained || disable ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    OK(ams_mel_ir_return_request_close(&request, NO_DIAG));
    if (receivers) {
        snapshot(read_ticket(ticket, 2), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_PENDING, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
        calls(0, 0, 0, 0);
        CHECK(count("instrumentation_level_sent") == 1 && release_family(3, 1));
        ams_mel_ir_instrumentation_result_v1 result;
        OK(ams_mel_ir_instrumentation_request_wait(level, 10000, &result, NO_DIAG));
        OK(ams_mel_ir_instrumentation_request_close(&level, NO_DIAG));
        ams_mel_ir_instrumentation_metadata_event *event = NULL;
        ams_mel_ir_channel_comms_test_report_v1 report;
        OK(ams_mel_ir_instrumentation_metadata_receive(report_stream, 0, &event, NO_DIAG));
        OK(ams_mel_ir_instrumentation_metadata_event_close(&event, NO_DIAG));
        CHECK(ams_mel_ir_instrumentation_metadata_receive(report_stream, 0, &event, NO_DIAG) ==
              AMS_MEL_STREAM_STOPPED);
        OK(ams_mel_ir_channel_comms_metadata_receive(comms, 0, &report, NO_DIAG));
        CHECK(ams_mel_ir_channel_comms_metadata_receive(comms, 0, &report, NO_DIAG) ==
              AMS_MEL_STREAM_STOPPED);
        OK(ams_mel_ir_channel_comms_metadata_close(&comms, NO_DIAG));
        OK(ams_mel_ir_instrumentation_metadata_close(&report_stream, NO_DIAG));
    }
    const uint32_t attempt = uncertain ? AMS_MEL_IR_DETACH_UNCERTAIN :
        threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED;
    const uint32_t cleanup = uncertain ? AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN :
        retained ? AMS_MEL_IR_DETACH_CLEANUP_RETAINED :
        disable ? AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED;
    const uint32_t code = refused ? UINT32_MAX : 0;
    if (ticket) snapshot(read_ticket(ticket, 10000), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                         attempt, code, cleanup, disable != 0);
    calls(!retained, refused || threw, disable || receivers, !retained);
    retire(retained);
    if (ticket) snapshot(read_ticket(ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                         attempt, code, cleanup, disable != 0);
    OK(ams_mel_ir_detach_observation_close_v1(&ticket));
    snapshot(first, AMS_MEL_IR_DETACH_OWNER_CONSUMED, first_attempt, 0, first_cleanup, 0);
    calls(!retained, refused || threw, disable || receivers, !retained);
}

static Ticket *enable_ticket;

static void close_during_enable(void)
{
    snapshot(close_typed(&enable_ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             AMS_MEL_IR_DETACH_PENDING, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    CHECK(!owner && enable_ticket);
    calls(0, 0, 0, 0);
}

static void enable_reentry(void)
{
    attach("instr-disable035-ok");
    enable_hook(close_during_enable);
    OK(ams_mel_ir_instrumentation_enable(owner, NO_DIAG));
    retire(0);
    snapshot(read_ticket(enable_ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
             AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
    OK(ams_mel_ir_detach_observation_close_v1(&enable_ticket));
    calls(1, 0, 1, 1);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const char *mode = argv[1];
    if (!strcmp(mode, "success")) immediate("instr-common", 0, 0, 0);
    else if (!strcmp(mode, "bad-pointer")) immediate("instr-detach056d-return-bad-pointer", 1, 0, 0);
    else if (!strcmp(mode, "fail")) immediate("instr-detach056d-return-fail", 2, 0, 0);
    else if (!strcmp(mode, "not-supported")) immediate("instr-detach056d-return-not-supported", 3, 0, 0);
    else if (!strcmp(mode, "not-implemented")) immediate("instr-detach056d-return-not-implemented", 4, 0, 0);
    else if (!strcmp(mode, "unknown")) immediate("instr-detach056d-return-unknown", 0x80000051U, 0, 0);
    else if (!strcmp(mode, "max")) immediate("instr-detach056d-return-max", UINT32_MAX, 0, 0);
    else if (!strcmp(mode, "throw")) immediate("instr-detach056d-throw", 0, 1, 0);
    else if (!strcmp(mode, "disable-fail")) immediate("instr-disable035-fail", 0, 0, 1);
    else if (!strcmp(mode, "standalone-disable")) immediate("instr-disable035-fail", 0, 0, 2);
    else if (!strcmp(mode, "sticky-disable")) sticky_disable();
    else if (!strcmp(mode, "guard")) guard(0);
    else if (!strcmp(mode, "reentrant-guard")) guard(1);
    else if (!strcmp(mode, "legacy")) legacy();
    else if (!strcmp(mode, "enable-reentry")) enable_reentry();
    else deferred(mode);
    CHECK(unlink(log_path) == 0);
    return 0;
}
