# Current plan (2026-12-01)

Released: 6.14.0 (three pin moves, each with its own gate). Earlier per-release plans are in Git history; `STATE.md` holds the verified outcome of each release.

## 6.14.0: pin moves (start `47df12c`)

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| P1 | Go 1.27.3 -> 1.27.4 in ci.yml/release.yml/docs/tests; rebuild both helpers | complete | - | `cmd:python scripts/rebuild_native_helpers.py` twice, equal SHA-256 | `cmd:python scripts/rebuild_native_helpers.py` x2 @ 47df12c+wip exit=0; linux cf7e3682..., win 7ef1a63e... both runs (superseded by the 6.14.0 rebuild in R2) |
| P2 | houseCARL 2.1.2 -> 2.2.0 pin (installer, PACK.json, pin file); release asset SHA-256 | complete | - | `cmd:FORGE_HOUSECARL_ONLINE=1 python -m unittest tests.test_housecarl_pin` | @ 47df12c+wip exit=0; asset 677c0c2e... equals GitHub digest |
| P3 | Installer refreshes the plugin files beside server\ (skills were 2.1.1 and call the refused housecarl_skypatcher_layer); -CheckOnly fails on stale plugin files | complete | P2 | `cmd:python -m unittest tests.test_modular_installers` | @ 47df12c+wip exit=0; new test fails on the 6.13.1 installer |
| P4 | Live install: Install-HouseCarl.ps1 -SourceZip, then -CheckOnly, then MCP handshake | complete | P3 | `cmd:Install-HouseCarl.ps1 -CheckOnly` | exit=0 "houseCARL 2.2.0 verified ...; plugin 2.2.0"; handshake serverInfo houseCARL 2.2.0, 31 tools, housecarl_layer present, housecarl_skypatcher_layer absent |
| P5 | Pack skills: houseCARL 2.2 tool/parameter renames (layer, provider=) | complete | P2 | `file:integrations/skyrim-pack/skills/skypatcher-authoring/SKILL.md` | names checked against the live 2.2.0 tools/list schema |
| C1 | SDK vault: clean checkout of an older pin is retained as `<id>.pin-<12>` and the new pin fetched | complete | - | `cmd:python -m unittest tests.test_sdk_vault` | @ 47df12c+wip exit=0; retain test fails on 6.13.1 |
| C2 | CommonLibSSE-NG v14.1.0 -> v17.0.0 in both locks; deps per upstream vcpkg.json; COMMONLIB_PREBUILT OFF; previous_pin route | complete | C1 | `cmd:python -m unittest tests.test_native_sdk_integration` | @ 47df12c+wip exit=0 |
| C3 | Real build: scaffold + `forge native-build` against v17 with pinned MSVC/vcpkg; PE audit | complete | C2 | `cmd:forge native-build C:\sf17\ws\ForgeProbe17 C:\sf17\ws\out --approve` | `cmd:forge native-build ... --approve` @ 47df12c+wip exit=0; MSVC 19.52.37029.0, 546/546, ForgeProbe17.dll 489,472 B sha256 1721f11d..., PE audit PASS, 3 SKSE exports, no prebuilt |
| C4 | Docs/skills for v17 (NATIVE-SOURCE-LOCK.md, toolchain-setup, REX::TSingleton/TEnumSet) | complete | C3 | `file:docs/NATIVE-SOURCE-LOCK.md` | - |
| C5 | Live SDK vault migration via sdk-install (retains v14.1.0 checkout) | complete | C1 | `cmd:forge sdk-install commonlibsse_ng --approve` | `cmd:skyrim-forge sdk-install commonlibsse_ng --approve` @ 704717d exit=0; retained commonlibsse_ng.pin-896f6d02e465, v17 current |
| R1 | Version 6.14.0 mirrors, CHANGELOG.md/txt, DECISIONS, STATE | complete | P1-C5 | `cmd:python scripts/preflight.py` | `cmd:python scripts/preflight.py` @ 47df12c+wip exit=0 PASS |
| R2 | Full gate | complete | R1 | `cmd:python scripts/validate_repository.py --scope full --write-reports` | `cmd:python scripts/validate_repository.py --scope full --write-reports` @ 47df12c+wip exit=0 PASS x2 (517 tests, 7 skipped); first run caught a form feed in STATE.md and stale version strings in README.md and main.go, fixed and helpers rebuilt (linux d007fbbc..., win 893afd1d..., byte-identical twice) |
| R3 | Commit, push, exact-SHA CI, release, asset hashes vs SHA256SUMS.txt | complete | R2 | `cmd:gh run list --commit <sha>` | `cmd:gh api .../commits/704717d.../check-runs` all success; v6.14.0 on 704717d, 8 assets OK vs SHA256SUMS.txt |
| R4 | Update-Forge.ps1 -ReleaseVersion 6.14.0; skyrim-forge doctor | complete | R3 | `cmd:skyrim-forge doctor` | `cmd:skyrim-forge doctor` @ 704717d exit=0 PASS 0 warnings; 617/617 manifest |

Decisions: commonlib-shared comes from upstream's SHA512-pinned FetchContent route (portable; the overlay port would need a machine path). Scaffolds force COMMONLIB_PREBUILT OFF. Version is 6.14.0 because the native SDK line changes.
Assumptions: the local Go toolchain folder named go1.27.3 actually holds go1.27.4 (its VERSION file says so); GOTOOLCHAIN pins the exact version anyway.
Risks: no in-game SKSE load of a v17 DLL; CI must reproduce the new helper hashes.


## Done in 6.13.0: parity with Fallout 4 Forge 0.1.1

Reference implementation read in place (not modified): Fallout 4 Forge `src/f4forge`, `workers/F4Forge.Records`, `tools.lock.json`.
Every item is adapted to Forge's shape: path in, JSON out, workspace-only writes behind `approved`, external processes behind
`allow_external_processes`. Tests use synthetic bytes; game files are read only by the gate run.

| # | Item | Decision | Command(s) |
|---|---|---|---|
| 1 | Records worker (Mutagen.Bethesda.Skyrim 0.54.4, the version houseCARL 2.1.1 ships) | adopt | `worker-build`, `worker-status`, `records-find/show/override/new/conflicts/overlap/validate/index` |
| 2 | Spriggit YAML round trip (Spriggit.Yaml.Skyrim, pinned CLI 0.41.0) | adopt | `spriggit-export`, `spriggit-build`, `spriggit-roundtrip` |
| 3 | PEX reader (Skyrim PEX is big-endian) + one diagnostics format for the official compiler and Caprica 0.3.0 (`-g skyrim` verified in its help) | adopt | `pex-info`, `papyrus-check` |
| 4 | NIF header/texture references + headless PyNifly round trip | adopt | `nif-info`, `nif-refs`, `nif-blender` |
| 5 | Voice: LIP generation and one-command WAV -> XWM + LIP -> FUZ (xwmaencode and LipGenerator ship with the CK) | adopt (FUZ pack already present) | `audio-encode`, `audio-lip`, `voice-generate` |
| 6 | Deploy/undeploy with a receipt, dry run unless `--approve` | adopt; CLI only | `deploy`, `undeploy` |
| 7 | Creation Kit switches read from CreationKit.exe | adopt; CLI only | `ck-info`, `ck-run` |
| 8 | Evidence tiers static / compiled / packaged / runtime | adopt | `check` |
| 9 | Deterministic package | **drop**: `release-build` uses fixed timestamps and sorted entries, `tests/test_core.py` builds twice and compares; the product ZIP is built from tracked files | - |
| 10 | Facts with tier/source/recheck command, `plan <goal>` | adopt | `facts`, `plan` |
| 11 | Nexus GraphQL v2 lookups (no key) | adopt | `nexus-mod`, `nexus-find` |
| 12 | Tool lock with asset SHA-256, receipt-owned tools root, SAFE-TOOLS verdicts, no-download second sync | adopt | `tools-sync`, `tools-lock-status` |
| 13 | Native BSA v104/v105 reader/writer with LZ4 frames | adopt | `bsa-info`, `bsa-extract`, `bsa-pack` |
| 14 | CLI contract: JSON usage errors, exit 0/1/2/3, parser-generated command list, invocation log, hygiene test | adopt | all |
| 15 | BodySlide presets/groups and INI validators; BOS quirks downgraded to warnings | adopt (BOS lint already present) | `data-validate` |

## Open

0. Put the 6.13 read-only commands (records, PEX, NIF, BSA, facts, plan, check) on the MCP surface once their CLI contract has settled.
1. Runtime proof for the commands that only have static or sandboxed evidence: a real SKSE load for `skse-inspect-pe` and `skse-audit-imports`, an MO2 and a Vortex installation for `fomod-test-install`, and one dialogue line in game for the `audio-*` commands.
2. Pin delayed expansion off in the scheduled maintenance task's `cmd.exe` action. It changes the canonical task arguments, so it needs a takeover path for tasks registered by earlier versions.

## Standing

- After each bundle update, run the ecosystem check (`.github/workflows/ecosystem.yml`, weekly and on demand) and `forge doctor` against the installed copy; a `DRIFT` row names the contract that changed.
- Never move a pin because a newer tag exists; `scripts/check_freshness.py --online` names the gate for each one.
