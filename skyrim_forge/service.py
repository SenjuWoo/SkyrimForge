from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Callable

from .config import ForgeConfig, configure_value, default_plugins_file, load_config, save_config
from .errors import ApprovalError, SafetyError, ValidationError
from .strictjson import dumps, load
from .version import VERSION
from .safety import require_approval, require_read, require_within
from .util import atomic_write_text


def _lazy(module: str, name: str) -> Callable[..., Any]:
    """Stand-in for `from .module import name` that imports the module on first call.

    Importing every subsystem up front cost ~135 ms on each `forge` start, including
    `version`, `--help` and usage errors. The stand-in keeps the module-level name (so
    `mock.patch("skyrim_forge.service.<name>")` still works) and forwards the call unchanged.
    """
    def call(*args: Any, **kwargs: Any) -> Any:
        return getattr(import_module(f".{module}", __package__), name)(*args, **kwargs)
    call.__name__ = call.__qualname__ = name
    call.__module__ = f"{__package__}.{module}"
    return call


inspect_archive = _lazy("archive", "inspect_archive")
recommend_architecture = _lazy("architecture", "recommend")
knowledge_lookup = _lazy("knowledge", "lookup")
knowledge_status = _lazy("knowledge", "status")
compare_reports = _lazy("performance", "compare_reports")
performance_metrics = _lazy("performance", "metrics")
presentmon_csv = _lazy("performance", "presentmon_csv")
quality_audit = _lazy("quality", "audit")
quality_plan = _lazy("quality", "plan")
audio_create_fuz = _lazy("audio", "create_fuz")
audio_extract_fuz = _lazy("audio", "extract_fuz")
audio_inspect = _lazy("audio", "inspect")
validate_voice_tree = _lazy("audio", "validate_voice_tree")
texture_generate = _lazy("textures", "generate")
texture_inspect = _lazy("textures", "inspect")
install_schedule = _lazy("maintenance", "install_schedule")
remove_schedule = _lazy("maintenance", "remove_schedule")
maintenance_run = _lazy("maintenance", "run")
schedule_status = _lazy("maintenance", "schedule_status")
run_job = _lazy("automation", "run_job")
validate_job = _lazy("automation", "validate_job")
get_capability = _lazy("capabilities", "get_capability")
capability_registry = _lazy("capabilities", "registry")
discover_tools = _lazy("environment", "discover_tools")
doctor = _lazy("environment", "doctor")
lint_paths = _lazy("frameworks", "lint_paths")
framework_self_test = _lazy("frameworks", "self_test")
build_framework = _lazy("framework_builder", "build")
validate_framework_plan = _lazy("framework_builder", "validate_plan")
build_fomod = _lazy("fomod", "build_fomod")
fomod_self_test = _lazy("fomod", "self_test")
simulate_plan = _lazy("fomod", "simulate_plan")
validate_fomod = _lazy("fomod", "validate_fomod")
validate_fomod_plan = _lazy("fomod", "validate_plan")
write_scaffold = _lazy("fomod", "write_scaffold")
find_records = _lazy("conflicts", "find_records")
mo2_sources = _lazy("conflicts", "mo2_sources")
resolve_load_order = _lazy("conflicts", "resolve_load_order")
parse_plugins_file = _lazy("loadorder", "parse_plugins_file")
build_seq = _lazy("seq", "build_seq")
inspect_mod_directory = _lazy("modtree", "inspect_mod_directory")
audit_native_binary = _lazy("native", "audit_binary")
audit_native_project = _lazy("native", "audit_project")
build_native_project = _lazy("native", "build_project")
scaffold_native = _lazy("native", "scaffold")
validate_native_plan = _lazy("native", "validate_plan")
analyze_sources = _lazy("papyrus", "analyze_sources")
compile_scripts = _lazy("papyrus", "compile_scripts")
audit_nexus_plan = _lazy("nexus", "audit_plan")
build_publication_bundle = _lazy("nexus", "build_publication_bundle")
load_nexus_plan = _lazy("nexus", "load_and_validate_plan")
nexus_policy_status = _lazy("nexus", "policy_status")
render_mod_page = _lazy("nexus", "render_mod_page")
nexus_changelog_entry = _lazy("nexus", "nexus_changelog_entry")
nexus_self_test = _lazy("nexus", "self_test")
write_nexus_scaffold = _lazy("nexus", "write_scaffold")
inspect_plugin_header = _lazy("plugin_header", "inspect_plugin_header")
build_plugin = _lazy("plugin_writer", "build_plugin")
validate_plan = _lazy("plugin_writer", "validate_plan")
query_records = _lazy("records", "query_records")
build_release = _lazy("release", "build_release")
validate_release_tree = _lazy("release", "validate_release_tree")
sdk_install = _lazy("sdk", "sdk_install")
sdk_status = _lazy("sdk", "sdk_status")
pe_audit_imports = _lazy("skse_pe", "audit_imports")
pe_inspect = _lazy("skse_pe", "inspect")
pe_verify_reproducible = _lazy("skse_pe", "verify_reproducible")
correlate_framework_logs = _lazy("telemetry", "correlate")
tool_status = _lazy("tools", "tool_status")
resolve_tool = _lazy("tools", "resolve_tool")
scan_tool_source = _lazy("toolchain", "scan_tool_source")
import_tool = _lazy("toolchain", "import_tool")
import_all_tools = _lazy("toolchain", "import_all_tools")
configure_existing_tool = _lazy("toolchain", "configure_existing_tool")
resolve_capability = _lazy("toolchain", "resolve_capability")
toolchain_status = _lazy("toolchain", "toolchain_status")
reuse_reverse_tools = _lazy("toolchain", "reuse_reverse_tools")
bsarch_info = _lazy("tool_adapters", "bsarch_info")
bsarch_unpack = _lazy("tool_adapters", "bsarch_unpack")
bsarch_pack = _lazy("tool_adapters", "bsarch_pack")
deadmesh_scan = _lazy("tool_adapters", "deadmesh_scan")
champollion_decompile = _lazy("tool_adapters", "champollion_decompile")
synthesis_run = _lazy("tool_adapters", "synthesis_run")
sandbox_test_install = _lazy("vfs_sandbox", "test_install")


def plain(value: Any) -> Any:
    if is_dataclass(value):
        return {key: plain(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    return value


class ForgeService:
    def __init__(self, config: ForgeConfig | None = None):
        self.config = config or load_config()

    def _read(self, path: str) -> Path:
        return require_read(Path(path), self.config.allowed_read_roots)

    def version(self) -> dict[str, Any]:
        return {"product": "Skyrim Forge", "version": VERSION}

    def doctor(self) -> dict[str, Any]:
        return doctor(self.config)

    def config_show(self) -> dict[str, Any]:
        return plain(self.config)

    def config_set(self, key: str, value: str) -> dict[str, Any]:
        configure_value(self.config, key, value)
        return {"result": "PASS", "config": str(self.config.config_path), "key": key, "value": value}

    def discover(self) -> dict[str, Any]:
        return {"found": discover_tools(self.config)}

    def tool_status(self, name: str) -> dict[str, Any]:
        return tool_status(self.config, name)

    def plugin_info(self, path: str) -> dict[str, Any]:
        return {"header": plain(inspect_plugin_header(self._read(path))), "evidence": "Header inspection only. Semantic and runtime validation not performed."}

    def record_query(self, path: str, signature: str = "", editor_id: str = "", form_id: str = "", limit: int = 5000) -> dict[str, Any]:
        parsed = int(form_id, 0) if form_id else None
        return query_records(self._read(path), signature=signature, editor_id=editor_id, form_id=parsed, limit=limit)

    def plugins(self, path: str | None = None) -> dict[str, Any]:
        target = Path(path) if path else self.config.plugins_file
        if target is None:
            return {"result": "INCOMPLETE", "message": "plugins_file is not configured"}
        return {"path": str(target), "plugins": plain(parse_plugins_file(require_read(target, self.config.allowed_read_roots)))}

    def _load_order(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None) -> dict[str, Any]:
        if not mo2_instance and not plugins_file:
            # Nothing named: the configured sources, then the game's own list.
            mo2_instance = str(self.config.mo2_instance) if self.config.mo2_instance else None
            named = self.config.plugins_file or default_plugins_file()
            if not mo2_instance and named:
                plugins_file = str(named)
                if not roots and self.config.skyrim_data:
                    roots = [str(self.config.skyrim_data)]
        if mo2_instance:
            source = mo2_sources(self._read(mo2_instance))
            plugins, search = source["plugins_file"], source["roots"]
            for top in source["top_roots"]:
                self._read(str(top))
            if plugins is None:
                raise ValidationError(f"No plugins.txt or loadorder.txt in profile {source['profile_dir']}")
        else:
            if not plugins_file:
                raise ValidationError("No load order: give mo2_instance or plugins_file, or set one with `forge config-set plugins_file <path>`")
            plugins, search = self._read(plugins_file), [self._read(root) for root in (roots or [])]
            if not search:
                raise ValidationError("plugins_file needs at least one root (a Data folder or mod folder): pass --root, or set it with `forge config-set skyrim_data <path>`")
        return resolve_load_order(plugins, search)

    def load_order(self, mo2_instance: str | None = None, plugins_file: str | None = None, roots: list[str] | None = None) -> dict[str, Any]:
        order = self._load_order(mo2_instance, plugins_file, roots)
        rows = [{"position": i, "load_index": p.load_index, "plugin": p.name, "kind": "light" if p.is_light else "master" if p.is_master else "full",
                 "masters": p.masters, "path": str(p.path)} for i, p in enumerate(order["plugins"])]
        return {"result": "PASS", "full": order["full"], "light": order["light"], "missing": order["missing"], "plugins": rows,
                "evidence": "Resolved from the profile's plugin list and the first file found along the search roots; official masters first, ESM-flagged files ahead of the rest."}

    def record_conflicts(self, mo2_instance: str | None = None, plugins_file: str | None = None, roots: list[str] | None = None, editor_id: str = "",
                         form_key: str = "", signature: str = "", exact: bool = True, only_plugins: list[str] | None = None, limit: int = 20, dump: bool = False) -> dict[str, Any]:
        if not 1 <= limit <= 500:
            raise ValidationError("limit must be from 1 to 500")
        return find_records(self._load_order(mo2_instance, plugins_file, roots), editor_id=editor_id, form_key=form_key, signature=signature, exact=exact,
                            only_plugins={name.casefold() for name in only_plugins} if only_plugins else None, limit=limit, dump=dump)

    def seq_build(self, plugin: str, output_root: str, approved: bool) -> dict[str, Any]:
        return build_seq(self._read(plugin), require_within(Path(output_root), self.config.workspace_root), approved=approved)

    def archive(self, path: str) -> dict[str, Any]:
        target = self._read(path)
        if target.suffix.casefold() in {".bsa", ".ba2"}:
            return bsarch_info(self.config, target)
        seven_zip=self.config.seven_zip
        if seven_zip and self.config.tools["archive"].executable == seven_zip:
            _,seven_zip=resolve_tool(self.config,"archive",require_pin=True)
        return plain(inspect_archive(target, seven_zip=seven_zip, allow_external=self.config.allow_external_processes))

    def tool_scan(self, source: str) -> dict[str, Any]:
        return scan_tool_source(self._read(source))

    def tool_import(self, source: str, identifier: str, approved: bool, digest: str | None = None) -> dict[str, Any]:
        return import_tool(self.config, self._read(source), identifier, approved=approved, digest=digest)

    def tool_import_all(self, source: str, approved: bool, include_gui: bool = False) -> dict[str, Any]:
        return import_all_tools(self.config, self._read(source), approved=approved, include_gui=include_gui)

    def tool_configure(self, identifier: str, executable: str, approved: bool) -> dict[str, Any]:
        return configure_existing_tool(self.config, identifier, self._read(executable), approved=approved)

    def tool_reuse_reverse(self, approved: bool, pointer: str | None = None) -> dict[str, Any]:
        return reuse_reverse_tools(self.config, approved=approved, pointer=Path(pointer) if pointer else None)

    def tool_resolve(self, capability: str) -> dict[str, Any]:
        return resolve_capability(self.config, capability)

    def toolchain_status(self) -> dict[str, Any]:
        return toolchain_status(self.config)

    def sdk_status(self) -> dict[str, Any]:
        return sdk_status(self.config)

    def sdk_install(self, ids: list[str], approved: bool, everything: bool = False, bootstrap: bool = False) -> dict[str, Any]:
        return sdk_install(self.config, ids, approved=approved, everything=everything, bootstrap=bootstrap)

    def bsarch_info(self, archive: str, dump: bool = False) -> dict[str, Any]:
        return bsarch_info(self.config, self._read(archive), dump=dump)

    def bsarch_unpack(self, archive: str, output_dir: str, approved: bool) -> dict[str, Any]:
        return bsarch_unpack(self.config, self._read(archive), Path(output_dir), approved=approved)

    def bsarch_pack(self, source_dir: str, output_archive: str, approved: bool, compress: bool = True) -> dict[str, Any]:
        return bsarch_pack(self.config, Path(source_dir), Path(output_archive), approved=approved, compress=compress)

    def deadmesh_scan(self, source: str, output_report: str, approved: bool, scan_bsa: bool = True) -> dict[str, Any]:
        return deadmesh_scan(self.config, self._read(source), Path(output_report), approved=approved, scan_bsa=scan_bsa)

    def champollion_decompile(self, pex: str, output_dir: str, approved: bool, recursive: bool = False) -> dict[str, Any]:
        return champollion_decompile(self.config, self._read(pex), Path(output_dir), approved=approved, recursive=recursive)

    def synthesis_run(self, pipeline_settings: str, output_dir: str, approved: bool, data_folder: str | None = None, load_order: str | None = None, profile: str = "", target_runtime: str = "") -> dict[str, Any]:
        return synthesis_run(self.config, self._read(pipeline_settings), Path(output_dir), approved=approved, data_folder=self._read(data_folder) if data_folder else None, load_order=self._read(load_order) if load_order else None, profile=profile, target_runtime=target_runtime)

    def mod_tree(self, path: str) -> dict[str, Any]:
        return plain(inspect_mod_directory(self._read(path), self.config.max_scan_files))

    def capabilities(self, identifier: str | None = None) -> dict[str, Any]:
        return get_capability(identifier) if identifier else capability_registry()

    def lint(self, paths: list[str]) -> dict[str, Any]:
        return lint_paths([self._read(path) for path in paths])

    def framework_plan_validate(self, plan: str) -> dict[str, Any]:
        return {"result": "PASS", "plan": validate_framework_plan(load(self._read(plan)))}

    def framework_build(self, plan: str, output_root: str, approved: bool) -> dict[str, Any]:
        return build_framework(self._read(plan), require_within(Path(output_root), self.config.workspace_root), self.config.workspace_root, approved=approved)

    def papyrus_analyze(self, scripts: list[str], imports: list[str] | None = None) -> dict[str, Any]:
        source_paths = [self._read(item) for item in scripts]
        import_paths = [self._read(item) for item in (imports or [])]
        return analyze_sources(source_paths, imports=import_paths)

    def architecture_recommend(self, request: str) -> dict[str, Any]:
        return recommend_architecture(load(self._read(request)))

    def knowledge_status(self) -> dict[str, Any]:
        return knowledge_status(self.config)

    def knowledge_lookup(self, identifier: str) -> dict[str, Any]:
        return knowledge_lookup(identifier, self.config)

    def quality_plan(self, mod_types: list[str]) -> dict[str, Any]:
        return quality_plan(mod_types)

    def quality_audit(self, report: str) -> dict[str, Any]:
        return quality_audit(load(self._read(report)))

    def performance_compare(self, baseline: str, candidate: str, tolerance_percent: float = 2.0) -> dict[str, Any]:
        return compare_reports(load(self._read(baseline)), load(self._read(candidate)), tolerance_percent)

    def performance_ingest(self, csv_path: str, output: str, scenario: str, approved: bool,
                           metric: str | None = None, process: str | None = None) -> dict[str, Any]:
        require_approval(approved, "Importing a PresentMon capture writes a benchmark report")
        report = presentmon_csv(self._read(csv_path), load(self._read(scenario)), metric=metric, process=process)
        target = require_within(Path(output), self.config.workspace_root)
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(target, dumps(report) + "\n")
        return {"result": "PASS", "output": str(target), "sample_count": report["sample_count"],
                "metrics": performance_metrics(report["frames_ms"]), "scenario": report["scenario"],
                "evidence": "Report written from an external capture; scenario metadata is caller-asserted."}

    def papyrus_compile(self, scripts: list[str], output_dir: str, imports: list[str] | None, flags_file: str | None, approved: bool, optimize: bool = True) -> dict[str, Any]:
        source_paths = [self._read(item) for item in scripts]
        configured_imports = imports if imports else [str(path) for path in self.config.papyrus_imports]
        import_paths = [self._read(item) for item in configured_imports]
        flags_value = flags_file or (str(self.config.papyrus_flags) if self.config.papyrus_flags else "")
        if not flags_value:
            raise ValidationError("Papyrus flags file is not configured; pass --flags-file or set papyrus.flags")
        return compile_scripts(
            self.config,
            source_paths,
            require_within(Path(output_dir), self.config.workspace_root),
            imports=import_paths,
            flags_file=self._read(flags_value),
            approved=approved,
            optimize=optimize,
        )

    def native_plan_validate(self, plan: str) -> dict[str, Any]:
        return {"result": "PASS", "plan": validate_native_plan(load(self._read(plan)))}

    def native_scaffold(self, plan: str, output_dir: str, approved: bool) -> dict[str, Any]:
        return scaffold_native(self._read(plan), require_within(Path(output_dir), self.config.workspace_root), self.config.workspace_root, approved=approved)

    def native_audit(self, project: str) -> dict[str, Any]:
        return audit_native_project(self._read(project))

    def native_binary_audit(self, dll: str) -> dict[str, Any]:
        return audit_native_binary(self._read(dll))

    def native_build(self, project: str, output_root: str, approved: bool, configuration: str = "Release") -> dict[str, Any]:
        return build_native_project(self.config, self._read(project), require_within(Path(output_root), self.config.workspace_root), approved=approved, configuration=configuration)

    def fomod_validate(self, root: str, strict_coverage: bool = True) -> dict[str, Any]:
        return validate_fomod(self._read(root), strict_coverage=strict_coverage)

    def fomod_plan_validate(self, plan: str, source_root: str | None = None) -> dict[str, Any]:
        source = self._read(source_root) if source_root else None
        return {"result": "PASS", "plan": validate_fomod_plan(self._read(plan), source)}

    def fomod_build(self, plan: str, source_root: str, output_root: str, approved: bool) -> dict[str, Any]:
        return build_fomod(self._read(plan), self._read(source_root), require_within(Path(output_root), self.config.workspace_root), self.config.workspace_root, approved=approved)

    def fomod_scaffold(self, source_root: str, output_plan: str, module_name: str, module_version: str, approved: bool) -> dict[str, Any]:
        return write_scaffold(self._read(source_root), require_within(Path(output_plan), self.config.workspace_root), self.config.workspace_root, module_name, module_version, approved=approved)

    def fomod_simulate(self, plan: str, selections: str | None = None, state: str | None = None, source_root: str | None = None) -> dict[str, Any]:
        selected = load(self._read(selections)) if selections else {}
        environment = load(self._read(state)) if state else {}
        source = self._read(source_root) if source_root else None
        return simulate_plan(load(self._read(plan)), selected, environment, source)

    def release_validate(self, root: str, target: str = "private", publication_plan: str | None = None) -> dict[str, Any]:
        release_root = self._read(root)
        if target == "nexus":
            if not publication_plan:
                raise ValidationError("--publication-plan is required for target=nexus")
            plan_path = self._read(publication_plan)
            return audit_nexus_plan(load_nexus_plan(plan_path), release_root, evidence_base=plan_path.parent)
        return validate_release_tree(release_root)

    def release_build(self, root: str, output: str, approved: bool, target: str = "private", publication_plan: str | None = None) -> dict[str, Any]:
        release_root = self._read(root)
        if target == "nexus":
            if not publication_plan:
                raise ValidationError("--publication-plan is required for target=nexus")
            return build_publication_bundle(self._read(publication_plan), release_root, Path(output), self.config.workspace_root, approved=approved)
        return build_release(release_root, require_within(Path(output), self.config.workspace_root), self.config.workspace_root, approved=approved)

    def nexus_policy_status(self) -> dict[str, Any]:
        return nexus_policy_status()

    def nexus_scaffold(self, release_root: str, output_plan: str, mod_name: str, mod_version: str, uploader: str, approved: bool) -> dict[str, Any]:
        return write_nexus_scaffold(self._read(release_root), require_within(Path(output_plan), self.config.workspace_root), mod_name, mod_version, uploader, approved=approved)

    def nexus_plan_validate(self, plan: str, release_root: str | None = None) -> dict[str, Any]:
        plan_path = self._read(plan)
        normalized = load_nexus_plan(plan_path)
        if release_root:
            return audit_nexus_plan(normalized, self._read(release_root), evidence_base=plan_path.parent)
        return {"result": "PASS", "plan": normalized, "evidence": "Plan structure only; run nexus-audit with the release tree for share-ready status."}

    def nexus_audit(self, plan: str, release_root: str) -> dict[str, Any]:
        plan_path = self._read(plan)
        return audit_nexus_plan(load_nexus_plan(plan_path), self._read(release_root), evidence_base=plan_path.parent)

    def nexus_source_pack(self, project: str, output: str, approved: bool, binary: str | None = None, commonlib_commit: str = "") -> dict[str, Any]:
        from .source_pack import build_source_pack
        return build_source_pack(self._read(project), require_within(Path(output), self.config.workspace_root), self.config.workspace_root,
                                 approved=approved, binary=self._read(binary) if binary else None, commonlib_commit=commonlib_commit)

    def nexus_build(self, plan: str, release_root: str, output_root: str, approved: bool) -> dict[str, Any]:
        return build_publication_bundle(self._read(plan), self._read(release_root), Path(output_root), self.config.workspace_root, approved=approved)

    def nexus_page_render(self, plan: str, output: str | None, approved: bool) -> dict[str, Any]:
        text = render_mod_page(load_nexus_plan(self._read(plan)))
        if not output:
            return {"result": "PASS", "bbcode": text}
        require_approval(approved, "Nexus mod-page BBCode write")
        target = require_within(Path(output), self.config.workspace_root)
        if target.exists():
            raise SafetyError(f"Refusing to overwrite existing file: {target}",
                              accepted_roots=[str(self.config.workspace_root)],
                              fix="choose a different output path; Forge never overwrites existing files")
        atomic_write_text(target, text)
        return {"result": "PASS", "output": str(target)}

    def nexus_changelog(self, changelog: str, version: str | None, output: str | None, approved: bool) -> dict[str, Any]:
        value = nexus_changelog_entry(self._read(changelog).read_text(encoding="utf-8-sig", errors="replace"), version)
        if not output:
            return value
        require_approval(approved, "Nexus changelog entry write")
        target = require_within(Path(output), self.config.workspace_root)
        if target.exists():
            raise SafetyError(f"Refusing to overwrite existing file: {target}",
                              accepted_roots=[str(self.config.workspace_root)],
                              fix="choose a different output path; Forge never overwrites existing files")
        atomic_write_text(target, value["entry"] + "\n")
        return value | {"output": str(target)}

    def plan_validate(self, path: str) -> dict[str, Any]:
        return {"result": "PASS", "plan": validate_plan(load(self._read(path)))}

    def plugin_build(self, path: str, output_dir: str, approved: bool) -> dict[str, Any]:
        return build_plugin(self._read(path), require_within(Path(output_dir), self.config.workspace_root), approved=approved)

    def automation_validate(self, path: str) -> dict[str, Any]:
        return {"result": "PASS", "job": validate_job(load(self._read(path)))}

    def automation_run(self, path: str, approved: bool, keep_transaction: bool = True) -> dict[str, Any]:
        return run_job(self.config, Path(path), approved=approved, keep_transaction=keep_transaction)

    def audio_inspect(self, path: str) -> dict[str, Any]:
        return audio_inspect(self._read(path))

    def audio_extract_fuz(self, fuz: str, output_dir: str, approved: bool) -> dict[str, Any]:
        return audio_extract_fuz(self._read(fuz), Path(output_dir), self.config.workspace_root, approved=approved)

    def audio_create_fuz(self, xwm: str, output: str, approved: bool, lip: str | None = None) -> dict[str, Any]:
        return audio_create_fuz(self._read(xwm), Path(output), self.config.workspace_root,
                                lip_path=self._read(lip) if lip else None, approved=approved)

    def voice_path_validate(self, root: str) -> dict[str, Any]:
        return validate_voice_tree(self._read(root))

    def maintain(self, days: int, keep_backups: int, apply_changes: bool, add_roots: bool,
                 include_health: bool, approved: bool) -> dict[str, Any]:
        return maintenance_run(self.config, days=days, keep_backups=keep_backups, apply_changes=apply_changes,
                               add_roots=add_roots, include_health=include_health, approved=approved)

    def maintain_schedule(self, action: str, *, day: str = "SUN", time: str = "12:00",
                          approved: bool = False) -> dict[str, Any]:
        if action == "status":
            return schedule_status()
        if not approved:
            raise ApprovalError("Changing the scheduled maintenance task needs an explicit approval")
        if action == "install":
            return install_schedule(log_path=self.config.config_path.with_name("logs") / "maintain.log",
                                    day=day, time=time)
        if action == "remove":
            return remove_schedule()
        raise ValidationError(f"Unknown schedule action: {action}")

    def texture_inspect(self, path: str) -> dict[str, Any]:
        return texture_inspect(self._read(path))

    def texture_generate(self, kind: str, output: str, *, source: str | None = None, **options: Any) -> dict[str, Any]:
        # Writes are confined to the workspace by textures.generate; approval is enforced there too.
        return texture_generate(kind, Path(output), workspace_root=self.config.workspace_root, source=self._read(source) if source else None, **options)

    def skse_inspect_pe(self, dll: str) -> dict[str, Any]:
        return pe_inspect(self._read(dll))

    def skse_audit_imports(self, dll: str) -> dict[str, Any]:
        return pe_audit_imports(self._read(dll))

    def skse_verify_reproducible(self, built: str, reference: str) -> dict[str, Any]:
        return pe_verify_reproducible(self._read(built), self._read(reference))

    def framework_correlate_logs(self, mod_root: str, log_dir: str) -> dict[str, Any]:
        return correlate_framework_logs(self._read(mod_root), self._read(log_dir))

    def runtime_logs(self, folder: str | None = None, plugin: str | None = None, full: bool = False) -> dict[str, Any]:
        from .runtime_logs import analyze, default_folder
        found = default_folder()
        if folder is None:
            if found is None:
                raise ValidationError("No SKSE log folder under Documents\\My Games. Start the game through skse64_loader.exe once, or pass the folder.")
            return analyze(found, plugin=plugin, full=full)
        # The game's own log folder is readable without a configured read root.
        same = found is not None and Path(folder).resolve(strict=False) == found.resolve(strict=False)
        return analyze(found if same else self._read(folder), plugin=plugin, full=full)

    def fomod_test_install(self, plan: str, source_root: str, approved: bool, selections: str | None = None,
                           state: str | None = None, all_branches: bool = False) -> dict[str, Any]:
        return sandbox_test_install(self._read(plan), self._read(source_root), self.config.workspace_root, approved=approved,
                                    selections=load(self._read(selections)) if selections else None,
                                    state=load(self._read(state)) if state else None, all_branches=all_branches)

    def self_test(self) -> dict[str, Any]:
        from .selftest import run_all
        return run_all()

    # --- 6.13 parity: native archives, PEX, NIF, records worker, Spriggit, voice, deploy, CK, check, facts, Nexus, tools

    def bsa_info(self, archive: str) -> dict[str, Any]:
        from . import bsa
        return bsa.info(self._read(archive))

    def bsa_extract(self, archive: str, output_dir: str, approved: bool, only: str = "") -> dict[str, Any]:
        from . import bsa
        return bsa.extract(self._read(archive), Path(output_dir), self.config.workspace_root, approved=approved, only=only)

    def bsa_pack(self, source_dir: str, output: str, approved: bool, compress: bool = True, version: int = 105) -> dict[str, Any]:
        from . import bsa
        return bsa.pack(self._read(source_dir), Path(output), self.config.workspace_root, approved=approved, compress=compress, version=version)

    def pex_info(self, path: str) -> dict[str, Any]:
        from . import pex
        return pex.info(self._read(path))

    def papyrus_check(self, scripts: list[str], imports: list[str] | None, flags_file: str | None, compiler: str = "official") -> dict[str, Any]:
        from . import pex
        configured = imports if imports else [str(path) for path in self.config.papyrus_imports]
        flags = flags_file or (str(self.config.papyrus_flags) if self.config.papyrus_flags else "")
        if not flags:
            raise ValidationError("Papyrus flags file is not configured; pass --flags-file or set papyrus.flags")
        return pex.check(self.config, [self._read(item) for item in scripts], imports=[self._read(item) for item in configured],
                         flags_file=self._read(flags), compiler=compiler)

    def nif_info(self, path: str) -> dict[str, Any]:
        from . import nif
        return nif.info(self._read(path))

    def nif_refs(self, path: str, data_roots: list[str] | None = None, archives: list[str] | None = None) -> dict[str, Any]:
        from . import nif
        return nif.refs(self._read(path), data_roots=[self._read(item) for item in data_roots or []], archives=[self._read(item) for item in archives or []])

    def nif_blender(self, mode: str, source: str, output: str, approved: bool) -> dict[str, Any]:
        from . import nif
        return nif.blender(self.config, mode, self._read(source), Path(output), approved=approved)

    def bodyslide_oracle(self, mod: str, output: str, approved: bool, outfits: list[str] | None = None, shipped: str | None = None,
                         preset: str | None = None, preset_name: str = "") -> dict[str, Any]:
        from .bodyslide import oracle
        return oracle(self.config, self._read(mod), Path(output), approved=approved, outfits=outfits, shipped=self._read(shipped) if shipped else None,
                      preset=self._read(preset) if preset else None, preset_name=preset_name)

    def data_validate(self, paths: list[str]) -> dict[str, Any]:
        from . import datakinds
        return datakinds.validate_paths([self._read(item) for item in paths])

    def audio_encode(self, wav: str, output: str, approved: bool, bitrate: int | None = None) -> dict[str, Any]:
        from .audio import encode_xwm
        return encode_xwm(self.config, self._read(wav), Path(output), approved=approved, bitrate=bitrate)

    def audio_lip(self, wav: str, text: str, output: str, approved: bool, language: str = "USEnglish") -> dict[str, Any]:
        from .audio import generate_lip
        return generate_lip(self.config, self._read(wav), text, Path(output), approved=approved, language=language)

    def voice_generate(self, wav: str, text: str, output: str, approved: bool, language: str = "USEnglish", bitrate: int | None = None) -> dict[str, Any]:
        from .audio import generate_voice
        return generate_voice(self.config, self._read(wav), text, Path(output), approved=approved, language=language, bitrate=bitrate)

    def deploy(self, source: str, approved: bool, to: str | None = None, mod_id: str | None = None, force: bool = False) -> dict[str, Any]:
        from .deploy import deploy
        return deploy(self.config, self._read(source), to=to, mod_id=mod_id, approved=approved, force=force)

    def undeploy(self, source_or_id: str, approved: bool, to: str | None = None, force_restore: bool = False) -> dict[str, Any]:
        from .deploy import undeploy
        return undeploy(self.config, source_or_id, to=to, approved=approved, force_restore=force_restore)

    def ck_info(self) -> dict[str, Any]:
        from . import ck
        return ck.info(self.config)

    def ck_run(self, switch: str, plugin: str | None, extra: list[str] | None, approved: bool) -> dict[str, Any]:
        from . import ck
        return ck.run(self.config, switch.lstrip("-"), plugin, extra, approved=approved)

    def check(self, root: str, package: str | None = None) -> dict[str, Any]:
        from .check import check
        return check(self._read(root), package=self._read(package) if package else None)

    def facts(self, query: str | None = None) -> dict[str, Any]:
        from .facts import facts
        return facts(query)

    def plan(self, goal: str) -> dict[str, Any]:
        from .cli import subcommands
        from .facts import plan
        return plan(goal, set(subcommands()))

    def guide(self, topic: str | None = None) -> dict[str, Any]:
        from .facts import guide
        return guide(topic)

    def verify(self, quick: bool = False) -> dict[str, Any]:
        """One fast health verdict for an agent loop: the self-test fixtures, plus doctor unless --quick.

        Ends with a flat failures list (check, cause) so nobody reads the whole report to find what broke.
        Doctor warnings (an optional tool pin, external processes off) stay in the doctor check detail and
        do not fail verify; only a failed core doctor result does.
        """
        from .selftest import run_all
        checks: list[dict[str, Any]] = []
        failures: list[dict[str, Any]] = []
        skipped: list[str] = []
        report = run_all()
        failed_fixtures = list(report.get("failed", []))
        checks.append({"check": "self-test", "status": "PASS" if not failed_fixtures else "FAIL", "failed": failed_fixtures})
        failures.extend({"check": "self-test", "cause": name} for name in failed_fixtures)
        if not failed_fixtures and report.get("result") != "PASS":
            failures.append({"check": "self-test", "cause": "self-test did not report PASS"})
        if quick:
            skipped.append("doctor (run forge verify without --quick)")
        else:
            doc = self.doctor()
            doc_failures = list(doc.get("failures", []))
            checks.append({"check": "doctor", "status": str(doc.get("result", "FAIL")), "failures": doc_failures})
            if doc.get("result") != "PASS":
                failures.append({"check": "doctor", "cause": "core doctor checks failed; see the doctor check failures"})
        return {"result": "FAIL" if failures else "PASS", "version": VERSION, "quick": bool(quick),
                "checks": checks, "skipped": skipped, "failures": failures}

    def nexus_mod(self, mod_id: int, game: str = "skyrimspecialedition", description: bool = False) -> dict[str, Any]:
        from .nexus_api import mod
        return mod(mod_id, game=game, description=description)

    def nexus_find(self, name: str, game: str = "skyrimspecialedition", limit: int = 10) -> dict[str, Any]:
        from .nexus_api import find
        return find(name, game=game, limit=limit)

    def tools_lock_status(self) -> dict[str, Any]:
        from .tools_lock import status
        return status(self.config)

    def tools_sync(self, only: list[str] | None, approved: bool) -> dict[str, Any]:
        from .tools_lock import sync
        return sync(self.config, only=only, approved=approved)

    def worker_status(self) -> dict[str, Any]:
        from .records_worker import status
        return status(self.config)

    def worker_build(self, approved: bool) -> dict[str, Any]:
        from .records_worker import build
        return build(self.config, approved=approved)

    def _worker_request(self, verb: str, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None, **fields: Any) -> dict[str, Any]:
        from .records_worker import call, load_order_paths
        order = self._load_order(mo2_instance, plugins_file, roots)
        request = {"verb": verb, "load_order": load_order_paths(order), **{key: value for key, value in fields.items() if value not in (None, "", False)}}
        result = call(self.config, request)
        if order["missing"]:
            result["missing_from_load_order"] = order["missing"]
        return result

    def records_find(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None, editor_id: str = "", name: str = "",
                     signature: str = "", exact: bool = False, plugin: str = "", limit: int = 50) -> dict[str, Any]:
        if not 1 <= limit <= 500:
            raise ValidationError("limit must be from 1 to 500")
        if not (editor_id or name):
            raise ValidationError("give --editor-id or --name")
        return self._worker_request("find", mo2_instance, plugins_file, roots, edid=editor_id or None, name=name or None, type=signature or None,
                                    exact=exact, plugin=plugin or None, limit=limit)

    def records_show(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None, form_key: str, fields: str | None = None) -> dict[str, Any]:
        extra = {"fields": fields} if fields else {}
        value = self._worker_request("show", mo2_instance, plugins_file, roots, formkey=form_key, **extra)
        if fields and "fields" not in value:
            raise ValidationError("The built records worker is older than this Forge and cannot decode fields; run forge worker-build --approve")
        if fields and fields.casefold() == "all":
            # A quest or a navmesh decodes to hundreds of kilobytes: keep the record readable, name what was left out.
            sizes = {name: len(json.dumps(item)) for name, item in value["fields"].items()}
            for name in sorted(sizes, key=lambda key: sizes[key], reverse=True):
                if sum(sizes.values()) <= 8000 or sizes[name] < 1000:
                    break
                item = value["fields"][name]
                count = f"{len(item)} entries, " if isinstance(item, list) else ""
                value["fields"][name] = f"{count}{sizes[name] // 1000} KB; read it with --fields {name}"
                sizes[name] = 60
        return value

    def records_conflicts(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None, plugin: str, limit: int = 200) -> dict[str, Any]:
        return self._worker_request("conflicts", mo2_instance, plugins_file, roots, plugin=plugin, limit=limit)

    def records_index(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None) -> dict[str, Any]:
        out = self.config.config_path.parent / "index" / "records.jsonl"
        return self._worker_request("index", mo2_instance, plugins_file, roots, out=str(out))

    def records_index_find(self, text: str, limit: int = 50) -> dict[str, Any]:
        from .records_worker import find_index
        return find_index(self.config.config_path.parent / "index" / "records.jsonl", text, limit=limit)

    def records_override(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None, form_key: str, target: str, approved: bool) -> dict[str, Any]:
        from .records_worker import write_target
        return self._worker_request("override", mo2_instance, plugins_file, roots, formkey=form_key, target=write_target(self.config, target, approved, "record override"))

    def records_new(self, target: str, signature: str, editor_id: str, approved: bool, script: str = "", start_enabled: bool = False,
                    light: bool = False, mo2_instance: str | None = None, plugins_file: str | None = None, roots: list[str] | None = None) -> dict[str, Any]:
        from .records_worker import call, load_order_paths, write_target
        request: dict[str, Any] = {"verb": "new", "target": write_target(self.config, target, approved, "new record"), "type": signature, "edid": editor_id}
        if script: request["script"] = script
        if start_enabled: request["start_enabled"] = True
        if light: request["light"] = True
        if mo2_instance or plugins_file:
            request["load_order"] = load_order_paths(self._load_order(mo2_instance, plugins_file, roots))
        return call(self.config, request)

    def records_overlap(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None, target: str, limit: int = 200) -> dict[str, Any]:
        return self._worker_request("overlap", mo2_instance, plugins_file, roots, target=str(self._read(target)), limit=limit)

    def records_validate(self, mo2_instance: str | None, plugins_file: str | None, roots: list[str] | None, target: str) -> dict[str, Any]:
        return self._worker_request("validate", mo2_instance, plugins_file, roots, target=str(self._read(target)))

    def spriggit_export(self, plugin: str, output: str, approved: bool) -> dict[str, Any]:
        from . import spriggit
        return spriggit.export(self.config, self._read(plugin), Path(output), approved=approved)

    def spriggit_build(self, yaml_dir: str, output: str, approved: bool) -> dict[str, Any]:
        from . import spriggit
        return spriggit.build(self.config, self._read(yaml_dir), Path(output), approved=approved)

    def spriggit_roundtrip(self, plugin: str, work: str, approved: bool) -> dict[str, Any]:
        from . import spriggit
        return spriggit.roundtrip(self.config, self._read(plugin), Path(work), approved=approved)
