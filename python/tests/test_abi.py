"""Aggregate checks over the composed ``_native`` compatibility facade.

Domain-owned raw binding tests live in test_abi_common.py, test_abi_ir.py and
test_abi_rf.py. This module checks only the composition: the combined
inventory equals the production exports, partitions are disjoint, and every
partition declaration is the identical object the facade exposes.
"""
from __future__ import annotations

import ctypes
import unittest

import abi_support
from ams_mel import _native, _native_common, _native_ir, _native_rf

PARTITIONS = (_native_common, _native_ir, _native_rf)


class AbiTests(unittest.TestCase):
    def test_private_layer_binds_complete_current_facade(self) -> None:
        combined = _native.BOUND_FUNCTION_NAMES
        self.assertEqual(combined, tuple(name for partition in PARTITIONS
                                         for name in partition.BOUND_FUNCTION_NAMES))
        self.assertEqual(len(combined), len(set(combined)))
        self.assertEqual(sorted(combined), sorted(abi_support.version_script_exports()))
        self.assertEqual(sorted(combined), sorted(abi_support.header_declarations()))
        for name in combined:
            function = getattr(_native, name)
            self.assertIsNotNone(function.argtypes)
            self.assertIs(function.restype, ctypes.c_int32)

    def test_partitions_are_disjoint_and_identical_to_the_facade(self) -> None:
        owners = {}
        for partition in PARTITIONS:
            for name, value in vars(partition).items():
                if name.startswith("__") or name == "BOUND_FUNCTION_NAMES":
                    continue
                self.assertIs(getattr(_native, name), value, name)
                if name in owners:
                    # Only re-imported Common names may appear twice.
                    self.assertIs(owners[name], value, name)
                    self.assertIs(vars(_native_common).get(name), value, name)
                owners[name] = value
        for partition in (_native_ir, _native_rf):
            for name, value in vars(partition).items():
                if isinstance(value, type) and issubclass(value, (ctypes.Structure, ctypes.Union)):
                    self.assertEqual(value.__module__, "ams_mel._native", name)

    def test_domain_partitions_depend_only_on_common(self) -> None:
        import ast
        from pathlib import Path
        package = Path(_native.__file__).parent
        for name in ("_native_common", "_native_ir", "_native_rf"):
            imports = {node.module for node in ast.walk(ast.parse((package / f"{name}.py").read_text()))
                       if isinstance(node, ast.ImportFrom) and node.level}
            self.assertEqual(imports, set() if name == "_native_common" else {"_native_common"}, name)

    def test_facade_rejects_conflicting_partition_declarations(self) -> None:
        import types
        first = types.SimpleNamespace(__name__="first", X=ctypes.c_int32, BOUND_FUNCTION_NAMES=())
        second = types.SimpleNamespace(__name__="second", X=ctypes.c_uint32, BOUND_FUNCTION_NAMES=())
        with self.assertRaisesRegex(ImportError, "conflicting private ctypes declaration 'X'"):
            _native._compose({"__name__": "probe"}, (vars(first) and first, second))
        duplicate = types.SimpleNamespace(__name__="duplicate", BOUND_FUNCTION_NAMES=("f", "f"), f=object())
        with self.assertRaisesRegex(ImportError, "duplicate bound function inventory"):
            _native._compose({"__name__": "probe"}, (duplicate,))
        missing = types.SimpleNamespace(__name__="missing", BOUND_FUNCTION_NAMES=("absent",))
        with self.assertRaises((ImportError, KeyError)):
            _native._compose({"__name__": "probe"}, (missing,))


if __name__ == "__main__":
    unittest.main()
