# Skyrim Forge state

Current truth only. Per-release verification records: `RELEASE-LOG.md`. Behaviour changes: `CHANGELOG.md`. Open work: `PLAN.md`. Release steps: `RELEASING.md`.

## Current state

- Version: 6.19.6, published and installed (`dcaa460`, tag v6.19.6; live install at `%LOCALAPPDATA%\Skyrim-Tools\Skyrim-Forge`, one rollback copy beside it; see RELEASE-LOG.md).
- Last known good: 6.19.6, shipped through the full chain (CI and CodeQL on the exact SHA, workflow tag and assets, `SHA256SUMS.txt` and attestations verified, extracted ZIP run from outside, live install updated, doctor PASS).
- Interface: one CLI (`forge`; `skyrim-forge` through the bundle shim). JSON on stdout; exit 0 ok, 1 findings, 2 named failure, 3 Forge defect. `--json` anywhere selects the compact form; a usage error under `--json` is one stdout envelope with `next`. `doctor`, `capabilities` and `facts` answer bounded by default and take `--full`. Opt-in typed MCP server (`forge mcp`; `forge guide mcp` reads the live tool count and CLI-only list) and the lean bridge `forge_mcp.py` (plan, capabilities, doctor, run). Agent contract: `AGENTS.md`.
- Installers: `Update-Forge.ps1` moves its own working directory out of the install folder and stops before any download when another process holds it; `Register-MCP.ps1` defers to the bundle toolbox (case-safe `~/.claude.json` read) and removes this install's own user-scope entry; houseCARL update backups live in `%LOCALAPPDATA%\Skyrim-Forge\backups\housecarl` (newest of each kind).
- Pack: the Forge skills in `integrations/skyrim-pack/skills`; houseCARL's own skills come from the installed houseCARL release through `Install-Skyrim-Pack.ps1`. `doctor` reports drift of installed copies by content hash.
- Pins: houseCARL 2.2.3, CommonLibSSE-NG v21.0.0 (`69dc31f`), Mutagen 0.55.0, PyNifly V30.4.0, SPID 7.3.3 (`5baaaf4`), Community Shaders `57a360d`, xEdit/BSArch `cf35f0b`, Go 1.27.5, native helper `NATIVE_VERSION` 6.18.0 (the helper binaries did not change in 6.19.0).

## Verified by execution

- Full local gate on the 6.19.3 tree: `python scripts/validate_repository.py --scope full --write-reports` (see its summary output and `VALIDATION.json`); `python scripts/preflight.py`.
- 6.19.3 release chain and live install (RELEASE-LOG.md): CI and CodeQL green on `fbee975`, assets hash- and attestation-verified, `Update-Forge.ps1` from the installed copy with the verified archive and its GitHub digest, `skyrim-forge doctor` PASS.
- `Setup-HouseCarl.ps1` leaves `uabs-setup-state.json` byte-identical on an unchanged rerun (`tests/test_windows_provider_bridge.py` under Windows PowerShell 5.1; a 5.1-written file re-run under PowerShell 7 was checked by hand in 6.19.1).
- Same-version update no-op against the live install: 3.5 s under Windows PowerShell 5.1, install proven against its own manifest, no download.
- Native path: a scaffolded SKSE plugin built by `forge native-build` against CommonLibSSE-NG v21.0.0 (546/546 steps, `COMMONLIB_PREBUILT OFF`) with trimmed source roots; PE audit and `release-validate` PASS on the staged DLL (6.19.5; v20.3.0 in 6.19.2).
- Records worker on Mutagen 0.55.0: `worker-build`, `records-show` and `records-find` against Skyrim.esm (6.19.2); `worker-status` of a fresh build reports 0.55.0.0, the version the `mutagen.version` fact names (6.19.3).
- PyNifly V30.4.0: `nif-blender roundtrip` of a Skyrim SE mesh through Blender 5.3.1 (6.19.2).
- Update watch: every `upstreams.json` row is current, held with a reason (KID) or declared manual (6.19.2; CommonLibSSE-NG, Community Shaders and xEdit moved in 6.19.5).
- Launchers from a folder named with `!`, a space, parentheses and a non-ASCII letter (`tests/test_cli_shim.py`).

## Not verified

- No in-game proof: SKSE load and save, FOMOD installs through a real MO2 or Vortex, dialogue audio in game.
- Python 3.11 runs only in CI.
- Live skill drift left by design: two edited Hermes `profiles/skyrim` copies (kept without `-ReplaceEdited`), the Claude `housecarl` folder holding houseCARL's own server copy. Doctor names each as a warning with its fix. On Claude houseCARL's plugin owns its skill names; the old top-level `spid-authoring` was retired in 6.19.6 (kept under `.skyrim-forge-skill-work\retired-*`).
- houseCARL's own installer (`houseCARL-Setup.exe`) is not run by Forge.
- Performance evidence is frame-time arithmetic on external captures; there is no automatic profiler.
- FOMOD `SelectAny`, `SelectAtLeastOne` and `SelectAll` receipts are partial by design.

## Next

NEXT ACTION: the open rows in `PLAN.md` (K1 KID 5 placement lifts the KID hold; L1-L4 from the 2026-12-17 lessons, L5 from 2026-12-18; M1 stale-ledger cleanup in `maintain`; P7 waits on the bundle session; G1 is operator-run).

## Dead ends

- Hashing `.github/` into `MANIFEST.json`: every Dependabot workflow PR failed the manifest test (6.15.0).
- Rewriting Git history to drop old helper binaries: tags would move; `git gc` packs them instead.
- A second changelog file (`CHANGELOG.txt`): nothing read it; removed in 6.19.0.

## Map

| Area | Where |
|---|---|
| CLI, exit codes, bounded listings | `skyrim_forge/cli.py`, `cli_help.py`, `errors.py` |
| Doctor groups, skill drift, summary | `skyrim_forge/environment.py` |
| Guide topics, facts, plan routes | `skyrim_forge/facts.py`, `references/SKYRIM-FACTS.json` |
| Typed MCP server / lean bridge | `skyrim_forge/mcp_server.py` / `forge_mcp.py` |
| Maintenance, provider homes, scheduled task | `skyrim_forge/maintenance.py` |
| Install, update, uninstall, skill sync | `Install-or-Update.ps1`, `Update-Forge.ps1`, `Uninstall-Forge.ps1`, `scripts/Provider-Skills.ps1` |
| Version mirrors, native pin | `scripts/bump_version.py`, `skyrim_forge/native_helper.py` |
| Gates | `scripts/preflight.py`, `scripts/validate_repository.py` |

## Commands

Quick gate `python scripts/preflight.py`; release gate `python scripts/validate_repository.py --scope full --write-reports` (one pass); version `python scripts/bump_version.py --check`; timings `python scripts/measure_startup.py`. Logs: `~/.skyrim-forge/logs/invocations.jsonl`, `%LOCALAPPDATA%\Skyrim-Forge\logs\` (`skill-install.log`, `owner-update.log`).
