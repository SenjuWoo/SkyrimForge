# Plan

Pending and active rows only. A row leaves when its release ships; `CHANGELOG.md`, `RELEASE-LOG.md` and Git are the archive. Policy choices live in `DECISIONS.md`.

| ID | Task | Status | Owner | Verify |
|---|---|---|---|---|
| L1 | `Setup-HouseCarl.ps1` (houseCARL skill scripts) rewrites its setup-state file on every run even when nothing changed, so a caller cannot prove the step idempotent: build the document in memory and write only when the bytes (timestamps excluded) differ. Lesson 2026-12-15 (98f0), arrived after the 6.19.0 build. | pending | Forge | a test running the setup twice on a temp state folder leaves the file hash unchanged |
| P7 | Antigravity: install the two routers (`skyrim-tool-router`, `skyrim-memory`) into `~/.gemini/config/skills` and every other pack and houseCARL skill under `~/.gemini/config/plugins/skyrim-forge/skills/<name>` with `plugin.json` `{"name": "skyrim-forge", "disabled": true}`, owned by the same ledger; retire the old `config/skills` copies by digest; the router names `agy plugin enable skyrim-forge`. Lesson 2026-12-15 (7d15). Held: the bundle session owns the Antigravity layout across forges. | deferred | bundle session, then Forge | `cmd:python -m unittest tests.test_skyrim_pack_ownership` (new Antigravity case); `agy plugin list` shows skyrim-forge disabled |
| G1 | In-game runtime proof: load a v20.1.0-scaffolded DLL and a generated plugin through SKSE, install a FOMOD through MO2 and Vortex, play one generated dialogue line. | pending | operator (game client) | operator report; `forge check <mod>` keeps `runtime` NOT RUN until then |
| M1 | `forge maintain` offers to remove skill ledgers whose recorded folder no longer exists (doctor already names them with the file to delete). | pending | Forge | `cmd:python -m unittest tests.test_maintenance` |

## Standing

- After each bundle update, run `python scripts/check_ecosystem.py` and `forge doctor` against the installed copy; a `DRIFT` row names the contract that changed.
- Never move a pin because a newer tag exists; `scripts/check_freshness.py --online` names the gate for each one.
