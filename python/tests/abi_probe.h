/* Shared compiled-ABI probe helpers. Each domain probe prints one integer per
 * line, in the exact order its Python test expects. Compiled as C11. */
#ifndef AMS_MEL_PYTHON_ABI_PROBE_H
#define AMS_MEL_PYTHON_ABI_PROBE_H

#include <ams_mel/abi.h>

#include <stddef.h>
#include <stdio.h>

#define VALUE(value) printf("%llu\n", (unsigned long long)(value))
#define LAYOUT(type) VALUE(sizeof(type)); VALUE(_Alignof(type))
#define FIELD(type, field) VALUE(offsetof(type, field))
#define RECORD(type, ...) LAYOUT(type); __VA_ARGS__

#endif
