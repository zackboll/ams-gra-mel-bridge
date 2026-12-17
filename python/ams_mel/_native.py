"""Private compatibility facade over the domain-owned ctypes partitions.

The complete current ``ams_mel_c`` facade is declared once in
``_native_common`` (native library loading, status codes, session and shared
values), ``_native_ir`` and ``_native_rf``. IR and RF partitions import only
from Common. This module re-binds every declaration under its existing
``_native`` name, so implementation modules and regression tests keep calling
and monkeypatching ``_native.<name>``. Consumers must continue to dispatch
through this facade rather than importing a partition directly.

Adding a declaration to one partition does not edit this file. A name bound to
different objects by two partitions, or a function inventoried twice, fails
the import instead of silently selecting one declaration.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path

from . import _native_common, _native_ir, _native_rf


# Ordered partitions. Their order defines the combined BOUND_FUNCTION_NAMES.
_PARTITIONS = (_native_common, _native_ir, _native_rf)


def _compose(namespace, partitions):
    owners = {}
    for partition in partitions:
        for name, value in vars(partition).items():
            if name.startswith("__") or name == "BOUND_FUNCTION_NAMES":
                continue
            if name in owners:
                if owners[name][1] is not value:
                    raise ImportError(
                        f"conflicting private ctypes declaration {name!r}: "
                        f"{owners[name][0]} and {partition.__name__}"
                    )
                continue
            if name in namespace and namespace[name] is not value:
                raise ImportError(f"private ctypes declaration shadows the facade: {name!r}")
            owners[name] = (partition.__name__, value)
            namespace[name] = value
            # Keep the existing introspection, repr and pickle path of raw types.
            if isinstance(value, type) and value.__module__ == partition.__name__:
                value.__module__ = namespace["__name__"]
    combined = tuple(name for partition in partitions for name in partition.BOUND_FUNCTION_NAMES)
    if len(set(combined)) != len(combined):
        raise ImportError("duplicate bound function inventory")
    for partition in partitions:
        for name in partition.BOUND_FUNCTION_NAMES:
            if vars(partition).get(name) is not namespace[name]:
                raise ImportError(f"inventoried function is not declared by its partition: {name}")
    return combined


BOUND_FUNCTION_NAMES = _compose(globals(), _PARTITIONS)
