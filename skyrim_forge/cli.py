from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

# Only cheap modules load here: `forge version`, `--help` and usage errors must not pay for the
# service layer (every subsystem). ForgeService is imported inside _run, after the cheap commands.
from .cli_help import COMMANDS, example as command_example, render
from .errors import ApprovalError, ForgeError, SafetyError, describe
from .strictjson import dumps
from .version import VERSION


class UsageError(Exception):
    """Bad command line: reported as JSON with exit code 2, like any named failure.

    `command` names the subcommand whose arguments were wrong ("" for the top level); `details`
    carries extra JSON keys such as did_you_mean.
    """

    def __init__(self, message: str, *, command: str = "", details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.command = command
        self.details = details or {}


class JsonArgumentParser(argparse.ArgumentParser):
    forge_command = ""  # set on each subparser by parser(); "" is the top-level parser

    def error(self, message: str) -> None:  # argparse would print plain text and exit 2
        raise UsageError(f"{self.prog}: {message}", command=self.forge_command)

    def _check_value(self, action: argparse.Action, value: Any) -> None:
        # An unknown subcommand would otherwise produce argparse's "invalid choice" text with all
        # 115 names in it. Answer with close matches and where the list lives instead. Invalid
        # values for ordinary options (short choice lists) keep argparse's own message.
        if isinstance(action, argparse._SubParsersAction) and value not in action.choices:
            import difflib
            names = list(action.choices)
            prefixed = [name for name in names if name.startswith(str(value))]
            close = difflib.get_close_matches(str(value), names, n=5, cutoff=0.6)
            suggestions = list(dict.fromkeys(prefixed + close))[:5]
            raise UsageError(f"{self.prog}: unknown command {value!r}", details={
                "did_you_mean": suggestions,
                "fix": "Run forge --help for every command with a one-line description, or forge capabilities for the list as JSON.",
            })
        super()._check_value(action, value)


def _help_formatter(prog: str) -> argparse.HelpFormatter:
    return argparse.RawDescriptionHelpFormatter(prog, max_help_position=30)


def parser() -> argparse.ArgumentParser:
    root = JsonArgumentParser(
        prog="forge", description=f"Skyrim Forge {VERSION} Automation Fabric and publication gate. "
                                  "Every command prints JSON on stdout; failures print JSON on stderr.",
        epilog="Exit codes: 0 ok, 1 findings, 2 named failure (bad input, missing tool, refused write), 3 Forge defect.\n"
               "forge <command> --help shows that command's arguments and a working example.",
        formatter_class=_help_formatter)
    root.add_argument("--config", help="Alternate config.toml")
    root.add_argument("--read-root", action="append", default=[], metavar="DIR",
                      help="also allow reading files under DIR for this invocation only (repeatable; writes still require the workspace)")
    root.add_argument("--version", action="version", version=f"Skyrim Forge {VERSION}")
    sub = root.add_subparsers(dest="command", required=True, parser_class=JsonArgumentParser, metavar="<command>", title="commands")

    def add(name: str, **kwargs: Any) -> argparse.ArgumentParser:
        # One line of help (also the description) and a working example, both from cli_help.COMMANDS.
        text, argv = COMMANDS.get(name, ("", []))
        built = sub.add_parser(name, help=text or None, description=text or None,
                               epilog=f"example:\n  {render(argv)}" if argv else None,
                               formatter_class=argparse.RawDescriptionHelpFormatter, **kwargs)
        built.forge_command = name
        return built

    add("version")
    add("doctor").add_argument("--full", action="store_true", help="every check's detail, the tool rows and the toolchain catalog")
    add("self-test")
    add("config-show")
    setp = add("config-set"); setp.add_argument("key"); setp.add_argument("value")
    add("discover-tools")
    status = add("tool-status"); status.add_argument("name")
    ts = add("tool-scan"); ts.add_argument("source")
    ti = add("tool-import"); ti.add_argument("source"); ti.add_argument("identifier"); ti.add_argument("--sha256"); ti.add_argument("--approve", action="store_true")
    tia = add("tool-import-all"); tia.add_argument("source"); tia.add_argument("--include-gui", action="store_true"); tia.add_argument("--approve", action="store_true")
    tc = add("tool-configure"); tc.add_argument("identifier"); tc.add_argument("executable"); tc.add_argument("--approve", action="store_true")
    tr = add("tool-resolve"); tr.add_argument("capability")
    reuse = add("tool-reuse-reverse"); reuse.add_argument("--pointer"); reuse.add_argument("--approve", action="store_true")
    add("toolchain-status")
    add("sdk-status")
    sdi = add("sdk-install"); sdi.add_argument("ids", nargs="*"); sdi.add_argument("--all", action="store_true"); sdi.add_argument("--bootstrap", action="store_true"); sdi.add_argument("--approve", action="store_true")
    bai =add("bsarch-info"); bai.add_argument("archive"); bai.add_argument("--dump", action="store_true")
    bau = add("bsarch-unpack"); bau.add_argument("archive"); bau.add_argument("output_dir"); bau.add_argument("--approve", action="store_true")
    bap = add("bsarch-pack"); bap.add_argument("source_dir"); bap.add_argument("output_archive"); bap.add_argument("--no-compress", action="store_true"); bap.add_argument("--approve", action="store_true")
    dms = add("deadmesh-scan"); dms.add_argument("source"); dms.add_argument("output_report"); dms.add_argument("--no-bsa", action="store_true"); dms.add_argument("--approve", action="store_true")
    ch = add("champollion-decompile"); ch.add_argument("pex"); ch.add_argument("output_dir"); ch.add_argument("--recursive", action="store_true"); ch.add_argument("--approve", action="store_true")
    sy = add("synthesis-run"); sy.add_argument("pipeline_settings"); sy.add_argument("output_dir"); sy.add_argument("--data-folder"); sy.add_argument("--load-order"); sy.add_argument("--profile", default=""); sy.add_argument("--target-runtime", default=""); sy.add_argument("--approve", action="store_true")
    info = add("plugin-info"); info.add_argument("path")
    query = add("record-query"); query.add_argument("path"); query.add_argument("--signature", default=""); query.add_argument("--editor-id", default=""); query.add_argument("--form-id", default=""); query.add_argument("--limit", type=int, default=5000)
    plugins = add("plugins"); plugins.add_argument("path", nargs="?")
    for name in ("load-order", "record-conflicts"):
        lo = add(name); lo.add_argument("--mo2-instance"); lo.add_argument("--plugins-file"); lo.add_argument("--root", action="append", default=[], help="plugin search folder, highest priority first (with --plugins-file)")
        if name == "record-conflicts":
            lo.add_argument("--editor-id", default=""); lo.add_argument("--form-key", default="", help="0x12EB7~Skyrim.esm"); lo.add_argument("--signature", default=""); lo.add_argument("--contains", action="store_true"); lo.add_argument("--only-plugin", action="append", default=[]); lo.add_argument("--limit", type=int, default=20); lo.add_argument("--dump", action="store_true")
    seq = add("seq-build"); seq.add_argument("plugin"); seq.add_argument("output_root"); seq.add_argument("--approve", action="store_true")
    archive = add("archive-info"); archive.add_argument("path")
    tree = add("mod-tree"); tree.add_argument("path")
    caps = add("capabilities"); caps.add_argument("identifier", nargs="?"); caps.add_argument("--full", action="store_true", help="the whole registry plus every command's arguments, help and example")
    lint = add("lint"); lint.add_argument("paths", nargs="+")
    fwpv = add("framework-plan-validate"); fwpv.add_argument("plan")
    fwb = add("framework-build"); fwb.add_argument("plan"); fwb.add_argument("output_root"); fwb.add_argument("--approve", action="store_true")
    pa = add("papyrus-analyze"); pa.add_argument("scripts", nargs="+"); pa.add_argument("--import", dest="imports", action="append", default=[])
    pc = add("papyrus-compile"); pc.add_argument("scripts", nargs="+"); pc.add_argument("output_dir"); pc.add_argument("--import", dest="imports", action="append", default=[]); pc.add_argument("--flags-file"); pc.add_argument("--no-optimize", action="store_true"); pc.add_argument("--approve", action="store_true")
    np = add("native-plan-validate"); np.add_argument("plan")
    nsf = add("native-scaffold"); nsf.add_argument("plan"); nsf.add_argument("output_dir"); nsf.add_argument("--approve", action="store_true")
    npa = add("native-audit"); npa.add_argument("project")
    nba = add("native-binary-audit"); nba.add_argument("dll")
    nbuild = add("native-build"); nbuild.add_argument("project"); nbuild.add_argument("output_root"); nbuild.add_argument("--configuration", choices=["Debug","RelWithDebInfo","Release","MinSizeRel"], default="Release"); nbuild.add_argument("--approve", action="store_true")
    fv = add("fomod-validate"); fv.add_argument("root"); fv.add_argument("--allow-unreferenced", action="store_true")
    fpv = add("fomod-plan-validate"); fpv.add_argument("plan"); fpv.add_argument("--source-root")
    fb = add("fomod-build"); fb.add_argument("plan"); fb.add_argument("source_root"); fb.add_argument("output_root"); fb.add_argument("--approve", action="store_true")
    fs = add("fomod-scaffold"); fs.add_argument("source_root"); fs.add_argument("output_plan"); fs.add_argument("--module-name", required=True); fs.add_argument("--module-version", default="1.0.0"); fs.add_argument("--approve", action="store_true")
    fsm = add("fomod-simulate"); fsm.add_argument("plan"); fsm.add_argument("--selections"); fsm.add_argument("--state"); fsm.add_argument("--source-root")
    rv = add("release-validate"); rv.add_argument("root"); rv.add_argument("--target", choices=["private", "nexus"], default="private"); rv.add_argument("--publication-plan")
    rb = add("release-build"); rb.add_argument("root"); rb.add_argument("output"); rb.add_argument("--target", choices=["private", "nexus"], default="private"); rb.add_argument("--publication-plan"); rb.add_argument("--approve", action="store_true")
    add("nexus-policy-status")
    ns = add("nexus-scaffold"); ns.add_argument("release_root"); ns.add_argument("output_plan"); ns.add_argument("--mod-name", required=True); ns.add_argument("--mod-version", required=True); ns.add_argument("--uploader", required=True); ns.add_argument("--approve", action="store_true")
    npv = add("nexus-plan-validate"); npv.add_argument("plan"); npv.add_argument("--release-root")
    na = add("nexus-audit"); na.add_argument("plan"); na.add_argument("release_root")
    nb = add("nexus-build"); nb.add_argument("plan"); nb.add_argument("release_root"); nb.add_argument("output_root"); nb.add_argument("--approve", action="store_true")
    nsp = add("nexus-source-pack"); nsp.add_argument("project"); nsp.add_argument("output"); nsp.add_argument("--binary"); nsp.add_argument("--commonlib-commit", default=""); nsp.add_argument("--approve", action="store_true")
    nlog = add("nexus-changelog"); nlog.add_argument("changelog"); nlog.add_argument("--mod-version"); nlog.add_argument("--output"); nlog.add_argument("--approve", action="store_true")
    npage = add("nexus-page-render"); npage.add_argument("plan"); npage.add_argument("--output"); npage.add_argument("--approve", action="store_true")
    pv = add("plugin-plan-validate"); pv.add_argument("path")
    pb = add("plugin-build"); pb.add_argument("path"); pb.add_argument("output_dir"); pb.add_argument("--approve", action="store_true")
    av = add("automation-validate"); av.add_argument("path")
    ar = add("automation-run"); ar.add_argument("path"); ar.add_argument("--approve", action="store_true"); ar.add_argument("--discard-transaction", action="store_true")
    ai = add("audio-inspect"); ai.add_argument("path")
    ax = add("audio-extract-fuz"); ax.add_argument("fuz"); ax.add_argument("output_dir"); ax.add_argument("--approve", action="store_true")
    ac = add("audio-create-fuz"); ac.add_argument("xwm"); ac.add_argument("output"); ac.add_argument("--lip"); ac.add_argument("--approve", action="store_true")
    vp = add("voice-path-validate"); vp.add_argument("root")
    sip = add("skse-inspect-pe"); sip.add_argument("dll")
    sai = add("skse-audit-imports"); sai.add_argument("dll")
    svr = add("skse-verify-reproducible"); svr.add_argument("built"); svr.add_argument("reference")
    fcl = add("framework-correlate-logs"); fcl.add_argument("mod_root"); fcl.add_argument("log_dir")
    rlg = add("runtime-logs"); rlg.add_argument("folder", nargs="?", help="SKSE log folder; default: the game's own"); rlg.add_argument("--plugin", help="one DLL or log by name, with the end of its log"); rlg.add_argument("--full", action="store_true", help="every log and every kind of line")
    fti = add("fomod-test-install"); fti.add_argument("plan"); fti.add_argument("source_root"); fti.add_argument("--selections"); fti.add_argument("--state"); fti.add_argument("--all-branches", action="store_true"); fti.add_argument("--approve", action="store_true")
    tg = add("texture-generate"); tg.add_argument("kind"); tg.add_argument("output"); tg.add_argument("--size", type=int, default=1024, help="side in pixels, a power of two"); tg.add_argument("--format", choices=["bc7", "bc3", "bc1", "rgba"], default="bc7"); tg.add_argument("--source", help="PNG to convert (kind image)"); tg.add_argument("--seed", type=int, default=0); tg.add_argument("--primary", default="#808080"); tg.add_argument("--secondary", default="#303030"); tg.add_argument("--octaves", type=int, default=5); tg.add_argument("--frequency", type=float, default=4.0); tg.add_argument("--cells", type=int, default=8); tg.add_argument("--strength", type=float, default=0.12); tg.add_argument("--flip-green", action="store_true"); tg.add_argument("--preview"); tg.add_argument("--approve", action="store_true")
    ti = add("texture-inspect"); ti.add_argument("path")
    mt = add("maintain"); mt.add_argument("--days", type=int, default=7); mt.add_argument("--keep-backups", type=int, default=2); mt.add_argument("--apply", action="store_true"); mt.add_argument("--fix-roots", action="store_true"); mt.add_argument("--no-self-test", action="store_true"); mt.add_argument("--approve", action="store_true")
    mt.add_argument("--schedule", action="store_true"); mt.add_argument("--unschedule", action="store_true"); mt.add_argument("--schedule-status", action="store_true"); mt.add_argument("--schedule-day", default="SUN"); mt.add_argument("--schedule-time", default="12:00")
    ar = add("architect-recommend"); ar.add_argument("request")
    ks = add("knowledge-status")
    kl = add("knowledge-lookup"); kl.add_argument("id")
    qp = add("quality-plan"); qp.add_argument("--types", required=True)
    qa = add("quality-audit"); qa.add_argument("report")
    pc = add("perf-compare"); pc.add_argument("baseline"); pc.add_argument("candidate"); pc.add_argument("--tolerance", type=float, default=2.0)
    pi = add("perf-ingest"); pi.add_argument("csv"); pi.add_argument("output"); pi.add_argument("--scenario", required=True); pi.add_argument("--metric"); pi.add_argument("--process"); pi.add_argument("--approve", action="store_true")
    bi = add("bsa-info"); bi.add_argument("archive")
    bx = add("bsa-extract"); bx.add_argument("archive"); bx.add_argument("output_dir"); bx.add_argument("--only", default=""); bx.add_argument("--approve", action="store_true")
    bp = add("bsa-pack"); bp.add_argument("source_dir"); bp.add_argument("output"); bp.add_argument("--no-compress", action="store_true"); bp.add_argument("--version", type=int, choices=[104, 105], default=105); bp.add_argument("--approve", action="store_true")
    px = add("pex-info"); px.add_argument("path")
    pck = add("papyrus-check"); pck.add_argument("scripts", nargs="+"); pck.add_argument("--import", dest="imports", action="append", default=[]); pck.add_argument("--flags-file"); pck.add_argument("--compiler", choices=["official", "caprica"], default="official")
    ni = add("nif-info"); ni.add_argument("path")
    nr = add("nif-refs"); nr.add_argument("path"); nr.add_argument("--data", action="append", default=[], help="loose Data-style folder to resolve textures in"); nr.add_argument("--archive", action="append", default=[], help="BSA whose name table counts as present")
    nbl = add("nif-blender"); nbl.add_argument("mode", choices=["import", "export", "roundtrip"]); nbl.add_argument("source"); nbl.add_argument("output"); nbl.add_argument("--approve", action="store_true")
    bso = add("bodyslide-oracle"); bso.add_argument("mod"); bso.add_argument("output"); bso.add_argument("--outfit", action="append"); bso.add_argument("--shipped"); bso.add_argument("--preset"); bso.add_argument("--preset-name", default=""); bso.add_argument("--approve", action="store_true")
    dv = add("data-validate"); dv.add_argument("paths", nargs="+")
    aen = add("audio-encode"); aen.add_argument("wav"); aen.add_argument("output"); aen.add_argument("--bitrate", type=int); aen.add_argument("--approve", action="store_true")
    alp = add("audio-lip"); alp.add_argument("wav"); alp.add_argument("text"); alp.add_argument("output"); alp.add_argument("--language", default="USEnglish"); alp.add_argument("--approve", action="store_true")
    vg = add("voice-generate"); vg.add_argument("wav"); vg.add_argument("text"); vg.add_argument("output"); vg.add_argument("--language", default="USEnglish"); vg.add_argument("--bitrate", type=int); vg.add_argument("--approve", action="store_true")
    dep = add("deploy"); dep.add_argument("source"); dep.add_argument("--to", help="mod-manager mod folder instead of the game's Data"); dep.add_argument("--id"); dep.add_argument("--force", action="store_true"); dep.add_argument("--approve", action="store_true")
    und = add("undeploy"); und.add_argument("source_or_id"); und.add_argument("--to"); und.add_argument("--approve", action="store_true")
    und.add_argument("--force-restore", action="store_true", help="also restore files changed since deploy (needs --approve to write)")
    add("ck-info")
    ckr = add("ck-run"); ckr.add_argument("switch"); ckr.add_argument("--plugin"); ckr.add_argument("--extra", action="append", default=[]); ckr.add_argument("--approve", action="store_true")
    chk = add("check"); chk.add_argument("root"); chk.add_argument("--package", help="extracted release folder to count as the packaged tier")
    fct = add("facts"); fct.add_argument("query", nargs="?"); fct.add_argument("--full", action="store_true", help="every field of every fact and Nexus page")
    pln = add("plan"); pln.add_argument("goal")
    gd = add("guide"); gd.add_argument("topic", nargs="?")
    vf = add("verify"); vf.add_argument("--quick", action="store_true")
    nxm = add("nexus-mod"); nxm.add_argument("mod_id", type=int); nxm.add_argument("--game", default="skyrimspecialedition"); nxm.add_argument("--description", action="store_true")
    nxf = add("nexus-find"); nxf.add_argument("name"); nxf.add_argument("--game", default="skyrimspecialedition"); nxf.add_argument("--limit", type=int, default=10)
    add("tools-lock-status")
    tsy = add("tools-sync"); tsy.add_argument("--only", action="append", default=[]); tsy.add_argument("--approve", action="store_true")
    add("worker-status")
    wb = add("worker-build"); wb.add_argument("--approve", action="store_true")
    for name in ("records-find", "records-show", "records-conflicts", "records-index", "records-override", "records-overlap", "records-validate", "records-new"):
        rw = add(name); rw.add_argument("--mo2-instance"); rw.add_argument("--plugins-file"); rw.add_argument("--root", action="append", default=[])
        if name == "records-find":
            rw.add_argument("--editor-id", default=""); rw.add_argument("--name", default=""); rw.add_argument("--signature", default=""); rw.add_argument("--exact", action="store_true"); rw.add_argument("--plugin", default=""); rw.add_argument("--limit", type=int, default=50); rw.add_argument("--from-index", action="store_true", help="search the saved EditorID index instead of the load order")
        elif name == "records-show":
            rw.add_argument("form_key", help="012EB7:Skyrim.esm"); rw.add_argument("--fields", nargs="?", const="all", help="decode every value the record holds, or only a comma list such as Name,Effects")
        elif name == "records-conflicts":
            rw.add_argument("plugin"); rw.add_argument("--limit", type=int, default=200)
        elif name == "records-override":
            rw.add_argument("form_key"); rw.add_argument("target"); rw.add_argument("--approve", action="store_true")
        elif name in ("records-overlap", "records-validate"):
            rw.add_argument("target")
            if name == "records-overlap":
                rw.add_argument("--limit", type=int, default=200)
        elif name == "records-new":
            rw.add_argument("target"); rw.add_argument("signature"); rw.add_argument("editor_id"); rw.add_argument("--script", default=""); rw.add_argument("--start-enabled", action="store_true"); rw.add_argument("--light", action="store_true"); rw.add_argument("--approve", action="store_true")
    spe = add("spriggit-export"); spe.add_argument("plugin"); spe.add_argument("output_dir"); spe.add_argument("--approve", action="store_true")
    spb = add("spriggit-build"); spb.add_argument("yaml_dir"); spb.add_argument("output"); spb.add_argument("--approve", action="store_true")
    spr = add("spriggit-roundtrip"); spr.add_argument("plugin"); spr.add_argument("work_dir"); spr.add_argument("--approve", action="store_true")
    mcp = add("mcp"); mcp.add_argument("--surface", choices=["full", "compact"], default=None)
    gui = add("gui")
    return root


# Exit codes: 0 ok, 1 the command ran and reported findings, 2 a named failure (bad input, missing tool,
# refused write, usage error), 3 an unexpected exception (a Forge bug).
EXIT_OK, EXIT_FINDINGS, EXIT_FAILURE, EXIT_BUG = 0, 1, 2, 3
INVOCATION_LOG_LIMIT = 5 * 1024 * 1024


def _exit_code(value: Any) -> int:
    if isinstance(value, dict):
        status = str(value.get("result", value.get("status", ""))).upper()
        if status in {"FAIL", "BLOCKED", "INVALID", "INCOMPLETE", "CANCELLED", "PARTIAL"}:
            return EXIT_FINDINGS
    return EXIT_OK


def subcommands(root: argparse.ArgumentParser | None = None) -> dict[str, list[str]]:
    """Every subcommand and its arguments, read from the parser so the list cannot drift from the CLI."""
    root = root or parser()
    action = next(a for a in root._actions if isinstance(a, argparse._SubParsersAction))
    return {name: [opt.option_strings[0] if opt.option_strings else opt.dest for opt in sub._actions if opt.dest != "help"]
            for name, sub in sorted(action.choices.items())}


def _log_invocation(argv: list[str], command: str, code: int, started: float) -> None:
    """Append one JSON line per run to the local invocation log; logging never changes the result."""
    import json, time
    try:
        path = Path(os.environ.get("SKYRIM_FORGE_INVOCATION_LOG") or Path.home() / ".skyrim-forge" / "logs" / "invocations.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file() and path.stat().st_size > INVOCATION_LOG_LIMIT:
            os.replace(path, path.with_suffix(".jsonl.1"))
        row = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": VERSION, "command": command, "argv": argv, "exit": code,
               "seconds": round(time.time() - started, 3)}
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row) + "\n")
    except OSError:
        pass


def command_help(root: argparse.ArgumentParser | None = None) -> dict[str, dict[str, str]]:
    """name -> {help, example} for every subcommand, from the same parser and table as --help."""
    root = root or parser()
    action = next(a for a in root._actions if isinstance(a, argparse._SubParsersAction))
    return {name: {"help": sub.description or "", "example": command_example(name)} for name, sub in sorted(action.choices.items())}


def _subparser(root: argparse.ArgumentParser, command: str) -> argparse.ArgumentParser | None:
    action = next(a for a in root._actions if isinstance(a, argparse._SubParsersAction))
    return action.choices.get(command)


def _guidance(root: argparse.ArgumentParser, command: str, *, approval: bool = False) -> dict[str, str]:
    """`usage` (the subparser's own usage line, unwrapped) and `example` for a known command."""
    sub = _subparser(root, command) if command else None
    if sub is None:
        return {"usage": " ".join(root.format_usage().split()).removeprefix("usage: ")}
    flags = {flag for item in sub._actions for flag in item.option_strings}
    return {"usage": " ".join(sub.format_usage().split()).removeprefix("usage: "),
            "example": command_example(command, approve=approval and "--approve" in flags)}


# Default listings stay small enough for an agent to read whole (tests/test_agent_contract.py
# asserts the ceiling); --full prints everything.
LISTING_CEILING = 8 * 1024


def _bounded_capabilities(registry: dict[str, Any], root: argparse.ArgumentParser) -> dict[str, Any]:
    """Command names and capability levels; arguments, help and limitations live behind --full."""
    return {"product": registry.get("product"), "version": registry.get("version"), "result": registry.get("result", "PASS"),
            "commands": sorted(subcommands(root)),
            "capabilities": {item["id"]: item["level"] for item in registry.get("capabilities", [])},
            "rule": registry.get("rule"),
            "next": "forge <command> --help (arguments and a working example), forge plan \"<goal>\" to route a request",
            "detail_hint": "forge capabilities --full (every capability's limits plus each command's arguments, help and example); forge capabilities <id> for one"}


def _bounded_facts(value: dict[str, Any]) -> dict[str, Any]:
    """The unfiltered facts listing, trimmed to id/tier/claim and page id/name/nexus number."""
    return {**value,
            "facts": [{key: row.get(key) for key in ("id", "tier", "claim")} for row in value.get("facts", [])],
            "pages": [{key: row.get(key) for key in ("id", "name", "nexus")} for row in value.get("pages", [])],
            "detail_hint": "forge facts <topic> returns matching rows whole (source, checked, recheck); forge facts --full lists every field"}


def _command_in(raw: list[str], root: argparse.ArgumentParser) -> str:
    """The subcommand named in an argument list, or "" when there is none."""
    for action in root._actions:
        if isinstance(action, argparse._SubParsersAction):
            for item in raw:
                if not item.startswith("-") and item in action.choices:
                    return item
    return ""


def _next_command(command: str) -> str:
    """The one command to run after a usage error: that subcommand's own help, else the index."""
    return f"forge {command} --help" if command else "forge capabilities --json"


def _failure(exc: BaseException, args: argparse.Namespace, root: argparse.ArgumentParser, code: int) -> dict[str, Any]:
    """The stderr JSON for a failed command: the original four keys plus what helps the next attempt."""
    command = getattr(args, "command", "") or ""
    message = describe(exc)
    row: dict[str, Any] = {"result": "FAIL", "error": type(exc).__name__, "message": message, "exit": code}
    if code == EXIT_BUG:
        row["fix"] = "This is a Forge defect; report the command and this message."
        row.update(_guidance(root, command))
        return row
    sub = _subparser(root, command) if command else None
    takes_approve = bool(sub) and any("--approve" in item.option_strings for item in sub._actions)
    # Some older refusals raise SafetyError("... approval ...") instead of ApprovalError; treat them alike.
    approval = isinstance(exc, ApprovalError) or (isinstance(exc, SafetyError) and "approval" in message.casefold())
    roots = getattr(exc, "accepted_roots", None)
    if roots is not None:
        row["accepted_roots"] = roots
    fix = getattr(exc, "fix", "") or ""
    if approval and takes_approve:
        fix = fix or "Nothing was changed. Check the inputs, then re-run the same command with --approve."
    if fix:
        row["fix"] = fix
    row.update(_guidance(root, command, approval=approval and takes_approve))
    return row


def main(argv: list[str] | None = None) -> int:
    import time
    started = time.time()
    raw = list(sys.argv[1:] if argv is None else argv)
    # Output is always JSON: --json (the flag agents pass to every forge) is accepted anywhere and asks
    # for the compact one-line form instead of the pretty one. Stripped before argparse so no command
    # can reject it; the invocation log keeps the line as typed.
    compact = "--json" in raw
    logged = raw
    raw = [item for item in raw if item != "--json"]
    root = parser()
    try:
        args = root.parse_args(raw)
    except UsageError as exc:
        row: dict[str, Any] = {"result": "FAIL", "error": "UsageError", "message": str(exc), "exit": EXIT_FAILURE}
        row.update(exc.details)
        # An unknown option after a valid command is reported by the top-level parser; name the
        # command anyway so `usage` and `next` point at its own help.
        command = exc.command or _command_in(raw, root)
        if not command:
            row.setdefault("fix", "Run forge --help for every command with a one-line description, or forge capabilities for the list as JSON.")
        else:
            row.setdefault("fix", f"Run forge {command} --help for its arguments and a working example.")
        row.update(_guidance(root, command))
        row["next"] = _next_command(command)
        # Agents pass --json and parse stdout: a usage error under --json is one envelope on stdout
        # with stderr left empty (fleet contract). Without --json it stays on stderr, as before.
        print(dumps(row, pretty=not compact), file=sys.stdout if compact else sys.stderr)
        _log_invocation(logged, "", EXIT_FAILURE, started)
        return EXIT_FAILURE
    code = _run(args, root, compact=compact)
    if args.command not in {"mcp", "gui"}:
        _log_invocation(logged, args.command, code, started)
    return code


def _run(args: argparse.Namespace, root: argparse.ArgumentParser | None = None, *, compact: bool = False) -> int:
    # --json anywhere on the line makes every print below the compact one-line form (see main).
    if args.command == "version":
        print(dumps({"product": "Skyrim Forge", "version": VERSION}, pretty=not compact))
        return 0
    if args.command == "self-test":
        from .selftest import run_all
        value = run_all()
        print(dumps(value, pretty=not compact))
        return _exit_code(value)
    if args.command == "mcp":
        from .mcp_server import serve
        serve(args.config, args.surface or os.environ.get("SKYRIM_FORGE_MCP_SURFACE", "full"))
        return 0
    if args.command == "gui":
        from .gui import run_gui
        run_gui(args.config)
        return 0
    from .config import load_config
    from .service import ForgeService
    try:
        config = load_config(args.config)
        for read_root in args.read_root or []:
            config.extra_read_roots.append(Path(read_root).expanduser().resolve())
        service = ForgeService(config)
        match args.command:
            case "doctor":
                value = service.doctor()
                if not args.full:
                    from .environment import summarize_doctor
                    value = summarize_doctor(value)
            case "config-show": value = service.config_show()
            case "config-set": value = service.config_set(args.key, args.value)
            case "discover-tools": value = service.discover()
            case "tool-status": value = service.tool_status(args.name)
            case "tool-scan": value = service.tool_scan(args.source)
            case "tool-import": value = service.tool_import(args.source, args.identifier, args.approve, args.sha256)
            case "tool-import-all": value = service.tool_import_all(args.source, args.approve, args.include_gui)
            case "tool-configure": value = service.tool_configure(args.identifier, args.executable, args.approve)
            case "tool-reuse-reverse": value = service.tool_reuse_reverse(args.approve, args.pointer)
            case "tool-resolve": value = service.tool_resolve(args.capability)
            case "toolchain-status": value = service.toolchain_status()
            case "sdk-status": value = service.sdk_status()
            case "sdk-install": value = service.sdk_install(args.ids, args.approve, args.all, args.bootstrap)
            case "bsarch-info": value = service.bsarch_info(args.archive, args.dump)
            case "bsarch-unpack": value = service.bsarch_unpack(args.archive, args.output_dir, args.approve)
            case "bsarch-pack": value = service.bsarch_pack(args.source_dir, args.output_archive, args.approve, not args.no_compress)
            case "deadmesh-scan": value = service.deadmesh_scan(args.source, args.output_report, args.approve, not args.no_bsa)
            case "champollion-decompile": value = service.champollion_decompile(args.pex, args.output_dir, args.approve, args.recursive)
            case "synthesis-run": value = service.synthesis_run(args.pipeline_settings, args.output_dir, args.approve, args.data_folder, args.load_order, args.profile, args.target_runtime)
            case "plugin-info": value = service.plugin_info(args.path)
            case "record-query": value = service.record_query(args.path, args.signature, args.editor_id, args.form_id, args.limit)
            case "plugins": value = service.plugins(args.path)
            case "load-order": value = service.load_order(args.mo2_instance, args.plugins_file, args.root)
            case "record-conflicts": value = service.record_conflicts(args.mo2_instance, args.plugins_file, args.root, args.editor_id, args.form_key, args.signature, not args.contains, args.only_plugin or None, args.limit, args.dump)
            case "seq-build": value = service.seq_build(args.plugin, args.output_root, args.approve)
            case "archive-info": value = service.archive(args.path)
            case "mod-tree": value = service.mod_tree(args.path)
            case "capabilities": value = service.capabilities(args.identifier)
            case "lint": value = service.lint(args.paths)
            case "framework-plan-validate": value = service.framework_plan_validate(args.plan)
            case "framework-build": value = service.framework_build(args.plan, args.output_root, args.approve)
            case "papyrus-analyze": value = service.papyrus_analyze(args.scripts, args.imports)
            case "papyrus-compile": value = service.papyrus_compile(args.scripts, args.output_dir, args.imports, args.flags_file, args.approve, not args.no_optimize)
            case "native-plan-validate": value = service.native_plan_validate(args.plan)
            case "native-scaffold": value = service.native_scaffold(args.plan, args.output_dir, args.approve)
            case "native-audit": value = service.native_audit(args.project)
            case "native-binary-audit": value = service.native_binary_audit(args.dll)
            case "native-build": value = service.native_build(args.project, args.output_root, args.approve, args.configuration)
            case "fomod-validate": value = service.fomod_validate(args.root, not args.allow_unreferenced)
            case "fomod-plan-validate": value = service.fomod_plan_validate(args.plan, args.source_root)
            case "fomod-build": value = service.fomod_build(args.plan, args.source_root, args.output_root, args.approve)
            case "fomod-scaffold": value = service.fomod_scaffold(args.source_root, args.output_plan, args.module_name, args.module_version, args.approve)
            case "fomod-simulate": value = service.fomod_simulate(args.plan, args.selections, args.state, args.source_root)
            case "release-validate": value = service.release_validate(args.root, args.target, args.publication_plan)
            case "release-build": value = service.release_build(args.root, args.output, args.approve, args.target, args.publication_plan)
            case "nexus-policy-status": value = service.nexus_policy_status()
            case "nexus-scaffold": value = service.nexus_scaffold(args.release_root, args.output_plan, args.mod_name, args.mod_version, args.uploader, args.approve)
            case "nexus-plan-validate": value = service.nexus_plan_validate(args.plan, args.release_root)
            case "nexus-audit": value = service.nexus_audit(args.plan, args.release_root)
            case "nexus-build": value = service.nexus_build(args.plan, args.release_root, args.output_root, args.approve)
            case "nexus-source-pack": value = service.nexus_source_pack(args.project, args.output, args.approve, args.binary, args.commonlib_commit)
            case "nexus-changelog": value = service.nexus_changelog(args.changelog, args.mod_version, args.output, args.approve)
            case "nexus-page-render": value = service.nexus_page_render(args.plan, args.output, args.approve)
            case "plugin-plan-validate": value = service.plan_validate(args.path)
            case "plugin-build": value = service.plugin_build(args.path, args.output_dir, args.approve)
            case "automation-validate": value = service.automation_validate(args.path)
            case "automation-run": value = service.automation_run(args.path, args.approve, not args.discard_transaction)
            case "audio-inspect": value = service.audio_inspect(args.path)
            case "audio-extract-fuz": value = service.audio_extract_fuz(args.fuz, args.output_dir, args.approve)
            case "audio-create-fuz": value = service.audio_create_fuz(args.xwm, args.output, args.approve, args.lip)
            case "voice-path-validate": value = service.voice_path_validate(args.root)
            case "skse-inspect-pe": value = service.skse_inspect_pe(args.dll)
            case "skse-audit-imports": value = service.skse_audit_imports(args.dll)
            case "skse-verify-reproducible": value = service.skse_verify_reproducible(args.built, args.reference)
            case "framework-correlate-logs": value = service.framework_correlate_logs(args.mod_root, args.log_dir)
            case "runtime-logs": value = service.runtime_logs(args.folder, args.plugin, args.full)
            case "fomod-test-install": value = service.fomod_test_install(args.plan, args.source_root, args.approve, args.selections, args.state, args.all_branches)
            case "texture-inspect": value = service.texture_inspect(args.path)
            case "architect-recommend": value = service.architecture_recommend(args.request)
            case "knowledge-status": value = service.knowledge_status()
            case "knowledge-lookup": value = service.knowledge_lookup(args.id)
            case "quality-plan": value = service.quality_plan(args.types)
            case "quality-audit": value = service.quality_audit(args.report)
            case "perf-compare": value = service.performance_compare(args.baseline, args.candidate, args.tolerance)
            case "perf-ingest": value = service.performance_ingest(args.csv, args.output, args.scenario, args.approve, args.metric, args.process)
            case "maintain":
                if args.schedule or args.unschedule or args.schedule_status:
                    action = "install" if args.schedule else ("remove" if args.unschedule else "status")
                    value = service.maintain_schedule(action, day=args.schedule_day, time=args.schedule_time, approved=args.approve)
                else:
                    value = service.maintain(args.days, args.keep_backups, args.apply, args.fix_roots, not args.no_self_test, args.approve)
            case "texture-generate": value = service.texture_generate(args.kind, args.output, size=args.size, fmt=args.format, seed=args.seed, primary=args.primary, secondary=args.secondary, octaves=args.octaves, frequency=args.frequency, cells=args.cells, strength=args.strength, flip_green=args.flip_green, preview=args.preview, source=args.source, approved=args.approve)
            case "bsa-info": value = service.bsa_info(args.archive)
            case "bsa-extract": value = service.bsa_extract(args.archive, args.output_dir, args.approve, args.only)
            case "bsa-pack": value = service.bsa_pack(args.source_dir, args.output, args.approve, not args.no_compress, args.version)
            case "pex-info": value = service.pex_info(args.path)
            case "papyrus-check": value = service.papyrus_check(args.scripts, args.imports, args.flags_file, args.compiler)
            case "nif-info": value = service.nif_info(args.path)
            case "nif-refs": value = service.nif_refs(args.path, args.data, args.archive)
            case "nif-blender": value = service.nif_blender(args.mode, args.source, args.output, args.approve)
            case "bodyslide-oracle": value = service.bodyslide_oracle(args.mod, args.output, args.approve, args.outfit, args.shipped, args.preset, args.preset_name)
            case "data-validate": value = service.data_validate(args.paths)
            case "audio-encode": value = service.audio_encode(args.wav, args.output, args.approve, args.bitrate)
            case "audio-lip": value = service.audio_lip(args.wav, args.text, args.output, args.approve, args.language)
            case "voice-generate": value = service.voice_generate(args.wav, args.text, args.output, args.approve, args.language, args.bitrate)
            case "deploy": value = service.deploy(args.source, args.approve, args.to, args.id, args.force)
            case "undeploy": value = service.undeploy(args.source_or_id, args.approve, args.to, force_restore=args.force_restore)
            case "ck-info": value = service.ck_info()
            case "ck-run": value = service.ck_run(args.switch, args.plugin, args.extra, args.approve)
            case "check": value = service.check(args.root, args.package)
            case "facts":
                value = service.facts(args.query)
                if not args.query and not args.full:
                    value = _bounded_facts(value)
            case "plan": value = service.plan(args.goal)
            case "guide": value = service.guide(args.topic)
            case "verify": value = service.verify(args.quick)
            case "nexus-mod": value = service.nexus_mod(args.mod_id, args.game, args.description)
            case "nexus-find": value = service.nexus_find(args.name, args.game, args.limit)
            case "tools-lock-status": value = service.tools_lock_status()
            case "tools-sync": value = service.tools_sync(args.only or None, args.approve)
            case "worker-status": value = service.worker_status()
            case "worker-build": value = service.worker_build(args.approve)
            case "records-find":
                if args.from_index:
                    value = service.records_index_find(args.editor_id or args.name, args.limit)
                else:
                    value = service.records_find(args.mo2_instance, args.plugins_file, args.root, args.editor_id, args.name, args.signature, args.exact, args.plugin, args.limit)
            case "records-show": value = service.records_show(args.mo2_instance, args.plugins_file, args.root, args.form_key, args.fields)
            case "records-conflicts": value = service.records_conflicts(args.mo2_instance, args.plugins_file, args.root, args.plugin, args.limit)
            case "records-index": value = service.records_index(args.mo2_instance, args.plugins_file, args.root)
            case "records-override": value = service.records_override(args.mo2_instance, args.plugins_file, args.root, args.form_key, args.target, args.approve)
            case "records-overlap": value = service.records_overlap(args.mo2_instance, args.plugins_file, args.root, args.target, args.limit)
            case "records-validate": value = service.records_validate(args.mo2_instance, args.plugins_file, args.root, args.target)
            case "records-new": value = service.records_new(args.target, args.signature, args.editor_id, args.approve, args.script, args.start_enabled, args.light, args.mo2_instance, args.plugins_file, args.root)
            case "spriggit-export": value = service.spriggit_export(args.plugin, args.output_dir, args.approve)
            case "spriggit-build": value = service.spriggit_build(args.yaml_dir, args.output, args.approve)
            case "spriggit-roundtrip": value = service.spriggit_roundtrip(args.plugin, args.work_dir, args.approve)
            case _: raise AssertionError(args.command)
        if args.command == "capabilities" and not args.identifier and isinstance(value, dict):
            if args.full:
                value["commands"] = subcommands(root)
                value["command_help"] = command_help(root)
            else:
                value = _bounded_capabilities(value, root)
        print(dumps(value, pretty=not compact))
        return _exit_code(value)
    except (ForgeError, OSError, UsageError) as exc:
        print(dumps(_failure(exc, args, root or parser(), EXIT_FAILURE), pretty=not compact), file=sys.stderr)
        return EXIT_FAILURE
    except Exception as exc:
        print(dumps(_failure(exc, args, root or parser(), EXIT_BUG), pretty=not compact), file=sys.stderr)
        return EXIT_BUG


if __name__ == "__main__":
    raise SystemExit(main())
