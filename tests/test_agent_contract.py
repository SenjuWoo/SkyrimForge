# Agent contract test for Skyrim Forge.
# What it needs: the standard library only; it starts the real CLI and the real
# MCP bridge as subprocesses, the way an agent host would. Log: none (unittest).
"""Agent contract: the checks every forge CLI and its MCP bridge must pass.

Shared shape across forges; only BASE (how to start this CLI) differs. Runs under
unittest and pytest, standard library only.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ["-m", "skyrim_forge"]
PYTHONPATH = ["."]
BRIDGE = ROOT / "forge_mcp.py"


def cli(*args: str, timeout: float = 180) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if PYTHONPATH:
        env["PYTHONPATH"] = os.pathsep.join([str(ROOT / p) for p in PYTHONPATH] + [env.get("PYTHONPATH", "")])
    return subprocess.run([sys.executable, *BASE, *args], cwd=ROOT, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)


def loads(text: str):
    return json.loads(text[text.index("{") if "{" in text else 0:] or "null")


class AgentContract(unittest.TestCase):
    def test_version_exits_zero(self):
        r = cli("--version")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"\d+\.\d+\.\d+")

    def test_capabilities_and_plan_accept_json(self):
        for args in (("capabilities", "--json"), ("plan", "make a follower mod", "--json")):
            r = cli(*args)
            self.assertNotEqual(r.returncode, 2, f"{args}: usage error\n{r.stdout}\n{r.stderr}")
            loads(r.stdout)

    def test_json_flag_anywhere_means_compact_one_line(self):
        # --json asks for the compact form an agent parses; pretty stays the default.
        for args in (("version", "--json"), ("--json", "version"), ("doctor", "--json")):
            r = cli(*args)
            self.assertEqual(r.returncode, 0, f"{args}\n{r.stdout}\n{r.stderr}")
            self.assertEqual(r.stdout.count("\n"), 1, args)
            loads(r.stdout)

    def test_plan_routes_a_plain_goal(self):
        r = cli("plan", "make a follower mod", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(loads(r.stdout)["routes"])

    def test_guide_and_verify(self):
        r = cli("guide", "mcp", "--json")
        self.assertEqual((r.returncode, loads(r.stdout)["topic"]), (0, "mcp"))
        r = cli("guide", "no-such-topic", "--json")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        r = cli("verify", "--quick", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        report = loads(r.stdout)
        self.assertEqual(report["result"], "PASS", report)
        self.assertEqual(report["failures"], [])
        self.assertTrue(report["skipped"])

    def test_unknown_command_fails_with_usage(self):
        r = cli("no-such-command-xyz")
        self.assertNotEqual(r.returncode, 0)

    def test_usage_error_under_json_is_one_stdout_envelope(self):
        # Fleet contract: exit 2, stderr empty, one JSON object on stdout naming error, fix and the
        # exact next command (the subcommand's own help, not the whole listing).
        for args, expected_next in ((("no-such-command-xyz", "--json"), "forge capabilities --json"),
                                    (("plan", "--json"), "forge plan --help"),
                                    (("doctor", "--no-such-flag", "--json"), "forge doctor --help")):
            r = cli(*args)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertEqual(r.stderr, "", args)
            self.assertEqual(r.stdout.count("\n"), 1, args)
            envelope = json.loads(r.stdout)
            self.assertEqual(envelope["error"], "UsageError")
            self.assertTrue(envelope.get("fix"), envelope)
            self.assertEqual(envelope["next"], expected_next)

    def test_default_listings_stay_under_the_byte_ceiling(self):
        # doctor, capabilities, facts and guide answer bounded by default; --full prints everything.
        ceiling = 8 * 1024
        for args in (("doctor",), ("capabilities",), ("facts",), ("guide",), ("guide", "mcp")):
            r = cli(*args, "--json")
            self.assertIn(r.returncode, (0, 1), f"{args}\n{r.stderr}")
            self.assertLess(len(r.stdout.encode("utf-8")), ceiling, f"{args}: {len(r.stdout)} bytes")
            loads(r.stdout)
        full = cli("capabilities", "--full", "--json")
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertIn("command_help", loads(full.stdout))
        full = cli("doctor", "--full", "--json")
        for key in ("tools", "toolchain", "core", "virtualenv"):
            self.assertIn(key, loads(full.stdout))

    def test_guide_mcp_matches_the_live_tool_table(self):
        r = cli("guide", "mcp", "--json")
        text = loads(r.stdout)["guide"]
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        env = dict(os.environ, PYTHONIOENCODING="utf-8",
                   PYTHONPATH=os.pathsep.join([str(ROOT / p) for p in PYTHONPATH] + [os.environ.get("PYTHONPATH", "")]))
        server = subprocess.run([sys.executable, *BASE, "mcp"], input="".join(json.dumps(m) + "\n" for m in msgs),
                                capture_output=True, text=True, encoding="utf-8", timeout=180, cwd=ROOT, env=env)
        replies = {m["id"]: m for m in map(json.loads, server.stdout.splitlines()) if "id" in m}
        tools = replies[2]["result"]["tools"]
        self.assertIn(f"`forge mcp` ({len(tools)} typed tools", text)
        self.assertIn("CLI-only on the typed server, by safety design: ck-run, deploy, gui, mcp, undeploy;", text)

    @unittest.skipUnless(BRIDGE.is_file(), "this forge ships its own MCP server")
    def test_mcp_bridge_stdio_handshake(self):
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "x_capabilities", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 4, "method": "no/such"}]
        feed = "".join(json.dumps(m) + "\n" for m in msgs)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / x) for x in PYTHONPATH] + [os.environ.get("PYTHONPATH", "")]))
        r = subprocess.run([sys.executable, str(BRIDGE)], input=feed, capture_output=True, text=True,
                           encoding="utf-8", timeout=240, cwd=ROOT, env=env)
        replies = {m["id"]: m for m in map(json.loads, r.stdout.splitlines())}
        init = replies[1]["result"]
        self.assertEqual(init["protocolVersion"], "2025-06-18")
        tid = init["serverInfo"]["name"]
        names = [t["name"] for t in replies[2]["result"]["tools"]]
        for k in ("plan", "capabilities", "doctor", "run"):  # a richer server may add tools; these four are the contract
            self.assertIn(f"{tid}_{k}", names)
        self.assertIn("error", replies[3])  # wrong prefix is refused, not guessed
        self.assertEqual(replies[4]["error"]["code"], -32601)
        call = {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": f"{tid}_capabilities", "arguments": {}}}
        r = subprocess.run([sys.executable, str(BRIDGE)], input=json.dumps(call) + "\n", capture_output=True,
                           text=True, encoding="utf-8", timeout=240, cwd=ROOT, env=env)
        res = json.loads(r.stdout)["result"]
        self.assertFalse(res["isError"], res)
        self.assertTrue(res["structuredContent"]["commands"])


if __name__ == "__main__":
    unittest.main()
