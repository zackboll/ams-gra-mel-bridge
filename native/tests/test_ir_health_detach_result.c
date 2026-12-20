/* Compiled C11: each Health detach scenario runs in a fresh process. */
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

static char log_path[] = "/tmp/ams-health-detach-XXXXXX";
static ams_mel_session *session;
static ams_mel_ir_health *owner;
static void *pin;
static int (*release_family)(unsigned, unsigned);
static int (*barrier)(unsigned, unsigned, unsigned);
static void (*set_registration_hook)(void (*)(void));

static ams_mel_string_view_v1 text(const char *value)
{
    return (ams_mel_string_view_v1){value, strlen(value)};
}

static unsigned count(const char *event)
{
    unsigned matches = 0;
    char line[160];
    FILE *log = fopen(log_path, "r");
    CHECK(log);
    while (fgets(line, sizeof line, log)) {
        line[strcspn(line, "\n")] = '\0';
        if (!strcmp(line, event)) ++matches;
    }
    CHECK(fclose(log) == 0);
    return matches;
}

static void calls(unsigned detached, unsigned refused, unsigned disabled, unsigned destroyed)
{
    CHECK(count("channel_detached") == detached);
    CHECK(count("channel_detach_failed") == refused);
    CHECK(count("health_disabled") == disabled);
    CHECK(count("health_channel_destroyed") == destroyed);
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
    *(void **)(&set_registration_hook) = dlsym(pin, "mock_registration_reentry");
    CHECK(release_family && barrier && set_registration_hook);
    ams_mel_ir_health_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS;
    config.channel_id.descriptive_label = text("Health detach");
    config.platform_id.descriptive_label = text("test platform");
    config.sensor_location.key = text("station-1");
    config.sensor_location.system_name = text("mock-aircraft");
    OK(ams_mel_ir_health_open(session, &config, &owner, NO_DIAG));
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
    OK(ams_mel_ir_health_close_with_result_v1(&owner, &result, ticket));
    return result;
}

static void immediate(const char *scenario, uint32_t code, int threw, int disable)
{
    attach(scenario);
    if (disable) OK(ams_mel_ir_health_enable(owner, NO_DIAG));
    OK(ams_mel_session_close(&session, NO_DIAG));
    Ticket *ticket = NULL;
    Result result = close_typed(&ticket);
    CHECK(!ticket);
    if (code || threw) {
        CHECK(owner);
        calls(0, 1, 0, 0);
        const Result retry = close_typed(&ticket);
        snapshot(retry, AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED, 0,
                 AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
        snapshot(result, AMS_MEL_IR_DETACH_OWNER_RETAINED,
                 threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED,
                 code, AMS_MEL_IR_DETACH_CLEANUP_RETAINED, 0);
    } else {
        snapshot(result, AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED, 0,
                 disable ? AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED,
                 (uint32_t)disable);
    }
    CHECK(!owner && !ticket);
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_ABSENT, AMS_MEL_IR_DETACH_NO_ATTEMPT, 0,
             AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    snapshot(read_ticket(ticket, 1), AMS_MEL_IR_DETACH_OWNER_UNKNOWN, AMS_MEL_IR_DETACH_UNAVAILABLE, 0,
             AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    calls(1, code || threw, (unsigned)disable, 1);
    retire(0);
}

static void guard(void)
{
    attach("registration020-lf46-buffer");
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    ams_mel_ir_return_t code;
    OK(ams_mel_ir_channel_from_health(owner, &view, NO_DIAG));
    OK(ams_mel_ir_buffer_open(session, 16, -20, &buffer, &code, NO_DIAG));
    OK(ams_mel_ir_channel_register_buffer(view, buffer, &code, NO_DIAG));
    Result sentinel = {9, 8, 7, 6, 5};
    Ticket *ticket = NULL;
    ams_mel_ir_health *saved = owner;
    CHECK(ams_mel_ir_health_close_with_result_v1(NULL, &sentinel, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_health_close_with_result_v1(&owner, NULL, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_health_close_with_result_v1(&owner, &sentinel, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_detach_observation_read_v1(NULL, 0, NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(ams_mel_ir_detach_observation_close_v1(NULL) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(owner == saved && !ticket);
    snapshot(sentinel, 9, 8, 7, 6, 5);
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_REJECTED, AMS_MEL_IR_DETACH_NO_ATTEMPT, 0,
             AMS_MEL_IR_DETACH_CLEANUP_NOT_OBSERVED, 0);
    CHECK(owner == saved && !ticket);
    CHECK(ams_mel_ir_health_close(&owner, NO_DIAG) == AMS_MEL_PROVIDER_FAILED && owner == saved);
    calls(0, 0, 0, 0);
    /* The same view can still unregister: the guard did not close admission. */
    OK(ams_mel_ir_channel_unregister_buffer(view, buffer, &code, NO_DIAG));
    OK(ams_mel_ir_buffer_close(&buffer, NO_DIAG));
    OK(ams_mel_ir_channel_close(&view, NO_DIAG));
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED, 0,
             AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
    calls(1, 0, 0, 1);
    retire(0);
}

static void sticky_disable(void)
{
    attach("common-meta-disable019-failed-detach");
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_return_t code;
    OK(ams_mel_ir_health_enable(owner, NO_DIAG));
    OK(ams_mel_ir_channel_from_health(owner, &view, NO_DIAG));
    CHECK(ams_mel_ir_channel_disable(view, &code, NO_DIAG) == AMS_MEL_PROVIDER_FAILED);
    CHECK(code == AMS_MEL_IR_RETURN_FAIL);
    OK(ams_mel_ir_channel_close(&view, NO_DIAG));
    Ticket *ticket = NULL;
    const Result first = close_typed(&ticket);
    CHECK(owner && !ticket);
    snapshot(first, AMS_MEL_IR_DETACH_OWNER_RETAINED, AMS_MEL_IR_DETACH_RETURNED,
             AMS_MEL_IR_RETURN_FAIL, AMS_MEL_IR_DETACH_CLEANUP_RETAINED, 1);
    calls(0, 1, 1, 0);
    snapshot(close_typed(&ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED,
             0, AMS_MEL_IR_DETACH_CLEANUP_FAILED, 1);
    calls(1, 1, 1, 1); // Close retries only detach, not the failed standalone Disable.
    retire(0);
}

static void legacy(void)
{
    attach("health-detach-fail");
    OK(ams_mel_session_close(&session, NO_DIAG));
    char diagnostic[128];
    CHECK(ams_mel_ir_health_close(&owner, diagnostic, sizeof diagnostic, NULL) == AMS_MEL_PROVIDER_FAILED);
    CHECK(owner && !strcmp(diagnostic, "Health detach failed; provider state retained"));
    calls(0, 1, 0, 0);
    OK(ams_mel_ir_health_close(&owner, NO_DIAG));
    OK(ams_mel_ir_health_close(&owner, NO_DIAG));
    calls(1, 1, 0, 1);
    retire(0);
}

static void deferred(const char *mode)
{
    const int discard = !strcmp(mode, "discard"), boundaries = !strcmp(mode, "boundaries");
    const int refused = !strcmp(mode, "refusal"), threw = !strcmp(mode, "deferred-throw");
    const int disable = !strcmp(mode, "deferred-disable"), uncertain = !strcmp(mode, "uncertain");
    const int receivers = !strcmp(mode, "receivers"), retained = refused || threw || uncertain;
    attach(boundaries ? "health-detach056c-boundaries" : refused ? "health-detach-fail" :
           threw ? "health-detach056c-throw" : disable ? "common-meta-disable-fail" :
           receivers ? "registration020-lf46-buffer" : "health-common");
    if (uncertain) CHECK(setenv("AMS_MEL_TEST_HEALTH_FINISH_FAILURE", "exception", 1) == 0);
    if (disable) OK(ams_mel_ir_health_enable(owner, NO_DIAG));
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_health_metadata *metadata = NULL;
    ams_mel_ir_lf_status_metadata *lf = NULL;
    ams_mel_ir_nuc_metadata *nuc = NULL;
    ams_mel_ir_channel_comms_metadata *comms = NULL;
    OK(ams_mel_ir_channel_from_health(owner, &view, NO_DIAG));
    if (receivers) {
        uint32_t code;
        OK(ams_mel_ir_health_metadata_open(owner, 16, &metadata, NO_DIAG));
        OK(ams_mel_ir_health_lf_status_open(owner, 16, &lf, &code, NO_DIAG));
        OK(ams_mel_ir_health_nuc_open(owner, 16, &nuc, &code, NO_DIAG));
        OK(ams_mel_ir_channel_comms_metadata_open(view, 4, &comms, &code, NO_DIAG));
    }
    OK(ams_mel_ir_channel_send_keepalive(view, &request, NO_DIAG));
    OK(ams_mel_ir_channel_close(&view, NO_DIAG));
    OK(ams_mel_session_close(&session, NO_DIAG));
    if (boundaries) CHECK(barrier(14, 0, 0) && barrier(13, 0, 0));
    Ticket *ticket = NULL;
    const Result first = close_typed(&ticket);
    CHECK(!owner && ticket);
    Result r = read_ticket(ticket, 2);
    CHECK(ams_mel_ir_health_close_with_result_v1(&owner, &r, &ticket) == AMS_MEL_INVALID_ARGUMENT);
    snapshot(r, AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING, 0,
             AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    snapshot(read_ticket(ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING, 0,
             AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    if (discard) OK(ams_mel_ir_detach_observation_close_v1(&ticket));
    calls(0, 0, 0, 0);
    CHECK(count("keepalive_sent") == 1 && release_family(1, 1));
    if (boundaries) {
        CHECK(barrier(14, 1, 0));
        snapshot(read_ticket(ticket, 2), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_IN_PROGRESS, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
        calls(0, 0, 0, 0);
        CHECK(barrier(14, 2, 0) && barrier(13, 1, 0));
        snapshot(read_ticket(ticket, 2), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                 AMS_MEL_IR_DETACH_RETURNED, 0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
        calls(1, 0, 0, 0);
        CHECK(barrier(13, 2, 0));
    }
    const uint32_t attempt = uncertain ? AMS_MEL_IR_DETACH_UNCERTAIN :
        threw ? AMS_MEL_IR_DETACH_EXCEPTION : AMS_MEL_IR_DETACH_RETURNED;
    const uint32_t cleanup = uncertain ? AMS_MEL_IR_DETACH_CLEANUP_UNCERTAIN :
        retained ? AMS_MEL_IR_DETACH_CLEANUP_RETAINED :
        disable ? AMS_MEL_IR_DETACH_CLEANUP_FAILED : AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED;
    const uint32_t code = refused ? AMS_MEL_IR_RETURN_FAIL : 0;
    if (ticket) snapshot(read_ticket(ticket, 10000), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                         attempt, code, cleanup, (uint32_t)disable);
    ams_mel_ir_return_result_v1 reply;
    CHECK(ams_mel_ir_return_request_wait(request, 10000, &reply, NO_DIAG) ==
          (retained || disable ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    OK(ams_mel_ir_return_request_close(&request, NO_DIAG));
    if (receivers) {
        ams_mel_ir_health_metadata_event *event = NULL;
        ams_mel_ir_lf_status_event *lf_event = NULL;
        ams_mel_ir_nuc_event *nuc_event = NULL;
        ams_mel_ir_channel_comms_test_report_v1 report;
        OK(ams_mel_ir_health_metadata_receive(metadata, 0, &event, NO_DIAG));
        OK(ams_mel_ir_health_metadata_event_close(&event, NO_DIAG));
        OK(ams_mel_ir_lf_status_receive(lf, 0, &lf_event, NO_DIAG));
        OK(ams_mel_ir_lf_status_event_close(&lf_event, NO_DIAG));
        OK(ams_mel_ir_nuc_receive(nuc, 0, &nuc_event, NO_DIAG));
        OK(ams_mel_ir_nuc_event_close(&nuc_event, NO_DIAG));
        while (ams_mel_ir_lf_status_receive(lf, 0, &lf_event, NO_DIAG) == AMS_MEL_OK)
            OK(ams_mel_ir_lf_status_event_close(&lf_event, NO_DIAG));
        CHECK(ams_mel_ir_lf_status_receive(lf, 0, &lf_event, NO_DIAG) == AMS_MEL_STREAM_STOPPED);
        OK(ams_mel_ir_channel_comms_metadata_receive(comms, 0, &report, NO_DIAG));
        CHECK(ams_mel_ir_channel_comms_metadata_receive(comms, 0, &report, NO_DIAG) == AMS_MEL_STREAM_STOPPED);
        OK(ams_mel_ir_channel_comms_metadata_close(&comms, NO_DIAG));
        OK(ams_mel_ir_health_metadata_close(&metadata, NO_DIAG));
        OK(ams_mel_ir_lf_status_close(&lf, NO_DIAG));
        OK(ams_mel_ir_nuc_close(&nuc, NO_DIAG));
    }
    calls(!retained, refused || threw, (unsigned)disable, !retained);
    retire(retained); /* A live ticket must not keep the mock DSO resident. */
    if (ticket) snapshot(read_ticket(ticket, 2), AMS_MEL_IR_DETACH_OWNER_CONSUMED,
                         attempt, code, cleanup, (uint32_t)disable);
    OK(ams_mel_ir_detach_observation_close_v1(&ticket));
    snapshot(first, AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING, 0,
             AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    calls(!retained, refused || threw, (unsigned)disable, !retained);
}

static Ticket *lf_ticket;

static void close_inside_registration(void)
{
    snapshot(close_typed(&lf_ticket), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING,
             0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    CHECK(!owner && lf_ticket);
    snapshot(read_ticket(lf_ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_PENDING,
             0, AMS_MEL_IR_DETACH_CLEANUP_PENDING, 0);
    calls(0, 0, 0, 0);
}

static void lf_registration(void)
{
    attach("lf46-reentry");
    set_registration_hook(close_inside_registration);
    ams_mel_ir_lf_status_metadata *receiver = NULL;
    ams_mel_ir_return_t code;
    OK(ams_mel_ir_health_lf_status_open(owner, 4, &receiver, &code, NO_DIAG));
    CHECK(receiver && code == AMS_MEL_IR_RETURN_SUCCESS);
    ams_mel_ir_lf_status_event *event = NULL;
    OK(ams_mel_ir_lf_status_receive(receiver, 0, &event, NO_DIAG));
    OK(ams_mel_ir_lf_status_event_close(&event, NO_DIAG));
    CHECK(ams_mel_ir_lf_status_receive(receiver, 0, &event, NO_DIAG) == AMS_MEL_STREAM_STOPPED);
    OK(ams_mel_ir_lf_status_close(&receiver, NO_DIAG));
    calls(1, 0, 0, 1);
    retire(0);
    snapshot(read_ticket(lf_ticket, 0), AMS_MEL_IR_DETACH_OWNER_CONSUMED, AMS_MEL_IR_DETACH_RETURNED,
             0, AMS_MEL_IR_DETACH_CLEANUP_SUCCEEDED, 0);
    OK(ams_mel_ir_detach_observation_close_v1(&lf_ticket));
    calls(1, 0, 0, 1);
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    const char *mode = argv[1];
    if (!strcmp(mode, "success")) immediate("health-common", 0, 0, 0);
    else if (!strcmp(mode, "bad-pointer")) immediate("health-detach056c-return-bad-pointer", 1, 0, 0);
    else if (!strcmp(mode, "fail")) immediate("health-detach-fail", 2, 0, 0);
    else if (!strcmp(mode, "not-supported")) immediate("health-detach056c-return-not-supported", 3, 0, 0);
    else if (!strcmp(mode, "not-implemented")) immediate("health-detach056c-return-not-implemented", 4, 0, 0);
    else if (!strcmp(mode, "unknown")) immediate("health-detach056c-return-unknown", 0x80000051U, 0, 0);
    else if (!strcmp(mode, "max")) immediate("health-detach056c-return-max", UINT32_MAX, 0, 0);
    else if (!strcmp(mode, "throw")) immediate("health-detach056c-throw", 0, 1, 0);
    else if (!strcmp(mode, "disable-fail")) immediate("common-meta-disable-fail", 0, 0, 1);
    else if (!strcmp(mode, "sticky-disable")) sticky_disable();
    else if (!strcmp(mode, "guard")) guard();
    else if (!strcmp(mode, "legacy")) legacy();
    else if (!strcmp(mode, "lf-registration")) lf_registration();
    else deferred(mode);
    CHECK(unlink(log_path) == 0);
    return 0;
}
