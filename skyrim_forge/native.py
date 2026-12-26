from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .config import ForgeConfig
from .sdk import msvc_install_path, require_current
from .errors import SafetyError, ToolError, ValidationError
from .safety import require_approval, require_within
from .strictjson import load
from .tools import resolve_tool, run_process
from .util import atomic_write_text, json_dump, promote, safe_name, sha256_file, validate_semver

PLAN_SCHEMA = "skyrim-forge-native-plugin-plan/1"
STRATEGIES = {"address_library", "signature_scanning", "explicit_runtimes"}
PROJECT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
SOURCE_LOCK = json.loads((Path(__file__).resolve().parent / "references" / "NATIVE-SOURCE-LOCK.json").read_text(encoding="utf-8"))
COMMONLIB = SOURCE_LOCK["commonlibsse_ng"]
# A cold CommonLibSSE-NG source build alone takes ~16 minutes, longer than the 900s tool default.
NATIVE_BUILD_MIN_TIMEOUT = 3600


def _obj(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(f"{label} must be an object")
    return value


def _text(value: Any, label: str, *, required: bool = True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{label} must be a string")
    text = value.strip()
    if required and not text:
        raise ValidationError(f"{label} must not be empty")
    if any(char in text for char in "\r\n\x00"):
        raise ValidationError(f"{label} contains an unsafe character")
    return text


def _boolean(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationError(f"{label} must be a JSON boolean")
    return value


def _metadata_text(value: Any, label: str, *, required: bool = True) -> str:
    """Metadata that ends up inside a CommonLibSSE-generated C++ string literal.

    The pinned SDK writes NAME/AUTHOR/EMAIL into plugin.cpp as raw text inside
    "..."; CMake quoting cannot protect that. A quote or backslash is rejected
    here rather than producing malformed source later.
    """
    text = _text(value, label, required=required)
    for character in ('"', "\\"):
        if character in text:
            raise ValidationError(f"{label} cannot contain {character!r}: the pinned CommonLibSSE CMake helper interpolates it into C++ source")
    return text


def _numeric_version(value: str, label: str) -> str:
    # ASCII only: \d also accepts Arabic-Indic digits, which the SDK cannot parse.
    if not re.fullmatch(r"[0-9]+(\.[0-9]+){1,3}", value):
        raise ValidationError(f"{label} must be a dotted ASCII numeric version for CommonLibSSE: {value!r}")
    if any(int(part) > 65535 for part in value.split(".")):
        raise ValidationError(f"{label} component exceeds the CommonLibSSE uint16 range: {value!r}")
    return value


def validate_plan(data: Any) -> dict[str, Any]:
    root = _obj(data, "native plan")
    allowed = {"schema", "project", "display_name", "version", "author", "email", "description", "minimum_skse_version", "runtime_strategy", "compatible_runtimes", "struct_dependent", "log_name", "namespace"}
    unknown = set(root) - allowed
    if unknown:
        raise ValidationError(f"Unknown native plan fields: {sorted(unknown)}")
    if root.get("schema") != PLAN_SCHEMA:
        raise ValidationError(f"native plan schema must be {PLAN_SCHEMA!r}")
    project = _text(root.get("project"), "project")
    if not PROJECT_RE.fullmatch(project):
        raise ValidationError("project must be a C/C++ identifier using 1-64 ASCII letters, digits, or underscores")
    version = _text(root.get("version"), "version")
    validate_semver(version)
    minimum_skse = _numeric_version(_text(root.get("minimum_skse_version", "0.0.0"), "minimum_skse_version"), "minimum_skse_version")
    strategy = _text(root.get("runtime_strategy", "address_library"), "runtime_strategy")
    if strategy not in STRATEGIES:
        raise ValidationError(f"runtime_strategy must be one of {sorted(STRATEGIES)}")
    runtimes = root.get("compatible_runtimes", [])
    if not isinstance(runtimes, list) or not all(isinstance(item, str) for item in runtimes):
        raise ValidationError("compatible_runtimes must be a string array")
    runtimes = [item.strip() for item in runtimes]
    if len(runtimes) > 16:
        raise ValidationError("compatible_runtimes accepts at most 16 versions (CommonLibSSE limit)")
    for item in runtimes:
        _numeric_version(item, "compatible_runtimes entry")
    if len(runtimes) != len(set(runtimes)):
        raise ValidationError("compatible_runtimes contains duplicates")
    if strategy == "explicit_runtimes" and not runtimes:
        raise ValidationError("explicit_runtimes strategy requires compatible_runtimes")
    if strategy != "explicit_runtimes" and runtimes:
        raise ValidationError("compatible_runtimes may only be used with explicit_runtimes")
    namespace = _text(root.get("namespace", project), "namespace")
    if not PROJECT_RE.fullmatch(namespace):
        raise ValidationError("namespace must be a C++ identifier")
    return {
        "schema": PLAN_SCHEMA,
        "project": project,
        "display_name": _metadata_text(root.get("display_name", project), "display_name"),
        "version": version,
        "author": _metadata_text(root.get("author"), "author"),
        "email": _metadata_text(root.get("email", ""), "email", required=False),
        "description": _text(root.get("description"), "description"),
        "minimum_skse_version": minimum_skse,
        "runtime_strategy": strategy,
        "compatible_runtimes": runtimes,
        "struct_dependent": _boolean(root.get("struct_dependent", False), "struct_dependent"),
        "log_name": safe_name(_text(root.get("log_name", project), "log_name"), fallback=project),
        "namespace": namespace,
    }


BACKSLASH = chr(92)


def _cpp_string(value: str) -> str:
    """Quote one value as a C++ string literal. Used for every generated literal."""
    escaped = (value.replace(BACKSLASH, BACKSLASH * 2).replace('"', BACKSLASH + '"')
                    .replace(chr(10), BACKSLASH + 'n').replace(chr(13), BACKSLASH + 'r')
                    .replace(chr(9), BACKSLASH + 't'))
    return '"' + escaped + '"'


def _cmake_string(value: str) -> str:
    """Quote one value as a CMake argument.

    Backslash, quote and dollar need escaping; a semicolon is escaped so CMake
    cannot split the quoted value into a list. Newlines are already rejected.
    """
    escaped = (value.replace(BACKSLASH, BACKSLASH * 2).replace('"', BACKSLASH + '"')
                    .replace('$', BACKSLASH + '$').replace(';', BACKSLASH + ';'))
    return '"' + escaped + '"'


def _cmake_version(version: str) -> str:
    """CMake's project(VERSION) takes numeric components only; SemVer prerelease does not fit."""
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        raise ValidationError(f"version cannot be expressed as a CMake project version: {version!r}")
    return ".".join(match.groups())


def _cmake(plan: dict[str, Any]) -> str:
    opts = []
    strategy = plan["runtime_strategy"]
    if strategy == "address_library":
        opts.append("USE_ADDRESS_LIBRARY")
    elif strategy == "signature_scanning":
        opts.append("USE_SIGNATURE_SCANNING")
    else:
        opts.append("COMPATIBLE_RUNTIMES " + " ".join(plan["compatible_runtimes"]))
    if plan["struct_dependent"]:
        opts.append("STRUCT_DEPENDENT")
    opts.extend([
        f'NAME {_cmake_string(plan["display_name"])}',
        f'AUTHOR {_cmake_string(plan["author"])}',
        f'EMAIL {_cmake_string(plan["email"])}',
        f'VERSION {_cmake_string(_cmake_version(plan["version"]))}',
        f'MINIMUM_SKSE_VERSION {_cmake_string(plan["minimum_skse_version"])}',
        "SOURCES src/plugin.cpp",
    ])
    options_block = "\n    ".join(opts)
    return f'''cmake_minimum_required(VERSION 3.24)

# Static vcpkg libraries with the dynamic CRT, as upstream builds CommonLibSSE-NG. Must be set before project().
set(VCPKG_TARGET_TRIPLET "{COMMONLIB["vcpkg_triplet"]}" CACHE STRING "")
set(VCPKG_HOST_TRIPLET "{COMMONLIB["vcpkg_triplet"]}" CACHE STRING "")

project({plan["project"]} VERSION {_cmake_version(plan["version"])} LANGUAGES CXX)

# CommonLibSSE-NG (alandtse ng) is consumed as a source subdirectory pinned in the Forge SDK vault.
set(COMMONLIBSSE_NG_ROOT "" CACHE PATH "CommonLibSSE-NG source tree; run: forge sdk-install commonlibsse_ng --approve")
if(NOT EXISTS "${{COMMONLIBSSE_NG_ROOT}}/CMakeLists.txt")
    message(FATAL_ERROR "Set COMMONLIBSSE_NG_ROOT to a CommonLibSSE-NG checkout (Forge: <sdk-vault>/commonlibsse_ng)")
endif()
set(BUILD_TESTS OFF CACHE BOOL "Do not build CommonLibSSE-NG's own tests" FORCE)
# v17 links a downloaded prebuilt library on a clean tag in CI; build it here with the pinned toolchain instead.
set(COMMONLIB_PREBUILT OFF CACHE BOOL "Always compile CommonLibSSE-NG from the pinned source" FORCE)
# __FILE__ and std::source_location would carry the SDK vault, project and build folders (often under the
# user profile) into the DLL; forge release-validate refuses a DLL that names a user profile.
if(MSVC)
    foreach(forge_trim_root IN ITEMS "${{COMMONLIBSSE_NG_ROOT}}" "${{CMAKE_SOURCE_DIR}}" "${{CMAKE_BINARY_DIR}}")
        cmake_path(NATIVE_PATH forge_trim_root NORMALIZE forge_trim_native)
        add_compile_options("/d1trimfile:${{forge_trim_native}}")
    endforeach()
endif()
add_subdirectory("${{COMMONLIBSSE_NG_ROOT}}" CommonLibSSE EXCLUDE_FROM_ALL)
# A source build does not define the helper; including it again after a prebuilt build is harmless.
if(NOT COMMAND add_commonlibsse_plugin)
    include("${{COMMONLIBSSE_NG_ROOT}}/cmake/CommonLibSSE.cmake")
endif()

add_commonlibsse_plugin(${{PROJECT_NAME}}
    {options_block}
)
target_compile_features(${{PROJECT_NAME}} PRIVATE cxx_std_23)
target_precompile_headers(${{PROJECT_NAME}} PRIVATE src/PCH.h)

if(NOT DEFINED FORGE_OUTPUT_ROOT OR FORGE_OUTPUT_ROOT STREQUAL "")
    message(FATAL_ERROR "FORGE_OUTPUT_ROOT must point to a Forge workspace staging directory")
endif()
set(FORGE_PLUGIN_DIR "${{FORGE_OUTPUT_ROOT}}/SKSE/Plugins")
add_custom_command(TARGET ${{PROJECT_NAME}} POST_BUILD
    COMMAND "${{CMAKE_COMMAND}}" -E make_directory "${{FORGE_PLUGIN_DIR}}"
    COMMAND "${{CMAKE_COMMAND}}" -E copy_if_different "$<TARGET_FILE:${{PROJECT_NAME}}>" "${{FORGE_PLUGIN_DIR}}/$<TARGET_FILE_NAME:${{PROJECT_NAME}}>"
    VERBATIM
)
'''


def _plugin_cpp(plan: dict[str, Any]) -> str:
    namespace = plan["namespace"]
    return f'''#include "PCH.h"

namespace {namespace}
{{
    void OnMessage(SKSE::MessagingInterface::Message* message)
    {{
        if (message == nullptr) {{
            return;
        }}
        if (message->type == SKSE::MessagingInterface::kDataLoaded) {{
            logger::info("Data loaded. Register data-dependent hooks and event sinks here.");
        }}
    }}
}}

SKSEPluginLoad(const SKSE::LoadInterface* skse)
{{
    SKSE::Init(skse);
    auto path = logger::log_directory();
    if (!path) {{
        return false;
    }}
    *path /= {_cpp_string(plan['log_name'] + ".log")};
    auto sink = std::make_shared<spdlog::sinks::basic_file_sink_mt>(path->string(), true);
    auto log = std::make_shared<spdlog::logger>("global log", std::move(sink));
    spdlog::set_default_logger(std::move(log));
    spdlog::set_pattern("[%Y-%m-%d %H:%M:%S.%e] [%l] %v");
    spdlog::set_level(spdlog::level::info);
    spdlog::flush_on(spdlog::level::info);

    auto* messaging = SKSE::GetMessagingInterface();
    if (messaging == nullptr || !messaging->RegisterListener({namespace}::OnMessage)) {{
        logger::critical("Failed to register SKSE messaging listener");
        return false;
    }}
    logger::info({_cpp_string(plan['display_name'] + " " + plan['version'] + " loaded")});
    return true;
}}
'''


def _pch() -> str:
    return '''#pragma once

#include "RE/Skyrim.h"
#include "SKSE/SKSE.h"

#include <spdlog/sinks/basic_file_sink.h>

using namespace std::literals;
namespace logger = SKSE::log;
'''


def scaffold(plan_path: Path, output_dir: Path, workspace_root: Path, *, approved: bool) -> dict[str, Any]:
    require_approval(approved, "native plugin project scaffold")
    plan = validate_plan(load(plan_path))
    target = require_within(output_dir, workspace_root)
    if target.exists():
        raise SafetyError(f"Refusing to overwrite native project: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    transaction = Path(tempfile.mkdtemp(prefix=f".{target.name}.native-", dir=target.parent))
    staged = transaction / target.name
    try:
        (staged / "src").mkdir(parents=True)
        atomic_write_text(staged / "CMakeLists.txt", _cmake(plan))
        atomic_write_text(staged / "src" / "PCH.h", _pch())
        atomic_write_text(staged / "src" / "plugin.cpp", _plugin_cpp(plan))
        json_dump(staged / "native-plan.normalized.json", plan)
        json_dump(staged / "vcpkg.json", {"$schema": "https://raw.githubusercontent.com/microsoft/vcpkg-tool/main/docs/vcpkg.schema.json", "name": plan["project"].replace("_", "-").casefold(), "version-string": plan["version"], "dependencies": COMMONLIB["vcpkg_dependencies"]})
        json_dump(staged / "vcpkg-configuration.json", {"default-registry": {"kind": "git", "repository": COMMONLIB["vcpkg_default_registry"], "baseline": COMMONLIB["vcpkg_baseline"]}})
        atomic_write_text(staged / ".gitignore", "build/\nout/\n.vs/\n*.user\n")
        atomic_write_text(staged / "README.md", f'''# {plan["display_name"]}

{plan["description"]}

This CommonLibSSE-NG project was generated by Skyrim Forge against the pinned maintained library (alandtse ng {COMMONLIB["tag"]}). Configure with `-DCOMMONLIBSSE_NG_ROOT=<sdk-vault>/commonlibsse_ng`. Build output is refused unless `FORGE_OUTPUT_ROOT` points to a staging directory. Do not deploy directly to Skyrim Data from a build script.

Runtime strategy: `{plan["runtime_strategy"]}`. Struct-dependent: `{str(plan["struct_dependent"]).lower()}`.
''')
        report = audit_project(staged)
        if report["result"] != "PASS":
            raise ValidationError(f"Generated native project failed audit: {report['errors']}")
        promote(staged, target)
    finally:
        shutil.rmtree(transaction, ignore_errors=True)
    return {"result": "PASS", "output": str(target), "plan": plan, "audit": report, "source_lock": SOURCE_LOCK}


def audit_project(project_root: Path) -> dict[str, Any]:
    root = project_root.resolve(strict=True)
    errors: list[str] = []
    warnings: list[str] = []
    required = [root / "CMakeLists.txt", root / "vcpkg.json", root / "vcpkg-configuration.json", root / "src" / "plugin.cpp", root / "src" / "PCH.h"]
    for path in required:
        if not path.is_file():
            errors.append(f"Missing native project file: {path.relative_to(root)}")
    if errors:
        return {"result": "FAIL", "errors": errors, "warnings": warnings}
    try:
        cmake, cpp, registry = (path.read_text(encoding="utf-8-sig") for path in (required[0], required[3], required[2]))
    except UnicodeDecodeError as exc:
        return {"result": "FAIL", "errors": [f"a native project file is not UTF-8 text: {exc}"], "warnings": warnings}
    if "add_commonlibsse_plugin" not in cmake:
        errors.append("CMake project does not use add_commonlibsse_plugin")
    strategies = sum(token in cmake for token in ("USE_ADDRESS_LIBRARY", "USE_SIGNATURE_SCANNING", "COMPATIBLE_RUNTIMES"))
    if strategies != 1:
        errors.append("CMake project must choose exactly one runtime compatibility strategy")
    if "FORGE_OUTPUT_ROOT" not in cmake or "FATAL_ERROR" not in cmake:
        errors.append("CMake project does not enforce Forge staging output")
    if re.search(r"(?:Skyrim Special Edition|\\Data|/Data)[\\/\"]", cmake, flags=re.I):
        errors.append("CMake project appears to deploy directly to a live game Data path")
    for token in ("SKSEPluginLoad", "SKSE::Init", "GetMessagingInterface", "RegisterListener", "kDataLoaded"):
        if token not in cpp:
            errors.append(f"Native entry point is missing required lifecycle token: {token}")
    if re.search(r"REL::Relocation\s*<[^>]+>\s*\([^)]*0x[0-9A-Fa-f]+", cpp):
        warnings.append("Source contains an apparent hardcoded relocation address; verify the runtime strategy and signature/address-library evidence")
    if "colorglass" in registry.casefold():
        warnings.append("vcpkg-configuration.json resolves CommonLibSSE-NG through the frozen colorglass registry (CharmedBaryon lineage); the maintained library is alandtse/CommonLibSSE-NG in the Forge SDK vault")
    if "std::thread" in cpp or "CreateThread" in cpp:
        warnings.append("Source starts a thread; review shutdown, synchronization, and game-thread API access")
    if "SKSE::AllocTrampoline" in cpp and "SKSE::GetTrampoline" not in cpp:
        warnings.append("Trampoline allocation is present without an obvious trampoline acquisition")
    return {"result": "PASS" if not errors else "FAIL", "root": str(root), "errors": errors, "warnings": warnings, "evidence": "Static CommonLibSSE-NG project audit. Compilation and Skyrim runtime testing remain separate."}


def audit_binary(path: Path) -> dict[str, Any]:
    target = path.resolve(strict=True)
    data = target.read_bytes()
    errors: list[str] = []
    if len(data) < 0x100 or data[:2] != b"MZ":
        raise ValidationError(f"Not a Windows PE binary: {target}")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_offset + 24 > len(data) or data[pe_offset:pe_offset + 4] != b"PE\0\0":
        raise ValidationError(f"Invalid PE header: {target}")
    machine, sections, timestamp, _, _, opt_size, characteristics = struct.unpack_from("<HHIIIHH", data, pe_offset + 4)
    optional_magic = struct.unpack_from("<H", data, pe_offset + 24)[0] if pe_offset + 26 <= len(data) else 0
    if machine != 0x8664:
        errors.append(f"Expected x86-64 machine 0x8664, got 0x{machine:04X}")
    if optional_magic != 0x20B:
        errors.append(f"Expected PE32+ optional header, got 0x{optional_magic:04X}")
    if not characteristics & 0x2000:
        errors.append("PE file is not marked as a DLL")
    imports: list[str] = []
    try:
        # Pure-Python import table; objdump is not guaranteed on a modder's machine.
        from .skse_pe import PEImage
        imports = sorted({row["dll"].casefold() for row in PEImage(data).imports()})
    except ValidationError:
        imports = []
    return {"result": "PASS" if not errors else "FAIL", "path": str(target), "sha256": sha256_file(target), "size": len(data), "machine": f"0x{machine:04X}", "architecture": "PE32+" if optional_magic == 0x20B else "unknown", "sections": sections, "timestamp": timestamp, "dll_characteristic": bool(characteristics & 0x2000), "imports": imports, "errors": errors, "limitations": ["Static PE inspection does not prove SKSE loadability or coexistence with other native plugins."]}


def _commonlib_root(config: ForgeConfig) -> Path:
    from .sdk import load_lock
    pinned = next(item for item in load_lock()["sdks"] if item["id"] == COMMONLIB["sdk_id"])
    if pinned["commit"] != COMMONLIB["commit"]:
        raise ValidationError("NATIVE-SOURCE-LOCK.json and SDK-LOCK.json pin different CommonLibSSE-NG commits")
    return require_current(config, COMMONLIB["sdk_id"])


def _msvc_environment() -> dict[str, str]:
    """Import the Visual C++ x64 environment so Ninja finds cl.exe when Forge is not started from a Developer shell."""
    install = msvc_install_path() if os.name == "nt" else ""
    script = Path(install, "VC", "Auxiliary", "Build", "vcvars64.bat") if install else None
    if not script or not script.is_file():
        return {}
    # One raw command line: list2cmdline would mangle the nested quotes cmd needs around a path with spaces.
    done = subprocess.run(f'cmd.exe /d /v:off /s /c ""{script}" >nul && set"', capture_output=True, text=True, encoding="oem", errors="replace", timeout=120, check=False)
    if done.returncode:
        raise ToolError(f"Could not load the Visual C++ environment from {script}")
    pairs = (line.partition("=") for line in done.stdout.splitlines())
    return {key: value for key, sep, value in pairs if sep and key and not key.startswith("=")}


def _failure(step: str, log: Path) -> ToolError:
    """The compiler's own error lines in the message; the whole output is in the log file beside the build."""
    text = log.read_text(encoding="utf-8")
    lines = list(dict.fromkeys(line.strip()[:400] for line in text.splitlines()
                               if re.search(r"(?i)\berror\b[ :]|unresolved external|CMake Error", line)))
    shown = lines[:15] or [line.strip()[:400] for line in text.splitlines() if line.strip()][-15:]
    more = f"\n... {len(lines) - 15} more error lines" if len(lines) > 15 else ""
    return ToolError(f"{step} failed; full output in {log}\n" + "\n".join(shown) + more)


def build_project(config: ForgeConfig, project_root: Path, output_root: Path, *, approved: bool, configuration: str = "Release") -> dict[str, Any]:
    require_approval(approved, "native plugin build")
    project = project_root.resolve(strict=True)
    audit = audit_project(project)
    if audit["result"] != "PASS":
        raise ValidationError(f"Native project audit failed: {audit['errors']}")
    if configuration not in {"Debug", "RelWithDebInfo", "Release", "MinSizeRel"}:
        raise ValidationError("Unsupported CMake build configuration")
    _, cmake = resolve_tool(config, "cmake", require_pin=True)
    _, vcpkg = resolve_tool(config, "vcpkg", require_pin=True)
    commonlib = _commonlib_root(config)
    output = require_within(output_root, config.workspace_root)
    if output.exists() and any(output.iterdir()):
        raise SafetyError(f"Refusing non-empty native build output: {output}")
    output.mkdir(parents=True, exist_ok=True)
    build_dir = output / "build"
    stage_dir = output / "stage"
    toolchain = vcpkg.parent / "scripts" / "buildsystems" / "vcpkg.cmake"
    if not toolchain.is_file():
        raise FileNotFoundError(f"vcpkg toolchain file not found beside configured vcpkg: {toolchain}")
    arguments = ["-S", str(project), "-B", str(build_dir), f"-DCMAKE_TOOLCHAIN_FILE={toolchain}", f"-DFORGE_OUTPUT_ROOT={stage_dir}", f"-DCOMMONLIBSSE_NG_ROOT={commonlib}"]
    ninja = config.tools.get("ninja")
    parallel: list[str] = []
    if ninja and ninja.executable:
        _, ninja_path = resolve_tool(config, "ninja", require_pin=True)
        arguments.extend(["-G", "Ninja", f"-DCMAKE_MAKE_PROGRAM={ninja_path}", f"-DCMAKE_BUILD_TYPE={configuration}"])
    elif os.name == "nt":
        # Visual Studio's generator compiles one file at a time unless MSBuild is told otherwise.
        parallel = ["--", "/m", "/p:UseMultiToolTask=true", "/p:EnforceProcessCountAcrossBuilds=true"]
    environment = {**_msvc_environment(), "VCPKG_DISABLE_METRICS": "1"}
    timeout = max(config.tools["cmake"].timeout_seconds, NATIVE_BUILD_MIN_TIMEOUT)
    configure = run_process(cmake, arguments, cwd=output, timeout_seconds=timeout, environment=environment, log=output / "configure.log")
    if configure["returncode"] != 0:
        raise _failure("CMake configure", output / "configure.log")
    build = run_process(cmake, ["--build", str(build_dir), "--config", configuration, *parallel],
                        cwd=output, timeout_seconds=timeout, environment=environment, log=output / "build.log")
    if build["returncode"] != 0:
        raise _failure("CMake build", output / "build.log")
    dlls = sorted((stage_dir / "SKSE" / "Plugins").glob("*.dll")) if (stage_dir / "SKSE" / "Plugins").is_dir() else []
    if len(dlls) != 1:
        raise ToolError(f"Expected exactly one staged SKSE DLL; found {len(dlls)}")
    binary = audit_binary(dlls[0])
    if binary["result"] != "PASS":
        raise ToolError(f"Built DLL failed PE audit: {binary['errors']}")
    return {"result": "PASS", "project_audit": audit, "configure": configure, "build": build, "stage": str(stage_dir), "binary": binary}


def self_test() -> dict[str, Any]:
    plan = {
        "schema": PLAN_SCHEMA, "project": "ForgeSelfTest", "display_name": "Forge Self Test",
        "version": "1.0.0", "author": "Skyrim Forge", "email": "", "description": "Native scaffold self-test",
        "minimum_skse_version": "0.0.0", "runtime_strategy": "address_library",
        "compatible_runtimes": [], "struct_dependent": False,
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td); work = root / "work"; work.mkdir(); plan_path = root / "plan.json"; json_dump(plan_path, plan)
        try:
            report = scaffold(plan_path, work / "project", work, approved=True)
            passed = report["result"] == "PASS" and audit_project(work / "project")["result"] == "PASS"
        except Exception as exc:
            return {"result": "FAIL", "error": str(exc)}
    return {"result": "PASS" if passed else "FAIL", "assertions": {"scaffold_and_audit": passed}}
