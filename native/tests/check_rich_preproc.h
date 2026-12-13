#pragma once

/* The remaining CandidateObjectPreProc fields for one entry: the scalars after
 * the background patch, the entry's OWN nested SensorInertialState, and the
 * normalized edge flag. Split out only to keep one function readable. */
static int check_preproc_tail(const ams_mel_ir_candidate_object_preproc_v1 *p,
                              size_t index)
{
    const double step = (double)index;
    CHECK(p->clutter == -80.375 - step);
    /* Deliberately outside the documented 0..1 range and NOT clamped. */
    CHECK(p->candidate_object_quality == 1.5 + step);
    CHECK(p->sir_delta == -90.625 - step);

    /* The PreProc's OWN nested SensorInertialState, distinct from the
     * message-level one and from the other entry's. */
    CHECK(p->inertial_state.system_time_ns ==
          INT64_C(-3344556677889900) - (int64_t)index);
    CHECK(p->inertial_state.q_xyzw.x == 0.75 + step);
    CHECK(p->inertial_state.q_xyzw.y == -0.8125 - step);
    CHECK(p->inertial_state.q_xyzw.z == 0.875 + step);
    CHECK(p->inertial_state.q_xyzw.w == -0.9375 - step);
    CHECK(p->inertial_state.q_ecef_xyzw.x == -1.0625 - step);
    CHECK(p->inertial_state.q_ecef_xyzw.y == 1.125 + step);
    CHECK(p->inertial_state.q_ecef_xyzw.z == -1.1875 - step);
    CHECK(p->inertial_state.q_ecef_xyzw.w == 1.25 + step);
    CHECK(p->inertial_state.sensor_position.x == 111111.5 + step);
    CHECK(p->inertial_state.sensor_position.y == -222222.25 - step);
    CHECK(p->inertial_state.sensor_position.z == 333333.125 + step);
    CHECK(p->inertial_state.sensor_velocity.x == -77.125 - step);
    CHECK(p->inertial_state.sensor_velocity.y == 88.25 + step);
    CHECK(p->inertial_state.sensor_velocity.z == -99.375 - step);
    CHECK(p->inertial_state.uncertainties.sensor_uncertainties ==
          0xA1B2C300U + (uint32_t)index);
    CHECK(p->inertial_state.uncertainties.platform_uncertainties ==
          0xD4E5F600U + (uint32_t)index);

    /* Boolean coverage, normalized to exactly 0 or 1. */
    CHECK(p->edge == (index == 1U ? UINT8_C(1) : UINT8_C(0)));
    CHECK(p->az_sigma == 0.03125 + step);
    CHECK(p->el_sigma == -0.015625 - step);
    CHECK(p->background_normalizer == 123.4375 + step);
    return EXIT_SUCCESS;
}

/* Exact all-field fidelity of the distinctive rich
 * CandidateObjectPreProcMessage. Every published getter of the header, of each
 * HotRegion, of the message-level SensorInertialState, and of every field of
 * each CandidateObjectPreProc -- including all nine background samples and the
 * complete nested SensorInertialState -- is asserted.
 *
 * The header reports numberOfCOs == 3 while the PreProc span holds exactly 2:
 * the pinned headers publish no invariant tying the two together, so both are
 * preserved verbatim and the span is NOT truncated to the header count. */
static int check_rich_preproc(
    const ams_mel_ir_candidate_object_preproc_message_v1 *m)
{
    size_t index;
    /* Header count and vector size are independent and both preserved. */
    CHECK(m->header.number_of_cos == 3U);
    CHECK(m->candidate_object_preprocs.size == 2U);
    CHECK(m->header.stack_frame_index == 0xC0DEU);
    /* binary32 fidelity: compared against the exact float literal. */
    CHECK(m->header.cfar == 2.7183e-6F);
    CHECK(m->header.validity_flag_bitfield == 0x5A3CU);
    CHECK(m->header.tov_utc_ns == INT64_C(-9988776655443322));

    /* Complete HotRegion vector, in published order. */
    CHECK(m->hot_regions.size == 2U);
    CHECK(m->hot_regions.data != NULL);
    CHECK(m->hot_regions.data[0].type == AMS_MEL_IR_HOT_REGION_SOLAR);
    CHECK(m->hot_regions.data[0].size == 2001U);
    CHECK(m->hot_regions.data[0].top == 2002U);
    CHECK(m->hot_regions.data[0].left == 2003U);
    CHECK(m->hot_regions.data[0].right == 2004U);
    CHECK(m->hot_regions.data[0].bottom == 2005U);
    CHECK(m->hot_regions.data[1].type == AMS_MEL_IR_HOT_REGION_MASK);
    CHECK(m->hot_regions.data[1].size == 3001U);
    CHECK(m->hot_regions.data[1].top == 3002U);
    CHECK(m->hot_regions.data[1].left == 3003U);
    CHECK(m->hot_regions.data[1].right == 3004U);
    CHECK(m->hot_regions.data[1].bottom == 3005U);

    /* Complete MESSAGE-level SensorInertialState. */
    CHECK(m->inertial_state.system_time_ns == INT64_C(-5544332211009988));
    CHECK(m->inertial_state.q_xyzw.x == 0.0625);
    CHECK(m->inertial_state.q_xyzw.y == -0.125);
    CHECK(m->inertial_state.q_xyzw.z == 0.1875);
    CHECK(m->inertial_state.q_xyzw.w == -0.25);
    CHECK(m->inertial_state.q_ecef_xyzw.x == -0.3125);
    CHECK(m->inertial_state.q_ecef_xyzw.y == 0.375);
    CHECK(m->inertial_state.q_ecef_xyzw.z == -0.4375);
    CHECK(m->inertial_state.q_ecef_xyzw.w == 0.5);
    CHECK(m->inertial_state.sensor_position.x == 7654321.5);
    CHECK(m->inertial_state.sensor_position.y == -8765432.25);
    CHECK(m->inertial_state.sensor_position.z == 9876543.125);
    CHECK(m->inertial_state.sensor_velocity.x == -44.625);
    CHECK(m->inertial_state.sensor_velocity.y == 55.75);
    CHECK(m->inertial_state.sensor_velocity.z == -66.875);
    CHECK(m->inertial_state.uncertainties.sensor_uncertainties == 0xBADF00D1U);
    CHECK(m->inertial_state.uncertainties.platform_uncertainties == 0xFEEDBEE2U);

    CHECK(m->candidate_object_preprocs.data != NULL);
    for (index = 0; index < 2U; ++index) {
        const ams_mel_ir_candidate_object_preproc_v1 *p =
            &m->candidate_object_preprocs.data[index];
        const double step = (double)index;
        size_t row, column;
        CHECK(p->system_time_ns ==
              INT64_C(-2000000000000) - (int64_t)index * INT64_C(13));
        CHECK(p->detection_category == 0x33330000U + (uint32_t)index);
        CHECK(p->sensor_index == 0x44440000U + (uint32_t)index);
        /* Row and column are far apart, so a transposition is caught. */
        CHECK(p->subpixel.row == 400.5 + step);
        CHECK(p->subpixel.column == 900.25 + step);
        CHECK(p->intensity == 5000.125 + step);
        CHECK(p->sensor_relative_unit.x == 0.4 + step);
        CHECK(p->sensor_relative_unit.y == -0.5 - step);
        CHECK(p->sensor_relative_unit.z == 0.6 + step);
        CHECK(p->signal_to_interference_ratio == 60.5 + step);
        CHECK(p->signal_to_noise_ratio == -70.75 - step);

        /* All nine background samples, checked at their exact ROW-MAJOR
         * positions, so a transposed or reordered patch cannot pass. */
        for (row = 0; row < AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE; ++row)
            for (column = 0; column < AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE;
                 ++column) {
                const int16_t ordinal = (int16_t)(row * 3U + column);
                const int16_t magnitude =
                    (int16_t)(1000 + ordinal + (int16_t)index * 100);
                const int16_t expected =
                    (ordinal % 2 == 0) ? magnitude : (int16_t)(-magnitude);
                CHECK(p->candidate_object_with_background
                          .samples[row * AMS_MEL_IR_CANDIDATE_BACKGROUND_SIDE +
                                   column] == expected);
            }
        CHECK(check_preproc_tail(p, index) == EXIT_SUCCESS);
    }
    return EXIT_SUCCESS;
}
