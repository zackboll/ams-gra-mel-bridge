/* Derived from native_qa_002_conforming_consumer.c. No facade test exports
 * and no main wrapper. Mock controls are reference-neutral at shutdown. */
#define _GNU_SOURCE
#include <ams_mel/abi.h>

#include <dirent.h>
#include <dlfcn.h>
#include <errno.h>
#include <poll.h>
#include <pthread.h>
#include <sched.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define ARGS NULL, 0, NULL
#define CHECK(ok) do { if (!(ok)) { \
    fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #ok); _Exit(2); \
} } while (0)
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)

enum stage { NO_GATE, THREAD_ENTRY, THREAD_EXIT };
static enum stage next_worker;
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed = PTHREAD_COND_INITIALIZER;
static unsigned parks, resumes;
static bool waiting;
static pthread_key_t exit_key;
static int (*retained_provider_call)(unsigned, unsigned);

static void park(void)
{
    CHECK(!pthread_mutex_lock(&mutex));
    const unsigned current = ++parks;
    CHECK(!pthread_cond_broadcast(&changed));
    while (resumes < current) CHECK(!pthread_cond_wait(&changed, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}

static void wait_parked(unsigned count)
{
    CHECK(!pthread_mutex_lock(&mutex));
    while (parks < count) CHECK(!pthread_cond_wait(&changed, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}

static void unpark(void)
{
    CHECK(!pthread_mutex_lock(&mutex));
    ++resumes;
    CHECK(!pthread_cond_broadcast(&changed));
    CHECK(!pthread_mutex_unlock(&mutex));
}

typedef void *(*entry_point)(void *);
struct worker_launch { enum stage gate; entry_point entry; void *arg; };

/* NATIVE-QA-007: a statically linked sanitizer runtime (Clang TSan) defines
 * its interceptor in this executable, so RTLD_NEXT would bypass it and start
 * threads unknown to the runtime. Continue through the interceptor when one
 * is linked; otherwise through the next definition (shared runtime or libc). */
static void *next_definition(const char *name, const char *interceptor)
{
    void *symbol = dlsym(RTLD_DEFAULT, interceptor);
    return symbol ? symbol : dlsym(RTLD_NEXT, name);
}

#ifndef AMS_MEL_NO_PTHREAD_INTERPOSE
static void after_worker(void *unused)
{
    (void)unused;
    /* The callable and its graph are gone, but the pthread has not retired. */
    CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_INVALID_ARGUMENT);
    park();
    /* In the retained case, call into the DSO from pthread-key destruction,
     * after both the completion callable and the test's pin are gone. */
    if (retained_provider_call) CHECK(retained_provider_call(1U, 0U));
}

static void *worker_entry(void *raw)
{
    const struct worker_launch launch = *(struct worker_launch *)raw;
    free(raw);
    if (launch.gate == THREAD_ENTRY) park();
    if (launch.gate == THREAD_EXIT) CHECK(!pthread_setspecific(exit_key, &exit_key));
    return launch.entry(launch.arg);
}

/* The bounded test gate delays the actual facade entry, not provider send or
 * request publication. Disarmed in the other scenarios and stress campaign. */
int pthread_create(pthread_t *thread, const pthread_attr_t *attr,
                   entry_point entry, void *arg)
{
    int (*real_create)(pthread_t *, const pthread_attr_t *, entry_point, void *);
    void *symbol = next_definition("pthread_create", "__interceptor_pthread_create");
    CHECK(symbol && sizeof symbol == sizeof real_create);
    memcpy(&real_create, &symbol, sizeof real_create);
    if (next_worker == NO_GATE) return real_create(thread, attr, entry, arg);
    struct worker_launch *launch = malloc(sizeof *launch);
    CHECK(launch);
    *launch = (struct worker_launch){next_worker, entry, arg};
    next_worker = NO_GATE;
    const int status = real_create(thread, attr, worker_entry, launch);
    if (status != 0) free(launch);
    return status;
}
#endif

/* Observe the waiter's actual first timed wait, without introducing a facade
 * test export. The caller still owns the facade's lock at this point. */
static _Thread_local bool observe_wait;
static int (*real_clockwait)(pthread_cond_t *, pthread_mutex_t *, clockid_t,
                             const struct timespec *);
enum wait_kind { WAIT_NONE, WAIT_REGISTRY, WAIT_PIDFD, WAIT_CLOCKJOIN };
static enum wait_kind first_retirement_wait;
struct join_observation { unsigned busy, joined, timed_joined; };
static _Thread_local struct join_observation *observe_join;
static _Thread_local bool retirement_waiter;
static int (*real_tryjoin)(pthread_t, void **);
static int (*real_clockjoin)(pthread_t, void **, clockid_t, const struct timespec *);
static int (*real_ppoll)(struct pollfd *, nfds_t, const struct timespec *, const sigset_t *);

static void observe_retirement_wait(enum wait_kind kind)
{
    if (!retirement_waiter) return;
    retirement_waiter = false;
    CHECK(!pthread_mutex_lock(&mutex));
    first_retirement_wait = kind;
    CHECK(!pthread_cond_broadcast(&changed));
    CHECK(!pthread_mutex_unlock(&mutex));
}

int ppoll(struct pollfd *fds, nfds_t count, const struct timespec *limit, const sigset_t *mask)
{
    observe_retirement_wait(WAIT_PIDFD);
    return real_ppoll(fds, count, limit, mask);
}

int pthread_clockjoin_np(pthread_t thread, void **result, clockid_t clock, const struct timespec *limit)
{
    observe_retirement_wait(WAIT_CLOCKJOIN);
    const int status = real_clockjoin(thread, result, clock, limit);
    if (observe_join && status == 0) ++observe_join->timed_joined;
    return status;
}

int pthread_tryjoin_np(pthread_t thread, void **result)
{
    const int status = real_tryjoin(thread, result);
    if (observe_join) {
        if (status == EBUSY) ++observe_join->busy;
        if (status == 0) ++observe_join->joined;
    }
    return status;
}

int pthread_cond_clockwait(pthread_cond_t *cond, pthread_mutex_t *lock,
                           clockid_t clock, const struct timespec *until)
{
    observe_retirement_wait(WAIT_REGISTRY);
    if (observe_wait) {
        observe_wait = false;
        CHECK(!pthread_mutex_lock(&mutex));
        waiting = true;
        CHECK(!pthread_cond_broadcast(&changed));
        CHECK(!pthread_mutex_unlock(&mutex));
    }
    return real_clockwait(cond, lock, clock, until);
}

static void *wait_shutdown(void *arg)
{
    observe_wait = true;
    *(ams_mel_status_t *)arg = ams_mel_shutdown(10000U, ARGS);
    return NULL;
}

static void wait_for_fence(void)
{
    CHECK(!pthread_mutex_lock(&mutex));
    while (!waiting) CHECK(!pthread_cond_wait(&changed, &mutex));
    CHECK(!pthread_mutex_unlock(&mutex));
}

static void resolve(void *pin, const char *name, void *out, size_t size)
{
    void *symbol = dlsym(pin, name);
    CHECK(symbol && size == sizeof symbol);
    memcpy(out, &symbol, size);
}

static void resolve_interposed(const char *name, const char *interceptor, void *out, size_t size)
{
    void *symbol = next_definition(name, interceptor);
    CHECK(symbol && size == sizeof symbol);
    memcpy(out, &symbol, size);
}

struct instrument {
    ams_mel_session *session;
    ams_mel_ir_instrumentation *channel;
    ams_mel_ir_instrumentation_request *request;
};

static void open_instrument(struct instrument *value, const char *path, const char *mode)
{
    ams_mel_ir_instrumentation_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_INSTRUMENTATION;
    CALL(ams_mel_session_open, path, mode, "", &value->session);
    CALL(ams_mel_ir_instrumentation_open, value->session, &config, &value->channel);
    CALL(ams_mel_ir_instrumentation_enable, value->channel);
}

static void submit(struct instrument *value)
{
    const ams_mel_ir_instrumentation_level_command_v1 command = {7U, AMS_MEL_IR_PRIORITY_DEBUG};
    CALL(ams_mel_ir_instrumentation_submit_level, value->channel, &command, &value->request);
}

static void close_instrument(struct instrument *value)
{
    CALL(ams_mel_ir_instrumentation_close, &value->channel);
    CALL(ams_mel_session_close, &value->session);
}

static void poll_result(struct instrument *value)
{
    ams_mel_ir_instrumentation_result_v1 result;
    ams_mel_status_t status;
    while ((status = ams_mel_ir_instrumentation_request_wait(value->request, 0U, &result, ARGS))
           == AMS_MEL_TIMEOUT) sched_yield();
    CHECK(status == AMS_MEL_OK);
    CALL(ams_mel_ir_instrumentation_request_close, &value->request);
}

static void no_new_opens(const char *ir, const char *rf)
{
    ams_mel_session *session = NULL;
    ams_mel_rf_data *data = NULL;
    ams_mel_rf_admin *admin = NULL;
    ams_mel_rf_c2 *c2 = NULL;
    char diagnostic[128];
    CHECK(ams_mel_session_open(ir, "shutdown", "", &session, diagnostic,
                              sizeof diagnostic, NULL) == AMS_MEL_LIBRARY_LOAD_FAILED);
    CHECK(strstr(diagnostic, "admission") && !session);
    CHECK(ams_mel_rf_data_open(rf, "success", &data, ARGS) == AMS_MEL_LIBRARY_LOAD_FAILED && !data);
    CHECK(ams_mel_rf_admin_open(rf, "success", &admin, ARGS) == AMS_MEL_LIBRARY_LOAD_FAILED && !admin);
    CHECK(ams_mel_rf_c2_open(rf, "success", &c2, ARGS) == AMS_MEL_LIBRARY_LOAD_FAILED && !c2);
}

static void from_provider(void)
{
    CHECK(ams_mel_shutdown(10000, ARGS) == AMS_MEL_INVALID_ARGUMENT);
}

static void during_unload(void)
{
    from_provider();
    park();
}

static void run_ir(const char *path, const char *mode)
{
    struct instrument value = {0};
    open_instrument(&value, path, !strcmp(mode, "poll") ? "instr-delayed" : "instr-ready");
    if (!strcmp(mode, "unload")) {
        void *pin = dlopen(path, RTLD_NOW | RTLD_LOCAL);
        CHECK(pin);
        void (*install)(void (*)(void));
        resolve(pin, "mock_shutdown_unload_hook", &install, sizeof install);
        install(during_unload);
        CHECK(!dlclose(pin));
        next_worker = THREAD_ENTRY;  // ensure the last release is on the worker
    } else if (!strcmp(mode, "unscheduled")) next_worker = THREAD_ENTRY;
    else if (!strcmp(mode, "retirement")) {
#ifndef AMS_MEL_NO_PTHREAD_INTERPOSE
        CHECK(!pthread_key_create(&exit_key, after_worker));
        next_worker = THREAD_EXIT;
#else
        CHECK(false);  // this mode requires the pthread launch fixture
#endif
    }
    submit(&value);
    close_instrument(&value);
    if (!strcmp(mode, "unload")) {
        wait_parked(1);
        unpark();
    }
    if (!strcmp(mode, "unscheduled")) {
        wait_parked(1);
        ams_mel_ir_instrumentation_result_v1 result;
        CHECK(ams_mel_ir_instrumentation_request_wait(value.request, 0U, &result, ARGS) == AMS_MEL_TIMEOUT);
        CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
        unpark();
    }
    if (!strcmp(mode, "unload")) {
        /* Wait's notification follows final graph release; abandon the observer
         * here so the destructor gate can test the independent fence. */
        CALL(ams_mel_ir_instrumentation_request_close, &value.request);
        wait_parked(2U);
        CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
        CHECK(ams_mel_shutdown(1U, ARGS) == AMS_MEL_TIMEOUT);
        unpark();
        CALL(ams_mel_shutdown, 10000U);
        return;
    }
    poll_result(&value);
    if (!strcmp(mode, "retirement")) {
        wait_parked(1U);
        CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
        CHECK(ams_mel_shutdown(1U, ARGS) == AMS_MEL_TIMEOUT);
        unpark();
    }
    CALL(ams_mel_shutdown, 10000U);
    if (!strcmp(mode, "retirement")) CHECK(!pthread_key_delete(exit_key));
}

static void expect_retained_timeout(unsigned timeout)
{
    char diagnostic[160];
    CHECK(ams_mel_shutdown(timeout, diagnostic, sizeof diagnostic, NULL) == AMS_MEL_TIMEOUT);
    CHECK(!strcmp(diagnostic, "provider loader references are still outstanding (possibly retained)"));
}

static void *retire_with_retained_loader(void *arg)
{
    observe_join = arg;
    retirement_waiter = true;
    expect_retained_timeout(5000U);
    return NULL;
}

static unsigned count_event(const char *path, const char *event)
{
    FILE *log = fopen(path, "r");
    CHECK(log);
    unsigned count = 0;
    char line[128];
    while (fgets(line, sizeof line, log)) count += !strcmp(line, event);
    CHECK(!ferror(log) && !fclose(log));
    return count;
}

static void retained_detach(const char *path)
{
    char log[] = "/tmp/ams-mel-retained-worker-XXXXXX";
    const int fd = mkstemp(log);
    CHECK(fd >= 0 && !close(fd) && !setenv("AMS_MEL_TEST_LIFETIME_LOG", log, 1));
    struct instrument value = {0};
    open_instrument(&value, path, "instr-disable035-deferred-detach");
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_return_request *request = NULL;
    void *pin = dlopen(path, RTLD_NOW | RTLD_NOLOAD);
    CHECK(pin);
    resolve(pin, "mock_completion_release_family", &retained_provider_call, sizeof retained_provider_call);
#ifndef AMS_MEL_NO_PTHREAD_INTERPOSE
    CHECK(!pthread_key_create(&exit_key, after_worker));
#else
    CHECK(false);  // this mode requires the pthread launch fixture
#endif
    next_worker = THREAD_EXIT;
    CALL(ams_mel_ir_channel_from_instrumentation, value.channel, &view);
    CALL(ams_mel_ir_channel_send_keepalive, view, &request);
    CALL(ams_mel_ir_channel_close, &view);
    close_instrument(&value);
    CHECK(retained_provider_call(1U, 1U) && !dlclose(pin));
    ams_mel_ir_return_result_v1 result;
    CHECK(ams_mel_ir_return_request_wait(request, 10000U, &result, ARGS) == AMS_MEL_PROVIDER_FAILED);
    CALL(ams_mel_ir_return_request_close, &request);
    wait_parked(1U);  // task and captures gone; pthread-key destructor still running
    CHECK(count_event(log, "channel_detach_failed\n") == 1U);

    struct join_observation poll = {0};
    observe_join = &poll;
    expect_retained_timeout(0U);
    CHECK(poll.busy == 1U && poll.joined == 0U && poll.timed_joined == 0U);

    pthread_t waiter;
    struct join_observation bounded = {0};
    CHECK(!pthread_create(&waiter, NULL, retire_with_retained_loader, &bounded));
    CHECK(!pthread_mutex_lock(&mutex));
    while (first_retirement_wait == WAIT_NONE) CHECK(!pthread_cond_wait(&changed, &mutex));
    const enum wait_kind kind = first_retirement_wait;
    CHECK(!pthread_mutex_unlock(&mutex));
    /* The old library gate waits on the registry instead of claiming the join.
     * Require the exit wait while the worker is still held, not a lucky reap
     * at the end of the deadline. */
    CHECK(kind == WAIT_PIDFD || kind == WAIT_CLOCKJOIN);

    poll = (struct join_observation){0};
    expect_retained_timeout(1U);
    CHECK(poll.busy == 0U && poll.joined == 0U && poll.timed_joined == 0U);
    unpark();
    CHECK(!pthread_join(waiter, NULL));
    CHECK(bounded.busy == 1U);
    CHECK(bounded.joined == (unsigned)(kind == WAIT_PIDFD));
    CHECK(bounded.timed_joined == (unsigned)(kind == WAIT_CLOCKJOIN));
    printf("retained-detach: %s joined exactly once\n", kind == WAIT_PIDFD ? "pidfd/tryjoin" : "clockjoin");
    fflush(stdout);  // keep the join witness even if TSan misses clockjoin

    expect_retained_timeout(0U);
    CHECK(poll.busy == 0U && poll.joined == 0U && poll.timed_joined == 0U);
    CHECK(!pthread_key_delete(exit_key));
    CHECK(count_event(log, "channel_detach_failed\n") == 1U);
    CHECK(count_event(log, "channel_detached\n") == 0U);
    CHECK(count_event(log, "instrumentation_channel_destroyed\n") == 0U);
    CHECK(count_event(log, "library_unloaded\n") == 0U);
    CHECK(!unsetenv("AMS_MEL_TEST_LIFETIME_LOG") && !unlink(log));
}

static void pending(const char *ir, const char *rf, bool multiple)
{
    struct instrument first = {0}, second = {0};
    open_instrument(&first, ir, "instr-disable035-requests");
    void *ir_pin = dlopen(ir, RTLD_NOW | RTLD_LOCAL);
    CHECK(ir_pin);
    int (*release_ir)(unsigned, unsigned);
    resolve(ir_pin, "mock_completion_release_family", &release_ir, sizeof release_ir);
    submit(&first);
    close_instrument(&first);
    CALL(ams_mel_ir_instrumentation_request_close, &first.request);  // abandon
    void *rf_pin = NULL;
    unsigned (*release_rf)(void) = NULL;
    void (*cleanup_rf)(void) = NULL;
    if (multiple) {
        open_instrument(&second, ir, "instr-disable035-requests");
        submit(&second);
        close_instrument(&second);
        ams_mel_rf_data *data = NULL;
        ams_mel_rf_product_rx_request *request = NULL;
        ams_mel_rf_product_rx_config_v1 config = {0};
        config.data_format = AMS_MEL_RF_JOB_DATA_FORMAT_COMPLEX_INT16;
        config.region_size_bytes = UINT64_C(65536);
        config.queue_capacity = 4U;
        config.max_samples_per_event = 16U;
        CALL(ams_mel_rf_data_open, rf, "rx:delayed", &data);
        rf_pin = dlopen(rf, RTLD_NOW | RTLD_LOCAL);
        CHECK(rf_pin);
        resolve(rf_pin, "mock_rf_rx_release", &release_rf, sizeof release_rf);
        resolve(rf_pin, "mock_rf_shutdown_fixture_cleanup", &cleanup_rf, sizeof cleanup_rf);
        CALL(ams_mel_rf_data_submit_product_rx, data, &config, &request);
        CALL(ams_mel_rf_data_close, &data);
        CALL(ams_mel_rf_product_rx_request_close, &request);
    }
    CHECK(ams_mel_shutdown(1U, ARGS) == AMS_MEL_TIMEOUT);
    no_new_opens(ir, rf);
    pthread_t one, two;
    ams_mel_status_t status_one = AMS_MEL_INTERNAL_ERROR, status_two = AMS_MEL_INTERNAL_ERROR;
    CHECK(!pthread_create(&one, NULL, wait_shutdown, &status_one));
    wait_for_fence();  // first fence is actually blocked on outstanding work
    CHECK(!pthread_create(&two, NULL, wait_shutdown, &status_two));
    /* Each pin guarantees the release function can return. Neither pin is
     * used to establish quiescence; the separate unload case proves dlclose. */
    CHECK(release_ir(4U, multiple ? 2U : 1U));
    if (multiple) {
        poll_result(&second);
        CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);  // RF still pending
        CHECK(release_rf() == 1U);
    }
    CHECK(!dlclose(ir_pin));
    CHECK(!pthread_join(one, NULL) && !pthread_join(two, NULL));
    CHECK(status_one == AMS_MEL_OK && status_two == AMS_MEL_OK);
    if (rf_pin) {
        cleanup_rf();
        CHECK(!dlclose(rf_pin));
    }
}

/* NATIVE-QA-007. Several held completion workers: one completes and is
 * observed before shutdown begins, the rest only after a fence is already
 * blocked. Every intermediate poll must time out while any worker or loader
 * obligation remains; a caller with a short deadline times out independently
 * of a concurrent long-deadline caller, which must then succeed. */
enum { HELD_WORKERS = 4 };

static void wait_request(ams_mel_ir_instrumentation_request **request)
{
    ams_mel_ir_instrumentation_result_v1 result;
    CHECK(ams_mel_ir_instrumentation_request_wait(*request, 10000U, &result, ARGS) == AMS_MEL_OK);
    CALL(ams_mel_ir_instrumentation_request_close, request);
}

static void workers(const char *ir, const char *rf, bool concurrent)
{
    struct instrument value = {0};
    ams_mel_ir_instrumentation_request *requests[HELD_WORKERS] = {0};
    open_instrument(&value, ir, "instr-disable035-requests");
    void *pin = dlopen(ir, RTLD_NOW | RTLD_LOCAL);
    CHECK(pin);
    int (*release)(unsigned, unsigned);
    resolve(pin, "mock_completion_release_family", &release, sizeof release);
    for (unsigned i = 0; i < HELD_WORKERS; ++i) {
        submit(&value);
        requests[i] = value.request;
        value.request = NULL;
    }
    close_instrument(&value);
    /* Completed and observed before shutdown begins. */
    CHECK(release(4U, 1U));
    wait_request(&requests[0]);
    CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);  // begins: admission sealed
    no_new_opens(ir, rf);
    pthread_t waiter;
    ams_mel_status_t long_status = AMS_MEL_INTERNAL_ERROR;
    if (concurrent) {
        CHECK(!pthread_create(&waiter, NULL, wait_shutdown, &long_status));
        wait_for_fence();  // the long-deadline fence is actually blocked
        CHECK(ams_mel_shutdown(1U, ARGS) == AMS_MEL_TIMEOUT);
        CHECK(ams_mel_shutdown(50U, ARGS) == AMS_MEL_TIMEOUT);
    }
    /* Completed after shutdown began: one observed, one abandoned unobserved. */
    CHECK(release(4U, 1U));
    wait_request(&requests[1]);
    CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
    CALL(ams_mel_ir_instrumentation_request_close, &requests[2]);  // abandon, not cancel
    CHECK(release(4U, 1U));
    CHECK(ams_mel_shutdown(1U, ARGS) == AMS_MEL_TIMEOUT);  // one worker still held
    CHECK(release(4U, 1U));
    wait_request(&requests[3]);
    CHECK(!dlclose(pin));
    if (concurrent) {
        CHECK(!pthread_join(waiter, NULL));
        CHECK(long_status == AMS_MEL_OK);
    } else {
        CALL(ams_mel_shutdown, 10000U);
    }
}

/* NATIVE-QA-007. Repeated worker creation and retirement before shutdown.
 * Each retirement must release every per-worker resource: the descriptor
 * count may not grow with the number of workers launched and retired. */
static unsigned open_descriptors(void)
{
    DIR *directory = opendir("/proc/self/fd");
    unsigned count = 0;
    CHECK(directory);
    while (readdir(directory)) ++count;
    CHECK(!closedir(directory));
    return count;
}

static void repeated(const char *ir)
{
    struct instrument value = {0};
    open_instrument(&value, ir, "instr-ready");
    const unsigned before = open_descriptors();
    for (unsigned i = 0; i < 256U; ++i) {
        submit(&value);
        poll_result(&value);
    }
    close_instrument(&value);
    CALL(ams_mel_shutdown, 10000U);
    CHECK(open_descriptors() <= before);
}

static void image(const char *path, bool reenter)
{
    ams_mel_session *session = NULL;
    ams_mel_ir_stream *stream = NULL;
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_frame_snapshot *frame = NULL;
    ams_mel_ir_stream_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
    config.buffer_count = 3;
    config.buffer_size = 64;
    config.queue_capacity = 4;
    CALL(ams_mel_session_open, path, "image-disable041-cycles", "", &session);
    CALL(ams_mel_ir_stream_open, session, &config, &stream);
    CALL(ams_mel_ir_channel_from_stream, stream, &view);
    if (reenter) {
        void *pin = dlopen(path, RTLD_NOW | RTLD_LOCAL);
        CHECK(pin);
        void (*install)(void (*)(void));
        resolve(pin, "mock_enable_reentry", &install, sizeof install);
        install(from_provider);
        CHECK(!dlclose(pin));
    }
    CALL(ams_mel_ir_stream_start, stream);
    CALL(ams_mel_ir_stream_receive_snapshot, stream, 0U, &frame);
    ams_mel_session *other = NULL;
    CALL(ams_mel_session_open, path, "shutdown", "", &other);  // no reentry side effect
    CALL(ams_mel_session_close, &other);
    uint32_t result = UINT32_MAX;
    CALL(ams_mel_ir_channel_disable, view, &result);
    CHECK(result == AMS_MEL_IR_RETURN_SUCCESS);
    CALL(ams_mel_ir_stream_start, stream);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_stream_close, &stream);
    CALL(ams_mel_session_close, &session);
    CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
    CALL(ams_mel_ir_frame_snapshot_close, &frame);
    CALL(ams_mel_shutdown, 10000U);
}

static void float32_lease(const char *path)
{
    ams_mel_session *session = NULL;
    ams_mel_ir_stream *stream = NULL;
    ams_mel_ir_frame_snapshot *frame = NULL;
    const ams_mel_ir_frame_snapshot_v1 *view = NULL;
    ams_mel_ir_stream_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
    config.buffer_count = config.queue_capacity = 1;
    config.buffer_size = 49;
    const ams_mel_ir_acquisition_v1 agreement = {
        AMS_MEL_IR_TIGHT_F32, 32, AMS_MEL_IR_ORDER_BIG, AMS_MEL_IR_ALIGN_FULL};
    ams_mel_ir_representation_v1 layout;
    CALL(ams_mel_session_open, path, "registration020-acquisition-f32-pixel-big", "", &session);
    CALL(ams_mel_ir_stream_open_v2, session, &config, &agreement, &stream);
    CALL(ams_mel_ir_stream_start, stream);
    CALL(ams_mel_ir_stream_receive_snapshot_v2, stream, 0U, &frame, &layout);
    CALL(ams_mel_ir_stream_close, &stream);
    CALL(ams_mel_session_close, &session);
    CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
    CALL(ams_mel_ir_frame_snapshot_view, frame, &view);
    CHECK(layout.admitted.profile == AMS_MEL_IR_TIGHT_F32 && view->pixels.size == 48 &&
          !memcmp(view->pixels.data + 40, "\x7f\xc1\x23\x45", 4));
    CALL(ams_mel_ir_frame_snapshot_close, &frame);
    CALL(ams_mel_shutdown, 10000U);
}

static void image_buffer(const char *path, bool uncertain, bool unpacked)
{
    ams_mel_session *session = NULL;
    ams_mel_ir_stream *stream = NULL;
    ams_mel_ir_channel *view = NULL;
    ams_mel_ir_buffer *buffer = NULL;
    ams_mel_ir_frame_snapshot *frame = NULL;
    ams_mel_ir_stream_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
    config.buffer_count = 1;
    config.buffer_size = 16;
    config.queue_capacity = 2;
    uint32_t result;
    const char *scenario = uncertain ? "registration020-acquisition-pixel-release-fail" :
                                       "registration020-acquisition-pixel-cycles";
    if (unpacked) scenario = uncertain ? "registration020-acquisition-u12-pixel-release-fail" :
                                         "registration020-acquisition-u12-pixel-cycles";
    CALL(ams_mel_session_open, path, scenario, "", &session);
    const ams_mel_ir_acquisition_v1 agreement = {
        AMS_MEL_IR_TIGHT_U16, 12, AMS_MEL_IR_ORDER_BIG, AMS_MEL_IR_ALIGN_MSB};
    ams_mel_ir_representation_v1 layout;
    if (unpacked) CALL(ams_mel_ir_stream_open_v2, session, &config, &agreement, &stream);
    else CALL(ams_mel_ir_stream_open, session, &config, &stream);
    CALL(ams_mel_ir_channel_from_stream, stream, &view);
    CALL(ams_mel_ir_buffer_open, session, 16, -20, &buffer, &result);
    ams_mel_ir_los3d *los = NULL;
    if (!uncertain) CALL(ams_mel_ir_image_los3d_open, stream, 3, &los, &result);
    ams_mel_ir_track_metadata *candidates = NULL;
    ams_mel_ir_track_metadata *preprocs = NULL;
    if (!uncertain) CALL(ams_mel_ir_image_candidate_preproc_open, stream, 2, &preprocs, &result);
    if (!uncertain) CALL(ams_mel_ir_image_candidate_open, stream, 2, &candidates, &result);
    CALL(ams_mel_ir_channel_register_buffer, view, buffer, &result);
    CALL(ams_mel_session_close, &session);
    CALL(ams_mel_ir_stream_start, stream);
    CALL(ams_mel_ir_channel_disable, view, &result);
    CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
    if (unpacked) CALL(ams_mel_ir_stream_receive_snapshot_v2, stream, 0U, &frame, &layout);
    else CALL(ams_mel_ir_stream_receive_snapshot, stream, 0U, &frame);
    if (uncertain) {
        CHECK(ams_mel_ir_frame_snapshot_close(&frame, ARGS) == AMS_MEL_PROVIDER_FAILED && !frame);
        CHECK(ams_mel_ir_stream_close(&stream, ARGS) == AMS_MEL_PROVIDER_FAILED && stream);
        CHECK(ams_mel_ir_buffer_close(&buffer, ARGS) == AMS_MEL_PROVIDER_FAILED && buffer);
        CHECK(ams_mel_shutdown(1U, ARGS) == AMS_MEL_TIMEOUT);
        _Exit(0); // no safe recovery from failed checkout release
    }
    CALL(ams_mel_ir_frame_snapshot_close, &frame);
    if (unpacked) CALL(ams_mel_ir_stream_receive_snapshot_v2, stream, 0U, &frame, &layout);
    else CALL(ams_mel_ir_stream_receive_snapshot, stream, 0U, &frame);
    CALL(ams_mel_ir_frame_snapshot_close, &frame);
    CALL(ams_mel_ir_channel_unregister_buffer, view, buffer, &result);
    ams_mel_ir_track_metadata_event *event = NULL;
    CALL(ams_mel_ir_track_metadata_receive, candidates, 0, &event);
    CALL(ams_mel_ir_track_metadata_close, &candidates);
    ams_mel_ir_track_metadata_event *preproc = NULL;
    CALL(ams_mel_ir_track_metadata_receive, preprocs, 0, &preproc);
    CALL(ams_mel_ir_track_metadata_close, &preprocs);
    CALL(ams_mel_ir_channel_close, &view);
    CALL(ams_mel_ir_stream_close, &stream);
    CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
    CALL(ams_mel_ir_buffer_close, &buffer);
    const ams_mel_ir_track_metadata_event_v2 *snapshot = NULL;
    CALL(ams_mel_ir_track_metadata_event_view_v2, event, &snapshot);
    CHECK(snapshot->candidate_object_message.candidate_objects.size == 3);
    const ams_mel_ir_track_metadata_event_v3 *saved = NULL;
    CALL(ams_mel_ir_track_metadata_event_view_v3, preproc, &saved);
    CHECK(saved->candidate_object_preproc_message.candidate_object_preprocs.size == 2);
    CALL(ams_mel_ir_track_metadata_event_close, &preproc);
    CALL(ams_mel_ir_track_metadata_event_close, &event);
    CALL(ams_mel_shutdown, 10000U);
    ams_mel_ir_los3d_v1 value;
    CALL(ams_mel_ir_los3d_receive, los, 0, &value);
    CALL(ams_mel_ir_los3d_close, &los);
    CHECK(value.altitude == 17.125 && value.reference_frame == AMS_MEL_IR_LOS3D_BODY);
}

/* No test facade hooks. Close consumes the typed owner during registration;
 * an independent thread sees the graph retained solely by the claim. */
static ams_mel_session *los_parent;
static ams_mel_ir_stacked *los_stack;
static ams_mel_ir_stream *los_image;

static void *los_poll(void *arg)
{
    (void)arg;
    CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
    return NULL;
}

static void los_reentry(void)
{
    if (los_stack) CALL(ams_mel_ir_stacked_close, &los_stack);
    else CALL(ams_mel_ir_stream_close, &los_image);
    CALL(ams_mel_session_close, &los_parent);
    pthread_t observer;
    CHECK(!pthread_create(&observer, NULL, los_poll, NULL));
    CHECK(!pthread_join(observer, NULL));
}

static void los_shutdown(const char *path, bool stacked, bool refusal)
{
    const char *scenario = stacked ? (refusal ? "stacked-los45-refusal" : "stacked-los45-reentry")
                                   : (refusal ? "los45-refusal" : "los45-reentry");
    CALL(ams_mel_session_open, path, scenario, "", &los_parent);
    if (!refusal) {
        void *pin = dlopen(path, RTLD_NOW | RTLD_NOLOAD);
        CHECK(pin);
        void (*install)(void (*)(void));
        resolve(pin, "mock_registration_reentry", &install, sizeof install);
        install(los_reentry);
        CHECK(!dlclose(pin));
    }
    ams_mel_ir_los3d *receiver = NULL;
    if (stacked) {
        ams_mel_ir_stacked_config_v1 config = {0};
        config.channel_type = AMS_MEL_IR_CHANNEL_STACKED_IMAGE;
        CALL(ams_mel_ir_stacked_open, los_parent, &config, &los_stack);
        CALL(ams_mel_ir_stacked_los3d_open, los_stack, 2, &receiver, NULL);
    } else {
        ams_mel_ir_image_control_config_v1 config = {0};
        config.channel_type = AMS_MEL_IR_CHANNEL_IRST_IMAGE;
        CALL(ams_mel_ir_image_control_open, los_parent, &config, &los_image);
        CALL(ams_mel_ir_image_los3d_open, los_image, 2, &receiver, NULL);
    }
    if (refusal) {
        CALL(ams_mel_session_close, &los_parent);
        CHECK((stacked ? ams_mel_ir_stacked_close(&los_stack, ARGS) :
                         ams_mel_ir_stream_close(&los_image, ARGS)) == AMS_MEL_PROVIDER_FAILED);
        CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
        if (stacked) CALL(ams_mel_ir_stacked_close, &los_stack);
        else CHECK(ams_mel_ir_stream_close(&los_image, ARGS) == AMS_MEL_PROVIDER_FAILED);
    }
    CHECK(!los_parent && !los_image && !los_stack);
    CALL(ams_mel_shutdown, 10000);
    ams_mel_ir_los3d_v1 value;
    CALL(ams_mel_ir_los3d_receive, receiver, 0, &value);
    CHECK(ams_mel_ir_los3d_receive(receiver, 0, &value, ARGS) ==
          (refusal ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_STREAM_STOPPED));
    CALL(ams_mel_ir_los3d_close, &receiver);
    CHECK(value.altitude == 17.125);
}

static ams_mel_ir_health *lf_health;
static ams_mel_session *lf_parent;

static void lf_reentry(void)
{
    CALL(ams_mel_ir_health_close, &lf_health);
    CALL(ams_mel_session_close, &lf_parent);
    pthread_t observer;
    CHECK(!pthread_create(&observer, NULL, los_poll, NULL));
    CHECK(!pthread_join(observer, NULL));
}

static void lf_shutdown(const char *path, bool refusal)
{
    CALL(ams_mel_session_open, path, refusal ? "lf46-refusal" : "lf46-reentry", "", &lf_parent);
    ams_mel_ir_health_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_HEALTH_AND_STATUS;
    CALL(ams_mel_ir_health_open, lf_parent, &config, &lf_health);
    if (!refusal) {
        void *pin = dlopen(path, RTLD_NOW | RTLD_NOLOAD);
        CHECK(pin);
        void (*install)(void (*)(void));
        resolve(pin, "mock_registration_reentry", &install, sizeof install);
        install(lf_reentry);
        CHECK(!dlclose(pin));
    }
    ams_mel_ir_lf_status_metadata *receiver = NULL;
    CALL(ams_mel_ir_health_lf_status_open, lf_health, 2, &receiver, NULL);
    if (refusal) {
        CALL(ams_mel_session_close, &lf_parent);
        CHECK(ams_mel_ir_health_close(&lf_health, ARGS) == AMS_MEL_PROVIDER_FAILED);
        CHECK(ams_mel_shutdown(0, ARGS) == AMS_MEL_TIMEOUT);
        CALL(ams_mel_ir_health_close, &lf_health);
    }
    CHECK(!lf_parent && !lf_health);
    CALL(ams_mel_shutdown, 10000);
    ams_mel_ir_lf_status_event *event = NULL, *next = NULL;
    CALL(ams_mel_ir_lf_status_receive, receiver, 0, &event);
    CHECK(ams_mel_ir_lf_status_receive(receiver, 0, &next, ARGS) ==
          (refusal ? AMS_MEL_PROVIDER_FAILED : AMS_MEL_STREAM_STOPPED));
    CALL(ams_mel_ir_lf_status_close, &receiver);
    const ams_mel_ir_lf_status_v1 *view = NULL;
    CALL(ams_mel_ir_lf_status_event_view, event, &view);
    CHECK(view->aperture_config_id.size == 3 && !memcmp(view->aperture_config_id.data, "A\0B", 3));
    CALL(ams_mel_ir_lf_status_event_close, &event);
}

int main(int argc, char **argv)
{
    CHECK(argc == 4);
    const char *ir = argv[1], *rf = argv[2], *mode = argv[3];
    /* Resolve before any destructor can hold the dynamic loader lock. */
    void *symbol = next_definition("pthread_cond_clockwait", "__interceptor_pthread_cond_clockwait");
    CHECK(symbol && sizeof symbol == sizeof real_clockwait);
    memcpy(&real_clockwait, &symbol, sizeof real_clockwait);
    resolve_interposed("ppoll", "__interceptor_ppoll", &real_ppoll, sizeof real_ppoll);
    resolve_interposed("pthread_tryjoin_np", "__interceptor_pthread_tryjoin_np", &real_tryjoin, sizeof real_tryjoin);
    resolve_interposed("pthread_clockjoin_np", "__interceptor_pthread_clockjoin_np", &real_clockjoin, sizeof real_clockjoin);
    CHECK(dlsym(RTLD_DEFAULT, "ams_mel_test_unload_quiescence") == NULL);
    CHECK(dlsym(RTLD_DEFAULT, "ams_mel_test_shutdown_retained") == NULL);
    CHECK(ams_mel_shutdown(0U, NULL, 1U, NULL) == AMS_MEL_INVALID_ARGUMENT);
    if (!strncmp(mode, "lf-", 3)) lf_shutdown(ir, !strcmp(mode, "lf-refusal"));
    else if (!strncmp(mode, "los3d-", 6))
        los_shutdown(ir, strstr(mode, "stacked") != NULL, strstr(mode, "refusal") != NULL);
    else if (!strcmp(mode, "pending") || !strcmp(mode, "multi")) pending(ir, rf, !strcmp(mode, "multi"));
    else if (!strcmp(mode, "workers") || !strcmp(mode, "workers-concurrent"))
        workers(ir, rf, !strcmp(mode, "workers-concurrent"));
    else if (!strcmp(mode, "repeated")) repeated(ir);
    else if (!strcmp(mode, "image") || !strcmp(mode, "reentry")) image(ir, !strcmp(mode, "reentry"));
    else if (!strcmp(mode, "float32-lease")) float32_lease(ir);
    else if (!strcmp(mode, "image-buffer") || !strcmp(mode, "image-buffer-retained"))
        image_buffer(ir, !strcmp(mode, "image-buffer-retained"), false);
    else if (!strcmp(mode, "unpacked") || !strcmp(mode, "unpacked-retained"))
        image_buffer(ir, !strcmp(mode, "unpacked-retained"), true);
    else if (!strcmp(mode, "retained")) {
        ams_mel_rf_data *data = NULL;
        CALL(ams_mel_rf_data_open, rf, "shutdown-throw", &data);
        CHECK(ams_mel_rf_data_close(&data, ARGS) == AMS_MEL_PROVIDER_EXCEPTION && !data);
        CHECK(ams_mel_shutdown(1U, ARGS) == AMS_MEL_TIMEOUT);
        no_new_opens(ir, rf);
        CHECK(ams_mel_shutdown(0U, ARGS) == AMS_MEL_TIMEOUT);
        _Exit(0);  // deliberately retained provider: no successful normal shutdown
    } else if (!strcmp(mode, "retained-detach")) {
        retained_detach(ir);
        no_new_opens(ir, rf);
        return 0;  // normal exit exercises the sanitizer's join accounting
    } else {
        if (!strcmp(mode, "ready")) {
            /* Synchronous loader-release cycles, with no external loader pin. */
            char log[] = "/tmp/ams-mel-shutdown-XXXXXX";
            const int fd = mkstemp(log);
            CHECK(fd >= 0 && !close(fd) && !setenv("AMS_MEL_TEST_LIFETIME_LOG", log, 1));
            for (unsigned i = 0; i < 8U; ++i) {
                ams_mel_session *session = NULL;
                CALL(ams_mel_session_open, ir, "shutdown", "", &session);
                CALL(ams_mel_session_close, &session);
            }
            FILE *events = fopen(log, "r");
            CHECK(events);
            unsigned unloaded = 0;
            char line[128];
            while (fgets(line, sizeof line, events)) unloaded += !strcmp(line, "library_unloaded\n");
            CHECK(unloaded == 8U && !fclose(events) && !unsetenv("AMS_MEL_TEST_LIFETIME_LOG") && !unlink(log));
        }
        run_ir(ir, mode);
    }
    CALL(ams_mel_shutdown, 0U);
    no_new_opens(ir, rf);
    return 0;
}
