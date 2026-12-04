# Current plan (2026-12-03)

Target: 6.15.0, an owner upgrade pass (start `cc37864`, 6.14.0). Earlier per-release plans are in Git history; `STATE.md` holds the verified outcome of each release.

## Baseline at `cc37864`

| Measure | Value |
|---|---|
| preflight / unit suite / full validator | PASS 30 s / 517 tests OK (7 skipped) 113 s / PASS 107 s (9 categories) |
| open Dependabot / code-scanning / secret-scanning alerts | 0 / 0 / 0 |
| CI on `main` | success; Dependabot PR 31 red |
| `forge --help` warm, median of 5 | 262 ms (`import skyrim_forge.cli` 200 ms, bare `python -c pass` 42 ms) |
| `forge doctor`, median of 5 | 1,384 ms |
| `forge self-test` | 811 ms |
| Release ZIP / wheel / sdist | 7,462,399 / 2,899,181 / 7,565,825 B |
| Workspace on disk | 181.3 MB (`.git` 115.9 MB, 100 MB of it loose objects) |
| Agent bytes: `skyrim-forge/SKILL.md` + root `AGENTS.md` | 13,668 + 4,749 B; `STATE.md` 58,089 B |
| Pins (`check_freshness.py --online`) | houseCARL 2.2.0 vs upstream 2.2.1 DRIFT (moved to 2.2.1 in F5); the rest current |

## 6.15.0 tasks, ranked by cost to the owner

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| F1 | Dependabot PRs can never pass: `MANIFEST.json` hashes `.github/**`, so any workflow bump fails `test_packaging` (10 of 11 Dependabot PRs closed unmerged; PR 31 red). Keep CI-only files out of the hashed manifest; take setup-go 7.1.0 | pending | - | `cmd:python -m unittest tests.test_packaging tests.test_preflight` | - |
| F2 | Field report: `skyrim-tool-router` must carry the pack rules the bundle no longer writes into instruction files (read-only realms, verify before write, light-plugin HEDR ranges, MCM Helper default, structural is not runtime + rollback, doc set, adult-content line) | pending | - | `cmd:python -m unittest tests.test_pack_content_policy tests.test_pack_router_rules` | - |
| F3 | Stale docs: `RELEASING.md` (Go 1.23.2), `PUBLISH-TO-GITHUB.md` (5.0.0 hand procedure), `AUDIT.md` (October snapshot), orphan list in `STATE.md` | pending | - | `file:RELEASING.md` | - |
| F4 | Errors (lesson): a missing path prints only the path, a refused path names no accepted root, an unknown command dumps 2.4 KB of choices, nothing shows a working call. Fix in the shared handler: cause, usage, example, accepted roots, did-you-mean. JSON stays on stderr, keys and exit codes stay | pending | - | `cmd:python -m unittest tests.test_cli_errors` | - |
| F5 | houseCARL pin 2.2.0 -> 2.2.1 through its gate (asset SHA-256, install, `-CheckOnly`, handshake) | pending | - | `cmd:Install-HouseCarl.ps1 -CheckOnly` | - |
| F6 | `uabs-companion.json` in the repository (forge standard), checked against the launchers by a test | pending | - | `cmd:python -m unittest tests.test_companion_manifest` | - |
| F7 | Installers under an MSIX-packaged desktop app: a new top-level `%LOCALAPPDATA%` folder is redirected. Probe and create through a process outside the container, or stop with one line | pending | - | `cmd:python -m unittest tests.test_modular_installers` | - |
| F8 | No uninstall. `Uninstall-Forge.ps1`: dry run by default, removes only what the installer owns, keeps workspaces and config unless asked | pending | F7 | `cmd:python -m unittest tests.test_uninstall` | - |
| F9 | `doctor` split by cause (own payload, toolchain, game discovery), each failure with its fix; existing keys stay | pending | F4 | `cmd:python -m unittest tests.test_doctor_groups` | - |
| F10 | Startup: `version`, `--help` and usage errors load the whole service (200 ms import). Lazy imports; doctor's ten `git` calls | pending | F4 | `cmd:python scripts/measure_startup.py` | - |
| F11 | `--help` lists 115 names with no description. One line of help and one parseable example per command, enforced by a test that parses every example | pending | F4 | `cmd:python -m unittest tests.test_cli_examples` | - |
| F12 | Agent bytes: `SKILL.md` repeats discovery twice and carries the venv repair inline; `STATE.md` is 58 KB of release log. Route from the skill, move the rest to on-demand references and `docs/RELEASE-LOG.md` | pending | F2 | `file:integrations/skyrim-pack/skills/skyrim-forge/SKILL.md` | - |
| F13 | Lesson: `skyrim-versioned-workspace` copies a full snapshot per version and never prunes. Git first for new mods; snapshot projects keep active + previous | pending | - | `file:integrations/skyrim-pack/skills/skyrim-versioned-workspace/SKILL.md` | - |
| F14 | Dead copies and leftovers: five unread `skyrim_forge/*.schema.json`, empty `_seqcheck`, root `__pycache__`, 100 MB of loose Git objects (`git gc`) | pending | - | `cmd:python scripts/validate_repository.py --scope full` | - |
| F15 | Issue 32 (houseCARL's author): the pack ships stale copies of houseCARL's seven skills, and Forge's skills name tools 2.x retired. Drop the copies, install houseCARL's skills from the installed release into every provider, retire old copies with digest proof, test Forge's skills against the recorded tool surface | pending | F5 | `cmd:python -m unittest discover -s tests -p test_skyrim_pack_ownership.py`; `cmd:python -m unittest discover -s tests -p "test_pack_*.py"` | - |
| R1 | Version 6.15.0 mirrors, changelogs, DECISIONS, STATE; full gate twice | pending | F1-F15 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | - |
| R2 | Verifier pass on the diff | pending | R1 | verifier verdict | - |
| R3 | Commit, push, exact-SHA CI, release, asset hashes, `Update-Forge.ps1`, doctor | pending | R2 | `cmd:skyrim-forge doctor` | - |

## Decisions

- Error JSON stays on stderr. Failure output on stderr meets the forge standard, and moving it would break every caller that reads stdout for results only. New keys are additive.
- The mirrored `docs/`, `references/`, `schemas/` and `writer/published` copies stay: the wheel needs package data, and `validate_repository.py` and four tests enforce byte equality. Only the five package-root `skyrim_forge/*.schema.json` copies have no reader (`git grep` finds none outside the manifest).
- No Git history rewrite. 264 MB of helper binaries live in history (63 revisions of each); `git gc` packs them and the tags stay where they are.
- houseCARL's skills are synced from the installed release by Forge's own installer, not by running `houseCARL-Setup.exe`: that installer covers two of Forge's six providers and writes outside Forge's ownership ledger. Six skills that houseCARL no longer ships (biped slots, bulk record jobs, dialogue, FaceGen, Papyrus optimization, tool-output awareness) stay Forge-owned.
- MCP exposure of the 6.13 read-only commands stays in Open: it is a feature, not a defect.

Evidence for the findings: F1 `gh run view 47057640456 --log-failed` -> `AssertionError: Lists differ: ['.github/workflows/ci.yml: recorded 9566 ...` (`tests/test_packaging.py:67`); F4 `forge plugin-info C:\nope\x.esp` -> `{"error":"FileNotFoundError","message":"C:\\nope\\x.esp"}` (`skyrim_forge/safety.py:92,98`, `cli.py:203,359`), `forge frobnicate` -> 2,421 B; F10 `python -X importtime -c "import skyrim_forge.cli"` -> `skyrim_forge.service` 164 ms cumulative, cProfile of doctor -> `sdk.py:65(_git)` 10 calls 0.77 s of 1.13 s.

## Open

0. Put the 6.13 read-only commands (records, PEX, NIF, BSA, facts, plan, check) on the MCP surface.
1. Runtime proof for the commands that only have static or sandboxed evidence: a real SKSE load for `skse-inspect-pe` and `skse-audit-imports`, an MO2 and a Vortex installation for `fomod-test-install`, and one dialogue line in game for the `audio-*` commands.
2. Pin delayed expansion off in the scheduled maintenance task's `cmd.exe` action. It changes the canonical task arguments, so it needs a takeover path for tasks registered by earlier versions.

## Standing

- After each bundle update, run the ecosystem check (`.github/workflows/ecosystem.yml`, weekly and on demand) and `forge doctor` against the installed copy; a `DRIFT` row names the contract that changed.
- Never move a pin because a newer tag exists; `scripts/check_freshness.py --online` names the gate for each one.
