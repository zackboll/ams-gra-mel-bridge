#include <ams_mel/abi.h>
#include <inttypes.h>
#include <stdio.h>

typedef ams_mel_ir_image_release_observer observer;
typedef ams_mel_ir_image_release_event_v1 event;
typedef ams_mel_status_t (*open_fn)(ams_mel_ir_stream *, size_t, observer **);
typedef ams_mel_status_t (*poll_fn)(observer *, event *, uint64_t *);
typedef ams_mel_status_t (*close_fn)(observer **);
typedef ams_mel_status_t (*return_fn)(ams_mel_ir_frame_snapshot **, uint32_t);
typedef ams_mel_status_t (*finalize_fn)(ams_mel_ir_image_checkout_lease **);
_Static_assert(_Generic(&ams_mel_ir_image_release_observer_open_v1, open_fn: 1, default: 0), "open");
_Static_assert(_Generic(&ams_mel_ir_image_release_observer_poll_v1, poll_fn: 1, default: 0), "poll");
_Static_assert(_Generic(&ams_mel_ir_image_release_observer_close_v1, close_fn: 1, default: 0), "close");
_Static_assert(_Generic(&ams_mel_ir_frame_snapshot_return_v1, return_fn: 1, default: 0), "return");
_Static_assert(_Generic(&ams_mel_ir_image_checkout_lease_finalize_v1, finalize_fn: 1, default: 0), "finalize");

int main(void)
{
    printf("%zu %zu %zu %zu %zu\n", sizeof(event), _Alignof(event),
        offsetof(event, reason), offsetof(event, attempted), offsetof(event, result));
    const uint32_t tags[] = {
        AMS_MEL_IR_IMAGE_RELEASE_OWNED_COPY, AMS_MEL_IR_IMAGE_RELEASE_SNAPSHOT_CLEANUP,
        AMS_MEL_IR_IMAGE_RELEASE_CALLBACK_REJECTED, AMS_MEL_IR_IMAGE_RELEASE_MALFORMED,
        AMS_MEL_IR_IMAGE_RELEASE_QUEUE_OVERFLOW, AMS_MEL_IR_IMAGE_RELEASE_ADMISSION_STOPPED,
        AMS_MEL_IR_IMAGE_RELEASE_QUEUE_DRAIN, AMS_MEL_IR_IMAGE_RELEASE_LEASE_FINALIZED
    };
    for (size_t i = 0; i < sizeof(tags) / sizeof(tags[0]); ++i) printf("%" PRIu32 "\n", tags[i]);
    return 0;
}
