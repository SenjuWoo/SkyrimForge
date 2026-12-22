"""Read the logs of the last game launch and say which SKSE plugins failed and what else went wrong.

`skse64.log` states for every DLL whether SKSE loaded it. The other logs in the same folder belong to single
plugins, in formats their authors chose, so Forge only collects lines marked error or critical, groups the
repeats, and adds a meaning where the text comes from a known source. A marked line is what its author marked:
some plugins log ordinary progress as critical.

SKSE wording checked against ianpatt/skse64 `PluginManager.cpp`; the Address Library texts against
CommonLibSSE-NG `src/REL/IDDB.cpp`.
"""

from __future__ import annotations

import ctypes
import os
import re
import struct
import time
from pathlib import Path
from typing import Any

from .errors import ValidationError

MAX_BYTES = 64 * 1024 * 1024
EARLIER = 12 * 3600
ROTATED = re.compile(r"(?i)(?:\.\d+|[.\-_ ]prev(?:ious)?|[.\-_ ]old|[.\-_ ]bak)$")
# The word anywhere near the start, or spdlog's one-letter level inside the leading brackets. "[ C]" with a
# space is a load-order index in a crash log, not a level.
MARKED = re.compile(r"\[\s*(?i:critical|error|err|fatal)\s*\]|^\s*(?i:error|fatal|critical)\b|^\s*(?:\[[^\]]*\]\s*)*\[[CE]\]")
SKSE_VERSION = re.compile(r"initialize \(version = (\d+\.\d+\.\d+) ([0-9A-Fa-f]{8})")
SKSE_STATE = re.compile(r"^plugin (.+?\.dll) \(([0-9A-Fa-f]{8}) (.*) ([0-9A-Fa-f]{8})\) (.+?)(?: (\d+))? \(handle \d+\)\s*$", re.I)

# SKSE's reason, what it means and what fixes it.
REFUSALS: tuple[tuple[str, str], ...] = (
    ("address library needs to be updated", "Address Library for this game version is not installed: Data\\SKSE\\Plugins\\versionlib-<game version>.bin is missing."),
    ("incompatible with current version of the game", "The DLL was built for other game versions. Install the build for this runtime, or rebuild it with Address Library support."),
    ("must be recompiled for new address library", "The DLL uses the Address Library format from before 1.6.629. It needs a newer build."),
    ("only compatible with versions earlier than 1.6.629", "The DLL's structure layout is from before 1.6.629. It needs a newer build."),
    ("requires newer script extender", "The installed SKSE is older than the DLL asks for."),
    ("LE plugin cannot be used with SE", "A 32-bit Oldrim DLL. It needs an SE/AE port."),
    ("reported as incompatible", "The DLL's own load function returned false. Its log in this folder has the reason."),
    ("fatal error occurred", "The DLL crashed while SKSE loaded or checked it. Its log in this folder has the last step it reached."),
    ("crashed during postload", "The DLL crashed in its post-load message handler."),
    ("bad version data", "The exported SKSEPlugin_Version structure is malformed."),
    ("no name specified", "The exported SKSEPlugin_Version structure has no plugin name."),
    ("unsupported version independence method", "The DLL declares a version-independence flag this SKSE does not know. SKSE may be too old."),
)
WINDOWS_ERRORS = {
    "126": "Windows error 126: a DLL it imports is missing (often the Visual C++ runtime or another mod's DLL). `forge skse-audit-imports` lists them.",
    "127": "Windows error 127: a DLL it imports is present but lacks a function it needs, so that dependency is the wrong version.",
    "193": "Windows error 193: not a 64-bit DLL.",
    "1114": "Windows error 1114: its DllMain failed.",
}
HINTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"Failed to find the id within the address library", re.I), "This DLL asks for an address the installed Address Library does not have: it does not support this game version."),
    (re.compile(r"Failed to locate an appropriate address library", re.I), "Address Library for this game version is not installed."),
    (re.compile(r"\.ini failed to load, feature disabled", re.I), "Community Shaders did not find this feature's Data\\Shaders\\Features\\<name>.ini, so the feature is not installed. Normal for a feature nobody installed."),
    (re.compile(r"Failed to parse entry \[", re.I), "SPID or KID skipped this line. `forge lint <config>` names the wrong field."),
    (re.compile(r"outside \.text", re.I), "A hook target was not in the game's code section, so the plugin backed off. The log does not prove which mod or version is at fault."),
)
ANY_HINT = re.compile("|".join(pattern.pattern for pattern, _ in HINTS), re.I)


def default_folder() -> Path | None:
    """The SKSE log folder in the user's real Documents folder, which may be redirected."""
    documents = [Path.home() / "Documents"]
    if os.name == "nt":
        personal = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, personal) == 0:  # CSIDL_PERSONAL
            documents.insert(0, Path(personal.value))
    found = [folder / "My Games" / game / "SKSE" for folder in documents
             for game in ("Skyrim Special Edition", "Skyrim Special Edition GOG", "Skyrim VR")]
    logs = [folder / name for folder in found for name in ("skse64.log", "sksevr.log") if (folder / name).is_file()]
    return max(logs, key=lambda log: log.stat().st_mtime).parent if logs else None


def _lines(path: Path) -> list[str]:
    with path.open("rb") as handle:
        size = path.stat().st_size
        if size > MAX_BYTES:
            handle.seek(size - MAX_BYTES)
        return handle.read(MAX_BYTES).decode("utf-8", errors="replace").splitlines()


def _runtime(packed: str) -> str:
    value = struct.unpack(">I", bytes.fromhex(packed))[0]
    return f"{value >> 24}.{value >> 16 & 0xFF}.{value >> 4 & 0xFFF}" + (f".{value & 0xF}" if value & 0xF else "")


def _refusal(status: str, code: str | None) -> str:
    if status.casefold().startswith("couldn't load plugin"):
        return WINDOWS_ERRORS.get(code or "", f"Windows could not load the DLL (error {code}).")
    return next((meaning for text, meaning in REFUSALS if text.casefold() in status.casefold()),
                "SKSE refused the DLL with the reason shown.")


def _group(line: str) -> str:
    """One key for lines that differ only in time, numbers, addresses or the name after the last colon."""
    text = re.sub(r"^\s*(?:\[[^\]]*\]\s*)+", "", line)
    head, colon, _ = text.rpartition(": ")
    text = head if colon and len(head) >= 12 else text
    return re.sub(r"'[^']*'|\"[^\"]*\"|0x[0-9A-Fa-f]+|\b[0-9A-Fa-f]*\d[0-9A-Fa-f]*\b", "#", text).strip()


def _scan(path: Path) -> dict[str, Any] | None:
    groups: dict[str, dict[str, Any]] = {}
    marked = 0
    for number, line in enumerate(_lines(path), 1):
        hint = next(meaning for pattern, meaning in HINTS if pattern.search(line)) if ANY_HINT.search(line) else None
        if not hint and not MARKED.search(line[:160]):
            continue
        marked += 1
        row = groups.setdefault(hint or _group(line), {"count": 0, "line": number, "text": line.strip()[:240]})
        row["count"] += 1
        if hint:
            row["meaning"] = hint
    if not groups:
        return None
    ordered = sorted(groups.values(), key=lambda row: ("meaning" not in row, -row["count"]))
    return {"log": path.name, "lines": marked, "kinds": len(ordered), "top": ordered}


def analyze(folder: Path, *, plugin: str | None = None, full: bool = False) -> dict[str, Any]:
    """Report the last launch recorded in one SKSE log folder. Read-only."""
    main = next((folder / name for name in ("skse64.log", "sksevr.log") if (folder / name).is_file()), None)
    if main is None:
        raise ValidationError(f"No skse64.log in {folder}. Start the game through skse64_loader.exe once, or pass the SKSE log folder "
                              "(Documents\\My Games\\Skyrim Special Edition\\SKSE).")
    version = runtime = None
    checked = loaded = 0
    not_loaded: list[dict[str, Any]] = []
    support: list[str] = []
    states: dict[str, str] = {}
    for line in _lines(main):
        if line.startswith("checking plugin "):
            checked += 1
        elif match := SKSE_VERSION.search(line):
            version, runtime = match.group(1), _runtime(match.group(2))
        elif match := SKSE_STATE.match(line):
            dll, status, code = match.group(1), match.group(5), match.group(6)
            states[dll.casefold()] = status
            if status.casefold() == "loaded correctly":
                loaded += 1
            elif status.casefold() == "no version data":
                support.append(dll)
            else:
                row = {"dll": dll, "status": status, "meaning": _refusal(status, code)}
                if code and code != "0":
                    row["windows_error"] = int(code)
                not_loaded.append(row)
    launched = main.stat().st_mtime
    others = [path for path in folder.glob("*.log") if path != main and not ROTATED.search(path.stem)]
    crashes = sorted(path.name for path in others if path.name.casefold().startswith("crash-")
                     and path.stat().st_mtime >= launched - 600)
    others = [path for path in others if not path.name.casefold().startswith("crash-")]
    current = [path for path in others if path.stat().st_mtime >= launched - EARLIER]
    report: dict[str, Any] = {
        "result": "FAIL" if not_loaded else "PASS",
        "folder": str(folder),
        "last_launch": {"skse": version, "game": runtime, "log_written": time.strftime("%Y-%m-%d %H:%M", time.localtime(launched)),
                        "dlls_checked": checked, "loaded": loaded},
        "not_loaded": not_loaded,
        "no_skse_export": support,
        "evidence": "SKSE's own load verdicts are exact. Lines from other logs are what each plugin marked as error or critical; "
                    "read the log before blaming a mod.",
    }
    if crashes:
        report["crash_logs"] = crashes
        report["crash_note"] = "The last launch ended in a crash. Read these first; the skyrim-crash-diagnostics skill has the method."
    if support:
        report["no_skse_export_note"] = "SKSE skips a DLL without SKSEPlugin_Version. Normal for a helper library; a defect if it is meant to be a plugin."
    if plugin:
        wanted = plugin.casefold().removesuffix(".dll").removesuffix(".log")
        dlls = {dll: state for dll, state in states.items() if wanted in dll}
        logs = [path for path in others if wanted in path.stem.casefold()]
        report["plugin"] = {"name": plugin, "skse": dlls or "SKSE did not list a DLL with this name: it is not deployed to Data\\SKSE\\Plugins.",
                            "logs": [path.name for path in logs] or "No log with this name in the folder."}
        report["not_loaded"] = [row for row in not_loaded if wanted in row["dll"].casefold()]
        report["no_skse_export"] = [dll for dll in support if wanted in dll.casefold()]
        if not report["no_skse_export"]:
            report.pop("no_skse_export_note", None)
        report["result"] = "FAIL" if report["not_loaded"] or not dlls else "PASS"
        if logs:
            newest = max(logs, key=lambda path: path.stat().st_mtime)
            report["plugin"]["tail"] = {"log": newest.name, "lines": [line[:300] for line in _lines(newest)[-40:]]}
        current = logs
    rows = [row for path in sorted(current, key=lambda path: path.name.casefold()) if (row := _scan(path))]
    rows.sort(key=lambda row: ("meaning" not in row["top"][0], -row["lines"]))
    shown = rows if full or plugin else rows[:15]
    for row in shown:
        row["top"] = row["top"] if full else row["top"][:5 if plugin else 2]
    report["logs_with_errors"] = shown
    report["scanned"] = {"logs": len(current), "with_errors": len(rows), "from_earlier_launches": len(others) - len(current) if not plugin else 0}
    if len(rows) > len(shown):
        report["next"] = f"{len(rows) - len(shown)} more logs have marked lines: add --full, or --plugin <name> for one plugin."
    return report


def self_test() -> dict[str, Any]:
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        (folder / "skse64.log").write_text(
            "SKSE64 runtime: initialize (version = 2.2.8 01064920 01DD8F466D06EFB1, os = 6.2 (9200))\n"
            "checking plugin Good.dll\nplugin Good.dll (00000001 Good 01000000) loaded correctly (handle 1)\n"
            "checking plugin Bad.dll\nplugin Bad.dll (00000001 Bad 01000000) couldn't load plugin 126 (handle 0)\n", encoding="utf-8")
        report = analyze(folder)
        good = (report["result"], report["last_launch"]["game"], report["last_launch"]["loaded"],
                report["not_loaded"][0]["windows_error"]) == ("FAIL", "1.6.1170", 1, 126)
    return {"result": "PASS" if good else "FAIL"}
