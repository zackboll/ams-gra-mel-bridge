"""Source-only API fidelity, rejection of unsupported shapes and safe HTML."""

from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs/tools"))
import python_api_reference as reference


PACKAGE = '''"""A source-only package fixture."""
from ._model import Owner as Alias, Value, Kind, run
__all__ = ["Alias", "Value", "Kind", "run"]
raise AssertionError("The documentation generator imported the binding")
'''

MODEL = '''from __future__ import annotations
from dataclasses import dataclass, field
from enum import IntEnum
from typing import ClassVar
from . import _native

class _Parent:
    def __init__(self, code: int = 0):
        self.code = code

    @property
    def is_open(self) -> bool:
        """Whether the owner is open."""
        return True

    def close(self) -> None:
        """Close this owner."""
        pass

    def __enter__(self) -> Owner:
        """Enter the owner context."""
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        """Close on leaving the context."""
        self.close()

    def _secret(self):
        pass

class Owner(_Parent):
    """Open with :meth:`open`; inspect :class:`Value` and :class:`~ams_mel.Kind`."""

    @classmethod
    def open(cls, target: str, /, *, timeout: float = 1.25) -> Owner:
        """Open an owner; close it after use."""
        return cls()

    @staticmethod
    def validate(value: int, /, *limits: int, strict: bool = True, **labels: str) -> bool:
        """Validate a value."""
        return True

    def close(self) -> None:
        """Close this specific owner."""
        pass

@dataclass(frozen=True, kw_only=True)
class Value:
    """A value with a required name and an independent tuple default."""
    name: str
    samples: tuple[int, ...] = field(default_factory=tuple)
    status: int = field(default=9, init=False)
    category: ClassVar[str] = "value"

class Kind(IntEnum):
    """Named values including an intentional alias."""
    FIRST = _native.FIRST
    SECOND = _native.SECOND
    SHIFTED = 1 << 4
    ALIAS = SHIFTED
    ANNOTATED: int = 7

def run(items: tuple[int, ...] = (), /, enabled: bool = True, *, label: str = "<b>") -> int:
    """Return the input count."""
    return len(items)
'''


class Links(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.tags = set(), [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if "id" in attrs:
            if attrs["id"] in self.ids:
                raise AssertionError("duplicate HTML id: " + attrs["id"])
            self.ids.add(attrs["id"])
        self.links.extend(attrs[key] for key in ("href", "src") if key in attrs)


class PythonReferenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.package = self.root / "python/ams_mel"
        self.package.mkdir(parents=True)
        (self.package / "__init__.py").write_text(PACKAGE)
        (self.package / "_model.py").write_text(MODEL)
        (self.package / "_native.py").write_text(
            'FIRST, SECOND, THIRD = range(4, 7)\nraise AssertionError("Native import forbidden")\n')
        docs = self.root / "docs/python"
        docs.mkdir(parents=True)
        for name, _ in reference.NAVIGATION:
            if name == "api-index.html":
                continue
            (docs / name).write_text(
                '<!doctype html><html><head><title>Fixture</title>'
                '<link rel="stylesheet" href="assets/reference.css"></head><body>'
                '{{navigation}}<main id="main"><p>{{api:Alias.open}} and {{api:Value}}</p>'
                '{{api-directory}}</main></body></html>')
        for name in ("reference.css", "search.js"):
            (docs / name).write_bytes((ROOT / "docs/python" / name).read_bytes())

    def records(self):
        return {item["name"]: item for item in reference.inventory(self.root)["exports"]}

    def rewrite(self, filename, before, after):
        path = self.package / filename
        content = path.read_text()
        self.assertIn(before, content)
        path.write_text(content.replace(before, after))

    def add_public_modules(self):
        (self.package / "common.py").write_text(
            '"""Shared values for :mod:`ams_mel.ir`."""\n'
            'from ._model import Value, Kind\n__all__ = ["Value", "Kind"]\n'
            'raise AssertionError("Public module import forbidden")\n')
        (self.package / "ir.py").write_text(
            '"""IR owners; see :class:`ams_mel.common.Value`."""\n'
            'from ._model import Owner as Alias, run\n__all__ = ["run", "Alias"]\n')
        self.rewrite("__init__.py", "from ._model import Owner as Alias, Value, Kind, run",
                     "from . import common, ir\nfrom .common import Value, Kind\nfrom .ir import Alias, run")

    def test_public_modules_preserve_ordered_aliases_and_canonical_identity(self):
        self.add_public_modules()
        model = reference.inventory(self.root)
        self.assertEqual(model["public_modules"], [
            {"name": "ams_mel.common", "source": "python/ams_mel/common.py",
             "doc": "Shared values for :mod:`ams_mel.ir`.", "exports": ["Value", "Kind"]},
            {"name": "ams_mel.ir", "source": "python/ams_mel/ir.py",
             "doc": "IR owners; see :class:`ams_mel.common.Value`.", "exports": ["run", "Alias"]}])
        self.assertEqual([item["name"] for item in model["exports"]], ["Alias", "Value", "Kind", "run"])
        links = reference.targets(model)
        self.assertEqual(links["ir.Alias"], links["Alias"])
        self.assertEqual(links["ir.Alias.open"], links["Alias.open"])
        self.assertEqual(links["common.Kind.FIRST"], links["Kind.FIRST"])
        self.assertEqual(links["ir"], "modules/ir.html")
        self.assertNotIn("ams_mel", sys.modules)

    def test_public_module_exports_reject_inaccurate_or_dynamic_reexports(self):
        variants = (
            ('from ._model import Value\n', "public __all__ must be one literal assignment"),
            ('from ._model import Value\n__all__ = ["Value", "Value"]\n', "duplicate public exports"),
            ('from ._model import Value\n__all__ = ["Value"]\n__all__.clear()\n', "dynamic __all__ mutation"),
            ('from ._model import Owner\n__all__ = ["Owner"]\n', "absent from package"),
            ('from ._model import Value as Alias\n__all__ = ["Alias"]\n', "differs from package"),
            ('from ._model import Value\n__all__ = ["Value"]\nif enabled:\n    Value = None\n',
             "ambiguous public binding"),
        )
        for source, reason in variants:
            with self.subTest(reason=reason):
                (self.package / "common.py").write_text(source)
                with self.assertRaisesRegex(reference.ReferenceError, reason):
                    reference.inventory(self.root)

    def test_public_module_name_cannot_shadow_canonical_export(self):
        (self.package / "Value.py").write_text('from ._model import Value\n__all__ = ["Value"]\n')
        with self.assertRaisesRegex(reference.ReferenceError, "shadows package export"):
            reference.inventory(self.root)

    def test_module_pages_navigation_search_and_qualified_references_are_discoverable(self):
        self.add_public_modules()
        guide = self.root / "docs/python/index.html"
        guide.write_text(guide.read_text().replace("{{api-directory}}", "{{module-directory}}"))
        files, report = reference.generate(self.root)
        self.assertEqual(report["counts"]["public_modules"], 2)
        self.assertEqual(report["counts"]["public_module_exports"], 4)
        self.assertIn(b'<a href="modules/ir.html"><code>ams_mel.ir</code></a>', files["index.html"])
        self.assertIn(b'<a href="../modules/common.html"><code>ams_mel.common</code></a>', files["api/Value.html"])
        self.assertIn(b"from ams_mel.ir import Alias", files["api/Alias.html"])
        self.assertIn(b'../api/Value.html', files["modules/common.html"])
        self.assertIn(b'../source/common.html#L1', files["modules/common.html"])
        self.assertIn(b'<a href="../api/Value.html"><code>ams_mel.common.Value</code></a>',
                      files["modules/ir.html"])
        script = files["assets/search-index.js"].decode()
        entries = {e["name"]: e for e in json.loads(script.split(" = ", 1)[1].removesuffix(";\n"))}
        for name in ("Alias", "Alias.open", "ams_mel.ir"):
            self.assertIn(name, entries)
        self.assertEqual(entries["Alias"]["aliases"], ["ams_mel.ir.Alias"])
        self.assertEqual(entries["Alias.open"]["aliases"], ["ams_mel.ir.Alias.open"])
        self.assertEqual(entries["ams_mel.ir"]["url"], "modules/ir.html")
        self.assertEqual(len({entry["url"] for entry in entries.values()}), len(entries))
        self.assertNotIn("ams_mel", sys.modules)

    def test_reexports_alias_identity_and_source_only_generation(self):
        self.rewrite("__init__.py", "from ._model import Owner as Alias, Value, Kind, run",
                     "from ._shim import Alias\nfrom ._model import Value, Kind, run")
        (self.package / "_shim.py").write_text("from ._model import Owner as _Owner\nAlias = _Owner\n")
        model = reference.inventory(self.root)
        self.assertEqual([item["name"] for item in model["exports"]], ["Alias", "Value", "Kind", "run"])
        owner = model["exports"][0]
        self.assertEqual((owner["definition_module"], owner["definition_name"]), ("ams_mel._model", "Owner"))
        self.assertIn("python/ams_mel/_native.py", model["sources"])
        files, report = reference.generate(self.root)
        self.assertIn("api/Alias.html", files)
        self.assertEqual(report["inventory"], model)
        self.assertNotIn("ams_mel", sys.modules)

    def test_exact_parameter_kinds_defaults_and_descriptor_bindings(self):
        records = self.records()
        methods = {member["name"]: member for member in records["Alias"]["members"]}
        opened = methods["open"]
        self.assertEqual(opened["binding"], "class")
        self.assertEqual([p["kind"] for p in opened["parameters"]],
                         ["positional_only", "positional_only", "keyword_only"])
        self.assertEqual(opened["parameters"][-1]["default"], "1.25")
        self.assertEqual(reference.signature(opened, strip_owner=True),
                         "open(target: str, /, *, timeout: float = 1.25) -> Owner")
        validator = methods["validate"]
        self.assertEqual(validator["binding"], "static")
        self.assertEqual([p["kind"] for p in validator["parameters"]],
                         ["positional_only", "var_positional", "keyword_only", "var_keyword"])
        self.assertEqual(records["run"]["parameters"][0]["default"], "()")
        self.assertIn("/, enabled: bool = True, *, label: str = '<b>'", reference.signature(records["run"]))

    def test_dataclass_fields_factories_and_class_attributes(self):
        value = self.records()["Value"]
        self.assertTrue(value["frozen"])
        self.assertEqual([field["name"] for field in value["fields"]], ["name", "samples", "status"])
        fields = {field["name"]: field for field in value["fields"]}
        self.assertIsNone(fields["name"]["default"])
        self.assertEqual(fields["samples"]["default_factory"], "tuple")
        self.assertIsNone(fields["samples"]["default"])
        self.assertEqual(fields["status"]["default"], "9")
        self.assertFalse(fields["status"]["init"])
        self.assertTrue(all(field["kw_only"] for field in value["fields"]))
        self.assertEqual([a["name"] for a in value["attributes"]], ["category"])
        self.assertEqual(reference.class_signature(value),
                         "Value(*, name: str, samples: tuple[int, ...] = <factory>)")

    def test_custom_dataclass_constructor_is_not_replaced_by_fields(self):
        self.rewrite("_model.py", '    category: ClassVar[str] = "value"',
                     '    category: ClassVar[str] = "value"\n'
                     '    def __init__(self, label: bytes, /):\n        pass')
        self.assertEqual(reference.class_signature(self.records()["Value"]), "Value(label: bytes, /)")

    def test_factory_only_construction_is_derived_from_the_exact_raise_body(self):
        self.rewrite("_model.py", "        self.code = code", '        raise TypeError("Use Owner.open")')
        owner = self.records()["Alias"]
        self.assertEqual(owner["constructor"]["direct_construction_error"], "Use Owner.open")
        files, _ = reference.generate(self.root)
        body = files["api/Alias.html"].decode()
        self.assertIn("Create this owner through a factory method", body)
        self.assertIn("Rejected direct constructor signature", body)
        self.assertIn("Use Owner.open", body)
        self.rewrite("_model.py", '        raise TypeError("Use Owner.open")',
                     '        if code < 0:\n            raise TypeError("Use Owner.open")')
        self.assertNotIn("direct_construction_error", self.records()["Alias"]["constructor"])

    def test_enum_values_resolve_native_constants_ranges_arithmetic_and_aliases(self):
        values = self.records()["Kind"]["enum_members"]
        self.assertEqual([(m["name"], m["value"]) for m in values],
                         [("FIRST", 4), ("SECOND", 5), ("SHIFTED", 16), ("ALIAS", 16), ("ANNOTATED", 7)])
        self.assertEqual(values[0]["expression"], "_native.FIRST")
        self.assertEqual(values[3]["expression"], "SHIFTED")

    def test_inherited_public_operations_keep_their_defining_source(self):
        owner = self.records()["Alias"]
        methods = {member["name"]: member for member in owner["members"]}
        self.assertEqual(set(methods), {"close", "is_open", "__enter__", "__exit__", "open", "validate"})
        self.assertTrue(methods["is_open"]["inherited"])
        self.assertEqual(methods["is_open"]["declaring_class"], "_Parent")
        self.assertEqual(methods["is_open"]["binding"], "property")
        self.assertFalse(methods["close"]["inherited"])
        self.assertEqual(methods["close"]["declaring_class"], "Owner")
        self.assertTrue(owner["constructor"]["inherited"])
        self.assertEqual(reference.class_signature(owner), "Alias(code: int = 0)")
        self.assertEqual([(a["name"], a["annotation"]) for a in owner["attributes"]], [("code", "int")])
        self.assertNotIn("_Parent", reference.targets(reference.inventory(self.root)))

    def test_missing_duplicate_and_dynamic_exports_fail_explicitly(self):
        variants = (
            (PACKAGE.replace('"run"]', '"absent"]'), "unresolved public binding"),
            (PACKAGE.replace('"run"]', '"run", "run"]'), "duplicate public exports"),
            (PACKAGE + '__all__.append("new")\n', "dynamic __all__ mutation"),
            (PACKAGE + '__all__ += ["new"]\n', "dynamic __all__ mutation"),
            (PACKAGE + '__all__[0] = "new"\n', "dynamic __all__ mutation"),
            (PACKAGE.replace('["Alias", "Value", "Kind", "run"]', 'list(("Alias",))'), "literal names"),
            (PACKAGE + 'from ._model import *\n', "wildcard import"),
        )
        for source, reason in variants:
            with self.subTest(reason=reason):
                (self.package / "__init__.py").write_text(source)
                with self.assertRaisesRegex(reference.ReferenceError, reason):
                    reference.inventory(self.root)

    def test_conditional_rebindings_are_not_silently_selected(self):
        for suffix in ('if enabled:\n    Alias = Value\n',
                       'if enabled:\n    from ._model import Value as Alias\n',
                       'for Alias in objects:\n    pass\n'):
            with self.subTest(suffix=suffix):
                (self.package / "__init__.py").write_text(PACKAGE + suffix)
                with self.assertRaisesRegex(reference.ReferenceError, "ambiguous public binding"):
                    reference.inventory(self.root)

    def test_unrepresentable_public_shapes_fail_instead_of_disappearing(self):
        variants = (
            (MODEL.replace("def run(", "async def run("), "async public callable"),
            (MODEL.replace("class Owner(_Parent):", "class Owner(_Parent, object):"), "multiple public class bases"),
            (MODEL.replace("    @staticmethod", "    @custom_decorator"), "unsupported public method decorator"),
            (MODEL.replace("class Owner(_Parent):", "class Owner(_Parent, metaclass=Custom):"), "metaclass/generic"),
            (MODEL.replace("    FIRST = _native.FIRST", "    FIRST = choose_value()"), "unsupported constant expression"),
            (MODEL.replace("    FIRST = _native.FIRST", "    if enabled:\n        FIRST = 1"), "dynamic/nested public class body"),
            (MODEL.replace("    FIRST = _native.FIRST", "    FIRST = 1\n    FIRST = 2"), "duplicate public class member"),
        )
        for source, reason in variants:
            with self.subTest(reason=reason):
                (self.package / "_model.py").write_text(source)
                with self.assertRaisesRegex(reference.ReferenceError, reason):
                    reference.inventory(self.root)

    def test_private_type_alias_is_expanded_for_display(self):
        self.rewrite("_model.py", "def run(items: tuple[int, ...]", "_Payload = tuple[int, ...]\n\ndef run(items: _Payload")
        item = self.records()["run"]["parameters"][0]
        self.assertEqual(item["annotation"], "_Payload")
        self.assertEqual(item["display_annotation"], "tuple[int, ...]")

    def test_every_reference_anchor_and_local_destination_exists(self):
        self.add_public_modules()
        files, report = reference.generate(self.root)
        pages = {name: Links(data.decode()) for name, data in files.items() if name.endswith(".html")}
        for name, parser in pages.items():
            for href in parser.links:
                url = urlsplit(href)
                self.assertFalse(url.scheme or url.netloc, (name, href))
                destination = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path))) if url.path else name
                if destination == "../index.html":
                    continue
                self.assertIn(destination, files, (name, href))
                if url.fragment:
                    self.assertIn(unquote(url.fragment), pages[destination].ids, (name, href))
        links = reference.targets(report["inventory"])
        for public_name, destination in links.items():
            path, separator, anchor = destination.partition("#")
            self.assertIn(path, pages, public_name)
            if separator:
                self.assertIn(anchor, pages[path].ids, public_name)
            self.assertIn('href="' + destination + '"', files["api-index.html"].decode(), public_name)

    def test_docstring_html_is_escaped_and_known_roles_link_safely(self):
        self.rewrite("_model.py", 'Return the input count.',
                     'Use <script>alert(1)</script>, <img src=x onerror=alert(1)> and ``<code>``.')
        files, _ = reference.generate(self.root)
        body = files["api/run.html"].decode()
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", body)
        self.assertIn("<code>&lt;code&gt;</code>", body)
        self.assertFalse(any(tag in {"script", "img"} for tag, _ in Links(body).tags))
        self.assertNotIn(b"<script>", files["assets/search-index.js"])
        self.assertIn(b"\\u003cscript>", files["assets/search-index.js"])
        owner = files["api/Alias.html"].decode()
        self.assertIn('href="../api/Alias.html#open"', owner)
        self.assertIn('href="../api/Value.html"', owner)
        self.assertIn('href="../api/Kind.html"', owner)

    def test_search_inventory_contains_every_export_and_member(self):
        files, report = reference.generate(self.root)
        script = files["assets/search-index.js"].decode()
        entries = json.loads(script.split(" = ", 1)[1].removesuffix(";\n"))
        self.assertEqual({e["name"]: e["url"] for e in entries}, reference.targets(report["inventory"]))
        self.assertEqual(len(entries), report["counts"]["search_records"])
        self.assertNotIn(b"fetch(", files["assets/search.js"])
        self.assertNotIn(b"innerHTML", files["assets/search.js"])
        self.assertIn(b"textContent", files["assets/search.js"])

    def test_missing_prose_is_reported_without_a_generation_threshold(self):
        self.rewrite("_model.py", '    """Named values including an intentional alias."""\n', "")
        files, report = reference.generate(self.root)
        self.assertEqual(report["documentation"]["exports_without_explicit_docstrings"], ["Kind"])
        self.assertIn(b"No explicit source description", files["api/Kind.html"])
        self.assertEqual(report["counts"]["exports"], 4)

    def test_unknown_or_malformed_authored_tokens_are_errors(self):
        path = self.root / "docs/python/index.html"
        for text in ("{{api:Alias.missing}}", "{{unknown}}", "{{api:Alias}"):
            path.write_text(text)
            with self.subTest(text=text), self.assertRaises(reference.ReferenceError):
                reference.generate(self.root)

    def test_source_hashes_include_nonpublic_implementation_changes(self):
        before = reference.inventory(self.root)
        path = self.package / "_native.py"
        path.write_text(path.read_text() + "# implementation-only edit\n")
        after = reference.inventory(self.root)
        self.assertEqual(before["exports"], after["exports"])
        self.assertNotEqual(before["sources"], after["sources"])


class SchedulingDisableReferenceTests(unittest.TestCase):
    def test_disable_and_structured_error_are_public_and_canonical(self):
        model = reference.inventory(ROOT)
        exports = {item["name"]: item for item in model["exports"]}
        error = exports["ChannelOperationError"]
        self.assertEqual(error["definition_module"], "ams_mel._errors")
        self.assertIn("provider_return", error["doc"])
        self.assertEqual([module["name"] for module in model["public_modules"]
                          if "ChannelOperationError" in module["exports"]], ["ams_mel.common", "ams_mel.ir"])
        disable, = (member for member in exports["ChannelView"]["members"] if member["name"] == "disable")
        self.assertEqual(disable["signature"], "disable(self) -> None")
        self.assertIn("ChannelOperationError", disable["doc"])
        self.assertNotIn("disable", {member["name"] for member in exports["SchedulingChannel"]["members"]})


class HostBufferReferenceTests(unittest.TestCase):
    def test_host_buffer_api_is_documented_under_the_ir_namespace(self):
        model = reference.inventory(ROOT)
        modules = {module["name"]: module["exports"] for module in model["public_modules"]}
        exports = {item["name"]: item for item in model["exports"]}
        for name in ("HostBuffer", "HostBufferError", "BufferInfo", "BufferFlag", "BufferImageLocation"):
            self.assertEqual([module for module, values in modules.items() if name in values], ["ams_mel.ir"])
            self.assertEqual(exports[name]["definition_module"], "ams_mel._buffer")
        members = {member["name"]: member for member in exports["HostBuffer"]["members"]}
        self.assertEqual(set(members) - {"__enter__", "__exit__"},
                         {"info", "flags", "set_flags", "add_flag", "read_storage", "write_storage", "close",
                          "is_open"})
        self.assertEqual(members["read_storage"]["signature"], "read_storage(self, offset: int, count: int) -> bytes")
        self.assertEqual(members["flags"]["signature"], "flags(self) -> tuple[BufferFlag, ...]")
        self.assertIn("provider_return", exports["HostBufferError"]["doc"])
        self.assertEqual([(field["name"], field["annotation"]) for field in exports["BufferInfo"]["fields"]],
                         [("storage_size", "int"), ("initialized_context", "int"), ("provider_size", "int"),
                          ("provider_context", "int"), ("buffer_address_matches", "bool"),
                          ("image_location", "BufferImageLocation")])
        self.assertEqual([(item["name"], item["value"]) for item in exports["BufferFlag"]["enum_members"]],
                         [("HOST", 0), ("GPU", 1), ("RDMA", 2)])
        factory, = (member for member in exports["Session"]["members"] if member["name"] == "open_host_buffer")
        self.assertEqual(factory["signature"], "open_host_buffer(self, size: int, context: int=0) -> HostBuffer")
        files, _ = reference.generate(ROOT)
        self.assertIn(b"HostBuffer.html", files["api/Session.html"])
        self.assertIn(b"BufferInfo.html", files["api/HostBuffer.html"])
        self.assertNotIn(b"IrBufferHandle", files["api/HostBuffer.html"])


class ImageCheckoutReferenceTests(unittest.TestCase):
    def test_opaque_checkout_is_documented_under_the_ir_namespace(self):
        model = reference.inventory(ROOT)
        modules = {module["name"]: module["exports"] for module in model["public_modules"]}
        exports = {item["name"]: item for item in model["exports"]}
        for name in ("ImageCheckoutReceiver", "ImageCheckoutLease", "ImageCheckoutCounters", "CheckoutReleaseError"):
            self.assertEqual([module for module, values in modules.items() if name in values], ["ams_mel.ir"])
            self.assertEqual(exports[name]["definition_module"], "ams_mel._image_checkout")
        members = lambda name: {item["name"]: item for item in exports[name]["members"]}
        self.assertEqual(set(members("ImageCheckoutReceiver")) - {"__enter__", "__exit__"},
                         {"receive", "counters", "close", "is_open"})
        self.assertEqual(set(members("ImageCheckoutLease")) - {"__enter__", "__exit__"}, {"close", "is_open"})
        self.assertEqual(members("ImageCheckoutReceiver")["receive"]["signature"],
                         "receive(self, timeout_ms: int=0) -> ImageCheckoutLease")
        factory = members("ImageStream")["open_checkout_receiver"]
        self.assertEqual(factory["signature"],
                         "open_checkout_receiver(self, queue_capacity: int, max_checkouts: int) -> ImageCheckoutReceiver")
        self.assertEqual([field["name"] for field in exports["ImageCheckoutCounters"]["fields"]],
                         ["callbacks_received", "checkouts_accepted", "queue_overflow", "callbacks_rejected",
                          "releases_succeeded", "releases_uncertain"])
        self.assertIn("provider_return", exports["CheckoutReleaseError"]["doc"])
        files, _ = reference.generate(ROOT)
        self.assertIn(b'id="open_checkout_receiver"', files["api/ImageStream.html"])
        self.assertIn(b"ImageCheckoutReceiver.html", files["api/ImageStream.html"])
        self.assertIn(b"ImageCheckoutLease.html", files["api/ImageCheckoutReceiver.html"])
        self.assertIn(b"HostBuffer.html", files["api/ImageCheckoutLease.html"])
        receiver_page = files["api/ImageCheckoutReceiver.html"]
        lease_page = files["api/ImageCheckoutLease.html"]
        for page in (receiver_page, lease_page):
            self.assertNotIn(b"IrImageCheckout", page)
            self.assertIn(b"ImageStream.html#close", page)
        self.assertIn(b"does not close the receiver", receiver_page)
        self.assertIn(b"the Image stays open", receiver_page)
        self.assertIn(b"the Image stays open", lease_page)
        guide = files["ir-workflows.html"]
        self.assertIn(b"leaves the receiver open", guide)
        self.assertIn(b"Image Close is refused and the Image stays open", guide)
        self.assertIn(b"api/ImageStream.html#close", guide)
        self.assertIn(b'id="image-checkout"', guide)
        for anchor in (b"api/ImageStream.html#open_checkout_receiver", b"api/ImageCheckoutLease.html#close",
                       b"api/CheckoutReleaseError.html"):
            self.assertIn(anchor, guide)


class ImageFrameSnapshotReferenceTests(unittest.TestCase):
    def test_snapshot_exports_fields_signatures_and_links(self):
        model = reference.inventory(ROOT)
        exports = {item["name"]: item for item in model["exports"]}
        declarations = {
            "FrameSnapshot": (
                "system_time_ns:int integration_time_ns:int width:int height:int bits_per_pixel:int number_of_bands:int "
                "horizontal_fov_rad:float vertical_fov_rad:float contributing_sensor:ContributingSensor "
                "pixel_format:PixelFormat frame_id:int subframe_id:int subframe_total:int image_type:SnapshotImageType "
                "image_flip:ImageFlip image_flags:tuple[ImageFlag,...] dither_row:float dither_column:float "
                "row_offset:int column_offset:int sensor_inertial_states:tuple[SensorInertialState,...] "
                "sensor_nav_states:tuple[SensorNavState,...] band_index:int pixels:bytes"
            ),
            "ContributingSensor": "location:ComponentLocation sensor_id:int",
            "NavError": "x:float y:float z:float w:float",
            "SensorNavState": (
                "position:Directional position_error:NavError velocity:Directional velocity_error:NavError "
                "acceleration:Directional acceleration_error:NavError orientation:Euler|Quaternion "
                "orientation_error:NavError orientation_velocity:Euler|Quaternion orientation_velocity_error:NavError "
                "orientation_acceleration:Euler|Quaternion orientation_acceleration_error:NavError "
                "coordinate_system:CoordinateSystem"
            ),
        }
        for name in (*declarations, "ImageFlag", "SnapshotImageType"):
            self.assertEqual([module["name"] for module in model["public_modules"] if name in module["exports"]],
                             ["ams_mel.ir"])
            self.assertEqual(exports[name]["definition_module"], "ams_mel._image_snapshot")
        for name, expected in declarations.items():
            self.assertEqual([field["name"] + ":" + field["annotation"].replace(" ", "")
                              for field in exports[name]["fields"]], expected.split())
        methods = {member["name"]: member["signature"] for member in exports["ImageStream"]["members"]}
        self.assertEqual(methods["receive"], "receive(self, timeout_ms: int) -> Frame")
        self.assertEqual(methods["receive_snapshot"], "receive_snapshot(self, timeout_ms: int) -> FrameSnapshot")
        pages, _ = reference.generate(ROOT)
        self.assertIn(b'id="receive_snapshot"', pages["api/ImageStream.html"])
        self.assertIn(b"FrameSnapshot.html", pages["api/ImageStream.html"])
        self.assertIn(b"ImageCheckoutLease.html", pages["api/FrameSnapshot.html"])
        self.assertIn(b"SensorNavState.html", pages["api/FrameSnapshot.html"])
        self.assertNotIn(b"IrFrameSnapshot", pages["api/FrameSnapshot.html"])
        self.assertIn(b'id="image-frame-snapshot"', pages["ir-workflows.html"])
        self.assertIn(b"api/ImageStream.html#receive_snapshot", pages["ir-workflows.html"])


class ImageRepresentationReferenceTests(unittest.TestCase):
    def test_representation_exports_fields_signatures_and_links(self):
        model = reference.inventory(ROOT)
        exports = {item["name"]: item for item in model["exports"]}
        modules = {module["name"]: module["exports"] for module in model["public_modules"]}
        for name, expected in {
            "ImageAcquisitionAgreement": ["profile", "bit_depth", "byte_order", "alignment"],
            "ImageRepresentation": ["admitted", "row_pitch_bytes"],
            "RepresentationFrameSnapshot": [field["name"] for field in exports["FrameSnapshot"]["fields"]]
            + ["representation"],
        }.items():
            item = exports[name]
            self.assertEqual(item["kind"], "dataclass")
            self.assertTrue(item["frozen"])
            self.assertEqual([field["name"] for field in item["fields"]], expected)
            self.assertEqual([module for module, values in modules.items() if name in values], ["ams_mel.ir"])
        for name, values in {
            "PixelStorageProfile": {"TIGHT_U8": 1, "TIGHT_U16": 2, "TIGHT_F32": 3},
            "PixelByteOrder": {"NOT_APPLICABLE": 0, "LITTLE": 1, "BIG": 2},
            "PixelBitAlignment": {"FULL": 0, "LSB": 1, "MSB": 2},
        }.items():
            item = exports[name]
            self.assertEqual([module for module, values in modules.items() if name in values], ["ams_mel.ir"])
            self.assertEqual({member["name"]: member["value"] for member in item["enum_members"]}, values)
        for owner, name, signature in (
            ("Session", "open_image_stream_with_agreement",
             "open_image_stream_with_agreement(self, config: ImageConfig, agreement: ImageAcquisitionAgreement) -> ImageStream"),
            ("ImageStream", "receive_representation_snapshot",
             "receive_representation_snapshot(self, timeout_ms: int) -> RepresentationFrameSnapshot"),
        ):
            members = {member["name"]: member for member in exports[owner]["members"]}
            self.assertEqual(members[name]["signature"], signature)
        pages, _ = reference.generate(ROOT)
        agreement = pages["api/ImageAcquisitionAgreement.html"]
        self.assertIn(b"not proof", agreement)
        self.assertIn(b"PixelByteOrder.html", agreement)
        self.assertIn(b"PixelBitAlignment.html", agreement)
        for restriction in (b"LITTLE or BIG", b"TIGHT_F32 requires depth 32 and FULL alignment",
                            b"not 32 bits of significand precision", b"INVALID_ARGUMENT"):
            self.assertIn(restriction, agreement)
        snapshot = pages["api/RepresentationFrameSnapshot.html"]
        for link in (b"ImageRepresentation.html", b"FrameSnapshot.html", b"ImageCheckoutLease.html"):
            self.assertIn(link, snapshot)
        for contract in (b"IEEE 754 binary32", b"actual frame width", b"NaN payloads", b"no Close"):
            self.assertIn(contract, snapshot)
        for anchor in (b"api/Session.html#open_image_stream_with_agreement",
                       b"api/ImageStream.html#receive_representation_snapshot"):
            self.assertIn(anchor, pages["ir-workflows.html"])
        for contract in (b"PixelStorageProfile.TIGHT_F32", b"width * height * 4", b"STREAM_STOPPED", b"compiled mock"):
            self.assertIn(contract, pages["ir-workflows.html"])


class ChannelBufferRegistrationReferenceTests(unittest.TestCase):
    def test_channel_view_documents_both_operations_without_typed_duplicates(self):
        model = reference.inventory(ROOT)
        exports = {item["name"]: item for item in model["exports"]}
        operations = ("register_buffer", "unregister_buffer")
        members = {item["name"]: item for item in exports["ChannelView"]["members"]}
        for name in operations:
            self.assertEqual(members[name]["signature"], f"{name}(self, buffer: HostBuffer) -> None")
            self.assertIn("ChannelOperationError", members[name]["doc"])
        for name in ("SchedulingChannel", "TrackChannel", "StackedChannel", "HostBuffer"):
            self.assertTrue(set(operations).isdisjoint(item["name"] for item in exports[name]["members"]))
        files, _ = reference.generate(ROOT)
        page = files["api/ChannelView.html"]
        for name in operations:
            self.assertIn(f'id="{name}"'.encode(), page)
        self.assertIn(b"HostBuffer.html", page)
        self.assertNotIn(b"IrBufferHandle", page)


class CommonUciIdReferenceTests(unittest.TestCase):
    def test_canonical_uci_id_contract_is_published(self):
        model = reference.inventory(ROOT)
        exports = {item["name"]: item for item in model["exports"]}
        value = exports["UciId"]
        self.assertTrue(value["frozen"])
        self.assertEqual([(field["name"], field["annotation"]) for field in value["fields"]],
                         [("uuid", "bytes"), ("descriptive_label", "str")])
        modules = {module["name"] for module in model["public_modules"] if "UciId" in module["exports"]}
        self.assertEqual(modules, {"ams_mel.common"})
        files, _ = reference.generate(ROOT)
        page = b" ".join(files["api/UciId.html"].split())
        for text in (b"UCI_ID.h", b"exactly 16 bytes in their supplied order", b"strict UTF-8 without NUL",
                     b"does not carry arbitrary label bytes", b"Equality and hashing use both fields",
                     b"requires both fields to be strictly less", b"provider-owned data"):
            self.assertIn(text, page)


class StackedHeaderReferenceTests(unittest.TestCase):
    def test_header_factory_method_and_immutable_value_reference(self):
        model = reference.inventory(ROOT)
        modules = {module["name"]: module["exports"] for module in model["public_modules"]}
        self.assertEqual([name for name, values in modules.items() if "StackFrameHeader" in values],
                         ["ams_mel.ir"])
        symbols = {item["name"]: item for item in model["exports"]}
        header = symbols["StackFrameHeader"]
        self.assertTrue(header["frozen"])
        self.assertEqual([(field["name"], field["annotation"]) for field in header["fields"]], [
            ("capability_id", "UciId"), ("activity_id", "UciId"), ("stack_id", "int"),
            ("packed_pixels_size", "int"), ("width", "int"), ("height", "int"),
            ("dead_pixel_mask", "int"), ("platform_id", "int"), ("stack_depth", "int"),
            ("txa_fom", "int"), ("bit_depth", "int"), ("pixel_depth", "int"),
        ])
        session = {item["name"]: item for item in symbols["Session"]["members"]}
        self.assertEqual(session["open_stacked_channel"]["signature"],
                         "open_stacked_channel(self, config: StackedConfig) -> StackedChannel")
        self.assertEqual(session["open_stacked_channel_with_listener"]["signature"],
                         "open_stacked_channel_with_listener(self, config: StackedConfig, queue_capacity: int) -> StackedChannel")
        channel = {item["name"]: item for item in symbols["StackedChannel"]["members"]}
        self.assertEqual(channel["receive_header"]["signature"],
                         "receive_header(self, timeout_ms: int) -> StackFrameHeader")
        files, _ = reference.generate(ROOT)
        self.assertIn(b'StackFrameHeader.html', files["api/StackedChannel.html"])
        self.assertIn(b'UciId.html', files["api/StackFrameHeader.html"])


class SchedulingScanReferenceTests(unittest.TestCase):
    def test_scan_task_and_submission_are_documented_with_canonical_types(self):
        model = reference.inventory(ROOT)
        modules = {module["name"]: module["exports"] for module in model["public_modules"]}
        self.assertEqual([name for name, values in modules.items() if "SchedulingScanTask" in values],
                         ["ams_mel.ir"])
        exports = {item["name"]: item for item in model["exports"]}
        task = exports["SchedulingScanTask"]
        self.assertTrue(task["frozen"])
        self.assertEqual([(field["name"], field["annotation"]) for field in task["fields"]],
                         [("command_id", "int"), ("parameters", "ScanParameters"),
                          ("task_info", "SchedulingTaskInfo")])
        channel = exports["SchedulingChannel"]
        submit, = (method for method in channel["members"] if method["name"] == "exec_scan")
        self.assertEqual(submit["signature"], "exec_scan(self, task: SchedulingScanTask) -> ReturnRequest")
        files, _ = reference.generate(ROOT)
        self.assertIn(b'api/SchedulingChannel.html#exec_scan', files["api/ReturnRequest.html"])
        self.assertIn(b'ScanParameters.html', files["api/SchedulingScanTask.html"])
        self.assertIn(b'SchedulingTaskInfo.html', files["api/SchedulingScanTask.html"])


class SchedulingTrackReferenceTests(unittest.TestCase):
    def test_scheduling_track_task_uses_canonical_values_and_return_request(self):
        model = reference.inventory(ROOT)
        modules = {module["name"]: module["exports"] for module in model["public_modules"]}
        exports = {export["name"]: export for export in model["exports"]}
        for name in ("SchedulingTrackTarget", "SchedulingTrackParameters", "SchedulingTrackTask",
                     "SCHEDULING_TRACK_TARGET_CAPACITY"):
            self.assertEqual([module for module, values in modules.items() if name in values],
                             ["ams_mel.ir"])
        params = exports["SchedulingTrackParameters"]
        self.assertEqual(exports["SCHEDULING_TRACK_TARGET_CAPACITY"]["kind"], "constant")
        self.assertEqual(exports["SCHEDULING_TRACK_TARGET_CAPACITY"]["value"], 255)
        self.assertEqual([(field["name"], field["annotation"]) for field in params["fields"]],
                         [("duration_ns", "int"), ("count", "int"),
                          ("targets", "tuple[SchedulingTrackTarget, ...]")])
        submit, = (method for method in exports["SchedulingChannel"]["members"] if method["name"] == "exec_track")
        self.assertEqual(submit["signature"], "exec_track(self, task: SchedulingTrackTask) -> ReturnRequest")
        files, _ = reference.generate(ROOT)
        self.assertIn(b'api/SchedulingChannel.html#exec_track', files["api/ReturnRequest.html"])
        self.assertIn(b'SchedulingTrackParameters.html', files["api/SchedulingTrackTask.html"])
        self.assertIn(b'SchedulingTaskInfo.html', files["api/SchedulingTrackTask.html"])
        self.assertIn(b'SCHEDULING_TRACK_TARGET_CAPACITY: int = 255',
                      files["api/SCHEDULING_TRACK_TARGET_CAPACITY.html"])


class SchedulingPrioritizedReferenceTests(unittest.TestCase):
    def test_prioritized_command_and_typed_binary_result(self):
        model = reference.inventory(ROOT)
        files, _ = reference.generate(ROOT)
        modules = {module["name"]: module["exports"] for module in model["public_modules"]}
        exports = {export["name"]: export for export in model["exports"]}
        for name in ("SchedulingPrioritizedTrackListCommand", "SchedulingTrackData", "TrackListRequest",
                     "TrackListCompleted", "TrackListRejected", "TrackListResponse"):
            self.assertEqual([module for module, values in modules.items() if name in values], ["ams_mel.ir"])
        command = exports["SchedulingPrioritizedTrackListCommand"]
        self.assertEqual([(field["name"], field["annotation"]) for field in command["fields"]], [
            ("schedule_time_ns", "int"), ("time_to_live_ns", "int"), ("command_id", "int"),
            ("track_count", "int"), ("tracks", "tuple[SchedulingTrackData, ...]"),
        ])
        self.assertEqual([(field["name"], field["annotation"]) for field in exports["TrackListRejected"]["fields"]],
                         [("code", "MelErrorCode"), ("description", "bytes")])
        submit, = (m for m in exports["SchedulingChannel"]["members"] if m["name"] == "send_prioritized_tracks")
        self.assertEqual(submit["signature"],
                         "send_prioritized_tracks(self, command: SchedulingPrioritizedTrackListCommand) -> TrackListRequest")
        wait, = (m for m in exports["TrackListRequest"]["members"] if m["name"] == "wait")
        self.assertEqual(wait["signature"], "wait(self, timeout_ms: int) -> TrackListCompleted | TrackListRejected")
        self.assertIn(b'api/SchedulingChannel.html#send_prioritized_tracks', files["api/TrackListRequest.html"])
        for name in ("RangeAzimuthElevation", "TaskKind"):
            self.assertIn(f"{name}.html".encode(), files["api/SchedulingTrackData.html"])
        self.assertIn(b"TrackListResponse.html", files["api/TrackListCompleted.html"])


if __name__ == "__main__":
    unittest.main()
