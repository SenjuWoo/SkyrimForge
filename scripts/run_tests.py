"""Run the unit tests one process per module, several at a time.

    python scripts/run_tests.py                 every module
    python scripts/run_tests.py test_textures   the modules whose name contains the text
    python scripts/run_tests.py --slowest 15    also list the slowest modules

Same tests and same verdict as `python -m unittest discover -s tests`, in a fraction of the time. The last
lines keep unittest's own wording ("Ran N tests", "OK" or "FAILED (...)"), and a failing module prints its
full output. Exit 0 when every test passed, 1 otherwise, 2 when no module matches.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_TIMEOUT = 600
# Started first so one long module does not run alone at the end. Order only; a wrong name costs nothing.
LONG = ("test_uninstall", "test_skyrim_pack_ownership", "test_agent_contract", "test_delivery", "test_windows_provider_bridge")


def run_module(name: str) -> dict[str, object]:
    started = time.monotonic()
    try:
        done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", f"{name}.py"],
                              cwd=ROOT, text=True, encoding="utf-8", errors="replace", capture_output=True,
                              check=False, stdin=subprocess.DEVNULL, timeout=MODULE_TIMEOUT)
        text, code = done.stdout + done.stderr, done.returncode
    except subprocess.TimeoutExpired:
        text, code = f"{name}: no result after {MODULE_TIMEOUT} s", 1
    def count(pattern: str) -> int:
        found = re.findall(pattern, text)
        return int(found[-1]) if found else 0
    row = {"name": name, "seconds": time.monotonic() - started, "output": text,
           "tests": count(r"(?m)^Ran (\d+) tests?"), "skipped": count(r"\bskipped=(\d+)"),
           "failures": count(r"\bfailures=(\d+)"), "errors": count(r"\berrors=(\d+)")}
    # Python 3.12+ exits 5 when a module holds no test for this platform.
    if code not in (0, 5) and not row["failures"] and not row["errors"]:
        row["errors"] = 1
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("match", nargs="*", help="only modules whose name contains one of these")
    parser.add_argument("--jobs", type=int, default=max(2, min(8, (os.cpu_count() or 2))))
    parser.add_argument("--slowest", type=int, default=0, metavar="N")
    args = parser.parse_args()
    names = sorted(path.stem for path in (ROOT / "tests").glob("test_*.py"))
    wanted = [text.removesuffix(".py").removeprefix("tests.") for text in args.match]
    unmatched = [text for text in wanted if not any(text in name for name in names)]
    if unmatched or not names:
        print(f"no test module matches: {', '.join(unmatched) or 'tests/test_*.py'}", file=sys.stderr)
        return 2
    if wanted:
        names = [name for name in names if any(text in name for text in wanted)]
    names.sort(key=lambda name: name not in LONG)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(run_module, names))
    for row in rows:
        if row["failures"] or row["errors"]:
            print(f"===== {row['name']}\n{row['output']}", file=sys.stderr)
    for row in sorted(rows, key=lambda row: -row["seconds"])[:args.slowest]:
        print(f"{row['seconds']:6.1f}s  {row['tests']:4d}  {row['name']}")
    total = {key: sum(int(row[key]) for row in rows) for key in ("tests", "skipped", "failures", "errors")}
    print(f"Ran {total['tests']} tests in {time.monotonic() - started:.1f}s "
          f"({len(rows)} modules, {args.jobs} at a time)", file=sys.stderr)
    detail = ", ".join(f"{key}={total[key]}" for key in ("failures", "errors", "skipped") if total[key])
    failed = bool(total["failures"] or total["errors"]) or not total["tests"]
    print(("FAILED" if failed else "OK") + (f" ({detail})" if detail else ""), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
