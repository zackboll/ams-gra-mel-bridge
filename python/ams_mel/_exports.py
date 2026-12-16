"""Deterministic composition of the flat package API from its domain modules.

``ams_mel.common``, ``ams_mel.ir`` and ``ams_mel.rf`` own their literal
``__all__``. The flat ``ams_mel`` namespace keeps the frozen pre-refactor order
first, then appends every remaining domain export in Common, IR, RF and
declaration order. A name exported by more than one domain must be the same
object and owned by Common (for example ChannelOperationError); any other
repeated or conflicting name, a removed original export, or a name that would
shadow a package binding fails the import.

This module is source-modeled by the documentation and coverage tooling. Keep
its rules in sync with docs/tools/python_api_reference.py and
scripts/mel_python_exports.py.
"""

from __future__ import annotations

import inspect


def compose(namespace, original, domains):
    """Bind and return the composed ``__all__`` list for ``namespace``."""
    if len(set(original)) != len(original):
        raise ImportError("duplicate frozen public export")
    common = domains[0]
    owners = {}
    order = []
    for module in domains:
        names = module.__all__
        if not isinstance(names, list) or len(set(names)) != len(names):
            raise ImportError(f"{module.__name__}.__all__ must be a list of unique names")
        for name in names:
            value = getattr(module, name)
            if name in owners:
                owner, existing = owners[name]
                if existing is not value or owner is not common:
                    raise ImportError(
                        f"conflicting public export {name!r}: {owner.__name__} and {module.__name__}"
                    )
                continue
            owners[name] = (module, value)
            order.append(name)
    missing = [name for name in original if name not in owners]
    if missing:
        raise ImportError("removed original public exports: " + ", ".join(missing))
    frozen = set(original)
    composed = list(original) + [name for name in order if name not in frozen]
    for name in composed:
        value = owners[name][1]
        if name.startswith("_") or name in namespace and namespace[name] is not value:
            raise ImportError(f"public export would shadow a package binding: {name!r}")
        namespace[name] = value
        # Keep public introspection and pickle paths independent of implementation files.
        if inspect.isclass(value) or inspect.isfunction(value):
            value.__module__ = namespace["__name__"]
    return composed
