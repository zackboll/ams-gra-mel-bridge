cmake_minimum_required(VERSION 3.20)
project(ams_mel_c VERSION 0.1.0 LANGUAGES C CXX)

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
find_package(Threads REQUIRED)

option(AMS_MEL_BUILD_TESTS "Build native facade and mock-provider tests" OFF)
option(AMS_MEL_BUILD_SHUTDOWN_REGRESSION "Test shutdown against the uninstrumented facade" OFF)
set(AMS_MEL_TEST_SANITIZER "" CACHE STRING "Native qualification sanitizer (address, undefined, address,undefined, or thread)")
if(AMS_MEL_TEST_SANITIZER)
    if(NOT (AMS_MEL_BUILD_TESTS OR AMS_MEL_BUILD_SHUTDOWN_REGRESSION)
       OR NOT CMAKE_SYSTEM_NAME STREQUAL "Linux"
       OR NOT CMAKE_C_COMPILER_ID STREQUAL CMAKE_CXX_COMPILER_ID
       OR NOT CMAKE_CXX_COMPILER_ID MATCHES "^(GNU|Clang)$"
       OR NOT AMS_MEL_TEST_SANITIZER MATCHES "^(address|undefined|address,undefined|thread)$")
        message(FATAL_ERROR "AMS_MEL_TEST_SANITIZER requires Linux, matching GCC or Clang drivers, a supported sanitizer and enabled qualification tests")
    endif()
    add_compile_options("-fsanitize=${AMS_MEL_TEST_SANITIZER}"
        -fno-omit-frame-pointer -fno-sanitize-recover=all)
    add_link_options("-fsanitize=${AMS_MEL_TEST_SANITIZER}")
    if(CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
        # C11 test mains also load instrumented C++ DSOs. Use the C++ driver
        # at link time only so it pulls in the C++ sanitizer support.
        add_link_options("$<$<LINK_LANGUAGE:C>:--driver-mode=g++>")
    endif()
endif()
# Scripts use this marker to reset build trees created before runtime-path
# sanitization was introduced.
set(AMS_MEL_SANITIZED_BUILD_ENVIRONMENT ON CACHE BOOL
    "Native build was configured without caller LD_RUN_PATH" FORCE)

add_library(ams_mel_c SHARED src/abi.cpp src/provider.cpp src/ir_stream.cpp src/ir_image.cpp src/ir_image_odm.cpp src/ir_image_los_quaternion.cpp src/ir_los3d.cpp src/ir_lf_status.cpp src/ir_nuc.cpp src/ir_camera_command.cpp src/ir_camera_protect.cpp src/ir_erase.cpp src/ir_c2_system_response.cpp src/system_track_data.cpp src/ir_calibration_configuration.cpp
    src/ir_calibration_status.cpp
    src/channel_comms_metadata.cpp src/ir_channel.cpp src/ir_c2.cpp src/common_channel_requests.cpp src/ir_health.cpp src/ir_navigation.cpp
    src/ir_instrumentation.cpp src/ir_track.cpp src/ir_scheduling.cpp src/ir_stacked.cpp src/ir_buffer.cpp
    src/ir_scheduling_execute_task_ack.cpp src/ir_scheduling_task_executing.cpp
    src/ir_scheduling_schedule_created.cpp
    src/ir_scheduling_update_track_list.cpp
    src/ir_scheduling_task_events.cpp
    src/ir_scheduling_scan_performance.cpp
    src/completion_probe.cpp
    src/unload_probe.cpp
    src/shutdown.cpp
    src/rf_data.cpp src/rf_product_rx.cpp src/rf_admin.cpp src/rf_c2.cpp src/rf_virtual_aperture.cpp
    src/rf_job.cpp src/rf_job_interval_status.cpp src/rf_va_status.cpp)
add_library(ams_mel::ams_mel_c ALIAS ams_mel_c)
target_compile_features(ams_mel_c PRIVATE cxx_std_20)
target_compile_definitions(ams_mel_c PRIVATE AMS_MEL_BUILDING_LIBRARY)
target_include_directories(ams_mel_c PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
    PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/vendor/common-mel/include
    ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ir-mel/include
    ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-math/include)
target_include_directories(ams_mel_c SYSTEM PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/vendor/boost-1.83.0)
# Task 033B: the pinned, byte-identical Task 033A RF DataMEL declaration
# closure (RF MEL + the AMS VITA headers it reaches). SYSTEM because pinned
# TxPowerModeData.h trips Clang -Wignored-qualifiers; first-party sources keep
# the project warnings. Only RF adapter sources
# include RF headers.
target_include_directories(ams_mel_c SYSTEM PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/vendor/rf-mel/include
    ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-vita/include)
target_link_libraries(ams_mel_c PRIVATE ${CMAKE_DL_LIBS} Threads::Threads)
if(UNIX AND NOT APPLE)
    set(ams_mel_export_map "${CMAKE_CURRENT_SOURCE_DIR}/src/exports.map")
    if(AMS_MEL_BUILD_TESTS)
        # Observation/rescue hooks are private to the contract-test facade.
        # Never extend the production export map or installed C headers.
        file(READ "${ams_mel_export_map}" ams_mel_test_exports)
        string(REPLACE "    global:" "    global:\n        ams_mel_test_comms_metadata_probe;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        # NATIVE-QA-005: C2 MetadataState lifetime observation.
        string(REPLACE "    global:" "    global:\n        ams_mel_test_c2_metadata_states;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_schedule_created_probe;\n        ams_mel_test_update_track_list_probe;\n        ams_mel_test_task_events_probe;\n        ams_mel_test_scan_performance_probe;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_va_signal_hold;\n        ams_mel_test_va_signal_waiters;\n        ams_mel_test_va_signal_preset;\n        ams_mel_test_va_signal_last;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_rf_status_hold;\n        ams_mel_test_rf_status_waiters;\n        ams_mel_test_rf_status_preset;\n        ams_mel_test_rf_status_last;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_instrumentation_callbacks;\n        ams_mel_test_track_callbacks;\n        ams_mel_test_instrumentation_observer_from;\n        ams_mel_test_instrumentation_observer_requests;\n        ams_mel_test_instrumentation_observer_close;\n        ams_mel_test_track_observer_from;\n        ams_mel_test_track_observer_requests;\n        ams_mel_test_track_observer_close;\n        ams_mel_test_stacked_requests;\n        ams_mel_test_stacked_observer_from;\n        ams_mel_test_stacked_observer_state;\n        ams_mel_test_stacked_observer_close;\n        ams_mel_test_scheduling_requests;\n        ams_mel_test_scheduling_observer_from;\n        ams_mel_test_scheduling_observer_state;\n        ams_mel_test_scheduling_observer_close;\n        ams_mel_test_scheduling_execute_task_ack_probe;\n        ams_mel_test_scheduling_task_executing_probe;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_health_callbacks;\n        ams_mel_test_health_requests;\n        ams_mel_test_health_metadata_public_owners;\n        ams_mel_test_admission;\n        ams_mel_test_c2_requests;\n        ams_mel_test_calibration_callback;\n        ams_mel_test_calibration_status_callback;\n        ams_mel_test_image_odm_probe;\n        ams_mel_test_image_los_quaternion_probe;\n        ams_mel_test_navigation_requests;\n        ams_mel_test_instrumentation_requests;\n        ams_mel_test_track_requests;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_common_from_instrumentation;\n        ams_mel_test_common_from_track;\n        ams_mel_test_common_from_health;\n        ams_mel_test_common_from_c2;\n        ams_mel_test_common_from_stream;\n        ams_mel_test_common_send_keepalive;\n        ams_mel_test_common_submit_comms_test;\n        ams_mel_test_common_close;\n        ams_mel_test_c2_submission;\n        ams_mel_test_completion_snapshot;\n        ams_mel_test_completion_wait;\n        ams_mel_test_completion_owner;\n        ams_mel_test_completion_boundary;\n        ams_mel_test_completion_owner_notify;\n        ams_mel_test_unload_quiescence;\n        ams_mel_test_lost_cleanup_inspect;\n        ams_mel_test_lost_cleanup_rescue;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_rf_rx_observer_from;\n        ams_mel_test_rf_rx_observer_from_last_registration;\n        ams_mel_test_rf_rx_observe;\n        ams_mel_test_rf_rx_waiters;\n        ams_mel_test_rf_rx_drain_waiters;\n        ams_mel_test_rf_rx_preset_counters;\n        ams_mel_test_rf_rx_observer_close;\n        ams_mel_test_rf_rx_failpoint;\n        ams_mel_test_rf_rx_negative_control;\n        ams_mel_test_rf_rx_hold_next;\n        ams_mel_test_rf_rx_permanent_registrations;\n        ams_mel_test_rf_rx_corrupt_view;\n        ams_mel_test_rf_rx_events_closed;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        string(REPLACE "    global:" "    global:\n        ams_mel_test_lf_status_probe;\n        ams_mel_test_los3d_probe;\n        ams_mel_test_sample_preparation;"
            ams_mel_test_exports "${ams_mel_test_exports}")
        set(ams_mel_export_map "${CMAKE_CURRENT_BINARY_DIR}/test-exports.map")
        file(WRITE "${ams_mel_export_map}" "${ams_mel_test_exports}")
    endif()
    target_link_options(ams_mel_c PRIVATE
        "LINKER:--version-script=${ams_mel_export_map}")
    set_property(TARGET ams_mel_c APPEND PROPERTY LINK_DEPENDS "${ams_mel_export_map}")
endif()
set_target_properties(ams_mel_c PROPERTIES
    CXX_EXTENSIONS OFF
    CXX_VISIBILITY_PRESET hidden
    VISIBILITY_INLINES_HIDDEN YES
    POSITION_INDEPENDENT_CODE ON
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/lib"
    ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/lib"
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/bin"
    VERSION ${PROJECT_VERSION}
    SOVERSION 0)
# The external GPR import names this directory; GPR never compiles this library.
file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/obj")

function(ams_mel_warnings target)
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4 /WX)
    else()
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -Werror)
    endif()
endfunction()
ams_mel_warnings(ams_mel_c)

if(AMS_MEL_BUILD_SHUTDOWN_REGRESSION)
    if(AMS_MEL_BUILD_TESTS)
        message(FATAL_ERROR "Shutdown regression requires AMS_MEL_BUILD_TESTS=OFF")
    endif()
    set(AMS_MEL_SHUTDOWN_IR_MOCK "" CACHE FILEPATH "Path to the separately built IR mock")
    set(AMS_MEL_SHUTDOWN_RF_MOCK "" CACHE FILEPATH "Path to the separately built RF mock")
    if(NOT EXISTS "${AMS_MEL_SHUTDOWN_IR_MOCK}" OR NOT EXISTS "${AMS_MEL_SHUTDOWN_RF_MOCK}")
        message(FATAL_ERROR "Shutdown regression requires separate IR and RF mock DSOs")
    endif()
    enable_testing()
    add_executable(test_production_shutdown tests/manual/native_qa_003_shutdown.c)
    target_compile_features(test_production_shutdown PRIVATE c_std_11)
    set_target_properties(test_production_shutdown PROPERTIES C_EXTENSIONS OFF ENABLE_EXPORTS ON)
    target_link_libraries(test_production_shutdown PRIVATE ams_mel::ams_mel_c Threads::Threads ${CMAKE_DL_LIBS})
    ams_mel_warnings(test_production_shutdown)
    foreach(case IN ITEMS poll ready pending unscheduled unload retirement retained retained-detach
            multi image reentry image-buffer image-buffer-retained unpacked unpacked-retained float32-lease
            los3d-image-reentry los3d-image-refusal los3d-stacked-reentry los3d-stacked-refusal lf-reentry lf-refusal
            workers workers-concurrent repeated)
        add_test(NAME production_shutdown_${case} COMMAND test_production_shutdown
            "${AMS_MEL_SHUTDOWN_IR_MOCK}" "${AMS_MEL_SHUTDOWN_RF_MOCK}" ${case})
        set_tests_properties(production_shutdown_${case} PROPERTIES TIMEOUT 25)
    endforeach()
endif()

if(AMS_MEL_BUILD_TESTS)
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    enable_testing()
    target_compile_definitions(ams_mel_c PRIVATE AMS_MEL_ENABLE_TEST_FAILPOINTS)
    add_library(mock_ir_provider SHARED tests/mock_provider.cpp)
    target_compile_features(mock_ir_provider PRIVATE cxx_std_20)
    target_include_directories(mock_ir_provider PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/common-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ir-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-math/include)
    # The mock provider derives from TrackChannel, whose published declaration
    # closure includes Boost. Only the vendored pinned Boost is visible.
    target_include_directories(mock_ir_provider SYSTEM PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/boost-1.83.0)
    set_target_properties(mock_ir_provider PROPERTIES
        CXX_EXTENSIONS OFF CXX_VISIBILITY_PRESET hidden
        LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/test-providers")
    if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
        target_compile_options(mock_ir_provider PRIVATE -fno-gnu-unique)
    endif()
    ams_mel_warnings(mock_ir_provider)

    add_library(missing_symbol_ir_provider SHARED
        tests/missing_symbol_provider.cpp)
    target_compile_features(missing_symbol_ir_provider PRIVATE cxx_std_20)
    target_include_directories(missing_symbol_ir_provider PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/common-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ir-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-math/include)
    set_target_properties(missing_symbol_ir_provider PROPERTIES
        CXX_EXTENSIONS OFF CXX_VISIBILITY_PRESET hidden
        LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/test-providers")
    if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
        target_compile_options(missing_symbol_ir_provider PRIVATE -fno-gnu-unique)
    endif()
    ams_mel_warnings(missing_symbol_ir_provider)

    add_executable(test_c_abi tests/test_c_abi.c)
    target_compile_features(test_c_abi PRIVATE c_std_11)
    set_target_properties(test_c_abi PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_c_abi PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_c_abi)

    # Declaration-only probe: TrackChannel's published closure includes
    # TrackDataUpdate declarations, but this target implements no Track API.
    add_library(track_header_compile_probe OBJECT tests/track_header_compile_probe.cpp)
    target_compile_features(track_header_compile_probe PRIVATE cxx_std_20)
    target_include_directories(track_header_compile_probe PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/common-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ir-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-math/include)
    target_include_directories(track_header_compile_probe SYSTEM PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/boost-1.83.0)
    set_target_properties(track_header_compile_probe PROPERTIES CXX_EXTENSIONS OFF)
    ams_mel_warnings(track_header_compile_probe)
    # IRMEL-ADA-011 declaration-only probe: the pinned SchedulingChannel.h
    # closure (20 headers newly vendored byte-identically) compiles as first-
    # party code with the project warnings. It implements no Scheduling API.
    add_library(scheduling_header_compile_probe OBJECT
        tests/scheduling_header_compile_probe.cpp)
    target_compile_features(scheduling_header_compile_probe PRIVATE cxx_std_20)
    target_include_directories(scheduling_header_compile_probe PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/common-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ir-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-math/include)
    set_target_properties(scheduling_header_compile_probe PROPERTIES CXX_EXTENSIONS OFF)
    ams_mel_warnings(scheduling_header_compile_probe)
    add_custom_target(check_track_header_boost_closure ALL
        COMMAND ${CMAKE_COMMAND} -E env PYTHONDONTWRITEBYTECODE=1
            ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/scripts/check_track_boost_closure.py
            --compiler ${CMAKE_CXX_COMPILER}
            --source ${CMAKE_CURRENT_SOURCE_DIR}/tests/track_header_compile_probe.cpp
            --boost-root ${CMAKE_CURRENT_SOURCE_DIR}/vendor/boost-1.83.0
            --include ${CMAKE_CURRENT_SOURCE_DIR}/vendor/boost-1.83.0
            --include ${CMAKE_CURRENT_SOURCE_DIR}/vendor/common-mel/include
            --include ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ir-mel/include
            --include ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-math/include
        DEPENDS track_header_compile_probe
        VERBATIM)

    # Task 033A declaration-only probe: the pinned RF MEL DataMEL/RFMFAInfo
    # declaration closure. It implements no RF API and links into nothing.
    # Upstream RF headers stay byte-identical, so every vendored root is a
    # SYSTEM include (pinned TxPowerModeData.h trips Clang -Wignored-qualifiers);
    # the first-party probe itself still compiles with the project warnings.
    set(ams_mel_rf_data_vendor_roots
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/rf-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/common-mel/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-math/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/ams-vita/include
        ${CMAKE_CURRENT_SOURCE_DIR}/vendor/boost-1.83.0)
    add_library(rf_data_header_compile_probe OBJECT tests/rf_data_header_compile_probe.cpp)
    target_compile_features(rf_data_header_compile_probe PRIVATE cxx_std_20)
    target_include_directories(rf_data_header_compile_probe SYSTEM PRIVATE
        ${ams_mel_rf_data_vendor_roots})
    set_target_properties(rf_data_header_compile_probe PROPERTIES CXX_EXTENSIONS OFF)
    ams_mel_warnings(rf_data_header_compile_probe)
    set(ams_mel_rf_data_isystem_args)
    foreach(root IN LISTS ams_mel_rf_data_vendor_roots)
        list(APPEND ams_mel_rf_data_isystem_args --isystem ${root})
    endforeach()
    add_custom_target(check_rf_data_header_closure ALL
        COMMAND ${CMAKE_COMMAND} -E env PYTHONDONTWRITEBYTECODE=1
            ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/scripts/check_rf_data_closure.py
            --compiler ${CMAKE_CXX_COMPILER}
            --source ${CMAKE_CURRENT_SOURCE_DIR}/tests/rf_data_header_compile_probe.cpp
            --vendor-root ${CMAKE_CURRENT_SOURCE_DIR}/vendor
            ${ams_mel_rf_data_isystem_args}
            --expect rfmel --expect mel --expect math --expect boost --expect vita
        DEPENDS rf_data_header_compile_probe
        VERBATIM)

    # Task 033C declaration-only probe: the pinned RF MEL ProductRxEndpoint
    # receive contract (DataMEL.h + ProductRxEndpoint.h). It implements no RF
    # API, links into nothing, and uses the same SYSTEM vendor roots. The 033A
    # check above is unchanged; this distinct check additionally pins the exact
    # measured RF header set.
    add_library(rf_product_rx_header_compile_probe OBJECT
        tests/rf_product_rx_header_compile_probe.cpp)
    target_compile_features(rf_product_rx_header_compile_probe PRIVATE cxx_std_20)
    target_include_directories(rf_product_rx_header_compile_probe SYSTEM PRIVATE
        ${ams_mel_rf_data_vendor_roots})
    set_target_properties(rf_product_rx_header_compile_probe PROPERTIES CXX_EXTENSIONS OFF)
    ams_mel_warnings(rf_product_rx_header_compile_probe)
    add_executable(test_rf_product_rx_v4_layout tests/product_rx_v4_layout_probe.c)
    target_compile_features(test_rf_product_rx_v4_layout PRIVATE c_std_11)
    target_link_libraries(test_rf_product_rx_v4_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_rf_product_rx_v4_layout)
    add_test(NAME rf-product-rx-v4-layout COMMAND test_rf_product_rx_v4_layout)
    add_executable(test_rf_product_rx_v5_layout tests/product_rx_v5_layout_probe.c)
    target_compile_features(test_rf_product_rx_v5_layout PRIVATE c_std_11)
    target_link_libraries(test_rf_product_rx_v5_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_rf_product_rx_v5_layout)
    add_test(NAME rf-product-rx-v5-layout COMMAND test_rf_product_rx_v5_layout)
    add_executable(test_rf_product_rx_v6_layout tests/product_rx_v6_layout_probe.c)
    target_compile_features(test_rf_product_rx_v6_layout PRIVATE c_std_11)
    target_link_libraries(test_rf_product_rx_v6_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_rf_product_rx_v6_layout)
    add_executable(test_rf_product_rx_v8_layout tests/product_rx_v8_layout_probe.c)
    target_compile_features(test_rf_product_rx_v8_layout PRIVATE c_std_11)
    target_link_libraries(test_rf_product_rx_v8_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_rf_product_rx_v8_layout)
    add_test(NAME rf-product-rx-v8-layout COMMAND test_rf_product_rx_v8_layout)
    add_executable(test_rf_product_rx_v9_layout tests/product_rx_v9_layout_probe.c)
    target_compile_features(test_rf_product_rx_v9_layout PRIVATE c_std_11)
    target_link_libraries(test_rf_product_rx_v9_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_rf_product_rx_v9_layout)
    add_test(NAME rf-product-rx-v9-layout COMMAND test_rf_product_rx_v9_layout)
    add_test(NAME rf-product-rx-stabilization-close COMMAND test_rf_product_rx stabilization-close)
    add_test(NAME rf-product-rx-stabilization COMMAND test_rf_product_rx stabilization)

    add_test(NAME rf-product-rx-association-close COMMAND test_rf_product_rx association-close)
    add_test(NAME rf-product-rx-associations COMMAND test_rf_product_rx associations)
    add_executable(test_rf_product_rx_v7_layout tests/product_rx_v7_layout_probe.c)
    target_compile_features(test_rf_product_rx_v7_layout PRIVATE c_std_11)
    target_link_libraries(test_rf_product_rx_v7_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_rf_product_rx_v7_layout)
    add_test(NAME rf-product-rx-v7-layout COMMAND test_rf_product_rx_v7_layout)
    add_test(NAME rf-product-rx-v6-layout COMMAND test_rf_product_rx_v6_layout)
    add_executable(test_rf_product_rx_i8_headers tests/rf_product_rx_i8_contract_probe.cpp)
    target_compile_features(test_rf_product_rx_i8_headers PRIVATE cxx_std_20)
    target_include_directories(test_rf_product_rx_i8_headers SYSTEM PRIVATE
        ${ams_mel_rf_data_vendor_roots})
    set_target_properties(test_rf_product_rx_i8_headers PROPERTIES CXX_EXTENSIONS OFF)
    ams_mel_warnings(test_rf_product_rx_i8_headers)
    add_test(NAME rf-product-rx-i8-headers COMMAND test_rf_product_rx_i8_headers)
    add_executable(test_rf_product_rx_direct_headers tests/rf_product_rx_direct_contract_probe.cpp)
    target_compile_features(test_rf_product_rx_direct_headers PRIVATE cxx_std_20)
    target_include_directories(test_rf_product_rx_direct_headers SYSTEM PRIVATE
        ${ams_mel_rf_data_vendor_roots})
    set_target_properties(test_rf_product_rx_direct_headers PROPERTIES CXX_EXTENSIONS OFF)
    ams_mel_warnings(test_rf_product_rx_direct_headers)
    add_test(NAME rf-product-rx-direct-headers COMMAND test_rf_product_rx_direct_headers)
    add_custom_target(check_rf_product_rx_header_closure ALL
        COMMAND ${CMAKE_COMMAND} -E env PYTHONDONTWRITEBYTECODE=1
            ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/scripts/check_rf_product_rx_closure.py
            --compiler ${CMAKE_CXX_COMPILER}
            --source ${CMAKE_CURRENT_SOURCE_DIR}/tests/rf_product_rx_header_compile_probe.cpp
            --vendor-root ${CMAKE_CURRENT_SOURCE_DIR}/vendor
            ${ams_mel_rf_data_isystem_args}
        DEPENDS rf_product_rx_header_compile_probe
        VERBATIM)
    # Task 034B1/034B2A: distinct published Admin/C2/VA/JobDetail roots. Keep the earlier
    # Data and ProductRx closure gates unchanged.
    add_library(rf_admin_c2_header_compile_probe OBJECT
        tests/rf_admin_c2_header_compile_probe.cpp)
    target_compile_features(rf_admin_c2_header_compile_probe PRIVATE cxx_std_20)
    target_include_directories(rf_admin_c2_header_compile_probe SYSTEM PRIVATE
        ${ams_mel_rf_data_vendor_roots})
    set_target_properties(rf_admin_c2_header_compile_probe PROPERTIES CXX_EXTENSIONS OFF)
    ams_mel_warnings(rf_admin_c2_header_compile_probe)
    add_custom_target(check_rf_admin_c2_header_closure ALL
        COMMAND ${CMAKE_COMMAND} -E env PYTHONDONTWRITEBYTECODE=1
            ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/scripts/check_rf_admin_c2_closure.py
            --compiler ${CMAKE_CXX_COMPILER}
            --source ${CMAKE_CURRENT_SOURCE_DIR}/tests/rf_admin_c2_header_compile_probe.cpp
            --vendor-root ${CMAKE_CURRENT_SOURCE_DIR}/vendor
            ${ams_mel_rf_data_isystem_args}
        DEPENDS rf_admin_c2_header_compile_probe
        VERBATIM)
    add_executable(test_rf_interval_headers tests/test_rf_interval_headers.cpp)
    target_compile_features(test_rf_interval_headers PRIVATE cxx_std_20)
    target_include_directories(test_rf_interval_headers SYSTEM PRIVATE ${ams_mel_rf_data_vendor_roots})
    ams_mel_warnings(test_rf_interval_headers)
    add_test(NAME rf-interval-pinned-headers COMMAND test_rf_interval_headers)
    add_test(NAME c_abi COMMAND test_c_abi)

    # Task 033B: dedicated mock RF provider (createDataMEL + TEST-only
    # observations) and a loadable RF-shaped DSO without createDataMEL. Both
    # use the pinned 033A closure; neither shares code with the IR mock.
    foreach(rf_provider IN ITEMS mock_rf_provider missing_symbol_rf_provider)
        add_library(${rf_provider} SHARED tests/${rf_provider}.cpp)
        target_compile_features(${rf_provider} PRIVATE cxx_std_20)
        target_include_directories(${rf_provider} SYSTEM PRIVATE
            ${ams_mel_rf_data_vendor_roots})
        set_target_properties(${rf_provider} PROPERTIES
            CXX_EXTENSIONS OFF CXX_VISIBILITY_PRESET hidden
            LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/test-providers")
        if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
            target_compile_options(${rf_provider} PRIVATE -fno-gnu-unique)
        endif()
        ams_mel_warnings(${rf_provider})
    endforeach()

    add_executable(test_rf_physical tests/test_rf_physical.c)
    target_compile_features(test_rf_physical PRIVATE c_std_11)
    set_target_properties(test_rf_physical PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_physical PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_physical PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_physical mock_rf_provider)
    ams_mel_warnings(test_rf_physical)
    add_test(NAME rf-physical COMMAND test_rf_physical)

    add_executable(test_rf_tx_power tests/test_rf_tx_power.c)
    target_compile_features(test_rf_tx_power PRIVATE c_std_11)
    set_target_properties(test_rf_tx_power PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_tx_power PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_tx_power PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_tx_power mock_rf_provider)
    ams_mel_warnings(test_rf_tx_power)
    add_test(NAME rf-tx-power COMMAND test_rf_tx_power)

    add_executable(test_rf_data tests/test_rf_data.c)
    target_compile_features(test_rf_data PRIVATE c_std_11)
    set_target_properties(test_rf_data PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_data PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>"
        AMS_MEL_TEST_MISSING_SYMBOL_RF_PROVIDER="$<TARGET_FILE:missing_symbol_rf_provider>")
    target_link_libraries(test_rf_data PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_data mock_rf_provider missing_symbol_rf_provider)
    ams_mel_warnings(test_rf_data)
    add_executable(test_rf_admin tests/test_rf_admin.c)
    target_compile_features(test_rf_admin PRIVATE c_std_11)
    set_target_properties(test_rf_admin PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_admin PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>"
        AMS_MEL_TEST_MISSING_SYMBOL_RF_PROVIDER="$<TARGET_FILE:missing_symbol_rf_provider>")
    target_link_libraries(test_rf_admin PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_admin mock_rf_provider missing_symbol_rf_provider)
    ams_mel_warnings(test_rf_admin)
    add_test(NAME rf-admin COMMAND test_rf_admin)
    add_executable(test_rf_c2 tests/test_rf_c2.c)
    target_compile_features(test_rf_c2 PRIVATE c_std_11)
    set_target_properties(test_rf_c2 PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_c2 PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>"
        AMS_MEL_TEST_MISSING_SYMBOL_RF_PROVIDER="$<TARGET_FILE:missing_symbol_rf_provider>")
    target_link_libraries(test_rf_c2 PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_c2 mock_rf_provider missing_symbol_rf_provider)
    ams_mel_warnings(test_rf_c2)
    add_test(NAME rf-c2-lifecycle COMMAND test_rf_c2)
    add_executable(test_rf_provider_version tests/test_rf_provider_version.c)
    target_compile_features(test_rf_provider_version PRIVATE c_std_11)
    set_target_properties(test_rf_provider_version PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_provider_version PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_provider_version PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_rf_provider_version mock_rf_provider)
    ams_mel_warnings(test_rf_provider_version)
    add_test(NAME rf-provider-version COMMAND test_rf_provider_version)
    add_executable(test_rf_va tests/test_rf_va.c)
    target_compile_features(test_rf_va PRIVATE c_std_11)
    set_target_properties(test_rf_va PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_va PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_va PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_va mock_rf_provider)
    ams_mel_warnings(test_rf_va)
    add_test(NAME rf-va-request COMMAND test_rf_va)
    add_executable(test_rf_va_queries tests/test_rf_va_queries.c)
    target_compile_features(test_rf_va_queries PRIVATE c_std_11)
    set_target_properties(test_rf_va_queries PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_va_queries PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_va_queries PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_va_queries mock_rf_provider)
    ams_mel_warnings(test_rf_va_queries)
    add_test(NAME rf-va-live-queries COMMAND test_rf_va_queries)
    add_executable(test_rf_local_functions tests/test_rf_local_functions.c)
    target_compile_features(test_rf_local_functions PRIVATE c_std_11)
    set_target_properties(test_rf_local_functions PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_local_functions PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_local_functions PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_local_functions mock_rf_provider)
    ams_mel_warnings(test_rf_local_functions)
    add_test(NAME rf-va-local-functions COMMAND test_rf_local_functions)

    add_executable(test_rf_transmit_power tests/test_rf_transmit_power.c)
    target_compile_features(test_rf_transmit_power PRIVATE c_std_11)
    set_target_properties(test_rf_transmit_power PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_transmit_power PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_transmit_power PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_transmit_power mock_rf_provider)
    ams_mel_warnings(test_rf_transmit_power)
    add_test(NAME rf-va-transmit-power COMMAND test_rf_transmit_power)
    set_tests_properties(rf-va-local-functions PROPERTIES TIMEOUT 30)
    add_executable(test_rf_element_groups tests/test_rf_element_groups.c)
    add_executable(test_rf_data_pipes tests/test_rf_data_pipes.c)
    target_compile_features(test_rf_data_pipes PRIVATE c_std_11)
    set_target_properties(test_rf_data_pipes PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_data_pipes PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_data_pipes PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_data_pipes mock_rf_provider)
    ams_mel_warnings(test_rf_data_pipes)
    add_test(NAME rf-va-data-pipes COMMAND test_rf_data_pipes)
    set_tests_properties(rf-va-data-pipes PROPERTIES TIMEOUT 30)
    target_compile_features(test_rf_element_groups PRIVATE c_std_11)
    set_target_properties(test_rf_element_groups PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_element_groups PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_element_groups PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_element_groups mock_rf_provider)
    ams_mel_warnings(test_rf_element_groups)
    add_test(NAME rf-element-group-snapshots COMMAND test_rf_element_groups)
    set_tests_properties(rf-element-group-snapshots PROPERTIES TIMEOUT 60)
    set_tests_properties(rf-va-live-queries PROPERTIES TIMEOUT 30)
    add_executable(test_rf_va_notifications tests/test_rf_va_notifications.c)
    target_compile_features(test_rf_va_notifications PRIVATE c_std_11)
    set_target_properties(test_rf_va_notifications PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_va_notifications PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_va_notifications PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_rf_va_notifications mock_rf_provider)
    ams_mel_warnings(test_rf_va_notifications)
    foreach(case IN ITEMS c2:va-notify-zero c2:va-notify-max c2:va-notify-copy
            c2:va-notify-reference c2:va-notify-sync c2:va-notify-remove-callback
            preparation stored-throw removal-errors races job-lifetime)
        add_test(NAME rf-va-notifications-${case} COMMAND test_rf_va_notifications ${case})
        set_tests_properties(rf-va-notifications-${case} PROPERTIES TIMEOUT 25)
    endforeach()
    add_executable(test_rf_job tests/test_rf_job.c)
    target_compile_features(test_rf_job PRIVATE c_std_11)
    set_target_properties(test_rf_job PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job mock_rf_provider)
    ams_mel_warnings(test_rf_job)
    add_test(NAME rf-job-request COMMAND test_rf_job)
    add_executable(test_rf_job_v2 tests/test_rf_job_v2.c)
    target_compile_features(test_rf_job_v2 PRIVATE c_std_11)
    set_target_properties(test_rf_job_v2 PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_v2 PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_v2 PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_v2 mock_rf_provider)
    ams_mel_warnings(test_rf_job_v2)
    add_test(NAME rf-job-request-v2 COMMAND test_rf_job_v2)
    set_tests_properties(rf-job-request-v2 PROPERTIES TIMEOUT 30)
    add_executable(test_rf_job_pointing tests/test_rf_job_pointing.c)
    target_compile_features(test_rf_job_pointing PRIVATE c_std_11)
    set_target_properties(test_rf_job_pointing PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_pointing PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_pointing PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_pointing mock_rf_provider)
    ams_mel_warnings(test_rf_job_pointing)
    add_test(NAME rf-job-pointing COMMAND test_rf_job_pointing)
    set_tests_properties(rf-job-pointing PROPERTIES TIMEOUT 30)
    add_executable(test_rf_job_tx_groups tests/test_rf_job_tx_groups.c)
    target_compile_features(test_rf_job_tx_groups PRIVATE c_std_11)
    set_target_properties(test_rf_job_tx_groups PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_tx_groups PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_tx_groups PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_tx_groups mock_rf_provider)
    ams_mel_warnings(test_rf_job_tx_groups)
    add_test(NAME rf-job-tx-groups COMMAND test_rf_job_tx_groups)
    set_tests_properties(rf-job-tx-groups PROPERTIES TIMEOUT 30)
    add_executable(test_rf_job_interval_spatial tests/test_rf_job_interval_spatial.c)
    target_compile_features(test_rf_job_interval_spatial PRIVATE c_std_11)
    set_target_properties(test_rf_job_interval_spatial PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_interval_spatial PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_interval_spatial PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_interval_spatial mock_rf_provider)
    ams_mel_warnings(test_rf_job_interval_spatial)
    add_test(NAME rf-job-interval-spatial COMMAND test_rf_job_interval_spatial)
    set_tests_properties(rf-job-interval-spatial PROPERTIES TIMEOUT 30)
    add_executable(test_rf_job_interval_event_controls tests/test_rf_job_interval_event_controls.c)
    target_compile_features(test_rf_job_interval_event_controls PRIVATE c_std_11)
    set_target_properties(test_rf_job_interval_event_controls PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_interval_event_controls PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_interval_event_controls PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_interval_event_controls mock_rf_provider)
    ams_mel_warnings(test_rf_job_interval_event_controls)
    add_test(NAME rf-job-interval-event-controls COMMAND test_rf_job_interval_event_controls)
    add_executable(test_rf_job_pulse_detection tests/test_rf_job_pulse_detection.c)
    target_compile_features(test_rf_job_pulse_detection PRIVATE c_std_11)
    set_target_properties(test_rf_job_pulse_detection PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_pulse_detection PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_pulse_detection PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_pulse_detection mock_rf_provider)
    ams_mel_warnings(test_rf_job_pulse_detection)
    add_test(NAME rf-job-pulse-detection COMMAND test_rf_job_pulse_detection)
    add_executable(test_rf_job_interval_lf_commands tests/test_rf_job_interval_lf_commands.c)
    target_compile_features(test_rf_job_interval_lf_commands PRIVATE c_std_11)
    set_target_properties(test_rf_job_interval_lf_commands PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_interval_lf_commands PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_interval_lf_commands PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_interval_lf_commands mock_rf_provider)
    ams_mel_warnings(test_rf_job_interval_lf_commands)
    add_test(NAME rf-job-interval-lf-commands COMMAND test_rf_job_interval_lf_commands)
    add_executable(test_rf_job_product_stream_params tests/test_rf_job_product_stream_params.c)
    target_compile_features(test_rf_job_product_stream_params PRIVATE c_std_11)
    set_target_properties(test_rf_job_product_stream_params PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_product_stream_params PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_product_stream_params PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_product_stream_params mock_rf_provider)
    ams_mel_warnings(test_rf_job_product_stream_params)
    add_test(NAME rf-job-product-stream-params COMMAND test_rf_job_product_stream_params)
    add_executable(test_rf_job_endpoint_map tests/test_rf_job_endpoint_map.c)
    target_compile_features(test_rf_job_endpoint_map PRIVATE c_std_11)
    set_target_properties(test_rf_job_endpoint_map PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_endpoint_map PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_endpoint_map PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_endpoint_map mock_rf_provider)
    ams_mel_warnings(test_rf_job_endpoint_map)
    add_test(NAME rf-job-endpoint-map COMMAND test_rf_job_endpoint_map)
    add_executable(test_rf_job_tx_events tests/test_rf_job_tx_events.c)
    target_compile_features(test_rf_job_tx_events PRIVATE c_std_11)
    set_target_properties(test_rf_job_tx_events PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_tx_events PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_tx_events PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_tx_events mock_rf_provider)
    ams_mel_warnings(test_rf_job_tx_events)
    add_test(NAME rf-job-tx-events COMMAND test_rf_job_tx_events)
    add_executable(test_rf_job_tx_controls tests/test_rf_job_tx_controls.c)
    target_compile_features(test_rf_job_tx_controls PRIVATE c_std_11)
    set_target_properties(test_rf_job_tx_controls PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_tx_controls PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_tx_controls PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_tx_controls mock_rf_provider)
    ams_mel_warnings(test_rf_job_tx_controls)
    add_test(NAME rf-job-tx-controls COMMAND test_rf_job_tx_controls)
    add_executable(test_rf_job_modulations tests/test_rf_job_modulations.c)
    target_compile_features(test_rf_job_modulations PRIVATE c_std_11)
    set_target_properties(test_rf_job_modulations PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_modulations PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_modulations PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_modulations mock_rf_provider)
    ams_mel_warnings(test_rf_job_modulations)
    add_test(NAME rf-job-modulations COMMAND test_rf_job_modulations)
    add_executable(test_rf_job_binary_modulations tests/test_rf_job_binary_modulations.c)
    target_compile_features(test_rf_job_binary_modulations PRIVATE c_std_11)
    set_target_properties(test_rf_job_binary_modulations PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_binary_modulations PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_binary_modulations PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_binary_modulations mock_rf_provider)
    ams_mel_warnings(test_rf_job_binary_modulations)
    add_test(NAME rf-job-binary-modulations COMMAND test_rf_job_binary_modulations)
    add_executable(test_binary_modulations_headers tests/binary_modulations_header_probe.cpp)
    target_compile_features(test_binary_modulations_headers PRIVATE cxx_std_20)
    target_include_directories(test_binary_modulations_headers SYSTEM PRIVATE ${ams_mel_rf_data_vendor_roots})
    ams_mel_warnings(test_binary_modulations_headers)
    add_test(NAME rf-binary-modulations-headers COMMAND test_binary_modulations_headers)
    add_executable(test_waveform_buffer_headers tests/waveform_buffer_header_probe.cpp)
    target_compile_features(test_waveform_buffer_headers PRIVATE cxx_std_20)
    target_include_directories(test_waveform_buffer_headers SYSTEM PRIVATE ${ams_mel_rf_data_vendor_roots})
    ams_mel_warnings(test_waveform_buffer_headers)
    add_test(NAME rf-waveform-buffer-headers COMMAND test_waveform_buffer_headers)
    add_executable(test_custom_waveform_headers tests/custom_waveform_header_probe.cpp)
    target_compile_features(test_custom_waveform_headers PRIVATE cxx_std_20)
    target_include_directories(test_custom_waveform_headers SYSTEM PRIVATE ${ams_mel_rf_data_vendor_roots})
    ams_mel_warnings(test_custom_waveform_headers)
    add_test(NAME rf-custom-waveform-headers COMMAND test_custom_waveform_headers)
    add_executable(test_rf_job_waveform_buffer tests/test_rf_job_waveform_buffer.c)
    target_compile_features(test_rf_job_waveform_buffer PRIVATE c_std_11)
    set_target_properties(test_rf_job_waveform_buffer PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_waveform_buffer PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_waveform_buffer PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_waveform_buffer mock_rf_provider)
    ams_mel_warnings(test_rf_job_waveform_buffer)
    add_test(NAME rf-job-waveform-buffer COMMAND test_rf_job_waveform_buffer)
    add_executable(test_rf_job_custom_waveform tests/test_rf_job_custom_waveform.c)
    target_compile_features(test_rf_job_custom_waveform PRIVATE c_std_11)
    set_target_properties(test_rf_job_custom_waveform PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_custom_waveform PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_custom_waveform PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_custom_waveform mock_rf_provider)
    ams_mel_warnings(test_rf_job_custom_waveform)
    add_test(NAME rf-job-custom-waveform COMMAND test_rf_job_custom_waveform)
    set_tests_properties(rf-job-modulations PROPERTIES
        ENVIRONMENT "AMS_MEL_F12_TRACE_FILE=${CMAKE_CURRENT_BINARY_DIR}/f12-trace.log")
    set_tests_properties(rf-job-interval-event-controls PROPERTIES TIMEOUT 30)
    add_executable(test_rf_job_interval_status tests/test_rf_job_interval_status.c)
    target_compile_features(test_rf_job_interval_status PRIVATE c_std_11)
    set_target_properties(test_rf_job_interval_status PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_interval_status PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_interval_status PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} pthread)
    add_dependencies(test_rf_job_interval_status mock_rf_provider)
    ams_mel_warnings(test_rf_job_interval_status)
    add_test(NAME rf-job-interval-status COMMAND test_rf_job_interval_status)
    add_executable(test_rf_job_extension tests/test_rf_job_extension.c)
    target_compile_features(test_rf_job_extension PRIVATE c_std_11)
    set_target_properties(test_rf_job_extension PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_extension PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_extension PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_rf_job_extension mock_rf_provider)
    ams_mel_warnings(test_rf_job_extension)
    add_test(NAME rf-job-event-extension COMMAND test_rf_job_extension)
    set_tests_properties(rf-job-event-extension PROPERTIES TIMEOUT 60)
    # One process per case: lifetime/retention evidence cannot leak.
    foreach(case IN ITEMS open version version-long snapshot two-snapshots
            snapshot-independent snapshot-throw inconsistent-faces future-format
            missing-symbol null-factory factory-throw close shutdown-throw
            shutdown-throw-unknown invalid allocation quantize quantize-failure)
        add_test(NAME rf-data-${case} COMMAND test_rf_data ${case})
        set_tests_properties(rf-data-${case} PROPERTIES TIMEOUT 30)
    endforeach()

    # Task 033D RF ProductRxEndpoint ComplexINT16 receive (C11). One process
    # per case: permanent callback-registration retention and lifetime
    # evidence cannot leak between cases. Negative controls fork.
    add_test(NAME rf-product-rx-medium COMMAND test_rf_product_rx medium)
    add_test(NAME rf-product-rx-vita COMMAND test_rf_product_rx vita)
    add_executable(test_rf_product_rx tests/test_rf_product_rx.c)
    target_compile_features(test_rf_product_rx PRIVATE c_std_11)
    set_target_properties(test_rf_product_rx PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_product_rx PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    find_package(Threads REQUIRED)
    target_link_libraries(test_rf_product_rx PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS}
        Threads::Threads)
    add_dependencies(test_rf_product_rx mock_rf_provider)
    ams_mel_warnings(test_rf_product_rx)
    foreach(case IN ITEMS direct direct-creation i8 receive fail-closed malformed queue-full create-failures
            long-diagnostic invalid claim-unique parent-first pending-parent-first unclaimed
            unclaimed-parent-first never-ready sync-callback registration-throw-before
            registration-throw-after registration-throw-active mid-callback-close
            late-copy late-reference late-move negative-no-library-pin
            negative-no-exact-lvalue negative-old-close-order no-callback-unload mock-lifetime
            multiple-endpoints concurrent receive-close saturation deferred-shutdown-throw
            worker-shutdown-throw worker-launch-failure)
        add_test(NAME rf-product-rx-${case} COMMAND test_rf_product_rx ${case})
        set_tests_properties(rf-product-rx-${case} PROPERTIES TIMEOUT 60)
    endforeach()

    foreach(case IN ITEMS sync-callback registration-throw-before registration-throw-after
            registration-throw-active mid-callback-close late-copy late-reference late-move
            parent-first never-ready unclaimed unclaimed-parent-first pending-parent-first
            worker-launch-failure saturation receive-close claim-unique format-mismatch)
        add_test(NAME rf-product-rx-vita-${case} COMMAND test_rf_product_rx vita-${case})
        set_tests_properties(rf-product-rx-vita-${case} PROPERTIES TIMEOUT 60)
    endforeach()
    foreach(case IN ITEMS sync-callback registration-throw-before registration-throw-after
            registration-throw-active mid-callback-close late-copy late-reference late-move
            parent-first never-ready unclaimed unclaimed-parent-first pending-parent-first
            worker-launch-failure saturation receive-close claim-unique format-mismatch)
        add_test(NAME rf-product-rx-medium-${case} COMMAND test_rf_product_rx medium-${case})
        set_tests_properties(rf-product-rx-medium-${case} PROPERTIES TIMEOUT 60)
    endforeach()
    foreach(case IN ITEMS sync-callback registration-throw-before registration-throw-after
            registration-throw-active mid-callback-close late-copy late-reference late-move
            parent-first never-ready unclaimed unclaimed-parent-first pending-parent-first
            worker-launch-failure saturation receive-close claim-unique format-mismatch)
        add_test(NAME rf-product-rx-large-${case} COMMAND test_rf_product_rx large-${case})
        set_tests_properties(rf-product-rx-large-${case} PROPERTIES TIMEOUT 60)
    endforeach()
    foreach(case IN ITEMS sync-callback registration-throw-before registration-throw-after
            registration-throw-active mid-callback-close late-copy late-reference late-move
            parent-first never-ready unclaimed unclaimed-parent-first pending-parent-first
            worker-launch-failure saturation receive-close claim-unique format-mismatch)
        add_test(NAME rf-product-rx-extra-large-${case} COMMAND test_rf_product_rx extra-large-${case})
        set_tests_properties(rf-product-rx-extra-large-${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_test(NAME rf-product-rx-extra-large-pages COMMAND test_rf_product_rx extra-large-pages)
    add_test(NAME rf-product-rx-extra-large COMMAND test_rf_product_rx extra-large)
    add_test(NAME rf-product-rx-large COMMAND test_rf_product_rx large)


    foreach(width IN ITEMS 8 16)
        foreach(case IN ITEMS sync-callback registration-throw-before registration-throw-after
                registration-throw-active mid-callback-close late-copy late-reference late-move
                parent-first never-ready unclaimed unclaimed-parent-first pending-parent-first
                worker-launch-failure saturation receive-close)
            add_test(NAME rf-product-rx-direct${width}-${case}
                COMMAND test_rf_product_rx direct${width}-${case})
            set_tests_properties(rf-product-rx-direct${width}-${case} PROPERTIES TIMEOUT 60)
        endforeach()
    endforeach()

    add_executable(test_common_channel_view tests/test_common_channel_view.c)
    foreach(case IN ITEMS creation registration-throw-before registration-throw-after
            registration-throw-active mid-callback-close late-copy late-reference late-move
            never-ready unclaimed unclaimed-parent-first pending-parent-first
            worker-launch-failure saturation receive-close)
        add_test(NAME rf-product-rx-i8-${case} COMMAND test_rf_product_rx i8-${case})
        set_tests_properties(rf-product-rx-i8-${case} PROPERTIES TIMEOUT 60)
    endforeach()
    target_compile_features(test_common_channel_view PRIVATE c_std_11)
    set_target_properties(test_common_channel_view PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_common_channel_view PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    add_dependencies(test_common_channel_view mock_ir_provider)
    ams_mel_warnings(test_common_channel_view)
    foreach(case IN ITEMS c2-return image-return c2-comms image-comms
            c2-weak image-weak c2-close-first image-close-first image-running
            c2-parent image-parent c2-throw image-throw image-comms-throw
            image-finish image-cross image-cross-reverse c2-cross image-race image-return-allocation image-return-worker-launch
            image-comms-allocation image-comms-worker-launch c2-return-allocation)
        add_test(NAME common_${case} COMMAND test_common_channel_view ${case})
        set_tests_properties(common_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    find_package(Threads REQUIRED)
    target_link_libraries(test_common_channel_view PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)

    # Task 032B1: the installed public common Channel ABI, kept distinct from
    # the 032A internal/test-only common-view suites above.
    add_executable(test_public_common_channel tests/test_public_common_channel.c)
    target_compile_features(test_public_common_channel PRIVATE c_std_11)
    set_target_properties(test_public_common_channel PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_public_common_channel PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_public_common_channel PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_public_common_channel mock_ir_provider)
    ams_mel_warnings(test_public_common_channel)
    foreach(family IN ITEMS c2 image health instrumentation track scheduling)
        foreach(case IN ITEMS lifecycle weak close-first pending multiple snapshot invalid allocation)
            add_test(NAME public_channel_${family}_${case}
                COMMAND test_public_common_channel ${family}-${case})
            set_tests_properties(public_channel_${family}_${case} PROPERTIES TIMEOUT 60)
        endforeach()
    endforeach()
    foreach(case IN ITEMS keepalive keepalive-fail keepalive-reject comms comms-reject refusal)
        add_test(NAME public_channel_c2_legacy_${case}
            COMMAND test_public_common_channel c2-legacy-${case})
        set_tests_properties(public_channel_c2_legacy_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_common_channel_health tests/test_common_channel_health.c)
    target_compile_features(test_common_channel_health PRIVATE c_std_11)
    set_target_properties(test_common_channel_health PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_common_channel_health PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_common_channel_health PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_common_channel_health mock_ir_provider)
    ams_mel_warnings(test_common_channel_health)
    foreach(case IN ITEMS return comms enabled-return enabled-comms weak close-first
            parent-attached parent-enabled metadata-stop metadata-inflight
            return-throw close-wins-throw close-wins-attached-throw comms-throw cross cross-reverse
            return-allocation return-worker-launch comms-allocation comms-worker-launch
            finish-exception deferred-detach-fail)
        add_test(NAME common_health_${case} COMMAND test_common_channel_health ${case})
        set_tests_properties(common_health_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    add_executable(test_c2_submission tests/test_c2_submission.c)
    target_compile_features(test_c2_submission PRIVATE c_std_11)
    set_target_properties(test_c2_submission PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_c2_submission PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_c2_submission PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_c2_submission mock_ir_provider)
    ams_mel_warnings(test_c2_submission)
    add_test(NAME c2_submission COMMAND test_c2_submission)
    set_tests_properties(c2_submission PROPERTIES TIMEOUT 120)
    add_executable(test_c2_finish_exception tests/test_c2_finish_exception.c)
    target_compile_features(test_c2_finish_exception PRIVATE c_std_11)
    set_target_properties(test_c2_finish_exception PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_c2_finish_exception PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_c2_finish_exception PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_c2_finish_exception mock_ir_provider)
    ams_mel_warnings(test_c2_finish_exception)
    foreach(family IN ITEMS 1 2)
        add_test(NAME c2_finish_exception_${family} COMMAND test_c2_finish_exception ${family})
        set_tests_properties(c2_finish_exception_${family} PROPERTIES TIMEOUT 30)
    endforeach()
    foreach(family RANGE 0 2)
        foreach(failure allocation worker-launch)
            add_test(NAME c2_submission_${family}_${failure}
                COMMAND test_c2_submission ${family} ${failure})
            set_tests_properties(c2_submission_${family}_${failure} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()

    add_executable(test_completion_scalability tests/test_completion_scalability.c)
    foreach(scenario options-zero bounded-one bounded-eight)
        add_test(NAME completion_${scenario} COMMAND test_completion_scalability ${scenario})
        set_tests_properties(completion_${scenario} PROPERTIES TIMEOUT 120)
    endforeach()
    target_compile_features(test_completion_scalability PRIVATE c_std_11)
    set_target_properties(test_completion_scalability PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_completion_scalability PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_completion_scalability PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_completion_scalability mock_ir_provider)
    ams_mel_warnings(test_completion_scalability)
    add_test(NAME completion_scalability COMMAND test_completion_scalability)

    add_executable(test_completion_cross_family tests/test_completion_cross_family.c)
    add_executable(test_common_channel_instrumentation_track
        tests/test_common_channel_instrumentation_track.c)
    target_compile_features(test_common_channel_instrumentation_track PRIVATE c_std_11)
    set_target_properties(test_common_channel_instrumentation_track PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_common_channel_instrumentation_track PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_common_channel_instrumentation_track
        PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_common_channel_instrumentation_track mock_ir_provider)
    ams_mel_warnings(test_common_channel_instrumentation_track)
    foreach(family instrumentation track)
        foreach(case weak observer-idle close-first attached-keepalive attached-comms
                     enabled-keepalive enabled-comms enabled-parent attached-parent
                     finish detach throw comms-throw shared-open shared-closed metadata-held
                     close-wins post-return-allocation post-return-worker-launch
                     post-comms-allocation post-comms-worker-launch)
            add_test(NAME common_${family}_${case}
                COMMAND test_common_channel_instrumentation_track ${family}-${case})
            set_tests_properties(common_${family}_${case} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()
    add_test(NAME common_instrumentation_comms-close-wins
        COMMAND test_common_channel_instrumentation_track instrumentation-comms-close-wins)
    set_tests_properties(common_instrumentation_comms-close-wins PROPERTIES TIMEOUT 30)
    foreach(case instrumentation-cross-common-first instrumentation-cross-typed-first
                 track-cross-common-first track-cross-typed-first)
        add_test(NAME common_${case}
            COMMAND test_common_channel_instrumentation_track ${case})
        set_tests_properties(common_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    target_compile_features(test_completion_cross_family PRIVATE c_std_11)
    set_target_properties(test_completion_cross_family PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_completion_cross_family PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_completion_cross_family PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_completion_cross_family mock_ir_provider)
    ams_mel_warnings(test_completion_cross_family)
    add_test(NAME completion_cross_family COMMAND test_completion_cross_family)
    foreach(type RANGE 0 6)
        foreach(failure allocation worker-launch)
            add_test(NAME admission_retention_${type}_${failure}
                COMMAND test_completion_cross_family failure ${type} ${failure})
            set_tests_properties(admission_retention_${type}_${failure} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()
    foreach(type 0 3 4 5)
        add_test(NAME admission_send_throw_${type}
            COMMAND test_completion_cross_family failure ${type} send-throw)
        set_tests_properties(admission_send_throw_${type} PROPERTIES TIMEOUT 60)
    endforeach()
    foreach(type 0 3)
        add_test(NAME admission_exception_${type}
            COMMAND test_completion_cross_family failure ${type} exception)
        set_tests_properties(admission_exception_${type} PROPERTIES TIMEOUT 60)
    endforeach()
    add_test(NAME admission_provider_rejection
        COMMAND test_completion_cross_family failure 1 rejection)
    set_tests_properties(admission_provider_rejection PROPERTIES TIMEOUT 60)
    add_test(NAME completion_cross_family_admission COMMAND test_completion_cross_family admission)
    add_test(NAME completion_parent_admission COMMAND test_completion_cross_family parent-admission)
    add_test(NAME completion_concurrent_admission COMMAND test_completion_cross_family concurrent-admission)
    set_tests_properties(completion_concurrent_admission PROPERTIES TIMEOUT 120)
    add_test(NAME completion_isolated_admission COMMAND test_completion_cross_family isolated-admission)
    set_tests_properties(completion_isolated_admission PROPERTIES TIMEOUT 120)
    set_tests_properties(completion_parent_admission PROPERTIES TIMEOUT 120)
    add_test(NAME completion_seven_type_bounded COMMAND test_completion_cross_family bounded-workload)
    set_tests_properties(completion_seven_type_bounded PROPERTIES TIMEOUT 120)
    set_tests_properties(completion_cross_family_admission PROPERTIES TIMEOUT 120)
    add_test(NAME completion_cross_family_exception COMMAND test_completion_cross_family exception)
    add_test(NAME completion_retained COMMAND test_completion_cross_family retained)
    add_test(NAME completion_retained_exception COMMAND test_completion_cross_family retained exception)
    set_tests_properties(completion_cross_family completion_cross_family_exception
        completion_retained completion_retained_exception
        PROPERTIES TIMEOUT 120)

    add_executable(request_completion_scalability bench/request_completion_scalability.cpp)
    target_compile_features(request_completion_scalability PRIVATE cxx_std_20)
    target_compile_definitions(request_completion_scalability PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(request_completion_scalability PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(request_completion_scalability mock_ir_provider)
    ams_mel_warnings(request_completion_scalability)

    add_executable(test_cpp_header tests/test_cpp_header.cpp)
    target_compile_features(test_cpp_header PRIVATE cxx_std_20)
    target_link_libraries(test_cpp_header PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_cpp_header)
    add_test(NAME cpp_header COMMAND test_cpp_header)

    add_executable(test_provider tests/test_provider.c)
    target_compile_features(test_provider PRIVATE c_std_11)
    set_target_properties(test_provider PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_provider PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>"
        AMS_MEL_TEST_MISSING_SYMBOL_PROVIDER="$<TARGET_FILE:missing_symbol_ir_provider>")
    target_link_libraries(test_provider PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_provider mock_ir_provider missing_symbol_ir_provider)
    ams_mel_warnings(test_provider)
    add_test(NAME provider_contract COMMAND test_provider)

    add_executable(test_ir_image_layout tests/test_ir_image_layout.cpp)
    target_compile_features(test_ir_image_layout PRIVATE cxx_std_20)
    set_target_properties(test_ir_image_layout PROPERTIES CXX_EXTENSIONS OFF)
    target_include_directories(test_ir_image_layout PRIVATE src vendor/ir-mel/include
        vendor/common-mel/include vendor/ams-math/include)
    ams_mel_warnings(test_ir_image_layout)
    add_test(NAME ir_image_layout COMMAND test_ir_image_layout)

    add_executable(test_ir_frame_storage_bounds tests/test_ir_frame_storage_bounds.c)
    target_compile_features(test_ir_frame_storage_bounds PRIVATE c_std_11)
    set_target_properties(test_ir_frame_storage_bounds PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_frame_storage_bounds PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_frame_storage_bounds PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_frame_storage_bounds mock_ir_provider)
    ams_mel_warnings(test_ir_frame_storage_bounds)
    foreach(case IN ITEMS valid subframe bad-base capacity zero-capacity offset dimensions short release-fail release-throw)
        add_test(NAME ir_frame_storage_bounds_${case} COMMAND test_ir_frame_storage_bounds ${case})
        set_tests_properties(ir_frame_storage_bounds_${case} PROPERTIES TIMEOUT 15)
    endforeach()

    add_executable(test_ir_stream tests/test_ir_stream.c)
    target_compile_features(test_ir_stream PRIVATE c_std_11)
    set_target_properties(test_ir_stream PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_stream PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    # Task 030B resolves the mock provider's deterministic backpressure probes
    # with dlsym/RTLD_NOLOAD against the already-loaded provider image.
    # NATIVE-QA-004: threads come from tests/test_thread.h (public pthreads).
    target_link_libraries(test_ir_stream PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS}
        Threads::Threads)
    add_dependencies(test_ir_stream mock_ir_provider)
    ams_mel_warnings(test_ir_stream)
    add_test(NAME ir_stream_contract COMMAND test_ir_stream)
    add_test(NAME ir_float32_contract COMMAND test_ir_stream float32)
    add_test(NAME ir_frame_release_result COMMAND test_ir_stream release-result)
    foreach(case IN ITEMS copy saturated reentry unknown throw unattempted malformed)
        add_test(NAME ir_image_automatic_release_${case} COMMAND test_ir_stream automatic-release ${case})
        set_tests_properties(ir_image_automatic_release_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    foreach(case IN ITEMS invalid control acquisition return-bad-pointer return-not-supported
                          return-not-implemented return-high-bit return-max return-throw disable
                          stopped stopped-disable failed-stop guard queued lease lease-refuse
                          lease-uncertain dispose request request-refuse both both-request-last
                          in-progress post-drain)
        add_test(NAME ir_image_detach_result_${case} COMMAND test_ir_stream detach-result ${case})
        set_tests_properties(ir_image_detach_result_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    # NATIVE-QA-004: glibc C11 thrd_* bypass sanitizer thread interceptors.
    add_test(NAME native_tests_no_c11_threads COMMAND ${CMAKE_COMMAND}
        -DAMS_MEL_TEST_SOURCE_DIR=${CMAKE_CURRENT_SOURCE_DIR}/tests
        -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/check_no_c11_threads.cmake)

    add_executable(test_ir_image_control tests/test_ir_image_control.c)
    target_compile_features(test_ir_image_control PRIVATE c_std_11)
    set_target_properties(test_ir_image_control PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_image_control PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_image_control PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_image_control mock_ir_provider)
    ams_mel_warnings(test_ir_image_control)
    add_test(NAME ir_image_control_contract COMMAND test_ir_image_control)

    add_executable(test_ir_image_metadata tests/test_ir_image_metadata.c)
    target_compile_features(test_ir_image_metadata PRIVATE c_std_11)
    set_target_properties(test_ir_image_metadata PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_image_metadata PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_image_metadata PRIVATE ams_mel::ams_mel_c Threads::Threads)
    add_dependencies(test_ir_image_metadata mock_ir_provider)
    ams_mel_warnings(test_ir_image_metadata)
    add_test(NAME ir_image_metadata_contract COMMAND test_ir_image_metadata)

    # IRMEL-ADA-002: opt-in Image/Health NUC_TempData reception, compiled as C.
    add_executable(test_ir_nuc tests/test_ir_nuc.c)
    target_compile_features(test_ir_nuc PRIVATE c_std_11)
    set_target_properties(test_ir_nuc PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_nuc PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_nuc PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_nuc mock_ir_provider)
    ams_mel_warnings(test_ir_nuc)
    add_test(NAME ir_nuc_contract COMMAND test_ir_nuc)

    # IRMEL-ADA-009: opt-in Image OpticalDistortionMap reception, compiled as C.
    # The in-flight teardown case runs in its own process because it leaves a
    # deliberately non-quiescing provider thread joined only at library unload.
    add_executable(test_ir_image_odm tests/test_ir_image_odm.c)
    target_compile_features(test_ir_image_odm PRIVATE c_std_11)
    set_target_properties(test_ir_image_odm PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_image_odm PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_image_odm PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_image_odm mock_ir_provider)
    ams_mel_warnings(test_ir_image_odm)
    add_test(NAME ir_image_odm_contract COMMAND test_ir_image_odm)
    set_tests_properties(ir_image_odm_contract PROPERTIES TIMEOUT 120)
    add_test(NAME ir_image_odm_callback_in_flight COMMAND test_ir_image_odm callback-in-flight)
    set_tests_properties(ir_image_odm_callback_in_flight PROPERTIES TIMEOUT 60)
    add_executable(test_ir_image_odm_layout tests/image_odm_layout_probe.c)
    target_compile_features(test_ir_image_odm_layout PRIVATE c_std_11)
    set_target_properties(test_ir_image_odm_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_image_odm_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_image_odm_layout)
    add_test(NAME ir_image_odm_layout COMMAND test_ir_image_odm_layout)

    add_executable(test_ir_lf_status tests/test_ir_lf_status.c)
    target_compile_features(test_ir_lf_status PRIVATE c_std_11)
    set_target_properties(test_ir_lf_status PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_lf_status PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_lf_status PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_lf_status mock_ir_provider)
    ams_mel_warnings(test_ir_lf_status)
    foreach(case contract reentry refusal drain copy deferred)
        add_test(NAME ir_lf_status_${case} COMMAND test_ir_lf_status ${case})
        set_tests_properties(ir_lf_status_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_ir_los3d tests/test_ir_los3d.c)
    target_compile_features(test_ir_los3d PRIVATE c_std_11)
    set_target_properties(test_ir_los3d PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_los3d PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_los3d PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_los3d mock_ir_provider)
    ams_mel_warnings(test_ir_los3d)
    foreach(family image stacked)
        foreach(case contract reentry refusal drain copy)
            add_test(NAME ir_los3d_${family}_${case} COMMAND test_ir_los3d ${family} ${case})
            set_tests_properties(ir_los3d_${family}_${case} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()

    add_executable(test_ir_image_candidate tests/test_ir_image_candidate.c)
    target_compile_features(test_ir_image_candidate PRIVATE c_std_11)
    set_target_properties(test_ir_image_candidate PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_image_candidate PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_image_candidate PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_image_candidate mock_ir_provider)
    ams_mel_warnings(test_ir_image_candidate)
    add_test(NAME ir_image_candidate_contract COMMAND test_ir_image_candidate)
    set_tests_properties(ir_image_candidate_contract PROPERTIES TIMEOUT 40)
    foreach(case IN ITEMS stop close drain preproc-stop preproc-close preproc-drain preproc-hot-region-domain)
        add_test(NAME ir_image_candidate_${case} COMMAND test_ir_image_candidate ${case})
        set_tests_properties(ir_image_candidate_${case} PROPERTIES TIMEOUT 20)
    endforeach()

    # IRMEL-ADA-010: opt-in Image LineOfSightQuaternion reception, compiled as
    # C. The in-flight teardown case runs in its own process because it leaves a
    # deliberately non-quiescing provider thread joined only at library unload.
    add_executable(test_ir_image_los_quaternion tests/test_ir_image_los_quaternion.c)
    target_compile_features(test_ir_image_los_quaternion PRIVATE c_std_11)
    set_target_properties(test_ir_image_los_quaternion PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_image_los_quaternion PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_image_los_quaternion PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_image_los_quaternion mock_ir_provider)
    ams_mel_warnings(test_ir_image_los_quaternion)
    add_test(NAME ir_image_los_quaternion_contract COMMAND test_ir_image_los_quaternion)
    set_tests_properties(ir_image_los_quaternion_contract PROPERTIES TIMEOUT 120)
    add_test(NAME ir_image_los_quaternion_callback_in_flight
        COMMAND test_ir_image_los_quaternion callback-in-flight)
    set_tests_properties(ir_image_los_quaternion_callback_in_flight PROPERTIES TIMEOUT 60)
    add_executable(test_ir_image_los_quaternion_layout tests/image_los_quaternion_layout_probe.c)
    target_compile_features(test_ir_image_los_quaternion_layout PRIVATE c_std_11)
    set_target_properties(test_ir_image_los_quaternion_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_image_los_quaternion_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_image_los_quaternion_layout)
    add_test(NAME ir_image_los_quaternion_layout COMMAND test_ir_image_los_quaternion_layout)

    # IRMEL-ADA-003: C2/Image CameraCommand and Image CameraCommandResp, compiled as C.
    add_executable(test_ir_camera_command tests/test_ir_camera_command.c)
    target_compile_features(test_ir_camera_command PRIVATE c_std_11)
    set_target_properties(test_ir_camera_command PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_camera_command PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    find_package(Threads REQUIRED)
    target_link_libraries(test_ir_camera_command PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_camera_command mock_ir_provider)
    ams_mel_warnings(test_ir_camera_command)
    add_test(NAME ir_camera_command_contract COMMAND test_ir_camera_command)
    set_tests_properties(ir_camera_command_contract PROPERTIES TIMEOUT 120)
    # IR-CAMERA-CI-002: process exit while detached workers still notify.
    add_test(NAME ir_camera_command_shutdown COMMAND test_ir_camera_command shutdown)
    set_tests_properties(ir_camera_command_shutdown PROPERTIES TIMEOUT 30)
    foreach(family IN ITEMS c2 image)
        foreach(failure allocation worker-launch)
            add_test(NAME ir_camera_command_${family}_post_send_${failure}
                COMMAND test_ir_camera_command post-send ${family} ${failure})
            set_tests_properties(ir_camera_command_${family}_post_send_${failure} PROPERTIES TIMEOUT 30)
        endforeach()
        add_test(NAME ir_camera_command_${family}_finish_failure
            COMMAND test_ir_camera_command finish-failure ${family})
        set_tests_properties(ir_camera_command_${family}_finish_failure PROPERTIES TIMEOUT 30)
    endforeach()

    # IRMEL-ADA-007: optional EraseCommand, mock-only compiled C11 contract.
    add_executable(test_ir_erase tests/test_ir_erase.c)
    target_compile_features(test_ir_erase PRIVATE c_std_11)
    set_target_properties(test_ir_erase PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_erase PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_erase PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_erase mock_ir_provider)
    ams_mel_warnings(test_ir_erase)
    add_test(NAME ir_erase_contract COMMAND test_ir_erase)
    set_tests_properties(ir_erase_contract PROPERTIES TIMEOUT 120)
    foreach(failure allocation worker-launch)
        add_test(NAME ir_erase_post_send_${failure}
            COMMAND test_ir_erase post-send ${failure})
        set_tests_properties(ir_erase_post_send_${failure} PROPERTIES TIMEOUT 30)
    endforeach()
    add_test(NAME ir_erase_finish_failure COMMAND test_ir_erase finish-failure)
    set_tests_properties(ir_erase_finish_failure PROPERTIES TIMEOUT 30)

    # IRMEL-ADA-008: optional C2 SystemTrackDataResponse, mock-only compiled C11 contract.
    add_executable(test_ir_c2_system_response tests/test_ir_c2_system_response.c)
    target_compile_features(test_ir_c2_system_response PRIVATE c_std_11)
    set_target_properties(test_ir_c2_system_response PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_c2_system_response PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_c2_system_response PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_c2_system_response mock_ir_provider)
    ams_mel_warnings(test_ir_c2_system_response)
    add_test(NAME ir_c2_system_response_contract COMMAND test_ir_c2_system_response)
    set_tests_properties(ir_c2_system_response_contract PROPERTIES TIMEOUT 120)
    foreach(failure allocation worker-launch)
        add_test(NAME ir_c2_system_response_post_send_${failure}
            COMMAND test_ir_c2_system_response post-send ${failure})
        set_tests_properties(ir_c2_system_response_post_send_${failure} PROPERTIES TIMEOUT 30)
    endforeach()
    add_test(NAME ir_c2_system_response_finish_failure
        COMMAND test_ir_c2_system_response finish-failure)
    set_tests_properties(ir_c2_system_response_finish_failure PROPERTIES TIMEOUT 30)

    # IRMEL-ADA-004: C2 CameraProtectCmd and C2 CameraProtectCmdResp, compiled as C.
    add_executable(test_ir_camera_protect tests/test_ir_camera_protect.c)
    target_compile_features(test_ir_camera_protect PRIVATE c_std_11)
    set_target_properties(test_ir_camera_protect PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_camera_protect PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_camera_protect PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_camera_protect mock_ir_provider)
    ams_mel_warnings(test_ir_camera_protect)
    add_test(NAME ir_camera_protect_contract COMMAND test_ir_camera_protect)
    set_tests_properties(ir_camera_protect_contract PROPERTIES TIMEOUT 120)
    foreach(failure allocation worker-launch)
        add_test(NAME ir_camera_protect_post_send_${failure}
            COMMAND test_ir_camera_protect post-send ${failure})
        set_tests_properties(ir_camera_protect_post_send_${failure} PROPERTIES TIMEOUT 30)
    endforeach()
    add_test(NAME ir_camera_protect_finish_failure COMMAND test_ir_camera_protect finish-failure)
    set_tests_properties(ir_camera_protect_finish_failure PROPERTIES TIMEOUT 30)
    add_test(NAME ir_camera_protect_callback_in_flight
        COMMAND test_ir_camera_protect callback-in-flight)
    set_tests_properties(ir_camera_protect_callback_in_flight PROPERTIES TIMEOUT 30)

    # IRMEL-ADA-005: optional C2 CalibrationConfiguration request/callback, compiled as C.
    add_executable(test_ir_calibration_configuration tests/test_ir_calibration_configuration.c)
    target_compile_features(test_ir_calibration_configuration PRIVATE c_std_11)
    set_target_properties(test_ir_calibration_configuration PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_calibration_configuration PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_calibration_configuration PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_calibration_configuration mock_ir_provider)
    ams_mel_warnings(test_ir_calibration_configuration)
    add_test(NAME ir_calibration_configuration_contract COMMAND test_ir_calibration_configuration)
    set_tests_properties(ir_calibration_configuration_contract PROPERTIES TIMEOUT 120)
    foreach(failure allocation worker-launch)
        add_test(NAME ir_calibration_configuration_post_send_${failure}
            COMMAND test_ir_calibration_configuration post-send ${failure})
        set_tests_properties(ir_calibration_configuration_post_send_${failure} PROPERTIES TIMEOUT 30)
    endforeach()
    add_test(NAME ir_calibration_configuration_finish_failure COMMAND test_ir_calibration_configuration finish-failure)
    set_tests_properties(ir_calibration_configuration_finish_failure PROPERTIES TIMEOUT 30)
    add_test(NAME ir_calibration_configuration_callback_in_flight
        COMMAND test_ir_calibration_configuration callback-in-flight)
    set_tests_properties(ir_calibration_configuration_callback_in_flight PROPERTIES TIMEOUT 30)
    # IRMEL-ADA-006: optional C2 CalibrationStatus request/callback, compiled as C.
    add_executable(test_ir_calibration_status tests/test_ir_calibration_status.c)
    target_compile_features(test_ir_calibration_status PRIVATE c_std_11)
    set_target_properties(test_ir_calibration_status PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_calibration_status PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_calibration_status PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_calibration_status mock_ir_provider)
    ams_mel_warnings(test_ir_calibration_status)
    add_test(NAME ir_calibration_status_contract COMMAND test_ir_calibration_status)
    set_tests_properties(ir_calibration_status_contract PROPERTIES TIMEOUT 120)
    foreach(failure allocation worker-launch)
        add_test(NAME ir_calibration_status_post_send_${failure}
            COMMAND test_ir_calibration_status post-send ${failure})
        set_tests_properties(ir_calibration_status_post_send_${failure} PROPERTIES TIMEOUT 30)
    endforeach()
    add_test(NAME ir_calibration_status_finish_failure COMMAND test_ir_calibration_status finish-failure)
    set_tests_properties(ir_calibration_status_finish_failure PROPERTIES TIMEOUT 30)
    add_test(NAME ir_calibration_status_callback_in_flight
        COMMAND test_ir_calibration_status callback-in-flight)
    set_tests_properties(ir_calibration_status_callback_in_flight PROPERTIES TIMEOUT 30)
    add_executable(test_ir_c2 tests/test_ir_c2.c)
    target_compile_features(test_ir_c2 PRIVATE c_std_11)
    set_target_properties(test_ir_c2 PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_c2 PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_c2 PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_c2 mock_ir_provider)
    ams_mel_warnings(test_ir_c2)
    add_test(NAME ir_c2_contract COMMAND test_ir_c2)

    # IRMEL-ADA-056B typed C2 detach results; one process per scenario.
    add_executable(test_ir_c2_detach_result tests/test_ir_c2_detach_result.c)
    target_compile_features(test_ir_c2_detach_result PRIVATE c_std_11)
    set_target_properties(test_ir_c2_detach_result PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_c2_detach_result PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_c2_detach_result PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_c2_detach_result mock_ir_provider)
    ams_mel_warnings(test_ir_c2_detach_result)
    foreach(case IN ITEMS result-success result-disable-fail result-throw result-fail
            result-bad-pointer result-not-supported result-not-implemented result-unknown guard
            ticket-success ticket-fail ticket-discard ticket-boundaries ticket-mode
            ticket-disable-fail ticket-metadata)
        add_test(NAME ir_c2_detach_result_${case} COMMAND test_ir_c2_detach_result ${case})
        set_tests_properties(ir_c2_detach_result_${case} PROPERTIES TIMEOUT 60)
    endforeach()

    # IRMEL-ADA-056C typed Health detach results; one process per scenario.
    add_executable(test_ir_health_detach_result tests/test_ir_health_detach_result.c)
    target_compile_features(test_ir_health_detach_result PRIVATE c_std_11)
    set_target_properties(test_ir_health_detach_result PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_health_detach_result PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_health_detach_result PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_health_detach_result mock_ir_provider)
    ams_mel_warnings(test_ir_health_detach_result)
    foreach(case IN ITEMS success bad-pointer fail not-supported not-implemented unknown max throw
            disable-fail sticky-disable guard legacy pending discard boundaries refusal deferred-throw
            deferred-disable uncertain receivers lf-registration)
        add_test(NAME ir_health_detach_result_${case} COMMAND test_ir_health_detach_result ${case})
        set_tests_properties(ir_health_detach_result_${case} PROPERTIES TIMEOUT 60)
    endforeach()

    # IRMEL-ADA-056D typed Instrumentation detach results.
    add_executable(test_ir_instrumentation_detach_result tests/test_ir_instrumentation_detach_result.c)
    target_compile_features(test_ir_instrumentation_detach_result PRIVATE c_std_11)
    set_target_properties(test_ir_instrumentation_detach_result PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_instrumentation_detach_result PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_instrumentation_detach_result PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_instrumentation_detach_result mock_ir_provider)
    ams_mel_warnings(test_ir_instrumentation_detach_result)
    foreach(case IN ITEMS success bad-pointer fail not-supported not-implemented unknown max throw
            disable-fail standalone-disable sticky-disable guard reentrant-guard legacy
            pending discard boundaries refusal deferred-throw deferred-disable uncertain uncertain-early
            receivers enable-reentry)
        add_test(NAME ir_instrumentation_detach_result_${case} COMMAND test_ir_instrumentation_detach_result ${case})
        set_tests_properties(ir_instrumentation_detach_result_${case} PROPERTIES TIMEOUT 60)
    endforeach()

    # IRMEL-ADA-056E typed Scheduling detach results.
    add_executable(test_ir_scheduling_detach_result tests/test_ir_scheduling_detach_result.c)
    target_compile_features(test_ir_scheduling_detach_result PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_detach_result PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_detach_result PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_detach_result PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_scheduling_detach_result mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_detach_result)
    foreach(case IN ITEMS success bad-pointer fail not-supported not-implemented unknown max throw
            disable-fail standalone-disable disable-retry guard reentrant-guard legacy
            pending discard boundaries refusal deferred-throw deferred-disable uncertain uncertain-early
            enable-reentry disable-reentry)
        add_test(NAME ir_scheduling_detach_result_${case} COMMAND test_ir_scheduling_detach_result ${case})
        set_tests_properties(ir_scheduling_detach_result_${case} PROPERTIES TIMEOUT 60)
    endforeach()

    # IRMEL-ADA-056F typed Track detach results.
    add_executable(test_ir_track_detach_result tests/test_ir_track_detach_result.c)
    target_compile_features(test_ir_track_detach_result PRIVATE c_std_11)
    set_target_properties(test_ir_track_detach_result PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_detach_result PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_detach_result PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_track_detach_result mock_ir_provider)
    ams_mel_warnings(test_ir_track_detach_result)
    foreach(case IN ITEMS success bad-pointer not-supported not-implemented unknown max throw
            disable-fail standalone-disable disable-retry guard update response-discard
            deferred-refusal deferred-throw uncertain uncertain-early enable-reentry disable-reentry)
        add_test(NAME ir_track_detach_result_${case} COMMAND test_ir_track_detach_result ${case})
        set_tests_properties(ir_track_detach_result_${case} PROPERTIES TIMEOUT 60)
    endforeach()

    add_executable(test_ir_navigation tests/test_ir_navigation.c)
    target_compile_features(test_ir_navigation PRIVATE c_std_11)
    set_target_properties(test_ir_navigation PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_navigation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    # The deterministic completion-vs-Close teardown race regressions drive a
    # concurrent public Close from a second thread.
    find_package(Threads REQUIRED)
    target_link_libraries(test_ir_navigation PRIVATE ams_mel::ams_mel_c Threads::Threads ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_navigation mock_ir_provider)
    ams_mel_warnings(test_ir_navigation)
    add_test(NAME ir_navigation_contract COMMAND test_ir_navigation)

    add_executable(test_ir_health tests/test_ir_health.c)
    target_compile_features(test_ir_health PRIVATE c_std_11)
    set_target_properties(test_ir_health PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_health PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_health PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_health mock_ir_provider)
    ams_mel_warnings(test_ir_health)
    add_test(NAME ir_health_contract COMMAND test_ir_health)

    add_executable(test_ir_instrumentation tests/test_ir_instrumentation.c)
    target_compile_features(test_ir_instrumentation PRIVATE c_std_11)
    set_target_properties(test_ir_instrumentation PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_instrumentation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_instrumentation PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_instrumentation mock_ir_provider)
    ams_mel_warnings(test_ir_instrumentation)
    add_test(NAME ir_instrumentation_contract COMMAND test_ir_instrumentation)

    add_executable(test_ir_track_foundation tests/test_ir_track_foundation.c)
    target_compile_features(test_ir_track_foundation PRIVATE c_std_11)
    set_target_properties(test_ir_track_foundation PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_foundation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_foundation PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_track_foundation mock_ir_provider)
    ams_mel_warnings(test_ir_track_foundation)
    add_test(NAME ir_track_foundation_contract COMMAND test_ir_track_foundation)

    foreach(discovery_test IN ITEMS test_ir_discovery test_ir_discovery_allocation)
        if(discovery_test STREQUAL "test_ir_discovery")
            add_executable(${discovery_test} tests/${discovery_test}.c)
            target_compile_features(${discovery_test} PRIVATE c_std_11)
        else()
            add_executable(${discovery_test} tests/${discovery_test}.cpp)
            target_compile_features(${discovery_test} PRIVATE cxx_std_20)
        endif()
        set_target_properties(${discovery_test} PROPERTIES C_EXTENSIONS OFF CXX_EXTENSIONS OFF)
        target_compile_definitions(${discovery_test} PRIVATE
            AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
        target_link_libraries(${discovery_test} PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
        add_dependencies(${discovery_test} mock_ir_provider)
        ams_mel_warnings(${discovery_test})
        add_test(NAME ${discovery_test} COMMAND ${discovery_test})
    endforeach()

    add_executable(test_channel_disable_unsupported tests/test_channel_disable_unsupported.c)
    target_compile_features(test_channel_disable_unsupported PRIVATE c_std_11)
    set_target_properties(test_channel_disable_unsupported PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_channel_disable_unsupported PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_channel_disable_unsupported PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_channel_disable_unsupported mock_ir_provider)
    ams_mel_warnings(test_channel_disable_unsupported)
    add_test(NAME channel_disable_unsupported COMMAND test_channel_disable_unsupported)

    add_executable(test_channel_disable_image tests/test_channel_disable_image.c)
    target_compile_features(test_channel_disable_image PRIVATE c_std_11)
    set_target_properties(test_channel_disable_image PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_channel_disable_image PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_channel_disable_image PRIVATE
        ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_channel_disable_image mock_ir_provider)
    ams_mel_warnings(test_channel_disable_image)
    foreach(case IN ITEMS cycles fail refuse unknown throw inflight concurrent-stop concurrent-close
            reentry reentry-close reentry-close-result deferred-detach start-close wrong-concrete)
        add_test(NAME channel_disable_acquisition_${case} COMMAND test_channel_disable_image ${case})
        set_tests_properties(channel_disable_acquisition_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_channel_disable_instrumentation tests/test_channel_disable_instrumentation.c)
    target_compile_features(test_channel_disable_instrumentation PRIVATE c_std_11)
    set_target_properties(test_channel_disable_instrumentation PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_channel_disable_instrumentation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_channel_disable_instrumentation PRIVATE
        ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_channel_disable_instrumentation mock_ir_provider)
    ams_mel_warnings(test_channel_disable_instrumentation)
    foreach(case never cycles metadata-late requests fail refuse not-implemented bad-pointer unknown
            throw-before throw-after enable-throw-before enable-throw-after detach-fail sticky-detach
            close-retry deferred-detach deferred-sticky reentry enable-close disable-close concurrent-enable
            concurrent-disable handoff comms-pending comms-close-comms comms-close-reports
            comms-handoff comms-transient comms-sticky comms-detach-fail comms-deferred-detach
            comms-report-fail buffer-obligations buffer-unregister-retry)
        add_test(NAME channel_disable_instrumentation_${case}
            COMMAND test_channel_disable_instrumentation ${case})
        set_tests_properties(channel_disable_instrumentation_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_channel_disable_track tests/test_channel_disable_track.c)
    target_compile_features(test_channel_disable_track PRIVATE c_std_11)
    set_target_properties(test_channel_disable_track PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_channel_disable_track PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_channel_disable_track PRIVATE
        ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_channel_disable_track mock_ir_provider)
    ams_mel_warnings(test_channel_disable_track)
    foreach(case never cycles metadata-late requests fail refuse not-implemented bad-pointer unknown
            throw-before throw-after enable-fail enable-throw-before enable-throw-after
            detach-fail sticky-detach close-retry deferred-detach deferred-sticky reentry
            concurrent-enable concurrent-disable handoff-fixed handoff-variable admitted-copy
            update-ready update-throw response-ready response-throw comms-requests comms-handoff
            comms-admitted-copy comms-deferred-detach comms-typed-observer-first
            buffer-obligations buffer-unregister-retry
            comms-common-observer-first comms-report-fail)
        add_test(NAME channel_disable_track_${case} COMMAND test_channel_disable_track ${case})
        set_tests_properties(channel_disable_track_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_channel_disable tests/test_channel_disable.c)
    add_executable(test_channel_buffer_registration tests/test_channel_buffer_registration.c)
    add_executable(test_image_checkout tests/test_image_checkout.c)
    add_executable(test_image_checkout_allocation tests/test_image_checkout_allocation.cpp)
    target_compile_features(test_image_checkout_allocation PRIVATE cxx_std_20)
    target_compile_definitions(test_image_checkout_allocation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_image_checkout_allocation PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_image_checkout_allocation mock_ir_provider)
    ams_mel_warnings(test_image_checkout_allocation)
    add_test(NAME image_checkout_allocation COMMAND test_image_checkout_allocation)
    target_compile_features(test_image_checkout PRIVATE c_std_11)
    set_target_properties(test_image_checkout PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_image_checkout PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_image_checkout PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_image_checkout mock_ir_provider)
    ams_mel_warnings(test_image_checkout)
    foreach(case IN ITEMS normal overflow reentry reentry-bound registration-reentry concurrent-release
            wait-close enable-callback admission-failure fail throw not-supported no-registration no-receiver
            full-acquisition drain-fail drain-provider-fail hold-exhaustion unregister-reentry
            disable-reentry destruction-reentry close-reentry
            result-success result-refusal result-unknown result-throw result-uncertain
            automatic-reentry automatic-refusal)
        add_test(NAME image_checkout_${case} COMMAND test_image_checkout ${case})
        set_tests_properties(image_checkout_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    target_compile_features(test_channel_buffer_registration PRIVATE c_std_11)
    set_target_properties(test_channel_buffer_registration PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_channel_buffer_registration PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_channel_buffer_registration PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_channel_buffer_registration mock_ir_provider)
    ams_mel_warnings(test_channel_buffer_registration)
    foreach(family c2 health stacked image scheduling instrumentation track acquisition)
        foreach(case normal reentry concurrent register-bad-pointer register-fail register-fail-no-retain register-unsupported register-unimplemented register-throw register-retained unregister-fail unregister-throw retain-unregistered)
            add_test(NAME channel_buffer_registration_${family}_${case}
                COMMAND test_channel_buffer_registration ${family} ${case})
            set_tests_properties(channel_buffer_registration_${family}_${case} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()
    foreach(family scheduling instrumentation track acquisition)
        foreach(case IN ITEMS multiple register-unknown unregister-bad-pointer unregister-unsupported
                unregister-unimplemented unregister-unknown unregister-fail-no-retain enable-failed disable-failed)
            add_test(NAME channel_buffer_registration_${family}_${case}
                COMMAND test_channel_buffer_registration ${family} ${case})
            set_tests_properties(channel_buffer_registration_${family}_${case} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()
    foreach(family instrumentation track)
        add_test(NAME channel_buffer_registration_${family}_transient
            COMMAND test_channel_buffer_registration ${family} transient)
        set_tests_properties(channel_buffer_registration_${family}_transient PROPERTIES TIMEOUT 30)
    endforeach()
    foreach(case IN ITEMS cycles full stale inflight bad-base null span negative short oversize
            release-fail release-throw drop packed float octet zero overflow bands rgb)
        add_test(NAME ir_unpacked_${case} COMMAND test_channel_buffer_registration unpacked pixel-${case})
        set_tests_properties(ir_unpacked_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    foreach(case IN ITEMS callback pixel-cycles pixel-full pixel-stale pixel-inflight pixel-bad-base pixel-null pixel-span
            pixel-negative pixel-short pixel-oversize pixel-release-fail pixel-release-throw pixel-detach)
        add_test(NAME channel_buffer_registration_acquisition_${case}
            COMMAND test_channel_buffer_registration acquisition ${case})
        set_tests_properties(channel_buffer_registration_acquisition_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    foreach(case callback unregister-callback callback-fail)
        add_test(NAME channel_buffer_registration_image_${case}
            COMMAND test_channel_buffer_registration image ${case})
        set_tests_properties(channel_buffer_registration_image_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    target_compile_features(test_channel_disable PRIVATE c_std_11)
    set_target_properties(test_channel_disable PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_channel_disable PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_channel_disable PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_channel_disable mock_ir_provider)
    ams_mel_warnings(test_channel_disable)
    foreach(family IN ITEMS c2 health stacked image scheduling)
        foreach(case IN ITEMS never once cycles fail refuse throw reentry close concurrent pending enable-inflight detach-fail failed-detach)
            add_test(NAME channel_disable_${family}_${case} COMMAND test_channel_disable ${family} ${case})
            set_tests_properties(channel_disable_${family}_${case} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()
    foreach(case IN ITEMS not-implemented bad-pointer unknown reenable-close enable-close enable-concurrent pending-failed-detach)
        add_test(NAME channel_disable_scheduling_${case} COMMAND test_channel_disable scheduling ${case})
        set_tests_properties(channel_disable_scheduling_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_test(NAME channel_disable_image_failed_stop COMMAND test_channel_disable image failed-stop)
    set_tests_properties(channel_disable_image_failed_stop PROPERTIES TIMEOUT 30)

    add_executable(test_c2_comms_registration tests/test_c2_comms_registration.c)
    set_target_properties(test_c2_comms_registration PROPERTIES
        C_EXTENSIONS OFF C_STANDARD 11 C_STANDARD_REQUIRED YES)
    target_compile_definitions(test_c2_comms_registration PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_c2_comms_registration PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_c2_comms_registration mock_ir_provider)
    ams_mel_warnings(test_c2_comms_registration)
    foreach(case IN ITEMS open open-fail open-refuse open-throw open-unknown-throw
                          close close-enabled close-fail close-refuse close-throw
                          close-unknown-throw close-detach close-detach-fail
                          close-detach-refuse close-detach-throw close-detach-unknown-throw)
        add_test(NAME c2_comms_registration_${case} COMMAND test_c2_comms_registration ${case})
        set_tests_properties(c2_comms_registration_${case} PROPERTIES TIMEOUT 10)
    endforeach()

    # NATIVE-QA-005: C2 metadata receiver/state lifetime through Close,
    # deferred cleanup, failed detach and concurrent distinct-handle Close.
    add_executable(test_c2_metadata_lifetime tests/test_c2_metadata_lifetime.c)
    set_target_properties(test_c2_metadata_lifetime PROPERTIES
        C_EXTENSIONS OFF C_STANDARD 11 C_STANDARD_REQUIRED YES)
    target_compile_definitions(test_c2_metadata_lifetime PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_c2_metadata_lifetime PRIVATE ams_mel::ams_mel_c Threads::Threads)
    add_dependencies(test_c2_metadata_lifetime mock_ir_provider)
    ams_mel_warnings(test_c2_metadata_lifetime)
    foreach(case IN ITEMS close-after-c2 close-after-c2-enabled close-after-c2-comms
                          close-before-c2 queued-events registration-failure detach-retry
                          detach-retry-metadata-last pending-request pending-request-metadata-last
                          repeated concurrent-close concurrent-graphs
                          construction-allocation-failure construction-system-error)
        add_test(NAME c2_metadata_lifetime_${case} COMMAND test_c2_metadata_lifetime ${case})
        set_tests_properties(c2_metadata_lifetime_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    # The construction failpoint is fixed in the process environment before
    # main runs; the test never calls setenv/unsetenv (no getenv race).
    set_tests_properties(c2_metadata_lifetime_construction-allocation-failure PROPERTIES
        ENVIRONMENT "AMS_MEL_TEST_C2_METADATA_STATE_FAILURE=allocation")
    set_tests_properties(c2_metadata_lifetime_construction-system-error PROPERTIES
        ENVIRONMENT "AMS_MEL_TEST_C2_METADATA_STATE_FAILURE=system-error")

    add_executable(test_channel_comms_metadata tests/test_channel_comms_metadata.c)
    target_compile_features(test_channel_comms_metadata PRIVATE c_std_11)
    set_target_properties(test_channel_comms_metadata PROPERTIES
        C_EXTENSIONS OFF C_STANDARD 11 C_STANDARD_REQUIRED YES)
    target_compile_definitions(test_channel_comms_metadata PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_channel_comms_metadata PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_channel_comms_metadata mock_ir_provider)
    ams_mel_warnings(test_channel_comms_metadata)
    foreach(family IN ITEMS health image stacked acquisition scheduling instrumentation track)
        foreach(case IN ITEMS parity sync refuse fail partial throw null overflow future-only held async async-typed reentry saturation register-reentry disable-fail detach-fail enabled expired concurrent owner-first)
            add_test(NAME comms_metadata_${family}_${case}
                COMMAND test_channel_comms_metadata ${family} ${case})
            set_tests_properties(comms_metadata_${family}_${case} PROPERTIES TIMEOUT 30)
        endforeach()
    endforeach()
    foreach(case IN ITEMS not-implemented bad-pointer unknown)
        add_test(NAME comms_metadata_instrumentation_${case} COMMAND test_channel_comms_metadata instrumentation ${case})
        set_tests_properties(comms_metadata_instrumentation_${case} PROPERTIES TIMEOUT 30)
        add_test(NAME comms_metadata_track_${case} COMMAND test_channel_comms_metadata track ${case})
        set_tests_properties(comms_metadata_track_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    foreach(case IN ITEMS not-implemented bad-pointer unknown scheduling-pending scheduling-deferred-detach scheduling-sticky-disable)
        add_test(NAME comms_metadata_scheduling_${case} COMMAND test_channel_comms_metadata scheduling ${case})
        set_tests_properties(comms_metadata_scheduling_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_test(NAME comms_metadata_image_zero COMMAND test_channel_comms_metadata image zero)
    add_test(NAME comms_metadata_independent_graphs COMMAND test_channel_comms_metadata independent-graphs)

    # IRMEL-ADA-016 StackedImageChannel foundation; one process per scenario.
    add_executable(test_ir_channel_lifecycle tests/test_ir_channel_lifecycle.c)
    target_compile_features(test_ir_channel_lifecycle PRIVATE c_std_11)
    set_target_properties(test_ir_channel_lifecycle PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_channel_lifecycle PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_channel_lifecycle PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_channel_lifecycle mock_ir_provider)
    ams_mel_warnings(test_ir_channel_lifecycle)
    foreach(profile IN ITEMS c2 health instrumentation scheduling track image image-control stacked)
        foreach(mode IN ITEMS cycle bad-pointer fail unsupported unimplemented unknown throw)
            add_test(NAME ir_channel_lifecycle_${profile}_${mode}
                COMMAND test_ir_channel_lifecycle ${profile} ${mode})
            set_tests_properties(ir_channel_lifecycle_${profile}_${mode} PROPERTIES TIMEOUT 25)
        endforeach()
    endforeach()
    add_test(NAME ir_channel_lifecycle_stacked-listener_cycle
        COMMAND test_ir_channel_lifecycle stacked-listener cycle)
    set_tests_properties(ir_channel_lifecycle_stacked-listener_cycle PROPERTIES TIMEOUT 25)

    add_executable(test_ir_stacked_foundation tests/test_ir_stacked_foundation.c)
    target_compile_features(test_ir_stacked_foundation PRIVATE c_std_11)
    set_target_properties(test_ir_stacked_foundation PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_stacked_foundation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_stacked_foundation PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_stacked_foundation mock_ir_provider)
    ams_mel_warnings(test_ir_stacked_foundation)
    foreach(case IN ITEMS enable-reentry capability-reentry discovery-zero pending-both deferred-detach-fail return-fail empty discovery-throw open-enable-close close-before-enable depth-zero depth-max
            parent-first detach-throw enable-fail enable-throw disable-fail disable-throw detach-fail
            enabled-detach-fail open-failures open-detach-fail open-exception-detach-fail
            invalid common pending accounting send-exception
            result-success result-disable-fail result-throw result-fail result-bad-pointer
            result-not-supported result-not-implemented result-unknown ticket-success ticket-fail ticket-discard
            ticket-boundaries ticket-listener)
        add_test(NAME ir_stacked_foundation_${case}
            COMMAND test_ir_stacked_foundation ${case})
        set_tests_properties(ir_stacked_foundation_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_stack_listener tests/test_ir_stack_listener.c)
    target_compile_features(test_ir_stack_listener PRIVATE c_std_11)
    set_target_properties(test_ir_stack_listener PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_stack_listener PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_stack_listener PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_stack_listener mock_ir_provider)
    ams_mel_warnings(test_ir_stack_listener)
    foreach(case IN ITEMS thread:overflow thread:fifo :malformed :fail :throw -refused :reentrant :detach-result)
        string(REPLACE ":" "_" name "${case}")
        add_test(NAME ir_stack_listener_${name} COMMAND test_ir_stack_listener "stack-listener${case}")
        set_tests_properties(ir_stack_listener_${name} PROPERTIES TIMEOUT 20)
    endforeach()
    foreach(case IN ITEMS overflow malformed max refusal throw deferred saturated unsafe inactive mismatched dispose wrap)
        add_test(NAME ir_stack_automatic_release_${case} COMMAND test_ir_stack_listener "stack-listener:observe-${case}")
        set_tests_properties(ir_stack_automatic_release_${case} PROPERTIES TIMEOUT 20)
    endforeach()
    foreach(case IN ITEMS one two refusal throw)
        add_test(NAME ir_stack_interop_${case} COMMAND test_ir_stack_listener "interop-${case}")
        set_tests_properties(ir_stack_interop_${case} PROPERTIES TIMEOUT 20)
    endforeach()

    add_executable(test_ir_stacked_layout tests/stacked_layout_probe.c)
    target_compile_features(test_ir_stacked_layout PRIVATE c_std_11)
    set_target_properties(test_ir_stacked_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_stacked_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_stacked_layout)
    add_test(NAME ir_stacked_layout COMMAND test_ir_stacked_layout)

    add_executable(test_ir_detach_result_layout tests/detach_result_layout_probe.c)
    target_compile_features(test_ir_detach_result_layout PRIVATE c_std_11)
    set_target_properties(test_ir_detach_result_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_detach_result_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_detach_result_layout)
    add_test(NAME ir_detach_result_layout COMMAND test_ir_detach_result_layout)

    # IRMEL-ADA-011 SchedulingChannel foundation; one process per scenario.
    add_executable(test_ir_scheduling_track tests/test_ir_scheduling_track.c)
    target_compile_features(test_ir_scheduling_track PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_track PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_track PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_track PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_scheduling_track mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_track)
    foreach(case IN ITEMS success fail not-supported not-implemented unsupported invalid-state
            null malformed invalid-future invalid-return exec-throw future-throw delayed reentry closure observer-close concurrent-close failed
            post-allocation post-worker-launch detach-fail pre-allocation pre-worker-launch pre-after-claim pre-detach
            pre-return-allocation pre-return-worker-launch pre-return-after-claim pre-return-detach
            pre-comms-allocation pre-comms-worker-launch pre-comms-after-claim pre-comms-detach return-invalid-future comms-invalid-future)
        add_test(NAME ir_scheduling_track_${case} COMMAND test_ir_scheduling_track ${case})
        set_tests_properties(ir_scheduling_track_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_track_layout tests/scheduling_track_layout_probe.c)
    target_compile_features(test_ir_scheduling_track_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_track_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_scheduling_track_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_scheduling_track_layout)
    add_test(NAME ir_scheduling_track_layout COMMAND test_ir_scheduling_track_layout)
    add_test(NAME ir_scheduling_track_resource COMMAND test_ir_scheduling_track resource)
    set_tests_properties(ir_scheduling_track_resource PROPERTIES TIMEOUT 60)
    add_executable(test_ir_scheduling_prioritized tests/test_ir_scheduling_prioritized.c)
    target_compile_features(test_ir_scheduling_prioritized PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_prioritized PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_prioritized PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_prioritized PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_scheduling_prioritized mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_prioritized)
    foreach(case IN ITEMS fidelity invalid-input none rejected expired accepted mel-error null unowned bad-enum
            invalid-future send-throw future-throw reentry concurrent-close observer-close resource
            detach-fail post-publication pre-allocation pre-after-claim pre-worker-launch pre-detach)
        add_test(NAME ir_scheduling_prioritized_${case} COMMAND test_ir_scheduling_prioritized ${case})
        set_tests_properties(ir_scheduling_prioritized_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_prioritized_layout tests/scheduling_prioritized_layout_probe.c)
    target_compile_features(test_ir_scheduling_prioritized_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_prioritized_layout PROPERTIES C_EXTENSIONS OFF)
    ams_mel_warnings(test_ir_scheduling_prioritized_layout)
    target_include_directories(test_ir_scheduling_prioritized_layout PRIVATE include)
    add_test(NAME ir_scheduling_prioritized_layout COMMAND test_ir_scheduling_prioritized_layout)
    add_executable(test_prioritized_conversion tests/test_prioritized_conversion.cpp)
    target_compile_features(test_prioritized_conversion PRIVATE cxx_std_20)
    target_include_directories(test_prioritized_conversion PRIVATE src include)
    target_include_directories(test_prioritized_conversion SYSTEM PRIVATE
        vendor/ir-mel/include vendor/common-mel/include vendor/ams-math/include)
    ams_mel_warnings(test_prioritized_conversion)
    add_test(NAME ir_scheduling_prioritized_conversion COMMAND test_prioritized_conversion)
    add_executable(test_ir_scheduling_scan tests/test_ir_scheduling_scan.c)
    target_compile_features(test_ir_scheduling_scan PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_scan PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_scan PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_scan PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_scheduling_scan mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_scan)
    foreach(case IN ITEMS success fail not-supported not-implemented unsupported invalid-state
            null malformed invalid-future invalid-return exec-throw future-throw delayed reentry closure observer-close concurrent-close failed
            post-allocation post-worker-launch detach-fail pre-allocation pre-worker-launch pre-after-claim pre-detach
            pre-return-allocation pre-return-worker-launch pre-return-after-claim pre-return-detach
            pre-comms-allocation pre-comms-worker-launch pre-comms-after-claim pre-comms-detach return-invalid-future comms-invalid-future)
        add_test(NAME ir_scheduling_scan_${case} COMMAND test_ir_scheduling_scan ${case})
        set_tests_properties(ir_scheduling_scan_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_scan_layout tests/scheduling_scan_layout_probe.c)
    target_compile_features(test_ir_scheduling_scan_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_scan_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_scheduling_scan_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_scheduling_scan_layout)
    add_test(NAME ir_scheduling_scan_layout COMMAND test_ir_scheduling_scan_layout)
    add_executable(test_ir_scheduling_stare tests/test_ir_scheduling_stare.c)
    target_compile_features(test_ir_scheduling_stare PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_stare PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_stare PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_stare PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_scheduling_stare mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_stare)
    foreach(case IN ITEMS success fail not-supported not-implemented unsupported invalid-state
            null malformed invalid-future invalid-return exec-throw future-throw delayed reentry closure observer-close concurrent-close failed
            post-allocation post-worker-launch detach-fail pre-allocation pre-worker-launch pre-after-claim pre-detach
            pre-return-allocation pre-return-worker-launch pre-return-after-claim pre-return-detach
            pre-comms-allocation pre-comms-worker-launch pre-comms-after-claim pre-comms-detach return-invalid-future comms-invalid-future)
        add_test(NAME ir_scheduling_stare_${case} COMMAND test_ir_scheduling_stare ${case})
        set_tests_properties(ir_scheduling_stare_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_stare_layout tests/scheduling_stare_layout_probe.c)
    target_compile_features(test_ir_scheduling_stare_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_stare_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_scheduling_stare_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_scheduling_stare_layout)
    add_test(NAME ir_scheduling_stare_layout COMMAND test_ir_scheduling_stare_layout)
    add_executable(test_ir_scheduling_abort tests/test_ir_scheduling_abort.c)
    target_compile_features(test_ir_scheduling_abort PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_abort PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_abort PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_abort PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_scheduling_abort mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_abort)
    foreach(case IN ITEMS success fail not-supported not-implemented unsupported invalid-state
            null invalid-return exec-throw future-throw delayed reentry closure observer-close concurrent-close failed
            post-allocation post-worker-launch)
        add_test(NAME ir_scheduling_abort_${case} COMMAND test_ir_scheduling_abort ${case})
        set_tests_properties(ir_scheduling_abort_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_abort_layout tests/scheduling_abort_layout_probe.c)
    target_compile_features(test_ir_scheduling_abort_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_abort_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_scheduling_abort_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_scheduling_abort_layout)
    add_test(NAME ir_scheduling_abort_layout COMMAND test_ir_scheduling_abort_layout)
    add_executable(test_scan_conversion tests/test_scan_conversion.cpp)
    add_executable(test_track_conversion tests/test_track_conversion.cpp)
    target_compile_features(test_track_conversion PRIVATE cxx_std_20)
    target_include_directories(test_track_conversion PRIVATE src include)
    target_include_directories(test_track_conversion SYSTEM PRIVATE
        vendor/ir-mel/include vendor/common-mel/include vendor/ams-math/include)
    ams_mel_warnings(test_track_conversion)
    add_test(NAME ir_scheduling_track_conversion COMMAND test_track_conversion)
    target_compile_features(test_scan_conversion PRIVATE cxx_std_20)
    target_include_directories(test_scan_conversion PRIVATE src include)
    target_include_directories(test_scan_conversion SYSTEM PRIVATE
        vendor/ir-mel/include vendor/common-mel/include vendor/ams-math/include)
    ams_mel_warnings(test_scan_conversion)
    add_test(NAME ir_scheduling_scan_conversion COMMAND test_scan_conversion)
    add_executable(test_stare_conversion tests/test_stare_conversion.cpp)
    target_compile_features(test_stare_conversion PRIVATE cxx_std_20)
    target_include_directories(test_stare_conversion PRIVATE src include)
    target_include_directories(test_stare_conversion SYSTEM PRIVATE
        vendor/ir-mel/include vendor/common-mel/include vendor/ams-math/include)
    ams_mel_warnings(test_stare_conversion)
    add_test(NAME ir_scheduling_stare_conversion COMMAND test_stare_conversion)

    add_executable(test_task_info_conversion tests/test_task_info_conversion.cpp)
    target_compile_features(test_task_info_conversion PRIVATE cxx_std_20)
    target_include_directories(test_task_info_conversion PRIVATE src include
        vendor/ir-mel/include vendor/common-mel/include vendor/ams-math/include)
    ams_mel_warnings(test_task_info_conversion)
    add_test(NAME ir_scheduling_abort_conversion COMMAND test_task_info_conversion)

    add_executable(test_ir_scheduling_foundation tests/test_ir_scheduling_foundation.c)
    target_compile_features(test_ir_scheduling_foundation PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_foundation PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_foundation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_foundation PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_scheduling_foundation mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_foundation)
    foreach(case IN ITEMS open-enable-close close-before-enable depth-zero depth-max
            parent-first enable-fail enable-throw disable-fail disable-throw detach-fail
            enabled-detach-fail open-failures open-detach-fail open-exception-detach-fail
            invalid common pending accounting send-exception)
        add_test(NAME ir_scheduling_foundation_${case}
            COMMAND test_ir_scheduling_foundation ${case})
        set_tests_properties(ir_scheduling_foundation_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_layout tests/scheduling_layout_probe.c)
    target_compile_features(test_ir_scheduling_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_scheduling_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_scheduling_layout)
    add_test(NAME ir_scheduling_layout COMMAND test_ir_scheduling_layout)

    # IRMEL-ADA-012 opt-in Scheduling ExecuteTaskAck reception, compiled as C;
    # one process per scenario. The in-flight teardown case leaves a
    # deliberately non-quiescing provider thread joined only at library unload.
    add_executable(test_ir_scheduling_execute_task_ack
        tests/test_ir_scheduling_execute_task_ack.c)
    target_compile_features(test_ir_scheduling_execute_task_ack PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_execute_task_ack PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_execute_task_ack PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_execute_task_ack PRIVATE ams_mel::ams_mel_c
        ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_scheduling_execute_task_ack mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_execute_task_ack)
    foreach(case IN ITEMS fidelity attached-sync enabled register-not-supported register-fail
            register-not-implemented register-unknown register-throw failed-owner invalid
            capacity-one fifo close-wakes drain-after-close owner-closed-first parent-first
            late common pending pending-detach-fail detach-fail in-flight)
        add_test(NAME ir_scheduling_execute_task_ack_${case}
            COMMAND test_ir_scheduling_execute_task_ack ${case})
        set_tests_properties(ir_scheduling_execute_task_ack_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_execute_task_ack_layout
        tests/scheduling_execute_task_ack_layout_probe.c)
    target_compile_features(test_ir_scheduling_execute_task_ack_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_execute_task_ack_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_scheduling_execute_task_ack_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_scheduling_execute_task_ack_layout)
    add_test(NAME ir_scheduling_execute_task_ack_layout
        COMMAND test_ir_scheduling_execute_task_ack_layout)

    # IRMEL-ADA-013 opt-in Scheduling TaskExecutingRep reception, alone and
    # together with ExecuteTaskAck, compiled as C; one process per scenario.
    # The in-flight cases leave deliberately non-quiescing provider threads
    # joined only at library unload.
    add_executable(test_ir_scheduling_task_executing
        tests/test_ir_scheduling_task_executing.c)
    target_compile_features(test_ir_scheduling_task_executing PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_task_executing PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_task_executing PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_task_executing PRIVATE ams_mel::ams_mel_c
        ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_ir_scheduling_task_executing mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_task_executing)
    foreach(case IN ITEMS fidelity enums invalid-enums attached-sync enabled
            register-not-supported register-fail register-not-implemented register-unknown
            register-throw failed-owner invalid capacity-one fifo close-wakes drain-after-close
            owner-closed-first parent-first late common pending pending-detach-fail detach-fail
            in-flight both-report-first both-ack-first both-sync both-close-wakes both-late
            both-in-flight both-detach-fail)
        add_test(NAME ir_scheduling_task_executing_${case}
            COMMAND test_ir_scheduling_task_executing ${case})
        set_tests_properties(ir_scheduling_task_executing_${case} PROPERTIES TIMEOUT 60)
    endforeach()
    add_executable(test_ir_scheduling_task_executing_layout
        tests/scheduling_task_executing_layout_probe.c)
    target_compile_features(test_ir_scheduling_task_executing_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_task_executing_layout PROPERTIES C_EXTENSIONS OFF)
    target_link_libraries(test_ir_scheduling_task_executing_layout PRIVATE ams_mel::ams_mel_c)
    ams_mel_warnings(test_ir_scheduling_task_executing_layout)
    add_test(NAME ir_scheduling_task_executing_layout
        COMMAND test_ir_scheduling_task_executing_layout)
    add_executable(test_ir_scheduling_schedule_created tests/test_ir_scheduling_schedule_created.c)
    target_compile_features(test_ir_scheduling_schedule_created PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_schedule_created PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_schedule_created PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_schedule_created PRIVATE ams_mel::ams_mel_c
        Threads::Threads ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_scheduling_schedule_created mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_schedule_created)
    add_executable(test_ir_scheduling_schedule_created_layout tests/scheduling_schedule_created_layout_probe.c)
    target_compile_features(test_ir_scheduling_schedule_created_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_schedule_created_layout PROPERTIES C_EXTENSIONS OFF)
    target_include_directories(test_ir_scheduling_schedule_created_layout PRIVATE include)
    ams_mel_warnings(test_ir_scheduling_schedule_created_layout)
    add_test(NAME ir_scheduling_created_layout COMMAND test_ir_scheduling_schedule_created_layout)
    foreach(case IN ITEMS sched-created-sync sched-created-saturate sched-created-wake
            sched-created-copy sched-created-unpin sched-both-sync sched-created-detach-fail sched-created-throw
            sched-created-unknown sched-created-not-supported sched-created-not-implemented
            sched-created-bad-pointer sched-created-fail)
        add_test(NAME ir_scheduling_created_${case}
            COMMAND test_ir_scheduling_schedule_created ${case})
        set_tests_properties(ir_scheduling_created_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_ir_scheduling_update_track_list tests/test_ir_scheduling_update_track_list.c)
    target_compile_features(test_ir_scheduling_update_track_list PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_update_track_list PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_update_track_list PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_update_track_list PRIVATE ams_mel::ams_mel_c
        Threads::Threads ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_scheduling_update_track_list mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_update_track_list)
    add_executable(test_ir_scheduling_update_layout tests/scheduling_update_track_list_layout_probe.c)
    target_compile_features(test_ir_scheduling_update_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_update_layout PROPERTIES C_EXTENSIONS OFF)
    target_include_directories(test_ir_scheduling_update_layout PRIVATE include)
    ams_mel_warnings(test_ir_scheduling_update_layout)
    add_test(NAME ir_scheduling_update_layout COMMAND test_ir_scheduling_update_layout)
    foreach(case IN ITEMS sched-update-sync sched-update-saturate sched-update-wake
            sched-update-unpin sched-update-close-copy sched-update-overlap sched-both-sync sched-update-detach-fail
            sched-update-throw sched-update-unknown sched-update-not-supported
            sched-update-not-implemented sched-update-bad-pointer sched-update-fail
            sched-prioritized-update-independent)
        add_test(NAME ir_scheduling_update_${case}
            COMMAND test_ir_scheduling_update_track_list ${case})
        set_tests_properties(ir_scheduling_update_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_ir_scheduling_task_events tests/test_ir_scheduling_task_events.c)
    target_compile_features(test_ir_scheduling_task_events PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_task_events PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_task_events PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_task_events PRIVATE ams_mel::ams_mel_c
        Threads::Threads ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_scheduling_task_events mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_task_events)
    add_executable(test_ir_scheduling_events_layout tests/scheduling_task_events_layout_probe.c)
    target_compile_features(test_ir_scheduling_events_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_events_layout PROPERTIES C_EXTENSIONS OFF)
    target_include_directories(test_ir_scheduling_events_layout PRIVATE include)
    ams_mel_warnings(test_ir_scheduling_events_layout)
    add_test(NAME ir_scheduling_events_layout COMMAND test_ir_scheduling_events_layout)
    foreach(case IN ITEMS sched-events-sync sched-events-saturate sched-events-wake
            sched-events-unpin sched-events-close-copy sched-events-overlap
            sched-both-all-events sched-both-events-drain sched-events-detach-fail
            sched-events-throw sched-events-unknown sched-events-not-supported
            sched-events-not-implemented sched-events-bad-pointer sched-events-fail
            sched-events-commands)
        add_test(NAME ir_scheduling_events_${case}
            COMMAND test_ir_scheduling_task_events ${case})
        set_tests_properties(ir_scheduling_events_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_ir_scheduling_scan_performance tests/test_ir_scheduling_scan_performance.c)
    target_compile_features(test_ir_scheduling_scan_performance PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_scan_performance PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_scheduling_scan_performance PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_scheduling_scan_performance PRIVATE ams_mel::ams_mel_c
        Threads::Threads ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_scheduling_scan_performance mock_ir_provider)
    ams_mel_warnings(test_ir_scheduling_scan_performance)
    foreach(case IN ITEMS common-meta-scheduling-seven common-meta-scheduling-seven-close-common
            common-meta-scheduling-seven-detach-result)
        add_test(NAME comms_metadata_${case} COMMAND test_ir_scheduling_scan_performance ${case})
        set_tests_properties(comms_metadata_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    foreach(case IN ITEMS registration020-scheduling-metadata registration020-unregister-fail-metadata)
        add_test(NAME scheduling_buffer_${case} COMMAND test_ir_scheduling_scan_performance ${case})
        set_tests_properties(scheduling_buffer_${case} PROPERTIES TIMEOUT 30)
    endforeach()
    add_executable(test_ir_scheduling_performance_layout tests/scheduling_scan_performance_layout_probe.c)
    target_compile_features(test_ir_scheduling_performance_layout PRIVATE c_std_11)
    set_target_properties(test_ir_scheduling_performance_layout PROPERTIES C_EXTENSIONS OFF)
    target_include_directories(test_ir_scheduling_performance_layout PRIVATE include)
    ams_mel_warnings(test_ir_scheduling_performance_layout)
    add_test(NAME ir_scheduling_performance_layout COMMAND test_ir_scheduling_performance_layout)
    foreach(case IN ITEMS sched-performance-sync sched-performance-saturate sched-performance-wake
            sched-performance-unpin sched-performance-close-copy sched-performance-overlap
            sched-both-all-events sched-both-events-drain sched-performance-detach-fail
            sched-performance-throw sched-performance-unknown sched-performance-not-supported
            sched-performance-not-implemented sched-performance-bad-pointer sched-performance-fail
            sched-performance-commands sched-disable031-metadata)
        add_test(NAME ir_scheduling_performance_${case}
            COMMAND test_ir_scheduling_scan_performance ${case})
        set_tests_properties(ir_scheduling_performance_${case} PROPERTIES TIMEOUT 30)
    endforeach()

    add_executable(test_ir_track_metadata tests/test_ir_track_metadata.c)
    target_compile_features(test_ir_track_metadata PRIVATE c_std_11)
    set_target_properties(test_ir_track_metadata PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_track_metadata PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_track_metadata PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_track_metadata mock_ir_provider)
    ams_mel_warnings(test_ir_track_metadata)
    add_test(NAME ir_track_metadata_contract COMMAND test_ir_track_metadata)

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


    add_executable(test_diagnostic_allocation
        tests/test_diagnostic_allocation.cpp)
    target_compile_features(test_diagnostic_allocation PRIVATE cxx_std_20)
    target_compile_definitions(test_diagnostic_allocation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_diagnostic_allocation PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_diagnostic_allocation mock_ir_provider)
    ams_mel_warnings(test_diagnostic_allocation)
    add_test(NAME diagnostic_allocation COMMAND test_diagnostic_allocation)

    # NATIVE-QA-002 deterministic regression for exit-time provider unload.
    add_executable(test_unload_quiescence tests/test_unload_quiescence.c)
    target_compile_features(test_unload_quiescence PRIVATE c_std_11)
    set_target_properties(test_unload_quiescence PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_unload_quiescence PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_unload_quiescence PRIVATE
        ams_mel::ams_mel_c ${CMAKE_DL_LIBS} Threads::Threads)
    add_dependencies(test_unload_quiescence mock_ir_provider)
    ams_mel_warnings(test_unload_quiescence)
    foreach(case IN ITEMS worker-unload main-unload retained repeated early-exit-detected
            sealed-late-unload exit-ordering pending-exit provider-code-retired concurrent-mock-unload
            expired-lifetime-sink)
        add_test(NAME unload_quiescence_${case} COMMAND test_unload_quiescence ${case})
        set_tests_properties(unload_quiescence_${case} PROPERTIES TIMEOUT 60)
    endforeach()
endif()

install(TARGETS ams_mel_c EXPORT ams_mel_cTargets
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(DIRECTORY include/ DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
install(FILES LICENSE DESTINATION ${CMAKE_INSTALL_DATADIR}/licenses/ams_mel_c)
foreach(upstream IN ITEMS common-mel ir-mel ams-math rf-mel ams-vita)
    install(FILES vendor/${upstream}/LICENSE vendor/${upstream}/INTENT.md
        DESTINATION
        ${CMAKE_INSTALL_DATADIR}/licenses/ams_mel_c/upstream/${upstream})
endforeach()
install(FILES vendor/boost-1.83.0/LICENSE_1_0.txt
    DESTINATION ${CMAKE_INSTALL_DATADIR}/licenses/ams_mel_c/upstream/boost-1.83.0)
install(EXPORT ams_mel_cTargets NAMESPACE ams_mel::
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/ams_mel_c)
configure_package_config_file(cmake/ams_mel_cConfig.cmake.in
    ${CMAKE_CURRENT_BINARY_DIR}/ams_mel_cConfig.cmake
    INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/ams_mel_c)
write_basic_package_version_file(
    ${CMAKE_CURRENT_BINARY_DIR}/ams_mel_cConfigVersion.cmake
    VERSION ${PROJECT_VERSION} COMPATIBILITY ExactVersion)
install(FILES
    ${CMAKE_CURRENT_BINARY_DIR}/ams_mel_cConfig.cmake
    ${CMAKE_CURRENT_BINARY_DIR}/ams_mel_cConfigVersion.cmake
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/ams_mel_c)

if(AMS_MEL_BUILD_TESTS)
    add_executable(test_ir_buffer tests/test_ir_buffer.c)
    target_compile_features(test_ir_buffer PRIVATE c_std_11)
    set_target_properties(test_ir_buffer PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_ir_buffer PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_buffer PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_ir_buffer mock_ir_provider)
    ams_mel_warnings(test_ir_buffer)
    add_test(NAME ir_buffer_foundation COMMAND test_ir_buffer)
    foreach(case IN ITEMS base interior last null boundary outside throw)
        add_test(NAME ir_buffer_addresses_${case} COMMAND test_ir_buffer foundation-address052-${case})
    endforeach()
    add_test(NAME ir_buffer_addresses_first_getter_throw COMMAND test_ir_buffer foundation-info-throw)
    add_test(NAME ir_buffer_addresses_retained COMMAND test_ir_buffer foundation-address052-retained)
    add_executable(test_ir_buffer_allocation tests/test_ir_buffer_allocation.cpp)
    target_compile_features(test_ir_buffer_allocation PRIVATE cxx_std_20)
    target_compile_definitions(test_ir_buffer_allocation PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_ir_buffer_allocation PRIVATE ams_mel::ams_mel_c)
    add_dependencies(test_ir_buffer_allocation mock_ir_provider)
    ams_mel_warnings(test_ir_buffer_allocation)
    add_test(NAME ir_buffer_allocation COMMAND test_ir_buffer_allocation)

    if(AMS_MEL_TEST_SANITIZER STREQUAL "thread" AND CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
        # These four fixtures intentionally replace global new/delete for the
        # executable and its DSOs. Clang's static TSan C++ archive supplies
        # strong definitions of the same symbols; its shared TSan runtime
        # allows the fixture overrides while retaining malloc/free interception.
        execute_process(COMMAND "${CMAKE_CXX_COMPILER}" "-print-file-name=libclang_rt.tsan-${CMAKE_SYSTEM_PROCESSOR}.so"
            OUTPUT_VARIABLE ams_mel_tsan_runtime OUTPUT_STRIP_TRAILING_WHITESPACE
            COMMAND_ERROR_IS_FATAL ANY)
        if(NOT IS_ABSOLUTE "${ams_mel_tsan_runtime}" OR NOT EXISTS "${ams_mel_tsan_runtime}")
            message(FATAL_ERROR "Shared Clang TSan runtime not found: ${ams_mel_tsan_runtime}")
        endif()
        get_filename_component(ams_mel_tsan_runtime_dir "${ams_mel_tsan_runtime}" DIRECTORY)
        foreach(allocation_test IN ITEMS test_diagnostic_allocation test_image_checkout_allocation
                test_ir_buffer_allocation test_ir_discovery_allocation)
            target_link_options(${allocation_test} PRIVATE -shared-libsan)
            set_property(TARGET ${allocation_test} APPEND PROPERTY BUILD_RPATH "${ams_mel_tsan_runtime_dir}")
        endforeach()
    endif()
    add_executable(test_waveform_stream_headers tests/waveform_stream_header_probe.cpp)
    target_compile_features(test_waveform_stream_headers PRIVATE cxx_std_20)
    target_include_directories(test_waveform_stream_headers SYSTEM PRIVATE ${ams_mel_rf_data_vendor_roots})
    ams_mel_warnings(test_waveform_stream_headers)
    add_test(NAME rf-waveform-stream-headers COMMAND test_waveform_stream_headers)
    add_executable(test_rf_job_waveform_stream tests/test_rf_job_waveform_stream.c)
    target_compile_features(test_rf_job_waveform_stream PRIVATE c_std_11)
    set_target_properties(test_rf_job_waveform_stream PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_waveform_stream PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_waveform_stream PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_waveform_stream mock_rf_provider)
    ams_mel_warnings(test_rf_job_waveform_stream)
    add_test(NAME rf-job-waveform-stream COMMAND test_rf_job_waveform_stream)
    add_executable(test_user_context_headers tests/user_context_header_probe.cpp)
    target_compile_features(test_user_context_headers PRIVATE cxx_std_20)
    target_include_directories(test_user_context_headers SYSTEM PRIVATE ${ams_mel_rf_data_vendor_roots})
    ams_mel_warnings(test_user_context_headers)
    add_test(NAME rf-user-context-headers COMMAND test_user_context_headers)
    add_executable(test_rf_job_user_context tests/test_rf_job_user_context.c)
    target_compile_features(test_rf_job_user_context PRIVATE c_std_11)
    set_target_properties(test_rf_job_user_context PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_rf_job_user_context PRIVATE
        AMS_MEL_TEST_MOCK_RF_PROVIDER="$<TARGET_FILE:mock_rf_provider>")
    target_link_libraries(test_rf_job_user_context PRIVATE ams_mel::ams_mel_c ${CMAKE_DL_LIBS})
    add_dependencies(test_rf_job_user_context mock_rf_provider)
    ams_mel_warnings(test_rf_job_user_context)
    add_test(NAME rf-job-user-context COMMAND test_rf_job_user_context)

    add_executable(test_shutdown_wrapper tests/test_shutdown_wrapper.c)
    target_compile_features(test_shutdown_wrapper PRIVATE c_std_11)
    set_target_properties(test_shutdown_wrapper PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(test_shutdown_wrapper PRIVATE
        AMS_MEL_TEST_MOCK_PROVIDER="$<TARGET_FILE:mock_ir_provider>")
    target_link_libraries(test_shutdown_wrapper PRIVATE
        ams_mel::ams_mel_c Threads::Threads -Wl,--wrap=ams_mel_shutdown)
    add_dependencies(test_shutdown_wrapper mock_ir_provider)
    ams_mel_warnings(test_shutdown_wrapper)
    function(ams_mel_add_shutdown_wrapper_case scenario status log normal retention)
        add_test(NAME shutdown_wrapper_${scenario} COMMAND ${CMAKE_COMMAND}
            "-Dprogram=$<TARGET_FILE:test_shutdown_wrapper>" "-Dscenario=${scenario}"
            "-Dexpected_status=${status}" "-Dexpected_log=${log}" "-Dnormal_exit=${normal}"
            "-Dexpected_retention=${retention}" -P "${CMAKE_CURRENT_SOURCE_DIR}/tests/check_shutdown_wrapper.cmake")
        set_tests_properties(shutdown_wrapper_${scenario} PROPERTIES TIMEOUT 45)
    endfunction()
    ams_mel_add_shutdown_wrapper_case(drain 0 "fixture bounded fence: established" TRUE FALSE)
    ams_mel_add_shutdown_wrapper_case(unexpected 71 "fixture bounded fence: timed out" FALSE FALSE)
    ams_mel_add_shutdown_wrapper_case(expected 0 "shutdown fence not established at exit" TRUE TRUE)
    ams_mel_add_shutdown_wrapper_case(expected-status 23 "shutdown fence not established at exit" TRUE TRUE)
    ams_mel_add_shutdown_wrapper_case(error 71 "unexpected shutdown outcome at exit" FALSE FALSE)
    ams_mel_add_shutdown_wrapper_case(error-status 23 "unexpected shutdown outcome at exit" FALSE FALSE)
    ams_mel_add_shutdown_wrapper_case(missing-retention 71 "unexpected shutdown outcome at exit" FALSE FALSE)

    # NATIVE-QA-002: every compiled-C contract executable that links the
    # contract-test facade waits for exit-time provider-unload quiescence
    # after main returns (see tests/unload_quiescence.c). One shared wrapper,
    # not a per-test or per-family workaround. NATIVE-QA-007: applied after
    # the last test executable is declared, so no later target is missed.
    add_library(ams_mel_test_unload_quiescence STATIC tests/unload_quiescence.c)
    target_compile_features(ams_mel_test_unload_quiescence PRIVATE c_std_11)
    set_target_properties(ams_mel_test_unload_quiescence PROPERTIES C_EXTENSIONS OFF)
    # The wrapper calls into the facade: link it ahead of the facade so GNU ld
    # with --as-needed (GCC default on Debian) resolves the probe.
    target_link_libraries(ams_mel_test_unload_quiescence PUBLIC ams_mel::ams_mel_c)
    ams_mel_warnings(ams_mel_test_unload_quiescence)
    get_property(ams_mel_all_targets DIRECTORY PROPERTY BUILDSYSTEM_TARGETS)
    set(ams_mel_unload_wrapped 0)
    foreach(candidate IN LISTS ams_mel_all_targets)
        get_target_property(candidate_type ${candidate} TYPE)
        get_target_property(candidate_links ${candidate} LINK_LIBRARIES)
        if(candidate_type STREQUAL "EXECUTABLE" AND candidate_links AND
           "ams_mel::ams_mel_c" IN_LIST candidate_links)
            target_link_libraries(${candidate} PRIVATE
                -Wl,--wrap=main ams_mel_test_unload_quiescence)
            math(EXPR ams_mel_unload_wrapped "${ams_mel_unload_wrapped} + 1")
        endif()
    endforeach()
    message(STATUS "NATIVE-QA-002 unload quiescence wrapper: ${ams_mel_unload_wrapped} executables")
    include(tests/retained_provider_scenarios.cmake)
endif()
