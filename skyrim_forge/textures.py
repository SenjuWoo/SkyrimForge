"""Write DDS textures the game can load: from a PNG, or from a seeded procedural pattern.

Skyrim needs block-compressed DDS files with a full mip chain, which an image editor or an image model does not
produce. This module closes that gap with the standard library only: PNG in, BC1/BC3/BC7 or A8R8G8B8 out, tileable
procedural patterns, tangent-space normal maps from a height field, and a PNG preview for people and vision models.

Everything is deterministic and written only inside the Forge workspace. The patterns are utility maps and material
bases; painted art comes in through the `image` kind.
"""
from __future__ import annotations

import math
import struct
import zlib
from array import array
from pathlib import Path
from typing import Any

from . import bcn
from .errors import ValidationError
from .safety import require_approval, require_within
from .util import atomic_write_bytes, sha256_bytes

DDS_MAGIC = b"DDS "
KINDS = ("solid", "checker", "gradient", "noise", "bricks", "normal", "image")
FORMATS = ("bc7", "bc3", "bc1", "rgba")
MAX_SIZE = 16384  # Direct3D 11 limit for a 2D texture (D3D11_REQ_TEXTURE2D_U_OR_V_DIMENSION)
# DXGI format number -> name and bytes per 4x4 block, or bytes per pixel for the uncompressed ones.
DXGI = {28: ("rgba8", 0, 4), 29: ("rgba8-srgb", 0, 4), 61: ("r8", 0, 1), 71: ("bc1", 8, 0), 72: ("bc1-srgb", 8, 0),
        74: ("bc2", 16, 0), 75: ("bc2-srgb", 16, 0), 77: ("bc3", 16, 0), 78: ("bc3-srgb", 16, 0), 80: ("bc4", 8, 0),
        81: ("bc4-snorm", 8, 0), 83: ("bc5", 16, 0), 84: ("bc5-snorm", 16, 0), 87: ("rgba", 0, 4), 91: ("rgba-srgb", 0, 4),
        95: ("bc6h", 16, 0), 96: ("bc6h-signed", 16, 0), 98: ("bc7", 16, 0), 99: ("bc7-srgb", 16, 0)}
FOURCC = {b"DXT1": ("bc1", 8, 0), b"DXT2": ("bc2", 16, 0), b"DXT3": ("bc2", 16, 0), b"DXT4": ("bc3", 16, 0), b"DXT5": ("bc3", 16, 0),
          b"ATI1": ("bc4", 8, 0), b"BC4U": ("bc4", 8, 0), b"ATI2": ("bc5", 16, 0), b"BC5U": ("bc5", 16, 0)}
DDSD_CAPS, DDSD_HEIGHT, DDSD_WIDTH = 0x1, 0x2, 0x4
DDSD_PITCH, DDSD_PIXELFORMAT, DDSD_LINEARSIZE = 0x8, 0x1000, 0x80000
DDPF_ALPHAPIXELS, DDPF_FOURCC, DDPF_RGB = 0x1, 0x4, 0x40
DDSCAPS_COMPLEX, DDSCAPS_TEXTURE, DDSCAPS_MIPMAP = 0x8, 0x1000, 0x400000


# --------------------------------------------------------------------------- header

def _dds_header(width: int, height: int, mips: int, fmt: str) -> bytes:
    """Build the DDS header: 128 bytes, plus the 20-byte DX10 block that BC7 needs."""
    flags = DDSD_CAPS | DDSD_HEIGHT | DDSD_WIDTH | DDSD_PIXELFORMAT
    caps = DDSCAPS_TEXTURE | ((DDSCAPS_COMPLEX | DDSCAPS_MIPMAP) if mips > 1 else 0)
    if fmt == "rgba":
        flags |= DDSD_PITCH
        pitch = width * 4
        pf_flags, fourcc, bits = DDPF_RGB | DDPF_ALPHAPIXELS, 0, 32
        masks = (0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    else:
        flags |= DDSD_LINEARSIZE
        block = 8 if fmt == "bc1" else 16
        pitch = max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * block
        pf_flags, bits = DDPF_FOURCC, 0
        fourcc = int.from_bytes({"bc1": b"DXT1", "bc3": b"DXT5", "bc7": b"DX10"}[fmt], "little")
        masks = (0, 0, 0, 0)
    head = struct.pack("<7I", 124, flags, height, width, pitch, 0, mips)
    head += b"\0" * 44  # reserved1[11]
    head += struct.pack("<8I", 32, pf_flags, fourcc, bits, *masks)
    head += struct.pack("<5I", caps, 0, 0, 0, 0)
    if fmt == "bc7":
        head += struct.pack("<5I", 98, 3, 0, 1, 0)  # BC7_UNORM; 2D; one slice
    return DDS_MAGIC + head


def _payload_bytes(width: int, height: int, mips: int, block: int, pixel: int) -> int:
    total = 0
    for _ in range(mips):
        total += max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * block if block else width * height * pixel
        width, height = max(1, width // 2), max(1, height // 2)
    return total


# --------------------------------------------------------------------------- PNG preview

def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _png(width: int, height: int, rgba: bytes) -> bytes:
    """Minimal 8-bit RGBA PNG; no filters, which keeps it deterministic everywhere."""
    rows = bytearray()
    stride = width * 4
    for y in range(height):
        rows.append(0)
        rows += rgba[y * stride:(y + 1) * stride]
    return (b"\x89PNG\r\n\x1a\n"
            + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + _png_chunk(b"IDAT", zlib.compress(bytes(rows), 6))
            + _png_chunk(b"IEND", b""))


# --------------------------------------------------------------------------- patterns

def _parse_color(value: str, default: str) -> tuple[int, int, int, int]:
    text = (value or default).strip().lstrip("#")
    if len(text) == 6:
        text += "FF"
    if len(text) != 8:
        raise ValidationError(f"Colour must be #RRGGBB or #RRGGBBAA, got {value!r}")
    try:
        channels = tuple(int(text[i:i + 2], 16) for i in range(0, 8, 2))
    except ValueError as exc:
        raise ValidationError(f"Colour has non-hex digits: {value!r}") from exc
    return channels  # type: ignore[return-value]


def _lerp(a: int, b: int, t: float) -> int:
    return max(0, min(255, round(a + (b - a) * t)))


def _mix(a: tuple[int, int, int, int], b: tuple[int, int, int, int], t: float) -> tuple[int, int, int, int]:
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t), _lerp(a[3], b[3], t))


def _hash2(x: int, y: int, seed: int) -> float:
    n = (x * 374761393 + y * 668265263 + seed * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def _fbm_rows(size: int, seed: int, octaves: int, frequency: int):
    """Yield rows of fractal value noise that repeats exactly after `size` pixels in both directions."""
    layers, norm = [], sum(0.5 ** (octave + 1) for octave in range(octaves))
    for octave in range(octaves):
        cells = frequency << octave
        if cells > size:  # finer than one pixel: no detail left to add
            break
        columns = []
        for x in range(size):
            position = x * cells / size
            cell = int(position)
            f = position - cell
            columns.append((cell, (cell + 1) % cells, f * f * (3 - 2 * f)))
        lattice = [[_hash2(x, y, seed + octave * 101) for x in range(cells)] for y in range(cells)]
        layers.append((cells, 0.5 ** (octave + 1) / norm, columns, lattice))
    for y in range(size):
        row = [0.0] * size
        for cells, gain, columns, lattice in layers:
            position = y * cells / size
            cell = int(position)
            f = position - cell
            v = f * f * (3 - 2 * f)
            blend = [gain * (a + (b - a) * v) for a, b in zip(lattice[cell], lattice[(cell + 1) % cells])]
            row = [total + blend[i] + (blend[j] - blend[i]) * u for total, (i, j, u) in zip(row, columns)]
        yield array("f", row)


def _pixels(kind: str, size: int, primary: tuple[int, int, int, int], secondary: tuple[int, int, int, int],
            seed: int, octaves: int, frequency: int, cells: int, strength: float, flip_green: bool) -> bytes:
    """Return one RGBA level for the requested pattern."""
    out = bytearray(size * size * 4)
    if kind == "normal":
        heights = list(_fbm_rows(size, seed, octaves, frequency))
        scale = 0.5 * size * strength  # slope per texture unit, so one strength looks the same at every size
        alpha = primary[3]
        for y, row in enumerate(heights):
            above, below, line = heights[y - 1], heights[(y + 1) % size], bytearray(size * 4)
            for x in range(size):
                nx = (row[x - 1] - row[(x + 1) % size]) * scale
                ny = (below[x] - above[x]) * scale
                if flip_green:
                    ny = -ny
                inv = 127.5 / math.sqrt(nx * nx + ny * ny + 1.0)
                line[x * 4:x * 4 + 4] = (int(nx * inv + 128), int(ny * inv + 128), min(255, int(inv + 128)), alpha)
            out[y * size * 4:(y + 1) * size * 4] = line
        return bytes(out)
    if kind == "solid":
        return bytes(primary) * (size * size)
    if kind == "noise":
        shades = [bytes(_mix(primary, secondary, step / 1023)) for step in range(1024)]
        return b"".join(b"".join([shades[int(value * 1023 + 0.5)] for value in row]) for row in _fbm_rows(size, seed, octaves, frequency))
    if kind == "gradient":
        return b"".join(bytes(_mix(primary, secondary, y / max(1, size - 1))) * size for y in range(size))
    rows = max(2, cells + cells % 2)  # an even number of courses, so the running bond meets itself at the edge
    joint = max(1.0, size / 256)
    for y in range(size):
        for x in range(size):
            if kind == "checker":
                colour = primary if (x * cells // size + y * cells // size) % 2 == 0 else secondary
            elif kind == "bricks":
                course = y * rows // size
                along = (x / size * (rows // 2) + (0.5 if course % 2 else 0)) % (rows // 2)
                mortar = (y - course * size / rows) < joint or (along % 1) * size / (rows // 2) < joint
                tint = 0.84 + 0.16 * _hash2(course, int(along), seed)
                colour = (secondary if mortar else
                          (_lerp(0, primary[0], tint), _lerp(0, primary[1], tint), _lerp(0, primary[2], tint), primary[3]))
            else:  # pragma: no cover - guarded by KINDS
                raise ValidationError(f"Unsupported texture kind: {kind}")
            offset = (y * size + x) * 4
            out[offset:offset + 4] = bytes(colour)
    return bytes(out)


# --------------------------------------------------------------------------- public API

def _bgra(rgba: bytes) -> bytes:
    """A8R8G8B8 keeps blue in the first byte (the header's masks say so)."""
    out = bytearray(rgba)
    out[0::4], out[2::4] = rgba[2::4], rgba[0::4]
    return bytes(out)


def generate(kind: str, output: Path | str, *, workspace_root: Path, size: int = 1024, fmt: str = "bc7",
             seed: int = 0, primary: str = "#808080", secondary: str = "#303030", octaves: int = 5,
             frequency: float = 4.0, cells: int = 8, strength: float = 0.12, flip_green: bool = False,
             preview: Path | str | None = None, source: Path | None = None, approved: bool = False) -> dict[str, Any]:
    """Write one DDS with every mip level (and optionally a PNG preview) inside the workspace."""
    if kind not in KINDS:
        raise ValidationError(f"Unsupported texture kind {kind!r}; choose from {', '.join(KINDS)}")
    if fmt not in FORMATS:
        raise ValidationError(f"Unsupported format {fmt!r}; choose from {', '.join(FORMATS)}")
    if (kind == "image") != (source is not None):
        raise ValidationError("kind image needs --source <art.png>, and no other kind takes one")
    if kind != "image" and (size < 8 or size > MAX_SIZE or size & (size - 1)):
        raise ValidationError(f"Size must be a power of two between 8 and {MAX_SIZE}")
    if not 1 <= octaves <= 16:
        raise ValidationError("octaves must be between 1 and 16")
    if cells < 1 or not 1 <= frequency <= size:
        raise ValidationError("cells must be at least 1, and frequency between 1 and the size")
    require_approval(approved, f"generate {kind} texture at {output}")
    target = require_within(Path(output), workspace_root)
    preview_path = require_within(Path(preview), workspace_root) if preview else None
    notes = []
    if source is not None:
        width, height, pixels = bcn.read_png(source.read_bytes())
        if max(width, height) > MAX_SIZE:
            raise ValidationError(f"{width}x{height} is larger than the {MAX_SIZE} pixels Direct3D 11 allows")
        if fmt != "rgba" and (width % 4 or height % 4):
            raise ValidationError(f"{width}x{height}: a compressed texture needs both sides divisible by 4; resize the PNG first")
        if width & (width - 1) or height & (height - 1):
            notes.append(f"{width}x{height} is not a power of two; world and armor textures should be")
        if fmt == "bc1" and min(pixels[3::4]) < 255:
            notes.append("bc1 stores no alpha: the transparency of the PNG is lost; use bc7 or bc3")
        normals = target.stem.casefold().endswith(("_n", "_msn"))
    else:
        width = height = size
        pixels = _pixels(kind, size, _parse_color(primary, "#808080"), _parse_color(secondary, "#303030"),
                         seed, octaves, max(1, round(frequency)), cells, strength, flip_green)
        normals = kind == "normal"
        if normals and not flip_green:
            notes.append("green points up (OpenGL); Skyrim reads DirectX normals, so add --flip-green for the game")
        if normals and fmt != "bc1" and pixels[3] == 255:
            notes.append("alpha is the specular mask and is full white, which looks wet; set it with --primary #808080AA (AA = strength)")
    levels = bcn.mip_chain(width, height, pixels, normals)
    if fmt == "rgba":
        payload = b"".join(_bgra(level) for _, _, level in levels)
    else:
        payload = bcn.encode(levels, fmt)
    data = _dds_header(width, height, len(levels), fmt) + payload
    atomic_write_bytes(target, data)
    report: dict[str, Any] = {
        "result": "PASS", "kind": kind, "format": fmt, "size": [width, height], "mips": len(levels),
        "path": str(target), "bytes": len(data), "sha256": sha256_bytes(data),
        "seed": seed, "deterministic": True, "notes": notes,
        "preview": None,
    }
    if preview_path is not None:
        png = _png(width, height, pixels)
        atomic_write_bytes(preview_path, png)
        report["preview"] = {"path": str(preview_path), "sha256": sha256_bytes(png)}
    return report


def inspect(path: Path | str) -> dict[str, Any]:
    """Read a DDS header and report format, mip chain and payload consistency."""
    target = Path(path).resolve(strict=True)
    data = target.read_bytes()
    if len(data) < 128 or data[:4] != DDS_MAGIC:
        raise ValidationError("Not a DDS file: missing the 128-byte DDS header")
    size, flags, height, width, pitch, depth, mips = struct.unpack_from("<7I", data, 4)
    if size != 124:
        raise ValidationError(f"Unexpected DDS header size {size}; Forge models 124")
    pf_flags, fourcc, bits, rmask, gmask, bmask, amask = struct.unpack_from("<8I", data, 76)[1:]
    caps2 = struct.unpack_from("<I", data, 112)[0]
    code, start, slices, dxgi = struct.pack("<I", fourcc), 128, 1, None
    if code == b"DX10":
        if len(data) < 148:
            raise ValidationError("The DDS ends inside its DX10 header")
        dxgi, _, misc, slices, _ = struct.unpack_from("<5I", data, 128)
        start, slices = 148, max(1, slices) * (6 if misc & 4 else 1)
        layout = DXGI.get(dxgi)
    else:
        layout = FOURCC.get(code) if pf_flags & DDPF_FOURCC else None
        if caps2 & 0x200:  # cube map: six faces
            slices = 6
        if not pf_flags & DDPF_FOURCC and bits and bits % 8 == 0:
            layout = ("rgba" if bits == 32 and pf_flags & DDPF_RGB else f"uncompressed-{bits}bit", 0, bits // 8)
    fmt = layout[0] if layout else f"other(fourcc={fourcc},bits={bits},pf=0x{pf_flags:X},dxgi={dxgi})"
    mips = max(1, mips)
    volume = bool(caps2 & 0x200000)
    expected = slices * _payload_bytes(width, height, mips, *layout[1:]) if layout and not volume else None
    actual = len(data) - start
    warnings = []
    if expected is not None and actual < expected:
        warnings.append("the file is cut short: it holds less than its header promises")
    full = max(width, height).bit_length()
    if mips < full and max(width, height) > 4 and not volume:
        warnings.append(f"{mips} of {full} mip levels: a world or armor texture without them shimmers at a distance (interface art needs none)")
    if layout and layout[1] and (width % 4 or height % 4):
        warnings.append("a compressed texture needs both sides divisible by 4")
    return {
        "path": str(target), "size_bytes": len(data), "width": width, "height": height, "depth": depth,
        "mips": mips, "format": fmt, "fourcc": fourcc, "dxgi_format": dxgi, "rgb_bits": bits,
        "cubemap": slices == 6, "masks": {"r": rmask, "g": gmask, "b": bmask, "a": amask},
        "linear_size": pitch if flags & DDSD_LINEARSIZE else None, "pitch": pitch if flags & DDSD_PITCH else None,
        "payload_bytes": actual, "expected_payload_bytes": expected,
        "payload_matches": expected is None or expected == actual, "warnings": warnings,
        "sha256": sha256_bytes(data),
    }


def self_test() -> dict[str, Any]:
    """Deterministic regression fixture; does not touch a game or a live mod."""
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        first = generate("checker", root / "a.dds", workspace_root=root, size=32, fmt="bc1", approved=True)
        second = generate("checker", root / "b.dds", workspace_root=root, size=32, fmt="bc1", approved=True)
        same = first["sha256"] == second["sha256"]
        info = inspect(root / "a.dds")
        generate("solid", root / "s.dds", workspace_root=root, size=32, approved=True)
        normal = generate("normal", root / "n.dds", workspace_root=root, size=16, fmt="rgba",
                          preview=root / "n.png", approved=True)
        png = (root / "n.png").read_bytes()
        block = bcn.decode_block("bc7", (root / "s.dds").read_bytes()[148:164])
        solid_ok = len(set(block)) == 1 and all(abs(a - b) <= 1 for a, b in zip(block[0], (128, 128, 128, 255)))
        checks = {
            "deterministic": same,
            "header": info["format"] == "bc1" and info["mips"] == 6 and info["payload_matches"],
            "normal_and_preview": normal["preview"] is not None and png[:8] == b"\x89PNG\r\n\x1a\n",
            "solid_block": solid_ok,
        }
        return {"result": "PASS" if all(checks.values()) else "FAIL", "checks": checks}
