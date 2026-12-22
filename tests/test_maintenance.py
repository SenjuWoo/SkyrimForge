from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from skyrim_forge import maintenance
from skyrim_forge.config import ForgeConfig
from skyrim_forge.errors import SafetyError


def _write_vdf(steam: Path, libraries: list[Path]) -> None:
    """Write the minimal libraryfolders.vdf Steam actually produces."""
    (steam / "steamapps").mkdir(parents=True, exist_ok=True)
    lines = ['"libraryfolders"', "{"]
    for index, library in enumerate(libraries, start=1):
        lines += [f'	"{index}"', "	{", f'		"path"		"{str(library).replace(chr(92), chr(92) * 2)}"', "	}"]
    lines.append("}")
    (steam / "steamapps" / "libraryfolders.vdf").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _age(path: Path, days: float) -> None:
    stamp = time.time() - days * 86400
    os.utime(path, (stamp, stamp))


class MaintenanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.workspace = self.root / "Workspaces"
        self.spills = self.workspace / ".forge" / "spills"
        self.sandbox = self.workspace / ".forge" / "vfs-sandbox"
        self.provider = self.root / "provider"
        self.backups = self.provider / ".skyrim-forge-skill-work"
        for path in (self.spills, self.sandbox / "old-run", self.sandbox / "new-run",
                     self.backups / f"backup-skill-{1:032x}", self.backups / f"backup-skill-{2:032x}"):
            path.mkdir(parents=True, exist_ok=True)
            (path / "payload.txt").write_text("x", encoding="utf-8")
        (self.spills / "old.json").write_text("{}", encoding="utf-8")
        (self.spills / "new.json").write_text("{}", encoding="utf-8")
        _age(self.spills / "old.json", 10)
        _age(self.sandbox / "old-run", 10)
        _age(self.backups / f"backup-skill-{2:032x}", 10)
        self.config = ForgeConfig(config_path=self.root / "config.toml", workspace_root=self.workspace,
                                  audit_log=self.root / "audit.log")
        self.config.config_path.write_text("[paths]\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_dry_run_lists_only_stale_owned_paths(self):
        report = maintenance.run(self.config, provider_homes=[self.provider], include_health=False, keep_backups=1)
        names = {Path(item["path"]).name for item in report["removals"]}
        self.assertEqual(names, {"old.json", "old-run", f"backup-skill-{2:032x}"})
        self.assertTrue((self.spills / "old.json").exists(), "dry-run must not delete")

    def test_apply_removes_planned_and_keeps_the_rest(self):
        report = maintenance.run(self.config, provider_homes=[self.provider], include_health=False, keep_backups=1)
        result = maintenance.run(self.config, provider_homes=[self.provider], include_health=False, keep_backups=1,
                                 apply_changes=True, approved=True)
        self.assertEqual(len(result["applied"]["removed"]), len(report["removals"]))
        self.assertFalse((self.spills / "old.json").exists())
        self.assertFalse((self.sandbox / "old-run").exists())
        self.assertTrue((self.spills / "new.json").exists())
        self.assertTrue((self.sandbox / "new-run").exists())
        self.assertTrue((self.backups / f"backup-skill-{1:032x}").exists())

    def test_apply_needs_approval(self):
        with self.assertRaises(SafetyError):
            maintenance.run(self.config, provider_homes=[self.provider], include_health=False, apply_changes=True)

    def test_refuses_a_path_outside_its_parent(self):
        with self.assertRaises(SafetyError):
            maintenance.apply(self.config, {"removals": [{"kind": "spill", "path": str(self.root / "outside.txt"), "files": 1, "bytes": 1}]})

    def test_missing_root_is_reported_and_replaced(self):
        library = self.root / "SteamLibrary"
        data = library / "steamapps" / "common" / "Skyrim Special Edition" / "Data"
        data.mkdir(parents=True)
        (data / "Skyrim.esm").write_bytes(b"TES4")
        steam = self.root / "Steam"
        (steam / "steamapps").mkdir(parents=True)
        (steam / "steamapps" / "libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n\t"1"\n\t{\n\t\t"path"\t\t"' + str(library).replace("\\", "\\\\") + '"\n\t}\n}\n', encoding="utf-8")
        self.config.skyrim_data = self.root / "gone" / "Data"
        rows = maintenance.root_report(self.config, steam_roots=[steam])
        row = next(item for item in rows if item["key"] == "skyrim_data")
        self.assertEqual(row["status"], "MOVED")
        self.assertEqual(Path(row["candidate"]), data)

        changed = maintenance.fix_roots(self.config, rows)
        self.assertEqual(changed["changed"][0]["key"], "skyrim_data")
        self.assertTrue((self.root / "config.toml").read_text(encoding="utf-8").count("SteamLibrary") >= 1)
        backup = Path(changed["backup"])
        self.assertTrue(backup.is_file() and backup.name.startswith("config.toml.bak-maintain-"))

    def test_stale_extra_read_roots_are_named_and_removed_only_on_request(self):
        kept = self.root / "!Sky tools (x)" / "project"
        kept.mkdir(parents=True)
        gone = self.root / "moved away" / "project"
        self.config.extra_read_roots = [kept, gone]
        from skyrim_forge.config import save_config
        save_config(self.config)
        before = self.config.config_path.read_text(encoding="utf-8")

        report = maintenance.run(self.config, provider_homes=[self.provider], include_health=False)
        self.assertEqual(report["stale_read_roots"], [str(gone)])
        self.assertEqual(report["result"], "PASS", "a stale read root is reported, not a failure")
        self.assertEqual(self.config.config_path.read_text(encoding="utf-8"), before, "a check changes nothing")

        fixed = maintenance.run(self.config, provider_homes=[self.provider], include_health=False,
                                add_roots=True, approved=True)
        self.assertEqual(fixed["roots_changed"], [{"key": "extra_read_roots", "removed": [str(gone)]}])
        self.assertEqual(fixed["stale_read_roots"], [])
        self.assertEqual(self.config.extra_read_roots, [kept])
        saved = self.config.config_path.read_text(encoding="utf-8")
        self.assertIn("!Sky tools (x)", saved)
        self.assertNotIn("moved away", saved)
        self.assertTrue(list(self.root.glob("config.toml.bak-maintain-*")), "the previous config is kept")

    def test_add_roots_without_approval_refuses_and_leaves_config_alone(self):
        library = self.root / "SteamLibrary"
        data = library / "steamapps" / "common" / "Skyrim Special Edition" / "Data"
        data.mkdir(parents=True)
        (data / "Skyrim.esm").write_bytes(b"TES4")
        steam = self.root / "Steam"
        _write_vdf(steam, [library])
        self.config.skyrim_data = self.root / "gone" / "Data"
        before = self.config.config_path.read_text(encoding="utf-8")
        with self.assertRaises(SafetyError):
            maintenance.run(self.config, provider_homes=[self.provider], include_health=False,
                            steam_roots=[steam], add_roots=True, approved=False)
        self.assertEqual(self.config.config_path.read_text(encoding="utf-8"), before)
        self.assertEqual(self.config.skyrim_data, self.root / "gone" / "Data")

    def test_two_libraries_are_ambiguous_and_are_not_written(self):
        libraries = []
        for name in ("LibraryA", "LibraryB"):
            data = self.root / name / "steamapps" / "common" / "Skyrim Special Edition" / "Data"
            data.mkdir(parents=True)
            (data / "Skyrim.esm").write_bytes(b"TES4")
            libraries.append(self.root / name)
        steam = self.root / "Steam"
        _write_vdf(steam, libraries)
        self.config.skyrim_data = self.root / "gone" / "Data"
        rows = maintenance.root_report(self.config, steam_roots=[steam])
        row = next(item for item in rows if item["key"] == "skyrim_data")
        self.assertEqual(row["status"], "AMBIGUOUS")
        self.assertEqual(len(row["candidates"]), 2)
        before = self.config.config_path.read_text(encoding="utf-8")
        changed = maintenance.fix_roots(self.config, rows)
        self.assertEqual(changed["changed"], [])
        self.assertEqual(self.config.config_path.read_text(encoding="utf-8"), before)
        report = maintenance.run(self.config, provider_homes=[self.provider], include_health=False,
                                 steam_roots=[steam], add_roots=True, approved=True)
        self.assertEqual(report["result"], "WARN")
        self.assertEqual(report["roots_changed"], [])

    def test_relative_localappdata_cannot_create_a_relative_provider_root(self):
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": "relative-root"}, clear=False):
            homes = maintenance.default_provider_homes()
        self.assertTrue(all(home.is_absolute() for home in homes))
        self.assertFalse(any(home.parts == ("hermes",) for home in homes))

    def test_default_homes_cover_antigravity_hermes_profiles_and_installer_ledgers(self):
        # Lesson 2026-12-15: maintain missed ~/.gemini/config (Antigravity) and Hermes profiles,
        # the two homes with the most piled-up skill backups.
        user, local = self.root / "user", self.root / "local"
        profile = local / "hermes" / "profiles" / "skyrim"
        profile.mkdir(parents=True)
        relocated = self.root / "relocated-home"
        ledgers = local / "Skyrim-Forge" / "managed-skills"
        ledgers.mkdir(parents=True)
        (ledgers / "kimi-0123456789abcdef.json").write_text(
            '{"schema": 1, "provider": "Kimi", "skills_dir": ' + __import__("json").dumps(str(relocated / "skills")) + "}", encoding="utf-8")
        (ledgers / "broken.json").write_text("{not json", encoding="utf-8")
        env = {"LOCALAPPDATA": str(local), "USERPROFILE": str(user), "HOME": str(user)}
        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(Path, "home", return_value=user):
            for name in ("ANTIGRAVITY_HOME", "ANTIGRAVITY_CONFIG_DIR", "HERMES_HOME", "CLAUDE_CONFIG_DIR", "GROK_HOME", "KIMI_CODE_HOME"):
                os.environ.pop(name, None)
            homes = {os.path.normcase(str(path)) for path in maintenance.default_provider_homes()}
        for expected in (user / ".gemini" / "config", user / ".kimi-code", local / "hermes", profile, relocated):
            self.assertIn(os.path.normcase(str(expected)), homes, expected)

    def test_a_ledger_for_a_deleted_skills_folder_is_removed_and_the_live_one_stays(self):
        local, live = self.root / "local", self.root / "live" / "skills"
        live.mkdir(parents=True)
        ledgers = local / "Skyrim-Forge" / "managed-skills"
        ledgers.mkdir(parents=True)
        rows = {"live.json": live, "gone.json": self.root / "deleted" / "skills"}
        if os.name == "nt":
            unplugged = next(letter for letter in "QXYWVU" if not Path(f"{letter}:/").exists())
            rows["unplugged.json"] = Path(f"{unplugged}:/provider/skills")
        for name, folder in rows.items():
            (ledgers / name).write_text(json.dumps({"schema": 1, "skills_dir": str(folder)}), encoding="utf-8")
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(local), "USERPROFILE": str(self.root), "HOME": str(self.root)}):
            planned = maintenance.inspect(self.config)["removals"]
            self.assertEqual([(row["kind"], Path(row["path"]).name) for row in planned if row["kind"] == "stale-ledger"],
                             [("stale-ledger", "gone.json")])
            maintenance.apply(self.config, {"removals": [row for row in planned if row["kind"] == "stale-ledger"]})
        self.assertEqual({path.name for path in ledgers.iterdir()}, set(rows) - {"gone.json"})

    def test_default_homes_find_backups_in_a_hermes_profile(self):
        local = self.root / "local"
        work = local / "hermes" / "profiles" / "skyrim" / ".skyrim-forge-skill-work"
        for index in (1, 2, 3):
            folder = work / f"backup-skyrim-forge-{index:032x}"
            folder.mkdir(parents=True)
            _age(folder, index)
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(local)}, clear=False), \
                mock.patch.object(Path, "home", return_value=self.root / "user"):
            for name in ("ANTIGRAVITY_HOME", "ANTIGRAVITY_CONFIG_DIR", "HERMES_HOME", "CLAUDE_CONFIG_DIR", "GROK_HOME", "KIMI_CODE_HOME"):
                os.environ.pop(name, None)
            removable, kept = maintenance._provider_backups(1)
        self.assertEqual(sorted(p.name for p in removable if work in p.parents),
                         [f"backup-skyrim-forge-{2:032x}", f"backup-skyrim-forge-{3:032x}"])
        self.assertGreaterEqual(kept, 1)

    def test_explicit_empty_provider_list_means_none_not_defaults(self):
        self.assertEqual(maintenance._provider_backups(2, []), ([], 0))

    def test_missing_root_without_candidate_is_warn(self):
        self.config.skyrim_data = self.root / "gone" / "Data"
        report = maintenance.run(self.config, provider_homes=[self.provider], include_health=False, steam_roots=[self.root])
        self.assertEqual(report["result"], "WARN")


if __name__ == "__main__":
    unittest.main()
