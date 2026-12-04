"""The Nexus "Add changelog" box draws a bullet per line: an entry is one whole change per line."""
import unittest

from skyrim_forge.errors import ValidationError
from skyrim_forge.nexus import nexus_changelog_entry

TEXT = """My Mod
======

3.4.0
-----
Fixed
  - Animals no longer carry goat hides. Three hunter rules
    matched anything with `hunter` in its name. 14 rules in all.
  - Delphine walks back to **Riverwood**.

Added
  - Installer page "Routine Set":
      Complete              everything (default).
      Daily Life only       town life and the wilds.
    Each set installs the same file.
  - Options:
      - one
      - two

Notes
  - No plugin changed.

3.3.0
-----
Fixed
  - Old fix.
"""

MARKDOWN = """# Changelog

## [2.0.0] - 2026-01-02

### Changed
- First change
  wrapped here.

* Second change.

## 1.9.0
- Older.
"""

PARAGRAPHS = """1.2.0
Fixed
Wolves no longer carry
goat hides.

Delphine walks back.

Added
An installer page.
"""


class NexusChangelogEntry(unittest.TestCase):
    def test_newest_version_is_one_change_per_line(self):
        value = nexus_changelog_entry(TEXT)
        self.assertEqual(value["version"], "3.4.0")
        self.assertEqual(value["lines"], [
            "Fixed: Animals no longer carry goat hides. Three hunter rules matched anything with hunter in its name. 14 rules in all.",
            "Fixed: Delphine walks back to Riverwood.",
            'Added: Installer page "Routine Set": Complete everything (default). Daily Life only town life and the wilds. Each set installs the same file.',
            "Added: Options: one; two",
            "Notes: No plugin changed.",
        ])
        self.assertEqual(value["entry"], "\n".join(value["lines"]))
        for line in value["lines"]:
            self.assertTrue(line.strip() and not line.startswith(("-", "*", " ")))

    def test_named_version_and_markdown(self):
        self.assertEqual(nexus_changelog_entry(TEXT, "v3.3.0")["lines"], ["Fixed: Old fix."])
        value = nexus_changelog_entry(MARKDOWN)
        self.assertEqual(value["version"], "2.0.0")
        self.assertEqual(value["lines"], ["Changed: First change wrapped here.", "Changed: Second change."])
        self.assertEqual(nexus_changelog_entry(MARKDOWN, "1.9.0")["lines"], ["Older."])

    def test_paragraphs_without_bullets(self):
        self.assertEqual(nexus_changelog_entry(PARAGRAPHS)["lines"], [
            "Fixed: Wolves no longer carry goat hides.", "Fixed: Delphine walks back.", "Added: An installer page.",
        ])

    def test_group_names_outside_the_usual_list(self):
        text = "## [v1.2.0]\n\nBug fixes\n- One.\n- Two.\n\n**Features**\n- Three.\n\n---\nThanks for reading.\n"
        value = nexus_changelog_entry(text)
        self.assertEqual(value["version"], "1.2.0")
        self.assertEqual(value["lines"], ["Bug fixes: One.", "Bug fixes: Two.", "Features: Three."])

    def test_wrapped_line_starting_with_a_version_is_not_a_heading(self):
        text = "2.0.0\n-----\n- Needs game\n  1.6.1130 (or newer)\n  to load.\n\n1.0.0\n-----\n- First.\n"
        value = nexus_changelog_entry(text)
        self.assertEqual(value["lines"], ["Needs game 1.6.1130 (or newer) to load."])
        self.assertEqual(nexus_changelog_entry(text, "1.0.0")["lines"], ["First."])

    def test_missing_version_and_empty_file_are_named_failures(self):
        with self.assertRaises(ValidationError) as caught:
            nexus_changelog_entry(TEXT, "9.9.9")
        self.assertIn("3.4.0", str(caught.exception))
        with self.assertRaises(ValidationError):
            nexus_changelog_entry("no versions here\n")


if __name__ == "__main__":
    unittest.main()
