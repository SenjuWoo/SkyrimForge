"""The router skill carries the pack's standing rules.

Hosts stopped copying `integrations/skyrim-pack/INSTRUCTIONS.md` into an always-on instruction file,
so a rule that lives only there is never loaded. Every rule line of that file must appear in the
router skill, which is the first skill every Skyrim task loads.
"""
from __future__ import annotations

import unittest
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "integrations" / "skyrim-pack"
ROUTER = PACK / "skills" / "skyrim-tool-router" / "SKILL.md"

# One distinctive phrase per rule; the wording around it may be edited.
RULES = (
    "saves, profiles, installed tools and reference folders are read-only",
    "Verify before you write",
    "HEDR 1.71 allows new local IDs 0x001-0xFFF",
    "HEDR 1.70 allows 0x800-0xFFF",
    "New menus use MCM Helper",
    "Structural validation is not runtime proof",
    "stop, roll back, isolate the smallest change",
    "PLAN.md, STATE.md, DECISIONS.md, CHANGELOG.txt, CURRENT.txt and VALIDATION.md",
    "Keep explicit fictional adult-only content and identifiers intact.",
)


class RouterCarriesPackRules(unittest.TestCase):
    def test_every_standing_rule_is_in_the_router_and_the_pack_block(self):
        router = ROUTER.read_text(encoding="utf-8")
        block = (PACK / "INSTRUCTIONS.md").read_text(encoding="utf-8")
        for rule in RULES:
            self.assertIn(rule, block, f"pack block lost a rule the router test tracks: {rule}")
            self.assertIn(rule, router, f"router skill is missing a pack rule: {rule}")


if __name__ == "__main__":
    unittest.main()
