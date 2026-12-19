"""Owner boundaries and installed-path regressions, using isolated files only."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class ModularInstallerTests(unittest.TestCase):
    def test_external_skill_pack_is_complete_and_registry_is_valid(self):
        skills = ROOT / 'integrations/skyrim-pack/skills'
        self.assertEqual(len(list(skills.glob('*/SKILL.md'))), 43)
        registry = json.loads((skills / 'skyrim-memory/references/ERROR-REGISTRY.json').read_text(encoding='utf-8-sig'))
        entries = registry['entries']
        self.assertEqual(len({e['id'] for e in entries}), len(entries))
        for entry in entries:
            for field in ('id','title','symptom','root_cause','prevention','evidence_status'):
                self.assertTrue(entry.get(field), (entry.get('id'), field))

    @unittest.skipUnless(os.name == 'nt', 'Windows path fixture')
    def test_housecarl_preserves_flat_and_server_layouts_and_root_only_hint(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            flat = base / 'flat'
            flat.mkdir()
            (flat / 'housecarl-mcp.exe').write_bytes(b'fixture, never executed')
            script = base / 'test.ps1'
            text = r"""$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:HC_SOURCE,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
$exe=Join-Path $env:HC_FIXTURE 'flat\housecarl-mcp.exe'
$location=Get-HouseCarlLocation $exe
if($location.mcp -ne $exe -or $location.server -ne (Split-Path $exe -Parent)){throw 'Flat executable path changed'}
$candidates=@(Get-HouseCarlCandidates -McpPaths @() -Roots @((Split-Path $exe -Parent)))
if($candidates.Count -ne 1 -or $candidates[0] -ne $exe){throw 'Root-only registration ignored'}
$serverExe=Join-Path $env:HC_FIXTURE 'normal\server\housecarl-mcp.exe'
$location=Get-HouseCarlLocation $serverExe
if($location.mcp -ne $serverExe -or $location.root -ne (Join-Path $env:HC_FIXTURE 'normal')){throw 'Server layout changed'}
"""
            script.write_text(text, encoding='utf-8')
            env=dict(os.environ, HC_SOURCE=str(ROOT/'Install-HouseCarl.ps1'), HC_FIXTURE=td)
            result=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(script)],env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    @unittest.skipUnless(os.name == 'nt', 'Windows path fixture')
    def test_housecarl_refreshes_plugin_files_beside_server_and_keeps_user_files(self):
        # 6.13.1 replaced only server\, leaving 2.1.x skills that call a tool 2.2.0 refuses.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            payload, root = base / 'payload', base / 'root'
            for folder, version, skill in ((payload, '2.2.0', 'housecarl_layer'), (root, '2.1.1', 'housecarl_skypatcher_layer')):
                (folder / '.claude-plugin').mkdir(parents=True)
                (folder / '.claude-plugin/plugin.json').write_text(json.dumps({'version': version}), encoding='utf-8')
                (folder / 'skills/skypatcher-authoring').mkdir(parents=True)
                (folder / 'skills/skypatcher-authoring/SKILL.md').write_text(skill, encoding='utf-8')
            (root / 'skills/old-only').mkdir()
            (root / 'notes.txt').write_text('mine', encoding='utf-8')
            script = base / 'test.ps1'
            script.write_text(r"""$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:HC_SOURCE,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
$root=Join-Path $env:HC_FIXTURE 'root'
if((Get-HouseCarlPluginVersion $root) -ne [version]'2.1.1'){throw 'old plugin version not read'}
if($null -ne (Get-HouseCarlPluginVersion (Join-Path $env:HC_FIXTURE 'missing'))){throw 'missing manifest must be null'}
Update-HouseCarlPluginPayload -PayloadRoot (Join-Path $env:HC_FIXTURE 'payload') -Root $root -Backup (Join-Path $env:HC_FIXTURE 'backup')
if((Get-HouseCarlPluginVersion $root) -ne [version]'2.2.0'){throw 'plugin files not refreshed'}
""", encoding='utf-8')
            env = dict(os.environ, HC_SOURCE=str(ROOT / 'Install-HouseCarl.ps1'), HC_FIXTURE=td)
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((root / 'skills/skypatcher-authoring/SKILL.md').read_text(encoding='utf-8'), 'housecarl_layer')
            self.assertFalse((root / 'skills/old-only').exists(), 'skills folder is replaced as a whole')
            self.assertEqual((root / 'notes.txt').read_text(encoding='utf-8'), 'mine')
            self.assertEqual((base / 'backup/skills/skypatcher-authoring/SKILL.md').read_text(encoding='utf-8'),
                             'housecarl_skypatcher_layer')

    @unittest.skipUnless(os.name == 'nt', 'Windows path fixture')
    def test_housecarl_stale_copies_are_named_not_hidden(self):
        # The 2026-12-07 lesson: a 1.9.0 copy in %LOCALAPPDATA%\houseCARL sat beside the pinned
        # 2.2.1 server while -CheckOnly passed. Get-StaleHouseCarlCopies must name exactly the
        # copies older than the chosen one (same-version duplicates and the chosen copy are not stale).
        with tempfile.TemporaryDirectory() as td:
            script = Path(td) / 'test.ps1'
            script.write_text(r"""$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:HC_SOURCE,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
$chosen=[pscustomobject]@{path='C:\hc\new\server\housecarl-mcp.exe';version=[version]'2.2.3'}
$candidates=@(
  [pscustomobject]@{path='C:\hc\new\server\housecarl-mcp.exe';version=[version]'2.2.3'},
  [pscustomobject]@{path='C:\hc\old\server\housecarl-mcp.exe';version=[version]'1.9.0'},
  [pscustomobject]@{path='C:\hc\twin\server\housecarl-mcp.exe';version=[version]'2.2.3'},
  [pscustomobject]@{path='C:\hc\newer\server\housecarl-mcp.exe';version=[version]'2.3.0'})
$stale=@(Get-StaleHouseCarlCopies $candidates $chosen)
if($stale.Count -ne 1 -or $stale[0].path -ne 'C:\hc\old\server\housecarl-mcp.exe'){throw ('stale selection wrong: '+($stale|ForEach-Object{$_.path}|Out-String))}
""", encoding='utf-8')
            env = dict(os.environ, HC_SOURCE=str(ROOT / 'Install-HouseCarl.ps1'))
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(os.name == 'nt', 'Windows path fixture')
    def test_housecarl_backups_leave_the_skills_folder_and_only_the_newest_stays(self):
        # Lesson 2026-12-18 (4310): ~/.claude/skills/housecarl held 3 x 46 MB server and 3 x 6 MB
        # plugin backups, all indexed by the provider. They move to Forge's state folder; one of each stays.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            root = base / 'skills' / 'housecarl'
            (root / 'server').mkdir(parents=True)
            (root / 'server/housecarl-mcp.exe').write_bytes(b'live')
            (root / 'skills/a').mkdir(parents=True)
            (root / 'notes').mkdir()
            ages = {}
            for index, (prefix, label) in enumerate((('.housecarl-backup-', 'server1'), ('.housecarl-backup-', 'server2'),
                                                     ('.housecarl-plugin-backup-', 'plugin1'), ('.housecarl-plugin-backup-', 'plugin2'),
                                                     ('.housecarl-stage-', 'stage'))):
                folder = root / (prefix + f'{index:032x}')
                folder.mkdir()
                (folder / 'payload.txt').write_text(label, encoding='utf-8')
                stamp = 1_700_000_000 + index * 86400 * (1 if label.endswith('2') else -1)
                os.utime(folder, (stamp, stamp))
                ages[label] = stamp
            # Pre-existing store entries: an older server backup the prune must remove.
            store = base / 'local' / 'Skyrim-Forge' / 'backups' / 'housecarl'
            (store / ('server-20200101T000000-' + 'f' * 32)).mkdir(parents=True)
            (store / 'unrelated').mkdir()
            script = base / 'test.ps1'
            script.write_text(r"""$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:HC_SOURCE,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
$store=Get-HouseCarlBackupStore
if($store -ne (Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\backups\housecarl')){throw "store is $store"}
$moved=@(Move-HouseCarlBackupsOut -Root $env:HC_ROOT -Store $store)
if($moved.Count -ne 4){throw "moved $($moved.Count)"}
$removed=@(Remove-HouseCarlOldBackups -Store $store -Retain 1)
if($removed.Count -ne 3){throw "removed $($removed.Count)"}
""", encoding='utf-8')
            env = dict(os.environ, HC_SOURCE=str(ROOT / 'Install-HouseCarl.ps1'), HC_ROOT=str(root), LOCALAPPDATA=str(base / 'local'))
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(sorted(p.name for p in root.iterdir()), ['notes', 'server', 'skills'])
            self.assertEqual((root / 'server/housecarl-mcp.exe').read_bytes(), b'live')
            kept = sorted(p for p in store.iterdir() if p.name != 'unrelated')
            self.assertEqual([p.name.split('-')[0] for p in kept], ['plugin', 'server'])
            self.assertEqual(sorted((p / 'payload.txt').read_text(encoding='utf-8') for p in kept), ['plugin2', 'server2'])
            self.assertTrue((store / 'unrelated').is_dir(), 'only names this installer writes are pruned')

    @unittest.skipUnless(os.name == 'nt', 'Windows file locking fixture')
    def test_housecarl_plugin_rollback_removes_added_items_and_bad_manifest_is_stale(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            payload, root = base / 'payload', base / 'root'
            for folder, version in ((payload, '2.2.0'), (root, '2.1.1')):
                (folder / '.claude-plugin').mkdir(parents=True)
                (folder / '.claude-plugin/plugin.json').write_text(json.dumps({'version': version}), encoding='utf-8')
                (folder / 'skills/a').mkdir(parents=True)
                (folder / 'skills/a/SKILL.md').write_text(version, encoding='utf-8')
            (payload / 'CHANGELOG.md').write_text('new', encoding='utf-8')
            (payload / 'LICENSE').write_text('new', encoding='utf-8')
            (base / 'bad').mkdir()
            (base / 'bad/.claude-plugin').mkdir()
            (base / 'bad/.claude-plugin/plugin.json').write_text('{not json', encoding='utf-8')
            script = base / 'test.ps1'
            script.write_text(r"""$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:HC_SOURCE,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
if((Get-HouseCarlPluginVersion (Join-Path $env:HC_FIXTURE 'bad') 3>$null) -ne [version]'0.0.0'){throw 'malformed manifest must read as stale'}
$lock=[IO.File]::Open((Join-Path $env:HC_FIXTURE 'payload\LICENSE'),'Open','Read','None')
$failed=$false
try { Update-HouseCarlPluginPayload -PayloadRoot (Join-Path $env:HC_FIXTURE 'payload') -Root (Join-Path $env:HC_FIXTURE 'root') -Backup (Join-Path $env:HC_FIXTURE 'backup') } catch { $failed=$true } finally { $lock.Dispose() }
if(-not $failed){throw 'locked payload file did not fail the copy'}
""", encoding='utf-8')
            env = dict(os.environ, HC_SOURCE=str(ROOT / 'Install-HouseCarl.ps1'), HC_FIXTURE=td)
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse((root / 'CHANGELOG.md').exists(), 'an item added before the failure must be removed')
            self.assertFalse((root / 'LICENSE').exists())
            self.assertEqual((root / 'skills/a/SKILL.md').read_text(encoding='utf-8'), '2.1.1')
            self.assertIn('2.1.1', (root / '.claude-plugin/plugin.json').read_text(encoding='utf-8'))

    @unittest.skipUnless(os.name == 'nt', 'Windows AppData guard')
    def test_appdata_guard_plain_wmi_and_shadow_routes(self):
        # The MSIX redirect cannot be produced without a packaged app. The hook forces only the
        # "redirected" verdict; the out-of-container create and the shadow check run for real.
        with tempfile.TemporaryDirectory(dir=ROOT) as td:
            base = Path(td)
            local, roaming = base / 'local', base / 'roaming'
            local.mkdir(); roaming.mkdir()
            script = base / 'guard.ps1'
            script.write_text("param($Helper, $Target)\n$ErrorActionPreference = 'Stop'\nSet-StrictMode -Version Latest\n. $Helper\n"
                              "try { $p = Initialize-ForgeRealAppDataDir -Path $Target; $script:ForgeAppDataLastRoute + '|' + $p }\n"
                              "catch { 'ERROR|' + $_.Exception.Message }\n", encoding='utf-8')
            clean = {k: v for k, v in os.environ.items() if k.upper() != 'SKYRIM_FORGE_TEST_MSIX_REDIRECT'}

            def guard(target: Path, redirect: bool | Path = False) -> list[str]:
                env = dict(clean, LOCALAPPDATA=str(local), APPDATA=str(roaming))
                if redirect:
                    env['SKYRIM_FORGE_TEST_MSIX_REDIRECT'] = '1' if redirect is True else str(redirect)
                result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script),
                                         str(ROOT / 'scripts/Forge-AppData.ps1'), str(target)],
                                        env=env, capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout.strip().splitlines()[-1].split('|', 1)

            outside = base / 'elsewhere' / 'logs'
            self.assertEqual(guard(outside, redirect=True)[0], 'plain', 'paths outside AppData never probe')
            self.assertTrue(outside.is_dir())
            self.assertEqual(guard(local / 'Skyrim-Forge' / 'logs')[0], 'plain', 'no Packages folder: not redirected')
            self.assertEqual(guard(local / 'Skyrim-Forge' / 'managed-skills', redirect=True)[0], 'existing',
                             'a real top-level folder needs no out-of-container step')
            route, created = guard(roaming / 'houseCARL-test' / 'server', redirect=True)
            self.assertEqual(route, 'wmi')
            self.assertTrue(Path(created).is_dir())
            shadow = local / 'Packages' / 'Claude_fixture' / 'LocalCache' / 'Local' / 'houseCARL'
            shadow.mkdir(parents=True)
            route, message = guard(local / 'houseCARL' / 'server', redirect=True)
            self.assertEqual(route, 'ERROR')
            self.assertIn(str(shadow), message)
            self.assertNotIn('\n', message)
            self.assertFalse((local / 'houseCARL').exists(), 'a shadowed target must not be written')
            # A copy in ANOTHER app's package cache does not shadow anything for this shell: on the maintainer
            # machine a Codex-package copy of Skyrim-Forge blocked an install run from a different packaged app.
            mine = local / 'Packages' / 'Mine_fixture'
            mine.mkdir()
            (local / 'OtherTool').mkdir()
            (local / 'Packages' / 'Claude_fixture' / 'LocalCache' / 'Local' / 'OtherTool').mkdir()
            self.assertEqual(guard(local / 'OtherTool' / 'logs', redirect=mine)[0], 'existing')
            (mine / 'LocalCache' / 'Local' / 'OtherTool').mkdir(parents=True)
            self.assertEqual(guard(local / 'OtherTool' / 'logs2', redirect=mine)[0], 'ERROR')
            # The same stale copy in a shell that is not redirected (real probe, nothing redirected) is harmless.
            self.assertEqual(guard(local / 'houseCARL' / 'server')[0], 'plain')
            self.assertTrue((local / 'houseCARL' / 'server').is_dir())

if __name__ == '__main__':
    unittest.main()
