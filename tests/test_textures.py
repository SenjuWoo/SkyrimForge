from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from skyrim_forge import bcn, textures
from skyrim_forge.errors import SafetyError, ValidationError
from skyrim_forge.util import sha256_bytes

FORMAT_NAMES = {8: 4, 16: 5, 32: 6, 64: 7}


class TextureTests(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def make(self, name: str = "t.dds", **options):
        options.setdefault("size", 64)
        options.setdefault("approved", True)
        return textures.generate(options.pop("kind", "checker"), self.root / name, workspace_root=self.root, **options)

    def test_bc1_header_mips_and_payload(self):
        self.make(fmt="bc1")
        info = textures.inspect(self.root / "t.dds")
        self.assertEqual((info["width"], info["height"]), (64, 64))
        self.assertEqual(info["format"], "bc1")
        self.assertEqual(info["mips"], FORMAT_NAMES[64])
        self.assertTrue(info["payload_matches"])
        self.assertEqual(info["expected_payload_bytes"], info["payload_bytes"])

    def test_bc3_and_rgba_headers(self):
        self.make("alpha.dds", fmt="bc3")
        self.assertEqual(textures.inspect(self.root / "alpha.dds")["format"], "bc3")
        self.make("raw.dds", fmt="rgba")
        raw = textures.inspect(self.root / "raw.dds")
        self.assertEqual(raw["format"], "rgba")
        self.assertTrue(raw["payload_matches"])

    def test_deterministic_and_seeded(self):
        first = self.make("a.dds", kind="noise", seed=7)
        second = self.make("b.dds", kind="noise", seed=7)
        other = self.make("c.dds", kind="noise", seed=8)
        self.assertEqual(first["sha256"], second["sha256"])
        self.assertNotEqual(first["sha256"], other["sha256"])

    def test_checker_has_two_colours(self):
        self.make("check.dds", fmt="bc1", size=64, cells=8, primary="#FF0000", secondary="#0000FF")
        data = (self.root / "check.dds").read_bytes()
        first = bcn.decode_block("bc1", data[128:136])
        second = bcn.decode_block("bc1", data[128 + 2 * 8:128 + 3 * 8])
        self.assertGreater(first[0][0], 200)      # red cell
        self.assertGreater(second[0][2], 200)     # blue cell, two blocks to the right

    def test_normal_map_flat_field_is_flat(self):
        self.make("n.dds", kind="normal", size=8, fmt="rgba", strength=0.0)
        data = (self.root / "n.dds").read_bytes()[128:]
        for offset in range(0, 8 * 8 * 4, 4):
            self.assertEqual(data[offset], 255)
            self.assertIn(data[offset + 2], (127, 128))
            self.assertIn(data[offset + 1], (127, 128))

    def test_preview_is_a_real_png(self):
        report = self.make("p.dds", kind="gradient", preview=self.root / "p.png")
        png = (self.root / "p.png").read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack_from(">II", png, 16)
        self.assertEqual((width, height), (64, 64))
        self.assertEqual(report["preview"]["sha256"], sha256_bytes(png))

    def test_refuses_writes_outside_the_workspace(self):
        with self.assertRaises(SafetyError):
            textures.generate("solid", self.root.parent / "escaped.dds", workspace_root=self.root, approved=True)

    def test_requires_approval(self):
        with self.assertRaises(SafetyError):
            textures.generate("solid", self.root / "no.dds", workspace_root=self.root, approved=False)

    def test_rejects_non_dds(self):
        target = self.root / "fake.dds"
        target.write_bytes(b"not a dds")
        with self.assertRaises(ValidationError):
            textures.inspect(target)

    def test_rejects_bad_inputs(self):
        for kind, size, fmt in (("plasma", 64, "bc1"), ("solid", 63, "bc1"), ("solid", 64, "dxt9")):
            with self.assertRaises(ValidationError):
                textures.generate(kind, self.root / "x.dds", workspace_root=self.root, size=size, fmt=fmt, approved=True)

    def pixels(self, name: str, fmt: str) -> list[tuple[int, int, int, int]]:
        """Top mip of a square texture, decoded, row by row."""
        info, data = textures.inspect(self.root / name), (self.root / name).read_bytes()
        side, step, start = info["width"], bcn.BLOCK_BYTES[fmt], len(data) - info["payload_bytes"]
        rows = [[None] * side for _ in range(side)]
        for index in range((side // 4) ** 2):
            for pixel, value in enumerate(bcn.decode_block(fmt, data[start + index * step:start + (index + 1) * step])):
                rows[index // (side // 4) * 4 + pixel // 4][index % (side // 4) * 4 + pixel % 4] = value
        return [value for row in rows for value in row]

    def test_a_png_survives_the_trip_to_every_format(self):
        side = 64
        art = bytes(v for y in range(side) for x in range(side) for v in (x * 4, 255 - y * 4, (x + y) * 2, 255 - x * 3))
        (self.root / "art.png").write_bytes(textures._png(side, side, art))
        for fmt, colour_limit in (("bc7", 9), ("bc3", 12), ("bc1", 12), ("rgba", 0)):
            with self.subTest(fmt=fmt):
                report = self.make(f"{fmt}.dds", kind="image", source=self.root / "art.png", fmt=fmt)
                info = textures.inspect(self.root / f"{fmt}.dds")
                self.assertEqual((fmt, 7, True), (info["format"], info["mips"], info["payload_matches"]))
                self.assertEqual(fmt == "bc1", any("alpha" in note for note in report["notes"]))
                if fmt == "rgba":  # stored blue first, as its header masks say
                    self.assertEqual(bytes((art[2], art[1], art[0], art[3])), (self.root / "rgba.dds").read_bytes()[128:132])
                    continue
                for index, value in enumerate(self.pixels(f"{fmt}.dds", fmt)):
                    expected = art[index * 4:index * 4 + 4]
                    self.assertLessEqual(max(abs(a - b) for a, b in zip(value[:3], expected)), colour_limit)
                    if fmt != "bc1":
                        self.assertLessEqual(abs(value[3] - expected[3]), 3)

    def test_patterns_tile_without_a_seam(self):
        for kind in ("noise", "normal"):
            with self.subTest(kind=kind):
                self.make("tile.dds", kind=kind, fmt="bc7", size=128)
                rows, side = self.pixels("tile.dds", "bc7"), 128
                inside = max(abs(rows[y * side + x][0] - rows[y * side + x + 1][0]) for y in range(side) for x in range(side - 1))
                across = max(abs(rows[y * side + side - 1][0] - rows[y * side][0]) for y in range(side))
                self.assertLessEqual(across, inside + 4)

    def test_several_processes_write_the_same_bytes_as_one(self):
        level = textures._pixels("noise", 256, (200, 90, 40, 255), (20, 60, 90, 255), 3, 5, 4, 8, 0.1, False)
        alone = bcn.encode([(256, 256, level)], "bc7")
        limit, bcn._POOL_BLOCKS = bcn._POOL_BLOCKS, 1
        self.addCleanup(setattr, bcn, "_POOL_BLOCKS", limit)
        self.assertEqual(alone, bcn.encode([(256, 256, level)], "bc7"))

    def test_inspect_names_game_formats_and_a_missing_mip_chain(self):
        self.make("full.dds", fmt="bc7")
        data = bytearray((self.root / "full.dds").read_bytes())
        self.assertEqual([], textures.inspect(self.root / "full.dds")["warnings"])
        struct.pack_into("<I", data, 28, 1)          # one level
        struct.pack_into("<I", data, 128, 83)        # BC5
        (self.root / "one.dds").write_bytes(data[:148 + 64 * 64])
        info = textures.inspect(self.root / "one.dds")
        self.assertEqual(("bc5", True, 1), (info["format"], info["payload_matches"], len(info["warnings"])))



class PbrSlotTable(unittest.TestCase):
    def test_the_nif_skill_names_the_slots_true_pbr_reads(self):
        """BSLightingShaderMaterialPBR.h at the commit FRAMEWORK-SOURCE-LOCK.json pins; slots count from 0."""
        skill = Path(__file__).resolve().parents[1] / "integrations/skyrim-pack/skills/skyrim-nif/SKILL.md"
        rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in skill.read_text(encoding="utf-8").splitlines()
                if line.startswith("| ") and line[2:3].isdigit()]
        pbr = {int(row[0]): row[4] for row in rows}
        self.assertEqual(list(range(8)), sorted(pbr))
        for slot, words in {2: ("Emissive",), 3: ("Displacement",), 4: ("Unused",), 5: ("RMAOS",),
                            6: ("Coat normal", "fuzz colour"), 7: ("Subsurface colour", "coat colour")}.items():
            for word in words:
                self.assertIn(word, pbr[slot], f"slot {slot}")


if __name__ == "__main__":
    unittest.main()
