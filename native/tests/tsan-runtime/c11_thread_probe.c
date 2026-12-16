/* NATIVE-QA-004 standalone probe: no MEL code, no provider.
 *
 * Mode "c11" creates and joins one thread with C11 thrd_create/thrd_join.
 * Mode "posix" runs the identical entry through pthread_create/pthread_join.
 * Mode "helper" runs it through native/tests/test_thread.h.
 *
 * Built with -fsanitize=thread against a runtime lacking C11 thread
 * interceptors on glibc, "c11" dies with SEGV at 0x18 in __tsan_func_entry
 * (llvm/llvm-project#199585) while "posix" and "helper" pass. A runtime with
 * llvm/llvm-project#238768 should pass all three. */
#define _POSIX_C_SOURCE 200809L
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <threads.h>

#include "../test_thread.h"

static int shared;

static int leaf(int value) { return value + 1; }

static int c11_entry(void *argument)
{
    shared = leaf(*(int *)argument);
    return 7;
}

static void *posix_entry(void *argument)
{
    shared = leaf(*(int *)argument);
    return NULL;
}

int main(int argc, char **argv)
{
    int value = 41;
    int result = 0;
    const char *mode = argc > 1 ? argv[1] : "c11";
    if (strcmp(mode, "c11") == 0) {
        thrd_t thread;
        if (thrd_create(&thread, c11_entry, &value) != thrd_success ||
            thrd_join(thread, &result) != thrd_success || result != 7)
            return 2;
    } else if (strcmp(mode, "posix") == 0) {
        pthread_t thread;
        if (pthread_create(&thread, NULL, posix_entry, &value) != 0 ||
            pthread_join(thread, NULL) != 0)
            return 2;
    } else if (strcmp(mode, "helper") == 0) {
        test_thread thread;
        if (test_thread_create(&thread, c11_entry, &value) != TEST_THREAD_SUCCESS ||
            test_thread_join(thread, &result) != TEST_THREAD_SUCCESS || result != 7)
            return 2;
    } else {
        fprintf(stderr, "usage: %s c11|posix|helper\n", argv[0]);
        return 64;
    }
    if (shared != 42) return 3;
    printf("PASS %s\n", mode);
    return 0;
}
