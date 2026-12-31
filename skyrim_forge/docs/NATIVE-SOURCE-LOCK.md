# Native source lock

Forge native project generation is pinned to the maintained [alandtse/CommonLibSSE-NG](https://github.com/alandtse/CommonLibSSE-NG) `ng` lineage (v22.7.0, commit `2893e6b`), its dependency manifest and the vcpkg registry baseline in `references/NATIVE-SOURCE-LOCK.json`. The same commit is pinned in `references/SDK-LOCK.json`; a test fails if the two disagree.

A generated project is not a finished DLL mod. Publication requires:

1. A hash-pinned build toolchain.
2. A successful clean build into Forge staging.
3. PE x64 DLL inspection.
4. Runtime launch on every declared Skyrim/SKSE target.
5. SKSE log and crash-log review.
6. Coexistence testing with relevant native hooks.
7. Nexus rights, source, licence, and third-party-notice review.

Forge refuses to infer compatibility from compilation alone.

## SDK vault (maintained CommonLibSSE-NG)

`references/SDK-LOCK.json` pins the SDK sources an AI needs to write or rework a native plugin, each by full commit SHA: the maintained [alandtse/CommonLibSSE-NG](https://github.com/alandtse/CommonLibSSE-NG) `ng` lineage (v22.7.0, SE+AE+VR), vcpkg, and optional reference lineages (libxse/commonlibsse, powerof3/CommonLibSSE `dev`, the libxse NG template). `forge sdk-status` reports each as `absent`, `current`, `modified`, `mismatch`, `incomplete` or `unknown`; `forge sdk-install [ids] [--all] --approve` fetches missing ones into `<tool vault parent>/sdk-vault`, verifies the fetched HEAD equals the pin, and refuses to overwrite a directory that is not the clean pinned commit. A clean checkout of an earlier pin is not overwritten either: it is renamed to `<id>.pin-<first 12 hex of its commit>` and the new pin is fetched beside it. `--bootstrap` additionally runs vcpkg's own bootstrap script once. Installation is CLI-only by design: the MCP surface reports SDK state through `forge_toolchain_status` but cannot download. Public releases carry no SDK source.

`native-scaffold` generates a CMake project that consumes the vault copy with `add_subdirectory(${COMMONLIBSSE_NG_ROOT})` (tests off, `COMMONLIB_PREBUILT OFF` so the pinned release never links a downloaded library, `add_commonlibsse_plugin` included explicitly when the source build has not defined it) and a vcpkg manifest listing the dependencies locked here. `native-build` passes `-DCOMMONLIBSSE_NG_ROOT` only when the vault checkout is the clean pinned commit, imports the Visual C++ x64 environment so Ninja finds `cl.exe` outside a Developer shell, and allows at least 3600 seconds because a cold library build takes minutes (about four to five on eight cores). The generated project passes MSVC `/d1trimfile` for the SDK vault, project and build folders, so `__FILE__` strings in the DLL are relative (`src\SKSE\Logger.cpp`) instead of naming the builder's user profile; `release-validate` fails a DLL that still names one. The superseded colorglass/CharmedBaryon lineage is no longer generated; `native-audit` warns (does not fail) on a project that still resolves it, so old plugins can still be audited and reworked.

**Build proof for v22.7.0 (2026-12-30, Windows 11, MSVC 19.52.37032, CMake 4.5.2, vcpkg registry baseline `00c5775`):** `forge native-scaffold` then `forge native-build --approve`, run end to end with an isolated config against a clean `2893e6b` checkout, built the library and the plugin from source (`COMMONLIB_PREBUILT:BOOL=OFF`, 547 of 547 steps) in 833 seconds with two compile jobs at low priority. The DLL `ForgeProbe2270.dll` (491,008 bytes) passes `native-binary-audit` (x64 PE32+) and `release-validate` (no embedded build paths), and imports only Windows, UCRT and VC runtime DLLs. The renamed and retyped fields and the new `AddLight` signatures in the upgrade notes below compile as static assertions against these headers and fail against v22.4.1. No DLL was loaded in Skyrim. Every earlier pin from v14.1.0 on was proven the same way.

A failed build names the compiler's error lines and keeps the whole output in `build.log` (or `configure.log`) in the output folder. With a configured `ninja` the build uses it; without one it uses Visual Studio's generator with MSBuild's parallel compile switched on.

## Upgrading from earlier pins

Every earlier pin stays usable: `sdk-install` keeps the old checkout beside the new one as `<sdk-vault>/commonlibsse_ng.pin-<first 12 hex of its commit>` (v22.4.1 `0ba31b68f7a5`, v22.4.0 `fe7388c1f113`, v22.3.0 `67a9b37beb0c`, v21.0.0 `69dc31fad5a5`, v20.3.0 `97305fa8b05d`, v20.1.0 `ea5d53a6422a`, v17.0.0 `0048f7342416`, v14.1.0 `896f6d02e465`). Point `-DCOMMONLIBSSE_NG_ROOT` at it to keep building an old project unchanged. The dependency list is the same from v17.0.0 on; v14.1.0 also needs fmt, nlohmann-json, simpleini and toml11.

Moving a v22.4.1 project to v22.7.0 is a rebuild, and an edit only where code names one of these fields:

- `MapMenuMarker::fullName` is `mapData`, a `MapMarkerData*`: `marker.fullName->...` becomes `marker.mapData->locationName...`, and the marker's flags and type are now readable beside the name.
- `Projectile`'s runtime data holds `light` as a `NiPointer<NiLight>`, not `NiPointer<BSLight>`. The engine keeps a `NiLight` there, so code that read it as a `BSLight` read the wrong object.
- `ShadowSceneNode`'s runtime data names `unk190`: it is `lightQueueEnable`.
- `TESObjectLAND::LoadedLandData` names its last fields: `unk49B8` is `cellX` and `cellY` (two 32-bit integers), `unk49C0` is `baseHeight` (a float) and `unk49C8` is `nextFree`.

Rebuild a plugin that uses one of these; before v22.4.2 they gave wrong results:

- `NiFastATan2` returned the angle mirrored (30 degrees came back as -30) wherever the second argument was the larger one. `TESObjectREFR::GetHeadingAngle` and `NiMatrix3::ToEulerAnglesXYZ` are built on it. Remove any sign correction a plugin added for that.
- `ShadowSceneNode::AddLight(NiLight*)` left out the engine's third argument, so whether the light was dynamic was left to chance. It now passes `true`, takes the value as an optional second argument and returns the `BSLight*`.
- `VertexDesc::GetSize` (fixed in v22.5.0) counted terrain vertices eight bytes too small.

Everything else from v22.4.2 to v22.7.0 adds functions (Actor regeneration and movement controller, casting art, land textures and heights, navmesh and cell setters, `TESDataHandler::CreateInteriorCell`) and two `TESFaction` flags. No virtual changes.

Moving a v22.4.0 project to v22.4.1 is a rebuild, and an edit only where code names one of two fields:

- `BSBatchRenderer::renderPass` holds the `PassGroup` objects themselves, not pointers to them: `renderPass[i]->passes` becomes `renderPass[i].passes`. Through the old type a plugin read a render pass as a group.
- `MapMenuMarker::customMarker` is a `BSFixedString`, not a `const char*`. Assigning text still compiles and now keeps the string alive; read it with `.c_str()`. Through the old type the game freed the text while it was in use.

Rebuild a plugin that calls `Actor::GetGoldAmount`: before v22.4.1 it crashed when the default gold object was missing.

Moving a v22.3.0 project to v22.4.0 is a rebuild for most plugins. Code changes where it overrides an engine virtual, derives from an engine class, or names a member that was renamed. Mark every override `override` and rebuild: the compiler then reports each of these except `kCharging`. The release changes over 300 virtual slots, so these are the ones a plugin is most likely to meet, not all of them:

- `MagicCaster::State` has real names: `kUnk01`, `kUnk02` and `kUnk04` are `kRequested`, `kCharge` and `kStartCast`; `kUnk07` to `kUnk09` are `kRejectedDisabledEffect`, `kRejectedBusy` and `kInterrupted`. `kCharging` still compiles, but its value is `kFiring`: a spell charges in `kCharge`, so change the test, not only the name. Search for it: the library marks it deprecated and also switches that warning (C4996) off for projects that link it.
- These virtuals return `bool` instead of `void`: `bhkSerializable::MoveToWorld` and `RemoveFromCurrentWorld`, `bhkWorld::InitHavok`, `BSMultiBoundShape::MoveToWorld`, `IPathBuilder::Build`, `NiStream::SaveStream`, `MovementAgentPathFollowerFlight::FinishLoadGame` and `MovementAgentPathFollowerVirtual::FinishLoadGame`, `TESRegionDataSound::Load` and `MagicTarget::IPostCreationModification::ModifyActiveEffect`.
- These return what they fill or make instead of `void`: `bhkRigidBody`'s position, rotation, centre-of-mass and transform getters, `bhkCharacterController::GetCollisionFilterInfo`, `BSImagespaceShader::GetShaderMacros` and `TESRegionData::ConstructSelf`.
- Many `Unk_` virtuals of `DetectionListener`, `TESRegionData`, `NiSkinInstance`, `IMovementControllerRegisterInterface`, `IProcedureTreeItem`, `BGSSceneAction`, `ActorPackageData`, `bhkSerializable`, `hkbNode`, `hkpSimulation` and `NiCollisionObject` have their real name and parameters. `Actor::Unk_B4`, `Unk_C4` and `Unk_105` take arguments; `Unk_C5`, `Unk_E9`, `Unk_EA` and `Unk_106` return a value.
- `hkpPhantomCallbackShape`, `hkpConstraintMotor`, `hkbTransitionEffect`, `CombatArea`, `CombatPath`, `CombatPathSpeedController` and `CombatTargetSelector` declare pure virtuals that were missing: a class derived from one must implement them.
- `BGSSaveLoadManager`'s fields for game version 1.6.1130 and later are named (`unk2B0` is `skipLoadOrderPrompt`, `unk2C0` is `saveLoadOrder`, `unk2D8` is `contentToDownload`; a plugin for several game versions reads them through `GetAERuntimeData()`), `BGSSaveFormBuffer::header` replaces `unk18` and `unk20`, `BGSLoadFormData::pad22` is `typeAndSizeClass`, and `BGSTerrainNode::children` points to an array of four nodes, not of four pointers.

No size the headers assert has changed, and hooks by engine slot number are not affected.

Moving a v21 project to v22.3.0 needs one change, and only if it implements the functor: `IForEachScriptObjectFunctor::Visit` takes a second parameter `bool a_diskLoaded` (v22.0.0). Without it the function no longer overrides, so mark such functions `override` and let the compiler tell you. v21.1.0 to v22.2.0 otherwise only add declarations and fix `BSTArray` growth. Rebuild a plugin that calls or overrides `TESBoundObject::SetObjectVoiceType` / `GetObjectVoiceType`, `BSFaceGenKeyframe::Interpolate`, `BSMultiBoundShape::CheckBound` or `hkpMotion::ApplyForce`: before v22.3.0 those reached a different engine function than the header named.

Moving a v17 project means the same dependency list as v17 plus the source changes upstream marks as breaking between v18.0.0 and v20.1.0 (v20.2.0 and v20.3.0 only add; v21.0.0 changes `BGSFootIkRaycastInterfaceDB::raycastData` to a `BSTArray`). The ones plugin code meets most often:

- `UnlinkedTypes::Function::isPropertyFunction` is now `functionType` (`IFunction::FunctionType`), `FunctionDebugInfo::functionType` likewise, and `UnlinkedTypes::Function` can no longer be copied (v18).
- In flatrim and all-runtime builds, `ExtraDataList`, `TESObjectREFR`, `TESObjectCELL` and their subclasses are larger (v19).
- `ADDON_DATA::Flag::kAlwaysLoaded` is now `1 << 1` (was 3) and `kMasterParticleSystem` is added as `1 << 0`; three renamed manager members change type and name (v20).

Moving a v14.1.0 project means the v17 dependency list (above) plus the source changes upstream marks as breaking between v15.0.0 and v17.0.0. The ones plugin code meets most often:

- REX comes from libxse/commonlib-shared. `REX::Singleton`, `REX::Enum` and `REX::EnumSet` are deprecated in favour of `REX::TSingleton`, `TEnum` and `TEnumSet`; `REX/REX/Setting.h` and `TSettingStore` are gone (`ISettingStore::Register` is `Add`); `REX::JSON` uses glaze.
- CMake `REX_OPTION_*` options are `COMMONLIB_INI` / `_JSON` / `_TOML` / `_RANDOM` (defines `COMMONLIB_OPTION_*`); each needs its vcpkg package (simpleini, glaze, toml11, xoshiro-cpp).
- `SKSE::InitInfo::logLevel` is `REX::ELogLevel`; spdlog formats with `std::format`, so a plugin that used `fmt::` directly must add fmt itself or switch to `std::format`.
- `IMessageBoxCallback::Run` is `operator()`; `PlayerRegionState::lastKnownWeatherRegion` is `currentRegion`; `BGSTerrainBlock` is `BGSTerrainChunk`; `BSPointerHandleManager::IsValid` is removed; many Actor, ActorState, movement, menu, Havok and renderer members and virtuals were renamed, retyped or moved behind `GetRuntimeData()` accessors.

The release notes of v15.0.0, v16.0.0 and v17.0.0 list every v15-v17 change; later releases list theirs. Forge's own template needed none of them.
