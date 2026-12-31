## 6.21.2 (2026-12-30)

- Changed: new native plugins build against CommonLibSSE-NG v22.7.0. It fixes angles that came back mirrored (`NiFastATan2`, and with it `TESObjectREFR::GetHeadingAngle` and `NiMatrix3::ToEulerAnglesXYZ`), `ShadowSceneNode::AddLight` with one argument, and `VertexDesc::GetSize` for terrain. A v22.4.1 project needs a rebuild, and an edit where it names `MapMenuMarker::fullName`, the `light` of a `Projectile`, `ShadowSceneNode`'s `unk190` or an `unk49..` field of `LoadedLandData` (`docs/NATIVE-SOURCE-LOCK.md`). The old version stays installed beside the new one.
- Changed: the Community Shaders facts are checked against v2.2.2; none of them changed.
- Added: `skyrim-animation-behaviors` says how an SKSE plugin can hand the game another behavior file through the game's own file imports, and what that does not cover.
- Added: `skyrim-runtime-log-forensics` says how console text reaches a running game (one key press per character, window in front) and why the logs come first; the router points there.

## 6.21.1 (2026-12-29)

- Fixed: `load-order` and every `records-*` command ignored the `plugins_file` you configured and stopped with "Give mo2_instance, or plugins_file". They now use the configured MO2 instance or list, and otherwise the game's own `plugins.txt`.
- Follower work is pointed at FollowerForge (`fforge`) and FaceForge in the follower and router skills. Until now only the by-hand route was named.

## 6.21.0 (2026-12-25)

- Added: `bodyslide-oracle` builds a mod's BodySlide outfits with a private copy of your installed BodySlide and compares the result with the meshes and morphs the mod ships. It finds what BodySlide itself does not report: an outfit built without its sliders, slider data the project names but does not have, moved vertices, a swapped or missing weight mesh, a damaged mesh or morph file, a missing slider link, a preset name that does not exist. The installed BodySlide and the game folder are not written. It needs `tool-configure bodyslide` and `allow_external_processes`.
- Added: `nexus-source-pack` zips the source of an SKSE plugin made with `native-scaffold`, with the exact CommonLibSSE-NG commit, the hash of the shipped DLL and build steps: the source archive that `nexus-audit` asks for under the GPL. It stops at key files and at files that name a Windows user folder, and lists what it left out.
- Added: `data-validate` checks a Mantella `config.ini`. A prompt with a variable Mantella does not know (it then drops the whole prompt without a message in the game) and a chat model set as the Game Master decision model are errors. Variables and decision models your Mantella version documents in the file itself are accepted.
- Changed: new native plugins build against CommonLibSSE-NG v22.4.1. It fixes a crash in `Actor::GetGoldAmount` and corrects the types of `BSBatchRenderer::renderPass` and `MapMenuMarker::customMarker`; a v22.4.0 project needs a rebuild, and an edit where it names one of these two fields (`docs/NATIVE-SOURCE-LOCK.md`). The old version stays installed beside the new one.
- Fixed: `nif-info`, `nif-refs` and the other commands that read a mesh answer a damaged mesh with a message instead of an internal error.

## 6.20.6 (2026-12-25)

- Fixed: `Update-Forge.ps1` could stop with the install folder renamed away. Before the download it renames the folder and back to see whether an update can work; when another program, such as a virus scanner, read a file in it for more than five seconds, the rename back was given up. It now waits up to a minute and says so. Putting the old version back after a failed update waits the same way.

## 6.20.5 (2026-12-25)

- Changed: new native plugins build against CommonLibSSE-NG v22.4.0. An existing v22.3.0 project needs a rebuild, and code changes where it overrides an engine function whose signature changed, derives from certain engine classes or names a renamed member; `docs/NATIVE-SOURCE-LOCK.md` names the common cases. The old version stays installed beside the new one.
- Fixed: the texture-slot table in the `skyrim-nif` skill put two True PBR maps one slot too high. RMAOS is slot 5 and the coat normal or fuzz map slot 6, counted from 0; slot 7 holds the subsurface or coat colour. A test keeps the table at these slots. `facegen-diagnostics` no longer says NifSkope counts from 1.
- Changed: the Community Shaders facts are checked against v2.1.3.

## 6.20.4 (2026-12-24)

- Fixed: the ecosystem check read the Reverse THIS! installer from the internet even in its own tests, so one failed request turned a test run red. Every page now comes from the fetcher the caller gives, and a test fails if one does not.

## 6.20.3 (2026-12-24)

- Changed: example paths in the code, the tests and the older notes are neutral ones. The history was rewritten for that, so every commit id and tag before this version has a new id: clone the repository again instead of pulling. The files of an older version differ from before only in those paths.
- Removed: the downloads of 6.20.0 to 6.20.2. This version has the same behaviour as 6.20.2.

## 6.20.2 (2026-12-23)

- Fixed: every install and update warned "Edited or unowned legacy skill preserved: ...ai-tooling-stack" for each provider. That name is the Starter Bundle's current skill. Forge now passes over a folder it did not install, drops it from its own ledger, and still retires an unchanged old Forge copy of that name.
- Changed: the `skyrim-nif` skill names a check for exported meshes, `eyeproof model` (optional, part of the Starter Bundle), which looks at a model from every side.

## 6.20.1 (2026-12-22)

- Fixed: `scripts/preflight.py` said PASS on uncommitted changes to an already released version, and CI then failed the pushed commit. It now gives the same answer before the commit and names the bump command.
- Fixed: the test that holds the install folder open could fail while deleting its temp folder, because Python's launcher ends before the process that holds the folder. The holder now leaves by itself and the test waits for it.
- Changed: `RELEASING.md` names the manifest refresh that follows the release record.

## 6.20.0 (2026-12-22)

- Fixed: configs for the current frameworks land where the game reads them. KID 5, Base Object Swapper 4, Anim Object Swapper 3 and Crafting Recipe Distributor 5 load only from their own folder under `Data` (`KeywordItemDistributor`, `BaseObjectSwapper`, ...). `framework-build` has new `kid-5.0` and `bos-4.0` profiles that write there, `lint` and `check` warn about a config left in the old place, and the skills say the same. The older profiles stay for older versions.
- Fixed: `lint` called a BOS rotation such as `rotR(0, 0, 90)` broken because of its spaces. The spaces are fine; a transform written in the swap field is what fails, and that is now the error.
- Added: `forge runtime-logs` reads the last game launch from the SKSE log folder in one call: which DLLs SKSE refused and why, crash logs, and every plugin's error lines grouped and counted. `--plugin <name>` adds that DLL's verdict and the end of its log.
- Added: `forge records-show --fields` decodes every value a record holds (enums as text, links with their EditorID), or only the fields you name; a very large record is summed up with the command that reads each big field. Run `forge worker-build --approve` once after updating.
- Added: `forge texture-generate image --source art.png` turns a finished PNG into a DDS with a full mip chain, in BC7, BC3, BC1 or uncompressed, without any external tool. Sizes go up to the game's 16384 limit.
- Fixed: uncompressed textures from `texture-generate` had red and blue swapped. Generated noise, brick and normal patterns now tile without a seam, and generation is about nine times faster. `texture-inspect` reads BC7 and every other DX10-header format and warns when mip levels are missing.
- Changed: `forge plan` understands ordinary wording and plural forms, returns every route a request needs with the skills to load, and shows the facts the route depends on.
- Fixed: a records worker answer longer than 20,000 characters (a big quest, a long `records-find` or `records-conflicts` list) failed as "output is not JSON". `records-show` also lists each link once.
- Fixed: builds that end by renaming a finished folder or file could fail with "Access is denied" while an antivirus or indexer was still reading it; Forge now retries for about two seconds.
- Fixed: `records-validate` reported links to the player and to other records the engine creates itself (such as hardcoded actor values) as missing.
- Added: plugin plans accept a FormKey the way `records-find` prints it (`012EB7:Skyrim.esm`) beside `0x12EB7~Skyrim.esm`.
- Fixed: a failed `native-build` said only "CMake build failed". It now shows the compiler's error lines and keeps the complete log in the output folder. Without Ninja the build uses all cores through MSBuild (a first CommonLib build went from 10 minutes to 4.5 on eight cores).
- Changed: CommonLibSSE-NG moves to v22.3.0. `IForEachScriptObjectFunctor::Visit` takes a second `bool` parameter, and a few overloaded engine calls (voice type, `hkpMotion::ApplyForce`, `BSMultiBoundShape::CheckBound`, face keyframe `Interpolate`) that reached the wrong function are fixed: rebuild a plugin that uses them. `sdk-install` keeps the previous version beside the new one. Community Shaders and xEdit are now followed by release (v2.0.8, 4.1.5f).
- Added: `forge maintain --apply` removes skill ledgers whose folder no longer exists.
- Changed: the skills no longer lower a stronger session's effort setting, no longer prescribe one visual style or a fixed number of screenshots, and dropped generic advice and references to tools that are not part of the pack.
- Fixed: Grok's server-count check read the profile folder from a different place than the rest of the installer.

## 6.19.6 (2026-12-18)

- Fixed: `Update-Forge.ps1` started from a shell whose working directory was inside the install folder failed at the swap with a raw `Cannot move item ... is in use` after the whole download. The updater now moves its own working directory to the folder's parent, and before any download proves the folder can be renamed (a rename there and back); when another process holds it, it stops in milliseconds with the cause (a shell or terminal inside the folder, plus any program running from it) and the fix (`cd` out, close it, rerun), with nothing changed. Covered by `tests/test_standalone_toolchain.py` (both cases fail on 6.19.5).
- Fixed: `Register-MCP.ps1` registered Forge machine-wide in `~/.claude.json` beside the bundle toolbox. Its toolbox check parsed the file with `ConvertFrom-Json`, which refuses keys that differ only in case, and `~/.claude.json` keeps one project entry per path spelling; the error read as "no toolbox". The check now reads `mcpServers` with a case-sensitive JSON reader on Windows PowerShell 5.1 and PowerShell 7, and when the toolbox serves Forge it also removes this install's own earlier user-scope `skyrim-forge` entry through the Claude CLI (an entry that starts any other Python is left alone).
- Fixed: `Install-HouseCarl.ps1` left a full copy of the previous server (`.housecarl-backup-*`) and plugin files (`.housecarl-plugin-backup-*`) inside the houseCARL folder on every update, which on Claude is the skills folder (`skills\housecarl`). Swaps still rename in place, then every backup moves to `%LOCALAPPDATA%\Skyrim-Forge\backups\housecarl` (copy and delete across volumes), abandoned stage folders go, and only the newest backup of each kind stays. Existing in-folder backups move out on the next run; `-CheckOnly` and `doctor` name any that remain.
- Changed: on Claude, houseCARL's plugin is the one owner of its skill names (`housecarl:spid-authoring` and the rest). A top-level copy whose `SKILL.md` Forge shipped before 6.15.0 is retired by `Install-Skyrim-Pack.ps1` even when files beside it were edited, into `.skyrim-forge-skill-work\retired-<name>-<guid>` beside the skills folder, which no prune touches. The shipped `SKILL.md` digests are in `integrations/skyrim-pack/former-skill-digests.json`. A copy Forge never shipped stays; `doctor` splits the two cases and names the fix for each.

## 6.19.5 (2026-12-18)

- Pins moved through their gates (watch rows 2026-12-18):
  - CommonLibSSE-NG v20.3.0 → v21.0.0 (`69dc31f`): a scaffolded probe plugin built end to end with `forge native-build` (546/546 steps, `COMMONLIB_PREBUILT OFF`), PE audit and `release-validate` PASS, exports `SKSEPlugin_Load`/`Query`/`Version`. The one breaking change is `BGSFootIkRaycastInterfaceDB::raycastData`, now a `BSTArray` (the class grows from 0x50 to 0x58); `Hazard` gains `kInit3DDone` and `kRemovalQueued`. The scaffold template uses neither; `cmake/CommonLibSSE.cmake`, the vcpkg dependency list and commonlib-shared `def5f6c` are unchanged. `sdk-install` keeps the v20.3.0 checkout beside the new one.
  - Community Shaders `57a360d`: `src/Feature.cpp` only adds `FindAnyFeatureByShortName`; the descriptor path (`Data\Shaders\Features\<ShortName>.ini`), the failed-load disable and the `ImageBasedLighting` short name are unchanged.
  - xEdit/BSArch `cf35f0b`: script-engine operator ranking, a long-chain overflow fix and new syntax errors for a bracket or `not` directly after a value; the bundled `SkyrimForgeCheckErrors.pas` and `SkyrimForgeReportRecords.pas` use none of the affected expressions, the command-line switches Forge passes are unchanged and `BSArch.dpr` did not change.

## 6.19.4 (2026-12-18)

- Changed: the `skyrim-memory` skill and its promotion protocol keep `MEMORY/CANDIDATES.md` for lessons that hold in one mod project only; anything that holds beyond it goes to the owner of the tool, forge or skill it is about through the bundle's `lesson.py drop <owner>` (`skyrim-forge` for the registry, pack and Forge), since owners read their lesson inbox and not a project's candidates file.
- Added: the `skyrim-animation-behaviors` skill describes editing `.hkx` clip annotations through serde-hkx `hkxc` 3.0.0: only edited clips go through its non-byte-identical round trip, untouched clips are copied, written clips are re-read and compared, and the `animmotion`/`animrotation` block stays last.
- Docs: `AGENTS.md` gains the learning loop (read and close `lesson-inbox/` on each lesson's merits; hand whatever the next agent should not rediscover to its owner). PLAN L5 records field decode for one record (`records-show --fields`).

## 6.19.3 (2026-12-18)

- Fixed: `forge facts` still said the records worker pins Mutagen.Bethesda.Skyrim 0.54.4 after the 0.55.0 move in 6.19.2. The `mutagen.version` fact (both copies of `SKYRIM-FACTS.json`) now names 0.55.0, re-read from a freshly built worker (`worker-status` reports 0.55.0.0). `tests/test_parity_v613.py` ties the fact to the version `packages.lock.json` resolves, so the next pin move fails the suite until the fact follows.
- Fixed: error-registry entry `FRAME-SPID-002` told agents to pin the SPID parser at the former commit `e5ef32b`; it now names `5baaaf4`, the commit `FRAMEWORK-SOURCE-LOCK.json` and the SPID authority notes were re-verified against in 6.19.2 (`verify_framework_truth.py` PASS).

## 6.19.2 (2026-12-17)

- Fixed (CI): `upstreams.json`, added after 6.19.1, made the development preflight report `STALE_VERSION` on `main`. It is now a shipped file (the bundle's update watch reads it from the install when there is no checkout), so the preflight rule, `MANIFEST.json` and the release archive agree: changing it after a tag is a product change that takes a version. Covered by `tests/test_cli_shim.py`.
- Pins moved through their gates (watch rows 2026-12-17):
  - CommonLibSSE-NG v20.1.0 → v20.3.0 (`97305fa`): a scaffolded probe plugin built end to end with `forge native-build` (546/546 steps, `COMMONLIB_PREBUILT OFF`, PE audit PASS, exports `SKSEPlugin_Load`/`Query`/`Version`). The release adds Hazard flags and `std::hash` for `BSFixedString`; `cmake/CommonLibSSE.cmake`, the vcpkg dependency list and commonlib-shared `def5f6c` are unchanged, so v20.1.0 projects build unchanged.
  - Mutagen 0.54.4 → 0.55.0: the records worker builds with the new lock file, and `records-show`/`records-find` read Skyrim.esm (IronSword, 1,178,543 records scanned). The 0.55 breaking changes touch Fallout 4/Starfield records and `VoiceContainer.IsDefault`, none of which the worker uses.
  - PyNifly V30.3.0 → V30.4.0: the release asset SHA-256 equals the GitHub digest and the pinned `NiflyDLL.dll` hash is the 30.4.0 one; `nif-blender roundtrip` of a Skyrim SE mesh through Blender 5.3.1 PASS.
  - SPID 7.3.1 parser contract re-verified at master `5baaaf4` (7.3.3): `Parser.h` and `LookupConfigs.*` differ only in the VR build macro. CDF `ebed02e`, Community Shaders `ee1dbcc`, xEdit/BSArch `8719957` and Synthesis `731994b` re-verified against the interfaces Forge uses (config folders and keys, command-line switches, script functions, pipeline command).
  - KID held at 4.x: 5.0 reads `*_KID.ini` only from `Data\KeywordItemDistributor`; the hold and what lifts it are in `upstreams.json` and PLAN K1. commonlib-shared, libxse CommonLibSSE and powerof3 CommonLibSSE are now declared manual (they move with the CommonLibSSE-NG pin or with a plugin rebuilt on that lineage, not per upstream commit).
- Fixed: `native-scaffold` projects trim the SDK vault, project and build folders from `__FILE__` (MSVC `/d1trimfile`), so a built DLL no longer carries the builder's user-profile path. Projects scaffolded earlier can add the same three options or be rescaffolded.
- Added: `release-validate` scans shipped DLL, EXE and PEX files for embedded build paths: a Windows user-profile path fails, any other absolute source path warns.
- Added: `nexus-audit` fails an SKSE plugin DLL that links CommonLib but is declared under a licence other than GPL-3.0-or-later (CommonLibSSE-NG, libxse and powerof3 CommonLibSSE are GPL-3.0-or-later), and warns for an SKSE DLL without the marker.
- Added: `lint` checks Papyrus `.psc` sources for `AddInventoryEventFilter`/`RemoveInventoryEventFilter` called with a reference, alias or quest (the compiler accepts it; the game refuses it at run time).
- Added: `fomod-check` warns when a key, token, secret or `config.ini` file the user is meant to fill is installed by default (required files, always-install, or a Required/Recommended plugin), because an update would overwrite the user's copy.
- Fixed: Claude received houseCARL's skills twice (houseCARL's own plugin as `housecarl:<name>` and Forge's top-level copies). `Install-Skyrim-Pack.ps1` now skips those copies for Claude and retires unedited ones it installed earlier; `doctor` warns about any skill present both ways.
- Skills: OStim compile-only headers and signature checks (`skyrim-sexlab-to-ostim-modernization`), Mantella Remake prompt-variable and decision-model traps (`mantella-config`), BodySlide-generated outfit formats and multi-shape seams (`skyrim-nif`), KID 5 config placement (`skyrim-frameworks-index`).

## 6.19.1 (2026-12-15)

- Fixed: `Setup-HouseCarl.ps1` (houseCARL skill) rewrote `uabs-setup-state.json` on every run because each run stamps a fresh `generated_utc`, so a caller comparing file hashes could never see the step as idempotent. It now builds the state in memory and writes only when a field other than `generated_utc` differs from the file (which then keeps its old stamp). A changed state is written in the encoding (BOM or not) and line endings the file already uses. Covered by `tests/test_windows_provider_bridge.py` (`test_housecarl_setup_state_is_written_only_when_it_changes`).

## 6.19.0 (2026-12-15)

- Changed (CLI contract): `doctor`, `capabilities` and an unfiltered `facts` answer bounded by default (about 4-6 KB instead of 29, 48 and 10 KB). `doctor` keeps `result`, `read_only_ready`, `failures` and per-group status and lists each warning with its fix; `capabilities` lists command names and capability levels; `--full` on each prints everything as before. The `forge_mcp.py` bridge passes `full` through. The typed MCP tools are unchanged.
- Changed (CLI contract): a usage error under `--json` is one envelope on stdout (stderr empty, exit 2) with `next`, the exact command to run next (`forge doctor --help` for an unknown option after `doctor`). Without `--json` it stays on stderr.
- Added: `doctor` reports installed-skill drift by content hash for every provider folder the skill installer recorded, and names ledgers whose folder no longer exists. Drift is a warning with the install command as its fix, never a failure.
- Fixed: the installed `forge.cmd`, the launchers, the MCP registrations, `INSTALLATION.json`, the companion doctor entry and the bridge start Python with `-P`, so a `skyrim_forge` folder in the caller's working directory (a source checkout) can no longer shadow the installed copy. `forge.cmd` and `Skyrim Forge.bat` no longer leave an empty `PYTHONPATH` entry when none was set (Python read it as the working directory, so a `sitecustomize.py` or `json.py` there still ran first), and the install-root scripts put their own root first the same way. Uninstall still recognises registrations written without `-P`.
- Fixed: `forge guide mcp` named 75 tools and a stale CLI-only list; it now reads the live tool table (114 tools; CLI-only: ck-run, deploy, gui, mcp, undeploy).
- Fixed: a successful skill sync now keeps only the newest backup per skill in each provider's `.skyrim-forge-skill-work`, and `forge maintain` finds the Antigravity (`~/.gemini/config`), Kimi Code and Hermes profile homes plus every home the installer's ledgers record.
- Fixed: the weekly `maintain` task runs `cmd.exe /d /v:off`, so a registry DelayedExpansion setting can no longer strip the `!` from an install path. A task registered by an earlier version reads as owned but unhealthy and is rewritten by the next `--schedule`.
- Faster: `Update-Forge.ps1` on an install that already has the latest release checks the install against its own manifest and returns in about 3 s instead of downloading and hashing the whole release (24 s); old backups and failed stages still age out on that path.
- Release tooling: `scripts/bump_version.py X.Y.Z` writes every product version mirror (`--check` lists them) and the validator reads the same list. The native helper has its own `NATIVE_VERSION` (`skyrim_forge/native_helper.py`), so a release that does not touch `writer/native-go` no longer rebuilds or commits the helpers. One `validate_repository.py --scope full --write-reports` pass is the gate; it runs the unit suite and the Go checks side by side, records seconds per check and prints a short summary (`--verbose`, or any failure, prints the whole report).
- Removed: `CHANGELOG.txt`, a byte-identical copy of this file that nothing read.
## 6.18.0 (2026-12-14)

- Lesson folds (2026-12-07 and 2026-12-14 inbox records). A stale houseCARL copy beside the pinned server is no longer invisible: `Install-HouseCarl.ps1 -CheckOnly` fails naming every older discoverable copy (the 1.9.0 install in the default folder advertises 45 tools the 2.2.x server renamed or removed), a normal install warns instead of deleting anything, and `doctor` gains a `housecarl` toolchain check that reports a stale copy as a warning with its path and fix. The bundle's `mod-skyrim` task route is pinned from this side too: the companion manifest test asserts the `skyrim-forge` CLI name, and `scripts/check_ecosystem.py` now verifies the bundle recipe still routes Skyrim work to Forge by that name.
- houseCARL pin 2.2.1 → 2.2.3 through its gate (release asset SHA-256 equals the GitHub digest, MCP handshake: same 30 tools, `housecarl_asset_status` gains the `project` parameter from 2.2.2). The pack installer now also installs houseCARL's new `texture-reference` skill (eight houseCARL skills in total); `housecarl-tools.json` regenerated from the 2.2.3 `tools/list`.
- CommonLibSSE-NG pin v17.0.0 → v20.1.0 (`ea5d53a`) through its gate: a scaffolded probe plugin built end to end with `forge native-build` (546/546 steps, PE audit PASS, template unchanged; upstream `vcpkg.json` changed only in `version-semver`, so the dependency list and vcpkg baseline did not move, and commonlib-shared stays `def5f6c` by SHA512). The v18–v20 breaking changes are documented in `docs/NATIVE-SOURCE-LOCK.md`; the v17.0.0 checkout is retained as `previous_pin` for projects still on it.
- Go pin 1.27.4 → 1.27.5 in both workflows and the CI docs; native helpers rebuilt twice byte-identical with the new toolchain.
- Presentation: the README's MCP tool count corrected to the shipped 114, and the Code of Conduct's scope section reworded in neutral terms (the hard lines are unchanged).

## 6.17.0 (2026-12-12)

- Typed MCP surface completed: 39 new tools (75 → 114) covering the former CLI-only set — native BSA (info/extract/pack), `forge_pex_info`, `forge_papyrus_check`, NIF info/refs/blender, `forge_data_validate`, `forge_check`, `forge_facts`, `forge_plan`, `forge_guide`, `forge_verify`, Nexus find/mod/changelog, tools lock/sync, SDK status/install, `forge_ck_info`, records worker (find/show/conflicts/index/index-find/overlap/validate/override/new), Spriggit export/build/roundtrip, audio encode/lip, voice-generate. Annotations and compact groups cover every tool exactly once. `gui`, `mcp`, `deploy`, `undeploy` and `ck-run` remain CLI-only by safety design (the lean bridge `run` tool still reaches them).
- Papyrus output fully reproducible: `normalize_pex` now parses Skyrim PEX completely (UESP/Caprica layout: object user-flags + auto-state, typed values, decoded instructions including variadic calls), byte-sorts the string table remapping every index — including inside instructions and variable defaults — and sorts order-free member lists (variables, properties with handlers, states and their functions, debug functions, user flags). Parameters, locals and instruction order are preserved. Files that do not parse completely (other games, unknown opcodes, truncated) fall back to header-only normalization. `papyrus-compile` records `pex_normalization` per script. Validated against the 12,219-file game corpus (12,203 parse completely; 16 truncated mod files fall back; sampled outputs semantic-equal and idempotent) and permuted synthetic fixtures converge byte-for-byte. Closes the last lesson-inbox item (PapyrusCompiler reproducibility).

## 6.16.5 (2026-12-12)

- Agent update: the master `skyrim-forge` skill now teaches the 6.16 agent surface it previously never mentioned — `--json` anywhere (compact form), `guide` topics and `verify [--quick]`, the two MCP doors (75-tool typed server and the 4-tool `forge_mcp.py` bridge with its `--check` handshake), `--read-root` for mirrored projects, and plan routing. Claims verified against the live CLI (guide topics are `workflow`/`mcp`/`errors`/`release`). No behaviour changes.

## 6.16.4 (2026-12-12)

- `forge --read-root DIR` (repeatable, before the command): grants read access under DIR for that one invocation only, for projects mirrored outside Forge's configured roots. Writes still require the workspace, nothing is persisted, and read refusals now teach the flag. Folded from the lesson inbox.
- PEX builds are reproducible and identity-free: `papyrus-compile` normalizes its output (compile/debug timestamps zeroed, source reduced to its file name, compiler user/machine blanked) and records the fields in the build manifest; `release-validate` fails any shipped PEX whose header still names its compiler. A batch compile that exits 0 but drops a mutually-referencing script now has a regression test (the per-script fallback already landed in 6.15.1). String-table/member ordering is still compiler-dependent — the one remainder of the reproducibility lesson, kept open in the inbox.
- Refusals name their accepted folders: maintenance removals list the Forge-owned bases (or the config-backup folder), LOOT targets list the configured profile files and MO2 root, the tool vault refusal names the folders it must avoid, and the nexus page/changelog writers raise a SafetyError with the workspace as accepted root instead of a bare FileExistsError.
- Skills folded from the inbox: dialogue-authoring warns that DIAL subtype numbers copied from Skyrim.esm are stale (off by six) and to take code/number pairs from CK-saved plugins or Mutagen enums; skyrim-nif documents the NiflySharp `GetShader()` untyped-trap and the `ShaderPropertyRef()`/`GetBlockById` route; skyrim-distr-kid-validation states SPID's four gates are ANDed with each other.
- Live config re-pinned: PyNifly 30.3.0's folder was removed; `tool-configure --read-root` pinned the PyNifly 30.4.0 DLL beside it (hash verified).
- `AGENTS.md` loop gained the `verify --quick` and bridge `--check` lines (the protected-file gate refused them last cycle; applied when the operator was present).

## 6.16.3 (2026-12-12)

- Fixed: the post-release evidence commit reddened CI's Development preflight. `scripts/preflight.py` counts files changed after a tag to decide STALE_VERSION, and its EVIDENCE set (STATE.md, PLAN.md, the reports) did not include the new `QUALITY.md`, so reassessing the quality record in the evidence commit read as a product change after v6.16.2. `QUALITY.md` is now evidence like STATE.md. No shipped behaviour changes; the 6.16.2 archives are unaffected.

## 6.16.2 (2026-12-12)

- Fixed: an update aborted when the shared-Python patch advance failed. `Update-SharedPython` ran the pymanager same-feature-line patch update through the fatal `Invoke-Checked`, so files held open by running apps (the normal case while an agent is updating Forge) rolled the whole update back to the previous version even though Forge runs fine on the current durable runtime. The patch update is now best-effort: it warns and continues, and `test_standalone_toolchain` pins the non-fatal behaviour with the injected-failure probe. Found by the 6.16.1 live-install update, which rolled back cleanly to 6.15.1; no install took a partial payload. The lesson-inbox report of this defect is folded and closed.

## 6.16.1 (2026-12-12)

- Fixed: the 6.16.0 archives omitted `forge_mcp.py`. The bridge was tracked and hashed in the manifest but missing from `PRODUCT_FILES` in `skyrim_forge/delivery.py`, so the release ZIP, wheel and sdist shipped without it while the repository tests stayed green (they exercise the working tree, not the shipped file set). It is now a product file and `test_cli_shim` pins that. Update installs straight to 6.16.1; no other 6.16.0 behaviour changed.

## 6.16.0 (2026-12-12)

- AI-first contract, the same shape the other finished forges shipped on 2026-12-11. Every command accepts `--json` anywhere in the line (`forge doctor --json`, `forge --json doctor`): output was always JSON, and `--json` now asks for the compact one-line form instead of rejecting the flag as an unknown argument (exit 2). The pretty form stays the default, so existing callers see no change.
- New lean MCP bridge at the install root, `forge_mcp.py`: four stdio tools (`skyrimforge_plan`, `skyrimforge_capabilities`, `skyrimforge_doctor`, `skyrimforge_run`), standard library only, nothing started automatically. `run` delegates to the CLI, so the commands that are CLI-only on the 75-tool surface (records worker, native BSA/PEX/NIF, Spriggit, voice, deploy, Creation Kit) are reachable over MCP without adding 43 tools of schema. `python forge_mcp.py --check` answers offline with the indexed command count.
- New `forge guide [workflow|mcp|errors|release]`: the cold-start loop, both MCP surfaces and how to register the bridge, exit codes and the `--json` form, and the release chain, as one small JSON answer.
- New `forge verify [--quick]`: the deterministic self-test plus doctor health in one verdict, ending with the flat `failures` list (check, cause) the repository validator uses. `--quick` runs the self-test only and names doctor under `skipped`.
- `forge plan` routes widened from 15 to 22: follower/companion/weapon/armor/spell/item builds, inspecting a file, FOMOD installers, SKSE native plugins, frame-time performance, load-order sorting and crash-log triage now route, as do bare `quest`, `texture` and `dialogue`. Before, "make a follower mod" and "inspect this plugin" matched no route and returned INCOMPLETE.
- `tests/test_agent_contract.py`: version, `--json` acceptance and compactness, plan routing, guide/verify, and the bridge stdio handshake (initialize, tools/list, wrong-prefix refusal, one real capabilities call) exercised as subprocesses.
- 118 commands. Native helpers rebuilt for 6.16.0 with the pinned Go 1.27.4; two builds byte-identical. No pin moved.

## 6.15.1 (2026-12-04)

- New `forge nexus-changelog <CHANGELOG file> [--mod-version x.y.z]`: the text for the Nexus "Add changelog" box. Nexus and Vortex draw a bullet for every line of that box, so a pasted wrapped changelog became a bullet per wrapped line plus bullets that only said "Fixed". The command gives one whole change per line with its group in front (`Fixed: ...`), no blank lines, bullet marks or heading lines; `skyrim-nexus-publishing` states the same rule. CLI only; 116 commands.
- `undeploy` no longer reports PASS while leaving files behind. A file changed since deploy (SPID re-saves every `_DISTR.ini` it loads) is listed in `skipped` with the reason and both hashes, the result is `PARTIAL` and the exit code 1. `--force-restore` puts the original back anyway. An original that was a hard link into a mod manager's staging folder is linked again when that copy is unchanged, otherwise restored by copy and reported as such. A missing backup is reported instead of stopping half way.
- `deploy` over a file the game changed keeps the first backup: before, a second deploy replaced the pointer to the original with a copy of Forge's own changed file, so undeploy restored the wrong one.
- `fomod-validate` no longer calls two conditional installs a collision when they cannot both fire: patterns that need different values of one flag, or a flag only settable by different options of one pick-one group. Anything it cannot prove exclusive is still reported. A base file under such a pair is a warning, not an error.
- `Install-Skyrim-Pack.ps1 -ReplaceEdited` replaces a skill of a name Forge ships even when the copy was edited or came from another installer; the replaced copy is kept as a backup. Without the switch such copies are still left alone, and the warning now says they may be out of date.
- `papyrus-compile` is fast again: 127.6 s to 5.1 s for four scripts against the game's two source folders (24,619 files), same PEX output. It hashed every import source before compiling and started the compiler once per script; it now hashes only names that more than one import folder provides and compiles the requested set in one compiler start (`compiler_starts` in the manifest), falling back to one start per script when the batch fails so the error names its script.
- `plugin-build` writes plugins every runtime loads: HEDR 1.70 with local FormIDs from 0x800. Before, a light plugin got IDs from 0x001 with HEDR 1.71, which needs game 1.6.1130+ or Backported Extended ESL Support. `"form_id_layout": "compact"` in the plan keeps the old layout for light plugins.
- SPID lint flags a filter field with several `A+B` terms: SPID requires every member of all of them at once, so `ActorTypeNPC+NordRace,ActorTypeNPC+ImperialRace` never matches. Two different races is an error, anything else a warning; both linters carry the rule.
- `skyrim-papyrus-modding`: player-alias `OnItemAdded`/`OnHit` must be state-gated and filtered, and an animation event name is checked against the behaviour files before it ships.
- `skyrim-distribution-pipeline`: an optional exclusion (followers, creatures) is one keyword `_DISTR.ini` plus a negative filter on every row, not a second copy of every file behind FOMOD steps.

## 6.15.0 (2026-12-03)

- Errors explain themselves. A missing file used to print only its path; a refused path named no folder it would accept; an unknown command printed all 115 names. Failures now say what was wrong and carry `usage`, a working `example`, `accepted_roots` for a refused path, `did_you_mean` for a typo and a `fix` where one exists. The JSON stays on stderr with the same `result`, `error`, `message` and `exit` keys.
- `forge --help` lists every command with one line; `forge <command> --help` ends with an example. `capabilities` adds `command_help`. A test parses every example with the real parser, so none can go stale.
- `doctor` adds `groups` (`payload`, `toolchain`, `game`) and a `failures` list, each entry with its fix. `result` is computed as before.
- Faster start: `version`, `--help` and usage errors no longer load the whole service (import 218 ms to 78 ms); `doctor` 1,062 ms to 681 ms by reading SDK checkouts without extra `git` calls. `scripts/measure_startup.py` prints the numbers.
- Three wrong exit codes: a missing Papyrus flags file, a Nexus target without `--publication-plan` and an unknown schedule action exited 3 ("Forge bug"); they are named failures (2).
- `Uninstall-Forge.ps1` and `Uninstall Forge.bat`: a dry run by default; `-Apply` removes only what the installers own (files that still match the manifest, Forge's MCP entries, ledgered skills, `SKYRIM_FORGE_ROOT`, the Forge maintenance task) and keeps workspaces, configuration, the tool vault, houseCARL and anything edited. `-Purge` widens it.
- Installers work from a shell started by a packaged desktop app (Claude, Codex): a new top-level AppData folder is created outside the package container instead of landing in a per-app cache, and a copy that would hide the real folder stops the run with one line.
- Dependabot pull requests can pass: `MANIFEST.json` and the SBOM no longer hash `.github/`. Every workflow bump failed the manifest check before (10 of 11 such pull requests were closed unmerged). `actions/setup-go` 7.1.0.
- houseCARL pin 2.2.0 to 2.2.1 (`houseCARL-2.2.1.zip`, SHA-256 `9f5cb81a...`). Forge's own skills call the 2.2.1 tools by their current names and parameters; `integrations/skyrim-pack/housecarl-tools.json` records the tool surface and a test fails when a skill names a tool that is not in it.
- The pack no longer ships copies of houseCARL's skills (`kid-authoring`, `spid-authoring`, `skypatcher-authoring`, `papyrus-reference`, `mutagen-reference`, `skse-plugin-authoring`, and `oar-authoring`, which is houseCARL's `open-animation-replacer`). The copies had fallen behind the server they describe (retired tool names, SkyPatcher 6.4.1 syntax, missing KID/SPID/Papyrus corrections). `Install-Skyrim-Pack.ps1` now installs those skills from the installed houseCARL release into every selected provider, and `Install-HouseCarl.ps1` refreshes them when the pin moves, so skills and server cannot drift. An unedited old copy is replaced, or moved to a backup when houseCARL is not installed; an edited one is kept. The router names the fallback Forge skills for a machine without houseCARL. Forge's two pinned parser notes for KID and SPID moved to `skyrim-distr-kid-validation`; two legacy validators that contradicted them are gone. The source ZIP is about 5 MB smaller. (Issue 32)
- `skyrim-tool-router` carries the pack's standing rules (read-only folders, verify before write, light-plugin HEDR ranges, MCM Helper, structural checks are not runtime proof, the document set, the adult-content line): hosts stopped copying them into an always-on instruction file.
- `skyrim-forge` skill is 8.6 KB instead of 13.7 KB: it routes, and the venv repair, release chain and Nexus sequence load from `references/` when needed. `skyrim-versioned-workspace`: new mods are one Git tree with a tag per release; snapshot projects keep the active and the previous folder.
- The repository validator ends with a `failures` list (check, file, cause) and repeats it on stderr when it fails, naming each failing unit test.
- `reuse` keeps one `config.toml.before-reverse.bak` instead of a new timestamped backup on every install; `forge maintain` lists the old ones for removal and keeps the newest.
- Removed: five unread schema copies in the package root, `PUBLISH-TO-GITHUB.md` (a 5.0.0 hand procedure) and `AUDIT.md` (an October snapshot). `RELEASING.md` matches the release workflow. `uabs-companion.json` describes the forge to the bundle.

## 6.14.0 (2026-12-01)

- CommonLibSSE-NG pin moves from v14.1.0 to v17.0.0 (`0048f73`). Scaffolds list upstream's v17 dependencies (directxmath, directxtk, rapidcsv, spdlog without default features plus `wchar`, xbyak; fmt, nlohmann-json, simpleini and toml11 are gone), build REX from libxse/commonlib-shared through upstream's SHA512-pinned fetch, and set `COMMONLIB_PREBUILT OFF` so a build never links a downloaded library. A scaffolded plugin built end to end with `forge native-build` (MSVC 19.52, 546/546 steps); the DLL passes the PE audit and exports the three SKSE entry points. The template needed no source change. `docs/NATIVE-SOURCE-LOCK.md` lists the v15-v17 breaking changes plugin code meets; `previous_pin` in the lock keeps the v14.1.0 route.
- `sdk-install` no longer leaves a vault stuck after a lock bump: a clean checkout of an earlier pin is renamed to `<id>.pin-<12 hex>` (kept, never deleted) and the new pin is fetched. A checkout with edits is still refused.
- houseCARL pin moves from 2.1.2 to 2.2.0 (`houseCARL-2.2.0.zip`, SHA-256 `677c0c2e...`). `Install-HouseCarl.ps1` now also installs the plugin files beside `server\` (skills, `.claude-plugin`, `.mcp.json`, docs) with a backup; before, a 2.2.0 server ran under 2.1.x skills that call `housecarl_skypatcher_layer`, which 2.2.0 refuses. `-CheckOnly` fails when those files are older than the server. Pack skills use the 2.2 names (`housecarl_layer`, `provider=`).
- Go 1.27.3 -> 1.27.4: both native helpers rebuilt with the pinned toolchain; two builds are byte-identical.
- SKSE skill notes: `REX::TSingleton` / `REX::TEnumSet` (the old names are deprecated in v17) and the v17 dependency rules.

## 6.13.1 (2026-11-25)

- `champollion-decompile` works with Champollion 1.0.1. Forge always passed `-d`, which 1.0.1 rejects ("unrecognised option '-d'"), so every decompile with that build failed. Forge now reads the configured build's own `--help` and passes `-d` (debug and compiler-generated functions) and `-r` only when the build lists them, so the pinned 1.3.2 behaves as before. `--recursive` on a build without it is a named error instead of a failed run. Checked against the real 1.0.1 binary and an installed `actor.pex`.
- The pack's `audit_plugin_headers.py --master-root` no longer fails every HEDR 1.70 plugin that masters the AE `Skyrim.esm` (HEDR 1.71). HEDR 1.71 only widens a light module's local IDs, so a full 1.71 master imposes nothing; a 1.70 dependent now fails only when it overrides the 0x001-0x7FF range of a 1.71 light master, and gets a warning for other references into that range. Master lookup tries the direct path before searching a folder recursively. The fixture script covers the chain cases and now runs in the unit suite.
- `skyrim-ship-gate` states the same HEDR chain rule; `docs/ASSET-GENERATION.md` names the real `nif-info`/`nif-refs` commands.
- README rebuilt around real terminal output (`docs/presentation/`), with a cover image and a short tour. Removed `assets/hero.svg`, which still described this repository as a frozen, unsupported 6.0.0 mirror.

## 6.13.0 (2026-11-15)

Parity with Fallout 4 Forge 0.1.1, adapted to Skyrim SE/AE and to Forge's workspace and approval rules.

- Records worker: `worker-build` publishes a Forge-owned .NET worker (Mutagen.Bethesda.Skyrim 0.54.4, the version houseCARL 2.1.1 ships). `records-find`, `records-show`, `records-override`, `records-new`, `records-conflicts`, `records-overlap`, `records-validate` and `records-index` work over an MO2 profile or plugins.txt. `records-new QUST --script X --start-enabled` makes a smoke-test quest without the Creation Kit. Writes go only to a workspace plugin, through a temporary folder that keeps the real file name.
- Spriggit: `spriggit-export`, `spriggit-build`, `spriggit-roundtrip` with the pinned Spriggit 0.41.0 and Spriggit.Yaml.Skyrim; the round trip compares every record with Forge's own parser.
- Native BSA: `bsa-info`, `bsa-extract`, `bsa-pack` read and write BSA 104/105 with zlib or LZ4 frames using only the standard library. Re-serializing an archive reproduces its bytes, including archives that store data out of record order or share data between records.
- Papyrus: `pex-info` reads compiled scripts (Skyrim PEX is big-endian). `papyrus-check` compiles into a temporary folder with the official compiler or Caprica (`-g skyrim`) and returns one diagnostics format; columns are 1-based for both (the official compiler counts from 0). `papyrus-compile` keeps the official compiler.
- NIF: `nif-info` and `nif-refs` read the header, block table and texture sets per nif.xml and resolve textures against folders and archive name tables; `nif-blender` imports or exports through PyNifly in headless Blender without installing the add-on.
- Voice: `audio-encode` (xwmaencode), `audio-lip` (LipGenerator) and `voice-generate` (WAV -> XWM + LIP -> FUZ in one command) use the Creation Kit's own tools.
- `deploy` / `undeploy`: dry run unless `--approve`; a receipt lists every file written with its SHA-256; a file the receipt does not own is replaced only with `--force` and a backup; undeploy removes exactly what the receipt lists and leaves changed files alone. CLI only.
- Creation Kit: `ck-info` reads the switch list from CreationKit.exe; `ck-run` prints the argv until `--approve`, then records every file the CK changed. CLI only.
- `check <mod folder>` runs every applicable validator and reports the evidence tiers static, compiled, packaged and runtime; runtime is always NOT RUN.
- `facts` and `plan`: tiered facts (installed, primary, secondary, unverified) with a source and the command that re-reads each; only installed and primary facts are enforced. 31 verified Nexus page IDs. `plan "<goal>"` returns the command route, and a test checks every routed command exists.
- `nexus-mod` and `nexus-find` use the public Nexus GraphQL v2 API without a key.
- `tools-sync` and `tools-lock-status`: `references/TOOLS-LOCK.json` pins Spriggit, Caprica, Champollion and PyNifly by asset and file SHA-256. An identical copy already on the machine is used in place; a second sync downloads nothing; a tool you configured yourself is kept.
- `data-validate`: BodySlide slider presets and groups, INI files; keys before a section and type-prefix mismatches are warnings. BOS lint warns on FormIDs longer than a local ID.
- CLI contract: usage errors are JSON with exit 2; exit codes are 0 ok, 1 findings, 2 named failure, 3 unexpected exception (findings used to exit 2). `capabilities` lists every command from the parser. Each run appends one line to `~/.skyrim-forge/logs/invocations.jsonl` (override with `SKYRIM_FORGE_INVOCATION_LOG`).
- A hygiene test rejects personal machine paths in tracked files; one old STATE entry was cleaned.
- Not adopted: a deterministic package step, because `release-build` already writes fixed timestamps in sorted order and a test builds twice and compares.

## 6.12.6 (2026-11-14)

- The Skyrim pack no longer restates a content policy. Five lines added exclusions beyond the host's rule ("age-ambiguous" characters, "real-person" content, "stop and refuse") in the pack instructions, `fictional-adult-modding`, the `skyrim-memory` lessons, `skyrim-papyrus-modding` and `skyrim-sexlab-to-ostim-modernization`. The pack instructions are copied into each provider's instruction file, so that wording contradicted the host's own rule there. Content limits now come from the host's instructions. The Anim Object Swapper note beside the engine's `C` (child) trait stays: it names a flag the game sets and matches the host's rule.
- `tests/test_pack_content_policy.py` fails if any pack text file restates one of those rules.

## 6.12.5 (2026-11-13)

- Test isolation: the Antigravity and Kimi provider-bridge tests now point `LOCALAPPDATA` at their temporary tree. The Antigravity test used to write a real ownership ledger (and its lock file) into the user's `%LOCALAPPDATA%\Skyrim-Forge\managed-skills` on every run, one per temporary folder; 218 had accumulated on one machine. No product behaviour changed.

## 6.12.4 (2026-11-12)

- Fixed the launchers for an install folder whose name contains `!` (for example `!Skyrim`). With delayed expansion enabled in the calling shell, `Skyrim Forge.bat` reported "Forge is not installed", `Skyrim Forge MCP.bat` did not start the server and `START-HERE.bat` validated a path that does not exist. All eight batch launchers now pin delayed expansion off.
- The two `cmd.exe` calls Forge makes itself (the Visual C++ environment import and the vcpkg bootstrap) pass `/v:off` for the same reason.
- `forge maintain` now lists extra read roots that no longer exist as `stale_read_roots`. A check changes nothing; `--fix-roots --approve` removes them and keeps a config backup. A project folder that moved is no longer looked for in its old place without anyone being told.
- Corrected the two command examples in `AGENTS.md` that had lost their `.\f` to an escape sequence.
- Added regression tests: every batch launcher is checked for the pin, and `forge.cmd`, `Skyrim Forge.bat` and `Skyrim Forge MCP.bat` are run from a folder named with `!`, a space, parentheses and a non-ASCII letter with delayed expansion both off and on.
## 6.12.3 (2026-11-07)

- Fixed unrelated artifacts establishing a verified quality PASS. A receipt now needs a known verifier that supports the selected dimension and scope, a report `subject`, a same-subject receipt and artifact, a hash-matching artifact, and an artifact with the `skyrim-forge-quality-evidence/1` schema whose tool/dimension/subject/scope/result all agree.
- General reports such as `VALIDATION.json`, bare `{"result":"PASS"}` files, unknown verifiers, reused dimension results and scope mismatches now return a non-PASS verdict. Self-reported strings still work but remain `REVIEW_REQUIRED`.
- Added regression tests for repository-report reuse, bare result JSON, dimension reuse, subject mismatch, scope mismatch, and legitimate supported verification.
## 6.12.2 (2026-11-07)

- Closed the forged-receipt gap: `forge-tool` evidence now requires a known Forge verifier identity, an explicit dimension binding, a hash-matching JSON artifact, and an artifact whose own result is PASS. Unknown verifiers and non-JSON artifacts (including the reproduced README receipt) cannot pass; malformed receipts become FAIL with a specific note.
- Fixed benchmark compatibility: different PIDs across before/after sessions are accepted when the executable and other scenario fields match. PID remains provenance only.
- Fixed PresentMon mixed-PID contamination: a filtered executable with multiple PIDs is rejected unless a specific PID is selected; explicit PID selection imports only that process.
- Updated quality and performance documentation and the Forge skill with the distinction between artifact integrity, known verifier execution, self-reports, frame-time comparison and real runtime validation.
## 6.12.1 (2026-11-07)

- Fixed the quality gate's false PASS: bare strings are now self-reports and return `REVIEW_REQUIRED`; an authoritative `PASS` requires a `forge-tool` receipt whose artifact exists and whose SHA-256 matches. `NOT_APPLICABLE` is limited to optional dimensions with a specific reason, and additive all-waived reports cannot pass.
- Fixed performance comparisons across different measurements: reports now require an explicit metric (`msBetweenPresents`, `msBetweenDisplayChange` or `MsGPUActive`), reject mixed metrics/processes, and label every comparison `FRAME_TIME_COMPARISON_ONLY`. PresentMon ingestion requires an explicit metric and performs process/process-ID filtering instead of silently mixing rows.
- Fixed architecture exclusions and composites: `avoid`/`without`/`do not use` now remove a route before scoring, contradictions return `NEEDS_INPUT`, and complementary routes (for example Papyrus plus MCM) are reported. Unknown edition/modifies-existing caps confidence.
- Fixed Papyrus block comments: `;/ ... /;` is blanked with line preservation, and unterminated comments/strings get explicit lexical errors.
- Updated the SKSE knowledge entry to the locally observed 1.6.1170 build instead of a permanent "current 1.6.x" claim, and updated the user/agent docs with the new evidence and metric rules.
## 6.12.0 (2026-11-07)

- Added `architect-recommend` / `forge_architect_recommend`: ranks a small set of known implementation routes from a plain-English description and explicit constraints, with complexity, runtime/save risk, required checks, alternatives and open questions. Ambiguous requests return `NEEDS_INPUT`; it never claims a framework is installed.
- Added a curated, provenance-aware Skyrim source/API registry (`references/SKYRIM-KNOWLEDGE.json`, `knowledge-status`, `knowledge-lookup`). Local probes report `DETECTED` or `MISSING`; they are not presented as verified versions, API signatures or runtime compatibility.
- Added the applicability-aware quality gate (`quality-plan`, `quality-audit`) for framework, plugin, Papyrus, native, texture, mesh, animation, LOD, audio and packaging work. `PASS` requires evidence; missing runtime proof stays `UNVERIFIED`; there is no single quality score.
- Added deterministic frame-time evidence comparison (`perf-compare`) and PresentMon CSV ingestion (`perf-ingest`). Scenarios must match; fewer than 120 frames is `INSUFFICIENT`; the report gives mean/median/p95/p99 and slow-frame ratios, not FPS or visual-quality claims.
- Papyrus heuristics now ignore comments and string literals, so commented `RegisterForUpdate` calls and example strings no longer become findings. ScriptName/Event/Function discovery uses the same lexical view.
- New schemas, capability registry entries, self-tests, CLI/MCP routes (75 tools), fixtures and [docs/MOD-INTELLIGENCE.md](docs/MOD-INTELLIGENCE.md). No third-party binaries or runtime claims were added.
## 6.11.7 (2026-11-06)

- Fixed `skse-inspect-pe` export parsing. The PE export directory was decoded with a short field layout, so a real MSVC-built SKSE plugin lost its export names and reported bogus RVAs: a valid DLL with `SKSEPlugin_Load`, `SKSEPlugin_Query` and `SKSEPlugin_Version` was marked FAIL. The parser now reads the complete `IMAGE_EXPORT_DIRECTORY`, uses `NumberOfNames`, bounds name ordinals against `NumberOfFunctions`, and the fixture matches the real layout. Verified against a freshly built CommonLibSSE-NG v14.1.0 plugin: all three exports found, `skse-inspect-pe` PASS, `native-binary-audit` PASS.
## 6.11.6 (2026-11-06)

- Release evidence is deterministic. `VALIDATION.json` and `BUILD-RECEIPT.json` now keep only stable category results, test/failure/skip counts and content hashes; raw unittest/Go/MCP transcripts, elapsed times, temp paths and runner details stay in CI logs. That makes an interrupted release reproducible from its original tag.
- `--scope full` now requires every category to report `PASS`. A missing Go toolchain (`NOT-RUN`), a missing `jsonschema` or any other absent check is a release-gate failure, while `--scope python` still works without Go.
- Full validation includes an `sbom` gate that validates the generated SPDX document against the vendored official schema; a missing validator can no longer turn into a skipped test and a green release.
- Both release tag lookups capture `git ls-remote` separately and abort on a non-zero exit, so a network/auth failure can never be read as "tag absent" or trigger tag creation.
- The release workflow runs `scripts/preflight.py --release` before publication: clean tree, consistent version mirrors and a taggable state (or exact-tag recovery) are required.
- The Windows skill-ledger replace retries a transient file lock instead of failing the provider installation.
- The bundle handoff now lives in `docs/BUNDLE-HANDOFF-SPDX-JSONSCHEMA.md`; Skyrim Forge does not edit the bundle.
## 6.11.5 (2026-11-06)

- Vendored the official SPDX 2.3 JSON schema (`references/spdx-2.3.schema.json`, CC-BY-3.0, provenance recorded) and declared `jsonschema>=4.18` as the `test` extra. CI installs it in the Python matrix, repository gate and Windows jobs; `tests/test_sbom.py` validates the generated SBOM against the schema, fails in CI when the library is missing and skips locally with an install hint.
- The SBOM now models the schema as its own CC-BY-3.0 package instead of mislabelling it MIT.
- Handoff for the bundle (`docs/BUNDLE-HANDOFF-SPDX-JSONSCHEMA.md`) recommends `jsonschema` as general shared tooling; Skyrim Forge does not edit the bundle and the SPDX schema stays with Forge.
## 6.11.4 (2026-11-06)

- `scripts/preflight.py` now separates release states instead of treating every tag as a conflict: UNRELEASED, TAGGED, POST_RELEASE, STALE_VERSION and FOREIGN_TAG. A docs/evidence commit after a release passes; product code changed after the tag without a bump fails. `--release` adds a clean-tree and taggable-state requirement.
- Preflight compares the complete canonical file set and hashes with `MANIFEST.json`, so a new tracked file can no longer escape the check. CI runs the development preflight with full history.
- Freshness reports the real vcpkg registry baseline (`00c5775…`) plus the separate SDK checkout ref/commit, and derives the MCP pin from `MODERN_PROTOCOL`. A malformed baseline is `UNKNOWN`, never `PINNED_COMMIT`.
- The GitHub token is attached only to HTTPS `api.github.com` on port 443, and redirects are refused when the origin changes; the token is never forwarded to another host.
- Scheduled-task ownership requires the Forge registration marker and the canonical action. Historical unmarked `python.exe`/`cmd.exe` tasks are reported as legacy candidates but are never owned, replaced or deleted.
- Release publication is decided by `scripts/release_decision.py`: a tag at the validated SHA resumes missing assets even after `main` advanced; an untagged commit must still be current `main`; a tag at another commit is never rebuilt.
- The SPDX SBOM now models the real mixed licence: original code is MIT, the houseCARL-derived skill directories are GPL-3.0-only, every file is CONTAINS-linked to its package, the namespace is commit-specific and the creation date comes from the commit or `SOURCE_DATE_EPOCH`.
- FOMOD coverage lists each group's type, whether it was enumerated and which choices were visited; `exhaustive` is true only for a fully enumerated exact/at-most sweep. `SelectAtLeastOne`, `SelectAny` and `SelectAll` remain explicitly uncovered and the run stays `PARTIAL`.
- Native numeric versions accept ASCII digits only and reject components above the SDK's uint16 range.
- `AGENTS.md` is now part of the runtime package, so the README link resolves in a release; packaging tests check every local README link.
## 6.11.3 (2026-11-06)

- FOMOD all-branches no longer reports PASS with zero passing branches. A failed simulation is only `INFEASIBLE` when every group type was enumerated; an uncovered type or an empty pass set yields `PARTIAL`, and the CLI exits non-zero for it. Added regressions for `SelectAtLeastOne`, mixed covered/uncovered plans and zero-pass sweeps.
- Native scaffold matches the pinned CommonLibSSE-NG helper, which writes NAME/AUTHOR/EMAIL into generated C++ as raw text: quotes and backslashes are now rejected before CMake, `project(VERSION)` and `add_commonlibsse_plugin(VERSION)` both receive numeric versions, `struct_dependent` must be a JSON boolean, and SDK version fields must be numeric with at most 16 runtimes.
- Documentation was carrying 16 literal form-feed bytes where a path escape (`<U+000C>`) was misread (`.<U+000C>orge`). Repaired in README, MAINTENANCE, CHANGELOG (both), STATE; the validator and `preflight.py` now reject unexpected control characters in tracked text.
- Release workflow resumes a partial release when the tag already points at the same SHA, and refuses to reuse a published tag from a different commit instead of silently skipping publication.
- Scheduled-task ownership now requires the canonical task path, exactly one action, `cmd.exe` with the exact canonical check-only arguments, and the registration marker. A same-name task running another executable or merely mentioning the command is not owned, replaced or deleted.
- Maintenance provider roots ignore a relative or unset `LOCALAPPDATA`, and an explicit empty provider list means "none" instead of "all defaults".
- MCP: `forge_maintain` is destructive and non-idempotent; writer tools no longer advertise idempotence.
- FOMOD paths reject duplicate separators, `.` segments and trailing separators instead of normalising them silently.
- Freshness report: statuses are CURRENT, DRIFT, PINNED_COMMIT, NOT_CHECKED, ERROR and MALFORMED. vcpkg is reported as a pinned baseline commit, and the MCP revision is NOT_CHECKED unless a real upstream is consulted.
- Added `scripts/preflight.py` (fast version/control/manifest/critical-test gate) and `AGENTS.md` runbook.
## 6.11.2 (2026-11-06)

- FOMOD sandbox: simulation errors now reach the branch and cannot produce a PASS. An unknown selection, a NotUsable plugin or a broken group count fails the receipt and the CLI exit status; all-branches marks impossible combinations `INFEASIBLE` instead of a failed install. The zero-selection branch is encoded as an explicit empty array, so `SelectAtMostOne` really tests Red, Blue and none instead of Red, Blue and Red. `selections` plus `all_branches=True` is rejected, and the branch cap is checked before any sandbox directory exists.
- Native scaffold: metadata is escaped per language (`_cpp_string`, `_cmake_string`) instead of interpolated raw, so a display name like `MyMod"); static_assert(false, "INJECTED` stays inside its literal. CMake `project(VERSION)` now uses numeric components, so `1.2.3-beta.1` generates a valid project while the plugin still reports the full SemVer.
- Scheduled task: inspected through `Get-ScheduledTask` objects and a registration marker, not localized `schtasks` text. Status reports exists/owned/healthy/reason; Forge refuses to replace or delete a task it cannot prove it owns, recognizes the legacy python action for migration, and the task stays check-only. Verified by creating, running, logging and removing a real task with spaces in its path, and by refusing a spoofed same-name task.
- Compact MCP surface: group annotations now take the riskiest member, so `skyrim_forge_execute` is destructive and non-idempotent and `release` is no longer advertised as idempotent.
- FOMOD paths: every component is checked against Windows rules — ADS colons, `< > " | ? *`, control characters, reserved device names (`CON`, `LPT9`), trailing dots or spaces — for sources and destinations, and surrounding whitespace is rejected rather than silently stripped.
- Docs: PowerShell examples use `.\forge`, installation text distinguishes the archive version from the stable install path, and `scripts/check_freshness.py` reports pinned vs upstream versions without ever writing a pin. CommonLibSSE-NG stays at v14.1.0; v15.7.1 is recorded as an untested upgrade candidate, not adopted.
## 6.11.1 (2026-11-06)

- houseCARL install fixed: v6.11.0 downloaded houseCARL 2.1.2 but verified the 2.1.1 digest, so every install failed the checksum. The digest, URL, `PACK.json` and the new `integrations/skyrim-pack/housecarl-pin.json` now agree. A unit test fails when any of them disagree, and `FORGE_HOUSECARL_ONLINE=1` downloads the official asset and checks its SHA-256 (verified here against `4e69494c…`).
- Scheduled maintenance actually executes. Task Scheduler runs `/TR` through `CreateProcess`, not a shell, so the previous `>>` redirection was passed as arguments and no report appeared. The task now calls `forge.cmd` through `cmd /c`, writes the log and reports success; verified by creating, running and removing the task locally, parsing its report. Forge refuses to overwrite or delete a task it cannot prove it owns.
- FOMOD coverage accounting: with `all_branches=False`, every present group type is now listed as unexercised. The old report could name neither tested nor uncovered groups.
- Docs: `CI.md` says Go 1.27.3; the `--fix-roots` example includes `--approve`; the weekly section no longer suggests an auto-applying task; houseCARL's install pin (2.1.2) is distinguished from the bundled skill snapshot (2.1.1).
## 6.11.0 (2026-11-06)

- Path confinement: `require_within` now rejects dangling symlinks and Windows junctions. The old `exists() and is_symlink()` test skipped a link whose target was already gone (`exists()` follows the target), so a write path through it passed. Regression tests cover junction parents, dangling links and plain paths.
- `forge maintain --fix-roots` now requires `--approve`; it previously wrote `config.toml` from an unapproved read-only call. Candidates must contain `Skyrim.esm`, and two matching Steam libraries are reported as `AMBIGUOUS` with the candidates listed instead of silently taking the first. Tests assert the config is byte-unchanged on refusal.
- FOMOD sandbox runs get a unique directory (timestamp plus random suffix, exclusive `mkdir`) and a receipt inside that directory; two runs in one second no longer share files. The file/byte budget is preflighted before any copy and still enforced mid-copy. `--all-branches` now names the group types it does not enumerate (`SelectAny`, `SelectAtLeastOne`, `SelectAll`) in the receipt instead of implying exhaustive coverage.
- Native helper: `atomicCopy` creates a unique temp file and publishes with a hard link. It no longer deletes a pre-existing `<target>.forge.tmp`, and the no-overwrite contract holds when two writers race. The Go self-test checks both.
- Installer contract: `forge.cmd` ships beside the install so `forge doctor` runs without PATH edits or venv activation; the README/INSTALLATION text now states that the extracted folder is the install root and updates happen in place, instead of claiming a versionless default the standalone installer never used.
- Licensing: README distinguishes MIT Forge code from the GPL-3.0 houseCARL-derived skills and their notices.
- Toolchain: CI and release workflows pin Go 1.27.3 (1.23.2 is unsupported) and both native helpers were rebuilt; houseCARL installer pin moved to 2.1.2 after confirming the upstream asset name. CommonLibSSE-NG stays at v14.1.0: v15.7.0 is a new API line and no representative native build was possible here, so the upgrade is recorded as deferred rather than claimed.
- Optional weekly upkeep: `forge maintain --schedule --approve` registers a check-only Windows task (`SkyrimForge-Maintain`) that never applies changes; `--schedule-status` and `--unschedule --approve` manage it. Nothing is registered by default.
## 6.10.0 (2026-11-04)

- `forge maintain`: one command that reports or removes Forge-owned leftovers (spill files and sandbox runs older than a week, provider skill backups beyond the newest two), flags configured roots that moved and names the discovered replacement, and runs the self-test. Dry-run by default; `--apply --approve` deletes and `--fix-roots` writes a discovered path with a `config.toml` backup. MCP exposes it as `forge_maintain`.
- README rewritten around the task instead of feature history: one install table, one capability table, one safety list, one docs index; duplicated Nexus, FOMOD and evidence sections removed in favour of their guides. Added `docs/MAINTENANCE.md`.
## 6.9.1 (2026-11-04)

- `skyrim-memory` gains the settled-results ledgers that lived in the Ultimate AI Starter Bundle's `project-intel` cards: `references/SETTLED-RESULTS.md` (crash triage, FOMOD/Vortex, FormID, headpart and conflict results) and `references/RELEASE-RESULTS.md` (Nexus pages, permissions, releases). The skill's start list reads them after `GLOBAL-LESSONS.md`.
- `docs/prompts/` holds the four Skyrim prompt packs and `docs/WHICH-AI-SHOULD-I-USE.md` the assistant/task guide, also moved from the bundle so Skyrim knowledge has one owner.

## 6.9.0 (2026-11-03)

- `discover-tools` walks each search root once for every executable name instead of once per name: about 68 s to 10 s on a real machine, same choices (PATH first, root order, name order, shallowest path). It now prefers the Creation Kit's own `PapyrusCompiler.exe` and `CreationKit.exe` beside the game over copies elsewhere.
- Tool catalog: `papyrus_compiler_fast` (russo-2025 open-source V compiler, MIT, worker contract, never auto-discovered because `papyrus.exe` is a generic name), `pca_se` (Papyrus Compiler App SE GUI, human gate) and `hkxcmd` (Havok CLI from Cathedral Assets Optimizer, worker contract). `docs/LOCAL-TOOL-COVERAGE.md` adds an observed inventory of every folder in a real Skyrim tools root, the grass-cache and output-rerun workflows, and the tool settings files.
- `mutagen-reference` now carries the schema houseCARL 2.1.1 ships (Mutagen 0.54.4) instead of 0.53.1; the compact pack description is kept.
- The houseCARL skill, its setup guide and `Setup-HouseCarl.ps1` require only the x64 .NET 10 runtime (houseCARL 2.1+); the stale .NET 9 / ASP.NET Core 9 instructions and the false "OK" for a .NET 9 machine are gone. Exit 4 now means .NET 10 is missing.
- `NOTICE.md` states that eight pack skills derive from houseCARL's GPL-3.0-only skills and stay under that licence.
- README and the Forge skill tell agents this project is not SkyrimForge (docs.skyrimforge.net), the unrelated in-game C# plugin framework.
## 6.8.1 (2026-10-31)

- Normal maps are slope-scaled per texture unit, so one `--strength` value looks the same at 256 and 2048 pixels. 6.8.0 scaled per pixel, which produced nearly flat maps; a pixel review of the previews caught it. The default strength is now 0.12 (visible relief, no clipping) and the examples in the README, `docs/ASSET-GENERATION.md` and the assets skill use it.
## 6.8.0 (2026-10-31)

- `texture-generate` and `texture-inspect`: deterministic DDS output with the standard library — BC1, BC3 or A8R8G8B8, full mip chains, six procedural kinds (solid, checker, gradient, seeded noise, bricks, tangent-space normal), PNG previews, workspace-only writes behind `approved`. No paid tool and no new dependency; identical seeds produce identical bytes.
- `asset.texture` is a direct capability; `asset.mesh` is recorded as a free-Blender worker contract rather than pretended. `docs/ASSET-GENERATION.md` maps every remaining asset gap to a free tool and its licence.
- The router, tooling-stack, assets and Forge skills now send agents to `forge texture-generate` for a missing asset instead of hand-written DDS bytes.
- Tests: DDS header, mip count and payload consistency, BC1 block decoding, determinism by seed, flat normal field, PNG preview, workspace and approval refusals.
## 6.7.3 (2026-10-31)

- `Prune-ForgeBackups.ps1`: `-WhatIf` no longer prints each target twice (PowerShell's own WhatIf line is the plan), and a failed stage directory now ages out after seven days instead of the newest one being kept forever. From 6.7.2 onward the update prunes automatically and the owner-update log records `pruned=<n>`.
## 6.7.2 (2026-10-31)

- `Update-Forge.ps1` now prunes Forge-owned backups after a successful update. `scripts/Prune-ForgeBackups.ps1` keeps the newest two `.forge-backup-<32 hex>` copies, each proven by a `VERSION.txt` first line and a `MANIFEST.json`; removes failed stage directories older than seven days while keeping the newest for diagnosis; refuses reparse points and drive roots; and leaves legacy or foreign directories untouched. `-WhatIf` prints the plan, and the owner-update log now records `pruned=<n>`.
- Live-install audit before this change: 566/566 release files byte-identical to the published 6.7.1 asset, manifest identical, recorded CLI and MCP argv both working, 50/50 pack skills in Claude, Codex, Grok and the Hermes `skyrim` profile, providers correctly deferred to the bundle toolbox, and the user's `allow_external_processes`/`allow_ui_automation` flags plus 50 tool pins preserved. The only defect was unbounded backup growth: eleven backups (~150 MB) and one abandoned failed stage.
## 6.7.1 (2026-10-31)

- New weekly ecosystem contract check (`scripts/check_ecosystem.py`, `.github/workflows/ecosystem.yml`): reads the Ultimate AI Starter Bundle's `skyrim-forge` catalog entry (repository, `min_version` floor, asset template, installer checksum step), this repository's published release assets, and Reverse THIS!'s `kit.json`/`installed.json` receipt shape. It reports `PASS`/`DRIFT`/`UNKNOWN` (exit 0/2/3), supports `--offline` and `--json`, and never writes to either project. Forge still copies neither project's version.
- `PLAN.md` replaced with the current plan; completed per-release plans remain in Git history. No dead Python modules, no tracked caches; `__pycache__` removed from the working tree.
- Measured, not changed: `forge version` 168 ms, `forge doctor` 556 ms, MCP `initialize` 175 ms on this machine. No optimization was warranted.

## 6.7.0 (2026-10-31)

- Audio containers are now a typed Forge subsystem (`skyrim_forge/audio.py`): `audio-inspect`, `audio-extract-fuz`, `audio-create-fuz` and `voice-path-validate`. FUZE headers, RIFF/XWMA facts, WAV voice readiness (16-bit, 44100 Hz, mono/stereo), byte-verified split and pack inside the workspace, and `Sound/Voice/<plugin>/<voice type>/` layout checks. Codec work stays external and hash-pinned: new tool-vault capabilities `audio.xwma.encode` (xWMAEncode) and `audio.lip.generate` (FaceFXWrapper/LipGen).
- New SKSE PE workbench (`skyrim_forge/skse_pe.py`): `skse-inspect-pe` reads PE32+ headers, exports and `SKSEPlugin_Version` at the offsets CommonLibSSE-NG asserts (`0x350`, `REL::Version::pack` decoding); `skse-audit-imports` groups network, process-execution and DirectStorage imports; `skse-verify-reproducible` compares two DLLs byte-for-byte and then with COFF time, checksum and debug timestamps normalised. `native-binary-audit` now reads imports in pure Python instead of shelling out to objdump.
- `framework-correlate-logs` matches static SPID/KID/SkyPatcher lint findings against the SKSE logs and reports `RUNTIME_VERIFIED_PASS` (with `promoted`), `RUNTIME_ERROR`, `RUNTIME_ERROR_FILE` or `UNVERIFIED` per row. A runtime pass never clears a static error.
- `fomod-test-install` extracts a branch (or every exact/at-most branch, capped at 64) into MO2- and Vortex-shaped folders under `<workspace>/.forge/vfs-sandbox/`, checks Data/Data nesting, destination collisions, duplicate SKSE DLLs and payload hashes, and writes `install_verification_receipt.json`.
- MCP: tool annotations (`readOnlyHint`/`destructiveHint`/`idempotentHint`) on every tool, bounded output that spills oversized results to `<workspace>/.forge/spills/` with a `PARTIAL_SPILL` envelope, and `--surface compact` / `SKYRIM_FORGE_MCP_SURFACE=compact` exposing four orthogonal meta-tools over the same tools and approval rules.
- Installer and `forge doctor` reject a venv built on a provider-cached interpreter (`VENV_EPHEMERAL_BASE_PYTHON`) and rebuild from the Windows Python Launcher, because a pruned Codex/Claude/uv cache otherwise breaks every registered MCP client.
- Repository metadata for MCP registries: `server.json` (version-gated) and `glama.json`.

## 6.6.0 (2026-10-29)

- New `mcm-helper-authoring` skill with a deterministic validator (`validate_mcm.py`): MCM Helper `config.json`, `keybinds.json`, `settings.ini` and translation grammar checked against the upstream schemas (v1.6.3, version code 15) and the parser source. Notable findings from the source: `config.json` is strict JSON (no comments, trailing commas or BOM), the menu name comes from the quest's origin plugin, and only toggles and hidden toggles drive groups. The validator was tuned against 50 shipped menus so it flags real traps and tolerates what working mods do.
- New `skyrim-data-frameworks` skill: source-checked config grammar for Light Placer, Anim Object Swapper, Enchantment Art Extender, Dynamic String Distributor, Sound Record Distributor and SKSE HTTP, plus an authority map that says where the grammar of every other installed framework lives instead of guessing it.
- Forge no longer depends on houseCARL alone for load-order evidence: `load-order` (MO2 profile or plugins.txt to an ordered, indexed plugin list), `record-conflicts` (every version of a record across the load order, the winner and the subrecords each override changed; checked against houseCARL on a 2,957-plugin order) and `seq-build` (Start Game Enabled SEQ files; 229 of 257 shipped files byte-identical, 251 identical as a set). MCP tools `forge_load_order`, `forge_record_conflicts`, `forge_seq_build`. Reads stay inside the configured read roots.
- `docs/HOUSECARL-PARITY.md` maps all 31 houseCARL tools to Forge's equivalent with a covered/partial/missing status and a roadmap; the router and tooling-stack skills now say houseCARL first, Forge as the independent fallback.
- `inspect_plugin_header` can skip the whole-file hash for bulk header reads. Skill pack: 50 skills.

## 6.5.1 (2026-10-29)

- houseCARL setup no longer guesses drive letters and personal folder layouts: it scanned 9 drives x 13 folder tails recursively on every run and shipped one machine's layout in public code. External installs are found through `HOUSECARL_MCP`, `HOUSECARL_ROOT` or `UABS_TOOL_ROOTS`, plus the standard install folder.
- Tests pin the cross-repository contracts from Forge's side: the doctor fields the bundle installer reads (`result`, `read_only_ready`) and `UABS_TOOL_ROOTS` discovery (compared by file identity: CI runners report TEMP as an 8.3 short path).

## 6.5.0 (2026-10-29)

- Releases publish themselves: `release.yml` runs after CI passes on main, and a version with no tag yet is the release request. It waits for every other check on that exact SHA, validates, builds, attests the build, tags that SHA, publishes without replacing assets and re-downloads every asset to compare. No manual tag push.
- The maintainer pushes to main after the local gate; rulesets block force-push and deletion for everyone and make pull-request merges wait for CI, and Dependabot pull requests merge themselves when green.
- The `skyrim-forge` skill is version-free (`forge version` reports the release); the version gate still rejects a stale version if one is stated. README sections that described 5.x as current now say "since"; the ownership model is linked from the bundle README instead of restated; a personal example path and an example `-ForgeRoot` the bundle installer would refuse are replaced.

## 6.4.2 (2026-10-29)

- `Register-MCP.ps1` defers to the Ultimate AI Starter Bundle toolbox: when the bundle's toolbox catalog lists `skyrim-forge` and a provider's MCP config already has a `toolbox` entry, that provider reports `DEFERRED` and no global Forge entry is written. The bundle installer removes global Forge entries, so the two installers no longer undo each other on every run. `-Global` registers machine-wide anyway; providers without the toolbox register as before. Tests run the real detection against all five provider config formats and a real Kimi deferral/`-Global` round trip.

## 6.4.1 (2026-10-28)

- SDK fetches use unique transaction directories, preserve preexisting partial/recovery folders and refuse a destination created by another install. Failure cleanup removes only the current operation's stage. Real local-Git regression tests cover preservation, forced failure and interleaved installs.
- Remove stale MCP tool counts from the README; the schema remains the source of truth. SDK pins, build permissions and provider choices are unchanged.

## 6.4.0 (2026-10-27)

- Add a pinned SDK vault: `sdk-status` and approval-gated `sdk-install` fetch CommonLibSSE-NG (alandtse ng, v14.1.0), vcpkg and optional libxse/powerof3 reference lineages by full commit SHA into `sdk-vault`, never overwrite a directory that is not the clean pin, and surface SDK state in `toolchain-status`. Public releases still carry no SDK source.
- Move `native-scaffold`, `native-audit` and `native-build` from the frozen colorglass/CharmedBaryon vcpkg lineage to the maintained alandtse CommonLibSSE-NG v14.1.0 pinned in the SDK vault: `add_subdirectory` consumption, locked vcpkg dependencies, the missing `logger` alias, build refusal unless the vault checkout is the clean pin, imported Visual C++ environment and a 3600 s build floor. `native-audit` warns on legacy colorglass projects. A scaffolded probe plugin compiled and linked (525/525, no errors) against the pinned checkout with the same arguments run by hand; `native-build` end to end and in-game loading are unproven.

## 6.3.2 (2026-10-27)

- The injected Skyrim pack text no longer carries the "Ownership of Skyrim tooling" prose or a maintainer path; the actionable rules are unchanged.
- Root `.ignore` keeps ripgrep (agent searches) off generated release evidence.
- Delivery test decodes console output tolerantly instead of crashing on non-UTF-8 bytes. Forward patch; v6.3.1 remains immutable.

## 6.3.1 (2026-10-27)

- Release reruns verify every existing asset before any missing-only upload and refuse changed bytes; pinned public assets are never clobbered.
- Include the provider installer runtime helper in the product and test actual extracted all-skill installation/check plus the dedicated wrapper, preserving the rest of the pack.
- Remove the unused legacy Forge skill duplicate. Version validation and provider bridge tests now check the canonical pack skill agents actually install; a mutation regression rejects stale series there.
- Correct the canonical skill to the current independent owner and shared-runtime repair workflow. Forward patch; v6.3.0 remains immutable.

## 6.3.0 (2026-10-27)

- Runtime mod ZIPs reject changelogs, progress/ownership and publication paperwork. Nexus documents live in sibling publication-docs. Runtime translations, FOMOD assets and required licences remain.
- Product/source archives use tracked or hash-bound inventories, excluding untracked personal files. Product diagnostics work without developer tests.
- Ownership preserves Git layouts; new work remains local, explicit GitHub uses public/MIT defaults, contextual Skyrim publication uses Nexus.

## 6.2.1 (2026-10-26)

- Keep old owner Python bytecode caches in the rollback tree during updates, so deterministic timestamps cannot make equal-size new source import the previous release. Private venv and workspace trees remain intact.
- Add a real compiled-bytecode migration regression and rebuild the Windows/Linux helpers with pinned Go 1.23.2.

## 6.2.0 (2026-10-26)

- Discover supplied CLibDT without executing or redistributing it; distinguish the CommonLib Xmake/CMake forks and incomplete source archives.

- Rename the Skyrim routing index to skyrim-tooling-stack; retire the old shared name only with prior Forge digest proof, preserving edited copies and rollback backups.
- Reuse shared Python and healthy app venvs; update manager-owned bases on their existing feature line and provision the official manager only when required.
- Add a digest/manifest-verified standalone owner updater with newer/Git preservation, verified local-source deployment, private-tree moves without traversal/copy, edited-file/collision protection, owner locking and failed-swap/setup rollback.
- Reject silent or stale DeadMesh/Champollion/Synthesis output; validate expected reports, PSC identity and plugin headers.
- Recognize ReSaver++, PGPatcher/pgtools, EasyNPC, TextureAnalyzer and Bethini without inventing runners; distinguish the MO2 NIF Analyzer plugin.
- Reuse Reverse THIS! texconv/7-Zip in place with pins, config backups and owner-proven automatic binding refresh; preserve custom paths/pins.
- Rebuild Windows/Linux helpers as 6.2.0 with pinned Go 1.23.2. No third-party binaries are publicly bundled.

## 6.1.1 (2026-10-25)

- Forge exclusively owns the optional Skyrim skill pack.
- Preserve edited skills, retain recoverable backups and lock atomic ownership ledgers.
- Unify Codex/Hermes/Antigravity paths and bridge installation.
- Common build tools belong to the Starter Bundle; reverse-engineering tools to Reverse THIS!.

# Changelog

## 6.1.0

Skyrim Forge is now the self-contained home for the entire Skyrim SE/AE AI
modding ecosystem, cleanly separated from the general-purpose Ultimate AI
Starter Bundle so both repositories can be developed and updated in parallel.

- **48-skill Skyrim SE/AE pack (`integrations/skyrim-pack/`)**: all 48 Skyrim
  modding skills (`skyrim-tool-router`, `skyrim-forge`, `housecarl`, `skyrim-nif`,
  `skyrim-audio`, `spid-authoring`, `kid-authoring`, `skypatcher-authoring`,
  `skyrim-base-object-swapper`, `oar-authoring`, `skyrim-fomod-packaging`,
  `skyrim-nexus-publishing`, `skyrim-ship-gate`, etc.), `PACK.json`, and
  `INSTRUCTIONS.md` now live canonically in Skyrim Forge.
- **Retired legacy `spookys-automod-toolkit`**: `skyrim-nif` and `skyrim-audio`
  route NIF, BSA/BA2, and audio workflows through `houseCARL 2.1.1`, Skyrim
  Forge, `pynifly`, `xWMAEncode`, and `ffmpeg`.
- **`Install-Skyrim-Pack.ps1` and `Install-AI-Bridge.ps1`**: installs all 48
  Skyrim skills across Codex (`~/.agents/skills` when present), Claude, Grok,
  Kimi, Hermes, and Antigravity, updates the Ultimate AI Starter Bundle's
  `managed-skills` ledger digests when co-installed, and optionally runs
  `Setup-HouseCarl.ps1`.
- **`Setup-HouseCarl.ps1` external tool discovery & Vortex shim hygiene**:
  discovers existing `houseCARL` installations across user drives, compares
  semantic versions before upgrading with backup, and excludes `.bak*` / `.old`
  directories from Vortex MO2 shim links.
- Native helpers rebuilt reproducibly as 6.1.0 with pinned Go 1.23.2.

## 6.0.1

Skyrim Forge is released from this repository again. The Ultimate AI Starter
Bundle now installs a pinned, digest-verified Forge release only for users who
have Skyrim, instead of carrying the source for everyone. The bundle's CI
installs that exact release and runs `forge doctor`, so the contract that
broke bundle 7.8.0 is still tested in one place.

- Windows launchers (`START-HERE.bat`, `Run Tests.bat`) clear `PSModulePath`
  so a PowerShell 7 module path cannot break Windows PowerShell 5.1 startup.
- Portable reports redact home, repository and temp paths also when they are
  JSON-escaped or slash-normalised inside nested strings.
- `validate_repository.py --write-reports` refreshes `MANIFEST.json` before
  validating, so the first pass no longer fails on its own stale manifest.
- Forge skill: player-facing quality gate (vertical slice, rendered pixels,
  inputs, UI scale, empty/error states) and a presentation step that loads
  `skyrim-nexus-publishing` and `visual-verification` before the Nexus gate.
- Schema `$id` links point at SenjuWoo.
- Native helpers rebuilt reproducibly as 6.0.1 with pinned Go 1.23.2.

## 6.0.0

Skyrim Forge is developed inside the **Ultimate AI Starter Bundle** repository
now, at `BUNDLED-TOOLS/skyrim-forge`, and is no longer released separately. The
split is what allowed bundle 7.8.0 to call a contract field Forge has never
emitted: two files that had to agree, in two repositories, with no single commit
that could test both. One repository, one commit, one gate.

- **Removed `forge bundle-contract`.** It negotiated a supported bundle version
  range, which was only ever needed because the two shipped from separate repos
  on separate schedules. Shipping together, that check cannot fail for a real
  reason -- but it can go stale and start rejecting the very bundle it lives
  inside, which is one edit away from what already happened. The bundle
  installer runs `forge doctor` instead, which can still genuinely fail: broken
  virtualenv, missing native helper, unreadable config, unresolvable workspace.
- **The version gate looks for CI at the checkout root.** GitHub reads
  `.github/workflows` only from a repository root, so this subtree carries no
  workflows of its own any more. The gate walks up to the checkout root and
  scans every workflow it finds, instead of opening one remembered filename --
  which would now be a file that no longer exists.
- **The install directory is unchanged and still carries no version.** It is
  `Skyrim-Forge`; the bundle installer migrates a version-stamped install onto
  that name.
- Native helpers rebuilt reproducibly as 6.0.0 under pinned Go 1.23.2.

## 5.2.1

- **`forge --help`, the GUI title and the Go self-test fixture all announced the
  4.2 series** from inside a 5.2.0 install. The version gate only compared the
  files someone had remembered to enumerate, and those three were not on the
  list. All three now interpolate `VERSION`.
- **The version gate no longer relies on enumeration alone.** It sweeps every
  shipped `.py`, `.ps1`, `.bat` and `.go` file for a product-name literal
  carrying a major.minor and fails on any that is not the current series.
  Proved by reintroducing the 4.2 literal and confirming the FAIL.
- **The install directory is documented without its version.** Providers store
  the MCP command as an absolute path, so `Skyrim-Forge-5.2.0` renames itself
  out from under every config on upgrade. Extract as `Skyrim-Forge`.
- Native helpers rebuilt as 5.2.1 under the pinned Go 1.23.2 profile.

## 5.2.0

Compatibility and one-click integration release for Ultimate AI Starter Bundle 7.8.x.

- **Machine-readable bundle handshake.** `forge bundle-contract --bundle-version X.Y.Z`
  now proves whether this Forge build and a bundle can safely cooperate. Forge 5.2
  accepts the legacy 7.8.x bundle range, returns capabilities as JSON, and uses a failing
  process exit code for an incompatible contract.
- **Provider registration remains self-verifying.** The 5.1.7 Claude Desktop support
  is retained alongside Claude Code, Codex, Grok, Kimi, and Hermes registration.
- **Native helpers rebuilt as 5.2.0** under the pinned Go 1.23.2 release toolchain.
- **Bundle-owned installation.** 7.8.0 can install this release unattended, run the
  Forge self-test/doctor, register provider skills and MCP endpoints, then verify the
  bundle contract before reporting success.

## 5.1.7

- Claude Desktop app support: `Register-MCP.ps1` detects normal and Microsoft Store
  installs and writes `skyrim-forge` to `claude_desktop_config.json` as well as the
  Claude Code CLI surface.
- Repository manifest hashing follows git-normalized bytes so clean checkouts and CI
  agree on line-ending-sensitive files.

## 5.1.6

Fresh installs no longer grow a second Forge tree in Documents, and Grok
registration no longer wedges the client.

- **Default workspace is the live install, not `Documents\Skyrim Forge`.**
  That folder was a product-named staging path, not an install. `SKYRIM_FORGE_ROOT\Workspaces`
  wins; isolated `--config` trees still stage beside the config file. An empty
  leftover Documents workspace is migrated. `Install-or-Update.ps1` registers
  `SKYRIM_FORGE_ROOT` before `config-show` and warns when it is run from Documents.
- **`Register-MCP.ps1` respects Grok's 8-running-server cliff.** Adding Forge
  as a new server is skipped at 7 configured (or 6 while `mcp-search` still
  loads). Replacing an existing Forge entry is allowed. Claude's `resultType`
  contract from 5.1.5 is unchanged.
- **Docs name the one live layout:** versioned `Skyrim-Forge-<version>` under
  the Skyrim tools folder; optional git clone beside it; never Documents.

## 5.1.5

Claude Code 2026-07-28 could list Forge tools and then fail every `tools/call`.

- **`tools/call` never emitted `resultType`.** The 2026-07-28 schema requires
  every complete result to name its type. Forge attached `resultType` only
  through the list/read cache helper, so `server/discover` and `tools/list`
  passed while `forge_doctor` / `forge_version` were rejected with
  `missing required resultType — the absent-means-complete bridge applies only
  to earlier-revision servers`. `tools/call`, `prompts/get`, and `ping` now
  always carry `resultType: "complete"`. Caching hints stay on list/read.
- **`initialize` with `protocolVersion: "2026-07-28"` now names its result.**
  Claude still handshakes over stdio. Accepting that version and returning a
  handshake-shaped payload left the client treating Forge as a 2026-07-28
  server whose later calls had no `resultType`. Handshake-era `2025-*`
  initialize responses are unchanged.

Validation: `python -m unittest discover -s tests` plus
`scripts/validate_repository.py --scope python` must PASS, including a live
stdio `tools/call` that carries `resultType` with and without `_meta`.

## 5.1.4

Encoding correctness, a test that only passed on space-free paths, and a
release profile that no longer reproduced.

- **Provider configs are read as UTF-8, not the ANSI codepage.** On Windows
  PowerShell 5.1, `Get-Content -Raw` without an explicit `-Encoding` decodes
  using the ANSI codepage (Windows-1252), not UTF-8. `Register-MCP.ps1` read the
  user's Kimi `mcp.json` that way and wrote the parsed object straight back, so
  every non-ASCII character in that file would have been replaced by mojibake.
  Measured on an `mcp.json` carrying one em dash: `Get-Content -Raw` turned 1 em
  dash into 0 and produced 1 mojibake sequence; `ReadAllText` preserved it.
  Four call sites moved to `[IO.File]::ReadAllText` across `Register-MCP.ps1`,
  `Install-Forge-Skill.ps1` and `workers/SkyrimForge.UIWorker.ps1`. The UI
  worker's path is caller-supplied and may be relative, so it is resolved with
  `Convert-Path` first: .NET resolves relative paths against the process working
  directory, not PowerShell's current location.

- **The Hermes registration test asserted an unquoted command line.** PowerShell
  quotes any argument containing a space, so an install under a path such as
  `C:\Modding\Skyrim Tools\...` logs `--command "C:\Modding\..."`. That quoting is
  required -- without it `hermes` would receive `--command C:\Modding\Skyrim` and
  `Tools\...` as two separate arguments -- but the test compared against the bare
  form and therefore only passed when the install path contained no spaces. The
  registration code was correct; the assertion now strips quotes before
  comparing.

- **The shipped native helpers no longer reproduced from source.** Running
  `scripts/validate_repository.py` against a clean checkout of 5.1.3 reported
  both binaries as "not reproducible under the -buildvcs=false release profile":
  they had been built with a different Go toolchain than the one the profile
  now produces. Rebuilt deterministically, so a from-source rebuild matches the
  published bytes again. `CHECKSUMS-SHA256.txt`, `MANIFEST.json`, `SBOM.spdx.json`
  and `BUILD-RECEIPT.json` are regenerated to match.

- **The Go toolchain is now pinned wherever the natives are built or checked.**
  Reproducibility is per-Go-version, not just per-flag, but neither
  `scripts/rebuild_native_helpers.py` nor `validate_go` pinned one -- they used
  whatever `go` was on PATH. On a machine with a newer Go than CI's, the gate
  therefore reported the *shipped* binaries as irreproducible, and rebuilding to
  "fix" that broke CI instead. Both now read the `go-version` pin straight out
  of `.github/workflows/ci.yml`, so the gate answers the same locally and in CI.
  Verified: 5.1.3 rebuilt under go1.23.2 reproduces the published SHA-256
  byte-for-byte; under go1.26.5 it does not.

Validation: `scripts/validate_repository.py` -> **PASS**, no errors (5.1.3
reported FAIL on the reproducibility check when run under a non-pinned Go). `python -m unittest discover -s
tests` -> 151 tests, OK. PowerShell parser gate -> PASS (9 scripts).

## 5.1.3

Release automation and active-install correction.

- Tag publication is now idempotent: if a release already exists, the workflow
  refreshes its assets instead of failing while trying to create it again.
- Installation now executes the existing virtual environment as a health check
  and safely rebuilds it when its base Python has disappeared.
- The validated installation is deployed under its exact semantic-version
  folder and becomes the user-level `SKYRIM_FORGE_ROOT` target.

## 5.1.2

Hermes MCP registration hotfix.

- Hermes asks interactively whether to enable discovered tools but returns a
  successful exit code if that prompt is cancelled. Forge now supplies the
  required explicit confirmation.
- Hermes also returns exit code zero when a requested server is absent. Forge
  now requires connection text reporting a successful connection/tool discovery
  instead of trusting the exit code alone.

## 5.1.1

AI bridge reliability release.

- Routed the advertised `forge_papyrus_compile` MCP tool to the service. Calls
  no longer fall through to an unknown-tool error.
- Registered Kimi through its preserving `mcp.json` configuration and verified
  the result with `kimi doctor`; a failed doctor restores the original bytes.
- Registered Hermes through its supported MCP CLI and required a successful
  `hermes mcp test skyrim-forge` connection probe; failed replacement attempts
  restore the original Hermes configuration bytes.
- Corrected Hermes skill installation from the unused `%USERPROFILE%\.hermes`
  path to `%LOCALAPPDATA%\hermes`, while preserving `HERMES_HOME` overrides.
- Added Windows regression coverage for Kimi configuration preservation,
  Hermes registration/testing, Hermes home resolution, and Papyrus MCP routing.

## 5.1.0

Framework linting, validated against a real reference corpus for the first time.

Forge's SPID/KID/BOS/FLM/SkyPatcher profiles were written from documentation
with no installed mods to check them against. Run over 1,195 framework configs
from a live 3,000-mod load order, the linter reported **13,554 errors and 11,762
warnings across 16% of files**. Triaged against the frameworks' own SKSE runtime
logs, essentially all of it was false. After these fixes the same corpus reports
**11 errors and 71 warnings across 5% of files**, and the 11 are genuine
third-party defects.

- Fixed SkyPatcher clause values being split on commas. A value is routinely a
  comma-separated form list (`removeFromLLs=A.esp|001DBD, A.esp|001DC8`), and
  every form after the first was reported as unmodeled syntax. 11,730 warnings
  from one parsing error; rules are now validated per `key=value` clause.
- Fixed a single-value SPID skill filter being an error. The corpus installs
  13,427 of them across skill indices 12-16 with **zero** parse failures in
  `po3_SpellPerkItemDistributor.log`, and one was traced end to end: Abyss's
  `14(20)` distributed as `SPEL:FE059810`. Five rows using index 0 were rejected
  at runtime, so the observation is kept as an advisory - failing 13,427 working
  rows to catch 5 is the worse error. Runtime evidence outranks a static profile.
- Fixed the advisory burying everything else: a repeated note is now collapsed to
  one entry per file naming the count and first line, not one per line.
- Added the SkyPatcher categories `outfit`, `ingestible`, `misc`, `ingredient`
  and `projectile`. All five are installed and working; none were in the profile.
- Fixed KID keys being matched case-sensitively. Shipping mods write
  `keyword =`, and `BoobiesArmorPouch [KYWD:FF001DA3]` distributes from one.
- Fixed a two-field KID line being rejected as an unsupported type label. Field 2
  is a name filter there, and `BoobiesArmorScarf [KYWD:FF001DA5]` applied at
  runtime. Now an advisory naming the unrecognised token.
- Fixed surviving byte-order marks inventing findings. `utf-8-sig` strips one;
  corpus files carry three stacked at the top and one mid-file where two sources
  were concatenated. A surviving U+FEFF stopped a comment from being a comment
  and turned a valid key into an unknown one.
- Added `InstalledCorpusRegressionTests`, built from the real installed lines.

## 5.0.2

- Fixed the installed AI skill advertising "Skyrim Forge 4.2" from inside a 5.0
  installation. That line is the skill's `description`, which is the only thing
  an agent reads when deciding whether to load Forge at all, and it was wrong in
  every provider home the bridge installs to.
- Extended the version gate to cover the skill descriptor. It checks the series
  (`major.minor`) rather than the patch, because that is what the skill states.
  Eight restatements of the version are now gated against `version.py`.

## 5.0.1

FOMOD false positives. Forge is meant to be the last gate a mod passes before it
ships, which makes a wrong rejection more expensive than a missed nicety: it
teaches the author to stop trusting the gate. Each of these refused an installer
that is legal per the official `ModConfig5.0.xsd` and that Vortex and MO2 install
without complaint.

- Fixed a plugin containing the optional `<image>` element being rejected with
  "must contain files or conditionFlags in ModuleConfig 5.0 order". The schema
  sequence is `description, image?, (files, conditionFlags? | conditionFlags,
  files?), typeDescriptor`; the optional image was not allowed for, so **every
  option carrying a screenshot was refused** — which is most real installers.
- Fixed `xsi:noNamespaceSchemaLocation` being enforced as mandatory. It is an
  optional XML hint, nothing in the schema requires it, and no mod manager reads
  it. Omitting it, or spelling the URL with `https`, failed the whole installer.
  It is now reported as a warning and the structure is validated regardless.
  `http`/`https` for both the `fo3` and `gemm` documents, and a bare
  `ModConfig5.0.xsd`, are all accepted without comment.
- Fixed game-specific version dependencies being refused as unsupported
  elements. The `fo3` schema that Forge itself names as canonical exists
  precisely to add `foseDependency`, so the validator demanded a schema and then
  rejected what that schema defines. `foseDependency`, `nvseDependency`, and
  `skseDependency` are now recorded as unverified, consistent with how Forge
  already treats version-specific framework syntax.
- Made the unreferenced-payload error name the files it rejects instead of
  reporting only a count. Coverage remains strict; the message became usable.
- Added `ThirdPartyFomodFalsePositiveTests`, which builds installers that are
  legal per the published XSD and requires Forge to accept them.

The C# scripted-installer refusal is unchanged and deliberate: those permit
arbitrary code execution.

## 5.0.0

Protocol release. Forge now speaks the current MCP revision without giving up
the one every installed client still uses.

- Added MCP `2026-07-28` support. That revision removes the `initialize`
  handshake and carries the protocol version, client identity, and capabilities
  as per-request `_meta` instead. Forge is now a **dual-era server**: a request
  declaring the modern version is served statelessly under it, and an
  `initialize` request still selects legacy semantics.
- Added `server/discover`, which the revision requires servers to implement. It
  returns the supported version list, capabilities, and `serverInfo` in one
  request, and answers even when the request carries no `_meta`, because it is
  the documented stdio probe a client sends before it knows what the server
  speaks.
- Added `UnsupportedProtocolVersionError` (`-32022`) carrying the supported
  version list, so a client that asks for an unknown revision is corrected
  rather than silently downgraded.
- Added the caching hints the revision makes mandatory on complete results.
  Static tool, prompt, and resource inventories are `public`; sanitized local
  configuration is `private` with a zero TTL, because it reflects machine state
  that `forge_config_set` can change.
- Legacy responses are byte-identical to 4.2.5. `resultType`, `ttlMs`, and
  `cacheScope` appear only when the client asked for the modern revision, so
  already registered Codex, Claude, and Grok installations are unaffected.
- Fixed `MANIFEST.json` failing to verify against a `git clone`. Five files
  (`Install-AI-Bridge.ps1`, `Install-Forge-Skill.ps1`, `Install-or-Update.ps1`,
  `Register-MCP.ps1`, `START-HERE.bat`) are declared `eol=crlf` in
  `.gitattributes`, but the manifest recorded LF bytes, so anyone who cloned the
  repository and checked the shipped integrity evidence got five mismatches.
- Added a regression that hashes every manifest entry against the delivered
  tree, and one that requires files declared `eol=crlf` to actually have CRLF
  endings. Integrity evidence that only verifies on the author's machine is
  worse than none, because it fails for the honest verifier and no one else.
- Fixed CodeQL failing on every Dependabot branch with "Loaded a configuration
  file for version '4.37.6', but running version '4.36.0'". The cause was not
  permissions: `codeql-action/init` and `codeql-action/analyze` were bumped in
  separate pull requests, so each branch ran a mismatched pair. Both are pinned
  to one revision, Dependabot now groups them, and a regression fails if they
  diverge. This unblocked four stalled pull requests.
- Collapsed the product version to a single source of truth in
  `skyrim_forge/version.py`. It was restated in the validator, the release
  archive builder, the wheel generator string, a Go constant, packaging
  metadata, plain-text pointers, and a batch-file title, and 4.2.4 shipped with
  Windows CI still asserting 4.2.3. Every restatement is now gated against the
  source, and CI derives the expected native version instead of hardcoding it.
- Applied the blocked action updates: `actions/checkout` 7.0.1,
  `actions/setup-python` 7.0.0, and `github/codeql-action` 4.37.6.
- Rebuilt Windows and Linux native helpers reproducibly as 5.0.0 with pinned
  Go 1.23.2.

Every 4.x safety boundary is unchanged: no GUI launching, no arbitrary shell
commands, no writes to live Skyrim `Data`, external processes disabled by
default, and third-party tools hash-pinned rather than bundled.

## 4.2.5

- Fixed fresh Windows installations failing when Python 3.11+ was not already on `PATH`.
- Added an explicit, user-approved bootstrap for the pinned Python 3.13.14 installer from python.org with SHA-256 and Authenticode verification.
- Added registry and standard-location Python discovery so a newly installed interpreter is usable without restarting the shell.
- Added `SKYRIM_FORGE_ROOT` registration and a generated `INSTALLATION.json` beside every installed Forge AI skill, removing per-provider `PYTHONPATH` workarounds.
- Made explicit `SKYRIM_FORGE_CONFIG` and `--config` locations self-contained so sandboxed AI clients do not fall back to an unwritable user Documents folder.
- Added one-command all-AI setup covering runtime installation, provider skills, MCP registration, and a machine-readable integration report.
- Added current Codex, Claude, and Grok MCP registration; Kimi and Hermes are reported accurately as skill/CLI consumers when no supported MCP registrar is available.
- Fixed Grok registration under Windows PowerShell 5 and verify its exact enabled command rather than trusting process exit alone.
- Fixed configured 7-Zip paths being omitted from Forge's read allowlist.
- Fixed the Windows CI native-version assertion that was stale at 4.2.3.
- Added `SKYRIM_FORGE_GO` so sandboxed and deterministic builds can select the exact Go 1.23.2 executable without relying on inherited `PATH`.
- Made updates repin the Forge-owned UI worker to the active installation while preserving all user-selected Skyrim and third-party tool paths.
- Fixed strict-mode provider prompts parsing `$Name?` as a variable and permanently excluded machine-local installation descriptors, reports, virtual environments, and Go caches from release artifacts.

## 4.2.4

- Fixed GitHub release validation failing because Go embedded Git revision and commit-time metadata only when building inside the Actions checkout.
- Added `-buildvcs=false` to the canonical native-helper build and reproducibility validator.
- Added a canonical native-helper rebuild script that updates both published and packaged copies.
- Added a regression that creates a real temporary Git repository and requires its deterministic build to match the bundled helper byte-for-byte.
- Added build-metadata diagnostics to native reproducibility reports.

## 4.2.3

- Fixed the installed regression suite scanning `.venv\Scripts\Activate.ps1` as if it were Forge-owned release source.
- Fixed the Papyrus case-collision fixture on Windows by placing case-equivalent filenames in separate source roots.
- Added regressions proving runtime-created virtual environments are excluded while Forge-owned PowerShell scripts remain audited.
- Preserved the real PowerShell parser gate over top-level and worker scripts.
- Synchronized packaged native helpers with the published binaries and added a hash-equality release gate.

## 4.2.2

- Fixed `START-HERE.bat` and `Run Tests.bat` passing a quoted `%~dp0` directory token to PowerShell. Because `%~dp0` ends with a backslash, Windows command-line parsing could preserve the closing quote as part of the path.
- The startup and test launchers now let `PowerShell-Parse-Gate.ps1` use its own `$PSScriptRoot` instead of serializing the repository directory through `cmd.exe`.
- Hardened the parser gate to normalize an accidentally quoted legacy root argument instead of crashing with `Illegal characters in path`.
- Added a noninteractive `START-HERE.bat --validate-only` mode and execute that exact path in Windows CI.
- Added release-time checks that reject standalone quoted `%~dp0` arguments in external-command lines.
- Added permanent regressions for the exact user-reported failure.

## 4.2.1

- Fixed the PowerShell parser failure in `Install-Forge-Skill.ps1` caused by an ambiguous variable immediately followed by a colon.
- Replaced the unsafe interpolation with PowerShell's format operator.
- Made AI skill installation transactional, idempotent, rollback-safe, and reparse-point aware.
- Added an all-script PowerShell parser gate that runs before the menu and before regression tests.
- Added static detection for ambiguous colon-adjacent variable references in expandable PowerShell strings.
- Added Windows CI execution for all five AI provider skill targets, including a second idempotence pass and content-hash verification.
- Added release regressions covering the exact reported parser failure.

## 4.2.0

- Added the Verified Toolchain Broker with recursive ZIP/directory discovery, including nested tools such as BSArch inside ESLifier.
- Added transactional local tool-vault import, runtime-closure preservation, receipts, provenance, and automatic SHA-256 pinning.
- Added exact capability resolution so GUI or similarly named executables cannot be substituted for a dedicated CLI.
- Added direct bounded adapters for BSArch, DeadMesh dmscan, Champollion, and Synthesis.Bethesda.CLI.
- Added BSArch BSA/BA2 routing, Skyrim SE/AE packing, extraction, and reopen verification.
- Added catalog coverage for core Skyrim engineering tools without redistributing third-party or Bethesda binaries.
- Added toolchain CLI, GUI, MCP, doctor, documentation, and regression coverage.
- Fixed the stale 3.0 START-HERE banner.

## 4.1.0

- Added the Nexus Mods publication gate for user requests that intend public or shareable distribution.
- Added file-level rights mapping so every bundled file must be assigned to an original-work, licence, permission, game-terms, or dependency record.
- Added strict enforcement that credit is not a substitute for permission.
- Added local permission-evidence hashing while excluding private permission messages and local paths from the public release.
- Added project and third-party licence records, collaborator credits, dependency notices, and public rights manifests.
- Added Donation Points compatibility checks for every bundled asset.
- Added original game/tool file blocking, executable inventory checks, nested-archive warnings, and internet-connected utility requirements.
- Added truthful-claim evidence gates, adult-content classification, AI-assistance disclosure and human-verification requirements.
- Added a current-policy review lock using official Nexus Mods policy URLs and a 90-day maximum review age.
- Added optional Nexus 25th Anniversary 2026 event checks, including the event-specific generative-AI prohibition.
- Added uploader attestation enforcement. AI agents are explicitly forbidden from signing or inventing permission.
- Added `nexus-policy-status`, `nexus-scaffold`, `nexus-plan-validate`, `nexus-audit`, `nexus-page-render`, and `nexus-build` across CLI, GUI, and MCP.
- Added `release-build --target nexus --publication-plan ...` so an ordinary private ZIP cannot be mislabeled as a Nexus-ready release.
- Added generated Nexus BBCode, credits, third-party notices, permissions, AI disclosure, public rights manifest, private audit, checklist, and deterministic ZIP.
- Added dedicated documentation, schema, policy source lock, AI skill rules, and publication regressions.
- The earlier 4.0 research branch was not published; 4.1.0 is the first packaged major-4 release tree.
- Changed unknown future SPID keys from hard failures to unverified warnings while retaining hard errors for demonstrated invalid aliases.

## 3.0.2

- Fixed Windows regression fixtures that disguised Python scripts as `.exe` files and triggered WinError 193/216 plus the Unsupported 16-Bit Application dialog.
- Added cross-platform Python worker launching through the active Forge interpreter.
- Added bounded PowerShell worker launching without `shell=True`.
- Added Windows PE header validation before invoking configured `.exe` tools.
- Wrapped process-start failures in structured Forge `ToolError` reports.
- Added Windows-specific regression tests proving invalid `.exe` fixtures are rejected before `CreateProcess`.
- Integrated the corrected CI validation scopes and exact Go 1.23.2 reproducibility toolchain.

## 3.0.1 CI hotfix

- Split cross-version Python validation from byte-for-byte native release validation.
- Pinned Go 1.23.2 in native, publication, and release jobs.
- Added an isolated Windows installer and legacy-config migration smoke test.
- Added explicit `SKYRIM_FORGE_PYTHON` support for deterministic automation environments.

## 3.0.1

- Fixed upgrades from Forge 2.x configurations containing a legacy `[papyrus]` table.
- Added automatic migration of the compiler path with a pre-migration configuration backup.
- Preserved Papyrus flags and import defaults in the canonical Forge 3 configuration.
- Made `version` and `self-test` independent of user configuration so updater bootstrap cannot be blocked by legacy settings.
- Added regression tests reproducing the exact upgrade failure.

## 3.0.0

- Added the typed Automation Fabric and transactional external-tool broker.
- Added unattended xEdit checks with fixed allowlisted scripts and completion markers.
- Added MO2 profile capture and profile-aware process launching.
- Added Vortex staging inventory without database mutation.
- Added LOOT plan, compare, backup, and approved apply stages.
- Added version-pinned external worker protocol for LOOT, Wrye Bash, and Creation Kit.
- Added coordinate-free Windows UI Automation fallback.
- Added direct Papyrus compilation with fresh-PEX verification.
- Added typed KYWD, GLOB, FLST, and OTFT plugin creation.
- Added plugin record querying with raw/local/origin identity fields.
- Added framework regressions for SPID special keys, KID type labels, BOS whitespace transforms, and CDF wildcard rejection.
- Added deterministic repository ZIP, wheel, source distribution, native helper binaries, validation reports, and SBOM.
