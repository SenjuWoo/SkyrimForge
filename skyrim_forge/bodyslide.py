"""BodySlide as the judge of a generated outfit: build it with a private copy of the installed BodySlide and compare.

A generated .osp/.osd/.tri can satisfy every reader in this package while BodySlide drops its sliders without a
word. BodySlide resolves its settings, projects and log from its own program folder (BodySlideApp.cpp), so a copy
of the program with its own Config.xml reads only the staged project and writes only to the target folder; the
installed BodySlide and the game Data folder are never written.

Formats: a TRI starts with the bytes "PIRT", then holds per shape and morph a scale and i16 offsets (TriFile.cpp).
Skyrim SE shapes keep vertices in the shape block, or in NiSkinPartition when skinned; a BSDynamicTriShape keeps
the positions that count in its own array at the end of the block (nif.xml). An OSD is "\0DSO", u32 version, u32
count, then per data set a u8-length name, a u16 count and that many u16 index + 3 float rows (DiffData.cpp).
"""
from __future__ import annotations

import math
import os
import shutil
import struct
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from . import nif
from .config import ForgeConfig
from .errors import SafetyError, ToolError, ValidationError
from .safety import reject_symlink_chain, require_approval, require_within
from .tools import resolve_tool, run_process
from .util import json_dump, promote

GROUP = "ForgeOracle"
APP_FOLDERS = ("res", "lang", "RefTemplates")
SHAPE_TYPES = {"BSTriShape", "BSDynamicTriShape", "BSSubIndexTriShape", "BSMeshLODTriShape"}
OSD_MAGIC = b"\x00DSO"
TRI_MAGIC = b"PIRT"
MORPH_TOLERANCE = 0.001
VERTEX_TOLERANCE = 0.01
TRANSFORM_TOLERANCE = 0.001


def _parts(value: str) -> list[str]:
    return [part for part in value.replace("\\", "/").split("/") if part]


def _inside(root: Path, relative: str) -> Path:
    """A path a project file names, refused when it would leave its folder."""
    parts = _parts(relative)
    if any(part in (".", "..") or ":" in part for part in parts) or relative.startswith(("/", "\\")):
        raise SafetyError(f"BodySlide project names a path outside its folder: {relative!r}")
    return root.joinpath(*parts)


def _child(root: Path | None, name: str) -> Path | None:
    if root is None or not root.is_dir():
        return None
    return next((item for item in root.iterdir() if item.is_dir() and item.name.casefold() == name.casefold()), None)


def project_root(mod: Path) -> Path:
    """The folder that holds SliderSets: CalienteTools\\BodySlide inside a mod folder, or the folder itself."""
    for base in (mod, _child(mod, "Data")):
        found = _child(_child(base, "CalienteTools"), "BodySlide")
        if _child(found, "SliderSets"):
            return found  # type: ignore[return-value]
    if _child(mod, "SliderSets"):
        return mod
    raise ValidationError(f"no BodySlide project in {mod}: expected CalienteTools\\BodySlide\\SliderSets")


def _true(node: ET.Element | None, attribute: str, default: bool = False) -> bool:
    value = node.get(attribute) if node is not None else None
    return default if value is None else value.strip().casefold() in ("true", "1")


def _xml(path: Path) -> ET.Element:
    try:
        return ET.fromstring(path.read_bytes().lstrip(b"\xef\xbb\xbf"))
    except (ET.ParseError, LookupError, ValueError) as exc:  # the last two: an encoding the parser does not know
        raise ValidationError(f"{path.name}: XML does not parse: {exc}") from exc


def _folders(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def _slider_data(item: ET.Element) -> list[tuple[str, str, tuple[str, ...]]]:
    """(file, data name or "" for .bsd, folders searched) of every <Data>, as SliderSet::LoadSetDiffData resolves them."""
    own = _folders(item.findtext("DataFolder") or "")
    shapes = {node.get("target") or "": _folders(node.get("DataFolder") or "") for node in item.findall("Shape")}
    rows = []
    for node in item.iterfind("Slider/Data"):
        value = (node.text or "").strip().replace("\\", "/")
        if len(value) <= 4:
            continue  # BodySlide skips these itself
        folders = own if _true(node, "local") else shapes.get(node.get("target") or "") or own
        name, _, data = (value, "", "") if value.casefold().endswith(".bsd") else value.rpartition("/")
        rows.append((name, data, tuple(folders)))
    return rows


def slider_sets(project: Path, broken: list[str] | None = None) -> list[dict[str, Any]]:
    """What each <SliderSet> reads and writes (SliderSet.cpp names the elements). Files that do not parse raise,
    or are named in broken when the caller passes a list."""
    rows: list[dict[str, Any]] = []
    folder = _child(project, "SliderSets")
    for path in sorted(folder.rglob("*")) if folder else []:
        if path.suffix.casefold() not in (".osp", ".xml"):
            continue
        try:
            root = _xml(path)
        except ValidationError as exc:
            if broken is None:
                raise
            broken.append(str(exc))
            continue
        for item in root.findall("SliderSet"):
            output = item.find("OutputFile")
            data_folder = item.findtext("DataFolder") or ""
            named = [data_folder, *(node.get("DataFolder") or "" for node in item.findall("Shape"))]
            rows.append({
                "name": item.get("name") or "", "file": path, "data_folder": data_folder,
                "output_path": item.findtext("OutputPath") or "",
                "output": (output.text or "") if output is not None else "",
                "weights": _true(output, "GenWeights", True), "prevent_morphs": _true(output, "PreventMorphFile"),
                "folders": {part for value in named for part in _folders(value)},
                "sources": [node.text.strip() for node in item.findall("SourceFile") if node.text and node.text.strip()],
                "data": _slider_data(item),
                "morph_sliders": [slider.get("name") or "" for slider in item.findall("Slider")
                                  if slider.findall("Data") and not any(_true(slider, flag) for flag in ("zap", "uv", "hidden", "clamp"))],
            })
    return rows


def read_osd(path: Path) -> set[str]:
    """Names of the data sets in an .osd file."""
    data = path.read_bytes()
    if data[:4] != OSD_MAGIC:
        raise ValidationError("the first bytes must be 00 44 53 4F, or BodySlide ignores the file")
    names: set[str] = set()
    try:
        at = 12
        for _ in range(struct.unpack_from("<I", data, 8)[0]):
            length = data[at]
            count = struct.unpack_from("<H", data, at + 1 + length)[0]
            names.add(data[at + 1:at + 1 + length].decode("utf-8", "replace"))
            at += 3 + length + 14 * count
    except (struct.error, IndexError) as exc:
        raise ValidationError(f"OSD truncated ({exc})") from exc
    if at > len(data):
        raise ValidationError(f"OSD truncated: {at - len(data)} bytes are missing")
    return names


def read_tri(path: Path) -> dict[str, dict[str, Any]]:
    """{"position" or "uv": {shape: {morph: {"scale": float, "offsets": {vertex: (x, y[, z])}}}}}"""
    data = Path(path).read_bytes()
    if data[:4] != TRI_MAGIC:
        raise ValidationError(f"{Path(path).name}: not a BodySlide TRI file")
    position = 4
    result: dict[str, dict[str, Any]] = {"position": {}, "uv": {}}

    def take(fmt: str) -> tuple[Any, ...]:
        nonlocal position
        values = struct.unpack_from("<" + fmt, data, position)
        position += struct.calcsize("<" + fmt)
        return values

    def text() -> str:
        length = take("B")[0]
        return take(f"{length}s")[0].decode("utf-8", "replace")

    try:
        for kind, axes in (("position", 3), ("uv", 2)):
            if kind == "uv" and position == len(data):
                break  # older files end before the UV section
            for _ in range(take("H")[0]):
                shape = result[kind].setdefault(text(), {})
                for _ in range(take("H")[0]):
                    name = text()
                    scale, count = take("fH")
                    if not math.isfinite(scale):
                        raise ValidationError(f"{Path(path).name}: morph {name} has the scale {scale}")
                    offsets = {}
                    for _ in range(count):
                        vertex, *values = take("H" + "h" * axes)
                        offsets[vertex] = tuple(value * scale for value in values)
                    shape[name] = {"scale": scale, "offsets": offsets}
    except struct.error as exc:
        raise ValidationError(f"{Path(path).name}: TRI truncated ({exc})") from exc
    if position != len(data):
        raise ValidationError(f"{Path(path).name}: {len(data) - position} bytes after the TRI data")
    return result


def read_shapes(path: Path) -> list[dict[str, Any]]:
    """Name, transform, vertex positions, triangle count and BODYTRI path of every shape in a Skyrim SE mesh, in file order."""
    mesh = nif.read(path)
    if not mesh["size_ok"]:
        raise ValidationError(f"{Path(path).name}: the file is cut off or damaged: its blocks and footer do not add up to its size")
    if mesh["bs_version"] != 100:
        raise ValidationError(f"{Path(path).name}: {mesh['game']} mesh; vertices are read from Skyrim SE meshes only (BS version 100)")
    data, blocks, strings = mesh["_data"], mesh["blocks"], mesh["strings"]

    def number(offset: int) -> int:
        return struct.unpack_from("<i", data, offset)[0]

    def string(offset: int) -> str:
        index = number(offset)
        return strings[index] if 0 <= index < len(strings) else ""

    def block(index: int, kind: str) -> int | None:
        return blocks[index]["offset"] if 0 <= index < len(blocks) and blocks[index]["type"] == kind else None

    shapes = []
    try:
        for entry in blocks:
            if entry["type"] not in SHAPE_TYPES:
                continue
            at = entry["offset"]
            name = string(at)
            extras = struct.unpack_from("<I", data, at + 4)[0]
            if extras > len(blocks):
                raise ValidationError(f"{Path(path).name}: {extras} extra-data references are not plausible")
            refs = struct.unpack_from(f"<{extras}i", data, at + 8)
            end = at + entry["size"]
            transform = struct.unpack_from("<13f", data, at + 16 + 4 * extras)
            # controller 4, flags 4, translation 12, rotation 36, scale 4, collision 4, bounding sphere 16
            at += 8 + 4 * extras + 80
            skin = number(at)
            descriptor, triangles, count, size = struct.unpack_from("<QHHI", data, at + 12)  # after skin, shader, alpha
            start, stride = at + 28, (descriptor & 0xF) * 4
            if entry["type"] == "BSDynamicTriShape":
                start += size
                particles = struct.unpack_from("<I", data, start)[0]  # when set: half-float positions and normals, then triangles
                start += 4 + (12 * count + 6 * triangles if particles else 0)
                count, stride = struct.unpack_from("<I", data, start)[0] // 16, 16
                start += 4
            elif not size:
                start = count = 0
                partition = block(number(blocks[skin]["offset"] + 4), "NiSkinPartition") if 0 <= skin < len(blocks) else None
                if partition is not None:
                    _partitions, total, stride = struct.unpack_from("<III", data, partition)
                    start, count = partition + 20, total // stride if stride else 0
                    end = partition + next(item["size"] for item in blocks if item["offset"] == partition)
            if count and (stride < 12 or start + count * stride > end):
                raise ValidationError(f"{Path(path).name}: {name}: the vertices do not fit in their block")
            extra = [offset for offset in (block(ref, "NiStringExtraData") for ref in refs) if offset is not None]
            shapes.append({"name": name, "transform": transform, "triangles": triangles, "positions": [struct.unpack_from("<3f", data, start + index * stride) for index in range(count)],
                           "body_tri": next((string(offset + 4) for offset in extra if string(offset) == "BODYTRI"), "")})
    except struct.error as exc:
        raise ValidationError(f"{Path(path).name}: shape block truncated ({exc})") from exc
    return shapes


def _issue(code: str, message: str, file: str, severity: str = "error") -> dict[str, Any]:
    return {"severity": severity, "code": code, "file": file, "message": message}


def _worst(pairs: Any) -> tuple[float, int]:
    """Largest distance and its vertex; a NaN coordinate counts as infinitely far."""
    best = (0.0, -1)
    for vertex, one, two in pairs:
        delta = math.dist(one, two)
        if not delta <= best[0]:
            best = (delta if math.isfinite(delta) else math.inf, vertex)
    return best


def _shown(value: float) -> float | None:
    return round(value, 6) if math.isfinite(value) else None  # JSON has no infinity


def _unreadable(label: str, counted: str, exc: Exception) -> dict[str, Any]:
    return {"file": label, counted: 0, "largest_difference": None, "issues": [_issue("UNREADABLE", f"the shipped file: {exc}", label)]}


def compare_tri(reference: Path, shipped: Path, label: str = "") -> dict[str, Any]:
    label = label or Path(shipped).name
    expected = read_tri(reference)
    try:
        actual = read_tri(shipped)
    except ValidationError as exc:
        return _unreadable(label, "morphs_compared", exc)
    issues: list[dict[str, Any]] = []
    largest, compared = 0.0, 0
    for kind, zero in (("position", (0.0, 0.0, 0.0)), ("uv", (0.0, 0.0))):
        for shape in sorted(set(expected[kind]) | set(actual[kind])):
            left, right = expected[kind].get(shape, {}), actual[kind].get(shape, {})
            for side, other, code, where in ((left, right, "TRI-MISSING", "missing from the shipped file"),
                                             (right, left, "TRI-EXTRA", "not in BodySlide's own build")):
                lost = sorted(name for name, morph in side.items() if name not in other and any(any(v) for v in morph["offsets"].values()))
                if lost:
                    issues.append(_issue(code, f"{shape}: {len(lost)} {kind} morph(s) {where}: {', '.join(lost[:6])}", label))
            for name in sorted(set(left) & set(right)):
                compared += 1
                one, two = left[name], right[name]
                # Offsets are i16 steps of the scale, cut off instead of rounded, so two writers can differ by a step each.
                # Only BodySlide's scale counts: a damaged shipped scale must not widen its own tolerance.
                allowed = MORPH_TOLERANCE + 2 * abs(one["scale"])
                delta, vertex = _worst((v, one["offsets"].get(v, zero), two["offsets"].get(v, zero))
                                       for v in sorted(set(one["offsets"]) | set(two["offsets"])))
                if not delta <= allowed:
                    issues.append(_issue("TRI-DELTA", f"{shape}/{name}: vertex {vertex} is {delta:.4f} off (allowed {allowed:.4f})", label))
                largest = max(largest, delta)
    return {"file": label, "morphs_compared": compared, "largest_difference": _shown(largest), "issues": issues}


def compare_nif(reference: Path, shipped: Path, label: str = "") -> dict[str, Any]:
    label = label or Path(shipped).name
    expected = read_shapes(reference)
    try:
        actual = read_shapes(shipped)
    except ValidationError as exc:
        return _unreadable(label, "vertices_compared", exc)
    issues: list[dict[str, Any]] = []
    largest, compared = 0.0, 0
    names, own_names = [shape["name"] for shape in expected], [shape["name"] for shape in actual]
    if sorted(names) != sorted(own_names):
        issues.append(_issue("NIF-SHAPES", f"shapes {own_names} differ from BodySlide's {names}", label))
    remaining = list(actual)
    for one in expected:
        two = next((shape for shape in remaining if shape["name"] == one["name"]), None)
        if two is None:
            continue
        remaining.remove(two)
        if len(one["positions"]) != len(two["positions"]):
            issues.append(_issue("NIF-VERTICES", f"{one['name']}: {len(two['positions'])} vertices, BodySlide wrote {len(one['positions'])}", label))
        else:
            compared += len(one["positions"])
            delta, vertex = _worst((index, a, b) for index, (a, b) in enumerate(zip(one["positions"], two["positions"])))
            if not delta <= VERTEX_TOLERANCE:
                issues.append(_issue("NIF-POSITION", f"{one['name']}: vertex {vertex} is {delta:.4f} units off (allowed {VERTEX_TOLERANCE})", label))
            largest = max(largest, delta)
            if one["triangles"] != two["triangles"]:
                issues.append(_issue("NIF-TRIANGLES", f"{one['name']}: {two['triangles']} triangles, BodySlide wrote {one['triangles']}", label))
        if not all(abs(a - b) <= TRANSFORM_TOLERANCE for a, b in zip(one["transform"], two["transform"])):  # false for a NaN
            issues.append(_issue("NIF-TRANSFORM", f"{one['name']}: position, rotation or scale of the shape differs from BodySlide's", label))
        if one["body_tri"].casefold() != two["body_tri"].casefold():
            issues.append(_issue("NIF-BODYTRI", f"{one['name']}: BODYTRI is {two['body_tri']!r}, BodySlide wrote {one['body_tri']!r}", label))
    return {"file": label, "vertices_compared": compared, "largest_difference": _shown(largest), "issues": issues}


def _select(project: Path, outfits: list[str], output: Path) -> list[dict[str, Any]]:
    broken: list[str] = []
    everything = slider_sets(project, broken)
    if broken and not outfits:
        raise ValidationError(f"{broken[0]}; name the outfits to check with --outfit to leave this file out")
    if not everything:
        raise ValidationError(f"no <SliderSet> in {project / 'SliderSets'}")
    chosen = {name.casefold() for name in outfits}
    unknown = chosen - {item["name"].casefold() for item in everything}
    if unknown:
        raise ValidationError(f"outfit not in this project: {', '.join(sorted(unknown))}; it has: {', '.join(sorted(item['name'] for item in everything))[:1000]}")
    sets = [item for item in everything if not chosen or item["name"].casefold() in chosen]
    targets: dict[str, dict[str, Any]] = {}
    files: dict[str, Path] = {}
    for item in sets:
        if not item["name"] or not item["output"]:
            raise ValidationError(f"{item['file'].name}: a SliderSet has no name or no OutputFile")
        item["target"] = "/".join(_parts(item["output_path"]) + _parts(item["output"]))
        _inside(output, item["target"])
        first = targets.setdefault(item["target"].casefold(), item)
        if first is not item:  # body variants of one outfit; BodySlide would build only one of them
            advice = "build one at a time with --outfit" if first["name"] != item["name"] else f"see {first['file'].name} and {item['file'].name}"
            raise ValidationError(f"'{first['name']}' and '{item['name']}' both write {item['target']}; {advice}")
        if files.setdefault(item["file"].name.casefold(), item["file"]) != item["file"]:
            raise ValidationError(f"two slider-set files are named {item['file'].name}; build one at a time with --outfit")
    return sets


def _private_copy(program: Path, project: Path, sets: list[dict[str, Any]], work: Path) -> tuple[Path, list[str]]:
    app, own, data = work / "app", work / "project", work / "data"
    for folder in (app, data, *(own / name for name in ("SliderSets", "ShapeData", "SliderGroups", "SliderPresets", "SliderCategories"))):
        folder.mkdir(parents=True)
    shutil.copyfile(program, app / program.name)  # contents only: a read-only copy could not be removed afterwards
    for name in APP_FOLDERS:
        if (program.parent / name).is_dir():
            shutil.copytree(program.parent / name, app / name, copy_function=shutil.copyfile)
    for path in {item["file"] for item in sets}:
        shutil.copyfile(path, own / "SliderSets" / path.name)
    shapes, borrowed = _child(project, "ShapeData") or project / "ShapeData", []
    for folder in sorted({name for item in sets for name in item["folders"]}):
        source = _inside(shapes, folder)
        if not source.is_dir():  # shared body data the mod refers to but does not ship
            source = _inside(program.parent / "ShapeData", folder)
            if not source.is_dir():
                raise ValidationError(f"ShapeData folder is neither in the mod nor in the installed BodySlide: {folder}")
            borrowed.append(folder)
        shutil.copytree(source, _inside(own / "ShapeData", folder), dirs_exist_ok=True, copy_function=shutil.copyfile)
    for item in sets:  # every other path the project names must stay inside the copy too
        for name in item["sources"]:
            _inside(own, name)
        for name, _data, _where in item["data"]:
            _inside(own, name)
    members = "".join(f"<Member name={quoteattr(item['name'])}/>" for item in sets)
    (own / "SliderGroups" / f"{GROUP}.xml").write_text(f'<SliderGroups><Group name="{GROUP}">{members}</Group></SliderGroups>', encoding="utf-8")
    (app / "Config.xml").write_text(
        "<Config><TargetGame>4</TargetGame><WarnMissingGamePath>false</WarnMissingGamePath><BSATextureScan>false</BSATextureScan>"
        f"<GameDataPath>{escape(str(data))}\\</GameDataPath><ProjectPath>{escape(str(own))}</ProjectPath><LogLevel>3</LogLevel></Config>",
        encoding="utf-8")
    return app, borrowed


def _preset(path: Path, wanted: str) -> str:
    """The preset BodySlide will use. It builds with slider defaults, and only logs it, when the file or name is wrong."""
    names = [node.get("name") or "" for node in _xml(path).findall("Preset")]
    if not names:
        raise ValidationError(f"{path.name}: no <Preset> in it; --preset needs a BodySlide SliderPresets XML file")
    if wanted and wanted not in names:
        raise ValidationError(f"{path.name} has no preset {wanted!r}; it has: {', '.join(names)[:1000]}")
    return wanted or names[0]


def _missing_data(item: dict[str, Any], shape_data: Path) -> list[dict[str, Any]]:
    """Slider data the project names and BodySlide will not find; it drops those sliders without a word."""
    issues, lost = [], []
    known: dict[Path, set[str] | None] = {}  # None: damaged, already reported
    for name, data, folders in item["data"]:
        path = next((path for path in (_inside(shape_data, folder + "/" + name) for folder in folders) if name and path.is_file()), None)
        if path is None:
            lost.append(f"{name}/{data}" if data else name)
        elif data:
            if path not in known:
                try:
                    known[path] = read_osd(path)
                except ValidationError as exc:
                    known[path] = None
                    issues.append(_issue("OSD-HEADER" if path.read_bytes()[:4] != OSD_MAGIC else "OSD-DAMAGED", f"{item['name']}: {exc}", name))
                    continue
            names = known[path]
            if names is not None and data not in names:
                lost.append(f"{name}/{data}")
    if lost:
        rows = sorted(set(lost))
        issues.append(_issue("DATA-MISSING", f"{item['name']}: {len(rows)} slider data entries are not in ShapeData, BodySlide drops them: {', '.join(rows[:6])}",
                             item["file"].name))
    return issues


def _judge(sets: list[dict[str, Any]], built: Path, shipped: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    issues: list[dict[str, Any]] = []
    reports: list[dict[str, Any]] = []
    for item in sets:
        stem, sliders = item["target"], item["morph_sliders"]
        meshes = [f"{stem}_0.nif", f"{stem}_1.nif"] if item["weights"] else [f"{stem}.nif"]
        morphs = f"{stem}.tri"
        has_morphs = built.joinpath(*morphs.split("/")).is_file()

        def shipped_file(relative: str) -> Path | None:
            parts = relative.split("/")
            return next((path for path in (shipped.joinpath(*parts), shipped.joinpath("Data", *parts)) if path.is_file()), None)
        if sliders and not item["prevent_morphs"] and not (has_morphs and any(read_tri(built.joinpath(*morphs.split("/")))["position"].values())):
            issues.append(_issue("BS-NO-SLIDERS", f"BodySlide built '{item['name']}' without any of its {len(sliders)} sliders", morphs))
        expected = [*meshes, *([morphs] if has_morphs else [])]
        any_shipped = any(shipped_file(relative) for relative in (*expected, morphs, f"{stem}.nif", f"{stem}_0.nif", f"{stem}_1.nif"))
        extra = shipped_file(morphs)
        if extra and not has_morphs:
            try:
                read_tri(extra)
                issues.append(_issue("TRI-UNCHECKED", "shipped, but BodySlide builds no morph file for this outfit, so nothing vouches for it", morphs, "warning"))
            except ValidationError as exc:
                issues.append(_issue("UNREADABLE", f"the shipped file: {exc}", morphs))
        for relative in expected:
            reference = built.joinpath(*relative.split("/"))
            if not reference.is_file():
                issues.append(_issue("BS-NO-OUTPUT", "BodySlide did not write this file", relative))
                continue
            own = shipped_file(relative)
            if own is None:  # a mod may ship no built files at all; a part of them is a broken outfit
                issues.append(_issue("NOT-SHIPPED", "built by BodySlide but not in the shipped files", relative, "error" if any_shipped else "warning"))
                continue
            report = (compare_tri if relative.endswith(".tri") else compare_nif)(reference, own, relative)
            issues += report.pop("issues")
            reports.append(report)
    return issues, reports


def oracle(config: ForgeConfig, mod: Path, output: Path, *, approved: bool, outfits: list[str] | None = None,
           shipped: Path | None = None, preset: Path | None = None, preset_name: str = "") -> dict[str, Any]:
    """Build the mod's slider sets with the pinned BodySlide and compare the result with the files the mod ships."""
    require_approval(approved, "BodySlide batch build of a private copy")
    if preset_name and not preset:
        raise ValidationError("--preset-name needs --preset, the slider-preset XML file that holds it")
    target = require_within(output, config.workspace_root)
    if target.exists():
        raise SafetyError(f"Refusing to overwrite: {target}")
    project = project_root(mod)
    reject_symlink_chain(project)
    sets = _select(project, outfits or [], target)
    used = _preset(preset, preset_name) if preset else "slider defaults"
    tool, program = resolve_tool(config, "bodyslide", require_pin=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".bso-", dir=target.parent))
    try:
        app, borrowed = _private_copy(program, project, sets, work)
        issues = []
        for item in sets:
            issues += _missing_data(item, work / "project" / "ShapeData")
        built = work / "built"
        built.mkdir()
        arguments = ["-gbuild", GROUP, "-t", str(built), "-tri", "-q"]
        if preset:
            shutil.copyfile(preset, work / "preset.xml")
            arguments += ["-p", str(work / "preset.xml") + f"?{used}"]
        run_process(app / program.name, arguments, cwd=app, timeout_seconds=tool.timeout_seconds)
        log = app / "Log_BS.txt"
        text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
        for private in (str(work), work.as_posix()):
            text = text.replace(private, "<private copy>")
        # "[time][level]<tab>file(line): message"; level 1 is an error, 2 a warning. The program exits 0 either way.
        logged = [(line.split("): ", 1)[-1].strip(), "][1]" in line) for line in text.splitlines() if "][1]" in line or "][2]" in line]
        # A preset that is not found is only a warning there, but then the build is not the one asked for.
        logged = [(message, error or message.startswith("Preset ")) for message, error in logged]
        logged = sorted(dict.fromkeys(logged), key=lambda row: not row[1])  # errors first: long lists are cut below
        problems = [message for message, _error in logged]
        if "All command-line build sets processed successfully" not in text:
            raise ToolError("BodySlide did not finish the batch build: " + ("; ".join(problems[:6]) or "it wrote no result to its log"))
        found, reports = _judge(sets, built, shipped or mod)
        issues += found
        issues += [_issue("BS-LOG", f"BodySlide logged: {message}", "Log_BS.txt", "error" if error else "warning")
                   for message, error in logged[:20]]
        unshipped = any(item["code"] == "NOT-SHIPPED" for item in issues)
        errors = sum(item["severity"] == "error" for item in issues)
        result = {"result": "FAIL" if errors else "PASS" if reports and not unshipped else "PARTIAL", "output": str(target),
                  "outfits": [item["name"] for item in sets], "files_compared": len(reports), "comparisons": reports,
                  "errors": errors, "warnings": len(issues) - errors, "issues": issues, "borrowed_shape_data": borrowed,
                  "bodyslide_messages": problems[:20], "preset": used,
                  "evidence": "A private copy of the pinned BodySlide built the project; morph offsets, vertex positions, shape transforms, "
                              "triangle counts and BODYTRI were compared with the shipped files. Node transforms, normals, UVs, skin weights, "
                              "textures, clipping and the game itself are not tested."}
        (built / "Log_BS.txt").write_text(text, encoding="utf-8")
        json_dump(built / "bodyslide-oracle.json", {**result, "output": target.name})  # the file may be shared: no user path
        promote(built, target)
    finally:
        for folder, _folders_in_it, _files_in_it in os.walk(work):
            os.chmod(folder, 0o700)  # a read-only folder of the project was copied as one
        shutil.rmtree(work, ignore_errors=True)
    return result
