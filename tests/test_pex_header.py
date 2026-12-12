"""PEX header identity: header() reads the builder strings, normalize_header zeroes timestamps
and blanks user/machine so compiled output is reproducible and identity-free, and the result
still parses as a PEX."""
from __future__ import annotations

import struct
import unittest

from skyrim_forge.pex import _read_full, header, normalize_header, normalize_pex, parse, semantic_dump


def make_pex(user: str = "alice", machine: str = "PC-1", source: str = "C:\\build\\Mod.psc",
             compile_time: int = 12345, debug_time: int = 999) -> bytes:
    def wstr(text: str) -> bytes:
        raw = text.encode("cp1252")
        return struct.pack(">H", len(raw)) + raw

    return (struct.pack(">I", 0xFA57C0DE) + bytes([3, 0]) + struct.pack(">H", 1)
            + struct.pack(">Q", compile_time)
            + wstr(source) + wstr(user) + wstr(machine)
            + struct.pack(">H", 1) + wstr("Example")
            + bytes([1]) + struct.pack(">Q", debug_time)
            + struct.pack(">H", 0) + struct.pack(">H", 0) + struct.pack(">H", 0))


class PexHeaderTests(unittest.TestCase):
    def test_header_reads_builder_identity(self):
        found = header(make_pex())
        self.assertEqual(found["user"], "alice")
        self.assertEqual(found["machine"], "PC-1")
        self.assertEqual(found["source"], "C:\\build\\Mod.psc")
        self.assertEqual(found["compile_time"], 12345)
        self.assertEqual(found["debug_time"], 999)

    def test_normalize_zeroes_timestamps_and_blanks_identity(self):
        normalized, changed = normalize_header(make_pex())
        self.assertEqual(set(changed), {"compile_time", "source", "user", "machine", "debug_time"})
        found = header(normalized)
        self.assertEqual((found["user"], found["machine"], found["source"]), ("", "", "Mod.psc"))
        self.assertEqual((found["compile_time"], found["debug_time"]), (0, 0))
        parsed = parse(normalized)  # the mutated file must still parse
        self.assertEqual(parsed["strings"], 1)

    def test_normalize_is_idempotent_and_preserves_clean_files(self):
        clean = make_pex(user="", machine="", source="Mod.psc", compile_time=0, debug_time=0)
        normalized, changed = normalize_header(clean)
        self.assertEqual(changed, [])
        self.assertEqual(normalized, clean)

    def test_header_rejects_non_pex(self):
        with self.assertRaises(Exception):
            header(b"PEX-MOCK")


def _value(vtype: int, payload: bytes = b"") -> bytes:
    return bytes([vtype]) + payload


def make_rich_pex(permuted: bool = False) -> bytes:
    """A spec-shaped Skyrim PEX: 1 object with 2 variables, an auto property and a readable
    property with a handler, 2 states with functions exercising params/locals/instructions
    (assign, jmp, a variadic callmethod, return). With permuted=True the string table order
    and every member list order are reversed (indexes remapped) — the same logical file."""
    words = ["ZebraScript", "", "ObjectReference", "docstring here", "zVar", "Int", "aVar", "String",
             "hello", "ZProp", "::ZProp_var", "AProp", "BState", "ZFunc", "afunc", "p1", "l1",
             "TargetFunc", "x", "conditional", "hidden", "None"]
    if permuted:
        words = list(reversed(words))
    ix = {word: i for i, word in enumerate(words)}
    S = lambda word: struct.pack(">H", ix[word])  # noqa: E731
    NONE = _value(0)
    IDENT = lambda word: _value(1, S(word))  # noqa: E731
    STR = lambda word: _value(2, S(word))  # noqa: E731
    INT = lambda n: _value(3, struct.pack(">i", n))  # noqa: E731
    FLOAT = lambda raw: _value(4, raw)  # noqa: E731
    BOOL = lambda b: _value(5, bytes([b]))  # noqa: E731

    def wstr(text: str) -> bytes:
        raw = text.encode("cp1252")
        return struct.pack(">H", len(raw)) + raw

    def func_bytes(name, ret, doc, params, locals_, instrs, prop=False):
        out = b"" if prop else S(name)
        out += S(ret) + S(doc) + struct.pack(">IB", 0, 0)
        out += struct.pack(">H", len(params)) + b"".join(S(n) + S(t) for n, t in params)
        out += struct.pack(">H", len(locals_)) + b"".join(S(n) + S(t) for n, t in locals_)
        out += struct.pack(">H", len(instrs)) + b"".join(instrs)
        return out

    # instructions: assign(13) ident l1 <- string "hello"; jmp(20) int -2; iadd(1) l1 = l1 + 1.5f? use float value;
    # callmethod(23): string "TargetFunc", identifier self->use l1 as base, identifier dest p1, count int 2, variadic [bool true, string "x"]; return(26) none
    afunc_instrs = [
        bytes([13]) + IDENT("l1") + STR("hello"),
        bytes([20]) + INT(-2),
        bytes([1]) + IDENT("l1") + IDENT("l1") + FLOAT(struct.pack(">f", 1.5)),
        bytes([23]) + STR("TargetFunc") + IDENT("l1") + IDENT("p1") + INT(2) + BOOL(1) + STR("x"),
        bytes([26]) + NONE,
    ]
    vars_ = [("zVar", "Int", INT(42)), ("aVar", "String", STR("hello"))]
    props_auto = S("ZProp") + S("String") + S("docstring here") + struct.pack(">IB", 0, 0x05) + S("::ZProp_var")
    read_handler = func_bytes("", "Int", "", [], [], [bytes([26]) + INT(7)], prop=True)
    props_handler = S("AProp") + S("Int") + S("") + struct.pack(">IB", 0, 0x01) + read_handler
    props = [props_auto, props_handler]
    afunc = func_bytes("afunc", "None", "", [("p1", "Int")], [("l1", "String")], afunc_instrs)
    zfunc = func_bytes("ZFunc", "Int", "docstring here", [], [], [bytes([26]) + INT(3)])
    states = [(S("") , [afunc, zfunc]), (S("BState"), [zfunc])]
    if permuted:
        vars_.reverse(); props.reverse()
        states = [(name, list(reversed(funcs))) for name, funcs in reversed(states)]

    body = S("ObjectReference") + S("docstring here") + struct.pack(">I", 0) + S("")
    body += struct.pack(">H", len(vars_)) + b"".join(S(n) + S(t) + struct.pack(">I", 0) + default for n, t, default in vars_)
    body += struct.pack(">H", len(props)) + b"".join(props)
    body += struct.pack(">H", len(states)) + b"".join(name + struct.pack(">H", len(funcs)) + b"".join(funcs) for name, funcs in states)
    obj = S("ZebraScript") + struct.pack(">I", len(body) + 4) + body

    debug_funcs = [(S("ZebraScript"), S(""), S("afunc"), bytes([0]), [3, 5]),
                   (S("ZebraScript"), S("BState"), S("ZFunc"), bytes([0]), [])]
    user_flags = [("hidden", 0), ("conditional", 1)]
    if permuted:
        debug_funcs.reverse(); user_flags.reverse()
    debug = bytes([1]) + struct.pack(">Q", 999) + struct.pack(">H", len(debug_funcs))
    for o, s_, n_, ty, offs in debug_funcs:
        debug += o + s_ + n_ + ty + struct.pack(">H", len(offs)) + b"".join(struct.pack(">H", x) for x in offs)
    return (struct.pack(">I", 0xFA57C0DE) + bytes([3, 0]) + struct.pack(">H", 1)
            + struct.pack(">Q", 12345)
            + wstr(r"C:\build\ZebraScript.psc") + wstr("alice") + wstr("PC-1")
            + struct.pack(">H", len(words)) + b"".join(wstr(w) for w in words)
            + debug
            + struct.pack(">H", len(user_flags)) + b"".join(S(n) + bytes([b]) for n, b in user_flags)
            + struct.pack(">H", 1) + obj)


class PexNormalizeTests(unittest.TestCase):
    def test_normalize_sorts_table_and_members_and_stays_equal(self):
        raw = make_rich_pex()
        normalized, info = normalize_pex(raw)
        self.assertTrue(info["string_table_sorted"], info)
        self.assertIsNone(info["fallback"])
        model = _read_full(normalized)
        self.assertEqual(model["strings"], sorted(model["strings"]))  # byte-sorted table
        var_names = [model["strings"][v["name"]] for v in model["objects"][0]["vars"]]
        self.assertEqual(var_names, sorted(var_names))
        self.assertEqual(semantic_dump(raw), semantic_dump(normalized))
        found = header(normalized)
        self.assertEqual((found["user"], found["machine"], found["compile_time"], found["debug_time"]), ("", "", 0, 0))
        again, _ = normalize_pex(normalized)
        self.assertEqual(again, normalized)  # idempotent

    def test_permuted_input_converges_to_same_bytes(self):
        plain, _ = normalize_pex(make_rich_pex())
        permuted, info = normalize_pex(make_rich_pex(permuted=True))
        self.assertTrue(info["string_table_sorted"], info)
        self.assertEqual(permuted, plain)

    def test_minimal_fixture_falls_back_when_layout_incomplete(self):
        # make_pex() has a string table but no objects section our writer needs beyond
        # counts; it still fully parses (zero objects) and normalizes.
        normalized, info = normalize_pex(make_pex())
        self.assertTrue(info["string_table_sorted"], info)
        self.assertEqual(parse(normalized)["strings"], 1)


if __name__ == "__main__":
    unittest.main()
