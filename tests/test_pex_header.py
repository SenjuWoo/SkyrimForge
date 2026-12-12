"""PEX header identity: header() reads the builder strings, normalize_header zeroes timestamps
and blanks user/machine so compiled output is reproducible and identity-free, and the result
still parses as a PEX."""
from __future__ import annotations

import struct
import unittest

from skyrim_forge.pex import header, normalize_header, parse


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


if __name__ == "__main__":
    unittest.main()
