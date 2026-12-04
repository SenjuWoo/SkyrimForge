"""Every subcommand has a one-line help and a working example, and the example parses with the real parser."""
from __future__ import annotations

import argparse
import json
import unittest
from pathlib import Path

from skyrim_forge import cli
from skyrim_forge.capabilities import registry
from skyrim_forge.cli_help import COMMANDS, render

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / "skyrim_forge" / "references"


def subparsers(root: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    action = next(a for a in root._actions if isinstance(a, argparse._SubParsersAction))
    return dict(action.choices)


class ExampleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = cli.parser()
        self.subs = subparsers(self.root)

    def test_every_subcommand_has_help_and_an_example(self) -> None:
        self.assertEqual(set(COMMANDS) - set(self.subs), set(), "examples for commands that no longer exist")
        self.assertEqual(set(self.subs) - set(COMMANDS), set(), "commands without help and an example")
        for name, (text, argv) in COMMANDS.items():
            self.assertTrue(text.strip() and "\n" not in text, name)
            self.assertEqual(self.subs[name].description, text, name)

    def test_every_example_parses_with_the_real_parser(self) -> None:
        for name, (_, argv) in COMMANDS.items():
            with self.subTest(command=name):
                self.assertEqual(argv[0], name)
                try:
                    parsed = self.root.parse_args(argv)
                except cli.UsageError as error:
                    self.fail(f"example for {name} no longer parses: {error}")
                self.assertEqual(parsed.command, name)
                rendered = render(argv)
                self.assertTrue(rendered.startswith(f"forge {name}"))
                for item in argv:
                    if " " in item:
                        self.assertIn(f'"{item}"', rendered)

    def test_help_renders_one_line_per_command_and_shows_the_example(self) -> None:
        top = self.root.format_help()  # argparse %-formats help text; a stray % only fails here
        self.assertNotIn("{version,", top)
        for name, sub in self.subs.items():
            self.assertRegex(top, rf"\n\s+{name}\s+\S", name)
            self.assertIn("example:", sub.format_help(), name)

    def test_example_ids_exist_in_the_shipped_data(self) -> None:
        tools = {item["id"] for item in json.loads((REFERENCES / "TOOLS-LOCK.json").read_text(encoding="utf-8"))["tools"]}
        sdks = {item["id"] for item in json.loads((REFERENCES / "SDK-LOCK.json").read_text(encoding="utf-8"))["sdks"]}
        catalog = json.loads((REFERENCES / "TOOL-CATALOG.json").read_text(encoding="utf-8"))
        entries = catalog.get("tools") or catalog.get("entries")
        catalog_ids = {item["id"] for item in entries}
        capabilities = {cap for item in entries for cap in item["capabilities"]}
        nexus_ids = {str(item["nexus"]) for item in json.loads((REFERENCES / "SKYRIM-FACTS.json").read_text(encoding="utf-8"))["pages"]}
        self.assertIn(COMMANDS["tools-sync"][1][2], tools)
        self.assertIn(COMMANDS["sdk-install"][1][1], sdks)
        self.assertIn(COMMANDS["tool-import"][1][2], catalog_ids)
        self.assertIn(COMMANDS["tool-configure"][1][1], catalog_ids)
        self.assertIn(COMMANDS["tool-resolve"][1][1], capabilities)
        self.assertIn(COMMANDS["capabilities"][1][1], {item["id"] for item in registry()["capabilities"]})
        self.assertIn(COMMANDS["nexus-mod"][1][1], nexus_ids)


if __name__ == "__main__":
    unittest.main()
