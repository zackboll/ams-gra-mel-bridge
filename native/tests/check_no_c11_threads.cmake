# NATIVE-QA-004 regression control (provider-free, runs in ordinary CTest).
# glibc's C11 thrd_create/thrd_join bypass every installed sanitizer's
# pthread interceptors, so a native contract test started with them crashes
# under ThreadSanitizer before reaching MEL code. Native tests must use
# tests/test_thread.h instead. Only tests/tsan-runtime/ may name the C11 API,
# because its probe deliberately reproduces the runtime limitation.
if(NOT DEFINED AMS_MEL_TEST_SOURCE_DIR)
    message(FATAL_ERROR "AMS_MEL_TEST_SOURCE_DIR is required")
endif()
file(GLOB_RECURSE sources LIST_DIRECTORIES false
    "${AMS_MEL_TEST_SOURCE_DIR}/*.c" "${AMS_MEL_TEST_SOURCE_DIR}/*.h"
    "${AMS_MEL_TEST_SOURCE_DIR}/*.cpp" "${AMS_MEL_TEST_SOURCE_DIR}/*.hpp")
set(violations "")
set(scanned 0)
foreach(source IN LISTS sources)
    file(RELATIVE_PATH relative "${AMS_MEL_TEST_SOURCE_DIR}" "${source}")
    if(relative MATCHES "^tsan-runtime/")
        continue()
    endif()
    math(EXPR scanned "${scanned} + 1")
    file(STRINGS "${source}" lines REGEX
        "(#[ \t]*include[ \t]*<threads\\.h>|(^|[^A-Za-z0-9_])(thrd_create|thrd_join|thrd_detach)[ \t]*\\()")
    foreach(line IN LISTS lines)
        string(STRIP "${line}" line)
        list(APPEND violations "${relative}: ${line}")
    endforeach()
endforeach()
if(scanned EQUAL 0)
    message(FATAL_ERROR "no native test sources scanned under ${AMS_MEL_TEST_SOURCE_DIR}")
endif()
if(violations)
    list(JOIN violations "\n  " text)
    message(FATAL_ERROR
        "C11 thread lifecycle API in native tests (use tests/test_thread.h):\n  ${text}")
endif()
message(STATUS "No C11 thread lifecycle use in ${scanned} native test sources")
