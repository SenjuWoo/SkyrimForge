"""Pack skills may name only houseCARL tools the pinned server exposes.

`integrations/skyrim-pack/housecarl-tools.json` is the tool surface of the
houseCARL version pinned in `housecarl-pin.json`: every tool name with the
sorted property names of its inputSchema, exactly as `tools/list` returns them
(retired parameters the server still lists, so it can refuse them by name, are
kept). Every `housecarl_<name>` token in a pack text file must be a tool in
that file, so a skill cannot send an agent to a tool the server refuses.

Regenerate the file after a pin move (the version check below fails until you
do), with the pinned server installed:

    set HOUSECARL_MCP=<path to housecarl-mcp.exe>
    python tests/test_pack_housecarl_tools.py --regenerate

The regeneration and the opt-in live check send only `initialize` and
`tools/list`; no tool is called. Live check:
FORGE_HOUSECARL_LIVE=1 with HOUSECARL_MCP set.
"""
from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "integrations/skyrim-pack"
TOOLS_FILE = PACK / "housecarl-tools.json"
PIN = PACK / "housecarl-pin.json"

TEXT_SUFFIXES = {".md", ".json", ".ps1", ".py", ".txt", ".yaml"}
# The tool list itself.
SKIPPED = {TOOLS_FILE}
# Skills houseCARL ships itself (oar-authoring was the pack's copy of open-animation-replacer):
# installed from the pinned houseCARL release, not owned by the pack, so their text follows upstream.
# Skipped if a copy ever reappears in the pack; absent is the normal case.
UPSTREAM_SKILLS = {
    "kid-authoring", "mutagen-reference", "oar-authoring", "open-animation-replacer",
    "papyrus-reference", "skse-plugin-authoring", "skypatcher-authoring", "spid-authoring",
    "texture-reference",
}
TOKEN = re.compile(r"(?<![A-Za-z0-9_])housecarl_[a-z0-9_]+")
# Identifiers written with the housecarl_ prefix that are not MCP tools.
NOT_TOOLS = {
    # Key in the uabs-setup-state.json that Setup-HouseCarl.ps1 writes (path of housecarl-mcp.exe).
    "housecarl_mcp",
}
# Short spellings of tools and parameters houseCARL retired (CHANGELOG 2.0.0, 2.2.0, 2.2.1). A
# backticked one in a skill teaches a call the server refuses even without the housecarl_ prefix.
RETIRED_SHORT = (
    "batch_record_detail", "bulk_apply", "bulk_create", "bulk_place_asset", "place_asset",
    "check_errors", "diff_record", "read_plugin_file", "compact_plugin", "merge_plugins",
    "create_record", "set_field", "cross_plugin_query", "forward_record", "read_record",
    "remove_record", "skypatcher_layer", "skypatcher_read", "validate_dialogue",
    "validate_scripts", "effect_chain",
    "winner_fields", "from_plugin", "conflict_tree", "full_readback", "asset_paths", "mesh_paths",
)
RETIRED_TOKEN = re.compile(r"`(?:%s)(?![a-z0-9_])" % "|".join(RETIRED_SHORT))
PROTOCOL = "2025-06-18"


def _upstream_skill(path: Path) -> bool:
    parts = path.relative_to(PACK).parts
    return len(parts) > 1 and parts[0] == "skills" and parts[1] in UPSTREAM_SKILLS


def _pack_text_files() -> list[Path]:
    return sorted(
        path for path in PACK.rglob("*")
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES and path not in SKIPPED
        and not _upstream_skill(path)
    )


def _surface(tools: list[dict]) -> dict[str, list[str]]:
    return {tool["name"]: sorted((tool.get("inputSchema") or {}).get("properties") or {})
            for tool in sorted(tools, key=lambda item: item["name"])}


def live_surface(exe: str, timeout: float = 120.0) -> tuple[str, dict[str, list[str]]]:
    """Return (server version, tool surface) from initialize + tools/list only."""
    proc = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    lines: queue.Queue[str] = queue.Queue()
    threading.Thread(target=lambda: [lines.put(line) for line in proc.stdout], daemon=True).start()

    def send(message: dict) -> None:
        proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()

    def receive(request_id: int) -> dict:
        while True:
            message = json.loads(lines.get(timeout=timeout))
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError(f"houseCARL answered {message['error']}")
                return message["result"]

    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": PROTOCOL, "capabilities": {},
                         "clientInfo": {"name": "forge-pack-test", "version": "1"}}})
        version = receive(1).get("serverInfo", {}).get("version", "")
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        result = receive(2)
        if result.get("nextCursor"):
            raise RuntimeError("tools/list is paginated; extend the probe before trusting it")
        return version, _surface(result["tools"])
    finally:
        proc.kill()
        proc.wait(timeout=30)
        proc.stdin.close()
        proc.stdout.close()


def render(version: str, surface: dict[str, list[str]]) -> str:
    return json.dumps({"version": version, "tools": surface}, indent=2, sort_keys=True) + "\n"


class PackHouseCarlToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = json.loads(TOOLS_FILE.read_text(encoding="utf-8"))
        cls.tools = set(cls.data["tools"])

    def test_every_housecarl_token_is_a_live_tool(self) -> None:
        files = _pack_text_files()
        self.assertGreater(len(files), 50, "the pack scan found almost no files")
        seen = 0
        stale: list[str] = []
        for path in files:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for token in TOKEN.findall(line):
                    seen += 1
                    if token not in self.tools and token not in NOT_TOOLS:
                        stale.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {token}")
        self.assertGreater(seen, 20, "the pack scan found almost no housecarl_ tokens")
        self.assertEqual(stale, [], "pack text names houseCARL tools the pinned server does not "
                                    "expose:\n" + "\n".join(stale))

    def test_no_backticked_retired_short_names(self) -> None:
        stale = []
        for path in _pack_text_files():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for match in RETIRED_TOKEN.finditer(line):
                    stale.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {match.group(0)}")
        self.assertEqual(stale, [], "retired houseCARL tool or parameter spellings:\n" + "\n".join(stale))

    def test_allow_list_entries_are_not_tools(self) -> None:
        self.assertFalse(NOT_TOOLS & self.tools, "an allow-listed identifier became a real tool")

    def test_tool_file_matches_the_pinned_version(self) -> None:
        pin = json.loads(PIN.read_text(encoding="utf-8"))
        self.assertEqual(self.data["version"], pin["version"],
                         "houseCARL pin moved: regenerate housecarl-tools.json (see this module's docstring)")

    def test_tool_file_is_canonical(self) -> None:
        text = TOOLS_FILE.read_bytes().decode("utf-8")
        self.assertEqual(text, render(self.data["version"], self.data["tools"]))
        for name, params in self.data["tools"].items():
            self.assertTrue(name.startswith("housecarl_"), name)
            self.assertEqual(params, sorted(params), name)

    @unittest.skipUnless(os.environ.get("FORGE_HOUSECARL_LIVE") == "1" and os.environ.get("HOUSECARL_MCP"),
                         "set FORGE_HOUSECARL_LIVE=1 and HOUSECARL_MCP to compare against the live server")
    def test_live_tools_list_matches_the_file(self) -> None:
        version, surface = live_surface(os.environ["HOUSECARL_MCP"])
        self.assertEqual(version, self.data["version"])
        self.assertEqual(surface, self.data["tools"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--regenerate"]:
        exe = os.environ.get("HOUSECARL_MCP")
        if not exe:
            sys.exit("set HOUSECARL_MCP to the pinned housecarl-mcp.exe")
        server_version, server_surface = live_surface(exe)
        TOOLS_FILE.write_bytes(render(server_version, server_surface).encode("utf-8"))
        print(f"wrote {TOOLS_FILE.relative_to(ROOT).as_posix()}: houseCARL {server_version}, "
              f"{len(server_surface)} tools")
    else:
        unittest.main()
