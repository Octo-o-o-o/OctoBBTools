"""Generate the unified OctoLab Brand01 frameless 114x114 BB10 app icon suite.

Matches BB-Chromium (bb10-browser-repair/tools/make_icons.py) exact tokens & geometry:
  - Canvas: 114x114 transparent PNG (no dark square background tile)
  - Footprint: r=452 in 1024x1024 vector space (~101px diameter), 20px Mineral Stone rim
  - Palette: Brand01 墨赭 (Xuan Paper Ivory #F7F5F0, Obsidian #1C211D,
             Mineral Stone #586358, Eternal Copper #CD7655)
  - Quality: 8x8 supersampled anti-aliasing (64 subsamples/pixel), pure Python stdlib
"""
import math
import struct
import zlib
from pathlib import Path

OBSIDIAN = (28, 33, 29, 255)    # #1C211D
STONE = (88, 99, 88, 255)       # #586358
IVORY = (247, 245, 240, 255)    # #F7F5F0
COPPER = (205, 118, 85, 255)    # #CD7655
CLEAR = (0, 0, 0, 0)


def _cubic(p0, p1, p2, p3, n=10):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


# Official octoooo.com Brand01 open squircle-C bezier path (0..100 space)
_OCTO_BEZIERS = [
    ((87.57, 39.93), (87.64, 42.03), (88.14, 48.28), (87.99, 52.49)),
    ((87.99, 52.49), (87.84, 56.70), (87.85, 61.08), (86.70, 65.20)),
    ((86.70, 65.20), (85.54, 69.33), (83.80, 73.92), (81.06, 77.24)),
    ((81.06, 77.24), (78.32, 80.56), (74.19, 83.35), (70.27, 85.11)),
    ((70.27, 85.11), (66.35, 86.87), (61.73, 87.33), (57.52, 87.80)),
    ((57.52, 87.80), (53.31, 88.27), (49.22, 88.23), (45.01, 87.93)),
    ((45.01, 87.93), (40.79, 87.63), (36.29, 87.45), (32.24, 86.01)),
    ((32.24, 86.01), (28.20, 84.56), (23.79, 82.30), (20.75, 79.25)),
    ((20.75, 79.25), (17.70, 76.21), (15.44, 71.80), (13.99, 67.76)),
    ((13.99, 67.76), (12.55, 63.71), (12.37, 59.21), (12.07, 54.99)),
    ((12.07, 54.99), (11.77, 50.78), (11.73, 46.69), (12.20, 42.48)),
    ((12.20, 42.48), (12.67, 38.27), (13.13, 33.65), (14.89, 29.73)),
    ((14.89, 29.73), (16.65, 25.81), (19.44, 21.68), (22.76, 18.94)),
    ((22.76, 18.94), (26.08, 16.20), (30.67, 14.46), (34.80, 13.30)),
    ((34.80, 13.30), (38.92, 12.15), (43.30, 12.16), (47.51, 12.01)),
    ((47.51, 12.01), (51.72, 11.86), (57.97, 12.36), (60.07, 12.43)),
]

# Pre-scaled segments inside r=432 disc (radius ~268 so outer stroke edge reaches ~316 with breathing room)
_OCTO_SCALE = 7.05
_OCTO_SEGS = []
for _b in _OCTO_BEZIERS:
    _pts = [(512.0 + (p[0] - 50.0) * _OCTO_SCALE, 512.0 + (p[1] - 50.0) * _OCTO_SCALE) for p in _cubic(*_b, n=6)]
    for _i in range(len(_pts) - 1):
        ax, ay = _pts[_i]
        bx, by = _pts[_i + 1]
        dx = bx - ax
        dy = by - ay
        _OCTO_SEGS.append((ax, ay, dx, dy, dx * dx + dy * dy, min(ax, bx), max(ax, bx), min(ay, by), max(ay, by)))


def dist_seg(px, py, ax, ay, bx, by):
    dx = bx - ax
    dy = by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0.0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / l2
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_octo_ring(px, py):
    best2 = 1e12
    for ax, ay, dx, dy, l2, minx, maxx, miny, maxy in _OCTO_SEGS:
        # Fast bounding box reject against current best (max needed threshold is 55)
        if px < minx - 60.0 or px > maxx + 60.0 or py < miny - 60.0 or py > maxy + 60.0:
            continue
        t = ((px - ax) * dx + (py - ay) * dy) / l2
        if t < 0.0:
            t = 0.0
        elif t > 1.0:
            t = 1.0
        ex = px - (ax + t * dx)
        ey = py - (ay + t * dy)
        d2 = ex * ex + ey * ey
        if d2 < best2:
            best2 = d2
    return best2 ** 0.5


def dist_capsule(px, py, cx, cy, half_h, radius):
    dy = abs(py - cy) - half_h
    if dy < 0.0:
        dy = 0.0
    return math.hypot(px - cx, dy) - radius


# 1. OctoBBTools — Frameless Brand01 Medallion with Official OctoLab Mark
def sample_octobbtools(vx, vy):
    dx = vx - 512.0
    dy = vy - 512.0
    r2 = dx * dx + dy * dy
    if r2 > 452.0 * 452.0:
        return None
    if r2 >= 432.0 * 432.0:
        return STONE

    # Official OctoLab solid copper center hub (r=7.6 * 7.05 ~= 56) & 45-deg needle (width 8.4 -> half 32)
    nx = 512.0 + 28.85 * _OCTO_SCALE
    ny = 512.0 - 28.85 * _OCTO_SCALE
    if r2 <= 58.0 * 58.0 or dist_seg(vx, vy, 512.0, 512.0, nx, ny) <= 32.0:
        return COPPER

    # Official OctoLab organic C-ring (stroke-width 11.4 -> half 42)
    if 195.0 * 195.0 <= r2 <= 375.0 * 375.0:
        if dist_octo_ring(vx, vy) <= 43.0:
            return OBSIDIAN

    return IVORY


# 2. BB10 Call Recorder — Frameless Brand01 Acoustic Medallion
_REC_BARS = (
    (272.0, 516.0, 44.0, 32.0),
    (392.0, 516.0, 118.0, 32.0),
    (512.0, 516.0, 192.0, 32.0),
    (632.0, 516.0, 118.0, 32.0),
    (752.0, 516.0, 44.0, 32.0),
)


def sample_recorder(vx, vy):
    # Clean Eternal Copper REC badge perched on upper-right perimeter with crisp Ivory separation notch
    rx = vx - 806.0
    ry = vy - 218.0
    rd2 = rx * rx + ry * ry
    if rd2 <= 98.0 * 98.0:
        return COPPER
    if rd2 <= 122.0 * 122.0:
        # Crisp Ivory breathing halo inside the main disc, transparent outside
        dx = vx - 512.0
        dy = vy - 512.0
        return IVORY if (dx * dx + dy * dy <= 452.0 * 452.0) else None

    dx = vx - 512.0
    dy = vy - 512.0
    r2 = dx * dx + dy * dy
    if r2 > 452.0 * 452.0:
        return None
    if r2 >= 432.0 * 432.0:
        return STONE

    for bx, by, hh, rad in _REC_BARS:
        if dist_capsule(vx, vy, bx, by, hh, rad) <= 0.0:
            return OBSIDIAN

    return IVORY


# 3. BB10 VoLTE — Frameless Brand01 7-Berry + Copper 4G Medallion
def _sd_berry(vx, vy, cx, cy, w=86.0, h=46.0, slant=0.22):
    ly = vy - cy
    lx = (vx - cx) + ly * slant
    r = 42.0 if lx > 0.0 else 15.0
    qx = abs(lx) - (w - r)
    qy = abs(ly) - (h - r)
    if qx > 0.0 and qy > 0.0:
        return math.hypot(qx, qy) - r
    return max(qx, qy) - r


_BERRIES = (
    # Left column (2)
    (294.0, 466.0),
    (264.0, 594.0),
    # Center column (3)
    (498.0, 466.0),
    (468.0, 594.0),
    (438.0, 722.0),
    # Right column (2)
    (684.0, 530.0),
    (654.0, 658.0),
)


def _in_4g(vx, vy):
    # Clean geometric "4" (sharp closed top corner, balanced crossbar & stem)
    # Bounding region roughly x in [485..615], y in [225..390]
    if 470.0 <= vx <= 635.0 and 210.0 <= vy <= 405.0:
        # Stem: x=578, y=236..384
        if dist_seg(vx, vy, 578.0, 236.0, 578.0, 384.0) <= 18.0:
            return True
        # Crossbar: y=336, x=496..608
        if dist_seg(vx, vy, 496.0, 336.0, 608.0, 336.0) <= 18.0:
            return True
        # Diagonal: (578, 236) -> (496, 336)
        if dist_seg(vx, vy, 578.0, 236.0, 496.0, 336.0) <= 18.0:
            return True

    # Clean geometric "G" centered at (704, 310), rx=64, ry=74
    if 615.0 <= vx <= 795.0 and 215.0 <= vy <= 405.0:
        gx = (vx - 704.0) / 64.0
        gy = (vy - 310.0) / 74.0
        ang = math.degrees(math.atan2(gy, gx))
        r_ell = math.hypot(gx, gy)
        # Arc spanning +8° around through 180° to 322° (open between -38° and +8°)
        if not (-38.0 <= ang <= 8.0):
            if abs(r_ell - 1.0) * 68.0 <= 18.0:
                return True
        else:
            for ea in (-38.0, 8.0):
                ex = 704.0 + 64.0 * math.cos(math.radians(ea))
                ey = 310.0 + 74.0 * math.sin(math.radians(ea))
                if math.hypot(vx - ex, vy - ey) <= 18.0:
                    return True
        # Horizontal spur of G: (706, 314) -> (766, 314)
        if dist_seg(vx, vy, 706.0, 314.0, 766.0, 314.0) <= 18.0:
            return True
    return False


def sample_volte(vx, vy):
    dx = vx - 512.0
    dy = vy - 512.0
    r2 = dx * dx + dy * dy
    if r2 > 452.0 * 452.0:
        return None
    if r2 >= 432.0 * 432.0:
        return STONE

    if _in_4g(vx, vy):
        return COPPER

    for bx, by in _BERRIES:
        if abs(vx - bx) <= 115.0 and abs(vy - by) <= 65.0:
            if _sd_berry(vx, vy, bx, by) <= 0.0:
                return OBSIDIAN

    return IVORY


def render_icon(sample_fn, size=114, ss=8):
    scale = 1024.0 / size
    denom = ss * ss
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            sr = sg = sb = sa = 0
            for sy in range(ss):
                vy = (y + (sy + 0.5) / ss) * scale
                for sx in range(ss):
                    vx = (x + (sx + 0.5) / ss) * scale
                    c = sample_fn(vx, vy)
                    if c is not None:
                        sr += c[0]
                        sg += c[1]
                        sb += c[2]
                        sa += 1
            if sa == 0:
                row.append(CLEAR)
            else:
                row.append((round(sr / sa), round(sg / sa), round(sb / sa), round(255 * sa / denom)))
        rows.append(row)
    return rows


def write_png(path, grid):
    h = len(grid)
    w = len(grid[0])
    raw = b"".join(bytearray([0]) + bytearray(ch for rgba in row for ch in rgba) for row in grid)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _decode_simple_rgba_png(path):
    """Minimal pure-stdlib RGBA PNG decoder for our own 8-bit filter-0 icons."""
    data = path.read_bytes()
    pos = 8
    idat = bytearray()
    w = h = 0
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            w, h = struct.unpack(">II", body[:8])
        elif tag == b"IDAT":
            idat.extend(body)
    raw = zlib.decompress(bytes(idat))
    stride = 1 + w * 4
    grid = []
    for y in range(h):
        off = y * stride + 1
        row = []
        for x in range(w):
            p = off + x * 4
            row.append((raw[p], raw[p + 1], raw[p + 2], raw[p + 3]))
        grid.append(row)
    return grid


def write_contact_sheet(out_path, grids):
    pad = 24
    cell = 114
    W = pad + len(grids) * (cell + pad)
    H = pad * 3 + cell * 2
    sheet = [[(26, 32, 38, 255) if y < H // 2 else (238, 234, 224, 255) for _ in range(W)] for y in range(H)]
    for idx, grid in enumerate(grids):
        x0 = pad + idx * (cell + pad)
        for y0 in (pad, pad * 2 + cell):
            for y in range(cell):
                for x in range(cell):
                    fg = grid[y][x]
                    fa = fg[3] / 255.0
                    bg = sheet[y0 + y][x0 + x]
                    sheet[y0 + y][x0 + x] = (
                        round(fg[0] * fa + bg[0] * (1 - fa)),
                        round(fg[1] * fa + bg[1] * (1 - fa)),
                        round(fg[2] * fa + bg[2] * (1 - fa)),
                        255,
                    )
    write_png(out_path, sheet)


def main():
    import argparse

    repo_root = Path(__file__).resolve().parents[1]
    workspace = repo_root.parent
    parser = argparse.ArgumentParser(description="Generate unified OctoLab Brand01 114x114 BB10 app icons.")
    parser.add_argument("--preview", type=Path, default=None, help="Optional path for a dark/light contact sheet PNG.")
    args = parser.parse_args()

    targets = {
        "octobbtools": (sample_octobbtools, [
            repo_root / "app" / "native" / "assets" / "icon.png",
        ]),
        "volte": (sample_volte, [
            workspace / "bbq10" / "opensource" / "q10-unicom-volte" / "mobile" / "native" / "assets" / "icon.png",
        ]),
        "recorder": (sample_recorder, [
            workspace / "bbq10" / "opensource" / "bb10-call-recorder" / "mobile" / "native" / "assets" / "icon.png",
            workspace / "bbq10" / "opensource" / "bb10-call-recorder" / "assets" / "icon.png",
        ]),
    }
    rendered = {}
    for name, (fn, paths) in targets.items():
        grid = render_icon(fn, 114, ss=8)
        rendered[name] = grid
        for p in paths:
            if p.parent.is_dir():
                write_png(p, grid)
                print("WROTE", p, p.stat().st_size)

    if args.preview:
        browser_icon = workspace / "bb10-browser-repair" / "app" / "native" / "assets" / "icon.png"
        grids = [rendered["octobbtools"], rendered["volte"], rendered["recorder"]]
        if browser_icon.is_file():
            grids.append(_decode_simple_rgba_png(browser_icon))
        write_contact_sheet(args.preview, grids)
        print("CONTACT_SHEET", args.preview, args.preview.stat().st_size)


if __name__ == "__main__":
    main()
