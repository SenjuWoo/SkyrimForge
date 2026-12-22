from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


# Installer tests must not pick up a houseCARL installed on this machine.
os.environ.setdefault('SKYRIM_FORGE_HOUSECARL_ROOT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'no-housecarl-here'))

ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"


@unittest.skipUnless(os.name == "nt", "Windows provider bridge")
class WindowsProviderBridgeTests(unittest.TestCase):
    def run_script(self, script: Path, *arguments: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *arguments],
            text=True,
            capture_output=True,
            env=env,
            timeout=60,
            check=False,
        )

    def test_hermes_skill_defaults_to_local_app_data(self):
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            fixture = temp / "forge"
            source = fixture / "integrations" / "skyrim-pack" / "skills" / "skyrim-forge"
            source.mkdir(parents=True)
            shutil.copy2(ROOT / "Install-Forge-Skill.ps1", fixture / "Install-Forge-Skill.ps1")
            (fixture / "scripts").mkdir(exist_ok=True)
            shutil.copy2(ROOT / "scripts/Provider-Skills.ps1", fixture / "scripts/Provider-Skills.ps1")
            shutil.copy2(ROOT / "scripts/Forge-AppData.ps1", fixture / "scripts/Forge-AppData.ps1")
            shutil.copy2(ROOT / "Install-Skyrim-Pack.ps1", fixture / "Install-Skyrim-Pack.ps1")
            (fixture / "scripts").mkdir(exist_ok=True)
            shutil.copy2(ROOT / "scripts/Provider-Skills.ps1", fixture / "scripts/Provider-Skills.ps1")
            shutil.copy2(ROOT / "scripts/Forge-AppData.ps1", fixture / "scripts/Forge-AppData.ps1")
            (source / "SKILL.md").write_text("---\nname: skyrim-forge\n---\n", encoding="utf-8")
            (fixture / "INSTALLATION.json").write_text(
                json.dumps({"root": str(fixture), "python": sys.executable}), encoding="utf-8"
            )
            profile = temp / "profile"
            local = temp / "local"
            profile.mkdir()
            local.mkdir()
            env = os.environ.copy()
            env.update({"USERPROFILE": str(profile), "LOCALAPPDATA": str(local), "HERMES_HOME": ""})
            result = self.run_script(fixture / "Install-Forge-Skill.ps1", "-Provider", "Hermes", env=env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((local / "hermes" / "skills" / "skyrim-forge" / "INSTALLATION.json").is_file())
            self.assertFalse((profile / ".hermes" / "skills" / "skyrim-forge").exists())

    def test_skyrim_pack_installs_skills_and_antigravity_provider(self):
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            fixture = temp / "forge"
            source = fixture / "integrations" / "skyrim-pack" / "skills" / "skyrim-forge"
            source.mkdir(parents=True)
            shutil.copy2(ROOT / "Install-Skyrim-Pack.ps1", fixture / "Install-Skyrim-Pack.ps1")
            (fixture / "scripts").mkdir(exist_ok=True)
            shutil.copy2(ROOT / "scripts/Provider-Skills.ps1", fixture / "scripts/Provider-Skills.ps1")
            shutil.copy2(ROOT / "scripts/Forge-AppData.ps1", fixture / "scripts/Forge-AppData.ps1")
            (source / "SKILL.md").write_text("---\nname: skyrim-forge\n---\n", encoding="utf-8")
            (fixture / "INSTALLATION.json").write_text(
                json.dumps({"root": str(fixture), "python": sys.executable}), encoding="utf-8"
            )
            ag_home = temp / "antigravity"
            env = os.environ.copy()
            # The pack writes its ownership ledger under LOCALAPPDATA; keep it in the temp tree.
            env.update({"ANTIGRAVITY_CONFIG_DIR": str(ag_home), "LOCALAPPDATA": str(temp / "local")})
            result = self.run_script(fixture / "Install-Skyrim-Pack.ps1", "-Provider", "Antigravity", env=env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((ag_home / "skills" / "skyrim-forge" / "SKILL.md").is_file())
            self.assertTrue((ag_home / "skills" / "skyrim-forge" / "INSTALLATION.json").is_file())

    def require_installed_test_runtime(self) -> Path:
        python = ROOT / ".venv" / "Scripts" / "python.exe"
        if not python.is_file():
            self.skipTest("Register-MCP integration requires the installed Forge test runtime")
        return python

    def test_kimi_registration_preserves_other_servers_and_writes_forge(self):
        python = self.require_installed_test_runtime()
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            kimi_home = temp / "kimi"
            kimi_home.mkdir()
            config = kimi_home / "mcp.json"
            config.write_text(json.dumps({"mcpServers": {"keep": {"command": "keep.exe", "args": []}}}), encoding="utf-8")
            fake_bin = temp / "bin"
            fake_bin.mkdir()
            (fake_bin / "kimi.cmd").write_text("@exit /b 0\n", encoding="ascii")
            report = temp / "report.json"
            env = os.environ.copy()
            env.update({"KIMI_CODE_HOME": str(kimi_home), "LOCALAPPDATA": str(temp / "local"),
                        "PATH": str(fake_bin) + os.pathsep + env["PATH"]})
            result = self.run_script(
                ROOT / "Register-MCP.ps1", "-Provider", "Kimi", "-Yes", "-ReportPath", str(report), env=env
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            written = json.loads(config.read_text(encoding="utf-8-sig"))["mcpServers"]
            self.assertEqual(written["keep"], {"command": "keep.exe", "args": []})
            self.assertEqual(written["skyrim-forge"]["command"], str(python))
            self.assertEqual(written["skyrim-forge"]["args"], ["-P", "-m", "skyrim_forge", "mcp"])
            provider = json.loads(report.read_text(encoding="utf-8-sig"))["providers"][0]
            self.assertEqual((provider["mode"], provider["status"]), ("mcp", "READY"))

    def bundle_catalog(self, local: Path, server: str = "skyrim-forge") -> Path:
        catalog = local / "Ultimate-AI-Starter-Bundle" / "toolbox-profiles.json"
        catalog.parent.mkdir(parents=True, exist_ok=True)
        catalog.write_text(json.dumps({"profiles": [{"id": "game-skyrim", "servers": [{"id": server}]}]}), encoding="utf-8")
        return catalog

    def test_bundle_toolbox_detection_reads_each_provider_config(self):
        # Runs the real function from Register-MCP.ps1 without the installed runtime.
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            profile, local = temp / "profile", temp / "local"
            for folder in (profile / ".codex", profile / ".grok", profile / ".kimi-code", local / "hermes"):
                folder.mkdir(parents=True)
            (profile / ".codex" / "config.toml").write_text('[mcp_servers.toolbox]\ncommand = "t.exe"\n', encoding="utf-8")
            (profile / ".grok" / "config.toml").write_text('[mcp_servers.other]\ncommand = "o.exe"\n', encoding="utf-8")
            # Lesson 2026-12-18 (c086): ~/.claude.json keeps one project per path spelling, and
            # ConvertFrom-Json refuses keys that differ only in case; that read as "no toolbox".
            (profile / ".claude.json").write_text(
                '{"mcpServers": {"toolbox": {}}, "projects": {"C:/My Models/x": {}, "C:/My models/x": {}}}', encoding="utf-8"
            )
            (profile / ".kimi-code" / "mcp.json").write_text(json.dumps({"mcpServers": {"keep": {}}, "toolbox": {}}), encoding="utf-8")
            (local / "hermes" / "config.yaml").write_text(
                "model:\n  default: x\nmcp_servers:\n  context7:\n    command: c\n\n  toolbox:\n    command: t\n", encoding="utf-8"
            )
            probe = temp / "probe.ps1"
            probe.write_text(
                "param($Script)\n"
                "$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)\n"
                "foreach ($fn in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) { Invoke-Expression $fn.Extent.Text }\n"
                "(@('Codex','Grok','Claude','Kimi','Hermes') | ForEach-Object { $_ + '=' + (Test-BundleToolboxServesForge -Name $_) }) -join ','\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env.update({"USERPROFILE": str(profile), "LOCALAPPDATA": str(local), "HERMES_HOME": "", "KIMI_CODE_HOME": ""})

            def detect() -> str:
                result = self.run_script(probe, "-Script", str(ROOT / "Register-MCP.ps1"), env=env)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout.strip()

            none = "Codex=False,Grok=False,Claude=False,Kimi=False,Hermes=False"
            self.assertEqual(detect(), none)
            catalog = self.bundle_catalog(local, server="housecarl")
            self.assertEqual(detect(), none)
            self.bundle_catalog(local)
            # Kimi's toolbox sits outside mcpServers and Grok has none: both still register.
            self.assertEqual(detect(), "Codex=True,Grok=False,Claude=True,Kimi=False,Hermes=True")
            catalog.unlink()
            self.assertEqual(detect(), none)

    def test_grok_registration_stops_before_the_server_count_that_hangs_grok(self):
        # Runs the real function from Register-MCP.ps1 against a real config file.
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            config = temp / ".grok" / "config.toml"
            config.parent.mkdir()
            probe = temp / "probe.ps1"
            probe.write_text(
                "param($Script)\n"
                "$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)\n"
                "foreach ($fn in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) { Invoke-Expression $fn.Extent.Text }\n"
                "foreach ($text in $env:GROK_CASES -split '#') { [IO.File]::WriteAllText($env:GROK_CONFIG, $text); Test-GrokForgeRegistrationAllowed }\n",
                encoding="utf-8",
            )
            servers = lambda count: "".join(f"[mcp_servers.s{index}]\n" for index in range(count))
            off = 'disabled_mcp_servers = ["mcp-search"]\n'
            cases = {servers(5): "True", servers(6): "False", off + servers(6): "True", off + servers(7): "False",
                     servers(7) + "[mcp_servers.skyrim-forge]\n": "True"}
            env = os.environ.copy()
            env.update({"USERPROFILE": str(temp), "GROK_CONFIG": str(config), "GROK_CASES": "#".join(cases)})
            result = self.run_script(probe, "-Script", str(ROOT / "Register-MCP.ps1"), env=env)
            self.assertEqual(result.stdout.split(), list(cases.values()), result.stderr)

    def test_codex_claude_and_grok_register_the_exact_forge_command(self):
        # Runs the real Invoke-Registration against a recording provider CLI. Resolve-ProviderCommand
        # and the Claude Desktop lookup are replaced so no real provider on this machine is touched.
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            profile = temp / "profile"
            profile.mkdir()
            python = temp / "Forge install" / ".venv" / "Scripts" / "python.exe"
            log, listing = temp / "calls.jsonl", temp / "list.json"
            recorder = temp / "recorder.py"
            recorder.write_text(
                "import json, sys\n"
                "log, listing, *argv = sys.argv[1:]\n"
                "open(log, 'a', encoding='utf-8').write(json.dumps(argv) + '\\n')\n"
                "if argv[:2] == ['mcp', 'list']: print(open(listing, encoding='utf-8').read())\n", encoding="utf-8")
            fake = temp / "provider.cmd"
            fake.write_text(f'@"{sys.executable}" "{recorder}" "{log}" "{listing}" %*\r\n', encoding="ascii")
            probe = temp / "probe.ps1"
            probe.write_text(
                "param($Script, $Name, $Fake, $Python)\n"
                "$ErrorActionPreference = 'Stop'; $Yes = $true; $Global = $true\n"
                "$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)\n"
                "foreach ($fn in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) { Invoke-Expression $fn.Extent.Text }\n"
                "function Resolve-ProviderCommand { param([string]$Name) $Fake }\n"
                "function Get-ClaudeDesktopConfigPath { $null }\n"
                "$r = Invoke-Registration -Name $Name\n"
                "'RESULT=' + $r.status + '|' + $r.detail\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env.update({"USERPROFILE": str(profile), "LOCALAPPDATA": str(temp / "local")})

            def register(name: str, listed: list[dict] | None = None) -> tuple[str, list[list[str]]]:
                log.unlink(missing_ok=True)
                listing.write_text(json.dumps(listed or []), encoding="utf-8")
                result = self.run_script(probe, "-Script", str(ROOT / "Register-MCP.ps1"), "-Name", name,
                                         "-Fake", str(fake), "-Python", str(python), env=env)
                self.assertIn("RESULT=", result.stdout, result.stderr)
                calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
                return result.stdout.split("RESULT=", 1)[1].strip(), calls

            server = [str(python), "-P", "-m", "skyrim_forge", "mcp"]
            status, calls = register("Codex")
            self.assertTrue(status.startswith("READY|"), status)
            self.assertIn(["mcp", "add", "skyrim-forge", "--", *server], calls)
            status, calls = register("Claude")
            self.assertTrue(status.startswith("READY|"), status)
            self.assertIn(["mcp", "add", "--transport", "stdio", "--scope", "user", "skyrim-forge", "--", *server], calls)

            entry = {"name": "skyrim-forge", "command": server[0], "args": server[1:], "enabled": True}
            status, calls = register("Grok", [{**entry, "name": "other"}, entry])
            self.assertTrue(status.startswith("READY|"), status)
            self.assertIn(["mcp", "add", "--scope", "user", "skyrim-forge", "--", *server], calls)
            # What Grok lists back decides the result, not the exit code of the add.
            for wrong in ({"enabled": False}, {"command": "other.exe"}, {"args": server[2:]}, {"name": "other"}):
                with self.subTest(listed=wrong):
                    status, _ = register("Grok", [{**entry, **wrong}])
                    self.assertEqual(status, "FAILED|Grok MCP verification did not return the exact enabled Forge command.")

    def test_deferred_claude_removes_only_this_installs_machine_wide_entry(self):
        # Lesson 2026-12-18 (c086): 6.19.4 left a user-scope skyrim-forge in ~/.claude.json beside the
        # bundle toolbox. With the toolbox serving Forge, this install's own entry goes; others stay.
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            profile = temp / "profile"; profile.mkdir()
            python = temp / "Forge" / ".venv" / "Scripts" / "python.exe"
            config = profile / ".claude.json"
            fake = temp / "claude.cmd"
            remover = temp / "remove.py"
            remover.write_text(
                "import json, sys\n"
                "p = sys.argv[1]; d = json.load(open(p, encoding='utf-8'))\n"
                "assert sys.argv[2:] == ['mcp', 'remove', 'skyrim-forge', '-s', 'user'], sys.argv\n"
                "d['mcpServers'].pop('skyrim-forge', None)\n"
                "json.dump(d, open(p, 'w', encoding='utf-8'))\n", encoding="utf-8")
            fake.write_text(f'@"{sys.executable}" "{remover}" "{config}" %*\r\n', encoding="ascii")
            probe = temp / "probe.ps1"
            probe.write_text(
                "param($Script, $Fake, $Python)\n"
                "$ErrorActionPreference = 'Stop'; $Yes = $true\n"
                "$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)\n"
                "foreach ($fn in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) { Invoke-Expression $fn.Extent.Text }\n"
                "'removed=' + (Remove-ClaudeUserForgeEntry -Executable $Fake)\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env.update({"USERPROFILE": str(profile)})
            projects = '"projects": {"C:/My Models/x": {}, "C:/My models/x": {}}'
            for command, removed in ((str(temp / "Other" / "python.exe"), "False"), (str(python), "True")):
                config.write_text(
                    '{"mcpServers": {"toolbox": {"command": "t.exe"}, "skyrim-forge": {"command": ' + json.dumps(command) + '}}, ' + projects + '}',
                    encoding="utf-8")
                result = self.run_script(probe, "-Script", str(ROOT / "Register-MCP.ps1"), "-Fake", str(fake), "-Python", str(python), env=env)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("removed=" + removed, result.stdout)
                servers = json.loads(config.read_text(encoding="utf-8"))["mcpServers"]
                self.assertIn("toolbox", servers)
                self.assertEqual("skyrim-forge" in servers, removed == "False")

    def test_housecarl_discovery_reads_uabs_tool_roots(self):
        # UABS_TOOL_ROOTS is the shared "extra tool folders" hint the bundle and
        # Reverse THIS! also read: ';'-separated folders searched for the server.
        if any(os.environ.get(n) or self.user_env(n) for n in ("HOUSECARL_MCP", "HOUSECARL_ROOT", "UABS_TOOL_ROOTS")):
            self.skipTest("this machine registers its own houseCARL; the clean CI runner proves discovery")
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            exe = temp / "tools" / "houseCARL" / "server" / "housecarl-mcp.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"fixture server")
            probe = temp / "probe.ps1"
            probe.write_text(
                "param($Script)\n"
                "$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)\n"
                "foreach ($name in 'Test-ExistingPath','Get-HouseCarlExeVersion','Find-HouseCarlMcp') {\n"
                "  $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $true)\n"
                "  Invoke-Expression $fn.Extent.Text }\n"
                "$found = Find-HouseCarlMcp ''\n"
                "if ($found) { $found } else { 'none' }\n",
                encoding="utf-8",
            )
            script = ROOT / "integrations" / "skyrim-pack" / "skills" / "housecarl" / "scripts" / "Setup-HouseCarl.ps1"
            base = os.environ.copy()
            base.update({"LOCALAPPDATA": str(temp / "local"), "USERPROFILE": str(temp / "profile")})
            hinted = self.run_script(probe, "-Script", str(script), env=dict(base, UABS_TOOL_ROOTS=str(temp / "missing") + ";" + str(temp / "tools")))
            self.assertEqual(hinted.returncode, 0, hinted.stdout + hinted.stderr)
            # Runners report TEMP as an 8.3 short path; compare the file, not the spelling.
            self.assertTrue(os.path.samefile(hinted.stdout.strip(), exe), hinted.stdout)
            plain = self.run_script(probe, "-Script", str(script), env=base)
            self.assertEqual(plain.stdout.strip(), "none", "houseCARL was found without any hint")

    def test_housecarl_setup_state_is_written_only_when_it_changes(self):
        # A caller that memoizes converged steps compares file hashes before and
        # after; a rewrite with only a fresh generated_utc made the step look changed.
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            probe = temp / "probe.ps1"
            probe.write_text(
                "param($Script, $Stamp, $Mode)\n"
                "$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)\n"
                "foreach ($name in 'Write-Ok','Test-ExistingPath','New-DirectorySafe','Test-StateUnchanged','Write-StateFile') {\n"
                "  $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $true)\n"
                "  Invoke-Expression $fn.Extent.Text }\n"
                "$Quiet = $true\n"
                "$null = Write-StateFile @{ version = '5.0.0'; generated_utc = $Stamp; mode = $Mode;\n"
                "  housecarl_mcp = 'hc\\server\\housecarl-mcp.exe'; mo2_instance_or_shim = 'mo2\\default'; vortex_staging = $null;\n"
                "  notes = @('one', 'two') }\n",
                encoding="utf-8",
            )
            script = ROOT / "integrations" / "skyrim-pack" / "skills" / "housecarl" / "scripts" / "Setup-HouseCarl.ps1"
            env = dict(os.environ, LOCALAPPDATA=str(temp / "local"))
            state = temp / "local" / "houseCARL-data" / "uabs-setup-state.json"

            def setup(stamp: str, mode: str = "MO2") -> bytes:
                result = self.run_script(probe, "-Script", str(script), "-Stamp", stamp, "-Mode", mode, env=env)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return state.read_bytes()

            first = setup("2026-12-15T10:00:00.0000000Z")
            os.utime(state, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
            self.assertEqual(setup("2026-12-15T11:00:00.0000000Z"), first)
            self.assertEqual(state.stat().st_mtime_ns, 1_000_000_000_000_000_000, "an unchanged state was rewritten")

            # A real change still writes, with the new stamp and the file's own BOM and CRLF.
            changed = setup("2026-12-15T12:00:00.0000000Z", "Vortex")
            self.assertNotEqual(changed, first)
            self.assertEqual(changed[:3], first[:3])
            self.assertEqual(b"\r\n" in changed, b"\r\n" in first)
            written = json.loads(changed.decode("utf-8-sig"))
            self.assertEqual((written["mode"], written["generated_utc"]), ("Vortex", "2026-12-15T12:00:00.0000000Z"))

            # A file another tool wrote as LF without a BOM keeps that form on a change.
            state.write_bytes(json.dumps(written, indent=2).encode("utf-8") + b"\n")
            lf = state.read_bytes()
            self.assertEqual(setup("2026-12-15T13:00:00.0000000Z", "Vortex"), lf)
            relf = setup("2026-12-15T14:00:00.0000000Z", "MO2")
            self.assertFalse(relf.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r\n", relf)
            self.assertEqual(json.loads(relf)["mode"], "MO2")

    @staticmethod
    def user_env(name: str) -> str | None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                return winreg.QueryValueEx(key, name)[0]
        except OSError:
            return None

    def test_kimi_defers_to_bundle_toolbox_unless_global(self):
        python = self.require_installed_test_runtime()
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            local = temp / "local"
            self.bundle_catalog(local)
            kimi_home = temp / "kimi"
            kimi_home.mkdir()
            config = kimi_home / "mcp.json"
            original = json.dumps({"mcpServers": {"toolbox": {"command": "uabs-toolbox.exe", "args": []}}}) + "\n"
            config.write_text(original, encoding="utf-8")
            fake_bin = temp / "bin"
            fake_bin.mkdir()
            (fake_bin / "kimi.cmd").write_text("@exit /b 0\n", encoding="ascii")
            report = temp / "report.json"
            env = os.environ.copy()
            env.update({"KIMI_CODE_HOME": str(kimi_home), "LOCALAPPDATA": str(local), "PATH": str(fake_bin) + os.pathsep + env["PATH"]})
            result = self.run_script(ROOT / "Register-MCP.ps1", "-Provider", "Kimi", "-Yes", "-ReportPath", str(report), env=env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(config.read_text(encoding="utf-8"), original)
            provider = json.loads(report.read_text(encoding="utf-8-sig"))["providers"][0]
            self.assertEqual((provider["mode"], provider["status"]), ("toolbox", "DEFERRED"))
            result = self.run_script(ROOT / "Register-MCP.ps1", "-Provider", "Kimi", "-Yes", "-Global", "-ReportPath", str(report), env=env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            written = json.loads(config.read_text(encoding="utf-8-sig"))["mcpServers"]
            self.assertEqual(written["skyrim-forge"]["command"], str(python))
            self.assertIn("toolbox", written)
            provider = json.loads(report.read_text(encoding="utf-8-sig"))["providers"][0]
            self.assertEqual((provider["mode"], provider["status"]), ("mcp", "READY"))

    def test_kimi_doctor_failure_restores_original_configuration(self):
        self.require_installed_test_runtime()
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            kimi_home = temp / "kimi"
            kimi_home.mkdir()
            config = kimi_home / "mcp.json"
            original = '{"mcpServers":{"keep":{"command":"keep.exe","args":[]}}}\n'
            config.write_text(original, encoding="utf-8")
            fake_bin = temp / "bin"
            fake_bin.mkdir()
            (fake_bin / "kimi.cmd").write_text("@exit /b 7\n", encoding="ascii")
            report = temp / "report.json"
            env = os.environ.copy()
            env.update({"KIMI_CODE_HOME": str(kimi_home), "LOCALAPPDATA": str(temp / "local"),
                        "PATH": str(fake_bin) + os.pathsep + env["PATH"]})
            result = self.run_script(
                ROOT / "Register-MCP.ps1", "-Provider", "Kimi", "-Yes", "-ReportPath", str(report), env=env
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(config.read_text(encoding="utf-8"), original)
            provider = json.loads(report.read_text(encoding="utf-8-sig"))["providers"][0]
            self.assertEqual((provider["mode"], provider["status"]), ("mcp", "FAILED"))

    def test_kimi_rejects_array_shaped_server_map_without_overwriting(self):
        self.require_installed_test_runtime()
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            kimi_home = temp / "kimi"
            kimi_home.mkdir()
            config = kimi_home / "mcp.json"
            original = '{"mcpServers":[{"keep":{"command":"keep.exe","args":[]}}]}\n'
            config.write_text(original, encoding="utf-8")
            fake_bin = temp / "bin"
            fake_bin.mkdir()
            (fake_bin / "kimi.cmd").write_text("@exit /b 0\n", encoding="ascii")
            report = temp / "report.json"
            env = os.environ.copy()
            env.update({"KIMI_CODE_HOME": str(kimi_home), "LOCALAPPDATA": str(temp / "local"),
                        "PATH": str(fake_bin) + os.pathsep + env["PATH"]})
            result = self.run_script(
                ROOT / "Register-MCP.ps1", "-Provider", "Kimi", "-Yes", "-ReportPath", str(report), env=env
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(config.read_text(encoding="utf-8"), original)
            provider = json.loads(report.read_text(encoding="utf-8-sig"))["providers"][0]
            self.assertEqual((provider["mode"], provider["status"]), ("mcp", "FAILED"))

    def test_hermes_registration_is_noninteractive_and_bounded(self):
        register = (ROOT / "Register-MCP.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("from hermes_cli.config import load_config, save_config", register)
        self.assertIn('"connect_timeout": 30', register)
        self.assertNotIn("'Y' | & $Executable mcp add skyrim-forge", register)
        # The probe runs Hermes' own interpreter against a helper script rather
        # than hermes.exe: full CLI startup registers shell hooks, and Hermes
        # prompts on first use of an unseen hook when stdin is a TTY, which hung
        # an unattended bundle install.
        self.assertIn("Start-Process -FilePath $HermesPython -ArgumentList @($HermesConfigHelper)", register)
        self.assertIn("Hermes direct MCP probe timed out after 45 seconds.", register)
        self.assertIn("direct Forge MCP probe still running", register)

    def test_hermes_failure_path_restores_original_configuration(self):
        register = (ROOT / "Register-MCP.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("$HermesOriginal = if (Test-Path -LiteralPath $HermesConfigPath", register)
        self.assertIn("[IO.File]::WriteAllBytes($HermesConfigPath, $HermesOriginal)", register)
        self.assertIn("Remove-Item -LiteralPath $HermesConfigPath -Force", register)
        self.assertIn("throw", register)


if __name__ == "__main__":
    unittest.main()
