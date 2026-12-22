#ifndef AMS_MEL_TEST_MOCK_RETIREMENT_H
#define AMS_MEL_TEST_MOCK_RETIREMENT_H

#include <dlfcn.h>
#include <string.h>

enum mock_producer_kind {
    MOCK_C2_MODE_PRODUCER, MOCK_NAVIGATION_PRODUCER, MOCK_IMAGE_PRODUCER,
    MOCK_INSTRUMENTATION_PRODUCER, MOCK_TRACK_RESPONSE_PRODUCER,
    MOCK_PRODUCER_KIND_COUNT
};

/* Use only after the scenario proved permanent retention. NOLOAD checks
 * residency rather than making a missing provider appear resident. */
#ifndef __cplusplus
static inline int mock_retire_producer(enum mock_producer_kind kind)
{
    void *pin = dlopen(AMS_MEL_TEST_MOCK_PROVIDER, RTLD_NOW | RTLD_NOLOAD);
    if (!pin) return 0;
    void *symbol = dlsym(pin, "mock_retire_producer");
    int (*retire)(unsigned) = NULL;
    memcpy(&retire, &symbol, sizeof retire);
    const int result = retire && retire(kind);
    return dlclose(pin) == 0 && result;
}
#endif

#endif
