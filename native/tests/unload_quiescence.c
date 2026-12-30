#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include "unload_quiescence.h"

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
extern ams_mel_status_t ams_mel_test_shutdown_retained(uint32_t, char *, size_t, size_t *);
/* Called exactly as crt1 calls main (int, char **); every test main is either
 * that signature or (void), which the platform ABI calls identically. */
extern int __real_main(int, char **);
int ams_mel_test_main_wrapped = 0;
static const char *internal_retention_scenario;

void ams_mel_test_expect_retained_provider(const char *scenario)
{
    internal_retention_scenario = scenario;
}

/* The test registry sets this only for scenarios that deliberately retain
 * a graph. The diagnostic can confirm an outstanding loader obligation,
 * but cannot say whether it was intentional. */
static int retire_completion_workers(void)
{
    const char *expected = internal_retention_scenario ? internal_retention_scenario :
        getenv("AMS_MEL_TEST_EXPECT_RETAINED_PROVIDER");
    if (expected && !*expected) expected = NULL;
    char diagnostic[160] = {0};
    ams_mel_status_t result = ams_mel_shutdown(0U, diagnostic, sizeof diagnostic, NULL);
    /* The unload probe and the initial poll do not prove retirement. Give
     * ordinary tests the full bounded fence. A declared retention scenario
     * can stop waiting for libraries, but not for ordinary completion workers. */
    const char outstanding[] = "provider loader references are still outstanding (possibly retained)";
    const char intentionally_pending[] = "provider loader references and deliberately pending test workers remain";
    if (result == AMS_MEL_TIMEOUT) {
        result = expected
            ? ams_mel_test_shutdown_retained(30000U, diagnostic, sizeof diagnostic, NULL)
            : ams_mel_shutdown(30000U, diagnostic, sizeof diagnostic, NULL);
    }
    if (result == AMS_MEL_OK && !expected) return 1;
    if (result == AMS_MEL_TIMEOUT && expected &&
        (!strcmp(diagnostic, outstanding) || !strcmp(diagnostic, intentionally_pending))) {
        fprintf(stderr, "NATIVE-QA-007: shutdown fence not established at exit "
                        "(expected retained provider: %s): %s\n", expected, diagnostic);
        return 1;
    }
    fprintf(stderr, "NATIVE-QA-007: unexpected shutdown outcome at exit: status=%d %s%s%s\n",
            (int)result, diagnostic, expected ? "; expected retained provider: " : "",
            expected ? expected : "");
    return 0;
}

int __wrap_main(int argc, char **argv)
{
    uint64_t values[5] = {0};
    ams_mel_test_main_wrapped = 1;
    const int status = __real_main(argc, argv);
    /* Let a test-owned graph finish unloading during the production wait.
     * Sealing before the wait would reject a legitimate late dlclose. */
    if (!ams_mel_test_unload_quiescence(1U, 30000U, values)) {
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
    if (!ams_mel_test_unload_quiescence(10U, 0U, NULL)) {
        fputs("provider unload did not stay quiescent through shutdown\n", stderr);
        _Exit(status ? status : 70);
    }
    return status;
}
