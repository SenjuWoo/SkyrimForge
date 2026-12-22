from __future__ import annotations

from typing import Any

from .version import VERSION

LEVELS = {"direct", "profiled", "adapter", "worker_contract", "human_gate", "unsupported"}

_CAPABILITIES: tuple[dict[str, Any], ...] = (
    {"id": "plugin.inspect", "level": "direct", "status": "implemented", "outputs": ["headers", "masters", "record queries", "hashes"], "limitations": "Forge's parser is independent of xEdit but is not a replacement for xEdit or runtime validation."},
    {"id": "plugin.loadorder.conflicts", "level": "direct", "status": "implemented", "outputs": ["ordered indexed load order from an MO2 profile or plugins.txt", "every version of a record, winner, changed subrecords", "generic subrecord dump", "SEQ file"], "limitations": "Raw plugin bytes without a record schema: no field names, predicates or reverse-reference index; changed subrecords are byte comparisons that can include master-index remaps. houseCARL stays the primary live-load-order tool; see docs/HOUSECARL-PARITY.md."},
    {"id": "plugin.write.low_risk", "level": "direct", "status": "implemented", "outputs": ["KYWD", "GLOB", "FLST", "OTFT"], "limitations": "Typed records only; no arbitrary binary record editing."},
    {"id": "framework.lint", "level": "profiled", "status": "implemented", "profiles": ["SPID 7.3", "KID 4.0.6", "BOS 3.4.1", "SkyPatcher 6.4.2 placement/core rules", "FLM 1.8.1 core rules", "CDF pinned JSON subset"], "limitations": "Unknown or version-specific syntax is reported as unverified, not automatically rewritten."},
    {"id": "framework.build", "level": "profiled", "status": "implemented", "profiles": ["SPID 7.3", "KID 4.0.6", "BOS 3.4.1", "SkyPatcher 6.4.2 core INI", "FLM 1.8.1 core INI"], "limitations": "Generates only modeled subsets and validates the generated file. It does not invent category-specific SkyPatcher properties."},
    {"id": "papyrus.analyze", "level": "profiled", "status": "implemented", "outputs": ["identity graph", "inheritance cycles", "import conflicts", "performance heuristics"], "limitations": "Performance findings are review warnings, never automatic semantic rewrites."},
    {"id": "papyrus.compile", "level": "adapter", "status": "implemented", "requires": ["pinned Bethesda PapyrusCompiler", "flags file", "source imports"], "limitations": "Compilation proves compiler acceptance and fresh PEX output, not runtime correctness."},
    {"id": "native.scaffold", "level": "profiled", "status": "implemented", "outputs": ["CommonLibSSE-NG CMake project", "vcpkg manifests", "SKSE entry point", "CI workflow"], "limitations": "The scaffold is source-locked; installed compilers and dependencies remain external."},
    {"id": "native.build", "level": "adapter", "status": "implemented", "requires": ["pinned CMake", "pinned vcpkg", "Visual Studio C++ toolchain"], "limitations": "Builds only inside the Forge workspace and does not deploy to live Data."},
    {"id": "native.binary_audit", "level": "direct", "status": "implemented", "outputs": ["PE architecture", "DLL characteristic", "imports", "hash"], "limitations": "Static PE evidence does not prove compatibility with every SKSE plugin or runtime."},
    {"id": "fomod.engineering", "level": "profiled", "status": "implemented", "outputs": ["typed plan", "ModuleConfig XML", "simulation", "release gate"], "limitations": "Declarative ModuleConfig only; arbitrary C# installers are blocked."},
    {"id": "xedit.automation", "level": "adapter", "status": "implemented", "requires": ["installed hash-pinned xEdit", "allowlisted Pascal scripts"], "limitations": "The xEdit process may show a window, but jobs require completion markers and no user interaction."},
    {"id": "creation_kit", "level": "worker_contract", "status": "adapter_only", "requires": ["version-pinned local CK or CKPE worker"], "limitations": "No universal headless CK bridge is bundled. UI automation is narrow and coordinate-free."},
    {"id": "wrye_bash", "level": "worker_contract", "status": "adapter_only", "limitations": "Requires a version-pinned worker around the installed Wrye Bash version."},
    {"id": "loot", "level": "worker_contract", "status": "adapter_only", "limitations": "Forge validates and applies typed plans; it does not invent unsupported LOOT GUI arguments."},
    {"id": "mo2", "level": "adapter", "status": "implemented", "limitations": "Profile capture and bounded launching only; live profile changes require approval."},
    {"id": "vortex", "level": "adapter", "status": "read_only", "limitations": "Forge inspects staging and builds archives. It does not mutate Vortex's internal database."},
    {"id": "nexus.publication", "level": "human_gate", "status": "implemented", "outputs": ["rights manifest", "credits", "third-party notices", "permissions", "AI disclosure", "private evidence audit", "Nexus BBCode page"], "limitations": "Forge enforces machine-checkable declarations and evidence completeness, but cannot authenticate legal ownership, consent, trademark/privacy clearance, or permission conversations. The uploader must attest and remains responsible."},
    {"id": "runtime.skyrim", "level": "human_gate", "status": "required", "limitations": "Crashes, visuals, balance, navmesh, save migration, hooks, animation quality, and gameplay require real runtime testing."},
    {"id": "synthesis", "level": "worker_contract", "status": "adapter_only", "limitations": "Requires a pinned local Synthesis worker and patcher source; Forge can confine outputs and receipts but does not bundle the .NET ecosystem."},
    {"id": "toolchain.discovery", "level": "direct", "status": "implemented", "requires": ["local directory or ZIP"], "limitations": "Static discovery never launches tools; local import does not grant redistribution rights."},
    {"id": "archive.bsarch", "level": "direct", "status": "implemented", "requires": ["configured hash-pinned BSArch"], "limitations": "Pack input and all outputs are confined to the Forge workspace; runtime game loading remains separate evidence."},
    {"id": "papyrus.decompile", "level": "direct", "status": "implemented", "requires": ["configured hash-pinned Champollion"], "limitations": "Decompiler output is not authoritative original source and conveys no redistribution rights."},
    {"id": "synthesis.cli", "level": "direct", "status": "implemented", "requires": ["Synthesis.Bethesda.CLI executable"], "limitations": "Synthesis.exe GUI is not accepted as the CLI. Patcher-specific runtime behavior requires output verification."},
    {"id": "mesh.deadmesh", "level": "direct", "status": "implemented", "requires": ["configured hash-pinned dmscan with sidecars"], "limitations": "Static collision findings require mesh and runtime review."},
    {"id": "assets.archive", "level": "adapter", "status": "implemented", "outputs": ["safe inventory", "hashes", "deterministic ZIP"], "limitations": "BSA/BA2 creation requires a pinned Archive/BSArch worker; archive acceptance is not asset correctness."},
    {"id": "assets.mesh_texture", "level": "worker_contract", "status": "adapter_only", "requires": ["pinned asset worker"], "limitations": "NIF, DDS, parallax, PBR, and optimizer transforms require version-specific tools and visual review."},
    {"id": "animation.behavior", "level": "worker_contract", "status": "adapter_only", "requires": ["pinned animation worker"], "limitations": "Pandora/Nemesis/OAR/HKX generation is tool-version specific and requires in-game animation review."},
    {"id": "bodyslide", "level": "worker_contract", "status": "adapter_only", "requires": ["pinned BodySlide worker"], "limitations": "Batch build can be confined and inventoried, but body/physics output needs visual and collision testing."},
    {"id": "lod", "level": "worker_contract", "status": "adapter_only", "requires": ["pinned xLODGen/DynDOLOD worker"], "limitations": "Worldspace/load-order-specific generation and visual inspection remain mandatory."},
    {"id": "grass_cache", "level": "worker_contract", "status": "adapter_only", "requires": ["pinned grass-cache worker"], "limitations": "Generation depends on runtime, load order, worldspaces, and stability; Forge does not bundle NGIO or game files."},
    {"id": "audio.container", "level": "direct", "status": "implemented", "outputs": ["FUZE header", "RIFF/XWM format facts", "WAV PCM facts", "LIP size", "FUZ split and pack", "voice path layout"], "limitations": "Container layer only. WAV-to-XWM transcoding and FaceFX lip-sync generation need the pinned xWMAEncode/FaceFXWrapper tools, and playback or dialogue timing needs the game."},
    {"id": "audio.voice", "level": "adapter", "status": "implemented", "requires": ["pinned Creation Kit xwmaencode.exe", "pinned Creation Kit LipGenerator.exe"], "outputs": ["XWM", "LIP", "FUZ in one command"], "limitations": "Encoding and lip-sync come from the Creation Kit's own tools; in-game playback and dialogue timing are not tested."},
    {"id": "archive.bsa.native", "level": "direct", "status": "implemented", "outputs": ["BSA 104/105 read, extract, pack", "LZ4 frame and zlib entries", "byte-identical re-serialization"], "limitations": "Standard library only; packed archives decode identically and open in BSArch, but loading in game is not tested."},
    {"id": "papyrus.pex_and_diagnostics", "level": "direct", "status": "implemented", "outputs": ["PEX header/strings/objects", "one diagnostics format for the official compiler and Caprica"], "limitations": "Bytecode is not disassembled; compiling needs the pinned compiler and allow_external_processes."},
    {"id": "mesh.nif", "level": "direct", "status": "implemented", "outputs": ["NIF header and block table", "texture-set references resolved against folders and archives", "headless PyNifly import/export"], "limitations": "Effect-shader textures inside other blocks are not listed; Blender runs need pinned Blender and PyNifly."},
    {"id": "plugin.records.worker", "level": "adapter", "status": "implemented", "requires": ["Forge-built SkyrimForge.Records (Mutagen.Bethesda.Skyrim 0.55.0)"], "outputs": ["find", "show", "override", "new (QUST with script and Start Game Enabled)", "conflicts", "overlap", "EditorID index", "validate"], "limitations": "Writes only the named workspace plugin; building the worker needs the .NET 10 SDK."},
    {"id": "plugin.yaml.spriggit", "level": "adapter", "status": "implemented", "requires": ["pinned Spriggit CLI 0.41.0"], "outputs": ["plugin -> YAML", "YAML -> plugin", "record-equal round trip"], "limitations": "Spriggit fetches Spriggit.Yaml.Skyrim from NuGet on first use."},
    {"id": "deploy.receipt", "level": "direct", "status": "implemented", "outputs": ["dry-run plan", "receipt-owned copy into Data or a mod folder", "exact undeploy"], "limitations": "CLI only; writes outside the workspace only with --approve and never replaces a file it does not own without --force and a backup."},
    {"id": "creation_kit.jobs", "level": "adapter", "status": "implemented", "outputs": ["switches read from CreationKit.exe", "dry-run argv", "receipt of files the CK wrote"], "limitations": "CLI only; argument forms are community convention; the CK writes into the game's Data."},
    {"id": "check.evidence_tiers", "level": "direct", "status": "implemented", "outputs": ["static", "compiled", "packaged", "runtime (always NOT RUN)"], "limitations": "Static and compiled evidence never stand in for a game session."},
    {"id": "facts.routes", "level": "direct", "status": "implemented", "outputs": ["tiered facts with recheck commands", "verified Nexus page IDs", "goal routes checked against the parser"], "limitations": "Only installed and primary facts are enforced."},
    {"id": "nexus.lookup", "level": "direct", "status": "implemented", "outputs": ["mod by id", "mods by name"], "limitations": "Public GraphQL v2 API, read-only; uploading stays manual."},
    {"id": "tools.lock", "level": "direct", "status": "implemented", "outputs": ["pinned release assets with SHA-256", "receipt-owned tools root", "reuse of identical existing copies"], "limitations": "Downloads only with approval; a tool you configured yourself is kept."},
    {"id": "native.skse_pe", "level": "direct", "status": "implemented", "outputs": ["PE32+ architecture", "export table", "SKSEPlugin_Version data", "import inventory and categories", "reproducibility comparison"], "limitations": "Static bytes only. Address-library resolution, loading and coexistence with other plugins need a real SKSE session."},
    {"id": "framework.runtime_evidence", "level": "direct", "status": "implemented", "outputs": ["log-matched lint rows", "RUNTIME_VERIFIED_PASS / RUNTIME_ERROR / UNVERIFIED status"], "limitations": "Matches file and line text in logs; it does not parse framework internals or prove the log came from this exact deployed file."},
    {"id": "fomod.install_test", "level": "profiled", "status": "implemented", "outputs": ["MO2- and Vortex-shaped extraction", "layout checks", "install_verification_receipt.json"], "limitations": "No MO2, Vortex, USVFS or game process runs; plugin loading and in-game behaviour remain untested."},
    {"id": "maintenance", "level": "direct", "status": "implemented", "outputs": ["stale Forge-owned spill/sandbox/skill-backup removal", "moved-root detection with discovered candidates", "self-test report"], "limitations": "Deletes only exact Forge-owned patterns; it cannot judge whether an external tool or mod folder is stale."},
    {"id": "asset.texture", "level": "direct", "status": "implemented", "outputs": ["DDS BC7/BC3/BC1/A8R8G8B8 with full mip chains, from a PNG or a pattern", "tileable procedural patterns and tangent-space normal maps", "PNG previews", "DDS header inspection"], "limitations": "PNG in, DDS out; the built-in patterns are material bases, not finished art. Mesh/NIF authoring, UV layout and art direction need Blender or a human artist; visual acceptance needs the game."},
    {"id": "asset.mesh", "level": "worker_contract", "status": "adapter_only", "requires": ["pinned Blender (GPL) with a NIF exporter"], "limitations": "Mesh, collision and rig generation are not written from scratch; a free Blender install plus human review owns them."},
    {"id": "facegen", "level": "worker_contract", "status": "adapter_only", "requires": ["pinned Creation Kit/CKPE worker"], "limitations": "Generated NIF/DDS identity and appearance require xEdit verification and in-game visual review."},
    {"id": "quest.dialogue", "level": "worker_contract", "status": "adapter_only", "limitations": "CK fragment/SEQ/voice manifests may be automated by a pinned worker; quest flow, aliases, scenes, and dialogue timing require CK and runtime review."},
    {"id": "worldspace.landscape", "level": "human_gate", "status": "not_automated", "limitations": "Reference placement, landscape, lighting, occlusion, and seams are not safely judged by generic static automation."},
    {"id": "navmesh.write", "level": "unsupported", "status": "blocked", "limitations": "No generic NAVM writer is exposed. CK finalization and in-game traversal checks remain required."},
    {"id": "architecture.recommend", "level": "direct", "status": "implemented", "outputs": ["ranked implementation routes", "framework candidates", "complexity/runtime/save risk", "open questions", "verification steps"], "limitations": "Keyword and declared-constraint routing only. It does not verify installed frameworks, signatures, or runtime behaviour."},
    {"id": "knowledge.registry", "level": "direct", "status": "implemented", "outputs": ["curated API/source entries", "upstream provenance", "local probe status", "unknown-id boundary"], "limitations": "DETECTED means a path exists, not that its version or API contract was verified. No signatures are fabricated."},
    {"id": "quality.gate", "level": "direct", "status": "implemented", "outputs": ["mod-type-specific dimensions", "per-dimension evidence", "PASS/FAIL/WARNING/NOT_APPLICABLE/NOT_RUN/BLOCKED/UNVERIFIED", "no single quality score"], "limitations": "It evaluates supplied evidence and static reports; runtime, visual and gameplay proof must still be supplied by a real test."},
    {"id": "performance.compare", "level": "direct", "status": "implemented", "outputs": ["frame-time percentiles", "baseline/candidate deltas", "scenario compatibility check", "slow-frame ratio"], "limitations": "Only deterministic arithmetic over captured frame times. It does not capture the game, prove hardware parity, or replace visual review."},
)


def registry() -> dict[str, Any]:
    assert all(item["level"] in LEVELS for item in _CAPABILITIES)
    return {
        "product": "Skyrim Forge",
        "version": VERSION,
        "result": "PASS",
        "capabilities": [dict(item) for item in _CAPABILITIES],
        "rule": "An AI must not claim a stronger evidence level than the capability registry reports.",
    }


def get_capability(identifier: str) -> dict[str, Any]:
    for item in _CAPABILITIES:
        if item["id"] == identifier:
            return dict(item)
    return {"id": identifier, "level": "unsupported", "status": "unknown", "limitations": "Capability is not registered and must not be claimed."}
