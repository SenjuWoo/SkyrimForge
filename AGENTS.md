# Working on Skyrim Forge

The agent contract for this repository and its installed copy. The repository is the product; a release is a separate, gated act (`RELEASING.md`).

## Entry and the trio

- Entry: `forge <command>` (`forge.cmd` in the install root, `skyrim-forge` through the bundle shim, `python -m skyrim_forge` from the checkout root).
- `forge doctor` health by cause (`payload`, `toolchain`, `game`, `skills`), every problem with its fix; a missing game or optional tool is a warning, not a failed Forge.
- `forge plan "<goal>"` routes a request to commands; `forge capabilities` lists commands and capability levels.
- `forge verify --quick` self-test verdict in seconds (`forge verify` adds doctor).
- `forge guide [workflow|mcp|errors|release]` short answers for a cold start.

## Contract

- Every command prints JSON on stdout. `--json` anywhere in the line selects the compact one-line form; pretty is the human default.
- Exit codes: 0 ok, 1 findings, 2 named failure (bad input, missing tool, refused write, usage error), 3 Forge defect.
- Failures are JSON on stderr with `error`, `message`, `fix`, `usage`, `example`, plus `accepted_roots` or `did_you_mean` where they apply. A usage error under `--json` is one envelope on stdout with `next` (the command to run next) and an empty stderr.
- `doctor`, `capabilities` and an unfiltered `facts` stay under 8 KB by default; `--full` prints everything (`tests/test_agent_contract.py` asserts the ceiling).
- `--help` and `--version` never start an action. No command prompts. Writes go to the configured workspace and need `--approve`; `--read-root DIR` grants one invocation read access outside the configured roots.
- MCP is opt-in: the typed server `forge mcp` and the lean bridge `python forge_mcp.py` (`--check` answers without a host).

## Source of truth

| What | Where |
|---|---|
| Product version and its mirrors | `skyrim_forge/version.py`; `python scripts/bump_version.py --check` lists every mirror, `bump_version.py X.Y.Z` writes them |
| Native helper version | `skyrim_forge/native_helper.py` (`NATIVE_VERSION`, equal to `writer/native-go/main.go`; bumped only with a rebuild) |
| Pins | `integrations/skyrim-pack/housecarl-pin.json`, `references/NATIVE-SOURCE-LOCK.json`, `references/SDK-LOCK.json`, `go-version` in `.github/workflows/ci.yml` and `release.yml` |
| houseCARL tool surface the skills are checked against | `integrations/skyrim-pack/housecarl-tools.json` (regenerate on every houseCARL pin move) |
| Current state, open work, decisions | `STATE.md`, `PLAN.md`, `DECISIONS.md`; release records in `RELEASE-LOG.md` |

Never move a pin because a newer tag exists; `scripts/check_freshness.py --online` names the gate for each one.

## Where the logic lives

| Area | File |
|---|---|
| CLI, exit codes, bounded listings, error JSON | `skyrim_forge/cli.py`, `errors.py`; per-command help and examples in `cli_help.py` |
| Doctor groups, skill drift, summary | `skyrim_forge/environment.py` |
| Guide, facts, plan routes | `skyrim_forge/facts.py`, `references/SKYRIM-FACTS.json` |
| MCP server and bridge | `skyrim_forge/mcp_server.py`, `forge_mcp.py` |
| FOMOD, architecture, quality, performance, sandbox | `fomod.py`, `architecture.py`, `quality.py`, `performance.py`, `vfs_sandbox.py` |
| Native scaffold, PE, BSA, PEX, NIF | `native.py`, `skse_pe.py`, `bsa.py`, `pex.py`, `nif.py` |
| Records worker (Mutagen, .NET) | `workers/SkyrimForge.Records/`, `skyrim_forge/records_worker.py` |
| Maintenance, provider homes, scheduled task | `skyrim_forge/maintenance.py` |
| Install, update, uninstall, skill sync | `Install-or-Update.ps1`, `Update-Forge.ps1`, `Uninstall-Forge.ps1`, `scripts/Provider-Skills.ps1` |
| Release publication | `scripts/publish_release.py`, `.github/workflows/release.yml` |

## Loop

```powershell
.\forge self-test                       # seconds
python scripts/preflight.py             # versions, control chars, manifest, critical tests
python scripts/run_tests.py [name] [--slowest 15]   # all or matching modules, in parallel; SBOM test needs: pip install .[test]
python scripts/validate_repository.py --scope full --write-reports   # the release gate, one pass
.\forge verify --quick --json           # self-test verdict, compact
python forge_mcp.py --check             # bridge handshake
```

The validator prints a summary (result and seconds per check, test counts, failures); `--verbose` or any failure prints the whole report. A new command needs a `cli_help.py` entry (`tests/test_cli_examples.py`). Do not claim `PASS` for a category that was skipped.

## Boundaries

- Live `Data`, saves, Vortex/MO2 staging, the tool vault and the installed Forge copy are inputs, not scratch space; tests use temp directories.
- `.bat`/`.cmd`/`.ps1` are CRLF; every other text file is LF (`.gitattributes`). No generated file may carry control characters.
- Public tracked text names only `SenjuWoo` (`tests/test_text_hygiene.py`).

## Adding a fix

1. Reproduce it with a failing test beside the existing suite.
2. Fix the root cause in the shared function, not at a call site.
3. Re-run the focused module, then the full gate.
4. Record behaviour in `CHANGELOG.md`, current truth in `STATE.md`, a policy choice in `DECISIONS.md`.

## Learning loop

- Before working, read `lesson-inbox/` and judge each lesson on its merits: a defect is fixed as above, anything else that holds is applied (or becomes a `PLAN.md` row), a wrong one is rejected. Close each with the bundle's `lesson.py done <file> --into <commit, file or row>` or `--into "rejected: <reason>"`.
- Whatever the next agent should not have to rediscover goes to the owner of what it is about, through the bundle's `lesson.py drop <owner>`: `skyrim-forge` for this Forge and its pack, the owner's id for anyone else's tool, forge or skill. A defect is one case of that, not the scope.

## Release

Follow `RELEASING.md` end to end; it ends with the live install and doctor. Report the starting and ending SHA, the version, what ran and what did not. Do not call a Windows, CMake or in-game test passed if it did not run.
