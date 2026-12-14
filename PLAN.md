# Current plan (2026-12-14)

Target: 6.16.0, the AI-first contract (start `1b397c2`, 6.15.1). Earlier per-release plans are in Git history; `STATE.md` holds the verified outcome of each release.

## 6.16.0 AI-first contract

Reference: the finished forges' 2026-12-11 commits (`--json` everywhere, capabilities/plan, optional MCP bridge) — GPU-Forge 0.2.2 `9a3fee4`, Minecraft-Forge 1.15.2 `c2cf68b`, Risk-Of-Rain-2-Forge 1.17.2 `1e12992`. Baseline at `1b397c2`: preflight FAIL (stale manifest on `.gitignore` + `docs/LOCAL-TOOL-COVERAGE.md`, the post-release CLibDT commit); `forge doctor --json` exit 2; `plan "make a follower mod"` INCOMPLETE; no `guide`/`verify`/`forge_mcp.py`.

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| A1 | `--json` accepted anywhere, compact one-line stdout/stderr; pretty stays default | complete | - | `cmd:python -m unittest tests.test_agent_contract` | `cmd:python -m unittest tests.test_agent_contract tests.test_cli_contract tests.test_cli_errors tests.test_cli_examples` (26 tests OK) |
| A2 | `forge guide [topic]` and `forge verify [--quick]` with cli_help entries | complete | A1 | `cmd:forge guide mcp --json; forge verify --quick --json` | agent-contract `test_guide_and_verify`; examples test parses both |
| A3 | Lean stdio MCP bridge `forge_mcp.py` (plan/capabilities/doctor/run, `--check`) | complete | A1 | `cmd:python forge_mcp.py --check` | ok=true, 4 tools, 118 commands indexed; handshake in agent-contract test |
| A4 | `plan` routes 15 -> 22 in both SKYRIM-FACTS.json mirrors | complete | - | `cmd:forge plan "make a follower mod" --json` | 9 probe goals route to their top route (follower/inspect/FOMOD/SKSE/crash/load-order/fps/quest/dialogue) |
| A5 | Agent-contract test (shared forge shape + Skyrim compact/guide/verify) | complete | A1-A4 | `cmd:python -m unittest tests.test_agent_contract` | 7 tests OK |
| A6 | Version 6.16.0 mirrors, Go helpers rebuilt twice byte-identical, changelog | complete | A1-A5 | `cmd:python scripts/preflight.py` | win `be4d9c9d...` linux `2b0841cf...` both builds; mirrors enforced by validator version category |
| A7 | Pre-existing local gate failures fixed at cause (stale manifest regenerated; toolchain test scans tracked files; two CRLF working copies renormalized to declared LF) | complete | - | `cmd:python -m unittest tests.test_packaging tests.test_toolchain_v42` | packaging integrity OK after renormalization |
| R1 | Full gate: validate_repository --scope full --write-reports (twice), full suite, startup timings | complete | A6-A7 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | see VALIDATION.json; `go test -race` NOT RUN locally (no C compiler on this machine), CI ubuntu gate owns it |
| R2 | Commit locally; push/tag/release/live-install on operator call | superseded | R1 | `cmd:git log --oneline -1` | 6.16.0 and 6.16.1 published then superseded same-day (A8, A9); live install follows 6.16.2 |
| A8 | 6.16.1: `forge_mcp.py` into PRODUCT_FILES (6.16.0 archives omitted it; found extracting the published ZIP) | complete | A6 | `cmd:python -m unittest tests.test_cli_shim` | v6.16.1 assets hash-verified, extracted ZIP has bridge, `--check` 118 commands, full MCP 75 tools |
| A9 | 6.16.2: shared-Python patch update wrap try/catch (6.16.1 live update rolled back to 6.15.1 intact) | complete | A8 | `cmd:python -m unittest tests.test_standalone_toolchain` | injected-failure probe survives; identical to the folded 2026-12-09 lesson |
| R3 | 6.16.2 gate, publish, live update, evidence commit | complete | A9 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | shipped `55817c9` tag v6.16.2, live install verified; first evidence commit reddened preflight (A10) |
| A10 | 6.16.3: QUALITY.md into preflight EVIDENCE (evidence commit read as STALE_VERSION product change after v6.16.2) | complete | R3 | `cmd:python scripts/preflight.py` | CI log on `806c5d4`: STALE_VERSION QUALITY.md; fix bumps version because scripts/preflight.py is a product file |
| R4 | 6.16.3 gate, publish, live update, evidence commit (POST_RELEASE under the fix) | complete | A10 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | shipped `2b33fdd` tag v6.16.3, all 17 checks success, assets verified, live install on 6.16.3; go race NOT RUN locally (no C compiler), CI ubuntu PASS |
| A11 | 6.16.4: folds — --read-root, PEX normalize + release flag, refusal accepted-roots, 3 skill fixes, AGENTS loop, PyNifly re-pin | complete | R4 | `cmd:python -m unittest tests.test_pex_header tests.test_cli_errors` | focused 37 OK; tool-configure refused then passed with --read-root; 7 lessons closed, Papyrus string-sort remainder open |
| R5 | 6.16.4 gate (race now local), publish, live update, evidence commit | complete | A11 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | shipped `8f832d7` tag v6.16.4; validator exit 0 incl. race locally; assets verified; live install on 6.16.4 |
| A12 | 6.16.5: master skyrim-forge skill teaches the 6.16 agent surface (operator-caught skip) | complete | R5 | `cmd:forge guide --json` | guide topics verified live (`workflow/mcp/errors/release`); installed skill copies hash-identical |
| R6 | 6.16.5 gate, publish, live update, skill-sync check, evidence commit | complete | A12 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | shipped `d4f4a83` tag v6.16.5; assets verified; live install on 6.16.5; 43 skills identical in every home (Kimi via -ReplaceEdited) |
| A13 | 6.17.0: 39 typed MCP tools (75→114) + full PEX parser/writer string-sort reproducibility | complete | R6 | `cmd:python -m unittest tests.test_pex_header tests.test_mcp tests.test_mcp_surface` | corpus 12,203/12,219 parse-full, 331 semantic-equal+idempotent; permuted fixtures converge |
| R7 | 6.17.0 gate, publish, live update, evidence commit; close last lesson-inbox item | complete | A13 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | shipped `5c16661` tag v6.17.0; assets verified; live install on 6.17.0; lesson-inbox empty |
| A14 | 6.18.0 lesson fold: stale houseCARL copies named (installer `-CheckOnly` gate + doctor WARN) | complete | R7 | `cmd:powershell -File Install-HouseCarl.ps1 -CheckOnly` | reproduced pre-fix (silent PASS beside 1.9.0); post-fix fails naming the copy, clean after local retirement + 2.2.3 install |
| A15 | 6.18.0 lesson fold: `skyrim-forge` CLI name pinned (companion test + ecosystem `bundle.route`) | complete | R7 | `cmd:python scripts/check_ecosystem.py` | route verified live and on bundle main; ecosystem PASS (10) |
| A16 | 6.18.0 pin moves through gates: houseCARL 2.2.3, CommonLibSSE-NG v20.1.0, Go 1.27.5 | complete | A14-A15 | `cmd:python scripts/check_freshness.py --online` | houseCARL digest+handshake PASS; scaffold gate 546/546 PE PASS; helpers twice byte-identical (win `3113fed8...`); all pins CURRENT |
| R8 | 6.18.0 gate, publish, live update, evidence commit; close both lesson-inbox files | complete | A16 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | shipped `33a289f` tag v6.18.0; 599 tests; assets verified; live install on 6.18.0; ecosystem PASS (10) |

Decisions: `--json` means compact (agents pass it to every forge; humans keep pretty). The 75-tool server stays; the bridge is additive and its `run` covers the CLI-only commands without schema growth. Version bump is a minor (new commands), no pin moves. 6.18.0 (2026-12-14): stale houseCARL copies are named by installer and doctor but never deleted by Forge; the `skyrim-forge` CLI name is a pinned public contract with the bundle router; houseCARL 2.2.3, CommonLibSSE-NG v20.1.0 and Go 1.27.5 adopted only through their named gates (see DECISIONS.md).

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
| F1 | Dependabot PRs can never pass: `MANIFEST.json` hashes `.github/**`, so any workflow bump fails `test_packaging` (10 of 11 Dependabot PRs closed unmerged; PR 31 red). Keep CI-only files out of the hashed manifest; take setup-go 7.1.0 | complete | - | `cmd:python -m unittest tests.test_packaging tests.test_preflight` | `cmd:python -m unittest discover -s tests -p test_preflight.py @ c888a40 exit=0`; CI 18/18 on c888a40 |
| F2 | Field report: `skyrim-tool-router` must carry the pack rules the bundle no longer writes into instruction files (read-only realms, verify before write, light-plugin HEDR ranges, MCM Helper default, structural is not runtime + rollback, doc set, adult-content line) | complete | - | `cmd:python -m unittest tests.test_pack_content_policy tests.test_pack_router_rules` | `cmd:python -m unittest discover -s tests -p test_pack_router_rules.py @ c888a40 exit=0` |
| F3 | Stale docs: `RELEASING.md` (Go 1.23.2), `PUBLISH-TO-GITHUB.md` (5.0.0 hand procedure), `AUDIT.md` (October snapshot), orphan list in `STATE.md` | complete | - | `file:RELEASING.md` | `cmd:python scripts/validate_repository.py --scope full @ c888a40 exit=0` |
| F4 | Errors (lesson): a missing path prints only the path, a refused path names no accepted root, an unknown command dumps 2.4 KB of choices, nothing shows a working call. Fix in the shared handler: cause, usage, example, accepted roots, did-you-mean. JSON stays on stderr, keys and exit codes stay | complete | - | `cmd:python -m unittest tests.test_cli_errors` | `cmd:python -m unittest discover -s tests -p test_cli_errors.py @ c888a40 exit=0` |
| F5 | houseCARL pin 2.2.0 -> 2.2.1 through its gate (asset SHA-256, install, `-CheckOnly`, handshake) | complete | - | `cmd:Install-HouseCarl.ps1 -CheckOnly` | `cmd:Install-HouseCarl.ps1 -CheckOnly @ c888a40 exit=0` (2.2.1, plugin 2.2.1) |
| F6 | `uabs-companion.json` in the repository (forge standard), checked against the launchers by a test | complete | - | `cmd:python -m unittest tests.test_companion_manifest` | `cmd:python -m unittest discover -s tests -p test_companion_manifest.py @ c888a40 exit=0` |
| F7 | Installers under an MSIX-packaged desktop app: a new top-level `%LOCALAPPDATA%` folder is redirected. Probe and create through a process outside the container, or stop with one line | complete | - | `cmd:python -m unittest tests.test_modular_installers` | `cmd:python -m unittest discover -s tests -p test_modular_installers.py @ c888a40 exit=0` |
| F8 | No uninstall. `Uninstall-Forge.ps1`: dry run by default, removes only what the installer owns, keeps workspaces and config unless asked | complete | F7 | `cmd:python -m unittest tests.test_uninstall` | `cmd:python -m unittest discover -s tests -p test_uninstall.py @ c888a40 exit=0` |
| F9 | `doctor` split by cause (own payload, toolchain, game discovery), each failure with its fix; existing keys stay | complete | F4 | `cmd:python -m unittest tests.test_doctor_groups` | `cmd:python -m unittest discover -s tests -p test_doctor_groups.py @ c888a40 exit=0` |
| F10 | Startup: `version`, `--help` and usage errors load the whole service (200 ms import). Lazy imports; doctor's ten `git` calls | complete | F4 | `cmd:python scripts/measure_startup.py` | `cmd:python scripts/measure_startup.py @ c888a40 exit=0` (import 63 ms, doctor 681 ms) |
| F11 | `--help` lists 115 names with no description. One line of help and one parseable example per command, enforced by a test that parses every example | complete | F4 | `cmd:python -m unittest tests.test_cli_examples` | `cmd:python -m unittest discover -s tests -p test_cli_examples.py @ c888a40 exit=0` |
| F12 | Agent bytes: `SKILL.md` repeats discovery twice and carries the venv repair inline; `STATE.md` is 58 KB of release log. Route from the skill, move the rest to on-demand references and `docs/RELEASE-LOG.md` | complete | F2 | `file:integrations/skyrim-pack/skills/skyrim-forge/SKILL.md` | `cmd:python scripts/validate_repository.py --scope full @ c888a40 exit=0` (SKILL.md 8,574 B, STATE.md 12 KB) |
| F13 | Lesson: `skyrim-versioned-workspace` copies a full snapshot per version and never prunes. Git first for new mods; snapshot projects keep active + previous | complete | - | `file:integrations/skyrim-pack/skills/skyrim-versioned-workspace/SKILL.md` | `cmd:python scripts/validate_repository.py --scope full @ c888a40 exit=0` |
| F14 | Dead copies and leftovers: five unread `skyrim_forge/*.schema.json`, empty `_seqcheck`, root `__pycache__`, 100 MB of loose Git objects (`git gc`) | complete | - | `cmd:python scripts/validate_repository.py --scope full` | `cmd:python scripts/validate_repository.py --scope full @ c888a40 exit=0`; `git gc`: workspace 181.3 -> 77.0 MB |
| F15 | Issue 32 (houseCARL's author): the pack ships stale copies of houseCARL's seven skills, and Forge's skills name tools 2.x retired. Drop the copies, install houseCARL's skills from the installed release into every provider, retire old copies with digest proof, test Forge's skills against the recorded tool surface | complete | F5 | `cmd:python -m unittest discover -s tests -p test_skyrim_pack_ownership.py`; `cmd:python -m unittest discover -s tests -p "test_pack_*.py"` | `cmd:python -m unittest discover -s tests -p test_skyrim_pack_ownership.py @ c888a40 exit=0`; `cmd:python -m unittest discover -s tests -p "test_pack_*.py" @ c888a40 exit=0` |
| R1 | Version 6.15.0 mirrors, changelogs, DECISIONS, STATE; full gate twice | complete | F1-F15 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | `cmd:python scripts/validate_repository.py --scope full --write-reports @ c888a40 exit=0` (twice, then a confirming run) |
| R2 | Verifier pass on the diff | complete | R1 | verifier verdict | verifier: gates pass; 2 should-fix and 1 nit fixed before the commit |
| R3 | Commit, push, exact-SHA CI, release, asset hashes, `Update-Forge.ps1`, doctor | complete | R2 | `cmd:skyrim-forge doctor` | `cmd:skyrim-forge doctor @ c888a40 exit=0`; tag `v6.15.0`, 7/7 asset hashes, 367/367 installed files |
| P1 | 6.15.1: `nexus-changelog`, undeploy/deploy backups, FOMOD exclusivity, batched Papyrus compile, portable light plugins, SPID `A+B` lint, `-ReplaceEdited`; full gate twice | complete | R3 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | `cmd:python scripts/validate_repository.py --scope full --write-reports @ 6435275 exit=0` (twice, then a confirming run; 577 tests) |
| P2 | 6.15.1: push, exact-SHA CI, release, asset hashes, `Update-Forge.ps1`, doctor | complete | P1 | `cmd:skyrim-forge doctor` | `cmd:skyrim-forge doctor @ 6435275 exit=0`; tag `v6.15.1`, 7/7 asset hashes; first push `1b48356` failed preflight and published nothing |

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
