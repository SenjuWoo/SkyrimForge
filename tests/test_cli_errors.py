"""CLI failures explain themselves: cause in words, accepted roots for a refused path, usage and a working
example for the command, did-you-mean for an unknown command. JSON stays on stderr with the original keys."""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from skyrim_forge import cli
from skyrim_forge.errors import describe

ORIGINAL_KEYS = {"result", "error", "message", "exit"}


class CliErrorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.config = self.base / "config.toml"
        self.workspace = self.base / "Workspaces"  # the isolated default beside --config

    def run_cli(self, *argv: str) -> tuple[int, str, dict]:
        out, err = io.StringIO(), io.StringIO()
        log = self.base / "invocations.jsonl"
        with mock.patch.dict(os.environ, {"SKYRIM_FORGE_INVOCATION_LOG": str(log)}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--config", str(self.config), *argv])
        payload = json.loads(err.getvalue()) if err.getvalue().strip() else {}
        if code:
            self.assertEqual(out.getvalue(), "", "stdout must stay empty on failure")
            self.assertTrue(ORIGINAL_KEYS <= set(payload), payload)
            self.assertEqual(payload["exit"], code)
        return code, out.getvalue(), payload

    def test_read_root_grants_one_invocation_read_access_only(self):
        import zipfile
        outside = self.base / "elsewhere"; outside.mkdir()
        archive = outside / "pack.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("meshes/x.nif", b"nif")
        code, _, payload = self.run_cli("archive-info", str(archive))
        self.assertEqual(code, 2, payload)
        self.assertTrue(payload.get("accepted_roots"), payload)
        self.assertIn("--read-root", payload.get("fix", ""), payload)
        code, out, payload = self.run_cli("--read-root", str(outside), "archive-info", str(archive))
        self.assertEqual(code, 0, payload)
        self.assertIn("pack.zip", out)

    def assert_parses(self, example: str) -> None:
        import re
        tokens = [quoted or bare for quoted, bare in re.findall(r'"([^"]*)"|(\S+)', example)]
        self.assertEqual(tokens[0], "forge")
        cli.parser().parse_args(tokens[1:])

    def test_unknown_command_is_short_and_suggests_close_names(self) -> None:
        code, _, payload = self.run_cli("plugin-inf")
        self.assertEqual((code, payload["error"]), (2, "UsageError"))
        self.assertIn("plugin-info", payload["did_you_mean"])
        self.assertIn("forge --help", payload["fix"])
        self.assertNotIn("spriggit-roundtrip", payload["message"])  # no dump of all 115 choices
        self.assertLess(len(json.dumps(payload)), 800)

    def test_bad_option_value_keeps_its_short_choice_list(self) -> None:
        code, _, payload = self.run_cli("release-validate", str(self.base), "--target", "steam")
        self.assertEqual(code, 2)
        self.assertIn("nexus", payload["message"])
        self.assertTrue(payload["usage"].startswith("forge release-validate"))
        self.assert_parses(payload["example"])

    def test_missing_argument_keeps_argparse_text_and_adds_usage_and_example(self) -> None:
        code, _, payload = self.run_cli("plugin-info")
        self.assertEqual(code, 2)
        self.assertIn("required: path", payload["message"])
        self.assertEqual(payload["usage"], "forge plugin-info [-h] path")
        self.assert_parses(payload["example"])

    def test_missing_file_says_so_in_words(self) -> None:
        missing = self.base / "no such folder" / "x.esp"
        code, _, payload = self.run_cli("plugin-info", str(missing))
        self.assertEqual((code, payload["error"]), (2, "FileNotFoundError"))
        self.assertEqual(payload["message"], f"File or folder not found: {missing}")
        self.assertIn("usage", payload)
        self.assert_parses(payload["example"])
        self.assertTrue(describe(FileExistsError(missing)).endswith(f": {missing}"))

    def test_read_refusal_names_the_accepted_roots(self) -> None:
        outside = self.base / "outside.esp"
        outside.write_bytes(b"TES4")
        code, _, payload = self.run_cli("plugin-info", str(outside))
        self.assertEqual((code, payload["error"]), (2, "SafetyError"))
        self.assertIn(str(self.workspace), payload["accepted_roots"])
        self.assertIn(str(self.workspace), payload["fix"])
        self.assertIn(str(outside), payload["message"])

    def test_write_refusal_names_the_workspace(self) -> None:
        target = self.base / "elsewhere" / "rock.dds"
        code, _, payload = self.run_cli("texture-generate", "noise", str(target), "--approve")
        self.assertEqual((code, payload["error"]), (2, "SafetyError"))
        self.assertEqual(payload["accepted_roots"], [str(self.workspace)])
        self.assertIn("workspace_root", payload["fix"])
        self.assertFalse(target.exists())

    def test_missing_approval_points_at_approve(self) -> None:
        target = self.workspace / "rock.dds"
        code, _, payload = self.run_cli("texture-generate", "noise", str(target))
        self.assertEqual((code, payload["error"]), (2, "ApprovalError"))
        self.assertIn("--approve", payload["fix"])
        self.assertIn("--approve", payload["example"])
        self.assert_parses(payload["example"])
        self.assertFalse(target.exists())

    def test_success_keeps_stderr_empty_and_capabilities_carries_command_help(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"SKYRIM_FORGE_INVOCATION_LOG": str(self.base / "log.jsonl")}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--config", str(self.config), "capabilities", "--full"])
        self.assertEqual((code, err.getvalue()), (0, ""))
        value = json.loads(out.getvalue())
        self.assertEqual(set(value["command_help"]), set(value["commands"]))
        self.assertEqual(set(value["command_help"]["bsa-pack"]), {"help", "example"})


if __name__ == "__main__":
    unittest.main()
