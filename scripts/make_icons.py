"""Draws GymFlow's app icons as PNGs (no image libraries needed).

The same shape as Frontend/public/icon.svg: a volt-lime rounded square with a near-black pulse line.
Run from the repo root:  python scripts/make_icons.py
"""

import math
import struct
import zlib
from pathlib import Path

TILE = (196, 240, 77)  # tile colour (volt lime, brand)
INK = (11, 13, 6)  # line colour (near-black, brand ink)
# The pulse line in the SVG's 64x64 box, stroke width 5.5.
LINE = [(12, 34), (21, 34), (26, 21), (36, 45), (41, 34), (52, 34)]
OUT = Path(__file__).resolve().parent.parent / "Frontend" / "public" / "icons"


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def rounded_rect_alpha(x, y, size, radius):
    """Coverage (0..1) of a rounded square at a pixel centre, with a 1px soft edge."""
    cx = min(max(x, radius), size - radius)
    cy = min(max(y, radius), size - radius)
    d = math.hypot(x - cx, y - cy) - radius
    return max(0.0, min(1.0, 0.5 - d))


def draw(size, maskable):
    # Maskable icons may be cropped to a circle: fill the whole square and keep the line
    # inside the central 80% safe zone.
    scale = size / 64 * (0.72 if maskable else 1.0)
    offset = (size - 64 * scale) / 2
    pts = [(offset + x * scale, offset + y * scale) for x, y in LINE]
    half = 2.75 * scale
    radius = 0 if maskable else 16 / 64 * size
    rows = []
    for j in range(size):
        row = bytearray([0])
        for i in range(size):
            px, py = i + 0.5, j + 0.5
            a = 1.0 if maskable else rounded_rect_alpha(px, py, size, radius)
            d = min(seg_dist(px, py, *pts[k], *pts[k + 1]) for k in range(len(pts) - 1))
            w = max(0.0, min(1.0, half - d + 0.5))
            rgb = [round(TILE[c] * (1 - w) + INK[c] * w) for c in range(3)]
            row += bytes(rgb + [round(a * 255)])
        rows.append(bytes(row))
    return png(size, size, b"".join(rows))


def png(w, h, raw):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size, maskable in [("icon-192.png", 192, False), ("icon-512.png", 512, False), ("maskable-512.png", 512, True), ("apple-touch-icon.png", 180, True)]:
        (OUT / name).write_bytes(draw(size, maskable))
        print(name, size)
