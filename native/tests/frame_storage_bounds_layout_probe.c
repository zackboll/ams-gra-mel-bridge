#include <ams_mel/abi.h>
#include <stddef.h>
#include <stdio.h>

int main(void)
{
    printf("%zu %zu %zu %zu %zu %zu %zu\n",
           sizeof(ams_mel_ir_frame_storage_bounds_v1), _Alignof(ams_mel_ir_frame_storage_bounds_v1),
           offsetof(ams_mel_ir_frame_storage_bounds_v1, allocation_bytes),
           offsetof(ams_mel_ir_frame_storage_bounds_v1, buffer_capacity_bytes),
           offsetof(ams_mel_ir_frame_storage_bounds_v1, buffer_offset_bytes),
           offsetof(ams_mel_ir_frame_storage_bounds_v1, image_offset_bytes),
           offsetof(ams_mel_ir_frame_storage_bounds_v1, image_bytes));
    return 0;
}
