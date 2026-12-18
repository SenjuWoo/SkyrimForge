# Plan

Pending and active rows only. A row leaves when its release ships; `CHANGELOG.md`, `RELEASE-LOG.md` and Git are the archive. Policy choices live in `DECISIONS.md`.

| ID | Task | Status | Owner | Verify |
|---|---|---|---|---|
| P7 | Antigravity: install the two routers (`skyrim-tool-router`, `skyrim-memory`) into `~/.gemini/config/skills` and every other pack and houseCARL skill under `~/.gemini/config/plugins/skyrim-forge/skills/<name>` with `plugin.json` `{"name": "skyrim-forge", "disabled": true}`, owned by the same ledger; retire the old `config/skills` copies by digest; the router names `agy plugin enable skyrim-forge`. Lesson 2026-12-15 (7d15). Held: the bundle session owns the Antigravity layout across forges. | deferred | bundle session, then Forge | `cmd:python -m unittest tests.test_skyrim_pack_ownership` (new Antigravity case); `agy plugin list` shows skyrim-forge disabled |
| G1 | In-game runtime proof: load a v21.0.0-scaffolded DLL and a generated plugin through SKSE, install a FOMOD through MO2 and Vortex, play one generated dialogue line. | pending | operator (game client) | operator report; `forge check <mod>` keeps `runtime` NOT RUN until then |
| M1 | `forge maintain` offers to remove skill ledgers whose recorded folder no longer exists (doctor already names them with the file to delete). | pending | Forge | `cmd:python -m unittest tests.test_maintenance` |
| K1 | KID 5 placement: KID 5.0 loads `*_KID.ini` only from `Data\KeywordItemDistributor` and skips distribution when only `Data` holds configs. Add a KID 5 profile (builder output path, `framework-validate` placement check, skill text), re-verify the parser claims at the 5.x commit, then lift the `kid` hold in `upstreams.json`. Watch row 2026-12-17 (4df0). | pending | Forge | `cmd:python -m unittest tests.test_frameworks_spid` (new KID 5 placement case); `verify_framework_truth.py` PASS at the new commit |
| L1 | `forge runtime-logs`: read-only scan of `Documents\My Games\Skyrim Special Edition\SKSE\*.log` for plugin load failures, missing Address Library IDs and version refusals, grouped per DLL with the owning mod. Lesson 2026-12-17 (7c01). | pending | Forge | new unit test on recorded log fixtures |
| L2 | `forge bodyslide-oracle`: run BodySlide's batch build on a generated outfit in a scratch Data copy and compare the output NIF/TRI/OSD against Forge's own output (the format facts are in the `skyrim-nif` skill). Lesson 2026-12-17 (86f5). | pending | Forge | real BodySlide batch run on one outfit; unit test on the comparison |
| L3 | CommonLib corresponding source: a `nexus-source-pack` step that zips the plugin's own source plus the pinned CommonLib commit reference into the GPL source archive the `nexus-audit` CommonLib check asks for. Lesson 2026-12-17 (6937); the audit part shipped in 6.19.2. | pending | Forge | `cmd:python -m unittest tests.test_nexus_publication` |
| L4 | Mantella Remake config lint: flag prompt variables outside the closed set and a `game_master_decision_model` the configured provider does not list (the traps are in the `mantella-config` skill). Lesson 2026-12-17 (2058). | pending | Forge | new unit test on a recorded config |
| L5 | Field decode for one record: a `--fields` mode on `records-show` (or `record-query`) backed by the Mutagen worker, so an agent can read e.g. SPEL cast/delivery type or MGEF archetype without a hand-written byte walker; today both return headers, flags and links only (interim: `spriggit-export` to YAML). Lesson 2026-12-18 (da86). | pending | Forge | worker test on a fixture plugin with SPEL and MGEF |

## Standing

- After each bundle update, run `python scripts/check_ecosystem.py` and `forge doctor` against the installed copy; a `DRIFT` row names the contract that changed.
- Never move a pin because a newer tag exists; `scripts/check_freshness.py --online` names the gate for each one.
