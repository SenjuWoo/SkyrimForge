"""BC1, BC3 and BC7 block encoders, mip chains and a PNG reader, standard library only.

BC7 uses mode 6: one colour line per block, 7-bit RGBA endpoints with a shared low bit, 16 steps. That is the
mode most opaque and soft-alpha content ends up in, and it beats BC1 and BC3 on every gradient and normal map.
Large levels are encoded by several processes; the output does not depend on how many.
"""
from __future__ import annotations

import os
import struct
import zlib
from concurrent.futures import ProcessPoolExecutor

from .errors import ValidationError

BLOCK_BYTES = {"bc1": 8, "bc3": 16, "bc7": 16}
_WEIGHTS = (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)
_BC1_ORDER = (0, 2, 3, 1)
_POOL_BLOCKS = 16384  # one 512x512 level; below that starting processes costs more than it saves


def _line(channels: list[bytes]) -> tuple[list[int], list[int]]:
    """End points of the colour line through a block: the bounding box corner pair that follows the correlation."""
    low, high = [min(channel) for channel in channels], [max(channel) for channel in channels]
    spans = [b - a for a, b in zip(low, high)]
    main = spans.index(max(spans))
    lead = channels[main]
    mean = sum(lead)
    for index, channel in enumerate(channels):
        if index != main and spans[index] and 16 * sum(map(int.__mul__, lead, channel)) < mean * sum(channel):
            low[index], high[index] = high[index], low[index]
    return low, high


def _steps(channels: list[bytes], start: list[int], end: list[int], top: int) -> list[int]:
    """Index of the nearest of top+1 even steps from start to end, per pixel."""
    delta = [b - a for a, b in zip(start, end)]
    length = sum(d * d for d in delta)
    if not length:
        return [0] * 16
    base = sum(a * d for a, d in zip(start, delta))
    used = [(channel, d) for channel, d in zip(channels, delta) if d]
    dots = [value * used[0][1] for value in used[0][0]]
    for channel, d in used[1:]:
        dots = [dot + value * d for dot, value in zip(dots, channel)]
    scale = top / length
    return [min(top, max(0, int((dot - base) * scale + 0.5))) for dot in dots]


def _refit(channels: list[bytes], steps: list[int], top: int) -> tuple[list[int], list[int]] | None:
    """Least-squares end points for the chosen steps; None when every pixel sits on one step."""
    ones = [step / top for step in steps]
    bb = sum(value * value for value in ones)
    total = sum(ones)
    aa, ab = 16 - 2 * total + bb, total - bb
    det = aa * bb - ab * ab
    if det < 1e-6:
        return None
    start, end = [], []
    for channel in channels:
        with_b = sum(map(float.__mul__, ones, map(float, channel)))
        with_a = sum(channel) - with_b
        start.append(min(255, max(0, round((with_a * bb - with_b * ab) / det))))
        end.append(min(255, max(0, round((with_b * aa - with_a * ab) / det))))
    return start, end


def _quant7(point: list[int]) -> tuple[list[int], int]:
    """Seven bits per channel plus the shared low bit, whichever low bit loses less."""
    best = None
    for low_bit in (1, 0):
        codes = [min(127, max(0, (value - low_bit + 1) >> 1)) for value in point]
        loss = sum((code * 2 + low_bit - value) ** 2 for code, value in zip(codes, point))
        if point[3] == 255 and not low_bit:
            loss += 1 << 20  # an opaque pixel must stay exactly opaque
        if best is None or loss < best[0]:
            best = (loss, codes, low_bit)
    return best[1], best[2]


def _bc7_block(block: bytes) -> bytes:
    channels = [block[0::4], block[1::4], block[2::4], block[3::4]]
    start, end = _line(channels)
    if max(map(abs, map(int.__sub__, start, end))) > 4:
        refit = _refit(channels, _steps(channels, start, end, 15), 15)
        start, end = refit or (start, end)
    (code0, bit0), (code1, bit1) = _quant7(start), _quant7(end)
    steps = _steps(channels, [c * 2 + bit0 for c in code0], [c * 2 + bit1 for c in code1], 15)
    if steps[0] > 7:  # the first index has an implied zero top bit
        code0, code1, bit0, bit1 = code1, code0, bit1, bit0
        steps = [15 - step for step in steps]
    bits, shift = 1 << 6, 7
    for a, b in zip(code0, code1):
        bits |= (a | b << 7) << shift
        shift += 14
    bits |= (bit0 | bit1 << 1 | steps[0] << 2) << shift
    shift += 5
    for step in steps[1:]:
        bits |= step << shift
        shift += 4
    return bits.to_bytes(16, "little")


def _rgb565(point: list[int]) -> int:
    return ((point[0] * 31 + 127) // 255) << 11 | ((point[1] * 63 + 127) // 255) << 5 | ((point[2] * 31 + 127) // 255)


def from565(value: int) -> tuple[int, int, int]:
    return ((value >> 11) & 31) * 255 // 31, ((value >> 5) & 63) * 255 // 63, (value & 31) * 255 // 31


def _bc1_block(block: bytes) -> bytes:
    channels = [block[0::4], block[1::4], block[2::4]]
    start, end = _line(channels)
    if max(map(abs, map(int.__sub__, start, end))) > 8:
        refit = _refit(channels, _steps(channels, start, end, 3), 3)
        start, end = refit or (start, end)
    c0, c1 = _rgb565(start), _rgb565(end)
    if c0 == c1:
        return struct.pack("<HHI", c0, c1, 0)
    if c0 < c1:  # c0 > c1 selects the four-colour mode
        c0, c1 = c1, c0
    indices = 0
    for pixel, step in enumerate(_steps(channels, list(from565(c0)), list(from565(c1)), 3)):
        indices |= _BC1_ORDER[step] << (pixel * 2)
    return struct.pack("<HHI", c0, c1, indices)


def _bc3_block(block: bytes) -> bytes:
    alpha = block[3::4]
    a0, a1 = max(alpha), min(alpha)
    bits = 0
    if a0 != a1:
        for pixel, step in enumerate(_steps([alpha], [a0], [a1], 7)):
            bits |= (0 if step == 0 else 1 if step == 7 else step + 1) << (pixel * 3)
    return bytes((a0, a1)) + bits.to_bytes(6, "little") + _bc1_block(block)


_ENCODERS = {"bc1": _bc1_block, "bc3": _bc3_block, "bc7": _bc7_block}


def _encode_rows(job: tuple[bytes, int, str]) -> bytes:
    """Encode whole block rows; width and height are multiples of four."""
    rgba, width, fmt = job
    encoder, stride, out, seen = _ENCODERS[fmt], width * 4, [], {}
    for row in range(0, len(rgba), stride * 4):
        lines = [rgba[row + stride * i:row + stride * (i + 1)] for i in range(4)]
        for x in range(0, stride, 16):
            block = lines[0][x:x + 16] + lines[1][x:x + 16] + lines[2][x:x + 16] + lines[3][x:x + 16]
            code = seen.get(block)
            if code is None:
                if len(seen) > 4096:
                    seen.clear()
                code = seen[block] = encoder(block)
            out.append(code)
    return b"".join(out)


def _pad(rgba: bytes, width: int, height: int) -> tuple[bytes, int, int]:
    """Repeat the last column and row up to a multiple of four."""
    if width % 4:
        extra, stride = 4 - width % 4, width * 4
        rgba = b"".join(rgba[i:i + stride] + rgba[i + stride - 4:i + stride] * extra for i in range(0, stride * height, stride))
        width += extra
    if height % 4:
        extra = 4 - height % 4
        rgba += rgba[-width * 4:] * extra
        height += extra
    return rgba, width, height


def encode(levels: list[tuple[int, int, bytes]], fmt: str) -> bytes:
    """Encode every mip level, largest first."""
    jobs = []
    for width, height, rgba in levels:
        rgba, width, height = _pad(rgba, width, height)
        rows = max(1, 65536 // width // 16) * 4 * width * 4  # about 4096 blocks per job
        jobs += [(rgba[i:i + rows], width, fmt) for i in range(0, len(rgba), rows)]
    workers = min(8, os.cpu_count() or 1)
    if workers > 1 and sum(len(job[0]) for job in jobs) // 64 >= _POOL_BLOCKS:
        try:
            with ProcessPoolExecutor(workers) as pool:
                return b"".join(pool.map(_encode_rows, jobs))
        except (OSError, RuntimeError):  # no child processes here: same bytes, slower
            pass
    return b"".join(map(_encode_rows, jobs))


def _half(rgba: bytes, width: int, height: int) -> tuple[int, int, bytes]:
    stride, new_width, new_height = width * 4, max(1, width // 2), max(1, height // 2)
    out = bytearray(new_width * new_height * 4)
    step = 8 if width > 1 else 4
    for y in range(new_height):
        top = rgba[y * 2 * stride:(y * 2 + 1) * stride]
        bottom = rgba[(y * 2 + 1) * stride:(y * 2 + 2) * stride] or top
        for channel in range(4):
            right = channel + (4 if width > 1 else 0)
            values = [(a + b + c + d + 2) >> 2 for a, b, c, d in
                      zip(top[channel::step], top[right::step], bottom[channel::step], bottom[right::step])]
            start = y * new_width * 4
            out[start + channel:start + new_width * 4:4] = bytes(values[:new_width])
    return new_width, new_height, bytes(out)


def _unit(rgba: bytes) -> bytes:
    """Restore unit length to averaged normals, so distant mips do not go flat and dull."""
    out, seen = bytearray(rgba), {}
    for index in range(0, len(rgba), 4):
        key = rgba[index:index + 3]
        fixed = seen.get(key)
        if fixed is None:
            x, y, z = (value / 127.5 - 1 for value in key)
            length = (x * x + y * y + z * z) ** 0.5 or 1.0
            fixed = seen[key] = bytes(min(255, max(0, round((value / length + 1) * 127.5))) for value in (x, y, z))
        out[index:index + 3] = fixed
    return bytes(out)


def mip_chain(width: int, height: int, rgba: bytes, normals: bool = False) -> list[tuple[int, int, bytes]]:
    """Every level down to 1x1, box filtered."""
    levels = [(width, height, rgba)]
    while width > 1 or height > 1:
        width, height, rgba = _half(rgba, width, height)
        if normals:
            rgba = _unit(rgba)
        levels.append((width, height, rgba))
    return levels


def read_png(data: bytes) -> tuple[int, int, bytes]:
    """Decode a non-interlaced PNG to 8-bit RGBA (greyscale, RGB, palette, with or without alpha, 8 or 16 bit)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValidationError("the source image must be a PNG")
    position, packed, palette, transparent, header = 8, [], b"", None, None
    while position + 8 <= len(data):
        length, tag = struct.unpack_from(">I4s", data, position)
        body = data[position + 8:position + 8 + length]
        position += 12 + length
        if tag == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif tag == b"PLTE":
            palette = body
        elif tag == b"tRNS":
            transparent = body
        elif tag == b"IDAT":
            packed.append(body)
        elif tag == b"IEND":
            break
    if header is None:
        raise ValidationError("the PNG has no header")
    width, height, depth, colour, _, _, interlaced = header
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(colour, 0)
    if depth not in (8, 16) or interlaced or not channels:
        raise ValidationError(f"PNG colour type {colour}, {depth} bits, interlace {interlaced} is not read; save it as a plain 8-bit RGB or RGBA PNG")
    size = channels * depth // 8
    try:
        raw = _unfilter(zlib.decompress(b"".join(packed)), width * size, height, size)
    except (zlib.error, IndexError) as exc:
        raise ValidationError(f"the PNG pixel data is damaged: {exc}") from exc
    if depth == 16:
        raw = raw[0::2]
    out = bytearray(b"\xff" * (width * height * 4))
    if colour == 3:
        table = [bytes(palette[i::3]).ljust(256, b"\0") for i in range(3)]
        for channel in range(3):
            out[channel::4] = raw.translate(table[channel])
        if transparent:
            out[3::4] = raw.translate(transparent.ljust(256, b"\xff"))
    else:
        for channel in range(3):
            out[channel::4] = raw[(channel if channels > 2 else 0)::channels]
        if channels in (2, 4):
            out[3::4] = raw[channels - 1::channels]
    return width, height, bytes(out)


def _unfilter(raw: bytes, stride: int, height: int, size: int) -> bytes:
    out, before = [], bytes(stride)
    if len(raw) < (stride + 1) * height:
        raise ValidationError("the PNG pixel data is cut short")
    for y in range(height):
        start = y * (stride + 1)
        mode, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if mode == 1:
            for i in range(size, stride):
                line[i] = (line[i] + line[i - size]) & 255
        elif mode == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, before))
        elif mode == 3:
            for i in range(stride):
                line[i] = (line[i] + ((line[i - size] if i >= size else 0) + before[i] >> 1)) & 255
        elif mode == 4:
            for i in range(stride):
                a, b, c = (line[i - size], before[i], before[i - size]) if i >= size else (0, before[i], 0)
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - c - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out.append(bytes(line))
        before = line
    return b"".join(out)


def decode_block(fmt: str, code: bytes) -> list[tuple[int, int, int, int]]:
    """Decode one block written by this module (BC7: mode 6 only) to 16 RGBA pixels; the check on the encoders."""
    if fmt == "bc7":
        bits = int.from_bytes(code, "little")
        if bits & 0x7F != 0x40:
            raise ValidationError("only BC7 mode 6 blocks are decoded")
        low = bits >> 63 & 1, bits >> 64 & 1
        ends = [[(bits >> 7 + 14 * c + 7 * e & 127) << 1 | low[e] for c in range(4)] for e in (0, 1)]
        steps = [bits >> 65 & 7] + [bits >> 68 + 4 * i & 15 for i in range(15)]
        return [tuple((a * (64 - _WEIGHTS[s]) + b * _WEIGHTS[s] + 32) >> 6 for a, b in zip(*ends)) for s in steps]
    c0, c1, indices = struct.unpack("<HHI", code[-8:])
    p0, p1 = from565(c0), from565(c1)
    palette = [p0, p1, tuple((2 * a + b) // 3 for a, b in zip(p0, p1)), tuple((a + 2 * b) // 3 for a, b in zip(p0, p1))]
    alpha = [255] * 16
    if fmt == "bc3":
        a0, a1, table = code[0], code[1], int.from_bytes(code[2:8], "little")
        levels = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
        alpha = [levels[table >> i * 3 & 7] for i in range(16)]
    return [(*palette[indices >> i * 2 & 3], alpha[i]) for i in range(16)]
