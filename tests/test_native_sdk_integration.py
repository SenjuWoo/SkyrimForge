"""Native scaffold/build wiring to the pinned SDK vault; nothing is compiled or fetched."""
from pathlib import Path
from unittest.mock import patch
import json
import os
import tempfile
import unittest

from skyrim_forge.config import ForgeConfig, ToolConfig, default_tools
from skyrim_forge.errors import SafetyError, ToolError
from skyrim_forge.native import COMMONLIB, _commonlib_root, _msvc_environment, audit_project, build_project, scaffold
from skyrim_forge.sdk import load_lock
from skyrim_forge.util import sha256_file

ROOT = Path(__file__).resolve().parents[1]
PLAN = {"schema": "skyrim-forge-native-plugin-plan/1", "project": "LinkPlugin", "display_name": "Link Plugin", "version": "1.0.0", "author": "T", "email": "", "description": "d", "minimum_skse_version": "0.0.0", "runtime_strategy": "address_library", "compatible_runtimes": [], "struct_dependent": False}


class LockAgreementTests(unittest.TestCase):
    def test_native_and_sdk_locks_pin_the_same_commonlib_commit(self):
        sdk = next(item for item in load_lock(ROOT / "references/SDK-LOCK.json")["sdks"] if item["id"] == COMMONLIB["sdk_id"])
        self.assertEqual(sdk["commit"], COMMONLIB["commit"])
        self.assertEqual(sdk["ref"], COMMONLIB["tag"])
        self.assertEqual((ROOT / "references/NATIVE-SOURCE-LOCK.json").read_bytes(), (ROOT / "skyrim_forge/references/NATIVE-SOURCE-LOCK.json").read_bytes())

    def test_scaffold_manifest_carries_every_locked_dependency(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder); plan = work / "plan.json"; plan.write_text(json.dumps(PLAN))
            scaffold(plan, work / "project", work, approved=True)
            manifest = json.loads((work / "project" / "vcpkg.json").read_text())
            self.assertEqual(manifest["dependencies"], COMMONLIB["vcpkg_dependencies"])
            # commonlib-shared is an overlay port fetched by the source build, never a registry dependency.
            self.assertNotIn("commonlib-shared", [entry["name"] for entry in manifest["dependencies"]])
            cmake = (work / "project" / "CMakeLists.txt").read_text()
            self.assertIn('set(COMMONLIB_PREBUILT OFF CACHE BOOL', cmake)
            self.assertLess(cmake.index("COMMONLIB_PREBUILT OFF"), cmake.index("add_subdirectory("))
            # Without trimmed source roots the DLL carries the SDK vault and project paths (often a user
            # profile) and release-validate refuses it; the options must precede the CommonLib subdirectory.
            self.assertIn("/d1trimfile:", cmake)
            self.assertLess(cmake.index("/d1trimfile:"), cmake.index("add_subdirectory("))

    def test_audit_warns_but_does_not_fail_a_legacy_colorglass_project(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder); plan = work / "plan.json"; plan.write_text(json.dumps(PLAN))
            scaffold(plan, work / "project", work, approved=True)
            (work / "project" / "vcpkg-configuration.json").write_text(json.dumps({"registries": [{"kind": "git", "repository": "https://gitlab.com/colorglass/vcpkg-colorglass", "baseline": "0" * 40, "packages": ["commonlibsse-ng"]}]}))
            report = audit_project(work / "project")
            self.assertEqual(report["result"], "PASS", report)
            self.assertTrue(any("colorglass" in warning for warning in report["warnings"]))


class BuildInputTests(unittest.TestCase):
    def test_build_refuses_when_the_sdk_is_not_the_pinned_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = ForgeConfig(config_path=root / "c" / "config.toml", workspace_root=root / "ws", audit_log=root / "a.jsonl", tool_vault_root=root / "c" / "tool-vault", tools=default_tools())
            with self.assertRaisesRegex(SafetyError, "forge sdk-install"):
                _commonlib_root(config)

    def test_a_failed_build_names_the_compiler_error_and_keeps_the_whole_log(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            workspace = root / "ws"
            workspace.mkdir()
            plan = root / "plan.json"
            plan.write_text(json.dumps({**PLAN, "project": "Broken"}), encoding="utf-8")
            scaffold(plan, workspace / "Broken", workspace, approved=True)
            # The error sits in the middle of long output, where the bounded result is cut.
            cmake = root / "cmake.py"
            cmake.write_text("import sys\nbuild = '--build' in sys.argv\nfor i in range(3000):\n    print('compiling file', i)\n"
                             "    if build and i == 1500: print('Hook.cpp(12,5): error C2065: NiPoint4: undeclared identifier')\n"
                             "sys.exit(1 if build else 0)\n", encoding="utf-8")
            vcpkg = root / "vcpkg" / "vcpkg.py"
            toolchain = vcpkg.parent / "scripts" / "buildsystems" / "vcpkg.cmake"
            toolchain.parent.mkdir(parents=True)
            toolchain.write_text("", encoding="utf-8")
            vcpkg.write_text("", encoding="utf-8")
            tools = default_tools()
            for name, path in (("cmake", cmake), ("vcpkg", vcpkg)):
                tools[name] = ToolConfig(executable=path, sha256=sha256_file(path), timeout_seconds=60)
            config = ForgeConfig(config_path=root / "config.toml", workspace_root=workspace, audit_log=root / "a.jsonl",
                                 tools=tools, allow_external_processes=True)
            with patch("skyrim_forge.native._commonlib_root", return_value=root), \
                 patch("skyrim_forge.native._msvc_environment", return_value={}), \
                 self.assertRaises(ToolError) as caught:
                build_project(config, workspace / "Broken", workspace / "out", approved=True)
            self.assertIn("error C2065: NiPoint4", str(caught.exception))
            self.assertNotIn("compiling file", str(caught.exception))
            self.assertIn("compiling file 2999", (workspace / "out" / "build.log").read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "nt", "vcvars64.bat is a Windows batch file")
    def test_msvc_environment_is_imported_from_vcvars_in_a_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as folder:
            install = Path(folder) / "Fake VS (x86)" / "BuildTools"
            script = install / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
            script.parent.mkdir(parents=True)
            script.write_text("@echo off\r\nset FORGE_PROBE=imported\r\n", encoding="ascii")
            with patch("skyrim_forge.native.msvc_install_path", return_value=str(install)):
                environment = _msvc_environment()
            self.assertEqual(environment.get("FORGE_PROBE"), "imported")
            self.assertTrue(environment.get("PATH"))

    def test_msvc_environment_is_empty_without_visual_studio(self):
        with patch("skyrim_forge.native.msvc_install_path", return_value=""):
            self.assertEqual(_msvc_environment(), {})


if __name__ == "__main__":
    unittest.main()
