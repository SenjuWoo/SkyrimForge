"""Tiered facts, verified Nexus page IDs and goal routes (references/SKYRIM-FACTS.json).

Tiers: installed (read from the installed game or tool), primary (upstream source or official API), secondary
(community documentation), unverified. Only installed and primary facts may be enforced by code (`require`).
`plan` ranks goal routes by keyword and returns the commands to run (each checked against the real parser), the skills
to load and the facts that route depends on.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .errors import ValidationError
from .strictjson import load

TIERS = ("installed", "primary", "secondary", "unverified")
ENFORCEABLE = {"installed", "primary"}
FIELDS = ("id", "claim", "tier", "source", "checked", "recheck")
MAX_ROUTES = 5


def path() -> Path:
    return Path(__file__).resolve().parent / "references" / "SKYRIM-FACTS.json"


def load_facts(source: Path | None = None) -> dict[str, Any]:
    document = load(source or path())
    problems = validate(document)
    if problems:
        raise ValidationError("SKYRIM-FACTS.json is invalid: " + "; ".join(problems[:5]))
    return document


def validate(document: Any) -> list[str]:
    problems: list[str] = []
    if not isinstance(document, dict) or not isinstance(document.get("facts"), list):
        return ["root needs a facts list"]
    seen: set[str] = set()
    for index, fact in enumerate(document["facts"]):
        label = fact.get("id", f"#{index}") if isinstance(fact, dict) else f"#{index}"
        if not isinstance(fact, dict):
            problems.append(f"{label}: not an object"); continue
        for key in FIELDS:
            if not isinstance(fact.get(key), str) or not fact[key].strip():
                problems.append(f"{label}: missing {key}")
        if fact.get("tier") not in TIERS:
            problems.append(f"{label}: unknown tier {fact.get('tier')!r}")
        if fact.get("tier") == "primary" and "http" not in str(fact.get("source", "")):
            problems.append(f"{label}: a primary fact names its URL")
        if not str(fact.get("recheck", "")).startswith("forge "):
            problems.append(f"{label}: recheck must be a forge command")
        if label in seen:
            problems.append(f"{label}: duplicate id")
        seen.add(label)
    for route in document.get("routes", []):
        problems += [f"route {route.get('goal')!r}: unknown fact {name}" for name in route.get("facts", []) if name not in seen]
    for page in document.get("pages", []):
        if not isinstance(page.get("nexus"), int) or page["nexus"] <= 0:
            problems.append(f"page {page.get('id')}: nexus id must be a positive integer")
    return problems


def require(fact_id: str) -> dict[str, Any]:
    """Return a fact only if it may be enforced; an unverified or secondary fact never gates behaviour."""
    for fact in load_facts()["facts"]:
        if fact["id"] == fact_id:
            if fact["tier"] not in ENFORCEABLE:
                raise ValidationError(f"fact {fact_id} is {fact['tier']}; it can inform, not enforce")
            return fact
    raise ValidationError(f"unknown fact {fact_id}")


def facts(query: str | None = None) -> dict[str, Any]:
    document = load_facts()
    rows, pages = document["facts"], document.get("pages", [])
    if query:
        needle = query.casefold()
        rows = [row for row in rows if needle in (row["id"] + " " + row["claim"]).casefold()]
        pages = [page for page in pages if needle in (page["id"] + " " + page["name"]).casefold()]
    return {"result": "PASS", "policy": document["policy"], "count": len(rows), "facts": rows,
            "pages": [{**page, "url": f"https://www.nexusmods.com/{page.get('game', 'skyrimspecialedition')}/mods/{page['nexus']}"} for page in pages]}


# Agent guide topics, kept as data so `forge guide [topic]` is one small static
# answer an agent can read from a cold start, without loading the whole runbook.
GUIDE_TOPICS = ("workflow", "mcp", "errors", "release")
GUIDE = {
    "workflow": (
        "Cold start: forge doctor (health by cause: payload, toolchain, game; every failure names its fix), "
        "then forge plan \"<goal>\" to route the request to commands, then forge capabilities [id] for the "
        "evidence-level registry. Read only under the configured read roots; writes go to the configured "
        "workspace and need --approve. While building, forge verify --quick runs the deterministic self-test "
        "in seconds. Before calling a mod done, forge check <mod-folder> runs the applicable validators; "
        "structural PASS is not runtime proof (no in-game load is claimed here). The repository release gate "
        "is scripts/validate_repository.py --scope full, not a forge command."
    ),
    # Filled in by _mcp_guide() from the live tool table, so the count and the CLI-only list cannot go
    # stale again (this text said 75 tools for two releases after the server reached 114).
    "mcp": (
        "Two stdio MCP surfaces, both opt-in and neither started automatically. The full server is "
        "`forge mcp` ({tools} typed tools; --surface compact collapses them into meta-tools). The lean bridge "
        "is python forge_mcp.py at the install root: four tools (skyrimforge_plan, skyrimforge_capabilities, "
        "skyrimforge_doctor, skyrimforge_run) that delegate to the CLI. CLI-only on the typed server, by "
        "safety design: {cli_only}; the bridge's run tool reaches them. Register the bridge as "
        "python with args [\"<forge root>/forge_mcp.py\"]; `python forge_mcp.py --check` answers without a host. "
        "Prefer the CLI or the bridge unless a task needs the typed full surface."
    ),
    "errors": (
        "Exit codes: 0 ok, 1 the command ran and reported findings, 2 a named failure (bad input, missing "
        "tool, refused write, usage error), 3 a Forge defect. Results are JSON on stdout; failures are JSON "
        "on stderr carrying result, error, message and exit, plus fix, usage, a working example, "
        "accepted_roots for a refused path, and did_you_mean for a mistyped command. A usage error under "
        "--json is the one exception: its envelope (error, fix, next = the command to run next) goes to "
        "stdout and stderr stays empty. Every command accepts --json anywhere in the line: output is JSON "
        "either way, and --json asks for the compact one-line form. doctor, capabilities and facts answer "
        "bounded by default; --full prints everything. --config FILE selects an alternate config.toml; --read-root DIR (before the command, repeatable) "
        "grants that one invocation read access under DIR, nothing persisted."
    ),
    "release": (
        "Repository release steps live in RELEASING.md: python scripts/bump_version.py X.Y.Z writes every "
        "product version mirror (--check lists them); the native helper has its own NATIVE_VERSION and is "
        "rebuilt only when writer/native-go or the Go pin changed; one pass of scripts/validate_repository.py "
        "--scope full --write-reports is the gate; commit and push, wait for every CI check on that exact SHA "
        "and query the GitHub alerts, let the workflow tag and publish, verify the downloaded assets, then "
        "update the live install with Update-Forge.ps1 and run doctor."
    ),
}


def mcp_surface() -> dict[str, Any]:
    """Typed MCP tool count and the CLI commands no typed tool exposes, read from the live tables."""
    from .cli import subcommands
    from .mcp_server import TOOL_SPECS, cli_only_commands
    return {"tools": len(TOOL_SPECS), "cli_only": cli_only_commands(set(subcommands()))}


def _guide_text(key: str) -> str:
    if key != "mcp":
        return GUIDE[key]
    surface = mcp_surface()
    return GUIDE["mcp"].format(tools=surface["tools"], cli_only=", ".join(surface["cli_only"]))


def guide(topic: str | None = None) -> dict[str, Any]:
    """Return one guide topic (workflow by default) plus the list of topics that exist."""
    if topic is None:
        return {"result": "PASS", "topic": "workflow", "topics": list(GUIDE_TOPICS), "guide": GUIDE["workflow"]}
    key = topic.casefold()
    if key not in GUIDE:
        raise ValidationError(f"unknown guide topic {topic!r}; topics: {', '.join(GUIDE_TOPICS)}")
    return {"result": "PASS", "topic": key, "topics": list(GUIDE_TOPICS), "guide": _guide_text(key)}


def _hits(words: list[str], text: str) -> list[str]:
    """Keywords found in the goal as whole words, common endings included (crash finds crashes, weapon finds weapons)."""
    return [word for word in words if re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?:e?s|'s|e?d|ing)?(?![a-z0-9])", text)]


def plan(goal: str, available: set[str]) -> dict[str, Any]:
    """Rank the goal routes. A phrase counts more than a word; a `weak` (ambiguous) word only adds to a match."""
    if not goal.strip():
        raise ValidationError("describe the goal")
    text = re.sub(r"[\s_-]+", " ", goal.casefold().replace("\u2019", "'"))
    document = load_facts()
    strong, fallback = [], []
    for route in document["routes"]:
        if _hits(route.get("unless", []), text):
            continue
        hits, weak = _hits(route["keywords"], text), _hits(route.get("weak", []), text)
        score = sum(2 + word.count(" ") for word in hits) + len(weak)
        if score:
            (strong if hits else fallback).append((score, route, hits + weak))
    # Ambiguous words alone still beat an empty answer, so they route only when nothing matched properly.
    ranked = sorted(strong or fallback, key=lambda item: -item[0])[:MAX_ROUTES]
    claims = {fact["id"]: fact["claim"] for fact in document["facts"]}
    routes, seen = [], set()
    for _, route, hits in ranked:
        row = {"goal": route["goal"], "matched": hits, "skills": route.get("skills", []),
               "commands": [{"command": f"forge {name}", "available": name in available} for name in route["commands"]]}
        fresh = [name for name in route.get("facts", []) if name not in seen]
        if fresh:
            seen.update(fresh)
            row["facts"] = [claims[name] for name in fresh]
        routes.append(row)
    return {"result": "PASS" if routes else "INCOMPLETE", "goal": goal, "routes": routes,
            "hint": None if routes else "no route matched; run forge capabilities for the full command list"}
