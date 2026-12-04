"""Measure Forge start-up cost as wall-clock milliseconds.

Each probe runs in a fresh interpreter (subprocess) so import caches and the
module table start cold every time; the reported number is the median of five
runs. Output is one JSON object on stdout. Exit 0 when every probe ran, even
when a probed command itself exits non-zero (doctor reports FAIL on a machine
without a config); the exit code of each probe is recorded beside its timing.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROBES: dict[str, list[str]] = {
    "python -c pass": ["-c", "pass"],
    "import skyrim_forge.cli": ["-c", "import skyrim_forge.cli"],
    "forge --help": ["-m", "skyrim_forge", "--help"],
    "forge version": ["-m", "skyrim_forge", "version"],
    "forge doctor": ["-m", "skyrim_forge", "doctor"],
}


def _time_once(args: list[str], env: dict[str, str]) -> tuple[float, int]:
    started = time.perf_counter()
    done = subprocess.run([sys.executable, *args], cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, check=False)
    return (time.perf_counter() - started) * 1000.0, done.returncode


def measure(runs: int = 5) -> dict[str, object]:
    env = {**os.environ, "PYTHONPATH": str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""),
           # Keep the timing runs out of the user's invocation log.
           "SKYRIM_FORGE_INVOCATION_LOG": os.devnull}
    # One warm-up per probe so a first-ever bytecode compile is not counted as start-up cost.
    for args in PROBES.values():
        _time_once(args, env)
    results: dict[str, object] = {}
    for name, args in PROBES.items():
        samples = [_time_once(args, env) for _ in range(runs)]
        results[name] = {"median_ms": round(statistics.median(ms for ms, _ in samples), 1),
                         "runs_ms": [round(ms, 1) for ms, _ in samples],
                         "exit": sorted({code for _, code in samples})}
    return {"python": sys.version.split()[0], "executable": sys.executable, "runs": runs, "probes": results}


def main(argv: list[str] | None = None) -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--runs", type=int, default=5, help="samples per probe (median reported)")
    args = options.parse_args(argv)
    print(json.dumps(measure(max(1, args.runs)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
