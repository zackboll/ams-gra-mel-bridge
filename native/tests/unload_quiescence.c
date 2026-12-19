#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* NATIVE-QA-002. Linked into every native contract-test executable with
 * -Wl,--wrap=main: crt1's reference to main resolves to __wrap_main, which runs
 * the test unchanged and then, before returning into exit(), drains completion
 * tasks, provider dlclose calls and unloading threads' TLS milestones. The
 * latter are not joins. Test submitters must have stopped before main returns.
 *
 * Why: the provider-recorded "library_unloaded" marker is written from a static
 * destructor inside dlclose. When the final Session reference is released by a
 * detached completion worker, a test that returns from main on that marker runs
 * __run_exit_handlers concurrently with the worker's __cxa_finalize, which can
 * then walk a freed exit-function block (observed as SEGV in __cxa_finalize).
 * A test failure path that calls exit() directly is unaffected; it already fails.
 *
 * The wait is bounded and fails the test rather than hiding a stuck unload.
 * Permanently rooted objects are not completion tasks. */
extern int ams_mel_test_unload_quiescence(unsigned, unsigned, uint64_t *);
/* Called exactly as crt1 calls main (int, char **); every test main is either
 * that signature or (void), which the platform ABI calls identically. */
extern int __real_main(int, char **);
int ams_mel_test_main_wrapped = 0;

/* NATIVE-QA-007: the milestones above are not joins. After proving them,
 * establish the production fence (ams_mel_shutdown) so completion workers are
 * actually retired before exit. Deliberately retained provider graphs keep
 * their existing documented behavior: the fence reports loader retention and
 * those workers are neither joined nor hidden. Any other non-success is a
 * retirement failure and fails the test. Shutdown is irreversible; main has
 * already returned, so no test can observe the sealed admission. */
static int retire_completion_workers(void)
{
    char diagnostic[160];
    ams_mel_status_t result = ams_mel_shutdown(0U, diagnostic, sizeof diagnostic, NULL);
    if (result == AMS_MEL_TIMEOUT && !strstr(diagnostic, "loader references"))
        result = ams_mel_shutdown(30000U, diagnostic, sizeof diagnostic, NULL);
    if (result == AMS_MEL_OK) return 1;
    if (result == AMS_MEL_TIMEOUT && strstr(diagnostic, "loader references")) {
        /* Visible, not concealed: retained workers are not joined. */
        fprintf(stderr, "NATIVE-QA-007: shutdown fence not established at exit "
                        "(retained provider graph): %s\n", diagnostic);
        return 1;
    }
    fprintf(stderr, "completion workers not retired at exit: status=%d %s\n", (int)result, diagnostic);
    return 0;
}

int __wrap_main(int argc, char **argv)
{
    uint64_t values[5] = {0};
    ams_mel_test_main_wrapped = 1;
    const int status = __real_main(argc, argv);
    if (!ams_mel_test_unload_quiescence(10U, 30000U, values)) {
        fprintf(stderr,
                "provider unload not quiescent at exit: started=%llu returned=%llu "
                "live=%llu retired=%llu completions=%llu\n",
                (unsigned long long)values[0], (unsigned long long)values[1],
                (unsigned long long)values[2], (unsigned long long)values[3],
                (unsigned long long)values[4]);
        /* Do not run exit handlers concurrently with a stuck worker. */
        _Exit(status ? status : 70);
    }
    if (!retire_completion_workers()) _Exit(status ? status : 71);
    return status;
}
