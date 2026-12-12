# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 6.16.2
Commit: 0ab78f61dd54
Date: 2026-12-12
Assessor: meta/muse-ember-1.1 via Hermes (also the builder; every claim below is from a command run this session, not recalled state)
Verdict: usable-with-gaps
Bar: the finished forges' 2026-12-11 AI-first contract (GPU-Forge 0.2.2, Minecraft-Forge 1.15.2, Risk-Of-Rain-2-Forge 1.17.2) plus this repo's own RELEASING.md gate

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | run: extracted published 6.16.1 ZIP from outside its folder — version --json 6.16.1, doctor PASS, bridge --check ok with 118 commands, full MCP handshake returns 75 tools; run: forge plan routes follower/inspect/FOMOD/SKSE/fps/crash goals that previously returned INCOMPLETE; seen: 6.16.1 live update rolled back intact to 6.15.1 when the patch step failed, and the injected-failure probe now survives it |
| Output quality (look, feel, sound, craft against the bar) | 4 | compare: --json/capabilities/plan/bridge shapes match the shipped contracts of GPU-Forge and Risk-Of-Rain-2-Forge run locally this session; contract test runs the same assertions against both shapes |
| Robustness (errors, edge cases, bad input, other mods/apps) | 3 | run: 585 unit tests pass; error JSON carries usage/example/fix/did_you_mean (test_cli_errors); seen: updater rollback restored 6.15.1 byte-intact after the patch-step abort. Gap: go race step not run locally (no C compiler) and no in-game runtime proof, as recorded in STATE.md |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: validate_repository --scope full twice — files, powershell, python, native, packaging, sbom, mcp, version PASS; go builds PASS both targets (only the race step fails locally); run: preflight PASS with manifest mismatch empty |
| Install, docs and packaging (a stranger can use it) | 3 | seen: 6.16.0 archives omitted forge_mcp.py (PRODUCT_FILES), caught only by extracting the published ZIP — fixed and pinned in 6.16.1; seen: 6.16.1 live update aborted on the shared-Python patch step — fixed in 6.16.2. Gap: live install of 6.16.2 itself pending at this commit |
| Evidence (what was really run or seen, not assumed) | 4 | run: 585 tests in validator; run: sha256sum -c clean on all 7 downloaded 6.16.0 and 6.16.1 assets; run: two Go builds byte-identical per version; run: CI green on exact SHAs 00841fe and 0ab78f6 with 0/0/0 alerts. Not 5: race and 6.16.2 live install not yet run at record time |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- Two same-day superseded releases: packaging omission (6.16.0) and updater abort (6.16.1) were each caught only at the extract/live-install steps, after CI and the release workflow were green. A stranger installing 6.16.0 or 6.16.1 gets a working-but-incomplete or un-updatable Forge until 6.16.2.

## Not checked
- go test -race locally: no C compiler on this machine (gcc/clang/zig absent, no WSL distro); CI's ubuntu gate runs it per SHA.
- Live install updated to 6.16.2: happens after this commit publishes; recorded in the evidence commit.
- In-game runtime (SKSE load, FOMOD through MO2/Vortex, dialogue audio): never claimed by Forge; standing gap in STATE.md.
- Python 3.11: CI-only by design.

## Next to raise the score
- Complete the 6.16.2 cycle (CI race proof + live install + doctor) and fold the shipped-state lines into STATE.md/this record in the evidence commit; then the standing next step is runtime proof of a generated plugin in game.
