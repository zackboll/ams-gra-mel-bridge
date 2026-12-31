# Exact CTest names, not executable-wide defaults or diagnostic patterns.
# Compound contracts listed here exercise at least one permanent retention
# branch as part of their existing serial test body.
function(ams_mel_expect_retained_provider reason)
    foreach(scenario IN LISTS ARGN)
        if(NOT TEST "${scenario}")
            message(FATAL_ERROR "Unknown retained-provider scenario: ${scenario}")
        endif()
        get_property(labels TEST "${scenario}" PROPERTY LABELS)
        if("retained-provider" IN_LIST labels)
            message(FATAL_ERROR "Duplicate retained-provider scenario: ${scenario}")
        endif()
        set_property(TEST "${scenario}" APPEND PROPERTY LABELS retained-provider)
        set_property(TEST "${scenario}" APPEND PROPERTY ENVIRONMENT
            "AMS_MEL_TEST_EXPECT_RETAINED_PROVIDER=${scenario}: ${reason}")
    endforeach()
endfunction()

set(retained_submissions
    c2_submission_0 ir_c2_system_response_post_send ir_calibration_configuration_post_send
    ir_calibration_status_post_send ir_camera_command_c2_post_send
    ir_camera_command_image_post_send ir_camera_protect_post_send ir_erase_post_send)
foreach(family IN ITEMS 1 3 4 5 6)
    list(APPEND retained_submissions admission_retention_${family})
endforeach()

foreach(prefix IN LISTS retained_submissions)
    ams_mel_expect_retained_provider("injected post-send failure retains the future and graph"
        ${prefix}_allocation ${prefix}_worker-launch)
endforeach()

ams_mel_expect_retained_provider("uncertain or refused detach retains channel and provider"
    c2_comms_registration_close-detach c2_comms_registration_close-detach-fail
    c2_comms_registration_close-detach-refuse c2_comms_registration_close-detach-throw
    c2_comms_registration_close-detach-unknown-throw
    c2_metadata_selection_reentry-detach-fail
    c2_finish_exception_1 c2_finish_exception_2
    channel_disable_acquisition_deferred-detach
    channel_disable_instrumentation_comms-deferred-detach channel_disable_instrumentation_deferred-detach
    channel_disable_scheduling_pending-failed-detach
    channel_disable_track_comms-deferred-detach channel_disable_track_deferred-detach
    common_health_deferred-detach-fail common_health_finish-exception common_image-finish
    common_instrumentation_detach common_instrumentation_finish common_track_detach common_track_finish
    comms_metadata_scheduling_scheduling-deferred-detach
    ir_c2_detach_result_ticket-fail ir_c2_system_response_finish_failure
    ir_calibration_configuration_finish_failure ir_calibration_status_finish_failure
    ir_camera_command_c2_finish_failure ir_camera_command_image_finish_failure
    ir_camera_protect_finish_failure ir_erase_finish_failure
    ir_health_detach_result_deferred-throw ir_health_detach_result_refusal ir_health_detach_result_uncertain
    ir_scheduling_execute_task_ack_pending-detach-fail
    ir_scheduling_detach_result_refusal ir_scheduling_detach_result_deferred-throw
    ir_scheduling_detach_result_uncertain ir_scheduling_detach_result_uncertain-early
    ir_track_detach_result_deferred-refusal ir_track_detach_result_deferred-throw
    ir_track_metadata_selection_reentrant-refusal
    ir_track_detach_result_uncertain ir_track_detach_result_uncertain-early
    ir_image_detach_result_lease-refuse ir_image_detach_result_request-refuse
    ir_scheduling_foundation_open-detach-fail ir_scheduling_foundation_open-exception-detach-fail
    ir_scheduling_prioritized_detach-fail ir_scheduling_scan_detach-fail ir_scheduling_stare_detach-fail
    ir_scheduling_task_executing_pending-detach-fail ir_scheduling_track_detach-fail
    ir_stacked_foundation_deferred-detach-fail ir_stacked_foundation_open-detach-fail
    ir_stacked_foundation_open-exception-detach-fail ir_stacked_foundation_ticket-fail)

ams_mel_expect_retained_provider("deferred Instrumentation detach refused or threw after consuming the owner"
    ir_instrumentation_detach_result_refusal ir_instrumentation_detach_result_deferred-throw)
ams_mel_expect_retained_provider("injected Instrumentation claim bookkeeping failure retains the graph before or after Close"
    ir_instrumentation_detach_result_uncertain ir_instrumentation_detach_result_uncertain-early)

ams_mel_expect_retained_provider("failed registered-buffer cleanup or uncertain release retains storage and provider"
    channel_buffer_registration_acquisition_disable-failed channel_buffer_registration_acquisition_enable-failed
    channel_buffer_registration_acquisition_pixel-release-fail channel_buffer_registration_acquisition_pixel-release-throw
    channel_buffer_registration_image_callback-fail
    channel_buffer_registration_instrumentation_disable-failed channel_buffer_registration_instrumentation_enable-failed
    channel_buffer_registration_scheduling_disable-failed channel_buffer_registration_scheduling_enable-failed
    channel_buffer_registration_track_disable-failed channel_buffer_registration_track_enable-failed
    image_checkout_drain-fail image_checkout_drain-provider-fail image_checkout_fail image_checkout_hold-exhaustion
    image_checkout_not-supported image_checkout_result-refusal image_checkout_result-throw
    image_checkout_result-uncertain image_checkout_result-unknown image_checkout_throw
    ir_buffer_foundation ir_frame_release_result ir_stack_listener__fail ir_stack_listener__throw
    ir_stack_automatic_release_max ir_stack_automatic_release_refusal ir_stack_automatic_release_throw
    ir_stack_automatic_release_deferred ir_stack_automatic_release_unsafe
    ir_stack_interop_refusal ir_stack_interop_throw
    ir_image_detach_result_lease-uncertain ir_image_detach_result_post-drain
    ir_image_stop_result_uncertain
    ir_image_automatic_release_unknown ir_image_automatic_release_throw
    ir_image_automatic_release_unattempted ir_image_automatic_release_malformed image_checkout_automatic-refusal
    ir_stream_contract ir_unpacked_release-fail ir_unpacked_release-throw)

ams_mel_expect_retained_provider("compound contract exercises permanent request or detach failure retention"
    ir_instrumentation_contract ir_navigation_contract
    ir_track_foundation_contract ir_track_system_response_contract)

ams_mel_expect_retained_provider("throwing RF shutdown or post-send failure leaves a retained graph"
    rf-admin rf-c2-lifecycle rf-data-shutdown-throw rf-data-shutdown-throw-unknown
    rf-va-request
    rf-product-rx-deferred-shutdown-throw rf-product-rx-worker-shutdown-throw)

ams_mel_expect_retained_provider("RF callbacks require process-lifetime provider residency"
    rf-job-binary-modulations rf-job-endpoint-map rf-job-event-extension rf-job-interval-event-controls
    rf-job-interval-lf-commands rf-job-interval-spatial rf-job-interval-status rf-job-modulations
    rf-job-product-stream-params rf-job-pulse-detection rf-job-tx-controls rf-job-tx-events
    rf-va-notifications-c2:va-notify-copy rf-va-notifications-c2:va-notify-max
    rf-va-notifications-c2:va-notify-reference rf-va-notifications-c2:va-notify-remove-callback
    rf-va-notifications-c2:va-notify-sync rf-va-notifications-c2:va-notify-zero
    rf-va-notifications-job-lifetime rf-va-notifications-preparation rf-va-notifications-races
    rf-va-notifications-removal-errors rf-va-notifications-stored-throw
    rf-product-rx-association-close rf-product-rx-associations rf-product-rx-concurrent
    rf-product-rx-direct rf-product-rx-extra-large rf-product-rx-extra-large-pages
    rf-product-rx-fail-closed rf-product-rx-i8 rf-product-rx-i8-creation rf-product-rx-invalid
    rf-product-rx-large rf-product-rx-malformed rf-product-rx-medium rf-product-rx-multiple-endpoints
    rf-product-rx-queue-full rf-product-rx-receive rf-product-rx-stabilization
    rf-product-rx-stabilization-close rf-product-rx-vita)

# The following exact subcases run with each listed protocol/format. The
# unclaimed, format-mismatch and creation-without-callback cases stay strict.
foreach(prefix IN ITEMS rf-product-rx rf-product-rx-vita rf-product-rx-medium rf-product-rx-large
        rf-product-rx-extra-large rf-product-rx-direct8 rf-product-rx-direct16 rf-product-rx-i8)
    ams_mel_expect_retained_provider("RF ProductRx callback residency"
        ${prefix}-late-copy ${prefix}-late-reference ${prefix}-late-move ${prefix}-mid-callback-close
        ${prefix}-pending-parent-first ${prefix}-receive-close ${prefix}-registration-throw-active
        ${prefix}-registration-throw-after ${prefix}-registration-throw-before ${prefix}-saturation)
    ams_mel_expect_retained_provider("RF ProductRx valid future deliberately never drained"
        ${prefix}-never-ready ${prefix}-worker-launch-failure)
    if(NOT prefix STREQUAL "rf-product-rx-i8")
        ams_mel_expect_retained_provider("RF ProductRx callback residency"
            ${prefix}-parent-first ${prefix}-sync-callback)
    endif()
endforeach()
foreach(prefix IN ITEMS rf-product-rx rf-product-rx-vita rf-product-rx-medium rf-product-rx-large
        rf-product-rx-extra-large)
    ams_mel_expect_retained_provider("RF ProductRx claimed endpoint registers callback" ${prefix}-claim-unique)
endforeach()

ams_mel_expect_retained_provider("wrapper fixture deliberately leaves a real Session live"
    shutdown_wrapper_expected shutdown_wrapper_expected-status)
# These deliberate mismatches exercise the same explicit scenario registry;
# their subprocesses must reject a hard error or an unexpectedly clean fence.
ams_mel_expect_retained_provider("negative control supplies an expectation the fixture cannot satisfy"
    shutdown_wrapper_error shutdown_wrapper_error-status shutdown_wrapper_missing-retention
    shutdown_wrapper_unfinished)

# Prevent a caller's environment from opting ordinary CTest cases out.
get_property(ams_mel_registered_tests DIRECTORY PROPERTY TESTS)
foreach(scenario IN LISTS ams_mel_registered_tests)
    get_property(labels TEST "${scenario}" PROPERTY LABELS)
    if(NOT "retained-provider" IN_LIST labels)
        set_property(TEST "${scenario}" APPEND PROPERTY ENVIRONMENT
            "AMS_MEL_TEST_EXPECT_RETAINED_PROVIDER=")
    endif()
    # Explicit fixture deadlines must leave room for both bounded exit waits.
    # The focused wrapper fixture has its own bounded subprocess expectations.
    get_property(timeout TEST "${scenario}" PROPERTY TIMEOUT)
    if(timeout AND NOT scenario MATCHES "^shutdown_wrapper_")
        math(EXPR timeout "${timeout} + 60")
        set_property(TEST "${scenario}" PROPERTY TIMEOUT "${timeout}")
    endif()
endforeach()
