"""Every file the agent docs name must be in the archive that delivers it.

A skill that points at `references/venv-repair.md`, a README that tells a user to run
`Install-or-Update.ps1`, or an AGENTS.md that names `skyrim_forge/native_helper.py` is only
true if the built archive carries the file. The archives are built here, not inferred from the
inventory rules, so a rule change that drops a named file fails this test.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import forge_build_backend  # noqa: E402
from scripts import build_release_archive  # noqa: E402
from skyrim_forge.delivery import source_files  # noqa: E402

# The archives are built from the tracked source set. A file the repository ignores is runtime state
# (INSTALLATION.json is written by the installer, and CI's Windows installer job installs in place),
# not a release file, so it does not count as named. An untracked file that is NOT ignored still
# counts, so a doc naming a file nobody committed fails here instead of shipping a dangling name.
SOURCE = {path.relative_to(ROOT.resolve()).as_posix() for path in source_files(ROOT)}


def ignored(relative: str) -> bool:
    if relative in SOURCE:
        return False
    if not (ROOT / ".git").exists():
        return True  # a source archive: its manifest is the whole source set
    return subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "--", relative],
                          capture_output=True).returncode == 0

SKILL = "integrations/skyrim-pack/skills/skyrim-forge/SKILL.md"
DOCS = ("AGENTS.md", "README.md", "CLAUDE.md", SKILL)
NAMED = re.compile(r"`@?([A-Za-z0-9_./ -]+\.(?:md|py|ps1|bat|cmd|json|toml|txt|png))`|\]\(([^)#\s:]+)\)|^@(\S+)$", re.M)
# Repository records and release evidence: named so a maintainer finds them, shipped in the
# source distribution and as release assets, never inside the runnable product.
# The run reports are release assets of their own (beside the ZIP), so neither archive carries them.
RELEASE_ASSETS = {"BUILD-RECEIPT.json", "SBOM.spdx.json", "VALIDATION.json"}
REPOSITORY_ONLY = {"CHANGELOG.md", "STATE.md", "PLAN.md", "DECISIONS.md", "RELEASING.md", "RELEASE-LOG.md"} | RELEASE_ASSETS


def named_files(doc: str) -> set[str]:
    """Repository-relative source files a document names (skill-relative first)."""
    base = (ROOT / doc).parent
    names = set()
    for match in NAMED.finditer((ROOT / doc).read_text(encoding="utf-8")):
        token = next(group for group in match.groups() if group).strip().lstrip("./")
        for candidate in (base / token, ROOT / token):
            if candidate.is_file():
                relative = candidate.resolve().relative_to(ROOT.resolve()).as_posix()
                if not ignored(relative):
                    names.add(relative)
                    break
    return names


class ReleaseInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        out = Path(cls._tmp.name)
        version = build_release_archive.VERSION
        build_release_archive.build(out / "product.zip")
        prefix = f"Skyrim-Forge-{version}/"
        with zipfile.ZipFile(out / "product.zip") as archive:
            cls.product = {name[len(prefix):] for name in archive.namelist()}
        with zipfile.ZipFile(out / forge_build_backend.build_wheel(str(out))) as archive:
            cls.wheel = set(archive.namelist())
        with tarfile.open(out / forge_build_backend.build_sdist(str(out))) as archive:
            cls.sdist = {name.split("/", 1)[1] for name in archive.getnames() if "/" in name}

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_the_docs_name_files_at_all(self) -> None:
        # Guards the extractor: an empty set would pass every other test vacuously.
        self.assertIn("skyrim_forge/native_helper.py", named_files("AGENTS.md"))
        self.assertIn("integrations/skyrim-pack/skills/skyrim-forge/references/venv-repair.md", named_files(SKILL))
        self.assertIn("AGENTS.md", named_files("CLAUDE.md"))
        for name in RELEASE_ASSETS:
            self.assertTrue((ROOT / name).is_file(), name)

    def test_installer_written_runtime_files_are_not_release_files(self) -> None:
        # The skill names the installer's marker; an installed-in-place checkout has it on disk.
        self.assertIn("`INSTALLATION.json`", (ROOT / SKILL).read_text(encoding="utf-8"))
        self.assertNotIn("INSTALLATION.json", SOURCE)
        self.assertTrue(ignored("INSTALLATION.json"))
        self.assertNotIn("INSTALLATION.json", named_files(SKILL))
        self.assertFalse(ignored("AGENTS.md"))

    def test_every_named_file_is_in_the_source_distribution(self) -> None:
        missing = sorted(f"{doc}: {name}" for doc in DOCS for name in named_files(doc)
                         if name not in self.sdist and name not in RELEASE_ASSETS)
        self.assertEqual(missing, [])

    def test_every_named_runtime_file_is_in_the_product_archive(self) -> None:
        from skyrim_forge.delivery import is_product_file
        missing = []
        for doc in DOCS:
            for name in named_files(doc):
                if name in REPOSITORY_ONLY or name.startswith(("tests/", "scripts/")) and not is_product_file(name):
                    continue
                if name not in self.product:
                    missing.append(f"{doc}: {name}")
        self.assertEqual(sorted(missing), [])
        for doc in DOCS:
            self.assertIn(doc, self.product)

    def test_named_package_modules_are_in_the_wheel(self) -> None:
        missing = sorted(name for doc in DOCS for name in named_files(doc)
                         if name.startswith("skyrim_forge/") and name not in self.wheel)
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
