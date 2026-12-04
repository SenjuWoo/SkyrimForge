"""Uninstall-Forge.ps1 against a fake install in a redirected temp profile; never the real machine."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

# Installer tests must not pick up a houseCARL installed on this machine.
os.environ.setdefault('SKYRIM_FORGE_HOUSECARL_ROOT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'no-housecarl-here'))

ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
# Provider homes and Forge variables that would point a child at the real machine.
SCRUBBED = {"SKYRIM_FORGE_ROOT", "SKYRIM_FORGE_CONFIG", "SKYRIM_FORGE_UNINSTALL_LAUNCHER", "CODEX_HOME", "GROK_HOME",
            "KIMI_CODE_HOME", "HERMES_HOME", "CLAUDE_CONFIG_DIR", "ANTIGRAVITY_HOME", "ANTIGRAVITY_CONFIG_DIR",
            "SKYRIM_FORGE_TEST_MSIX_REDIRECT", "HOUSECARL_ROOT", "HOUSECARL_MCP"}
SHIPPED = ("Uninstall-Forge.ps1", "Uninstall Forge.bat", "scripts/Forge-AppData.ps1", "scripts/Provider-Skills.ps1",
           "Install-Skyrim-Pack.ps1", "Install-Forge-Skill.ps1")


def snapshot(base: Path) -> dict[str, bytes | None]:
    return {p.relative_to(base).as_posix(): (p.read_bytes() if p.is_file() else None) for p in sorted(base.rglob("*"))}


@unittest.skipUnless(os.name == "nt", "Windows uninstaller")
class UninstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.profile, self.local, self.roaming = (self.base / n for n in ("profile", "local", "roaming"))
        for folder in (self.profile, self.local, self.roaming):
            folder.mkdir()
        self.store = self.base / "user-env.json"
        self.env = {k: v for k, v in os.environ.items() if k.upper() not in SCRUBBED}
        self.env.update(USERPROFILE=str(self.profile), LOCALAPPDATA=str(self.local), APPDATA=str(self.roaming),
                        SKYRIM_FORGE_TEST_USER_ENV=str(self.store), PSModulePath="")

    # ---- fixture: a release-shaped install plus everything its installers write elsewhere
    def make_install(self, private: bool = True) -> Path:
        root = self.base / "Skyrim Tools (x) é" / "Skyrim-Forge"
        files = {
            "forge.cmd": b"@echo off\r\necho {\"supported\": true, \"installed\": false}\r\n",
            "skyrim_forge/__init__.py": b"",
            "skyrim_forge/version.py": b'VERSION = "9.9.9"\n',
            "README.md": b"readme\n",
            "integrations/skyrim-pack/skills/skyrim-forge/SKILL.md": b"---\nname: skyrim-forge\n---\nforge\n",
            "integrations/skyrim-pack/skills/skyrim-papyrus/SKILL.md": b"---\nname: skyrim-papyrus\n---\npapyrus\n",
            "integrations/skyrim-pack/skills/skyrim-memory/SKILL.md": b"---\nname: skyrim-memory\n---\nmemory\n",
        }
        for name in SHIPPED:
            files[name] = (ROOT / name).read_bytes()
        for name, data in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(data)
        manifest = {"product": "Skyrim Forge", "version": "9.9.9",
                    "files": [{"path": n, "sha256": hashlib.sha256(d).hexdigest()} for n, d in sorted(files.items())]}
        (root / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
        (root / "INSTALLATION.json").write_text(json.dumps({"product": "Skyrim Forge", "root": str(root)}), encoding="utf-8")
        (root / ".venv/Scripts").mkdir(parents=True)
        (root / ".venv/pyvenv.cfg").write_text("home = C:\\Python\n", encoding="utf-8")
        (root / ".venv/Scripts/python.exe").write_bytes(b"fixture interpreter, never run")
        (root / "skyrim_forge/__pycache__").mkdir()
        (root / "skyrim_forge/__pycache__/version.cpython-313.pyc").write_bytes(b"bytecode")
        (root / "REPORTS").mkdir()
        (root / "REPORTS/ai-integration.json").write_text("{}", encoding="utf-8")
        # The bundle installer writes Register-MCP.ps1 reports to <root>\REGISTER-<provider>.json.
        (root / "REGISTER-Claude.json").write_text(json.dumps({"product": "Skyrim Forge", "root": str(root)}), encoding="utf-8")
        if private:
            (root / "REGISTER-Other.json").write_text(json.dumps({"product": "Skyrim Forge", "root": "C:\\Other Forge"}), encoding="utf-8")
            (root / "Workspaces/MyMod").mkdir(parents=True)
            (root / "Workspaces/MyMod/MyMod.esp").write_bytes(b"TES4 user mod")
            (root / "notes.txt").write_text("mine", encoding="utf-8")
        self.root, self.python = root, str(root / ".venv" / "Scripts" / "python.exe")
        self.make_skills()
        self.make_provider_configs()
        self.store.write_text(json.dumps({"SKYRIM_FORGE_ROOT": str(root)}), encoding="utf-8")
        (self.profile / ".skyrim-forge/tool-vault/xedit").mkdir(parents=True)
        (self.profile / ".skyrim-forge/config.toml").write_text("[paths]\n", encoding="utf-8")
        return root

    def make_skills(self) -> None:
        skills = self.profile / ".claude" / "skills"
        (skills / "skyrim-memory").mkdir(parents=True)
        (skills / "skyrim-memory/SKILL.md").write_text("my own memory skill\n", encoding="utf-8")
        result = self.ps(self.root / "Install-Skyrim-Pack.ps1", "-Provider", "Claude")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        (skills / "skyrim-papyrus/SKILL.md").write_text("edited after install\n", encoding="utf-8")
        self.skills = skills

    def make_provider_configs(self) -> None:
        claude = {"numStartups": 3, "note": "caf\u00e9 \u6f22\u5b57",
                  "projects": {"Z:/Mods/Test": {"allowedTools": []}, "Z:/mods/test": {"allowedTools": ["x"]}},
                  "mcpServers": {"toolbox": {"type": "stdio", "command": "uabs-toolbox.exe", "args": []},
                                 "skyrim-forge": {"type": "stdio", "command": self.python,
                                                  "args": ["-m", "skyrim_forge", "mcp"], "env": {}}}}
        (self.profile / ".claude.json").write_text(json.dumps(claude, indent=2, ensure_ascii=False), encoding="utf-8")
        codex = self.profile / ".codex"
        codex.mkdir()
        python_toml = self.python.replace("\\", "\\\\")
        (codex / "config.toml").write_text(
            'model = "gpt-5"\n\n[mcp_servers.other]\ncommand = "other.exe"\n\n'
            f'[mcp_servers.skyrim-forge]\ncommand = "{python_toml}"\nargs = ["-m", "skyrim_forge", "mcp"]\n\n'
            '[mcp_servers.skyrim-forge.env]\nX = "1"\n\n[profiles.fast]\nmodel = "x"\n', encoding="utf-8")
        kimi = self.profile / ".kimi-code"
        kimi.mkdir()
        (kimi / "mcp.json").write_text(json.dumps({"mcpServers": {
            "keep": {"command": "keep.exe", "args": []},
            "skyrim-forge": {"command": "C:\\Other Forge\\.venv\\Scripts\\python.exe", "args": ["-m", "skyrim_forge", "mcp"]}}}),
            encoding="utf-8")
        hermes = self.local / "hermes"
        hermes.mkdir()
        (hermes / "config.yaml").write_text(
            "model:\n  default: x\nmcp_servers:\n  context7:\n    command: c\n  skyrim-forge:\n"
            f"    command: {self.python}\n    args:\n    - -m\n    - skyrim_forge\n    - mcp\n    enabled: true\n"
            "toolsets: []\n", encoding="utf-8")
        self.foreign = {p: p.read_bytes() for p in (kimi / "mcp.json",)}
        self.edited = {p: p.read_bytes() for p in (self.profile / ".claude.json", codex / "config.toml", hermes / "config.yaml")}

    def ps(self, script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run([str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *args],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=self.env, cwd=str(cwd or self.base), timeout=180)

    def uninstall(self, *args: str, script: Path | None = None) -> subprocess.CompletedProcess[str]:
        return self.ps(script or self.root / "Uninstall-Forge.ps1", "-Root", str(self.root), *args)

    # ---- tests
    def test_dry_run_lists_the_plan_and_changes_nothing(self) -> None:
        self.make_install()
        before = snapshot(self.base)
        result = self.uninstall()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual((plan["result"], plan["action"]), ("PLAN", "dry-run"))
        removed = {(r["kind"], Path(r["path"]).name) for r in plan["remove"]}
        for row in (("install-files", "Skyrim-Forge"), ("venv", ".venv"), ("mcp-entry", ".claude.json"),
                    ("mcp-entry", "config.toml"), ("mcp-entry", "config.yaml"), ("skill", "skyrim-forge"),
                    ("user-env", "SKYRIM_FORGE_ROOT"), ("report", "REGISTER-Claude.json")):
            self.assertIn(row, removed)
        kept = {(k["kind"], Path(k["path"]).name) for k in plan["keep"]}
        for row in (("workspaces", "Workspaces"), ("private", "notes.txt"), ("private", "REGISTER-Other.json"), ("mcp-entry", "mcp.json"),
                    ("skill", "skyrim-papyrus"), ("skill", "skyrim-memory"), ("tool-vault", "tool-vault"),
                    ("state", "config.toml")):
            self.assertIn(row, kept)
        self.assertEqual(snapshot(self.base), before, "a dry run must not write anything")

    def test_apply_removes_owned_items_keeps_user_data_and_is_repeatable(self) -> None:
        self.make_install()
        outside = self.base / "runner"
        outside.mkdir()
        for name in ("Uninstall-Forge.ps1", "scripts/Forge-AppData.ps1", "scripts/Provider-Skills.ps1"):
            (outside / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, outside / name)
        result = self.uninstall("-Apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual(summary["result"], "PASS")
        # Root: owned and generated items gone, user files and the folder holding them kept.
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["REGISTER-Other.json", "Workspaces", "notes.txt"])
        self.assertEqual((self.root / "Workspaces/MyMod/MyMod.esp").read_bytes(), b"TES4 user mod")
        self.assertFalse(list(self.root.parent.glob(".forge-rm-*")), "staging must be deleted")
        # MCP: only the entry pointing at this install's venv is gone.
        claude = json.loads((self.profile / ".claude.json").read_text(encoding="utf-8"))
        self.assertEqual(list(claude["mcpServers"]), ["toolbox"])
        self.assertEqual(sorted(claude["projects"]), ["Z:/Mods/Test", "Z:/mods/test"])
        self.assertEqual(claude["note"], "caf\u00e9 \u6f22\u5b57")
        codex = (self.profile / ".codex/config.toml").read_text(encoding="utf-8")
        self.assertNotIn("skyrim-forge", codex)
        self.assertIn("[mcp_servers.other]", codex)
        self.assertIn("[profiles.fast]", codex)
        hermes = (self.local / "hermes/config.yaml").read_text(encoding="utf-8")
        self.assertNotIn("skyrim-forge", hermes)
        self.assertIn("  context7:\n    command: c\n", hermes)
        self.assertIn("toolsets: []", hermes)
        for path, data in self.foreign.items():
            self.assertEqual(path.read_bytes(), data, f"{path} holds another install's entry")
        backups = list((self.local / "Skyrim-Forge/backups").glob("uninstall-*/*.bak"))
        self.assertEqual(len(backups), 3, "every edited provider config is backed up")
        # Skills: the owned copy goes; the edited and the personal ones stay.
        self.assertFalse((self.skills / "skyrim-forge").exists())
        self.assertEqual((self.skills / "skyrim-papyrus/SKILL.md").read_text(encoding="utf-8"), "edited after install\n")
        self.assertEqual((self.skills / "skyrim-memory/SKILL.md").read_text(encoding="utf-8"), "my own memory skill\n")
        self.assertFalse(list((self.skills.parent / ".skyrim-forge-skill-work").glob("uninstall-*")), "skill staging must be deleted")
        ledgers = list((self.local / "Skyrim-Forge/managed-skills").glob("*.json"))
        self.assertEqual(len(ledgers), 1)
        ledger = json.loads(ledgers[0].read_text(encoding="utf-8"))
        self.assertEqual(ledger["skills"], [])
        self.assertEqual(sorted(e["name"] for e in ledger["preserved"]), ["skyrim-memory", "skyrim-papyrus"])
        # Environment and state.
        self.assertIsNone(json.loads(self.store.read_text(encoding="utf-8")).get("SKYRIM_FORGE_ROOT"))
        self.assertTrue((self.profile / ".skyrim-forge/config.toml").is_file())
        self.assertTrue((self.profile / ".skyrim-forge/tool-vault/xedit").is_dir())
        receipt = json.loads(Path(summary["receipt"]).read_text(encoding="utf-8"))
        self.assertIn("Uninstall-Forge.ps1", receipt["removed_files"])
        self.assertTrue(any(k["kind"] == "workspaces" for k in receipt["keep"]))
        # A second run finds the earlier receipt and changes nothing.
        before = snapshot(self.base / "Skyrim Tools (x) é")
        again = self.uninstall("-Apply", script=outside / "Uninstall-Forge.ps1")
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertEqual(json.loads(again.stdout)["mode"], "already-uninstalled")
        self.assertEqual(snapshot(self.base / "Skyrim Tools (x) é"), before)

    def test_git_checkout_is_refused_without_changes(self) -> None:
        self.make_install()
        (self.root / ".git").mkdir()
        before = snapshot(self.base)
        result = self.uninstall("-Apply")
        self.assertNotEqual(result.returncode, 0)
        error = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(error["result"], "FAIL")
        self.assertIn("Git checkout", error["error"])
        self.assertEqual(snapshot(self.base), before)

    def test_failure_restores_provider_configs_skills_and_environment(self) -> None:
        self.make_install()
        store = self.store.read_bytes()
        # An open handle inside .venv stands in for a running Forge MCP server.
        with open(self.root / ".venv/Scripts/python.exe", "rb"):
            result = self.uninstall("-Apply")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1, result.stdout)
        error = json.loads(lines[0])
        self.assertEqual((error["result"], error["restored"]), ("FAIL", True))
        self.assertIn(".venv", error["error"])
        for path, data in {**self.edited, **self.foreign}.items():
            self.assertEqual(path.read_bytes(), data, f"{path} was not restored")
        self.assertEqual(json.loads(self.store.read_text(encoding="utf-8-sig")), json.loads(store))
        self.assertTrue((self.skills / "skyrim-forge/SKILL.md").is_file())
        self.assertTrue((self.root / "Uninstall-Forge.ps1").is_file())
        ledger = next((self.local / "Skyrim-Forge/managed-skills").glob("*.json"))
        self.assertEqual(len(json.loads(ledger.read_text(encoding="utf-8"))["skills"]), 2, "the ledger was not restored")

    def test_launcher_from_an_awkward_folder_removes_itself_and_the_empty_root(self) -> None:
        self.make_install(private=False)
        launcher = self.root / "Uninstall Forge.bat"
        proc = subprocess.run(["cmd.exe", "/d", "/c", str(launcher), "-Apply"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=self.env, cwd=str(self.base), timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("cannot be found", proc.stderr)
        deadline = time.time() + 30
        while self.root.exists() and time.time() < deadline:
            time.sleep(0.5)
        self.assertFalse(self.root.exists(), "the deferred cleaner removes the launcher and the empty root")


if __name__ == "__main__":
    unittest.main()
