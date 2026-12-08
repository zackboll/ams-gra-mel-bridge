#ifndef AMS_MEL_TEST_SCHEDULING_REP_MOCK_H
#define AMS_MEL_TEST_SCHEDULING_REP_MOCK_H

#include <ams_mel/abi.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Test-only provider hook. Use this function type for dlsym callers so their
 * indirect calls agree with the provider, not just with its record layout. */
typedef int mock_scheduling_rep_deliver_fn(
    const ams_mel_ir_task_executing_rep_v1 *value, unsigned mode);
mock_scheduling_rep_deliver_fn mock_scheduling_rep_deliver;

#ifdef __cplusplus
}
#endif

#endif
