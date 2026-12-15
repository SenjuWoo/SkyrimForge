#!/usr/bin/env python3
"""Opt-in MCP server (stdio) for this forge's CLI. Standard library only.

The CLI stays the primary interface; this bridge exposes it to MCP hosts as four
tools: plan, capabilities, doctor and run. Nothing starts it automatically.
Skyrim Forge also ships the typed full server (`forge mcp`; `forge guide mcp`
gives its tool count); prefer this bridge unless a task needs that surface,
because run reaches every CLI command, including the ones the typed server
keeps CLI-only (deploy, undeploy, ck-run, gui, mcp).

Register it in an MCP host (Hermes, Claude, Codex, ...):
    command: python
    args:    ["<forge root>/forge_mcp.py"]

Self-check without a host:  python forge_mcp.py --check
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

# ---- per-forge configuration (the only part that differs between forges) ----
FORGE = {
    "id": "skyrimforge",
    "title": "Skyrim Forge",
    "argv": ["-P", "-m", "skyrim_forge"],      # how to start the CLI, after the Python interpreter (-P: never the cwd copy)
    "pythonpath": ["."],    # folders (relative to this file) put on PYTHONPATH
    "plan": ["plan"],            # route a plain-language request
    "doctor": ["doctor"],        # health report as JSON
    "capabilities": ["capabilities", "--full"],    # full command listing (the default answer is bounded)
}
# -----------------------------------------------------------------------------

BRIDGE_VERSION = "1.0.0"
ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_LIMIT = 60_000
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def _python() -> str:
    for rel in ((".venv", "Scripts", "python.exe"), (".venv", "bin", "python")):
        cand = os.path.join(ROOT, *rel)
        if os.path.isfile(cand):
            return cand
    return sys.executable


def run_cli(args: list[str], timeout: float = 900) -> dict:
    """Run the forge CLI with argv (never a shell string) and return one result object."""
    env = dict(os.environ)
    extra = [os.path.join(ROOT, p) for p in FORGE["pythonpath"]]
    if extra:
        env["PYTHONPATH"] = os.pathsep.join(extra + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("NO_COLOR", "1")
    # --json asks the Skyrim CLI for its compact one-line form (accepted on every command).
    cmd = [_python(), *FORGE["argv"], *[str(a) for a in args], "--json"]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, stdin=subprocess.DEVNULL,
                           timeout=timeout, creationflags=flags)
        code, out, err = p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or b"").decode("utf-8", "replace")
        return {"ok": False, "exit_code": None, "error": f"timed out after {timeout:g}s", "stdout": out[-4000:]}
    except OSError as exc:
        return {"ok": False, "exit_code": None, "error": f"could not start the CLI: {exc}", "command": cmd}
    res: dict = {"ok": code == 0, "exit_code": code}
    text = out.strip()
    try:
        res["data"] = json.loads(text) if text else None
    except ValueError:
        res["text"] = text
    if err.strip():
        res["stderr"] = err.strip()[-4000:]
    blob = json.dumps(res, ensure_ascii=False)
    if len(blob) > OUTPUT_LIMIT:
        res = {"ok": code == 0, "exit_code": code, "truncated": True,
               "note": f"output was {len(blob)} chars; narrow the call (a sub-command, a filter flag or a --help)",
               "head": (text or "")[:OUTPUT_LIMIT - 2000]}
        if err.strip():
            res["stderr"] = err.strip()[-1500:]
    return res


def command_index() -> dict:
    """Compact list of sub-commands parsed from the top-level --help (a few KB, never the full listing)."""
    r = run_cli(["--help"], timeout=60)
    text = r.get("text") or ""
    if not text and isinstance(r.get("data"), (dict, list)):
        return {"ok": True, "commands": r["data"]}
    cmds: dict[str, str] = {}
    choices = re.search(r"\{([a-z0-9_,\-]+)\}", text)
    names = choices.group(1).split(",") if choices else []
    current = None
    for line in text.splitlines():
        m = re.match(r"^\s{2,6}([a-z0-9][\w\-]*)\s{2,}(.+)$", line)
        if m and (not names or m.group(1) in names):
            current = m.group(1)
            cmds[current] = m.group(2).strip()
        elif m is None and current and re.match(r"^\s{10,}\S", line):
            cmds[current] += " " + line.strip()
        elif not line.strip():
            current = None
    for n in names:
        cmds.setdefault(n, "")
    return {"ok": bool(cmds), "commands": cmds,
            "next": "capabilities(command=...) for one command's options; run(args=[...]) to call it"}


def tool_plan(a: dict) -> dict:
    req = str(a.get("request") or "").strip()
    if not req:
        return {"ok": False, "error": "request is required, e.g. plan(request=\"make a new weapon mod\")"}
    return run_cli([*FORGE["plan"], req], timeout=120)


def tool_capabilities(a: dict) -> dict:
    cmd = str(a.get("command") or "").strip()
    if a.get("full"):
        return run_cli(FORGE["capabilities"], timeout=120)
    if cmd:
        return run_cli([*cmd.split(), "--help"], timeout=60)
    return command_index()


def tool_doctor(a: dict) -> dict:
    # The default doctor answer is bounded; full=true adds every detail, tool row and the catalog.
    return run_cli([*FORGE["doctor"], *(["--full"] if a.get("full") else [])], timeout=300)


def tool_run(a: dict) -> dict:
    args = a.get("args")
    if isinstance(args, str):
        args = [args]
    if not isinstance(args, list) or not args:
        return {"ok": False, "error": "args must be a non-empty list of CLI arguments, e.g. run(args=[\"doctor\"])"}
    timeout = float(a.get("timeout_s") or 900)
    return run_cli([str(x) for x in args], timeout=max(5.0, min(timeout, 7200.0)))


T = FORGE["id"]
TOOLS = {
    "plan": (tool_plan, {
        "title": "Plan a task",
        "description": f"Route a plain-language request through {FORGE['title']}: the steps, commands, docs and what to avoid. Call this first for any new task.",
        "inputSchema": {"type": "object", "properties": {"request": {"type": "string", "description": "What you want to make or fix, in plain words"}}, "required": ["request"]},
        "annotations": {"readOnlyHint": True, "openWorldHint": False}}),
    "capabilities": (tool_capabilities, {
        "title": "List commands",
        "description": f"List {FORGE['title']} commands (compact). With command=\"<name>\", that command's options. full=true returns the complete generated listing (large).",
        "inputSchema": {"type": "object", "properties": {"command": {"type": "string"}, "full": {"type": "boolean"}}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False}}),
    "doctor": (tool_doctor, {
        "title": "Health check",
        "description": f"Health report for {FORGE['title']}: toolchain, game/app discovery, payload and installed skills, each problem with its fix. full=true adds every check's detail (large).",
        "inputSchema": {"type": "object", "properties": {"full": {"type": "boolean"}}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False}}),
    "run": (tool_run, {
        "title": "Run a CLI command",
        "description": f"Run any {FORGE['title']} CLI command with an argument list (no shell). Returns exit_code and parsed JSON output. Commands that write, deploy or download do so; check plan/capabilities first.",
        "inputSchema": {"type": "object", "properties": {
            "args": {"type": "array", "items": {"type": "string"}, "description": "CLI arguments, e.g. [\"doctor\"] or [\"plan\", \"make a follower mod\"]"},
            "timeout_s": {"type": "number", "description": "Default 900, max 7200"}}, "required": ["args"]},
        "annotations": {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": True}}),
}
INSTRUCTIONS = (f"{FORGE['title']} CLI over MCP. Start with {T}_plan(request); use {T}_capabilities to find a command and "
                f"its options; call it with {T}_run(args). {T}_doctor explains setup problems. Every result has ok and exit_code.")


def _version() -> str:
    r = run_cli(["--version"], timeout=30)
    blob = json.dumps(r.get("data")) if r.get("data") is not None else (r.get("text") or "")
    m = re.search(r"\d+\.\d+\.\d+", blob)
    return m.group(0) if m else "unknown"


def handle(msg: dict) -> dict | None:
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:
        return None  # notification
    if method == "initialize":
        want = params.get("protocolVersion")
        result = {"protocolVersion": want if want in PROTOCOLS else PROTOCOLS[0],
                  "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": T, "title": FORGE["title"], "version": _version()},
                  "instructions": INSTRUCTIONS}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": f"{T}_{k}", **spec} for k, (_, spec) in TOOLS.items()]}
    elif method == "tools/call":
        name = str(params.get("name", ""))
        key = name[len(T) + 1:] if name.startswith(T + "_") else name
        if key not in TOOLS:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name!r}"}}
        try:
            out = TOOLS[key][0](params.get("arguments") or {})
        except Exception as exc:  # noqa: BLE001 - report, never kill the server
            out = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        result = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                  "structuredContent": out, "isError": not out.get("ok", False)}
    elif method in ("resources/list", "prompts/list"):
        result = {method.split("/")[0]: []}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve() -> int:
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    for raw in stdin:
        if not raw.strip():
            continue
        try:
            msg = json.loads(raw)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            batch = msg if isinstance(msg, list) else [msg]
            replies = [r for r in (handle(m) for m in batch if isinstance(m, dict)) if r]
            if not replies:
                continue
            reply = replies if isinstance(msg, list) else replies[0]
        stdout.write(json.dumps(reply, ensure_ascii=False).encode("utf-8") + b"\n")
        stdout.flush()
    return 0


def check() -> int:
    idx = command_index()
    res = {"ok": idx["ok"], "forge": T, "version": _version(), "bridge": BRIDGE_VERSION,
           "tools": [f"{T}_{k}" for k in TOOLS], "commands": len(idx.get("commands") or {})}
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        sys.exit(check())
    if "--version" in sys.argv[1:]:
        print(BRIDGE_VERSION)
        sys.exit(0)
    sys.exit(serve())
