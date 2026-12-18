#include <ams_mel/abi.h>
#include <inttypes.h>
#include <stdio.h>

typedef ams_mel_ir_release_result_v1 result;
typedef ams_mel_status_t (*checkout_close)(ams_mel_ir_image_checkout_lease **,
    result *, char *, size_t, size_t *);
typedef ams_mel_status_t (*frame_close)(ams_mel_ir_frame_snapshot **,
    result *, char *, size_t, size_t *);
_Static_assert(_Generic(&ams_mel_ir_image_checkout_lease_close_v1,
    checkout_close: 1, default: 0), "checkout release result signature");
_Static_assert(_Generic(&ams_mel_ir_frame_snapshot_close_v1,
    frame_close: 1, default: 0), "frame release result signature");

int main(void)
{
    printf("%zu %zu %zu %zu %zu %zu\n", sizeof(result), _Alignof(result),
        offsetof(result, release_kind), offsetof(result, has_provider_return),
        offsetof(result, provider_return), offsetof(result, image_cleanup));
    const uint32_t tags[] = {
        AMS_MEL_IR_RELEASE_NO_OPERATION, AMS_MEL_IR_RELEASE_SUCCEEDED,
        AMS_MEL_IR_RELEASE_REFUSED, AMS_MEL_IR_RELEASE_EXCEPTION, AMS_MEL_IR_RELEASE_UNCERTAIN,
        AMS_MEL_IR_RELEASE_CLEANUP_NOT_OBSERVED, AMS_MEL_IR_RELEASE_CLEANUP_DEFERRED,
        AMS_MEL_IR_RELEASE_CLEANUP_SUCCEEDED, AMS_MEL_IR_RELEASE_CLEANUP_FAILED
    };
    for (size_t i = 0; i < sizeof(tags) / sizeof(tags[0]); ++i)
        printf("%" PRIu32 "\n", tags[i]);
    return 0;
}
