"""Shared helpers for the domain-owned compiled ABI tests.

Expected ABI evidence is independent of the ctypes declarations under test:
exported function names come from the production version script and the
authoritative C header, and sizes, alignments, offsets and values come from a
separately compiled C11 probe. Each domain test owns its own probe source and
expected inventory, so adding an RF binding never edits an IR test (and vice
versa). Shared probe macros live in abi_probe.h.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import re
import subprocess
import tempfile

REPOSITORY = Path(__file__).resolve().parents[2]
HEADER = REPOSITORY / "native/include/ams_mel/abi.h"
EXPORTS = REPOSITORY / "native/src/exports.map"

# Domain ownership of a C export. Common exports are the session/ABI/shutdown
# entry points that are neither IR nor RF; everything else is owned by prefix.
COMMON_EXPORTS = (
    "ams_mel_get_abi_version",
    "ams_mel_session_open",
    "ams_mel_session_open_with_options",
    "ams_mel_session_get_provider_version",
    "ams_mel_session_close",
    "ams_mel_shutdown",
)


def export_domain(name: str) -> str:
    if name in COMMON_EXPORTS:
        return "common"
    if name.startswith("ams_mel_ir_"):
        return "ir"
    if name.startswith("ams_mel_rf_"):
        return "rf"
    raise AssertionError(f"export has no owning domain: {name}")


def version_script_exports() -> list[str]:
    """The complete production version script, never a bag of names from comments."""
    text = EXPORTS.read_text(encoding="utf-8")
    match = re.fullmatch(r"\s*AMS_MEL_0\.1\s*\{\s*global:\s*((?:ams_mel_\w+\s*;\s*)+)local:\s*\*\s*;\s*\};\s*", text)
    if match is None:
        raise AssertionError("unsupported production export map/version")
    names = re.findall(r"ams_mel_\w+", match[1])
    if len(names) != len(set(names)):
        raise AssertionError("duplicate production export")
    return names


def header_declarations() -> list[str]:
    """Every AMS_MEL_API function declared by the authoritative public C header."""
    text = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", " ", HEADER.read_text(encoding="utf-8"))
    return re.findall(r"\bAMS_MEL_API\s+ams_mel_status_t\s+(ams_mel_\w+)\s*\(", text)


def domain_exports(domain: str) -> list[str]:
    """Sorted exports owned by ``domain``; header and version script must agree."""
    exported = version_script_exports()
    declared = header_declarations()
    if sorted(exported) != sorted(declared) or len(declared) != len(set(declared)):
        raise AssertionError("C header and production version script disagree")
    return sorted(name for name in exported if export_domain(name) == domain)


def check_partition(test, partition, domain: str) -> None:
    """A partition binds exactly its domain's exports, once, with exact restype."""
    names = partition.BOUND_FUNCTION_NAMES
    test.assertIsInstance(names, tuple)
    test.assertEqual(len(names), len(set(names)), "duplicate domain binding")
    test.assertEqual(sorted(names), domain_exports(domain))
    from ams_mel import _native
    for name in names:
        function = vars(partition)[name]
        test.assertIs(getattr(_native, name), function, name)
        test.assertEqual(function.__name__, name, name)
        test.assertIsNotNone(function.argtypes, name)
        test.assertIs(function.restype, ctypes.c_int32, name)


def compiled_probe(test, source: str) -> list[int]:
    """Compile a C11 domain probe against the header and the loaded library."""
    native_library = Path(os.environ["AMS_MEL_NATIVE_LIB"]).resolve()
    compiler = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="ams-mel-python-abi-") as directory:
        probe = Path(directory) / "abi_probe"
        compile_result = subprocess.run(
            [compiler, "-std=c11", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
             f"-I{REPOSITORY / 'native/include'}", str(Path(__file__).with_name(source)),
             str(native_library), f"-Wl,-rpath,{native_library.parent}", "-o", str(probe)],
            check=False, capture_output=True, text=True,
        )
        test.assertEqual(compile_result.returncode, 0, compile_result.stderr)
        probe_result = subprocess.run([str(probe)], check=False, capture_output=True, text=True)
        test.assertEqual(probe_result.returncode, 0, probe_result.stderr)
    return [int(value) for value in probe_result.stdout.split()]


def layout(structure, *fields: str) -> list[int]:
    values = [ctypes.sizeof(structure), ctypes.alignment(structure)]
    values.extend(getattr(structure, field).offset for field in fields)
    return values
