from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from _workflows import workflows_dir


class PowerShellReleaseTests(unittest.TestCase):
    def test_batch_files_never_pass_quoted_dp0_as_a_standalone_external_argument(self):
        bad = re.compile(r'"%~dp0"(?=\s|$)', re.I)
        findings = []
        for path in sorted([*ROOT.glob('*.bat'), *ROOT.glob('*.cmd')]):
            for line_number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
                stripped = line.strip()
                if bad.search(line) and not re.match(r'(?i)^(?:cd|pushd)\b', stripped):
                    findings.append(f'{path.name}:{line_number}:{line}')
        self.assertEqual(findings, [])

    def test_installer_prefers_the_shared_python_and_sets_its_root_before_reading_config(self):
        installer = (ROOT / 'Install-or-Update.ps1').read_text(encoding='utf-8-sig')
        self.assertLess(installer.index("'UABS_PYTHON:Process'"), installer.index("'existing-forge-venv'"))
        self.assertLess(installer.index("$env:SKYRIM_FORGE_ROOT = $Root"), installer.index("config-show"))

    def test_windows_ci_exercises_broken_virtualenv_repair(self):
        # Not skippable. A Forge subtree with no CI above it would mean the
        # bundle stopped running the Windows installer job, and this repair
        # path is the one that has actually shipped broken.
        workflows = workflows_dir()
        self.assertIsNotNone(workflows, 'no .github/workflows above the Forge subtree')
        workflow = (workflows / 'ci.yml').read_text(encoding='utf-8')
        self.assertIn("[IO.File]::WriteAllBytes((Join-Path $PWD '.venv/Scripts/python.exe')", workflow)
        self.assertIn('Broken virtual environment was not repaired.', workflow)


if __name__ == '__main__':
    unittest.main()
