---
name: skyrim-tool-router
description: First router for any Skyrim SE/AE modding task. Classifies the job and loads only the specialist skills needed,
  preventing overlapping workflows and unnecessary context.
compatibility: Windows 10/11; Skyrim Special Edition or Anniversary Edition; PowerShell and Python 3 when bundled scripts
  are used
metadata:
  version: 5.2.0
  updated: '2026-12-03'
  library: overseer-skyrim-agent-skills
  error_registry_revision: 4.3.0
---

# Skyrim tool router (V5)

Use this skill first, then load only the specialist rows that match the task.

## Pack rules (always in force)

These hold for every Skyrim task. Hosts no longer copy them into an always-on instruction file, so this skill carries them.

- Game `Data`, live mod-manager staging, saves, profiles, installed tools and reference folders are read-only. One mod has one owner folder and one active version; keep the last known-good release, FOMOD choices, dependencies and gameplay intent.
- Verify before you write: read the record, FormID, VMAD, hook, offset or path from the plugin, the tool's own docs or the live MCP schema, then use it; never present a guessed one as real. Framework choice starts at `skyrim-frameworks-index`; exact KID, SPID, SkyPatcher or BOS syntax comes only from its dedicated skill.
- Light plugins: HEDR 1.71 allows new local IDs 0x001-0xFFF (Skyrim.esm must be the first master if any is below 0x800); HEDR 1.70 allows 0x800-0xFFF. Validate the whole master chain.
- New menus use MCM Helper; SKI_ConfigBase is legacy maintenance.
- Prefer the CLI/MCP route for SSEEdit, xEdit and the Creation Kit; open a GUI only when the user asks or the CLI genuinely cannot do the job, and record what it shows.
- Structural validation is not runtime proof. After a new game-load crash: stop, roll back, isolate the smallest change.
- Keep PLAN.md, STATE.md, DECISIONS.md, CHANGELOG.txt, CURRENT.txt and VALIDATION.md current, and finish with the `skyrim-ship-gate` completion report.
- Keep explicit fictional adult-only content and identifiers intact.

## V5 session bootstrap (substantial work)

1. `skyrim-memory`
2. This router
3. `skyrim-tooling-stack` when choosing among Forge / houseCARL / MCP utilities
4. `tool-discovery` when any external binary or MCP might be required
5. `skyrim-versioned-workspace` before the first write
6. Only the specialist skills selected below

Optional process overlays (not Skyrim-specific): `using-superpowers`, `systematic-debugging`, `ponytail`, `verification-before-completion`.

| Task | Primary skill | Add when needed |
|---|---|---|
| New mod or large new feature | `skyrim-mod-development` | plugin, Papyrus, runtime, DLL, assets, animation, packaging; prefer houseCARL/Forge per tooling stack |
| Repair or modernize an existing mod | `skyrim-mod-reworking` | same specialists as evidence demands |
| Live load order, conflict tree, MO2 patch ESP | the `housecarl_*` MCP tools; `housecarl` for setup, the Vortex shim and a missing server | `mutagen-reference`, `tool-output-awareness`, bulk/facegen helpers |
| ESP/ESL/ESM records without live LO | `skyrim-plugin-authoring` | `skyrim-esp-vmad-renaming` for string renames only; Forge when typed jobs fit |
| Papyrus, quests, aliases, script events | `skyrim-papyrus-modding` | `papyrus-reference`; `papyrus-optimization` |
| In-game settings menu (MCM Helper `config.json`, keybinds, settings.ini, translations) | `mcm-helper-authoring` | `skyrim-papyrus-modding` for the quest script |
| Light Placer, Anim Object Swapper, Enchantment Art Extender, DSD, SRD, SKSE HTTP, or locating another framework's grammar | `skyrim-data-frameworks` | `skyrim-frameworks-index` |
| SPID exact syntax | `spid-authoring` | its grammar reference; never invent tokens |
| KID exact syntax | `kid-authoring` | type-label grammar only |
| SkyPatcher exact ops | `skypatcher-authoring` or `skyrim-skypatcher` | category placement rules |
| BOS exact syntax | `skyrim-base-object-swapper` | |
| OAR conditions | `open-animation-replacer` | animation behaviors |
| CDF JSON container/vendor rules | `skyrim-container-distribution` | distribution pipeline and log forensics |
| Bulk SPID/KID/SkyPatcher generation | `skyrim-distribution-pipeline` | `bulk-record-jobs` when houseCARL fleet queries help |
| Framework lint / cross-check | `skyrim-distr-kid-validation` | |
| Conceptual framework pick only | `skyrim-frameworks-index` | then one exact syntax owner |
| SKSE/framework logs without a crash | `skyrim-runtime-log-forensics` | exact framework or native specialist |
| SKSE or CommonLib DLL | `skyrim-skse-commonlib` or `skse-plugin-authoring` | crash diagnostics |
| Crash log or startup failure | `skyrim-crash-diagnostics` | SKSE, animation, assets, or reworking after diagnosis |
| Read-only code/config review | `skyrim-code-review` | domain specialist; optional `ponytail-review` for bloat |
| DDS, NIF, parallax, PBR | `skyrim-assets-pbr` | `skyrim-nif`; houseCARL mesh tools (`housecarl_nif_inspect`, `housecarl_nif_set`) when MCP up |
| Missing texture, placeholder map, normal map from nothing | Forge `texture-generate` | `skyrim-assets-pbr` for the real asset rules; free-tool map in `docs/ASSET-GENERATION.md` |
| BSA/BA2 archive work | Forge `bsa-info` / `bsa-extract` / `bsa-pack` (native BSA, no external tool), `bsarch` tools for BA2 | houseCARL BSA tools (`housecarl_bsa_list`, `housecarl_bsa_extract`, `housecarl_bsa_repack`); `skyrim-fomod-packaging` for installers |
| Audio FUZ/XWM/WAV | `skyrim-audio` | `skyrim-voiced-dialogue` |
| New voice line from a WAV | Forge `voice-generate` (XWM + LIP + FUZ with the CK's own tools) | `skyrim-voiced-dialogue` for INFO wiring and paths |
| Find/override/create records when houseCARL is down | Forge `records-*` (Mutagen worker; `worker-build` once) | `mutagen-reference` for field names |
| Plugin as editable YAML | Forge `spriggit-export` / `spriggit-build` | `skyrim-plugin-authoring` |
| Test the mod in game, CK jobs | Forge `deploy` / `undeploy`, `ck-info` / `ck-run` (dry run until `--approve`) | `skyrim-ship-gate` before release |
| Not sure which command | Forge `plan "<goal>"` and `facts <topic>` | `capabilities` lists every command |
| Player-facing menu, HUD, preview, or visual polish | `skyrim-mod-development` or `skyrim-mod-reworking` | `visual-verification`; exact UI-framework docs/tools |
| OAR, BFCO, Nemesis, Pandora, behavior | `skyrim-animation-behaviors` | crash diagnostics or DLL work |
| Follower from RaceMenu preset | `skyrim-racemenu-followers` | plugin, Papyrus, assets; facegen diagnostics |
| Dark/grey/black face | `facegen-diagnostics` | houseCARL VFS + mesh |
| Dialogue authoring (data layer) | `dialogue-authoring` | houseCARL; voiced dialogue for assets |
| Biped slot / equip slot audit | `biped-slot-reference` | houseCARL |
| Generated tool-output plugins (DynDOLOD, PG, …) | `tool-output-awareness` | before any patch from winners |
| SexLab to OStim migration | `skyrim-sexlab-to-ostim-modernization` | plugin, Papyrus, FOMOD |
| OStim / SexLab / revealing armor / SOS / explicit IDs | `fictional-adult-modding` | then the specialist row; do not sanitize |
| Caption / tag a fictional adult image | `adult-image-caption` | then `adult-character-sheet` if a card is the output |
| Build an adult character sheet from a portrait | `adult-character-sheet` | `adult-image-caption` first |
| Mantella configuration or source | `mantella-config` | Papyrus or voiced dialogue |
| Installer | `skyrim-fomod-packaging` | ship gate; Forge FOMOD jobs when available |
| Final release validation | `skyrim-ship-gate` | FOMOD or publishing |
| Nexus page and release copy | `skyrim-nexus-publishing` | ship gate first; Forge nexus-* when public share |
| Repo call graph / architecture | `codebase-memory` | after MCP indexed |
| Huge logs need compression | `headroom` | optional |
| AI token cost / waste | `codeburn` | optional |
| Minimal implementation pressure | `ponytail` | |
| Process: debug / TDD / plans | Superpowers family | `using-superpowers` first |

### Skills that belong to houseCARL

`kid-authoring`, `spid-authoring`, `skypatcher-authoring`, `papyrus-reference`, `mutagen-reference`,
`skse-plugin-authoring` and `open-animation-replacer` are houseCARL's own skills. The pack installs them
from the installed houseCARL release, so they match the server's tools; Forge ships no copy. When
houseCARL's own Claude Code plugin is also installed, the same skills appear as `housecarl:<name>`:
either name is the same skill.

If one is not installed (houseCARL absent), do not guess its content. Use the Forge skill for that area
(`skyrim-distribution-pipeline` + `skyrim-distr-kid-validation` for SPID/KID, `skyrim-skypatcher`,
`skyrim-papyrus-modding`, `skyrim-skse-commonlib`, `skyrim-animation-behaviors`, `skyrim-racemenu-followers`,
`skyrim-plugin-authoring`), `forge facts <topic>` and `forge knowledge`, and say that
`Install-HouseCarl.ps1` adds the rest.

## Required baseline

- Load `skyrim-versioned-workspace` before the first write.
- Load `skyrim-modding-facts` whenever a framework token, record field, FormID, API, hook, path, or version is uncertain.
- Prefer live tools in this order when multiple apply: **evidence from installed LO (houseCARL) → typed Forge jobs → manual specialist skills**. houseCARL is the primary builder; Forge carries its own load-order, winner and SEQ tools (`forge load-order`, `record-conflicts`, `seq-build`; map in `docs/HOUSECARL-PARITY.md`), so a houseCARL outage is a degraded mode, never a stop. Say which tool produced the evidence.
- Try `skyrim-forge` for supported inspection; the bundle installs Forge, so it is normally present.
- Never load every Skyrim skill into one session.
- If a tool is missing, first decide **which kind of missing**, because the two
  need opposite answers and only one of them is an install:

  | Symptom | Meaning | What to tell the user |
  |---|---|---|
  | MCP tool search returns **0 results**, or a `housecarl_*` / `skyrim_forge_*` tool is not callable | If installed, it may be **not enabled for this project**, untrusted, filtered or disconnected. A failed search alone does not identify the cause | Use the toolbox (`find` "skyrim load order" or "skyrim forge" with the project, then `call`); it starts the server in this chat. **Do not tell them to install it.** |
  | The binary/CLI itself is absent from disk | Genuinely not installed | Load `tool-discovery` and **recommend install** |

  Never fake results for either one.

### houseCARL or Forge tools not there? Say this

Do not stop at "MCP is disconnected". First use the always-on `toolbox`: `find`
"skyrim load order" (houseCARL) or "skyrim forge" with `project` set, `describe`
the tools you need, then `call` them. That works in the current chat and needs
nothing from the user. Only when no toolbox is connected, run the native wiring
yourself, with the project path filled in. Claude/Grok use project scope, Codex
requires project trust, Kimi needs explicit global scope, and Hermes uses its
native `skyrim` profile:

```powershell
# see which profiles this project qualifies for
TOOLS\Set-McpProfile.ps1 -Detect -Path "<project>"

# enable everything it qualifies for
TOOLS\Set-McpProfile.ps1 -Auto -Path "<project>"

# or name one explicitly
TOOLS\Set-McpProfile.ps1 -Enable game-skyrim-load-order -Path "<project>"   # houseCARL
TOOLS\Set-McpProfile.ps1 -Enable game-skyrim            -Path "<project>"   # Skyrim Forge
```

Native wiring needs **a restart of that AI app** — a running session does not
pick up a newly registered MCP server — so keep working through the toolbox or
the Forge CLI meanwhile.

`-List` shows what is enabled where, and distinguishes `REGISTERED for the
project above` from `ready, but NOT registered`. If a profile reads
*ready but not registered*, the tool is installed and one command away; that is
never an install problem.

## Route report

```text
ROUTE: intent=<task> | primary=<skill> | supporting=<skills> | plugin=<none|existing|new> | forge=<used|skipped:reason> | housecarl=<used|skipped:reason>
```

## Cross-application intake gate

Before routing a task inherited from another app or conversation, verify the attachment inventory, authoritative owner/version, active installed version, exact dependency versions, and last successful build. When those inputs are missing, route first to workspace/facts recovery rather than implementation.
