"""Goal routing on requests people really type, and config files a current framework version will not load."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from skyrim_forge import check, facts, framework_builder, frameworks
from skyrim_forge.cli import subcommands

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "integrations" / "skyrim-pack"


class PlanTests(unittest.TestCase):
    def test_everyday_requests_reach_the_right_first_route(self):
        cases = {
            "game crashes on load after 5 armor mods": "triage a crash",
            "publish my mod to nexus with a changelog": "publish a mod",
            "rebalance all vanilla weapons without an esp": "change existing records at runtime",
            "why does my dialogue not show up": "write dialogue",
            "my SPID ini does nothing": "find out why a distribution config",
            "make a new armor set with physics": "build a new plugin",
            "add a hook that changes jump height": "write an SKSE native plugin",
            "I need a voice line with lip sync": "make a voice line",
        }
        for goal, expected in cases.items():
            with self.subTest(goal=goal):
                routes = facts.plan(goal, set(subcommands()))["routes"]
                self.assertTrue(routes and routes[0]["goal"].startswith(expected), [row["goal"] for row in routes])

    def test_a_two_part_request_keeps_both_parts_and_the_fact_it_needs(self):
        result = facts.plan("write a KID ini that tags all bows and package it as fomod", set(subcommands()))
        goals = " | ".join(row["goal"] for row in result["routes"])
        self.assertIn("FOMOD", goals)
        self.assertIn("KID", goals)
        self.assertIn("KeywordItemDistributor", json.dumps(result))

    def test_every_route_names_real_commands_and_skills(self):
        pack = json.loads((PACK / "PACK.json").read_text(encoding="utf-8"))
        known = {path.parent.name for path in (PACK / "skills").glob("*/SKILL.md")} | set(pack["housecarl"]["skills"]["names"])
        for route in facts.load_facts()["routes"]:
            self.assertEqual([], [name for name in route["commands"] if name not in subcommands()], route["goal"])
            self.assertEqual([], [name for name in route["skills"] if name not in known], route["goal"])


class PlacementTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.mod = Path(folder.name) / "Mod"

    def put(self, relative: str, text: str = "Keyword = K|Weapon\n") -> None:
        path = self.mod / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def build(self, plan: dict) -> dict:
        source = self.mod.parent / "plan.json"
        source.write_text(json.dumps(plan), encoding="utf-8")
        return framework_builder.build(source, self.mod, self.mod.parent, approved=True)

    def rows(self) -> list[dict]:
        return frameworks.lint_paths([self.mod])["placement"]

    def test_a_config_only_an_old_version_loads_is_reported_once_per_framework(self):
        self.put("A_KID.ini"); self.put("B_KID.ini"); self.put("KeywordItemDistributor/sub/C_KID.ini")
        self.put("KeywordItemDistributor/Good_KID.ini")
        self.assertEqual([("KID", 3)], [(row["framework"], row["files"]) for row in self.rows()])
        self.assertIn("KeywordItemDistributor", json.dumps(check.check(self.mod)))

    def test_shipping_both_copies_is_quiet(self):
        self.put("A_KID.ini"); self.put("KeywordItemDistributor/A_KID.ini")
        self.put("X_DISTR.ini", "Spell = 0x800~A.esp|ActorTypeNPC\n")
        self.assertEqual([], self.rows())

    def test_the_builder_writes_where_each_version_reads(self):
        examples = {"kid": ("kid-5.0", "KeywordItemDistributor", "kid-4.0.6"), "bos": ("bos-4.0", "BaseObjectSwapper", "bos-3.4.1")}
        for name, (current, folder, older) in examples.items():
            plan = json.loads((ROOT / "examples" / f"framework-{name}.example.json").read_text(encoding="utf-8"))
            for profile, parent in ((current, self.mod / folder), (older, self.mod)):
                with self.subTest(profile=profile):
                    self.build({**plan, "profile": profile})
                    self.assertTrue((parent / plan["output_file"]).is_file())
        self.assertEqual([], self.rows())

    def test_every_skypatcher_folder_the_linter_knows_can_be_built(self):
        for category in ("outfit", "ingestible", "projectile"):
            plan = {"schema": framework_builder.SCHEMA, "profile": "skypatcher-6.4.2", "output_file": "T.ini", "category": category,
                    "entries": [{"filters": [{"key": "filterByOutfits", "value": "A.esp|1"}], "patches": [{"key": "formsToAdd", "value": "A.esp|2"}]}]}
            self.assertEqual("PASS", self.build(plan)["result"])

    def test_bos_properties_belong_in_the_property_field(self):
        self.put("BaseObjectSwapper/A_SWAP.ini", "[Transforms]\n0x1~A.esp|rotR(147.9, 355.9, 82.7)\n[Forms]\n0x1~A.esp|0x2~A.esp|pos(1, 2, 3/4)\n")
        self.assertEqual(0, frameworks.lint_paths([self.mod])["errors"])
        self.put("BaseObjectSwapper/A_SWAP.ini", "[References]\n0x1~A.esp|rotR(147.9,355.9,82.7)\n")
        self.assertEqual(1, frameworks.lint_paths([self.mod])["errors"])


if __name__ == "__main__":
    unittest.main()
