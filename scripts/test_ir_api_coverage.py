#!/usr/bin/env python3
"""Regression controls use isolated audit/evidence/source copies, never the checkout."""

import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import check_ir_api_coverage as audit


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.upstream = audit.load(audit.ROOT / audit.REFERENCE)
        self.coverage = audit.load(audit.ROOT / audit.COVERAGE)
        review = audit.load(audit.ROOT / audit.REVIEW)
        paths = {audit.REFERENCE, audit.COVERAGE, audit.REPORT, audit.REVIEW, audit.EVIDENCE}
        paths.update(review["source_sha256"])
        paths.update(h["vendor_path"] for h in self.upstream["headers"]
                     if (audit.ROOT / h["vendor_path"]).exists())
        for key in ("types", "operations"):
            for entry in self.coverage[key]:
                for kind in ("native", "ada", "tests"):
                    paths.update(e["path"] for e in entry[kind])
                    if kind == "ada":
                        paths.update(e["path"].replace(".ads", ".adb") for e in entry[kind])
        for relative in paths:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(audit.ROOT / relative, target)

    def write(self, relative, value):
        (self.root / relative).write_text(json.dumps(value, indent=2) + "\n")

    def reject(self, reason):
        self.write(audit.REFERENCE, self.upstream)
        self.write(audit.COVERAGE, self.coverage)
        with self.assertRaisesRegex(audit.Invalid, reason):
            audit.validate(self.root)

    def operation(self, family, payload):
        declaration = next(o for o in self.upstream["operations"]
                           if o["interface"] == family and payload in o["overload"])
        return next(e for e in self.coverage["operations"] if e["id"] == declaration["id"])

    def test_baseline_and_truthful_missing_succeed(self):
        upstream, coverage = audit.validate(self.root)
        self.assertEqual(len(upstream["headers"]), 127)
        for category, total in (("outgoing", 21), ("metadata", 38)):
            self.assertEqual(sum(o["category"] == category for o in upstream["operations"]), total)
        self.assertTrue(any(e["status"] == "missing" for e in coverage["operations"]))

    def test_control_discovery_complete_and_scoped(self):
        entry = self.operation("Control", "getCapabilities()")
        self.assertEqual(entry["status"], "safe_ada")
        self.assertEqual(entry["native"], [{"path": "native/src/ir_channel.cpp",
                                          "symbol": "ams_mel_ir_capability_list_create"}])
        self.assertEqual(entry["ada"], [{"path": "ada/src/ams-mel-ir-discovery.ads",
                                       "symbol": "Capabilities"}])
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

        for payload in ("attachChannel(", "detachChannel("):
            self.assertEqual(self.operation("Control", payload)["status"], "partial")

    def test_standalone_buffer_foundation_not_registration_or_release(self):
        methods = {"init": "safe_ada", "getSize": "safe_ada", "getContext": "safe_ada",
                   "getFlags": "safe_ada", "setFlags": "safe_ada", "addFlag": "safe_ada",
                   "getBufferAddress": "partial", "getImageAddress": "partial"}
        for method, status in methods.items():
            entry = self.operation("Buffer", method + "(")
            self.assertEqual(entry["status"], status)
            self.assertTrue(any(e["path"] == "native/src/ir_buffer.cpp" for e in entry["native"]))
            self.assertTrue(any(e["path"] == "ada/src/ams-mel-ir-buffer.ads" for e in entry["ada"]))
            self.assertIn({"path": "native/tests/test_ir_buffer.c", "symbol": "main"}, entry["tests"])
            self.assertIn({"path": "ada/tests/src/ams_mel_ir_buffer_tests.adb", "symbol": "Run"}, entry["tests"])
        release = self.operation("Buffer", "release()")
        self.assertEqual(release["status"], "partial")
        self.assertFalse(any(e["path"] == "native/src/ir_buffer.cpp" for e in release["native"]))
        types = {e["id"].rsplit("::", 1)[-1]: e for e in self.coverage["types"]}
        self.assertEqual(types["Buffer"]["status"], "partial")
        self.assertEqual(types["BufferFlag"]["status"], "safe_ada")
        self.assertTrue(all(e["status"] == "represented" for e in types["Buffer"]["representation"]))
        for entry in self.coverage["operations"]:
            if "::Channel::registerBuffer(" in entry["id"] or "::Channel::unregisterBuffer(" in entry["id"]:
                self.assertFalse(any(e["path"] == "native/src/ir_buffer.cpp" for e in entry["native"]))

    def test_application_registration_seven_eligible_families(self):
        supported = {"C2Channel", "HealthStatusChannel", "StackedImageChannel", "ImageChannel",
                     "SchedulingChannel", "InstrumentationChannel", "TrackChannel"}
        for method in ("registerBuffer(", "unregisterBuffer("):
            operation = self.operation("Channel", method)
            self.assertEqual(operation["status"], "safe_ada")
            self.assertIn({"path": "native/tests/test_channel_buffer_registration.c", "symbol": "main"},
                          operation["tests"])
            self.assertIn({"path": "ada/tests/src/ams_mel_ir_registration_tests.adb", "symbol": "Run"},
                          operation["tests"])
            exposures = [e for e in self.coverage["inherited"] if e["coverage_id"] == operation["id"]]
            self.assertEqual({e["id"].split("|")[0] for e in exposures}, supported)
            self.assertTrue(all(e["status"] == "safe_ada" for e in exposures))
            image = next(e for e in exposures if e["id"].startswith("ImageChannel|"))
            self.assertIn("Mono8 acquisition Image", image["notes"])
            self.assertIn({"path": "native/tests/test_channel_buffer_registration.c", "symbol": "pixels"},
                          operation["tests"])
            self.assertIn({"path": "ada/tests/src/ams_mel_ir_registration_tests.adb", "symbol": "Acquisition"},
                          operation["tests"])
            self.assertIn("16 additional host buffers", " ".join(operation["limitations"]))
        for status, expected in (("partial", 7), ("missing", 2), ("provider_only", 64), ("native_only", 0)):
            self.assertEqual(sum(e["status"] == status for e in self.coverage["operations"]), expected)
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_image_candidate_is_independent(self):
        image = self.operation("ImageChannel", "CandidateObjectMessage*const")
        track = self.operation("TrackChannel", "CandidateObjectMessage*const")
        self.assertEqual(image["status"], "safe_ada")
        self.assertEqual(track["status"], "safe_ada")
        self.assertEqual(image["native"][0]["symbol"], "ams_mel_ir_image_candidate_open")
        self.assertNotEqual(image["native"], track["native"])
        self.assertEqual([i["symbol"] for i in image["ada"]],
                         ["Open_Candidate_Objects", "Receive_Candidate_Objects", "Candidate_Object_Counters"])
        self.assertEqual(self.operation("ImageChannel", "LOS3D_KinematicsType")["status"], "safe_ada")
        self.assertEqual([t["status"] for t in self.coverage["types"]
                          if t["id"].endswith("::CandidateObjectMessage")], ["safe_ada"])

    def test_image_preproc_is_independent(self):
        image = self.operation("ImageChannel", "CandidateObjectPreProcMessage*const")
        track = self.operation("TrackChannel", "CandidateObjectPreProcMessage*const")
        self.assertEqual(image["status"], "safe_ada")
        self.assertEqual(track["status"], "safe_ada")
        self.assertNotEqual(image["native"], track["native"])
        self.assertEqual(image["native"][0]["symbol"], "ams_mel_ir_image_candidate_preproc_open")
        self.assertEqual([i["symbol"] for i in image["ada"]],
                         ["Open_Candidate_Object_PreProcs", "Receive_Candidate_Object_PreProcs",
                          "Candidate_Object_PreProc_Counters"])
        self.assertEqual([t["status"] for t in self.coverage["types"]
                          if t["id"].endswith("::CandidateObjectPreProcMessage")], ["safe_ada"])

    def test_image_preproc_requires_own_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_image_candidate_preproc_open;", ""))
        self.reject("missing native export")

    def test_image_candidate_requires_own_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_image_candidate_open;", ""))
        self.reject("missing native export")

    def test_application_registration_requires_native_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_channel_register_buffer;\n", ""))
        self.reject("missing native export")

    def test_application_registration_requires_acquisition_evidence(self):
        operation = self.operation("Channel", "registerBuffer(")
        operation["tests"] = [t for t in operation["tests"] if t["symbol"] != "pixels"]
        self.reject("unreviewed binding/classification claim: operations")

    def test_application_unregister_requires_safe_ada_implementation(self):
        path = self.root / "ada/src/ams-mel-ir-channel.adb"
        path.write_text(path.read_text().replace("Unregister_Buffer", "Unbound_Buffer"))
        self.reject("missing Ada implementation")

    def test_standalone_buffer_needs_real_native_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_buffer_get_flags;\n", ""))
        self.reject("missing native export")

    def test_standalone_buffer_safe_api_has_no_native_address_or_release(self):
        source = (self.root / "ada/src/ams-mel-ir-buffer.ads").read_text()
        public = source.split("\nprivate\n")[0]
        declarations = audit.uncomment(public)
        # Ada comments are stripped separately: the shared lexer handles C++.
        import re
        declarations = re.sub(r"--[^\n]*", "", declarations)
        self.assertNotRegex(declarations, r"\bSystem\s*\.|\bInterfaces\.C\b|\bImport\b")
        self.assertNotRegex(declarations, r"(?i)\b(?:function|procedure)\s+(?:release|register|unregister)\b")

    def test_standalone_buffer_safe_ada_needs_compiled_c_evidence(self):
        entry = self.operation("Buffer", "getFlags(")
        entry["tests"] = [e for e in entry["tests"] if not e["path"].endswith(".c")]
        self.reject("safe Ada claim lacks C/Ada tests")

    def test_image_control_attachment_is_separate_from_acquisition(self):
        entry = self.operation("Control", "attachChannel(")
        self.assertIn({"path": "native/src/ir_stream.cpp",
                       "symbol": "ams_mel_ir_image_control_open"}, entry["native"])
        self.assertIn({"path": "ada/src/ams-mel-ir.ads",
                       "symbol": "Open_Image_Control"}, entry["ada"])
        self.assertIn({"path": "native/tests/test_ir_image_control.c",
                       "symbol": "main"}, entry["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_image_control_tests.adb",
                       "symbol": "Run"}, entry["tests"])
        profiles = {e["name"]: e["status"] for e in self.coverage["image_capabilities"]}
        self.assertEqual(profiles["Control-only Image attachment"], "safe_ada")
        self.assertEqual(profiles["Mono8 single-band"], "safe_ada")
        self.assertEqual(profiles["Generic application-managed buffers"], "partial")
        self.assertEqual(profiles["Higher-bit-depth monochrome"], "partial")
        for name in ("Packed pixel formats", "RGB", "Bayer", "Multiband", "GPU/RDMA buffers"):
            self.assertEqual(profiles[name], "missing")
        for payload in ("attachChannel(", "detachChannel("):
            self.assertEqual(self.operation("Control", payload)["status"], "partial")

    def test_stacked_foundation_not_acquisition(self):
        upstream, coverage = audit.validate(self.root)
        exposures = [e for e in coverage["inherited"] if e["id"].startswith("StackedImageChannel|")]
        self.assertEqual(sum(e["status"] == "safe_ada" for e in exposures), 8)
        self.assertEqual(sum(e["status"] == "partial" for e in exposures), 0)
        self.assertEqual(sum(e["status"] == "missing" for e in exposures), 0)
        self.assertEqual(next(e for e in coverage["types"] if e["id"].endswith("::StackedImageChannel"))["status"], "partial")
        self.assertEqual(next(e for e in coverage["image_capabilities"] if e["name"] == "StackedImage")["status"], "partial")
        self.assertEqual(self.operation("StackedImageChannel", "registerMetadataCallback(")["status"], "safe_ada")
        self.assertEqual(sum(e["status"] == "safe_ada" for e in coverage["operations"]), 75)

    def test_common_disable_all_families_including_acquisition_image(self):
        operation = self.operation("Channel", "disable()")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertIn({"path": "native/src/common_channel_requests.cpp",
                       "symbol": "ams_mel_ir_channel_disable"}, operation["native"])
        self.assertIn({"path": "ada/src/ams-mel-ir-channel.ads", "symbol": "Disable"},
                      operation["ada"])
        self.assertIn({"path": "native/tests/test_channel_disable.c", "symbol": "main"},
                      operation["tests"])
        self.assertIn({"path": "native/tests/test_channel_disable_instrumentation.c", "symbol": "main"},
                      operation["tests"])
        self.assertIn({"path": "native/tests/test_channel_disable_track.c", "symbol": "main"},
                      operation["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_disable_tests.adb", "symbol": "Run"},
                      operation["tests"])
        self.assertIn({"path": "native/tests/test_channel_disable_image.c", "symbol": "main"},
                      operation["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_disable_tests.adb", "symbol": "Acquisition_Cycle"},
                      operation["tests"])
        for entry in self.coverage["inherited"]:
            if entry["id"].endswith("::Channel::disable()"):
                family = entry["id"].split("|")[0]
                self.assertEqual(entry["status"], "safe_ada")
                if family == "ImageChannel":
                    self.assertIn("acquisition Image now supports standalone Disable", entry["notes"])
        for name in ("registerBuffer(", "unregisterBuffer("):
            self.assertEqual(self.operation("Channel", name)["status"], "safe_ada")
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_track_consumer_coverage(self):
        channel = next(t for t in self.coverage["types"] if t["id"].endswith("::TrackChannel"))
        self.assertEqual(channel["status"], "safe_ada")
        self.assertEqual(channel["representation"], [])
        self.assertIn({"path": "native/tests/test_channel_disable_track.c", "symbol": "buffer_obligations"},
                      channel["tests"])
        entries = {e["id"]: e["status"] for e in self.coverage["operations"]}
        specific = [entries[o["id"]] for o in self.upstream["operations"]
                    if o["interface"] == "TrackChannel" and o["category"] != "destructor"]
        self.assertEqual(specific, ["safe_ada"] * 6)
        inherited = {e["id"].split("::Channel::", 1)[1]: e["status"]
                     for e in self.coverage["inherited"] if e["id"].startswith("TrackChannel|")}
        self.assertEqual(len(inherited), 8)
        self.assertTrue(all(s == "safe_ada" for s in inherited.values()))

    def test_instrumentation_consumer_coverage(self):
        channel = next(t for t in self.coverage["types"] if t["id"].endswith("::InstrumentationChannel"))
        self.assertEqual(channel["status"], "safe_ada")
        self.assertEqual(channel["representation"], [])
        entries = {e["id"]: e["status"] for e in self.coverage["operations"]}
        specific = [entries[o["id"]] for o in self.upstream["operations"]
                    if o["interface"] == "InstrumentationChannel" and o["category"] != "destructor"]
        inherited = [e["status"] for e in self.coverage["inherited"]
                     if e["id"].startswith("InstrumentationChannel|")]
        self.assertEqual(inherited, ["safe_ada"] * 8)
        self.assertEqual(specific, ["safe_ada", "safe_ada"])

    def test_instrumentation_buffer_evidence_cannot_be_borrowed(self):
        channel = next(t for t in self.coverage["types"] if t["id"].endswith("::InstrumentationChannel"))
        channel["tests"][0] = {"path": "native/tests/test_channel_disable_unsupported.c", "symbol": "main"}
        self.reject("unreviewed binding/classification claim: types")

    def test_common_comms_metadata_all_seven_families(self):
        operation = self.operation("Channel", "ChannelCommsTestRep")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertIn({"path": "native/src/common_channel_requests.cpp",
                       "symbol": "ams_mel_ir_channel_comms_metadata_open"}, operation["native"])
        self.assertIn({"path": "ada/src/ams-mel-ir-channel-metadata.ads",
                       "symbol": "Open"}, operation["ada"])
        self.assertIn({"path": "native/tests/test_channel_comms_metadata.c", "symbol": "main"},
                      operation["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_comms_metadata_tests.adb", "symbol": "Run"},
                      operation["tests"])
        exposures = {e["id"].split("|")[0]: e["status"] for e in self.coverage["inherited"]
                     if e["coverage_id"] == operation["id"]}
        self.assertEqual(exposures, {
            "C2Channel": "safe_ada", "HealthStatusChannel": "safe_ada",
            "ImageChannel": "safe_ada", "StackedImageChannel": "safe_ada",
            "InstrumentationChannel": "safe_ada", "TrackChannel": "safe_ada",
            "SchedulingChannel": "safe_ada"})
        self.assertIn({"path": "native/tests/test_channel_disable_instrumentation.c",
                       "symbol": "combined_streams"}, operation["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_comms_metadata_tests.adb",
                       "symbol": "Instrumentation_Lifecycle"}, operation["tests"])
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_control_discovery_needs_c_and_ada_tests(self):
        entry = self.operation("Control", "getCapabilities()")
        entry["tests"] = [e for e in entry["tests"] if not e["path"].endswith(".c")]
        self.reject("safe Ada claim lacks C/Ada tests")

    def test_control_discovery_needs_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("ams_mel_ir_capability_list_create;", ""))
        self.reject("missing native export")

    def test_missing_upstream_header(self):
        self.upstream["headers"].pop()
        self.reject("frozen headers inventory mismatch")

    def test_missing_method_overload(self):
        self.upstream["operations"].pop()
        self.reject("frozen operations inventory mismatch")

    def test_duplicate_method_identity(self):
        self.upstream["operations"].append(copy.deepcopy(self.upstream["operations"][0]))
        self.reject("duplicate upstream operations identity")

    def test_incorrect_pinned_blob(self):
        self.upstream["headers"][0]["blob"] = "0" * 40
        self.reject("frozen headers declaration/blob/signature mismatch")

    def test_changed_signature(self):
        self.upstream["operations"][0]["signature"] += " malformed"
        self.reject("frozen operations declaration/blob/signature mismatch")

    def test_unsupported_classification(self):
        self.coverage["operations"][0]["status"] = "probably_complete"
        self.reject("unsupported classification")

    def test_malformed_coverage_schema(self):
        self.coverage["operations"][0]["complete"] = True
        self.reject("coverage entry schema")

    def test_fake_safe_ada_complete(self):
        # EraseCommand now exists: removing its evidence must still fail closed.
        self.operation("C2Channel", "send(EraseCommand)")["tests"] = []
        self.reject("safe Ada claim lacks native/Ada/test evidence")

    def test_erase_slice_is_complete_and_scoped(self):
        send = self.operation("C2Channel", "send(EraseCommand)")
        self.assertEqual(send["status"], "safe_ada")
        self.assertEqual(send["native"][0]["symbol"], "ams_mel_ir_c2_submit_erase")
        self.assertEqual(send["ada"][0]["symbol"], "Submit_Erase_Command")
        for name in ("EraseCommand", "EraseCommandType"):
            entry = next(t for t in self.coverage["types"] if t["id"].endswith("::" + name))
            self.assertEqual(entry["status"], "safe_ada")
        command = next(t for t in self.coverage["types"] if t["id"].endswith("::EraseCommand"))
        self.assertEqual([f["upstream"] for f in command["representation"]],
                         ["getCommandID", "getEraseCommandType"])
        self.assertTrue(all(f["status"] == "represented" for f in command["representation"]))
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_c2_system_response_slice_is_independent_and_scoped(self):
        # IRMEL-ADA-008: exactly the C2 overload moves to safe_ada with its own
        # C2 export and safe Ada operation; the Track overload keeps its own
        # independent evidence and no data declaration is reclassified.
        c2 = self.operation("C2Channel", "send(SystemTrackDataResponse)")
        track = self.operation("TrackChannel", "send(SystemTrackDataResponse)")
        self.assertEqual(c2["status"], "safe_ada")
        self.assertEqual(c2["native"], [{"path": "native/src/ir_c2.cpp",
                                         "symbol": "ams_mel_ir_c2_submit_system_track_data_response"}])
        self.assertEqual(c2["ada"], [{"path": "ada/src/ams-mel-ir-c2-system_data.ads",
                                      "symbol": "Submit_System_Track_Data_Response"}])
        self.assertIn({"path": "native/tests/test_ir_c2_system_response.c", "symbol": "main"}, c2["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_c2_system_data_tests.adb", "symbol": "Run"},
                      c2["tests"])
        self.assertEqual(track["status"], "safe_ada")
        self.assertEqual(track["native"][0]["symbol"], "ams_mel_ir_track_submit_system_track_data_response")
        self.assertNotEqual(c2["native"], track["native"])
        self.assertNotEqual(c2["ada"], track["ada"])
        for name in ("SystemTrackDataResponse", "CommandStatus"):
            entry = next(t for t in self.coverage["types"] if t["id"] == "ir:type:ams::iface::irmel::" + name)
            self.assertEqual(entry["status"], "safe_ada")
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_c2_system_response_evidence_removal_fails_closed(self):
        self.operation("C2Channel", "send(SystemTrackDataResponse)")["tests"] = []
        self.reject("safe Ada claim lacks native/Ada/test evidence")

    def test_optical_distortion_map_slice_is_exact(self):
        # IRMEL-ADA-009: exactly the ImageChannel ODM registration plus the
        # OpticalDistortionMap and ForwardRightDown data declarations move to
        # safe_ada. RowCol was already safe_ada and keeps its Track evidence.
        odm = self.operation("ImageChannel", "OpticalDistortionMap")
        self.assertEqual(odm["status"], "safe_ada")
        self.assertEqual(odm["native"], [{"path": "native/src/ir_image_odm.cpp",
                                          "symbol": "ams_mel_ir_image_odm_open"}])
        self.assertEqual([a["symbol"] for a in odm["ada"]],
                         ["Open_Optical_Distortion_Map", "Receive_Optical_Distortion_Map"])
        self.assertIn({"path": "native/tests/test_ir_image_odm.c", "symbol": "main"}, odm["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_image_odm_tests.adb", "symbol": "Run"},
                      odm["tests"])
        # Independent of the four-kind metadata Open and the other opt-in owners.
        for payload in ("BadPixelList", "NUC_TempData", "CameraCommandResp"):
            other = self.operation("ImageChannel", payload)
            self.assertEqual(other["status"], "safe_ada")
            self.assertNotIn("ams_mel_ir_image_odm_open", [n["symbol"] for n in other["native"]])
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        self.assertEqual(types["OpticalDistortionMap"]["status"], "safe_ada")
        self.assertEqual([f["upstream"] for f in types["OpticalDistortionMap"]["representation"]],
                         ["getWidth", "getHeight", "getRightSize", "getDownSize", "getPixelsPerOdm",
                          "getRightMin", "getRightMax", "getDownMin", "getDownMax", "getFrd", "getRowCol"])
        self.assertEqual(types["ForwardRightDown"]["status"], "safe_ada")
        self.assertEqual([f["upstream"] for f in types["ForwardRightDown"]["representation"]],
                         ["getForward", "getRight", "getDown"])
        for name in ("OpticalDistortionMap", "ForwardRightDown"):
            self.assertTrue(all(f["status"] == "represented" for f in types[name]["representation"]))
        self.assertEqual(types["RowCol"]["status"], "safe_ada")
        self.assertEqual(types["RowCol"]["native"][0]["symbol"], "ams_mel_ir_track_metadata_open")
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_line_of_sight_quaternion_slice_is_exact(self):
        # IRMEL-ADA-010: exactly the ImageChannel LineOfSightQuaternion registration
        # and the LineOfSightQuaternion declaration move to safe_ada. The canonical
        # Quaternion and ForwardRightDown were already safe_ada and keep their evidence.
        losq = self.operation("ImageChannel", "LineOfSightQuaternion")
        self.assertEqual(losq["status"], "safe_ada")
        self.assertEqual(losq["native"], [{"path": "native/src/ir_image_los_quaternion.cpp",
                                           "symbol": "ams_mel_ir_image_los_quaternion_open"}])
        self.assertEqual([a["symbol"] for a in losq["ada"]],
                         ["Open_Line_Of_Sight_Quaternion", "Receive_Line_Of_Sight_Quaternion"])
        self.assertIn({"path": "native/tests/test_ir_image_los_quaternion.c", "symbol": "main"},
                      losq["tests"])
        self.assertIn({"path": "ada/tests/src/ams_mel_ir_image_los_quaternion_tests.adb",
                       "symbol": "Run"}, losq["tests"])
        # Independent of the four-kind metadata Open and the other opt-in owners.
        for payload in ("BadPixelList", "LineOfSightEuler", "LineOfSightReport", "NUC_TempData",
                        "CameraCommandResp", "OpticalDistortionMap"):
            other = self.operation("ImageChannel", payload)
            self.assertEqual(other["status"], "safe_ada")
            self.assertNotIn("ams_mel_ir_image_los_quaternion_open",
                             [n["symbol"] for n in other["native"]])
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        entry = types["LineOfSightQuaternion"]
        self.assertEqual(entry["status"], "safe_ada")
        self.assertEqual([f["upstream"] for f in entry["representation"]],
                         ["getSystemTime", "getQ_xyzw", "getPqr_rps"])
        self.assertTrue(all(f["status"] == "represented" for f in entry["representation"]))
        # Canonical component types are reused, not reclassified.
        self.assertEqual(types["Quaternion"]["status"], "safe_ada")
        self.assertEqual(types["Quaternion"]["native"][0]["symbol"], "ams_mel_ir_stream_receive_snapshot")
        self.assertEqual(types["ForwardRightDown"]["status"], "safe_ada")
        self.assertEqual(types["ForwardRightDown"]["native"][0]["symbol"], "ams_mel_ir_image_odm_open")
        self.assertEqual(self.operation("ImageChannel", "LOS3D_KinematicsType")["status"], "safe_ada")
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_scheduling_consumer_api_is_complete(self):
        # The opaque typed owner and common view expose all applicable operations.
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        self.assertEqual(types["SchedulingChannel"]["status"], "safe_ada")
        self.assertEqual(types["SchedulingChannel"]["representation"], [])
        self.assertEqual(types["ScanPerformanceReport"]["status"], "safe_ada")
        specific = [o for o in self.upstream["operations"]
                    if o["interface"] == "SchedulingChannel" and o["category"] != "destructor"]
        self.assertEqual(sorted(o["overload"].split("(")[0] for o in specific),
                         ["exec"] * 4 + ["registerMetadataCallback"] * 6 + ["send"])
        entries = {e["id"]: e for e in self.coverage["operations"]}
        for operation in specific:
            self.assertEqual(entries[operation["id"]]["status"], "safe_ada", operation["id"])
        inherited = {e["id"].split("Channel::")[-1]: e["status"] for e in self.coverage["inherited"]
                     if e["id"].startswith("SchedulingChannel|")}
        self.assertEqual(inherited, {
            "disable()": "safe_ada", "enable()": "safe_ada",
            "getCapabilities() const": "safe_ada", "send(ChannelCommsTestReq)": "safe_ada",
            "sendKeepAliveRep()": "safe_ada",
            "registerBuffer(std::shared_ptr<Buffer>)": "safe_ada",
            "unregisterBuffer(std::shared_ptr<Buffer>)": "safe_ada",
            "registerMetadataCallback(std::function<void(Channel&,const ChannelCommsTestRep*const)>)":
                "safe_ada"})
        self.assertEqual(sum(status == "safe_ada" for status in inherited.values()), 8)
        self.assertEqual(len(specific) + sum(status == "safe_ada" for status in inherited.values()), 19)
        self.assertEqual(entries["ir:operation:ams::iface::irmel::Channel::disable()"]["status"],
                         "safe_ada")
        headers = {h["id"]: h for h in self.coverage["headers"]}
        types_closure = {"AbortTask.h", "IRSTScanTask.h", "IRSTStareTask.h", "IRSTTrackTask.h",
                         "PrioritizedTrackListCmd.h", "UpdateTrackListResponse.h", "TaskInfo.h",
                         "StareTaskParam.h", "TrackTaskParam.h", "TrackTaskData.h",
                         "TrackData.h", "TrackListResponse.h"}
        closure = [h for h in self.upstream["headers"]
                   if "/scheduling/" in h["path"]
                   or ("/irmel-types/" in h["path"] and h["path"].rsplit("/", 1)[1] in types_closure)]
        self.assertEqual(len(closure), 20)
        self.assertTrue(all(headers[h["id"]]["vendored"] for h in closure))
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_scan_task_complete_outgoing_slice(self):
        operation = self.operation("SchedulingChannel", "exec(IRSTScanTask)")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual(operation["native"][0]["symbol"], "ams_mel_ir_scheduling_exec_scan")
        self.assertEqual(operation["ada"][0]["symbol"], "Exec_Scan")
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        for name in ("IRSTScanTask",):
            self.assertEqual(types[name]["status"], "safe_ada")
            self.assertTrue(all(f["status"] == "represented" and f["evidence"]
                                for f in types[name]["representation"]))
        self.assertEqual([f["upstream"] for f in types["IRSTScanTask"]["representation"]],
                         ["getCommandID", "getParams", "getTaskInfo"])

    def test_track_task_complete_fixed_array_slice(self):
        operation = self.operation("SchedulingChannel", "exec(IRSTTrackTask)")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual(operation["native"][0]["symbol"], "ams_mel_ir_scheduling_exec_track")
        self.assertEqual(operation["ada"][0]["symbol"], "Exec_Track")
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        for name in ("IRSTTrackTask", "TrackTaskParam", "TrackTaskData"):
            self.assertEqual(types[name]["status"], "safe_ada")
            self.assertEqual(len(types[name]["representation"]), 3)
            self.assertTrue(all(f["status"] == "represented" and f["evidence"]
                                for f in types[name]["representation"]))

    def test_track_task_target_array_getter_omission_rejected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::TrackTaskParam"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_track_task_requires_native_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_scheduling_exec_track;\n", ""))
        self.reject("missing native export")

    def test_prioritized_list_is_independent_of_metadata(self):
        operation = self.operation("SchedulingChannel", "send(PrioritizedTrackListCmd)")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual([e["symbol"] for e in operation["native"]],
                         ["ams_mel_ir_scheduling_send_prioritized_tracks",
                          "ams_mel_ir_track_list_request_wait", "ams_mel_ir_track_list_request_close"])
        metadata = self.operation("SchedulingChannel", "UpdateTrackListResponse")
        self.assertEqual(metadata["status"], "safe_ada")
        self.assertEqual([e["symbol"] for e in metadata["native"]],
                         ["ams_mel_ir_scheduling_update_track_list_open"])
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        for name, getters in (("PrioritizedTrackListCmd", 5), ("TrackData", 13), ("TrackListResponse", 0)):
            self.assertEqual(types[name]["status"], "safe_ada")
            self.assertEqual(len(types[name]["representation"]), getters)
            self.assertTrue(all(f["status"] == "represented" and f["evidence"]
                                for f in types[name]["representation"]))

    def test_prioritized_track_data_getter_omission_rejected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::TrackData"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_prioritized_list_requires_typed_wait_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_track_list_request_wait;\n", ""))
        self.reject("missing native export")

    def test_stare_task_complete_outgoing_slice(self):
        operation = self.operation("SchedulingChannel", "exec(IRSTStareTask)")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual(operation["native"][0]["symbol"], "ams_mel_ir_scheduling_exec_stare")
        self.assertEqual(operation["ada"][0]["symbol"], "Exec_Stare")
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        for name in ("IRSTStareTask", "StareTaskParam"):
            self.assertEqual(types[name]["status"], "safe_ada")
            self.assertTrue(all(f["status"] == "represented" and f["evidence"]
                                for f in types[name]["representation"]))
        self.assertEqual([f["upstream"] for f in types["IRSTStareTask"]["representation"]],
                         ["getCommandID", "getParams", "getTaskInfo"])
        self.assertEqual([f["upstream"] for f in types["StareTaskParam"]["representation"]],
                         ["getCenter", "getCentFrameRefEl", "getCentFrameRefAz", "getDurationNanoseconds"])

    def test_stare_task_getter_omission_is_rejected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::StareTaskParam"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_stare_task_requires_native_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_scheduling_exec_stare;\n", ""))
        self.reject("missing native export")

    def test_abort_task_complete_outgoing_slice(self):
        operation = self.operation("SchedulingChannel", "exec(AbortTask)")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual(operation["native"][0]["symbol"], "ams_mel_ir_scheduling_exec_abort")
        self.assertEqual(operation["ada"][0]["symbol"], "Exec_Abort")
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        for name in ("AbortTask", "TaskInfo", "TaskListAction"):
            self.assertEqual(types[name]["status"], "safe_ada")
        self.assertEqual([f["upstream"] for f in types["TaskInfo"]["representation"]],
                         ["getSystemTime", "getReqId", "getAction",
                          "getPrecedenceWithinPriority", "getPriority"])
        self.assertTrue(all(f["status"] == "represented" for f in types["TaskInfo"]["representation"]))
        self.assertTrue(any("no published getter" in s for s in types["AbortTask"]["limitations"]))

    def test_abort_task_getter_omission_is_rejected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::TaskInfo"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_execute_task_ack_complete_and_scheduling_scope(self):
        operation = self.operation("SchedulingChannel", "ExecuteTaskAck")
        self.assertEqual(operation["status"], "safe_ada")
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::ExecuteTaskAck"))
        self.assertEqual(entry["status"], "safe_ada")
        self.assertEqual([(f["upstream"], f["status"]) for f in entry["representation"]],
                         [("getCommandID", "represented"), ("getReqId", "represented")])
        self.assertTrue(all(f["evidence"] for f in entry["representation"]))
        operations = [e for e in self.coverage["operations"] if "SchedulingChannel::" in e["id"]]
        self.assertEqual(sum(e["status"] == "safe_ada" for e in operations), 11)
        self.assertEqual(sum(e["status"] == "missing" for e in operations), 0)
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_execute_task_ack_needs_c_and_ada_evidence(self):
        self.operation("SchedulingChannel", "ExecuteTaskAck")["tests"] = []
        self.reject("safe Ada claim lacks native/Ada/test evidence")

    def test_execute_task_ack_getter_omission_is_rejected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::ExecuteTaskAck"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_task_executing_complete_and_independent(self):
        # IRMEL-ADA-013: exactly the TaskExecutingRep callback, payload and its two enums move.
        operation = self.operation("SchedulingChannel", "TaskExecutingRep")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual([e["symbol"] for e in operation["native"]],
                         ["ams_mel_ir_scheduling_task_executing_open"])
        self.assertNotEqual(operation["native"], self.operation("SchedulingChannel", "ExecuteTaskAck")["native"])
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]
                 if t["id"].startswith("ir:type:ams::iface::irmel::")}
        entry = types["TaskExecutingRep"]
        self.assertEqual(entry["status"], "safe_ada")
        self.assertEqual([(f["upstream"], f["status"]) for f in entry["representation"]],
                         [(g, "represented") for g in (
                             "getCommandID", "getActivityId", "getReqId", "getTask",
                             "getEstimatedDuration", "getTrackId", "getPrevActivityId",
                             "getPrevReqId", "getPrevTask", "getPrevTaskStatus")])
        self.assertTrue(all(f["evidence"] for f in entry["representation"]))
        for name in ("Task", "TaskCompStatus"):
            self.assertEqual(types[name]["status"], "safe_ada", name)
            self.assertTrue(types[name]["limitations"], name)
        self.assertTrue(any("NumTaskTypes" in x for x in types["Task"]["limitations"]))
        self.assertTrue(any("previous task" in x for x in types["TaskCompStatus"]["limitations"]))
        task = next(t for t in self.upstream["types"] if t["id"] == "ir:type:ams::iface::irmel::Task")
        alternatives = [a.split("///")[0].strip() for m in task["members"]
                        for a in m["declaration"].split(",") if a.split("///")[0].strip()]
        self.assertEqual(alternatives[11:], ["Reserved%d" % n for n in range(1, 7)] + ["NumTaskTypes"])
        self.assertEqual(types["SchedulingChannel"]["status"], "safe_ada")
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_schedule_created_complete_nested_payload_only(self):
        operation = self.operation("SchedulingChannel", "SchedCreatedRep")
        self.assertEqual(operation["status"], "safe_ada")
        types = {entry["id"].rsplit("::", 1)[-1]: entry for entry in self.coverage["types"]}
        for name, getters in (
            ("SchedCreatedRep", ("getCommandID", "getScanId", "getEstDuration", "getActivityCount", "getActivity")),
            ("ActivityRecord", ("getActivityId", "getTaskId", "getTrackId", "getPosition", "getDuration")),
        ):
            self.assertEqual(types[name]["status"], "safe_ada")
            self.assertEqual({f["upstream"] for f in types[name]["representation"]}, set(getters))
            self.assertTrue(all(f["status"] == "represented" and f["evidence"]
                                for f in types[name]["representation"]))
        self.assertEqual(types["SchedulingChannel"]["status"], "safe_ada")

    def test_schedule_created_missing_nested_field_is_rejected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("irmel::ActivityRecord"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_update_track_list_has_exact_two_getters(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::UpdateTrackListResponse"))
        self.assertEqual(entry["status"], "safe_ada")
        self.assertEqual([(f["upstream"], f["status"]) for f in entry["representation"]],
                         [("getCommandID", "represented"), ("getTrackListResponse", "represented")])
        self.assertTrue(all(f["evidence"] for f in entry["representation"]))

    def test_update_track_list_requires_both_fields(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::UpdateTrackListResponse"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_update_track_list_requires_distinct_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_scheduling_update_track_list_open;\n", ""))
        self.reject("missing native export")

    def test_task_events_complete_optional_slice(self):
        operation = self.operation("SchedulingChannel", "TaskEvents")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual([e["symbol"] for e in operation["native"]],
                         ["ams_mel_ir_scheduling_task_events_" + suffix for suffix in
                          ("open", "receive", "get_counters", "close", "event_view", "event_close")])
        types = {t["id"]: t for t in self.coverage["types"]}
        task_events = types["ir:type:ams::iface::irmel::TaskEvents"]
        self.assertEqual(task_events["status"], "safe_ada")
        self.assertEqual([f["upstream"] for f in task_events["representation"]],
                         ["getEventType", "getScanBar", "getStopNumber", "getSystemTime", "getTrackId"])
        self.assertTrue(all(f["status"] == "represented" and f["evidence"]
                            for f in task_events["representation"]))
        self.assertEqual(types["ir:type:ams::iface::irmel::EventType"]["status"], "safe_ada")

    def test_scan_performance_complete_optional_slice(self):
        operation = self.operation("SchedulingChannel", "ScanPerformanceReport")
        self.assertEqual(operation["status"], "safe_ada")
        self.assertEqual([e["symbol"] for e in operation["native"]],
                         ["ams_mel_ir_scheduling_scan_performance_" + suffix for suffix in
                          ("open", "receive", "get_counters", "close", "event_view", "event_close")])
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        self.assertEqual([(f["upstream"], f["status"])
                          for f in types["ScanPerformanceReport"]["representation"]],
                         [("getCommanded", "represented"), ("getAchieved", "represented")])
        for name in ("ScanParam", "ScanType", "CoordFrameRef", "DegradationMethod"):
            self.assertEqual(types[name]["status"], "safe_ada")
            self.assertFalse(any("scan_performance" in e["symbol"] for e in types[name]["native"]))

    def test_scan_performance_requires_achieved_and_its_own_event_view(self):
        path = self.root / "native/src/exports.map"
        original = path.read_text()
        path.write_text(original.replace("        ams_mel_ir_scheduling_scan_performance_event_view;\n", ""))
        self.reject("missing native export")
        path.write_text(original)
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::ScanPerformanceReport"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_task_events_rejects_omitted_track_id(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::TaskEvents"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_task_events_requires_its_own_event_view_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_scheduling_task_events_event_view;\n", ""))
        self.reject("missing native export")

    def test_task_executing_needs_c_and_ada_evidence(self):
        self.operation("SchedulingChannel", "TaskExecutingRep")["tests"] = []
        self.reject("safe Ada claim lacks native/Ada/test evidence")

    def test_task_executing_getter_omission_is_rejected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("irmel::TaskExecutingRep"))
        entry["representation"].pop(4)
        self.reject("field representation inventory mismatch")

    def test_task_enum_claim_needs_evidence(self):
        entry = next(t for t in self.coverage["types"] if t["id"] == "ir:type:ams::iface::irmel::Task")
        entry["ada"] = []
        self.reject("safe Ada claim lacks native/Ada/test evidence")

    def test_scheduling_exec_claim_is_rejected(self):
        # A Scheduling exec cannot be claimed safe Ada by borrowing the foundation evidence;
        # the borrowed sources exist, so only the independently hashed review rejects it.
        for relative in ("native/src/ir_scheduling.cpp", "ada/src/ams-mel-ir-scheduling.ads",
                         "ada/src/ams-mel-ir-scheduling.adb",
                         "native/tests/test_ir_scheduling_foundation.c",
                         "ada/tests/src/ams_mel_ir_scheduling_tests.adb"):
            target_path = self.root / relative
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(audit.ROOT / relative, target_path)
        target = self.operation("SchedulingChannel", "exec(IRSTTrackTask)")
        target.update(status="safe_ada",
                      native=[{"path": "native/src/ir_scheduling.cpp",
                               "symbol": "ams_mel_ir_scheduling_open"}],
                      ada=[{"path": "ada/src/ams-mel-ir-scheduling.ads", "symbol": "Open"}],
                      tests=[{"path": "native/tests/test_ir_scheduling_foundation.c",
                              "symbol": "main"},
                             {"path": "ada/tests/src/ams_mel_ir_scheduling_tests.adb",
                              "symbol": "Run"}])
        self.reject("unreviewed binding/classification claim")

    def test_scheduling_vendored_header_presence_is_enforced(self):
        entry = next(h for h in self.coverage["headers"]
                     if h["id"].endswith("scheduling/SchedulingChannel.h"))
        entry["vendored"] = False
        self.reject("vendor presence")

    def test_line_of_sight_quaternion_evidence_removal_fails_closed(self):
        self.operation("ImageChannel", "LineOfSightQuaternion")["tests"] = []
        self.reject("safe Ada claim lacks native/Ada/test evidence")

    def test_line_of_sight_quaternion_field_omission_is_detected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::LineOfSightQuaternion"))
        entry["representation"] = [f for f in entry["representation"] if f["upstream"] != "getPqr_rps"]
        self.reject("field representation inventory mismatch")

    def test_optical_distortion_map_evidence_removal_fails_closed(self):
        self.operation("ImageChannel", "OpticalDistortionMap")["tests"] = []
        self.reject("safe Ada claim lacks native/Ada/test evidence")

    def test_optical_distortion_map_field_omission_is_detected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::OpticalDistortionMap"))
        entry["representation"] = [f for f in entry["representation"] if f["upstream"] != "getRowCol"]
        self.reject("field representation inventory mismatch")

    def test_forward_right_down_component_omission_is_detected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::ForwardRightDown"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_camera_protection_slice_is_exact(self):
        # IRMEL-ADA-004: exactly the C2 send and the C2 CameraProtectCmdResp callback,
        # with all three command/response fields and all three CmdResp alternatives.
        send = self.operation("C2Channel", "send(CameraProtectCmd)")
        callback = self.operation("C2Channel", "const CameraProtectCmdResp*const")
        for entry in (send, callback):
            self.assertEqual(entry["status"], "safe_ada")
            self.assertIn({"path": "native/tests/test_ir_camera_protect.c", "symbol": "main"},
                          entry["tests"])
            self.assertIn({"path": "ada/tests/src/ams_mel_ir_camera_protection_tests.adb",
                           "symbol": "Run"}, entry["tests"])
        self.assertEqual(send["native"][0]["symbol"], "ams_mel_ir_c2_submit_camera_protect")
        self.assertEqual(callback["native"][0]["symbol"], "ams_mel_ir_c2_camera_protect_open")
        types = {e["id"].split(":type:")[1]: e for e in self.coverage["types"]}
        for name in ("CameraProtectCmd", "CameraProtectCmdResp", "CmdResp"):
            self.assertEqual(types["ams::iface::irmel::" + name]["status"], "safe_ada")
        for name, getters in (("CameraProtectCmd", ["getCommandID", "getResponseTime", "getProtectFlag"]),
                              ("CameraProtectCmdResp", ["getCommandID", "getResponseTime",
                                                        "getCommandResponse"])):
            entry = types["ams::iface::irmel::" + name]
            self.assertEqual([f["upstream"] for f in entry["representation"]], getters)
            self.assertTrue(all(f["status"] == "represented" for f in entry["representation"]))
        enum = next(t for t in self.upstream["types"] if t["id"] == "ir:type:ams::iface::irmel::CmdResp")
        alternatives = [a.strip() for m in enum["members"] for a in m["declaration"].split(",")]
        self.assertEqual(alternatives, ["OK", "Unavailable", "Unsupported"])
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_calibration_configuration_slice_is_complete_and_independent(self):
        send = self.operation("C2Channel", "send(CalibrationConfigurationCmd)")
        callback = self.operation("C2Channel", "CalibrationConfiguration*const")
        self.assertEqual(send["native"][0]["symbol"], "ams_mel_ir_c2_submit_calibration_configuration")
        self.assertEqual(callback["native"][0]["symbol"], "ams_mel_ir_c2_calibration_configuration_open")
        for entry in (send, callback):
            self.assertEqual(entry["status"], "safe_ada")
            self.assertIn({"path": "native/tests/test_ir_calibration_configuration.c", "symbol": "main"}, entry["tests"])
            self.assertIn({"path": "ada/tests/src/ams_mel_ir_calibration_configuration_tests.adb", "symbol": "Run"}, entry["tests"])
        types = {e["id"].split(":type:")[1].split("::")[-1]: e for e in self.coverage["types"]}
        for name in ("CalibrationConfigurationCmd", "CalibrationConfiguration", "SubsystemCalibration", "SubsystemCalibrationControlInterfaces"):
            self.assertEqual(types[name]["status"], "safe_ada")
        for name, getters in (("CalibrationConfigurationCmd", ["getCommandID", "getRequestID"]),
                              ("SubsystemCalibration", ["getCalibrationID", "getAcceptedInterface", "getCalibrationItemName", "getSubsystemComponentID", "getCapabilityID"])):
            self.assertEqual([field["upstream"] for field in types[name]["representation"]], getters)
            self.assertTrue(all(field["status"] == "represented" for field in types[name]["representation"]))
        enum = next(t for t in self.upstream["types"] if t["id"].endswith("::SubsystemCalibrationControlInterfaces"))
        self.assertEqual([a.strip() for m in enum["members"] for a in m["declaration"].split(",")],
                         ["NotSet", "SubsystemCalibrationCommand", "SubsystemStateCommand", "MaxExclusive"])
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_calibration_status_slice_is_complete_and_independent(self):
        send = self.operation("C2Channel", "send(CalibrationStatusCmd)")
        callback = self.operation("C2Channel", "CalibrationStatus*const")
        self.assertEqual(send["native"][0]["symbol"], "ams_mel_ir_c2_submit_calibration_status")
        self.assertEqual(callback["native"][0]["symbol"], "ams_mel_ir_c2_calibration_status_open")
        self.assertEqual(send["ada"][0]["symbol"], "Submit_Calibration_Status")
        self.assertEqual([e["symbol"] for e in callback["ada"]],
                         ["Open_Calibration_Status", "Receive_Calibration_Status", "Calibration_Status_Counters"])
        for entry in (send, callback):
            self.assertEqual(entry["status"], "safe_ada")
            self.assertIn({"path": "native/tests/test_ir_calibration_status.c", "symbol": "main"}, entry["tests"])
            self.assertIn({"path": "ada/tests/src/ams_mel_ir_calibration_status_tests.adb", "symbol": "Run"}, entry["tests"])
        types = {e["id"].split(":type:")[1].split("::")[-1]: e for e in self.coverage["types"]}
        fields = {
            "CalibrationStatusCmd": ["getCommandID", "getRequestID"],
            "CalibrationStatus": ["getActiveCalibrationIDs", "getCompletedCalibrations"],
            "SubsystemCompletedCalibration": ["getCalibrationID", "getTimeTag", "getResult", "getFailReason",
                                              "getCalibrationItems"],
            "SubsystemCompletedCalibrationItemType": ["getItemName", "getResult", "getFailReason"],
            "SubsystemCalibrationResult": [],
        }
        for name, getters in fields.items():
            self.assertEqual(types[name]["status"], "safe_ada", name)
            self.assertEqual([field["upstream"] for field in types[name]["representation"]], getters)
            self.assertTrue(all(field["status"] == "represented" and field["evidence"]
                                for field in types[name]["representation"]))
        enum = next(t for t in self.upstream["types"] if t["id"].endswith("::SubsystemCalibrationResult"))
        self.assertEqual([a.strip() for m in enum["members"] for a in m["declaration"].split(",")],
                         ["NotSet", "Completed", "Failed", "Interrupted", "NotCalibrated", "MaxExclusive"])
        self.assertEqual(sum(e["status"] == "safe_ada" for e in self.coverage["operations"]), 75)

    def test_calibration_status_nested_item_omission_is_detected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::SubsystemCompletedCalibration"))
        entry["representation"] = [f for f in entry["representation"] if f["upstream"] != "getCalibrationItems"]
        self.reject("field representation inventory mismatch")

    def test_calibration_status_callback_needs_real_ada_evidence(self):
        entry = self.operation("C2Channel", "CalibrationStatus*const")
        entry["ada"][1]["symbol"] = "Receive_Fictitious_Status"
        self.reject("missing ada symbol")

    def test_calibration_status_needs_c_and_ada_tests(self):
        send = self.operation("C2Channel", "send(CalibrationStatusCmd)")
        send["tests"] = [t for t in send["tests"] if not t["path"].endswith(".adb")]
        self.reject("safe Ada claim lacks C/Ada tests")

    def test_calibration_nested_field_omission_is_detected(self):
        entry = next(t for t in self.coverage["types"] if t["id"].endswith("::SubsystemCalibration"))
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_calibration_callback_cannot_borrow_base_metadata_evidence(self):
        entry = self.operation("C2Channel", "CalibrationConfiguration*const")
        entry["ada"][1]["symbol"] = "Receive_Fictitious_Configuration"
        self.reject("missing ada symbol")

    def test_camera_protection_callback_needs_evidence(self):
        callback = self.operation("C2Channel", "const CameraProtectCmdResp*const")
        callback["ada"][1]["symbol"] = "Receive_Fictitious_Protection"
        self.reject("missing ada symbol")

    def test_camera_protection_needs_c_and_ada_tests(self):
        send = self.operation("C2Channel", "send(CameraProtectCmd)")
        send["tests"] = [t for t in send["tests"] if not t["path"].endswith(".c")]
        self.reject("safe Ada claim lacks C/Ada tests")

    def test_camera_command_slice_is_exact(self):
        # IRMEL-ADA-003: exactly the two independent sends and the Image callback;
        # no C2 CameraCommandResp callback exists upstream or is claimed.
        c2 = self.operation("C2Channel", "send(CameraCommand)")
        image = self.operation("ImageChannel", "send(CameraCommand)")
        callback = self.operation("ImageChannel", "const CameraCommandResp*const")
        for entry in (c2, image, callback):
            self.assertEqual(entry["status"], "safe_ada")
        self.assertEqual(c2["native"][0]["symbol"], "ams_mel_ir_c2_submit_camera_command")
        self.assertEqual(image["native"][0]["symbol"], "ams_mel_ir_stream_submit_camera_command")
        self.assertFalse(any(o["interface"] == "C2Channel" and "CameraCommandResp*" in o["overload"]
                             for o in self.upstream["operations"]))
        types = {e["id"].split(":type:")[1]: e for e in self.coverage["types"]}
        for name in ("CameraCommand", "CameraCommandResp"):
            entry = types["ams::iface::irmel::" + name]
            self.assertEqual(entry["status"], "safe_ada")
            self.assertTrue(all(f["status"] == "represented" for f in entry["representation"]))
        self.assertEqual(len(types["ams::iface::irmel::CameraCommand"]["representation"]), 11)
        self.assertEqual(len(types["ams::iface::irmel::CameraCommandResp"]["representation"]), 4)

    def test_camera_callback_needs_evidence(self):
        callback = self.operation("ImageChannel", "const CameraCommandResp*const")
        callback["native"][0]["symbol"] = "ams_mel_ir_fictitious_camera_open"
        self.reject("missing native symbol")

    def test_missing_native_export(self):
        e = self.operation("C2Channel", "send(ModeCmd)")
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace(e["native"][0]["symbol"] + ";", ""))
        self.reject("missing native export")

    def test_missing_ada_package(self):
        self.operation("C2Channel", "send(ModeCmd)")["ada"][0]["path"] = "ada/src/nonexistent.ads"
        self.reject("missing evidence path")

    def test_missing_ada_symbol(self):
        self.operation("C2Channel", "send(ModeCmd)")["ada"][0]["symbol"] = "Fictitious_Submit"
        self.reject("missing ada symbol")

    def test_stale_markdown(self):
        (self.root / audit.REPORT).write_text("stale\n")
        self.reject("stale generated Markdown")

    def test_same_command_different_channels(self):
        c2 = self.operation("C2Channel", "send(SystemTrackDataResponse)")
        track = self.operation("TrackChannel", "send(SystemTrackDataResponse)")
        self.coverage["operations"].remove(c2)
        self.coverage["operations"].append(copy.deepcopy(track))
        self.reject("duplicate coverage operations identity")

    def test_los3d_shared_value_not_shared_registration(self):
        image = self.operation("ImageChannel", "LOS3D_KinematicsType")
        stack = self.operation("StackedImageChannel", "LOS3D_KinematicsType")
        self.assertEqual(image["native"][0]["symbol"], "ams_mel_ir_image_los3d_open")
        self.assertEqual(stack["native"][0]["symbol"], "ams_mel_ir_stacked_los3d_open")
        self.assertEqual(image["native"][1:], stack["native"][1:])
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        for name, count in (("LOS3D_KinematicsType", 7), ("RelativeSlantRangeLOS3D", 4),
                            ("LOS3D_OrientationCovariance", 6), ("ReferenceFrame", 0),
                            ("AzElAnglePair", 0), ("AzElUncertainty", 0), ("AbsoluteReferencePoint", 3)):
            self.assertEqual(types[name]["status"], "safe_ada")
            fields = types[name]["representation"]
            self.assertEqual(len(fields), count)
            self.assertTrue(all(f["status"] == "represented" and f["evidence"] for f in fields))
        metadata = {o["id"] for o in self.upstream["operations"] if o["category"] == "metadata"}
        self.assertEqual(sum(o["status"] == "safe_ada" and o["id"] in metadata
                             for o in self.coverage["operations"]), 38)
        stack["native"] = copy.deepcopy(image["native"])
        self.reject("unreviewed binding/classification claim")

    def test_los3d_requires_receive_export(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_los3d_receive;", ""))
        self.reject("missing native export")

    def test_lf_status_complete_and_independent(self):
        target = self.operation("HealthStatusChannel", "LFStatus")
        self.assertEqual(target["status"], "safe_ada")
        self.assertEqual(target["native"][0]["symbol"], "ams_mel_ir_health_lf_status_open")
        types = {t["id"].split("::")[-1]: t for t in self.coverage["types"]}
        for name in ("LFStatus", "LFStatusEnum", "FaultEnum"):
            self.assertEqual(types[name]["status"], "safe_ada")
        fields = types["LFStatus"]["representation"]
        self.assertEqual({f["upstream"] for f in fields if f["status"] == "represented" and f["evidence"]},
                         {"getApertureConfigID", "getLFID", "getLFStatus", "getFault"})
        for status, expected in (("safe_ada", 182), ("missing", 4)):
            self.assertEqual(sum(t["status"] == status for t in self.coverage["types"]), expected)
        source = self.operation("ImageChannel", "LOS3D_KinematicsType")
        for key in ("status", "native", "ada", "tests"):
            target[key] = copy.deepcopy(source[key])
        self.reject("unreviewed binding/classification claim")

    def test_lf_status_requires_event_view(self):
        path = self.root / "native/src/exports.map"
        path.write_text(path.read_text().replace("        ams_mel_ir_lf_status_event_view;", ""))
        self.reject("missing native export")

    def test_missing_coverage_classification(self):
        self.coverage["operations"].pop()
        self.reject("coverage operations inventory mismatch")

    def test_duplicate_coverage_classification(self):
        self.coverage["operations"].append(copy.deepcopy(self.coverage["operations"][0]))
        self.reject("duplicate coverage operations identity")

    def test_vendor_byte_change(self):
        header = next(h for h in self.upstream["headers"] if (self.root / h["vendor_path"]).exists())
        with (self.root / header["vendor_path"]).open("ab") as stream:
            stream.write(b"\n")
        self.reject("vendored header integrity")

    def test_git_object_tampering(self):
        evidence = audit.load(self.root / audit.EVIDENCE)
        obj = evidence["repositories"]["ir"]["objects"][audit.PINS["ir"][1]]
        import base64
        import zlib
        payload = zlib.decompress(base64.b64decode(obj["zlib_base64"])) + b"\n"
        obj["zlib_base64"] = base64.b64encode(zlib.compress(payload)).decode()
        self.write(audit.EVIDENCE, evidence)
        self.reject("Git object identity")

    def test_lost_inherited_exposure(self):
        self.coverage["inherited"].pop()
        self.reject("inherited inventory mismatch")

    def test_current_implementation_may_differ_from_historical_baseline(self):
        path = self.root / "native/src/ir_stream.cpp"
        path.write_text(path.read_text() + "\n")
        audit.validate(self.root)

    def test_field_omission(self):
        entry = next(e for e in self.coverage["types"] if e["representation"])
        entry["representation"].pop()
        self.reject("field representation inventory mismatch")

    def test_reviewed_extraction_exceptions(self):
        operations = self.upstream["operations"]
        # Implicit virtual overrides without the virtual keyword are included.
        self.assertTrue(any(o["interface"] == "StackedImageListener" and o["overload"].startswith("onImage(") for o in operations))
        # decltype factory pointer fields are data, not virtual operations.
        self.assertFalse(any("::decltype(" in o["id"] for o in operations))
        # Both QueryInterface template and integer overload are provider helpers.
        self.assertEqual(sum(o["interface"] == "IRInterfaceBase" and o["overload"].startswith("QueryInterface(") for o in operations), 2)
        # Callback pointer constness and const-reference parameter survive.
        self.assertTrue(any(o["interface"] == "StackedImageChannel" and "*const)>const&" in o["overload"] for o in operations))
        # Requirement classification is per method, not per class.
        optional = next(o for o in operations if o["interface"] == "ImageChannel" and "NUC_TempData" in o["overload"])
        self.assertEqual(optional["requirements"], ["Optional"])
        self.assertTrue(any(t["symbol"] == "library::LibraryLoader" for t in self.upstream["types"]))
        self.assertTrue(any(t["symbol"] == "ams::iface::mel::MFA_SecurityAuditRecord::SecurityEventType" for t in self.upstream["types"]))
        # Constructor-initializer fragments cannot create outgoing operations;
        # exact original syntax remains independently available in blob/body.
        frame = next(t for t in self.upstream["types"] if t["symbol"] == "ams::iface::irmel::FrameHeader")
        self.assertEqual(len(frame["body_sha256"]), 64)
        self.assertFalse(any(o["interface"] == "FrameHeader" for o in operations))

    def test_independent_explicit_virtual_scan(self):
        import re
        for repo, path, _, source in audit.frozen_sources(audit.load(self.root / audit.EVIDENCE)):
            text = audit.uncomment(source.decode())
            explicit_count = len(re.findall(r"\bvirtual\s+(?!public\b|Channel\b)[^;{}]*\(", text))
            extracted_count = sum(o["repository"] == repo and o["path"] == path
                                  and bool(re.search(r"\bvirtual\b", o["signature"]))
                                  for o in self.upstream["operations"])
            self.assertEqual(extracted_count, explicit_count, path)


if __name__ == "__main__":
    unittest.main()
