# Skyrim Forge state

Latest change, 6.21.2 (2026-12-30): see the top of `CHANGELOG.md`; evidence in `QUALITY.md`. The open rows of the audit of that day are in the bundle's `PLAN.md` (T01).

Current truth only. Per-release verification records: `RELEASE-LOG.md`. Behaviour changes: `CHANGELOG.md`. Open work: `PLAN.md`. Release steps: `RELEASING.md`.

## Current state

- Version: 6.21.2 (committed, not released; the live install and the last tag are 6.21.1, `9250fcc`): CommonLibSSE-NG v22.7.0, `bodyslide-oracle`, `nexus-source-pack`, the Mantella config check in `data-validate`. `worker-build` not run (needs `safety.allow_external_processes`).
- Interface: one CLI (`forge`; `skyrim-forge` through the bundle shim). JSON on stdout; exit 0 ok, 1 findings, 2 named failure, 3 Forge defect. `--json` anywhere selects the compact form; a usage error under `--json` is one stdout envelope with `next`. `doctor`, `capabilities` and `facts` answer bounded by default and take `--full`. Opt-in typed MCP server (`forge mcp`; `forge guide mcp` reads the live tool count and CLI-only list) and the lean bridge `forge_mcp.py` (plan, capabilities, doctor, run). Agent contract: `AGENTS.md`.
- Installers: `Update-Forge.ps1` moves its own working directory out of the install folder and stops before any download when another process holds it; `Register-MCP.ps1` defers to the bundle toolbox (case-safe `~/.claude.json` read) and removes this install's own user-scope entry; houseCARL update backups live in `%LOCALAPPDATA%\Skyrim-Forge\backups\housecarl` (newest of each kind).
- Pack: the Forge skills in `integrations/skyrim-pack/skills`; houseCARL's own skills come from the installed houseCARL release through `Install-Skyrim-Pack.ps1`. `doctor` reports drift of installed copies by content hash.
- Pins: houseCARL 2.2.3, CommonLibSSE-NG v22.7.0 (`2893e6b`), Mutagen 0.55.0, PyNifly V30.4.0, SPID 7.3.3 (`5baaaf4`), KID 5.0.1, BOS 4.0.0, Community Shaders v2.2.2, xEdit/BSArch 4.1.5f, Go 1.27.5, native helper `NATIVE_VERSION` 6.18.0.

## Verified by execution (6.20.0, 2026-12-22)

- Full gate: `python scripts/validate_repository.py --scope full --write-reports` (`VALIDATION.json`) and `python scripts/preflight.py`.
- Native path (6.21.2, 2026-12-30): `native-scaffold` then `native-build` against CommonLibSSE-NG v22.7.0 from source, PE audit and `release-validate` PASS on the DLL; 833 s with two compile jobs at low priority.
- `bodyslide-oracle` with the real BodySlide 6.2.0: three installed outfits (5 to 10 shapes, up to 30,857 vertices and 611 morphs) equal the rebuild exactly; so does an outfit with a dynamic cloth shape. One moved vertex (also in the dynamic shape), a swapped, cut-off or missing weight mesh, a damaged `.osd` and a preset name that does not exist each fail. In a sample of 1,168 installed projects about 2% name slider data that is not there.
- Records worker 1.1.0 on Mutagen 0.55.0: `records-show --fields` on Skyrim.esm (weapon, spell, magic effect, NPC with scripts, the MQ101 quest) and the round trip in `tests/test_records_worker.py`.
- `runtime-logs` on a real log folder (399 files, 370 DLLs) in about 5 s.
- Texture output: BC7 at 49 to 55 dB PSNR against the source art, tiling generators, DX10 headers read back.
- One mod from typed plans to the delivered ZIP: `tests/test_end_to_end.py`.

## Not verified

- No in-game proof: SKSE load and save, FOMOD installs through a real MO2 or Vortex, dialogue audio in game.
- Python 3.11 runs only in CI.
- Live skill drift left by design: two edited Hermes `profiles/skyrim` copies (kept without `-ReplaceEdited`), the Claude `housecarl` folder holding houseCARL's own server copy. Doctor names each as a warning with its fix. On Claude houseCARL's plugin owns its skill names; the old top-level `spid-authoring` was retired in 6.19.6 (kept under `.skyrim-forge-skill-work\retired-*`).
- houseCARL's own installer (`houseCARL-Setup.exe`) is not run by Forge.
- Performance evidence is frame-time arithmetic on external captures; there is no automatic profiler.
- FOMOD `SelectAny`, `SelectAtLeastOne` and `SelectAll` receipts are partial by design.

## Next

NEXT ACTION: `forge worker-build --approve` in the live install once the owner allows `safety.allow_external_processes`. After that the open rows in `PLAN.md` (L2-L4; P7 waits on the bundle session; G1 is operator-run).

## Dead ends

- Hashing `.github/` into `MANIFEST.json`: every Dependabot workflow PR failed the manifest test (6.15.0).
- Rewriting Git history to drop old helper binaries: tags would move; `git gc` packs them instead. The one rewrite so far (6.20.3, example paths, on the owner's order) changed every commit id: a clone from before it must be cloned again, never pushed.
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
