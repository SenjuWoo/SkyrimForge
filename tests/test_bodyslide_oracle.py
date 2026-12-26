from __future__ import annotations

import hashlib
import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

from skyrim_forge import bodyslide
from skyrim_forge.config import ForgeConfig, ToolConfig, default_tools
from skyrim_forge.errors import ApprovalError, SafetyError, ToolError, ValidationError

POINTS = [(0.0, 0.0, 0.0), (1.0, 2.0, 3.0), (-4.0, 5.5, 6.25)]
MORPHS = {"Breasts": {0: (0.5, 0.0, -0.25), 2: (0.0, 1.0, 0.0)}}


def tri(shapes: dict[str, dict], uv: bool = True) -> bytes:
    out = b"PIRT" + struct.pack("<H", len(shapes))
    for shape, morphs in shapes.items():
        out += bytes([len(shape)]) + shape.encode() + struct.pack("<H", len(morphs))
        for name, offsets in morphs.items():
            scale = max((abs(v) for row in offsets.values() for v in row), default=0.0) / 0x7FFF
            out += bytes([len(name)]) + name.encode() + struct.pack("<fH", scale, len(offsets))
            for vertex, row in offsets.items():
                out += struct.pack("<H3h", vertex, *(int(v / scale) for v in row))
    return out + (b"\x00\x00" if uv else b"")


def osd(*names: str) -> bytes:
    return b"\x00DSO" + struct.pack("<II", 1, len(names)) + b"".join(
        bytes([len(name)]) + name.encode() + struct.pack("<HH3f", 1, 0, 0.5, 0.0, -0.25) for name in names)


def mesh(points=POINTS, *, skinned: bool = True, body_tri: str = "armor\\a.tri", name: str = "Cuirass", bs_version: int = 100,
         dynamic=None, scale: float = 1.0, triangles: int = 0) -> bytes:
    """One Skyrim SE shape, its BODYTRI extra data and, when skinned, the partition that holds the vertices.
    dynamic gives a BSDynamicTriShape whose own array holds these positions."""
    strings = [name, "BODYTRI", body_tri]
    vertices = b"".join(struct.pack("<3fI", *row, 7) for row in points)  # 16-byte vertices: position and one more field
    shape = struct.pack("<iI", 0, 1) + struct.pack("<i", 1) + struct.pack("<iI", -1, 14) + struct.pack("<13f", *[0.0] * 12, scale) + struct.pack("<i", -1)
    shape += struct.pack("<4f", *[0.0] * 4) + struct.pack("<3i", 2 if skinned else -1, -1, -1)
    shape += struct.pack("<QHHI", 4, triangles, len(points), 0 if skinned else len(vertices)) + (b"" if skinned else vertices)
    if dynamic is not None:
        shape += struct.pack("<II", 0, 16 * len(dynamic)) + b"".join(struct.pack("<4f", *row, 0.0) for row in dynamic)
    blocks = [("BSTriShape" if dynamic is None else "BSDynamicTriShape", shape), ("NiStringExtraData", struct.pack("<ii", 1, 2))]
    if skinned:
        blocks += [("BSDismemberSkinInstance", struct.pack("<iiiI", -1, 3, 0, 0)),
                   ("NiSkinPartition", struct.pack("<IIIQ", 1, len(vertices), 16, 4) + vertices)]
    kinds = [kind for kind, _ in blocks]
    head = b"Gamebryo File Format, Version 20.2.0.7\n" + struct.pack("<IBIII", 0x14020007, 1, 12, len(blocks), bs_version) + b"\x01\x00" * 3
    head += struct.pack("<H", len(kinds)) + b"".join(struct.pack("<I", len(kind)) + kind.encode() for kind in kinds)
    head += b"".join(struct.pack("<H", index) for index in range(len(blocks))) + b"".join(struct.pack("<I", len(data)) for _, data in blocks)
    head += struct.pack("<II", len(strings), max(map(len, strings))) + b"".join(struct.pack("<I", len(text)) + text.encode() for text in strings)
    return head + struct.pack("<I", 0) + b"".join(data for _, data in blocks) + struct.pack("<Ii", 1, 0)


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name: str, data: bytes) -> Path:
        path = self.root / name
        path.write_bytes(data)
        return path

    def codes(self, report) -> list[str]:
        return [item["code"] for item in report["issues"]]

    def test_vertices_are_read_from_the_shape_and_from_the_skin_partition(self):
        for skinned in (True, False):
            with self.subTest(skinned=skinned):
                shape, = bodyslide.read_shapes(self.write("a.nif", mesh(skinned=skinned)))
                self.assertEqual((shape["name"], shape["positions"], shape["body_tri"]), ("Cuirass", POINTS, "armor\\a.tri"))
        with self.assertRaises(ValidationError):
            bodyslide.read_shapes(self.write("le.nif", mesh(bs_version=83)))

    def test_dynamic_shapes_are_read_from_their_own_array(self):
        moved = [(0.0, 0.0, 1.0), *POINTS[1:]]
        junk = [(math.nan, 0.0, 0.0)] * 3
        same = self.write("a.nif", mesh(junk, dynamic=POINTS))
        self.assertEqual(bodyslide.read_shapes(same)[0]["positions"], POINTS)
        self.assertEqual(self.codes(bodyslide.compare_nif(same, same)), [])
        self.assertEqual(self.codes(bodyslide.compare_nif(same, self.write("b.nif", mesh(junk, dynamic=moved)))), ["NIF-POSITION"])

    def test_damaged_shipped_files_are_reported(self):
        same = self.write("a.nif", mesh())
        for data in (same.read_bytes()[:-20], same.read_bytes() + b"x", b"not a mesh", same.read_bytes()[:90]):
            self.assertEqual(self.codes(bodyslide.compare_nif(same, self.write("b.nif", data))), ["UNREADABLE"])
        for change in ({"scale": 7.0}, {"triangles": 4}):
            code = "NIF-TRANSFORM" if "scale" in change else "NIF-TRIANGLES"
            self.assertEqual(self.codes(bodyslide.compare_nif(same, self.write("b.nif", mesh(**change)))), [code])
        at = same.read_bytes().index(struct.pack("<13f", *[0.0] * 12, 1.0))
        for component in range(13):
            data = bytearray(same.read_bytes())
            data[at + 4 * component:at + 4 * component + 4] = struct.pack("<f", math.nan)
            self.assertEqual(self.codes(bodyslide.compare_nif(same, self.write("b.nif", bytes(data)))), ["NIF-TRANSFORM"])
        first = self.write("a.tri", tri({"Cuirass": MORPHS}))
        scale_at = first.read_bytes().index(b"Breasts") + len("Breasts")
        for scale, code in ((1000.0, "TRI-DELTA"), (math.inf, "UNREADABLE"), (math.nan, "UNREADABLE")):
            data = bytearray(first.read_bytes())
            data[scale_at:scale_at + 4] = struct.pack("<f", scale)
            for row in range(2):  # every offset zero
                at = scale_at + 6 + 8 * row + 2
                data[at:at + 6] = bytes(6)
            self.assertEqual(self.codes(bodyslide.compare_tri(first, self.write("b.tri", bytes(data)))), [code])

    def test_mesh_differences(self):
        same = self.write("a.nif", mesh())
        self.assertEqual(bodyslide.compare_nif(same, same)["issues"], [])
        self.assertEqual(self.codes(bodyslide.compare_nif(same, self.write("b.nif", mesh([(0.005, 0, 0), *POINTS[1:]])))), [])
        for code, data in {"NIF-POSITION": mesh([(0.02, 0, 0), *POINTS[1:]]), "NIF-VERTICES": mesh(POINTS[:2]),
                           "NIF-BODYTRI": mesh(body_tri="armor\\b.tri"), "NIF-SHAPES": mesh(name="Boots")}.items():
            with self.subTest(code=code):
                self.assertEqual(self.codes(bodyslide.compare_nif(same, self.write("b.nif", data))), [code])
        broken = bodyslide.compare_nif(same, self.write("b.nif", mesh([(math.nan, 0, 0), *POINTS[1:]])))
        self.assertEqual((self.codes(broken), broken["largest_difference"]), (["NIF-POSITION"], None))

    def test_morph_differences(self):
        same = self.write("a.tri", tri({"Cuirass": MORPHS}))
        self.assertAlmostEqual(bodyslide.read_tri(same)["position"]["Cuirass"]["Breasts"]["offsets"][2][1], 1.0, places=4)
        self.assertEqual(self.codes(bodyslide.compare_tri(same, self.write("old.tri", tri({"Cuirass": MORPHS}, uv=False)))), [])
        moved = {"Breasts": {0: (0.5, 0.0, -0.25), 2: (0.0, 1.01, 0.0)}}
        lost_vertex = {"Breasts": {2: (0.0, 1.0, 0.0)}}
        for code, morphs in {"TRI-DELTA": moved, "TRI-MISSING": {}, "TRI-EXTRA": {**MORPHS, "Waist": {1: (1.0, 0.0, 0.0)}}}.items():
            with self.subTest(code=code):
                self.assertEqual(self.codes(bodyslide.compare_tri(same, self.write("b.tri", tri({"Cuirass": morphs})))), [code])
        self.assertEqual(self.codes(bodyslide.compare_tri(same, self.write("b.tri", tri({"Cuirass": lost_vertex})))), ["TRI-DELTA"])
        for data in (b"FRTRI003", same.read_bytes()[:-9], same.read_bytes() + b"xx"):
            with self.assertRaises(ValidationError):
                bodyslide.read_tri(self.write("bad.tri", data))


# Stands in for BodySlide.exe: finds its settings beside itself, builds the group into -t and reports only in the log.
PROGRAM = '''import pathlib, re, shutil, sys
app = pathlib.Path(__file__).resolve().parent
config = (app / "Config.xml").read_text(encoding="utf-8")
project = pathlib.Path(re.search("<ProjectPath>(.*?)</ProjectPath>", config)[1])
target = pathlib.Path(sys.argv[sys.argv.index("-t") + 1])
assert sys.argv[sys.argv.index("-gbuild") + 1] in (project / "SliderGroups" / "ForgeOracle.xml").read_text()
assert "-tri" in sys.argv and "-q" in sys.argv
shutil.copytree(project / "ShapeData" / "Armor" / "built", target, dirs_exist_ok=True)
result = (project / "ShapeData" / "Armor" / "result.txt").read_text()
(app / "Log_BS.txt").write_text(result)
'''
DONE = "[00:00:00][3]\tBodySlideAppBuild.cpp(1496): All command-line build sets processed successfully!\n"
PROJECT = '''<SliderSetInfo version="1"><SliderSet name="My Armor"><DataFolder>Armor</DataFolder><SourceFile>Armor.nif</SourceFile>
<OutputPath>meshes\\armor</OutputPath><OutputFile GenWeights="true">a</OutputFile><Shape target="Cuirass" DataFolder="Body">Cuirass</Shape>
<Slider name="Breasts" invert="false" small="0" big="0"><Data name="CuirassBreasts" target="Cuirass" local="true">Armor.osd\\CuirassBreasts</Data></Slider>
</SliderSet></SliderSetInfo>'''


class OracleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        self.installed = self.root / "installed"
        (self.installed / "res").mkdir(parents=True)
        (self.installed / "ShapeData" / "Body").mkdir(parents=True)
        program = self.installed / "BodySlide.py"
        program.write_text(PROGRAM, encoding="utf-8")
        self.mod = self.root / "mod"
        self.project = self.mod / "CalienteTools" / "BodySlide"
        (self.project / "SliderSets").mkdir(parents=True)
        (self.project / "SliderSets" / "a.osp").write_text(PROJECT, encoding="utf-8")
        self.shapes = self.project / "ShapeData" / "Armor"
        self.files = {"a_0.nif": mesh(), "a_1.nif": mesh(), "a.tri": tri({"Cuirass": MORPHS})}
        for folder in (self.shapes / "built" / "meshes" / "armor", self.mod / "meshes" / "armor"):
            folder.mkdir(parents=True)
            for name, data in self.files.items():
                (folder / name).write_bytes(data)
        (self.shapes / "Armor.osd").write_bytes(osd("CuirassBreasts"))
        (self.shapes / "result.txt").write_text(DONE, encoding="utf-8")
        tools = default_tools()
        tools["bodyslide"] = ToolConfig(executable=program, sha256=hashlib.sha256(program.read_bytes()).hexdigest(), timeout_seconds=60)
        self.config = ForgeConfig(config_path=self.root / "config.toml", workspace_root=self.workspace, audit_log=self.root / "audit.jsonl", allow_external_processes=True, tools=tools)

    def run_oracle(self, folder="check", **options):
        return bodyslide.oracle(self.config, self.mod, self.workspace / folder, approved=True, **options)

    def codes(self, report):
        return {item["code"] for item in report["issues"]}

    def test_matching_mod_passes_and_leaves_only_the_result(self):
        before = {path: path.stat().st_mtime_ns for path in self.installed.rglob("*")}
        report = self.run_oracle()
        self.assertEqual((report["result"], report["files_compared"], report["borrowed_shape_data"]), ("PASS", 3, ["Body"]))
        self.assertEqual([path.name for path in self.workspace.iterdir()], ["check"])
        saved = json.loads((self.workspace / "check" / "bodyslide-oracle.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["result"], "PASS")
        self.assertEqual({path: path.stat().st_mtime_ns for path in self.installed.rglob("*")}, before)
        with self.assertRaises(SafetyError):  # never overwrites
            self.run_oracle()

    def test_dropped_sliders_fail_although_bodyslide_reports_success(self):
        (self.shapes / "Armor.osd").write_bytes(b"OSD\x00\x01\x00\x00\x00")
        (self.shapes / "built" / "meshes" / "armor" / "a.tri").write_bytes(tri({}))
        report = self.run_oracle()
        self.assertEqual(report["result"], "FAIL")
        self.assertEqual(self.codes(report), {"OSD-HEADER", "BS-NO-SLIDERS", "TRI-EXTRA"})

    def test_slider_data_that_is_not_there(self):
        for index, (data, code) in enumerate(((osd("Other"), "DATA-MISSING"), (osd(), "DATA-MISSING"), (osd("CuirassBreasts")[:-5], "OSD-DAMAGED"), (None, "DATA-MISSING"))):
            with self.subTest(index=index):
                (self.shapes / "Armor.osd").unlink()
                if data is not None:
                    (self.shapes / "Armor.osd").write_bytes(data)
                report = self.run_oracle(folder=f"check{index}")
                self.assertEqual((report["result"], self.codes(report)), ("FAIL", {code}))
                (self.shapes / "Armor.osd").write_bytes(b"")

    def test_part_of_an_outfit_is_not_a_pass(self):
        for name in ("a.tri", "a_1.nif"):
            path = self.mod / "meshes" / "armor" / name
            data = path.read_bytes()
            path.unlink()
            report = self.run_oracle(folder=name)
            self.assertEqual((report["result"], self.codes(report)), ("FAIL", {"NOT-SHIPPED"}))
            path.write_bytes(data)

    def test_a_shipped_morph_file_bodyslide_does_not_build(self):
        (self.project / "SliderSets" / "a.osp").write_text(PROJECT.replace('GenWeights="true"', 'GenWeights="true" PreventMorphFile="true"'), encoding="utf-8")
        (self.shapes / "built" / "meshes" / "armor" / "a.tri").unlink()
        self.assertEqual(self.codes(self.run_oracle()), {"TRI-UNCHECKED"})
        (self.mod / "meshes" / "armor" / "a.tri").write_bytes(b"GARBAGE")
        report = self.run_oracle(folder="again")
        self.assertEqual((report["result"], self.codes(report)), ("FAIL", {"UNREADABLE"}))

    def test_presets_are_checked_before_bodyslide_ignores_them(self):
        preset = self.root / "p.xml"
        preset.write_text('<SliderPresets><Preset name="Big" set="CBBE"/><Preset name="Small" set="CBBE"/></SliderPresets>', encoding="utf-8")
        self.assertEqual(self.run_oracle(preset=preset)["preset"], "Big")
        with self.assertRaisesRegex(ValidationError, "no preset 'Huge'; it has: Big, Small"):
            self.run_oracle(folder="two", preset=preset, preset_name="Huge")
        for text in ("not xml <<<", "<SliderPresets/>"):
            preset.write_text(text, encoding="utf-8")
            with self.assertRaises(ValidationError):
                self.run_oracle(folder="two", preset=preset)

    def test_errors_in_the_log_count(self):
        noise = "".join(f"[00:00:00][2]\tx.cpp(1): warning {number}\n" for number in range(30))
        (self.shapes / "result.txt").write_text(DONE + noise + "[00:00:00][1]\tBodySlideAppBuild.cpp(1): Failed to write TRI file to 'x'!\n", encoding="utf-8")
        report = self.run_oracle()
        self.assertEqual((report["result"], self.codes(report)), ("FAIL", {"BS-LOG"}))
        self.assertEqual(json.loads((self.workspace / "check" / "bodyslide-oracle.json").read_text(encoding="utf-8"))["output"], "check")
        (self.shapes / "result.txt").write_text(DONE + noise + "[00:00:00][2]\tx.cpp(1): Preset 'X' not found\n", encoding="utf-8")
        self.assertEqual(self.run_oracle("again")["result"], "FAIL")

    def test_read_only_files_leave_nothing_behind(self):
        paths = [self.project / "SliderSets" / "a.osp", self.shapes / "Armor.osd"]
        paths.append(self.shapes)  # a folder too
        for path in paths:
            path.chmod(0o444 if path.is_file() else 0o555)
        try:
            self.assertEqual(self.run_oracle("again")["result"], "PASS")
            self.assertEqual([path.name for path in self.workspace.iterdir()], ["check"])
        finally:
            for path in reversed(paths):
                path.chmod(0o755)

    def test_nothing_shipped_is_not_a_pass(self):
        report = self.run_oracle(shipped=self.installed)
        self.assertEqual((report["result"], report["files_compared"], self.codes(report)), ("PARTIAL", 0, {"NOT-SHIPPED"}))

    def test_failed_build_is_an_error_and_cleans_up(self):
        (self.shapes / "result.txt").write_text("[00:00:00][1]\tBodySlideAppBuild.cpp(1510): Failed to build 'My Armor': no input\n", encoding="utf-8")
        with self.assertRaisesRegex(ToolError, "Failed to build 'My Armor'"):
            self.run_oracle()
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_refusals(self):
        with self.assertRaises(ApprovalError):
            bodyslide.oracle(self.config, self.mod, self.workspace / "check", approved=False)
        with self.assertRaisesRegex(ValidationError, "it has: My Armor"):
            self.run_oracle(outfits=["Other"])
        project = self.project / "SliderSets" / "a.osp"
        project.write_text(PROJECT.replace("meshes\\armor<", "..\\..\\outside<"), encoding="utf-8")
        with self.assertRaises(SafetyError):
            self.run_oracle()
        for change in ((">Armor.nif<", ">..\\..\\..\\outside.nif<"), (">Armor.osd\\", ">..\\..\\outside.osd\\"), (">Armor.nif<", ">C:\\outside.nif<")):
            self.assertIn(change[0], PROJECT)
            project.write_text(PROJECT.replace(*change), encoding="utf-8")
            with self.subTest(change=change), self.assertRaises(SafetyError):
                self.run_oracle()
        for text in (PROJECT[:-20], '<?xml version="1.0" encoding="bogus-99"?>' + PROJECT, '<?xml version="1.0" encoding="shift_jis"?>' + PROJECT):
            project.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValidationError, "a.osp: XML does not parse"):
                self.run_oracle()
        project.write_text(PROJECT, encoding="utf-8")
        (self.project / "SliderSets" / "b.osp").write_text(PROJECT, encoding="utf-8")
        with self.assertRaisesRegex(ValidationError, "see a.osp and b.osp"):
            self.run_oracle(outfits=["My Armor"])
        (self.project / "SliderSets" / "b.osp").write_text(PROJECT.replace("My Armor", "My Armor - Other Body"), encoding="utf-8")
        with self.assertRaisesRegex(ValidationError, "both write meshes/armor/a"):
            self.run_oracle()
        self.assertEqual(self.run_oracle(outfits=["my armor"])["outfits"], ["My Armor"])
        (self.project / "SliderSets" / "c.osp").write_text("<broken", encoding="utf-8")  # does not block the others
        self.assertEqual(self.run_oracle(folder="third", outfits=["my armor"])["result"], "PASS")
        self.config.tools["bodyslide"].sha256 = "0" * 64
        with self.assertRaises(SafetyError):
            bodyslide.oracle(self.config, self.mod, self.workspace / "again", approved=True, outfits=["My Armor"])


if __name__ == "__main__":
    unittest.main()
