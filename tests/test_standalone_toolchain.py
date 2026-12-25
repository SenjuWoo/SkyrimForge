"""Offline owner-update/runtime and receipt-reuse regressions; no installed tools are launched."""
from pathlib import Path
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from skyrim_forge.config import ForgeConfig, ToolConfig, default_tools, save_config
from skyrim_forge.toolchain import reuse_reverse_tools, resolve_capability
from skyrim_forge.errors import SafetyError

# Installer tests must not pick up a houseCARL installed on this machine.
os.environ.setdefault('SKYRIM_FORGE_HOUSECARL_ROOT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'no-housecarl-here'))

ROOT=Path(__file__).resolve().parents[1]
PS=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'

class AdditionalToolCoverageTests(unittest.TestCase):
    def test_clibdt_is_configurable_but_never_a_direct_or_public_payload(self):
        catalog=json.loads((ROOT/'references/TOOL-CATALOG.json').read_text())
        row=next(item for item in catalog['tools'] if item['id']=='clibdt')
        self.assertEqual(row['names'],['ClibDT.exe'])
        self.assertEqual(row['automation'],'human_gate')
        self.assertFalse(row['public_bundle_allowed'])
        self.assertIn('clibdt',default_tools())
        self.assertEqual((ROOT/'references/TOOL-CATALOG.json').read_bytes(),(ROOT/'skyrim_forge/references/TOOL-CATALOG.json').read_bytes())

class ReverseReuseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.kit=self.root/'kit'; self.kit.mkdir()
        self.workspace=self.root/'workspace'; self.workspace.mkdir()
        self.cfg=ForgeConfig(config_path=self.root/'config.toml',workspace_root=self.workspace,audit_log=self.root/'audit.jsonl',tools=default_tools())
        save_config(self.cfg)
        records={}
        for ident,name in [('directxtex','texconv.exe'),('7zip','7z.exe')]:
            folder=self.kit/'sandbox/tools'/ident; folder.mkdir(parents=True)
            exe=folder/name; exe.write_bytes(b'not executed fixture')
            if ident=='7zip': (folder/'7z.dll').write_bytes(b'sidecar')
            records[ident]={'id':ident,'dir':folder.relative_to(self.kit).as_posix(),'sha256':{name:hashlib.sha256(exe.read_bytes()).hexdigest()}}
        installed=self.kit/'sandbox/installed.json'; installed.write_text(json.dumps({'schema':1,'kit_root':str(self.kit),'tools':records}))
        self.pointer=self.root/'kit.json'; self.pointer.write_text(json.dumps({'kit_root':str(self.kit),'installed_json':str(installed)}))

    def test_receipt_reuses_actual_exes_with_pins_and_no_copy(self):
        report=reuse_reverse_tools(self.cfg,approved=True,pointer=self.pointer)
        self.assertFalse(report['copied']); self.assertEqual(len(report['configured']),2)
        self.assertTrue(all(not r['copied'] for r in report['configured']))
        self.assertEqual(resolve_capability(self.cfg,'texture.dds.convert')['result'],'PASS')
        self.assertTrue(self.cfg.seven_zip.samefile(self.kit/'sandbox/tools/7zip/7z.exe'))
        self.assertEqual([p.name for p in self.root.glob('config.toml.before-reverse*.bak')], ['config.toml.before-reverse.bak'])
        self.assertFalse((self.root/'tool-vault').exists())

    def test_user_paths_and_pins_are_preserved(self):
        custom=self.root/'texconv.exe'; custom.write_bytes(b'personal')
        self.cfg.tools['texconv']=ToolConfig(executable=custom,sha256='personal-pin')
        reuse_reverse_tools(self.cfg,approved=True,pointer=self.pointer)
        self.assertEqual(self.cfg.tools['texconv'].sha256,'personal-pin')
        self.assertEqual(self.cfg.tools['texconv'].executable,custom)

    def test_only_automatic_bindings_refresh_after_owner_update(self):
        reuse_reverse_tools(self.cfg,approved=True,pointer=self.pointer)
        old=self.cfg.tools['texconv'].sha256
        exe=self.kit/'sandbox/tools/directxtex/texconv.exe'; exe.write_bytes(b'new owner version')
        installed=self.kit/'sandbox/installed.json'; manifest=json.loads(installed.read_text())
        manifest['tools']['directxtex']['sha256']['texconv.exe']=hashlib.sha256(exe.read_bytes()).hexdigest()
        installed.write_text(json.dumps(manifest))
        reuse_reverse_tools(self.cfg,approved=True,pointer=self.pointer)
        self.assertNotEqual(self.cfg.tools['texconv'].sha256,old)
        self.cfg.tools['texconv'].sha256='personal-pin'
        reuse_reverse_tools(self.cfg,approved=True,pointer=self.pointer)
        self.assertEqual(self.cfg.tools['texconv'].sha256,'personal-pin')

    def test_bad_owner_hash_fails_before_changing_config(self):
        before=self.cfg.config_path.read_bytes()
        (self.kit/'sandbox/tools/directxtex/texconv.exe').write_bytes(b'changed')
        with self.assertRaises(SafetyError): reuse_reverse_tools(self.cfg,approved=True,pointer=self.pointer)
        self.assertEqual(self.cfg.config_path.read_bytes(),before)

@unittest.skipUnless(os.name=='nt','real Windows PowerShell fixtures')
class StandaloneTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name); self.owner=self.base/'Forge installed'; self.owner.mkdir()
        self.env=dict(os.environ,LOCALAPPDATA=str(self.base/'local'),PSModulePath='')
        self.write_release(self.owner,'8.0.0',obsolete=True)
        (self.owner/'settings.toml').write_text('personal=true')
        (self.owner/'owned/private.txt').write_text('nested private data')
        (self.owner/'.venv/Scripts').mkdir(parents=True); (self.owner/'.venv/Scripts/keep.txt').write_text('healthy app venv')
        payload=self.base/'Skyrim-Forge-9.0.0'; payload.mkdir(); self.write_release(payload,'9.0.0')
        self.payload=payload
        self.archive=self.base/'release.zip'
        self.write_archive()

    def write_archive(self):
        payload=self.payload
        with zipfile.ZipFile(self.archive,'w') as z:
            for path in payload.rglob('*'):
                if path.is_file(): z.write(path,'Skyrim-Forge-9.0.0/'+path.relative_to(payload).as_posix())
        self.sha=hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def write_release(self,folder,version,obsolete=False):
        (folder/'VERSION.txt').write_text('Skyrim Forge '+version+'\n')
        (folder/'Install-AI-Bridge.ps1').write_text("throw 'fixture never called'\n")
        (folder/'owner.txt').write_text(version)
        (folder/'owned').mkdir(exist_ok=True); (folder/'owned/release.txt').write_text(version)
        if obsolete: (folder/'obsolete.txt').write_text('old owner file')
        files=[{'path':p.relative_to(folder).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in folder.rglob('*') if p.is_file()]
        (folder/'MANIFEST.json').write_text(json.dumps({'product':'Skyrim Forge','version':version,'files':files}))

    def run_ps(self,path,*args):
        return subprocess.run([str(PS),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(path),*args],env=self.env,capture_output=True,text=True,timeout=45)

    def update(self,*args):
        return self.run_ps(ROOT/'Update-Forge.ps1','-Root',str(self.owner),'-Archive',str(self.archive),'-ReleaseVersion','9.0.0','-Sha256',self.sha,'-SkipSetup',*args)

    def test_offline_owner_update_retains_venv_settings_and_rollback(self):
        venv_inode=(self.owner/'.venv/Scripts/keep.txt').stat().st_ino
        result=self.update(); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'9.0.0')
        self.assertFalse((self.owner/'obsolete.txt').exists())
        self.assertEqual((self.owner/'settings.toml').read_text(),'personal=true')
        self.assertEqual((self.owner/'owned/private.txt').read_text(),'nested private data')
        self.assertEqual((self.owner/'.venv/Scripts/keep.txt').stat().st_ino,venv_inode)
        backups=list(self.base.glob('.forge-backup-*')); self.assertEqual(len(backups),1)
        self.assertTrue((backups[0]/'obsolete.txt').exists())
        result=self.update(); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('already matches the verified owner payload',result.stdout)
        result=self.update('-CheckOnly'); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('same version',result.stdout)
        self.assertEqual(len(list(self.base.glob('.forge-backup-*'))),1)

    def _latest_release_harness(self):
        script=self.base/'latest.ps1'
        script.write_text(r'''$ErrorActionPreference='Stop'
function Invoke-RestMethod { param($Uri,$Headers)
    [pscustomobject]@{ draft=$false; prerelease=$false; tag_name='v9.0.0'; assets=@([pscustomobject]@{
        name='Skyrim-Forge-9.0.0.zip'; digest=('sha256:'+('a'*64))
        browser_download_url='https://github.com/SenjuWoo/SkyrimForge/releases/download/v9.0.0/Skyrim-Forge-9.0.0.zip' }) } }
function Invoke-WebRequest { throw 'DOWNLOADED: a same-version update must not fetch the release' }
& $args[0] -Root $args[1] -SkipSetup
''',encoding='utf-8')
        return script

    def test_same_version_latest_release_is_a_no_op_without_download(self):
        # The bundle paid 24 s per no-op: the updater downloaded and hashed the whole release before
        # noticing it was already installed (audit P2, 6.19.0).
        result=self.update(); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        stage=self.base/('.forge-stage-'+'0'*32+'-failed'); stage.mkdir()
        old=time.time()-30*86400; os.utime(stage,(old,old))
        result=self.run_ps(self._latest_release_harness(),str(ROOT/'Update-Forge.ps1'),str(self.owner))
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('already matches the verified owner payload',result.stdout)
        self.assertNotIn('DOWNLOADED',result.stdout+result.stderr)
        self.assertFalse(stage.exists(),'an old failed stage must age out on a same-version no-op too')
        self.assertEqual((self.owner/'owner.txt').read_text(),'9.0.0')

    def test_same_version_no_op_still_refuses_an_edited_install(self):
        result=self.update(); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        (self.owner/'owned/release.txt').write_text('edited after install')
        result=self.run_ps(self._latest_release_harness(),str(ROOT/'Update-Forge.ps1'),str(self.owner))
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Same-version owner payload differs',result.stderr)
        self.assertNotIn('DOWNLOADED',result.stdout+result.stderr)
        self.assertEqual((self.owner/'owned/release.txt').read_text(),'edited after install')

    def test_old_bytecode_stays_in_backup_instead_of_shadowing_new_source(self):
        import py_compile
        import importlib.util
        # Deterministic releases can share mtime and source size; timestamp pyc checks then accept old code.
        stamp=1755648000
        for folder,version in ((self.owner,'8.0.0'),(self.payload,'9.0.0')):
            module=folder/'owned/version.py'
            module.write_text('VERSION = "'+version+'"\n')
            os.utime(module,(stamp,stamp))
            manifest=folder/'MANIFEST.json'; data=json.loads(manifest.read_text())
            data['files'].append({'path':'owned/version.py','sha256':hashlib.sha256(module.read_bytes()).hexdigest()})
            manifest.write_text(json.dumps(data))
        module=self.owner/'owned/version.py'
        py_compile.compile(str(module),doraise=True,invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
        cache=Path(importlib.util.cache_from_source(str(module)))
        relative=cache.relative_to(self.owner); old_cache_bytes=cache.read_bytes()
        private_cache=self.owner/'.venv/Scripts/__pycache__/private.pyc'
        private_cache.parent.mkdir(); private_cache.write_bytes(b'app-owned cache preserved')
        self.write_archive()
        result=self.update(); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertFalse((self.owner/relative).exists(),'Old release bytecode was promoted')
        backup,=self.base.glob('.forge-backup-*')
        self.assertEqual((backup/relative).read_bytes(),old_cache_bytes)
        self.assertEqual(private_cache.read_bytes(),b'app-owned cache preserved')
        probe=subprocess.run([sys.executable,'-I','-c','import sys; sys.path.insert(0,sys.argv[1]); import version; print(version.VERSION)',str(self.owner/'owned')],capture_output=True,text=True,timeout=15)
        self.assertEqual(probe.returncode,0,probe.stderr)
        self.assertEqual(probe.stdout.strip(),'9.0.0')

    def test_private_workspace_junction_moves_without_copy_or_traversal(self):
        external=self.base/'external workspace'; external.mkdir()
        sentinel=external/'project.txt'; sentinel.write_text('private work')
        inode=sentinel.stat().st_ino
        script=self.base/'junction.ps1'
        script.write_text("New-Item -ItemType Junction -Path $args[0] -Target $args[1] | Out-Null\n",encoding='ascii')
        junction=self.owner/'Workspaces'
        result=self.run_ps(script,str(junction),str(external)); self.assertEqual(result.returncode,0,result.stderr)
        result=self.update(); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertTrue(junction.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        self.assertEqual(junction.resolve(),external.resolve())
        self.assertEqual((junction/'project.txt').stat().st_ino,inode)
        self.assertFalse(any((backup/'Workspaces').exists() for backup in self.base.glob('.forge-backup-*')))
        self.assertEqual(sentinel.read_text(),'private work')

    def test_local_source_ignores_private_content_and_allows_version_marker(self):
        (self.owner/'VERSION.txt').write_text('Skyrim Forge '+'0.0.1\n')
        (self.payload/'.venv').mkdir(); (self.payload/'.venv/private.txt').write_text('not release content')
        (self.payload/'.git').mkdir()
        result=self.run_ps(ROOT/'Update-Forge.ps1','-Root',str(self.owner),'-SourceDir',str(self.payload),'-SkipSetup')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'9.0.0')
        self.assertTrue((self.owner/'.venv/Scripts/keep.txt').exists())
        self.assertFalse((self.owner/'.venv/private.txt').exists())
        self.assertFalse((self.owner/'.git').exists())

    def test_private_path_collision_fails_before_swap(self):
        added=self.payload/'settings.toml'; added.write_text('release template')
        manifest=self.payload/'MANIFEST.json'; data=json.loads(manifest.read_text())
        data['files'].append({'path':'settings.toml','sha256':hashlib.sha256(added.read_bytes()).hexdigest()})
        manifest.write_text(json.dumps(data)); self.write_archive()
        result=self.update(); self.assertNotEqual(result.returncode,0)
        self.assertIn('Private path conflicts',result.stderr)
        self.assertEqual((self.owner/'settings.toml').read_text(),'personal=true')
        self.assertEqual((self.owner/'owned/private.txt').read_text(),'nested private data')
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertFalse(list(self.base.glob('.forge-backup-*')))

    def test_setup_failure_returns_private_content_before_restoring_owner(self):
        inode=(self.owner/'.venv/Scripts/keep.txt').stat().st_ino
        result=self.run_ps(ROOT/'Update-Forge.ps1','-Root',str(self.owner),'-Archive',str(self.archive),'-ReleaseVersion','9.0.0','-Sha256',self.sha)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('fixture never called',result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertEqual((self.owner/'settings.toml').read_text(),'personal=true')
        self.assertEqual((self.owner/'owned/private.txt').read_text(),'nested private data')
        self.assertEqual((self.owner/'.venv/Scripts/keep.txt').stat().st_ino,inode)

    def test_edited_owner_file_is_preserved_before_mutation(self):
        edited=self.owner/'owned/release.txt'; edited.write_text('personal owner edit')
        result=self.update(); self.assertNotEqual(result.returncode,0)
        self.assertIn('Edited owner file preserved',result.stderr)
        self.assertEqual(edited.read_text(),'personal owner edit')
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertFalse(list(self.base.glob('.forge-backup-*')))

    def test_same_version_different_payload_is_explicitly_refused(self):
        (self.owner/'VERSION.txt').write_text('Skyrim Forge '+'9.0.0\n')
        result=self.update(); self.assertNotEqual(result.returncode,0)
        self.assertIn('Same-version owner payload differs',result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertFalse(list(self.base.glob('.forge-backup-*')))

    def test_nonzero_setup_exit_rolls_back_owner_and_private_files(self):
        setup=self.payload/'Install-AI-Bridge.ps1'; setup.write_text('exit 7\n')
        manifest=self.payload/'MANIFEST.json'; data=json.loads(manifest.read_text())
        for entry in data['files']:
            if entry['path']=='Install-AI-Bridge.ps1': entry['sha256']=hashlib.sha256(setup.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data)); self.write_archive()
        result=self.run_ps(ROOT/'Update-Forge.ps1','-Root',str(self.owner),'-Archive',str(self.archive),'-ReleaseVersion','9.0.0','-Sha256',self.sha)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Forge setup failed with exit code 7',result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertEqual((self.owner/'settings.toml').read_text(),'personal=true')
        self.assertEqual((self.owner/'owned/private.txt').read_text(),'nested private data')

    def test_concurrent_owner_lock_fails_before_installation_changes(self):
        lock=self.base/('.'+self.owner.name+'.forge-update.lock')
        with lock.open('a+b'):
            result=self.update()
        self.assertNotEqual(result.returncode,0)
        self.assertIn('owner update lock is unavailable',result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertFalse(list(self.base.glob('.forge-backup-*')))
        self.assertFalse(list(self.base.glob('.forge-stage-*')))

    def test_game_target_is_rejected_before_creating_owner_lock(self):
        (self.base/'SkyrimSE.exe').write_bytes(b'game marker')
        result=self.update(); self.assertNotEqual(result.returncode,0)
        self.assertIn('cannot target a game installation',result.stderr)
        self.assertFalse((self.base/('.'+self.owner.name+'.forge-update.lock')).exists())
        self.assertFalse(list(self.base.glob('.forge-backup-*')))
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')

    def test_digest_mismatch_leaves_install_untouched(self):
        self.sha='0'*64; result=self.update()
        self.assertNotEqual(result.returncode,0)
        self.assertIn('SHA-256 mismatch',result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')

    def test_newer_or_git_checkout_is_preserved_without_network(self):
        (self.owner/'VERSION.txt').write_text('Skyrim Forge '+'10.0.0\n')
        result=self.update(); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        (self.owner/'.git').mkdir()
        result=self.run_ps(ROOT/'Update-Forge.ps1','-Root',str(self.owner))
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Git development checkout preserved',result.stdout)

    def test_shared_python_process_selection_precedes_existing_venv(self):
        script=self.base/'probe.ps1'
        script.write_text(r'''$ErrorActionPreference='Stop'
$Root=$env:FORGE_FIXTURE
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:FORGE_INSTALLER,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
$python=Find-Python
if($python.Source -cne 'UABS_PYTHON:Process'){throw 'Shared Python was not preferred'}
''',encoding='utf-8')
        self.env.update(FORGE_FIXTURE=str(self.owner),FORGE_INSTALLER=str(ROOT/'Install-or-Update.ps1'),UABS_PYTHON=sys.executable)
        result=self.run_ps(script); self.assertEqual(result.returncode,0,result.stdout+result.stderr)


    def test_manager_update_preserves_its_feature_line_without_network(self):
        manager=self.base/'pymanager.cmd'
        line=f'{sys.version_info.major}.{sys.version_info.minor}'
        inventory={'versions':[{'company':'PythonCore','tag':line+'-64','executable':sys._base_executable}]}
        manager.write_text('@echo off\n@echo '+json.dumps(inventory)+'\n',encoding='ascii')
        script=self.base/'manager-probe.ps1'
        script.write_text(r'''$ErrorActionPreference='Stop'
$Root=$env:FORGE_FIXTURE
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:FORGE_INSTALLER,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
function Get-Command { param($Name,$ErrorAction) if($Name -eq 'pymanager'){return [pscustomobject]@{Source=$env:MANAGER_FIXTURE}} }
function Invoke-Checked { param($Label,$Command,$Arguments) [IO.File]::WriteAllText($env:MANAGER_MARKER,($Arguments -join '|')) }
Update-SharedPython ([pscustomobject]@{Exe=$env:PYTHON_FIXTURE;Args=@()})
''',encoding='utf-8')
        marker=self.base/'manager-args.txt'
        self.env.update(FORGE_FIXTURE=str(self.owner),FORGE_INSTALLER=str(ROOT/'Install-or-Update.ps1'),MANAGER_FIXTURE=str(manager),MANAGER_MARKER=str(marker),PYTHON_FIXTURE=sys.executable)
        result=self.run_ps(script); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(marker.read_text(),f'install|--update|--yes|{line}-64')

    def test_manager_patch_failure_is_not_fatal(self):
        # Regression (lesson inbox, 2026-12-09): pymanager cannot replace in-use files while apps
        # run, and that failure aborted a whole Forge update that needed no new base Python.
        manager=self.base/'pymanager.cmd'
        line=f'{sys.version_info.major}.{sys.version_info.minor}'
        inventory={'versions':[{'company':'PythonCore','tag':line+'-64','executable':sys._base_executable}]}
        manager.write_text('@echo off\n@echo '+json.dumps(inventory)+'\n',encoding='ascii')
        script=self.base/'manager-fail-probe.ps1'
        script.write_text(r'''$ErrorActionPreference='Stop'
$Root=$env:FORGE_FIXTURE
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($env:FORGE_INSTALLER,[ref]$tokens,[ref]$errors)
if($errors.Count){throw ($errors|Out-String)}
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
function Get-Command { param($Name,$ErrorAction) if($Name -eq 'pymanager'){return [pscustomobject]@{Source=$env:MANAGER_FIXTURE}} }
function Invoke-Checked { param($Label,$Command,$Arguments) throw 'injected patch failure: files still in use' }
Update-SharedPython ([pscustomobject]@{Exe=$env:PYTHON_FIXTURE;Args=@()})
Write-Host 'SURVIVED'
''',encoding='utf-8')
        self.env.update(FORGE_FIXTURE=str(self.owner),FORGE_INSTALLER=str(ROOT/'Install-or-Update.ps1'),MANAGER_FIXTURE=str(manager),PYTHON_FIXTURE=sys.executable)
        result=self.run_ps(script); self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('SURVIVED',result.stdout); self.assertIn('patch update skipped',result.stdout)

    def test_update_started_from_inside_the_install_folder_moves_out_and_succeeds(self):
        # Lesson 2026-12-18 (2a17): powershell -File .\Update-Forge.ps1 with the working directory
        # inside the install folder held it open and the swap failed 'item is in use' after the download.
        nested=self.owner/'owned'
        result=subprocess.run([str(PS),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'Update-Forge.ps1'),
                               '-Root',str(self.owner),'-Archive',str(self.archive),'-ReleaseVersion','9.0.0','-Sha256',self.sha,'-SkipSetup'],
                              cwd=str(nested),env=self.env,capture_output=True,text=True,timeout=45)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Working directory moved out of the install folder',result.stdout)
        self.assertEqual((self.owner/'owner.txt').read_text(),'9.0.0')

    def test_another_process_holding_the_install_folder_fails_fast_with_the_fix(self):
        # sys.executable can be a launcher whose child holds the folder: killing the launcher returns before
        # the child is gone and the temp folder cannot be deleted. Closing stdin ends both, child first.
        holder=subprocess.Popen([sys.executable,'-c','import sys; print(1,flush=True); sys.stdin.read()'],cwd=str(self.owner/'owned'),stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.addCleanup(holder.communicate)
        holder.stdout.readline()
        result=self.update()
        self.assertNotEqual(result.returncode,0)
        self.assertIn('in use by another process',result.stderr)
        self.assertIn('change directory to a folder outside it',result.stderr)
        self.assertIn('Nothing was changed',result.stderr)
        self.assertNotIn('Cannot move item',result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertFalse(list(self.base.glob('.forge-backup-*')))
        self.assertFalse(list(self.base.glob('*.forge-probe-*')))
        self.assertFalse(list(self.base.glob('.forge-stage-*')))

    def test_a_file_held_for_seconds_does_not_leave_the_install_renamed_away(self):
        # 2026-12-25: a program that read a file in the freshly renamed folder for more than five
        # seconds made the updater give up, with the install folder still under its probe name.
        script=self.base/'back.ps1'
        script.write_text(r'''$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$ast=[Management.Automation.Language.Parser]::ParseFile($args[0],[ref]$tokens,[ref]$errors)
foreach($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)){Invoke-Expression $fn.Extent.Text}
if ($args[3]) { Move-ForgeFolderBack $args[1] $args[2] ([int]$args[3]) } else { Move-ForgeFolderBack $args[1] $args[2] }
''',encoding='utf-8')
        away=self.base/'renamed-away'; self.owner.rename(away)
        held=(away/'owner.txt').open('rb'); self.addCleanup(held.close)
        short=self.run_ps(script,str(ROOT/'Update-Forge.ps1'),str(away),str(self.owner),'1')
        self.assertNotEqual(short.returncode,0); self.assertIn('by hand',short.stderr); self.assertTrue(away.is_dir())
        release=threading.Timer(8,held.close); release.start(); self.addCleanup(release.cancel)
        result=self.run_ps(script,str(ROOT/'Update-Forge.ps1'),str(away),str(self.owner))
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Another program is reading the install folder',result.stdout)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0'); self.assertFalse(away.exists())

    def test_owner_swap_failure_restores_the_complete_previous_root(self):
        script=self.base/'fault.ps1'
        script.write_text(r'''$ErrorActionPreference='Stop'
function Move-Item {
    param($LiteralPath,$Destination,[switch]$Force)
    if ((Split-Path -Leaf $LiteralPath) -like '.forge-stage-*') { throw 'injected owner swap failure' }
    Microsoft.PowerShell.Management\Move-Item -LiteralPath $LiteralPath -Destination $Destination -Force:$Force
}
& $args[0] -Root $args[1] -Archive $args[2] -ReleaseVersion '9.0.0' -Sha256 $args[3] -SkipSetup
''',encoding='utf-8')
        result=self.run_ps(script,str(ROOT/'Update-Forge.ps1'),str(self.owner),str(self.archive),self.sha)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('injected owner swap failure',result.stderr)
        self.assertEqual((self.owner/'owner.txt').read_text(),'8.0.0')
        self.assertTrue((self.owner/'settings.toml').exists())

if __name__=='__main__': unittest.main()
