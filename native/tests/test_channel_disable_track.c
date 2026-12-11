#define _GNU_SOURCE
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)

static ams_mel_session *session;
static ams_mel_ir_track *owner;
static ams_mel_ir_channel *view, *second;
static ams_mel_ir_track_metadata *metadata;
static ams_mel_ir_channel_comms_metadata *communications;
extern int ams_mel_test_comms_metadata_probe(ams_mel_ir_channel_comms_metadata *, unsigned, void (*)(void));
static const ams_mel_ir_track_data_update_v1 update = {0};
static const ams_mel_ir_system_track_data_response_v1 response = {0};
static const ams_mel_ir_channel_comms_test_request_v1 comms = {1U, 2U, 3U};
static char log_path[] = "/tmp/ams-track-disable-XXXXXX";
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready = PTHREAD_COND_INITIALIZER;
static int entered, released;

static unsigned count(const char *event)
{
    FILE *file = fopen(log_path, "r");
    char line[128];
    unsigned n = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file)) if (!strcmp(line, event)) ++n;
    CHECK(!fclose(file));
    return n;
}

static void tick(void)
{
    const struct timespec interval = {0, 1000000L};
    CHECK(!nanosleep(&interval, NULL));
}

static void await(const char *event)
{
    for (unsigned i = 0; i < 10000U; ++i) {
        if (count(event)) return;
        tick();
    }
    fprintf(stderr, "missing event: %s", event);
    exit(1);
}

static void no_detach(void)
{
    CHECK(!count("channel_detached\n") && !count("track_channel_destroyed\n") &&
          !count("library_unloaded\n"));
}

static void disable(const ams_mel_ir_channel *channel, ams_mel_status_t status, ams_mel_ir_return_t actual)
{
    ams_mel_ir_return_t result = 123U;
    CHECK(ams_mel_ir_channel_disable(channel, &result, ARGS) == status);
    CHECK(result == actual);
}

static void refused_typed(void)
{
    ams_mel_ir_track_update_request *u = NULL;
    ams_mel_ir_track_system_response_request *s = NULL;
    CHECK(ams_mel_ir_track_submit_update(owner, &update, &u, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_track_submit_system_track_data_response(owner, &response, &s, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!u && !s);
}

static void reenter(void)
{
    ams_mel_ir_channel_capability *cap = NULL;
    ams_mel_ir_return_request *keep = NULL;
    ams_mel_ir_channel_comms_request *reply = NULL;
    ams_mel_ir_channel_comms_metadata *receiver = NULL;
    ams_mel_ir_return_t registration = UINT32_MAX;
    CHECK(ams_mel_ir_track_enable(owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    CHECK(ams_mel_ir_channel_get_capabilities(second, &cap, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_channel_send_keepalive(second, &keep, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(ams_mel_ir_channel_submit_comms_test(second, &comms, &reply, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!cap && !keep && !reply);
    CHECK(ams_mel_ir_channel_comms_metadata_open(second, 1, &receiver, &registration, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!receiver && registration == UINT32_MAX);
    refused_typed();
}

static void pause_provider(void)
{
    reenter();
    CHECK(!pthread_mutex_lock(&mutex));
    entered = 1;
    CHECK(!pthread_cond_broadcast(&ready));
    while (!released) CHECK(!pthread_cond_wait(&ready, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}

static void *provider_pin(void)
{
    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    CHECK(pin);
    return pin;
}

static void install_hook(int enable, void (*hook)(void))
{
    void *pin = provider_pin();
    void (*install)(void (*)(void));
    void *symbol = dlsym(pin, enable ? "mock_enable_reentry" : "mock_disable_reentry");
    CHECK(symbol && sizeof install == sizeof symbol);
    memcpy(&install, &symbol, sizeof install);
    install(hook);
    CHECK(!dlclose(pin));
}

static void release_request(unsigned family)
{
    void *pin = provider_pin();
    int (*release)(unsigned, unsigned);
    void *symbol = dlsym(pin, "mock_completion_release_family");
    CHECK(symbol && sizeof release == sizeof symbol);
    memcpy(&release, &symbol, sizeof release);
    CHECK(release(family, 1U));
    CHECK(!dlclose(pin));
}

static void send_barrier(unsigned family, unsigned operation, unsigned throws)
{
    void *pin = provider_pin();
    int (*control)(unsigned, unsigned, unsigned);
    void *symbol = dlsym(pin, "mock_c2_send_barrier");
    CHECK(symbol && sizeof control == sizeof symbol);
    memcpy(&control, &symbol, sizeof control);
    CHECK(control(family, operation, throws));
    CHECK(!dlclose(pin));
}

static void empty(ams_mel_status_t status)
{
    ams_mel_ir_track_metadata_event *event = NULL;
    CHECK(ams_mel_ir_track_metadata_receive(metadata, 0, &event, ARGS) == status);
    CHECK(!event);
}

static void counters(uint64_t received, uint64_t dropped)
{
    ams_mel_ir_metadata_counters_v1 snapshot;
    CALL(ams_mel_ir_track_metadata_get_counters, metadata, &snapshot);
    CHECK(snapshot.events_received == received && snapshot.events_dropped_queue_full == dropped &&
          !snapshot.malformed_or_unsupported);
}

static void check_event(const ams_mel_ir_track_metadata_event *event, unsigned index, uint32_t phase)
{
    const ams_mel_ir_track_metadata_event_v3 *v;
    CALL(ams_mel_ir_track_metadata_event_view_v3, event, &v);
    switch (index) {
    case 0:
        CHECK(v->base.base.kind == AMS_MEL_IR_TRACK_METADATA_IRST_TRACK_REPORT);
        CHECK(v->base.base.track_report.activity_id == phase);
        break;
    case 1:
        CHECK(v->base.base.kind == AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_MESSAGE);
        CHECK(v->base.candidate_object_message.candidate_objects.size == 3U);
        CHECK(v->base.candidate_object_message.candidate_objects.data);
        CHECK(v->base.candidate_object_message.hot_regions.size == 3U);
        CHECK(v->base.candidate_object_message.hot_regions.data);
        break;
    case 2:
        CHECK(v->base.base.kind == AMS_MEL_IR_TRACK_METADATA_REQUEST_SYSTEM_TRACK_DATA);
        CHECK(v->base.base.request_system_track_data.request_id != 0U);
        break;
    case 3:
        CHECK(v->base.base.kind == AMS_MEL_IR_TRACK_METADATA_CANDIDATE_OBJECT_PREPROC_MESSAGE);
        CHECK(v->candidate_object_preproc_message.candidate_object_preprocs.size == 2U);
        CHECK(v->candidate_object_preproc_message.candidate_object_preprocs.data[1].edge);
        CHECK(v->candidate_object_preproc_message.hot_regions.size == 2U);
        CHECK(v->candidate_object_preproc_message.hot_regions.data);
        break;
    default: CHECK(0);
    }
}

static void batch(uint32_t phase, ams_mel_ir_track_metadata_event **save)
{
    for (unsigned i = 0; i < 4U; ++i) {
        ams_mel_ir_track_metadata_event *event = NULL;
        CALL(ams_mel_ir_track_metadata_receive, metadata, 0, &event);
        check_event(event, i, phase);
        if (save) save[i] = event;
        else CALL(ams_mel_ir_track_metadata_event_close, &event);
    }
}

static void registrations_once(void)
{
    CHECK(count("track_report_registered\n") == 1U);
    CHECK(count("track_candidate_object_registered\n") == 1U);
    CHECK(count("track_request_system_track_data_registered\n") == 1U);
    CHECK(count("track_candidate_object_preproc_registered\n") == 1U);
}

static void cycles(int reentry)
{
    ams_mel_ir_track_metadata_event *saved[4];
    ams_mel_ir_channel_capability *cap = NULL;
    CALL(ams_mel_ir_track_metadata_open, owner, 8U, &metadata);
    if (reentry) install_hook(1, reenter);
    CALL(ams_mel_ir_track_enable, owner);
    CALL(ams_mel_ir_track_enable, owner);
    if (reentry) install_hook(0, reenter);
    disable(second, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    disable(view, AMS_MEL_OK, UINT32_MAX);
    counters(12U, 4U);
    batch(0U, saved);
    batch(1U, NULL);
    empty(AMS_MEL_TIMEOUT);
    CALL(ams_mel_ir_channel_get_capabilities, second, &cap);
    CALL(ams_mel_ir_channel_capability_close, &cap);
    refused_typed();
    CALL(ams_mel_ir_track_enable, owner);
    CALL(ams_mel_ir_track_close, &owner);
    batch(1U, NULL);
    empty(AMS_MEL_STREAM_STOPPED);
    counters(20U, 4U); // Close's four callback entries did not admit a copy
    CHECK(count("track_enabled\n") == 2U && count("track_disabled\n") == 2U);
    registrations_once();
    CALL(ams_mel_ir_track_metadata_close, &metadata);
    CALL(ams_mel_session_close, &session);
    await("library_unloaded\n");
    for (unsigned i = 0; i < 4U; ++i) {
        check_event(saved[i], i, 0U);
        CALL(ams_mel_ir_track_metadata_event_close, &saved[i]);
    }
}

static void metadata_late(void)
{
    ams_mel_ir_track_metadata *duplicate = NULL;
    CALL(ams_mel_ir_track_enable, owner);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_track_metadata_open, owner, 8U, &metadata);
    CALL(ams_mel_ir_track_enable, owner);
    batch(0U, NULL);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    CHECK(ams_mel_ir_track_metadata_open(owner, 8U, &duplicate, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    CHECK(!duplicate);
    CALL(ams_mel_ir_track_close, &owner);
    batch(1U, NULL);
    batch(2U, NULL);
    empty(AMS_MEL_STREAM_STOPPED);
    counters(12U, 0U);
    registrations_once();
    CHECK(count("track_enabled\n") == 2U && count("track_disabled\n") == 2U);
}

struct Requests {
    ams_mel_ir_track_update_request *update;
    ams_mel_ir_track_system_response_request *response;
    ams_mel_ir_return_request *keep;
    ams_mel_ir_channel_comms_request *comms;
};

static void submit_all(struct Requests *r)
{
    CALL(ams_mel_ir_track_submit_update, owner, &update, &r->update);
    CALL(ams_mel_ir_track_submit_system_track_data_response, owner, &response, &r->response);
    CALL(ams_mel_ir_channel_send_keepalive, view, &r->keep);
    CALL(ams_mel_ir_channel_submit_comms_test, view, &comms, &r->comms);
}

static void pending(const struct Requests *r)
{
    ams_mel_ir_track_update_result_v1 u;
    ams_mel_ir_track_system_response_result_v1 s;
    ams_mel_ir_return_result_v1 k;
    ams_mel_ir_channel_comms_test_result_v1 c;
    if (r->update) CHECK(ams_mel_ir_track_update_request_wait(r->update, 0, &u, ARGS) == AMS_MEL_TIMEOUT);
    if (r->response) CHECK(ams_mel_ir_track_system_response_request_wait(r->response, 0, &s, ARGS) == AMS_MEL_TIMEOUT);
    if (r->keep) CHECK(ams_mel_ir_return_request_wait(r->keep, 0, &k, ARGS) == AMS_MEL_TIMEOUT);
    if (r->comms) CHECK(ams_mel_ir_channel_comms_request_wait(r->comms, 0, &c, ARGS) == AMS_MEL_TIMEOUT);
}

static void open_communications(void)
{
    ams_mel_ir_return_t registration = UINT32_MAX;
    CALL(ams_mel_ir_channel_comms_metadata_open, view, 8U, &communications, &registration);
    CHECK(registration == AMS_MEL_IR_RETURN_SUCCESS);
}

static ams_mel_ir_channel_comms_test_report_v1 receive_comms(uint32_t command, uint32_t request)
{
    ams_mel_ir_channel_comms_test_report_v1 report;
    CALL(ams_mel_ir_channel_comms_metadata_receive, communications, 0, &report);
    CHECK(report.command_id == command && report.request_id == request);
    return report;
}

static void empty_comms(ams_mel_status_t expected)
{
    ams_mel_ir_channel_comms_test_report_v1 report;
    CHECK(ams_mel_ir_channel_comms_metadata_receive(communications, 0, &report, ARGS) == expected);
}

static void phase_comms(uint32_t phase)
{
    (void)receive_comms(UINT32_MAX - phase, 0x80000000U + phase);
}

static void duplicate_comms(void)
{
    ams_mel_ir_return_t returned = UINT32_MAX;
    ams_mel_ir_channel_comms_metadata *duplicate = NULL;
    CHECK(ams_mel_ir_channel_comms_metadata_open(second, 1, &duplicate, &returned, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CHECK(!duplicate && returned == UINT32_MAX);
}

static void buffer_obligations(int retry)
{
    ams_mel_ir_buffer *first = NULL, *last = NULL;
    ams_mel_ir_return_t returned;
    const ams_mel_ir_track *original = owner;
    const uint8_t pattern[] = {0U, 127U, 128U, 255U};
    uint8_t bytes[sizeof pattern];
    struct Requests r = {0};
    ams_mel_ir_track_update_result_v1 u;
    ams_mel_ir_track_system_response_result_v1 s;
    ams_mel_ir_return_result_v1 k;
    ams_mel_ir_channel_comms_test_result_v1 c;
    CALL(ams_mel_ir_buffer_open, session, 16U, -20, &first, &returned);
    CALL(ams_mel_ir_buffer_open, session, 16U, -20, &last, &returned);
    CALL(ams_mel_ir_buffer_write_storage, last, 0, pattern, sizeof pattern);
    CALL(ams_mel_ir_channel_register_buffer, view, first, &returned);
    CALL(ams_mel_ir_track_metadata_open, owner, 20U, &metadata);
    open_communications();
    CALL(ams_mel_ir_channel_register_buffer, second, last, &returned);
    batch(0U, NULL);
    batch(21U, NULL);
    phase_comms(21U);
    CALL(ams_mel_ir_track_enable, owner);
    submit_all(&r);
    pending(&r);
    CHECK(ams_mel_ir_track_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED && owner == original);
    CHECK(!count("track_disabled\n"));
    no_detach();
    batch(1U, NULL);
    phase_comms(1U);
    (void)receive_comms(comms.command_id, comms.request_id);
    empty(AMS_MEL_TIMEOUT);
    empty_comms(AMS_MEL_TIMEOUT);
    pending(&r);

    release_request(19U);
    CALL(ams_mel_ir_track_system_response_request_wait, r.response, 10000U, &s);
    CHECK(s.status.command_id != 0U);
    CALL(ams_mel_ir_track_system_response_request_close, &r.response);
    pending(&r);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, r.keep, 10000U, &k);
    CHECK(k.value == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_return_request_close, &r.keep);
    pending(&r);
    release_request(5U);
    CALL(ams_mel_ir_track_update_request_wait, r.update, 10000U, &u);
    CHECK(u.status.command_id != 0U);
    CALL(ams_mel_ir_track_update_request_close, &r.update);
    pending(&r);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, r.comms, 10000U, &c);
    CHECK(c.command_id == comms.command_id && c.request_id == comms.request_id);
    CALL(ams_mel_ir_channel_comms_request_close, &r.comms);

    CALL(ams_mel_session_close, &session);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    batch(2U, NULL);
    phase_comms(2U);
    if (retry) {
        CHECK(ams_mel_ir_channel_unregister_buffer(view, first, &returned, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(returned == AMS_MEL_IR_RETURN_FAIL);
        CHECK(ams_mel_ir_track_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED && owner == original);
        CHECK(ams_mel_ir_track_enable(owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
        batch(22U, NULL);
        phase_comms(22U);
        empty(AMS_MEL_TIMEOUT);
        empty_comms(AMS_MEL_TIMEOUT);
    }
    CALL(ams_mel_ir_channel_unregister_buffer, second, first, &returned);
    CALL(ams_mel_ir_buffer_close, &first);
    CHECK(ams_mel_ir_track_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED && owner == original);
    no_detach();
    CHECK(ams_mel_ir_buffer_read_storage(last, 0, bytes, sizeof bytes, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CALL(ams_mel_ir_channel_unregister_buffer, view, last, &returned);
    CALL(ams_mel_ir_buffer_read_storage, last, 0, bytes, sizeof bytes);
    CHECK(!memcmp(bytes, pattern, sizeof bytes));
    CALL(ams_mel_ir_track_close, &owner);
    await("track_channel_destroyed\n");
    CHECK(!count("library_unloaded\n")); // the independent Buffer still owns its Session
    CALL(ams_mel_ir_buffer_close, &last);
    await("library_unloaded\n");
    for (unsigned i = 0; i < 2U; ++i) {
        batch(22U, NULL);
        phase_comms(22U);
    }
    empty(AMS_MEL_STREAM_STOPPED);
    empty_comms(AMS_MEL_STREAM_STOPPED);
    counters(24U + 4U * (unsigned)retry, 0U);
    registrations_once();
    CHECK(count("common_comms_registration\n") == 1U);
    CHECK(count("track_enabled\n") == 1U && count("track_disabled\n") == 1U);
    CHECK(count("application_register_entered\n") == 2U);
    CHECK(count("application_unregister_entered\n") == 2U + (unsigned)retry);
    CHECK(count("application_identity_verified\n") == 2U + (unsigned)retry);
}

static void independent_requests(int combined)
{
    struct Requests r = {0};
    ams_mel_ir_track_update_result_v1 u;
    ams_mel_ir_track_system_response_result_v1 s;
    ams_mel_ir_return_result_v1 k;
    ams_mel_ir_channel_comms_test_result_v1 c;
    ams_mel_ir_return_request *attached_keep = NULL;
    ams_mel_ir_channel_comms_request *attached_comms = NULL;
    CALL(ams_mel_ir_track_metadata_open, owner, 20U, &metadata);
    if (combined) open_communications();
    CALL(ams_mel_ir_track_enable, owner);
    submit_all(&r);
    pending(&r);
    disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    refused_typed();
    CALL(ams_mel_ir_channel_send_keepalive, second, &attached_keep);
    CALL(ams_mel_ir_channel_submit_comms_test, second, &comms, &attached_comms);
    for (unsigned phase = 0; phase < 4U; ++phase) {
        batch(phase, NULL);
        pending(&r);
    }
    if (combined) {
        phase_comms(1U);
        (void)receive_comms(comms.command_id, comms.request_id);
        phase_comms(2U);
        phase_comms(3U);
        (void)receive_comms(comms.command_id, comms.request_id);
        empty_comms(AMS_MEL_TIMEOUT);
        duplicate_comms();
    }
    counters(16U, 0U);
    release_request(19U);
    CALL(ams_mel_ir_track_system_response_request_wait, r.response, 10000U, &s);
    CHECK(s.status.command_id != 0U);
    CALL(ams_mel_ir_track_system_response_request_close, &r.response);
    pending(&r);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, r.keep, 10000U, &k);
    CHECK(k.value == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_return_request_close, &r.keep);
    CHECK(ams_mel_ir_return_request_wait(attached_keep, 0, &k, ARGS) == AMS_MEL_TIMEOUT);
    pending(&r);
    release_request(5U);
    CALL(ams_mel_ir_track_update_request_wait, r.update, 10000U, &u);
    CHECK(u.status.command_id != 0U);
    CALL(ams_mel_ir_track_update_request_close, &r.update);
    pending(&r);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, r.comms, 10000U, &c);
    CHECK(c.command_id == 1U && c.request_id == 3U);
    CALL(ams_mel_ir_channel_comms_request_close, &r.comms);
    CHECK(ams_mel_ir_channel_comms_request_wait(attached_comms, 0, &c, ARGS) == AMS_MEL_TIMEOUT);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, attached_keep, 10000U, &k);
    CALL(ams_mel_ir_return_request_close, &attached_keep);
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, attached_comms, 10000U, &c);
    CALL(ams_mel_ir_channel_comms_request_close, &attached_comms);
    if (combined) {
        ams_mel_ir_metadata_counters_v1 counts;
        CALL(ams_mel_ir_channel_comms_metadata_get_counters, communications, &counts);
        CHECK(counts.events_received == 5U && !counts.events_dropped_queue_full && !counts.malformed_or_unsupported);
        empty_comms(AMS_MEL_TIMEOUT);
    }

    CALL(ams_mel_ir_track_enable, owner);
    submit_all(&r);
    pending(&r);
    CALL(ams_mel_ir_track_update_request_close, &r.update);
    CALL(ams_mel_ir_track_close, &owner);
    CALL(ams_mel_session_close, &session);
    batch(1U, NULL);
    empty(AMS_MEL_STREAM_STOPPED);
    ams_mel_ir_channel_comms_test_report_v1 saved = {0};
    if (combined) {
        phase_comms(1U);
        saved = receive_comms(comms.command_id, comms.request_id);
        empty_comms(AMS_MEL_STREAM_STOPPED);
    }
    release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, r.comms, 10000U, &c);
    CALL(ams_mel_ir_channel_comms_request_close, &r.comms);
    release_request(19U);
    CALL(ams_mel_ir_track_system_response_request_wait, r.response, 10000U, &s);
    CALL(ams_mel_ir_track_system_response_request_close, &r.response);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, r.keep, 10000U, &k);
    CALL(ams_mel_ir_return_request_close, &r.keep);
    no_detach(); // only the work whose observer closed is now outstanding
    release_request(5U);
    await("track_channel_destroyed\n");
    CHECK(count("track_disabled\n") == 2U);
    registrations_once();
    if (combined) {
        await("library_unloaded\n");
        CHECK(saved.command_id == comms.command_id && saved.request_id == comms.request_id);
        CHECK(count("common_comms_registration\n") == 1U);
        empty_comms(AMS_MEL_STREAM_STOPPED);
    }
}

static void *lifecycle_thread(void *enable_owner)
{
    // The test closes the typed wrapper only after provider entry, when the
    // Enable call uses its private state exclusively, not the public wrapper.
    if (enable_owner) CALL(ams_mel_ir_track_enable, enable_owner);
    else disable(second, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    return NULL;
}

static void concurrent_lifecycle(int enable)
{
    pthread_t thread;
    CALL(ams_mel_ir_track_metadata_open, owner, 8U, &metadata);
    if (!enable) CALL(ams_mel_ir_track_enable, owner);
    install_hook(enable, pause_provider);
    CHECK(!pthread_create(&thread, NULL, lifecycle_thread, enable ? owner : NULL));
    CHECK(!pthread_mutex_lock(&mutex));
    while (!entered) CHECK(!pthread_cond_wait(&ready, &mutex));
    CALL(ams_mel_ir_track_close, &owner);
    CALL(ams_mel_session_close, &session);
    disable(view, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    batch(0U, NULL);
    batch(1U, NULL);
    empty(AMS_MEL_STREAM_STOPPED);
    no_detach();
    released = 1;
    CHECK(!pthread_cond_broadcast(&ready));
    CHECK(!pthread_mutex_unlock(&mutex));
    CHECK(!pthread_join(thread, NULL));
    CHECK(count("track_enabled\n") == 1U && count("track_disabled\n") == 1U);
}

static void *close_thread(void *unused)
{
    (void)unused;
    CALL(ams_mel_ir_track_close, &owner);
    return NULL;
}

static void marker(const char *suffix, int action)
{
    char path[128];
    const int len = snprintf(path, sizeof path, "%s%s", log_path, suffix);
    CHECK(len > 0 && (size_t)len < sizeof path);
    if (action > 0) {
        FILE *file = fopen(path, "w");
        CHECK(file && !fclose(file));
    } else if (action < 0) CHECK(!unlink(path));
    else {
        for (unsigned i = 0; i < 10000U; ++i) {
            if (!access(path, F_OK)) return;
            tick();
        }
        fprintf(stderr, "missing marker: %s\n", path);
        exit(1);
    }
}

static void pause_comms(void)
{
    marker(".comms.entered", 1);
    marker(".comms.release", 0);
}

static void handoff(int admitted, int combined)
{
    pthread_t closer;
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_return_result_v1 result;
    const char *barrier = admitted ? "AMS_MEL_TEST_TRACK_COPY_BARRIER" : "AMS_MEL_TEST_TRACK_CALLBACK_BARRIER";
    char close_path[128];
    const int len = snprintf(close_path, sizeof close_path, "%s.close", log_path);
    CHECK(len > 0 && (size_t)len < sizeof close_path);
    CHECK(!setenv(barrier, log_path, 1));
    const char *close_barrier = combined && !admitted ? "AMS_MEL_TEST_TRACK_COMMS_STOP_BARRIER" :
                                                       "AMS_MEL_TEST_TRACK_CLOSE_BARRIER";
    CHECK(!setenv(close_barrier, close_path, 1));
    if (combined) {
        CHECK(!setenv("AMS_MEL_TEST_COMMS_BARRIER", log_path, 1));
        open_communications();
        if (!admitted) {
            CHECK(ams_mel_test_comms_metadata_probe(communications, 1U, pause_comms));
            marker(".start", 1);
            marker(".comms.entered", 0);
        }
    }
    CALL(ams_mel_ir_track_metadata_open, owner, 4U, &metadata);
    marker(".entered", 0);
    CALL(ams_mel_ir_channel_send_keepalive, view, &request);
    CHECK(!pthread_create(&closer, NULL, close_thread, NULL));
    marker(".close.entered", 0);
    disable(view, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    CALL(ams_mel_session_close, &session);
    release_request(1U);
    CALL(ams_mel_ir_return_request_wait, request, 10000U, &result);
    CALL(ams_mel_ir_return_request_close, &request);
    no_detach();
    empty(combined && !admitted ? AMS_MEL_STREAM_STOPPED : AMS_MEL_TIMEOUT);
    if (combined) empty_comms(AMS_MEL_TIMEOUT);
    marker(".close.release", 1);
    ams_mel_ir_track_metadata_event *event = NULL;
    CHECK(ams_mel_ir_track_metadata_receive(metadata, 10000U, &event, ARGS) == AMS_MEL_STREAM_STOPPED);
    CHECK(!event);
    if (combined) {
        ams_mel_ir_channel_comms_test_report_v1 report;
        CHECK(ams_mel_ir_channel_comms_metadata_receive(communications, 10000U, &report, ARGS) == AMS_MEL_STREAM_STOPPED);
    }
    if (admitted) {
        no_detach();
        CHECK(!count("track_payload_retired\n"));
    } else {
        await("track_payload_retired\n");
        await("channel_detached\n");
        CHECK(!count("track_callback_returned\n") && !count("library_unloaded\n"));
        if (combined) {
            CHECK(count("common_comms_payload_retired\n") == 1U && !count("common_comms_callback_returned\n"));
        }
    }
    marker(".release", 1);
    if (combined && !admitted) {
        await("track_callback_returned\n");
        CHECK(!count("track_channel_destroyed\n") && !count("library_unloaded\n"));
        marker(".comms.release", 1);
    }
    CHECK(!pthread_join(closer, NULL));
    CHECK(count("track_callback_returned\n") == 1U && count("track_payload_retired\n") == 1U);
    counters(1U, 0U);
    empty(AMS_MEL_STREAM_STOPPED);
    marker(".entered", -1); marker(".release", -1);
    marker(".close.entered", -1); marker(".close.release", -1);
    CHECK(!unsetenv(barrier));
    CHECK(!unsetenv(close_barrier));
    if (combined && !admitted) {
        CHECK(count("common_comms_callback_returned\n") == 1U);
        empty_comms(AMS_MEL_STREAM_STOPPED);
        marker(".start", -1); marker(".comms.entered", -1); marker(".comms.release", -1);
    }
}

struct Send {
    ams_mel_ir_track *captured;
    int system_response;
    struct Requests requests;
    ams_mel_status_t status;
};

static void *send_thread(void *argument)
{
    struct Send *s = argument;
    if (s->system_response)
        s->status = ams_mel_ir_track_submit_system_track_data_response(s->captured,
            &response, &s->requests.response, ARGS);
    else s->status = ams_mel_ir_track_submit_update(s->captured, &update, &s->requests.update, ARGS);
    return NULL;
}

static void send_close(int system_response, int throws)
{
    pthread_t thread;
    struct Send s = {owner, system_response, {0}, AMS_MEL_OK};
    const unsigned family = system_response ? 19U : 5U;
    CHECK(!setenv("AMS_MEL_TEST_TRACK_SUBMIT_BARRIER", log_path, 1));
    CALL(ams_mel_ir_track_enable, owner);
    send_barrier(family, 0U, (unsigned)throws);
    CHECK(!pthread_create(&thread, NULL, send_thread, &s));
    send_barrier(family, 1U, 0U);
    // Typed send has stopped reading its public wrapper at provider entry.
    CALL(ams_mel_ir_track_close, &owner);
    CALL(ams_mel_session_close, &session);
    no_detach();
    send_barrier(family, 2U, 0U);
    marker(".entered", 0);
    await("track_channel_destroyed\n"); // must not need the submit frame to return
    CHECK(!count("library_unloaded\n")); // that frame still holds the Session
    marker(".release", 1);
    CHECK(!pthread_join(thread, NULL));
    marker(".entered", -1); marker(".release", -1);
    CHECK(!unsetenv("AMS_MEL_TEST_TRACK_SUBMIT_BARRIER"));
    if (throws) {
        CHECK(s.status == AMS_MEL_PROVIDER_EXCEPTION && !s.requests.update && !s.requests.response);
        CHECK(count("track_channel_destroyed\n") == 1U);
    } else if (system_response) {
        ams_mel_ir_track_system_response_result_v1 result;
        CHECK(s.status == AMS_MEL_OK);
        CALL(ams_mel_ir_track_system_response_request_wait, s.requests.response, 10000U, &result);
        CHECK(count("track_channel_destroyed\n") == 1U);
        CALL(ams_mel_ir_track_system_response_request_close, &s.requests.response);
    } else {
        ams_mel_ir_track_update_result_v1 result;
        CHECK(s.status == AMS_MEL_OK);
        CALL(ams_mel_ir_track_update_request_wait, s.requests.update, 10000U, &result);
        CHECK(count("track_channel_destroyed\n") == 1U);
        CALL(ams_mel_ir_track_update_request_close, &s.requests.update);
    }
}

static void detach_cases(const char *which, int combined)
{
    const int sticky = !strcmp(which, "sticky-detach");
    const int close_failure = !strcmp(which, "close-retry");
    const int deferred = !strncmp(which, "deferred-", 9);
    const int deferred_sticky = !strcmp(which, "deferred-sticky");
    ams_mel_ir_return_request *request = NULL;
    ams_mel_ir_return_result_v1 result;
    CALL(ams_mel_ir_track_metadata_open, owner, 8U, &metadata);
    if (combined) open_communications();
    CALL(ams_mel_ir_track_enable, owner);
    if (deferred) CALL(ams_mel_ir_channel_send_keepalive, view, &request);
    if (sticky || deferred_sticky) disable(view, AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_FAIL);
    else if (!close_failure) disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
    if (deferred) {
        CHECK(ams_mel_ir_track_close(&owner, ARGS) == (deferred_sticky ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
        CHECK(!owner);
        CALL(ams_mel_session_close, &session);
        no_detach();
        if (combined) {
            phase_comms(1U);
            phase_comms(2U);
            empty_comms(AMS_MEL_STREAM_STOPPED);
        }
        release_request(1U);
        CHECK(ams_mel_ir_return_request_wait(request, 10000U, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CALL(ams_mel_ir_return_request_close, &request);
    } else {
        CHECK(ams_mel_ir_track_close(&owner, ARGS) == AMS_MEL_PROVIDER_FAILED && owner);
        no_detach();
        CHECK(ams_mel_ir_track_enable(owner, ARGS) == AMS_MEL_PROVIDER_FAILED);
        disable(view, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
        CHECK(ams_mel_ir_track_close(&owner, ARGS) ==
              (sticky || close_failure ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    }
    batch(0U, NULL);
    batch(1U, NULL);
    empty(AMS_MEL_PROVIDER_FAILED);
    if (combined) empty_comms(AMS_MEL_PROVIDER_FAILED);
    CHECK(count("track_disabled\n") == (close_failure ? 2U : 1U));
    CHECK(count("channel_detach_failed\n") == (deferred_sticky ? 0U : 1U));
}

static void observer_independence(const char *which)
{
    const int refuse_track = !strcmp(which, "report-fail");
    const int close_track_observer = !strcmp(which, "typed-observer-first");
    ams_mel_ir_channel_comms_request *request = NULL;
    ams_mel_ir_channel_comms_test_result_v1 result;
    open_communications();
    CHECK(ams_mel_ir_track_metadata_open(owner, 8U, &metadata, ARGS) ==
          (refuse_track ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_OK));
    CHECK((metadata != NULL) == !refuse_track);
    if (!refuse_track) batch(0U, NULL);
    CALL(ams_mel_ir_track_enable, owner);
    phase_comms(1U);
    CALL(ams_mel_ir_channel_submit_comms_test, view, &comms, &request);
    if (close_track_observer || refuse_track) {
        CALL(ams_mel_ir_track_metadata_close, &metadata);
        if (!refuse_track)
            CHECK(ams_mel_ir_channel_comms_request_wait(request, 0, &result, ARGS) == AMS_MEL_TIMEOUT);
        (void)receive_comms(comms.command_id, comms.request_id);
        disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
        phase_comms(2U);
    } else {
        CALL(ams_mel_ir_channel_comms_metadata_close, &communications);
        duplicate_comms();
        CHECK(ams_mel_ir_channel_comms_request_wait(request, 0, &result, ARGS) == AMS_MEL_TIMEOUT);
        disable(view, AMS_MEL_OK, AMS_MEL_IR_RETURN_SUCCESS);
        batch(1U, NULL);
        batch(2U, NULL);
    }
    if (!refuse_track) release_request(2U);
    CALL(ams_mel_ir_channel_comms_request_wait, request, 10000U, &result);
    CHECK(result.command_id == comms.command_id && result.request_id == comms.request_id);
    CALL(ams_mel_ir_channel_comms_request_close, &request);
    CALL(ams_mel_ir_track_close, &owner);
    if (communications) empty_comms(AMS_MEL_STREAM_STOPPED);
    if (metadata) empty(AMS_MEL_STREAM_STOPPED);
}

static void failure(const char *which)
{
    const struct { const char *name; ams_mel_status_t status; ams_mel_ir_return_t result; } cases[] = {
        {"fail", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_FAIL},
        {"refuse", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_NOT_SUPPORTED},
        {"not-implemented", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_NOT_IMPLEMENTED},
        {"bad-pointer", AMS_MEL_PROVIDER_FAILED, AMS_MEL_IR_RETURN_BAD_POINTER},
        {"unknown", AMS_MEL_PROVIDER_FAILED, 77U},
        {"throw-before", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
        {"throw-after", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
        {"enable-fail", AMS_MEL_PROVIDER_FAILED, UINT32_MAX},
        {"enable-throw-before", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
        {"enable-throw-after", AMS_MEL_PROVIDER_EXCEPTION, UINT32_MAX},
    };
    size_t i = 0;
    while (i < sizeof cases / sizeof cases[0] && strcmp(which, cases[i].name)) ++i;
    CHECK(i < sizeof cases / sizeof cases[0]);
    const int enabling = !strncmp(which, "enable-", 7);
    CALL(ams_mel_ir_track_metadata_open, owner, 8U, &metadata);
    if (enabling) CHECK(ams_mel_ir_track_enable(owner, ARGS) == cases[i].status);
    else {
        CALL(ams_mel_ir_track_enable, owner);
        disable(view, cases[i].status, cases[i].result);
    }
    reenter(); // all entry points still refuse on the sticky failed lifecycle
    CHECK(ams_mel_ir_track_close(&owner, ARGS) == (enabling ? AMS_MEL_OK : AMS_MEL_PROVIDER_FAILED));
    batch(0U, NULL);
    if (!enabling || !strcmp(which, "enable-throw-after")) batch(1U, NULL);
    empty(enabling ? AMS_MEL_STREAM_STOPPED : AMS_MEL_PROVIDER_FAILED);
    CHECK(count("track_enabled\n") == 1U && count("track_disabled\n") == 1U);
    CHECK(count("track_enable_leaving\n") == (enabling && strcmp(which, "enable-throw-after") ? 0U : 1U));
    CHECK(count("track_disable_leaving\n") == (enabling || !strcmp(which, "throw-after") ? 1U : 0U));
}

int main(int argc, char **argv)
{
    char scenario[96];
    CHECK(argc == 2);
    const char *which = argv[1];
    const int combined = !strncmp(which, "comms-", 6);
    if (combined) which += 6;
    const char *fixture = which;
    if (combined && strstr(which, "observer-first")) fixture = "requests";
    const int buffers = !strncmp(which, "buffer-", 7);
    const int retry = !strcmp(which, "buffer-unregister-retry");
    const int len = snprintf(scenario, sizeof scenario, "%s%s",
                             buffers ? "registration020-" : combined ? "common-meta-track-" : "track-disable038-",
                             buffers ? (retry ? "unregister-fail-track-metadata" : "track-metadata") : fixture);
    CHECK(len > 0 && (size_t)len < sizeof scenario);
    int fd = mkstemp(log_path);
    CHECK(fd >= 0 && !close(fd));
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", log_path, 1));
    ams_mel_ir_track_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_IRST_TRACK;
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, scenario, "", &session);
    CALL(ams_mel_ir_track_open, session, &config, &owner);
    CALL(ams_mel_ir_channel_from_track, owner, &view);
    CALL(ams_mel_ir_channel_from_track, owner, &second);
    disable(view, AMS_MEL_OK, UINT32_MAX);
    disable(second, AMS_MEL_OK, UINT32_MAX);
    CHECK(!count("track_disabled\n"));
    if (buffers) buffer_obligations(retry);
    else if (!strcmp(which, "never")) {
        CALL(ams_mel_ir_track_close, &owner);
        CHECK(!count("track_disabled\n"));
    } else if (!strcmp(which, "cycles") || !strcmp(which, "reentry")) cycles(!strcmp(which, "reentry"));
    else if (!strcmp(which, "metadata-late")) metadata_late();
    else if (!strcmp(which, "requests")) independent_requests(combined);
    else if (combined && (strstr(which, "observer-first") || !strcmp(which, "report-fail"))) observer_independence(which);
    else if (!strncmp(which, "concurrent-", 11)) concurrent_lifecycle(!strcmp(which, "concurrent-enable"));
    else if (!strncmp(which, "handoff", 7) || !strcmp(which, "admitted-copy")) handoff(!strcmp(which, "admitted-copy"), combined);
    else if (!strncmp(which, "update-", 7) || !strncmp(which, "response-", 9))
        send_close(!strncmp(which, "response-", 9), strstr(which, "-throw") != NULL);
    else if (strstr(which, "detach") || !strcmp(which, "close-retry") || !strcmp(which, "deferred-sticky")) detach_cases(which, combined);
    else failure(which);
    CHECK(!owner);
    CALL(ams_mel_session_close, &session);
    disable(second, AMS_MEL_PROVIDER_FAILED, UINT32_MAX);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_channel_close, &second);
    CALL(ams_mel_ir_track_metadata_close, &metadata);
    CALL(ams_mel_ir_channel_comms_metadata_close, &communications);
    if (!strcmp(which, "deferred-detach")) no_detach();
    else {
        await("library_unloaded\n");
        CHECK(count("library_unloaded\n") == 1U && count("track_channel_destroyed\n") == 1U &&
              count("channel_detached\n") == 1U);
    }
    CHECK(!unlink(log_path));
    return 0;
}
