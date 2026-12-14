"""doctor groups its checks by cause (payload, toolchain, game), gives every problem a fix, and keeps
`result` exactly as lenient as before the groups existed."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from skyrim_forge import cli
from skyrim_forge.config import load_config
from skyrim_forge.environment import doctor

COMMAND = re.compile(r'forge [a-z][a-z0-9-]*(?: (?:"[^"]*"|[^\s,;()"]+))*')


class DoctorGroupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def assert_shape(self, report: dict) -> None:
        self.assertEqual(set(report["groups"]), {"payload", "toolchain", "game"})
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


if __name__ == "__main__":
    unittest.main()
