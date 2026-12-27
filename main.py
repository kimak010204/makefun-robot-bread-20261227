#!/usr/bin/env python3
"""A tiny earnest kitchen robot, dusted in flour, proudly presenting a
hilariously lopsided sourdough loaf. Deterministic, stdlib-only PNG."""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor for smooth edges
W = H = 1024 * S
rng = random.Random(20261227)

# ---- palette -------------------------------------------------------------
INK    = (38, 54, 64)
CREAM  = (255, 246, 226)
MINT   = (127, 200, 188)
MINT_D = (84, 160, 150)
TEAL   = (47, 122, 120)
FACE   = (255, 240, 214)
PINK   = (244, 141, 141)
RED    = (214, 84, 74)
WOOD   = (146, 94, 52)
WOOD_D = (110, 68, 36)
CRUST  = (216, 142, 59)
CRUST_D= (166, 92, 30)
CRUMB  = (250, 226, 178)
FLOUR  = (255, 252, 244)
GOLD   = (250, 196, 84)

px = bytearray(W * H * 3)


def _span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def _blend_span(y, x0, x1, col, a):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    ia = 1.0 - a
    base = y * W * 3
    for x in range(x0, x1 + 1):
        i = base + x * 3
        px[i]     = int(px[i] * ia + col[0] * a)
        px[i + 1] = int(px[i + 1] * ia + col[1] * a)
        px[i + 2] = int(px[i + 2] * ia + col[2] * a)


def rect(x, y, w, h, col):
    x, y, w, h = int(x * S), int(y * S), int(w * S), int(h * S)
    for yy in range(y, y + h):
        _span(yy, x, x + w - 1, col)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        if alpha >= 1.0:
            _span(yy, int(cx - dx), int(cx + dx), col)
        else:
            _blend_span(yy, int(cx - dx), int(cx + dx), col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


def poly(pts, col, alpha=1.0):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    n = len(pts)
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(n):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) / (y2 - y1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            if alpha >= 1.0:
                _span(yy, int(nodes[i]), int(nodes[i + 1]), col)
            else:
                _blend_span(yy, int(nodes[i]), int(nodes[i + 1]), col, alpha)


def line(x1, y1, x2, y2, w, col, alpha=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col, alpha)


def curve(pts, w, col, alpha=1.0):
    """Thick stroke through a Catmull-Rom spline of pts."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(len(p) - 3):
        for j in range(14):
            t = j / 14; t2 = t * t; t3 = t2 * t
            out.append(tuple(
                0.5 * ((2 * p[i + 1][k]) + (-p[i][k] + p[i + 2][k]) * t +
                       (2 * p[i][k] - 5 * p[i + 1][k] + 4 * p[i + 2][k] - p[i + 3][k]) * t2 +
                       (-p[i][k] + 3 * p[i + 1][k] - 3 * p[i + 2][k] + p[i + 3][k]) * t3)
                for k in (0, 1)))
    out.append(pts[-1])
    for a, b in zip(out, out[1:]):
        line(a[0], a[1], b[0], b[1], w, col, alpha)


def blob(pts, col, alpha=1.0):
    """Filled closed Catmull-Rom blob through pts."""
    p = [pts[-1]] + list(pts) + [pts[0], pts[1]]
    out = []
    for i in range(len(pts)):
        for j in range(12):
            t = j / 12; t2 = t * t; t3 = t2 * t
            out.append(tuple(
                0.5 * ((2 * p[i + 1][k]) + (-p[i][k] + p[i + 2][k]) * t +
                       (2 * p[i][k] - 5 * p[i + 1][k] + 4 * p[i + 2][k] - p[i + 3][k]) * t2 +
                       (-p[i][k] + 3 * p[i + 1][k] - 3 * p[i + 2][k] + p[i + 3][k]) * t3)
                for k in (0, 1)))
    poly(out, col, alpha)
    return out


def heart(cx, cy, r, col, alpha=1.0):
    circle(cx - r * 0.45, cy - r * 0.25, r * 0.55, col, alpha)
    circle(cx + r * 0.45, cy - r * 0.25, r * 0.55, col, alpha)
    poly([(cx - r * 0.95, cy), (cx + r * 0.95, cy), (cx, cy + r * 1.15)], col, alpha)


def sparkle(cx, cy, r, col=GOLD):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], col)


FONT = {
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    '-': ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    'D': ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    '!': ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
}


def text(x, y, s, u, col):
    cx = x
    for ch in s:
        g = FONT[ch]
        for r, row in enumerate(g):
            for c, bit in enumerate(row):
                if bit == '1':
                    rect(cx + c * u, y + r * u, u, u, col)
        cx += 6 * u


def flour_splat(cx, cy, r, n=40, alpha=0.9):
    for _ in range(n):
        a = rng.uniform(0, 6.283); d = r * math.sqrt(rng.uniform(0, 1))
        circle(cx + d * math.cos(a), cy + d * math.sin(a) * 0.72,
               rng.uniform(1.8, r * 0.13), FLOUR, alpha)


# ---- background: warm kitchen -------------------------------------------
for yy in range(H):
    t = yy / H
    col = (int(252 - 26 * t), int(231 - 52 * t), int(196 - 62 * t))
    _span(yy, 0, W - 1, col)
# wall tiles (subtle)
for gx in range(0, 1025, 128):
    rect(gx, 0, 3, 800, (238, 205, 164))
for gy in range(0, 801, 128):
    rect(0, gy, 1024, 3, (238, 205, 164))
# window with morning light, top-left
rrect(48, 52, 252, 300, 26, INK)
rrect(62, 66, 224, 272, 18, (255, 238, 190))
circle(140, 140, 44, GOLD)
ellipse(232, 150, 52, 24, FLOUR, 0.9)
ellipse(110, 250, 66, 26, FLOUR, 0.85)
rect(166, 66, 10, 272, INK); rect(62, 196, 224, 10, INK)
poly([(120, 352), (300, 352), (560, 800), (260, 800)], (255, 240, 200), 0.20)
# shelf with jars, top-right
rect(648, 150, 330, 16, WOOD_D)
for jx, jc, jh in ((676, RED, 74), (752, TEAL, 92), (836, GOLD, 66), (908, PINK, 84)):
    rrect(jx, 150 - jh, 56, jh, 12, jc)
    rrect(jx + 6, 150 - jh - 14, 44, 16, 6, WOOD_D)
    ellipse(jx + 28, 150 - jh / 2, 15, 20, CREAM, 0.55)
# hanging utensils
for ux in (700, 770, 840):
    line(ux, 196, ux, 250, 7, INK)
circle(700, 272, 24, MINT_D); ellipse(700, 272, 15, 15, CREAM)
rrect(752, 250, 36, 52, 10, RED)
line(840, 250, 840, 300, 12, WOOD); ellipse(840, 316, 20, 26, WOOD)
# oven, right background, glowing
rrect(756, 420, 238, 386, 30, INK)
rrect(772, 436, 206, 354, 22, (74, 88, 96))
rrect(796, 500, 158, 168, 60, (52, 40, 36))
ellipse(875, 600, 66, 52, (255, 140, 52))
ellipse(875, 612, 44, 34, (255, 196, 92))
for kx in (818, 875, 932):
    circle(kx, 468, 15, CREAM); circle(kx, 468, 6, RED)
rect(796, 706, 158, 12, INK)
# wooden counter the tiny robot stands on
rect(0, 800, 1024, 224, WOOD)
rect(0, 800, 1024, 18, (176, 120, 70))
for py_ in (862, 926, 986):
    rect(0, py_, 1024, 5, WOOD_D)
for _ in range(46):
    gx, gy = rng.uniform(0, 1024), rng.uniform(826, 1010)
    line(gx, gy, gx + rng.uniform(40, 130), gy, 3, WOOD_D, 0.35)
ellipse(430, 838, 300, 34, (70, 44, 22), 0.35)     # robot shadow
ellipse(712, 848, 230, 26, (70, 44, 22), 0.28)     # loaf shadow

# flour sack, bottom-left, spilling
blob([(86, 700), (196, 688), (222, 790), (206, 884), (84, 890), (58, 792)], (232, 214, 178))
blob([(86, 700), (196, 688), (222, 790), (206, 884), (84, 890), (58, 792)],
     (0, 0, 0), 0.0)
curve([(86, 700), (140, 724), (196, 688)], 10, (196, 170, 128))
ellipse(140, 706, 52, 20, FLOUR)
text(88, 768, "FLOUR", 5, (150, 104, 62))
ellipse(268, 884, 96, 22, FLOUR, 0.95)
flour_splat(268, 876, 84, 30, 0.9)
# rolling pin + egg, right of counter
line(856, 900, 966, 866, 34, (222, 184, 132))
line(828, 908, 862, 898, 16, WOOD_D); line(958, 868, 994, 858, 16, WOOD_D)
ellipse(768, 912, 25, 32, CREAM); ellipse(760, 900, 8, 12, FLOUR)
# flour footprints trailing to the robot
for fx, fy, fr in ((300, 912, 20), (356, 886, 18), (318, 950, 22), (410, 918, 17)):
    ellipse(fx, fy, fr, fr * 0.55, FLOUR, 0.85)

# ---- the robot ------------------------------------------------------------
# legs: one planted, one tiptoe with effort
line(392, 742, 384, 812, 34, TEAL)
line(478, 742, 512, 800, 34, TEAL)
ellipse(378, 822, 46, 20, RED); ellipse(378, 814, 46, 15, (232, 110, 98))
ellipse(524, 812, 42, 18, RED); ellipse(524, 804, 42, 14, (232, 110, 98))
# body
ellipse(436, 648, 138, 128, INK)
ellipse(436, 644, 130, 120, MINT)
ellipse(436, 690, 96, 82, (168, 222, 210))
# apron
blob([(362, 596), (510, 596), (528, 742), (436, 772), (344, 742)], CREAM)
curve([(362, 596), (436, 622), (510, 596)], 9, PINK)
rrect(398, 684, 76, 58, 12, (255, 232, 205))
heart(436, 712, 17, RED)
line(362, 610, 322, 668, 12, PINK); line(510, 610, 548, 664, 12, PINK)
# chest dial + buttons
circle(436, 566, 24, CREAM); circle(436, 566, 24, INK, 0.0)
curve([(436, 566), (450, 552)], 6, RED)
circle(388, 566, 9, GOLD); circle(484, 566, 9, GOLD)
# arms raised, presenting the loaf (drawn before loaf, hands after)
curve([(536, 606), (606, 572), (652, 552)], 40, INK)
curve([(536, 606), (606, 572), (652, 552)], 30, MINT_D)
curve([(340, 612), (262, 560), (238, 470)], 40, INK)
curve([(340, 612), (262, 560), (238, 470)], 30, MINT_D)
circle(238, 458, 30, INK); circle(238, 458, 24, FACE)   # waving hand
for fa in (-0.7, -0.25, 0.25, 0.7):
    line(238, 448, 238 + 34 * math.sin(fa), 448 - 34 * math.cos(fa), 13, FACE)
# head
ellipse(420, 392, 176, 158, INK)
ellipse(420, 386, 168, 150, MINT)
ellipse(420, 404, 138, 118, FACE)
# ear caps + antenna
circle(248, 398, 34, INK); circle(248, 398, 27, RED); circle(248, 398, 12, GOLD)
circle(592, 398, 34, INK); circle(592, 398, 27, RED); circle(592, 398, 12, GOLD)
line(538, 276, 568, 216, 11, INK)
heart(574, 198, 24, RED)
# chef hat, tilted, flour-dusted
blob([(300, 268), (272, 196), (330, 146), (404, 158), (452, 116),
      (512, 158), (540, 226), (512, 276), (404, 292)], INK)
blob([(304, 262), (280, 200), (334, 154), (404, 166), (450, 126),
      (504, 164), (530, 224), (504, 268), (404, 282)], FLOUR)
curve([(312, 252), (404, 276), (500, 256)], 16, (226, 232, 238))
flour_splat(404, 196, 96, 20, 0.8)
# face: huge earnest eyes glancing up at the loaf, proud open smile
for ex in (356, 478):
    ellipse(ex, 392, 46, 56, INK)
    ellipse(ex, 390, 40, 50, FLOUR)
    circle(ex + 14, 374, 21, INK)                    # pupil toward loaf
    circle(ex + 21, 365, 8, FLOUR)
    circle(ex + 4, 388, 4, FLOUR)
curve([(316, 322), (356, 304), (396, 320)], 11, INK)  # raised brows
curve([(440, 318), (480, 300), (518, 316)], 11, INK)
ellipse(300, 462, 34, 20, PINK, 0.85)                 # blush
ellipse(536, 458, 34, 20, PINK, 0.85)
blob([(382, 452), (452, 452), (446, 510), (418, 524), (390, 508)], INK)
blob([(388, 458), (446, 458), (440, 502), (418, 514), (396, 500)], (122, 52, 52))
ellipse(418, 502, 24, 13, PINK)                       # tongue
rect(394, 456, 46, 10, FLOUR)                         # teeth
# flour all over the robot: cheek smear, head, body, apron
flour_splat(306, 430, 44, 22, 0.95)
flour_splat(540, 340, 40, 18, 0.9)
flour_splat(420, 262, 70, 16, 0.85)
flour_splat(356, 660, 58, 24, 0.9)
flour_splat(500, 720, 48, 20, 0.9)
flour_splat(436, 610, 40, 14, 0.8)
circle(512, 452, 13, FLOUR, 0.95)                     # flour nose dab

# ---- the hilariously lopsided loaf, held high -----------------------------
# wooden board under it
ellipse(712, 560, 238, 40, INK)
ellipse(712, 552, 230, 36, (196, 142, 88))
ellipse(712, 546, 206, 28, (222, 172, 112))
# loaf body: tall balloon left, right side sagging and drooping off the board
loaf = [(524, 542), (512, 444), (556, 356), (634, 300), (724, 322),
        (794, 390), (872, 414), (932, 474), (930, 552), (892, 622),
        (820, 596), (744, 568), (624, 570), (556, 562)]
cx0 = sum(p[0] for p in loaf) / len(loaf)
cy0 = sum(p[1] for p in loaf) / len(loaf)
blob([(cx0 + (x - cx0) * 1.045, cy0 + (y - cy0) * 1.06) for x, y in loaf], INK)
blob(loaf, CRUST)
# golden shading + droopy fold on the sagging side
blob([(806, 436), (884, 458), (920, 522), (884, 590), (816, 574), (782, 500)],
     CRUST_D, 0.55)
curve([(812, 460), (858, 506), (846, 566)], 12, CRUST_D, 0.8)
curve([(548, 536), (680, 560), (820, 556)], 26, CRUST_D, 0.45)
ellipse(632, 386, 100, 50, (238, 178, 96), 0.75)
# scoring slashes with pale crumb, sliding downhill
for sx, sy, ln in ((566, 414, 88), (656, 384, 100), (750, 404, 80)):
    curve([(sx, sy + 30), (sx + ln * 0.5, sy - 4), (sx + ln, sy + 22)], 17, CRUST_D)
    curve([(sx, sy + 28), (sx + ln * 0.5, sy - 6), (sx + ln, sy + 20)], 10, CRUMB)
# flour dusting on top + one proud bubble ear
flour_splat(636, 352, 92, 46, 0.8)
flour_splat(828, 452, 58, 30, 0.75)
circle(560, 352, 30, INK); circle(560, 350, 24, CRUST)
ellipse(552, 342, 10, 7, CRUMB)
# hand gripping the front edge of the board from underneath
circle(652, 572, 29, INK); circle(652, 572, 23, FACE)
for fx in (632, 652, 672):
    line(fx, 566, fx, 540, 12, FACE)
# TA-DA flag planted in the tall side
line(648, 344, 636, 238, 8, INK)
poly([(636, 238), (780, 262), (640, 300)], RED)
text(652, 256, "TA-DA!", 4, FLOUR)
# steam hearts + sparkles + flour puffs in the air
for hx, hy, hr, ha in ((560, 262, 20, 0.85), (872, 330, 17, 0.8), (806, 252, 13, 0.7)):
    heart(hx, hy, hr, PINK, ha)
for sx, sy, sr in ((512, 300, 26), (936, 392, 22), (196, 392, 20), (884, 196, 18)):
    sparkle(sx, sy, sr)
flour_splat(300, 560, 52, 18, 0.55)
flour_splat(880, 620, 56, 16, 0.5)
flour_splat(150, 600, 44, 14, 0.5)

# ---- downsample + write PNG ------------------------------------------------
out = bytearray(1024 * 1024 * 3)
for y in range(1024):
    r0 = (2 * y) * W * 3
    r1 = r0 + W * 3
    o = y * 1024 * 3
    for x in range(1024):
        i = r0 + x * 6
        j = r1 + x * 6
        out[o]     = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
        out[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2
        out[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2
        o += 3


def chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


raw = b"".join(b"\x00" + bytes(out[y * 3072:(y + 1) * 3072]) for y in range(1024))
png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(raw, 9))
       + chunk(b"IEND", b""))

dest_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
os.makedirs(dest_dir, exist_ok=True)
with open(os.path.join(dest_dir, "entry.png"), "wb") as f:
    f.write(png)
print("wrote", os.path.join(dest_dir, "entry.png"), len(png), "bytes")
