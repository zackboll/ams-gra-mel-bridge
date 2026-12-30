# IR contract registrations; included before shutdown wrapping.
    add_executable(test_ir_track_metadata tests/test_ir_track_metadata.c)
    target_compile_features(test_ir_track_metadata PRIVATE c_std_11)
    set_target_properties(test_ir_track_metadata PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_metadata PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_metadata PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_track_metadata mock_ir_provider)
    ams_mel_warnings(test_ir_track_metadata)
    add_test(NAME ir_track_metadata_contract COMMAND test_ir_track_metadata)

    add_executable(test_ir_track_metadata_selection tests/test_ir_track_metadata_selection.c)
    target_compile_features(test_ir_track_metadata_selection PRIVATE c_std_11)
    set_target_properties(test_ir_track_metadata_selection PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_metadata_selection PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_metadata_selection PRIVATE ams_mel::ams_mel_c
        ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_track_metadata_selection mock_ir_provider)
    ams_mel_warnings(test_ir_track_metadata_selection)
    foreach(case IN ITEMS masks refusal allocation active independence competing reentrant legacy-reentrant
            reentrant-refusal reentrant-registration-failure reentrant-exception)
        add_test(NAME ir_track_metadata_selection_${case} COMMAND test_ir_track_metadata_selection ${case})
        set_tests_properties(ir_track_metadata_selection_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_ir_track_update tests/test_ir_track_update.c)
    target_compile_features(test_ir_track_update PRIVATE c_std_11)
    set_target_properties(test_ir_track_update PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_update PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_update PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_track_update mock_ir_provider)
    ams_mel_warnings(test_ir_track_update)
    add_test(NAME ir_track_update_contract COMMAND test_ir_track_update)
    foreach(case IN ITEMS timeout-then-success synchronous-metadata parent-first-close
            request-close-is-not-cancel deferred-detach-failure post-send-allocation post-send-worker-launch)
        add_test(NAME ir_track_update_${case} COMMAND test_ir_track_update ${case})
        set_tests_properties(ir_track_update_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    set_tests_properties(ir_track_update_contract PROPERTIES TIMEOUT 30)

    add_executable(test_ir_track_system_response
        tests/test_ir_track_system_response.c)
    target_compile_features(test_ir_track_system_response PRIVATE c_std_11)
    set_target_properties(test_ir_track_system_response
        PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_system_response PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_system_response
        PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_track_system_response mock_ir_provider)
    ams_mel_warnings(test_ir_track_system_response)
    add_test(NAME ir_track_system_response_contract
        COMMAND test_ir_track_system_response)

    add_executable(test_ir_track_request_system_data
        tests/test_ir_track_request_system_data.c)
    target_compile_features(test_ir_track_request_system_data PRIVATE c_std_11)
    set_target_properties(test_ir_track_request_system_data
        PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_request_system_data PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_request_system_data
        PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_track_request_system_data mock_ir_provider)
    ams_mel_warnings(test_ir_track_request_system_data)
    add_test(NAME ir_track_request_system_data_contract
        COMMAND test_ir_track_request_system_data)
