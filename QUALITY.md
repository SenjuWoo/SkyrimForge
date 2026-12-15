# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 6.19.0
Commit: 7f28aa4
Date: 2026-12-15
Assessor: Claude Code build pass (also the builder; every claim below is from a command run in this pass on the committed tree, not recalled state)
Verdict: usable-with-gaps
Bar: the fleet AI-first contract (bounded listings with --full, --json usage envelope on stdout with next, installed-skill drift by content hash, one release path ending at the live install) plus this repo's own RELEASING.md gate

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | run: 6.19.0 ZIP built from the tree, applied with its own Update-Forge.ps1 under Windows PowerShell 5.1 (PSModulePath cleared) to a scratch copy of the live 6.18.0 install in a folder named with `!`, a space and parentheses: exit 0 in 14 s (one .forge-backup kept), version 6.19.0, doctor PASS read_only_ready true (4,620 B), forge_mcp.py --check ok, `doctor --bogus --json` exit 2 with stdout envelope next `forge doctor --help`, run from the repository folder that holds its own skyrim_forge package; run: same-version Update-Forge on the live 6.18.0 install returns in 3.5 s without a download |
| Output quality (look, feel, sound, craft against the bar) | 4 | run: default doctor 4.5 KB, capabilities 4.2 KB, facts 5.6 KB, guide mcp 0.8 KB, all under the 8 KB ceiling test; --full keeps 31.6/47.7/9.7 KB forms; guide mcp count equals the live tools/list (114) and names the five CLI-only commands |
| Robustness (errors, edge cases, bad input, other mods/apps) | 3 | run: 626 unit tests (8 skipped) pass in the gate, including a cwd sitecustomize.py decoy that reproduced the empty-PYTHONPATH-entry hole before the fix and is shut after it, skill-drift and stale-ledger rows, one-backup-per-skill sync, the scheduled-task /v:off form. Gap: no in-game runtime proof (PLAN G1); Linux CI not yet run on this tree |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: one version list (scripts/bump_version.py) read by validator and preflight; CHANGELOG.txt duplicate removed; maintenance homes read from the installer ledgers instead of a second hard-coded list; validate_repository --scope full PASS on every check |
| Install, docs and packaging (a stranger can use it) | 4 | run: tests/test_release_inventory.py builds ZIP, wheel and sdist and finds every file AGENTS.md, README.md, CLAUDE.md and the skyrim-forge skill name; AGENTS.md 5.4 KB, STATE.md 4.2 KB, PLAN.md live rows only; RELEASING.md one path ending at Update-Forge and doctor |
| Evidence (what was really run or seen, not assumed) | 4 | run: `python scripts/validate_repository.py --scope full --write-reports` PASS (626 tests, wall 472 s; go 10 s and python 411 s side by side); Go helpers rebuilt twice byte-identical and equal to the bundled 6.18.0 binaries (win 3113fed8..., linux 02f7bf0a...), so NATIVE_VERSION stays 6.18.0; PowerShell 5.1 parser gate PASS (16 scripts). Not yet: CI on the exact SHA, CodeQL, release assets, live install of 6.19.0 |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- The bounded doctor and the --json usage envelope change the CLI contract; the bundle reads only `result` and `read_only_ready` (kept), but a caller that parsed the full doctor rows must now pass `--full`.
- Live skill copies drift today (edited run_forge_audit.ps1 in every home, stale Claude ledgers under temp folders); doctor names them, the 6.19.0 install fixes the first, PLAN M1 the second.

## Not checked
- CI (Windows and Linux, Python 3.11), CodeQL and the release workflow on the 6.19.0 SHA: not pushed in this pass.
- In-game runtime (SKSE load, FOMOD through MO2/Vortex, dialogue audio): PLAN G1.
- The live install was not moved to 6.19.0 (release stage, PLAN R1).

## Next to raise the score
- Publish by RELEASING.md and record CI, assets and the live install; then runtime proof of a generated plugin in game.
