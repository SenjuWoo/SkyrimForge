"""One small mod, from typed plans to the ZIP a player installs, through the real command line.

Every step runs `python -m skyrim_forge` in its own process with its own configuration, the way an agent
uses it, and the result is judged on the delivered bytes rather than on a report that says PASS.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def png(path: Path, size: int) -> None:
    rows = b"".join(b"\0" + b"".join(bytes((x * 255 // size, y * 255 // size, 40, 255)) for x in range(size))
                    for y in range(size))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class ModFromPlanToArchive(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name).resolve() / "ws"
        self.work.mkdir()
        self.config = self.work.parent / "config.toml"
        self.config.write_text(f"[paths]\nworkspace_root = {json.dumps(str(self.work))}\n", encoding="utf-8")

    def forge(self, *arguments: str, expect: int = 0) -> dict:
        env = {key: value for key, value in os.environ.items() if not key.startswith("SKYRIM_FORGE")}
        done = subprocess.run([sys.executable, "-m", "skyrim_forge", "--config", str(self.config), *arguments, "--json"],
                              cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(done.returncode, expect, f"{arguments}\n{done.stdout}\n{done.stderr}")
        return json.loads(done.stdout)

    def plan(self, name: str, value: dict) -> str:
        path = self.work / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return str(path)

    def test_plugin_config_texture_and_installer_reach_the_archive(self) -> None:
        source = self.work / "source"
        core, dark = source / "00 Core", source / "10 Dark"
        core.mkdir(parents=True)
        dark.mkdir()
        self.forge("plugin-build", self.plan("plugin.json", {
            "schema": "skyrim-forge-plugin-plan/1", "output": "SilverBlades.esp", "plugin_type": "espfe",
            "masters": ["Skyrim.esm"], "operations": [
                {"record": "KYWD", "editor_id": "SilverBladesEdge"},
                {"record": "FLST", "editor_id": "SilverBladesList", "forms": ["@SilverBladesEdge"]}]}),
            str(core), "--approve")
        self.forge("framework-build", self.plan("kid.json", {
            "schema": "skyrim-forge-framework-plan/1", "profile": "kid-5.0", "output_file": "SilverBlades_KID.ini",
            "entries": [{"keyword": "SilverBladesEdge", "record_type": "Weapon", "filters": ["IronSword"],
                         "chance": "100"}]}), str(core), "--approve")
        art = self.work / "blade.png"
        png(art, 64)
        for target, fmt in ((core, "bc7"), (dark, "bc1")):
            self.forge("texture-generate", "image", str(target / "textures" / "silver" / "blade.dds"),
                       "--source", str(art), "--size", "64", "--format", fmt, "--approve")
        fomod = self.plan("fomod.json", {
            "schema": "skyrim-forge-fomod-plan/1", "strict_coverage": True,
            "module": {"name": "Silver Blades", "author": "Tester", "version": "1.0.0", "machine_version": "1.0.0",
                       "description": "One plugin, one KID file, two textures."},
            "required_files": [{"kind": "folder", "source": "00 Core", "destination": "", "always_install": True}],
            "steps": [{"name": "Look", "groups": [{"name": "Blade", "type": "SelectExactlyOne", "plugins": [
                {"name": "Bright", "description": "The default.", "files": [], "type": "Recommended"},
                {"name": "Dark", "description": "Replaces the texture.", "type": "Optional",
                 "files": [{"kind": "folder", "source": "10 Dark", "destination": "", "priority": 10}]}]}]}]})
        tree, archive = self.work / "release", self.work / "Silver Blades 1.0.0.zip"
        self.forge("fomod-build", fomod, str(source), str(tree), "--approve")
        self.forge("fomod-validate", str(tree))
        self.forge("release-validate", str(tree))
        self.forge("release-build", str(tree), str(archive), "--approve")

        with zipfile.ZipFile(archive) as payload:
            self.assertIsNone(payload.testzip())
            files = {name: payload.read(name) for name in payload.namelist() if not name.endswith("/")}

        def ending(tail: str) -> bytes:
            found = [name for name in files if name.endswith(tail)]
            self.assertEqual(len(found), 1, f"{tail}: {sorted(files)}")
            return files[found[0]]
        plugin = ending("00 Core/SilverBlades.esp")
        self.assertEqual(plugin[:4], b"TES4")
        self.assertTrue(struct.unpack_from("<I", plugin, 8)[0] & 0x200, "the light flag is lost")
        self.assertIn(b"SilverBladesEdge\0", plugin)
        # KID 5 reads this folder only.
        self.assertIn(b"SilverBladesEdge|Weapon|IronSword",
                      ending("00 Core/KeywordItemDistributor/SilverBlades_KID.ini"))
        for folder, fourcc in (("00 Core", b"DX10"), ("10 Dark", b"DXT1")):
            dds = ending(f"{folder}/textures/silver/blade.dds")
            self.assertEqual((dds[:4], struct.unpack_from("<II", dds, 12), struct.unpack_from("<I", dds, 28)[0]),
                             (b"DDS ", (64, 64), 7), "a 64 px texture needs its 7 mip levels")
            self.assertEqual(dds[84:88], fourcc)

        picked = self.plan("pick.json", {"Look/Blade": "Dark"})
        installed = self.forge("fomod-simulate", fomod, "--selections", picked, "--source-root", str(source))
        self.assertIn("10 Dark", json.dumps(installed))

    def test_a_config_in_the_folder_kid_no_longer_reads_is_reported(self) -> None:
        data = self.work / "mod"
        data.mkdir()
        (data / "SilverBlades_KID.ini").write_text("Keyword = SilverBladesEdge|Weapon|IronSword\n", encoding="utf-8")
        self.assertIn("KeywordItemDistributor", json.dumps(self.forge("lint", str(data))))


if __name__ == "__main__":
    unittest.main()
