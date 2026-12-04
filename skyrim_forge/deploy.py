"""Deploy a mod folder into the game's Data (or a mod-manager mod folder with `to`) for testing, and undo it.

Dry run unless approved. Every approved deploy writes a receipt beside the Forge configuration
(deploy/<id>-<target>.json) listing each file it wrote with its SHA-256 and any backup it took.
A file this receipt does not own is never replaced unless `force` (which backs it up first). Files are replaced
by rename, so a file a mod manager hard-linked from its staging folder is never changed in staging.
Undeploy removes exactly what the receipt lists and restores the backups. A file changed since deploy (SPID, for one,
re-saves every _DISTR.ini it loads) is skipped and reported with both hashes, and the result is PARTIAL, unless
`force_restore` restores the original anyway. A backed-up original that was a hard link (a mod manager's staging copy)
is re-linked to its recorded other name when that file still has the backed-up content; otherwise it is copied back
and the action says `hardlink_not_restored`.
Development files (fomod/, .git, __pycache__, *.bak, Forge receipts) are never deployed.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from .config import ForgeConfig
from .errors import SafetyError, ValidationError
from .strictjson import load
from .util import json_dump, sha256_file, utc_now

SKIP_PARTS = {"fomod", ".git", "__pycache__", ".forge"}
SKIP_SUFFIXES = {".bak", ".tmp"}


def _home(config: ForgeConfig) -> Path:
    return config.config_path.parent / "deploy"


def _target(config: ForgeConfig, to: str | None) -> Path:
    if to:
        target = Path(to)
    elif config.skyrim_data:
        target = config.skyrim_data
    else:
        raise ValidationError("No target: set paths.skyrim_data or pass --to <mod folder>")
    if not target.is_dir():
        raise ValidationError(f"Deploy target is not a folder: {target}")
    return target.resolve()


def _receipt(config: ForgeConfig, mod_id: str, target: Path) -> Path:
    tag = "data" if target.name.casefold() == "data" else "to-" + re.sub(r"[^A-Za-z0-9]", "", target.name)[:40]
    return _home(config) / f"{mod_id}-{tag}.json"


def _mod_id(source: Path, explicit: str | None) -> str:
    value = explicit or source.name
    clean = re.sub(r"[^A-Za-z0-9_.-]", "_", value).strip("._")
    if not clean:
        raise ValidationError("Give an --id made of letters, digits, dot, dash or underscore")
    return clean


def _link_names(path: Path) -> list[str]:
    """Every name of a hard-linked file except `path` itself, read from NTFS (FindFirstFileNameW).

    Returns [] off Windows or when the volume cannot list them; a link count alone never yields a second path,
    so nothing is guessed."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.FindFirstFileNameW.restype = wintypes.HANDLE
        kernel.FindFirstFileNameW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR]
        kernel.FindNextFileNameW.restype = wintypes.BOOL
        kernel.FindNextFileNameW.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR]
        kernel.FindClose.argtypes = [wintypes.HANDLE]
        kernel.GetVolumePathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
        volume = ctypes.create_unicode_buffer(32768)
        if not kernel.GetVolumePathNameW(str(path), volume, 32768):
            return []
        root = volume.value.rstrip("\\/")
        buffer = ctypes.create_unicode_buffer(32768); size = wintypes.DWORD(32768)
        handle = kernel.FindFirstFileNameW(str(path), 0, ctypes.byref(size), buffer)
        if handle in (None, wintypes.HANDLE(-1).value):
            return []
        names = []
        try:
            while True:
                names.append(root + buffer.value)  # buffer is volume-relative: \dir\file
                size = wintypes.DWORD(32768)
                if not kernel.FindNextFileNameW(handle, ctypes.byref(size), buffer):
                    break
        finally:
            kernel.FindClose(handle)
    except (OSError, AttributeError, ValueError):
        return []
    own = os.path.normcase(os.path.abspath(path))
    return [name for name in names if os.path.normcase(os.path.abspath(name)) != own]


def _hardlink_record(path: Path) -> dict[str, Any]:
    """What undeploy needs to re-link a backed-up original: its other names (when the file system lists them)."""
    try:
        links = path.stat().st_nlink
    except OSError:
        return {}
    if links <= 1:
        return {}
    record: dict[str, Any] = {"was_hardlink": True, "link_count": links}
    names = _link_names(path)
    if names:
        record["link_targets"] = names
    return record


def _replace_with_copy(source: Path, dst: Path) -> None:
    """Copy by rename so a hard link at `dst` is detached, never written through."""
    temp = dst.with_name(dst.name + ".forge-tmp")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, temp)
    os.replace(temp, dst)


def _restore(entry: dict[str, Any], dst: Path, row: dict[str, Any]) -> None:
    """Put the backed-up original back at `dst`, re-linking it when it was a hard link and its other name still matches."""
    backup = Path(entry["backup"])
    if not entry.get("was_hardlink"):
        _replace_with_copy(backup, dst)
        return
    wanted = entry.get("backup_sha256") or sha256_file(backup)
    reason = "receipt lists no other name for the file"
    for name in entry.get("link_targets") or []:
        target = Path(name)
        if not target.is_file():
            reason = f"link target is gone: {target}"
            continue
        if sha256_file(target) != wanted:
            reason = f"link target content differs from the backup: {target}"
            continue
        temp = dst.with_name(dst.name + ".forge-tmp")
        try:
            if temp.exists():
                temp.unlink()
            os.link(target, temp)
            os.replace(temp, dst)
        except OSError as exc:
            reason = f"could not hard-link {target}: {exc}"
            if temp.exists():
                temp.unlink()
            continue
        row["hardlink"] = "hardlink_restored"; row["link_target"] = str(target)
        return
    _replace_with_copy(backup, dst)
    row["hardlink"] = "hardlink_not_restored"; row["hardlink_reason"] = reason + "; restored by copy"


def payload(source: Path) -> list[tuple[str, Path]]:
    rows = []
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        if any(part.casefold() in SKIP_PARTS for part in relative.parts) or path.suffix.casefold() in SKIP_SUFFIXES:
            continue
        rows.append((relative.as_posix(), path))
    if not rows:
        raise ValidationError(f"{source} has no files to deploy")
    return rows


def deploy(config: ForgeConfig, source: Path, *, to: str | None = None, mod_id: str | None = None, approved: bool = False, force: bool = False) -> dict[str, Any]:
    source = source.resolve(strict=True)
    target = _target(config, to)
    if target == source or source in target.parents or target in source.parents:
        raise SafetyError("Source and target overlap; deploy from a separate mod folder")
    identity = _mod_id(source, mod_id)
    receipt_path = _receipt(config, identity, target)
    old = load(receipt_path) if receipt_path.is_file() else {"files": {}}
    actions, refused = [], []
    for relative, src in payload(source):
        dst = target / relative
        owned = relative in old["files"]
        if dst.exists():
            current = sha256_file(dst)
            if owned and current == old["files"][relative]["sha256"]:
                action = "same" if current == sha256_file(src) else "update"
            elif owned:
                action = "update-changed"
            elif force:
                action = "overwrite-backup"
            else:
                refused.append(relative)
                continue
        else:
            action = "create"
        actions.append({"file": relative, "action": action})
    report: dict[str, Any] = {"result": "PASS", "id": identity, "source": str(source), "target": str(target), "dry_run": not approved,
                              "actions": actions, "refused": refused, "receipt": str(receipt_path)}
    if refused:
        report["refused_reason"] = "exists and this deploy does not own it; pass --force to back it up and replace it"
    if not approved:
        report["hint"] = "rerun with --approve to copy; a mod manager's next deployment may revert direct Data changes"
        return report
    if refused and not force:
        raise SafetyError(f"{len(refused)} file(s) exist that this deploy does not own; review them or pass --force")
    stamp = utc_now().replace(":", "").replace("-", "")
    backups = _home(config) / "backups" / identity / stamp
    serial = 1
    while backups.exists():  # two deploys in one second must not share a folder: the second would overwrite the first backup
        serial += 1
        backups = _home(config) / "backups" / identity / f"{stamp}-{serial}"
    record = {"schema": "skyrim-forge-deploy/1", "id": identity, "source": str(source), "target": str(target), "time": utc_now(), "files": dict(old["files"])}
    for row in actions:
        if row["action"] == "same":
            continue
        relative = row["file"]
        src, dst = source / relative, target / relative
        if dst.exists() and row["action"] in ("overwrite-backup", "update-changed"):
            backup = backups / relative
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, backup)
            entry = record["files"].setdefault(relative, {})
            if row["action"] == "update-changed":
                # Forge's own earlier copy, changed by the game or by hand: kept for reference only. `backup` stays
                # the file that was there before the first deploy, so undeploy still restores the original.
                entry["changed_backup"] = str(backup)
            else:
                entry["backup"] = str(backup); entry["backup_sha256"] = sha256_file(backup)
            if row["action"] == "overwrite-backup":
                # read before os.replace below drops this name from the link set; update-changed backs up Forge's own copy
                entry.update(_hardlink_record(dst))
        dst.parent.mkdir(parents=True, exist_ok=True)
        temp = dst.with_name(dst.name + ".forge-tmp")
        shutil.copy2(src, temp)
        os.replace(temp, dst)  # rename: never writes through a hard link into a manager's staging copy
        record["files"][relative] = {**record["files"].get(relative, {}), "sha256": sha256_file(dst)}
        json_dump(receipt_path, record)  # after every file, so an interrupted deploy can still be undone
    json_dump(receipt_path, record)
    report["written"] = sum(1 for row in actions if row["action"] != "same")
    return report


def undeploy(config: ForgeConfig, source_or_id: str, *, to: str | None = None, approved: bool = False,
             force_restore: bool = False) -> dict[str, Any]:
    """Undo a deploy from its receipt. Every file left in place is listed in `skipped` with its reason and hashes and
    makes the result PARTIAL (exit 1); `force_restore` restores files changed since deploy instead of skipping them.
    Receipts written before backup_sha256 / was_hardlink existed are read the same way, minus the re-link."""
    target = _target(config, to)
    identity = _mod_id(Path(source_or_id), None)
    receipt_path = _receipt(config, identity, target)
    if not receipt_path.is_file():
        raise ValidationError(f"No deploy receipt for {identity} at {target}; nothing to undo")
    record = load(receipt_path)
    plan: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for relative, entry in record["files"].items():
        dst = target / relative
        expected = entry.get("sha256")
        found = sha256_file(dst) if dst.is_file() else None
        row: dict[str, Any] = {"file": relative, "action": "restore" if entry.get("backup") else "remove"}
        if entry.get("backup") and not Path(entry["backup"]).is_file():
            skipped.append({"file": relative, "reason": "backup_missing", "backup": entry["backup"],
                            "expected_sha256": expected, "found_sha256": found})
            continue
        if found and expected and found != expected:
            if not force_restore:
                skipped.append({"file": relative, "reason": "changed_since_deploy", "expected_sha256": expected, "found_sha256": found})
                continue
            row.update({"changed_since_deploy": True, "expected_sha256": expected, "found_sha256": found})
        if entry.get("was_hardlink"):
            row["was_hardlink"] = True
        plan.append(row)
    skipped_files = {row["file"] for row in skipped}
    report: dict[str, Any] = {"result": "PARTIAL" if skipped else "PASS", "id": identity, "target": str(target),
                              "dry_run": not approved, "force_restore": force_restore, "actions": plan, "skipped": skipped,
                              "skipped_changed": [row["file"] for row in skipped if row["reason"] == "changed_since_deploy"],
                              "receipt": str(receipt_path)}
    if skipped:
        report["hint"] = ("skipped files stay in place and in the receipt; rerun with --force-restore --approve to restore the "
                          "originals over files changed since deploy" if report["skipped_changed"] else
                          "skipped files stay in place and in the receipt")
    if not approved:
        return report
    for row in plan:
        dst, entry = target / row["file"], record["files"][row["file"]]
        if row["action"] == "restore":
            _restore(entry, dst, row)
        elif dst.is_file():
            dst.unlink()
            parent = dst.parent
            while parent != target and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir(); parent = parent.parent
    if skipped:
        record["files"] = {key: value for key, value in record["files"].items() if key in skipped_files}
        json_dump(receipt_path, record)
    else:
        receipt_path.unlink()
    report["done"] = True
    return report
