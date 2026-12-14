# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 6.18.0
Commit: 33a289f
Date: 2026-12-14
Assessor: meta/muse-ember-1.1 via Hermes (also the builder; every claim below is from a command run this session, not recalled state)
Verdict: usable-with-gaps
Bar: the finished forges' 2026-12-11 AI-first contract (GPU-Forge 0.2.2, Minecraft-Forge 1.15.2, Risk-Of-Rain-2-Forge 1.17.2) plus this repo's own RELEASING.md gate

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | run: extracted published 6.16.1 ZIP from outside its folder — version --json 6.16.1, doctor PASS, bridge --check ok with 118 commands, full MCP handshake returns 75 tools; run: forge plan routes follower/inspect/FOMOD/SKSE/fps/crash goals that previously returned INCOMPLETE; seen: 6.16.1 live update rolled back intact to 6.15.1 when the patch step failed, and the injected-failure probe now survives it |
| Output quality (look, feel, sound, craft against the bar) | 4 | compare: --json/capabilities/plan/bridge shapes match the shipped contracts of GPU-Forge and Risk-Of-Rain-2-Forge run locally this session; contract test runs the same assertions against both shapes |
| Robustness (errors, edge cases, bad input, other mods/apps) | 3 | run: 585+ unit tests pass; error JSON carries usage/example/fix/did_you_mean (test_cli_errors); seen: updater rollback restored 6.15.1 byte-intact after the patch-step abort; run: go test -race PASS locally (WinLibs gcc on PATH since 6.16.4). Gap: no in-game runtime proof, as recorded in STATE.md |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: validate_repository --scope full — files, powershell, python, native, packaging, sbom, mcp, version and go (race included, WinLibs gcc) all PASS locally since 6.16.4; run: preflight PASS with manifest mismatch empty |
| Install, docs and packaging (a stranger can use it) | 4 | seen: 6.16.0 archives omitted forge_mcp.py (PRODUCT_FILES), caught only by extracting the published ZIP — fixed and pinned in 6.16.1; seen: 6.16.1 live update aborted on the shared-Python patch step — fixed in 6.16.2; run: 6.16.2 live install updated in place and verified from its own folder (version, doctor, verify --quick, bridge present), 6.15.1 kept as backup |
| Evidence (what was really run or seen, not assumed) | 5 | run: 585 tests in validator; run: sha256sum -c clean on all 7 downloaded 6.16.0, 6.16.1 and 6.16.2 assets; run: two Go builds byte-identical per version; run: CI green on exact SHAs 00841fe, 0ab78f6 and 55817c9 (ubuntu gate includes go race PASS) with 0/0/0 alerts; run: live install of 6.16.2 updated and re-verified; seen: CI preflight STALE_VERSION on the 6.16.2 evidence commit traced to QUALITY.md missing from preflight EVIDENCE, fixed in 6.16.3; run: 6.16.3 CI all 17 checks green on 2b33fdd, assets hash-verified, live install updated to 6.16.3 and re-verified; run: 6.16.4 validator exit 0 locally (592 tests, go race PASS with WinLibs gcc), CI green on 8f832d7 incl. Publish release, assets hash-verified, live install on 6.16.4; run: 6.16.5 validator exit 0, CI green on d4f4a83 incl. Publish release, assets hash-verified, live install on 6.16.5, all 43 pack skills hash-identical across repo/live/every skill home; run: 6.17.0 validator exit 0 (595 tests incl. race), CI green on 5c16661 incl. Publish release, assets hash-verified, extracted ZIP verified (114 tools, PEX smoke), live install on 6.17.0, ecosystem PASS, PEX corpus 12,203/12,219 parse-full with semantic-equal+idempotent sample; run: 6.18.0 validator PASS locally (599 tests, go race included, helpers twice byte-identical under Go 1.27.5: win 3113fed8..., linux 02f7bf0a...), houseCARL 2.2.3 pin gate online (asset digest + live handshake, -CheckOnly clean after retiring the stale 1.9.0 copy locally), CommonLibSSE-NG v20.1.0 scaffold gate built end to end (546/546 steps, PE audit PASS, ForgeProbe20.dll 490,496 B), stale-copy reproducer before the fix and named WARN/FAIL after it; run: 6.18.0 shipped 33a289f — CI all success on that SHA incl. Publish release, alerts 0/0/0, 8 assets sha256sum -c clean, extracted ZIP verified (114 tools, bridge ok), live install on 6.18.0 (doctor PASS failures [], verify --quick PASS), ecosystem PASS (10), stale 1.9.0 copy retired locally with settings preserved

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- Two same-day superseded releases: packaging omission (6.16.0) and updater abort (6.16.1) were each caught only at the extract/live-install steps, after CI and the release workflow were green. A stranger installing 6.16.0 or 6.16.1 gets a working-but-incomplete or un-updatable Forge until 6.16.2.

## Not checked
- go test -race locally was not run until 6.16.4 (no C compiler on this machine); WinLibs gcc arrived on PATH and the race detector PASSes locally now, CI ubuntu PASSes it per SHA.
- In-game runtime (SKSE load, FOMOD through MO2/Vortex, dialogue audio): never claimed by Forge; standing gap in STATE.md.
- Python 3.11: CI-only by design.

## Next to raise the score
- Runtime proof of a generated plugin in game (load a v17 DLL and a generated plugin), the standing STATE.md open item; it is the only dimension still capped at 3.
