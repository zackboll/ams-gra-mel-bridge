#define _GNU_SOURCE
#include <ams_mel/abi.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>

/* NATIVE-QA-002 deterministic regression for exit-time provider unload.
 *
 * The original defect: the final Track request completion releases the last
 * Session reference on a DETACHED completion worker, which unloads the provider
 * (dlclose -> __cxa_finalize). The provider's "library_unloaded" lifetime
 * record is written from inside that dlclose. Tests that returned from main on
 * that record let exit() free glibc's exit-function block while the worker's
 * __cxa_finalize still walked it: intermittent SEGV in __cxa_finalize.
 *
 * Every case parks or observes the real worker unload with explicit
 * synchronization; there are no sleeps. The shared main wrapper
 * (unload_quiescence.c) drains tasks, dlclose calls and unloading threads'
 * TLS retirement markers before exit(). A marker does not prove termination. */

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define ARGS NULL, 0, NULL
#define CALL(fn, ...) CHECK(fn(__VA_ARGS__, ARGS) == AMS_MEL_OK)

extern int ams_mel_test_unload_quiescence(unsigned, unsigned, uint64_t *);
extern int ams_mel_test_completion_wait(unsigned, unsigned, uint64_t);
extern int ams_mel_test_completion_boundary(unsigned, unsigned, uint64_t, uint64_t *);
extern int ams_mel_test_main_wrapped;

enum { TRACK = 5, GET_ENTRIES = 4 };
enum { PARK, WAIT_CONSUMED, RESUME };
enum { SNAPSHOT, QUIESCE, ARM, AWAIT_HELD, RELEASE, AWAIT_WAITER, SEAL,
       PRE_ARM, PRE_AWAIT, PRE_RELEASE };
enum { STARTED, RETURNED, LIVE, RETIRED };

static char lifetime[] = "/tmp/ams-nqa002-lifetime-XXXXXX";
static char unload[] = "/tmp/ams-nqa002-unload-XXXXXX";
static const ams_mel_ir_track_data_update_v1 update = {0};

static void probe(unsigned operation, unsigned timeout, uint64_t *values, int expect)
{
    uint64_t local[4] = {0};
    CHECK(ams_mel_test_unload_quiescence(operation, timeout, values ? values : local) == expect);
}

static unsigned count(const char *path, const char *event)
{
    FILE *file = fopen(path, "r");
    char line[128];
    unsigned n = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file)) if (!strcmp(line, event)) ++n;
    CHECK(!fclose(file));
    return n;
}

static int release_track_update(void)
{
    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    int (*release)(unsigned, unsigned);
    CHECK(pin);
    void *symbol = dlsym(pin, "mock_completion_release_family");
    CHECK(symbol && sizeof release == sizeof symbol);
    memcpy(&release, &symbol, sizeof release);
    /* Keep provider code pinned throughout release. The worker can wake
     * before it returns; use the completion boundary when order matters. */
    const int released = release(TRACK, 1U);
    CHECK(!dlclose(pin));
    return released;
}

/* Opens a Track, submits one held TrackDataUpdate and closes every public owner,
 * so the only remaining Session reference belongs to the pending request's
 * detached completion worker. */
static void pending_update_only(ams_mel_ir_track_update_request **request, unsigned unloaded)
{
    ams_mel_session *session = NULL;
    ams_mel_ir_track *track = NULL;
    ams_mel_ir_track_config_v1 config = {0};
    config.channel_type = AMS_MEL_IR_CHANNEL_IRST_TRACK;
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, "track-disable038-requests", "", &session);
    CALL(ams_mel_ir_track_open, session, &config, &track);
    CALL(ams_mel_ir_track_enable, track);
    CALL(ams_mel_ir_track_submit_update, track, &update, request);
    CALL(ams_mel_ir_track_close, &track);
    CALL(ams_mel_session_close, &session);
    CHECK(count(lifetime, "library_unloaded\n") == unloaded); // pending work pins the DSO
}

static void await_result(ams_mel_ir_track_update_request **request)
{
    ams_mel_ir_track_update_result_v1 result;
    CALL(ams_mel_ir_track_update_request_wait, *request, 10000U, &result);
    CHECK(result.status.command_id != 0U);
    CALL(ams_mel_ir_track_update_request_close, request);
}

/* Park just after dlclose returns, before the TLS retirement marker. */
static void worker_unload(void)
{
    ams_mel_ir_track_update_request *request = NULL;
    uint64_t values[4];
    pending_update_only(&request, 0U);
    probe(ARM, 0U, NULL, 1);
    CHECK(release_track_update());
    probe(AWAIT_HELD, 15000U, values, 1);
    await_result(&request);
    /* The original tests' exit trigger is already visible. */
    CHECK(count(lifetime, "library_unloaded\n") == 1U);
    CHECK(values[STARTED] == 1U && values[RETURNED] == 1U && values[LIVE] == 1U);
    probe(QUIESCE, 0U, values, 0); // not quiescent: the worker has not retired
    probe(SEAL, 0U, NULL, 0);      // and exit-time sealing is refused
    probe(RELEASE, 0U, NULL, 1);
    probe(QUIESCE, 15000U, values, 1);
    CHECK(values[STARTED] == 1U && values[RETURNED] == 1U && values[LIVE] == 0U &&
          values[RETIRED] == 1U);
    CHECK(count(unload, "provider_dlclose_started\n") == 1U &&
          count(unload, "provider_dlclose_returned\n") == 1U &&
          count(unload, "unloading_thread_retired\n") == 1U);
}

static void main_unload(void)
{
    ams_mel_session *session = NULL;
    uint64_t values[4];
    CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, "track-disable038-requests", "", &session);
    CALL(ams_mel_session_close, &session);
    probe(QUIESCE, 0U, values, 1); // synchronous main-thread unload is already complete
    CHECK(values[STARTED] == 1U && values[RETURNED] == 1U && values[RETIRED] == 0U);
    CHECK(count(lifetime, "library_unloaded\n") == 1U);
}

static void retained(void)
{
    ams_mel_ir_track_update_request *request = NULL;
    uint64_t values[4];
    pending_update_only(&request, 0U);
    CHECK(ams_mel_test_completion_wait(TRACK, GET_ENTRIES, 1U));
    /* Abandonment is not cancellation. While the real promise is held the
     * worker still owns the graph, even with no public owners or test pin. */
    CALL(ams_mel_ir_track_update_request_close, &request);
    CHECK(!request && !count(lifetime, "future_consumed_5\n"));
    CHECK(!count(lifetime, "channel_detached\n") && !count(lifetime, "track_channel_destroyed\n"));
    CHECK(!count(lifetime, "manager_destroyed\n") && !count(lifetime, "library_unloaded\n"));
    probe(QUIESCE, 0U, values, 0);
    CHECK(!values[STARTED] && !values[RETURNED] && !values[LIVE]);
    probe(SEAL, 0U, NULL, 0);
    CHECK(release_track_update());
    probe(QUIESCE, 15000U, values, 1);
    CHECK(values[STARTED] == 1U && values[RETURNED] == 1U && values[RETIRED] == 1U);
    CHECK(count(lifetime, "get_returned_5\n") == 1U && !count(lifetime, "get_threw_5\n"));
    CHECK(count(lifetime, "channel_detached\n") == 1U && count(lifetime, "track_channel_destroyed\n") == 1U);
    CHECK(count(lifetime, "manager_destroyed\n") == 1U && count(lifetime, "library_unloaded\n") == 1U);
}

static void repeated(void)
{
    uint64_t values[4];
    for (unsigned cycle = 1; cycle <= 8U; ++cycle) {
        ams_mel_ir_track_update_request *request = NULL;
        pending_update_only(&request, cycle - 1U);
        CHECK(release_track_update());
        await_result(&request);
        probe(QUIESCE, 15000U, values, 1);
        CHECK(values[STARTED] == cycle && values[RETURNED] == cycle && values[LIVE] == 0U);
        CHECK(count(lifetime, "library_unloaded\n") == cycle);
    }
}

/* Every wave has two live graphs before either close starts. There is no
 * anchor or test-side dlopen: exactly one final provider unload per wave. */
struct close_wave {
    pthread_barrier_t ready;
    ams_mel_session *sessions[2];
};

static void wait_wave(pthread_barrier_t *barrier)
{
    const int result = pthread_barrier_wait(barrier);
    CHECK(result == 0 || result == PTHREAD_BARRIER_SERIAL_THREAD);
}

static void *close_wave_worker(void *arg)
{
    struct close_wave *wave = arg;
    wait_wave(&wave->ready);
    CALL(ams_mel_session_close, &wave->sessions[1]);
    return NULL;
}

static void concurrent_mock_unload(void)
{
    for (unsigned n = 1; n <= 16U; ++n) {
        struct close_wave wave = {0};
        pthread_t worker;
        for (unsigned i = 0; i < 2; ++i)
            CALL(ams_mel_session_open, AMS_MEL_TEST_MOCK_PROVIDER, "track-disable038-requests",
                 "", &wave.sessions[i]);
        CHECK(!pthread_barrier_init(&wave.ready, NULL, 2));
        CHECK(!pthread_create(&worker, NULL, close_wave_worker, &wave));
        wait_wave(&wave.ready);
        CALL(ams_mel_session_close, &wave.sessions[0]);
        CHECK(!pthread_join(worker, NULL));
        CHECK(!pthread_barrier_destroy(&wave.ready));
        uint64_t values[4];
        probe(QUIESCE, 15000U, values, 1);
        CHECK(values[STARTED] == 2U * n && values[RETURNED] == 2U * n);
        CHECK(count(lifetime, "control_destroyed\n") == 2U * n);
        CHECK(count(lifetime, "library_unloaded\n") == n);
    }
}

/* Binding fixtures can consume lifetime evidence and remove the containing
 * directory before an intentionally resident DSO is finalized at exit. A real
 * append failure with an existing sink must still fail the fixture. */
static void expired_lifetime_sink(void)
{
    char directory[] = "/tmp/ams-nqa008-expired-XXXXXX";
    char path[sizeof directory + sizeof "/lifetime"];
    CHECK(mkdtemp(directory));
    CHECK(snprintf(path, sizeof path, "%s/lifetime", directory) > 0);
    CHECK(!rmdir(directory));
    for (unsigned expired = 0; expired < 2; ++expired) {
        int status;
        const pid_t child = fork();
        CHECK(child >= 0);
        if (child == 0) {
            void *handle = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_LOCAL | RTLD_NOW);
            CHECK(handle);
            CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", expired ? path : "/dev/full", 1));
            exit(0); // Run the DSO's exit handler with the handle still open.
        }
        CHECK(waitpid(child, &status, 0) == child);
        if (expired) CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0);
        else CHECK(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT);
    }
}

struct waiter { uint64_t values[4]; atomic_int result; };
static void *wait_quiescent(void *argument)
{
    struct waiter *w = argument;
    w->result = ams_mel_test_unload_quiescence(QUIESCE, 15000U, w->values);
    return NULL;
}

/* Negative control for the observation itself: with the worker parked after
 * dlclose, a waiter is provably blocked and only the worker's retirement can
 * satisfy it. A probe that waited only for the provider marker, or only for
 * dlclose return, would succeed here and is rejected. */
static void early_exit_detected(void)
{
    ams_mel_ir_track_update_request *request = NULL;
    struct waiter w = {{0}, -1};
    pthread_t thread;
    uint64_t values[4];
    pending_update_only(&request, 0U);
    probe(ARM, 0U, NULL, 1);
    CHECK(release_track_update());
    probe(AWAIT_HELD, 15000U, NULL, 1);
    await_result(&request);
    CHECK(count(lifetime, "library_unloaded\n") == 1U);
    CHECK(count(unload, "provider_dlclose_returned\n") == 1U);
    CHECK(!pthread_create(&thread, NULL, wait_quiescent, &w));
    probe(AWAIT_WAITER, 15000U, NULL, 1);
    probe(SNAPSHOT, 0U, values, 1);
    CHECK(w.result == -1 && values[LIVE] == 1U); // still blocked, worker live
    probe(RELEASE, 0U, NULL, 1);
    CHECK(!pthread_join(thread, NULL));
    CHECK(w.result == 1 && w.values[LIVE] == 0U && w.values[RETIRED] == 1U);
}

/* Negative control: after the exit-time quiescence seal, a new worker unload
 * must abort rather than silently race exit(). Run in a child forked before any
 * facade use, so the parent observes the abort without inheriting threads. */
static void sealed_late_unload(void)
{
    int status = 0;
    const pid_t child = fork();
    CHECK(child >= 0);
    if (child == 0) {
        ams_mel_ir_track_update_request *late = NULL;
        /* Start deliberately new work AFTER sealing an idle process. */
        probe(SEAL, 0U, NULL, 1);
        pending_update_only(&late, 0U);
        CALL(ams_mel_ir_track_update_request_close, &late);
        CHECK(release_track_update());
        alarm(15U);
        for (;;) pause(); // the worker's unload must abort before the watchdog
    }
    CHECK(waitpid(child, &status, 0) == child);
    CHECK(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT);
    CHECK(count(unload, "provider_dlclose_started\n") == 0U); // abort precedes dlclose
}

/* Exit-ordering control (the original defect shape, made deterministic): main
 * returns while the real worker unload is parked after dlclose and BEFORE the
 * worker retires, exactly as the original tests returned on "library_unloaded".
 * A watcher releases the park only once a thread is blocked in the exit-time
 * quiescence wait. With the shared wrapper in place the child therefore exits
 * 0 and the unload log proves retirement preceded process exit. If the wrapper
 * did not wait (the original ordering), nothing would release the park and the
 * child would exit with the worker still live: the parent rejects that from the
 * missing retirement record and the child's own exit marker ordering. */
static void *release_when_waited(void *before_unload)
{
    CHECK(ams_mel_test_unload_quiescence(AWAIT_WAITER, 15000U, NULL));
    if (before_unload) CHECK(ams_mel_test_completion_boundary(TRACK, RESUME, 0U, NULL));
    else probe(RELEASE, 0U, NULL, 1);
    return NULL;
}

/* Returns 1 in the child, which must return from main without touching the
 * parent's files; 0 in the parent after verification. In the pre-unload
 * variant the worker has consumed the future but cannot release the graph
 * until the wrapper actually blocks. A started-only predicate never blocks. */
static int exit_ordering(int before_unload)
{
    int status = 0;
    const pid_t child = fork();
    CHECK(child >= 0);
    if (child == 0) {
        ams_mel_ir_track_update_request *request = NULL;
        pthread_t watcher;
        pending_update_only(&request, 0U);
        if (before_unload) {
            uint64_t values[4];
            CHECK(ams_mel_test_completion_boundary(TRACK, PARK, 0U, NULL));
            CALL(ams_mel_ir_track_update_request_close, &request);
            CHECK(release_track_update());
            CHECK(ams_mel_test_completion_boundary(TRACK, WAIT_CONSUMED, 1U, values));
            CHECK(values[0] == 1U && values[1] == 0U); // consumed, graph still owned
            probe(SNAPSHOT, 0U, values, 1);
            CHECK(!values[STARTED] && !values[RETURNED] && !values[LIVE]);
        } else {
            probe(ARM, 0U, NULL, 1);
            CHECK(release_track_update());
            probe(AWAIT_HELD, 15000U, NULL, 1);
            await_result(&request);
            CHECK(count(lifetime, "library_unloaded\n") == 1U);
        }
        CHECK(!pthread_create(&watcher, NULL, release_when_waited, before_unload ? unload : NULL));
        CHECK(!pthread_detach(watcher));
        FILE *file = fopen(unload, "a");
        CHECK(file && fputs("main_returned\n", file) >= 0 && !fclose(file));
        return 1; // into the shared wrapper, then exit()
    }
    CHECK(waitpid(child, &status, 0) == child);
    CHECK(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    /* Check after child exit so missing records cannot pass by timing. */
    FILE *file = fopen(unload, "r");
    char line[128];
    int started = 0, returned = 0, main_returned = 0, retired = 0, position = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file)) {
        ++position;
        if (!strcmp(line, "provider_dlclose_started\n")) started = position;
        if (!strcmp(line, "provider_dlclose_returned\n")) returned = position;
        if (!strcmp(line, "main_returned\n")) main_returned = position;
        if (!strcmp(line, "unloading_thread_retired\n")) retired = position;
    }
    CHECK(!fclose(file));
    CHECK(started && returned && main_returned && retired);
    CHECK(started < returned && returned < retired);
    if (before_unload) CHECK(main_returned < started);
    else CHECK(returned < main_returned && main_returned < retired);
    CHECK(count(lifetime, "library_unloaded\n") == 1U);
    return 0;
}

/* Provider-code ordering (the merge-blocking property): with the worker parked
 * immediately BEFORE its dlclose, the provider future has been consumed, the
 * provider result scope has exited and the completion graph was released; the
 * DSO is still mapped and loaded. No provider object, future or callback is
 * reachable from the worker after this point: the remaining worker code is
 * facade-owned destruction. The unload then runs to completion. */
static unsigned position_of(const char *path, const char *event)
{
    FILE *file = fopen(path, "r");
    char line[128];
    unsigned position = 0, found = 0;
    CHECK(file);
    while (fgets(line, sizeof line, file)) {
        ++position;
        if (!found && !strcmp(line, event)) found = position;
    }
    CHECK(!fclose(file));
    return found;
}

static void provider_code_retired_before_unload(void)
{
    ams_mel_ir_track_update_request *request = NULL;
    uint64_t values[4];
    pending_update_only(&request, 0U);
    probe(PRE_ARM, 0U, NULL, 1);
    CHECK(release_track_update());
    probe(PRE_AWAIT, 15000U, values, 1);
    CHECK(values[STARTED] == 1U && values[RETURNED] == 0U);
    CHECK(count(lifetime, "future_consumed_5\n") == 1U &&
          count(lifetime, "provider_result_scope_exited_5\n") == 1U &&
          count(lifetime, "completion_graph_released_5\n") == 1U);
    CHECK(count(lifetime, "track_channel_destroyed\n") == 1U &&
          count(lifetime, "channel_detached\n") == 1U);
    CHECK(!count(lifetime, "library_unloaded\n")); // DSO still loaded while parked
    CHECK(position_of(lifetime, "track_channel_destroyed\n") <
          position_of(lifetime, "manager_destroyed\n"));
    await_result(&request);
    probe(PRE_RELEASE, 0U, NULL, 1);
    probe(QUIESCE, 15000U, values, 1);
    CHECK(count(lifetime, "library_unloaded\n") == 1U);
    CHECK(position_of(lifetime, "completion_graph_released_5\n") <
          position_of(lifetime, "library_unloaded\n"));
}

int main(int argc, char **argv)
{
    CHECK(argc == 2 && ams_mel_test_main_wrapped == 1);
    int fd = mkstemp(lifetime);
    CHECK(fd >= 0 && !close(fd));
    fd = mkstemp(unload);
    CHECK(fd >= 0 && !close(fd));
    CHECK(!setenv("AMS_MEL_TEST_LIFETIME_LOG", lifetime, 1));
    CHECK(!setenv("AMS_MEL_TEST_UNLOAD_LOG", unload, 1));
    const char *which = argv[1];
    if (!strcmp(which, "worker-unload")) worker_unload();
    else if (!strcmp(which, "main-unload")) main_unload();
    else if (!strcmp(which, "retained")) retained();
    else if (!strcmp(which, "repeated")) repeated();
    else if (!strcmp(which, "concurrent-mock-unload")) concurrent_mock_unload();
    else if (!strcmp(which, "expired-lifetime-sink")) expired_lifetime_sink();
    else if (!strcmp(which, "early-exit-detected")) early_exit_detected();
    else if (!strcmp(which, "sealed-late-unload")) sealed_late_unload();
    else if (!strcmp(which, "provider-code-retired")) provider_code_retired_before_unload();
    else if (!strcmp(which, "exit-ordering") || !strcmp(which, "pending-exit")) {
        if (exit_ordering(!strcmp(which, "pending-exit"))) return 0;
    }
    else CHECK(0);
    CHECK(!unlink(lifetime) && !unlink(unload));
    return 0;
}
