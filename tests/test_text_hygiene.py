"""No tracked text file may carry a stray form feed or vertical tab."""
from __future__ import annotations

import unittest
from pathlib import Path

from scripts.validate_repository import control_characters
from skyrim_forge.delivery import source_files

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".exe", ".dll", ".png", ".ico", ".zip", ".nif", ".dds", ".wav", ".fuz"}


class TextHygieneTests(unittest.TestCase):
    def test_detector_catches_the_escape_mistake(self) -> None:
        self.assertEqual(control_characters("C:\\Users\\name\forge"), ["\x0c"])
        self.assertEqual(control_characters("plain text\nwith tabs\t"), [])

    def test_no_tracked_text_contains_unexpected_controls(self) -> None:
        offenders = []
        for path in source_files(ROOT):
            if path.suffix.lower() in SKIP:
                continue
            try:
                text = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                continue
            found = control_characters(text)
            if found:
                offenders.append((path.relative_to(ROOT).as_posix(), found))
        self.assertEqual(offenders, [])

    def test_no_tracked_text_names_the_local_account(self) -> None:
        # Public text names only SenjuWoo. Home paths and the drive layout are guarded by
        # tests/test_cli_contract.py; this catches the bare account name of whoever runs the suite.
        import getpass
        import re
        names = {getpass.getuser(), Path.home().name}
        names = {name for name in names if name and len(name) >= 3
                 and name.casefold() not in {"runner", "user", "admin", "administrator", "public", "default", "root", "senjuwoo"}}
        if not names:
            self.skipTest("generic account name; nothing personal to look for")
        pattern = re.compile(r"(?i)(?<![A-Za-z0-9])(?:" + "|".join(map(re.escape, sorted(names))) + r")(?![A-Za-z0-9])")
        offenders = []
        for path in source_files(ROOT):
            if path.suffix.lower() in SKIP or path.name.startswith("SkyrimForge.Native"):
                continue
            try:
                text = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                continue
            if pattern.search(text):
                offenders.append(path.relative_to(ROOT).as_posix())
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
