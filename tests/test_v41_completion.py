from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from skyrim_forge.config import ToolConfig, load_config
from skyrim_forge.errors import SafetyError
from skyrim_forge.mcp_server import TOOL_SPECS, handle
from skyrim_forge.papyrus import compile_scripts
from skyrim_forge.selftest import run_all
from skyrim_forge.service import ForgeService
from skyrim_forge.util import sha256_file


class V41CompletionTests(unittest.TestCase):
    def test_all_built_in_self_tests_are_integrated(self):
        report = run_all()
        self.assertEqual(report["result"], "PASS", report)
        # A module that defines a self-test must be in the run an install relies on.
        package = Path(run_all.__code__.co_filename).parent
        aggregate = (package / "selftest.py").read_text(encoding="utf-8")
        missing = [path.stem for path in package.glob("*.py")
                   if "\ndef self_test(" in path.read_text(encoding="utf-8") and f"from .{path.stem} import self_test" not in aggregate]
        self.assertEqual(missing, [])

    def test_papyrus_compile_uses_pinned_python_mock_and_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with patch("pathlib.Path.home", return_value=root):
                config = load_config(root / "config.toml")
            config.allow_external_processes = True
            source = root / "Example.psc"
            source.write_text("ScriptName Example extends Quest\nEvent OnInit()\nEndEvent\n", encoding="utf-8")
            flags = root / "TESV_Papyrus_Flags.flg"; flags.write_text("flags\n", encoding="utf-8")
            imports = root / "imports"; imports.mkdir()
            worker = root / "mock_compiler.py"
            worker.write_text(
                "import pathlib,sys\n"
                "src=pathlib.Path(sys.argv[1])\n"
                "out=next(pathlib.Path(a[3:]) for a in sys.argv if a.startswith('-o='))\n"
                "out.mkdir(parents=True,exist_ok=True)\n"
                "(out/(src.stem+'.pex')).write_bytes(b'PEX-MOCK')\n",
                encoding="utf-8",
            )
            config.tools["papyrus_compiler"] = ToolConfig(executable=worker, sha256=sha256_file(worker), timeout_seconds=30)
            report = compile_scripts(config, [source], config.workspace_root / "pex", imports=[imports], flags_file=flags, approved=True)
            self.assertEqual(report["result"], "PASS", report)
            self.assertTrue((config.workspace_root / "pex" / "Example.pex").is_file())
            self.assertTrue((config.workspace_root / "pex" / "PAPYRUS-BUILD-MANIFEST.json").is_file())
            self.assertEqual(report["compiler_starts"], 1)
            # Several scripts go through one compiler start on a folder holding only the requested sources.
            batch = root / "batch_compiler.py"
            batch.write_text(
                "import pathlib,sys\n"
                "src=pathlib.Path(sys.argv[1])\n"
                "assert src.is_dir() and '-all' in sys.argv, sys.argv\n"
                "out=next(pathlib.Path(a[3:]) for a in sys.argv if a.startswith('-o='))\n"
                "for p in src.glob('*.psc'): (out/(p.stem+'.pex')).write_bytes(b'PEX-'+p.stem.encode())\n",
                encoding="utf-8",
            )
            other = root / "Other.psc"; other.write_text("ScriptName Other extends Quest\n", encoding="utf-8")
            (root / "Unrequested.psc").write_text("ScriptName Unrequested extends Quest\n", encoding="utf-8")
            config.tools["papyrus_compiler"] = ToolConfig(executable=batch, sha256=sha256_file(batch), timeout_seconds=30)
            many = compile_scripts(config, [source, other], config.workspace_root / "pexmany", imports=[imports], flags_file=flags, approved=True)
            self.assertEqual((many["result"], many["compiler_starts"]), ("PASS", 1))
            self.assertEqual(sorted(p.name for p in (config.workspace_root / "pexmany").glob("*.pex")), ["Example.pex", "Other.pex"])
            # A compiler that cannot take a folder still works: the scripts are compiled one by one.
            config.tools["papyrus_compiler"] = ToolConfig(executable=worker, sha256=sha256_file(worker), timeout_seconds=30)
            single = compile_scripts(config, [source, other], config.workspace_root / "pexone", imports=[imports], flags_file=flags, approved=True)
            self.assertEqual((single["result"], single["compiler_starts"]), ("PASS", 2))
            config.tools["papyrus_compiler"].sha256 = ""
            with self.assertRaises(SafetyError):
                compile_scripts(config, [source], config.workspace_root / "pex2", imports=[imports], flags_file=flags, approved=True)

    def test_papyrus_batch_that_drops_a_script_falls_back_and_normalizes(self):
        # Regression (lesson inbox): a -all batch can exit 0, report every script compiled, and
        # still write fewer PEX files. The missing output must force the per-script fallback, and
        # compiled PEX ships with zeroed timestamps and blank user/machine header strings.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with patch("pathlib.Path.home", return_value=root):
                config = load_config(root / "config.toml")
            config.allow_external_processes = True
            flags = root / "TESV_Papyrus_Flags.flg"; flags.write_text("flags\n", encoding="utf-8")
            imports = root / "imports"; imports.mkdir()
            first = root / "First.psc"; first.write_text("ScriptName First extends Quest\n", encoding="utf-8")
            second = root / "Second.psc"; second.write_text("ScriptName Second extends Quest\n", encoding="utf-8")

            worker = root / "drop_compiler.py"
            worker.write_text(
                "import pathlib,struct,sys\n"
                "src=pathlib.Path(sys.argv[1])\n"
                "out=next(pathlib.Path(a[3:]) for a in sys.argv if a.startswith('-o='))\n"
                "out.mkdir(parents=True,exist_ok=True)\n"
                "def wstr(t):\n"
                "    r=t.encode('cp1252'); return struct.pack('>H',len(r))+r\n"
                "def make(stem):\n"
                "    return (struct.pack('>I',0xFA57C0DE)+bytes([3,0])+struct.pack('>H',1)+struct.pack('>Q',4242)\n"
                "            +wstr('C:\\\\build\\\\'+stem+'.psc')+wstr('alice')+wstr('PC-1')\n"
                "            +struct.pack('>H',1)+wstr(stem)+bytes([1])+struct.pack('>Q',777)\n"
                "            +struct.pack('>H',0)+struct.pack('>H',0)+struct.pack('>H',0))\n"
                "if src.is_dir():\n"
                "    names=sorted(p.stem for p in src.glob('*.psc'))\n"
                "    (out/(names[0]+'.pex')).write_bytes(make(names[0]))  # drops the rest, still exits 0\n"
                "else:\n"
                "    (out/(src.stem+'.pex')).write_bytes(make(src.stem))\n",
                encoding="utf-8",
            )
            config.tools["papyrus_compiler"] = ToolConfig(executable=worker, sha256=sha256_file(worker), timeout_seconds=30)
            report = compile_scripts(config, [first, second], config.workspace_root / "pexdrop", imports=[imports], flags_file=flags, approved=True)
            self.assertEqual(report["result"], "PASS", report)
            self.assertEqual(report["compiler_starts"], 2)
            from skyrim_forge.pex import header
            for stem in ("First", "Second"):
                found = header((config.workspace_root / "pexdrop" / f"{stem}.pex").read_bytes())
                self.assertEqual((found["user"], found["machine"], found["source"]), ("", "", f"{stem}.psc"), stem)
                self.assertEqual((found["compile_time"], found["debug_time"]), (0, 0), stem)
            self.assertTrue(all("user" in row["normalized"] for row in report["compiled"]), report["compiled"])

    def test_v41_mcp_surface_is_complete(self):
        expected = {
            "forge_capabilities", "forge_framework_build", "forge_papyrus_analyze", "forge_papyrus_compile",
            "forge_native_plan_validate", "forge_native_scaffold", "forge_native_audit", "forge_native_binary_audit",
            "forge_native_build", "forge_nexus_audit", "forge_nexus_build", "forge_tool_scan", "forge_tool_import", "forge_tool_resolve", "forge_bsarch_pack",
        }
        self.assertTrue(expected.issubset(TOOL_SPECS))
        self.assertGreaterEqual(len(TOOL_SPECS), 40)
        with tempfile.TemporaryDirectory() as td:
            with patch("pathlib.Path.home", return_value=Path(td)):
                service = ForgeService(load_config(Path(td) / "config.toml"))
            resources = handle(service, {"jsonrpc":"2.0","id":1,"method":"resources/list","params":{}})
            uris = {item["uri"] for item in resources["result"]["resources"]}
            self.assertIn("forge://references/framework-source-lock", uris)
            self.assertIn("forge://references/native-source-lock", uris)


if __name__ == "__main__":
    unittest.main()
