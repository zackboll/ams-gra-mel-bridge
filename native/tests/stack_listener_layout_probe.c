#include <ams_mel/abi.h>
#include <stddef.h>
#include <stdio.h>

int main(void)
{
    typedef ams_mel_ir_stack_header_v1 S;
    printf("%zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu %zu\n",
           sizeof(S), _Alignof(S), offsetof(S, capability_id), offsetof(S, activity_id),
           offsetof(S, stack_id), offsetof(S, packed_pixels_size), offsetof(S, width),
           offsetof(S, height), offsetof(S, dead_pixel_mask), offsetof(S, platform_id),
           offsetof(S, stack_depth), offsetof(S, txa_fom), offsetof(S, bit_depth),
           offsetof(S, pixel_depth));
    return 0;
}
