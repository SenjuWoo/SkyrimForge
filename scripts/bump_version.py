"""The product version mirrors, in one list: read them, check them, or write a new version to all.

    python scripts/bump_version.py --check      # every mirror and the value it holds; exit 1 on drift
    python scripts/bump_version.py 6.19.0       # write 6.19.0 into every mirror, then re-check

`skyrim_forge/version.py` is the source of truth; the other files restate it because they cannot
import it (a batch title, packaging metadata, plain-text pointers). `validate_repository.py`'s
version check reads this same list, so a file added here is enforced there. The Go helper is not a
product mirror: it has its own NATIVE_VERSION (skyrim_forge/native_helper.py).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# (path relative to the repository, regex whose group 1 is the version)
MIRRORS: tuple[tuple[str, str], ...] = (
    ("skyrim_forge/version.py", r'^VERSION = "([0-9]+\.[0-9]+\.[0-9]+)"'),
    ("pyproject.toml", r'^version\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"'),
    ("CURRENT.txt", r"^\s*([0-9]+\.[0-9]+\.[0-9]+)\s*$"),
    ("VERSION.txt", r"^Skyrim Forge ([0-9]+\.[0-9]+\.[0-9]+)"),
    ("server.json", r'"version":\s*"([0-9]+\.[0-9]+\.[0-9]+)"'),
    ("START-HERE.bat", r"^title Skyrim Forge ([0-9]+\.[0-9]+\.[0-9]+)"),
    ("START-HERE.bat", r"^echo  SKYRIM FORGE ([0-9]+\.[0-9]+\.[0-9]+) - "),
    ("README.md", r"^# Skyrim Forge ([0-9]+\.[0-9]+\.[0-9]+)"),
)
SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def read_mirrors(root: Path = ROOT) -> dict[str, str | None]:
    """mirror label -> the version it holds; a file restating it twice must agree with itself."""
    values: dict[str, str | None] = {}
    for rel, pattern in MIRRORS:
        path = root / rel
        found = {match.group(1) for match in re.finditer(pattern, path.read_text(encoding="utf-8"), re.M)} if path.is_file() else set()
        label = rel if rel not in values else f"{rel} ({pattern.split('(')[0].strip('^').strip()})"
        values[label] = found.pop() if len(found) == 1 else (None if not found else "conflicting: " + ", ".join(sorted(found)))
    return values


def write_version(version: str, root: Path = ROOT) -> list[str]:
    """Replace only the captured version in each mirror; bytes, line endings and BOMs stay as they were."""
    if not SEMVER.match(version):
        raise SystemExit(f"not a x.y.z version: {version!r}")
    changed = []
    for rel, pattern in MIRRORS:
        path = root / rel
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        matches = list(re.finditer(pattern, text, re.M))
        if not matches:
            raise SystemExit(f"no version declaration found in {rel}")
        if all(match.group(1) == version for match in matches):
            continue
        for match in reversed(matches):
            text = text[:match.start(1)] + version + text[match.end(1):]
        path.write_bytes(text.encode("utf-8"))
        if rel not in changed:
            changed.append(rel)
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read, check or write the product version mirrors.")
    parser.add_argument("version", nargs="?", help="new x.y.z version to write into every mirror")
    parser.add_argument("--check", action="store_true", help="list every mirror; exit 1 when one differs from version.py")
    args = parser.parse_args(argv)
    if args.version:
        changed = write_version(args.version)
        print(json.dumps({"written": args.version, "changed": changed}, indent=2))
    values = read_mirrors()
    source = values["skyrim_forge/version.py"]
    drift = sorted(rel for rel, value in values.items() if value != source)
    if args.check or not args.version:
        print(json.dumps({"version": source, "mirrors": values, "drift": drift}, indent=2))
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
