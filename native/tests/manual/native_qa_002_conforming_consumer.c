/* NATIVE-QA-002 conforming-consumer probe: public ABI only, no test hooks,
 * linked against the PRODUCTION facade (test exports absent).
 * Documented contract followed exactly: the request survives Instrumentation
 * and Session Close (abi.h), Wait returns its terminal result, the request is
 * closed, and main returns. The mock provider completes the future from its own
 * thread ("instr-delayed"), as a real provider would. */
#define _POSIX_C_SOURCE 200809L
#include <ams_mel/abi.h>
#include <sched.h>
#include <stdio.h>
#define CALL(fn, ...) do { if (fn(__VA_ARGS__, NULL, 0, NULL) != AMS_MEL_OK) { fprintf(stderr, "%s failed\n", #fn); return 2; } } while (0)
int main(int argc, char **argv)
{
    ams_mel_session *session = NULL; ams_mel_ir_instrumentation *channel = NULL;
    ams_mel_ir_instrumentation_request *request = NULL;
    ams_mel_ir_instrumentation_config_v1 config = {0};
    const ams_mel_ir_instrumentation_level_command_v1 command = {7U, AMS_MEL_IR_PRIORITY_DEBUG};
    ams_mel_ir_instrumentation_result_v1 result;
    if (argc < 2 || argc > 4) return 2;
    config.channel_type = AMS_MEL_IR_CHANNEL_INSTRUMENTATION;
    CALL(ams_mel_session_open, argv[1], "instr-delayed", "", &session);
    CALL(ams_mel_ir_instrumentation_open, session, &config, &channel);
    CALL(ams_mel_ir_instrumentation_enable, channel);
    CALL(ams_mel_ir_instrumentation_submit_level, channel, &command, &request);
    CALL(ams_mel_ir_instrumentation_close, &channel);
    CALL(ams_mel_session_close, &session);
    if (argc == 3) {
        /* Documented zero-timeout polling (abi.h: "A zero timeout polls"). */
        ams_mel_status_t status;
        while ((status = ams_mel_ir_instrumentation_request_wait(request, 0U, &result, NULL, 0, NULL)) ==
               AMS_MEL_TIMEOUT) sched_yield();
        if (status != AMS_MEL_OK) return 2;
    } else if (argc == 4) {
        /* Documented abandonment: request Close is not cancellation. */
    } else CALL(ams_mel_ir_instrumentation_request_wait, request, 10000U, &result);
    CALL(ams_mel_ir_instrumentation_request_close, &request);
    return 0;
}
