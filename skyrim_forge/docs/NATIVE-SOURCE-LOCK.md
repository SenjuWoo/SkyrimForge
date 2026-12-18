# Native source lock

Forge native project generation is pinned to the maintained [alandtse/CommonLibSSE-NG](https://github.com/alandtse/CommonLibSSE-NG) `ng` lineage (v20.3.0, commit `97305fa`), its dependency manifest and the vcpkg registry baseline in `references/NATIVE-SOURCE-LOCK.json`. The same commit is pinned in `references/SDK-LOCK.json`; a test fails if the two disagree.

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

`references/SDK-LOCK.json` pins the SDK sources an AI needs to write or rework a native plugin, each by full commit SHA: the maintained [alandtse/CommonLibSSE-NG](https://github.com/alandtse/CommonLibSSE-NG) `ng` lineage (v20.3.0, SE+AE+VR), vcpkg, and optional reference lineages (libxse/commonlibsse, powerof3/CommonLibSSE `dev`, the libxse NG template). `forge sdk-status` reports each as `absent`, `current`, `modified`, `mismatch`, `incomplete` or `unknown`; `forge sdk-install [ids] [--all] --approve` fetches missing ones into `<tool vault parent>/sdk-vault`, verifies the fetched HEAD equals the pin, and refuses to overwrite a directory that is not the clean pinned commit. A clean checkout of an earlier pin is not overwritten either: it is renamed to `<id>.pin-<first 12 hex of its commit>` and the new pin is fetched beside it. `--bootstrap` additionally runs vcpkg's own bootstrap script once. Installation is CLI-only by design: the MCP surface reports SDK state through `forge_toolchain_status` but cannot download. Public releases carry no SDK source.

`native-scaffold` generates a CMake project that consumes the vault copy with `add_subdirectory(${COMMONLIBSSE_NG_ROOT})` (tests off, `COMMONLIB_PREBUILT OFF` so the pinned release never links a downloaded library, `add_commonlibsse_plugin` included explicitly when the source build has not defined it) and a vcpkg manifest listing the dependencies locked here. `native-build` passes `-DCOMMONLIBSSE_NG_ROOT` only when the vault checkout is the clean pinned commit, imports the Visual C++ x64 environment so Ninja finds `cl.exe` outside a Developer shell, and allows at least 3600 seconds because a cold library build takes about sixteen minutes. The generated project passes MSVC `/d1trimfile` for the SDK vault, project and build folders, so `__FILE__` strings in the DLL are relative (`src\SKSE\Logger.cpp`) instead of naming the builder's user profile; `release-validate` fails a DLL that still names one. The superseded colorglass/CharmedBaryon lineage is no longer generated; `native-audit` warns (does not fail) on a project that still resolves it, so old plugins can still be audited and reworked.

**Build proof for v20.3.0 (2026-12-17, Windows 11, MSVC 19.52.37032, CMake 4.5.0-rc1, Ninja, the same vcpkg tool and registry baseline `00c5775`):** `forge sdk-install` moved the vault to `97305fa` and kept the v20.1.0 checkout as `commonlibsse_ng.pin-ea5d53a6422a`; `forge native-scaffold` then `forge native-build --approve`, run end to end with an isolated config, compiled 546/546 steps (`COMMONLIB_PREBUILT:BOOL=OFF`). The DLL passes `native-binary-audit` (x64 PE32+), exports `SKSEPlugin_Load`, `SKSEPlugin_Query` and `SKSEPlugin_Version`, and imports only Windows, UCRT and VC runtime DLLs. A first build without trimmed source roots embedded seven absolute vault and project paths and failed `release-validate`; with `/d1trimfile` the rebuilt DLL (491,008 bytes) holds none and passes. v20.1.0 to v20.3.0 adds Hazard flags (v20.2.0) and `std::hash` for `BSFixedString` (v20.3.0); nothing plugin code uses was removed or renamed, `vcpkg.json` changed only in `version-semver`, and commonlib-shared stays `def5f6c`. No DLL was loaded in Skyrim.

**Earlier build proof for v20.1.0 (2026-12-14, Windows 11, MSVC 19.52.37025, CMake 4.5.0-rc1, Ninja, vcpkg tool 2026-09-26 with registry baseline `00c5775`):** `forge native-scaffold` then `forge native-build --approve` itself, run end to end with an isolated config, configured and compiled 546/546 steps against the clean v20.1.0 vault checkout (`COMMONLIB_PREBUILT:BOOL=OFF` in the cache, so no prebuilt bundle was linked) with no source changes to the template. Upstream `vcpkg.json` differs from v17.0.0 only in `version-semver`: same baseline and dependency list, and commonlib-shared stays `def5f6c` fetched by SHA512. The DLL `ForgeProbe20.dll` (490,496 bytes, sha256 `4bec5201...`) passes `native-binary-audit` (x64 PE32+), exports `SKSEPlugin_Load`, `SKSEPlugin_Query` and `SKSEPlugin_Version`, and imports only Windows, UCRT and VC runtime DLLs. No DLL was loaded in Skyrim.

**Earlier build proof for v17.0.0 (2026-12-01, Windows 11, MSVC 19.52.37029.0, CMake 4.5.0-rc1, Ninja, vcpkg tool 2026-09-26 with registry baseline `00c5775`):** `forge native-scaffold` then `forge native-build --approve` itself, run end to end with an isolated config, configured and compiled 546/546 steps against the clean v17.0.0 vault checkout with no source changes to the template. vcpkg installed directxmath, directxtk, rapidcsv 8.99, spdlog 1.17.0 and xbyak 7.28 under `x64-windows-static-md` (no fmt); commonlib-shared `def5f6c` was fetched by SHA512 and built as `commonlib-shared.lib`; the configure log has no prebuilt line. The DLL `ForgeProbe17.dll` (489,472 bytes, sha256 `1721f11d...`) passes `native-binary-audit` (x64 PE32+), exports `SKSEPlugin_Load`, `SKSEPlugin_Query` and `SKSEPlugin_Version`, and imports only Windows, UCRT and VC runtime DLLs. No DLL was loaded in Skyrim.

**Earlier build proof for v14.1.0 (2026-10-27, Windows 11, MSVC 19.51.36260.0, CMake 4.5.0-rc1, Ninja, vcpkg 2026.10.16):** a Forge-scaffolded probe plugin configured and compiled 525/525 steps with zero compiler errors against the pinned vault checkout, installed the 11 locked dependencies under `x64-windows-static-md` from the baseline registry, and produced `SKSE/Plugins/ForgeProbePlugin.dll` (551,936 bytes) that exports `SKSEPlugin_Load`, `SKSEPlugin_Query` and `SKSEPlugin_Version`, imports only Windows and CRT DLLs, and passes `native-binary-audit` as an x64 PE32+ DLL. The build was run by hand with the arguments `native-build` assembles, because Forge's `allow_external_processes` switch was off; `native-build` itself, including its imported Visual C++ environment, has not been run end to end. No DLL was loaded in Skyrim.

## Upgrading from earlier pins

The v17.0.0 route stays available: `sdk-install` keeps that checkout as `<sdk-vault>/commonlibsse_ng.pin-0048f7342416`, and `previous_pin` in `references/NATIVE-SOURCE-LOCK.json` records its commit and dependency list (unchanged in v20.1.0 and v20.3.0). The v20.1.0 checkout stays as `<sdk-vault>/commonlibsse_ng.pin-ea5d53a6422a`; a v20.1.0 project builds unchanged against v20.3.0. Point `-DCOMMONLIBSSE_NG_ROOT` at it to keep building an old project unchanged. The older v14.1.0 route (Forge 6.13.x scaffolds, commit `896f6d02e465`) likewise stays as `<sdk-vault>/commonlibsse_ng.pin-896f6d02e465`; its dependency list adds fmt, nlohmann-json, simpleini and toml11.

Moving a project to v20.x means the same dependency list as v17 plus the source changes upstream marks as breaking between v18.0.0 and v20.1.0 (v20.2.0 and v20.3.0 only add). The ones plugin code meets most often:

- `UnlinkedTypes::Function::isPropertyFunction` is now `functionType` (`IFunction::FunctionType`), `FunctionDebugInfo::functionType` likewise, and `UnlinkedTypes::Function` can no longer be copied (v18).
- In flatrim and all-runtime builds, `ExtraDataList`, `TESObjectREFR`, `TESObjectCELL` and their subclasses are larger (v19).
- `ADDON_DATA::Flag::kAlwaysLoaded` is now `1 << 1` (was 3) and `kMasterParticleSystem` is added as `1 << 0`; three renamed manager members change type and name (v20).

Moving a v14.1.0 project means the v17 dependency list (above) plus the source changes upstream marks as breaking between v15.0.0 and v17.0.0. The ones plugin code meets most often:

- REX comes from libxse/commonlib-shared. `REX::Singleton`, `REX::Enum` and `REX::EnumSet` are deprecated in favour of `REX::TSingleton`, `TEnum` and `TEnumSet`; `REX/REX/Setting.h` and `TSettingStore` are gone (`ISettingStore::Register` is `Add`); `REX::JSON` uses glaze.
- CMake `REX_OPTION_*` options are `COMMONLIB_INI` / `_JSON` / `_TOML` / `_RANDOM` (defines `COMMONLIB_OPTION_*`); each needs its vcpkg package (simpleini, glaze, toml11, xoshiro-cpp).
- `SKSE::InitInfo::logLevel` is `REX::ELogLevel`; spdlog formats with `std::format`, so a plugin that used `fmt::` directly must add fmt itself or switch to `std::format`.
- `IMessageBoxCallback::Run` is `operator()`; `PlayerRegionState::lastKnownWeatherRegion` is `currentRegion`; `BGSTerrainBlock` is `BGSTerrainChunk`; `BSPointerHandleManager::IsValid` is removed; many Actor, ActorState, movement, menu, Havok and renderer members and virtuals were renamed, retyped or moved behind `GetRuntimeData()` accessors.

The release notes of v15.0.0, v16.0.0 and v17.0.0 list every v15-v17 change; v18.0.0, v19.0.0 and v20.x list theirs. Forge's own template needed none of them at either move.
