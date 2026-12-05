#!/usr/bin/env python3
"""THE WORLD DAILY - Friday 4 December 2026.

One image summing up 4 December 2026 world news, drawn from scratch with
only the Python standard library. No network, no system fonts, no image
files: every letter is a vector stroke glyph defined below, every coastline
a hand-drawn polygon, every pixel rendered at 2x and downsampled for smooth
edges. Deterministic: two runs write byte-identical entry.png.

Writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
52 stories, 34 regions, every story dated 4 December 2026 (or labelled).
Lead: US November payrolls -6,000 (BLS, released 4 Dec 08:30 ET).
Swap round (5 Dec): 6 weakest also-on items replaced by Titi-verified
consensus stories (chess, Kospi, Saudi, Yoon, Gonzalez, Chameleone);
regions 33 -> 34 (Fiji/Pacific + Malaysia/Singapore out; Saudi Arabia,
Venezuela, Uganda in). Numbers strip cell 5: Kospi -5.01% replaces the
duplicated 71-drones figure (still in also-on + Lead 4).
"""
import math
import os
import random
import struct
import zlib

W, H = 1024, 1024
SS = 2                      # supersample factor
CW, CH = W * SS, H * SS     # canvas size in supersampled pixels

# ---- palette (broadsheet cream paper, black ink, restrained accents) ----
PAPER = (250, 247, 238)
PAPER2 = (244, 240, 228)
INK = (22, 22, 22)
SOFT = (74, 70, 60)
GREY = (118, 113, 100)
RULE = (196, 189, 172)
RED = (164, 24, 34)
BLUE = (28, 72, 110)
GOLD = (150, 108, 32)
GREEN = (38, 104, 52)
ORANGE = (196, 96, 16)
TEAL = (16, 104, 98)
SEA = (206, 222, 232)
SEALINE = (140, 165, 185)
LAND = (158, 178, 138)
LANDLINE = (110, 134, 96)
DATEBG = (236, 228, 205)
WHYBG = (238, 232, 214)
LEADLINE = (164, 24, 34)

# ---- canvas: a flat RGB bytearray at 2x resolution ----
buf = bytearray(bytes(PAPER) * (CW * CH))


def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def fill_rect(x0, y0, x1, y1, c):
    """Filled rectangle in final (1024) coordinates; x1/y1 exclusive."""
    x0 = int(round(x0 * SS)); y0 = int(round(y0 * SS))
    x1 = int(round(x1 * SS)); y1 = int(round(y1 * SS))
    x0 = _clip(x0, 0, CW); x1 = _clip(x1, 0, CW)
    y0 = _clip(y0, 0, CH); y1 = _clip(y1, 0, CH)
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(c) * (x1 - x0)
    for y in range(y0, y1):
        s = (y * CW + x0) * 3
        buf[s:s + len(row)] = row


def hline(x0, x1, y, c, w=1.0):
    fill_rect(x0, y - w / 2.0, x1, y + w / 2.0, c)


def vline(x, y0, y1, c, w=1.0):
    fill_rect(x - w / 2.0, y0, x + w / 2.0, y1, c)


_DISCS = {}


def _disc_offsets(r):
    if r not in _DISCS:
        pts = []
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r + r:
                    pts.append((dx, dy))
        _DISCS[r] = pts
    return _DISCS[r]


def disc(cx, cy, r, c):
    """Filled disc, centre/radius in supersampled pixels."""
    cx = int(round(cx)); cy = int(round(cy)); r = int(round(r))
    if r < 1:
        r = 1
    cb = bytes(c)
    for dx, dy in _disc_offsets(r):
        x = cx + dx; y = cy + dy
        if 0 <= x < CW and 0 <= y < CH:
            s = (y * CW + x) * 3
            buf[s:s + 3] = cb


def seg(x0, y0, x1, y1, w, c):
    """Thick line segment in final coordinates (w in final px)."""
    x0 *= SS; y0 *= SS; x1 *= SS; y1 *= SS
    w *= SS
    dx = x1 - x0; dy = y1 - y0
    dist = math.hypot(dx, dy)
    r = max(1.0, w / 2.0)
    if dist < 0.5:
        disc(x0, y0, r, c)
        return
    step = max(1.0, r * 0.9)
    n = int(dist / step) + 1
    for i in range(n + 1):
        t = i / float(n)
        disc(x0 + dx * t, y0 + dy * t, r, c)


def poly(points, c):
    """Filled polygon, points in final coordinates."""
    pts = [(p[0] * SS, p[1] * SS) for p in points]
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(CH - 1, int(math.ceil(max(ys))))
    n = len(pts)
    cb = bytes(c)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay <= y < by) or (by <= y < ay):
                t = (y - ay) / (by - ay)
                xs.append(ax + t * (bx - ax))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[j])))
            xb = min(CW - 1, int(math.floor(xs[j + 1])))
            if xb >= xa:
                s = (y * CW + xa) * 3
                buf[s:s + (xb - xa + 1) * 3] = cb * (xb - xa + 1)


def polyline(points, w, c):
    for i in range(len(points) - 1):
        seg(points[i][0], points[i][1], points[i + 1][0],
            points[i + 1][1], w, c)


# ---- PNG writer (stdlib only: struct + zlib) ----
def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def png_bytes(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) +
            _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            _chunk(b"IEND", b""))


def downsample():
    """Average each 2x2 block of the supersampled canvas -> 1024x1024 RGB."""
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            sx = x * SS; sy = y * SS
            o = (y * W + x) * 3
            for k in range(3):
                a = buf[((sy) * CW + sx) * 3 + k]
                b = buf[((sy) * CW + sx + 1) * 3 + k]
                d = buf[((sy + 1) * CW + sx) * 3 + k]
                e = buf[((sy + 1) * CW + sx + 1) * 3 + k]
                out[o + k] = (a + b + d + e + 2) // 4
    return out


# =====================================================================
# VECTOR STROKE FONT
# One clean single-stroke face, drawn from scratch. Grid: cap height 10
# units, baseline y=10, descenders to y=13, macrons to y=-2.5. Each glyph
# is a string of strokes separated by ';', points 'x,y' separated by ' '.
# A stroke is one continuous pen movement; curves are short straight runs.
# =====================================================================
FONT = {
'A': '0,10 4.5,0 9,10;2.7,6.5 6.3,6.5',
'B': '0,10 0,0 5.5,0 8,1.5 8,3.5 5.5,5 0,5;5.5,5 8,6.5 8,8.5 5.5,10 0,10',
'C': '8,2 6,0 2,0 0,2 0,8 2,10 6,10 8,8',
'D': '0,10 0,0 5.5,0 9,2 9,8 5.5,10 0,10',
'E': '8,0 0,0 0,10 8,10;0,5 6,5',
'F': '0,10 0,0 8,0;0,5 6,5',
'G': '8,2 6,0 2,0 0,2 0,8 2,10 6,10 9,8 9,5 5.5,5',
'H': '0,0 0,10;9,0 9,10;0,5 9,5',
'I': '2,0 7,0;4.5,0 4.5,10;2,10 7,10',
'J': '3,0 8,0;7,0 7,9 5,10 3,9.5 2.5,8',
'K': '0,0 0,10;8,0 0,5 8,10',
'L': '0,0 0,10 8,10',
'M': '0,10 0,0 4.5,6 9,0 9,10',
'N': '0,10 0,0 9,10 9,0',
'O': '4.5,0 7,0 9,2.5 9,7.5 7,10 4.5,10 2,10 0,7.5 0,2.5 2,0 4.5,0',
'P': '0,10 0,0 6,0 8.5,2 8.5,3.5 6,5 0,5',
'Q': '4.5,0 7,0 9,2.5 9,7.5 7,10 4.5,10 2,10 0,7.5 0,2.5 2,0 4.5,0;5.5,6.5 9,10',
'R': '0,10 0,0 6,0 8.5,2 8.5,3.5 6,5 0,5;5.5,5 9,10',
'S': '8,2 6,0 3,0 1,2 1,4 3,5 6,5 8,6 8,8 6,10 3,10 1,8',
'T': '0,0 9,0;4.5,0 4.5,10',
'U': '0,0 0,8 2,10 7,10 9,8 9,0',
'V': '0,0 4.5,10 9,0',
'W': '0,0 2,10 4.5,3 7,10 9,0',
'X': '0,0 9,10;9,0 0,10',
'Y': '0,0 4.5,5 9,0;4.5,5 4.5,10',
'Z': '0,0 9,0 0,10 9,10',
'a': '7,3 7,10;7,8.5 5,10 2.5,10 1,8 1,6 2.5,4 5,4 7,5.5',
'b': '1,0 1,10;1,4 3,3.5 5.5,3.5 7,5 7,8 5,10 2.5,10 1,8.5',
'c': '7,4.5 5,3.5 2.5,3.5 1,5 1,8 2.5,10 5,10 7,8.5',
'd': '7,0 7,10;7,8.5 5,10 2.5,10 1,8 1,6 2.5,4 5,4 7,5.5',
'e': '7,6.5 5,3.5 2.5,3.5 1,5.5 1,8 2.5,10 5,10 7,8;1,6.5 7,6.5',
'f': '6,0 4,0 2,2 2,10;1,3.5 5,3.5',
'g': '1,5 1,8 2.5,10 5,10 7,8 7,5 5,3.5 2.5,3.5 1,5;7,4 7,11 5,13 2,13 0.5,11.5 0.5,9.5',
'h': '0,0 0,10;0,6 2,3.5 5,3.5 7,5.5 7,10',
'i': '3.5,3.5 3.5,10;3,1 4,1',
'j': '5,3.5 5,11 3,13 1,12.5;4.5,1 5.5,1',
'k': '0,0 0,10;6.5,3.5 0.5,7 6,10',
'l': '2.5,0 2.5,10',
'm': '0,10 0,3.5 2,3.5 3.5,5.5 3.5,10;3.5,5 5,3.5 7,5.5 7,10',
'n': '0,10 0,3.5 2,3.5 5,3.5 7,5.5 7,10',
'o': '4,3.5 6,3.5 7.5,5.5 7.5,8 6,10 4,10 2,10 0.5,8 0.5,5.5 2,3.5 4,3.5',
'p': '0,3.5 0,13;0,5 2,3.5 5,3.5 7,5 7,8 5,10 2,10 0,8',
'q': '7,3.5 7,13;7,5 5,3.5 2,3.5 0.5,5 0.5,8 2,10 5,10 7,8',
'r': '0,10 0,3.5;0,5 2,3.5 4,3.5 6,5',
's': '6,4.5 4.5,3.5 2.5,3.5 1,5 1,6.5 2,7.5 5,7.5 6.5,8.5 6.5,9.5 5,10 2.5,10 1,8.5',
't': '3.5,0 3.5,10;2,10 5,10;1,3.5 6,3.5',
'u': '0,3.5 0,8 1.5,10 4,10 5.5,8.5 5.5,3.5;7,3.5 7,10',
'v': '0,3.5 3.5,10 7,3.5',
'w': '0,3.5 1.5,10 3.5,5 5.5,10 7,3.5',
'x': '0,3.5 7,10;7,3.5 0,10',
'y': '0,3.5 3,10 6.5,3.5;3,10 2,13 0.5,12.5',
'z': '0,3.5 7,3.5 0,10 7,10',
}
FONT.update({
'0': '4,0 6.5,0 8.5,2.5 8.5,7.5 6.5,10 4,10 1.5,10 0,7.5 0,2.5 1.5,0 4,0',
'1': '2,2 4.5,0 4.5,10;2,10 7,10',
'2': '1,2 2,0 6,0 8,2 8,4 6,6 1,10 8,10',
'3': '1,2 2.5,0 6,0 8,2 8,4 5,5;5,5 8,6 8,8 6,10 2.5,10 1,8',
'4': '6,0 6,10;0,7 8,7;6,0 0,7',
'5': '8,0 1,0 1,5 6,5 8,7 8,8.5 6,10 2,10 0.5,8',
'6': '7.5,1 5,0 2,1 0.5,4 0.5,8 2,10 5,10 7,8 7,5.5 5,4 2.5,4',
'7': '0,0 8,0 3.5,10',
'8': '4,0 6,0 8,2 8,4 6,5.5 2,5.5 0,4 0,2 2,0 4,0;6,5.5 8,7 8,8.5 6,10 2,10 0,8.5 0,7 2,5.5',
'9': '1,2.5 1,5 2.5,7 5,7 7,5 7,2.5 5,0.5 2.5,0.5 1,2.5;7,0.5 7,10',
'.': '3,9 4,9',
',': '3.5,9 3.5,10 2.5,12 1.5,13',
':': '3.5,3.5 4.5,3.5;3.5,9 4.5,9',
';': '3.5,3.5 4.5,3.5;3.5,9 3.5,10 2.5,12 1.5,13',
'!': '4,0 4,7;4,9 4,10',
'?': '1,2 2,0 6,0 8,2 8,4 6,5.5 4,6.5 4,8;4,9.5 4,10',
"'": '4,0 3,2.5',
'"': '2,0 1.5,2.5;6,0 5.5,2.5',
'(': '5,0 3,2.5 2.5,5 3,7.5 5,10',
')': '1,0 3,2.5 3.5,5 3,7.5 1,10',
'-': '0.5,5 8.5,5',
'\u2013': '0.5,5 8.5,5',
'\u2014': '0,5 9,5',
'/': '7,0 1,10',
'%': '0.5,1 2.5,1 2.5,3.5 0.5,3.5 0.5,1;6,6.5 8,6.5 8,9 6,9 6,6.5;8,0 1,10',
'$': '4.5,-1.5 4.5,2;4.5,8 4.5,11.5;1,2 2,0 6,0 8,2 8,3.5 6,5 2,5 1,6.5 1,8 3,10 7,10',
'+': '4.5,2 4.5,8;1.5,5 7.5,5',
'=': '1,3.5 8,3.5;1,6.5 8,6.5',
'&': '8,1 6,0 3,1 2,3 4,5 8,8 7,10 4,10 1,8 2,6 4,5.5 7,4',
'@': '7,2 5,0 2,1 0.5,4 0.5,7 2,10 5,10 8,8 8,4 6,3 4,4 4,7 5.5,8.5 7,7 7,5',
'#': '3,0 3,10;6,0 6,10;0,3.5 9,3.5;0,6.5 9,6.5',
'*': '4.5,1 4.5,9;1,3 8,7;8,3 1,7',
'_': '0,12 9,12',
'<': '7,0 1,5 7,10',
'>': '1,0 7,5 1,10',
'\u00b0': '2,0 4,0 5,1.5 4,3 2,3 1,1.5 2,0',
'\u00d7': '1,3.5 7,9.5;7,3.5 1,9.5',
'\u00b7': '3.5,5 4.5,5',
'\u20ac': '8,2 6,0 2,0 0,2 0,8 2,10 6,10 8,8;0,4 5,4;0,6.5 5,6.5',
'\u00a3': '6,0 4,0 2,2 2,10;1,10 5,10;1,6 4,6',
'\u00a5': '0,0 4.5,4.5 9,0;4.5,4.5 4.5,10;1.5,6 7.5,6;1.5,8 7.5,8',
'\u0100': '0,10 4.5,0 9,10;2.7,6.5 6.3,6.5;2,-2.5 7,-2.5',
'\u0101': '7,3 7,10;7,8.5 5,10 2.5,10 1,8 1,6 2.5,4 5,4 7,5.5;2,0.5 7,0.5',
'\u2019': '4,0 3,2.5',
'\u2018': '3,0 4,2.5',
'\u201c': '2,0 1.5,2.5;6,0 5.5,2.5',
'\u201d': '2,0 1.5,2.5;6,0 5.5,2.5',
'\u2026': '2,9 3,9;5,9 6,9;8,9 9,9',
'~': '1,4 2.5,2.5 4,4 5.5,2.5 7,4',
})

SPACE_ADV = 4.2
XSCALE = 0.62  # horizontal condense: the stroke grid is ~square, so text
# is drawn condensed (like a newspaper face) to fit column widths.


def _parse_font():
    out = {}
    for ch, spec in FONT.items():
        strokes = []
        maxx = 0.0
        for st in spec.split(';'):
            pts = []
            for tok in st.split():
                x, y = tok.split(',')
                pts.append((float(x), float(y)))
                if float(x) > maxx:
                    maxx = float(x)
            strokes.append(pts)
        out[ch] = (strokes, maxx + 2.0)
    return out


_GLYPHS = _parse_font()
_FALLBACK = _GLYPHS['?']


def glyph_adv(ch):
    if ch == ' ':
        return SPACE_ADV
    g = _GLYPHS.get(ch)
    return g[1] if g else _FALLBACK[1]


def text_w(s, size):
    """Width in final px of string s at cap-height `size`."""
    sc = size / 10.0
    return sum(glyph_adv(ch) for ch in s) * sc * XSCALE


def draw_text(s, x, y, size, color, bold=False, weight=1.0):
    """Draw string s; (x, y) = top-left of the cap-height box, final px.

    weight scales the stroke width only (advances unchanged, so centring
    and wrapping are unaffected). weight > 1 is used for the masthead and
    the numbers strip, which must read as solid black at thumbnail size.
    """
    sc = size / 10.0
    scx = sc * XSCALE
    w = size * (0.13 if bold else 0.105) * weight + 0.2
    if w < 1.0:
        w = 1.0
    cx = x
    for ch in s:
        if ch == ' ':
            cx += SPACE_ADV * scx
            continue
        g = _GLYPHS.get(ch, _FALLBACK)
        strokes, adv = g
        for pts in strokes:
            for i in range(len(pts) - 1):
                ax, ay = pts[i]
                bx, by = pts[i + 1]
                seg(cx + ax * scx, y + ay * sc,
                    cx + bx * scx, y + by * sc, w, color)
        cx += adv * scx


def text_center(s, cx, y, size, color, bold=False, weight=1.0):
    draw_text(s, cx - text_w(s, size) / 2.0, y, size, color, bold,
              weight=weight)


def text_right(s, x, y, size, color, bold=False):
    draw_text(s, x - text_w(s, size), y, size, color, bold)


def wrap(s, size, maxw):
    """Greedy word wrap on word boundaries; returns list of lines.

    Long single words are hard-cut at the boundary so nothing overflows.
    """
    words = s.split(' ')
    lines = []
    cur = ''
    for wd in words:
        trial = wd if not cur else cur + ' ' + wd
        if text_w(trial, size) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    fixed = []
    for ln in lines:
        while text_w(ln, size) > maxw and len(ln) > 1:
            ln = ln[:-1]
        fixed.append(ln)
    return fixed


def trunc(s, size, maxw, ell='\u2026'):
    """Shorten s to fit maxw, adding an ellipsis when cut."""
    if text_w(s, size) <= maxw:
        return s
    while s and text_w(s + ell, size) > maxw:
        s = s[:-1]
    return s + ell if s else s


def draw_lines(lines, x, y, size, color, lh=None, bold=False):
    if lh is None:
        lh = size * 1.28
    for ln in lines:
        draw_text(ln, x, y, size, color, bold)
        y += lh
    return y

# =====================================================================
# SMALL PICTOGRAM ICONS (line art, drawn in a 36x36 box)
# =====================================================================
def icon(kind, x, y, c):
    """Draw a tiny pictogram with top-left (x, y), size 36."""
    s = 36.0
    u = s / 36.0
    def P(px, py):
        return (x + px * u, y + py * u)
    if kind == 'chart':          # falling bars: payrolls
        polyline([P(6, 30), P(6, 14), P(12, 14), P(12, 30)], 1.6, c)
        polyline([P(15, 30), P(15, 20), P(21, 20), P(21, 30)], 1.6, c)
        seg(P(24, 30)[0], P(24, 30)[1], P(24, 26)[0], P(24, 26)[1], 1.6, c)
        seg(P(24, 26)[0], P(24, 26)[1], P(30, 26)[0], P(30, 26)[1], 1.6, c)
        seg(P(30, 26)[0], P(30, 26)[1], P(30, 30)[0], P(30, 30)[1], 1.6, c)
        seg(P(4, 6)[0], P(4, 6)[1], P(32, 6)[0], P(32, 6)[1], 1.4, c)
        seg(P(28, 3)[0], P(28, 3)[1], P(32, 6)[0], P(32, 6)[1], 1.4, c)
        seg(P(28, 9)[0], P(28, 9)[1], P(32, 6)[0], P(32, 6)[1], 1.4, c)
    elif kind == 'bank':         # RBI: columns + pediment
        polyline([P(4, 12), P(18, 4), P(32, 12)], 1.6, c)
        for bx in (6, 13, 20, 27):
            seg(P(bx, 14)[0], P(bx, 14)[1], P(bx, 27)[0], P(bx, 27)[1], 1.6, c)
        seg(P(4, 29)[0], P(4, 29)[1], P(32, 29)[0], P(32, 29)[1], 1.6, c)
        seg(P(2, 32)[0], P(2, 32)[1], P(34, 32)[0], P(34, 32)[1], 1.6, c)
    elif kind == 'fall':         # Wall Street: falling line chart
        polyline([P(4, 8), P(11, 13), P(16, 11), P(23, 20), P(28, 25), P(32, 29)], 1.8, c)
        seg(P(26, 29)[0], P(26, 29)[1], P(32, 29)[0], P(32, 29)[1], 1.8, c)
        seg(P(32, 23)[0], P(32, 23)[1], P(32, 29)[0], P(32, 29)[1], 1.8, c)
        seg(P(4, 32)[0], P(4, 32)[1], P(32, 32)[0], P(32, 32)[1], 1.4, c)
    elif kind == 'blast':        # Kyiv: starburst over rooftops
        for ang in range(0, 360, 45):
            r = math.radians(ang)
            seg(P(18, 12)[0], P(18, 12)[1],
                P(18 + 9 * math.cos(r), 12 + 9 * math.sin(r))[0],
                P(18 + 9 * math.cos(r), 12 + 9 * math.sin(r))[1], 1.5, c)
        disc(P(18, 12)[0] * SS, P(18, 12)[1] * SS, 2.2 * SS, c)
        polyline([P(4, 32), P(4, 24), P(12, 24), P(12, 32)], 1.6, c)
        polyline([P(14, 32), P(14, 21), P(24, 21), P(24, 32)], 1.6, c)
        polyline([P(26, 32), P(26, 25), P(32, 25), P(32, 32)], 1.6, c)
    elif kind == 'pin':          # Papua: map pin
        polyline([P(18, 4), P(27, 13), P(27, 19), P(18, 32), P(9, 19), P(9, 13), P(18, 4)], 1.7, c)
        disc(P(18, 15)[0] * SS, P(18, 15)[1] * SS, 2.6 * SS, c)
    elif kind == 'db':           # Woolworths: database cylinder
        polyline([P(8, 8), P(28, 8), P(28, 28), P(8, 28), P(8, 8)], 1.6, c)
        seg(P(8, 14)[0], P(8, 14)[1], P(28, 14)[0], P(28, 14)[1], 1.4, c)
        seg(P(8, 20)[0], P(8, 20)[1], P(28, 20)[0], P(28, 20)[1], 1.4, c)
        seg(P(28, 8)[0], P(28, 8)[1], P(28, 28)[0], P(28, 28)[1], 1.6, c)
        disc(P(12, 11)[0] * SS, P(12, 11)[1] * SS, 1.4 * SS, c)
        disc(P(12, 17)[0] * SS, P(12, 17)[1] * SS, 1.4 * SS, c)
        disc(P(12, 23)[0] * SS, P(12, 23)[1] * SS, 1.4 * SS, c)
    elif kind == 'train':        # Kim: locomotive
        polyline([P(6, 12), P(26, 12), P(30, 18), P(30, 28), P(6, 28), P(6, 12)], 1.6, c)
        seg(P(6, 20)[0], P(6, 20)[1], P(30, 20)[0], P(30, 20)[1], 1.4, c)
        disc(P(12, 28)[0] * SS, P(12, 28)[1] * SS, 2.4 * SS, c)
        disc(P(24, 28)[0] * SS, P(24, 28)[1] * SS, 2.4 * SS, c)
        seg(P(4, 32)[0], P(4, 32)[1], P(32, 32)[0], P(32, 32)[1], 1.4, c)
        polyline([P(10, 12), P(8, 6), P(12, 6)], 1.3, c)
        polyline([P(18, 12), P(16, 6), P(20, 6)], 1.3, c)
    elif kind == 'ship':         # Hormuz: tanker
        polyline([P(3, 20), P(9, 20), P(30, 20), P(33, 26), P(6, 26), P(3, 20)], 1.7, c)
        seg(P(10, 20)[0], P(10, 20)[1], P(10, 14)[0], P(10, 14)[1], 1.5, c)
        seg(P(10, 14)[0], P(10, 14)[1], P(18, 14)[0], P(18, 14)[1], 1.5, c)
        seg(P(22, 20)[0], P(22, 20)[1], P(22, 12)[0], P(22, 12)[1], 1.5, c)
        seg(P(3, 30)[0], P(3, 30)[1], P(33, 30)[0], P(33, 30)[1], 1.3, c)
        seg(P(7, 33)[0], P(7, 33)[1], P(29, 33)[0], P(29, 33)[1], 1.3, c)
    elif kind == 'wave':         # Gaza: flood waves + tent
        polyline([P(4, 26), P(10, 22), P(16, 26), P(22, 22), P(28, 26), P(32, 24)], 1.6, c)
        polyline([P(4, 31), P(10, 27), P(16, 31), P(22, 27), P(28, 31)], 1.6, c)
        polyline([P(12, 18), P(18, 8), P(24, 18)], 1.6, c)
        seg(P(18, 8)[0], P(18, 8)[1], P(18, 18)[0], P(18, 18)[1], 1.4, c)
    elif kind == 'gavel':        # Bolton: gavel
        seg(P(8, 6)[0], P(8, 6)[1], P(26, 20)[0], P(26, 20)[1], 2.2, c)
        seg(P(4, 10)[0], P(4, 10)[1], P(12, 2)[0], P(12, 2)[1], 2.2, c)
        seg(P(22, 24)[0], P(22, 24)[1], P(30, 16)[0], P(30, 16)[1], 2.2, c)
        seg(P(6, 30)[0], P(6, 30)[1], P(30, 30)[0], P(30, 30)[1], 1.6, c)
    elif kind == 'candle':       # Bondi: candle + flame
        seg(P(14, 16)[0], P(14, 16)[1], P(14, 30)[0], P(14, 30)[1], 1.7, c)
        seg(P(22, 16)[0], P(22, 16)[1], P(22, 30)[0], P(22, 30)[1], 1.7, c)
        seg(P(10, 30)[0], P(10, 30)[1], P(26, 30)[0], P(26, 30)[1], 1.6, c)
        seg(P(14, 12)[0], P(14, 12)[1], P(14, 9)[0], P(14, 9)[1], 1.3, c)
        seg(P(22, 12)[0], P(22, 12)[1], P(22, 9)[0], P(22, 9)[1], 1.3, c)
        disc(P(14, 6)[0] * SS, P(14, 6)[1] * SS, 2.0 * SS, c)
        disc(P(22, 6)[0] * SS, P(22, 6)[1] * SS, 2.0 * SS, c)
        seg(P(18, 4)[0], P(18, 4)[1], P(18, 32)[0], P(18, 32)[1], 1.0, c)
    elif kind == 'chip':         # TSMC: microchip
        polyline([P(10, 10), P(26, 10), P(26, 26), P(10, 26), P(10, 10)], 1.7, c)
        polyline([P(15, 15), P(21, 15), P(21, 21), P(15, 21), P(15, 15)], 1.4, c)
        for bx in (13, 18, 23):
            seg(P(bx, 4)[0], P(bx, 4)[1], P(bx, 10)[0], P(bx, 10)[1], 1.4, c)
            seg(P(bx, 26)[0], P(bx, 26)[1], P(bx, 32)[0], P(bx, 32)[1], 1.4, c)
        for by in (13, 18, 23):
            seg(P(4, by)[0], P(4, by)[1], P(10, by)[0], P(10, by)[1], 1.4, c)
            seg(P(26, by)[0], P(26, by)[1], P(32, by)[0], P(32, by)[1], 1.4, c)
    elif kind == 'bot':          # OpenAI: simple robot head
        polyline([P(9, 10), P(27, 10), P(27, 27), P(9, 27), P(9, 10)], 1.7, c)
        disc(P(14, 18)[0] * SS, P(14, 18)[1] * SS, 1.8 * SS, c)
        disc(P(22, 18)[0] * SS, P(22, 18)[1] * SS, 1.8 * SS, c)
        seg(P(14, 23)[0], P(14, 23)[1], P(22, 23)[0], P(22, 23)[1], 1.4, c)
        seg(P(18, 10)[0], P(18, 10)[1], P(18, 5)[0], P(18, 5)[1], 1.4, c)
        disc(P(18, 4)[0] * SS, P(18, 4)[1] * SS, 1.8 * SS, c)
        seg(P(4, 16)[0], P(4, 16)[1], P(9, 16)[0], P(9, 16)[1], 1.4, c)
        seg(P(27, 16)[0], P(27, 16)[1], P(32, 16)[0], P(32, 16)[1], 1.4, c)


# =====================================================================
# WORLD MAP — hand-drawn continent outlines in (lon, lat)
# =====================================================================
MAP_X0, MAP_X1 = 22.0, 640.0
MAP_Y0, MAP_Y1 = 653.0, 749.0
LON0, LON1 = -168.0, 192.0
LAT0, LAT1 = 76.0, -56.0


def project(lon, lat):
    x = MAP_X0 + (lon - LON0) / (LON1 - LON0) * (MAP_X1 - MAP_X0)
    y = MAP_Y0 + (LAT0 - lat) / (LAT0 - LAT1) * (MAP_Y1 - MAP_Y0)
    return (x, y)


CONTINENTS = [
    # North America
    [(-168, 66), (-165, 60), (-158, 58), (-152, 60), (-145, 60), (-140, 60),
     (-135, 58), (-130, 54), (-125, 49), (-124, 42), (-120, 34), (-114, 29),
     (-110, 24), (-105, 20), (-97, 16), (-92, 15), (-86, 13), (-83, 9),
     (-79, 9), (-81, 10), (-84, 12), (-87, 14), (-90, 14), (-91, 19),
     (-97, 19), (-97, 26), (-93, 30), (-89, 30), (-84, 30), (-81, 26),
     (-80, 32), (-76, 35), (-74, 40), (-70, 42), (-66, 45), (-60, 47),
     (-55, 52), (-60, 55), (-65, 60), (-68, 58), (-72, 62), (-78, 62),
     (-85, 66), (-92, 66), (-95, 69), (-110, 68), (-125, 70), (-135, 69),
     (-145, 70), (-155, 71), (-165, 68)],
    # Greenland
    [(-58, 64), (-52, 60), (-44, 60), (-40, 64), (-32, 68), (-22, 70),
     (-20, 74), (-25, 78), (-35, 80), (-50, 80), (-58, 76), (-60, 70)],
    # South America
    [(-79, 9), (-77, 7), (-75, 11), (-72, 12), (-64, 11), (-60, 9),
     (-54, 6), (-50, 4), (-51, 0), (-50, -5), (-44, -3), (-40, -5),
     (-35, -8), (-38, -15), (-40, -20), (-48, -27), (-52, -33), (-57, -38),
     (-62, -41), (-65, -45), (-68, -50), (-70, -54), (-74, -52), (-73, -45),
     (-72, -37), (-70, -30), (-70, -23), (-75, -15), (-77, -12), (-81, -6),
     (-80, -1), (-79, 5)],
    # Africa
    [(-6, 35), (-10, 31), (-15, 27), (-17, 21), (-17, 15), (-16, 12),
     (-13, 8), (-8, 5), (-4, 5), (0, 6), (6, 4), (9, 4), (9, 0), (12, -5),
     (13, -10), (12, -17), (14, -22), (16, -28), (18, -33), (20, -35),
     (26, -34), (31, -29), (33, -26), (36, -22), (40, -16), (40, -11),
     (42, -4), (46, 0), (48, 2), (51, 11), (48, 11), (44, 13), (43, 12),
     (40, 15), (38, 18), (37, 22), (34, 27), (32, 31), (25, 32), (19, 33),
     (11, 34), (10, 37), (4, 37), (-1, 35)],
    # Madagascar
    [(44, -16), (47, -15), (50, -16), (49, -20), (46, -24), (44, -25),
     (43, -20)],
    # Europe (mainland, simplified with Italy + Greece bumps)
    [(-9, 37), (-9, 43), (-2, 44), (-4, 48), (0, 50), (2, 51), (4, 53),
     (7, 54), (8, 57), (11, 57), (10, 59), (6, 58), (5, 60), (6, 62),
     (12, 65), (18, 69), (24, 71), (29, 71), (31, 68), (28, 65), (24, 62),
     (21, 59), (24, 58), (21, 55), (18, 54), (13, 54), (11, 54), (8, 54),
     (3, 53), (0, 51), (-2, 50), (-5, 48), (-2, 46), (-2, 44), (-5, 44),
     (-9, 43), (-9, 37), (-6, 36), (-2, 37), (2, 38), (3, 42), (7, 44),
     (10, 44), (13, 45), (15, 44), (18, 42), (21, 41), (23, 38), (22, 36),
     (20, 38), (19, 41), (16, 44), (12, 44), (8, 44), (6, 43), (3, 42),
     (0, 39), (-2, 37)],
    # United Kingdom
    [(-5, 50), (-3, 50), (-1, 51), (0, 53), (-2, 55), (-3, 57), (-5, 58),
     (-6, 56), (-5, 53)],
    # Iceland
    [(-22, 64), (-18, 63), (-15, 64), (-14, 66), (-18, 66), (-22, 65)],
    # Asia (mainland)
    [(30, 70), (40, 68), (50, 69), (60, 69), (70, 72), (80, 73), (90, 75),
     (100, 77), (110, 76), (120, 73), (130, 72), (140, 72), (150, 70),
     (158, 66), (162, 60), (158, 56), (156, 52), (150, 59), (142, 55),
     (142, 50), (140, 46), (138, 42), (135, 38), (130, 35), (127, 33),
     (122, 32), (120, 28), (115, 23), (110, 20), (108, 18), (105, 15),
     (103, 12), (101, 10), (100, 8), (98, 10), (97, 15), (95, 16), (92, 16),
     (90, 20), (88, 22), (86, 20), (84, 19), (82, 17), (80, 14), (78, 9),
     (77, 8), (75, 12), (73, 16), (70, 20), (68, 23), (66, 25), (62, 25),
     (58, 26), (56, 27), (54, 26), (52, 26), (50, 29), (48, 30), (47, 30),
     (44, 29), (42, 29), (40, 31), (38, 32), (36, 36), (36, 39), (34, 41),
     (32, 42), (30, 41), (28, 41), (27, 40), (26, 38), (24, 36), (23, 36),
     (26, 38), (28, 40), (30, 41), (33, 42), (36, 44), (38, 46), (40, 47),
     (42, 48), (44, 50), (46, 52), (48, 54), (50, 56), (52, 58), (54, 60),
     (56, 62), (58, 64), (60, 66), (55, 68), (50, 68), (45, 68), (40, 68),
     (35, 69)],
    # Japan
    [(130, 31), (132, 33), (135, 34), (137, 35), (139, 36), (140, 38),
     (141, 41), (142, 44), (144, 44), (141, 42), (139, 39), (137, 37),
     (134, 34), (131, 32)],
    # Taiwan
    [(120, 22), (121, 23), (122, 25), (121, 25), (120, 23)],
    # Sri Lanka
    [(80, 6), (81, 7), (81, 9), (80, 9), (79, 7)],
    # Philippines
    [(120, 18), (122, 18), (122, 14), (121, 13), (120, 14), (119, 16)],
    # Sumatra
    [(95, 5), (100, 0), (104, -3), (106, -6), (103, -5), (99, -1)],
    # Borneo
    [(109, 1), (113, 4), (117, 6), (119, 1), (117, -3), (112, -4), (109, -1)],
    # Java
    [(105, -6), (110, -7), (114, -8), (114, -9), (108, -8), (105, -7)],
    # New Guinea
    [(131, -1), (136, -2), (141, -3), (146, -6), (147, -8), (142, -8),
     (137, -7), (132, -4)],
    # Australia
    [(113, -22), (114, -28), (115, -32), (115, -35), (118, -35), (122, -34),
     (124, -33), (129, -32), (132, -32), (135, -35), (137, -35), (140, -38),
     (145, -38), (147, -39), (150, -37), (153, -32), (153, -27), (151, -24),
     (149, -20), (146, -19), (143, -17), (142, -14), (142, -11), (141, -13),
     (140, -17), (139, -17), (137, -17), (136, -15), (135, -12), (132, -11),
     (130, -13), (128, -14), (126, -14), (124, -15), (122, -17), (120, -20),
     (117, -20), (114, -21)],
    # Tasmania
    [(145, -41), (148, -41), (148, -43), (146, -43), (145, -42)],
    # New Zealand, North Island
    [(173, -35), (175, -37), (177, -38), (178, -38), (176, -40), (174, -41),
     (173, -39)],
    # New Zealand, South Island
    [(167, -45), (169, -43), (171, -42), (173, -41), (174, -42), (172, -44),
     (170, -46), (168, -46)],
]

PINS = [
    (1, -77.0, 39.0, 'Washington'),
    (2, -112.0, 33.0, 'Phoenix'),
    (3, 30.5, 50.5, 'Kyiv'),
    (4, 5.0, 46.5, 'Paris'),
    (5, 56.5, 26.5, 'Hormuz'),
    (6, 72.8, 19.0, 'Mumbai'),
    (7, 139.0, -4.0, 'Wamena'),
    (8, 151.0, -33.0, 'Sydney'),
    (9, 116.0, 40.0, 'Beijing'),
    (10, 173.0, -40.0, 'Auckland'),
]

MAP_LABELS = [
    ('NORTH AMERICA', -100, 48),
    ('SOUTH AMERICA', -60, -12),
    ('AFRICA', 15, 6),
    ('EUROPE', -20, 58),
    ('ASIA', 88, 52),
    ('AUSTRALIA', 126, -30),
    ('PACIFIC', -150, -5),
    ('ATLANTIC', -30, 18),
]

# =====================================================================
# CONTENT — all facts from pool-final-w2.json (52 verified stories).
# No story invented; framing notes from the pool are applied in the copy.
# =====================================================================
NUMBERS = [
    ('-6,000', 'US PAYROLLS NOV', 'BLS RELEASED 4 DEC'),
    ('4.0%', 'US JOBLESS RATE', 'LOWEST SINCE JAN 2025'),
    ('+50bp', 'RBI REPO RATE', 'NOW 6.00%'),
    ('62', 'DEAD PAPUA RIOTS', 'POLRI 4 DEC'),
    ('-5.01%', 'KOSPI, 4 DEC', 'SAMSUNG -6.07%'),
    ('$48,050', 'BITCOIN 4 DEC', 'FIRST TIME BELOW $50K'),
]

# All six slots mirror LEAD stories (timeline design, accepted by review);
# every time is verified from pool-final-w2.json date_evidence:
# 04:50 = Papua presser 13:50 WIT; 05:50 = Woolworths statement 05:50 GMT;
# 08:03 = UN statement reported 08:03 UTC; 12:12 = IRGC claim reported
# 12:12:29 UTC (Safety4Sea); 13:30 = BLS 08:30 ET; 19:22 = Kyiv blasts
# ~21:22 local. No also-on story is repeated here (0 duplicates).
UTC_SLOTS = [
    ('04:50', 'Papua riot toll reaches 62'),
    ('05:50', 'Woolworths reveals data breach'),
    ('08:03', 'Gaza floods declared disaster zones'),
    ('12:12', 'Iran claims 3 tankers hit mines'),
    ('13:30', 'US payrolls: -6,000 jobs (BLS)'),
    ('19:22', 'Missiles strike Kyiv homes'),
]

LEAD1_HEAD = 'US sheds 6,000 jobs in November; jobless rate falls to 4.0%'
LEAD1_BODY = (
    'Nonfarm payrolls fell by 6,000 in November, the Bureau of Labor '
    'Statistics said on Friday \u2014 against forecasts of about 90,000 new '
    'jobs. Leisure and hospitality lost 31,000. Revisions cut September '
    'and October gains by 78,000 combined. The jobless rate still fell to '
    '4.0%, its lowest since January 2025, as about 178,000 people left '
    'the labour force.')
LEAD1_SRC = 'Source: US Bureau of Labor Statistics, via Reuters'
LEAD1_WHY = (
    'WHY IT MATTERS \u2014 The last big reading before the Fed\u2019s '
    '9 December decision. Wall Street slid: the S&P 500 fell 1.47% to '
    '7,297.07; Bitcoin broke below $50,000.')

# Twelve illustrated leads: (number, icon, headline, summary, source, status)
LEADS = [
    (2, 'bank',
     'RBI stuns with 50-point hike to 6.00%',
     'Repo rate 5.50% to 6.00%, twice the 25bp most economists expected; '
     'the vote was 5-1.',
     'Reserve Bank of India', 'OFFICIAL'),
    (3, 'fall',
     'Bitcoin below $50,000 as Wall Street slides',
     'S&P 500 -1.47% to 7,297.07; Nasdaq -2.37%; Bitcoin near $48,050.',
     'Barchart (AP close)', 'REPORTED'),
    (4, 'blast',
     'Missiles hit Kyiv homes; 2 killed, 12 hurt',
     'Fourth straight day of strikes on the capital, on its day of mourning.',
     'Reuters; Kyiv Independent', 'REPORTED'),
    (5, 'pin',
     'Papua riot toll hits 62, police say',
     '69 injured and 11,111 displaced; the toll was announced in Jayapura '
     'on Friday.',
     'Reuters; Polri', 'OFFICIAL'),
    (6, 'db',
     'Woolworths reveals breach of ~14m records',
     'Names, birth dates and addresses accessed; cards and passwords were '
     'not affected.',
     'Woolworths Group', 'OFFICIAL'),
    (7, 'train',
     'Kim returns home after first state visit',
     'Two days of talks with Xi in Beijing; the trip was called a '
     '\u201cnew higher stage\u201d.',
     'KCNA via Reuters', 'REPORTED'),
    (8, 'ship',
     'Iran claims 3 tankers hit mines; US says clear',
     'The Guards named no ships; Reuters could not verify the claim.',
     'Reuters; US CENTCOM', 'CLAIM'),
    (9, 'wave',
     'Gaza floods declared disaster zones',
     'More than 2,800 shelters flooded; a stabilisation force could enter '
     'in 30-60 days.',
     'Associated Press', 'REPORTED'),
    (10, 'gavel',
     'Bolton gets 6 months over classified papers',
     '$2.25m fine; prosecutors sought 5 years; he pleaded guilty in June.',
     'USA TODAY / AP', 'REPORTED'),
    (11, 'candle',
     '6,000 lights glow at Bondi as Hanukkah begins',
     'Solar candles at Archer Park honour the 15 killed in the 14 Dec 2025 '
     'attack \u2014 16 in total.',
     'Reuters', 'REPORTED'),
    (12, 'chip',
     'Trump breaks ground on TSMC 5th Arizona fab',
     'Company says its US total is $265bn; Trump claims $365bn. '
     '10 fabs + 2 packaging plants planned.',
     'Arizona Republic / Reuters', 'REPORTED'),
    (13, 'bot',
     'OpenAI trails revenue targets, WSJ reports',
     'Annualised revenue $50bn, about 20% below its internal Q4 outlook; '
     'Nvidia fell ~7%.',
     'The Wall Street Journal', 'REPORTED'),
]

# 39 also-on items: (headline, source) — one line each, source in brackets.
# Headlines are shortened so headline + ' (source)' fits one 320px column.
# NOTE (round-3 fix, 5 Dec): item 13 is the gold/Brent angle of the Nara n1
# markets briefing (Samso, Asia morning 4 Dec: gold US$3,768.60, Brent
# US$92.76) — the Bitcoin angle of that same briefing is Lead #3 (w2n5),
# so the old also-on Bitcoin line duplicated the lead. No other change.
ALSO_ON = [
    ('NZ police shut $59m cocaine ring; 11 held', 'NZ Police'),
    ('One dead in crash on \u0100whitu Road, Pollock', 'NZ Police'),
    ('NSW to end native logging by 2030', 'Greenpeace/WWF'),
    ('Hualien recount begins; margin 357 votes', 'CNA'),
    ('Japan, Pacific Islands ministers meet in Suva', 'PINA'),
    ('Sindarov leads Gukesh 5.5-3.5 after Game 9 draw', 'Chess.com'),
    ('Kospi plunges 5.01% to 5,241.55', 'Korea JoongAng Daily'),
    ('Chalmers: federal revenue $14bn lower', 'Michael West'),
    ('Fire guts around 20 houses in Howrah, W. Bengal', 'ANI'),
    ('WCPFC weighs curbs on drifting fish devices', 'PINA'),
    ('Kyiv marks day of mourning for 2-3 Dec victims', 'UA4.News'),
    ('Hanukkah begins at sundown on Friday 4 Dec', 'AP'),
    ('Gold $3,768.60; Brent $92.76 as Asia trades 4 Dec', 'Samso'),
    ('Woolworths misled shoppers, court finds', 'Reuters'),
    ('Wilson cabinet sworn in at Government House', 'AAP'),
    ('NZ recounts begin in Wairarapa and Hamilton East', 'RNZ'),
    ('India-Bangladesh boundary talks end after 4 years', 'MEA'),
    ('Japan\u2019s upper house grinds on with tax debate', 'Diet'),
    ('Saudi downs Houthi cruise missile over Riyadh, 2nd night', 'Petra'),
    ('Rain, snow begin across central, eastern China', 'Xinhua'),
    ('Appeals court cuts Yoon sentence 30 to 23 years', 'Reuters'),
    ('Duterte takes stand in impeachment trial', 'Inquirer'),
    ('Gonzalez back in Venezuela after exile; news broke 4 Dec', 'AP'),
    ('Japan weighs defence budget hike to \u00a570tn', 'Reuters'),
    ('Thousands bid farewell to Chameleone in Kampala', 'Blizz Uganda'),
    ('Lagarde elected next World Economic Forum chair', 'WEF'),
    ('OSCE council ends in Lugano; no 2027 chair agreed', 'OSCE'),
    ('71 drones launched at Ukraine; 44 downed', 'Ukrinform'),
    ('40 nations vow crackdown on Russia\u2019s shadow fleet', 'AP'),
    ('Witkoff-Kushner hold weekly Ukraine talks', 'Politico'),
    ('Eisenkot meets Herzog; Netanyahu offers unity deal', 'AP'),
    ('UAE used Berbera port to supply Sudan\u2019s RSF', 'Bloomberg'),
    ('Gambia campaigns close; Barrow seeks third term', 'AFP'),
    ('US sentiment jumps to 55.7, a 10-month high', 'U. Michigan'),
    ('Milei takes Mercosur chair as Lula warns', 'Reuters'),
    ('Trump keynotes Reagan Defense Forum', 'Reagan Foundation'),
    ('Canada adds 23,900 jobs; jobless rate 6.4%', 'StatsCan'),
    ('US judge strikes down refugee detention policy', 'Reuters'),
    ('Brazil trade surplus up 33% to $7.7bn in Nov', 'Reuters'),
]

DATE_CHECK = [
    'Thailand \u201cdirect-sue\u201d vote \u2014 2 Dec, not 4 Dec.',
    'Huang / Nvidia Senate hearing \u2014 3 Dec.',
    'SK hynix\u2013Kioxia settlement \u2014 not confirmed.',
    'WBBL final \u2014 5 Dec.',
    'Gambia votes Sat 5 Dec \u2014 only the campaign close (4 Dec) is in this paper.',
    'Kyiv toll of 13 \u2014 victims died 2\u20133 Dec, NOT a 4 Dec toll (mourning day is in this paper).',
]

MAP_KEY = [
    '1 Washington \u00b7 US jobs',
    '2 Phoenix \u00b7 TSMC fab',
    '3 Kyiv \u00b7 missile strikes',
    '4 Paris \u00b7 shadow fleet',
    '5 Hormuz \u00b7 tanker claim',
    '6 Mumbai \u00b7 RBI hike',
    '7 Wamena \u00b7 Papua toll',
    '8 Sydney \u00b7 Woolworths',
    '9 Beijing \u00b7 Kim returns',
    '10 Auckland \u00b7 Op. Modal',
]

STATUS_COLORS = {
    'CONFIRMED': GREEN, 'OFFICIAL': BLUE, 'REPORTED': SOFT, 'CLAIM': ORANGE,
}

MX = 22.0
RX = W - MX


# =====================================================================
# SECTIONS
# =====================================================================
def section_label(y, text, right_text=None):
    draw_text(text, MX, y, 10.5, RED, bold=True)
    if right_text:
        text_right(right_text, RX, y, 9, GREY, bold=True)
    hline(MX, RX, y + 13.5, RULE, 1.0)
    return y + 17


def draw_masthead():
    hline(MX, RX, 8, INK, 2.5)
    hline(MX, RX, 12, INK, 1.0)
    # FIX-round4 (visual only, Hakim mock judge): masthead solid black.
    # Size 52 -> 48 and y 20 -> 19 so the 1.8x stroke (11.4 px, half 5.7)
    # stays inside the masthead box: ink top y~13.3 (rule bottom 12.5),
    # ink bottom y~72.7 (dateline top y~75.2) - no spill into the rules
    # or the dateline. Text, dateline and geometry otherwise unchanged.
    text_center('THE WORLD DAILY', W / 2.0, 19, 48, INK, bold=True,
                weight=1.8)
    draw_text('FRIDAY EDITION', MX, 76, 10, SOFT)
    text_center('FRIDAY, 4 DECEMBER 2026  \u00b7  52 STORIES  \u00b7  34 REGIONS  '
                '\u00b7  ONE DAY, ONE PAGE', W / 2.0, 76, 11.5, SOFT)
    text_right('ALL STORIES DATED 4 DEC 2026', RX, 76, 10, SOFT)
    hline(MX, RX, 90, INK, 1.0)


def draw_numbers(y):
    cell_w = (RX - MX) / 6.0
    for i, (num, lab1, lab2) in enumerate(NUMBERS):
        x = MX + i * cell_w
        if i:
            vline(x, y + 2, y + 30, RULE, 1.0)
        # FIX-round4 (visual only, Hakim mock judge): numbers strip
        # contrast up - numbers 1.7x stroke, labels darker (SOFT->INK,
        # GREY->SOFT) + 1.4x stroke. Numbers, labels and positions
        # unchanged; number-ink bottom y+22.2 vs lab1-ink top y+32.2
        # keeps the number->label gap at ~10 px (>= 4 px, Piksel r2/r3).
        text_center(num, x + cell_w / 2.0, y + 1, 19, RED if i == 0 else INK,
                    bold=True, weight=1.7)
        text_center(lab1, x + cell_w / 2.0, y + 33, 8, INK, bold=True,
                    weight=1.4)
        text_center(lab2, x + cell_w / 2.0, y + 44, 7.5, SOFT, bold=True,
                    weight=1.4)
    hline(MX, RX, y + 54, INK, 1.0)


def draw_utc(y):
    draw_text('THE DAY IN UTC', MX, y, 10.5, RED, bold=True)
    hline(MX, RX, y + 13.5, RULE, 1.0)
    cell_w = (RX - MX) / 6.0
    for i, (tm, ev) in enumerate(UTC_SLOTS):
        x = MX + i * cell_w + 4
        if i:
            vline(MX + i * cell_w, y + 18, y + 44, RULE, 1.0)
        draw_text(tm, x, y + 17, 12.5, INK, bold=True)
        draw_lines(wrap(ev, 8.5, cell_w - 10)[:2], x, y + 34, 8.5, SOFT,
                   lh=10.5, bold=True)
    hline(MX, RX, y + 54, INK, 1.0)


def draw_lead1(y):
    # kicker + badge
    draw_text('LEAD  \u00b7  THE ECONOMY  \u00b7  UNITED STATES', MX, y, 10.5,
              RED, bold=True)
    badge = 'OFFICIAL'
    bw = text_w(badge, 8) + 12
    fill_rect(RX - bw, y - 1, RX, y + 12, BLUE)
    draw_text(badge, RX - bw + 6, y + 1.5, 8, PAPER, bold=True)
    # headline, two lines
    head_lines = wrap(LEAD1_HEAD, 25, 618)
    hy = y + 16
    draw_lines(head_lines, MX, hy, 25, INK, lh=26, bold=True)
    # body
    by = hy + len(head_lines) * 26 + 6
    body_lines = wrap(LEAD1_BODY, 12, 618)
    draw_lines(body_lines, MX, by, 12, INK, lh=14.5)
    draw_text(LEAD1_SRC, MX, by + len(body_lines) * 14.5 + 7, 9, GREY,
              bold=True)
    # right column: mini bar chart (expected vs actual payrolls)
    cx0, cx1 = 672.0, RX
    cy = y + 16
    draw_text('PAYROLLS, NOVEMBER \u2014 EXPECTED vs ACTUAL', cx0, cy, 9.5,
              SOFT, bold=True)
    zero_x = cx0 + 8
    top = cy + 20
    bot = top + 44
    hline(cx0, cx1, bot, INK, 1.0)
    vline(zero_x, top - 6, bot, GREY, 1.0)
    # expected +90,000: bar to the right, scaled 90k -> 210px
    exp_len = 210.0
    fill_rect(zero_x + 1, top + 4, zero_x + 1 + exp_len, top + 18, BLUE)
    draw_text('+90,000 expected', zero_x + 6, top + 6.5, 10, PAPER, bold=True)
    # actual -6,000: short bar to the left of zero (min 10px so it is seen)
    act_len = max(10.0, 210.0 * 6000.0 / 90000.0)
    fill_rect(zero_x - act_len, top + 24, zero_x - 1, top + 38, RED)
    draw_text('-6,000 actual', zero_x + 6, top + 26.5, 10, RED, bold=True)
    draw_text('Source: BLS; forecast: Reuters poll of economists.',
              cx0, top + 44, 8, GREY, bold=True)
    # WHY IT MATTERS box
    wy = top + 60
    fill_rect(cx0 - 6, wy - 4, cx1, wy + 46, WHYBG)
    hline(cx0 - 6, cx1, wy - 4, GOLD, 2.0)
    draw_lines(wrap(LEAD1_WHY, 10, cx1 - cx0), cx0, wy, 10, INK, lh=13)
    hline(MX, RX, y + 150, INK, 1.0)

def draw_leads_grid(y0):
    col_w = 320.0
    xs = [MX, MX + 330.0, MX + 660.0]
    row_h = 63.0
    for idx, (num, kind, head, summ, src, status) in enumerate(LEADS):
        r = idx // 3
        c = idx % 3
        x = xs[c]
        y = y0 + r * row_h
        # number + icon
        draw_text(str(num), x, y + 1, 16, RED, bold=True)
        icon(kind, x + 20, y + 1, INK)
        tx = x + 60
        tw = col_w - 60
        # headline, max two lines
        lines = wrap(head, 11.5, tw)[:2]
        draw_lines(lines, tx, y, 11.5, INK, lh=14, bold=True)
        # summary, max two lines
        slines = wrap(summ, 9, tw)[:2]
        sy = y + len(lines) * 14 + 4
        draw_lines(slines, tx, sy, 9, SOFT, lh=10, bold=True)
        # source + status, relative to the end of the summary
        draw_text(trunc(src + ' \u00b7 ' + status, 8, tw),
                  tx, sy + len(slines) * 10 + 8, 8,
                  STATUS_COLORS[status], bold=True)
    return y0 + 4 * row_h


def draw_map_section(y0):
    # header
    y = section_label(y0, 'WHERE IT HAPPENED \u2014 THE WORLD ON 4 DECEMBER',
                      'PINS NUMBERED 1\u201310')
    # sea background
    fill_rect(MAP_X0, MAP_Y0, MAP_X1, MAP_Y1, SEA)
    # continents
    for cont in CONTINENTS:
        pts = [project(lon, lat) for lon, lat in cont]
        poly(pts, LAND)
        polyline(pts + [pts[0]], 0.9, LANDLINE)
    # graticule: equator + a few meridians, faint
    eq = project(0, 0)
    hline(MAP_X0, MAP_X1, eq[1], SEALINE, 0.7)
    for lon in (-120, -60, 0, 60, 120):
        px = project(lon, 0)[0]
        vline(px, MAP_Y0, MAP_Y1, SEALINE, 0.7)
    # continent + ocean labels
    for name, lon, lat in MAP_LABELS:
        px, py = project(lon, lat)
        draw_text(name, px - text_w(name, 7.5) / 2.0, py - 4, 7.5, BLUE,
                  bold=True)
    # pins
    for num, lon, lat, _name in PINS:
        px, py = project(lon, lat)
        disc(px * SS, py * SS, 6.5 * SS, RED)
        draw_text(str(num), px - text_w(str(num), 8.5) / 2.0, py - 4.5, 8.5,
                  PAPER, bold=True)
    # frame
    hline(MAP_X0, MAP_X1, MAP_Y0, INK, 1.2)
    hline(MAP_X0, MAP_X1, MAP_Y1, INK, 1.2)
    vline(MAP_X0, MAP_Y0, MAP_Y1, INK, 1.2)
    vline(MAP_X1, MAP_Y0, MAP_Y1, INK, 1.2)
    # map key, right of the map
    kx = 656.0
    draw_text('MAP KEY', kx, y, 10.5, RED, bold=True)
    ky = y + 18
    for i, item in enumerate(MAP_KEY):
        col = i // 5
        row = i % 5
        ix = kx + col * 178
        iy = ky + row * 16
        parts = item.split(' \u00b7 ')
        draw_text(parts[0], ix, iy, 9.5, INK, bold=True)
        draw_text('\u00b7 ' + parts[1], ix + text_w(parts[0], 9.5) + 3, iy,
                  9.5, SOFT, bold=True)
    return MAP_Y1


def draw_also_on(y0):
    y = section_label(y0, 'ALSO ON 4 DECEMBER \u2014 39 MORE STORIES',
                      'EVERY ITEM CARRIES ITS SOURCE')
    col_w = 320.0
    xs = [MX, MX + 330.0, MX + 660.0]
    row_h = 14.5
    for idx, (head, src) in enumerate(ALSO_ON):
        r = idx // 3
        c = idx % 3
        x = xs[c]
        yy = y + r * row_h
        line = head + ' (' + src + ')'
        draw_text('\u00b7 ', x, yy, 9.5, RED, bold=True)
        draw_text(trunc(line, 9.5, col_w - 10), x + 9, yy, 9.5, INK,
                  bold=True)
    return y + 13 * row_h


def draw_date_check(y0):
    fill_rect(MX, y0, RX, y0 + 48, DATEBG)
    hline(MX, RX, y0, INK, 1.2)
    hline(MX, RX, y0 + 48, INK, 1.2)
    draw_text('DATE CHECK \u2014 LEFT OUT ON PURPOSE', MX + 8, y0 + 4, 10,
              RED, bold=True)
    text_right('SOURCES CHECKED 5 DEC 2026', RX - 8, y0 + 4, 8.5, GREY,
               bold=True)
    col_w = (RX - MX - 16) / 2.0
    for i, item in enumerate(DATE_CHECK):
        col = i // 3
        row = i % 3
        x = MX + 8 + col * col_w
        yy = y0 + 16 + row * 10
        draw_text(trunc(item, 8.5, col_w - 8), x, yy, 8.5, INK, bold=True)


def draw_footer(y):
    draw_text('CONFIRMED \u2014 verified by a primary source  \u00b7  OFFICIAL '
              '\u2014 government or institution statement  \u00b7  REPORTED '
              '\u2014 reported by a named outlet  \u00b7  CLAIM \u2014 '
              'unverified claim, attributed',
              MX, y, 8, SOFT, bold=True)


def add_grain():
    """Deterministic paper grain: fixed-seed pseudo-random speckles."""
    rng = random.Random(20261204)
    for _ in range(90000):
        x = rng.randrange(CW)
        y = rng.randrange(CH)
        d = rng.choice((-5, -4, -3, 3, 4, 5))
        s = (y * CW + x) * 3
        for k in range(3):
            v = buf[s + k] + d
            buf[s + k] = 255 if v > 255 else 0 if v < 0 else v


def main():
    draw_masthead()
    draw_numbers(92)
    draw_utc(149)
    draw_lead1(209)
    y = section_label(363, 'TWELVE MORE LEADS', 'ALL 52 STORIES IN THIS PAPER')
    y = draw_leads_grid(380)
    y = draw_map_section(636)
    y = draw_also_on(753)
    draw_date_check(962)
    draw_footer(1012)
    add_grain()
    rgb = downsample()
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, 'entry.png')
    with open(path, 'wb') as f:
        f.write(png_bytes(rgb, W, H))
    print('wrote %s (%d bytes)' % (path, os.path.getsize(path)))


if __name__ == '__main__':
    main()
