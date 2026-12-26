"""Small data kinds: BodySlide slider presets and slider groups (XML), INI files (game tweaks and SKSE plugin INIs)
and the Mantella config.ini, whose prompts and decision model fail quietly at run time.

Quirks the game or the plugin tolerates are warnings, not errors: keys before any [Section] (many SKSE plugins
read flat key=value files), values that do not match the Bethesda type prefix (bFoo, iFoo, fFoo, uFoo, sFoo).
Framework INIs (_DISTR, _KID, _SWAP, SkyPatcher, FLM) belong to `lint`, which owns their grammars.
"""
from __future__ import annotations

import configparser
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .errors import ValidationError

FRAMEWORK_SUFFIXES = ("_distr.ini", "_kid.ini", "_swap.ini", "_flm.ini")
PREFIX_RX = {"b": re.compile(r"^[01]$|^(true|false)$", re.I), "i": re.compile(r"^-?\d+$"), "u": re.compile(r"^\d+$"),
             "f": re.compile(r"^-?\d+(\.\d*)?([eE][-+]?\d+)?$|^-?\.\d+$")}


# Prompt variables of the Mantella Remake (config.ini comments and default prompts, 2026-12-25). A config also
# documents its own variables in the comment above each prompt; those count too, so a newer version stays valid.
MANTELLA_VARIABLES = frozenset(
    "player_name player_description player_equipment game name names names_w_player bio bios trust equipment location weather "
    "time time_group language conversation_summary conversation_summaries bios_and_summaries private_thoughts actions lorebook "
    "reply_format voice_sounds voice_moods voice_styles".split())
MANTELLA_TOKEN = re.compile(r"\{([^{}\r\n]*)\}")
MANTELLA_NO_VARIABLES = {"radiant_start_prompt"}


def _issue(severity: str, code: str, message: str, line: int = 0) -> dict[str, Any]:
    return {"severity": severity, "code": code, "line": line, "message": message}


def _report(path: Path, kind: str, issues: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    errors = sum(item["severity"] == "error" for item in issues)
    return {"result": "FAIL" if errors else "PASS", "file": str(path), "kind": kind, "errors": errors,
            "warnings": sum(item["severity"] == "warning" for item in issues), "issues": issues, **extra}


def _xml(path: Path) -> ET.Element:
    try:
        return ET.fromstring(Path(path).read_bytes().lstrip(b"\xef\xbb\xbf"))
    except ET.ParseError as exc:
        raise ValidationError(f"{Path(path).name}: XML does not parse: {exc}") from exc


def bodyslide_preset(path: Path) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    try:
        root = _xml(path)
    except ValidationError as exc:
        return _report(path, "bodyslide-preset", [_issue("error", "BS-XML", str(exc))])
    if root.tag != "SliderPresets":
        issues.append(_issue("error", "BS-ROOT", f"root <{root.tag}> must be <SliderPresets>"))
    presets = root.findall("Preset")
    if not presets:
        issues.append(_issue("error", "BS-EMPTY", "no <Preset name=... set=...>"))
    for preset in presets:
        label = preset.get("name") or "?"
        if not preset.get("name"):
            issues.append(_issue("error", "BS-NAME", "a <Preset> has no name"))
        if not preset.get("set"):
            issues.append(_issue("warning", "BS-SET", f"preset {label!r} names no slider set"))
        for slider in preset.findall("SetSlider"):
            if not slider.get("name"):
                issues.append(_issue("error", "BS-SLIDER", f"preset {label!r}: a SetSlider has no name"))
            if slider.get("size") not in ("big", "small"):
                issues.append(_issue("error", "BS-SIZE", f"slider {slider.get('name')!r}: size must be big or small"))
            try:
                value = float(slider.get("value", ""))
                if not -100 <= value <= 200:
                    issues.append(_issue("warning", "BS-VALUE", f"slider {slider.get('name')!r}: value {value} is unusual"))
            except ValueError:
                issues.append(_issue("error", "BS-VALUE", f"slider {slider.get('name')!r}: value is not a number"))
    return _report(path, "bodyslide-preset", issues, presets=len(presets))


def slider_groups(path: Path) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    try:
        root = _xml(path)
    except ValidationError as exc:
        return _report(path, "slider-group", [_issue("error", "SG-XML", str(exc))])
    if root.tag != "SliderGroups":
        issues.append(_issue("error", "SG-ROOT", f"root <{root.tag}> must be <SliderGroups>"))
    groups = root.findall("Group")
    for group in groups:
        if not group.get("name"):
            issues.append(_issue("error", "SG-NAME", "a <Group> has no name"))
        if not group.findall("Member"):
            issues.append(_issue("warning", "SG-EMPTY", f"group {group.get('name')!r} has no members"))
    return _report(path, "slider-group", issues, groups=len(groups))


def _mantella(parser: configparser.RawConfigParser, text: str) -> list[dict[str, Any]]:
    """Mantella checks these two when a conversation starts and only its log says so: a prompt with an unknown
    {variable} is replaced by the built-in prompt, and a chat model as decision model fails every speaker choice."""
    lines = text.splitlines()
    places: dict[str, int] = {}
    notes: dict[str, str] = {}
    prompts: dict[str, str] = {}  # read from the lines: the INI reader cuts a value at " ;"
    comment: list[str] = []
    section = last = ""
    for number, line in enumerate(lines, 1):
        if line.startswith((";", "#")):
            comment.append(line[1:].strip())
            continue
        if not line.strip() or line.strip().startswith((";", "#")):  # neither ends the value above it
            comment = []
            continue
        if line[:1].isspace():  # an indented line continues the value above it
            if last in prompts:
                prompts[last] += "\n" + line
            continue
        if re.fullmatch(r"\[[^\]]+\]", line.strip()):
            section = line.strip()[1:-1]
        found = re.match(r"([^=:]+)[=:](.*)", line)  # the INI reader takes "key: value" too and ignores the case of keys
        key, value = (found[1].strip().casefold(), found[2]) if found else ("", "")
        last = key if section == "Prompts" else ""
        if key:
            if section == "Prompts" and key.endswith("_prompt"):
                prompts[key] = value
            places.setdefault(key, number)
            notes.setdefault(key, "\n".join(comment))
        comment = []
    issues = []
    for key, value in prompts.items():
        documented = set(re.findall(r"^(\w+) = ", notes.get(key, ""), re.M)) | set(MANTELLA_TOKEN.findall(notes.get(key, "")))
        allowed = MANTELLA_VARIABLES | documented
        # {if ...}, {else}, {else if ...} and {end if} are the prompt language's own words, not variables.
        used = {token for token in MANTELLA_TOKEN.findall(value) if not re.match(r"(if|else|end if|elif)\b", token.strip())}
        if key in MANTELLA_NO_VARIABLES:
            if used:
                issues.append(_issue("error", "MANTELLA-VARIABLE", f"{key} supports no variables, it has: {', '.join(sorted(used))}", places.get(key, 0)))
            continue
        unknown = sorted(used - allowed)
        if unknown:
            issues.append(_issue("error", "MANTELLA-VARIABLE", f"{key} uses unknown variable(s) {', '.join('{' + name + '}' for name in unknown)}: "
                                 "Mantella then drops the whole prompt for its built-in one", places.get(key, 0)))
    settings = {name.casefold(): value for name, value in parser.items("LLM")}
    key = "game_master_decision_model"
    model, service = settings.get(key, "").strip(), settings.get("game_master_decision_service", "").strip()
    if model and settings.get("game_master_use_decision_model", "").strip().casefold() == "true" and not service.casefold().startswith("http"):
        listed = {item.strip() for row in re.findall(r"^Options: (.+)$", notes.get(key, ""), re.M) for item in row.split(",")}
        chat = sorted(name for name, value in settings.items() if name != key and name.endswith("model") and value.strip() == model)
        if model not in listed and chat:
            issues.append(_issue("error", "MANTELLA-DECISION-MODEL", f"{key} = {model} is a chat model (also set as {chat[0]}); a decision model picks "
                                 "the next speaker and a chat model fails every such call", places.get(key, 0)))
        elif model not in listed:
            issues.append(_issue("warning", "MANTELLA-DECISION-MODEL", f"{key} = {model} is not in the list Mantella loaded; check that "
                                 f"{service or 'the service'} offers it as a decision model (OpenRouter: output type 'decisions')", places.get(key, 0)))
    return issues


def ini(path: Path) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    text = Path(path).read_bytes().decode("utf-8-sig", errors="replace")
    parser = configparser.RawConfigParser(strict=False, interpolation=None, comment_prefixes=(";", "#"), inline_comment_prefixes=(";",))
    parser.optionxform = str  # type: ignore[assignment]
    first = next((n for n, line in enumerate(text.splitlines(), 1) if line.strip() and not line.strip().startswith((";", "#"))), 0)
    if first and not text.splitlines()[first - 1].strip().startswith("["):
        issues.append(_issue("warning", "INI-NO-SECTION", "keys before any [Section]: fine for SKSE plugins that read flat files, "
                             "ignored by the game's own INI loader", first))
        text = "[__top__]\n" + text
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        return _report(path, "ini", [_issue("error", "INI-SYNTAX", str(exc).splitlines()[0])] + issues)
    keys = 0
    for section in parser.sections():
        for key, value in parser.items(section):
            keys += 1
            rule = PREFIX_RX.get(key[:1]) if len(key) > 1 and key[1:2].isupper() else None
            if rule and not rule.match(value.strip()):
                issues.append(_issue("warning", "INI-TYPE", f"[{section}] {key}={value}: value does not match its {key[0]!r} prefix"))
    if parser.has_section("Prompts") and parser.has_section("LLM") and any(key.casefold().endswith("_prompt") for key in parser.options("Prompts")):
        issues += _mantella(parser, text)
        return _report(path, "mantella-config", issues, sections=len(parser.sections()), keys=keys, prompts=len(parser.options("Prompts")))
    return _report(path, "ini", issues, sections=len([s for s in parser.sections() if s != "__top__"]), keys=keys)


def validate(path: Path) -> dict[str, Any]:
    low = Path(path).as_posix().casefold()
    if low.endswith(".xml") and "sliderpresets" in low:
        return bodyslide_preset(path)
    if low.endswith(".xml") and "slidergroups" in low:
        return slider_groups(path)
    if low.endswith(".ini"):
        if low.endswith(FRAMEWORK_SUFFIXES) or "/skypatcher/" in low:
            raise ValidationError(f"{Path(path).name} is a framework config: use `forge lint`, which owns that grammar")
        return ini(path)
    raise ValidationError(f"no data-kind validator for {Path(path).name}: BodySlide SliderPresets/SliderGroups .xml or .ini")


def validate_paths(paths: list[Path]) -> dict[str, Any]:
    reports = [validate(path) for path in paths]
    return {"result": "FAIL" if any(r["result"] == "FAIL" for r in reports) else "PASS", "files": len(reports),
            "errors": sum(r["errors"] for r in reports), "warnings": sum(r["warnings"] for r in reports), "reports": reports}
