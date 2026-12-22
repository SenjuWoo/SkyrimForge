from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .config import ForgeConfig
from .tools import discover_executable, index_executables, tool_status
from .toolchain import toolchain_status
from .version import VERSION

# A venv built from a provider's cached interpreter dies when that cache is
# pruned, taking every registered MCP client with it. These are the paths that
# have been observed to disappear; a stable system or Python-install-manager
# base never matches.
EPHEMERAL_BASE_MARKERS = (
    "\\.cache\\", "/.cache/", "codex-runtimes", "claude-code", "appdata\\local\\temp",
    "appdata/local/temp", "pipx\\venvs", "/pipx/venvs/", "\\uv\\cache\\", "/uv/cache/",
)


def _parse_pyvenv(cfg: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in cfg.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        key, sep, value = line.partition("=")
        if sep:
            values[key.strip().casefold()] = value.strip()
    return values


def virtualenv_status() -> dict[str, Any]:
    """Report whether Forge runs inside a venv whose base interpreter will still exist tomorrow."""
    prefix = Path(sys.prefix)
    inside = sys.prefix != sys.base_prefix
    report: dict[str, Any] = {"check": "virtualenv", "in_venv": inside, "prefix": str(prefix),
                              "base_python": sys.base_prefix, "python": sys.executable}
    if not inside:
        report.update({"status": "PASS", "note": "Forge is running on an interpreter directly; no venv base to lose."})
        return report
    cfg = prefix / "pyvenv.cfg"
    if not cfg.is_file():
        report.update({"status": "FAIL", "code": "VENV_NO_PYVENV_CFG", "note": "sys.prefix reports a venv but pyvenv.cfg is missing."})
        return report
    values = _parse_pyvenv(cfg)
    home = values.get("home", "")
    executable = values.get("executable", "")
    base = home or executable
    normalized = base.replace("/", "\\").casefold()
    ephemeral = next((marker for marker in EPHEMERAL_BASE_MARKERS if marker in normalized), "")
    base_python = Path(home) / "python.exe" if home else Path(sys.base_prefix) / "python.exe"
    report.update({"pyvenv_cfg": str(cfg), "home": home, "executable": executable,
                   "base_exists": base_python.is_file()})
    if ephemeral:
        report.update({"status": "FAIL", "code": "VENV_EPHEMERAL_BASE_PYTHON", "marker": ephemeral,
                       "note": "The venv base lives in a provider cache. Rebuild with py -3.12 -m venv <root>/.venv."})
    elif not base_python.is_file():
        report.update({"status": "FAIL", "code": "VENV_BASE_MISSING",
                       "note": "The base interpreter recorded in pyvenv.cfg no longer exists on disk."})
    else:
        report.update({"status": "PASS", "code": ""})
    return report


PACKAGE = Path(__file__).resolve().parent
NATIVE_HELPERS = {"win32": "win-x64/SkyrimForge.Native.exe", "linux": "linux-x64/SkyrimForge.Native"}
REINSTALL_FIX = "Reinstall Forge: run \"Update Forge.bat\" (Update-Forge.ps1) from the install folder"


def _check(name: str, status: str, detail: str, fix: str = "") -> dict[str, str]:
    return {"check": name, "status": status, "detail": detail, "fix": "" if status == "PASS" else fix}


def _group(checks: list[dict[str, str]]) -> dict[str, Any]:
    statuses = {item["status"] for item in checks}
    return {"status": "FAIL" if "FAIL" in statuses else "WARN" if "WARN" in statuses else "PASS", "checks": checks}


def _payload_checks(config: ForgeConfig, core: list[dict[str, Any]], virtualenv: dict[str, Any]) -> list[dict[str, str]]:
    """Forge's own files and setup: core checks, version mirror, native helper, bundled data."""
    by_name = {item["check"]: item for item in core}
    checks = [
        _check("workspace_root", by_name["workspace_root"]["status"], str(config.workspace_root),
               f'forge config-set workspace_root "{config.workspace_root}"'),
        _check("config", by_name["config"]["status"], str(config.config_path),
               f"forge config-show (writes a default config.toml at {config.config_path})"),
        _check("virtualenv", virtualenv["status"], virtualenv.get("note", "") or virtualenv.get("prefix", ""),
               "Rebuild the venv on a stable Python (py -3.12 -m venv .venv in the install folder), then run Install-or-Update.ps1"),
    ]
    mirror = PACKAGE.parent / "VERSION.txt"
    if not mirror.is_file():
        checks.append(_check("version_mirror", "WARN", f"{mirror} is absent (not a ZIP or source install); version.py says {VERSION}", REINSTALL_FIX))
    else:
        try:
            recorded = mirror.read_text(encoding="utf-8-sig").split()[-1]
        except (OSError, UnicodeError, IndexError) as error:
            checks.append(_check("version_mirror", "FAIL", f"{mirror} is unreadable: {error}", REINSTALL_FIX))
        else:
            same = recorded == VERSION
            checks.append(_check("version_mirror", "PASS" if same else "FAIL",
                                 f"VERSION.txt {recorded}, version.py {VERSION}", REINSTALL_FIX + " so both files come from one release"))
    helper = NATIVE_HELPERS.get(sys.platform)
    if helper is None:
        checks.append(_check("native_helper", "WARN", f"no bundled native helper for platform {sys.platform}",
                             "Use Windows x64 or Linux x64, or rebuild the helper with scripts/rebuild_native_helpers.py"))
    else:
        path = PACKAGE / "bin" / helper
        checks.append(_check("native_helper", "PASS" if path.is_file() else "FAIL", str(path), REINSTALL_FIX))
    broken = []
    files = sorted([*(PACKAGE / "references").glob("*.json"), *(PACKAGE / "schemas").glob("*.json"), *PACKAGE.glob("*.schema.json")])
    for path in files:
        try:
            json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ValueError) as error:
            broken.append(f"{path.relative_to(PACKAGE).as_posix()}: {error}")
    checks.append(_check("bundled_data", "FAIL" if broken or not files else "PASS",
                         "; ".join(broken) if broken else f"{len(files)} bundled reference and schema files parse" if files else "no bundled references found",
                         REINSTALL_FIX))
    return checks


def _housecarl_copies() -> list[tuple[Path, str]]:
    """Every discoverable houseCARL server executable with the version its plugin manifest claims.

    Discovery mirrors the installer: the HOUSECARL_MCP / HOUSECARL_ROOT hints, then the default
    %LOCALAPPDATA%\\houseCARL folder. The file version is a PE resource Python cannot read with the
    standard library, so the layered layout's plugin.json version stands in for it; a flat copy
    reports "unknown". De-duplicated by resolved path.
    """
    hints: list[Path] = []
    if os.environ.get("HOUSECARL_MCP"):
        hints.append(Path(os.environ["HOUSECARL_MCP"]))
    if os.environ.get("HOUSECARL_ROOT"):
        root = Path(os.environ["HOUSECARL_ROOT"])
        hints += [root / "server" / "housecarl-mcp.exe", root / "housecarl-mcp.exe",
                  root / "housecarl" / "server" / "housecarl-mcp.exe"]
    if os.environ.get("LOCALAPPDATA"):
        hints.append(Path(os.environ["LOCALAPPDATA"]) / "houseCARL" / "server" / "housecarl-mcp.exe")
    found: dict[Path, str] = {}
    for hint in hints:
        try:
            exe = hint.resolve()
        except OSError:
            continue
        if not exe.is_file() or exe in found:
            continue
        owner = exe.parent.parent if exe.parent.name.lower() == "server" else exe.parent
        version = "unknown"
        try:
            version = str(json.loads((owner / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8-sig")).get("version") or "unknown")
        except (OSError, ValueError):
            pass
        found[exe] = version
    return sorted(found.items())


def _toolchain_checks(config: ForgeConfig, tools: dict[str, dict[str, Any]], toolchain: dict[str, Any]) -> list[dict[str, str]]:
    """Configured external tools and their hash pins, plus the SDK vault. Built from rows doctor
    already computed: nothing is hashed or asked of git a second time."""
    checks = [_check("external_processes", "PASS" if config.allow_external_processes else "WARN",
                     "allowed" if config.allow_external_processes else "disabled: tools that launch a process (BSArch, compilers, CK, worker) refuse to run",
                     "forge config-set allow_external_processes true")]
    catalog_ids = {row["config_key"]: row["tool"] for row in toolchain.get("configured", [])}

    def pin_fix(key: str, row: dict[str, Any]) -> str:
        executable = row.get("executable") or "<path to the tool>"
        if key in catalog_ids:
            return f'forge tool-configure {catalog_ids[key]} "{executable}" --approve'
        return f"forge config-set tools.{key}.sha256 {row.get('sha256') or '<sha256 of the file>'}"

    configured = 0
    for key, row in tools.items():
        if not row.get("configured") and not row.get("worker"):
            continue
        configured += 1
        name = f"tool:{key}"
        problems: list[tuple[str, str, str]] = []
        if row.get("configured"):
            if not row.get("exists"):
                problems.append(("WARN", f"configured executable is missing: {row.get('executable')}",
                                 f'forge maintain --fix-roots --approve, or point it at the new copy: forge config-set tools.{key}.executable "<path>"'))
            elif row.get("hash_match") is False:
                problems.append(("FAIL", f"SHA-256 differs from the pin: expected {row.get('pinned_sha256')}, found {row.get('sha256')}",
                                 "Make sure the new binary is the one you meant to install, then re-pin it: " + pin_fix(key, row)))
            elif not row.get("pinned_sha256") and not row.get("worker"):
                # A worker-driven tool (powershell.exe + a pinned script) is gated by the worker pin below.
                problems.append(("WARN", f"not SHA-256 pinned: {row.get('executable')}", pin_fix(key, row)))
        if row.get("worker"):
            if not row.get("worker_exists"):
                problems.append(("WARN", f"configured worker is missing: {row.get('worker')}",
                                 f'forge config-set tools.{key}.worker "<path to the worker>"'))
            elif row.get("worker_hash_match") is False:
                problems.append(("FAIL", f"worker SHA-256 differs from the pin: expected {row.get('pinned_worker_sha256')}, found {row.get('worker_sha256')}",
                                 f"Make sure the new worker is intended, then: forge config-set tools.{key}.worker_sha256 {row.get('worker_sha256')}"))
            elif not row.get("pinned_worker_sha256"):
                problems.append(("WARN", f"worker is not SHA-256 pinned: {row.get('worker')}",
                                 f"forge config-set tools.{key}.worker_sha256 {row.get('worker_sha256')}"))
        if problems:
            worst = "FAIL" if any(level == "FAIL" for level, _, _ in problems) else "WARN"
            checks.append(_check(name, worst, "; ".join(detail for _, detail, _ in problems), "; ".join(fix for _, _, fix in problems)))
        else:
            parts = [f"{row['executable']}{' (pinned)' if row.get('pinned_sha256') else ''}" if row.get("executable") else "",
                     f"worker {row['worker']} (pinned)" if row.get("worker") else ""]
            checks.append(_check(name, "PASS", "; ".join(part for part in parts if part)))
    if not configured:
        checks.append(_check("tools_configured", "WARN", "no external tools are configured; native readers (plugins, BSA, NIF, PEX, DDS) still work",
                             "forge tools-sync --approve (pinned Spriggit, Caprica, Champollion, PyNifly), or forge discover-tools, then forge tool-configure <id> \"<exe>\" --approve"))
    for row in toolchain.get("sdks", []):
        ident, state, path = row["id"], row["state"], row["path"]
        name = f"sdk:{ident}"
        if state == "current":
            checks.append(_check(name, "PASS", f"{path} at the pinned commit"))
        elif state == "absent" and not row.get("default"):
            checks.append(_check(name, "PASS", "optional SDK, not installed"))
        elif state in {"absent", "mismatch"}:
            detail = "not installed" if state == "absent" else f"checkout is at {row.get('actual_commit')}, pin is {row.get('pinned_commit')}"
            checks.append(_check(name, "WARN", detail, f"forge sdk-install {ident} --approve"))
        elif state == "unknown":
            checks.append(_check(name, "WARN", f"state unknown: {row.get('actual_commit')}",
                                 "Install Git for Windows (winget install --id Git.Git -e) and re-run: forge doctor"))
        else:
            checks.append(_check(name, "WARN", f"{path} is {state}; sdk-install will not overwrite it",
                                 f"Move {path} aside (it may hold your edits), then: forge sdk-install {ident} --approve"))
    # houseCARL is optional and Forge-managed by its installer, but two discoverable copies are an
    # ambiguity a session can resolve wrongly: the older server exposes tools the pinned skills
    # never call and lacks ones they do. WARN (never FAIL) so an absent houseCARL stays fine.
    copies = _housecarl_copies()
    if not copies:
        checks.append(_check("housecarl", "PASS", "not installed (optional)"))
    else:
        def _version_key(value: str) -> tuple[int, ...]:
            try:
                return tuple(int(part) for part in value.split("."))
            except ValueError:
                return ()

        newest = max(_version_key(version) for _, version in copies)
        stale = [(path, version) for path, version in copies if _version_key(version) and _version_key(version) < newest]
        fix = "Remove or upgrade each stale copy, then run Install-HouseCarl.ps1 -CheckOnly (it fails while a stale copy remains)"
        if stale:
            detail = "stale copies beside the newest server: " + "; ".join(f"{path} ({version})" for path, version in stale)
            checks.append(_check("housecarl", "WARN", detail, fix))
        elif len(copies) > 1:
            detail = "multiple copies discoverable: " + "; ".join(f"{path} ({version})" for path, version in copies)
            checks.append(_check("housecarl", "WARN", detail, fix))
        else:
            checks.append(_check("housecarl", "PASS", f"{copies[0][0]} ({copies[0][1]})"))
    return checks


def _game_checks(config: ForgeConfig) -> list[dict[str, str]]:
    """Skyrim Data discovery and load-order sources. A machine without the game is WARN, never FAIL."""
    checks = []
    data = config.skyrim_data
    if data is None:
        checks.append(_check("skyrim_data", "WARN", "not configured: game-aware commands cannot find Skyrim.esm",
                             'forge config-set skyrim_data "<Skyrim Special Edition folder>\\Data"'))
    elif not data.is_dir():
        checks.append(_check("skyrim_data", "WARN", f"configured folder is missing: {data}", "forge maintain --fix-roots --approve"))
    elif not (data / "Skyrim.esm").is_file():
        checks.append(_check("skyrim_data", "WARN", f"{data} has no Skyrim.esm", 'forge config-set skyrim_data "<Skyrim Special Edition folder>\\Data"'))
    else:
        checks.append(_check("skyrim_data", "PASS", str(data)))
    sources = {"plugins_file": config.plugins_file, "loadorder_file": config.loadorder_file,
               "mo2_profiles_root": config.mo2_profiles_root, "vortex_staging": config.vortex_staging}
    present = 0
    for key, path in sources.items():
        if path is None:
            continue
        if path.exists():
            present += 1
            checks.append(_check(f"load_order:{key}", "PASS", str(path)))
        else:
            checks.append(_check(f"load_order:{key}", "WARN", f"configured path is missing: {path}", "forge maintain --fix-roots --approve"))
    if config.mo2_instance:
        present += 1
        checks.append(_check("load_order:mo2_instance", "PASS", config.mo2_instance))
    if not present:
        local = os.environ.get("LOCALAPPDATA", "")
        default = Path(local) / "Skyrim Special Edition" / "plugins.txt" if local else None
        target = str(default) if default and default.is_file() else "<path to plugins.txt>"
        checks.append(_check("load_order", "WARN", "no plugins.txt, loadorder.txt, MO2 or Vortex source is configured",
                             f'forge config-set plugins_file "{target}" (or pass --mo2-instance to load-order and record-conflicts)'))
    return checks


PACK_SKILLS = PACKAGE.parent / "integrations" / "skyrim-pack" / "skills"
# Files the installer adds to an installed copy that the pack source does not carry.
INSTALL_ONLY_FILES = frozenset({"INSTALLATION.json"})


def skill_digest(folder: Path) -> str:
    """Content hash of one skill folder: sorted relative path + SHA-256 of every file.

    Drift is judged by content, never by a version stamp; installer-added files are left out so
    an untouched installed copy hashes equal to the pack source it came from.
    """
    import hashlib
    rows = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        relative = path.relative_to(folder).as_posix()
        if relative in INSTALL_ONLY_FILES:
            continue
        rows.append(relative + "=" + hashlib.sha256(path.read_bytes()).hexdigest())
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


_HOUSECARL_BACKUP = re.compile(r"\.housecarl-(?:plugin-)?(?:backup|stage)-[0-9a-f]{32}")


def _child_dirs(folder: Path) -> list[Path]:
    try:
        return [child for child in folder.iterdir() if child.is_dir() and not child.is_symlink()]
    except OSError:
        return []


def _file_sha256(path: Path) -> str:
    import hashlib
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _former_skill_digests(pack: Path) -> dict[str, frozenset[str]]:
    """SKILL.md digests of every copy Forge shipped of a skill it no longer ships (former-skill-digests.json)."""
    try:
        doc = json.loads((pack.parent / "former-skill-digests.json").read_text(encoding="utf-8"))
        return {str(name): frozenset(str(item).lower() for item in values) for name, values in doc.get("skills", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def _skill_ledgers() -> list[dict[str, Any]]:
    """The installer's ownership ledgers (scripts/Provider-Skills.ps1): one per provider skills folder."""
    local = os.environ.get("LOCALAPPDATA")
    if not local or not Path(local).is_absolute():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted((Path(local) / "Skyrim-Forge" / "managed-skills").glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and doc.get("schema") == 1 and doc.get("skills_dir"):
            rows.append({**doc, "ledger": str(path)})
    return rows


def _skill_checks(pack: Path | None = None, ledgers: list[dict[str, Any]] | None = None) -> list[dict[str, str]]:
    """Installed pack skills against this Forge's pack source, by content hash, per provider folder.

    Only folders the installer recorded are read. A differing copy is WARN (the installer keeps
    edited copies on purpose), never FAIL: it is the agent's view that is stale, not Forge.
    """
    pack = PACK_SKILLS if pack is None else pack
    ledgers = _skill_ledgers() if ledgers is None else ledgers
    if not pack.is_dir():
        return [_check("skills", "PASS", "no pack source beside this Forge (wheel install); skill drift not checked")]
    if not ledgers:
        return [_check("skills", "PASS", "no provider skill installs recorded (optional)")]
    source = {folder.name: skill_digest(folder) for folder in sorted(pack.iterdir())
              if folder.is_dir() and (folder / "SKILL.md").is_file()}
    checks: list[dict[str, str]] = []
    seen: set[str] = set()
    for ledger in ledgers:
        root = Path(str(ledger["skills_dir"]))
        key = os.path.normcase(str(root))
        if key in seen:
            continue
        seen.add(key)
        provider = str(ledger.get("provider") or root.parent.name)
        name = f"skills:{provider.lower()}"
        fix = f"Run Install-Skyrim-Pack.ps1 -Provider {provider} from the Forge install folder (edited copies stay unless -ReplaceEdited)"
        if not root.is_dir():
            ledger_path = ledger.get("ledger") or "its ledger in %LOCALAPPDATA%\\Skyrim-Forge\\managed-skills"
            checks.append(_check(name, "WARN", f"recorded skills folder no longer exists: {root}",
                                 f"Run forge maintain --apply --approve, or delete {ledger_path} (nothing is installed there any more)"))
            continue
        nested = root / "housecarl" / "skills"
        twice = sorted(folder.name for folder in nested.iterdir()
                       if (folder / "SKILL.md").is_file() and (root / folder.name / "SKILL.md").is_file()) if nested.is_dir() else []
        if twice:
            # houseCARL's plugin owns these names; a top-level copy Forge once shipped is retired by
            # the installer (edited or not, kept recoverable), anything else is the user's to remove.
            former = _former_skill_digests(pack)
            ours = [skill for skill in twice if _file_sha256(root / skill / "SKILL.md") in former.get(skill, ())]
            theirs = [skill for skill in twice if skill not in ours]
            fixes = []
            if ours:
                fixes.append(f"Run Install-Skyrim-Pack.ps1 -Provider {provider} from the Forge install folder: it moves the "
                             f"Forge-shipped top-level cop{'y' if len(ours) == 1 else 'ies'} ({', '.join(ours[:5])}) to "
                             f"{root.parent / '.skyrim-forge-skill-work'}\\retired-<name>-*, edits included")
            if theirs:
                fixes.append(f"remove or rename the top-level {', '.join(theirs[:5])} by hand (Forge never shipped "
                             f"{'it' if len(theirs) == 1 else 'them'}); housecarl:<name> is the current copy")
            checks.append(_check(f"{name}:housecarl", "WARN",
                                 f"{len(twice)} houseCARL skill(s) listed twice, top-level and as housecarl:<name>: " + ", ".join(twice[:5]),
                                 "; ".join(fixes)))
        leftovers = sorted(str(folder) for owner in _child_dirs(root) for folder in _child_dirs(owner)
                           if _HOUSECARL_BACKUP.fullmatch(folder.name))
        if leftovers:
            checks.append(_check(f"{name}:housecarl-backups", "WARN",
                                 f"{len(leftovers)} houseCARL backup or stage folder(s) inside the skills folder: " + ", ".join(leftovers[:3]),
                                 "Run Install-HouseCarl.ps1 from the Forge install folder: it moves them to "
                                 "%LOCALAPPDATA%\\Skyrim-Forge\\backups\\housecarl and keeps the newest of each kind"))
        drifted, missing = [], []
        for skill, digest in source.items():
            target = root / skill
            if not target.is_dir():
                missing.append(skill)
            elif skill_digest(target) != digest:
                drifted.append(skill)
        if not drifted and not missing:
            checks.append(_check(name, "PASS", f"{len(source)} pack skills match by content hash"))
            continue
        parts = []
        if drifted:
            parts.append(f"{len(drifted)} differ: " + ", ".join(drifted[:5]) + (" ..." if len(drifted) > 5 else ""))
        if missing:
            parts.append(f"{len(missing)} missing: " + ", ".join(missing[:5]) + (" ..." if len(missing) > 5 else ""))
        checks.append(_check(name, "WARN", f"{root}: " + "; ".join(parts), fix))
    return checks


def doctor(config: ForgeConfig) -> dict[str, Any]:
    core = []
    core.append({"check": "workspace_root", "status": "PASS" if config.workspace_root.is_dir() else "FAIL", "path": str(config.workspace_root)})
    core.append({"check": "config", "status": "PASS" if config.config_path.is_file() else "FAIL", "path": str(config.config_path)})
    virtualenv = virtualenv_status()
    if virtualenv["status"] == "FAIL":
        core.append({"check": "virtualenv", "status": "FAIL", "code": virtualenv.get("code", ""), "path": virtualenv.get("prefix", "")})
    skyrim_ok = bool(config.skyrim_data and config.skyrim_data.is_dir())
    tools = {name: tool_status(config, name) for name in config.tools}
    xedit_ready = bool(tools["xedit"].get("exists") and tools["xedit"].get("hash_match", True))
    mo2_ready = bool(tools["mo2"].get("exists"))
    plugin_write_ready = config.workspace_root.is_dir()
    toolchain = toolchain_status(config)
    groups = {"payload": _group(_payload_checks(config, core, virtualenv)),
              "toolchain": _group(_toolchain_checks(config, tools, toolchain)),
              "game": _group(_game_checks(config)),
              "skills": _group(_skill_checks())}
    failures = [{"check": item["check"], "group": group, "cause": item["detail"], "fix": item["fix"]}
                for group, body in groups.items() for item in body["checks"] if item["status"] == "FAIL"]
    return {
        "product": "Skyrim Forge",
        "version": VERSION,
        # `result` is FAIL only when a core check fails: the workspace folder is missing, config.toml is
        # missing, or the venv's base interpreter is gone. That rule predates the groups and is kept as is,
        # so `result` is never stricter than before. Group checks report by cause: optional tools, SDKs and
        # the game are WARN at most; a FAIL outside core (hash mismatch, damaged payload) is listed in
        # `failures` without changing `result`.
        "result": "PASS" if all(item["status"] == "PASS" for item in core) else "FAIL",
        "groups": groups,
        "failures": failures,
        "core": core,
        "read_only_ready": config.workspace_root.is_dir(),
        "plugin_write_ready": plugin_write_ready,
        "skyrim_data_ready": skyrim_ok,
        "xedit_automation_ready": config.allow_external_processes and xedit_ready,
        "mo2_automation_ready": config.allow_external_processes and mo2_ready,
        "external_processes_enabled": config.allow_external_processes,
        "ui_automation_enabled": config.allow_ui_automation,
        "virtualenv": virtualenv,
        "tools": tools,
        "toolchain": toolchain,
        "warnings": config.load_warnings,
    }


SUMMARY_ROWS = 16   # failure and warning rows together
SUMMARY_TEXT = 150  # characters per detail/cause/fix


def summarize_doctor(report: dict[str, Any]) -> dict[str, Any]:
    """The bounded default doctor answer (`forge doctor`); `forge doctor --full` prints `report` whole.

    Keeps every key a caller gates on (result, read_only_ready, failures, groups) and replaces the
    tool rows and toolchain catalog with per-group counts plus the non-PASS checks, each with its fix.
    Failures come first, then warnings, SUMMARY_ROWS rows in all, each text clipped, so the answer
    stays under 8 KB however many tools are configured (tests/test_doctor_groups.py).
    """
    def clip(value: Any) -> str:
        text = str(value or "")
        return text if len(text) <= SUMMARY_TEXT else text[:SUMMARY_TEXT - 3] + "..."

    groups: dict[str, Any] = {}
    attention: list[dict[str, str]] = []
    for name, body in report.get("groups", {}).items():
        counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
        for item in body.get("checks", []):
            counts[item["status"]] = counts.get(item["status"], 0) + 1
            if item["status"] == "WARN":
                attention.append({"check": item["check"], "group": name, "detail": clip(item.get("detail")), "fix": clip(item.get("fix"))})
        groups[name] = {"status": body.get("status"), "pass": counts["PASS"], "warn": counts["WARN"], "fail": counts["FAIL"]}
    failures = [{key: clip(value) for key, value in row.items()} for row in report.get("failures", [])]
    shown_failures = failures[:SUMMARY_ROWS]
    shown_warnings = attention[:max(0, SUMMARY_ROWS - len(shown_failures))]
    summary: dict[str, Any] = {
        "product": report.get("product"), "version": report.get("version"), "result": report.get("result"),
        "failures": shown_failures, "warn_checks": shown_warnings, "groups": groups,
        "read_only_ready": report.get("read_only_ready"), "plugin_write_ready": report.get("plugin_write_ready"),
        "skyrim_data_ready": report.get("skyrim_data_ready"),
        "external_processes_enabled": report.get("external_processes_enabled"),
        "warnings": [clip(item) for item in (report.get("warnings") or [])][:4],
        "detail_hint": "forge doctor --full prints every check's detail, the tool rows and the toolchain catalog",
    }
    hidden = len(failures) + len(attention) - len(shown_failures) - len(shown_warnings)
    if hidden:
        summary["more"] = f"{hidden} more failure/warning rows; forge doctor --full lists them"
    return summary


def discover_tools(config: ForgeConfig) -> dict[str, str]:
    roots = [path for path in (config.tool_vault_root, config.tools_root, Path("C:/Modding"), Path("C:/Games"), Path("C:/Program Files"), Path("C:/Program Files (x86)")) if path and path.exists()]
    names = {
        "xedit": ["SSEEdit64.exe", "SSEEdit.exe"],
        "mo2": ["ModOrganizer.exe"],
        "loot": ["LOOT.exe"],
        "wrye_bash": ["Wrye Bash.exe", "WryeBash.exe"],
        "creation_kit": ["CreationKit.exe"],
        "ckpe_loader": ["ckpe_loader.exe"],
        "papyrus_compiler": ["PapyrusCompiler.exe"],
        "archive": ["Archive.exe", "7z.exe", "7zz.exe"],
        "bsarch": ["BSArch.exe"],
        "champollion": ["Champollion.exe"],
        "synthesis_cli": ["Synthesis.Bethesda.CLI.exe"],
        "synthesis_gui": ["Synthesis.exe"],
        "deadmesh_cli": ["dmscan.exe"],
        "deadmesh_gui": ["DeadMesh.exe"],
        "audio_xwma_encode": ["xWMAEncode.exe"],
        "audio_lip_generate": ["FaceFXWrapper.exe", "LipGen.exe"],
        "resaverpp_cli": ["resaverpp-cli.exe"],
        "resaverpp_gui": ["ReSaverPP.exe"],
        "pgpatcher": ["PGPatcher.exe"],
        "pgtools": ["pgtools.exe"],
        "easynpc": ["EasyNPC.exe"],
        "clibdt": ["ClibDT.exe"],
        "texture_analyzer": ["TextureAnalyzer.exe"],
        "bethini": ["Bethini.exe"],
        "pca_se": ["PCA SE.exe"],
        "caprica": ["Caprica.exe"],
        "spriggit": ["Spriggit.CLI.exe"],
        "blender": ["blender.exe"],
        "hkxcmd": ["hkxcmd.exe"],
        "cmake": ["cmake.exe", "cmake"],
        "xmake": ["xmake.exe", "xmake"],
        "vcpkg": ["vcpkg.exe", "vcpkg"],
        "ninja": ["ninja.exe", "ninja"],
    }
    found = {}
    # MO2's Python plugin is evidence of an installed plugin, never a standalone CLI.
    if config.tools_root:
        for candidate in (config.tools_root / "NIF Analyzer" / "__init__.py", config.tools_root / "__init__.py"):
            if candidate.is_file():
                text=candidate.read_text(encoding="utf-8-sig")
                if "createPlugin" in text and "mobase.IPluginTool" in text and "NifAnalyzer" in text:
                    found["nif_analyzer_mo2_plugin"]=str(candidate.parent)
    index = index_executables(roots, [name for group in names.values() for name in group])
    for name, executable_names in names.items():
        path = discover_executable(executable_names, roots, index)
        if path:
            found[name] = str(path)
    # The Creation Kit's own compiler beside the game is the authority; copies elsewhere are older or unknown.
    game = config.skyrim_data.parent if config.skyrim_data else None
    for name, relative in (("creation_kit", "CreationKit.exe"), ("papyrus_compiler", "Papyrus Compiler/PapyrusCompiler.exe"),
                           ("audio_xwma_encode", "Tools/Audio/xwmaencode.exe"), ("audio_lip_generate", "Tools/LipGen/LipGenerator/LipGenerator.exe")):
        if game and (game / relative).is_file():
            found[name] = str((game / relative).resolve())
    return found
