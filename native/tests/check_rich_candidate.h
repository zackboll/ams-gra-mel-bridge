#pragma once

/* Exact all-field fidelity of the distinctive rich CandidateObjectMessage.
 * Every published getter of the header, of each HotRegion, of the
 * SensorInertialState, and of each exposed CandidateObject is asserted, and the
 * exposed prefix length is asserted to be exactly numberOfCOs. */
static int check_rich_candidate(const ams_mel_ir_candidate_object_message_v1 *m)
{
    size_t index;
    CHECK(m->header.number_of_cos == 3U);
    CHECK(m->header.stack_frame_index == 0xBEEFU);
    /* binary32 fidelity: compared against the exact float literal, so any
     * widening to double and back would be visible. */
    CHECK(m->header.cfar == 1.5309e-7F);
    CHECK(m->header.validity_flag_bitfield == 0xA5C3U);
    CHECK(m->header.tov_utc_ns == INT64_C(-4433221100998877));

    /* Complete HotRegion vector, in published order. */
    CHECK(m->hot_regions.size == 3U);
    CHECK(m->hot_regions.data != NULL);
    CHECK(m->hot_regions.data[0].type == AMS_MEL_IR_HOT_REGION_FLARE);
    CHECK(m->hot_regions.data[0].size == 1111U);
    CHECK(m->hot_regions.data[0].top == 2222U);
    CHECK(m->hot_regions.data[0].left == 3333U);
    CHECK(m->hot_regions.data[0].right == 4444U);
    CHECK(m->hot_regions.data[0].bottom == 5555U);
    CHECK(m->hot_regions.data[1].type == AMS_MEL_IR_HOT_REGION_SOLAR);
    CHECK(m->hot_regions.data[1].size == 6666U);
    CHECK(m->hot_regions.data[1].top == 7777U);
    CHECK(m->hot_regions.data[1].left == 8888U);
    CHECK(m->hot_regions.data[1].right == 9999U);
    CHECK(m->hot_regions.data[1].bottom == 10111U);
    CHECK(m->hot_regions.data[2].type == AMS_MEL_IR_HOT_REGION_MASK);
    CHECK(m->hot_regions.data[2].size == 12222U);
    CHECK(m->hot_regions.data[2].top == 13333U);
    CHECK(m->hot_regions.data[2].left == 14444U);
    CHECK(m->hot_regions.data[2].right == 15555U);
    CHECK(m->hot_regions.data[2].bottom == 16666U);

    /* Complete SensorInertialState through the canonical shared record. */
    CHECK(m->inertial_state.system_time_ns == INT64_C(-1122334455667788));
    CHECK(m->inertial_state.q_xyzw.x == 0.125);
    CHECK(m->inertial_state.q_xyzw.y == -0.25);
    CHECK(m->inertial_state.q_xyzw.z == 0.375);
    CHECK(m->inertial_state.q_xyzw.w == -0.5);
    CHECK(m->inertial_state.q_ecef_xyzw.x == -0.625);
    CHECK(m->inertial_state.q_ecef_xyzw.y == 0.75);
    CHECK(m->inertial_state.q_ecef_xyzw.z == -0.875);
    CHECK(m->inertial_state.q_ecef_xyzw.w == 1.125);
    CHECK(m->inertial_state.sensor_position.x == 1234567.25);
    CHECK(m->inertial_state.sensor_position.y == -2345678.5);
    CHECK(m->inertial_state.sensor_position.z == 3456789.75);
    CHECK(m->inertial_state.sensor_velocity.x == -11.125);
    CHECK(m->inertial_state.sensor_velocity.y == 22.25);
    CHECK(m->inertial_state.sensor_velocity.z == -33.375);
    CHECK(m->inertial_state.uncertainties.sensor_uncertainties == 0xC0FFEE01U);
    CHECK(m->inertial_state.uncertainties.platform_uncertainties == 0xDEADBE02U);

    /* Exactly the meaningful prefix is exposed: 3, not the 900 storage
     * slots. The sentinel in slot 3 is therefore unreachable. */
    CHECK(m->candidate_objects.size == 3U);
    CHECK(m->candidate_objects.data != NULL);
    for (index = 0; index < 3U; ++index) {
        const ams_mel_ir_candidate_object_v1 *object =
            &m->candidate_objects.data[index];
        CHECK(object->system_time_ns ==
              INT64_C(-1000000000000) - (int64_t)index * INT64_C(7));
        CHECK(object->detection_category == 0x11110000U + (uint32_t)index);
        CHECK(object->sensor_index == 0x22220000U + (uint32_t)index);
        CHECK(object->subpixel.row == 100.5 + (double)index);
        CHECK(object->subpixel.column == 200.25 + (double)index);
        CHECK(object->intensity == 3000.125 + (double)index);
        CHECK(object->sensor_relative_unit.x == 0.1 + (double)index);
        CHECK(object->sensor_relative_unit.y == -0.2 - (double)index);
        CHECK(object->sensor_relative_unit.z == 0.3 + (double)index);
        CHECK(object->signal_to_interference_ratio == 40.5 + (double)index);
        CHECK(object->signal_to_noise_ratio == -50.75 - (double)index);
        /* No exposed entry may be the sentinel that lives in slot 3. */
        CHECK(object->detection_category != 0xFFFFFFFFU);
        CHECK(object->intensity != -77777.5);
    }
    return EXIT_SUCCESS;
}
