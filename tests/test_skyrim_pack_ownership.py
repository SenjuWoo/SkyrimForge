"""Real Windows filesystem regressions for independent, preserving Skyrim skill installs."""
from __future__ import annotations
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'


@unittest.skipUnless(os.name == 'nt', 'Windows provider integration')
class SkillOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'Forge source'
        self.root.mkdir()
        for name in ('Install-Skyrim-Pack.ps1', 'Install-Forge-Skill.ps1'):
            shutil.copy2(ROOT / name, self.root / name)
        (self.root / 'scripts').mkdir()
        helper = ROOT / 'scripts/Provider-Skills.ps1'
        if helper.exists():
            shutil.copy2(helper, self.root / 'scripts/Provider-Skills.ps1')
            # Provider-Skills.ps1 dot-sources the shared MSIX AppData guard beside it.
            shutil.copy2(ROOT / 'scripts/Forge-AppData.ps1', self.root / 'scripts/Forge-AppData.ps1')
        self.source = self.root / 'integrations/skyrim-pack/skills/skyrim-forge'
        self.source.mkdir(parents=True)
        (self.source / 'SKILL.md').write_text('---\nname: skyrim-forge\ndescription: fixture\n---\nversion one\n', encoding='utf-8')
        legacy = self.root / 'integrations/skyrim-forge'
        legacy.mkdir()
        shutil.copy2(self.source / 'SKILL.md', legacy / 'SKILL.md')
        (self.root / 'INSTALLATION.json').write_text(json.dumps({'root': str(self.root), 'python': sys.executable}), encoding='utf-8')
        self.user, self.local, self.claude = (self.base / name for name in ('user', 'local', 'claude'))
        self.env = os.environ.copy()
        # houseCARL's skills come from its install; point at an empty one unless a test builds it.
        self.housecarl = self.base / 'houseCARL'
        self.env.update(USERPROFILE=str(self.user), LOCALAPPDATA=str(self.local), CLAUDE_CONFIG_DIR=str(self.claude),
                        SKYRIM_FORGE_HOUSECARL_ROOT=str(self.housecarl))
        self.target = self.claude / 'skills/skyrim-forge'

    def run_install(self, provider='Claude', script='Install-Skyrim-Pack.ps1', harness=None, extra=()):
        path = self.root / script
        if harness:
            path = self.base / 'fault.ps1'
            path.write_text(harness + '\n& $args[0] -Provider $args[1]\n', encoding='utf-8-sig')
            args = [str(self.root / script), provider]
        else:
            args = ['-Provider', provider, *extra]
        return subprocess.run([str(PS), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(path), *args], env=self.env,
                              capture_output=True, text=True, timeout=60)

    def good(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fresh_codex_uses_agents_even_with_custom_codex_home(self):
        self.env['CODEX_HOME'] = str(self.base / 'codex-config')
        self.good(self.run_install('Codex'))
        self.assertTrue((self.user / '.agents/skills/skyrim-forge/SKILL.md').is_file())
        self.assertFalse((self.base / 'codex-config/skills').exists())
        self.good(self.run_install('Codex', 'Install-Forge-Skill.ps1'))
        self.assertFalse((self.user / '.codex/skills').exists())

    def test_unknown_personal_skill_is_preserved(self):
        self.target.mkdir(parents=True)
        personal = b'---\nname: skyrim-forge\n---\nmy personal instructions\n'
        (self.target / 'SKILL.md').write_bytes(personal)
        result = self.run_install()
        self.good(result)
        self.assertEqual((self.target / 'SKILL.md').read_bytes(), personal)
        self.assertIn('preserv', result.stdout.lower())

    def test_edited_owned_skill_is_never_replaced(self):
        self.good(self.run_install())
        path = self.target / 'SKILL.md'
        path.write_bytes(path.read_bytes() + b'personal edit\n')
        personal = path.read_bytes()
        (self.target / 'personal.txt').write_text('keep', encoding='utf-8')
        (self.source / 'SKILL.md').write_text('new upstream version\n', encoding='utf-8')
        self.good(self.run_install())
        self.good(self.run_install(script='Install-Forge-Skill.ps1'))
        self.assertEqual(path.read_bytes(), personal)
        self.assertTrue((self.target / 'personal.txt').is_file())

    def test_replace_edited_replaces_and_keeps_a_backup(self):
        self.target.mkdir(parents=True)
        personal = b'---\nname: skyrim-forge\n---\nstale copy from another installer\n'
        (self.target / 'SKILL.md').write_bytes(personal)
        self.good(self.run_install())
        self.assertEqual((self.target / 'SKILL.md').read_bytes(), personal)
        self.good(self.run_install(extra=['-ReplaceEdited']))
        self.assertEqual((self.target / 'SKILL.md').read_bytes(), (self.source / 'SKILL.md').read_bytes())
        backups = [p for p in self.base.rglob('SKILL.md') if 'backup-' in str(p) and p.read_bytes() == personal]
        self.assertTrue(backups, 'the replaced copy was not kept')
        self.good(self.run_install(extra=['-Check']))

    def test_owned_upgrade_keeps_recoverable_backup_outside_index(self):
        self.good(self.run_install())
        old = (self.target / 'SKILL.md').read_bytes()
        (self.source / 'SKILL.md').write_bytes(old + b'upstream update\n')
        self.good(self.run_install())
        self.assertEqual((self.target / 'SKILL.md').read_bytes(), old + b'upstream update\n')
        backups = [p for p in self.base.rglob('SKILL.md') if 'backup-' in str(p) and p.read_bytes() == old]
        self.assertTrue(backups, 'last-known-good payload was discarded')
        self.assertTrue(all(self.claude / 'skills' not in p.parents for p in backups))

    def test_repeated_upgrades_keep_one_backup_per_skill(self):
        # Lesson 2026-12-15: every successful sync left one more backup-<skill>-<guid> behind
        # (44 in one Hermes profile). A committed sync now keeps only the newest per skill.
        self.good(self.run_install())
        work = self.claude / '.skyrim-forge-skill-work'
        foreign = work / 'backup-notes'  # not an installer-written name: never touched
        foreign.mkdir(parents=True)
        for round_ in range(3):
            (self.source / 'SKILL.md').write_text(f'---\nname: skyrim-forge\ndescription: fixture\n---\nversion {round_ + 2}\n', encoding='utf-8')
            self.good(self.run_install())
        backups = sorted(p.name for p in work.iterdir() if p.name.startswith('backup-skyrim-forge-'))
        self.assertEqual(len(backups), 1, backups)
        self.assertEqual((work / backups[0] / 'SKILL.md').read_text(encoding='utf-8'), '---\nname: skyrim-forge\ndescription: fixture\n---\nversion 3\n')
        self.assertTrue(foreign.is_dir())

    def test_active_hermes_profile_resolves_real_home(self):
        home = self.base / 'hermes'
        profile = home / 'profiles/code'
        profile.mkdir(parents=True)
        config = home / 'config.yaml'
        config.write_bytes(b'model:\n  default: personal-model\n')
        self.env['HERMES_HOME'] = str(profile)
        self.good(self.run_install('Hermes'))
        self.assertTrue((home / 'skills/skyrim-forge/SKILL.md').is_file())
        self.assertFalse((profile / 'skills').exists())
        self.assertEqual(config.read_bytes(), b'model:\n  default: personal-model\n')

    def test_antigravity_home_matches_general_bundle(self):
        self.env['ANTIGRAVITY_HOME'] = str(self.base / 'ag-correct')
        self.env['ANTIGRAVITY_CONFIG_DIR'] = str(self.base / 'ag-legacy')
        self.good(self.run_install('Antigravity'))
        self.assertTrue((self.base / 'ag-correct/skills/skyrim-forge/SKILL.md').is_file())
        self.assertFalse((self.base / 'ag-legacy').exists())

    def test_failed_swap_restores_previous_payload(self):
        self.good(self.run_install())
        old = (self.target / 'SKILL.md').read_bytes()
        (self.source / 'SKILL.md').write_bytes(old + b'upstream update\n')
        harness = r'''
function Move-Item {
    param($LiteralPath, $Destination, [switch]$Force)
    if ($LiteralPath -like '*stage-*' -and (Split-Path -Leaf $Destination) -eq 'skyrim-forge') { throw 'injected swap failure' }
    Microsoft.PowerShell.Management\Move-Item -LiteralPath $LiteralPath -Destination $Destination -Force:$Force
}
'''
        result = self.run_install(harness=harness)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('injected swap failure', result.stderr)
        self.assertEqual((self.target / 'SKILL.md').read_bytes(), old)

    def test_failed_restore_retains_the_only_backup(self):
        self.good(self.run_install())
        old = (self.target / 'SKILL.md').read_bytes()
        (self.source / 'SKILL.md').write_bytes(old + b'upstream update\n')
        harness = r'''
function Move-Item {
    param($LiteralPath, $Destination, [switch]$Force)
    if ($LiteralPath -like '*stage-*' -or $LiteralPath -like '*backup-*') { throw 'injected write and restore failure' }
    Microsoft.PowerShell.Management\Move-Item -LiteralPath $LiteralPath -Destination $Destination -Force:$Force
}
'''
        result = self.run_install(harness=harness)
        self.assertNotEqual(result.returncode, 0)
        backups = [p for p in self.base.rglob('SKILL.md') if 'backup-' in str(p) and p.read_bytes() == old]
        self.assertTrue(backups, result.stdout + result.stderr)


    def prepare_old_tooling(self, owned=True):
        old=self.source.parent/'ai-tooling-stack'; old.mkdir()
        (old/'SKILL.md').write_text('old Forge tooling index\n', encoding='utf-8')
        if owned: self.good(self.run_install())
        else:
            target=self.claude/'skills/ai-tooling-stack'; target.mkdir(parents=True)
            shutil.copy2(old/'SKILL.md',target/'SKILL.md')
        old.rename(old.with_name('skyrim-tooling-stack'))
        return self.claude/'skills/ai-tooling-stack'

    def test_old_forge_tooling_name_migrates_with_own_digest_proof(self):
        target=self.prepare_old_tooling()
        old=(target/'SKILL.md').read_bytes()
        self.good(self.run_install())
        self.assertFalse(target.exists())
        self.assertTrue((self.claude/'skills/skyrim-tooling-stack/SKILL.md').is_file())
        backups=[p for p in self.base.rglob('SKILL.md') if 'backup-ai-tooling-stack-' in str(p)]
        self.assertTrue(backups)
        self.assertEqual(backups[0].read_bytes(),old)
        self.assertTrue(all(self.claude/'skills' not in p.parents for p in backups))

    def test_edited_old_tooling_name_is_preserved(self):
        target=self.prepare_old_tooling()
        (target/'SKILL.md').write_text('personal changes\n',encoding='utf-8')
        first=self.run_install()
        self.good(first)
        self.assertIn('Edited or unowned legacy skill preserved',first.stdout+first.stderr)
        self.assertEqual((target/'SKILL.md').read_text(),'personal changes\n')
        # Said once: from then on the folder is no longer in Forge's ledger, so later runs pass it over.
        again=self.run_install()
        self.good(again)
        self.assertNotIn('ai-tooling-stack',again.stdout+again.stderr)
        self.assertEqual((target/'SKILL.md').read_text(),'personal changes\n')

    def test_the_bundles_current_tooling_skill_is_passed_over_silently(self):
        # The name belongs to the Starter Bundle now; every run used to warn about its current skill.
        target=self.prepare_old_tooling(owned=False)
        before=(target/'SKILL.md').read_bytes()
        self.good(self.run_install())
        ledger=next((self.local/'Skyrim-Forge/managed-skills').glob('claude-*.json'))
        doc=json.loads(ledger.read_text(encoding='utf-8'))
        doc['preserved']=[{'name':'ai-tooling-stack','digest':'A'*64}]  # as earlier versions recorded it
        ledger.write_text(json.dumps(doc),encoding='utf-8')
        result=self.run_install()
        self.good(result)
        self.assertNotIn('ai-tooling-stack',result.stdout+result.stderr)
        self.assertEqual((target/'SKILL.md').read_bytes(),before)
        self.assertNotIn('ai-tooling-stack',ledger.read_text(encoding='utf-8'))

    def test_migration_rolls_back_if_ledger_commit_fails(self):
        target=self.prepare_old_tooling()
        old=(target/'SKILL.md').read_bytes()
        harness=r'''
function Move-Item {
    param($LiteralPath,$Destination,[switch]$Force)
    Microsoft.PowerShell.Management\Move-Item -LiteralPath $LiteralPath -Destination $Destination -Force:$Force
    if ((Split-Path -Leaf $LiteralPath) -eq 'ai-tooling-stack') {
        $ledger=Get-ChildItem -LiteralPath (Join-Path $env:LOCALAPPDATA 'Skyrim-Forge\managed-skills') -Filter '*.json' | Select-Object -First 1
        $global:blockedLedger=[IO.File]::Open($ledger.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    }
}
'''
        result=self.run_install(harness=harness)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual((target/'SKILL.md').read_bytes(),old)
        self.assertFalse((self.claude/'skills/skyrim-tooling-stack').exists())

    def housecarl_skill(self, name, text):
        folder = self.housecarl / 'skills' / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'SKILL.md').write_text(text, encoding='utf-8')
        return self.claude / 'skills' / name

    def old_forge_copy(self, name='kid-authoring'):
        """Install the copy Forge shipped before 6.15.0, then drop it from the pack."""
        old = self.source.parent / name
        old.mkdir()
        (old / 'SKILL.md').write_text('Forge copy of a houseCARL 1.x skill\n', encoding='utf-8')
        self.good(self.run_install())
        shutil.rmtree(old)
        return self.claude / 'skills' / name

    def test_housecarl_skills_come_from_the_installed_release(self):
        target = self.housecarl_skill('kid-authoring', 'houseCARL 2.2.1 skill\n')
        result = self.run_install()
        self.good(result)
        self.assertEqual((target / 'SKILL.md').read_text(encoding='utf-8'), 'houseCARL 2.2.1 skill\n')
        (self.housecarl / 'skills/kid-authoring/SKILL.md').write_text('houseCARL 2.3.0 skill\n', encoding='utf-8')
        self.good(self.run_install())
        self.assertEqual((target / 'SKILL.md').read_text(encoding='utf-8'), 'houseCARL 2.3.0 skill\n')
        check = subprocess.run([str(PS), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(self.root / 'Install-Skyrim-Pack.ps1'),
                                '-Provider', 'Claude', '-Check'], env=self.env, capture_output=True, text=True, timeout=60)
        self.good(check)

    def test_old_forge_copy_is_replaced_by_the_housecarl_skill(self):
        target = self.old_forge_copy()
        self.housecarl_skill('kid-authoring', 'houseCARL 2.2.1 skill\n')
        self.good(self.run_install())
        self.assertEqual((target / 'SKILL.md').read_text(encoding='utf-8'), 'houseCARL 2.2.1 skill\n')

    def test_old_forge_copy_is_retired_when_housecarl_is_absent(self):
        target = self.old_forge_copy()
        result = self.run_install()
        self.good(result)
        self.assertFalse(target.exists(), result.stdout)
        backups = [p for p in self.base.rglob('SKILL.md') if 'backup-kid-authoring-' in str(p)]
        self.assertTrue(backups)
        self.assertTrue(all(self.claude / 'skills' not in p.parents for p in backups))
        self.assertIn('houseCARL skills not installed', result.stdout)

    def test_edited_old_forge_copy_is_preserved(self):
        target = self.old_forge_copy()
        (target / 'SKILL.md').write_text('personal changes\n', encoding='utf-8')
        self.housecarl_skill('kid-authoring', 'houseCARL 2.2.1 skill\n')
        self.good(self.run_install())
        self.assertEqual((target / 'SKILL.md').read_text(encoding='utf-8'), 'personal changes\n')

    def test_housecarl_folder_never_replaces_a_pack_skill(self):
        self.housecarl_skill('skyrim-forge', 'not the Forge skill\n')
        self.housecarl_skill('kid-authoring', 'houseCARL 2.2.1 skill\n')
        self.good(self.run_install())
        self.assertIn('version one', (self.target / 'SKILL.md').read_text(encoding='utf-8'))
        self.assertTrue((self.claude / 'skills/kid-authoring/SKILL.md').is_file())

    def test_claude_housecarl_plugin_skills_are_not_copied_twice(self):
        # houseCARL's own Claude install lists its skills as housecarl:<name>.
        target = self.housecarl_skill('kid-authoring', 'houseCARL 2.2.3 skill\n')
        self.housecarl_skill('spid-authoring', 'houseCARL 2.2.3 skill\n')
        self.good(self.run_install())
        self.assertTrue((target / 'SKILL.md').is_file())
        nested = self.claude / 'skills/housecarl/skills/kid-authoring'
        nested.mkdir(parents=True)
        (nested / 'SKILL.md').write_text('houseCARL 2.2.3 skill\n', encoding='utf-8')
        result = self.run_install()
        self.good(result)
        self.assertFalse(target.exists(), result.stdout)
        self.assertTrue((self.claude / 'skills/spid-authoring/SKILL.md').is_file())
        self.assertIn("houseCARL's own plugin provides 1 skill", result.stdout)
        self.good(self.run_install())
        self.assertFalse(target.exists())
        # Codex has no plugin namespace: it keeps the top-level copies.
        self.good(self.run_install('Codex'))
        self.assertTrue((self.user / '.agents/skills/kid-authoring/SKILL.md').is_file())

    def test_edited_forge_copy_beside_the_claude_plugin_is_retired_recoverably(self):
        # Lesson 2026-12-18 (7065): Claude listed spid-authoring twice, the old top-level Forge copy
        # (its validator edited later) and housecarl:spid-authoring. houseCARL's plugin owns the name.
        import hashlib
        shipped = b'Forge 6.0.1 spid-authoring\n'
        digests = self.root / 'integrations/skyrim-pack/former-skill-digests.json'
        digests.write_text(json.dumps({'schema': 1, 'skills': {'spid-authoring': [hashlib.sha256(shipped).hexdigest()]}}), encoding='utf-8')
        old = self.claude / 'skills/spid-authoring'
        (old / 'scripts').mkdir(parents=True)
        (old / 'SKILL.md').write_bytes(shipped)
        (old / 'scripts/validate_spid.py').write_text('# edited later\n', encoding='utf-8')
        mine = self.claude / 'skills/kid-authoring'
        mine.mkdir(parents=True)
        (mine / 'SKILL.md').write_text('my own kid notes\n', encoding='utf-8')
        for name in ('spid-authoring', 'kid-authoring'):
            self.housecarl_skill(name, 'houseCARL 2.2.3 skill\n')
            nested = self.claude / 'skills/housecarl/skills' / name
            nested.mkdir(parents=True)
            (nested / 'SKILL.md').write_text('houseCARL 2.2.3 skill\n', encoding='utf-8')
        result = self.run_install()
        self.good(result)
        self.assertFalse(old.exists(), result.stdout)
        self.assertIn('Retired duplicate spid-authoring', result.stdout)
        retired = list((self.claude / '.skyrim-forge-skill-work').glob('retired-spid-authoring-*'))
        self.assertEqual(len(retired), 1)
        self.assertEqual((retired[0] / 'scripts/validate_spid.py').read_text(encoding='utf-8'), '# edited later\n')
        # A copy Forge never shipped is the user's: it stays (doctor names it).
        self.assertEqual((mine / 'SKILL.md').read_text(encoding='utf-8'), 'my own kid notes\n')
        ledger = json.loads(next((self.local / 'Skyrim-Forge/managed-skills').glob('claude-*.json')).read_text(encoding='utf-8'))
        self.assertNotIn('spid-authoring', [row['name'] for row in ledger['skills'] + ledger['preserved']])
        self.good(self.run_install())
        self.assertEqual(len(list((self.claude / '.skyrim-forge-skill-work').glob('retired-spid-authoring-*'))), 1)

    def test_single_skill_install_leaves_housecarl_skills_alone(self):
        self.housecarl_skill('kid-authoring', 'houseCARL 2.2.1 skill\n')
        self.good(self.run_install(script='Install-Forge-Skill.ps1'))
        self.assertFalse((self.claude / 'skills/kid-authoring').exists())


if __name__ == '__main__':
    unittest.main()
