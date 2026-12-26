"""The corresponding-source archive of an SKSE plugin that links CommonLibSSE-NG.

GPL-3.0-or-later section 6 asks whoever ships the DLL to offer the source it was built from: the plugin's own
source, the build scripts and the exact library revisions. The archive holds the project's files, a manifest
with their hashes and the CommonLib commit, and build steps; CommonLib itself stays at its public repository.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from .errors import SafetyError, ValidationError
from .native import COMMONLIB, audit_binary, audit_project
from .release import FIXED_TIME
from .safety import reject_symlink_chain, require_approval, require_within, validate_filename
from .util import promote, sha256_bytes, sha256_file

TOOL_FOLDERS = {".git", ".vs", ".vscode", ".idea", ".cache", "vcpkg_installed", "__pycache__"}
BUILD_FOLDERS = {"build", "out", "bin", "obj", "dist"}  # only beside CMakeLists.txt: deeper down the name can be the author's
SOURCE_SUFFIXES = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".inl", ".ixx", ".asm", ".cmake"}
BUILT_SUFFIXES = {".dll", ".exe", ".pdb", ".lib", ".exp", ".ilk", ".obj", ".o", ".idb", ".pch", ".zip", ".7z", ".rar", ".user", ".log"}
KEY_NAMES = re.compile(r"(^\.env($|\.)|\.(env|pem|pfx|p12|key|snk|ppk|jks|keystore)$|^[._](npmrc|netrc|pypirc|git-credentials)$)", re.I)
SSH_KEY = re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(?![a-z0-9])", re.I)
# Files that hold plain values; code, meshes and documentation may be called token.cs or secret_room.nif.
VALUE_SUFFIXES = {"", ".txt", ".json", ".toml", ".ini", ".cfg", ".conf", ".config", ".yaml", ".yml", ".xml", ".csv", ".properties",
                  ".bak", ".old", ".backup"}
SECRET_PHRASE = re.compile(r"credential|passw(or)?d|(api|access|private|secret)keys?|clientsecret|serviceaccount|(access|auth|bearer|refresh|github|nexus)token")
# token.txt, github_token.txt, my-secrets.prod.yaml; not token_stream.json or secret_room.json
SECRET_WORD = re.compile(r"(^| )(tokens?|secrets?|pwd)( (\d+|prod|production|dev|local|test|staging|live|old|new|bak|backup|copy))*$")
# C++ strings double the backslash. Placeholders (<name>, YOU, %USERNAME%, $user, {user}), the shared Public folder and a
# path that ends at Users are fine. The Unix spellings can follow a compiler flag (-I/c/Users/...) or file://.
USER_PATH = re.compile(r"(?:[A-Za-z]:[\\/]+|(?:(?<![\w./])|(?<=-[A-Za-z])|(?<=//))/(?:mnt/|cygdrive/)?[a-z]/)Users[\\/]+"
                       r"(?![\\/]|(?:(?-i:YOU)|Public)(?![\w-]|\.\w)|[<%${\s\"'`)]|$)", re.I)
LICENCE_NAMES = re.compile(r"^(licen[cs]e|copying)([._-].*)?$", re.I)
TAG = re.compile(r"alandtse ng (v\d+\.\d+\.\d+)")
COMMIT = re.compile(r"[0-9a-f]{40}")


def _json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError) as exc:  # also text that is not UTF-8, half a surrogate pair, endless nesting
        raise ValidationError(f"{path.name} is not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValidationError(f"{path.name} must hold a JSON object")
    return value


def _holds_a_secret(name: str) -> bool:
    if KEY_NAMES.search(name):
        return True
    stem, dot, suffix = name.casefold().rpartition(".")
    stem, suffix = (stem, dot + suffix) if stem else (name.casefold(), "")
    if SSH_KEY.search(name) and suffix not in SOURCE_SUFFIXES:
        return True
    words = " ".join(re.findall(r"[a-z]+|\d+", stem))
    return suffix in VALUE_SUFFIXES and bool(SECRET_PHRASE.search(words.replace(" ", "")) or SECRET_WORD.search(words))


def _names_a_user(data: bytes) -> bool:
    texts = [data.decode("utf-8", "replace")]
    if b"\0" in data:  # UTF-16 text
        texts.append(data.replace(b"\0", b"").decode("utf-8", "replace"))
    return any(USER_PATH.search(text) for text in texts)


def _files(root: Path, left_out: list[str], warnings: list[str]) -> list[Path]:
    rows = []
    for folder, folders, names in os.walk(root):
        for name in list(folders):
            path = Path(folder, name)
            generated = (path / "CMakeCache.txt").is_file()
            if name.casefold() in TOOL_FOLDERS or generated or (Path(folder) == root and name.casefold() in BUILD_FOLDERS):
                folders.remove(name)
                left_out.append(path.relative_to(root).as_posix() + "/")
                if name.casefold() in BUILD_FOLDERS and not generated and any(item.suffix.casefold() in SOURCE_SUFFIXES for item in path.rglob("*")):
                    warnings.append(f"{path.relative_to(root).as_posix()}/ holds source files and is left out as a build folder; move them if they belong to the source")
        folders.sort()
        for name in folders:
            reject_symlink_chain(Path(folder, name), stop=root)
        for name in sorted(names):
            path = Path(folder, name)
            reject_symlink_chain(path, stop=root)
            if path.suffix.casefold() in BUILT_SUFFIXES or name.casefold() == ".git":  # a submodule's .git is a file
                left_out.append(path.relative_to(root).as_posix())
            else:
                rows.append(path)
    return sorted(rows, key=lambda path: path.relative_to(root).as_posix())


def _readme(manifest: dict[str, Any]) -> str:
    library = manifest["commonlib"]
    dll = manifest["binary"]
    return f"""# Corresponding source of {manifest["project"]} {manifest["version"]}

This archive is the source of an SKSE plugin that links CommonLibSSE-NG (GPL-3.0-or-later with the Modding
Exception and the GPL-3.0 Linking Exception). `source/` holds the plugin's own files, `SOURCE-MANIFEST.json`
their SHA-256 hashes.

- Library: {library["repository"]}
- Exact commit: `{library["commit"]}`{" (" + library["tag"] + ")" if library["tag"] else ""}
- vcpkg registry baseline: `{library["vcpkg_baseline"]}`, triplet `{library["vcpkg_triplet"]}`
{f"- Shipped DLL: `{dll['name']}`, SHA-256 `{dll['sha256']}`" if dll else ""}

## Build

Needs Visual Studio 2022 or newer with the C++ tools, CMake, vcpkg and Git.

```powershell
git clone --recurse-submodules {library["repository"]} CommonLibSSE-NG
git -C CommonLibSSE-NG checkout {library["commit"]}
git -C CommonLibSSE-NG submodule update --init --recursive
cmake -S source -B build "-DCMAKE_TOOLCHAIN_FILE=<vcpkg>/scripts/buildsystems/vcpkg.cmake" "-DCOMMONLIBSSE_NG_ROOT=<full path>/CommonLibSSE-NG" "-DFORGE_OUTPUT_ROOT=<full path>/stage"
cmake --build build --config Release
```
"""


def build_source_pack(project: Path, output: Path, workspace_root: Path, *, approved: bool,
                      binary: Path | None = None, commonlib_commit: str = "") -> dict[str, Any]:
    require_approval(approved, "corresponding-source archive creation")
    root = project.resolve(strict=True)
    audit = audit_project(root)
    if audit["result"] != "PASS":
        raise ValidationError(f"Native project audit failed: {audit['errors']}")
    target = require_within(output, workspace_root)
    validate_filename(target.name, {".zip"})
    if target == root or target.is_relative_to(root):
        raise SafetyError("The source archive must be written outside the project folder", fix=f"choose an output path outside {root}")
    if target.exists():
        raise SafetyError(f"Refusing to overwrite: {target}")
    warnings = list(audit["warnings"])
    readme = root / "README.md"
    named = TAG.search(readme.read_text(encoding="utf-8-sig", errors="replace")) if readme.is_file() else None
    commit = commonlib_commit.casefold() or COMMONLIB["commit"]
    if not COMMIT.fullmatch(commit):
        raise ValidationError("--commonlib-commit needs the full 40-character commit")
    if not commonlib_commit and named and named.group(1) != COMMONLIB["tag"]:
        raise ValidationError(f"the project was scaffolded for CommonLibSSE-NG {named.group(1)}, Forge now pins {COMMONLIB['tag']}; "
                              "name the commit the shipped DLL was built with: --commonlib-commit <40 characters>")
    if not commonlib_commit and not named:
        warnings.append(f"the project does not say which CommonLibSSE-NG it was built with; {COMMONLIB['tag']} (Forge's pin) is recorded")
    registry, package = _json(root / "vcpkg-configuration.json"), _json(root / "vcpkg.json")
    baseline = registry.get("default-registry")
    baseline = str(baseline.get("baseline") or "") if isinstance(baseline, dict) else ""
    if not baseline:
        warnings.append("vcpkg-configuration.json names no default-registry baseline: a rebuild can pick other library versions")
    built = None
    if binary:
        report = audit_binary(binary)
        if report["result"] != "PASS" or b"SKSEPlugin_" not in binary.read_bytes():
            raise ValidationError(f"not an SKSE plugin DLL: {binary}")
        built = {"name": binary.name, "sha256": report["sha256"], "size": report["size"]}
    else:
        warnings.append("no --binary given: the archive does not name the DLL it belongs to")
    contents: list[tuple[str, bytes]] = []
    left_out: list[str] = []
    for path in _files(root, left_out, warnings):
        relative = path.relative_to(root).as_posix()
        if _holds_a_secret(path.name):
            raise SafetyError(f"Refusing to pack a file that looks private: {relative}", fix="move it out of the project folder")
        data = path.read_bytes()
        if _names_a_user(data):
            raise SafetyError(f"{relative} holds a path with a Windows user name", fix="remove the path, then pack again")
        contents.append((relative, data))
    if not any("/" not in name and LICENCE_NAMES.match(name) for name, _data in contents):
        warnings.append("no LICENSE or COPYING file in the project root: ship the GPL-3.0 text with the source")
    manifest = {
        "schema": "skyrim-forge-corresponding-source/1",
        "project": str(package.get("name") or root.name), "version": str(package.get("version-string") or package.get("version") or package.get("version-semver") or ""),
        "commonlib": {"repository": f"https://github.com/{COMMONLIB['repository']}", "commit": commit,
                      "tag": COMMONLIB["tag"] if commit == COMMONLIB["commit"] else "",
                      "vcpkg_baseline": baseline, "vcpkg_triplet": COMMONLIB["vcpkg_triplet"],
                      "cmake_options": COMMONLIB["cmake_options"]},
        "binary": built, "files": [{"path": name, "size": len(data), "sha256": sha256_bytes(data)} for name, data in contents],
    }
    members = [("BUILD.md", _readme(manifest).encode("utf-8")),
               ("SOURCE-MANIFEST.json", (json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")),
               *((f"source/{name}", data) for name, data in contents)]
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".forge.tmp", dir=target.parent)
    os.close(handle)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, data in members:
                info = zipfile.ZipInfo(name, FIXED_TIME)
                info.create_system, info.external_attr, info.compress_type = 3, 0o100644 << 16, zipfile.ZIP_DEFLATED
                archive.writestr(info, data)
        promote(temporary, target, os.rename if os.name == "nt" else None)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return {"result": "PASS", "output": str(target), "sha256": sha256_file(target), "size": target.stat().st_size, "source_files": len(contents),
            "commonlib_commit": commit, "binary": built, "left_out": sorted(left_out), "warnings": warnings,
            "next": "Publish the archive beside the mod (a Nexus miscellaneous file or a public repository) and put its address in source_code_url.",
            "evidence": "The project's files, their hashes and the library revision. The archive is not compiled here, and it is not legal advice."}
