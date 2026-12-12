"""Compiled Papyrus (.pex) reader and one diagnostics format for the official compiler and Caprica.

PEX layout (UESP "Compiled Script File Format"; object layout per Caprica's reader): u32 magic 0xFA57C0DE, u8 major, u8 minor, u16 game id
(1 Skyrim, 2 Fallout 4, 3 Fallout 76, 4 Starfield), u64 compile time, wstrings source / user / machine,
string table (u16 count of u16-length strings), debug info (u8 flag; u64 time; functions: u16 object, u16 state,
u16 name, u8 type, u16 count, u16 line per instruction; Fallout 4 adds property groups and struct orders),
user flags (u16 count of u16 name + u8 bit), objects (u16 name, u32 size, parent u16, doc u16, user flags u32,
auto-state u16, variables {name, type, user flags u32, typed default value}, properties {name, type, doc,
user flags u32, flags u8, then auto-var name or read/write handler functions}, states {name, functions
{name, return type, doc, user flags u32, flags u8, params, locals, instructions}}). Values are a u8 type
(0 none, 1 identifier u16, 2 string u16, 3 integer i32, 4 float f32, 5 bool u8); instructions are an opcode
byte plus typed values (call opcodes carry a variadic tail). Skyrim files are big-endian; Fallout 4 files
are little-endian.

Diagnostics: both compilers print `<file>.psc(<line>,<col>): <message>`; Caprica adds a space before the
parenthesis and an `Error:`/`Warning:` label, and counts columns from 1 where the official compiler counts from 0.
Every compiler line becomes {"file", "line", "column" (1-based), "severity", "message", "compiler"}.
"""
from __future__ import annotations

import re
import struct
import tempfile
from pathlib import Path
from typing import Any

from .config import ForgeConfig
from .errors import ValidationError, not_found
from .tools import resolve_tool, run_process

MAGIC = 0xFA57C0DE
GAMES = {1: "Skyrim", 2: "Fallout 4", 3: "Fallout 76", 4: "Starfield"}
DIAG_OFFICIAL = re.compile(r"^(?P<file>.+?\.psc)\((?P<line>\d+),(?P<col>\d+)\):\s*(?P<msg>.+)$", re.I)
DIAG_CAPRICA = re.compile(r"^(?P<file>.+?\.psc)\s*\((?P<line>\d+),\s*(?P<col>\d+)(?::\d+)?\):\s*"
                          r"(?P<sev>Fatal Error|Error|Warning)?(?:\s+(?P<code>W?\d+))?:?\s*(?P<msg>.+)$", re.I)


class _Reader:
    def __init__(self, data: bytes, endian: str):
        self.data, self.index, self.endian = data, 0, endian

    def take(self, fmt: str) -> int:
        value = struct.unpack_from(self.endian + fmt, self.data, self.index)[0]
        self.index += struct.calcsize(fmt)
        return value

    def wstr(self) -> str:
        length = self.take("H")
        text = self.data[self.index:self.index + length].decode("cp1252", "replace")
        self.index += length
        return text


def parse(data: bytes) -> dict[str, Any]:
    if len(data) < 8:
        raise ValidationError("not a PEX file (too short)")
    if struct.unpack_from(">I", data)[0] == MAGIC:
        reader = _Reader(data, ">")
    elif struct.unpack_from("<I", data)[0] == MAGIC:
        reader = _Reader(data, "<")
    else:
        raise ValidationError("not a PEX file (bad magic)")
    reader.take("I")
    major, minor, game = reader.take("B"), reader.take("B"), reader.take("H")
    out: dict[str, Any] = {"endian": "big" if reader.endian == ">" else "little", "version": f"{major}.{minor}", "game_id": game,
                           "game": GAMES.get(game, str(game)), "compile_time": reader.take("Q"), "source": reader.wstr(),
                           "user": reader.wstr(), "machine": reader.wstr()}
    try:
        strings = [reader.wstr() for _ in range(reader.take("H"))]
        out["strings"] = len(strings)
        functions = 0
        if reader.take("B"):
            reader.take("Q")
            for _ in range(reader.take("H")):
                reader.take("H"); reader.take("H"); reader.take("H"); reader.take("B")
                count = reader.take("H")
                reader.index += 2 * count
                functions += 1
            if game == 2:
                for _ in range(reader.take("H")):
                    reader.take("H"); reader.take("H"); reader.take("H"); reader.take("I")
                    count = reader.take("H"); reader.index += 2 * count
                for _ in range(reader.take("H")):
                    reader.take("H"); reader.take("H")
                    count = reader.take("H"); reader.index += 2 * count
        out["debug_functions"] = functions
        flags = []
        for _ in range(reader.take("H")):
            flags.append(strings[reader.take("H")])
            reader.take("B")
        out["user_flags"] = flags
        objects = []
        for _ in range(reader.take("H")):
            name = strings[reader.take("H")]
            size = reader.take("I")
            start = reader.index
            parent = strings[struct.unpack_from(reader.endian + "H", data, start)[0]] if size >= 6 else ""
            objects.append({"name": name, "parent": parent})
            reader.index = start + size - 4
        out["objects"] = objects
    except (IndexError, struct.error) as exc:
        raise ValidationError(f"PEX tables unreadable: {exc}") from exc
    return out


def info(path: Path) -> dict[str, Any]:
    report = parse(Path(path).read_bytes())
    return {"result": "PASS", "file": str(path), **report,
            "evidence": "Header, string table, debug and object tables parsed; bytecode is not disassembled."}


def _walk_header(data: bytes) -> dict[str, Any]:
    """Locate the header fields a reproducible build rewrites: compile time, the three header
    strings (source/user/machine) and the debug modification time after the string table."""
    if len(data) < 16:
        raise ValidationError("not a PEX file (too short)")
    if struct.unpack_from(">I", data)[0] == MAGIC:
        endian = ">"
    elif struct.unpack_from("<I", data)[0] == MAGIC:
        endian = "<"
    else:
        raise ValidationError("not a PEX file (bad magic)")

    def take(fmt: str, at: int) -> tuple[int, int]:
        return struct.unpack_from(endian + fmt, data, at)[0], at + struct.calcsize(fmt)

    major, minor, game = data[4], data[5], struct.unpack_from(endian + "H", data, 6)[0]
    compile_time = struct.unpack_from(endian + "Q", data, 8)[0]
    index = 16
    fields: dict[str, Any] = {"endian": endian, "version": f"{major}.{minor}", "game_id": game,
                              "compile_time": compile_time, "compile_span": (8, 16)}
    for label in ("source", "user", "machine"):
        length, index = take("H", index)
        fields[label] = data[index:index + length].decode("cp1252", "replace")
        fields[label + "_span"] = (index - 2, index + length)
        index += length
    fields["after_header"] = index
    count, index = take("H", index)
    for _ in range(count):
        length, index = take("H", index)
        index += length
    if index >= len(data):
        raise ValidationError("PEX header unreadable: truncated at the debug section")
    fields["debug_time"] = None
    fields["debug_span"] = None
    if data[index]:
        fields["debug_time"] = struct.unpack_from(endian + "Q", data, index + 1)[0]
        fields["debug_span"] = (index + 1, index + 9)
    return fields


def header(data: bytes) -> dict[str, Any]:
    """The identity a compiled PEX carries about its builder: compile time, source path, user and
    machine names, and the debug timestamp. Stops before the string table is interpreted."""
    fields = _walk_header(data)
    return {key: fields[key] for key in ("endian", "version", "game_id", "compile_time", "source", "user", "machine", "debug_time")}


def normalize_header(data: bytes) -> tuple[bytes, list[str]]:
    """Make a compiled PEX byte-reproducible and identity-free: zero the compile and debug
    timestamps, reduce the source string to its file name, and blank the compiler user/machine
    strings. The three header strings are length-prefixed and precede the string table, and no
    structure stores absolute offsets into them, so rewriting them cannot disturb the bytecode
    (the mutated file must still parse). Returns (bytes, fields changed)."""
    info = _walk_header(data)
    endian = info["endian"]
    changed: list[str] = []
    if info["compile_time"]:
        changed.append("compile_time")
    replacements = {"source": Path(info["source"].replace("\\", "/")).name, "user": "", "machine": ""}
    for label, value in replacements.items():
        if info[label] != value:
            changed.append(label)
    # Rebuild the variable-length middle explicitly: prefix through compile time, the three
    # rewritten strings, then the untouched remainder with its debug timestamp zeroed.
    rebuilt = bytearray(data[:16])
    struct.pack_into(endian + "Q", rebuilt, 8, 0)
    for label in ("source", "user", "machine"):
        encoded = replacements[label].encode("cp1252", "replace")
        rebuilt += struct.pack(endian + "H", len(encoded)) + encoded
    rest = bytearray(data[info["after_header"]:])
    if info["debug_span"] is not None:
        at = info["debug_span"][0] - info["after_header"]
        if info["debug_time"]:
            changed.append("debug_time")
        struct.pack_into(endian + "Q", rest, at, 0)
    result = bytes(rebuilt + rest)
    parse(result)  # never hand back bytes Forge itself cannot read back
    return result, changed


_VALUE_INDEX_TYPES = (1, 2)  # Identifier and String values carry a string-table index

# Skyrim opcode fixed arg counts (Caprica's OPCODES table, opcodes 0-35). CallMethod(23),
# CallParent(24) and CallStatic(25) are variadic: fixed args, then an Integer value holding
# the extra-arg count, then that many values. Opcodes above 35 are Fallout 4+; _read_full
# refuses them so a wrong game layout falls back instead of corrupting.
_OPCODE_ARGS = {
    0: 0,
    1: 3, 2: 3, 3: 3, 4: 3, 5: 3, 6: 3, 7: 3, 8: 3, 9: 3,
    10: 2, 11: 2, 12: 2, 13: 2, 14: 2,
    15: 3, 16: 3, 17: 3, 18: 3, 19: 3,
    20: 1, 21: 2, 22: 2,
    26: 1, 27: 3, 28: 3, 29: 3,
    30: 2, 31: 2, 32: 3, 33: 3, 34: 4, 35: 4,
}
_OPCODE_VARIADIC = {23: 3, 24: 2, 25: 3}
_KNOWN_OPCODES = frozenset(_OPCODE_ARGS) | frozenset(_OPCODE_VARIADIC)


def _read_full(data: bytes) -> dict[str, Any]:
    """Parse a Skyrim (game 1) PEX completely per the UESP/Caprica layout: header spans, raw
    string bytes, debug functions, user flags, and every object field including typed values
    and decoded instructions. Raises ValidationError unless every object consumes exactly its
    declared size and the file ends exactly at the last object — a layout misunderstanding
    must fail loudly, never corrupt."""
    info = _walk_header(data)
    if info["game_id"] != 1:
        raise ValidationError(f"full PEX rewrite supports Skyrim (game 1), not game {info['game_id']}")
    endian = info["endian"]
    reader = _Reader(data, endian)
    reader.index = info["after_header"]
    strings: list[bytes] = []
    try:
        for _ in range(reader.take("H")):
            length = reader.take("H")
            raw = data[reader.index:reader.index + length]
            if len(raw) != length:
                raise ValidationError("PEX string table truncated")
            strings.append(raw)
            reader.index += length

        def idx() -> int:
            value = reader.take("H")
            if value != 0xFFFF and value >= len(strings):
                raise ValidationError(f"PEX string index {value} out of range")
            return value

        def raw_bytes(count: int) -> bytes:
            chunk = data[reader.index:reader.index + count]
            if len(chunk) != count:
                raise ValidationError("PEX value truncated")
            reader.index += count
            return chunk

        def value() -> tuple[int, bytes, int | None]:
            vtype = reader.take("B")
            if vtype == 0:
                return (0, b"", None)
            if vtype in _VALUE_INDEX_TYPES:
                return (vtype, b"", idx())
            if vtype in (3, 4):
                return (vtype, raw_bytes(4), None)
            if vtype == 5:
                return (5, raw_bytes(1), None)
            raise ValidationError(f"PEX value type {vtype} unsupported")

        def instruction() -> dict[str, Any]:
            op = reader.take("B")
            if op not in _KNOWN_OPCODES:
                raise ValidationError(f"PEX opcode {op} is not a Skyrim opcode")
            if op in _OPCODE_VARIADIC:
                fixed = [value() for _ in range(_OPCODE_VARIADIC[op])]
                count_value = value()
                if count_value[0] != 3:
                    raise ValidationError("PEX variadic arg count is not an integer value")
                count = struct.unpack(endian + "i", count_value[1])[0]
                if count < 0:
                    raise ValidationError("PEX variadic arg count is negative")
                return {"op": op, "args": fixed, "count_value": count_value,
                        "variadic": [value() for _ in range(count)]}
            return {"op": op, "args": [value() for _ in range(_OPCODE_ARGS[op])], "count_value": None, "variadic": []}

        def function(is_property: bool) -> dict[str, Any]:
            func: dict[str, Any] = {}
            if not is_property:
                func["name"] = idx()
            func["ret"] = idx()
            func["doc"] = idx()
            func["user_flags"] = reader.take("I")
            func["flags"] = reader.take("B")
            func["params"] = [(idx(), idx()) for _ in range(reader.take("H"))]
            func["locals"] = [(idx(), idx()) for _ in range(reader.take("H"))]
            func["instr"] = [instruction() for _ in range(reader.take("H"))]
            return func

        debug_flag = reader.take("B")
        debug_time = reader.take("Q") if debug_flag else 0
        debug_funcs = []
        if debug_flag:
            for _ in range(reader.take("H")):
                entry = {"object": idx(), "state": idx(), "name": idx(), "type": reader.take("B")}
                count = reader.take("H")
                entry["offsets"] = raw_bytes(2 * count)
                debug_funcs.append(entry)
        user_flags = [(idx(), reader.take("B")) for _ in range(reader.take("H"))]
        objects = []
        for _ in range(reader.take("H")):
            name = idx()
            size = reader.take("I")
            start = reader.index
            end = start + size - 4
            if end < start or end > len(data):
                raise ValidationError("PEX object size out of bounds")
            obj: dict[str, Any] = {"name": name, "parent": idx(), "doc": idx(), "user_flags": reader.take("I"),
                                   "auto_state": idx(), "vars": [], "props": [], "states": []}
            for _ in range(reader.take("H")):
                obj["vars"].append({"name": idx(), "type": idx(), "user_flags": reader.take("I"), "default": value()})
            for _ in range(reader.take("H")):
                prop: dict[str, Any] = {"name": idx(), "type": idx(), "doc": idx(), "user_flags": reader.take("I"),
                                        "flags": reader.take("B"), "auto_var": None, "read": None, "write": None}
                if prop["flags"] & 0x04:
                    prop["auto_var"] = idx()
                else:
                    if prop["flags"] & 0x01:
                        prop["read"] = function(True)
                    if prop["flags"] & 0x02:
                        prop["write"] = function(True)
                obj["props"].append(prop)
            for _ in range(reader.take("H")):
                state_name = idx()
                funcs = [function(False) for _ in range(reader.take("H"))]
                obj["states"].append({"name": state_name, "funcs": funcs})
            if reader.index != end:
                raise ValidationError(f"PEX object {name} consumed {reader.index - start} of {end - start} bytes")
            objects.append(obj)
    except (IndexError, struct.error) as exc:
        raise ValidationError(f"PEX full parse failed: {exc}") from exc
    if reader.index != len(data):
        raise ValidationError("PEX has trailing bytes after the last object")
    return {"endian": endian, "after_header": info["after_header"], "strings": strings,
            "debug_flag": debug_flag, "debug_time": debug_time, "debug_funcs": debug_funcs,
            "user_flags": user_flags, "objects": objects}


def _name_of(model: dict[str, Any], i: int) -> bytes:
    return b"" if i == 0xFFFF else model["strings"][i]


def _write_full(original: bytes, model: dict[str, Any]) -> bytes:
    endian = model["endian"]
    order = sorted(range(len(model["strings"])), key=lambda i: (model["strings"][i], i))
    remap = {old: new for new, old in enumerate(order)}
    new_strings = [model["strings"][i] for i in order]

    def ix(value: int) -> int:
        return 0xFFFF if value == 0xFFFF else remap[value]

    def sort_key(entry: dict[str, Any]) -> bytes:
        return _name_of(model, entry["name"])

    out = bytearray(original[:model["after_header"]])
    out += struct.pack(endian + "H", len(new_strings))
    for raw in new_strings:
        out += struct.pack(endian + "H", len(raw)) + raw
    out.append(model["debug_flag"])
    if model["debug_flag"]:
        out += struct.pack(endian + "Q", model["debug_time"])
        funcs = sorted(model["debug_funcs"], key=lambda f: (_name_of(model, f["name"]), _name_of(model, f["object"]), _name_of(model, f["state"])))
        out += struct.pack(endian + "H", len(funcs))
        for f in funcs:
            out += struct.pack(endian + "HHHB", ix(f["object"]), ix(f["state"]), ix(f["name"]), f["type"])
            out += struct.pack(endian + "H", len(f["offsets"]) // 2) + f["offsets"]
    flags = sorted(model["user_flags"], key=lambda item: _name_of(model, item[0]))
    out += struct.pack(endian + "H", len(flags))
    for name_i, flag in flags:
        out += struct.pack(endian + "HB", ix(name_i), flag)
    out += struct.pack(endian + "H", len(model["objects"]))

    def put_value(vtype: int, payload: bytes, index: int | None) -> None:
        out.append(vtype)
        if index is not None:
            out.extend(struct.pack(endian + "H", ix(index)))
        else:
            out.extend(payload)

    for obj in model["objects"]:
        body = bytearray()
        body.extend(struct.pack(endian + "HHIH", ix(obj["parent"]), ix(obj["doc"]), obj["user_flags"], ix(obj["auto_state"])))
        variables = sorted(obj["vars"], key=sort_key)
        body.extend(struct.pack(endian + "H", len(variables)))
        for var in variables:
            body.extend(struct.pack(endian + "HHI", ix(var["name"]), ix(var["type"]), var["user_flags"]))
            vtype, payload, index = var["default"]
            body.append(vtype)
            body.extend(struct.pack(endian + "H", ix(index)) if index is not None else payload)
        props = sorted(obj["props"], key=sort_key)
        body.extend(struct.pack(endian + "H", len(props)))
        for prop in props:
            body.extend(struct.pack(endian + "HHHIB", ix(prop["name"]), ix(prop["type"]), ix(prop["doc"]), prop["user_flags"], prop["flags"]))
            if prop["auto_var"] is not None:
                body.extend(struct.pack(endian + "H", ix(prop["auto_var"])))
            else:
                if prop["read"] is not None:
                    body.extend(_function_bytes(prop["read"], True, endian, ix))
                if prop["write"] is not None:
                    body.extend(_function_bytes(prop["write"], True, endian, ix))
        states = sorted(obj["states"], key=sort_key)
        body.extend(struct.pack(endian + "H", len(states)))
        for state in states:
            funcs = sorted(state["funcs"], key=sort_key)
            body.extend(struct.pack(endian + "HH", ix(state["name"]), len(funcs)))
            for func in funcs:
                body.extend(_function_bytes(func, False, endian, ix))
        out.extend(struct.pack(endian + "HI", ix(obj["name"]), len(body) + 4))
        out.extend(body)
    return bytes(out)


def _function_bytes(func: dict[str, Any], is_property: bool, endian: str, ix) -> bytes:
    chunk = bytearray()
    if not is_property:
        chunk.extend(struct.pack(endian + "H", ix(func["name"])))
    chunk.extend(struct.pack(endian + "HH", ix(func["ret"]), ix(func["doc"])))
    chunk.extend(struct.pack(endian + "IB", func["user_flags"], func["flags"]))

    def put_value(vtype: int, payload: bytes, index: int | None) -> None:
        chunk.append(vtype)
        chunk.extend(struct.pack(endian + "H", ix(index)) if index is not None else payload)

    chunk.extend(struct.pack(endian + "H", len(func["params"])))
    for name_i, type_i in func["params"]:
        chunk.extend(struct.pack(endian + "HH", ix(name_i), ix(type_i)))
    chunk.extend(struct.pack(endian + "H", len(func["locals"])))
    for name_i, type_i in func["locals"]:
        chunk.extend(struct.pack(endian + "HH", ix(name_i), ix(type_i)))
    chunk.extend(struct.pack(endian + "H", len(func["instr"])))
    for inst in func["instr"]:
        chunk.append(inst["op"])
        for argument in inst["args"]:
            put_value(*argument)
        if inst["count_value"] is not None:
            put_value(*inst["count_value"])
            for argument in inst["variadic"]:
                put_value(*argument)
    return bytes(chunk)


def semantic_dump(data: bytes) -> dict[str, Any]:
    """Resolved PEX content with order-free member lists sorted, for equality proofs:
    two files that differ only in string-table or member order dump identically."""
    model = _read_full(data)
    strings = model["strings"]

    def s(i: int) -> str:
        return "" if i == 0xFFFF else strings[i].decode("cp1252", "replace")

    def render_value(value: tuple[int, bytes, int | None]) -> Any:
        vtype, payload, index = value
        if vtype == 0:
            return ("none",)
        if vtype == 1:
            return ("id", s(index or 0))
        if vtype == 2:
            return ("str", s(index or 0))
        if vtype == 3:
            return ("int", struct.unpack(model["endian"] + "i", payload)[0])
        if vtype == 4:
            return ("float", payload.hex())
        return ("bool", payload.hex())

    def render_function(func: dict[str, Any]) -> dict[str, Any]:
        return {"name": s(func["name"]) if "name" in func else "", "ret": s(func["ret"]), "doc": s(func["doc"]),
                "user_flags": func["user_flags"], "flags": func["flags"],
                "params": [(s(n), s(t)) for n, t in func["params"]], "locals": [(s(n), s(t)) for n, t in func["locals"]],
                "instr": [(inst["op"], tuple(render_value(a) for a in inst["args"]),
                           tuple(render_value(a) for a in inst["variadic"])) for inst in func["instr"]]}

    def by_name(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(items, key=lambda item: item["name"])

    objects = []
    for obj in model["objects"]:
        objects.append({
            "name": s(obj["name"]), "parent": s(obj["parent"]), "doc": s(obj["doc"]),
            "user_flags": obj["user_flags"], "auto_state": s(obj["auto_state"]),
            "vars": by_name([{"name": s(v["name"]), "type": s(v["type"]), "user_flags": v["user_flags"],
                              "default": render_value(v["default"])} for v in obj["vars"]]),
            "props": by_name([{"name": s(p["name"]), "type": s(p["type"]), "doc": s(p["doc"]), "user_flags": p["user_flags"],
                               "flags": p["flags"], "auto_var": s(p["auto_var"]) if p["auto_var"] is not None else None,
                               "read": render_function(p["read"]) if p["read"] else None,
                               "write": render_function(p["write"]) if p["write"] else None} for p in obj["props"]]),
            "states": by_name([{"name": s(st["name"]), "funcs": by_name([render_function(f) for f in st["funcs"]])} for st in obj["states"]]),
        })
    return {"strings": sorted(x.decode("cp1252", "replace") for x in strings),
            "debug_funcs": sorted((s(f["object"]), s(f["state"]), s(f["name"]), f["type"], f["offsets"].hex()) for f in model["debug_funcs"]),
            "user_flags": sorted((s(n), f) for n, f in model["user_flags"]),
            "objects": objects}



def normalize_pex(data: bytes) -> tuple[bytes, dict[str, Any]]:
    """Full reproducible output: header normalization (timestamps/user/machine), then — for
    Skyrim PEX that parses completely — a byte-sorted string table with every index remapped
    and order-free member lists sorted by name (variables, structs and their members,
    properties, states and their functions, debug functions, user flags). Parameters, locals
    and instructions keep their order. Anything that does not parse completely falls back to
    the header-normalized bytes unchanged beyond the header."""
    normalized, changed = normalize_header(data)
    info = _walk_header(normalized)
    result: dict[str, Any] = {"header": changed, "game_id": info["game_id"], "string_table_sorted": False, "fallback": None}
    try:
        model = _read_full(normalized)
        rewritten = _write_full(normalized, model)
        _read_full(rewritten)  # the rewrite must itself parse completely
        parse(rewritten)
    except ValidationError as exc:
        result["fallback"] = str(exc)
        return normalized, result
    result.update({"string_table_sorted": True, "strings": len(model["strings"]),
                   "objects": len(model["objects"]), "fallback": None})
    return rewritten, result


def parse_diagnostics(text: str, compiler: str) -> list[dict[str, Any]]:
    rule = DIAG_OFFICIAL if compiler == "official" else DIAG_CAPRICA
    found = []
    for line in text.splitlines():
        match = rule.match(line.strip())
        if not match:
            continue
        label = (match.groupdict().get("sev") or "").lower()
        message = match.group("msg").strip()
        warning = "warn" in label or (compiler == "official" and message.lower().startswith("warning"))
        # The official compiler counts columns from 0 and Caprica from 1 (same planted error: 4 vs 5); report 1-based.
        column = int(match.group("col")) + (1 if compiler == "official" else 0)
        found.append({"file": match.group("file"), "line": int(match.group("line")), "column": column,
                      "severity": "warning" if warning else "error", "message": message, "compiler": compiler})
    return found


def check(config: ForgeConfig, scripts: list[Path], *, imports: list[Path], flags_file: Path, compiler: str = "official") -> dict[str, Any]:
    """Compile into a throwaway folder and return structured diagnostics; nothing is written to the workspace."""
    if compiler not in ("official", "caprica"):
        raise ValidationError("compiler must be official or caprica")
    tool, exe = resolve_tool(config, "papyrus_compiler" if compiler == "official" else "caprica", require_pin=True)
    if not flags_file.is_file():
        raise not_found(flags_file)
    results, diagnostics = [], []
    with tempfile.TemporaryDirectory(prefix="forge-papyrus-check-") as temp:
        out = Path(temp)
        for script in scripts:
            script = script.resolve(strict=True)
            folders = ";".join(dict.fromkeys([str(script.parent)] + [str(p.resolve(strict=True)) for p in imports]))
            if compiler == "official":
                args = [str(script), f"-f={flags_file}", f"-i={folders}", f"-o={out}"]
            else:
                args = ["-g", "skyrim", "-f", str(flags_file), "-i", folders, "-o", str(out), "--ignorecwd", str(script)]
            process = run_process(exe, args, cwd=out, timeout_seconds=tool.timeout_seconds)
            text = f"{process['stdout']}\n{process['stderr']}"
            found = parse_diagnostics(text, compiler)
            pex = out / f"{script.stem}.pex"
            if not found and (process["returncode"] != 0 or not pex.is_file()):
                tail = [line for line in text.strip().splitlines() if line.strip()][-1:] or ["compile failed"]
                found = [{"file": str(script), "line": 0, "column": 0, "severity": "error", "message": tail[0][:300], "compiler": compiler}]
            diagnostics += found
            row: dict[str, Any] = {"script": str(script), "compiled": pex.is_file(), "returncode": process["returncode"]}
            if pex.is_file():
                row["pex"] = {key: value for key, value in parse(pex.read_bytes()).items() if key in ("game", "endian", "version", "objects")}
            results.append(row)
    errors = sum(item["severity"] == "error" for item in diagnostics)
    return {"result": "FAIL" if errors or not all(r["compiled"] for r in results) else "PASS", "compiler": compiler,
            "scripts": results, "diagnostics": diagnostics, "errors": errors,
            "warnings": len(diagnostics) - errors, "evidence": "Compiler output parsed into one format; PEX written to a temporary folder only."}
