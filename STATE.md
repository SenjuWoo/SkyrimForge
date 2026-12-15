# Skyrim Forge state

Current truth only. Per-release verification records: `RELEASE-LOG.md`. Behaviour changes: `CHANGELOG.md`. Open work: `PLAN.md`. Release steps: `RELEASING.md`.

## Current state

- Version: 6.19.0, committed locally, not yet published. Published and installed: 6.18.0 (`33a289f`, tag v6.18.0; live install at `%LOCALAPPDATA%\Skyrim-Tools\Skyrim-Forge`, see RELEASE-LOG.md).
- Last known good: 6.18.0, shipped through the full chain (CI and release on the exact SHA, assets hash-verified, extracted ZIP run from outside, live install updated, doctor PASS).
- Interface: one CLI (`forge`; `skyrim-forge` through the bundle shim). JSON on stdout; exit 0 ok, 1 findings, 2 named failure, 3 Forge defect. `--json` anywhere selects the compact form; a usage error under `--json` is one stdout envelope with `next`. `doctor`, `capabilities` and `facts` answer bounded by default and take `--full`. Opt-in typed MCP server (`forge mcp`; `forge guide mcp` reads the live tool count and CLI-only list) and the lean bridge `forge_mcp.py` (plan, capabilities, doctor, run). Agent contract: `AGENTS.md`.
- Pack: the Forge skills in `integrations/skyrim-pack/skills`; houseCARL's own skills come from the installed houseCARL release through `Install-Skyrim-Pack.ps1`. `doctor` reports drift of installed copies by content hash.
- Pins: houseCARL 2.2.3, CommonLibSSE-NG v20.1.0, Go 1.27.5, native helper `NATIVE_VERSION` 6.18.0 (the helper binaries did not change in 6.19.0).

## Verified by execution

- Full local gate on the 6.19.0 tree: `python scripts/validate_repository.py --scope full --write-reports` (see its summary output and `VALIDATION.json`); `python scripts/preflight.py`.
- Same-version update no-op against the live 6.18.0 install: 3.5 s under Windows PowerShell 5.1, install proven against its own manifest, no download.
- Native path: a scaffolded SKSE plugin built by `forge native-build` against CommonLibSSE-NG v20.1.0 (6.18.0).
- Launchers from a folder named with `!`, a space, parentheses and a non-ASCII letter (`tests/test_cli_shim.py`).

## Not verified

- No in-game proof: SKSE load and save, FOMOD installs through a real MO2 or Vortex, dialogue audio in game.
- 6.19.0 is not pushed, tagged, published or installed; the live install is still 6.18.0.
- Python 3.11 runs only in CI.
- houseCARL's own installer (`houseCARL-Setup.exe`) is not run by Forge.
- Performance evidence is frame-time arithmetic on external captures; there is no automatic profiler.
- FOMOD `SelectAny`, `SelectAtLeastOne` and `SelectAll` receipts are partial by design.

## Next

NEXT ACTION: publish 6.19.0 by `RELEASING.md` (push, exact-SHA CI and CodeQL, alerts, workflow tag and assets, asset check, then `Update-Forge.ps1` on the live install and `skyrim-forge doctor`). Open rows: `PLAN.md`.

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
