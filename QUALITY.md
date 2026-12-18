# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 6.19.5
Commit: 662a11b97074
Date: 2026-12-18
Assessor: Claude Code maintainer pass on the 6.19.5 commit before push (6.19.5 moves the CommonLibSSE-NG, Community Shaders and xEdit pins through their gates); rows not touched by 6.19.5 keep their 6.19.4/6.19.3/6.19.2 evidence
Verdict: usable-with-gaps
Bar: the fleet AI-first contract (bounded listings with --full, --json usage envelope on stdout with next, installed-skill drift by content hash, one release path ending at the live install) plus this repo's own RELEASING.md gate

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | run (6.19.5): `sdk-install` to CommonLibSSE-NG v21.0.0 (`69dc31f`, v20.3.0 kept beside it) then `native-scaffold` + `native-build --approve` with an isolated config, 546/546 steps in 233 s, `COMMONLIB_PREBUILT:BOOL=OFF`, `native-binary-audit` and `release-validate` PASS, `skse-inspect-pe` lists SKSEPlugin_Load/Query/Version; Community Shaders `57a360d` claims re-read in `src/Feature.cpp` and `src/Features/IBL.h` at that commit; xEdit `cf35f0b` diff (wbImplementation, jvcl script engine) checked against the two bundled .pas scripts. Earlier, run (6.19.2): every pin move proven with the real tool in an isolated config: `sdk-install` to CommonLibSSE-NG v20.3.0 then `native-scaffold` + `native-build --approve` 546/546 steps, PE audit PASS, exports SKSEPlugin_Load/Query/Version; `worker-build` on Mutagen 0.55.0 then `records-show 012EB7:Skyrim.esm` (IronSword) and `records-find --editor-id IronSword --exact` (1,178,543 scanned) PASS; `nif-blender roundtrip` of a Skyrim SE mesh through Blender 5.3.1 with PyNifly V30.4.0 PASS (Skyrim SE header, 22 blocks); update-watch scan of this forge: 16 current, 9 manual, 1 held, 0 pending, 0 unknown |
| Output quality (look, feel, sound, craft against the bar) | 4 | run (6.19.2): a first v20.3.0 probe DLL embedded seven absolute vault/project paths and the new `release-validate` binary scan failed it; with the scaffold's `/d1trimfile` roots the rebuilt DLL holds only relative `src\...` names and passes. Earlier bounded-output sizes (doctor 4.5 KB, capabilities 4.2 KB, facts 5.6 KB) unchanged |
| Robustness (errors, edge cases, bad input, other mods/apps) | 3 | run: 635 unit tests (8 skipped) pass in the gate, new cases for the binary build-path scan, CommonLib licence audit, Papyrus inventory-filter lint, FOMOD user-filled files, the Claude houseCARL double-listing (installer and doctor) and upstreams.json as a shipped, non-evidence file. Gap: no in-game runtime proof (PLAN G1); KID 5 placement not supported yet (PLAN K1, watch row held) |
| Code and data health (structure, no dead or copied leftovers) | 4 | run (6.19.3): a review found the 6.19.2 pin move left the `mutagen.version` fact at 0.54.4 and `FRAME-SPID-002` naming the old SPID parser commit; both fixed in every copy, a test now ties the fact to `packages.lock.json`, and an rg for the old version strings outside CHANGELOG/RELEASE-LOG/upstream notices finds only history and manual-row pins. Earlier (6.19.2): `scripts/bump_version.py --check` drift [] after the bump; every lock copy moved together (SDK, native, framework x3, automation, toolchain, tools); `verify_framework_truth.py` PASS at the new SPID commit; preflight manifest missing/unexpected/mismatch all empty; `upstream_watch.py validate` 25 rows valid |
| Install, docs and packaging (a stranger can use it) | 4 | run: tests/test_release_inventory.py builds ZIP, wheel and sdist (now with `upstreams.json`) and finds every named file; NATIVE-SOURCE-LOCK.md carries the v20.3.0 build proof and upgrade route; PLAN.md holds K1 and L1-L4 for the lesson remainders; PowerShell 5.1 parser gate PASS (16 scripts) |
| Evidence (what was really run or seen, not assumed) | 4 | run (6.19.5): `validate_repository.py --scope full --write-reports` PASS (636 tests, 8 skipped, wall 158 s); `preflight.py` PASS; `verify_framework_truth.py` PASS; `tests.test_native_sdk_integration` 7 OK; the native build and the full gate ran under the machine lock. Earlier, run (6.19.4): `preflight.py` PASS (manifest missing/unexpected/mismatch empty, critical tests OK, release_state UNRELEASED v6.19.4); focused tests text_hygiene, packaging, pack_router_rules, release_inventory, agent_contract, ci_validation, skyrim_pack_ownership OK; `hkxc --version` reports 3.0.0 and `hkxc convert --help` shows the `-i/-o/-v amd64|xml` flags the skill names; the local full gate was not run (CI's full scope is the gate for this text-only change); release pass: CI and CodeQL green on dae351e, tag v6.19.4 by the workflow, 8 assets equal to SHA256SUMS.txt with attestations verified, extracted ZIP version/doctor/forge_mcp.py --check ok, live install 6.19.4 through Update-Forge.ps1 with doctor PASS and the changed skill files hash-equal to source. Earlier, run (6.19.3): `validate_repository.py --scope full --write-reports` PASS (636 tests, 8 skipped, wall 123 s); preflight PASS; PowerShell 5.1 parser gate PASS (16 scripts); isolated `worker-build --approve` then `worker-status` reports Mutagen 0.55.0.0; `verify_framework_truth.py` PASS; release pass: CI and CodeQL green on fbee975, tag v6.19.3 by the workflow, 8 assets equal to SHA256SUMS.txt with attestations verified, extracted ZIP version/doctor/forge_mcp.py --check ok, live install 6.19.3 through Update-Forge.ps1 (verified archive and digest, the API limit being spent) with doctor PASS. Earlier, run (6.19.2): `python scripts/validate_repository.py --scope full --write-reports` PASS (635 tests, 8 skipped, wall 146 s); `python scripts/preflight.py` PASS (release_state UNRELEASED v6.19.2, critical tests OK); 23 lesson-inbox records closed with their fold or PLAN row; release pass: CI (Windows and Linux, 3 Pythons, installer, native writer, preflight) and CodeQL green on 8df0f42, alerts 0/0/0, 8 assets equal to SHA256SUMS.txt with attestations verified, extracted ZIP version/doctor/forge_mcp.py --check ok, live install 6.19.2 via Update-Forge.ps1 with 371 files hash-equal and doctor PASS; the live config's tools root and Champollion pin repointed to the moved tools folder through `config-set` and `tool-configure` (hash 7b48122f... unchanged) |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- No in-game proof that a v21.0.0 DLL loads (PLAN G1); the build proof is static PE inspection.
- KID 5.0's new config folder is not modelled; the watch row is held until PLAN K1 lands.
- Projects scaffolded before 6.19.2 still embed build paths until they add the `/d1trimfile` options or are rescaffolded; `release-validate` now catches them.

## Not checked
- In-game runtime (SKSE load, FOMOD through MO2/Vortex, dialogue audio): PLAN G1.

## Next to raise the score
- Runtime proof of a generated plugin in game (PLAN G1); KID 5 profile (K1); the lesson remainders L1-L5; fold PLAN M1.
