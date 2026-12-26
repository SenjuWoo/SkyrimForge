"""One-line help and one working example per `forge` subcommand, kept as data.

The parser in cli.py reads this table for `help=`, `description=` and the example
epilog; `tests/test_cli_examples.py` parses every example with the real parser, so
an example that stops matching the CLI fails the suite instead of misleading a user.

Examples are argv lists (without the leading `forge`); `render()` quotes the
arguments that contain spaces the way cmd.exe and PowerShell expect.
"""
from __future__ import annotations

# Shared sample locations. They are illustrations only: Forge reads under its
# configured read roots and writes only under the configured workspace.
DATA = r"C:\Games\Skyrim Special Edition\Data"
MO2 = r"C:\Modding\MO2"
WS = r"C:\Modding\Workspaces"
MOD = WS + r"\My Mod"
DL = r"C:\Modding\Downloads"
TOOLS = r"C:\Modding\Tools"

COMMANDS: dict[str, tuple[str, list[str]]] = {
    # Setup, configuration and tools
    "version": ("Print the Forge product name and version.", ["version"]),
    "doctor": ("Check Forge's own files, configured tools and game discovery; every problem names its fix.", ["doctor"]),
    "self-test": ("Run Forge's built-in deterministic regression fixtures.", ["self-test"]),
    "config-show": ("Print the active configuration as JSON.", ["config-show"]),
    "config-set": ("Change one allowlisted configuration value and save config.toml.", ["config-set", "skyrim_data", DATA]),
    "discover-tools": ("Search the tool vault, tools root and common install folders for known tool executables; changes nothing.", ["discover-tools"]),
    "tool-status": ("Show one configured tool: path, existence and SHA-256 pin match.", ["tool-status", "xedit"]),
    "tool-scan": ("List recognised tool executables in a folder or ZIP without launching them.", ["tool-scan", DL + r"\BSArch v0.9.zip"]),
    "tool-import": ("Copy a recognised local tool into the private tool vault and pin its SHA-256.", ["tool-import", DL + r"\BSArch v0.9.zip", "bsarch", "--approve"]),
    "tool-import-all": ("Import every unambiguous recognised tool from one folder or ZIP; GUI tools only with --include-gui.", ["tool-import-all", TOOLS, "--approve"]),
    "tool-configure": ("Pin an installed tool in place (no copy): record its path and SHA-256.", ["tool-configure", "bsarch", TOOLS + r"\BSArch\BSArch.exe", "--approve"]),
    "tool-resolve": ("Pick the best configured, hash-pinned tool for one exact capability.", ["tool-resolve", "archive.bsa.unpack"]),
    "tool-reuse-reverse": ("Reuse and pin the texconv and 7-Zip copies a Reverse THIS! kit already installed.", ["tool-reuse-reverse", "--approve"]),
    "toolchain-status": ("Report the tool vault, every configured catalog tool with its hash state, and the SDK vault.", ["toolchain-status"]),
    "sdk-status": ("Report the pinned SDK checkouts, host build tools and the MSVC C++ toolset.", ["sdk-status"]),
    "sdk-install": ("Fetch pinned SDK sources into the SDK vault at their locked commits (the defaults when no id is given).", ["sdk-install", "commonlibsse_ng", "--approve"]),
    "tools-lock-status": ("Report the pinned third-party tools and whether each copy is present with the locked SHA-256.", ["tools-lock-status"]),
    "tools-sync": ("Bind or download the pinned third-party tools that are missing; never re-downloads a matching copy.", ["tools-sync", "--only", "spriggit", "--approve"]),
    "maintain": ("Report (or with --apply remove) Forge-owned leftovers, find moved roots, and manage the weekly check task.", ["maintain", "--days", "14"]),
    "mcp": ("Run the Forge MCP server on stdio.", ["mcp", "--surface", "compact"]),
    "gui": ("Open the Forge desktop window.", ["gui"]),
    # Routing and knowledge
    "capabilities": ("Print the evidence-level capability registry, or one capability by id.", ["capabilities", "plugin.inspect"]),
    "architect-recommend": ("Rank implementation routes for a task described in a request JSON file.", ["architect-recommend", MOD + r"\request.json"]),
    "knowledge-status": ("Report the Skyrim source/API registry and which of its local probes exist.", ["knowledge-status"]),
    "knowledge-lookup": ("Look up one Skyrim source/API registry entry by id.", ["knowledge-lookup", "commonlibsse_ng"]),
    "facts": ("Search the tiered Skyrim facts and verified Nexus page ids.", ["facts", "SKSE"]),
    "plan": ("Rank goal routes for a plain-English goal and list the Forge commands to run.", ["plan", "add a voiced line with lip sync"]),
    "guide": ("Read the agent workflow: cold start, MCP surfaces, exit codes or the release chain.", ["guide", "mcp"]),
    "verify": ("Run the built-in self-test (and doctor, unless --quick) and end with a failures list.", ["verify", "--quick"]),
    "quality-plan": ("List the evidence dimensions a quality report needs for the given mod types.", ["quality-plan", "--types", "papyrus,native"]),
    "quality-audit": ("Audit a quality evidence report; missing runtime evidence stays UNVERIFIED.", ["quality-audit", MOD + r"\quality-report.json"]),
    "check": ("Run every validator that applies to a mod folder and report the evidence tier reached.", ["check", MOD, "--package", WS + r"\Release\My Mod 1.0.0"]),
    # Plugins and records
    "plugin-info": ("Read a plugin's TES4 header and master list (header evidence only).", ["plugin-info", DATA + r"\Skyrim.esm"]),
    "record-query": ("Find records in one plugin by signature, EditorID or raw FormID.", ["record-query", MOD + r"\My Mod.esp", "--signature", "KYWD", "--limit", "50"]),
    "plugins": ("Parse a plugins.txt (the configured one when no path is given).", ["plugins", MO2 + r"\profiles\Default\plugins.txt"]),
    "load-order": ("Resolve the ordered, indexed load order from an MO2 instance or a plugins.txt plus search roots.", ["load-order", "--mo2-instance", MO2]),
    "record-conflicts": ("Show every version of a record across the load order, the winner and what each override changed.", ["record-conflicts", "--mo2-instance", MO2, "--editor-id", "IronSword", "--signature", "WEAP"]),
    "seq-build": ("Write Seq\\<plugin>.seq for the Start Game Enabled quests a plugin defines.", ["seq-build", MOD + r"\My Mod.esp", MOD, "--approve"]),
    "plugin-plan-validate": ("Validate a typed plugin plan (KYWD, GLOB, FLST and OTFT records).", ["plugin-plan-validate", MOD + r"\plugin-plan.json"]),
    "plugin-build": ("Write a new plugin with KYWD, GLOB, FLST or OTFT records from a typed plan.", ["plugin-build", MOD + r"\plugin-plan.json", MOD + r"\Build", "--approve"]),
    "worker-status": ("Report the records worker build and whether the exe still matches its receipt.", ["worker-status"]),
    "worker-build": ("Build Forge's .NET records worker (Mutagen) and record its receipt.", ["worker-build", "--approve"]),
    "records-find": ("Find records by EditorID or name across the load order (records worker, or the saved index).", ["records-find", "--mo2-instance", MO2, "--editor-id", "IronSword"]),
    "records-show": ("Show the winning version of one record by form key: flags, form version, links; --fields decodes every value, or only the named ones (records worker).", ["records-show", "--mo2-instance", MO2, "012EB7:Skyrim.esm", "--fields"]),
    "records-conflicts": ("List the records of one plugin that later plugins override (records worker).", ["records-conflicts", "--mo2-instance", MO2, "My Mod.esp"]),
    "records-index": ("Write the EditorID index of the load order for records-find --from-index.", ["records-index", "--mo2-instance", MO2]),
    "records-override": ("Copy a record as an override into a workspace plugin (records worker).", ["records-override", "--mo2-instance", MO2, "012EB7:Skyrim.esm", MOD + r"\My Mod.esp", "--approve"]),
    "records-overlap": ("For a built plugin, list which installed plugins also override what it overrides.", ["records-overlap", "--mo2-instance", MO2, MOD + r"\My Mod.esp"]),
    "records-validate": ("Check a plugin against the load order: missing masters, light-plugin FormID range, dangling links.", ["records-validate", "--mo2-instance", MO2, MOD + r"\My Mod.esp"]),
    "records-new": ("Create a new record (for example a Start Game Enabled QUST with a script) in a workspace plugin.", ["records-new", MOD + r"\My Mod.esp", "QUST", "MyMod_StartQuest", "--script", "MyMod_StartQuestScript", "--start-enabled", "--approve"]),
    "spriggit-export": ("Export a plugin to an editable YAML tree with the pinned Spriggit CLI.", ["spriggit-export", MOD + r"\My Mod.esp", MOD + r"\yaml", "--approve"]),
    "spriggit-build": ("Rebuild a plugin from a Spriggit YAML tree.", ["spriggit-build", MOD + r"\yaml", MOD + r"\Build\My Mod.esp", "--approve"]),
    "spriggit-roundtrip": ("Export, rebuild and compare every record to prove a plugin survives Spriggit.", ["spriggit-roundtrip", MOD + r"\My Mod.esp", MOD + r"\roundtrip", "--approve"]),
    # Archives and assets
    "archive-info": ("List a ZIP, 7z or RAR safely (7z/RAR need the pinned 7-Zip); BSA/BA2 go through BSArch.", ["archive-info", DL + r"\My Mod 1.0.zip"]),
    "mod-tree": ("Inventory a loose mod folder.", ["mod-tree", MOD]),
    "bsa-info": ("Read a BSA (104 LE / 105 SE) natively: version, flags, folder and file counts.", ["bsa-info", DATA + r"\Skyrim - Misc.bsa"]),
    "bsa-extract": ("Extract a BSA natively into the workspace (every file, or the paths containing --only).", ["bsa-extract", DATA + r"\Skyrim - Misc.bsa", WS + r"\Unpacked\Misc", "--only", "scripts", "--approve"]),
    "bsa-pack": ("Pack a folder into a BSA natively (105 SE by default, 104 LE).", ["bsa-pack", MOD + r"\Data", MOD + r"\Build\My Mod.bsa", "--approve"]),
    "bsarch-info": ("Inspect a BSA/BA2 through the configured, hash-pinned BSArch.", ["bsarch-info", DATA + r"\Skyrim - Misc.bsa"]),
    "bsarch-unpack": ("Extract a BSA/BA2 with BSArch into the workspace.", ["bsarch-unpack", DATA + r"\Skyrim - Misc.bsa", WS + r"\Unpacked\Misc", "--approve"]),
    "bsarch-pack": ("Pack a workspace folder into a Skyrim SE BSA with BSArch and reopen it to check.", ["bsarch-pack", MOD + r"\Data", MOD + r"\Build\My Mod.bsa", "--approve"]),
    "synthesis-run": ("Run a Synthesis pipeline through Synthesis.Bethesda.CLI into the workspace (the GUI exe is refused).", ["synthesis-run", r"C:\Modding\Synthesis\PipelineSettings.json", WS + r"\Synthesis Output", "--data-folder", DATA, "--approve"]),
    "deadmesh-scan": ("Run the hash-pinned DeadMesh dmscan over a mod and keep its report in the workspace.", ["deadmesh-scan", MOD, MOD + r"\Reports\deadmesh.txt", "--approve"]),
    "texture-generate": ("Write a DDS with a full mip chain: from a PNG (image --source art.png) or a tileable pattern (solid, checker, gradient, noise, bricks, normal).", ["texture-generate", "noise", MOD + r"\Data\textures\my mod\rock.dds", "--size", "1024", "--format", "bc7", "--approve"]),
    "texture-inspect": ("Read a DDS header: format, size, mip chain and payload consistency.", ["texture-inspect", MOD + r"\Data\textures\my mod\rock.dds"]),
    "nif-info": ("Read a NIF: header, block types and string table.", ["nif-info", MOD + r"\Data\meshes\my mod\rock.nif"]),
    "nif-refs": ("List the textures a NIF names and whether each exists in the given folders or BSAs.", ["nif-refs", MOD + r"\Data\meshes\my mod\rock.nif", "--data", MOD + r"\Data", "--archive", DATA + r"\Skyrim - Textures0.bsa"]),
    "nif-blender": ("Import, export or round-trip a NIF through headless Blender with PyNifly.", ["nif-blender", "roundtrip", MOD + r"\Data\meshes\my mod\rock.nif", WS + r"\Blender\rock.nif", "--approve"]),
    "bodyslide-oracle": ("Build a mod's BodySlide outfits with a private copy of the pinned BodySlide and compare meshes and morphs with the files the mod ships.", ["bodyslide-oracle", MOD, WS + r"\BodySlide Check", "--outfit", "My Armor - 3BA", "--approve"]),
    "data-validate": ("Validate BodySlide presets, slider groups, INI files and a Mantella config.", ["data-validate", MOD + r"\Data\SKSE\Plugins\MyMod.ini"]),
    # Papyrus
    "papyrus-analyze": ("Static Papyrus review: script identity, inheritance cycles, import conflicts, performance hints.", ["papyrus-analyze", MOD + r"\Source\Scripts\MyMod_Quest.psc", "--import", DATA + r"\Source\Scripts"]),
    "papyrus-compile": ("Compile Papyrus sources with the hash-pinned Bethesda compiler into the workspace.", ["papyrus-compile", MOD + r"\Source\Scripts\MyMod_Quest.psc", MOD + r"\Data\Scripts", "--import", DATA + r"\Source\Scripts", "--flags-file", DATA + r"\Source\Scripts\TESV_Papyrus_Flags.flg", "--approve"]),
    "papyrus-check": ("Compile Papyrus into a throwaway folder and return structured diagnostics; writes nothing.", ["papyrus-check", MOD + r"\Source\Scripts\MyMod_Quest.psc", "--flags-file", DATA + r"\Source\Scripts\TESV_Papyrus_Flags.flg"]),
    "pex-info": ("Read a compiled Papyrus .pex: header, string table and objects.", ["pex-info", MOD + r"\Data\Scripts\MyMod_Quest.pex"]),
    "champollion-decompile": ("Decompile .pex scripts with the hash-pinned Champollion into the workspace.", ["champollion-decompile", MOD + r"\Data\Scripts\MyMod_Quest.pex", WS + r"\Decompiled", "--approve"]),
    # Frameworks
    "lint": ("Lint SPID, KID, BOS, SkyPatcher, FLM and CDF files against their pinned profiles, and Papyrus .psc calls the game refuses at run time.", ["lint", MOD + r"\Data\MyMod_DISTR.ini"]),
    "framework-plan-validate": ("Validate a typed framework-config plan.", ["framework-plan-validate", MOD + r"\framework-plan.json"]),
    "framework-build": ("Build a framework config file from a typed plan into the workspace and lint it.", ["framework-build", MOD + r"\framework-plan.json", MOD + r"\Data", "--approve"]),
    "framework-correlate-logs": ("Match framework-lint findings against SKSE framework logs to see which rows the runtime proves.", ["framework-correlate-logs", MOD, r"C:\Games\Skyrim Logs\SKSE"]),
    "runtime-logs": ("Read the last game launch from the SKSE logs: which DLLs failed to load and why, crash logs, and each plugin's error lines grouped.", ["runtime-logs", "--plugin", "MyPlugin"]),
    # Native SKSE plugins
    "native-plan-validate": ("Validate a CommonLibSSE-NG native plugin plan.", ["native-plan-validate", MOD + r"\native-plan.json"]),
    "native-scaffold": ("Generate a CommonLibSSE-NG SKSE plugin project from a plan inside the workspace.", ["native-scaffold", MOD + r"\native-plan.json", WS + r"\My Plugin", "--approve"]),
    "native-audit": ("Statically audit a CommonLibSSE-NG project and its lifecycle declarations.", ["native-audit", WS + r"\My Plugin"]),
    "native-binary-audit": ("Inspect a built SKSE DLL: PE architecture, DLL characteristics, imports and hash.", ["native-binary-audit", WS + r"\My Plugin\build\Release\MyPlugin.dll"]),
    "native-build": ("Build an audited native project with the pinned CMake and vcpkg into the workspace.", ["native-build", WS + r"\My Plugin", WS + r"\My Plugin Build", "--configuration", "Release", "--approve"]),
    "skse-inspect-pe": ("Read an SKSE DLL without loading it: PE32+ headers, exports, plugin version data.", ["skse-inspect-pe", WS + r"\My Plugin\build\Release\MyPlugin.dll"]),
    "skse-audit-imports": ("List a DLL's imports and flag network, process-launch and DirectStorage use.", ["skse-audit-imports", WS + r"\My Plugin\build\Release\MyPlugin.dll"]),
    "skse-verify-reproducible": ("Compare a built DLL with a reference byte for byte, then with linker timestamps normalised.", ["skse-verify-reproducible", WS + r"\My Plugin\build\Release\MyPlugin.dll", WS + r"\Reference\MyPlugin.dll"]),
    # FOMOD, release and Nexus
    "fomod-validate": ("Validate a FOMOD installer: XML, file coverage, flags, source paths and destination collisions.", ["fomod-validate", MOD + r"\Release"]),
    "fomod-plan-validate": ("Validate a typed FOMOD plan, optionally against its payload folder.", ["fomod-plan-validate", MOD + r"\fomod-plan.json", "--source-root", MOD + r"\Payload"]),
    "fomod-build": ("Generate a complete FOMOD tree from a typed plan and a staged payload.", ["fomod-build", MOD + r"\fomod-plan.json", MOD + r"\Payload", MOD + r"\FOMOD", "--approve"]),
    "fomod-scaffold": ("Write an install-everything FOMOD plan for a staged payload folder.", ["fomod-scaffold", MOD + r"\Payload", MOD + r"\fomod-plan.json", "--module-name", "My Mod", "--module-version", "1.0.0", "--approve"]),
    "fomod-simulate": ("Simulate FOMOD selections and conditions without a mod manager.", ["fomod-simulate", MOD + r"\fomod-plan.json", "--selections", MOD + r"\selections.json"]),
    "fomod-test-install": ("Install a FOMOD branch into MO2- and Vortex-shaped sandbox folders and write a receipt.", ["fomod-test-install", MOD + r"\fomod-plan.json", MOD + r"\Payload", "--all-branches", "--approve"]),
    "release-validate": ("Check a release tree, or run the Nexus publication gate with --target nexus.", ["release-validate", MOD + r"\Release", "--target", "nexus", "--publication-plan", MOD + r"\nexus-plan.json"]),
    "release-build": ("Build a deterministic release ZIP, or a Nexus publication bundle with --target nexus.", ["release-build", MOD + r"\Release", WS + r"\Dist\My Mod 1.0.0.zip", "--approve"]),
    "nexus-policy-status": ("List the official Nexus policy sources a publication plan must cite and their maximum review age.", ["nexus-policy-status"]),
    "nexus-scaffold": ("Write a deliberately incomplete Nexus publication plan for a release tree.", ["nexus-scaffold", MOD + r"\Release", MOD + r"\nexus-plan.json", "--mod-name", "My Mod", "--mod-version", "1.0.0", "--uploader", "ModAuthor", "--approve"]),
    "nexus-plan-validate": ("Validate a Nexus publication plan's structure; with --release-root also audit the tree.", ["nexus-plan-validate", MOD + r"\nexus-plan.json", "--release-root", MOD + r"\Release"]),
    "nexus-audit": ("Audit rights, credits, permissions, claims, binaries and file coverage for Nexus sharing.", ["nexus-audit", MOD + r"\nexus-plan.json", MOD + r"\Release"]),
    "nexus-build": ("Build the final Nexus release tree, rights documents and ZIP once the audit passes.", ["nexus-build", MOD + r"\nexus-plan.json", MOD + r"\Release", WS + r"\Dist\My Mod Nexus", "--approve"]),
    "nexus-source-pack": ("Zip an SKSE plugin's source with the exact CommonLib commit and build steps: the source archive its GPL licence asks for.", ["nexus-source-pack", WS + r"\My Plugin", WS + r"\Dist\My Plugin 1.0.0 source.zip", "--binary", WS + r"\My Plugin\build\Release\MyPlugin.dll", "--approve"]),
    "nexus-changelog": ("Turn one version of a changelog file into the Nexus \"Add changelog\" box text: one change per line, because Nexus and Vortex draw a bullet for every line.", ["nexus-changelog", MOD + r"\CHANGELOG.txt", "--mod-version", "1.2.0"]),
    "nexus-page-render": ("Render the Nexus mod-page BBCode from a publication plan (printed, or written with --output).", ["nexus-page-render", MOD + r"\nexus-plan.json", "--output", MOD + r"\nexus-page.bbcode", "--approve"]),
    "nexus-mod": ("Look up one Nexus mod by id through the public read-only API.", ["nexus-mod", "12604", "--description"]),
    "nexus-find": ("Search Nexus mods by name through the public read-only API.", ["nexus-find", "SkyUI", "--limit", "5"]),
    # Automation, audio and voice
    "automation-validate": ("Validate a typed Automation Fabric job file.", ["automation-validate", MOD + r"\job.json"]),
    "automation-run": ("Run a typed automation job transactionally.", ["automation-run", MOD + r"\job.json", "--approve"]),
    "audio-inspect": ("Inspect a FUZ, XWM, WAV or LIP file: container header, format and voice readiness.", ["audio-inspect", MOD + r"\Data\Sound\Voice\My Mod.esp\MaleNord\line_01.fuz"]),
    "audio-extract-fuz": ("Split a FUZ into its .lip and .xwm inside the workspace.", ["audio-extract-fuz", MOD + r"\Data\Sound\Voice\My Mod.esp\MaleNord\line_01.fuz", WS + r"\Audio", "--approve"]),
    "audio-create-fuz": ("Pack an .xwm (and optional .lip) into a FUZ inside the workspace.", ["audio-create-fuz", WS + r"\Audio\line_01.xwm", WS + r"\Audio\line_01.fuz", "--lip", WS + r"\Audio\line_01.lip", "--approve"]),
    "audio-encode": ("Encode a WAV to XWM with the Creation Kit's xWMAEncode.", ["audio-encode", WS + r"\Audio\line_01.wav", WS + r"\Audio\line_01.xwm", "--approve"]),
    "audio-lip": ("Generate a .lip from a WAV and its line text with the Creation Kit's LipGenerator.", ["audio-lip", WS + r"\Audio\line_01.wav", "Never should have come here.", WS + r"\Audio\line_01.lip", "--approve"]),
    "voice-generate": ("Turn a WAV and its line text into XWM, LIP and FUZ in one step with the Creation Kit tools.", ["voice-generate", WS + r"\Audio\line_01.wav", "Never should have come here.", WS + r"\Audio\line_01.fuz", "--approve"]),
    "voice-path-validate": ("Check voice files sit at Sound\\Voice\\<plugin>\\<voice type>\\<file>.", ["voice-path-validate", MOD + r"\Data"]),
    # Performance
    "perf-compare": ("Compare two frame-time reports with matching scenarios and report percentiles.", ["perf-compare", MOD + r"\Bench\baseline.json", MOD + r"\Bench\candidate.json", "--tolerance", "2.0"]),
    "perf-ingest": ("Turn a PresentMon CSV into a frame-time report in the workspace.", ["perf-ingest", MOD + r"\Bench\presentmon.csv", MOD + r"\Bench\candidate.json", "--scenario", MOD + r"\Bench\scenario.json", "--approve"]),
    # Testing in the game
    "deploy": ("Copy a mod folder into the game's Data (or a mod folder with --to) with a receipt; dry run without --approve.", ["deploy", MOD + r"\Data", "--to", MO2 + r"\mods\My Mod"]),
    "undeploy": ("Undo a deploy from its receipt: remove its files, restore backed-up ones; files changed since are reported (PARTIAL) unless --force-restore; dry run without --approve.", ["undeploy", MOD + r"\Data", "--to", MO2 + r"\mods\My Mod", "--approve"]),
    "ck-info": ("Read the Creation Kit's command-line switches from CreationKit.exe itself.", ["ck-info"]),
    "ck-run": ("Run one Creation Kit command-line switch; without --approve it only prints the argv.", ["ck-run", "GenerateLips", "--plugin", "My Mod.esp"]),
}


def render(argv: list[str]) -> str:
    """`forge ...` command line with every argument that holds a space (or nothing) double-quoted."""
    parts = ["forge"]
    for item in argv:
        parts.append(f'"{item}"' if (not item or any(c.isspace() for c in item)) else item)
    return " ".join(parts)


def help_line(command: str) -> str:
    return COMMANDS[command][0] if command in COMMANDS else ""


def example(command: str, *, approve: bool = False) -> str:
    """Rendered example for a command; `approve=True` appends --approve when the example lacks it."""
    if command not in COMMANDS:
        return ""
    argv = list(COMMANDS[command][1])
    if approve and "--approve" not in argv:
        argv.append("--approve")
    return render(argv)
