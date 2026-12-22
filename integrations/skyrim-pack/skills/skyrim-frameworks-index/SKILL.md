---
name: skyrim-frameworks-index
description: Conceptual framework selector for Skyrim runtime patching. Routes to one authoritative syntax owner per framework
  and prevents conflicting dialects.
compatibility: Windows 10/11; Skyrim Special Edition or Anniversary Edition; exact installed framework version must be verified
metadata:
  version: 4.4.0
  updated: '2026-12-22'
  library: overseer-skyrim-agent-skills
  error_registry_revision: 4.3.0
---

# Skyrim frameworks index

This is a conceptual router. It does not own executable syntax.

## Authority order

1. Exact installed framework version, bundled documentation, parser DLL/source, and bundled working examples.
2. Authoritative upstream source or documentation matching that installed version.
3. The source-locked dedicated framework skill in this library.
4. Known-working local configuration files, read-only and version-identified.
5. This index.
6. Historical prompt libraries, integration plans, old guides, and remembered syntax.

A dedicated skill never outranks the actual parser. When evidence proves a skill wrong, fix the skill and its validator rather than rewriting working mods to match stale prose.

## Routing

| Goal | Primary mechanism | Syntax owner |
|---|---|---|
| Add keywords to records | KID | `kid-authoring` |
| Distribute forms to NPCs | SPID | `spid-authoring` |
| Patch supported record fields at runtime | SkyPatcher | `skyrim-skypatcher` |
| Swap base objects/references or supported properties | BOS | `skyrim-base-object-swapper` |
| Generate/audit large distributions | deterministic generator | `skyrim-distribution-pipeline` + `skyrim-distr-kid-validation` |
| CDF JSON container/vendor rules | Container Distribution Framework | `skyrim-container-distribution` |
| Interpret framework/SKSE logs | source-aware log forensics | `skyrim-runtime-log-forensics` |
| New settings menu | MCM Helper | `mcm-helper-authoring` (script side: `skyrim-papyrus-modding`) |
| Legacy SkyUI MCM maintenance | SKI_ConfigBase | `skyrim-papyrus-modding` |
| Lights on meshes/actors/spell FX | Light Placer | `skyrim-data-frameworks` |
| Swap animation props (AnimObjects) | Anim Object Swapper | `skyrim-data-frameworks` |
| Per-weapon enchantment glow art | Enchantment Art Extender | `skyrim-data-frameworks` |
| Replace/translate in-game text without plugin edits | Dynamic String Distributor | `skyrim-data-frameworks` |
| Swap weapon/spell/footstep/region sounds | Sound Record Distributor | `skyrim-data-frameworks` |
| Other installed framework, grammar unknown | authority lookup | `skyrim-data-frameworks/references/authority-map.md` |
| Simple JSON/form persistence | PapyrusUtil | `skyrim-papyrus-modding/references/papyrusutil.md` |
| Nested/dynamic structured data | JContainers | `skyrim-papyrus-modding/references/jcontainers.md` |
| Unsupported operation | ESPFE, Papyrus, patcher, or DLL | `skyrim-plugin-authoring`, `skyrim-papyrus-modding`, or `skyrim-skse-commonlib` |

## Locked current decisions

- **SPID 7.3.x (verified through 7.3.3):** supported keys do not include `Weapon`; inventory objects use `Item` or generic `Form`. Level range endpoints must both exist. TraitFilters split on `/`, `D/-D` are valid, and Chance may end in `!`.
- **Config folders moved (powerofthree, December 2026):** KID 5.0+ loads `*_KID.ini` only from `Data\KeywordItemDistributor\`, BOS 4.0+ `*_SWAP.ini` only from `Data\BaseObjectSwapper\`, Anim Object Swapper 3.0+ `*_ANIO.ini` only from `Data\AnimObjectSwapper\`, Crafting Recipe Distributor 5.0+ `*_CRD.ini` only from `Data\CraftingRecipeDistributor\`; no subfolders. Older versions read only the `Data\` root. A file left behind is ignored, and the in-game warning shows only while the new folder is empty. Place files for the installed version, or a copy in both. SPID 7.3.3 still reads `Data\`. `forge lint` reports misplaced files; `framework-build` profiles `kid-5.0` and `bos-4.0` write the new folders, `kid-4.0.6` and `bos-3.4.1` the old spot. Guidance written for KID 4 (houseCARL's `kid-authoring` included) still names `Data\`.
- **KID grammar (4.0.6 to 5.0.1):** human-readable type labels, matched exactly. Trailing optional fields may be omitted.
- **BOS grammar (3.4.1 to 4.0.0):** pipe-delimited entries under `[Forms]`, `[References]`, `[Transforms]`, and `[Properties]`; 4.0 extends the header conditions.
- **SkyPatcher (corpus 6.4.x; Nexus is 7.1.3 as of 2026-10-10):** category placement is mandatory and operation names are category/version-specific; verify 7.x operations against the installed articles.
- **MCM:** MCM Helper is the normal new-menu route (`mcm-helper-authoring`, source-checked against v1.6.3 / code 15); SKI_ConfigBase remains a legacy maintenance route.

The historical integration plan's comma-based SPID-trait decision is superseded by the current parser source. Historical documents are evidence leads, not executable syntax authorities.


## Cross-framework punctuation warning

A token valid in one framework is not portable:

- FLM `*FormList` expands a FormList;
- CDF `add: ["*Claw"]` is not a wildcard query in the pinned parser;
- SPID `/` may mean a level range in LevelFilters or trait combination in
  TraitFilters;
- BOS commas inside transform functions are not SPID filter separators.

Route first, then parse by the selected framework and exact field.
