"""uabs-companion.json: the bundle detects, launches, doctors, updates and uninstalls Forge from it."""
from __future__ import annotations

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "uabs-companion.json"


class CompanionManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = MANIFEST.read_bytes()
        self.doc = json.loads(self.raw.decode("utf-8"))
        self.entry = self.doc["entry"]

    def test_manifest_is_plain_json_with_the_forge_identity(self) -> None:
        self.assertFalse(self.raw.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", self.raw)
        self.assertTrue(self.raw.endswith(b"\n"))
        self.assertEqual((self.doc["schema"], self.doc["id"]), (1, "skyrim-forge"))
        self.assertEqual(self.entry["repo"], "https://github.com/SenjuWoo/SkyrimForge")
        remote = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True)
        if remote.returncode == 0 and remote.stdout.strip():
            self.assertEqual(re.sub(r"\.git$", "", remote.stdout.strip()), self.entry["repo"])

    def test_every_named_file_exists_or_is_written_by_the_installer(self) -> None:
        named = [self.entry["install"]["entrypoint"], self.entry["update"]["entrypoint"], self.entry["uninstall"]["entrypoint"]]
        named += [row["launcher"] for row in self.entry["launch"]]
        for name in named + list(self.entry["markers"]):
            if name == "INSTALLATION.json":
                installer = (ROOT / "Install-or-Update.ps1").read_text(encoding="utf-8-sig")
                self.assertIn("(Join-Path $Root 'INSTALLATION.json')", installer, "the installer must write the marker")
                continue
            self.assertTrue((ROOT / name).is_file(), name)
        doctor = self.entry["doctor"]["entrypoint"]
        # -P: the doctor must not import a skyrim_forge package from the caller's working directory.
        self.assertEqual(doctor[:3], ["python", "-P", "-m"])
        self.assertTrue((ROOT / doctor[3] / "__main__.py").is_file())

    def test_capabilities_match_what_the_installers_register(self) -> None:
        caps = self.entry["capabilities"]
        register = (ROOT / "Register-MCP.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("mcp add skyrim-forge -- $Python -P -m skyrim_forge mcp", register)
        self.assertEqual(caps["mcp"], "skyrim-forge")
        # The bundle's mod-skyrim task recipe routes Skyrim work by this CLI name (2026-12-14
        # lesson). Renaming it here without updating the bundle recipe (and COMPANIONS) together
        # silently breaks that route; scripts/check_ecosystem.py checks the bundle half.
        self.assertEqual(caps["cli"], "skyrim-forge")
        self.assertEqual(self.entry["launch"][0]["name"], caps["cli"])
        # A tkinter GUI ships (forge gui, Skyrim Forge GUI.bat).
        self.assertEqual(caps["gui"], (ROOT / "skyrim_forge" / "gui.py").is_file() and (ROOT / "Skyrim Forge GUI.bat").is_file())
        skills = ROOT / "integrations" / "skyrim-pack" / "skills"
        self.assertTrue(any(p.name.startswith("skyrim-") for p in skills.iterdir()))


if __name__ == "__main__":
    unittest.main()
