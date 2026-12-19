"""doctor groups its checks by cause (payload, toolchain, game, skills), gives every problem a fix, and
keeps `result` exactly as lenient as before the groups existed."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from skyrim_forge import cli
from skyrim_forge.config import load_config
from skyrim_forge.environment import _skill_checks, doctor, skill_digest, summarize_doctor

COMMAND = re.compile(r'forge [a-z][a-z0-9-]*(?: (?:"[^"]*"|[^\s,;()"]+))*')


class DoctorGroupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def assert_shape(self, report: dict) -> None:
        self.assertEqual(set(report["groups"]), {"payload", "toolchain", "game", "skills"})
        for name, group in report["groups"].items():
            self.assertIn(group["status"], {"PASS", "WARN", "FAIL"})
            for check in group["checks"]:
                self.assertEqual(set(check), {"check", "status", "detail", "fix"}, check)
                if check["status"] != "PASS":
                    self.assertTrue(check["fix"].strip(), f"{name}/{check['check']} has no fix")
        fails = [(group, check["check"]) for group, body in report["groups"].items() for check in body["checks"] if check["status"] == "FAIL"]
        self.assertEqual([(row["group"], row["check"]) for row in report["failures"]], fails)

    def assert_fix_commands_parse(self, report: dict) -> None:
        root = cli.parser()
        for body in report["groups"].values():
            for check in body["checks"]:
                for command in COMMAND.findall(check["fix"]):
                    tokens = [quoted or bare for quoted, bare in re.findall(r'"([^"]*)"|(\S+)', command)]
                    with self.subTest(fix=command):
                        root.parse_args(tokens[1:])

    def test_fresh_machine_passes_with_warnings_and_no_failures(self) -> None:
        report = doctor(load_config(self.base / "config.toml"))
        self.assert_shape(report)
        self.assertEqual(report["result"], "PASS")
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["groups"]["payload"]["status"], "PASS")
        game = {check["check"]: check["status"] for check in report["groups"]["game"]["checks"]}
        self.assertEqual(game["skyrim_data"], "WARN")  # no game configured is a warning, not a failure
        for key in ("core", "tools", "toolchain", "virtualenv", "warnings", "read_only_ready"):
            self.assertIn(key, report)  # existing keys stay
        self.assert_fix_commands_parse(report)

    def test_hash_mismatch_is_a_toolchain_failure_with_a_fix_but_result_is_not_stricter(self) -> None:
        exe = self.base / "BSArch" / "BSArch.exe"
        exe.parent.mkdir()
        exe.write_bytes(b"MZ not the pinned bytes")
        (self.base / "config.toml").write_text(
            f'[tools.bsarch]\nexecutable = "{exe.as_posix()}"\nsha256 = "{"0" * 64}"\n', encoding="utf-8")
        report = doctor(load_config(self.base / "config.toml"))
        self.assert_shape(report)
        self.assertEqual(report["result"], "PASS")
        self.assertEqual(report["groups"]["toolchain"]["status"], "FAIL")
        self.assertEqual([(row["group"], row["check"]) for row in report["failures"]], [("toolchain", "tool:bsarch")])
        self.assertIn("forge tool-configure bsarch", report["failures"][0]["fix"])
        self.assert_fix_commands_parse(report)

    def test_doctor_runs_without_a_config_file(self) -> None:
        report = doctor(load_config(self.base / "absent" / "config.toml", create=False))
        self.assert_shape(report)
        self.assertEqual(report["result"], "FAIL")  # unchanged rule: a missing config.toml fails core
        self.assertIn("config", {row["check"] for row in report["failures"]})

    def _housecarl_copy(self, root: Path, version: str) -> Path:
        exe = root / "server" / "housecarl-mcp.exe"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"fixture, never executed")
        manifest = root / ".claude-plugin" / "plugin.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"version": version}), encoding="utf-8")
        return exe

    def test_stale_housecarl_copy_beside_the_newest_is_a_toolchain_warning(self) -> None:
        # The 2026-12-07 lesson: 1.9.0 in the default folder beside the pinned 2.2.1 server.
        # Doctor hid it (no houseCARL check at all); it must now name the stale copy as a WARN.
        import os
        from unittest import mock

        newest = self.base / "newest"
        self._housecarl_copy(newest, "2.2.3")
        local = self.base / "localappdata"
        stale_exe = self._housecarl_copy(local / "houseCARL", "1.9.0")
        env = {"HOUSECARL_ROOT": str(newest), "LOCALAPPDATA": str(local)}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("HOUSECARL_MCP", None)
            report = doctor(load_config(self.base / "config.toml"))
        self.assert_shape(report)
        self.assert_fix_commands_parse(report)
        checks = {c["check"]: c for c in report["groups"]["toolchain"]["checks"]}
        self.assertEqual(checks["housecarl"]["status"], "WARN")
        self.assertIn(str(stale_exe.resolve()), checks["housecarl"]["detail"])
        self.assertIn("1.9.0", checks["housecarl"]["detail"])
        self.assertNotIn("housecarl", {row["check"] for row in report["failures"]})  # WARN, never a failure

    def test_single_housecarl_copy_passes_and_absent_is_optional(self) -> None:
        import os
        from unittest import mock

        newest = self.base / "newest"
        exe = self._housecarl_copy(newest, "2.2.3")
        empty_local = self.base / "localappdata"
        empty_local.mkdir()
        env = {"HOUSECARL_ROOT": str(newest), "LOCALAPPDATA": str(empty_local)}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("HOUSECARL_MCP", None)
            report = doctor(load_config(self.base / "config.toml"))
        checks = {c["check"]: c for c in report["groups"]["toolchain"]["checks"]}
        self.assertEqual(checks["housecarl"]["status"], "PASS")
        self.assertIn(str(exe.resolve()), checks["housecarl"]["detail"])

    def _skill(self, root: Path, name: str, body: str) -> Path:
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(body, encoding="utf-8")
        return folder

    def test_installed_skill_drift_is_judged_by_content_hash(self) -> None:
        pack = self.base / "pack"
        for name in ("alpha", "beta", "gamma"):
            self._skill(pack, name, f"---\nname: {name}\n---\nsource\n")
        home = self.base / "claude" / "skills"
        same = self._skill(home, "alpha", "---\nname: alpha\n---\nsource\n")
        (same / "INSTALLATION.json").write_text("{}", encoding="utf-8")  # installer-added: not drift
        self._skill(home, "beta", "---\nname: beta\n---\nedited by hand\n")
        gone = self.base / "deleted-home" / "skills"
        ledgers = [{"schema": 1, "provider": "Claude", "skills_dir": str(home), "ledger": "a.json"},
                   {"schema": 1, "provider": "Kimi", "skills_dir": str(gone), "ledger": "b.json"}]
        rows = {row["check"] + "|" + row["detail"][:20]: row for row in _skill_checks(pack, ledgers)}
        claude = next(row for row in rows.values() if row["check"] == "skills:claude")
        self.assertEqual(claude["status"], "WARN")
        self.assertIn("1 differ: beta", claude["detail"])
        self.assertIn("1 missing: gamma", claude["detail"])
        self.assertNotIn("alpha", claude["detail"])
        self.assertIn("Install-Skyrim-Pack.ps1 -Provider Claude", claude["fix"])
        kimi = next(row for row in rows.values() if row["check"] == "skills:kimi")
        self.assertEqual(kimi["status"], "WARN")
        self.assertIn("no longer exists", kimi["detail"])
        self.assertIn("b.json", kimi["fix"])
        # A version stamp is not content: equal bytes hash equal, one changed byte does not.
        self.assertEqual(skill_digest(same), skill_digest(pack / "alpha"))
        self.assertNotEqual(skill_digest(home / "beta"), skill_digest(pack / "beta"))

    def test_housecarl_skill_listed_twice_in_claude_is_reported(self) -> None:
        pack = self.base / "pack"
        self._skill(pack, "alpha", "x\n")
        home = self.base / "claude" / "skills"
        self._skill(home, "alpha", "x\n")
        self._skill(home / "housecarl" / "skills", "kid-authoring", "plugin\n")
        self._skill(home / "housecarl" / "skills", "spid-authoring", "plugin\n")
        self._skill(home, "kid-authoring", "top-level copy\n")
        rows = _skill_checks(pack, [{"schema": 1, "provider": "Claude", "skills_dir": str(home)}])
        twice = next(row for row in rows if row["check"] == "skills:claude:housecarl")
        self.assertEqual(twice["status"], "WARN")
        self.assertIn("1 houseCARL skill(s) listed twice", twice["detail"])
        self.assertIn("kid-authoring", twice["detail"])
        self.assertNotIn("spid-authoring", twice["detail"])
        # Forge never shipped this SKILL.md: removing it is the user's call.
        self.assertIn("remove or rename the top-level kid-authoring by hand", twice["fix"])
        self.assertEqual(next(row for row in rows if row["check"] == "skills:claude")["status"], "PASS")
        # Lesson 2026-12-18 (7065): a copy whose SKILL.md Forge shipped is the installer's to retire.
        import hashlib
        (self.base / "former-skill-digests.json").write_text(json.dumps(
            {"schema": 1, "skills": {"spid-authoring": [hashlib.sha256(b"forge 6.0.1\n").hexdigest()]}}), encoding="utf-8")
        old = self._skill(home, "spid-authoring", "x")
        (old / "SKILL.md").write_bytes(b"forge 6.0.1\n")
        (old / "edited.py").write_text("# edited later\n", encoding="utf-8")
        rows = _skill_checks(pack, [{"schema": 1, "provider": "Claude", "skills_dir": str(home)}])
        twice = next(row for row in rows if row["check"] == "skills:claude:housecarl")
        self.assertIn("2 houseCARL skill(s) listed twice", twice["detail"])
        self.assertIn("Install-Skyrim-Pack.ps1 -Provider Claude", twice["fix"])
        self.assertIn("(spid-authoring)", twice["fix"])
        self.assertIn("retired-<name>", twice["fix"])
        self.assertNotIn("housecarl-backups", {row["check"].split(":")[-1] for row in rows})

    def test_housecarl_backups_inside_a_skills_folder_are_reported(self) -> None:
        # Lesson 2026-12-18 (4310): update backups sat in ~/.claude/skills/housecarl.
        pack = self.base / "pack"
        self._skill(pack, "alpha", "x\n")
        home = self.base / "claude" / "skills"
        self._skill(home, "alpha", "x\n")
        (home / "housecarl" / (".housecarl-backup-" + "a" * 32)).mkdir(parents=True)
        (home / "housecarl" / (".housecarl-plugin-backup-" + "b" * 32)).mkdir()
        (home / "housecarl" / ".housecarl-backup-notours").mkdir()
        rows = _skill_checks(pack, [{"schema": 1, "provider": "Claude", "skills_dir": str(home)}])
        row = next(row for row in rows if row["check"] == "skills:claude:housecarl-backups")
        self.assertEqual(row["status"], "WARN")
        self.assertIn("2 houseCARL backup or stage folder(s)", row["detail"])
        self.assertIn("Install-HouseCarl.ps1", row["fix"])

    def test_matching_skills_pass_and_no_ledger_is_optional(self) -> None:
        pack = self.base / "pack"
        self._skill(pack, "alpha", "x\n")
        home = self.base / "agents" / "skills"
        self._skill(home, "alpha", "x\n")
        [row] = _skill_checks(pack, [{"schema": 1, "provider": "Codex", "skills_dir": str(home)}])
        self.assertEqual((row["check"], row["status"]), ("skills:codex", "PASS"))
        [row] = _skill_checks(pack, [])
        self.assertEqual((row["check"], row["status"]), ("skills", "PASS"))

    def test_summary_is_bounded_and_keeps_the_gate_keys(self) -> None:
        report = doctor(load_config(self.base / "config.toml"))
        noisy = dict(report, groups=dict(report["groups"]))
        noisy["groups"]["toolchain"] = {"status": "WARN", "checks": [
            {"check": f"tool:t{i}", "status": "WARN", "detail": "x" * 2000, "fix": "y" * 2000} for i in range(300)]}
        summary = summarize_doctor(noisy)
        text = json.dumps(summary, separators=(",", ":"))
        self.assertLess(len(text.encode("utf-8")), 8192)
        for key in ("result", "read_only_ready", "failures", "groups", "version", "detail_hint", "more"):
            self.assertIn(key, summary)
        self.assertEqual(summary["groups"]["toolchain"]["warn"], 300)


if __name__ == "__main__":
    unittest.main()
