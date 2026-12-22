#include <ams_mel/abi.h>
#include <inttypes.h>
#include <stdio.h>

int main(void)
{
    typedef ams_mel_ir_stacked_release_event_v1 E;
    printf("%zu %zu %zu %zu %zu\n", sizeof(E), _Alignof(E), offsetof(E, reason),
           offsetof(E, attempted), offsetof(E, result));
    const uint32_t reasons[] = {
        AMS_MEL_IR_STACKED_RELEASE_HEADER_ACCEPTED, AMS_MEL_IR_STACKED_RELEASE_HEADER_COPY_REJECTED,
        AMS_MEL_IR_STACKED_RELEASE_HEADER_QUEUE_FULL, AMS_MEL_IR_STACKED_RELEASE_INACTIVE_OR_MISMATCHED,
        AMS_MEL_IR_STACKED_RELEASE_NULL_BUFFER, AMS_MEL_IR_STACKED_RELEASE_DEFERRED,
        AMS_MEL_IR_STACKED_RELEASE_UNSAFE_ADMISSION, AMS_MEL_IR_STACKED_RELEASE_HEADER_NOT_PUBLISHED
    };
    for (size_t i = 0; i < sizeof reasons / sizeof reasons[0]; ++i)
        printf("%" PRIu32 "\n", reasons[i]);
    return 0;
}
