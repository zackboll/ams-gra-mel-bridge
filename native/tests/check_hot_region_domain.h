#pragma once

/* NATIVE-QA-006: exact fidelity of the mock hot_region_domain() vector. It
 * carries every published HotRegionTypeEnum alternative (INVALID = 0,
 * FLARE = 1, SOLAR = 2, MASK = 3) exactly once, in declaration order. Entry i
 * has geometry 0xF000 + 0x100 * i + 1 .. + 5 for size, top, left, right and
 * bottom. Each type is compared against its exact upstream numeric value, not
 * only against the C macro, so a renumbered or reinterpreted category fails. */
static int check_hot_region_domain(const ams_mel_ir_hot_region_span_v1 *regions)
{
    static const ams_mel_ir_hot_region_type_t expected[4] = {
        AMS_MEL_IR_HOT_REGION_INVALID, AMS_MEL_IR_HOT_REGION_FLARE,
        AMS_MEL_IR_HOT_REGION_SOLAR, AMS_MEL_IR_HOT_REGION_MASK};
    uint32_t index;
    CHECK(regions->size == 4U);
    CHECK(regions->data != NULL);
    for (index = 0; index < 4U; ++index) {
        const ams_mel_ir_hot_region_v1 *region = &regions->data[index];
        const uint32_t base = 0xF000U + 0x100U * index;
        CHECK(expected[index] == index);
        CHECK(region->type == expected[index]);
        CHECK(region->size == base + 1U);
        CHECK(region->top == base + 2U);
        CHECK(region->left == base + 3U);
        CHECK(region->right == base + 4U);
        CHECK(region->bottom == base + 5U);
    }
    return EXIT_SUCCESS;
}
