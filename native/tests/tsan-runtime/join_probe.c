/* NATIVE-QA-004 standalone probe: no MEL code, no provider.
 *
 * One worker is created with pthread_create and joined successfully with
 * pthread_join, pthread_tryjoin_np or pthread_clockjoin_np (the API used by
 * the production bounded shutdown in native/src/shutdown.cpp). Against a TSan
 * runtime lacking a pthread_clockjoin_np interceptor, only "clockjoin" ends
 * with "ThreadSanitizer: thread leak" although the join returned 0
 * (fixed upstream by llvm/llvm-project#240051). */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

static void *worker(void *argument) { return argument; }

int main(int argc, char **argv)
{
    pthread_t thread;
    struct timespec limit;
    int status;
    const char *mode = argc > 1 ? argv[1] : "join";
    if (pthread_create(&thread, NULL, worker, NULL) != 0) return 2;
    if (strcmp(mode, "clockjoin") == 0) {
        if (clock_gettime(CLOCK_MONOTONIC, &limit) != 0) return 2;
        limit.tv_sec += 5;
        status = pthread_clockjoin_np(thread, NULL, CLOCK_MONOTONIC, &limit);
    } else if (strcmp(mode, "tryjoin") == 0) {
        do status = pthread_tryjoin_np(thread, NULL); while (status != 0);
    } else if (strcmp(mode, "join") == 0) {
        status = pthread_join(thread, NULL);
    } else {
        fprintf(stderr, "usage: %s join|tryjoin|clockjoin\n", argv[0]);
        return 64;
    }
    printf("%s status=%d\n", mode, status);
    return status == 0 ? 0 : 2;
}
