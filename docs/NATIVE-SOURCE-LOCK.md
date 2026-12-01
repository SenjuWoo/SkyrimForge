# Native source lock

Forge native project generation is pinned to the maintained [alandtse/CommonLibSSE-NG](https://github.com/alandtse/CommonLibSSE-NG) `ng` lineage (v17.0.0, commit `0048f73`), its dependency manifest and the vcpkg registry baseline in `references/NATIVE-SOURCE-LOCK.json`. The same commit is pinned in `references/SDK-LOCK.json`; a test fails if the two disagree.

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

`references/SDK-LOCK.json` pins the SDK sources an AI needs to write or rework a native plugin, each by full commit SHA: the maintained [alandtse/CommonLibSSE-NG](https://github.com/alandtse/CommonLibSSE-NG) `ng` lineage (v17.0.0, SE+AE+VR), vcpkg, and optional reference lineages (libxse/commonlibsse, powerof3/CommonLibSSE `dev`, the libxse NG template). `forge sdk-status` reports each as `absent`, `current`, `modified`, `mismatch`, `incomplete` or `unknown`; `forge sdk-install [ids] [--all] --approve` fetches missing ones into `<tool vault parent>/sdk-vault`, verifies the fetched HEAD equals the pin, and refuses to overwrite a directory that is not the clean pinned commit. A clean checkout of an earlier pin is not overwritten either: it is renamed to `<id>.pin-<first 12 hex of its commit>` and the new pin is fetched beside it. `--bootstrap` additionally runs vcpkg's own bootstrap script once. Installation is CLI-only by design: the MCP surface reports SDK state through `forge_toolchain_status` but cannot download. Public releases carry no SDK source.

`native-scaffold` generates a CMake project that consumes the vault copy with `add_subdirectory(${COMMONLIBSSE_NG_ROOT})` (tests off, `COMMONLIB_PREBUILT OFF` so v17 never links a downloaded library, `add_commonlibsse_plugin` included explicitly when the source build has not defined it) and a vcpkg manifest listing the dependencies locked here. `native-build` passes `-DCOMMONLIBSSE_NG_ROOT` only when the vault checkout is the clean pinned commit, imports the Visual C++ x64 environment so Ninja finds `cl.exe` outside a Developer shell, and allows at least 3600 seconds because a cold library build takes about sixteen minutes. The superseded colorglass/CharmedBaryon lineage is no longer generated; `native-audit` warns (does not fail) on a project that still resolves it, so old plugins can still be audited and reworked.

**Build proof for v17.0.0 (2026-12-01, Windows 11, MSVC 19.52.37029.0, CMake 4.5.0-rc1, Ninja, vcpkg tool 2026-09-26 with registry baseline `00c5775`):** `forge native-scaffold` then `forge native-build --approve` itself, run end to end with an isolated config, configured and compiled 546/546 steps against the clean v17.0.0 vault checkout with no source changes to the template. vcpkg installed directxmath, directxtk, rapidcsv 8.99, spdlog 1.17.0 and xbyak 7.28 under `x64-windows-static-md` (no fmt); commonlib-shared `def5f6c` was fetched by SHA512 and built as `commonlib-shared.lib`; the configure log has no prebuilt line. The DLL `ForgeProbe17.dll` (489,472 bytes, sha256 `1721f11d...`) passes `native-binary-audit` (x64 PE32+), exports `SKSEPlugin_Load`, `SKSEPlugin_Query` and `SKSEPlugin_Version`, and imports only Windows, UCRT and VC runtime DLLs. No DLL was loaded in Skyrim.

**Earlier build proof for v14.1.0 (2026-10-27, Windows 11, MSVC 19.51.36260.0, CMake 4.5.0-rc1, Ninja, vcpkg 2026.10.16):** a Forge-scaffolded probe plugin configured and compiled 525/525 steps with zero compiler errors against the pinned vault checkout, installed the 11 locked dependencies under `x64-windows-static-md` from the baseline registry, and produced `SKSE/Plugins/ForgeProbePlugin.dll` (551,936 bytes) that exports `SKSEPlugin_Load`, `SKSEPlugin_Query` and `SKSEPlugin_Version`, imports only Windows and CRT DLLs, and passes `native-binary-audit` as an x64 PE32+ DLL. The build was run by hand with the arguments `native-build` assembles, because Forge's `allow_external_processes` switch was off; `native-build` itself, including its imported Visual C++ environment, has not been run end to end. No DLL was loaded in Skyrim.

## Upgrading from v14.1.0 (Forge 6.13.x scaffolds)

The v14.1.0 route stays available: `sdk-install` keeps that checkout as `<sdk-vault>/commonlibsse_ng.pin-896f6d02e465`, and `previous_pin` in `references/NATIVE-SOURCE-LOCK.json` records its commit and dependency list (it adds fmt, nlohmann-json, simpleini and toml11). Point `-DCOMMONLIBSSE_NG_ROOT` at it to keep building an old project unchanged.

Moving a project to v17 means the v17 dependency list (above) plus the source changes upstream marks as breaking between v15.0.0 and v17.0.0. The ones plugin code meets most often:

- REX comes from libxse/commonlib-shared. `REX::Singleton`, `REX::Enum` and `REX::EnumSet` are deprecated in favour of `REX::TSingleton`, `TEnum` and `TEnumSet`; `REX/REX/Setting.h` and `TSettingStore` are gone (`ISettingStore::Register` is `Add`); `REX::JSON` uses glaze.
- CMake `REX_OPTION_*` options are `COMMONLIB_INI` / `_JSON` / `_TOML` / `_RANDOM` (defines `COMMONLIB_OPTION_*`); each needs its vcpkg package (simpleini, glaze, toml11, xoshiro-cpp).
- `SKSE::InitInfo::logLevel` is `REX::ELogLevel`; spdlog formats with `std::format`, so a plugin that used `fmt::` directly must add fmt itself or switch to `std::format`.
- `IMessageBoxCallback::Run` is `operator()`; `PlayerRegionState::lastKnownWeatherRegion` is `currentRegion`; `BGSTerrainBlock` is `BGSTerrainChunk`; `BSPointerHandleManager::IsValid` is removed; many Actor, ActorState, movement, menu, Havok and renderer members and virtuals were renamed, retyped or moved behind `GetRuntimeData()` accessors.

The release notes of v15.0.0, v16.0.0 and v17.0.0 list every change. Forge's own template needed none of them.
