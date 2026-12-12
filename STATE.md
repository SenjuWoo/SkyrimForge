# Skyrim Forge state

## Current state

- Version: 6.16.5 (shipped `d4f4a83`, tag v6.16.5; live install updated to 6.16.5 and verified, agent skill homes synced). 6.16.0–6.16.4 were likewise published and superseded the same day (see log). Last good release before the 6.16 line: 6.15.1, kept as the installer's backup.
- Goal of 6.16.0: the AI-first contract the finished forges shipped on 2026-12-11 (GPU-Forge 0.2.2, Minecraft-Forge 1.15.2, Risk-Of-Rain-2-Forge 1.17.2 and siblings): `--json` accepted everywhere with a compact form, generated capabilities/plan routing, a lean opt-in MCP bridge, and a shared agent-contract test — adapted to Forge's 118-command surface without breaking the pretty default or the 75-tool server.
- Interface: one CLI (`forge`, 118 commands, JSON on stdout, error JSON on stderr, exit 0 ok / 1 findings / 2 named failure / 3 bug; `--json` anywhere gives the compact one-line form; `--read-root DIR` grants one-invocation read access outside configured roots, writes still workspace-only), an opt-in MCP server (75 tools), and the lean stdio bridge `forge_mcp.py` (4 tools: plan, capabilities, doctor, run; run reaches the CLI-only commands). New: `guide [topic]`, `verify [--quick]`. Cold start: `doctor`, `capabilities`, `plan`, `guide`, `facts`, `architect-recommend`, `quality-plan`; see `AGENTS.md`.
- Pack: 43 Forge skills in `integrations/skyrim-pack/skills`. houseCARL's seven skills are installed from the installed houseCARL release by `Install-Skyrim-Pack.ps1`; `housecarl-tools.json` is the tool surface Forge's skills are tested against.
- Pins: houseCARL 2.2.1, CommonLibSSE-NG v17.0.0, Go 1.27.4.

## Verified by execution

- Unit suite, repository validator (`--scope full`) and exact-commit CI for every release in the log.
- 6.15.0: startup and doctor timings by `scripts/measure_startup.py`; error JSON, per-command help and examples by `tests/test_cli_errors.py` and `tests/test_cli_examples.py`; install, update, uninstall and the AppData guard on real temp trees; houseCARL 2.2.1 through its gate (asset hash, install, `-CheckOnly`, MCP handshake with 30 tools); skill sourcing, retirement and preservation on temp provider folders.
- Native path: a scaffolded SKSE plugin built by `forge native-build` against CommonLibSSE-NG v17.0.0 (6.14.0).
- Launchers from a folder named with `!`, a space, parentheses and a non-ASCII letter (6.12.4).

## Not verified

- No in-game proof: SKSE load and save, FOMOD installs through a real MO2 or Vortex, dialogue audio in game.
- Python 3.11 runs only in CI; `cli.py` overrides argparse's choice check, so the 3.11 job is the proof for that version.
- houseCARL's own installer (`houseCARL-Setup.exe`) is not run by Forge and was not exercised.
- Performance evidence is frame-time arithmetic on external captures; there is no automatic profiler.
- FOMOD `SelectAny`, `SelectAtLeastOne` and `SelectAll` receipts are partial by design.

## Next

NEXT ACTION: none open for the 6.16 line beyond the standing items below (runtime proof; Papyrus string-sort remainder; typed-MCP design decision). If a future release starts, resume at the first missing step of `RELEASING.md`; the 6.16.5 log entry says "Shipped" and "Live install".

Open items, in order of value:

1. Typed MCP exposure for the CLI-only commands (records worker, BSA, PEX, NIF, Spriggit, voice, deploy, CK) on the 75-tool surface — consciously deferred: the `forge_mcp.py` bridge `run` tool already reaches every one of them with identical agent UX across forges, and growing the typed surface toward ~110 tools re-creates the schema-bloat the lean bridge exists to remove. Revisit only as a deliberate major-version design decision, not as a gap.
2. Runtime proof: load a v17 DLL and a generated plugin in game.
3. Papyrus reproducibility remainder (lesson inbox, the one open file): compiled PEX still varies in string-table and order-free member-list ordering between compiler runs. Timestamps and header identity are normalized (6.16.4); sorting the table needs a full object-data parser/writer with index remapping everywhere plus a decompile-equal proof — scoped as its own change, not folded blind.
4. After each bundle update, run `python scripts/check_ecosystem.py` and `forge doctor` against the installed copy.

Build/run: `forge.cmd self-test`; quick gate `python scripts/preflight.py`; release gate `python scripts/validate_repository.py --scope full --write-reports` (twice); timings `python scripts/measure_startup.py`. Logs: `~/.skyrim-forge/logs/invocations.jsonl`, `%LOCALAPPDATA%\Skyrim-Forge\logs\` (`skill-install.log`, `housecarl-install.log`).

## Release log

Newest first. Each entry records what was verified for that release at the time.

### Forge 6.16.5: teach agents the 6.16 surface in the master skill (2026-12-12)
- Operator caught the skip: the shipped `skills/skyrim-forge/SKILL.md` agents read first mentioned none of `--json`, `guide`, `verify`, the bridge, or `--read-root`. New "Agent surface (6.16+)" section plus cold-start rows; every claim checked against the live CLI (`guide` topics are `workflow`/`mcp`/`errors`/`release`, plan routes 22 goals, bridge `--check` ok). Installed copies were already in sync after each live update (hash-compared repo/live/`~/.agents`), so the gap was content, not sync.
- Native helpers rebuilt for 6.16.5 (Go 1.27.4, twice byte-identical: win `496ff629...`, linux `960831d9...`).
- Shipped: commit `d4f4a83`, tag v6.16.5; validator exit 0 locally (592 tests, race included); CI on that SHA all checks success including Publish release; alerts 0/0/0; all 7 assets downloaded and `sha256sum -c` clean; extracted ZIP has the new skill section, version 6.16.5, doctor PASS. Live install: `Update-Forge.ps1 -ReleaseVersion 6.16.5` installed; installed copy verified. Agent sync: all 43 pack skills hash-identical across repo, live install and the agents/Claude/Kimi/Grok/Hermes skill homes (Kimi needed one `-ReplaceEdited` pass, backups kept; Codex is toolbox-served by design and carries no skill copies).

### Forge 6.16.4: lesson-inbox folds, --read-root, reproducible PEX (2026-12-12)
- `--read-root DIR` (repeatable root flag): one-invocation read access outside configured roots; writes still workspace-only, nothing persisted. Read refusals teach it. Proven live: `tool-configure` for PyNifly first refused exit 2 naming accepted roots, then passed with the flag.
- `pex.normalize_header` + `pex.header`: zero compile/debug timestamps, source reduced to basename, user/machine blanked (mutated bytes must still parse). `papyrus-compile` normalizes staged output and records fields per script; `release-validate` FAILs shipped PEX with compiler identity. Batch-drop regression test added (fallback itself landed in 6.15.1). Remainder consciously open: string-table/member ordering sort (needs full object parser/writer + decompile-equal proof) — the inbox's one remaining file.
- Refusals name accepted folders in maintenance/release/toolchain/loot; service nexus writers raise SafetyError with workspace root instead of bare FileExistsError.
- Skills: dialogue-authoring DIAL subtype staleness warning; skyrim-nif NiflySharp GetShader trap; skyrim-distr-kid-validation SPID gates ANDed. Seven inbox lessons folded and closed (SPID, Nexus, PEX identity, --read-root, PyNifly pin, DIAL, NiflySharp).
- Live config: PyNifly re-pinned to 30.4.0 (`bdd87b58...`, exists + hash_match). `go test -race` now runs locally (WinLibs gcc 16.2.0 on PATH): PASS, closing the standing local-only gap in the validator.
- `AGENTS.md` verify/bridge loop lines applied (protected-file gate accepted them with the operator present).
- Native helpers rebuilt for 6.16.4 (Go 1.27.4, twice byte-identical: win `94777e00...`, linux `4dace90a...`).
- Shipped: commit `8f832d7`, tag v6.16.4; validator exits 0 locally on every category including go race (first full local PASS); CI on that SHA all checks success including Publish release; alerts 0/0/0; all 7 assets downloaded and `sha256sum -c` clean; extracted ZIP: version 6.16.4, doctor PASS, bridge `--check` ok, `--read-root` read past the safety gate. Live install: `Update-Forge.ps1 -ReleaseVersion 6.16.4` installed; installed copy verified: version 6.16.4, doctor PASS, PyNifly tool-status exists+hash_match.

### Forge 6.16.3: QUALITY.md is preflight evidence (2026-12-12)
- Found by CI on the 6.16.2 evidence commit (`806c5d4`): Development preflight FAIL, `STALE_VERSION — 1 product file(s) after v6.16.2: QUALITY.md`. `scripts/preflight.py`'s EVIDENCE set lacked the new quality record, so the evidence commit itself read as an unbumped product change. Fix: `QUALITY.md` joins EVIDENCE next to STATE.md/PLAN.md. Because `scripts/preflight.py` is itself a product file, the fix bumps to 6.16.3 by the repo's own rule (product change after a tag without a bump is the error). No shipped behaviour changes; 6.16.2 archives and the 6.16.2 live install are unaffected except supersession.
- Native helpers rebuilt for 6.16.3 (Go 1.27.4, twice byte-identical).
- Shipped: commit `2b33fdd`, tag v6.16.3; CI on that SHA all 17 checks success (Development preflight included, ubuntu gate go race PASS), alerts 0/0/0; all 7 assets downloaded and `sha256sum -c` clean; extracted ZIP: version 6.16.3, doctor PASS, bridge `--check` ok. Live install: `Update-Forge.ps1 -ReleaseVersion 6.16.3` installed; installed copy verified: version 6.16.3, doctor PASS, `verify --quick` PASS, bridge present. This evidence commit is the proof of the fix: preflight reads POST_RELEASE (STATE/PLAN/QUALITY/reports only after the tag) instead of STALE_VERSION.

### Forge 6.16.2: shared-Python patch update is best-effort (2026-12-12)
- Found by the 6.16.1 live-install update: `Update-SharedPython` ran the pymanager patch advance through fatal `Invoke-Checked`; with the base Python's files in use by running apps it threw, `Update-Forge.ps1` rolled back cleanly to 6.15.1 (verified: VERSION.txt and `forge.cmd version` still 6.15.1, no partial payload). Same defect as the 2026-12-09 lesson-inbox report, now folded and closed.
- Fix: patch advance wrapped in try/catch, warn-and-continue on the current durable runtime; `test_manager_patch_failure_is_not_fatal` pins it. Native helpers rebuilt for 6.16.2 (Go 1.27.4, twice byte-identical).
- Verified by execution: focused toolchain tests, full suite and validator inside the gate; published assets downloaded, hashes verified, extracted ZIP run from outside; live install updated TO 6.16.2 and `skyrim-forge doctor` run. `go test -race` NOT RUN locally (no C compiler); CI's ubuntu gate owns it.
- Shipped: commit `55817c9`, tag v6.16.2; CI on that SHA all green (including the ubuntu reproducible gate, where the go race step PASSes), Dependabot/code-scanning/secret-scanning alerts 0/0/0; all 7 assets downloaded and `sha256sum -c` clean; extracted ZIP: version 6.16.2, doctor PASS, bridge `--check` ok. Live install: `Update-Forge.ps1 -ReleaseVersion 6.16.2` installed (patch step warned and continued, exactly the new behaviour); installed copy verified from its own folder: version 6.16.2, doctor PASS, `verify --quick` PASS, bridge present. The first evidence commit reddened CI's Development preflight (`QUALITY.md` counted as a product file after the tag, STALE_VERSION); `scripts/preflight.py` now lists it as evidence like STATE.md/PLAN.md.

### Forge 6.16.1: ship the MCP bridge in the archives (2026-12-12)
- 6.16.0 (`00841fe`) CI and the release workflow were green and v6.16.0 published with all assets hash-verified, but extracting the ZIP at the live-install step showed no `forge_mcp.py`: `delivery.PRODUCT_FILES` never listed it, so ZIP/wheel/sdist dropped it while MANIFEST (all tracked files) included it and the tree-based tests passed. Tag v6.16.0 is left published and superseded by this patch (the release workflow never rebuilds a tag); no live install took 6.16.0.
- Fix: `forge_mcp.py` added to `PRODUCT_FILES`; `test_cli_shim` pins it. Native helpers rebuilt for 6.16.1 (Go 1.27.4, twice byte-identical).
- Verified by execution: focused shim/contract tests, full suite and validator inside the gate; published assets downloaded, `sha256sum -c` clean, extracted ZIP run from outside (version, doctor, bridge `--check`, full MCP handshake). `go test -race` again NOT RUN locally (no C compiler); CI's ubuntu gate owns it.

### Forge 6.16.0: AI-first contract (2026-12-12)
- Start: `1b397c2` (6.15.1 + CLibDT in-tree commit). Reference: the finished forges' 2026-12-11 AI-first commits (same `--json` strip, `forge_mcp.py` bridge template, agent-contract test shape).
- `--json` accepted anywhere in the line and selects the compact one-line form (stdout and stderr); pretty remains the default, so existing callers and the invocation-log keys are unchanged.
- `forge_mcp.py` (new): stdlib-only stdio bridge, tools `skyrimforge_plan/capabilities/doctor/run`, 60k output cap with a narrow-the-call note, `--check` offline handshake. The 75-tool server (`forge mcp`, `--surface compact`) is unchanged.
- `guide [workflow|mcp|errors|release]` and `verify [--quick]` (new): cold-start/MCP/errors/release answers as JSON; self-test plus doctor ending in a flat failures list, `--quick` naming doctor as skipped.
- `plan` routes 15 -> 22 in both SKYRIM-FACTS.json mirrors; "make a follower mod", "inspect this plugin", FOMOD, SKSE, fps, load-order sorting and crash-log goals now route.
- Pre-existing local failures fixed at cause: the manifest test failed on the stale post-release manifest (regenerated by the gate) and `test_toolchain_v42` rglobbed the whole tree, tripping on the deliberately gitignored CLibDT supplied copy; it now scans tracked files. Two working copies (`.gitignore`, `docs/LOCAL-TOOL-COVERAGE.md`) were CRLF against `eol=lf`; renormalized to LF (no content change).
- Native helpers rebuilt for 6.16.0 with the pinned Go 1.27.4 (official go.dev download, sha256 verified, kept in scratch only): two builds byte-identical (win `be4d9c9d...`, linux `2b0841cf...`).
- Verified by execution (local): focused contract suites, full unit suite and the repository validator; see VALIDATION.json for the exact categories. The validator's `go test -race` step did NOT run locally — this machine has no C compiler (gcc/clang/zig absent, no WSL distro) — while gofmt, vet, tests and both reproducible builds PASS. CI's ubuntu gate runs the race step.
- Not done: push, tag, release assets, live-install update (operator calls publication). `AGENTS.md` loop additions for verify/bridge were refused by the protected-instruction-file gate and left for the owner; this file and PLAN.md carry the loop instead.
- Lesson inbox read and triaged, none folded by the 6.16.0 change: PapyrusCompiler reproducibility and missing-PEX batch drops; PEX header user/machine scrub in release-validate; `--read-root` for mirrored projects; PyNifly 30.4.0 pin; DIAL subtype numbers (skills); NiflySharp GetShader typing (skills). Two Dec 4 files (SPID A+B, Nexus changelog) were already folded in 6.15.1. The Dec 9 shared-Python patch-update defect was folded in 6.16.2 and closed.

### Forge 6.15.1: Nexus changelog box, undeploy, FOMOD exclusivity (2026-12-04)
- Start: `9f42af9` (6.15.0). Ten `lessons/` files folded in and closed (two were deleted unread by a loop and recovered from the sessions that wrote them).
- `nexus-changelog` (new, CLI only): one change per line for the Nexus/Vortex changelog box; rule also in `skyrim-nexus-publishing`.
- `undeploy`: skipped files reported, `PARTIAL` / exit 1, `--force-restore`, hard-link restore; `deploy` keeps the first backup on a redeploy.
- `fomod-validate`: mutually exclusive conditional installs are not collisions (`analyze_plan_files`). The package that reported it was not available; proven on built fixtures only.
- `papyrus-compile`: 127.6 s to 5.1 s on the real compiler (four probe scripts, both game source folders), equal PEX sizes; measured with a scratch copy of the config because external processes are off in the live one.
- `plugin-build`: HEDR 1.70 / IDs from 0x800 by default, `form_id_layout: compact` for the 1.71 layout. Not done from that lesson: `FACT` in a plan, and a `plugin-info` warning for light IDs below 0x800.
- SPID lint: several `A+B` terms in one filter field (both linters).
- Declined: `bsa-extract` writing outside the workspace (the write boundary is deliberate; since 6.15.0 the refusal names the accepted folder and the fix).
- `Install-Skyrim-Pack.ps1 -ReplaceEdited`. The lesson's other half (register the MCP server at project scope) is declined: see `DECISIONS.md`.
- Gate: `validate_repository.py --scope full --write-reports` twice plus a confirming run, all PASS (577 tests); preflight PASS; one verifier pass (ten findings: changelog group names outside the usual list, a wrapped line that starts with a version, `[v1.2.0]`, a footer after a rule, the stale HEDR line in `PLUGIN-INVARIANTS.md`, `form_id_layout` missing from the schema and its type check fixed before the commit; left: `[Unreleased]` is skipped without a note, older `changed_backup` copies are not pruned, a batch compile timeout names no script).
- Shipped: the first push `1b48356` failed CI preflight (the manifest was written while the new test file was untracked) and published nothing. Fixed in `64352754b2a3e413c70ca4c2f00a83a8f19462b0`: CI and release success on that SHA; tag `v6.15.1` on it with 8 assets, 7/7 matching `SHA256SUMS.txt`; the extracted ZIP runs `forge.cmd version` (6.15.1), `doctor` PASS, `nexus-changelog --help` and an MCP session listing 75 tools from outside its folder. 0 open Dependabot/code-scanning/secret-scanning alerts.
- Live install: `Update-Forge.ps1 -ReleaseVersion 6.15.1` (config backed up first; 6.15.0 kept as last good); `version` 6.15.1, doctor PASS (exit 0, `tool:xmake` listed as before), self-test PASS; `config.toml` changed only in the version string. Installed files were not compared against the manifest this time.
- Not verified: `undeploy`, `deploy` and `plugin-build` output were not exercised in a game; `nexus-changelog` output was not pasted into a real Nexus page.

### Forge 6.15.0 owner pass: errors, startup, uninstall, houseCARL skills from its release (2026-12-03)
- Start: `cc37864` (6.14.0). Baseline and ranked findings: `PLAN.md`.
- CLI: error JSON gains `usage`, `example`, `fix`, `accepted_roots`, `did_you_mean` (still on stderr, same four base keys); `--help` lists 115 commands, each command's help ends with a parsed example; `doctor` adds `groups` and `failures`. `measure_startup.py` medians: import 218 -> 63 ms, `--help` 228 -> 137 ms, `version` 216 -> 133 ms, doctor 1,062 -> 681 ms.
- Installers: `Uninstall-Forge.ps1` (dry run by default), the AppData guard for packaged desktop shells (own package only, after a copy in another app's cache blocked a real install), one `config.toml.before-reverse.bak`.
- Dependabot: `MANIFEST.json` and the SBOM skip `.github/`; `actions/setup-go` 7.1.0 (pull request 31 closed by the push).
- houseCARL 2.2.1 through its gate: asset SHA-256 `9f5cb81a...` equals the GitHub digest, install from the verified ZIP, `-CheckOnly` "houseCARL 2.2.1 verified ... plugin 2.2.1", MCP handshake serverInfo 2.2.1 with 30 tools.
- Issue 32: the seven houseCARL skills left the pack (43 skills remain) and are installed from the installed houseCARL release; Forge's skills are tested against `housecarl-tools.json` (live `tools/list` equality check passed). Six skills houseCARL no longer ships stay Forge-owned and were rewritten for the 2.2.1 tools; their worked examples were not re-run against a load order.
- Gate: `validate_repository.py --scope full --write-reports` twice plus a confirming run, all PASS (555 tests, 8 skipped); preflight PASS; one verifier pass (two stale lines and a link-handling nit, fixed before the commit).
- Shipped: pushed `c888a4039408e94c3687e01633d1c95ace0a2c1d`, exact-SHA checks 18/18 success (CI incl. Python 3.11, CodeQL, release); tag `v6.15.0` on that SHA with 8 assets, 7/7 matching `SHA256SUMS.txt`; the extracted ZIP runs `forge.cmd version` (6.15.0), `doctor` PASS with no failures, and an MCP session listing 75 tools, from outside its folder. 0 open Dependabot/code-scanning/secret-scanning alerts. Issue 32 closed by the commit.
- Live install: `Update-Forge.ps1 -ReleaseVersion 6.15.0` (config backed up first; 6.14.0 kept as last good); 367/367 files match the release manifest, doctor PASS, self-test PASS; `config.toml` changed only in the version string. houseCARL's seven skills are in all six provider folders, `oar-authoring` retired (an edited copy in one Hermes profile preserved), `Install-Skyrim-Pack.ps1 -Check` passes.
- Machine notes, not changed: `doctor` lists `tool:xmake` (the installed xmake no longer matches its configured hash); an old houseCARL 1.9.0 copy sits in the default houseCARL folder beside the 2.2.1 install that is in use; `forge maintain` lists old skill backups and config backups for removal.
- Not verified: nothing loaded in game; `Uninstall-Forge.ps1 -Apply` against a real profile; the AppData redirect path inside a packaged shell beyond the one real install; houseCARL's own installer.

### Forge 6.14.0 pin moves: CommonLibSSE-NG 17, Go 1.27.4, houseCARL 2.2.0 (2026-12-01)
- Start: `47df12c` (6.13.1). `check_freshness.py --online` reported DRIFT for all three pins.
- CommonLibSSE-NG v14.1.0 -> v17.0.0 (`0048f73`): both locks, upstream v17 dependency list, commonlib-shared `def5f6c` via upstream's SHA512 fetch, `COMMONLIB_PREBUILT OFF`. Real build with an isolated config: `forge native-scaffold` + `forge native-build --approve` end to end, MSVC 19.52.37029.0, CMake 4.5.0-rc1, Ninja, vcpkg baseline `00c5775`, 546/546 steps, no prebuilt; `ForgeProbe17.dll` 489,472 B (sha256 `1721f11d...`), PE audit PASS, exports SKSEPlugin_Load/Query/Version, imports only Windows/UCRT/VC runtime. Template unchanged. `previous_pin` and `docs/NATIVE-SOURCE-LOCK.md` keep the v14.1.0 route and list the v15-v17 breaks.
- `sdk-install` retains a clean older-pin checkout as `<id>.pin-<12>`. Live vault: v14.1.0 kept at `commonlibsse_ng.pin-896f6d02e465`, v17.0.0 fetched, all five SDKs `current`.
- Go 1.27.4: helpers rebuilt twice byte-identical (linux `d007fbbc...`, win `893afd1d...`); CI "Reproducible repository gate" reproduced them on the pushed SHA.
- houseCARL 2.2.0: asset SHA-256 `677c0c2e...` equals the GitHub digest (online pin test PASS). The 6.13.1 installer replaced only `server\`, leaving 2.1.1 skills that call the refused `housecarl_skypatcher_layer`; the installer now installs the plugin files too (backup, full rollback; verifier found and the fix closed a rollback gap for newly added items). Live: `-CheckOnly` failed on the stale plugin files, the rerun installed them, `-CheckOnly` then PASS ("houseCARL 2.2.0 ... plugin 2.2.0"); MCP handshake serverInfo houseCARL 2.2.0, 31 tools, `housecarl_layer` present, old name absent. Pack skills use `housecarl_layer` and `provider=` (checked against the live tools/list schema).
- Gate: `validate_repository.py --scope full --write-reports` PASS (517 tests, 7 skipped; the first run caught a form feed in STATE.md and stale version strings in README.md and main.go), preflight PASS.
- Shipped: pushed `704717d25c18bb96e224304f331c767ca4c59c6f`; every check on that SHA success (CI incl. reproducible gate and Windows installer, CodeQL x4, Dependabot, Publish release); tag `v6.14.0` on that SHA with 8 assets, all matching `SHA256SUMS.txt`; the extracted ZIP runs `forge.cmd version` (6.14.0), `doctor` PASS with 0 warnings and an MCP session (75 tools) from outside its folder. 0 open Dependabot/code-scanning/secret-scanning alerts.
- Live install: `Update-Forge.ps1 -ReleaseVersion 6.14.0` (config backed up first; 6.13.1 kept as last good); 617/617 files match the release manifest; `skyrim-forge doctor` PASS with 0 warnings; self-test PASS; `config.toml` changed only in the version string.
- Not verified: no v17 DLL loaded in Skyrim; houseCARL 2.2.0 tools beyond the handshake were not exercised against the load order.

### Forge 6.13.1 field-report fixes and presentation (2026-11-25)
- Start: `109a8f3` (6.13.0). Baseline: preflight PASS, `validate_repository.py --scope full` PASS (509 tests), 0 open Dependabot/code-scanning/secret-scanning alerts, no open PRs.
- Fixed: `champollion-decompile` passed `-d`, which Champollion 1.0.1 rejects; options now come from the configured build's `--help`. Real 1.0.1 binary: an installed `actor.pex` decompiles to `actor.psc` (PASS); `--recursive` returns the named error. Fake 1.0.1/1.3.2 tools in `tests/test_adapter_outputs.py` (the 1.0.1 test fails on 6.13.0).
- Fixed: `audit_plugin_headers.py --master-root` failed every HEDR 1.70 plugin mastering the AE Skyrim.esm. Real files: a HEDR 1.70 full plugin from the game folder FAILs with the 6.13.0 script and PASSes now; Update.esm and Dawnguard.esm still PASS. Five chain fixtures; `tests/test_plugin_header_audit.py` runs them in the suite.
- Presentation: `docs/presentation/` hero, social preview and three terminal shots captured from real `skyrim-forge` runs (doctor; plugin-info, pex-info, bsa-info on vanilla files; plan, facts, ck-info), paths redacted. `assets/hero.svg` (an old "unsupported 6.0.0 mirror" banner) removed.
- Gate: full validator with `--write-reports` twice plus a confirming run, all PASS (512 tests); preflight PASS.
- Shipped: pushed `cdd55a1d06ad505a1466c421c7095f3e3f0da054`, exact-SHA checks 17/17 success (CI, CodeQL, release); tag `v6.13.1` on that SHA with 8 assets, all matching `SHA256SUMS.txt`; the extracted ZIP runs `forge.cmd version` (6.13.1), `doctor` PASS with 0 warnings, and an MCP session listing 75 tools, from outside its folder. 0 open Dependabot/code-scanning/secret-scanning alerts after the push.
- Live install: `Update-Forge.ps1 -ReleaseVersion 6.13.1` (config backed up first; last good release kept); 617/617 files match the release manifest, doctor PASS with 0 warnings, self-test 18/18; `config.toml` changed only in the installer-owned version string; external processes and UI automation stay off. Both field reports are cleared.
- Not verified: nothing loaded in game. The social preview image has to be uploaded by hand in the repository settings.

### Forge 6.13.0 parity with Fallout 4 Forge (2026-11-15)
- Start: `a0ba8f4` (6.12.6). Reference read in place, not modified: Fallout 4 Forge 0.1.1. Item 9 (deterministic package) dropped: already covered by `release-build` and `tests/test_core.py`.
- Gate on the installed game (counts and hashes; throwaway config, game files read only):
  - Native BSA: 508/508 archives in Data re-serialize byte-identical; 83,061 folder/file hashes recomputed with 0 mismatches; 509/509 decoded files (123 LZ4) equal BSArch 0.9e output; an archive packed by Forge (LZ4 and stored) unpacks in BSArch with 85/85 files equal.
  - PEX: 12,223/12,223 loose scripts parse (big-endian, game 1, 12,220 at 3.2 and 3 at 3.1).
  - NIF: 1,572/1,572 meshes sampled from Skyrim - Meshes0.bsa parse with consistent block sizes (11,532 texture refs). Blender 5.3.0 + PyNifly 30.3.0 round trip of vanilla weapons/iron/longsword.nif (sha256 876d2351...): 8 meshes, 26 blocks before and after, same 9 texture paths.
  - Papyrus: a planted call to an undefined function gives exactly one diagnostic from the official compiler (4,4 0-based) and from Caprica 0.3.0 (4,5); both report column 5 after normalization; clean scripts compile to Skyrim PEX with both. An undefined variable gives two official lines (the second is a cascade) and one Caprica line.
  - Voice: a synthetic 1 s WAV -> XWM 6,756 B (xwmaencode) + LIP 198 B (LipGenerator) -> FUZ 6,966 B (sha256 b47cc337...).
  - Records worker (Mutagen.Bethesda.Skyrim 0.54.4.0): EditorID index of the active 2,942-plugin load order = 578,136 EditorIDs from 3,547,169 records in 12.6 s; `IronSword` exact find in 2.4 s -> 012EB7:Skyrim.esm, winner USSEP (same as houseCARL); new light QUST with script ForgeGateGood and Start Game Enabled -> 000800, VMAD present, Forge's SEQ parser sees the flag, `validate` PASS.
  - Spriggit 0.41.0: ccffbsse002-crossbowpack.esl (81 records, 75 YAML files) round-trips record-equal; not byte-equal.
  - Nexus GraphQL: 31 page IDs verified by API (four first guesses were wrong and were corrected by name lookup).
- Not verified: no Creation Kit job was run with `--approve` and nothing was deployed into the game (game Data stays read-only); nothing was loaded in Skyrim. Packed BSAs and generated voice files are not tested in game.
- Shipped: pushed `b7aced91ce21829f2ea70746311ba5c78e90402c`, exact-SHA CI 16/16, 0 open Dependabot/code-scanning/secret-scanning alerts; tag `v6.13.0` on that SHA with 8 assets matching `SHA256SUMS.txt`; the extracted ZIP ships the worker source and both new references and runs `forge.cmd version` (6.13.0), `doctor` PASS, `plan` and an MCP handshake (75 tools) from outside its folder.
- Live install: `Update-Forge.ps1 -ReleaseVersion 6.13.0` (config backed up first; last good release kept); 613/613 files match the release manifest, doctor PASS with 0 warnings, self-test 18/18, `ck-info` finds 16 switches plus xwmaencode and LipGenerator. `tools-sync --approve` bound the identical Spriggit, Caprica and PyNifly copies already on the machine (0 bytes downloaded; a second run also 0) and kept the user's own Champollion 1.0.1. allow_external_processes and allow_ui_automation stay false, so `worker-build` and the external-tool commands wait for that switch. Kimi's skills folder holds an older, unowned skyrim-forge 6.1 skill that the installer preserved.

Older releases (6.12.6 and earlier): `RELEASE-LOG.md`.
