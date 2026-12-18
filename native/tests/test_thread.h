/* NATIVE-QA-004: test-only thread helper for native C contract tests.
 *
 * glibc implements C11 thrd_create/thrd_join by calling its internal pthread
 * entry points directly. The installed ThreadSanitizer runtimes (GCC 14.2
 * libtsan2 and LLVM compiler-rt 19.1.7, also 22.1.8) intercept only the public
 * pthread symbols, so a C11 thread never receives a TSan ThreadState and its
 * first instrumented function entry dereferences a null state pointer
 * (SEGV at 0x18 in __tsan_func_entry). See llvm/llvm-project#199585 and the
 * standalone probes in native/tests/tsan-runtime/.
 *
 * This helper runs the same int (*)(void *) entry functions through the public
 * pthread_create/pthread_join API, which every sanitizer runtime intercepts.
 * Semantics preserved from C11: one thread per successful create, the entry's
 * int result is returned by join, and every create must be joined exactly once.
 * No production code uses this header. */
#ifndef AMS_MEL_TEST_THREAD_H
#define AMS_MEL_TEST_THREAD_H

#include <pthread.h>
#include <stdlib.h>

enum { TEST_THREAD_SUCCESS = 0, TEST_THREAD_ERROR = 1, TEST_THREAD_NOMEM = 2 };

typedef int (*test_thread_entry)(void *);
typedef pthread_t test_thread;

struct test_thread_start {
    test_thread_entry entry;
    void *argument;
    int result;
};

static inline void *test_thread_trampoline(void *raw)
{
    struct test_thread_start *start = (struct test_thread_start *)raw;
    start->result = start->entry(start->argument);
    /* Ownership of the start record passes to the joining thread. */
    return start;
}

static inline int test_thread_create(test_thread *thread, test_thread_entry entry,
                                     void *argument)
{
    struct test_thread_start *start;
    if (!thread || !entry) return TEST_THREAD_ERROR;
    start = (struct test_thread_start *)malloc(sizeof *start);
    if (!start) return TEST_THREAD_NOMEM;
    start->entry = entry;
    start->argument = argument;
    start->result = 0;
    if (pthread_create(thread, NULL, test_thread_trampoline, start) != 0) {
        free(start);
        return TEST_THREAD_ERROR;
    }
    return TEST_THREAD_SUCCESS;
}

static inline int test_thread_join(test_thread thread, int *result)
{
    void *raw = NULL;
    struct test_thread_start *start;
    if (pthread_join(thread, &raw) != 0 || !raw) return TEST_THREAD_ERROR;
    start = (struct test_thread_start *)raw;
    if (result) *result = start->result;
    free(start);
    return TEST_THREAD_SUCCESS;
}

#endif
