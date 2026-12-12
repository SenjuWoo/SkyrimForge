---
name: skyrim-forge
description: Use when Skyrim mod development or validation can benefit from the bundle-managed Skyrim Forge typed automation broker.
---

# Skyrim Forge

Not to be confused with **SkyrimForge** (docs.skyrimforge.net, Nexus): an unrelated
in-game framework that runs C# plugins inside Skyrim through SKSE. This skill is the
out-of-game Python broker (`skyrim_forge`, `forge` CLI, opt-in MCP server). Never put broker
files under `Data\SKSE\Plugins\SkyrimForge`, and never route a request about C# in-game
plugins here.

## Find it, then check it

1. Read `INSTALLATION.json` beside this skill when present: it holds the root, the Python
   executable and the exact CLI and MCP argv for this machine. Prefer those arrays.
2. Else `SKYRIM_FORGE_ROOT`, else `forge` / `skyrim-forge` on `PATH`, else a path the user gives.
3. Else, from the bundle, run `TOOLS/Install-SkyrimForge.ps1`. Outside the bundle, report Forge
   as unavailable. Never invent or reconstruct an install path, and never treat
   `Documents\SkyrimForge` or a version-stamped folder as the live product: the live install is
   the versionless `Skyrim-Forge` folder, upgraded in place.

Run `forge doctor` before major work and require `result: PASS` and `read_only_ready: true`.
`groups` splits the report into `payload` (Forge's own files), `toolchain` (external tools, hash
pins, SDK vault) and `game` (Skyrim Data, load order); `failures` lists each problem with its `fix`.
Doctor needs no MCP server. After a bundle-managed install, an unhealthy Forge is a failed
installation, not an optional skip.

## Cold start

| Need | Command |
|---|---|
| Which command for this goal | `forge plan "<goal>"` |
| What exists in this version | `forge capabilities` (`commands`, `command_help`), `forge --help` |
| One command's arguments and a working call | `forge <command> --help` |
| A domain fact with its source | `forge facts <topic>` (act only on `installed` or `primary`) |
| Architecture before writing | `forge architect-recommend request.json` (`NEEDS_INPUT` when the brief is vague) |
| Which checks apply | `forge quality-plan --types <types>`, then `forge quality-audit report.json` |
| Evidence for a mod folder | `forge check <mod folder>`: `static`, `compiled`, `packaged`, `runtime` |
| Quick orientation | `forge guide` (topics: `workflow`, `mcp`, `errors`, `release`) |
| Fast health verdict | `forge verify --quick` (self-test only) or `forge verify` (self-test + doctor) |

Every command prints JSON on stdout. Exit 0 ok, 1 findings, 2 named failure, 3 Forge bug. A
failure prints JSON on stderr with `message`, `usage`, `example`, and for a refused path
`accepted_roots`; an unknown command adds `did_you_mean`. Read it instead of guessing a retry.

## Agent surface (6.16+)

- `--json` anywhere in the line (`forge doctor --json`, `forge --json doctor`) selects the compact
  one-line form on stdout and stderr. Agents should always pass it; the pretty multi-line form
  remains the human default. `--json` after the command is accepted (it is stripped, not an error).
- MCP, two doors: the typed opt-in server (`forge mcp`, 114 tools, `--surface compact` for loaded
  clients) and the lean stdio bridge `forge_mcp.py` beside the CLI — 4 tools (`skyrimforge_plan`,
  `skyrimforge_capabilities`, `skyrimforge_doctor`, `skyrimforge_run`); `run` reaches every
  CLI-only command. Handshake without a client: `python forge_mcp.py --check`.
- `forge --read-root DIR` (repeatable, before the command) grants read access under DIR for that
  one invocation — for projects mirrored outside Forge's configured roots. Writes still require
  the workspace; nothing is persisted. A read refusal names `accepted_roots` and teaches the flag.
- `forge guide [topic]` prints the short agent quickstart; `forge verify [--quick]` is the
  self-test verdict in seconds (add doctor without `--quick`).
- `forge plan "<goal>"` routes 22 goal shapes (follower mod, plugin inspect, FOMOD, SKSE, fps,
  crash log, dialogue, ...) to typed commands; `forge capabilities` is the generated catalog.

## Hard rules

- Query `forge capabilities` before promising a subsystem. Adapter-only and worker-contract capabilities are not bundled implementation.
- Use Forge inspection and typed jobs before inventing one-off scripts. Never send arbitrary shell commands through Forge.
- Never write to live Skyrim Data, Vortex staging, MO2 mods, Overwrite, profiles, or saves. `deploy`/`undeploy` and `ck-run` are the only commands that touch the game; they are CLI-only, need `--approve`, keep receipts and undo exactly what they wrote.
- Never launch xEdit, Creation Kit, LOOT, or Wrye Bash and leave the user to click. Use an Automation Fabric job (`automation-validate` before `automation-run`) or report that the adapter is unavailable.
- Treat `read_only_ready` as a healthy inspection state. Require `plugin_write_ready` for typed plugin output and `xedit_automation_ready` for xEdit jobs.
- Set approval only after reviewing operation, inputs, output ownership, tool hash, and expected evidence.
- Use `raw_form_id_hex`, `local_form_id_hex`, `origin_plugin`, and `form_key` exactly. Never label a raw file FormID as a runtime load-order FormID.
- Use `papyrus-analyze` before `papyrus-compile`; compilation requires a hash-pinned Bethesda compiler, flags, imports, fresh PEX output and the generated build manifest. Static optimization warnings are never authority to change semantics.
- A missing completion marker is not success. Tool disagreement means stop and classify.
- xEdit evidence is not Skyrim runtime evidence. Creation Kit output is not visual validation. `check` always reports `runtime` as `NOT RUN`: never report a structural pass as in-game proof.
- Treat framework runtime logs as stronger evidence than a static lint rule when the log proves the exact row parsed and distributed. Stop and classify the disagreement instead of silently rewriting working syntax.
- SPID actor-level and skill expressions are distinct. `25/255,0(55/255)` is a valid actor range plus skill range; `0(25)` is not a valid min/max skill expression.
- FOMOD: use `fomod-scaffold`, `fomod-plan-validate`, `fomod-simulate`, `fomod-build`, `fomod-validate`. Do not hand-write ModuleConfig XML when the typed plan can represent the installer. Require strict payload coverage and branch simulation before packaging; preserve previous installer choices unless their removal is documented and approved. Never generate or execute C# FOMOD scripts.
- A quality `PASS` needs a known Forge verifier receipt bound to the report subject, dimension and scope, with a hash-matching JSON artifact whose own result is PASS. Bare strings are self-reports (`REVIEW_REQUIRED`); missing runtime proof stays `UNVERIFIED`.
- Performance: `perf-ingest --metric ... --process ...` an external PresentMon CSV, then `perf-compare` matching scenarios. The result is frame-time arithmetic, never proof of an FPS win.

## External tools

- Before inventing an archive, mesh, Papyrus, Synthesis, LOD, animation, or asset-processing implementation, call `forge tool-resolve <capability>`. Use only the selected executable with a matching SHA-256 pin and exact catalog capability.
- `forge tool-scan` finds tools in nested folders and ZIPs (`ESLifier/bsarch/BSArch.exe` is a valid discovery). `tool-import` copies a permitted tool into the local vault, `tool-configure` points at a legal install; both need approval. `tools-sync --approve` installs the pinned Spriggit, Caprica, Champollion and PyNifly and keeps a tool you configured yourself.
- Never bundle the tool vault or third-party executables into Forge, GitHub, FOMOD, or Nexus outputs. Local possession is not redistribution permission.
- Never substitute a GUI for a CLI. `Synthesis.exe` is not `Synthesis.Bethesda.CLI.exe`.
- `.bsa`: `bsa-info`/`bsa-extract`/`bsa-pack` are native. `.ba2` and BSArch parity: `bsarch-*` when `archive.bsa.*` resolves. Publication Papyrus builds use the official compiler when `papyrus.compile.official` resolves. Champollion is for recovery and analysis only, never proof of source ownership.
- When no eligible real tool resolves, stop and report the missing adapter instead of generating an unverified replacement.

## Records, assets, upkeep

- Records without houseCARL: `forge worker-build --approve` once, then `records-find`, `records-show`, `records-override`, `records-new` (a QUST with `--script` and `--start-enabled` makes a smoke mod without the Creation Kit), `records-validate`. `spriggit-*` keeps a plugin as diffable YAML.
- Missing texture: `forge texture-generate` writes a deterministic DDS (solid, checker, gradient, noise, bricks, tangent-space normal) with a full mip chain; `texture-inspect` reads any DDS header. Do not hand-write DDS bytes. `docs/ASSET-GENERATION.md` maps the mesh, audio and BC7 gaps to free tools.
- `forge maintain` lists Forge-owned leftovers and moved roots, then runs the self-test. It is a dry run; delete with `--apply --approve`, accept a moved root with `--fix-roots`. Never delete mods, tool installs or user files to "clean up".

## Load on demand

| When | Read |
|---|---|
| A public, shareable, Nexus or upload request (never an ordinary ZIP) | `references/nexus-release.md`, then `skyrim-nexus-publishing` |
| Preparing any release | `references/release-chain.md` |
| An MCP client hangs at startup, or `doctor` reports a `VENV_*` code | `references/venv-repair.md` |
| A menu, HUD, preview, visual asset or interactive workflow | `skyrim-mod-development` or `skyrim-mod-reworking`, plus `visual-verification`: Forge's structural validators cannot prove a screen is readable or pleasant to use |
| Architecture, knowledge, quality and performance detail | `docs/MOD-INTELLIGENCE.md` in the Forge root |

MCP notes: the server is opt-in and scoped to the task. Claude Code 2026-07-28 still requires
`tools/call` to include `resultType: "complete"`. Do not add Forge as a new Grok MCP server when
Grok already sits on the 8-running-server cliff (7 configured, or 6 while `mcp-search` still loads).
