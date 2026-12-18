"""Papyrus calls the compiler accepts (the parameter is typed Form) but the game refuses at run time."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from skyrim_forge.frameworks import lint_paths


SOURCE = """ScriptName MyModPlayerAlias Extends ReferenceAlias
{ AddInventoryEventFilter(Self) in a doc comment is not code }
Quest Property RelayQuest Auto
FormList Property WatchedItems Auto
MiscObject Property Gold001 Auto

Event OnInit()
    AddInventoryEventFilter(GetOwningQuest())
    AddInventoryEventFilter( Self )
    RemoveInventoryEventFilter(RelayQuest)
    AddInventoryEventFilter(WatchedItems)
    AddInventoryEventFilter(Gold001) ; AddInventoryEventFilter(Game.GetPlayer()) in a comment
    AddInventoryEventFilter(GetReference().GetBaseObject())
EndEvent
"""


class PapyrusLintTests(unittest.TestCase):
    def test_inventory_filter_with_a_reference_alias_or_quest_is_an_error(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "Scripts" / "Source" / "MyModPlayerAlias.psc"
            path.parent.mkdir(parents=True)
            path.write_text(SOURCE, encoding="utf-8")
            report = lint_paths([Path(td)])
            self.assertEqual(report["result"], "FAIL", report)
            self.assertEqual(report["files_scanned"], 1)
            issues = report["reports"][0]["issues"]
            self.assertEqual([issue["line"] for issue in issues], [8, 9, 10], issues)
            self.assertIn("GetOwningQuest() is a reference, alias or quest", issues[0]["message"])
            self.assertIn("RelayQuest is a Quest", issues[2]["message"])
            self.assertIn("is not a valid inventory item or form list", issues[0]["message"])

    def test_clean_script_passes(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "Clean.psc"
            path.write_text("ScriptName Clean Extends ObjectReference\nFormList Property Items Auto\n"
                            "Event OnInit()\n    AddInventoryEventFilter(Items)\nEndEvent\n", encoding="utf-8")
            report = lint_paths([path])
            self.assertEqual((report["result"], report["errors"], report["reports"]), ("PASS", 0, []))


if __name__ == "__main__":
    unittest.main()
